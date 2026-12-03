from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from forecasts.services import get_today_entry

from .forms import CATEGORY_CHOICES, OCCASION_CHOICES, SEASON_CHOICES, ItemForm
from .ideal import pick_ideal_looks
from .models import Look, LookItem, WardrobeItem, UserOccasion
from .services import pick_outfit

OCCASIONS = dict(OCCASION_CHOICES)


@login_required
def wardrobe_list(request):
    """Список вещей пользователя с фильтрами по категории и сезону."""
    items = WardrobeItem.objects.filter(user=request.user).select_related('color')
    category = request.GET.get('category', '')
    if category:
        items = items.filter(category=category)
    items = list(items)
    for item in items:
        # Переводим английский стиль (work) в русский (Деловая встреча)
        item.style_label = OCCASIONS.get(item.style, item.style)
    context = {
        'items': items,
        'category_choices': CATEGORY_CHOICES,
        'selected_category': category,
    }
    return render(request, 'wardrobe/item_list.html', context)


@login_required
def item_add(request):
    form = ItemForm(request.POST or None, request.FILES or None)
    print("ОШИБКИ ФОРМЫ:", form.errors)
    if request.method == 'POST' and form.is_valid():
        item = form.save(commit=False)
        item.user = request.user
        item.save()
        messages.success(request, 'Вещь добавлена в гардероб.')
        return redirect('wardrobe:wardrobe_list')
    return render(request, 'wardrobe/item_form.html', {'form': form, 'title': 'Новая вещь'})


@login_required
def item_edit(request, pk):
    item = get_object_or_404(WardrobeItem, pk=pk, user=request.user)
    form = ItemForm(request.POST or None, request.FILES or None, instance=item)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Изменения сохранены.')
        return redirect('wardrobe:wardrobe_list')
    return render(request, 'wardrobe/item_form.html', {'form': form, 'title': 'Изменить вещь'})


@login_required
@require_POST
def item_delete(request, pk):
    item = get_object_or_404(WardrobeItem, pk=pk, user=request.user)
    item.delete()
    messages.success(request, 'Вещь удалена.')
    return redirect('wardrobe:wardrobe_list')


@login_required
def stylist(request):
    """Умный стилист: подбор образа под цвет удачи, настроение и повод."""
    entry = get_today_entry(request.user)
    if entry is None:
        messages.info(request, 'Сначала выбери настроение, чтобы узнать цвет удачи.')
        return redirect('forecasts:forecast')

    # Достаем пользовательские поводы
    user_occasions = UserOccasion.objects.filter(user=request.user)

    if request.method == 'POST':
        occasion = request.POST.get('occasion')
        
        # Проверяем повод (стандартный или свой)
        if occasion in OCCASIONS:
            occasion_display = OCCASIONS[occasion]
            occasion_key = occasion
        elif occasion and occasion.startswith('custom_'):
            custom_id = occasion.split('_')[1]
            custom_occ = UserOccasion.objects.filter(id=custom_id, user=request.user).first()
            if custom_occ:
                occasion_display = custom_occ.name
                occasion_key = custom_occ.name
            else:
                messages.error(request, 'Выбери повод из списка.')
                return redirect('wardrobe:stylist')
        else:
            messages.error(request, 'Выбери повод из списка.')
            return redirect('wardrobe:stylist')

        # Подбор образа
        selected, percentage, explanation = pick_outfit(request.user, occasion_key, entry)
        if not selected:
            messages.warning(
                request,
                'В гардеробе не нашлось подходящих вещей. Добавьте больше вещей, '
                'а пока посмотрите идеальные образы для вдохновения.',
            )
            return render(request, 'wardrobe/stylist.html', {
                'entry': entry,
                'occasions': OCCASION_CHOICES,
                'user_occasions': user_occasions,
                'ideals': pick_ideal_looks(occasion_key) if occasion in OCCASIONS else [],
                'ideal_occasion': occasion_display,
            })

        # Сохраняем черновик образа
        Look.objects.filter(user=request.user, is_saved=False).delete()
        look = Look.objects.create(
            user=request.user,
            title=f'Образ: {occasion_display}',
            occasion=occasion_display,
            color=entry.color,
            score=percentage,
            is_saved=False,
        )
        for row in selected:
            LookItem.objects.create(look=look, item=row['item'])
        entry.look = look
        entry.save(update_fields=['look'])

        return render(request, 'wardrobe/stylist_result.html', {
            'look': look,
            'rows': selected,
            'percentage': percentage,
            'occasion': occasion_display,
            'entry': entry,
            'ideals': pick_ideal_looks(occasion_key) if occasion in OCCASIONS else [],
        })

    return render(request, 'wardrobe/stylist.html', {
        'entry': entry, 
        'occasions': OCCASION_CHOICES,
        'user_occasions': user_occasions
    })


@login_required
@require_POST
def look_save(request, pk):
    look = get_object_or_404(Look, pk=pk, user=request.user)
    look.is_saved = True
    look.save(update_fields=['is_saved'])
    messages.success(request, 'Образ сохранён ✨')
    return redirect('wardrobe:look_list')


@login_required
def look_list(request):
    """Сохранённые образы пользователя."""
    looks = Look.objects.filter(user=request.user, is_saved=True).prefetch_related('items')
    rows = [
        {
            'look': look,
            'occasion': look.occasion,
            'items': ', '.join(item.name for item in look.items.all()),
        }
        for look in looks
    ]
    return render(request, 'wardrobe/look_list.html', {'rows': rows})


@login_required
@require_POST
def look_delete(request, pk):
    look = get_object_or_404(Look, pk=pk, user=request.user)
    look.delete()
    messages.success(request, 'Образ удалён.')
    return redirect('wardrobe:look_list')


@login_required
def add_occasion(request):
    """Добавление нового повода с защитой от дублей."""
    if request.method == 'POST':
        name = request.POST.get('occasion_name')
        if name:
            occasion, created = UserOccasion.objects.get_or_create(
                user=request.user, 
                name=name
            )
            if created:
                messages.success(request, f'Повод "{name}" добавлен.')
            else:
                messages.info(request, f'Повод "{name}" уже есть в списке.')
    return redirect('wardrobe:stylist')


@login_required
@require_POST
def delete_occasion(request, pk):
    """Удаление пользовательского повода."""
    occasion = get_object_or_404(UserOccasion, pk=pk, user=request.user)
    occasion.delete()
    messages.success(request, 'Повод удален.')
    return redirect('wardrobe:stylist')