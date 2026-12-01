from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('wardrobe', '0008_merge_migration_leaves'),
    ]

    operations = [
        migrations.AlterField(
            model_name='wardrobeitem',
            name='image',
            field=models.ImageField(default='', upload_to='wardrobe/', verbose_name='Картинка'),
            preserve_default=False,
        ),
    ]
