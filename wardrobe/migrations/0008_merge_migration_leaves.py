from django.db import migrations


class Migration(migrations.Migration):
    """Сводит две параллельные ветки миграций в одну."""

    dependencies = [
        ('wardrobe', '0006_merge_20261122_1719'),
        ('wardrobe', '0007_alter_ideallook_options_alter_ideallook_description_and_more'),
    ]

    operations = []
