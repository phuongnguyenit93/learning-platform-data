# Preparing Schema, Migrations, and Data Before Running Tests

Database-backed testing is only reliable when table structures, schema versions, and initial data are prepared to match the goal of the run. If tests run against an outdated schema, missing indexes, the wrong collation, or leftover data from a previous run, results can fail intermittently or miss defects. Therefore, database preparation is part of the test execution workflow: creating a reproducible environment, applying migrations in the right order, loading data in a controlled manner, verifying readiness, and recording enough information for traceability.

The workflow must be able to answer four questions: **which schema version are the tests running on, which migrations created or updated the schema, what data was loaded, and does the initial state match what the tests require?** These answers must be recorded by run ID so failures in local, CI, integration, or staging environments can be reproduced.

## 1. Components to Prepare

A database test environment typically consists of multiple components, not just an empty database.

| Component | Contents | Why It Must Be Controlled |
| --- | --- | --- |
| Database engine | Database type, version, extensions, and configuration | Engine/version differences can change SQL, constraints, and transaction behavior |
| Schema | Tables, columns, types, constraints, indexes, views, triggers, and sequences | Defines the structure used by the application and tests |
| Migration | Versioned schema/data changes | Ensures the database is created or upgraded in the proper order |
| Seed/reference data | Baseline data such as statuses, currencies, permissions, and configuration | Provides tests with required standard values |
| Test fixtures | Records serving individual tests or test groups | Creates reproducible input states |
| Connection/configuration | URL, schema, user, permissions, pool, timezone, and encoding | Prevents connecting to the wrong database or running with unexpected settings |
| Lifecycle | Provisioning, reset, cleanup, and retention | Prevents residual data from affecting subsequent runs |
| Evidence | Migration version, seed version, run ID, and preflight results | Supports investigation and reproduction |

Before running tests, identify which components are shared and which must be dedicated per run, worker, or test. A database engine or container may be shared within a job, but mutable schemas or data usually need isolation.

## 2. Choosing How to Provision the Database for Tests

A test database environment can be created in several ways. Choose an approach suited to speed, isolation level, reproducibility, and the type of behavior being verified.

| Provisioning Approach | Characteristics | Suitable When |
| --- | --- | --- |
| Dedicated database per test | Continuously creates and destroys databases | Tests require high isolation and the test count is moderate |
| Dedicated database per test class or suite | Shares schema and baseline data; each test has its own fixtures | Reduces provisioning time while still controlling state |
| Dedicated schema per worker | Same database engine, but separated namespaces | CI runs multiple workers in parallel |
| Database container per job | Engine and data exist for the job lifecycle | Integration tests need a real engine and a pinned version |
| Shared database with reset | Multiple runs share one cleaned environment | Resource-constrained lab environments with clear locking and reset procedures |

Prefer ephemeral environments or dedicated namespaces whenever possible. If you must use a shared database, enforce data partitioning, reset permission locks, run-ID namespacing, and rules preventing two pipelines from deleting or modifying each other's data.

Never use the production database for tests. Test data, permissions, and side effects can affect real users. If production verification is needed, use approved operational verification mechanisms, identifiable test data, and strict impact limits.

## 3. Standardizing Database Engine Versions and Configuration

Test results depend on the database engine and configuration. For example, a query might work on a newer PostgreSQL version but be incompatible with an older one; string comparisons can differ due to collation; and date/time handling can change when the session timezone changes.

Details to pin or record:

- Exact database engine and version.
- Container image tag and digest if using containers.
- Character set, encoding, and collation.
- Server and session timezone.
- Extensions or modules required.
- Default isolation level and related transaction settings.
- Size limits, connection pool settings, and timeouts.
- User/role and permissions on schemas, sequences, functions, or tables.
- Settings affecting tests such as case sensitivity, locale, and date format.

Do not assume local configuration matches CI or staging. Store a secret-free manifest recording the settings that affect behavior. Credentials should be retrieved from a secret store; reports should only store profile names or necessary references, never passwords.

## 4. What Is a Schema and What Needs to Be Verified?

A schema describes the structure and data rules enforced by the database. A complete schema can include:

- Tables, columns, data types, lengths, and `NULL` allowability.
- Primary keys, foreign keys, unique constraints, and check constraints.
- Regular indexes, unique indexes, and partial/conditional indexes.
- Sequences/identities and default values.
- Views, materialized views, functions, procedures, and triggers.
- Enums/types, extensions, and dependent objects.
- Access permissions, roles, ownership, and row-level security if applicable.

Tests should not merely verify that a table exists. Verify the characteristics that affect the behavior under test. For example, a unique-email test needs to confirm the unique constraint has the right scope; a query test needs the appropriate index or collation; a permission test needs the right role and policy.

### Using a Schema from a Single Source of Truth

Schemas should be managed in a repository or a version-controlled migration system. Avoid manually creating schemas locally and relying on a pre-existing database. A machine may retain legacy objects that current migrations no longer produce, causing tests to pass falsely.

Common sources of truth include:

- A versioned migration set.
- A managed baseline schema verified by checksum.
- Migrations generated by an ORM tool, provided the project workflow reviews and controls the output.
- DDL managed as code and applied automatically.

Whichever approach is used, establish a process that creates a fresh database from an empty state to verify the schema can be rebuilt completely.

## 5. Migrations and Application Order

A migration is a versioned change to a database schema or data. Migrations can create tables, add columns, change types, create indexes, add constraints, transform data, or drop legacy objects.

A migration sequence is typically applied in version order. Migration management tools store execution history to track which version the database is currently on. Tools such as Flyway or Liquibase have mechanisms to track migrations; exact configurations and filenames depend on the project.

Basic workflow:

1. Provision a new database or schema.
2. Connect using a migration user with appropriate privileges.
3. Check the migration history state.
4. Apply pending migrations in order.
5. Verify version/checksum and execution results.
6. Switch to a runtime user with appropriate privileges to run tests.
7. Verify schema and seed data before starting the suite.

Do not skip failed migrations or manually edit migration history just to keep a pipeline moving. Determine what state the database is in, whether a migration ran partially, and how to recover safely according to the tool in use.

### Migrations Must Be Testable from an Empty Database

An important test is creating a completely empty database and applying all migrations from the beginning. This catches missing migrations, dependencies on manual steps, or references to objects that only exist in certain environments.

In addition, test upgrade paths from previous versions. Databases with existing data often have constraints and states different from empty databases. A migration adding a `NOT NULL` column, changing a type, or creating a unique index can fail if legacy data does not satisfy the condition.

### Migrations Must Be Safe for Existing Data

For major changes, consider the expand-and-contract strategy:

1. Add new structures while keeping compatibility with the older application version.
2. Deploy code capable of reading/writing during the transition phase.
3. Backfill or transform data in controlled batches.
4. Verify the new data and application behavior.
5. Remove legacy structures only when no version depends on them anymore.

Migration tests should verify both the post-transformation data and compatibility during a mixed-deployment window if the system supports rolling deployments.

## 6. Verifying Migrations Before Business Tests Run

Before running the suite, verify that migrations have completed and the database is at the expected version. A preflight check can verify:

- Migration history has no unexpected pending or failed states.
- Current version matches the application artifact.
- Migration checksums match the approved source.
- Required tables, columns, indexes, and constraints exist.
- Views, functions, triggers, and extensions have been created.
- No migrations ran out of order or were duplicated.
- The test runtime user has necessary privileges without unnecessary DDL privileges.

Do not run test suites in parallel with migrations that are altering the schema, unless the tests themselves are specifically designed to test migrations. If the schema changes mid-run, some tests may see the old structure and others the new one, producing results that are hard to interpret.

### Testing Migrations as a Separate Test Category

Migration tests should have their own suite, including:

- Creating an empty database and running all migrations.
- Upgrading a database from supported versions.
- Verifying data after backfill or transformation.
- Checking new constraints and indexes.
- Testing migration re-runs or already-applied state behavior according to the tool.
- Verifying rollback or forward-fix strategies if the project defines them.

Not every migration can be rolled back safely. For destructive data migrations, backups, forward fixes, or dedicated recovery procedures are usually required. Tests should reflect the project's actual strategy rather than assuming every migration is reversible.

## 7. Preparing Seed Data and Reference Data

Seed data is baseline data loaded so the application or tests can function. Examples:

- List of order statuses.
- Currencies and units of measurement.
- Roles, permissions, and default configurations.
- Product catalogs or region codes for testing.
- Workflow settings or feature flags in the test environment.

Seed data should have an explicit version or managed source. If baseline data changes per release, you must know which seed version the tests are using. Do not depend on a handful of records created manually in a shared database.

### Distinguishing Seed Data from Test Fixtures

| Data Type | Purpose | Typical Lifecycle |
| --- | --- | --- |
| Reference/seed data | Provides baseline data needed by many tests | Loaded once per database or suite |
| Shared fixture | Creates a stable state for a group of tests | Prepared before the group and reset per policy |
| Per-test fixture | Creates dedicated data for a single test case | Created before the test, cleaned up after the test |
| Generated data | Generates data by scenario or volume | Tied to a run/worker ID and reproducible |

Seed data should be small, stable, and safe to reload by design. Test fixtures should be independent, readable, and contain only the data needed for the scenario.

## 8. Designing Reproducible Test Data

Test data must be created in an explainable and reproducible way. When a test fails, others need to know which records were created, what input values were used, and what the initial state was.

Principles:

- Use factories/builders instead of scattering raw SQL statements across tests.
- Explicitly record the seed, fixture version, or test data profile.
- Generate unique IDs/emails/codes scoped by run ID and worker ID when running in parallel.
- Use synthetic or policy-compliant sanitized data; never copy real sensitive data arbitrarily.
- Set up valid foreign key relationships and business states.
- Never rely on returned record ordering if a query has no `ORDER BY`.
- Explicitly set timezone, locale, and date/time values.
- Avoid unseeded random values or generated values that are not logged.

Example of a factory creating a linked customer and order:

```java
TestCustomer customer = customerFactory.create(
    "run-8421-worker-02",
    CustomerStatus.ACTIVE
);

TestOrder order = orderFactory.create(
    customer.id(),
    OrderStatus.PENDING,
    Money.of("VND", 250_000)
);
```

Factories should return IDs and record the metadata needed for tests to target the right records. When multiple workers run concurrently, namespaces must prevent duplicate data creation.

## 9. Using Transactions to Isolate Fixtures

A common way to clean up test data is running each test inside a transaction and rolling it back upon completion. This approach is fast and useful when all database operations happen within the same transaction/connection controlled by the test.

Conceptual example:

```java
@Transactional
@Test
void createsOrder() {
    repository.save(newOrder());

    assertTrue(repository.findById(expectedId).isPresent());
}
```

In many frameworks, test transactions are rolled back after the test. However, do not assume the `@Transactional` annotation always guarantees all side effects are rolled back. Check the transaction manager, propagation, and how the application executes.

### When Rollback Is Not Enough

Rollback may fail to clean up data if:

- The application opens a different connection and commits a separate transaction.
- The test calls a service running asynchronously or a worker executing in another transaction.
- Code uses `REQUIRES_NEW` or propagation that starts an independent transaction.
- Stored procedures or specialized operations commit outside the test's scope.
- The test invokes external systems such as a message broker, email, or payment simulator.
- Database DDL behaves differently across engines with respect to transactions.

In these cases, explicit cleanup, data namespacing, dedicated databases, or schema resets are needed. Tests must verify no data remains after cleanup if leftover records could affect subsequent runs.

## 10. Choosing a Data Reset and Cleanup Strategy

No single reset strategy fits every suite. Balance speed, isolation, and representativeness.

| Strategy | How It Works | Advantages | Limitations |
| --- | --- | --- | --- |
| Transaction rollback | Each test opens a transaction and rolls it back | Fast; automatically cleans data in the same transaction | Does not cover side effects or other connections |
| Delete fixtures by ID | Deletes records created by the test | Explicit scope; works with committed data | Must delete respecting relationships and ensure cleanup runs |
| Truncate/reset schema | Clears data within a schema and reloads baseline | Clean and simple state for a suite | Time-consuming; unsafe under parallel execution |
| Fresh database per job | Provision DB, migrate, seed, then destroy | Strong isolation; well suited for CI | Resource and startup time overhead |
| Snapshot/restore | Restores from a baseline snapshot | Fast for large datasets if supported | Snapshots must stay synced with schema and be version-managed |

When using truncate, manage foreign keys, sequences, and permissions carefully. Never truncate a shared database while another worker is using it. When using snapshots, record the snapshot ID and schema version so the exact baseline is known.

## 11. Isolating Databases During Parallel Execution

CI can run multiple modules, shards, or workers simultaneously. If all share the same table and fixed IDs, tests can read or overwrite each other's data.

Isolation approaches:

- Dedicated database per job.
- Dedicated schema per worker.
- Dedicated tenant or namespace per run ID.
- Prefix IDs by run, worker, and test case.
- Dedicated transactions/connections when architecture allows.
- Only reset resources owned by the current worker.

Namespace example:

```text
run_id = ci-8421
worker_id = shard-03
schema = test_ci8421_shard03
```

Schema names must be constructed and quoted safely according to the database engine. Never concatenate untrusted user input directly into SQL statements. Use appropriate identifier-quoting APIs and control schema creation permissions.

### Migrations in Parallel Environments

Do not let multiple workers concurrently apply the same migrations to a shared schema unless the tool and database guarantee coordination. Preferably run migrations once before fanning out workers, or give each worker its own database/schema. If the migration tool uses locks, verify lock scope and behavior if a worker is killed mid-run.

## 12. Database Permissions by Stage

Migrations and test runtime have different privilege needs. Separating roles helps prevent tests from accidentally altering the schema.

| Role | Typical Privileges Needed | Purpose |
| --- | --- | --- |
| Provision/migration user | Create/alter schemas, tables, indexes, functions per migration | Prepare database structure |
| Test runtime user | CRUD on tested objects and appropriate sequence/function permissions | Execute business tests |
| Read-only observer | Read allowed metadata or data | Preflight and result verification |
| Cleanup user | Delete/reset only namespaces owned by the test | Clean up data and resources |

Do not run all tests as a superuser just to avoid permission errors. Overly broad privileges can mask authorization defects and allow tests to create or drop out-of-scope objects. Authorization tests in particular must run under restricted roles to verify actual permissions.

## 13. Verifying Data and Invariants After Seeding

After loading seed data and fixtures, verify the database is in the state expected by the tests. Checking only total row counts is usually insufficient.

Checks may include:

- Record counts per data profile.
- Foreign key relationships and parent/child records.
- Unique keys having no duplicates within required scopes.
- Valid business states.
- Totals, quantities, or linked values satisfying invariants.
- Sequences/identities positioned appropriately to insert new records.
- Timezones and timestamps matching expected data.
- The test role being able to read/write the required objects.

For example, a payment test requires an order in `PENDING` status, an active customer, a valid currency, and no existing successful payment record. If seeding creates the order without the customer or currency, the test may fail during setup rather than testing payment behavior.

## 14. Preflight Checks Before Running the Suite

Preflight is the step that confirms database readiness before tests begin. It helps distinguish environment failures from product defects.

A preflight checklist should verify:

1. Database endpoint matches the intended environment and database/schema.
2. Engine version and critical settings match the manifest.
3. Database is ready to accept connections, not merely that the container is running.
4. Migrations are fully applied and at the expected version.
5. No failed migrations or unexpected dirty state exist.
6. Seed/reference data is loaded at the expected version.
7. Test fixtures are created or can be created by factories.
8. Runtime role has the required permissions.
9. Connection pool, timeouts, and resources are sufficient for expected load.
10. Namespace or schema is isolated from other workers.
11. Cleanup/reset plan is defined.

Wait for database readiness via health checks or actual queries—never use a fixed `sleep` duration as proof the database is ready. A container may have started while the database is still recovering or running initialization scripts.

## 15. Recording Schema and Data Metadata in Test Reports

To make results reproducible, reports should store database metadata without secrets.

| Category | Suggested Fields |
| --- | --- |
| Run | Run ID, job ID, shard/worker ID, execution timestamp |
| Artifact | Commit, build ID, image digest |
| Database | Engine, version, database/schema namespace |
| Migration | Tool/version, current schema version, migration checksum/baseline |
| Seed | Seed version, fixture profile, snapshot ID if applicable |
| Configuration | Timezone, collation, encoding, isolation level, and config revision |
| Identity | Runtime role or role profile; never record passwords/tokens |
| Cleanup | Cleanup strategy, completion status, and leftover resources |
| Outcome | Test ID, result, logs, and allowed query/trace IDs |

If a test fails due to a constraint or migration issue, version and schema namespace details help determine whether the run used the wrong baseline. If a test passes locally but fails in CI, compare engine version, collation, timezone, migrations, and seed data before concluding there is a code difference.

## 16. Workflow Example: Preparing the Database for Order Service Tests

Suppose the Order service requires the tables `customers`, `orders`, `order_items`, and `payments`. Tests need to verify order creation, total calculation, and post-payment state transitions.

Preparation workflow:

1. Provision an ephemeral database with the pinned engine/version.
2. Create a dedicated schema or namespace for the run/worker.
3. Apply all migrations from the defined baseline.
4. Verify tables, foreign keys, unique constraints, indexes, and migration history.
5. Load reference data such as currencies, order statuses, and payment methods.
6. Use factories to create an active customer and products with appropriate prices and stock.
7. Create orders in their initial state per test rather than sharing one mutable order across the suite.
8. Run preflight queries verifying relationships, states, and permissions.
9. Execute tests; each test uses transaction rollback or cleanup by ID/namespace.
10. Save the report with DB version, schema version, seed version, and run ID.
11. After the suite, verify cleanup and tear down the ephemeral database/schema.

A separate test can verify upgrading from a previous schema by loading an older snapshot/fixture, running new migrations, and validating data and constraints post-transformation. Normal business suites should use the latest migrated schema so individual tests are not responsible for structural updates.

## 17. Troubleshooting Common Database Preparation Issues

| Symptom | Possible Cause | How to Investigate |
| --- | --- | --- |
| Cannot connect to database | Wrong endpoint, DB not ready, firewall, or credentials | Check endpoint, health check, DNS, and permissions |
| Table or column does not exist | Migrations not run or applied to the wrong schema | Inspect migration history and schema namespace |
| Duplicate key during seeding | Repeated seed run or stale data not reset | Check seed idempotency and cleanup |
| Foreign key violation | Missing parent record or wrong seed order | Load data following the dependency graph |
| Migration checksum mismatch | Migration file modified after being applied | Halt pipeline and follow migration policy; do not edit history arbitrarily |
| Test passes locally but fails in CI | Engine/version, collation, timezone, or seed mismatch | Compare manifests and configurations between both environments |
| Parallel tests overwrite data | Shared ID/schema/tenant | Create per-worker namespaces or dedicated databases |
| Data remains after rollback | Side effects executed on a different connection/transaction | Identify transaction boundaries and apply dedicated cleanup |
| Migration hangs or waits for lock | Another worker is migrating or a transaction holds a lock | Check migration locks, sessions, and job ordering |
| Test fails due to permissions | Runtime role lacks grants or wrong role used | Verify roles match the test's intended scope |

When a migration fails, do not blindly re-run it against a database that may be partially altered. First check migration state, engine and tool transaction behavior, DDL logs, and recovery options. For ephemeral databases, destroying and recreating may be safe if no forensic data is needed; for shared environments, follow approved recovery procedures.

## 18. Pre-Test Checklist

Before running a database-backed suite, confirm:

- [ ] Database is provisioned in the right environment with an appropriate dedicated namespace.
- [ ] Engine/version, image digest, and key configurations are recorded.
- [ ] Schema is built from the authoritative source, not manual steps.
- [ ] Migrations ran in order with valid versions and checksums.
- [ ] Fresh creation from an empty DB and upgrades from baselines are tested when needed.
- [ ] Required constraints, indexes, triggers, views, sequences, and extensions exist.
- [ ] Seed/reference data matches the expected version and can be reloaded.
- [ ] Fixtures use stable IDs or dedicated namespaces with valid data relationships.
- [ ] Sensitive data is not copied or stored outside policy.
- [ ] Runtime role has least-privilege access; migration role is separated where appropriate.
- [ ] Transaction rollback, cleanup, or reset strategy is defined.
- [ ] Parallel runs do not share mutable data or reset each other.
- [ ] Preflight confirms the DB is genuinely ready before tests start.
- [ ] Report records run ID, schema version, migration, and seed version.
- [ ] Cleanup is verified and temporary resources are reclaimed after the run.

Preparing schemas, migrations, and data through a versioned workflow ensures tests start from a deterministic state. When databases are built from the same migration source, reproducible seeds and fixtures, isolated data, preflight checks, and metadata captured alongside reports, teams can distinguish environment failures from application defects, run tests in parallel more safely, and reproduce results in CI/CD.
