# Creating, Modifying, and Dropping Indexes

An **index** is a data structure that helps the database locate, filter, sort, or join records more efficiently under appropriate conditions. In Liquibase, creating, modifying, and dropping indexes are all **schema changes managed by changesets**, with deployment ordering, history, verification capability, and a rollback strategy. An index can speed up one query while increasing `INSERT`/`UPDATE`/`DELETE` cost, build time, and storage usage; therefore, never create an index blindly just because a query looks slow.

This lesson belongs to the **Constraints and Indexes** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. Within the module scope, learners manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and integration with Spring Boot or CI/CD. The focus here is representing the lifecycle of an index in Liquibase, adjusting designs without editing deployed history, verifying performance impact, and recovering when needed.

## 1. Why Manage Indexes Through Migrations?

Suppose the `orders` table has millions of records. The application frequently fetches a customer's orders, filters by status, and sorts by creation time:

~~~sql
SELECT id, status, created_at
FROM orders
WHERE customer_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 20;
~~~

Without an appropriate index, the database may have to read many rows before filtering and sorting. A suitable index can help quickly locate matching rows and reduce sorting work. However, actual effectiveness depends on data distribution, selectivity, table size, DBMS version, and the real query plan.

Putting indexes into Liquibase gives the team:

- **History:** knowing which changeset created/dropped an index and which environments ran it.
- **Ordering:** indexes are only created after prerequisite tables, columns, or data are ready.
- **Verification:** using preconditions and catalog queries to confirm state.
- **Recoverability:** previewing SQL and preparing rollbacks or forward-fixes when a migration fails checks.
- **Multi-environment coordination:** sharing the same changelog while testing separately on empty and data-populated databases.

**Note:** Liquibase does not decide which index is optimal for you. The migration author must rely on workload analysis and measurements; Liquibase manages *how the change is deployed*.

## 2. Concepts: Regular Indexes, Unique Indexes, and Constraints

Not all indexes are alike.

| Type | Purpose | Key Considerations |
|---|---|---|
| Regular index | Assists searching, joins, filtering, sorting | Does not prohibit duplicate data |
| Multi-column (composite) index | Supports queries filtering/sorting across multiple columns in order | Column order is a design decision |
| Unique index | Requires index key values not to duplicate per DBMS rules | Handling of NULLs, collation, and expressions varies by DBMS |
| Index backing PRIMARY KEY / UNIQUE constraint | Enforces database integrity constraints | Should not be dropped/altered independently while ignoring the linked constraint |
| DBMS-specific index | Partial, expression, GIN, GiST, full-text, filtered, etc. | May require custom SQL and testing on the specific DBMS |

A **PRIMARY KEY** or **UNIQUE constraint** is a data integrity rule, whereas an index is a structure serving lookup/enforcement. On PostgreSQL, primary keys and unique constraints normally have database-managed backing indexes. Adding another identical index wastes space and slows down writes.

In Liquibase, if the goal is a business rule like "email must be unique," evaluate **addUniqueConstraint** or `unique=true` under the matching mechanism rather than thinking only of a performance index. If the goal is speeding up queries, use **createIndex**. Depending on the DBMS, unique indexes and unique constraints may not be completely equivalent regarding metadata, NULLs, deferred constraints, or eligibility as foreign key targets.

## 3. Creating Indexes with createIndex

Liquibase provides the **createIndex** change type to define indexes in a structured way. YAML example creating an index on `customer_id` of the `orders` table:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-001-idx-orders-customer
      author: database-team
      changes:
        - createIndex:
            indexName: idx_orders_customer_id
            tableName: orders
            columns:
              - column:
                  name: customer_id
~~~

Key parts:

- **changeSet.id** and **author** identify the change in history.
- **indexName** is the team-managed index name.
- **tableName** identifies the indexed table.
- **columns** declares one or more columns and their **order**.

If the table resides in a specific schema, include **schemaName** when supported by the change type and verify the schema path on the target database:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-002-idx-app-orders-status
      author: database-team
      changes:
        - createIndex:
            schemaName: app
            tableName: orders
            indexName: idx_orders_status
            columns:
              - column:
                  name: status
~~~

This example assumes the `app` schema and `app.orders` table already exist. A prerequisite migration creating the schema/table, or an official bootstrap workflow, must precede index creation.

### 3.1. Equivalent XML Example

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      http://www.liquibase.org/xml/ns/dbchangelog
      http://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <changeSet id="20261119-003-idx-orders-created" author="database-team">
        <createIndex
            tableName="orders"
            indexName="idx_orders_created_at">
            <column name="created_at"/>
        </createIndex>
    </changeSet>
</databaseChangeLog>
~~~

Merely switching from YAML to XML does not alter principles: the index must still be DBMS-compatible and created in proper migration order. Generated SQL may vary by Liquibase version, JDBC driver, and database.

## 4. Designing Indexes from Queries, Not Column Lists

Before adding an index, identify the **target query** and usage conditions.

For example:

~~~sql
SELECT id, created_at
FROM orders
WHERE customer_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 20;
~~~

One candidate could be a composite index:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-004-idx-orders-customer-status-created
      author: database-team
      changes:
        - createIndex:
            tableName: orders
            indexName: idx_orders_customer_status_created
            columns:
              - column:
                  name: customer_id
              - column:
                  name: status
              - column:
                  name: created_at
~~~

This column order is a **candidate to benchmark**, not an absolute recommendation. It places equality-filtered columns first, followed by the sort column. The DBMS may still choose another index or require a sort depending on sort direction, query range, statistics, and selectivity.

### 4.1. Column Order in Composite Indexes

Many B-tree indexes benefit from leading columns. An index on `(customer_id, status, created_at)` is often useful for queries filtering on `customer_id` and `status`; do not assume it performs equally well for queries filtering **only** on `created_at`.

Questions to answer:

1. Which columns does the query filter using equality, range, or prefix predicates?
2. Do sort order and `LIMIT` matter?
3. What is the data distribution? Does `status` have too few distinct values, giving low selectivity?
4. Can the query leverage an existing index?
5. How much overhead do writes incur to maintain the index?

Never create a separate index on every column assuming that is optimal. Redundant indexes inflate storage, I/O, and write overhead.

### 4.2. Indexes for Foreign Keys

In PostgreSQL, an index supporting a foreign key on the **referencing (child) table** is not always created automatically. For instance, `orders.customer_id` references `customers.id`; an index on `orders.customer_id` can help joins or when deleting/updating `customers` rows requires the database to check related `orders` rows.

Inspect existing indexes before creating one: a composite index starting with `customer_id` may already cover this case. The referenced side is usually already backed by a primary/unique key, so avoid creating unnecessary duplicates.

## 5. Adding Preconditions and Rollback When Creating Indexes

To avoid blindly applying changes to databases with prior history or manual modifications, add preconditions:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-005-idx-orders-customer
      author: database-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: orders
        - columnExists:
            tableName: orders
            columnName: customer_id
        - not:
            - indexExists:
                tableName: orders
                indexName: idx_orders_customer_id
      changes:
        - createIndex:
            tableName: orders
            indexName: idx_orders_customer_id
            columns:
              - column:
                  name: customer_id
      rollback:
        - dropIndex:
            tableName: orders
            indexName: idx_orders_customer_id
~~~

Here:

- `tableExists` and `columnExists` verify prerequisite objects.
- `not`/`indexExists` requires that an index with the planned name does not yet exist.
- `onFail=HALT` blocks the change if the state is unexpected.
- `rollback` specifies dropping the newly created index.

**If an index already exists yet Liquibase has not recorded the changeset, do not automatically switch `onFail` to `MARK_RAN`.** Matching index names do not prove that columns, column order, index type, expressions, predicates, or uniqueness match the intended design. Inspect the actual definition and follow a verified sync/baseline procedure.

Metadata preconditions can incur snapshot overhead, especially on databases with many objects. Use them where helpful and measure runtime on representative environments; avoid piling up redundant checks.

## 6. Unique Indexes and Pre-Creation Data Checks

If an index must be unique, declare the `unique` attribute on `createIndex` when supported by your Liquibase version and DBMS:

~~~xml
<changeSet id="20261119-006-idx-customer-email-unique" author="database-team">
    <createIndex
        tableName="customer"
        indexName="ux_customer_email"
        unique="true">
        <column name="email"/>
    </createIndex>
    <rollback>
        <dropIndex tableName="customer" indexName="ux_customer_email"/>
    </rollback>
</changeSet>
~~~

**Pre-check point:** check whether existing data has duplicate keys. If creating a unique index on `email` when two records share the same email, DDL will fail. Use exploratory SQL:

~~~sql
SELECT email, COUNT(*) AS occurrences
FROM customer
WHERE email IS NOT NULL
GROUP BY email
HAVING COUNT(*) > 1;
~~~

This is a diagnostic query; with personal data, never print real email addresses into public logs. Duplicate data handling must be decided by business rules—never delete rows randomly just to make a migration pass.

If the goal is enforcing data uniqueness, compare against **addUniqueConstraint** and DBMS behavior before deciding. On PostgreSQL, a `UNIQUE` constraint already creates a backing index; adding an identical unique index creates redundancy.

**NULLs:** DBMSs differ on how NULL is treated in unique indexes/constraints; even within PostgreSQL, version-specific options alter behavior. Therefore, never assume a unique index makes a column `NOT NULL`. If `email` is mandatory, manage `NOT NULL` separately or design accordingly.

## 7. "Changing an Index" Can Mean Three Different Operations

In practice, a request to "change an index" can mean one of three things:

1. **Renaming** the index while keeping its definition unchanged.
2. **Changing the structure** of the index: columns, column order, index type, uniqueness, or filter predicate.
3. **Rebuilding/repairing** the index due to bloat, corruption, or storage parameter changes.

These three cases carry different risk profiles and SQL. **Never edit an already-deployed index-creation changeset to change its definition.** If changeset `001` is already recorded in `DATABASECHANGELOG`, editing it triggers a checksum mismatch and usually does not alter the existing index anyway. Write a **new changeset** expressing the forward transition.

### 7.1. Renaming an Index

An index name may need changing to align naming conventions. Some DBMSs provide dedicated rename commands; do not assume a universal `renameIndex` change type works identically across all Liquibase/DBMS versions.

**PostgreSQL** example, on a regular index independent of any constraint:

~~~sql
ALTER INDEX public.idx_orders_customer_id
RENAME TO idx_orders_customer;
~~~

Wrap DBMS-specific SQL inside a changeset:

~~~xml
<changeSet
    id="20261119-007-rename-orders-index"
    author="database-team"
    dbms="postgresql">
    <sql>
        ALTER INDEX public.idx_orders_customer_id
        RENAME TO idx_orders_customer;
    </sql>
    <rollback>
        <sql>
            ALTER INDEX public.idx_orders_customer
            RENAME TO idx_orders_customer_id;
        </sql>
    </rollback>
</changeSet>
~~~

The command above assumes the old index exists, the new name is unused, and the account has appropriate privileges. Check those prerequisites before running. Renaming an index can affect monitoring scripts, operational runbooks, documentation, and tools referencing the old name; update those in the release plan.

**Do not treat an index managed by a PRIMARY KEY/UNIQUE constraint as a standalone index.** On PostgreSQL, renaming a constraint-backed index can affect or conflict with constraint naming; if the goal is renaming a constraint, evaluate `ALTER TABLE ... RENAME CONSTRAINT` and test on your exact DBMS/version.

### 7.2. Changing Index Columns or Structure

You cannot turn an old index on `(customer_id)` into a new index on `(customer_id, status)` merely by renaming it. That is a definition change and usually requires creating a new index and then retiring the old one.

A safer transition workflow is:

1. Create the **new** index in a new changeset, with a new name and desired definition.
2. Verify the build finishes and the database actually has a valid index.
3. Test query plans/performance for the target workload.
4. Once confirmed that the system uses the new index and the old index is no longer needed, use another changeset to drop the old index.
5. Keep clear rollback/forward-fix plans for each phase.

Example (changeset in the **release creating the new index**, not yet dropping the old index):

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-008-create-new-orders-index
      author: database-team
      changes:
        - createIndex:
            tableName: orders
            indexName: idx_orders_customer_status
            columns:
              - column:
                  name: customer_id
              - column:
                  name: status
      rollback:
        - dropIndex:
            tableName: orders
            indexName: idx_orders_customer_status
~~~

After benchmarking and approval, **a changeset in a subsequent release** can drop `idx_orders_customer_id`. Avoid creating the new index and immediately dropping the old one in the same step merely because changelog syntax allows it: on large tables, doing so can cause load spikes, locks, or query regressions.

### 7.3. Rebuilding Is Not the Same as Renaming or Changing Columns

A rebuild may be required when an index suffers bloat, needs storage parameter changes, or has operational issues. PostgreSQL offers `REINDEX` variants; concurrent options and transaction restrictions vary by version. This operation requires scheduling and evaluating privileges, disk space, locks, and realistic rollback; never treat rebuilding as a change type to repeat arbitrarily at startup.

If the real goal is query tuning, start with `EXPLAIN`, statistics, and existing indexes before deciding to rebuild or create new ones.

## 8. Expression Indexes, Partial Indexes, and PostgreSQL-Specific SQL

Not every index type is conveniently expressed using standard `createIndex`. For example, PostgreSQL supports expression indexes:

~~~sql
CREATE INDEX idx_customer_lower_email
ON public.customer (LOWER(email));
~~~

It can accelerate queries filtering on the matching expression:

~~~sql
SELECT id
FROM public.customer
WHERE LOWER(email) = 'support@example.test';
~~~

A **partial index** indexes only rows matching a predicate:

~~~sql
CREATE INDEX idx_orders_paid_created
ON public.orders (created_at)
WHERE status = 'PAID';
~~~

These are two **PostgreSQL-specific** examples. Use SQL inside a changeset with the matching `dbms` filter when standard change types or your Liquibase version do not directly express the desired feature:

~~~xml
<changeSet
    id="20261119-009-partial-paid-index"
    author="database-team"
    dbms="postgresql">
    <sql>
        CREATE INDEX idx_orders_paid_created
        ON public.orders (created_at)
        WHERE status = 'PAID';
    </sql>
    <rollback>
        <sql>DROP INDEX public.idx_orders_paid_created;</sql>
    </rollback>
</changeSet>
~~~

Points requiring caution:

- A partial index is only useful if query predicates allow the optimizer to prove the query falls within the indexed subset; not every logically equivalent expression is recognized identically by the planner.
- Expression indexes can increase write overhead because the DBMS must evaluate the expression while maintaining the index.
- Syntax, capabilities, and rollback strategies must be tested on the exact PostgreSQL version.
- Constraint-backing indexes must never be replaced with partial indexes without re-evaluating data integrity rules.

## 9. Creating Indexes on Large Tables: CREATE INDEX CONCURRENTLY

In PostgreSQL, standard index creation can block write operations. On large tables serving live traffic, consider **CREATE INDEX CONCURRENTLY** to reduce write blocking during index builds.

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_created_at
ON public.orders (created_at);
~~~

However, this is **not a free operation**: it usually takes longer and consumes more I/O, involves extra transaction wait phases, still uses CPU and disk, and can affect overall workload.

An important PostgreSQL technical requirement: `CREATE INDEX CONCURRENTLY` **cannot run inside a transaction block**. With Liquibase, use a SQL changeset and set `runInTransaction=false` when compatible with your runtime/DBMS:

~~~xml
<changeSet
    id="20261119-010-idx-orders-created-concurrently"
    author="database-team"
    dbms="postgresql"
    runInTransaction="false">
    <sql>
        CREATE INDEX CONCURRENTLY idx_orders_created_at
        ON public.orders (created_at);
    </sql>
    <rollback>
        <sql>
            DROP INDEX CONCURRENTLY public.idx_orders_created_at;
        </sql>
    </rollback>
</changeSet>
~~~

**Critical constraints:**

- Keep this non-transactional changeset focused solely on the required operation; avoid bundling unrelated SQL. If it fails partway through, changes will not automatically roll back as an atomic transaction.
- In PostgreSQL, a failed `CONCURRENTLY` index build can leave behind an **INVALID** index that still occupies disk space and incurs maintenance overhead. Check for and clean up invalid indexes before retrying.
- `DROP INDEX CONCURRENTLY` also has its own restrictions, such as not running inside a transaction block and not supporting every index type; test rollback in a dedicated environment.
- Other DBMSs have different online index creation syntax, locking, and privileges; never copy PostgreSQL syntax verbatim to MySQL/Oracle/SQL Server.
- Never assume Liquibase's structured `createIndex` automatically converts into `CREATE INDEX CONCURRENTLY` simply because you connect to PostgreSQL.

### 9.1. Checking for INVALID Indexes in PostgreSQL

In a lab, query metadata to inspect index status:

~~~sql
SELECT
    n.nspname AS schema_name,
    t.relname AS table_name,
    i.relname AS index_name,
    x.indisvalid AS is_valid,
    x.indisready AS is_ready
FROM pg_catalog.pg_index x
JOIN pg_catalog.pg_class i ON i.oid = x.indexrelid
JOIN pg_catalog.pg_class t ON t.oid = x.indrelid
JOIN pg_catalog.pg_namespace n ON n.oid = t.relnamespace
WHERE n.nspname = 'public'
  AND t.relname = 'orders'
ORDER BY i.relname;
~~~

If an index is invalid, never assume the index name's presence means the migration succeeded. Check build logs, active transactions, disk capacity, and follow a proper `DROP`/`REINDEX` procedure. Remediation actions must be managed as controlled changes rather than manually editing `DATABASECHANGELOG`.

## 10. Dropping Indexes with dropIndex

In Liquibase, **dropIndex** removes an index when it is no longer needed, has been replaced, or imposes excessive maintenance cost.

XML example:

~~~xml
<changeSet id="20261119-011-drop-old-index" author="database-team">
    <dropIndex
        tableName="orders"
        indexName="idx_orders_customer_id"/>
    <rollback>
        <createIndex
            tableName="orders"
            indexName="idx_orders_customer_id">
            <column name="customer_id"/>
        </createIndex>
    </rollback>
</changeSet>
~~~

Equivalent YAML example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-011-drop-old-index
      author: database-team
      changes:
        - dropIndex:
            tableName: orders
            indexName: idx_orders_customer_id
      rollback:
        - createIndex:
            tableName: orders
            indexName: idx_orders_customer_id
            columns:
              - column:
                  name: customer_id
~~~

This example assumes the old index was indeed a simple regular index on `customer_id`, not backing any constraint. If the index actually had multiple columns, a predicate, or special attributes, a rollback creating a single-column index is **not equivalent**. Before writing the rollback, record the exact definition and recreate it completely.

**Do not expect dropIndex to have a complete automatic rollback.** Dropping an index discards its definition unless preserved in the changelog and version control. For specialized SQL indexes, rollback must generally use matching SQL.

### 10.1. Do Not Arbitrarily Drop Constraint-Backing Indexes

If an index was created/managed by a `PRIMARY KEY` or `UNIQUE` constraint, `dropIndex` may be rejected by the DBMS or break integrity if mishandled. When the goal is removing `UNIQUE` or `PRIMARY KEY`, use the proper **dropUniqueConstraint** or **dropPrimaryKey** change types after checking dependencies and data rules rather than treating it as pure performance tuning.

Before dropping an index, verify whether it is used by:

- Any mandatory constraint.
- Any critical query, `JOIN`, or `ORDER BY`.
- A child-side foreign key or parent-table `DELETE`/`UPDATE` checks.
- Infrequent yet critical reporting, batch jobs, or operational workflows.

An index absent from recent usage stats is not necessarily useless: statistics may have been reset, rare workloads may not have run yet, or the optimizer may start using it as data volume/conditions shift.

## 11. Preconditions When Dropping Indexes and the Risk of MARK_RAN

You can verify an index exists before dropping it:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-012-drop-orders-old-index
      author: database-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - indexExists:
            tableName: orders
            indexName: idx_orders_customer_id
      changes:
        - dropIndex:
            tableName: orders
            indexName: idx_orders_customer_id
      rollback:
        - createIndex:
            tableName: orders
            indexName: idx_orders_customer_id
            columns:
              - column:
                  name: customer_id
~~~

This condition surfaces a clearer error when a migration expects an index that the database lacks. However, checking the index name alone does not verify its definition. Another index with the same name or in another schema can skew the check. In multi-schema systems, specify `schemaName` and cross-check the real catalog.

**Do not habitually use `onFail=MARK_RAN`** to gloss over missing indexes in production. Determine the root cause: manual deletion, changes on another branch, a failed prior deployment, or a differently baselined database. Proceeding or reconciling history must be an intentional decision.

## 12. Dependency Ordering: Tables, Indexes, Constraints, and Data

A typical deployment sequence:

~~~mermaid
flowchart TD
  A["Create tables and columns"] --> B["Clean/backfill data"]
  B --> C["Create appropriate indexes"]
  C --> D["Inspect query plans and index status"]
  D --> E["Roll out application changes"]
  E --> F["Evaluate/drop old indexes"]
~~~

This sequence illustrates one transition strategy. Not every migration requires backfilling before creating an index or waiting for an application release before dropping an index. Design according to actual dependencies:

- Indexes depend on existing tables and columns.
- Unique indexes depend on data obeying uniqueness rules.
- Expression indexes depend on available and valid expressions/functions/extensions.
- Primary/unique constraints and supporting indexes may be tightly coupled depending on the DBMS.
- Dropping an index can degrade performance for un-upgraded application versions.
- With multiple replicas or rolling deployments, old and new application versions can run concurrently.

**Never alter an already-executed changeset just to "retroactively insert" a new index into the past.** Add a new changeset continuing the history. Both fresh installs and upgrades from prior versions must converge to the exact designed final schema.

## 13. Evaluating Index Effectiveness with EXPLAIN and Statistics

Decisions to create or drop indexes must be backed by evidence from target queries. In PostgreSQL, inspect a query plan without executing it using `EXPLAIN`:

~~~sql
EXPLAIN
SELECT id, status, created_at
FROM orders
WHERE customer_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 20;
~~~

Signals to observe:

1. Does the DBMS choose `Index Scan`, `Index Only Scan`, `Bitmap Index Scan`, or `Seq Scan`?
2. Do row estimates, cost, and selectivity match actual data?
3. Is there a heavy `Sort` step or excessive heap fetches?
4. Does actual runtime improve on a representative dataset?
5. With the index present, how do write cost, disk usage, and replication lag change?

`EXPLAIN ANALYZE` actually executes the query in PostgreSQL and reports real timings, so weigh its impact carefully. Run it only with authorized queries/scopes in test environments or under an approved observability plan; never run it recklessly in production.

### 13.1. Inspecting the Index Catalog in PostgreSQL

~~~sql
SELECT schemaname, tablename, indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'orders'
ORDER BY indexname;
~~~

This query lets you compare actual index names, columns, and SQL definitions. Use it to verify after creating, renaming, restructuring, or dropping an index.

You can check index size with a matching query:

~~~sql
SELECT pg_size_pretty(
    pg_relation_size('public.idx_orders_customer_status'::regclass)
) AS index_size;
~~~

This query requires the named index to exist. Index size measures storage cost; it does not prove an index is good or bad.

### 13.2. Index Usage Statistics

PostgreSQL offers statistics views like `pg_stat_user_indexes` with the `idx_scan` field. However, counters can be reset and do not capture rare queries, timing variations, or why the optimizer chose an index. Never decide to run `dropIndex` solely because `idx_scan` is 0 over a short window.

Benchmark datasets must approximate production in value distribution, volume, and real queries. An index beneficial on a multi-million-row table may be ignored by the optimizer on a lab table containing only dozens of rows.

## 14. Risk Profiles When Creating, Modifying, or Dropping Indexes

| Operation | Main Risk | Mitigation Strategy |
|---|---|---|
| Creating a regular index | Long build, locks, I/O, disk exhaustion | Estimate size, test on large tables, pick a suitable window |
| Creating a unique index | Duplicate data causes build failure | Query and clean duplicate data per business rules |
| Creating an index concurrently | Longer build, can leave INVALID index on failure | `runInTransaction=false` where needed; check catalog status |
| Renaming an index | Name-based dependencies, linked constraints | Verify index type, update jobs/tools, prepare rollback |
| Changing index definition | Temporary extra index, query plan regression risk | Create new first, benchmark, drop old in a later step |
| Dropping an index | Slow queries, locks, or affected constraints | Audit workload, dependencies, and keep recreation DDL ready |
| Rolling back create/drop index | Recreated definition mismatches or requires heavy build | Save full DDL, test rollback on representative data |

Also account for disk space: during the transition between two indexes, both the old and new indexes coexist. Plan for storage, I/O, build time, and backup/replication impact—not just post-completion size.

## 15. Spring Boot, Multiple Environments, and CI/CD

Liquibase is commonly integrated with Spring Boot via dependency and changelog configuration, for example:

~~~properties
spring.liquibase.enabled=true
spring.liquibase.change-log=classpath:/db/changelog/db.changelog-master.xml
~~~

If the master changelog uses YAML, point the path to the matching YAML file. The master file must include index changesets in the right order and be packaged in the actual deployable artifact.

In systems with multiple replicas or pipelines, decide clearly **who executes migrations**: a dedicated pre-deployment job or the application at startup. The `DATABASECHANGELOGLOCK` table coordinates Liquibase processes, but does not mitigate workload risks from building indexes. For large indexes, avoid unexpected builds during peak traffic hours.

A CI/CD pipeline should verify:

1. The changelog is valid and all table/column dependencies exist.
2. The list of new changesets matches the release version.
3. Previewed SQL matches the target DBMS, especially custom SQL like `CONCURRENTLY`.
4. Migrations succeed on a fresh database.
5. Upgrades succeed on a database with history and representative data.
6. The catalog shows the index with the exact name, columns, order, uniqueness, and valid status.
7. Query plans/performance do not regress abnormally for the target workload.
8. Rollback or forward-fix has been tested on a dedicated database.
9. No leftover redundant indexes or `INVALID` indexes remain after errors.

### 15.1. Common Liquibase Commands

With JDBC connection, driver, and changelog configured:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
~~~

- **validate:** catches changelog errors detectable by the runtime.
- **status --verbose:** lists pending changesets.
- **update-sql:** previews planned SQL for review.
- **update:** executes migrations on the target database; run only after verifying the target.

Option names, execution behavior, and validation vary by Liquibase version. Previewing SQL does not substitute for testing index builds on production-like data. Specifically, SQL using `CONCURRENTLY` and `runInTransaction=false` must be tested on PostgreSQL using the same setup as the pipeline.

## 16. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| index already exists | Repeated migration, manual index creation, or changed identifier path | Inspect `pg_indexes` and `DATABASECHANGELOG`; do not blindly `MARK_RAN` |
| column does not exist | Index ran before column creation changeset, or wrong schema | Check dependencies and schema/column names |
| Unique index build failed | Duplicate data under key or expression | Query duplicates and remediate data per business rules |
| CREATE INDEX CONCURRENTLY cannot run inside a transaction block | Changeset running inside a transaction | Verify `runInTransaction=false` and runtime execution behavior |
| Index exists with expected name yet planner ignores it | Query mismatch on columns/expressions, stale stats, or low selectivity | Run `EXPLAIN`, test workload, inspect index definition and validity |
| Index exists but is invalid | Concurrent build failed or unfinished operation | Inspect `pg_index`; handle `INVALID` index per runbook |
| DROP INDEX fails due to dependency | Index backs a constraint or dependent object | Inspect constraints; use the right change type/command |
| Rollback fails to recreate exact index | Rollback omitted columns, predicate, or unique flag | Save the full definition before dropping |
| Production slows down after dropping index | Real workload differs from lab or index served infrequent query | Use query telemetry and index restoration plan |
| Checksum mismatch | Already-deployed changeset was edited | Never arbitrarily edit history; add a new changeset |
| Index build slows down application | I/O, locks, CPU, disk, or long transactions | Test online strategies and schedule an appropriate deployment window |

When investigating, follow this order: **DATABASECHANGELOG status → actual index definition → privileges/DBMS → migration SQL → query plans and system load**. Never fix errors by deleting the history table, resetting checksums, or editing production data before finding the root cause.

## 17. Hands-On Lab: Verified Index Lifecycle

Prepare a PostgreSQL lab with an `orders` table containing `id`, `customer_id`, `status`, and `created_at`, populated with enough test data to observe query plans.

**Part A — Create an index:** Write a Liquibase changeset creating `idx_orders_customer_id`. Add preconditions checking the table/column exist and the index does not yet exist. Run `validate`, `status`, `update-sql`, then `update` on the lab. Verify name and definition in `pg_indexes`.

**Part B — Composite index:** Write a new changeset creating `idx_orders_customer_status` with order `(customer_id, status)`. Compare before/after `EXPLAIN` plans for at least two different queries. Explain why a composite index does not automatically optimize every `WHERE` condition.

**Part C — Rename:** On a lab copy, test renaming a regular index via `ALTER INDEX ... RENAME TO` in a PostgreSQL changeset. Write a rollback renaming it back to the original name. Confirm the operation does not change columns/index definition and verify external objects referencing the old name.

**Part D — Change structure:** Create the new index before dropping the old index; record index sizes and query plans. Do not edit the old index-creation changeset. Split dropping the old index into a subsequent change once results are confirmed.

**Part E — Concurrent index:** On a sufficiently large lab table, test creating an index using `CREATE INDEX CONCURRENTLY` with `runInTransaction=false`. Observe duration, valid/invalid state, and failure behavior. Never test concurrent index creation on production purely for learning.

**Part F — Drop and rollback:** Drop a regular index unrelated to constraints using `dropIndex`; inspect `pg_indexes`; roll back in the lab to recreate the index with **the exact original definition**. Do not drop indexes tied to `PRIMARY KEY`/`UNIQUE` constraints in this exercise.

**Part G — Upgrade:** Run the exact same changelog suite on both a fresh database and a database that already ran the previous version. Confirm old changesets are not re-detected due to file renames and the final target schema matches the design.

## 18. Pre-Merge Checklist for Index Migrations

| Check Question | Required Evidence |
|---|---|
| Which query does the index solve? | Real query and `EXPLAIN`/benchmark |
| Does the index duplicate an existing index/constraint? | List of indexes and primary/unique constraints |
| Are name, schema, and column order correct? | Reviewed `createIndex` definition or SQL |
| Does a unique index have violating data? | Duplicate check run prior to build |
| Does the changeset have stable ID/author/path? | No edits to deployed history |
| Do preconditions accurately verify prerequisite state? | Tested pass, fail, and error cases |
| Will the build impact locks, disk, I/O, or traffic? | Benchmark results on representative data |
| Is custom SQL valid for DBMS/transactions? | Tested `CONCURRENTLY`/`runInTransaction` if used |
| Does a structural change require a transition phase? | Plan to create new, verify, then drop old |
| Is the index tied to a constraint or dependency? | Verified actual catalog and schema |
| Does rollback/forward-fix recreate the exact index? | Full definition and recovery test |
| Do both fresh install and upgrade work properly? | CI/CD results across both database states |
| Were validity and query plans checked afterward? | `pg_indexes`, `pg_index`, and performance check |

**Final principle:** create indexes based on evidence of benefit, modify indexes via new changesets rather than editing old history, and drop indexes only after verifying dependencies and query impact. Liquibase organizes and traces these operations, while operational safety comes from understanding your DBMS, measuring performance, managing rollbacks, and testing on both fresh and populated databases.
