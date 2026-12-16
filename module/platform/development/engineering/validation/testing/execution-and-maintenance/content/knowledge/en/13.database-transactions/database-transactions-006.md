# Keeping Test Databases Compatible with Target Databases

Test databases must reflect the characteristics that influence the behavior of the target database. If the application runs on PostgreSQL in deployment while tests only run against a different database with a different SQL dialect, data types, collation, or transaction semantics, many bugs will never appear in CI and only surface upon deployment.

Maintaining compatibility does not mean cloning the production database verbatim. The goal is creating a test environment with the technical characteristics and data contracts needed to verify the application, while isolating data, restricting privileges, and controlling cost. Acceptable differences must be documented explicitly so readers understand what tests verified and what they did not.

This article covers how to determine the required level of compatibility, align engines and schemas, test SQL and transaction behavior, prepare representative data, control connection settings, permissions, and performance, and verify transition readiness from the test database to the target database.

## 1. What Is Database Compatibility in Testing?

The test database is the database used to run tests locally, in CI, or in a QA environment. The target database is the database the application will use in the environment being verified, such as staging or production.

Two databases are compatible when the characteristics affecting behaviors the application depends on remain consistent across the scope of the tests. Those characteristics may include:

- Database engine, version, and edition.
- SQL dialect, data types, and supported functions.
- Schema, migration revision, constraints, indexes, triggers, and stored procedures.
- Encoding, collation, timezone, and data comparison rules.
- Transaction isolation, locking, constraint timing, and sequence behavior.
- Extensions, plugins, drivers, and protocols.
- Roles, permissions, and authentication methods.
- Connection pools, timeouts, and operational parameters.
- Data volume, distribution, and relationships.
- Replication, read/write routing, and distributed features if used by the application.

Not every test needs to reproduce all of these characteristics. Unit tests can use fake repositories or in-memory databases to verify local logic. Integration tests verifying SQL, migrations, and transactions generally require the same engine or a proven compatible configuration.

### 1.1. Distinguishing Technical Compatibility from Production Equivalence

- **Technical compatibility:** the test database supports the statements, data types, constraints, and behaviors the application requires.
- **Configuration equivalence:** key parameters such as collation, timezone, isolation level, extensions, and roles are configured to match the target database.
- **Data equivalence:** test data has sufficiently representative shapes, relationships, and distributions for the scenarios under verification.
- **Operational equivalence:** the test environment reproduces relevant operational characteristics such as connection pools, replication, or resource limits.
- **Performance equivalence:** load and data volume are sufficiently representative for measurements to be meaningfully comparable.

A database running the same engine with only a few dozen rows can be SQL-compatible without representing the target database's performance. Explicitly state which level of compatibility is being tested.

### 1.2. Choosing Compatibility Level by Test Goal

| Test Type | Typically Required Compatibility Level |
|---|---|
| Pure logic unit test | Can use objects/fakes; no real database needed if persistence isn't tested. |
| Repository integration test | Same engine and relevant SQL/schema features. |
| Migration test | Same major engine version, extensions, and pre-migration schema state. |
| Transaction/concurrency test | Same engine and relevant isolation/locking behavior. |
| Contract/API integration test | Representative schema, constraints, and data; compatible engine. |
| Performance/load test | Configuration, data, and resources close to the measurement target. |
| Release verification | Version and configuration combinations within the approved compatibility matrix. |

Do not use results from one test category to claim another category was verified. For example, repository tests passing on a compatible database do not automatically prove production performance meets requirements.

## 2. Identifying the Target Database and Contract to Preserve

Before standing up a test database, determine what the target database actually runs. Never guess the engine or version from a service name or an outdated local setup.

### 2.1. Gathering Information from Authoritative Sources

Information sources may include:

- Approved infrastructure-as-code and deployment configurations.
- Database service configuration or image references.
- Migration tools and migration history.
- Architecture documentation and compatibility policies.
- Application driver, connection pool, and datasource configurations.
- Deployment environment inventory reports or manifests.
- Authorized metadata queries against the target database.

For cloud-managed databases, engine versions may differ from self-hosted container images. Record both the product/engine version and the features or extensions supported by the provider.

Do not query production or alter production configurations just to set up tests. Use managed configuration sources or authorized read-only access.

### 2.2. Creating a Database Compatibility Manifest

A manifest identifies the exact combination under test:

~~~yaml
database_compatibility:
  target:
    engine: postgresql
    engine_version: "16.4"
    edition: "community"
    platform: "linux/amd64"

  test:
    engine: postgresql
    engine_version: "16.4"
    image_digest: "sha256:<verified-digest>"

  schema:
    migration_revision: "<migration-revision>"
    schema_revision: "schema-v13"
    extensions:
      - name: "pgcrypto"
        version: "<extension-version>"

  behavior:
    encoding: "UTF8"
    collation: "<target-collation>"
    timezone: "UTC"
    isolation_level: "READ COMMITTED"

  driver:
    name: "PostgreSQL JDBC"
    version: "<pinned-driver-version>"
~~~

Values inside angle brackets are placeholders. Real manifests must capture verified values from the target environment and test configuration.

### 2.3. Documenting Intentional Differences

If the test database uses a lighter configuration—for example, less RAM or no replication—document the differences and their impact scope. Never mislead reviewers into believing tests verified replication lag or production performance when the environment lacks those characteristics.

## 3. Aligning Database Engine and Version

The engine determines how the database parses SQL, executes transactions, handles data types, and manages indexes. Different engines can behave differently even when schemas look identical.

### 3.1. Prefer the Same Engine

If the application deploys on PostgreSQL, repository and migration integration tests should run on a compatible PostgreSQL instance. If the application deploys on SQL Server, testing SQL Server–dependent features on PostgreSQL or SQLite will not verify the same behavior.

A different engine can still help with unit tests or abstract logic checks. However, never use it as sole proof of SQL or transaction compatibility on the target engine.

### 3.2. Pin Specific Versions

Avoid floating tags like `latest` for test databases. Pick a verified version and record the image digest or actual service version.

~~~yaml
services:
  database:
    image: postgres:16.4@sha256:REPLACE_WITH_VERIFIED_DIGEST
    environment:
      POSTGRES_DB: app_test
      POSTGRES_USER: app_test_user
      POSTGRES_PASSWORD: <injected-test-secret>
~~~

The digest in the example is a placeholder and must be replaced with a verified value. Secrets should be injected via the runner's secure mechanism; never store real passwords in config files or repositories.

If the target database uses a managed service version with custom patches, record the engine version and vendor-published compatibility limits. Sharing a major version does not guarantee identical extensions or features.

### 3.3. Testing Upgrade Paths

Do not test the application solely against the newest database version. If engine upgrades are part of operations, test the supported steps:

1. Current database and current schema revision.
2. Target engine version.
3. Required migrations or upgrade operations.
4. Old and new application versions during compatibility windows.
5. Post-upgrade data and index verification.
6. Rollback or recovery capability per policy.

Engine upgrades and schema migrations are separate activities. Upgrading the engine does not automatically apply application migrations.

### 3.4. Checking Engine-Specific Extensions and Features

Applications may depend on extensions, plugins, stored procedures, full-text search, JSON operators, or custom data types. Record extension names and versions, check installation feasibility in the test environment, and verify critical behaviors.

If the target database uses an extension unavailable in the test image, select an appropriate image or test that dependency in a dedicated environment. Never swap in a fake function with different behavior and treat integration as verified.

## 4. Keeping Schema and Migrations Synchronized

The schema is the structural contract between the application and database. A test database running the right engine with an outdated schema will still yield wrong results.

### 4.1. Use Migrations as the Source of Truth

Use migration scripts managed in a repository or versioned artifact to construct the schema. Avoid editing test database schemas manually and forgetting to update migrations.

Record:

- Migration tool and version.
- Last applied revision.
- Migration checksums if supported by the tool.
- Corresponding schema revision or metadata.
- Migration outcome.
- Engine version and related extensions.

### 4.2. Testing from Prior Schema States

Migration tests should initialize a database at a supported prior revision, load representative data, and migrate up to the target revision. Creating an empty database from scratch alone misses failures when transforming existing data.

Cases to consider:

- Adding a nullable column then backfilling.
- Converting data types.
- Adding a unique constraint when legacy data may contain duplicates.
- Creating indexes on large tables.
- Altering foreign keys.
- Renaming or dropping columns.
- Moving data across tables.
- Changing defaults or generated columns.

### 4.3. Verifying Schema After Migration

Post-migration, verify:

- Tables, views, columns, and data types.
- Nullability, defaults, and generated expressions.
- Primary keys, unique constraints, and foreign keys.
- Indexes, partial indexes, and expression indexes.
- Triggers, functions, procedures, and sequences.
- Extensions and schema ownership.
- Required permissions and roles.

Do not rely solely on a migration command returning exit code 0. Add schema validation or metadata queries to compare against expectations.

### 4.4. Testing Backward Compatibility

During rollouts, old and new application versions may access the schema simultaneously for a window of time. For changes that are not immediately compatible, use the expand-and-contract strategy:

- Expand: add new structures while the old application can continue operating.
- Migrate: transform data and gradually shift the application to the new structure.
- Contract: remove old structures once no consumers depend on them.

Integration tests should cover the application/schema combinations actually supported during deployment.

## 5. SQL Dialect, Data Types, and Functions

Many parts of standard SQL are implemented differently across engines. A statement running on the test database is not guaranteed to behave identically on the target database if engines or versions differ.

### 5.1. Syntax and Function Differences

Common differences include:

- Row limiting: `LIMIT`, `TOP`, or `FETCH FIRST`.
- Upserts: `ON CONFLICT`, `MERGE`, or engine-specific syntax.
- Date/time functions and interval arithmetic.
- JSON operators and JSON path syntax.
- Identifier escaping and reserved keywords.
- Returning generated IDs.
- Pagination and locking clauses.
- Index and constraint syntax.

Using an ORM does not eliminate the importance of SQL dialect. ORMs generate dialect-specific SQL, and native queries remain engine-dependent.

### 5.2. Data Type Differences

Check the data types used by the application:

| Category | Questions to Verify |
|---|---|
| Numeric/decimal | Do precision, scale, and rounding match? |
| Timestamp | Is timezone stored? How are storage and comparison handled? |
| Boolean | Does mapping between application types and DB types match? |
| UUID | Are storage, indexing, and comparison compatible? |
| JSON/JSONB | Do operators, indexes, and serialization match? |
| Binary/LOB | Are size limits and streaming behavior suitable? |
| Text | Do encoding, length semantics, and collation match? |
| Enum | Are new/old values and application mappings aligned? |

For instance, a currency field requires proper precision/scale. If tests use floating point or decimals with different precision than the target, rounding bugs can go undetected.

### 5.3. Verifying Native Queries and ORM Mappings

Write integration tests for key queries:

- Joins and aggregations.
- Pagination and sorting.
- Upserts or bulk updates.
- JSON queries.
- Locking and optimistic versions.
- Stored procedures or functions.
- Queries relying on specific indexes or partitions.

Verify object mappings read back from the database, including nulls, decimals, timezones, enums, and binary fields. Do not check only that a query executes; verify the retrieved values are accurate.

## 6. Encoding, Collation, and Timezone

These settings often trigger subtle defects because simple ASCII data behaves similarly across environments, whereas real data contains Unicode characters, mixed casing, or cross-timezone timestamps.

### 6.1. Encoding

Verify the database, schema, and client connection use a supported encoding—typically UTF-8 in modern applications. Test accented Vietnamese characters, Unicode characters outside the Basic Multilingual Plane, and strings with combining diacritics if handled by the application.

Test both write and read paths. Data can be mangled or characters replaced at the client driver, database, or export/import layers.

### 6.2. Collation and Case Sensitivity

Collation affects string comparisons, sorting, and certain searches. Databases can differ on:

- Case sensitivity.
- Accent/diacritic sensitivity.
- Unicode sorting rules.
- Handling of whitespace or special characters.
- Unique constraint behavior on text columns.

Test accented characters, mixed casing, and lookalike strings if business logic relies on search or uniqueness. Never assume all databases share identical collation rules.

### 6.3. Timezones and Timestamps

Explicitly specify server, session, and application timezones. Distinguish timestamps representing absolute instants from timezone-naive timestamps.

Test scenarios including:

- Converting UTC to business timezones.
- Instants near midnight.
- Month/year rollovers.
- Daylight saving time transitions where applicable.
- Comparing timestamps with differing precisions.
- Saving and reading timestamps through the driver.

Prefer passing timestamps with explicit timezones or using a fixed clock in tests. Never let tests depend on the runner machine's default timezone.

## 7. Transactions, Isolation, and Locking

One of the riskiest differences between test and target databases lies in transaction handling. Single-threaded tests may pass while concurrent production workloads encounter lost updates, deadlocks, or dirty/non-repeatable reads.

### 7.1. Isolation Levels

Common isolation levels include:

- READ UNCOMMITTED.
- READ COMMITTED.
- REPEATABLE READ.
- SERIALIZABLE.

Engine implementations and prevented anomalies vary. Some engines do not support every level with identical semantics. Record actual transaction isolation levels and test the behaviors the application relies on.

### 7.2. Verifying Transaction Boundaries

Check:

- Do multiple operations share the same transaction?
- Do exceptions roll back all changes?
- Do any operations auto-commit?
- Are nested transactions implemented via savepoints or another mechanism?
- Where are transaction timeouts enforced?
- Can data be observed prior to commit?
- Does test cleanup roll back the right session?

Running each test case in an auto-rollback transaction is very fast, yet unsuitable for tests verifying real commits, cross-connection visibility, or asynchronous transactions.

### 7.3. Locking and Concurrency

Test contended paths:

- Two requests updating the same record.
- Two workers inserting records with the same unique key.
- One transaction reading and updating data modified by another transaction.
- A worker holding locks while another job needs the same resource.
- Deadlocks across multiple tables or reversed update orders.

Use genuinely separate connections to test concurrency. Running two threads sharing one transaction/session does not simulate two independent transactions.

### 7.4. Verifying Rollback and Cleanup

If tests rely on rollback for data isolation, ensure every operation executes inside the managed transaction. DDL, sequences, published messages, or actions on separate connections may not roll back as assumed.

Integration tests may require dedicated namespaces/databases or ID-based cleanup instead of relying solely on rollback.

## 8. Constraints, Sequences, Indexes, and Triggers

Schema details directly govern data integrity and application behavior.

### 8.1. Constraints

Confirm the target and test databases share all relevant constraints:

- NOT NULL.
- UNIQUE.
- PRIMARY KEY.
- FOREIGN KEY.
- CHECK.
- Exclusion or engine-specific constraints.

If the test database lacks a constraint, invalid data may pass tests yet fail against the target. Conversely, stricter constraints in test can cause false failures.

Check constraint evaluation timing as well—such as immediate vs. deferred where supported by the engine.

### 8.2. Sequences and Generated Identities

Engines allocate IDs differently. Check:

- When generated values are allocated and readable within a transaction.
- Whether sequences advance past rollbacks.
- How sequences are reset in fixtures.
- Whether generated keys return cleanly through drivers/ORMs.
- Whether bulk inserts preserve mapping order.

Do not assume contiguous IDs. Many databases advance sequences even when transactions roll back.

### 8.3. Indexes and Query Plans

Indexes can differ in type, operator class, partial predicates, and expressions. Verify key indexes exist and that the optimizer uses them on representative data.

Query plans depend on statistics, cardinality, and data distribution. An empty test database can choose a completely different plan than the target database. Never extrapolate production query performance from small datasets.

### 8.4. Triggers and Stored Procedures

If business logic depends on triggers or stored procedures, create them via migrations and test behavior on the same engine. Tests should verify side effects, execution order, and transaction semantics.

If a test environment disables triggers for speed, clearly mark that gap as unverified and cover that behavior in separate integration tests.

## 9. Permissions and Authentication

Testing as an admin account can hide permission bugs. Production applications usually run under restricted roles, so tests must verify the same privilege model.

### 9.1. Creating Functional Roles

Separate roles such as:

- Migration owner: authorized to alter schema.
- Application role: granted only privileges required by application operations.
- Read-only role: authorized only to read permitted tables or views.
- Test setup role: creates fixtures inside dedicated namespaces.
- Cleanup role: removes test-owned resources per policy.

Never run all business tests as the migration owner if the real application runs under an application role.

### 9.2. Verifying Least Privilege

Test operations including:

- Reading/writing required tables.
- Calling functions/procedures.
- Using sequences.
- Creating temporary tables if needed by the application.
- Accessing schemas or views.
- Being denied access to unauthorized resources.

Permissions on schemas, tables, sequences, and functions can be independent. Granting table privileges does not automatically grant sequence privileges.

### 9.3. Authentication and TLS

Align key authentication mechanisms such as passwords, certificates, IAM tokens, or integrated authentication. Credentials do not need to be shared between test and production; use dedicated credentials following equivalent mechanisms and policies.

If the target mandates TLS or certificate validation, integration tests should verify that configuration. Never disable TLS validation in tests and treat the result as equivalent.

## 10. Drivers, ORMs, and Connection Pools

The database server is not the only layer determining behavior. Drivers and data access libraries also impact type mapping, timeouts, retries, and transactions.

### 10.1. Pin Driver and ORM Versions

Record JDBC/ODBC/native driver and ORM versions. A driver upgrade can alter type mapping, authentication, TLS, or error handling.

Verify compatibility across:

- Database engine and driver.
- Driver and runtime.
- ORM and dialect.
- Migration tool and database.
- Connection pool and driver.

Avoid upgrading drivers simultaneously with engines and ORMs when isolating changes. Upgrade one layer at a time and run integration tests whenever possible.

### 10.2. Connection Pools

Pool configuration affects connection counts, timeouts, and recovery. Record:

- Maximum/minimum pool size.
- Connection acquisition timeout.
- Idle timeout and max lifetime.
- Validation queries or connection tests.
- Leak detection settings if enabled.
- Behavior during database restarts or failovers.

Test pool exhaustion, closed connections, and temporary database unavailability when operationally relevant. Never let tests share a mutable connection/session across threads if the driver does not support it.

### 10.3. Retries and Transactions

Retrying a read query may be safe in some cases; retrying a write transaction can produce duplicate side effects if the first attempt committed and the response was lost. Define retry policies by error class and operation idempotency.

Integration tests should exercise connection drops at relevant boundaries and verify the application neither creates duplicate records nor reports false success.

## 11. Test Data Representative of the Target Database

A compatible schema paired with overly simplistic data can still miss bugs. Data shape affects constraints, query plans, pagination, locking, and memory usage.

### 11.1. Data to Represent

Consider:

- Records with complete relationships and foreign keys.
- Null values and optional fields.
- Long strings, Unicode, and special characters.
- Numeric values at precision/scale boundaries.
- Date/time values at timezone and calendar boundaries.
- Duplicate business keys where relevant.
- Active, inactive, and archived records.
- Skewed distributions and hot keys.
- Small and large tables.
- One-to-many relationships with varying cardinalities.

### 11.2. No Need to Copy Production Data Verbatim

Use synthetic data or policy-compliant sanitized data. Never bring personal data, credentials, or sensitive business records into test environments without proper justification and controls.

When realistic distributions are required, generate synthetic data matching target statistics and relationships. Document generation methods, seeds, revisions, and dataset limitations.

### 11.3. Volume and Performance Data

To test query performance, data must be large enough and distributed similarly to the target. Record row counts, cardinality, skew, index state, and statistics. A handful of rows cannot validate query performance on multi-million-row tables.

Separate functional integration tests from performance tests. Functional tests typically need small, stable datasets; performance tests need purpose-built datasets and resources.

## 12. Replication, Read/Write Routing, and Failover

Some applications read/write across multiple nodes or use replicas. When the target database uses such topology, testing only against a single primary instance leaves related behaviors uncovered.

### 12.1. Read Replicas and Replication Lag

If the application writes to a primary and reads from a replica, newly written data may not appear immediately due to replication lag. Tests must verify the read-after-write consistency policy the application expects.

Never add fixed sleeps to mask replication lag. Use deadline-bounded polling or proper synchronization, and capture replica state and lag on test failure.

### 12.2. Failover and Reconnect

If the target supports failover, verify:

- Clients detect closed connections.
- Pools evict broken connections.
- The application reconnects to the new primary.
- In-flight transactions are handled safely.
- Retries do not duplicate writes.
- Health/readiness checks reflect the updated state.

These tests require dedicated environments capable of simulating failover; never run disruptive failover tests against shared or production databases.

### 12.3. When the Test Environment Lacks Replication

State this limitation clearly in manifests and reports. Single-node results prove behavior only for that topology. Maintain a separate test suite for replication/failover when those features are operational requirements.

## 13. Using Dedicated Containers or Database Services for Integration Tests

Dedicated database environments give control over versions and data while reducing cross-pipeline collisions.

### 13.1. Ephemeral Databases

An ephemeral database is provisioned per test run or worker and destroyed afterward. This provides:

- Clean starting state.
- Isolation between tests.
- Pinned images and configuration.
- Run-scoped log and metadata collection.
- Ownership-based resource cleanup.

Startup cost can exceed shared databases. You can share one container per suite while still provisioning separate schemas/databases per worker if isolation holds.

### 13.2. Testcontainers and Container Orchestration

Libraries like Testcontainers can launch database images for integration tests with dynamic endpoints. Pin images, wait for readiness, run migrations/seeds, and record resolved image digests and configurations.

Do not check only that the container is running. Verify the database accepts connections, the schema is ready, and roles have required privileges.

### 13.3. Shared Databases

If you must use a shared database service, enforce:

- Dedicated namespaces/schemas per run or worker.
- Restricted roles and permissions.
- No full database resets between runs.
- Read-only or explicitly versioned seed data.
- Cleanup scoped by resource ID/namespace.
- Locks for genuinely shared operations.
- Monitoring for quotas, connections, and resource leaks.

A shared database must never be assumed to start in a clean default state.

## 14. Workflow for Verifying Compatibility Before and After Tests

A structured preflight catches mismatches before tests generate confusing failures.

### 14.1. Pre-Test Preflight

1. Confirm actual engine and version.
2. Confirm image digest or managed service identifier.
3. Verify required extensions and features.
4. Verify schema/migration revision.
5. Verify collation, encoding, and timezone.
6. Check isolation level and session settings.
7. Verify roles, permissions, and TLS.
8. Load and validate the seed dataset.
9. Confirm endpoint and driver.
10. Persist the manifest for the run.

If preflight fails, mark an environment/setup failure and block dependent tests. Do not log batches of product assertion failures when the database fails prerequisites.

### 14.2. During Tests

- Tag data with run ID, test ID, and namespace.
- Log connection metadata without secrets.
- Monitor transactions, lock waits, and deadlocks where appropriate.
- Capture query plans or statement metrics for performance tests.
- Record migration/seed revisions and correlation IDs.
- Retain logs before cleanup when tests fail.

### 14.3. After Tests

- Confirm rollback or cleanup completed.
- Verify no leaked transactions or connections remain.
- Log cleanup failures and remaining resources.
- Store test reports, database manifests, and relevant logs.
- Reconcile post-test data state when testing persistence.
- Clean up namespaces per retention and ownership rules.

## 15. Compatibility Testing Matrix

A matrix guides which combinations to verify and clarifies coverage.

Example:

| Scenario | Engine/Version | Schema | Config | Goal |
|---|---|---|---|---|
| Repository integration | Target engine, pinned version | Current revision | Target collation/timezone | SQL and mapping |
| Migration upgrade | Target engine | Previous -> current revision | Target extensions | Schema/data conversion |
| Transaction concurrency | Target engine | Current revision | Target isolation | Locks, deadlocks, rollback |
| Permission test | Target engine | Current revision | Application role | Least privilege |
| Upgrade compatibility | Supported source and target versions | Relevant revisions | Pinned driver/ORM | Transition compatibility |
| Performance test | Config close to target | Representative dataset | Appropriate pool and resources | Latency/throughput |
| Replication test | Matching topology | Current revision | Read/write routing | Lag and failover |

Not every combination needs to run on every pull request. Tier execution:

- Pull request: unit tests and fast integration tests on the standard configuration.
- Nightly: migration, concurrency, and additional version combinations.
- Release: compatibility matrix and configurations closely matching production.
- Performance schedule: dedicated datasets and resources.

Test selection policies should reflect change risk: migration edits trigger migration tests; driver updates trigger type-mapping and connection integration tests; query changes trigger query-plan checks on representative datasets.

## 16. Troubleshooting and Operations Checklist

### 16.1. Symptoms and Investigation Directions

| Symptom | Possible Cause | Evidence to Inspect |
|---|---|---|
| Tests pass locally but fail on target | Different engine, SQL dialect, or version. | Engine version, SQL logs, driver version. |
| Migration passes in test but fails on deploy | Different source schema or extensions. | Migration history, schema metadata, extension list. |
| Search/sort returns different results | Collation, encoding, or case sensitivity. | Database collation, charset, Unicode samples. |
| Date/time values shifted | Timezone or timestamp mapping. | Server/session timezone, driver mapping. |
| Transaction tests fail to reproduce bugs | Different isolation level or connection topology. | Transaction settings, connection IDs, lock traces. |
| Duplicate keys appear only in CI | Sequences, concurrency, or shared data. | Sequence state, worker namespaces, unique constraints. |
| Slow queries in production | Different dataset, statistics, or indexes. | Query plan, cardinality, statistics, resource metrics. |
| Permission errors after deployment | Tests used a more privileged role than the application role. | Role grants, schema/table/sequence permissions. |
| Read-after-write misses new data | Replica lag or routing. | Read/write endpoints, replication lag, consistency policy. |
| Connection errors after restart | Pool retains stale connections or flawed retry logic. | Pool metrics, driver logs, reconnect traces. |

### 16.2. Pre-Run Checklist

- [ ] Test engine and version are compatible with the target database.
- [ ] Image digest or managed service version is recorded.
- [ ] Required extensions and features are available.
- [ ] Schema is created from the right migration revision.
- [ ] Critical constraints, indexes, triggers, and sequences are verified.
- [ ] Encoding, collation, and timezone match requirements.
- [ ] Relevant isolation levels and transaction behaviors are checked.
- [ ] Driver, ORM, and migration tool versions are pinned.
- [ ] Roles and permissions match what the application requires.
- [ ] Seed data is versioned and sufficiently representative.
- [ ] Endpoints, TLS, and connection pools are explicitly configured.
- [ ] Test database is isolated per run/worker.

### 16.3. Post-Run Checklist

- [ ] Test report is linked to the database compatibility manifest.
- [ ] Run/test IDs and namespaces are recorded.
- [ ] Migration/seed/preflight results are preserved.
- [ ] Transactions and connections are closed or rolled back.
- [ ] Cleanup affects only test-owned resources.
- [ ] Logs and query evidence are redacted.
- [ ] Differences from the target database are documented.
- [ ] Tests not covering replication/performance are scoped accurately.
- [ ] Leftover resources are tracked and cleaned up per retention rules.

## Conclusion

Keeping test databases compatible with target databases requires simultaneously controlling engine/version, schema/migrations, SQL dialect, data types, collation, timezone, transaction semantics, access permissions, drivers, and data shapes. Running the same engine is an essential starting point for integration tests, yet insufficient if configuration or data diverges where the application depends on it.

A manifest documenting versions, schemas, extensions, configurations, and drivers makes every run traceable. Preflight checks, migration tests, transaction/concurrency tests, and representative datasets catch mismatches prior to deployment. When intentional differences are documented and dedicated tests cover unsimulated features, teams can accurately gauge result confidence and reduce defects that surface only upon moving to the target database.
