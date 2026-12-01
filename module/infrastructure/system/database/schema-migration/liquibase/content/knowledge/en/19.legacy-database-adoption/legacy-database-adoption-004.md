# Reviewing Missed Objects, Data Types, and Dependencies

## 1. Why Does Legacy Database Adoption Require Reviewing More Than a Table List?

When bringing an existing database under Liquibase management, teams often start by comparing schemas and generating a baseline changelog. However, a comparison that only lists tables and columns can miss critical components: sequences, indexes, constraints, views, triggers, functions, procedures, synonyms, partitions, extensions, access permissions, or DBMS-specific objects. Some objects never appear in ORM models yet are actively used by background jobs, reports, or integration applications.

Another risk is that **two columns with the same name and apparent type do not necessarily carry the same data semantics**. For instance, a timestamp column may store local time in one database and UTC instants in another; a decimal column may differ in precision/scale; strings may differ in collation or comparison rules. Looking only at column names and broad types can lead migrations to truncate/round data, alter sort order, lose value range, or break queries.

Finally, objects do not exist in isolation. Views depend on tables; foreign keys depend on referenced keys; triggers depend on functions; tables may depend on sequences or custom types; applications depend on column names, privileges, views, and procedures. Authoring a changelog out of dependency order can cause deployments to fail even when every individual DDL statement is valid.

This lesson belongs to the **Legacy Database Adoption** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module covers managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. Here the focus is building a complete picture of **objects, data types, and dependency relationships** before considering a legacy database adopted.

After this lesson, learners will be able to:

1. Build an inventory covering both visible schema objects and easily missed objects.
2. Cross-check metadata across the live database, snapshots, and changelogs without assuming tools catch everything.
3. Analyze differences in data types, precision, NULLs, defaults, collations, and semantics.
4. Construct a dependency graph and order the creation, modification, and verification of objects.
5. Identify external database dependencies such as applications, batch jobs, reports, permissions, and integrations.
6. Create an evidence-backed Liquibase baseline, then manage ongoing changes without corrupting history.

## 2. Review Scope: An Inventory Is More Than Tables and Columns

A legacy database typically spans multiple object layers. List them by category, documenting schema, owner, purpose, management status, and verification source.

| Group | Objects to Inventory | Why Easily Missed |
|---|---|---|
| Data structures | Tables, columns, partitions, partitioned tables, temporary tables | May reside in another schema, be dynamically created, or differ across environments |
| Keys & constraints | Primary keys, unique, foreign keys, check, not null, exclusion constraints | Some tools display constraints attached to tables; names or definitions may not match expectations |
| Indexes | Regular indexes, unique indexes, partial/filtered indexes, expression indexes, covering indexes | Not every index is represented identically across DBMSs |
| Key generation | Sequences, identity, auto-increment, default next value | May be a standalone object or a column attribute |
| Views | Standard views, materialized views, indexed views | May depend on multiple tables, functions, or execution privileges |
| In-DB logic | Triggers, functions, stored procedures, packages, events, rules | May fall outside common change types or rely on procedural languages |
| Custom types | Domains, enums, composite types, arrays, user-defined types | Difficult to map directly to another DBMS |
| Namespaces & integration | Schemas, catalogs, synonyms, database links, extensions | Engine-, configuration-, or privilege-dependent |
| Security | Users/roles, grants, revokes, default privileges, row-level security, policies | Migrating schemas without permissions can break app access or over-grant |
| Operations | Partition maintenance, job schedulers, replication/CDC metadata, audits | May be managed by DBAs or external tools outside the changelog |

Not every object in this table is fully supported across all Liquibase versions via snapshots, diffs, or change types. The inventory goal is to record **what actually exists and its role**, and only then decide which objects Liquibase manages directly, which need custom SQL, which are managed by another tool, or which are out of scope.

### 2.1. Classifying Objects After Discovery

Assign a management status to each object:

- **Managed by Liquibase:** definition and changes live in the changelog.
- **Externally managed:** managed by another system, such as role provisioning or database platform tooling.
- **Generated/ephemeral:** auto-generated or temporary; not a stable baseline component.
- **Manual/DBA-controlled:** requires DBA workflows or dedicated SQL due to specificity, privileges, or risk.
- **Out of scope:** excluded for an explicit, documented reason with an owner and impact assessment.

Never ignore an object solely because a diff tool does not display it. Every "unmanaged" item needs a documented reason and accountable owner; otherwise, future changes could accidentally drop or break components unnoticed.

## 3. Data Sources to Uncover Missed Objects

No single source completely reflects a legacy database. Cross-check multiple sources:

| Source | Information Obtainable | Limitations |
|---|---|---|
| DBMS system catalogs/metadata | Physical objects, types, constraints, indexes, owners, and states | Requires sufficient read privileges; each DBMS has its own catalogs |
| <code>information_schema</code> | Standardized metadata subset for tables, columns, constraints, and views | Does not cover all DBMS-specific features |
| Liquibase snapshot/diff | Compares object types supported by Liquibase and snapshot generators | May omit object types, permissions, metadata, or vendor-specific differences |
| Schema dump/DDL export | Definitions exported by native tools | May contain sensitive details, owners, or settings unsuitable for direct changelog inclusion |
| Source code & ORM mappings | Columns, table names, sequences, native queries, and app mappings | Does not capture every object used indirectly by the application |
| SQL in repositories | Views, procedures, triggers, reporting queries, deployment scripts | May be outdated or no longer executed |
| Jobs/batch/ETL/BI | Queries outside the main request flow | Often reside in separate repositories or systems |
| DBA docs & ops history | Backup rules, partitioning, grants, extensions, and manual changes | May be stale; must be verified against live catalogs |
| Query logs/telemetry | Objects actually accessed during the observation window | Does not prove rare or periodic flows did not just fail to appear |

A query not appearing in logs over seven days does not mean it is unused; it may run only at month-end or quarter-end. The inventory must span an appropriate business cycle.

### 3.1. Checking Schema Scope and Read Privileges

Before comparing, record:

- Target database/catalog, host, DBMS, and version.
- Schemas included within the adoption scope.
- Default schema and identifier case-folding rules.
- User/role used to read metadata and the privileges that role holds.
- Include/exclude schema or object filters configured in the tool.
- Whether objects live in system schemas, application schemas, or integration schemas.

If the snapshot account lacks permission to see a schema or object, a "not found" result may simply reflect **insufficient privileges**, not that the object does not exist. Distinguish empty results from access errors and prove metadata coverage is complete.

## 4. Using Liquibase Snapshot, Diff, and Changelog Generation Properly

Liquibase offers capabilities to inspect database structure and compare two states. Depending on CLI version and integration mode, command names and flags may differ; the following examples illustrate common operations:

- **Snapshot:** records the state of snapshot-supported objects at runtime.
- **Diff:** compares a reference database against a target database and lists detected differences.
- **Diff changelog:** generates a draft changelog from detected differences.
- **Generate changelog:** produces a changelog describing existing structures readable by the tool.

Illustrative commands:

~~~bash
liquibase --defaults-file=./config/legacy.properties snapshot
liquibase --defaults-file=./config/legacy.properties diff
liquibase --defaults-file=./config/legacy.properties diff-changelog
liquibase --defaults-file=./config/legacy.properties generate-changelog
~~~

Confirm exact syntax via <code>liquibase --help</code> for your project's version. Illustrative commands do not guarantee every version shares identical names or flags.

### 4.1. Diff Is Not Complete Proof of Equivalence

Diff output depends on:

1. Object types supported by the snapshot generator.
2. Schemas and catalogs included in the comparison scope.
3. Metadata read privileges of the connecting account.
4. How identifiers, defaults, types, and DBMS expressions are normalized.
5. Include/exclude filters and comparison settings.
6. Ability to express differences using Liquibase change types.

Some differences may be normalized away or skipped because they cannot be compared portably; some objects cannot be snapshotted at all. Therefore, never treat a "no differences" message as certification that two databases are identical in every respect.

### 4.2. Reading Diff Output in Three Categories

| Category | Example | Action Required |
|---|---|---|
| Missing in target database | Missing table, column, FK, or view | Verify whether intentional or caused by unrun migrations |
| Extra in target database | Object absent from reference/changelog | Identify whether created by DBA, app, or another tool; avoid automatic deletion |
| Differing definition | Different type, precision, default, index, constraint, or view | Compare DDL and semantics; decide whether to fix or record an exception |

A diff changelog is a **draft for review**, not a production-approved changelog. Generated changes may omit triggers, grants, functions, index options, or vendor-specific definitions. Reviewers must cross-check against the inventory and application requirements.

### 4.3. Do Not Create a Baseline by "Test-Running `update`" on a Legacy Database

If the database already has the tables/objects described in the changelog, running <code>update</code> as if on an empty database can trigger "object already exists" errors or unwanted data/metadata alterations.

An adoption workflow typically involves:

1. Capturing the inventory and live schema state.
2. Authoring a baseline changelog describing the accepted state.
3. Reviewing the baseline against live catalogs and original DDL.
4. Using a history-sync mechanism like <code>changelog-sync</code> once the database is proven **already in the exact state described by the baseline changesets**.
5. Running post-baseline diff/validation to catch unmanaged discrepancies.

<code>changelog-sync</code> marks changesets in the selected scope as executed in Liquibase history without executing their changes. Consequently, if the baseline omits an index or constraint yet is synced anyway, history claims the changeset ran even though the object is missing. That is a dangerous mismatch.

Never use <code>changelog-sync</code> to bypass deployment errors; verify the schema beforehand, review filters/contexts/labels, and know exactly which changesets are being marked.

## 5. Reviewing Easily Missed Objects by Category

### 5.1. Constraints and Indexes

Do not merely record "the table has a primary key." Check:

- Which columns form the primary key and in what order?
- Which column combinations have unique constraints?
- Which schema/table/column do foreign keys point to; are there special <code>ON DELETE</code>/<code>ON UPDATE</code> rules?
- What expressions do check constraints use, and are any disabled or unvalidated?
- Is an index unique, partial/filtered, expression-based, include/covering, or using a specific operator class?
- Is the index in a valid/usable state? Is it backing a constraint or created specifically for queries?

For example, two databases both having an index named <code>idx_orders_status</code> does not prove equivalence. One index might be solely on <code>status</code> while the other is on <code>(tenant_id, status)</code>; one might include predicate <code>WHERE deleted_at IS NULL</code> while the other does not. Compare definitions and purpose.

### 5.2. Sequences and Value-Generation Mechanisms

Check whether keys are generated via:

- Standalone sequences and <code>nextval</code>.
- Identity columns.
- Auto-increment.
- Default expressions.
- Triggers assigning keys.
- Application-generated UUIDs or IDs.

Compare both current/next values and post-import synchronization procedures. If a sequence trails behind the maximum existing ID, the next insert will collide on keys. Conversely, resetting a sequence to `MAX(id)+1` while active writers are running can create race conditions.

### 5.3. Views, Materialized Views, and In-Database Logic

A view may depend on multiple tables, other views, functions, synonyms, or external schemas. Document:

- Full SQL definition, schema, and owner.
- Referenced tables/views/functions.
- Execution privileges and security invoker/definer mode per DBMS.
- Whether there is materialized data, indexes, or a refresh schedule.
- Whether the view is queried directly by the application or via an ORM.

Triggers and functions are frequently overlooked because they do not appear in table/column lists. A trigger writing audit rows or maintaining derived columns may enforce a critical business invariant. If the baseline omits it, the app may still boot while new records quietly stop being audited or calculated properly.

### 5.4. Partitions and Operationally Dependent Objects

For partitioned tables, the inventory must record:

- Parent/partitioned table and each existing partition.
- Range/list/hash rules and partition keys.
- Default partitions, and whether future partitions are created automatically or manually.
- Whether indexes/constraints are defined on the parent and propagated to partitions.
- Jobs that create, detach, archive, or drop partitions.

Do not treat each partition as an independent business table if Liquibase or the application manages them through the parent. Equally, do not ignore partitions simply because a diff tool shows the parent table without detailing all child partitions.

### 5.5. Roles, Grants, and Security Policies

A legacy database may rely on:

- `SELECT`/`INSERT`/`UPDATE`/`DELETE` privileges on tables or views.
- `EXECUTE` privileges on functions/procedures.
- Default privileges for newly created objects.
- Inherited roles, schema usage/create rights, and sequence privileges.
- Row-level security policies or view security.

Adopting only DDL while omitting grants can cut off application access after deployment. Conversely, over-granting permissions to "fix permission errors" introduces security risks. Identify permission owners and where grants are managed; not all roles/users necessarily belong in the application changelog.

## 6. Comparing Data Types: Identical Type Names Do Not Guarantee Identical Semantics

When comparing data types, do not read only generic names like <code>varchar</code>, <code>timestamp</code>, or <code>decimal</code>. Compare:

- Actual physical DBMS type.
- Precision, scale, length, and units of measure.
- Signed/unsigned, range, and NULL representation.
- Charset, collation, and comparison rules.
- Default expressions and generated/identity attributes.
- Conversion, rounding, timezone, and application serialization rules.

### 6.1. Integers and Numeric Types

| Aspect | Example Difference | Adoption Risk |
|---|---|---|
| Range | `SMALLINT`/`INTEGER`/`BIGINT` | IDs or counters overflow target type range |
| Signed/unsigned | Unsigned `BIGINT` vs. signed `BIGINT` | Half the value range or different upper bound |
| Decimal precision | <code>DECIMAL(10,2)</code> vs. <code>DECIMAL(12,4)</code> | Loss of fractional digits, overflow, or rounding |
| Float | `REAL`/`FLOAT`/`DOUBLE` | Representation precision errors; unsafe exact equality |
| Identity/sequence | Same `BIGINT` type but different ID allocation mechanism | ID collisions, sequence drift after import |

For monetary amounts, decimal types with agreed precision/scale are normally required; do not replace decimal with floating point simply because an ORM maps both to a numeric language type. Before narrowing precision, measure existing `MIN`/`MAX`, integer digit counts, and fractional digit counts.

### 6.2. Strings, Charsets, and Collations

A length of <code>VARCHAR(100)</code> may be measured in characters or bytes depending on the DBMS and column type. Charset and collation determine which characters can be stored, how strings sort, and uniqueness behavior.

Questions you must answer:

- Does the column use UTF-8 or another charset?
- Is length bounded in bytes or characters?
- Are comparisons case-sensitive or accent-sensitive?
- Does a unique index treat <code>ABC</code> and <code>abc</code> as duplicates?
- Do strings carry trailing spaces or special Unicode normalization rules?

A unique constraint can start failing after switching to another collation because values previously considered distinct become equal. Detect duplicates using the **target comparison rules** before converting.

### 6.3. Dates, Times, and Timezones

Never treat <code>DATE</code>, <code>TIME</code>, <code>TIMESTAMP</code>, and <code>TIMESTAMP WITH TIME ZONE</code> as equivalent:

- <code>DATE</code> may store calendar dates with no time component.
- Timestamps without timezone may store local time by application convention.
- Timestamps with timezone may represent absolute instants, though storage/display depends on the DBMS.
- An epoch integer column may be converted in application code.

Before changing types, determine whether the data represents an "instant in time" or "local calendar wall time." Check daylight saving behavior, session timezones, historical data, and application serialization/deserialization. Never retroactively tag old timestamps as UTC without verifying the original timezone.

### 6.4. Booleans, Enums, and Custom Types

One DBMS may represent booleans with a native type while another uses numbers or characters. An enum may be a custom type, a `CHECK` constraint, or a `VARCHAR` enforced by application rules. Domains, composites, arrays, JSON, UUID, XML, spatial, and binary types also have varying levels of support.

When migrating engines or standardizing schemas:

- List every existing enum value, including rare ones.
- Determine how NULLs, defaults, and unknown values are stored.
- Inspect actual JSON schemas/shapes if the application depends on internal structure.
- Check specialized indexes/operator classes or queries for JSON, arrays, and spatial data.
- Decide whether to keep custom types via vendor-specific SQL or convert to portable types.

Never convert an enum to `VARCHAR` and drop constraints without documenting valid values; doing so allows invalid data that the DBMS previously rejected.

## 7. Reconciling Data and Semantics, Not Just Column Types

Two columns with the exact same physical type can still differ in meaning:

- <code>amount</code> is VND in one database, yet cents in another.
- <code>status</code> uses numeric codes `1/2/3` here and strings <code>NEW/PAID/CANCELLED</code> elsewhere.
- <code>created_at</code> stores UTC in one system and local time in another.
- <code>is_deleted</code> may use `0/1` or NULL meaning undetermined.
- <code>customer_id</code> may be globally unique or unique only within a tenant.

Maintain a data dictionary recording:

| Attribute | Details to Record |
|---|---|
| Column & object name | Exact schema/table/column |
| Physical type | DBMS type, precision/scale/length |
| Nullability/default | Whether NULL is allowed and exact default expression |
| Value domain | Enum, range, pattern, or constraint |
| Units/meaning | Currency, timezone, status codes, tenant scope |
| Write sources | API, batch, ETL, triggers, imports |
| Read consumers | Services, reports, BI, integrations |
| Conversion rules | Mapping, rounding, normalization, fallback |
| Sign-off | Technical/business owner and evidence |

If semantics are still unclear, do not alter types or normalize data during baseline adoption. Log it as an exception with an owner and address it later in a separate, verified migration.

## 8. Building a Dependency Graph Between Objects

A dependency graph describes which objects must exist before others. Example:

~~~text
schema
  ├── custom type / domain
  ├── sequence
  └── parent table
        ├── primary key / unique
        ├── child table
        │     └── foreign key to parent table
        ├── index
        └── trigger → function
              └── view / procedure may reference table
~~~

This is a conceptual diagram; exact relationships depend on the DBMS and object. Some dependencies form cycles: two tables referencing each other, views/functions calling each other, or procedures referencing objects created later. Those cases require creating base structures first and adding constraints/definitions afterward, or using DBMS-appropriate placeholder syntax.

### 8.1. Dependency Types to Document

| Relationship | Example | Ordering / Considerations |
|---|---|---|
| Namespace → object | Schema containing tables, sequences, views | Namespace must exist first |
| Type → column | Domain/enum/composite type used in a column | Type must be created before table/column |
| Sequence → default/column | Default calls `nextval` on a sequence | Sequence and privileges must be ready |
| Parent key → FK | Child table references parent's PK/UNIQUE | Target key must exist and be compatible |
| Table/column → index | Index on one or more columns | Table/columns must exist |
| Table → trigger → function | Trigger invokes function on INSERT/UPDATE/DELETE | Function must exist before trigger |
| Table/view → view | View references tables or other views | Create in dependency order |
| Function → function | Function calls another function | Handle cycles and signatures |
| Object → grant | Role needs privileges on table/view/sequence | Object exists before grant; role must be provisioned |
| Partition parent → partition | Partition belongs to partitioned table | Parent, partition key, and rules must match |

### 8.2. Circular Dependencies and Splitting Migrations

Suppose <code>employee.manager_id</code> references <code>employee.id</code> in the same table. Self-references can usually be added once the table and primary key exist. For two mutually referencing tables A and B, you can:

1. Create both tables first, initially without FKs.
2. Create the required primary/unique keys.
3. Add the FKs in a changeset once both sides exist.
4. Verify data and deployment order.

Do not try to stuff all objects and constraints into one giant changeset to avoid managing dependencies. Splitting into verifiable states makes it clear exactly where any failure occurred.

### 8.3. Dependencies Outside the Database

The dependency graph does not contain only DB objects. Add:

- APIs/services reading or writing tables.
- ORM entities and mappings.
- ETL jobs, batch imports, and scheduled tasks.
- Dashboards, stored reports, and BI queries.
- CDC, replication, data warehouses, and consumers.
- Permissions for runtime users and migration users.
- Backup, archive, and partition maintenance scripts.

A table might never be touched directly by the primary service yet still be read by a month-end reporting system. Missing that dependency may go unnoticed in staging and trigger an incident at close-of-books.

## 9. Object SQL Definitions and DBMS Differences

During database adoption, preserve the actual DDL or an equivalent representation detailed enough for reviewers to verify. For specialized objects, snapshot/diff may not capture the entire definition.

### 9.1. Attributes to Compare

| Object | Details to Cross-Check |
|---|---|
| Table | Column order when significant, type, nullability, default, generated/identity, partitions, storage options |
| Constraint | Type, columns, order, expression, name, enabled/validated state |
| Index | Uniqueness, columns/expressions, ASC/DESC order, predicate, include columns, method, tablespace |
| View | Full SQL, dependencies, security mode, check option |
| Trigger | Event, timing, row/statement, condition, function/body, enabled state |
| Function/procedure | Signature, return type, language, body, volatility/security/execute privilege |
| Sequence | Start, increment, min/max, cache, cycle, current value, and column linkage |
| Grant/policy | Principal, privilege, scope, inheritance, and predicate |

Identical names do not prove identical definitions. For instance, a trigger may exist yet be disabled; an index may exist yet be invalid; an FK may exist yet not have validated historical data.

### 9.2. Identifiers and Case Sensitivity

Identifier rules vary across DBMSs. PostgreSQL folds unquoted identifiers to lowercase; Oracle typically folds to uppercase; MySQL depends on OS, filesystem, and configuration; SQL Server is affected by collation. Names displayed by a tool may already be normalized.

In the inventory, record:

- Schema/table/column names shown in the catalog.
- Names written in SQL/ORM.
- How quoting is applied.
- <code>objectQuotingStrategy</code> rules if the changelog uses Liquibase.

Do not convert CamelCase to snake_case during baseline adoption without checking existing queries and applications. Renaming objects is a separate migration affecting every dependency.

## 10. Examples of Reviewing Data Types and Live Data

### 10.1. Decimal Precision/Scale

Suppose a legacy database has column <code>invoice.amount DECIMAL(18,4)</code>, whereas the new model defines <code>DECIMAL(12,2)</code>. Before narrowing:

~~~sql
SELECT
    MAX(ABS(amount)) AS max_abs_amount,
    COUNT(*) AS row_count
FROM invoice;
~~~

This query checks magnitude, but it is not enough to determine whether fractional digits will be lost. You must also measure fractional digit counts and check for values exceeding target precision. Exact query syntax to count decimal places depends on the DBMS and data type.

Never alter a type with a simple `ALTER TABLE` if rounding or overflow is possible. Test on a data copy, compare before/after values, and retain original values when recovery might be needed.

### 10.2. Detecting String Values Outside Valid Domains

Suppose the new application only accepts <code>NEW</code>, <code>PAID</code>, <code>CANCELLED</code>, while the legacy database may hold other codes:

~~~sql
SELECT status, COUNT(*) AS row_count
FROM customer_order
GROUP BY status
ORDER BY status;
~~~

Cross-check results with the data dictionary and application code. Never delete or arbitrarily map unfamiliar values to <code>NEW</code> just to add a `CHECK` constraint. Unrecognized values must be verified with the business owner.

### 10.3. Detecting NULLs and Defaults

~~~sql
SELECT
    COUNT(*) AS total_rows,
    SUM(CASE WHEN created_at IS NULL THEN 1 ELSE 0 END) AS null_created_at
FROM customer_order;
~~~

Distinguish between:

- Nullable column that currently happens to contain no NULLs.
- `NOT NULL` column in metadata.
- Column with a database-level default.
- Application populating a value while the DB has no default.

These states behave differently when legacy/new apps, ETL, or direct SQL scripts execute `INSERT`.

## 11. From Inventory to a Liquibase Baseline

A safe adoption workflow should follow these steps:

### Step 1 — Freeze Scope and Record Ground Truth

Lock in the database/schema, DBMS/version, list of owners, and metadata read privileges. Save point-in-time snapshots, DDL exports, or catalog reports, while logging any ongoing manual operations.

If the database keeps changing during inventory, have a way to pinpoint snapshot timestamps and changes occurring afterward. Never compare an old DDL file against current state and conclude there is no drift.

### Step 2 — Build Inventory and Dependency Graph

Record all objects, data types, states, owners, dependencies, and verification sources. Flag objects not supported by Liquibase snapshots or lacking matching change types.

### Step 3 — Compare and Classify Discrepancies

Use snapshot/diff within supported bounds, then cross-check catalogs, DDL exports, source code, and jobs. Distinguish:

- Intentional differences.
- Drift from manual changes.
- Objects missing from the changelog.
- Unused objects awaiting a drop decision.
- Potentially lossy data type differences.

### Step 4 — Design the Baseline in Dependency Order

Author the changelog in logical order: schemas/types/sequences, base tables and keys, indexes/constraints, views/functions/triggers, and permissions per governance policy. For circular dependencies, separate object creation from constraint attachment.

### Step 5 — Review the Baseline and Verify Against the Live Database

Review the generated SQL and corresponding DDL. Run on an empty database or test copy to confirm the baseline reproduces the expected state. Compare the post-deployment result against the source database using `diff` and supplemental catalog queries.

### Step 6 — Sync History for Legacy Databases

Only after proving the live database matches the baseline, use a mechanism such as <code>changelog-sync</code> to mark the baseline changesets as applied. Carefully verify contexts, labels, DBMS filters, and targeted changesets.

### Step 7 — Continue Managing Changes

The baseline changelog becomes a historical milestone. New changes should be added as new changesets; never modify deployed changesets to absorb drift. Maintain periodic diff checks to detect out-of-band Liquibase changes.

## 12. Structure of an Auditable Inventory Report

An adoption report should include at minimum:

| Field | Content |
|---|---|
| Object ID | DBMS, schema, object type, and full name |
| Definition | DDL or metadata sufficient for reconstruction/comparison |
| Data type details | Type, precision/scale/length, collation, timezone, default, NULL |
| Dependencies | Dependent DB objects and services/jobs/apps |
| Runtime usage | Read/write sources, frequency, peak/periodic windows |
| Ownership | Accountable business/engineering team and DBA |
| Management method | Liquibase, custom SQL, DBA, another platform, or out of scope |
| Snapshot evidence | Timestamp, tool/version, schema scope, principal, and filters |
| Risk | Data loss, locks, incompatibility, security, or drift |
| Decision | Keep as-is, bring into baseline, convert, replace, or drop |
| Validation | How correctness of object/type/dependency is proved post-deploy |

Never include secrets, passwords, or credentials in reports. For sensitive objects, store DDL/metadata according to organizational access policies.

### 12.1. Example Inventory Entry

| Field | Illustrative Value |
|---|---|
| Object | <code>sales.customer_order.status</code> |
| Type | <code>VARCHAR(16)</code>, nullable, no DB default |
| Values | <code>NEW</code>, <code>PAID</code>, <code>VOID</code>, <code>UNKNOWN_LEGACY</code> |
| Dependencies | Orders API, settlement job, end-of-day reports |
| Risk | New application does not recognize <code>UNKNOWN_LEGACY</code> |
| Decision | Keep unchanged in baseline; business mapping is a separate migration |
| Evidence | Catalog, DDL export, value distribution query, and source references |

This entry shows a column is more than a name and type. Rare values and end-of-day jobs can determine the compatibility of the entire adoption effort.

## 13. Common Review Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Inventorying only tables/columns | Misses triggers, sequences, views, procedures, grants | Use an object-type checklist and verify against catalogs |
| Snapshotting with an under-privileged role | Missing schemas/objects mistaken for non-existence | Verify metadata read rights and schema scope |
| Blindly trusting diff "no differences" | Misses unsnapshotted objects or unexpressed differences | Cross-check DDL exports, catalogs, and external DB dependencies |
| Running generated changelog straight on legacy DB | "Object exists" errors or unintended changes | Review baseline and use a verified history-sync workflow |
| Baseline changelog missing indexes/constraints | Liquibase assumes state is managed while DB diverges | Compare definitions, not just object names |
| Comparing types by generic name only | Loss of precision, timezone, collation, or signed range | Compare full attributes and test data conversion |
| Ignoring current sequence values | Post-import inserts collide on IDs | Check current/next values and sync procedures |
| Omitting triggers/functions | Audit logging or derived column updates stop working | Inspect DDL and actual callers |
| Omitting grants or RLS policies | App loses access or ends up over-privileged | Manage grants/policies under clear ownership |
| Missing periodic job dependencies | Failures surface only at month-end/quarter-end | Cover full operational cycles and long-enough telemetry |
| Ordering changesets out of dependency order | FK/view/trigger creation fails | Build dependency graph; separate creation from attachment |
| Equating NULL with default | Legacy app `INSERT`s behave differently | Verify metadata and test each write path |
| Renaming/retyping during baseline | Too many changes obscure original state | Baseline first; perform conversions in separate changesets |
| Running `changelog-sync` before baseline matches | `DATABASECHANGELOG` diverges from physical schema | Sync only after verifying each object category |

## 14. Integrating with Spring Boot and CI/CD

In Spring Boot, applications typically access databases via ORM, JDBC, native queries, stored procedures, or multiple datasources. ORM mappings are one inventory input, but they cannot replace a DB inventory: ORMs do not necessarily know about triggers, specialized indexes, permissions, DBA jobs, or tables read solely by reporting.

### 14.1. Application Dependency Sources to Review

- ORM entities, embeddables, relationships, and naming strategies.
- Native SQL, JPQL, stored procedure calls, and view mappings.
- Batch jobs, scheduled tasks, and external migration scripts.
- Reports, BI, ETL, CDC, and data consumers.
- Datasource configs, default schemas, search paths, and migration users.
- Older application versions still running during rolling deployments.

If the application uses multiple datasources, ensure you know which changelog manages which database. Never allow a baseline to run against the wrong datasource due to a misresolved Spring profile URL.

### 14.2. Adoption Pipeline

~~~text
Finalize database + DBMS/version + schema scope
                 |
                 v
Read catalog / export DDL / snapshot
                 |
                 v
Inventory objects + data types + dependencies
                 |
                 v
Cross-check source code / jobs / permissions / reports
                 |
                 v
Diff + classify missing / extra / differing definitions
                 |
                 v
Design baseline + review in dependency order
                 |
                 v
Test reconstruction on a test database
                 |
                 v
Compare post-test state + sign-off
                 |
                 v
Changelog-sync on verified legacy database
                 |
                 v
Periodic diff/validation to detect drift
~~~

The pipeline should archive Liquibase version, JDBC driver, DBMS version, artifact/changelog digest, snapshot timestamp, and schema/filter lists. Never store only the generated changelog file and call adoption complete.

### 14.3. Post-Baseline: Detecting Drift

Run periodic diffs between the live database and the reference/changelog or canonical schema as appropriate. Classify findings:

- Approved drift not yet recorded in the changelog.
- Drift from emergency DBA intervention.
- Drift from an application or tool auto-creating objects.
- Unexpected divergence or signs of out-of-process changes.

Never auto-generate a changeset and push it straight to production merely because `diff` detected a difference. First establish which object is canonical and who owns the change.

## 15. Legacy Database Adoption Completion Checklist

- [ ] DBMS, version, database/catalog, schema, and metadata read permissions are documented.
- [ ] Inventory includes tables, columns, partitions, constraints, indexes, sequences, views, triggers, functions, procedures, types, synonyms, extensions, and relevant grants.
- [ ] Objects unsupported by snapshot/diff have supplemental inventory checks.
- [ ] Temporary, generated, externally managed, and out-of-scope objects have owners/reasons.
- [ ] Data types compared for precision/scale/length, signedness, collation, charset, timezone, defaults, identity, and NULLs.
- [ ] Data dictionary records value domains, units, and key business semantics.
- [ ] Checked for rare values, duplicates, NULLs, orphans, and potential data loss during type conversion.
- [ ] Dependency graph includes DB relationships and apps/jobs/reports/integrations.
- [ ] Baseline ordered by dependencies with circular dependencies resolved.
- [ ] Vendor-specific DDL, triggers/functions, permissions, and constraint/index states reviewed.
- [ ] Generated changelog is not considered complete without cross-checking catalogs and source.
- [ ] A test database can be recreated from the baseline and matches the expected state.
- [ ] `changelog-sync` is executed only after the legacy schema matches the approved baseline.
- [ ] Post-sync, `DATABASECHANGELOG` and physical objects are consistent.
- [ ] Periodic diff/drift check process, resolution owner, and evidence retention are in place.

## 16. Conclusion

Adopting a legacy database with Liquibase does not stop at generating a changelog from a table list. You must inventory **all objects**, compare **data types and semantics**, and understand **dependencies across DB objects and the applications/jobs consuming them**. Snapshots, diffs, and generated changelogs accelerate the work but have limits around permissions, scope, object types, and expressiveness; they must be cross-checked against catalogs, DDL, source code, and operational evidence.

A reliable workflow is **define scope → inventory → analyze types/data → build dependency graph → review baseline → test reconstruction → verify legacy schema → sync history → monitor drift**. Only when critical objects, data types, and dependencies are fully accounted for is the database truly ready for long-term management with changelogs, changesets, preconditions, checksums, and CI/CD pipelines.
