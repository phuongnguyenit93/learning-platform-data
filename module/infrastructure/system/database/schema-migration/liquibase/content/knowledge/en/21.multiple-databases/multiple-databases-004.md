# Testing the Same Migration Across Each Supported DBMS

In the **Multiple Databases** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, a changelog can be designed for deployment across multiple database management systems (DBMSs), yet passing Liquibase syntax checks does not mean the migration behaves identically on every DBMS. Each engine has its own data types, identifier rules, DDL transaction semantics, table locking, metadata, indexes, sequences, collations, and SQL execution model. Therefore, you must test **the exact same migration intent on every DBMS and version within the support scope**.

The knowledge scope of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** service is mastering schema and data change management with Liquibase via changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson applies that full scope to testing the same migration across every supported DBMS.

The goal of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module is to manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. For multi-DBMS systems, those principles apply across the entire platform matrix: keeping changelogs reproducible, inspecting generated SQL, verifying actual structure and data, and catching semantic divergences between engines early.

This lesson guides you through building a test matrix, selecting real DBMSs for integration testing, designing portable changesets and dialect-specific branches, verifying upgrades/rollbacks, and feeding results into the release pipeline.

## 1. Same Migration Does Not Mean Identical SQL

Liquibase provides conceptual change types such as createTable, addColumn, addForeignKeyConstraint, createIndex, and modifyDataType. The tool translates these declarations into SQL tailored for the connected DBMS.

For example, one shared intent:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-001-create-payment-status"
      author: "team-db"
      changes:
        - createTable:
            schemaName: app
            tableName: payment_status
            columns:
              - column:
                  name: code
                  type: VARCHAR(24)
                  constraints:
                    primaryKey: true
                    primaryKeyName: pk_payment_status
                    nullable: false
              - column:
                  name: display_name
                  type: VARCHAR(100)
                  constraints:
                    nullable: false
~~~

Liquibase may generate different DDL for PostgreSQL, MySQL, SQL Server, or Oracle. Differences in quoting characters, physical data types, and constraint creation syntax are not necessarily bugs. What must stay consistent is the **expected semantics**:

- Table app.payment_status exists.
- code is the primary key, NOT NULL, and unique.
- display_name is NOT NULL.
- Column lengths and semantics satisfy the data contract.
- The application can read/write values as designed.

Do not aim for every DBMS to emit the identical SQL string. Aim for them to produce **equivalent schema and behavior under the defined contract**, aside from accepted and documented physical differences.

## 2. Explicitly Define Which DBMSs Are Actually Supported

Before writing tests, establish an official list of database engines and versions the product commits to support. For instance, a project may support specific versions of PostgreSQL, MySQL, SQL Server, and Oracle; exact version numbers must come from product policy and certified driver versions.

The matrix should record:

| Component | Information to Pin |
|---|---|
| DBMS | PostgreSQL, MySQL, MariaDB, SQL Server, Oracle, or another engine |
| Server version | Minimum version, deployed version, planned upgrade version |
| Edition/compatibility | Edition, compatibility level, or feature flags affecting DDL |
| JDBC driver | Driver name and version used in test/production |
| Liquibase | CLI/library version and extensions |
| Java/runtime | JDK version and Spring Boot version if migrations run inside the app |
| Encoding/collation | Charset, collation, timezone, and settings affecting data |
| Schema configuration | Catalog, default schema, search path, and migration account |

Do not claim “supports MySQL” if you have only tested one MySQL version locally. State explicitly which versions were tested and which fall outside the support commitment.

### Sample Matrix

| DBMS | Certified Version | How Tested |
|---|---|---|
| PostgreSQL | Per project support policy | Real container/database, exact driver version |
| MySQL | Per project support policy | Real engine with chosen SQL mode/collation |
| SQL Server | Per project support policy | Real engine, matching compatibility level |
| Oracle | Per project support policy | Real engine, equivalent schema/user and privileges |
| Other DBMS | Only when support is committed | Dedicated test suite and acceptance criteria |

This is a matrix template, not a statement that a project must support all of these DBMSs. If an engine is dropped from support, remove it from the official matrix through the release process; never let the test suite implicitly dictate the support scope.

## 3. Test on Real DBMSs, Not Just H2

H2 is useful for certain unit tests or rapid checks, yet it is not a complete substitute for PostgreSQL, MySQL, SQL Server, or Oracle. Even with syntax compatibility modes enabled, H2 does not reproduce the full behavior of target engines.

Common divergences include:

- Case folding and identifier quoting rules.
- Data types, numeric precision, timestamps, and timezones.
- Handling of NULLs, unique constraints, and collations.
- Identity columns, sequences, and auto-increment.
- Expression indexes, partial indexes, included columns, and online indexing.
- Transactional DDL, implicit commits, and rollbacks.
- Locks, timeouts, and transaction isolation levels.
- Catalog metadata, system view permissions, and schema placement.
- SQL functions, JSON operators, generated columns, and stored procedures.

Therefore, if production supports PostgreSQL and SQL Server, migration integration tests must run on **both PostgreSQL and SQL Server**. H2 tests can add speed for unit testing, but they never count as proof that DBMS-specific integration tests passed.

### Choosing Test Environments

Available options include:

1. **Database containers:** spin up ephemeral instances per job, ideal for CI and repeatable tests.
2. **Managed test databases:** use dedicated database services when an engine is inconvenient to containerize or requires production-like configuration.
3. **Shared database with isolated schemas:** only when safe reset procedures, namespaces, and permissions exist; avoid parallel tests overwriting each other.
4. **Database clones/restores:** needed for upgrade testing against legacy data with realistic structure and scale.

Each job should have an isolated database or schema and its own DATABASECHANGELOG history. Never let multiple DBMS jobs or test branches update the same shared database concurrently without coordination.

## 4. Test in Two Directions: Fresh Install and Upgrade Path

A migration may succeed on an empty database yet fail on a database containing existing data. Conversely, a legacy database might have been patched manually so a migration passes, whereas a brand-new database cannot be built cleanly from the changelog.

Hence, every significant change must be tested in at least two directions:

**Fresh install:**
- Empty database/schema.
- Run the master changelog from the beginning.
- Verify all required tables, columns, keys, indexes, views, sequences, and reference data.
- Start the application and run integration tests.

**Upgrade path:**
- Provision a database at an older release or restore a representative fixture.
- Load realistic data, including NULLs, boundary values, and relationships.
- Execute migrations from the older release to the new release in exact order.
- Verify data is preserved, converted accurately, and new constraints can be applied.
- Verify the new application version works with the migrated schema.

If the product supports upgrading from multiple legacy versions, define the committed upgrade paths. Do not test upgrades solely from the immediately preceding release if customers can jump from an older LTS release.

### Sample Upgrade Path Matrix

| DBMS | Fresh Install | Upgrade from Previous Release | Upgrade from Older LTS | Rollback/Forward Fix |
|---|---:|---:|---:|---:|
| PostgreSQL | Yes | Yes | Per support policy | Yes |
| MySQL | Yes | Yes | Per support policy | Yes |
| SQL Server | Yes | Yes | Per support policy | Yes |

Every “Yes” cell should map to an automated job/test with recorded artifacts, not merely a goal in documentation.

## 5. Distinguish Changelog Syntax Tests from DBMS Behavior Tests

Testing layers complement one another:

| Test Layer | What It Verifies | What It Does Not Prove |
|---|---|---|
| Parse/validate | Changelog is valid for Liquibase and config | Runtime SQL will succeed |
| Generated SQL | Intended statements produced for a specific DBMS | Existing data satisfies constraints |
| Integration migration | Liquibase executes cleanly on the real engine | Production performance will be acceptable |
| Schema assertion | Tables/columns/constraints/indexes have expected structure | All dependent applications are compatible |
| Data assertion | Backfills/seeds and data relationships are valid | No locking or performance impact |
| Application integration | ORM, repositories, transactions, and APIs work | High load or failover is safe |
| Upgrade/rollback | Version transitions and recovery paths tested | Every production incident is reversible |

A good pipeline does not collapse everything into a single “Liquibase update succeeded” check. Store results per DBMS, version, upgrade path, and test suite to know precisely what scope has been verified.

## 6. Portable Change Types vs. DBMS-Specific Changes

Prefer Liquibase change types supported across target DBMSs when semantics align. For example, createTable, addColumn, addForeignKeyConstraint, addUniqueConstraint, and createIndex allow the changelog to express intent independently of raw SQL syntax.

However, support levels and generated SQL must be checked per Liquibase/DBMS version. A change type might:
- Lack support for a specific attribute on one DBMS.
- Produce different physical data types.
- Have limitations on expressions or index options.
- Require extra preconditions or custom SQL.
- Be implemented with syntax that is not fully equivalent.

When a change cannot be expressed portably, use DBMS-specific changesets via the dbms attribute or dbms precondition.

Example of two branches with separate IDs:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-010-add-special-index-postgresql"
      author: "team-db"
      dbms: postgresql
      changes:
        - sql:
            sql: |
              CREATE INDEX CONCURRENTLY ix_customer_email_lower
              ON app.customer (lower(email))
      rollback:
        - sql:
            sql: |
              DROP INDEX CONCURRENTLY IF EXISTS app.ix_customer_email_lower

  - changeSet:
      id: "20261120-011-add-special-index-mysql"
      author: "team-db"
      dbms: mysql
      changes:
        - sql:
            sql: |
              CREATE INDEX ix_customer_email
              ON app.customer (email)
      rollback:
        - dropIndex:
            schemaName: app
            tableName: customer
            indexName: ix_customer_email
~~~

These two branches **only illustrate splitting SQL by DBMS**; they do not claim PostgreSQL's index on lower(email) and MySQL's standard email index share identical semantics. If the business requires case-insensitive lookup, design an appropriate MySQL solution (such as collation or a normalized column) and test to verify the shared contract. Do not treat the snippet above as a complete portable migration.

For custom SQL:
- Explicitly state the applicable dbms and version.
- Use distinct changeset IDs without ambiguous identities.
- Provide a matching rollback for the same DBMS.
- Check transaction/locking behavior of the SQL statement.
- Test on the real engine.
- Verify the other DBMS branches yield equivalent business outcomes.

## 7. Using dbms, Preconditions, Context, and Labels Properly

The changeset dbms attribute scopes a changeset to an engine:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-020-postgresql-extension"
      author: "team-db"
      dbms: postgresql
      changes:
        - sql:
            sql: CREATE EXTENSION IF NOT EXISTS pgcrypto
~~~

A dbms precondition can also verify the engine when appropriate:

~~~yaml
preConditions:
  - onFail: HALT
  - dbms:
      type: postgresql
~~~

Do not use preconditions as a way to “make non-portable SQL portable”. If a changeset contains PostgreSQL syntax without a DBMS filter, Liquibase may send that SQL to another engine and fail. Use dbms at the changeset level when the entire change belongs exclusively to that engine.

Contexts and labels address deployment groups or release scopes—they do not replace DBMS detection. For example:
- dbms: database engine type.
- context: execution purpose/environment such as test or demo.
- label: release group or feature tag.
- precondition: database state checks required prior to execution.

Filters must be configured identically across validate/status/update-sql/update. A changeset filtered out during a PostgreSQL run is not “handled”; it may still be pending on another database or when filters change.

## 8. DBMS Differences That Must Enter the Test Matrix

### 8.1. Data Types and Type Conversions

Logical types such as big integers, strings, decimals, booleans, dates/times, UUIDs, and JSON can map to different physical types.

For example:
- Boolean may be represented as BOOLEAN, BIT, or a numeric type depending on DBMS.
- UUID may be a native type or string/binary.
- Timestamps with/without timezone have different semantics.
- JSON may be JSON text, binary JSON, or another storage type.
- NUMBER/DECIMAL precision and scale must be explicitly defined.
- VARCHAR lengths may count characters or bytes depending on DBMS/configuration.

Tests must verify:
- Boundary values store and read back accurately.
- Timezone values do not shift unexpectedly.
- Precision/scale does not silently round or overflow.
- Unicode and collations behave properly.
- The JDBC driver returns the expected Java type.
- modifyDataType preserves existing data.

Never compare physical type names alone; verify the semantics the application depends on.

### 8.2. Identity, Sequences, and Auto-Increment

DBMSs differ in:
- Identity columns.
- Standalone sequences.
- Auto-increment columns.
- Retrieving generated keys via JDBC.
- Resynchronizing sequences after backfilling IDs.
- Caching behavior and next values after rollback.

Insert tests must verify not just row creation, but also generated IDs, uniqueness, how the application retrieves keys, and continued inserts after importing legacy data.

If a migration inserts explicit IDs, verify that sequences/identities are resynchronized so subsequent inserts do not collide. Sequence adjustment is DBMS-specific and requires dedicated tests.

### 8.3. Identifiers, Schemas, and Catalogs

Table/column names may differ in case folding and quoting. A name working on PostgreSQL may be interpreted differently on Oracle or SQL Server.

Verify:
- Reserved keywords.
- Quoted vs. unquoted identifiers.
- Maximum identifier length.
- Case folding.
- Default schema/catalog.
- Search path/default schema.
- Permissions to create objects in the schema.
- How Liquibase records FILENAME and where DATABASECHANGELOG resides.

Never use ambiguous table/column names or SQL keywords just because one DBMS permits them.

### 8.4. NULL, UNIQUE, CHECK, and Collation

The same unique constraint can treat multiple NULL values differently depending on the DBMS. String comparisons also depend on collation, accent sensitivity, and case sensitivity.

Tests should cover:
- Two NULL values in a unique column.
- Strings differing only by case.
- Strings with/without diacritics or Unicode characters.
- Duplicate values under business normalization rules.
- CHECK constraints with boundary values and NULL.
- Foreign keys referencing pre-existing data.

Never assume a unique constraint on email enforces lowercase uniqueness unless the DBMS/collation actually applies that rule.

### 8.5. Indexes and Queries

Indexes can differ in:
- Partial/filtered indexes.
- Functional/expression indexes.
- Included columns.
- Clustered vs. nonclustered storage.
- Online/concurrent creation.
- Predicates and sort directions.
- Compression, partitioning, or storage options.

Schema tests should verify index definitions and validity; query tests should inspect execution plans on representative data. Creating an index successfully does not prove it improves the workload or avoids excessive write locking.

### 8.6. Transactions and DDL

Some DDL runs inside a transaction on one DBMS yet triggers implicit commits or cannot roll back on another. Lock impact and execution duration also vary.

Verify:
- runInTransaction behavior.
- Whether DDL causes implicit commits.
- Whether statements are allowed inside a transaction block.
- Lock modes acquired and lock duration.
- Timeouts and retries.
- If a changeset fails mid-way, which objects remain.
- Whether DATABASECHANGELOG recorded the changeset.

Do not infer atomicity merely from Liquibase grouping changes into a changeset. Transaction semantics belong to the DBMS and executed SQL statements.

## 9. Designing Tests for a Specific Changeset

Example changeset adding an order status column:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-030-add-order-status"
      author: "team-db"
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: purchase_order
        - not:
            - columnExists:
                schemaName: app
                tableName: purchase_order
                columnName: status_code
      changes:
        - addColumn:
            schemaName: app
            tableName: purchase_order
            columns:
              - column:
                  name: status_code
                  type: VARCHAR(24)
      rollback:
        - dropColumn:
            schemaName: app
            tableName: purchase_order
            columnName: status_code
~~~

A thorough test on each DBMS does not stop at exit code 0 from update. Verify:

1. Table app.purchase_order exists before migration.
2. Column status_code is created with the expected logical type/length.
3. Nullability/default matches requirements.
4. Existing rows follow the defined policy.
5. Preconditions halt when the table is missing or the column already exists.
6. DATABASECHANGELOG records the exact ID/AUTHOR/FILENAME.
7. The application can read/write status_code.
8. Rollback on a test database produces the expected state.
9. Running update a second time does not re-execute normal changesets.
10. Outcomes are equivalent across every supported DBMS.

If DBMSs impose different limits, document explicit exceptions instead of skipping tests. For example, VARCHAR length caps or indexing wide columns may require distinct strategies.

## 10. Fresh Database and Upgrade Tests with Representative Data

### Fresh Database

- Create an empty database or schema per DBMS.
- Run the master changelog from the start.
- Verify every required object.
- Verify reference/seed data.
- Start the application.
- Run repository, transaction, API, and critical query tests.

### Upgrade Database

- Build the schema at an older release using historical changelogs.
- Load fixtures containing legacy data and edge cases.
- Run the new release's migrations.
- Verify backfills, constraints, indexes, and relationships.
- Start the new application and run functional tests.
- Verify historical data is neither lost nor semantically altered.

Fixtures should include:
- Empty tables and populated tables.
- NULLs, max-length strings, Unicode, and special characters.
- Numbers at precision/scale boundaries.
- Valid and orphaned foreign-key scenarios.
- Duplicate data affecting UNIQUE constraints.
- Dates/times across multiple timezones.
- JSON payloads or large objects if used by the application.
- Legacy/deprecated reference codes.

Do not share a single raw SQL fixture across all DBMSs if it uses engine-specific syntax or types. Use a shared logical fixture with per-engine loaders, ensuring equivalent business results.

## 11. Inspecting Generated SQL for Each DBMS

Before executing changes, run Liquibase inspection steps on each database:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

After review, execute:

~~~bash
liquibase update
liquibase history
~~~

Configure these commands with the exact changelog, JDBC URL, driver, schema, and parameters for each DBMS. Never use update-sql output from PostgreSQL to approve SQL for SQL Server or Oracle.

When reviewing generated SQL, inspect:
- Actual DDL syntax.
- Constraint/index names.
- Physical data types.
- Default expressions.
- Identifier quoting.
- Schema/catalog qualifiers.
- Transaction wrappers and delimiters.
- Custom SQL emitted by extensions or custom changes.
- Locking risk and operations on large tables.

Generated SQL is strong evidence for **intended statements**, but it does not prove permissions, data, locks, or runtime conditions will succeed. Execution on the real engine remains mandatory.

## 12. Organizing Changelogs for Multiple DBMSs

There are three common organizational patterns.

### Pattern A: One Portable Changelog

Use shared change types where Liquibase offers full support and equivalent semantics:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-040-create-audit-log"
      author: "team-db"
      changes:
        - createTable:
            schemaName: app
            tableName: audit_log
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: event_code
                  type: VARCHAR(50)
                  constraints:
                    nullable: false
~~~

Advantages:
- Minimal branching.
- Easy to read and review.
- Unified logical history.
- Lower risk of leaving one DBMS behind in a separate branch.

Conditions:
- Data types and change types must be supported.
- Generated SQL must be reviewed on every engine.
- Semantic differences must be handled or documented.

### Pattern B: Splitting Changesets by DBMS

Use when a DBMS requires specific SQL or features. Each dialect changeset has a dbms filter and its own ID. Subsequent portable changesets rely on a common logical state established by each branch.

Advantages:
- Leverages engine-specific capabilities.
- Avoids forcing custom SQL into unsuitable change types.

Risks:
- Branches can produce non-equivalent structures.
- A DBMS may miss a migration if filters are wrong.
- Rollbacks and history become more complex.
- Requires testing every branch and verifying the converged result.

### Pattern C: Master Changelog Including Platform Branches

A root changelog includes shared files and DBMS-specific files. Verify file paths, include ordering, identities, and filters. Never create two changesets with the same logical ID/AUTHOR/FILENAME whose content mutates by engine without a clear design.

Do not pick an organization solely from directory preferences. Choose based on the volume of physical differences, reusability, and reviewability.

## 13. Verifying DBMS Branches Do Not Execute by Mistake

Example of a PostgreSQL-only changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261120-050-postgresql-specific-change"
      author: "team-db"
      dbms: postgresql
      changes:
        - sql:
            sql: SELECT 1
~~~

In the test matrix:
- PostgreSQL must confirm the changeset is selected and executed as designed.
- MySQL, SQL Server, and Oracle must confirm the PostgreSQL changeset is skipped.
- Subsequent portable changes must succeed on all DBMSs.
- DATABASECHANGELOG on each engine must be inspected to see which changesets were recorded, filtered, or remain pending.

Do not check only that SQL didn't throw errors. A skipped DBMS branch can leave the database missing an object that later changesets attempt to reference.

When one logical change has multiple implementations, define a **convergence point**: after all DBMS branches finish, every database must expose the same object/data contract required by the application. Write shared assertions to verify that convergence point.

## 14. Testing Preconditions and Environment Errors

Preconditions can behave differently across DBMSs due to differing schemas, metadata, permissions, or data.

Example:

~~~yaml
preConditions:
  - onFail: HALT
  - and:
      - dbms:
          type: postgresql
      - tableExists:
          schemaName: app
          tableName: customer
~~~

This requires PostgreSQL as the DBMS and table customer to exist. If a changeset applies to multiple engines, do not put dbms: postgresql inside a shared precondition without separate branches.

Tests should cover:
- Object exists in the expected schema.
- Object is missing.
- Object exists with the same name in a different schema.
- Account lacks metadata read privileges.
- Names with differing quoting/casing.
- DBMS lacking support for a precondition or custom SQL query.
- onFail and onError honoring configured policies.

Distinguish **Fail** (condition evaluated and returned false) from **Error** (exception occurred while evaluating). A pipeline testing only passing preconditions misses critical behaviors when deploying across heterogeneous databases.

Never use MARK_RAN just to turn every DBMS green. If a precondition fails due to a missing object or wrong schema, investigate the root cause and fix the migration accordingly.

## 15. Testing Rollbacks According to Each DBMS's Capabilities

Rollbacks require dedicated verification because the same change type can have different support levels:

- Some change types auto-generate rollbacks.
- Some changes require explicit rollback declarations.
- Some operations cannot restore deleted data.
- DDL may not roll back atomically.
- Online/concurrent index commands have transaction restrictions.
- Constraints cannot drop while dependents still exist.

A rollback test flow:

1. Provision a test database and run the changelog up to the target checkpoint.
2. Load representative data.
3. Capture row counts and critical values.
4. Preview generated rollback SQL if supported by your version.
5. Run rollback in the test environment.
6. Inspect schema and data post-rollback.
7. Identify changes that cannot recover automatically.
8. Rebuild the database and verify forward update from scratch afterward.

Never assume rolling back one changeset equals rolling back an entire deployment. When a release spans multiple changesets, identify rollback targets, dependency order, and application impact.

### Testing Non-Destructive Rollbacks

For instance, addColumn has a dropColumn rollback. If the application has already written data into the new column, dropColumn destroys that data. Rollback tests must prove this behavior is acceptable or select a suitable forward-fix/backup strategy.

For data migrations, verify row counts, mappings, and before/after audits. If a transformation is irreversible (e.g., merging two statuses into one), never promise full rollback without preserving source data.

## 16. Testing Checksums and DATABASECHANGELOG per Engine

Each database owns its own DATABASECHANGELOG table. Deploying the same changelog across DBMSs records corresponding history, though timestamps and executed changeset subsets may differ due to filters or release paths.

Verify:
- Changeset ID, AUTHOR, FILENAME.
- EXECTYPE and execution order.
- MD5SUM matches the release artifact/Liquibase version.
- No existing changeset is re-detected as new due to path changes.
- DBMS-specific changesets were selected on the right engines.
- Already-executed changesets were not edited between environments.
- No baseline/sync step misclassified pending changesets.

Sample query:

~~~sql
SELECT ID, AUTHOR, FILENAME, EXECTYPE, DATEEXECUTED, MD5SUM
FROM DATABASECHANGELOG
ORDER BY ORDEREXECUTED;
~~~

The schema holding DATABASECHANGELOG depends on configuration. If each DBMS stores the history table in a different schema, the test harness must query the right location.

Do not demand identical MD5SUM strings across different Liquibase major/minor versions if the checksum format/algorithm changed between versions. Verify that **the same artifact and pinned tool version produce consistent history across the supported matrix**, and investigate any version differences.

## 17. Testing Locks, Transactions, and Concurrency

Liquibase uses DATABASECHANGELOGLOCK to coordinate Liquibase processes targeting the same database. In a CI matrix, each job should own a separate database. If explicitly testing locking, create a dedicated test:

1. Start Liquibase process A against a test database.
2. While A holds the lock, attempt to start process B.
3. Confirm B waits or fails per the configured timeout.
4. Wait for A to finish and verify B proceeds as designed.
5. Confirm DATABASECHANGELOG has no duplicate entries.
6. Simulate process failure in a test environment and inspect lock state.

Never run this test against production. Never force-release a lock before confirming the lock-holding process has actually stopped.

Transactional DDL must be tested per engine:
- Does a multi-change changeset roll back atomically?
- If the second change fails, does the first change remain?
- Was the changeset recorded in DATABASECHANGELOG?
- Is runInTransaction=false required?
- Does the SQL trigger an implicit commit?
- Is the lock released properly?

Results can differ across DBMSs and must be recorded in the matrix.

## 18. Testing Data Integrity and Equivalence Rules

Matching schemas are not enough; the same migration must preserve data semantics.

For example, converting an amount column from INTEGER to DECIMAL:
- PostgreSQL may handle conversion one way.
- MySQL may apply different rounding or casting rules.
- SQL Server/Oracle enforce their own precision/scale and overflow errors.

Tests should check:
- Minimum/maximum values.
- Decimals exceeding scale.
- NULLs and defaults.
- Malformed input data.
- Unicode, timezones, and collations.
- Uniqueness and foreign-key integrity.
- Updated vs. skipped row counts.
- State after rollback or forward fix.

For backfills, do not check only that the query exited cleanly. Verify:
- Expected row count migrated.
- No rows missed.
- No newer data overwritten.
- Resumability after interruption if required by design.
- Transactions and batch sizes do not cause excessive locking.

When each DBMS uses different physical representations, compare outcomes against **normalized business rules**, rather than comparing raw metadata mechanically.

## 19. Testing Performance and Operational Readiness

A functionally passing migration can still be unfit for production if it runs too slowly or holds blocking locks.

For large tables, test:
- Index creation duration.
- ALTER COLUMN duration.
- Lock modes and wait times.
- Temporary/log/WAL space growth.
- Replication lag.
- Impact on concurrent reads/writes.
- Timeouts and safe cancellation.
- Behavior on production-scale data volumes.

Never extrapolate runtime on an empty table to tables with hundreds of millions of rows. Generate realistic data distributions or test against authorized clones.

Some DBMSs support online/concurrent DDL with specific syntax and constraints. Test those exact SQL statements, transaction behavior, invalid-index state on interruption, and rollback steps. Never infer that “online” means zero locks or zero performance impact.

## 20. Testing the Spring Boot Application Post-Migration

When migrations execute from Spring Boot, tests must verify both Liquibase and the application:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
  jpa:
    hibernate:
      ddl-auto: validate
~~~

Test per DBMS:
1. Start the database with the exact engine/version.
2. Start the application with the matching JDBC driver.
3. Let Liquibase run update or execute the dedicated migration job.
4. Run Hibernate schema validation.
5. Test repositories/JPA/native SQL queries.
6. Test transactions and generated keys.
7. Test APIs reading/writing data post-migration.
8. Inspect logs, exceptions, and startup duration.
9. Test old/new application versions if rolling deployment is required.

Hibernate validate checks only part of the ORM mapping; it does not prove views, triggers, indexes, stored procedures, or reference data are correct. Integration tests must cover the components the application actually exercises.

In multi-instance deployments, do not let every instance run high-risk migrations arbitrarily without a rollout plan. DATABASECHANGELOGLOCK coordinates Liquibase execution, yet it does not ensure compatibility across concurrently running application versions.

## 21. Organizing a Multi-DBMS CI Matrix

A pipeline can define a matrix:

~~~yaml
strategy:
  fail-fast: false
  matrix:
    database:
      - postgres
      - mysql
      - sqlserver
      - oracle
~~~

This is an illustrative CI structure; actual syntax depends on the pipeline platform and database service provisioning. A real matrix should pin **specific DBMS versions**, not just engine names.

Each job:
- Starts the specified DBMS/version.
- Waits for database readiness and verifies connectivity.
- Supplies pinned JDBC driver and Liquibase versions.
- Supplies release-identical changelog, contexts, labels, and parameters.
- Runs validate, status, update-sql.
- Runs migration integration tests.
- Verifies schema, data, and DATABASECHANGELOG.
- Runs application tests.
- Archives logs/SQL/output for traceability.
- Tears down the test database upon completion.

If one DBMS job fails, the overall pipeline must fail or explicitly mark that platform unsupported. Never treat PostgreSQL results as representative of the entire matrix.

### PRs and Schedules

- Pull requests touching changelogs: run tests across all DBMSs in the support matrix if the change affects migrations.
- Nightly: optionally run older/newer DBMS versions, long upgrade paths, and performance suites.
- Release candidate: run the full support matrix, including upgrades from committed legacy versions.
- Liquibase/driver upgrades: re-run the matrix to detect SQL/checksum differences.

Never ignore a failing job just because that engine is rarely used. To shrink the matrix, update the official support policy first.

## 22. Example Per-DBMS Test Pipeline

The following pseudocode shows one job's logic without binding to a specific CI vendor:

~~~bash
set -e

# DB_URL, DB_USERNAME, DB_PASSWORD, and driver are securely injected.
liquibase validate
liquibase status --verbose
liquibase update-sql

# Run only against an isolated test database.
liquibase update

# Post-migration, run application tests and schema/data assertions.
./run-migration-integration-tests

liquibase history
~~~

In each job, DB_URL must point to the matching engine/version. Never share target databases across parallel matrix jobs.

Archive:
- DBMS and server version.
- JDBC driver version.
- Liquibase version/extensions.
- Commit SHA or changelog artifact.
- Contexts/labels and parameters.
- Generated SQL.
- Update results.
- Schema/data assertion outcomes.
- Integration test logs.

Never store passwords, tokens, or JDBC URLs containing credentials inside artifacts or logs.

## 23. Verifying Release Order and Application Compatibility

The same migration may succeed on multiple DBMSs while the application still fails during rollout.

Example: adding a NOT NULL column:
- DBMS A might allow adding the column with a default via metadata-only optimization.
- DBMS B might rewrite the table or hold an extended lock.
- Older app versions are unaware of the new column.
- Newer app versions require the column before the migration has run.

For breaking changes, apply expand–migrate–contract:
1. Add new structures in a backward-compatible way.
2. Deploy application versions able to read/write both old and new shapes.
3. Backfill data.
4. Shift traffic/readers/writers.
5. Verify no old dependencies remain.
6. Drop old structures in a separate migration.

The test matrix should exercise these phases on every supported DBMS. If an engine exhibits different locking or transaction behavior, adjust deployment sequencing and maintenance windows per engine.

## 24. Managing Liquibase and Driver Versions

Migration results depend not only on the DBMS, but also on Liquibase, extensions, and JDBC drivers.

Upgrading tooling can change:
- Generated SQL for a change type.
- Data type mappings.
- SQL parser, delimiter, or splitStatements behavior.
- Metadata snapshots/diffs.
- Checksum version or validation rules.
- How drivers handle generated keys, timestamps, and metadata.
- Observed transaction/DDL behavior.

Therefore, pin tool versions in the test matrix. When upgrading Liquibase or a JDBC driver:
1. Record old/new versions.
2. Re-run deployed changelogs against a database with existing history.
3. Check validate and checksums.
4. Diff update-sql output.
5. Run fresh install and upgrade paths.
6. Run application integration tests.
7. Upgrade production only after explaining every difference.

Avoid changing DBMS, driver, Liquibase, and changelogs simultaneously without reason; changing too many variables obscures root causes.

## 25. Troubleshooting by DBMS

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Works on PostgreSQL, syntax error on MySQL | Dialect-specific SQL or change type lacking attribute support | Inspect MySQL update-sql, branch by dbms when needed |
| SQL Server cannot find table | Different default schema or owner name | Verify schema/catalog, privileges, and identifiers |
| Oracle identifier length error | Identifier exceeds version limit | Shorten names consistently and check namespace |
| One engine creates a different boolean column | Different physical type mapping | Check semantics/JDBC mapping rather than type name alone |
| UNIQUE permits multiple NULLs on one engine but not another | Different NULL/unique semantics | Clarify business rules and add compatible enforcement |
| Timestamp offset mismatch | Differing timezone, column type, or driver handling | Check UTC convention, session timezone, and tz-aware types |
| DDL rollback fails | Differing DDL transaction semantics | Inspect applied state, use recovery/forward fix |
| Index builds slowly on one engine | DDL locking, table size, or index method | Benchmark on representative data and evaluate online/concurrent |
| Passes on H2, fails in production | H2 does not emulate real DBMS semantics fully | Run integration tests on the real target engine |
| DBMS-specific changelog runs wrongly | Incorrect dbms filter/precondition or connection config | Check detected DBMS, generated SQL, and history |
| Metadata unreadable | Account lacks catalog/system view privileges | Grant minimal required privileges or use dedicated checks |
| Changeset pending on one engine | Filtered DBMS branch, differing history, or release path | Inspect DATABASECHANGELOG and filters on that specific engine |
| Engine fails mid-changeset | Non-atomic DDL/transaction | Inspect physical schema and history before retrying |
| Checksum differs after tool upgrade | Checksum version/normalization or modified source changeset | Compare tool versions, artifacts, and history; never edit checksums manually |

When failures occur, classify first:
- **Changelog/identity** error.
- **SQL/DBMS capability** error.
- **Data type/semantics** error.
- **Permissions and metadata** error.
- **Transaction/locking** error.
- **Data and constraint** error.
- **ORM/application mapping** error.

Never resolve a DBMS failure by dropping tests for that engine while it remains in the official support policy.

## 26. Hands-On Exercise: Testing One Changelog Across Two DBMSs

**Context:** A Spring Boot application supports two DBMSs defined in the support matrix. The changelog creates a customer table, adds email, creates a unique constraint, and adds a query-supporting index.

### Part A — Preparation

1. Select supported server and JDBC driver versions for both DBMSs.
2. Provision two isolated test databases.
3. Configure the exact same master changelog and commit.
4. Confirm schemaName, contexts/labels, and parameters.
5. Prepare fixtures containing duplicate emails, NULLs, Unicode, and long strings.

### Part B — Fresh Install

1. Run validate on DBMS A and B.
2. Run status --verbose and update-sql on each engine.
3. Review generated SQL separately for A and B.
4. Run update.
5. Verify tables, columns, PK, UNIQUE, and indexes.
6. Run read/write queries through JDBC and the ORM.
7. Inspect DATABASECHANGELOG on each database.

### Part C — Upgrade Path

1. Build the schema from an older release on both engines.
2. Load business-equivalent fixtures.
3. Run the new migrations.
4. Verify backfills, constraints, and boundary data.
5. Start the new application with Hibernate validate.
6. Verify queries, transactions, and generated keys.
7. Compare outcomes against the logical contract.

### Part D — Rollback and Failure Modes

1. On a disposable database, test rolling back an index/constraint changeset.
2. Verify objects and data post-rollback.
3. Simulate a failing precondition.
4. Simulate a mid-changeset DDL error in a test environment.
5. Inspect DATABASECHANGELOG and physical schema before deciding to retry.
6. Document transaction/lock differences between the two DBMSs.

### Self-Check Questions

- If validate succeeds on PostgreSQL, can we conclude the changelog runs on SQL Server? **No.**
- If generated SQL differs, is the migration broken? **Not necessarily.** Compare semantics and outcomes.
- Does passing on H2 replace integration tests on real DBMSs? **No.**
- When one DBMS needs custom SQL, what is the right approach? **Split changesets by dbms with distinct IDs and rollbacks, then verify the logical convergence point.**
- Why test upgrades with legacy data? **Because constraints, type conversions, and backfills can fail when real data exists.**
- Does identical DATABASECHANGELOG content prove schemas match? **No.** Inspect actual metadata and data.
- If DDL rolls back cleanly on one engine, can we assume other engines do too? **No.** DDL transaction semantics differ.
- Can the test matrix skip a rarely used DBMS? **Only after the support policy has been formally updated.**

## 27. Multi-DBMS Migration Review Checklist

**Support Scope**
- [ ] Supported DBMSs, server versions, editions, and drivers are listed.
- [ ] Liquibase/extension and Java runtime versions are pinned.
- [ ] Schema/catalog, charset, collation, and timezone settings are defined.
- [ ] H2 or compatibility modes are not treated as substitutes for real DBMSs.

**Changelog Design**
- [ ] Portable change types are prioritized when semantics align.
- [ ] Dialect-specific SQL has dbms filters, separate IDs, and dedicated rollbacks.
- [ ] DBMS branches converge on a single shared schema/data contract.
- [ ] Preconditions, contexts, labels, and parameters have clear purposes.
- [ ] ID/AUTHOR/FILENAME and checksums remain stable across environments.
- [ ] Executed changesets are never edited to bypass DBMS differences.

**Testing**
- [ ] Fresh install tests exist for every supported DBMS/version.
- [ ] Upgrade tests exist from committed legacy releases.
- [ ] update-sql was reviewed separately for each engine.
- [ ] Schema assertions and data assertions are automated.
- [ ] Data types, NULLs, UNIQUE, collations, and identity/sequences were tested.
- [ ] Identifiers, schemas/catalogs, and metadata permissions were tested.
- [ ] DDL transactions, locks, timeouts, and failure recovery were tested.
- [ ] Rollback/forward-fix paths were tested per DBMS.
- [ ] Spring Boot/JDBC/ORM integration tests ran on real engines.
- [ ] Fixtures cover boundary values and realistic data sizes.

**CI/CD and Operations**
- [ ] Matrix jobs isolate databases and DATABASECHANGELOG history.
- [ ] Every job uses the exact same artifact/changelog.
- [ ] Each job archives DBMS/version, driver, Liquibase version, and generated SQL.
- [ ] Any failing engine marks the pipeline failed or platform unsupported.
- [ ] Production uses the same review workflow and approval gates.
- [ ] Application compatibility and expand–migrate–contract plans exist when needed.
- [ ] Never retry or release locks without first inspecting migration state.
- [ ] Post-update verification covers schema, data, history, and smoke tests.

**Conclusion:** Multi-DBMS migration testing must confirm **identical intent, data contracts, and application behavior** across every supported engine/version. Liquibase helps express changesets and generate matching SQL, yet it does not eliminate differences in data types, DDL transactions, locking, indexes, identifiers, and metadata. Combining a real-DBMS matrix, fresh installs, upgrade paths, generated SQL reviews, schema/data assertions, rollback tests, and CI/CD matrices catches divergences long before migrations reach production.
