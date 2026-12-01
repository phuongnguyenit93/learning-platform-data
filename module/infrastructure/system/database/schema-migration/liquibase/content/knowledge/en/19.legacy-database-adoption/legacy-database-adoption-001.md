# Assessing an Existing Database Before Adopting Liquibase

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, we learn how to manage schema and data changes using **changelogs, changesets, preconditions, checksums, and deployment history**; practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. When a system has been running for years, its database often contains hundreds of tables, views, indexes, triggers, stored procedures, historical data, and changes applied outside the release process. Bringing such a database under Liquibase management requires understanding its existing state before creating a baseline.

This lesson belongs to the **Legacy Database Adoption** section and focuses on surveying schemas, objects, data, application dependencies, permissions, DBMS versions, and change history; assessing drift across environments; and then choosing how to create a baseline and synchronize Liquibase history without re-running existing DDLs. The goal is to build a reliable picture to decide **what needs to be managed by Liquibase from the point of adoption and how to preserve the running database**.

## 1. Why Survey Before Adopting Liquibase?

An existing database does not necessarily reflect the exact schema in source code or design documents. Over the course of operations, the following may have occurred:

- A DBA added columns or indexes directly to resolve an incident.
- An application release ran DDL via manual scripts, but those scripts were never committed to Git.
- The staging environment has different tables or constraints from production because a hotfix was only run in one place.
- Stored procedures, triggers, views, or access permissions were created outside the application's migration workflow.
- Actual data contains duplicate values, NULLs, or orphaned records that the original data model did not anticipate.
- Schema names, collations, extensions, or DBMS versions differ between environments.

If a team starts writing a changelog straight from an outdated ERD, they may miss objects actively used by the application. If they run `update` with a changelog describing the entire existing schema without existing history, Liquibase may attempt to recreate tables or indexes and fail. Worse yet, a "quick fix" with `changelog-sync` can mark changesets as executed even when the actual schema does not match.

Surveying beforehand helps answer five questions:

1. **What currently exists in the database?** Tables, columns, keys, indexes, views, triggers, routines, sequences, partitions, permissions, and extensions.
2. **What state is the database in?** Data, data quality, size, write load, and operational state.
3. **What does the application depend on?** SQL, ORM, batch jobs, ETL, reporting, integrations, and other consumers.
4. **Are the environments identical?** Schema drift, DBMS version, collation, configuration, and seed/reference data.
5. **How can it be brought under management?** Baseline, change history, subsequent changes, testing, and recovery plan.

Surveying is a controlled activity. Before an approved baseline exists, prioritize reading metadata, querying statistics, and working on a database copy; do not test DDL or modify data directly on production just to inspect its structure.

## 2. Identifying the Right Database and Environment Before Reading Metadata

First, record the identity of the database under survey:

| Information | What to Record | Why It Matters |
|---|---|---|
| DBMS and version | PostgreSQL/MySQL/SQL Server/Oracle..., release and patch level | Determines DDL syntax, data types, transactions, and Liquibase capabilities |
| Database/service | Database name, cluster/service, environment-classified endpoint | Prevents mistaking staging for production or vice versa |
| Default schema | Owner, default schema, search path/catalog | Objects with the same name may reside in different schemas |
| Encoding/charset | UTF-8, character set, and collation | Affects Unicode data, comparisons, and uniqueness |
| Timezone | Server/session timezone and application conventions | Helps interpret timestamps and temporal data |
| Key configuration | Extensions, compatibility mode, isolation, partitioning | Affects changelog compatibility |
| Connection | JDBC URL, TLS, DNS, port, network route | Confirms the survey tool and Liquibase access the same target |
| Account roles | Owner, DBA, runtime, migration, read-only | Distinguishes metadata read permissions from schema modification permissions |

Do not store passwords or tokens in survey documents, changelogs, or Git. Only record secret reference names, roles, and access-granting procedures. When connection details are needed, use a secret manager or protected configuration.

Example PostgreSQL identification query:

```sql
SELECT
    current_database() AS database_name,
    current_user AS current_user,
    current_schema() AS current_schema,
    version() AS server_version;
```

Example to inspect schemas in the search path:

```sql
SHOW search_path;
SHOW server_encoding;
SHOW TimeZone;
```

These queries are PostgreSQL-specific. For other DBMSs, use the corresponding metadata views and system commands. Do not infer the target database solely from a connection name in your IDE; confirm it using the actual authorized connection and environment.

### 2.1. Distinguishing Survey, Application, and Migration Accounts

The three roles typically have different permissions:

- **Survey account**: reads catalogs/metadata, inspects structure and required statistics; read-only is preferred.
- **Runtime account**: reads/writes business data according to application permissions; normally does not need privileges to create tables or alter schemas.
- **Migration account**: granted the DDL and metadata privileges required for Liquibase to create, update, and lock its history tables.

Do not use a superuser account for the application process merely because it makes migrations run easily. When evaluating permissions, check both direct grants and permissions inherited via roles/schema ownership, default privileges, and DBMS authentication mechanisms.

## 3. Inventorying All Schema Objects

An ERD usually depicts only tables and relationships. An operational database contains many other objects that the application or background jobs depend on.

| Object Group | Inventory Scope | Questions to Answer |
|---|---|---|
| Schema/database | Name, owner, privileges, default schema | Are there multiple schemas per service or tenant? |
| Table | Tables, partitions, temporary tables, system tables | Which tables are owned by the application? Which were created by third parties? |
| Column | Name, type, length, precision/scale, nullability, default | Do data types match across environments? |
| Constraint | Primary key, unique, foreign key, check, not null | Are any constraints missing or disabled? |
| Index | Unique, composite, partial, expression, clustered, or DBMS-specific | Which indexes support critical queries? |
| Sequence/identity | Standalone sequences, identities, current values | Is there a risk of duplicate key allocation after import/restore? |
| View/materialized view | Definition, dependencies, refresh strategy | Is the view used by the application or reporting? |
| Trigger/routine | Triggers, functions, procedures, packages | Is there business logic running outside the application? |
| Partition | Key, range/list/hash, existing partitions | Does DDL impact all partitions? |
| Type/extension | Enums, domains, composite types, extensions | Does the changelog depend on DBMS-specific features? |
| Security | Roles, grants, owners, policies, row-level security | Who can read/write data and schemas? |
| Synonym/database link | Objects pointing to another schema/database | Are there dependencies outside the module scope? |

Not every object type is reverse-engineered or managed identically across all DBMSs and Liquibase versions. Document clearly which objects Liquibase can create/compare, which require custom SQL or extensions, and which continue to be managed by DBAs or platform teams.

### 3.1. Inventorying Tables and Columns on PostgreSQL

Example listing user tables in the public schema:

```sql
SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_type = 'BASE TABLE'
  AND table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY table_schema, table_name;
```

Listing columns:

```sql
SELECT
    table_schema,
    table_name,
    ordinal_position,
    column_name,
    data_type,
    udt_name,
    character_maximum_length,
    numeric_precision,
    numeric_scale,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'public'
ORDER BY table_name, ordinal_position;
```

These queries are survey examples only. `information_schema` may not expose every DBMS-specific attribute or any object the current account lacks permission to view. On PostgreSQL, also inspect system catalogs such as `pg_constraint`, `pg_indexes`, `pg_trigger`, `pg_proc`, and partition metadata when needed. On Oracle, SQL Server, and MySQL, metadata catalogs have different names and permission rules.

### 3.2. Inventorying Constraints and Indexes

Example constraints query:

```sql
SELECT
    tc.table_schema,
    tc.table_name,
    tc.constraint_name,
    tc.constraint_type
FROM information_schema.table_constraints tc
WHERE tc.table_schema = 'public'
ORDER BY tc.table_name, tc.constraint_type, tc.constraint_name;
```

Example indexes query on PostgreSQL:

```sql
SELECT schemaname, tablename, indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'public'
ORDER BY tablename, indexname;
```

Do not assume every unique index appears as a unique constraint in `information_schema.table_constraints`. Partial indexes and expression indexes must also be recorded separately. When creating a baseline, preserve names, columns, column order, conditions, expressions, index methods, and DBMS options if they affect behavior.

## 4. Surveying Relationships and Dependencies Between Objects

A list of tables is not enough to determine migration order. You must map dependencies:

- Foreign keys from child tables to parent tables.
- Views/materialized views referencing tables or other views.
- Triggers invoking functions/procedures.
- Functions using types, sequences, or extensions.
- Indexes depending on expressions, collations, or operator classes.
- Jobs, ETL, reports, and external applications querying tables directly.
- Access permissions inherited through roles or granted at the schema/table/sequence level.

For example, if `order_item` references `orders`, creating a schema from scratch on an empty database usually requires creating the `orders` table before adding the foreign key on `order_item`. During rollback, dependencies must be handled in reverse order. However, not all dependencies are expressed as foreign keys: SQL inside applications, views, triggers, and jobs may not be represented as constraints by the DBMS.

### 4.1. Finding Foreign Keys on PostgreSQL

```sql
SELECT
    tc.table_name AS child_table,
    kcu.column_name AS child_column,
    ccu.table_name AS parent_table,
    ccu.column_name AS parent_column,
    tc.constraint_name
FROM information_schema.table_constraints tc
JOIN information_schema.key_column_usage kcu
  ON tc.constraint_name = kcu.constraint_name
 AND tc.constraint_schema = kcu.constraint_schema
JOIN information_schema.constraint_column_usage ccu
  ON ccu.constraint_name = tc.constraint_name
 AND ccu.constraint_schema = tc.constraint_schema
WHERE tc.constraint_type = 'FOREIGN KEY'
  AND tc.constraint_schema = 'public'
ORDER BY child_table, tc.constraint_name, kcu.ordinal_position;
```

For composite keys, inspect all columns and the column order of the constraint. Do not record just a pair of table names; omitting a column in a composite foreign key can completely alter its semantics.

### 4.2. Building a Dependency Diagram

A simple representation:

```mermaid
flowchart TD
    CUSTOMER[customer]
    ORDERS[orders]
    ITEM[order_item]
    PAYMENT[payment]
    REPORT[reporting_view]
    CUSTOMER --> ORDERS
    ORDERS --> ITEM
    ORDERS --> PAYMENT
    ORDERS --> REPORT
    CUSTOMER --> REPORT
```

The diagram illustrates business dependency direction; here an arrow reads as "the downstream object depends on the upstream object." A real diagram must be verified against metadata and checked for undeclared dependencies outside the database. When cycles exist among foreign keys, views, or routines, design a dedicated creation/deletion order and test it on the target DBMS.

## 5. Surveying Data Quality and Shape

A correct schema is not enough: legacy data may violate constraints the team wants to introduce through Liquibase. Before adding `NOT NULL`, `UNIQUE`, foreign key, or check constraints, measure the existing data.

### 5.1. NULL Ratios and Row Counts

Example:

```sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(email) AS non_null_email,
    COUNT(*) - COUNT(email) AS null_email
FROM customer;
```

For large tables, full-scan queries can consume significant resources. Coordinate with DBAs on timing, read-only replicas, or appropriate statistical methods. Do not run multiple full-table scan queries on production during peak hours without assessing load.

### 5.2. Finding Duplicate Data Before Adding UNIQUE

```sql
SELECT email, COUNT(*) AS duplicate_count
FROM customer
WHERE email IS NOT NULL
GROUP BY email
HAVING COUNT(*) > 1
ORDER BY duplicate_count DESC;
```

If uniqueness is scoped per tenant:

```sql
SELECT tenant_id, email, COUNT(*) AS duplicate_count
FROM customer
WHERE email IS NOT NULL
GROUP BY tenant_id, email
HAVING COUNT(*) > 1;
```

If business rules are case-insensitive or trim whitespace, the query must use the exact same normalization expression as the planned constraint/index. Do not simply check `GROUP BY email` and conclude the data is clean for a unique index on `lower(trim(email))`.

### 5.3. Finding Orphaned Records

Example finding order items without a matching order:

```sql
SELECT oi.order_id, COUNT(*) AS orphan_rows
FROM order_item oi
LEFT JOIN orders o ON o.id = oi.order_id
WHERE o.id IS NULL
GROUP BY oi.order_id;
```

Results must be classified: corrupted data, intentional historical data, or an undeclared relationship. If you plan to add a foreign key, orphaned records must be remediated per business policy, and you must confirm no active writer is introducing new violations during the migration.

### 5.4. Checking Value Domains and Formats

Example:

```sql
SELECT COUNT(*) AS invalid_amounts
FROM invoice
WHERE total_amount < 0;

SELECT COUNT(*) AS invalid_status
FROM customer
WHERE status NOT IN ('ACTIVE', 'SUSPENDED', 'CLOSED');
```

These are examples based on a hypothetical business model. Before converting them into a `CHECK` constraint or enum, verify the list of valid values with the business owner, including legacy codes, deprecated statuses, and existing exceptions.

### 5.5. Checking Length, Precision, and Temporal Data

Finding strings exceeding a planned length:

```sql
SELECT COUNT(*) AS too_long
FROM customer
WHERE length(display_name) > 150;
```

Checking numeric data that may exceed precision/scale:

```sql
SELECT id, amount
FROM payment
WHERE amount <> round(amount, 2);
```

Functions and return types vary across DBMSs. Do not run `ALTER COLUMN` to narrow a type simply because a new model specifies a smaller length; first measure the data and determine how to handle out-of-range values.

## 6. Assessing Size and Operational Characteristics

To plan the baseline and future migrations, you need to understand scale:

- Number of tables, row counts, and size of each table/index.
- Write throughput, peak load windows, batch windows, and maintenance windows.
- Partitioned tables, retention history, and archiving policies.
- Replication, logical decoding/CDC, read replicas, and replication lag.
- Backups, retention, restore points, and tested recovery times.
- DDLs that may require table scans/rewrites, index builds, or heavy locks.
- Transactions and implicit commit behavior of the DBMS.
- Log/WAL/redo volume limits, temporary disk space, and connections.

There is no single "index creation time" that applies to every table. The same changeset can run fast on a small staging instance yet cause blocking locks or replication lag in production. When evaluating future changes, test on a copy with production-like size, data distribution, and configuration.

### 6.1. Documenting Transactional DDL Capabilities

Liquibase manages changesets and transactions according to the capabilities of the DBMS, driver, and change type. Some DDLs can run inside a transaction on one DBMS but trigger an implicit commit or face restrictions on another. You need to know:

- Which statements can roll back atomically.
- Which statements commit implicitly or cannot run inside a transaction.
- Whether online/low-lock index creation is supported.
- How to recover if a job stops midway through a multi-statement changeset.
- How Liquibase locking works and the procedure for clearing stale locks after an incident.

Do not set `runInTransaction: false` or split changesets just to bypass an error you do not understand. That decision affects atomicity and history state; failure midway through must be tested explicitly.

## 7. Understanding Applications and Database Consumers

An existing database is often used by many components beyond the primary service:

| Consumer | What to Survey |
|---|---|
| Spring Boot/ORM application | Entity mapping, schema validation, native SQL, startup migrations |
| Other services | Shared tables, views, stored procedures, data contracts |
| Batch/scheduler | Hourly jobs, imports/exports, cleanup, and archiving |
| ETL/BI/reporting | Long-running queries, views, materialized views, replicas, and read permissions |
| CDC/event pipeline | Logical replication, audit triggers, outbox, and schema evolution |
| Admin tools | Manual scripts, dashboards, reports, directly called stored procedures |
| External partners | File exchanges, database links, integration queries, or direct access permissions |

Look for subtle assumptions:

- Does the application use `SELECT *` or depend on column order?
- Is a column being parsed as a string even though the DB declares a numeric/date type?
- Does the ORM auto-generate schemas (`ddl-auto`) or validate the schema at startup?
- Are there triggers automatically updating `updated_at`, audit logs, or sequences?
- Do legacy jobs rely on specific index names, constraint names, or views?
- Do older application versions still run concurrently during rolling deployments?

Putting Liquibase in charge of schema management does not automatically synchronize these consumers. A migration might be valid at the DB level yet break an older application reading a renamed or dropped column. You need an application–schema compatibility matrix and an expand–migrate–contract plan for breaking changes.

## 8. Comparing Environments and Detecting Schema Drift

Do not assume local, dev, test, staging, and production are identical. Build a comparison matrix:

| Attribute | Dev | Test | Staging | Production |
|---|---|---|---|---|
| DBMS/version | Record | Record | Record | Record |
| Schema/object count | Compare | Compare | Compare | Compare |
| Constraint/index | Compare | Compare | Compare | Compare |
| View/routine/trigger | Compare | Compare | Compare | Compare |
| Extension/collation | Record | Record | Record | Record |
| Reference/seed data | Data type | Seed set | Anonymized near-prod data | Production data per policy |
| Permissions/owner | Corresponding role | Corresponding role | Corresponding role | Operational role |
| Change history | Scripts/commits | Releases | Releases | Hotfixes/approvals |

### 8.1. Classifying Drift

1. **Intentional drift**: for example, an extension enabled in only one environment due to infrastructure differences; document the reason and how it is handled.
2. **Missing-deployment drift**: a migration was never executed in one environment; identify the relevant changesets and data.
3. **Manual drift**: a DBA added an index or column outside the changelog; determine who created it, why, and whether it should be brought under management.
4. **DBMS version drift**: the same changelog maps SQL differently or a feature is unsupported.
5. **Data drift**: schemas match, but seed/reference data or data states differ.

Do not resolve drift by blindly running `update` or one-way schema synchronization before understanding its origin. In some cases a changeset must be added; in others an object should be reverted; and in others environment-specific differences should be preserved via intentional configuration.

### 8.2. Using Liquibase `diff` as a Survey Tool

Liquibase can compare a reference database with a target database to highlight differences. `diff` generates a discrepancy report; `diff-changelog` can generate a changelog describing changes to bring the target closer to the reference. You must identify the direction correctly:

- **Reference**: the state chosen as the comparison standard.
- **Target**: the state being compared against the reference.

CLI illustration (connection parameters supplied via a defaults file or secure configuration):

```bash
liquibase --reference-url="jdbc:postgresql://reference-host:5432/appdb" \
  --url="jdbc:postgresql://target-host:5432/appdb" \
  diff
```

In this example, `reference` is the standard source and `target` is the database being compared. `diff` does not modify databases. If you use `diff-changelog`, review the generated changelog carefully: the tool may produce changes inappropriate for the business domain, does not know the intent behind each object, and cannot design a safe data conversion strategy on its own.

Do not pass credentials on the command line if shell history, process lists, or pipeline logs could expose secrets. Use secure configuration mechanisms supported by Liquibase or your runner.

## 9. Identifying the Source of Truth and Adoption Scope

Before creating a baseline, agree on which database represents the canonical schema. Some criteria:

- The environment with the most complete release and approval history.
- No unexplained manual changes.
- Objects and reference data align with current application requirements.
- Can be snapshotted and environments can be recreated from backups.
- Differences with remaining environments have all been classified.

Production is not always automatically the source of truth. Production may contain unreviewed hotfixes or operational differences; staging may have a schema closer to the release but lack real data. The decision must be based on evidence and made with the database owner.

### 9.1. Defining Management Scope

Classify objects:

| Group | Examples | How to Decide |
|---|---|---|
| Application-owned | Business tables, indexes, views owned by the service | Include in the changelog |
| Platform-owned | Extensions, users, roles, base schemas | Decide whether managed via Liquibase or IaC/DBA |
| Third-party-owned | Vendor-created tables, package schemas | Do not manage directly without rights/contract |
| Reference data | Lookups, status codes, fixed configuration | Decide on seed changelogs or a separate data mechanism |
| Transactional data | Orders, payments, history | Do not put bulk data snapshots into the schema baseline |
| Temporary/derived objects | Staging tables, caches, materialized data | Determine if recreated by another pipeline |

Liquibase should manage the changes the team owns and can control. Do not force an entire organization's database into a single changelog if that database houses multiple systems, vendors, and independent owning teams.

## 10. Creating a Baseline from an Existing Schema

A **baseline** is an agreed-upon starting point describing the schema state that Liquibase will treat as the foundation for subsequent changes. A baseline is not a backup and does not necessarily include all transactional data.

A baseline can be created by:

1. Reverse-engineering the schema with Liquibase.
2. Comparing against a reference database and reviewing differences.
3. Hand-writing or refining the changelog for the objects to be managed.
4. Supplementing with SQL/extensions for specialized objects not generated accurately.

### 10.1. Reverse-Engineering with `generate-changelog`

Example on a PostgreSQL database under survey:

```bash
liquibase --defaults-file=legacy-db.properties \
  --changelog-file=db/changelog/000-baseline.yaml \
  generate-changelog
```

This command illustrates generating a changelog from the current schema of the configured database. Syntax and level of support depend on the version and extensions. Running it in a workspace produces a baseline artifact, without executing schema-altering DDLs against the existing database.

An auto-generated changelog is only a **draft for review**:

- Verify all tables, columns, types, defaults, and nullability.
- Verify primary keys, unique constraints, foreign keys, check constraints, and indexes.
- Verify sequences/identities, views, triggers, routines, partitions, and extensions.
- Identify objects that were not reverse-engineered or are represented with DBMS-specific SQL.
- Verify schema names, owners, permissions, and out-of-scope objects.
- Verify object creation order and dependencies.

Do not treat the generated file as a finished baseline just because the command exited cleanly. Cross-check it against DBMS metadata and the applications using the database.

### 10.2. Using `diff` and `diff-changelog` in the Right Direction

When you have a canonical database or an audited copy, `diff` helps detect missing, extra, or differing objects between reference and target. `diff-changelog` can generate changesets to make target match reference. This is an aid for surveying and authoring migrations, not a substitute for business decisions.

Examples of why a `diff`-generated changelog needs review:

- It may include a temporary index or an object that exists only on reference and should not be released.
- It may not fully express how to backfill data or convert types.
- It may use DBMS-specific names or types.
- It may generate DDL unsuitable when target contains live data.
- It may skip out-of-scope objects invisible to the connecting account.

### 10.3. Separating Schema Baseline from Data

A schema baseline describes object structure. Reference data (such as country catalogs, status codes, fixed configuration tables) can be managed separately using `insert`, `loadData`, `loadUpdateData` changesets, or another data process.

Do not export all existing transactional data into CSV files and commit them to the changelog. Large, sensitive, or continuously changing datasets require separate strategies for backups, ETL, staging, masking, and access control.

## 11. Bringing an Existing Database into Liquibase History Without Re-Running DDL

This is the most critical step during adoption: the database already has a schema, yet Liquibase has no changeset history. If you run `update` immediately with the baseline changelog, Liquibase may attempt to recreate existing tables.

### 11.1. Understanding `changelog-sync`

The **`changelog-sync`** command (referred to as `changelogSync` in older docs/versions) records eligible changesets in the changelog as already executed in the Liquibase history table, **without executing the schema/data changes of those changesets**.

This is the appropriate mechanism to mark a baseline on an existing database **after proving the actual schema matches the baseline**. It does not create tables, modify columns, or automatically verify that every object truly matches the changelog.

Illustrative command:

```bash
liquibase --defaults-file=legacy-db.properties \
  --changelog-file=db/changelog/000-baseline.yaml \
  changelog-sync
```

During the baseline phase, `000-baseline.yaml` must contain **only the changesets describing the schema state that already exists**. Do not run this command against a master changelog that already contains future upgrade changesets, because Liquibase could mark unapplied changes as executed.

Before running, you must:

1. Confirm the URL/schema/database matches the right environment.
2. Compare the baseline against the existing schema and resolve all known drift.
3. Inspect the changelog contents and the scope of changesets the command will sync.
4. Take a backup/snapshot and have a copy available for rehearsal.
5. Check permissions to create/update Liquibase metadata tables.
6. Record the approver and baseline release.

### 11.2. The Two-State Workflow: Existing Databases vs. New Databases

Once the baseline is reviewed, two distinct scenarios apply:

| Database Type | Baseline Action | Result |
|---|---|---|
| Existing database already matching the baseline schema | Run `changelog-sync` on the baseline-only changelog | Marks changesets as synced without re-running baseline DDL |
| New database with no schema yet | Run `update` with the baseline changelog | Executes DDL to build the schema from scratch |

Both execution paths must arrive at **the exact same changeset identifiers and the exact same schema state**. Afterward, new changesets are appended to the changelog and applied via `update` on both types of databases.

A practical adoption workflow:

1. Generate the baseline changelog from the canonical database, review it, and freeze its content and identifiers.
2. Apply baseline-only via `changelog-sync` on a copy of the existing database; verify only metadata was written.
3. Apply the baseline via `update` on a fresh database; compare the resulting schema against the existing database.
4. Once existing environments are synced and the process is approved, add new upgrade changesets after the baseline.
5. From then on, all environments use the same master/changelog to run `update`.

When transitioning from the baseline-only phase to a master changelog with included files, preserve the exact identifiers Liquibase recorded. The simplest approach is to continue using the original changelog file and add new changesets there. If moving to another master or relocating the baseline file, check the actual `FILENAME` value in `DATABASECHANGELOG` and pin `logicalFilePath` per the capabilities of your Liquibase version; test both the `changelog-sync` flow on an existing database and `update` on a fresh database before releasing. Keeping the YAML content unchanged while changing the identifying path can still cause Liquibase to treat the old changeset as a brand-new changeset.

Never run `changelog-sync` on a master that already contains unapplied future changes. If multiple databases must be adopted at different times, plan the baseline-only scope explicitly and verify each database; do not use an unconstrained sync command just to "turn history green."

### 11.3. Keeping Changeset Identifiers Stable

Liquibase typically identifies a changeset by the tuple **id + author + changelog file path**; `logicalFilePath` can be used to pin the logical name when needed. Therefore, once the baseline is recorded in `DATABASECHANGELOG`, do not arbitrarily:

- Change `id` or `author`.
- Move the file to a different directory without checking `FILENAME`.
- Change the root/search path between CLI and Spring Boot such that resource names differ.
- Create a new baseline with different identifiers describing the same schema.

Compare `ID`, `AUTHOR`, `FILENAME`, and `MD5SUM` in `DATABASECHANGELOG` across environments. If layout changes are necessary, test `logicalFilePath` and actual paths on a database copy before deploying.

## 12. What `changelog-sync` Does Not Do

It is easy to mistakenly view `changelog-sync` as a tool that "brings the database in line with the changelog." In reality:

- It does **not** create tables, columns, indexes, constraints, or views.
- It does **not** convert data types or backfill data.
- It does **not** compare objects one by one to prove the schema matches.
- It does **not** clean up duplicate, orphaned, or invalid business data.
- It does **not** create backups or guarantee rollback.
- It does **not** automatically detect drift caused by manual changes.

If the baseline contains a `createTable` but the database lacks that table, `changelog-sync` can still record the changeset as executed. Subsequent `update` runs will then skip that changeset, leaving the database missing the table. This is why schema verification must precede syncing.

Conversely, if the database has the table but its column types, constraints, or indexes differ from the baseline, syncing can mask drift. Use metadata, `diff`, queries, and reviews to verify beforehand; when mismatches exist, fix the database state or adjust the baseline to reflect the approved reality.

## 13. Inspecting Liquibase Metadata After Adoption

Liquibase typically creates two metadata tables:

- **`DATABASECHANGELOG`**: stores executed/synced changesets, identifiers, checksums, timestamps, execution order, and related metadata.
- **`DATABASECHANGELOGLOCK`**: manages locks to prevent multiple Liquibase processes from concurrently updating the same history.

After `changelog-sync`, query:

```sql
SELECT
    id,
    author,
    filename,
    dateexecuted,
    orderexecuted,
    exectype,
    md5sum
FROM databasechangelog
ORDER BY orderexecuted;
```

The results should match the approved list of baseline changesets. For DBMSs with different identifier casing/rules, adjust table/column/schema names accordingly.

Check the lock:

```sql
SELECT id, locked, lockgranted, lockedby
FROM databasechangeloglock;
```

If the lock is currently held, do not blindly update `LOCKED = FALSE` just to keep running. Verify whether any Liquibase process is still active, whether a job hung or was killed mid-run, and check the transaction/database state. Only use Liquibase's supported lock-release command once you are certain no migration is running and you understand the root cause.

Next:

1. Run `status` to check for any pending changesets.
2. Run `validate` to verify the changelog and checksums under the current configuration.
3. Run `diff` or an appropriate metadata tool to cross-check the actual schema against the baseline.
4. On the synced existing database, confirm `update` does not attempt to re-execute baseline DDL.
5. On a new database, confirm `update` can build the schema from the baseline.

## 14. Handling Schema Drift Before Accepting the Baseline

If the baseline and the actual database differ, classify each discrepancy:

| Discrepancy | Example | Decision Potentially Required |
|---|---|---|
| Missing object | Missing index or view | Create the object if approved; or confirm it is no longer used |
| Extra object | Legacy table absent from design | Identify owner/consumers before excluding from scope |
| Column type difference | `VARCHAR(100)` in one place, `VARCHAR(150)` in another | Pick a standard and assess whether data would be truncated or converted |
| Constraint difference | One environment lacks a foreign key | Check for orphaned data before adding |
| Index difference | Different column order or filter | Evaluate query plans and workload |
| Default/nullability difference | One environment allows null, another does not | Verify application logic and legacy data |
| Routine/view difference | Differing function definitions | Compare SQL code, dependencies, and permissions |
| Permission difference | Different owner/grants | Separate schema migration from security/role management |

Do not use a shared baseline changeset to hide intentional differences without documenting them. If environments must share the same structure, standardize them first and then sync. If environment-specific differences exist, express them via a reviewed strategy (e.g., changeset `dbms`, `context`/`label`, or separate infrastructure tooling) and test each execution path.

## 15. Preparing a Phased Adoption Plan

A lower-risk roadmap typically follows these phases:

### Phase A — Read-Only Survey

- Confirm database, DBMS, version, schema, and accounts.
- Inventory objects, dependencies, and data.
- Cross-check environments, release history, and manual scripts.
- Identify business owners, DBAs, application teams, and operations teams.

### Phase B — Baseline Freeze and Verification

- Choose the canonical environment based on evidence.
- Take backups/snapshots and test restore.
- Reverse-engineer or write the baseline changelog.
- Review every object and exclude out-of-scope items.
- Freeze `id`, `author`, path/`logicalFilePath`, and baseline content.

### Phase C — Adoption Rehearsal

- Restore the snapshot into a test database.
- Compare the baseline against the restored schema.
- Run `changelog-sync` on the copy of the existing database.
- Verify Liquibase only writes history and executes no baseline DDL.
- Spin up an empty database and run `update` to create the schema from the baseline.
- Compare the resulting two databases.

### Phase D — Adopting Live Environments

- Schedule and verify each target database individually.
- Run baseline-only sync after approval.
- Inspect `DATABASECHANGELOG`, locks, schema, and `status`.
- Do not add future upgrade changesets into an incomplete baseline sync.
- Archive evidence, logs, and artifact versions.

### Phase E — Managing Subsequent Changes

- Add new changesets for every change after the baseline.
- Run `validate`, `status`, `update-sql`, and test on an equivalent database.
- Integrate CLI or Spring Boot into a deployment pipeline with clear ownership.
- Prevent out-of-band manual schema edits; any exception must be documented and brought back into the changelog.

## 16. Designing the First Change After the Baseline

Once the baseline is recorded, the first changeset must be **a new change**, not a re-description of the old schema. For example, adding a `support_phone` column to the `customer` table:

```yaml
databaseChangeLog:
  - changeSet:
      id: "001-add-customer-support-phone"
      author: "db-team"
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: support_phone
                  type: VARCHAR(32)
      rollback:
        - dropColumn:
            tableName: customer
            columnName: support_phone
```

This is only a simple schema change example. If a new column must be `NOT NULL` on a table that already has data, do not add the constraint immediately without deciding values for existing rows. Consider the expand–migrate–contract pattern:

1. Add the column as nullable or with an appropriate default.
2. Deploy application code compatible with both old and new schemas.
3. Backfill data in batches and verify the results.
4. Ensure all new writers populate the value.
5. Add `NOT NULL`/constraints in a subsequent changeset once the data is clean.
6. Remove old code or old columns in a separate release once no consumers remain.

Do not edit the baseline or already-synced changesets to inject new changes. Doing so breaks immutability and history auditability.

## 17. Common Pitfalls During Database Adoption

| Symptom | Possible Cause | Remediation |
|---|---|---|
| `update` reports table already exists | Baseline changelog was not synced or identifiers differ | Stop; verify schema and history, do not drop tables to re-run |
| `changelog-sync` succeeds but database is missing tables | Baseline does not match actual schema | Compare via `diff`; apply correct changes via new changesets or adjust the baseline plan before accepting |
| Old changesets appear as pending | `FILENAME`/`logicalFilePath` changed | Compare `DATABASECHANGELOG` and standardize identifiers |
| Sync mistakenly marks future changes | Ran against a master containing unapplied changesets | Halt rollout; evaluate history and restore state per a reviewed recovery procedure |
| `diff` misses objects | Account lacks metadata read privileges or objects are out of scope | Verify permissions and schema filters |
| Baseline misses triggers/functions/views | Reverse-engineering coverage gaps or DBMS-specific features | Supplement with controlled manual/SQL changesets and verify artifacts |
| Adding FK fails | Orphaned data or incompatible column types | Profile, clean up data, and check types beforehand |
| Adding unique fails | Duplicate data under collation/NULL semantics | Clarify uniqueness rules and deduplicate data |
| Migration locks table for a long time | Large table, DDL rewrite, or index build | Rehearse on a production-sized copy, schedule appropriately, and pick suitable DBMS techniques |
| Liquibase lock persists | Job crashed abnormally or another migration is running | Verify active processes/transactions before releasing the lock |
| Local succeeds, production drifts | Differences in DBMS/version/extensions/schema | Compare environments; do not assume one diff represents all of them |
| Application errors after adoption | ORM auto-DDL, startup migration, or misaligned schema contract | Establish a single migration owner and check app/schema compatibility |

## 18. Hands-On Exercise: Adopting a Legacy Database

Create two test databases on the same DBMS/version:

- `legacy_existing`: already contains manually created tables and data.
- `legacy_empty`: a fresh database with no business schema yet.

Practice in the following sequence:

1. Record DBMS version, schema, owner, encoding, timezone, and permissions.
2. Create sample `customer`, `orders`, and `order_item` tables with primary keys, foreign keys, and indexes.
3. Load sample data, including a duplicate/orphan case in a separate test run to observe data quality checks.
4. Use metadata catalogs and SQL to inventory tables, columns, constraints, indexes, views, and dependencies.
5. Use `generate-changelog` to create a draft baseline; review and refine it into an approved baseline.
6. On a copy of `legacy_existing`, run `validate`, compare the schema, and run `changelog-sync` for baseline-only.
7. Verify no DDL re-ran, `DATABASECHANGELOG` holds the exact baseline changesets, and the schema is unchanged aside from metadata.
8. On `legacy_empty`, run `update` with the baseline to build the schema from scratch.
9. Compare both databases using `diff`/metadata and queries; explain any discrepancies.
10. Add a new `addColumn` changeset and deploy it to both; confirm the baseline is not re-executed.
11. Simulate a drift case (missing index or different nullability) on a copy; determine the resolution workflow before syncing.
12. Perform a test snapshot/restore and record duration, recovery steps, limitations, and owners.

### Acceptance Checklist Before Bringing Production into Liquibase

- [ ] Database, DBMS, version, schema, owner, and environment are confirmed.
- [ ] Survey, runtime, and migration accounts are separated; least-privilege permissions are documented.
- [ ] Tables, columns, constraints, indexes, sequences, views, triggers, routines, partitions, extensions, and permissions within scope are inventoried.
- [ ] Database dependencies and consumers across applications, batch jobs, ETL, reports, and other services are identified.
- [ ] Duplicates, NULLs, orphans, value domains, lengths, precision, and temporal data are checked before adding constraints.
- [ ] Size, write load, replication, backup, restore, and lock/DDL risks are measured.
- [ ] Schema drift across dev/test/staging/production is compared and every difference is explained.
- [ ] Baseline is generated/reviewed from the canonical source; DBMS-specific objects are addressed.
- [ ] `changelog-sync` targets only the existing baseline and does not mark future changesets.
- [ ] Tested on snapshots: existing database uses sync, empty database uses update.
- [ ] `DATABASECHANGELOG` has stable identifiers/checksums/filenames; `DATABASECHANGELOGLOCK` is verified properly.
- [ ] `validate`, `status`, `diff`, and SQL preview are used appropriately.
- [ ] Changelogs are packaged and executed via a single mechanism with clear ownership across CLI/Spring Boot/CI/CD.
- [ ] A rehearsed and approved backup/restore or forward-fix plan is in place.
- [ ] Post-baseline, all schema/data changes go through new, reviewed changesets with tracked history.

**Conclusion:** Bringing an existing database under Liquibase begins with an **evidence-based survey**, not by running `update`. You must thoroughly understand the schema, data, dependencies, permissions, environment differences, and operational characteristics; then create a reviewed baseline, verify it matches the live database, and use scoped `changelog-sync` to record history without re-running DDL. Only when fresh databases can `update` from the same baseline and legacy databases are synced does the team have a safe foundation to manage subsequent changes with changesets, checksums, preconditions, and Spring Boot/CI/CD workflows in `DATABASE_SCHEMA_MIGRATION_LIQUIBASE`.
