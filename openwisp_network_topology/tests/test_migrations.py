from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.db.migrations.loader import MigrationLoader
from django.db.migrations.recorder import MigrationRecorder
from django.test import TestCase

APP_LABEL = "topology"
FIRST_MIGRATION = "0001_initial"
SQUASHED_MIGRATION = "0002_squashed_0017"
SQUASHED_MIGRATIONS = [
    "0002_snapshot",
    "0003_link_status_and_openvpn_parser",
    "0004_fixed_target_link_set",
    "0005_default_operator_permission",
    "0006_reformat_addresses",
    "0007_create_new_address_field",
    "0008_migrate_addresses_data",
    "0009_remove_old_addresses",
    "0010_properties_json",
    "0011_fix_link_properties",
    "0012_update_openvpn_netjson_ids",
    "0013_add_user_defined_properties_field",
    "0014_remove_snapshot_organization",
    "0015_shareable_topology_node_link",
    "0016_alter_topology_parser",
    "0017_migrate_to_django_jsonfield",
]


class TestMigrationGraph(TestCase):
    """Ensures the squashed migration keeps the migration graph consistent."""

    def test_migrations_are_addressable(self):
        loader = MigrationLoader(connection, ignore_no_migrations=True)
        self.assertIn((APP_LABEL, FIRST_MIGRATION), loader.graph.nodes)
        self.assertIn((APP_LABEL, SQUASHED_MIGRATION), loader.graph.nodes)
        for name in SQUASHED_MIGRATIONS:
            self.assertIn((APP_LABEL, name), loader.disk_migrations)

    def test_squashed_migration_replaces_expected_migrations(self):
        loader = MigrationLoader(connection, ignore_no_migrations=True)
        squashed = loader.disk_migrations[(APP_LABEL, SQUASHED_MIGRATION)]
        self.assertEqual(
            squashed.replaces,
            [(APP_LABEL, name) for name in SQUASHED_MIGRATIONS],
            msg="unexpected replaces list in the squashed migration",
        )

    def test_fully_upgraded_installation_does_not_rerun_squashed_migrations(self):
        recorder = MigrationRecorder(connection)
        recorder.migration_qs.filter(app=APP_LABEL).delete()
        for name in [FIRST_MIGRATION] + SQUASHED_MIGRATIONS:
            recorder.record_applied(APP_LABEL, name)
        loader = MigrationLoader(connection)
        self.assertIn(
            (APP_LABEL, SQUASHED_MIGRATION),
            loader.applied_migrations,
            msg="the squashed migration should be considered applied when "
            "all the migrations it replaces are applied",
        )
        executor = MigrationExecutor(connection, loader)
        plan = executor.migration_plan(loader.graph.leaf_nodes())
        planned_topology = {
            migration.name for migration, _ in plan if migration.app_label == APP_LABEL
        }
        squashed_scope = {FIRST_MIGRATION, SQUASHED_MIGRATION, *SQUASHED_MIGRATIONS}
        self.assertEqual(
            planned_topology & squashed_scope,
            set(),
            msg="no migration covered by the squash should be planned for an "
            "installation that already applied the whole original chain",
        )
