# Creating and Replacing Views

## 1. Why should views be managed as migrations?

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, Liquibase manages schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. Besides creating tables and modifying columns, a project must maintain **views**—SQL objects that present a query's result under a reusable name. Creating and replacing views also require execution ordering, verification, rollback capability, and consistent deployment policies across environments, Spring Boot, or CI/CD.

Suppose an application has two tables, `customer_account` and `billing_invoice`. Instead of having every API and report write the JOIN query itself, the team builds a view `v_customer_invoice_summary` to provide invoice counts and total paid amounts per customer. When business requirements change, the view definition may need updating. Manually editing the view in production causes environments and deployment history to drift; instead, the definition must be expressed as a versioned, verifiable migration.

This lesson explains how to use `createView`, `replaceIfExists`, and `runOnChange`, when to create a new changeset, how to manage dependencies and access privileges, and rollback limitations once a view is used by multiple consumers.

**Expected outcomes:** after this lesson, you will be able to organize changelogs to create views, safely update definitions, explain why `CREATE OR REPLACE VIEW` is not equivalent to `DROP VIEW` followed by `CREATE VIEW`, and select an appropriate deployment workflow.

## 2. Nature of views and essential limitations

A **regular view** is an object defined by a SQL query. It allows applications to query it like a table:

```sql
SELECT customer_id, invoice_count, paid_total
FROM v_customer_invoice_summary
WHERE customer_id = 1001;
```

In many DBMSs, a regular view does not separately store all result rows like a physical table; the engine merges its definition into query execution. This has several consequences:

- Source table changes can invalidate the view or alter results unexpectedly.
- Performance depends primarily on the underlying query, indexes, statistics, and optimizer—not merely the view name.
- Views provide a convenient access boundary, yet `SELECT` privilege on a view **does not automatically guarantee** data security or block all access to base tables. Permissions, policies, and security behavior must be controlled per DBMS.
- Output column names and types of a view become a **data contract** that applications, JDBC/JPA, reports, or downstream systems may depend on.

**Do not confuse regular views with materialized views.** Materialized views store results using separate mechanisms and have different refresh, storage, and indexing rules. `createView` is for regular views; when a materialized view is needed, check change types/SQL supported specifically by your DBMS and Liquibase version rather than assuming renaming makes them equivalent.

### 2.1. When should you use a view?

| Scenario | Benefit | What to consider |
|---|---|---|
| Standardize JOIN/aggregation used in many places | Avoids duplicating query logic | Complex queries can increase load |
| Stabilize read contract when underlying schema evolves | Hides internal structural changes | Output columns must stay compatible with consumers |
| Grant read access to a controlled set of columns | Centralizes access points | Must evaluate DBMS permissions and sensitive data |
| Support reporting/BI | Consistent naming and data representation | Statistics, indexes, concurrent load |
| Bridge during table/column renames | Supports transitioning application versions | Needs a plan to retire the old contract later |

A view is not the default answer for every query. If logic is specific to a single API, hard to optimize, or changes too frequently, consider implementing it in the application layer. If a query is expensive and data allows snapshot reads, evaluate a materialized view—a different deployment design problem.

## 3. Creating a view directly in SQL to understand the target

Suppose the source schema has:

```text
customer_account
  id             BIGINT PRIMARY KEY
  email          VARCHAR(320)

billing_invoice
  id             BIGINT PRIMARY KEY
  customer_id    BIGINT
  status         VARCHAR(20)
  amount_decimal NUMERIC(14,2)
```

Summary view:

```sql
CREATE VIEW v_customer_invoice_summary AS
SELECT
    c.id AS customer_id,
    c.email AS customer_email,
    COUNT(i.id) AS invoice_count,
    COALESCE(
        SUM(
            CASE
                WHEN i.status = 'PAID' THEN i.amount_decimal
                ELSE 0
            END
        ),
        0
    ) AS paid_total
FROM customer_account c
LEFT JOIN billing_invoice i
       ON i.customer_id = c.id
GROUP BY c.id, c.email;
```

**Reading the semantics accurately:**

1. `LEFT JOIN` retains customers even when they have no invoices.
2. `COUNT(i.id)` counts invoices with non-NULL `id`, avoiding counting a row for a customer without invoices as one invoice.
3. `CASE` sums `amount_decimal` only for invoices where `status = 'PAID'`.
4. `COALESCE` returns 0 when the aggregated sum is NULL.
5. `GROUP BY` uses the selected customer columns; output column names are explicitly aliased with `AS`.

In practice, verify how negative amounts, multiple currencies, refunded invoices, NULL amounts, and payment recognition policies should be handled. The example only illustrates view creation and is **not a complete business definition** for every invoicing system.

A successful query on a test database does not prove production performance. As row counts grow large, inspect `EXPLAIN` or equivalent query plan tools, verify indexes on JOIN keys, and measure under realistic load.

## 4. Using Liquibase createView instead of running manual SQL

The `createView` change type expresses view creation inside a changelog. YAML example:

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-01-create-customer-invoice-view
      author: db-team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer_account
        - tableExists:
            tableName: billing_invoice
      changes:
        - createView:
            viewName: v_customer_invoice_summary
            selectQuery: |
              SELECT
                  c.id AS customer_id,
                  c.email AS customer_email,
                  COUNT(i.id) AS invoice_count,
                  COALESCE(
                      SUM(
                          CASE
                              WHEN i.status = 'PAID'
                              THEN i.amount_decimal
                              ELSE 0
                          END
                      ),
                      0
                  ) AS paid_total
              FROM customer_account c
              LEFT JOIN billing_invoice i
                     ON i.customer_id = c.id
              GROUP BY c.id, c.email
      rollback:
        - dropView:
            viewName: v_customer_invoice_summary
```

Here:

- `viewName` is the name of the view Liquibase should create.
- `selectQuery` holds the query portion after `AS`; do not write `CREATE VIEW` inside this string.
- `preConditions` checks source tables before running. `onFail: HALT` stops the migration if a table is missing; it does not auto-create missing tables.
- The rollback section explicitly declares `dropView` to remove the view if reverting to the pre-view state.

Depending on the DBMS, omitting `schemaName` creates the view in the connection's default schema. In multi-schema or multi-tenant systems, specify source schemas, target schemas, and permissions explicitly; do not assume `search_path` or default schemas match across environments.

### 4.1. createView in XML or JSON

Change type semantics remain identical in other formats. Minimal XML example:

```xml
<changeSet id="20261119-01-create-customer-invoice-view"
           author="db-team">
    <createView viewName="v_customer_invoice_summary">
        SELECT c.id AS customer_id,
               c.email AS customer_email
        FROM customer_account c
    </createView>
</changeSet>
```

This is only an illustrative snippet inside a valid XML changelog. When adding it to a project, include the root `databaseChangeLog` element, namespaces, and appropriate schemaLocation. If the same changeset already exists in YAML, **do not also include the illustrative XML version** into a root changelog, since identity includes the file path and risks creating a duplicate-purpose migration.

## 5. Replacing views: replaceIfExists and DBMS limitations

When changing the logic of an existing view, Liquibase supports the `replaceIfExists` attribute on `createView` on supported DBMSs and versions. The intent is typically to generate a statement like `CREATE OR REPLACE VIEW` rather than creating anew and failing because the view name already exists.

Example upgrading the view to add an `open_invoice_count` column while keeping existing columns unchanged:

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-02-add-open-invoice-count
      author: db-team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer_account
        - tableExists:
            tableName: billing_invoice
      changes:
        - createView:
            viewName: v_customer_invoice_summary
            replaceIfExists: true
            selectQuery: |
              SELECT
                  c.id AS customer_id,
                  c.email AS customer_email,
                  COUNT(i.id) AS invoice_count,
                  COALESCE(
                      SUM(
                          CASE
                              WHEN i.status = 'PAID'
                              THEN i.amount_decimal
                              ELSE 0
                          END
                      ),
                      0
                  ) AS paid_total,
                  COUNT(i.id) FILTER
                      (WHERE i.status = 'OPEN')
                      AS open_invoice_count
              FROM customer_account c
              LEFT JOIN billing_invoice i
                     ON i.customer_id = c.id
              GROUP BY c.id, c.email
```

The `COUNT(...) FILTER (WHERE ...)` clause is PostgreSQL syntax; to use in a real migration, add `dbms: postgresql` to the changeset or write an expression compatible with your target DBMS and verify the SQL. This example illustrates a **new changeset** replacing an existing view definition.

### 5.1. CREATE OR REPLACE is not DROP then CREATE

| Aspect | CREATE OR REPLACE (if supported by DBMS) | DROP then CREATE |
|---|---|---|
| Object existence during update | Can preserve logical object continuity, depending on DBMS | Window where object does not exist, or atomic change inside supporting transactions |
| Dependencies | May be restricted by column/type rules and dependent objects | May be blocked by dependencies or require CASCADE causing cascading drops |
| Privileges/grants | Often preserved in several DBMSs | Risks needing grants to be re-applied |
| Column types and order | Many DBMSs impose restrictions during replace | Recreating is more flexible but requires dependency control |
| Rollback capability | Must save old definition to restore accurately | Must recreate the view and prior grants/dependencies |

**In PostgreSQL**, `CREATE OR REPLACE VIEW` generally requires existing columns to retain the exact same names, order, and data types; new columns can usually be appended at the end. Do not rely on replace to drop, rename, or change the data type of existing output columns. For those changes, plan a transition or create a newly versioned view.

**In other DBMSs**, `REPLACE`, `ALTER VIEW`, or `CREATE OR ALTER VIEW` behavior may differ; run `liquibase update-sql` against the exact engine and inspect generated statements. Never assume `replaceIfExists: true` is supported on every DBMS, nor assume Liquibase automatically resolves all dependencies.

### 5.2. Notes when running DBMS-dependent SQL

If specialized syntax is unavoidable, you can restrict the changeset by DBMS and use `sql`:

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-03-replace-view-postgresql
      author: db-team
      dbms: postgresql
      changes:
        - sql:
            sql: |
              CREATE OR REPLACE VIEW v_customer_invoice_summary AS
              SELECT
                  c.id AS customer_id,
                  c.email AS customer_email
              FROM customer_account c
      rollback:
        - sql:
            sql: |
              DROP VIEW IF EXISTS v_customer_invoice_summary
```

This is a standalone SQL syntax example, **not a direct follow-up migration** to the earlier summary view, because it removes old output columns and would likely be rejected by PostgreSQL. When updating a live view, keep existing columns compatible or design a new view with a different name. Depending on the case, `sqlFile` is also helpful to separate long SQL from the changelog.

## 6. runOnChange: automatically re-running when view content changes

A popular approach to managing views is setting `runOnChange: true` on the changeset. Liquibase stores the changeset checksum in `DATABASECHANGELOG` and allows re-executing the changeset when checksum-affecting content is edited. Views are often good candidates for this pattern because their definitions can be **replaced wholesale**.

Example:

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-view-customer-summary
      author: db-team
      runOnChange: true
      changes:
        - createView:
            viewName: v_customer_invoice_summary
            replaceIfExists: true
            selectQuery: |
              SELECT
                  c.id AS customer_id,
                  c.email AS customer_email
              FROM customer_account c
```

Expected workflow:

1. On the first run, the changeset is applied and Liquibase records history/checksum.
2. On subsequent runs, if checksum-relevant content has not changed, the changeset generally does not re-run.
3. When the view definition is meaningfully modified, the checksum changes and Liquibase can re-run the changeset due to `runOnChange`.
4. `replaceIfExists: true` creates or replaces the view definition per DBMS support, avoiding "view already exists" errors.

**Do not confuse `runOnChange` with `runAlways`.** `runAlways` requests repeated execution on every Liquibase run even when content has not changed; most views do not need that. `runOnChange` fits declarative definitions updated when their content changes.

### 6.1. Critical limitations of runOnChange

- Checksums follow Liquibase's calculation rules; **not every whitespace or comment edit** guarantees the changeset will re-run. Verify when modifying content.
- A `runOnChange` changeset executed across multiple versions does not automatically retain **each historical version's view definition** for rollback. Default or old rollback declarations may merely drop the view instead of restoring the previous version.
- Using `runOnChange` to edit a deployed view can change the column contract within a single artifact while older application versions are still running. Compatibility must be managed just like any other migration.
- Do not use `runOnChange` as a generic workaround to modify table-creation, column-drop, or non-idempotent DML changesets. Those changes generally need new changesets.

### 6.2. Choosing between runOnChange and a new changeset

| Strategy | Strengths | What must be controlled |
|---|---|---|
| One view changeset with `runOnChange: true` and `replaceIfExists: true` | Current definition centralized in one place, convenient for replaceable objects | Per-version rollback is harder; must track application impact |
| Create a new changeset per definition update | Clear evolution history per release; easy to define exact rollback to prior version | SQL definitions may repeat across changesets |
| Create a new versioned view name, e.g., `v_customer_summary_v2` | Allows old and new consumers to coexist | Must manage grants, dependencies, and retirement timeline of old view |

**Operational guidance:** For simple internal views without breaking column contract changes and with safe replacement, `runOnChange` is reasonable. When a view has many consumers, needs auditable rollbacks, or makes breaking changes, prefer explicit changesets or a newly versioned view.

## 7. Extracting long view SQL into separate files

Views with multiple JOINs, CTEs, JSON processing, or window functions are hard to read if the entire SQL sits inline in YAML/XML. Liquibase lets you reference view content from a file using `createView` attributes such as `path` and `relativeToChangelogFile`, depending on version support.

Example layout:

```text
src/main/resources/db/changelog/
├── db.changelog-master.yaml
├── changes/
│   └── 030-customer-invoice-view.yaml
└── sql/
    └── views/
        └── v_customer_invoice_summary.sql
```

File `changes/030-customer-invoice-view.yaml`:

```yaml
databaseChangeLog:
  - changeSet:
      id: 030-customer-invoice-view
      author: db-team
      runOnChange: true
      changes:
        - createView:
            viewName: v_customer_invoice_summary
            replaceIfExists: true
            path: ../sql/views/v_customer_invoice_summary.sql
            relativeToChangelogFile: true
```

The referenced SQL file contains **the query portion** of the view, not the full DDL:

```sql
SELECT
    c.id AS customer_id,
    c.email AS customer_email,
    COUNT(i.id) AS invoice_count
FROM customer_account c
LEFT JOIN billing_invoice i
       ON i.customer_id = c.id
GROUP BY c.id, c.email
```

`relativeToChangelogFile: true` resolves `../sql/views/...` from the `changes` directory—matching the illustrative directory tree. If the SQL contains the full `CREATE VIEW ... AS ...` statement, inspect `createView`'s `fullDefinition` attribute and your Liquibase version's syntax support; do not put full DDL in the file while Liquibase also prepends `CREATE VIEW`, as that can produce duplicated prefixes.

Across versions, external file usage, `fullDefinition`, and checksum behavior may vary in detail. Verify with `validate` and `update-sql` on your exact Liquibase version before adopting.

### 7.1. How does createView path differ from sqlFile?

- `createView` with `path`: Liquibase knows the operation creates/replaces a view and can generate appropriate DDL via the change type.
- `sqlFile`: Liquibase reads SQL statements from the file as the changeset body; the author is responsible for the `CREATE/ALTER/REPLACE VIEW` statement and DBMS restrictions.
- Formatted SQL changelog: contains `--liquibase formatted sql` and `--changeset author:id` directives and is a standalone **changelog**. Do not confuse it with plain SQL files used via `sqlFile`.

A SQL file used via `path` or `sqlFile` must be packaged with the application if running from classpath. It does not become a standalone changeset merely by having a `.sql` extension.

## 8. View creation order and dependencies

A view depends on tables, columns, and sometimes other views. Therefore, the root changelog must load changesets in a compatible order.

```text
001-create-customer-table.yaml
              |
              v
002-create-invoice-table.yaml
              |
              v
030-create-customer-invoice-view.yaml
              |
              v
040-grant-view-access.yaml
```

Example root changelog:

```yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer-table.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-create-invoice-table.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/030-create-customer-invoice-view.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/040-grant-view-access.yaml
      relativeToChangelogFile: true
```

This is an illustrative dependency diagram and does not require creating those files in this lesson. Table-creation changesets must run before view changesets; privilege grants should occur only after the object exists.

`includeAll` can scan a directory by naming rules and order, but for views depending on many tables or other views, explicit `include` entries are usually easier to control. Do not assume Liquibase performs topological sorting based on SQL JOINs or object names.

### 8.1. Preconditions checking prerequisites

Example:

```yaml
databaseChangeLog:
  - changeSet:
      id: 035-create-view-only-when-sources-exist
      author: db-team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer_account
        - tableExists:
            tableName: billing_invoice
      changes:
        - createView:
            viewName: v_customer_invoice_summary
            selectQuery: |
              SELECT c.id AS customer_id,
                     c.email AS customer_email
              FROM customer_account c
```

Preconditions help fail fast if a table is missing, though they are not sufficient by themselves to verify exact columns, data types, view-creation privileges, or consumer compatibility. If a view relies on volatile source columns, add `columnExists` and other appropriate schema checks.

**Do not use `onFail: MARK_RAN` just to skip creating a view with missing prerequisites.** That can mark history as "ran" even though the view does not exist. For mandatory schema objects, halting and fixing migration order is usually safer.

## 9. Output column changes: treat a view like an API contract

When an application queries `v_customer_invoice_summary`, column names and types form the interface between database and code. Treat changing them like API versioning:

| View change | Potential impact | Generally safer approach |
|---|---|---|
| Append column at end | Consumers selecting explicit columns keep working; `SELECT *` consumers may break | Review mappers/DTOs; test with both old and new app versions |
| Rename column | Legacy queries or ORM mappings fail | Keep old name during transition or create v2 view |
| Change column type | JDBC/ORM serializers, aggregates, and BI may behave differently | Add new column or v2 view, migrate consumers |
| Remove column | Consumers reading that column fail | Deprecate, measure usage, then contract |
| Change filter/JOIN criteria | Returned values or row counts change despite identical view schema | Run business verification and data reconciliation |
| Change access privileges | Application role may lose query access | Test GRANT/REVOKE under least-privilege principles |

Suppose `customer_email` needs to become `contact_email`. Instead of immediately renaming the column in the live view, you can create `v_customer_invoice_summary_v2` with the new contract, grant access to the new application, and retain the old view for a controlled transition period.

Transition workflow:

1. Create v2 view from existing source tables while keeping v1 view.
2. Test both v1 and v2 on the same database.
3. Deploy the new application switched over to v2.
4. Confirm zero remaining v1 consumers (apps, jobs, BI, reports).
5. Revoke privileges or drop v1 in a separate changeset in a later release.

This is the expand–contract strategy applied to views. It avoids contract-breaking changes while multiple application versions are running concurrently.

## 10. Rollback: which state should be restored?

View rollback is not simply "DROP VIEW" in every case. Consider whether the view was newly created, had its definition replaced, or has active consumers.

### 10.1. New view with no independent data

For a changeset creating only a new view, a `dropView` rollback may fit:

```yaml
rollback:
  - dropView:
      viewName: v_customer_invoice_summary
```

Ensure no other views, functions, reports, or applications depend on it. If the DBMS blocks dropping due to dependencies, do not arbitrarily use `CASCADE` because it can drop unintended objects.

### 10.2. Existing view whose definition was just replaced

If a new changeset replaces v1 with v2, the business-accurate rollback is usually **restoring v1's SQL**, not dropping the view entirely. Example replacing a view definition on PostgreSQL:

```yaml
databaseChangeLog:
  - changeSet:
      id: 050-add-view-open-invoice-count
      author: db-team
      dbms: postgresql
      changes:
        - createView:
            viewName: v_customer_invoice_summary
            replaceIfExists: true
            selectQuery: |
              SELECT
                  c.id AS customer_id,
                  c.email AS customer_email,
                  COUNT(i.id) AS invoice_count,
                  COALESCE(
                      SUM(CASE WHEN i.status = 'PAID'
                               THEN i.amount_decimal ELSE 0 END),
                      0
                  ) AS paid_total,
                  COUNT(i.id) FILTER
                      (WHERE i.status = 'OPEN')
                      AS open_invoice_count
              FROM customer_account c
              LEFT JOIN billing_invoice i
                     ON i.customer_id = c.id
              GROUP BY c.id, c.email
      rollback:
        - createView:
            viewName: v_customer_invoice_summary
            replaceIfExists: true
            selectQuery: |
              SELECT
                  c.id AS customer_id,
                  c.email AS customer_email,
                  COUNT(i.id) AS invoice_count,
                  COALESCE(
                      SUM(CASE WHEN i.status = 'PAID'
                               THEN i.amount_decimal ELSE 0 END),
                      0
                  ) AS paid_total
              FROM customer_account c
              LEFT JOIN billing_invoice i
                     ON i.customer_id = c.id
              GROUP BY c.id, c.email
```

This pattern illustrates the intent to roll back to the prior definition. **Special warning for PostgreSQL:** if v2 added a new output column, `CREATE OR REPLACE VIEW` in the rollback may not be allowed to remove that column. In that case, the rollback above **is not guaranteed to succeed**, even though it is valid Liquibase syntax. Test upfront on the exact DBMS and choose a safe strategy: keep compatible columns, create a separate v2 view, or plan dependency and grant handling around drop/recreate.

A proper rollback must be verified with `rollback-sql` and tested on a database with representative schema/history. Never leave `dropView` as the default rollback on a replacement changeset if the system needs the prior view preserved.

### 10.3. runOnChange and rollback

If a `runOnChange` changeset has been re-executed across multiple releases, checksum history does not automatically store the SQL bodies of v1 and v2 to reconstruct every point-in-time version. To roll back accurately, store definitions in source control, pick deployment tags/versions, and prepare a compensating migration or reviewed change. Do not assume reverting a Git commit and running Liquibase rollback automatically restores all objects.

## 11. Permissions, schemas, and security when modifying views

Views often serve consumers other than the migration deployment account. Therefore, verify:

- **Target schema:** which schema the view lives in, how the application sets `search_path`, and whether object names need schema qualification.
- **Create/alter view privileges:** whether the migration account has proper privileges; ownership and creator roles can affect replacement operations.
- **SELECT privileges:** whether application, BI, or job roles retain access after replacement.
- **Base table privileges:** how a DBMS enforces permissions through views depends on engine, owner, and security configuration; do not extrapolate from one DBMS to another.
- **Information leakage:** whether the view exposes sensitive columns via `SELECT *` or JOINs.

Avoid using `SELECT *` in view definitions meant as long-term contracts: adding columns to base tables can yield varying behavior across DBMSs, and the output schema becomes hard to control. Listing explicit columns makes change reviews much clearer.

Access grants can be managed via dedicated SQL changesets if tooling and the DBMS require them, yet GRANT/REVOKE SQL is a security operation that must be verified in the target environment. Never assume DROP/CREATE preserves ownership and all existing grants.

## 12. Verifying before and after a view migration

A sound verification workflow has multiple layers:

### 12.1. Checking the changelog and planned SQL

After configuring the root changelog and target database, you can run:

```bash
liquibase validate
liquibase status --verbose
liquibase update-sql
```

- `validate` checks changelog structure and certain validity conditions, yet does not guarantee the view performs fast or returns accurate business data.
- `status --verbose` identifies pending changesets under current history and filters.
- `update-sql` prints the statements Liquibase plans to generate; verify whether it emits `CREATE VIEW` or `CREATE OR REPLACE VIEW`, schemas, column names, and ordering.

These commands must use the exact same connection config, root changelog, context, label, Liquibase version, and DBMS as the real `update`. If using `runOnChange`, pay special attention to whether existing changesets are selected for re-execution.

### 12.2. Checking existence and column contract

On PostgreSQL or engines with compatible `information_schema`, you can inspect metadata:

```sql
SELECT table_schema, table_name, view_definition
FROM information_schema.views
WHERE table_name = 'v_customer_invoice_summary';

SELECT column_name, data_type, ordinal_position
FROM information_schema.columns
WHERE table_name = 'v_customer_invoice_summary'
ORDER BY ordinal_position;
```

Metadata queries can depend on permissions and visible schemas. When multiple schemas share the same view name, filter by `table_schema` as well. A view that exists with misnamed or mistyped output columns is still a failed migration.

### 12.3. Checking data and business behavior

Query the view across multiple cases:

```sql
SELECT customer_id, customer_email, invoice_count, paid_total
FROM v_customer_invoice_summary
ORDER BY customer_id;
```

Use a test dataset covering at least:

1. A customer with no invoices.
2. A customer with one PAID invoice.
3. A customer with both PAID and OPEN invoices.
4. Invoices with negative or NULL amounts, if business rules permit.
5. A customer with multiple invoices to catch miscounting from JOINs.

Compare against an independent reference query or defined expected results. Do not treat a single successful `SELECT` as sufficient proof; test edge cases, query cost, and application-role permissions.

### 12.4. Checking history and application integration

Liquibase records applied changesets in `DATABASECHANGELOG`, typically with `ID`, `AUTHOR`, `FILENAME`, `MD5SUM`, `DATEEXECUTED`, and `EXECTYPE`. Verify the view changeset was recorded properly and was not treated as brand new due to a file path change. If using `runOnChange`, verify whether re-runs were recorded according to expected behavior.

Then run integration tests with **the exact application version** and runtime database role—not just the high-privilege Liquibase account. For views mapped in JPA/ORM, verify mappings, column types, result sets, and pagination if applicable.

## 13. Spring Boot and CI/CD integration

Spring Boot can load the root changelog from the classpath:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
```

Child changelogs and SQL files referenced via `createView.path` or `sqlFile` must exist inside the artifact. Files placed at `src/main/resources/db/changelog/...` are typically packaged under resource path `db/changelog/...`; do not include `src/main/resources` in the classpath path.

For CI/CD, a recommended pipeline:

1. Review SQL definition changes, especially column names/types/order and permissions.
2. Ensure the view file is loaded by the right root changelog; confirm SQL paths resolve inside the artifact.
3. Check ordering: source tables/columns first, views next, grants/permissions last.
4. Run `validate` and `status --verbose` with deployment settings.
5. Generate `update-sql`, review replace/drop/create DDL and dependency risks.
6. Test the migration on a database matching production DBMS, version, and schema.
7. Run data comparisons, metadata checks, and old/new application tests.
8. Test `rollback-sql` and rollback in a test environment; document irreversible limits.
9. Deploy with approved privileges, timing, and recovery plan.
10. Post-verify the view, access roles, query latency, and `DATABASECHANGELOG` history.

If multiple Spring Boot instances start concurrently, standardize on one migration execution mechanism (dedicated pipeline job or consistent startup rules). `DATABASECHANGELOGLOCK` synchronizes Liquibase execution, but it does not protect against breaking view changes while older application instances remain live.

## 14. Common errors

| Symptom | Causes to examine | Resolution direction |
|---|---|---|
| View creation fails because source table missing | Wrong changeset order or filter skipped table migration | Check includes, status, preconditions, and actual tables |
| View already exists so createView errors | `replaceIfExists` not configured or replacement changeset not designed | Check DBMS support and whether a new migration is needed |
| CREATE OR REPLACE fails on column change | DBMS restricts renaming, removing, or reordering/retyping columns | Choose a v2 view or contract migration design |
| View builds cleanly but returns wrong results | Wrong JOIN, GROUP BY, NULL handling, or business rules | Test boundary data and reconcile queries |
| Application reports missing column | View changed contract while old app still running | Maintain compatibility or use a newly versioned view |
| Application role denied SELECT | Missing GRANT, owner mismatch, or schema changed | Test permissions with runtime role and check DDL history |
| runOnChange does not re-run as expected | Checksum-affecting content unchanged, or different config/history | Check checksum, loaded file, and Liquibase logs |
| Post-deploy migration re-runs view as new | Changed `id`, `author`, or `FILENAME` from path move | Check identity tuple, use `logicalFilePath` when appropriate |
| SQL file not found in JAR | Wrong `path`/classpath or unpackaged file | Check artifact, `relativeToChangelogFile`, and build config |
| Rollback drops view instead of restoring prior definition | Declared only `dropView` on replacement changeset | Design versioned rollback plan and test on DBMS |
| Dropping view blocked by dependencies | Other views/functions/reports depend on it | Map dependency graph; avoid careless CASCADE |
| View becomes slow after replacement | Query plan, indexes, or data volume changed | Inspect execution plan and measure real load |

## 15. Hands-on Lab: creating, replacing, and verifying a view

**Prompt.** On an isolated test database containing tables `customer_account(id, email)` and `billing_invoice(id, customer_id, status, amount_decimal)`:

1. Write a `createView` changeset creating `v_customer_invoice_summary` with three columns: `customer_id`, `customer_email`, and `invoice_count`.
2. Use `tableExists` to halt if either table is missing.
3. Add a new changeset using `replaceIfExists: true`, appending `paid_total` while keeping prior column names/types unchanged.
4. Inspect planned SQL via `update-sql`; do not run directly on production.
5. Seed test data: one customer with no invoices, one customer with a PAID invoice, and one customer with both PAID and OPEN invoices.
6. Query the view and verify `invoice_count` and `paid_total` are accurate.
7. Simulate an old app reading only the first three columns and a new app also reading `paid_total`; explain the risk for consumers using `SELECT *`.
8. Prepare a rollback capable of restoring the old definition **on the chosen DBMS**, and verify it practically rather than merely writing `dropView`.
9. Try another variant with `runOnChange: true` in an isolated environment, observing behavior when editing SQL without changing `id`/`author`/changelog path.
10. Inspect `DATABASECHANGELOG` history and explain why deployed changeset filenames should not be renamed.

**Completion criteria:** no old changeset gets misidentified as new; the view matches the contract and expected output data; replacement does not break consumers; SQL, rollback, and access permissions have been verified against the exact DBMS.

## 16. Pre-merge and pre-deploy checklist

- [ ] Clearly chose a regular view, not confused with a materialized view.
- [ ] Query definition matches business logic with explicit aliases and output columns.
- [ ] Source tables/columns exist before the view changeset.
- [ ] `createView` uses valid `viewName`, `selectQuery`, or `path`; no duplicated `CREATE VIEW` prefix.
- [ ] When replacing, `replaceIfExists` has been verified on the target DBMS/version.
- [ ] If using `runOnChange`, checksums, rerun behavior, and rollback limits are understood.
- [ ] Historical changesets are not edited arbitrarily; `id`, `author`, and logical paths remain stable.
- [ ] Existing view columns remain compatible with consumers; contract-breaking changes have a v2 view plan.
- [ ] Evaluated SELECT/GRANT permissions, owner, schema, and runtime privileges.
- [ ] Tested boundary data, NULLs, JOINs, aggregations, and query performance.
- [ ] Checked dependent views, functions, reports, and ORM mappings.
- [ ] Executed `validate`, `status --verbose`, and `update-sql` with exact target config.
- [ ] Rollback is designed around prior state, not blindly assuming drop view suffices.
- [ ] SQL files are packaged into the classpath and reference paths work in CI/CD.
- [ ] Post-verified view definition, columns, application permissions, and deployment history.

Creating and replacing views with Liquibase means managing **a versioned SQL contract**, not just sending `CREATE VIEW` commands to the database. `createView` represents the object in the changelog, `replaceIfExists` supports updating definitions on compatible DBMSs, and `runOnChange` serves views replaced by content. Safety still relies on object creation order, column compatibility, access privileges, verification, and rollback testing in the real target environment.
