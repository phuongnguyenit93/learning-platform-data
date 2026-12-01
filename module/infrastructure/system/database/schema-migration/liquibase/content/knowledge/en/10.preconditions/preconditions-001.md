# Role of Preconditions and Differences from Filters

When deploying migrations with Liquibase, having a changeset in the changelog does not automatically mean Liquibase will execute its statements. Before execution, Liquibase must decide **whether the changeset falls within the deployment scope** and **whether the current database meets the safety conditions to perform the change**. These two questions correspond to two mechanisms that are often confused:

- **Filters** such as context, label, and DBMS select the changesets that match the deployment run.
- **Preconditions** verify a specific assumption about the environment or database state; when the condition is not met or when the check fails with an error, Liquibase handles it according to the declared policy.

This Knowledge article belongs to the **Preconditions** chapter of `DATABASE_SCHEMA_MIGRATION_LIQUIBASE`. The module scope covers managing schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and integrating Spring Boot or CI/CD. The immediate goal of this article is to help you place preconditions properly, distinguish them from filters, and predict the consequences of each handling policy when a condition is not satisfied.

## 1. Distinguishing by Two Questions

Consider a `create-payment-index` changeset intended only for PostgreSQL during a product release. The team needs to verify that the `payment` table exists before creating the index.

**Question 1 — Should this changeset be selected for this deployment?** Filters answer this question using metadata such as `contextFilter="production"`, `labels="release-2026-11"`, or `dbms="postgresql"`. When a changeset does not match the selected scope, Liquibase normally skips it in the current `update` run.

**Question 2 — If selected, is it safe or valid to run?** A `tableExists` precondition checks for the `payment` table in the target database. If the table does not exist, Liquibase applies `onFail`, such as stopping the deployment with `HALT`.

Both mechanisms can be used together. Filters ensure the right set of changesets is applied; preconditions validate the assumptions that the upcoming **change** depends on.

| Criterion | Context/Label/DBMS Filter | Precondition |
|---|---|---|
| Purpose | Select the changeset scope for the run. | Verify required state or conditions before execution. |
| Question answered | "Does this changeset belong to this run?" | "Is the current database/condition suitable?" |
| Input data | Changeset metadata and run configuration; DBMS filter relies on the database type. | Metadata, live database state, SQL results, or integrated conditions. |
| Examples | Context `production`, label `release-a`, `dbms="postgresql"`. | `tableExists`, `columnExists`, `sqlCheck`, `changeSetExecuted`. |
| When unmatched | Typically the changeset is not selected to execute in this run. | Applies `onFail` or `onError`: halt, warn, skip temporarily, or mark as ran depending on scope and configuration. |
| Impact on `DATABASECHANGELOG` | A new changeset filtered out typically receives no new execution record. | `MARK_RAN` can create a ran record even though the change did not execute; `CONTINUE` usually leaves the changeset unexecuted. |
| Used to check if a table/column currently exists? | No. | Yes; this is a typical use case. |
| Replaces checksum and history checks? | No. | No. |

## 2. Position of Preconditions in the Execution Model

High-level processing flow of `liquibase update`:

```mermaid
flowchart TD
    A[Read and parse changelog] --> B[Compare with DATABASECHANGELOG history]
    B --> C{Changeset needs execution evaluation?}
    C -->|Already ran and not eligible for re-run| X[Skip]
    C -->|Not yet ran or eligible for re-run| D{Matches context, label, dbms filters?}
    D -->|No| Y[Skip for current run]
    D -->|Yes| E{Preconditions pass?}
    E -->|Pass| F[Execute changes in order]
    E -->|Fail or error occurs| G[Apply onFail or onError]
    G -->|HALT| H[Stop update command]
    G -->|CONTINUE| I[Skip and may re-evaluate later]
    G -->|MARK_RAN| J[Record changeset as ran]
    G -->|WARN| F
    F --> K[Record success in DATABASECHANGELOG]
```

The diagram illustrates intent and outcomes. Liquibase performs additional steps for validation, checksums, acquiring/releasing `DATABASECHANGELOGLOCK`, reading metadata, and evaluating changes; the exact internal order may vary by version. Changelog-level preconditions can be processed at the whole-changelog scope, not necessarily only within each individual changeset's branch as shown in the diagram.

A changeset that has already executed successfully and is not designed to re-run (`runAlways`, `runOnChange`) typically does not evaluate preconditions to run a second time. Therefore, **adding a new precondition to an already deployed changeset is not a reliable way to re-check the schema on every update**, and it may also affect checksums or validation. If you want to verify the schema before a new migration, create a new changeset with the appropriate precondition.

## 3. Precondition Structure at Two Scopes

### 3.1. Changeset Level

A precondition placed inside a `changeSet` guards the changes within that changeset. This is the scope commonly used to protect a specific DDL or DML operation.

XML example:

```xml
<changeSet id="2026-11-create-order-index" author="db-team">
    <preConditions onFail="HALT" onError="HALT">
        <tableExists tableName="customer_order"/>
        <not>
            <indexExists tableName="customer_order"
                         indexName="idx_customer_order_customer_id"/>
        </not>
    </preConditions>

    <createIndex tableName="customer_order"
                 indexName="idx_customer_order_customer_id">
        <column name="customer_id"/>
    </createIndex>

    <rollback>
        <dropIndex tableName="customer_order"
                   indexName="idx_customer_order_customer_id"/>
    </rollback>
</changeSet>
```

This is a **snippet inside** a `databaseChangeLog` XML file, not a complete XML document. Liquibase checks that the `customer_order` table exists and that the chosen index name does not yet exist. If both conditions pass, the `createIndex` change executes. If either condition fails, `onFail="HALT"` stops the migration so operators can investigate.

### 3.2. Changelog Level

A precondition placed directly inside `databaseChangeLog` checks general conditions for the entire changelog flow, such as requiring the database to be PostgreSQL or requiring the migration account to satisfy an access policy. When the general condition is not met, none of the changesets in this scope should proceed.

XML skeleton example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="http://www.liquibase.org/xml/ns/dbchangelog
                        https://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <preConditions onFail="HALT" onError="HALT">
        <dbms type="postgresql"/>
    </preConditions>

    <changeSet id="2026-11-create-example" author="db-team">
        <createTable tableName="example_guarded">
            <column name="id" type="BIGINT">
                <constraints primaryKey="true" nullable="false"/>
            </column>
        </createTable>
    </changeSet>
</databaseChangeLog>
```

This checks that **the entire changelog** is designed for PostgreSQL. The `CONTINUE` and `MARK_RAN` policies are behaviors tied to **changeset-level preconditions**; do not place them arbitrarily at the changelog level. Some versions or integrations impose additional constraints on supported precondition types or attributes, so always verify against the exact Liquibase version used by your project.

### 3.3. Why Choose the Right Scope?

Suppose a changelog contains 20 changesets, and only one changeset uses a PostgreSQL-specific feature. If you place a DBMS check at the top of the changelog with `HALT` on MySQL, the **entire changelog** will be halted, including the 19 database-independent changesets. In that case, using `dbms="postgresql"` as a filter specifically on the specialized changeset may be more appropriate; if that selected changeset also needs to check a database object, place the precondition inside that specific changeset.

Conversely, if a module only supports PostgreSQL and every changeset depends on it, a changelog-level precondition expresses a clear global invariant.

## 4. Common Precondition Groups

Preconditions can inspect metadata, environment information, changeset history, or SQL query results.

| Precondition | Question to Answer | Usage Notes |
|---|---|---|
| `dbms` | What type of database is this? | Use when you need to **halt with a reason** on the wrong DBMS; if you only need to select compatible changesets, consider a DBMS filter. |
| `runningAs` | Is the connection using the required user? | Usernames and matching behavior may depend on the DBMS. |
| `tableExists` | Does the target table already exist? | Specify the right schema/catalog if multiple schemas exist. |
| `columnExists` | Is the column already in the table? | Helps guard column-addition steps; does not guarantee the column's type or constraints are correct. |
| `indexExists` | Does the index exist? | Index names and characteristics may depend on DBMS conventions. |
| `foreignKeyConstraintExists` | Has the foreign key already been created? | Identify the exact constraint name and related table. |
| `primaryKeyExists` | Does the table already have a primary key? | The existence of a PK does not prove the key structure matches expectations. |
| `sequenceExists` | Does the sequence already exist? | Suitable for DBMSs that use sequences. |
| `viewExists` | Does the view already exist? | Consider whether the view definition matches the current expected version. |
| `changeSetExecuted` | Has another changeset been recorded as executed? | Requires the exact `id`, `author`, and changelog path of the target changeset. |
| `sqlCheck` | Does the SQL query return the expected value? | The query must return **a single scalar value**; avoid queries with side effects. |

Available precondition types and detailed attributes vary depending on the Liquibase version and extensions. Do not guess a check's behavior from its name alone; consult the reference documentation for your pinned version.

### 4.1. Existence Checks and Content Checks Are Not the Same

`tableExists` only answers whether the table exists in the target database. It does not guarantee that the table has the expected columns, data types, constraints, or valid data.

For example, to add `NOT NULL` to `customer.email`: merely checking that the `customer` table exists is not enough. You need to know that the `email` column exists and that no rows still have `NULL`; if NULL data exists, the DDL adding the constraint may fail.

### 4.2. Compound Preconditions with AND, OR, and NOT

Preconditions can be combined logically:

- `and`: all child conditions must pass.
- `or`: at least one child condition must pass.
- `not`: negates the result of the child condition.

When multiple child preconditions appear in the same scope, the intent is normally that all of them must pass. For readability and to avoid relying on format-specific implicit behavior, you can declare `and` explicitly when conditions are complex.

XML example:

```xml
<preConditions onFail="HALT">
    <and>
        <tableExists tableName="customer"/>
        <columnExists tableName="customer" columnName="email"/>
        <not>
            <indexExists tableName="customer"
                         indexName="idx_customer_email"/>
        </not>
    </and>
</preConditions>
```

Avoid overly deep nesting without a good reason. Each branch should answer an assumption that can be clearly explained to an operator.

## 5. When to Use Filters vs. When to Use Preconditions?

### 5.1. Context: Classifying Purpose or Environment

Example of seed data intended only for the development environment:

```xml
<changeSet id="seed-demo-users" author="db-team"
           contextFilter="development">
    <insert tableName="demo_user">
        <column name="username" value="test-account"/>
    </insert>
</changeSet>
```

When the run's context filter configuration does not select `development`, this changeset is skipped by the filtering mechanism. You should not use `tableExists` to infer that you are in the development environment. A production database might still contain a `demo_user` table; table existence is not a reliable indicator of environment classification.

**Note:** in some versions or syntaxes, if the runner does not supply a context filter, a changeset with a context may still be considered for execution. For changes meant exclusively for one environment, use a deployment policy with explicit contexts, inspect the SQL preview, and consider mandatory-context syntax (for example `@` in a context expression if supported by your version). Never assume that leaving contexts empty always means "do not run."

### 5.2. Label: Selecting a Group of Changes by Release

Example of a change intended for a specific release:

```xml
<changeSet id="add-reporting-index" author="db-team"
           labels="reporting,release-42">
    <createIndex tableName="report_event" indexName="idx_report_event_time">
        <column name="created_at"/>
    </createIndex>
</changeSet>
```

Labels serve to group and select changesets. A `release-42` label does not verify whether the `report_event` table actually exists. If the change depends on that table, add a precondition or ensure the table-creation migration precedes it in the same changelog.

### 5.3. DBMS Filter: Selecting SQL for the Appropriate Database

Example of a change using a PostgreSQL-specific feature:

```xml
<changeSet id="pg-special-index" author="db-team" dbms="postgresql">
    <sql>CREATE INDEX idx_event_payload_gin ON event_log USING gin (payload);</sql>
</changeSet>
```

`dbms="postgresql"` is a filter: on other DBMSs, the changeset is not selected for execution under this scope. If you need to block deployment completely because **the entire module only supports PostgreSQL**, a `dbms` precondition with `onFail="HALT"` at the changelog level expresses a stronger policy.

### 5.4. Precondition: Checking Database Assumptions at Runtime

Example of adding an index to a table that might not yet have been created in certain environment states:

```xml
<changeSet id="add-customer-index" author="db-team">
    <preConditions onFail="HALT" onError="HALT">
        <tableExists tableName="customer"/>
    </preConditions>
    <createIndex tableName="customer" indexName="idx_customer_email">
        <column name="email"/>
    </createIndex>
</changeSet>
```

The `tableExists` precondition answers a specific question: **does the `customer` table exist in the target database?** If not, `HALT` stops and reports the discrepancy instead of silently skipping a critical change.

Do not turn preconditions into an indirect environment filter—for example, using `sqlCheck` on a data flag named `isProduction` to decide whether to run—when contexts or labels already express release scope accurately.

## 6. Policy When a Condition Fails: onFail

A precondition can **evaluate successfully but return false**. This is the situation `onFail` handles. It differs from failing to run the query or failing to evaluate the condition, which is handled by `onError`.

| Policy | Outcome When Condition Fails | Changeset History Recorded | When to Consider |
|---|---|---|---|
| `HALT` | Stops the deployment run with an error. | Does not mark the failing changeset as executed just because the precondition failed. | Recommended default for mandatory conditions, e.g., required table/column/constraint must exist. |
| `WARN` | Logs a warning and continues processing according to Liquibase semantics. | If the change runs successfully after the warning, history is recorded according to execution results. | Non-blocking warning conditions whose risks have already been evaluated. |
| `CONTINUE` | Skips the current changeset; future runs may evaluate it again. | Usually does not create an `EXECUTED` record for the skipped changeset. | A change step that may be deferred while the condition is not yet met. |
| `MARK_RAN` | Does not execute the changes, but records the changeset as having run. | Writes `EXECTYPE=MARK_RAN` into `DATABASECHANGELOG`. | Only when you have verified the database already has a state equivalent to the desired outcome. |

`CONTINUE` and `MARK_RAN` are only valid for **changeset-level** preconditions. `HALT` and `WARN` apply within their supported scopes according to your Liquibase version's documentation. Avoid assuming by default that `WARN` is always safe: it can allow a change to run even after its protective guard failed.

### 6.1. HALT Example — Mandatory Assumption

If a migration adding a foreign key requires the parent table to exist, use `HALT` to catch migration ordering errors:

```xml
<preConditions onFail="HALT"
               onFailMessage="Table parent_account not found">
    <tableExists tableName="parent_account"/>
</preConditions>
```

A custom message makes the log reason clear. A precondition error does not replace inspecting SQL logs and database state to identify the true root cause.

### 6.2. CONTINUE Example — Deferring an Optional Change

Suppose a system has a reporting feature that is only enabled after another migration; a changeset adding a reporting index could be deferred if the table does not yet exist:

```xml
<changeSet id="optional-report-index" author="db-team">
    <preConditions onFail="CONTINUE">
        <tableExists tableName="report_event"/>
    </preConditions>
    <createIndex tableName="report_event" indexName="idx_report_event_created">
        <column name="created_at"/>
    </createIndex>
</changeSet>
```

When the table does not exist, Liquibase skips the changeset and can retry it during a future `update`. This approach is only appropriate when missing the index does not break functionality or omit a mandatory constraint. For sequential critical migrations, `HALT` typically surfaces issues much earlier.

### 6.3. MARK_RAN Example — Only When the Effect Already Exists

A database imported from a legacy system might already contain a table that a migration intends to create. If you have **compared the structure** and confirmed the table is equivalent, the team may consider `MARK_RAN`:

```xml
<changeSet id="baseline-legacy-table" author="db-team">
    <preConditions onFail="MARK_RAN">
        <not>
            <tableExists tableName="legacy_customer"/>
        </not>
    </preConditions>
    <createTable tableName="legacy_customer">
        <column name="id" type="BIGINT">
            <constraints primaryKey="true" nullable="false"/>
        </column>
    </createTable>
</changeSet>
```

Here, if the table **already exists**, the `not(tableExists)` condition fails, so Liquibase marks the changeset as ran without re-creating the table. However, **existence** does not prove the table has the right primary key, data types, indexes, or data. Without verifying all required characteristics, `MARK_RAN` can mask schema drift and cause subsequent changesets to fail. In many workflows, a verified baseline or dedicated synchronization plan is easier to audit.

## 7. Distinguishing onFail and onError

A `tableExists` condition returning `false` when the table is missing is normally a **fail**, not an evaluation error. By contrast, if the database connection drops, metadata access permissions are insufficient, or the SQL in `sqlCheck` has a syntax error, Liquibase cannot evaluate the condition: this is an **error**.

Example:

```xml
<preConditions
    onFail="HALT"
    onError="HALT"
    onFailMessage="Data is not ready for schema change"
    onErrorMessage="Unable to evaluate migration precondition">
    <tableExists tableName="customer"/>
</preConditions>
```

Separating the two cases helps design clear messages and incident responses:

| Situation | Typical Classification | Remediation |
|---|---|---|
| Table does not exist and `tableExists` returns false | `onFail` | Check ordering, schema, and dependent migrations. |
| Column exists in a `not(columnExists)` condition | `onFail` | Inspect whether the existing column matches the expected definition. |
| `sqlCheck` returns `2` when `0` is expected | `onFail` | Remediate the data violating the invariant. |
| Query in `sqlCheck` references a non-existent column name | `onError` | Fix the SQL or the schema state the query relies on. |
| Migration account lacks permission to read metadata | May be `onError` | Check permissions and connectivity. |

In general, use `onError="HALT"` for schema safety checks. Ignoring check errors with `WARN` can allow DDL to run without knowing whether the condition actually holds.

## 8. Using sqlCheck to Verify Data Invariants

Metadata-based preconditions are not sufficient to inspect table contents. `sqlCheck` is useful when a condition requires an exact query.

For example, suppose you need to add a `NOT NULL` constraint to `customer.email`, but only if no NULL values remain:

```xml
<changeSet id="enforce-customer-email-not-null" author="db-team">
    <preConditions onFail="HALT" onError="HALT">
        <tableExists tableName="customer"/>
        <columnExists tableName="customer" columnName="email"/>
        <sqlCheck expectedResult="0">
            SELECT COUNT(*) FROM customer WHERE email IS NULL
        </sqlCheck>
    </preConditions>
    <addNotNullConstraint tableName="customer"
                          columnName="email"
                          columnDataType="VARCHAR(255)"/>
</changeSet>
```

Key takeaways:

1. `tableExists` and `columnExists` ensure the objects that `sqlCheck` depends on already exist.
2. `SELECT COUNT(*)` returns a scalar value; `expectedResult="0"` requires zero rows where `email IS NULL`.
3. If the NULL row count is greater than 0, the condition **fails** and `HALT` blocks adding `NOT NULL`.
4. If the query cannot run due to permissions or a SQL error, `onError` blocks the migration.
5. Even if the check passes, the application or another process might write data after the check runs. Coordinate transactions, locking, or an appropriate database deployment plan. Preconditions do not eliminate all race conditions.

`sqlCheck` should be a read-only query returning a single easily comparable value. Avoid `SELECT *`, queries returning multiple rows, data-modifying SQL, or overly expensive operations on production tables. For large datasets, evaluate the cost of `COUNT(*)` and an optimal verification strategy for your DBMS.

## 9. Preconditions Do Not Replace Other Mechanisms

### 9.1. Do Not Replace History and Checksums

Liquibase identifies a changeset by `id`, `author`, and changelog path, storing execution records in `DATABASECHANGELOG`. Checksums detect unauthorized or out-of-policy edits to already deployed changesets. If you move files or edit old changesets, preconditions cannot automatically fix a changed `FILENAME` identifier or recorded checksum.

If Liquibase suddenly treats old changesets as new after renaming a changelog, inspect the identifier path and `logicalFilePath`. Do not use `MARK_RAN` en masse just to paper over identity mismatches.

### 9.2. Do Not Automatically Make Migrations Idempotent

A change with a `not(tableExists)` precondition may skip creating a table if one already exists, but that does not prove the existing table has the **right structure**. Business-level idempotency requires checking the invariants that truly matter and designing changes accordingly.

### 9.3. Do Not Guarantee Safe Rollback

A precondition before `update` is not a guarantee that rollback can fully restore data state. For example, rolling back via `dropColumn` loses column data even if the initial precondition passed. Declare appropriate rollbacks and test them on a representative database.

### 9.4. Do Not Replace Migration Ordering

If changeset B requires a table created by changeset A, the right solution is to ensure A precedes B. Adding `onFail="CONTINUE"` so B silently waits for A can mask an ordering bug in the changelog. Preconditions help block and explain errors, not replace dependency design.

## 10. Verifying Preconditions Before Deployment

Preconditions evaluate **the state at the moment Liquibase runs**, so they must be tested against a representative database, not just by reading the changelog.

Practical workflow:

1. **Identify the changeset's target:** which environment, which database, and which release?
2. **Choose filters:** apply context, labels, and DBMS filters as intended; declare filters on the necessary changesets.
3. **List assumptions:** which tables must exist, which columns must not exist yet, and which data must be clean?
4. **Choose preconditions:** use metadata checks when sufficient, and `sqlCheck` when data values must be verified.
5. **Choose reactions:** `HALT` for mandatory invariants, and other options only when their consequences are understood.
6. **Validate format:** run `validate` on the changelog using the exact pinned Liquibase Core/extension/driver versions.
7. **Review pending changesets:** run `status` and inspect previewed SQL; ensure filters do not omit important migrations.
8. **Test on a suitable database:** reproduce "condition passes", "condition fails", and "condition errors" states to verify outcomes.
9. **Check history:** inspect `DATABASECHANGELOG` to see whether the changeset was executed, skipped, or recorded as `MARK_RAN`.
10. **Controlled release:** promote the same tested changelog artifact and tool version across development, staging, and production.

Example verification CLI commands (requiring securely provisioned connection configuration and credentials):

```bash
liquibase --changelog-file=db/changelog/master.xml validate
liquibase --changelog-file=db/changelog/master.xml status --verbose
liquibase --changelog-file=db/changelog/master.xml update-sql
```

Command names and options may vary across Liquibase versions; some documentation or older versions use `updateSQL`. **SQL preview and validation do not guarantee all preconditions will pass during live execution**, because schema/data can change between those two moments. Some checks rely on live metadata, queries, or extensions that SQL generation mode does not fully simulate. Always test `update` in a safe environment and verify logs, history, and post-run schema.

### 10.1. Matrix of Scenarios to Test

| Scenario | Filter | Precondition | Expected Outcome |
|---|---|---|---|
| Staging excludes production changeset | Unmatched | No need to evaluate to run the change | Changeset does not execute in this run. |
| Production selects changeset, table meets condition | Matched | Pass | Change executes and Liquibase records success. |
| Production selects changeset, dependent table missing | Matched | Fail, `onFail=HALT` | Deployment halts; failing changeset is not recorded as executed. |
| Optional changeset selected, condition missing | Matched | Fail, `onFail=CONTINUE` | Temporarily skipped; can be re-evaluated on a subsequent run. |
| Database already has an equivalent object | Matched | Fail, `onFail=MARK_RAN` | Change does not run; `MARK_RAN` status recorded if configuration is valid. |
| Precondition query lacks permissions | Matched | Error, `onError=HALT` | Halts; permissions or SQL must be fixed rather than continuing by default. |

## 11. Common Mistakes in Real Projects

**Mistake 1 — "Having a production context means preconditions aren't needed."** Context only describes scope. In production, migrations can still encounter missing tables, dirty data, duplicate constraints, or unexpected schema states.

**Mistake 2 — "If the table exists, just use MARK_RAN."** The table may have wrong column types, missing indexes, or non-standard manual definitions. Recording `MARK_RAN` without adequate verification can cause history to diverge from the desired state.

**Mistake 3 — "WARN makes the system more flexible and safer."** For mandatory conditions, WARN can allow a change to run in an invalid state. Use warnings only when a condition failure is informational and does not threaten correctness.

**Mistake 4 — "Preconditions always run on every update."** Already recorded changesets can be skipped; filters or execution rules also affect whether they are evaluated. If you need periodic health checks, design a dedicated observability mechanism.

**Mistake 5 — "CONTINUE is the same as MARK_RAN."** CONTINUE skips and allows re-evaluation later; MARK_RAN records the changeset as ran without applying the change. Both produce different history states.

**Mistake 6 — "sqlCheck is an absolute safety guarantee."** Query results can change before the DDL actually executes. In systems with concurrent writes, add appropriate transaction control, locking, or migration strategies.

**Mistake 7 — "Testing on an empty database is enough."** Preconditions are primarily written to protect upgrades on live schemas. Test against databases with representative history, data, and structure.

## 12. Precondition Design Checklist

- [ ] Clearly separate filters selecting **scope** from preconditions checking **actual runtime conditions**.
- [ ] Place preconditions at the changeset or changelog level appropriate to what is being guarded.
- [ ] Express the required invariant explicitly rather than checking an indirect proxy.
- [ ] Choose `onFail` and `onError` intentionally; understand the difference between fail and error.
- [ ] Use `CONTINUE` or `MARK_RAN` only in valid changeset-level scopes.
- [ ] For `MARK_RAN`, verify that actual schema/data matches the migration's intended outcome.
- [ ] For `WARN`, verify that continuing execution will not corrupt data or schema.
- [ ] For `sqlCheck`, ensure the query is read-only, returns a single value, and has acceptable cost.
- [ ] Do not edit an already deployed changeset just to add a precondition without reviewing checksum impact.
- [ ] Run `validate`, `status`, SQL preview, and test migrations against a representative database state.
- [ ] Inspect logs and `DATABASECHANGELOG` to confirm actual execution outcomes.
- [ ] Test rollback and recovery plans independently of update-path preconditions.

## 13. Self-Check Questions

1. Which two different questions do filters and preconditions answer before a changeset executes?
2. If you want a changeset to run only on PostgreSQL, when should you use the `dbms` attribute and when should you use a `dbms` precondition?
3. Does the `production` context guarantee that the target table exists? Why or why not?
4. How can a changelog-level precondition affect other changesets differently from a changeset-level precondition?
5. Between `tableExists` returning false and `sqlCheck` having a syntax error, which triggers `onFail` and which triggers `onError`?
6. What is the difference in recorded history between `CONTINUE` and `MARK_RAN`?
7. Why is `WARN` dangerous if a precondition protects a mandatory data constraint?
8. Why is `tableExists` insufficient to conclude that a legacy table matches the desired schema?
9. Does a `sqlCheck` returning `0` at check time prevent all race conditions before DDL executes?
10. Why do preconditions not replace checksums, `logicalFilePath`, changeset ordering, or rollback plans?

When designing migrations with Liquibase, use **filters** to determine **whether a changeset belongs to the deployment run**, and use **preconditions** to verify **whether the database meets the necessary conditions for execution**. Choosing the right check scope and failure reaction keeps deployment history clear, preserves auditability, and reduces the risk of unexpected schema or data changes.
