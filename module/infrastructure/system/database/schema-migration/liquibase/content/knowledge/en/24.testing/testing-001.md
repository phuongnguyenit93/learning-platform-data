# Designing Testing Layers for Migrations

A migration can pass syntax validation yet still fail when executed against a real database. For example, a changelog may be valid YAML while its SQL is incompatible with the target MySQL version; `CREATE INDEX` may succeed on an empty database but lock a production table for too long; a precondition may report success even though data has not been backfilled; or a rollback may fail to restore business state. Therefore, migration testing requires multiple layers, where each layer answers a distinct set of questions and provides evidence for the next.

This lesson belongs to the **Testing** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The scope of the module is to understand how to manage schema and data changes using Liquibase with changelogs, changesets, preconditions, checksums, and deployment history; and to practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

The focus of this lesson is designing a systematic testing strategy for changelogs and changesets: from static checks, structural checks, and integration tests on target DBMS engines, to data verification, rollback, application compatibility, performance, concurrency, and CI/CD automation.

After completing this lesson, you will be able to:

1. Distinguish migration testing layers and understand the evidence each layer provides.
2. Design tests for both fresh databases and databases upgrading from a previous version.
3. Use `validate`, `status`, and `update-sql` for their intended purpose without confusing them with execution testing.
4. Verify schemas, data, and `DATABASECHANGELOG` after a migration.
5. Test rollback, retry, preconditions, checksums, and mid-execution failure scenarios.
6. Select representative DBMS/versions, datasets, and test environments.
7. Organize isolated test databases, Spring Boot integration, and CI/CD quality gates.

## 1. Why Do Migrations Require Multiple Testing Layers?

A migration is a stateful change. Its outcome depends on many factors:

- The changelog and changeset content.
- The schema and data state prior to execution.
- The DBMS, server version, and JDBC driver.
- The privileges of the migration account.
- Transactions, implicit commits, and locks.
- Contexts, labels, `dbms` filters, and preconditions.
- Include order and previously deployed changesets.
- The running application and how it uses the schema.

A test that only calls `validate` cannot prove SQL will execute successfully. A test that only runs `update` on an empty database does not prove a production upgrade is safe. A passing rollback test does not prove that data generated during live operation will be preserved.

### 1.1. The Testing Layers Model

~~~mermaid
flowchart TD
    A[Changelog and migration changes] --> B[Static checks and review]
    B --> C[Liquibase validate / status / SQL preview]
    C --> D[Unit tests for custom logic]
    D --> E[Integration tests on real DBMS]
    E --> F[Upgrade and schema/data assertions]
    F --> G[Rollback, retry, and failure tests]
    G --> H[Application compatibility]
    H --> I[Performance, locking, security]
    I --> J[CI/CD release gate]
~~~

The layers do not necessarily run in a single pipeline or incur the same cost. Cheap checks should run frequently; resource-intensive integration tests can run per pull request, nightly, or before release. However, high-risk changes require testing against a real DBMS before approval.

## 2. Defining Test Objectives and Scope Before Writing Tests

You should not start by writing tests for every changeset using the exact same template. First, classify the migration:

| Change Type | Risks to Test |
|---|---|
| Add table/column | Data type, default, nullability, dependencies |
| Add constraint | Whether existing data satisfies the condition, locking, and validation |
| Create index | SQL dialect, build duration, locking, invalid indexes |
| Change datatype | Data loss, truncation, casting, and application compatibility |
| Data backfill | Row scope, idempotency, duration, consistency |
| Rename/drop column | Old/new application compatibility, dependencies, and rollback capability |
| View/function/procedure | SQL body, delimiter, dependencies, and runtime behavior |
| Permission/grant | Least privilege and application access capability |
| Vendor-specific DDL | DBMS version, transaction behavior, and executor |
| Baseline/legacy adoption | Actual schema, history, and ability to provision a fresh database |

From this classification, determine the required test layers. For example, adding a simple nullable column may not need intensive performance testing; changing a datatype on a table with hundreds of millions of rows requires testing data, locking, and execution duration on representative data.

### 2.1. Writing Testable Acceptance Criteria

A good criterion describes an observable state.

For example, instead of writing:

~~~text
Migration adds status successfully.
~~~

Define:

~~~text
- orders.status exists in schema app.
- Data type is varchar(24).
- Column is nullable as designed.
- No unexpected default value.
- Changeset has the exact ID/AUTHOR/FILENAME in DATABASECHANGELOG.
- Existing rows are backfilled according to the agreed mapping.
- The current application version can still read and write orders.
~~~

Criteria must match the DBMS and actual design. Checking only the column name is insufficient when type, nullability, default, or constraints matter.

## 3. Layer 1 — Static Checks and Code Review

The first layer checks issues detectable from the repository without executing the migration against a database.

Typical items include:

- YAML/XML/JSON/formatted SQL files have valid structure.
- Changeset files are included in the root changelog.
- Include paths exist.
- No remaining Git conflict markers.
- ID/author and logical paths follow conventions.
- Previously deployed changesets are not modified outside policy.
- `context`, `labels`, `dbms`, and `runInTransaction` are intentional.
- Rollback or a forward-fix plan is documented.
- No secrets are stored in changelogs.
- SQL is reviewed against the target DBMS.

### 3.1. Reviewing Dependencies

For example, a changeset creating an index that depends on the `status` column:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "ORD-501-add-status"
      author: "orders-team"
      changes:
        - addColumn:
            tableName: orders
            columns:
              - column:
                  name: status
                  type: varchar(24)

  - changeSet:
      id: "ORD-502-index-status"
      author: "orders-team"
      changes:
        - createIndex:
            tableName: orders
            indexName: idx_orders_status
            columns:
              - column:
                  name: status
~~~

Static review must confirm the changeset adding the column is loaded before the changeset creating the index. YAML can be valid even when dependency ordering is wrong.

### 3.2. Static Checks Do Not Prove SQL Will Run

A script can verify that IDs are unique, but it does not know whether a datatype is valid on Oracle. A YAML parser may succeed, yet SQL inside formatted SQL can still fail. Therefore, static checks are a screening layer, not final proof.

## 4. Layer 2 — Liquibase `validate`

The **validate** command checks a changelog against Liquibase-supported rules, such as structure, includes, identifiers, and relevant checksums.

Example:

~~~bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  validate
~~~

Run `validate` on pull requests and before releases. If a project uses multiple root changelogs, each deployed root needs a corresponding `validate` step.

### 4.1. What Can `validate` Detect?

- Structurally invalid changelogs.
- Unresolvable includes or file paths.
- Changeset identity issues under Liquibase rules.
- Checksum mismatches between deployed changesets and current content in checked scenarios.
- Certain invalid change type configurations or attributes.

The exact scope depends on the Liquibase version and how the project structures its changelogs.

### 4.2. What Does `validate` Not Check?

`validate` does not guarantee:

- That SQL executes successfully on the target DBMS.
- That the account has sufficient DDL privileges.
- That existing data satisfies new constraints.
- That the migration will not hold locks for too long.
- That rollback can restore data.
- That the application is compatible with the post-update schema.
- That custom SQL has correct business logic.

A changelog that passes `validate` still requires integration testing on a suitable database.

## 5. Layer 3 — `status` and `update-sql` Before Execution

**status --verbose** shows which changesets are still pending within the scope of the current changelog and filters.

~~~bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  status --verbose
~~~

**update-sql** generates the expected SQL for the update run:

~~~bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  update-sql
~~~

Both commands assist review but serve different roles:

| Command | Evidence |
|---|---|
| `status` | Which changesets are considered unapplied |
| `update-sql` | Which SQL is expected to execute |
| `update` | Real migration execution |

Do not treat `status` or `update-sql` as integration tests. They do not execute the intended DDL/DML and do not prove the database will accept the SQL.

### 5.1. Checking Filters

Pending results are affected by `context`, `labels`, `dbms`, and runtime configuration. CI must run with filters matching the deployment environment or explicitly record differences. If tests use a different context from production, they may miss changesets or select the wrong set of migrations.

## 6. Layer 4 — Unit Tests for Custom Logic

Standard Liquibase change types are usually best verified via integration tests on a DBMS. However, projects may contain custom logic such as:

- Custom Liquibase `Change` implementations.
- Custom preconditions.
- Java migrations or helpers.
- Sample data generation logic.
- Name/schema converters.
- Code that dynamically builds changelogs.

Pure logic can have unit tests to verify inputs/outputs and conditional branches.

For example, a function mapping legacy status values:

~~~java
String mapLegacyStatus(String oldValue) {
    if (oldValue == null) {
        return "UNKNOWN";
    }
    return switch (oldValue.trim().toUpperCase()) {
        case "A", "ACTIVE" -> "ACTIVE";
        case "I", "INACTIVE" -> "INACTIVE";
        default -> "UNKNOWN";
    };
}
~~~

Unit tests can verify `NULL`, lowercase, whitespace, and unrecognized values.

However, unit tests do not prove that an SQL `UPDATE` calls the function properly, that transactions are correct, or that database data is transformed properly. Integration tests are needed for the end-to-end path from migration to actual database results.

### 6.1. Do Not Mock the Database to Prove a Migration

Mocking JDBC or Liquibase can be useful for orchestration logic, but it does not test DBMS dialects, constraints, locks, implicit commits, or catalogs. Do not use mocks as the sole evidence for DDL/DML changesets.

## 7. Layer 5 — Integration Tests on a Real DBMS

This is the most important layer to confirm that a migration actually works. Tests must use a DBMS matching production or a version explicitly determined to be compatible.

Options include:

- A dedicated database container per CI job.
- Testcontainers in Java projects.
- Ephemeral databases provisioned by CI.
- Test instances created from a standardized image/version.
- Dedicated database schemas if isolation and cleanup are guaranteed.

Example using Testcontainers with PostgreSQL in Java:

~~~java
@Testcontainers
class LiquibaseMigrationIT {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16")
            .withDatabaseName("migration_test")
            .withUsername("test")
            .withPassword("test");

    @Test
    void migrationRunsAgainstPostgres() {
        // Create datasource from container JDBC URL.
        // Run Liquibase update using the project's changelog.
        // Query catalog and assert schema/data.
    }
}
~~~

This is an illustrative skeleton; dependencies, datasource setup, and the project's Liquibase invocation mechanism must be added. Avoid floating image tags in critical pipelines; pin the DBMS version and update intentionally.

### 7.1. Why Must You Use the Target DBMS?

DBMS engines differ in:

- DDL transactions and implicit commits.
- Data types, casts, and defaults.
- Indexes and constraints.
- SQL syntax, delimiters, and batching.
- Locking and online DDL.
- Sequences and identity columns.
- Stored procedures and functions.
- Driver metadata and executors.

A migration passing on H2 does not prove it will run on PostgreSQL, MySQL, Oracle, or SQL Server.

## 8. Two Mandatory Test Paths: Fresh Install and Upgrade Path

A changelog may create a fresh schema successfully yet fail to upgrade an older database; or an upgrade may succeed while an empty database cannot be provisioned due to a missing baseline.

Therefore, two test paths are required:

| Test Path | Starting State | Objective |
|---|---|---|
| **Fresh install** | Empty database | Run the entire changelog from the beginning |
| **Upgrade path** | Schema/data at a prior release version | Run new migrations from a realistic previous state |

### 8.1. Fresh Install

Procedure:

1. Create an empty database.
2. Confirm the correct database/schema.
3. Run `validate`.
4. Run `update-sql` for review.
5. Run `update`.
6. Verify the schema and reference data.
7. Verify `DATABASECHANGELOG`.
8. Start the application or run smoke tests if needed.

Fresh install catches missing baseline changesets, misordered includes, missing object dependencies, and missing required seed data.

### 8.2. Upgrade Path

Procedure:

1. Create the database from an old release artifact or equivalent fixture.
2. Load data representative of the old state.
3. Confirm the baseline history and schema.
4. Introduce the new changelog.
5. Run `status`/`update-sql`.
6. Run `update`.
7. Verify the schema, data, and application.
8. Compare against the target state contract.

Do not use a dev database manually modified across multiple branches as an upgrade fixture. Fixtures must have a known origin and version.

## 9. Layer 6 — Schema Assertions After Migration

After `update`, inspect the actual state via system catalogs or JDBC metadata. Do not rely solely on `DATABASECHANGELOG`.

PostgreSQL example verifying columns:

~~~sql
SELECT
    column_name,
    data_type,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'app'
  AND table_name = 'orders'
ORDER BY ordinal_position;
~~~

Verifying indexes:

~~~sql
SELECT
    schemaname,
    tablename,
    indexname,
    indexdef
FROM pg_catalog.pg_indexes
WHERE schemaname = 'app'
  AND tablename = 'orders';
~~~

Verifying constraints:

~~~sql
SELECT
    conname,
    contype,
    convalidated
FROM pg_catalog.pg_constraint
WHERE conrelid = 'app.orders'::regclass;
~~~

These are PostgreSQL queries; other DBMS engines have their own catalogs.

### 9.1. Checking All Required Attributes

For a new column, you may need to verify:

- Name and data type.
- Length/precision/scale.
- Nullable or `NOT NULL`.
- Default value.
- Collation or engine-specific attributes.
- Related constraints.

For an index, check its name, columns and column order, uniqueness, predicate, method, and validity state if the DBMS exposes it.

An assertion that only checks object existence is usually too weak.

## 10. Layer 7 — Data Assertions and Business Correctness

Data migrations require verifying **post-transformation content**, not just row counts.

Suppose we add a `status` column and backfill from `legacy_code`:

~~~sql
UPDATE orders
SET status = CASE
    WHEN legacy_code = 'A' THEN 'ACTIVE'
    WHEN legacy_code = 'I' THEN 'INACTIVE'
    ELSE 'UNKNOWN'
END
WHERE status IS NULL;
~~~

Assertions may include:

~~~sql
SELECT COUNT(*) AS missing_status
FROM orders
WHERE status IS NULL;
~~~

~~~sql
SELECT legacy_code, status, COUNT(*) AS row_count
FROM orders
GROUP BY legacy_code, status
ORDER BY legacy_code, status;
~~~

You must verify:

- No unexpected `NULL` values remain.
- Value mappings are accurate.
- Before/after total row counts make sense.
- No rows were duplicated or lost.
- Foreign keys and uniqueness remain satisfied.
- Data exceptions are handled according to the agreed policy.

### 10.1. Fixtures Must Cover Edge Cases

Test data should include:

- `NULL` values.
- Empty strings and whitespace.
- Uppercase/lowercase variants.
- Valid and invalid legacy values.
- Boundary min/max values for the datatype.
- Data with foreign key relationships.
- Duplicate records testing uniqueness rules.
- Data large enough to expose performance issues.

Sensitive production data does not need to enter CI. Use synthetic fixtures or policy-compliant anonymized copies.

## 11. Layer 8 — Testing Preconditions

Preconditions define requirements that must hold before a changeset runs. They should be tested for both passing and failing cases.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "ORD-601-add-status"
      author: "orders-team"
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            schemaName: app
            tableName: orders
        - not:
            - columnExists:
                schemaName: app
                tableName: orders
                columnName: status
      changes:
        - addColumn:
            schemaName: app
            tableName: orders
            columns:
              - column:
                  name: status
                  type: varchar(24)
~~~

Test scenarios:

| Initial State | Expected Behavior |
|---|---|
| Table exists, column missing | Changeset is allowed to execute |
| Table does not exist | `HALT` as configured |
| Column already exists but history not recorded | `HALT` to investigate state drift |
| User lacks metadata read privilege | Condition error handled properly |
| Schema differs from default schema | Checks the explicitly specified schema |

### 11.1. `MARK_RAN` Requires Specific Assertions

If using **onFail:MARK_RAN**, tests must confirm exactly what caused the changeset to be marked without executing. Do not treat `MARK_RAN` as equivalent to `EXECUTED`.

A test can verify both `EXECTYPE` and the schema simultaneously. If history records `MARK_RAN` while the object is not in the required state, the test must fail.

### 11.2. Preconditions Do Not Eliminate Race Conditions

Preconditions check state at evaluation time. Another process can alter the schema afterward. If multiple DDL actors can touch the database, you must control concurrency and privileges rather than relying solely on preconditions.

## 12. Layer 9 — Testing Changeset Identity and Checksums

Liquibase typically identifies a changeset by the tuple `ID`, `AUTHOR`, and `FILENAME`/`logicalFilePath`. Once deployed, changeset content is tracked via checksums.

Tests should detect:

- Duplicate IDs or unintended ID changes.
- Renamed `filename`/`logicalFilePath` causing identity changes.
- Modifications to previously deployed changeset content.
- Checksum mismatches.
- Changesets included twice.
- Older release changelogs no longer being loaded.

Example history query:

~~~sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    MD5SUM,
    EXECTYPE,
    DATEEXECUTED
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
~~~

Metadata table/column names must be verified against the specific version and configuration.

### 12.1. Do Not Use `clear-checksums` Just to Make Tests Green

If a checksum mismatch occurs, the test must surface the error. Do not automatically run `clear-checksums` or edit the history table to pass CI. Identify the deployed artifact, changeset content, and actual schema; released changes normally require a new changeset.

## 13. Layer 10 — Testing Idempotency and Repeated Updates

For ordinary changesets already recorded, running `update` a second time should generally not re-execute completed changes.

Scenario:

~~~text
1. Database at baseline S0.
2. Run update -> S1.
3. Run update a second time -> S1 remains stable.
4. Compare schema/data and history before/after the second run.
~~~

Expectations:

- No duplicate tables/columns/indexes.
- No repeated data side effects.
- No unintended changesets re-executed.
- `runAlways`/`runOnChange` changesets are explicitly identified.

### 13.1. Non-Idempotent SQL

Example:

~~~sql
UPDATE account_balance
SET amount = amount + 100;
~~~

If executed twice, balances increase by 200. Therefore, repeated-update tests must catch changesets configured with `runAlways`/`runOnChange` or SQL logic that causes unintended repeated data mutations.

Idempotency does not appear automatically just because Liquibase has `DATABASECHANGELOG`. Scripts outside Liquibase, manual retries, or identity changes can trigger re-execution scenarios.

## 14. Layer 11 — Testing Rollback and Re-Update

Rollback needs to be tested as an independent flow:

~~~text
S0 --update--> S1 --rollback--> S0' --update--> S1'
~~~

Verify at each state:

| Stage | Schema | Data | History |
|---|---|---|---|
| S0 | Baseline | Original fixture | Baseline recorded |
| S1 | Migration applied | Transformed data | Changeset recorded |
| S0' | Returned to baseline per contract | Data preserved/restored per design | Rolled-back changeset handled per Liquibase |
| S1' | State after re-update | Correct business outcome | Changeset re-recorded |

Not every changeset can be rolled back automatically. Custom SQL, data migrations, or destructive DDL may require manual rollback, snapshots, or forward fixes.

### 14.1. Preview Rollback Before Running

Depending on version and scope, use an appropriate rollback SQL preview such as `rollback-sql` or `rollback-count-sql`. Review the SQL before executing it on a test database.

**Do not use `update-testing-rollback` in production.** This command runs a real rollback phase and can destroy data.

### 14.2. A Successful Rollback Does Not Prove Data Is Preserved

For example, a `DROP TABLE` rollback may succeed cleanly while deleting all data written by the application after the update. Tests must verify data and business invariants, not just the exit code.

## 15. Layer 12 — Controlled Failure Injection and Recovery Testing

Migrations should be tested against controlled failures on disposable databases:

- Missing `CREATE`/`ALTER` privileges.
- Table or column already exists.
- Data violates a constraint.
- Invalid SQL syntax.
- Timeout or lock timeout.
- Connection loss during execution.
- Interrupted non-transactional changeset.
- DDL implicit commit leaving partial state.

Example changeset attempting to create the same table twice to simulate an error:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "TEST-001-duplicate-table"
      author: "test-team"
      changes:
        - createTable:
            tableName: retry_probe
            columns:
              - column:
                  name: id
                  type: bigint
        - createTable:
            tableName: retry_probe
            columns:
              - column:
                  name: id
                  type: bigint
~~~

Run only on authorized test databases. Outcomes vary depending on the DBMS and transaction behavior.

### 15.1. Inspect the Schema After a Failed Command

Never assume the database remained unchanged simply because Liquibase returned an error. On DBMS engines with implicit commits, partial DDL may already be persisted. After a failure, inspect:

1. Schema catalog.
2. Affected data.
3. `DATABASECHANGELOG`.
4. `DATABASECHANGELOGLOCK`.
5. SQL/driver logs.
6. Transaction boundaries and `runInTransaction`.

Retry only after determining the actual state and establishing a reconciliation plan.

## 16. Layer 13 — Testing Application Compatibility

Migrations often happen while the application must remain operational. A new schema can be structurally valid yet break the older application version.

For example, adding a `NOT NULL` column without a default to a table where the old application performs inserts will cause that application version to fail.

Compatibility testing must consider:

- The application version before the migration.
- The application version after the migration.
- Rolling deployment instances running concurrently.
- How the new column is read and written.
- `NULL`/default handling during the transition period.
- Views or procedures the application depends on.
- Compatibility of application rollback with the database.

### 16.1. Expand–Migrate–Contract

A commonly used strategy:

1. **Expand:** add new structures in a backward-compatible way.
2. **Deploy compatible app:** application can read/write both old and new structures.
3. **Migrate:** backfill data and verify.
4. **Switch:** cut the application over to the new structure.
5. **Contract:** drop old structures once no dependent instances remain.

Test each phase with its corresponding application version. Do not test only the final state where every instance has already been upgraded.

## 17. Layer 14 — Performance and Lock Duration Testing

A migration can run cleanly on a small database yet cause downtime on production data.

Changes requiring scrutiny:

- `ALTER TABLE` on large tables.
- Index creation.
- Backfilling millions of rows.
- Adding constraints that require scanning existing data.
- Table rebuilds or datatype conversions.
- Updating many rows in a single long transaction.

Metrics to collect:

- Total migration duration.
- Lock hold duration and lock wait time.
- Rows read/written.
- WAL/redo or transaction log growth.
- CPU, memory, and I/O.
- Replication lag.
- Duration for which application queries are blocked.
- Index/table storage size before and after.

### 17.1. Test Data Must Be Representative

If production has 100 million rows, testing with 100 rows cannot prove acceptable runtime or lock behavior. Use synthetic datasets with near-production scale/distribution or sanitized copies.

Full performance testing is not needed for every minor change; select based on risk level and object scale.

## 18. Layer 15 — Testing Concurrency and Liquibase Locking

Multiple pipelines may attempt to run Liquibase against the same database concurrently. **DATABASECHANGELOGLOCK** coordinates Liquibase processes, but it does not solve all DDL conflicts.

Scenarios to test:

- Two Liquibase processes running `update` concurrently.
- One process holding the lock while another waits or fails as configured.
- A process interrupted mid-run.
- Stale lock remaining after an incident.
- A DBA or application running DDL outside Liquibase.

Expectations to verify:

- Only one process performs migrations at a time under the locking mechanism.
- Other processes do not overlap uncontrollably.
- After a failure, schema and history are investigated.
- Locks are never manually released while an active process is still running.

### 18.1. Liquibase Lock Differs from DBMS Locks

`DATABASECHANGELOGLOCK` coordinates Liquibase. The DBMS also maintains its own table locks, metadata locks, schema locks, and transaction locks. Testing the Liquibase lock does not prove a migration will not block application queries.

## 19. Layer 16 — Privilege and Security Testing

Migration accounts typically hold broader DDL privileges than application accounts. Test that:

- The migration user has sufficient privileges for the changesets being executed.
- The application user has only the required runtime privileges.
- No secrets are written into changelogs or logs.
- DBA privileges are not granted just to make tests pass.
- Created objects have the correct owner and grants.
- Stored procedures/functions execute under the expected security context.
- Pipelines never accidentally use production credentials during testing.

### 19.1. Testing with Least Privilege

A test running solely as superuser can hide privilege errors on the actual migration account. Include tests using a role equivalent to the deployment environment, separating permission tests from SQL logic tests where needed.

## 20. Testing Across Multiple DBMS Engines and Versions

If a module supports multiple DBMS engines, define an official matrix. For example:

| DBMS | Test Version | What to Verify |
|---|---|---|
| PostgreSQL | Production version and next upgrade target | DDL transactions, concurrent indexes, JSON/sequences |
| MySQL | Supported versions | Implicit commits, datatypes, online DDL |
| MariaDB | Supported versions | DDL behavior and dialect |
| Oracle | Supported versions | DDL implicit commits, PL/SQL, and sequences |
| SQL Server | Supported versions | Batches, transactions, datatypes, and indexes |
| SQLite/H2 | Only if genuinely supported targets | Schema limitations and differences from production |

You do not need to test every version on the market. Pick supported versions, the currently operated version, and the target version of upcoming upgrade plans.

### 20.1. Driver Testing Matters Too

Liquibase can generate different SQL depending on the DBMS and change type. The JDBC driver affects metadata inspection and execution. When upgrading a driver, re-run the integration suite for sensitive migrations.

## 21. Testing Formatted SQL and `sqlFile`

For SQL changelogs or `sqlFile`, check:

- File encoding.
- Relative paths.
- `splitStatements`.
- `endDelimiter`.
- `stripComments`.
- Whether SQL comments contain Liquibase directives.
- Whether stored procedure/function bodies require custom delimiters.
- Whether the executor handles batches properly.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "PROC-101-create-refresh-procedure"
      author: "data-team"
      changes:
        - sqlFile:
            path: sql/create_refresh_procedure.sql
            relativeToChangelogFile: true
            splitStatements: false
            stripComments: false
~~~

Specific settings must match the SQL file and DBMS. Tests must run with the intended executor/driver; file existence and YAML validation do not prove a procedure is created successfully.

## 22. Testing Checksums and Changelog Immutability

Deployed changesets should be treated as immutable. CI tests can detect edits to old files per policy:

- Diff changesets in the pull request against the base branch.
- Identify changesets already released or present in environment history.
- Fail when deployed content is modified, barring approved exceptions.
- Check `ID`, `author`, and `filename`/`logicalFilePath`.
- Never automatically run `clear-checksums` to bypass mismatches.

If an older changeset needs a schema adjustment, typically create a new changeset. Integration tests against databases with real history catch checksum mismatches that empty-database tests miss.

## 23. Testing Re-Runnable Data Migrations

Data migrations need particular focus on **idempotency** and resumability after failure.

Example batched backfill with a marker condition:

~~~sql
UPDATE orders
SET status = CASE
    WHEN legacy_status = 'A' THEN 'ACTIVE'
    WHEN legacy_status = 'I' THEN 'INACTIVE'
    ELSE 'UNKNOWN'
END
WHERE status IS NULL;
~~~

Tests must verify:

- The first run updates the intended set of rows.
- A subsequent run does not unexpectedly alter already completed rows.
- `NULL`/legacy values are mapped properly.
- New data arriving during migration is handled.
- Execution can resume after a batch failure.
- Processed row counts and exceptions are recorded.

If a migration uses a stored procedure or external job, test both its interaction with Liquibase and the operational mechanics of that job.

## 24. Testing Baselines and Multi-Version Upgrades

Long-lived applications may need to support upgrades from multiple older releases, not just the immediately preceding one.

Example:

~~~text
v1.0 -> v1.1 -> v1.2 -> current
v1.1 -> v1.2 -> current
v1.2 -> current
empty -> current
~~~

Select officially supported upgrade paths. You can use database fixtures or snapshots generated from each release.

Verify:

- Initial history.
- Baseline schema/data.
- Pending changeset set.
- `update` result.
- Application compatibility.
- Rollback or forward fix according to policy.
- Ability to recreate the database from the changelog.

Do not rely solely on a dev database that has run every changeset over time without knowing which release it originated from.

## 25. Integrating with Spring Boot

When Spring Boot enables Liquibase auto-configuration, migrations can run during startup. Tests must confirm:

- Spring Boot loads the correct changelog path.
- Both the application datasource and Liquibase datasource point to the intended database.
- `context`/`labels` are correct.
- Liquibase runs before schema-dependent components initialize.
- Startup fails cleanly when a migration errors.
- Multiple application instances do not cause uncontrolled overlapping migrations.
- Migration and runtime accounts have appropriate privileges.

Example configuration:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/orders_test
    username: app_runtime
    password: "<inject-at-runtime>"
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    user: migration_user
    password: "<inject-at-runtime>"
~~~

This is an illustrative configuration; using a separate datasource for Liquibase and passing credentials must follow your Spring Boot version, Liquibase version, and project security policy.

### 25.1. Spring Boot Integration Tests

A test can boot the application context against a database container, then verify:

- Liquibase applied the expected changesets.
- Repositories/JPA can query the schema.
- Queries and mappings succeed without errors.
- Endpoints/services work with the new structure.

Do not merely assert that the application context starts up; exercise at least one representative data-access path.

## 26. Organizing CI/CD by Cost and Risk

A pipeline can be divided into tiers:

| Stage | Checks | Recommended Frequency |
|---|---|---|
| Fast pull request | Static checks, `validate`, identity, review | Every PR |
| Integration pull request | Fresh install and upgrade path on primary DBMS | Every PR with migrations |
| Nightly | DBMS/version matrix, rollback, failure injection | Daily or scheduled |
| Release candidate | Performance, locking, data migration on representative data | Before release |
| Production rollout | Preflight, `update-sql` review, deployment verification | Every release |

Not every project requires all stages, but every migration needs at least one execution test layer on the target DBMS before production deployment.

### 26.1. Isolated Database per Job

Each CI job should have its own isolated database/schema to avoid:

- Another job having pre-created objects.
- One job's rollback destroying another job's data.
- Unintentional sharing of `DATABASECHANGELOG`.
- Order-dependent test runs.
- Non-reproducible results.

If using separate schemas instead of separate databases, verify that DBMS and Liquibase metadata/locks are also properly isolated. Do not simply change the default schema while letting two jobs share `DATABASECHANGELOGLOCK`.

## 27. Retaining Test Evidence

Migration test results must be traceable.

Store:

- Commit hash or changelog artifact.
- Liquibase version.
- DBMS/version.
- JDBC driver.
- Database fixture/baseline version.
- `context`, `labels`, and filters.
- `validate`/`status`/`update-sql` outputs.
- `update`/`rollback` logs.
- Schema assertions and data assertions.
- `DATABASECHANGELOG` identities, `EXECTYPE`, and deployment metadata if applicable.
- Migration duration, lock waits, and related metrics.
- Pass/Fail verdict and issues requiring action.

Never store passwords, tokens, or personal data in logs. If logs contain internal hostnames or sensitive schema names, enforce appropriate access controls and retention policies.

## 28. Classifying Test Failures and Troubleshooting

| Failure Category | Examples | Investigation Direction |
|---|---|---|
| Structural | Invalid YAML, missing include | Static checks / `validate` |
| Identity/history | Checksum mismatch, duplicate changeset | ID/author/path and `DATABASECHANGELOG` |
| Dialect | Invalid SQL on Oracle/MySQL | DBMS/version/driver |
| Permission | User lacks `ALTER` privilege | Roles and grants |
| Data | `NOT NULL`/unique failure | Fixtures, preconditions, backfill |
| Transaction | Partial DDL after failure | DBMS behavior, `runInTransaction` |
| Dependency | Index before column | Include order and object graph |
| Locking | Migration waits too long | DBMS locks, concurrency, query workload |
| Rollback | Cannot revert SQL/data | Custom rollback, forward fix, backup |
| Application | ORM/query fails after migration | Compatibility and integration tests |
| CI isolation | Test depends on another job | Dedicated database and cleanup |
| Configuration | Wrong URL/schema/filter | Connection identity and runtime config |

When a test fails, preserve logs and database state for investigation. Do not automatically reset the database or clear history before identifying the root cause, especially when a test simulates a mid-run failure.

## 29. End-to-End Testing Example for Adding a Column

Illustrative changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "ORD-701-add-status"
      author: "orders-team"
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            schemaName: app
            tableName: orders
        - not:
            - columnExists:
                schemaName: app
                tableName: orders
                columnName: status
      changes:
        - addColumn:
            schemaName: app
            tableName: orders
            columns:
              - column:
                  name: status
                  type: varchar(24)
      rollback:
        - dropColumn:
            schemaName: app
            tableName: orders
            columnName: status
~~~

### 29.1. Testing on an Empty Database

If an empty database lacks the `orders` table, the precondition will `HALT`. This is expected if the changelog is intended solely for upgrading from a baseline. If fresh install is required, run the full baseline first.

### 29.2. Testing on a Baseline Database

- Create the `orders` table matching the prior release.
- Load old data.
- Run `validate` and `status`.
- Run `update-sql`.
- Run `update`.
- Verify `status` exists with the right type.
- Verify existing data is preserved.
- Verify `DATABASECHANGELOG` records the right changeset.

### 29.3. Testing Precondition Failure

Create a fixture where the `status` column already exists while the changeset is not yet recorded. Expect `HALT`, not automatic `MARK_RAN`. Investigate why schema and history drifted.

### 29.4. Testing Rollback and Re-Update

On a disposable database:

- Review `rollback-sql`.
- Roll back the changeset.
- Verify the `status` column no longer exists.
- Run `update` again.
- Verify the column and history return to the expected state.

If the column has received data that must be retained, a `dropColumn` rollback can destroy data; the test must confirm this fixture is only used for schema testing.

## 30. Example Data Migration Test with Assertions

Suppose the `legacy_state` column holds `A`/`I`/`U` and the migration populates `status`:

~~~sql
UPDATE customer
SET status = CASE
    WHEN legacy_state = 'A' THEN 'ACTIVE'
    WHEN legacy_state = 'I' THEN 'INACTIVE'
    WHEN legacy_state = 'U' THEN 'UNKNOWN'
    ELSE 'UNKNOWN'
END
WHERE status IS NULL;
~~~

Test fixture:

| id | legacy_state | status before | expected status |
|---:|---|---|---|
| 1 | A | NULL | ACTIVE |
| 2 | I | NULL | INACTIVE |
| 3 | U | NULL | UNKNOWN |
| 4 | NULL | NULL | UNKNOWN |
| 5 | A | ACTIVE | ACTIVE |

Assertions:

~~~sql
SELECT COUNT(*) AS invalid_rows
FROM customer
WHERE status IS NULL
   OR status NOT IN ('ACTIVE', 'INACTIVE', 'UNKNOWN');
~~~

Expect `invalid_rows` to equal `0` if the contract requires every row to hold one of the three values.

Also verify row counts and specific mappings. If unrecognized legacy values exist, the test must reflect the handling policy rather than letting a default `CASE` branch silently mask anomalous data without reporting.

## 31. Common Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| Passing `validate` means SQL will run | `validate` does not execute migrations against a DBMS |
| Passing `update-sql` means `update` will pass | Preview does not check privileges, data, locks, or runtime |
| Testing on H2 suffices for PostgreSQL/MySQL | Dialects and transaction behaviors differ |
| Changeset in history means schema is still right | Drift can occur after deployment |
| Changeset rollback succeeds means data is safe | Rollback may delete newly generated data |
| Passing on an empty database means upgrade passes | Upgrade paths have different existing state/data |
| Mocking JDBC suffices to test Liquibase | Mocks do not test a real DBMS |
| Exit code 0 is enough | Schema/data assertions and history checks are required |
| Running `update` twice is always harmless | `runAlways`/`runOnChange` or non-idempotent SQL can cause side effects |
| `DATABASECHANGELOGLOCK` prevents all conflicts | It only coordinates Liquibase processes on the metadata DB |
| Preconditions guarantee no race conditions | State can change after evaluation |
| Small tests prove production performance | Dataset and workload are unrepresentative |
| `MARK_RAN` is equivalent to `EXECUTED` | The changeset may not have executed any SQL |
| `clear-checksums` is a way to fix migrations | It neither fixes the schema nor restores history |

## 32. Migration Test Strategy Design Checklist

- [ ] Migration types and risk levels classified.
- [ ] Testable acceptance criteria defined for schema and data.
- [ ] Static checks and code review run on every PR.
- [ ] Liquibase `validate` executed.
- [ ] `status` executed with environment-appropriate filters.
- [ ] `update-sql` reviewed before execution.
- [ ] Unit tests added for custom/precondition logic where appropriate.
- [ ] Integration tests use representative DBMS/versions.
- [ ] Fresh install tested from an empty database.
- [ ] Upgrade tested from baseline/prior releases.
- [ ] Fixtures include boundary cases and required relationships.
- [ ] Schema assertions verified after `update`.
- [ ] Data assertions and row count/mapping checks verified.
- [ ] `DATABASECHANGELOG` and identity/checksums verified.
- [ ] Preconditions tested for pass, fail, and `MARK_RAN` if used.
- [ ] Repeated updates and idempotency tested.
- [ ] Rollback/re-update tested on a disposable database.
- [ ] Failure injection performed for high-risk changes.
- [ ] DBMS transaction behavior and implicit commits verified.
- [ ] Application compatibility evaluated for rolling deployments.
- [ ] Performance/lock testing performed for large tables or heavy DDL.
- [ ] Concurrency testing performed when multiple pipelines can run migrations.
- [ ] Privilege testing performed using an account close to production.
- [ ] CI databases isolated per job/branch.
- [ ] Logs, artifacts, DBMS versions, and test results retained.
- [ ] Production never used to test rollbacks or failure injection.
- [ ] Forward-fix/backup plan prepared for irreversible changes.

**Conclusion:** Effective migration testing is a multi-layered system. Static checks and `validate` catch structural errors early; `status`/`update-sql` support identifying and reviewing changes; integration tests on a real DBMS confirm SQL execution; schema/data assertions confirm outcomes; and rollback, retry, compatibility, performance, and concurrency tests evaluate operational risks. Always test both fresh databases and upgrade paths from baselines, isolate databases per CI job, and retain evidence tied to specific artifacts and versions. When every layer has clear objectives and Pass/Fail criteria, teams can catch migration bugs prior to release and deploy Liquibase reliably across environments.
