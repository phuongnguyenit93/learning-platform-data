# Adding Columns and Choosing Default Values in Liquibase

## 1. Objectives and Scope

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, learners manage schema and data changes through **changelogs, changesets, preconditions, checksums, and deployment history**, while practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson in the **Table Changes** group focuses on a very common operation: **adding columns to an existing table and deciding default values for the new column**.

For example, an order-processing application has a `purchase_order` table and wants to add a `processing_state` column. A seemingly simple design — `VARCHAR(24) DEFAULT 'PENDING' NOT NULL` — actually raises several questions:

- What value will **existing** orders have in the new column?
- What default value will **orders created after the migration** receive when an `INSERT` omits the column?
- If the application explicitly sends `NULL`, will the default be applied?
- Does the column need `NOT NULL` immediately, or should it be rolled out in stages?
- Does existing data need to be *backfilled* using business rules that differ from the default for new data?
- On a large table, how long will the migration hold locks, and will it impact active transactions?
- If a rollback is needed, will dropping the column lose data written after deployment?

Answering these questions before writing a changeset matters more than simply memorizing the `defaultValue` attribute.

### After This Lesson, You Should Be Able To

1. Write `addColumn` changesets to add one or more columns with appropriate data types and constraints.
2. Distinguish `defaultValue*` from `value*`, and schema defaults from operations that update existing data.
3. Choose strategies for adding nullable columns, adding defaults, backfilling, and enforcing `NOT NULL` according to business requirements and DBMS capabilities.
4. Build verification, rollback, or forward-fix plans for migrations on clean databases and databases with existing data.
5. Integrate these checks into the Liquibase CLI, Spring Boot, or CI/CD without editing already-deployed changesets.

## 2. Three Concepts to Separate

### 2.1. Adding a Column Is a Structural Change

`addColumn` is the Liquibase change type used to describe adding columns to an existing table. Liquibase reads the changelog, identifies the DBMS, and generates the appropriate DDL statement if supported by that DBMS. Example:

```yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-01-add-processing-state
      author: database-team
      changes:
        - addColumn:
            tableName: purchase_order
            columns:
              - column:
                  name: processing_state
                  type: VARCHAR(24)
      rollback:
        - dropColumn:
            tableName: purchase_order
            columnName: processing_state
```

This example only adds the column, without declaring a default or `NOT NULL`. On common DBMS engines, the column will allow `NULL` unless another constraint applies. Exact behavior still needs verification on the target DBMS and schema; never assume default choices are identical across all engines.

### 2.2. Column Defaults Apply When `INSERT` Omits a Value

A *column default* is part of the column definition in the database. In most cases, when a new row is inserted **without specifying that column** or by using the `DEFAULT` keyword per DBMS syntax, the database applies the declared default.

Example with a `PENDING` default:

```sql
INSERT INTO purchase_order (id, customer_id)
VALUES (501, 42);

-- processing_state receives the default if the column was declared DEFAULT 'PENDING'
```

Conversely, a statement writing `processing_state = NULL` is **not equivalent** to omitting the column:

```sql
INSERT INTO purchase_order (id, customer_id, processing_state)
VALUES (502, 42, NULL);

-- Normally this is an explicit NULL:
-- nullable column: stores NULL; NOT NULL column: rejected.
```

Certain DBMS engines or special mechanisms have specific rules regarding defaults when writing `NULL`; therefore, do not rely on a default to fix `NULL` values actively sent by the application. Verify the actual write path.

### 2.3. Backfill Is Updating Existing Data

Backfilling is the process of populating values for rows already in the table, usually via `UPDATE` or a batch job. This is a **data change**, distinct from setting a column default for future rows.

The two goals may differ: older orders might carry the `LEGACY` state, while new orders created after deployment carry `PENDING`. Setting a `PENDING` default and assuming every old row should also receive `PENDING` can corrupt business data semantics.

## 3. `defaultValue*` and `value*`: Similar Names, Different Purposes

Liquibase provides attributes related to defaults and values inside column definitions. You must choose **the right value type and the right effect**.

| Common Attribute | Primary Meaning | Illustrative Scenario |
|---|---|---|
| `defaultValue` | String-typed column default | `defaultValue: PENDING` for `VARCHAR` |
| `defaultValueNumeric` | Numeric column default | `defaultValueNumeric: 0` for `INTEGER` |
| `defaultValueBoolean` | Boolean column default | `defaultValueBoolean: false` |
| `defaultValueDate` | Date or time default in Liquibase-supported syntax | A fixed date for a date column |
| `defaultValueComputed` | Default expression evaluated by the DBMS | `CURRENT_TIMESTAMP` on supported DBMS engines |
| `defaultValueSequenceNext` | Next value from a sequence, when supported by the DBMS | Sequence-based numbering |
| `value`, `valueNumeric`, `valueBoolean`, `valueDate`, `valueComputed` | Value used to set data in corresponding operations; in `addColumn`, `value` may be used to populate **existing** rows | Assigning an initial value to legacy data |

**Do not combine conflicting `defaultValue*` attributes on the same column.** Pick the variant matching the actual data type and DBMS. For instance, do not use the string `'false'` when you want an explicit boolean; use `defaultValueBoolean: false` where appropriate.

Specifically:

- **`defaultValue*`** describes the **column default in the schema**. When adding a column with a default to a table that already contains data, how the DBMS exposes or materializes values for existing rows can differ; test on the target DBMS and specific version. Neither assume existing rows are definitely `NULL` nor assume populating every existing row physically is free.
- **`value*`** inside an `addColumn` definition may be used by Liquibase to **populate values for existing rows**, without necessarily creating a schema default for future `INSERT` statements. Processing existing rows can generate extra update operations, increasing execution time and logging/locking on large tables.
- When you need a **conditional backfill** (for example, only rows without a status, or older rows filtered by `created_at`), an `update` changeset with an explicit `where` clause or a batch backfill job is usually easier to control than applying a blanket `value` across the entire table.

### 3.1. Adding a Column with a String Default Value

```yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-02-add-state-with-default
      author: database-team
      changes:
        - addColumn:
            tableName: purchase_order
            columns:
              - column:
                  name: processing_state
                  type: VARCHAR(24)
                  defaultValue: PENDING
      rollback:
        - dropColumn:
            tableName: purchase_order
            columnName: processing_state
```

This is an **alternative** to the changeset in Section 2.1, not a follow-up step to run on the same table. If `processing_state` was already added earlier, do not run `addColumn` again for that column name; when adding a default to an existing column, use `addDefaultValue` as shown later.

### 3.2. Default Values Must Match the Column Type

```yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-03-add-metadata
      author: database-team
      changes:
        - addColumn:
            tableName: purchase_order
            columns:
              - column:
                  name: retry_count
                  type: INTEGER
                  defaultValueNumeric: 0
              - column:
                  name: requires_review
                  type: BOOLEAN
                  defaultValueBoolean: false
              - column:
                  name: received_at
                  type: TIMESTAMP
                  defaultValueComputed: CURRENT_TIMESTAMP
```

The three columns use three different default types: numeric, boolean, and temporal expression. The example assumes the DBMS understands `BOOLEAN`, `TIMESTAMP`, and `CURRENT_TIMESTAMP` compatibly. When running on SQL Server, Oracle, or a different DBMS version, data types or expressions must be verified/adjusted; a Liquibase change type does not guarantee all types and default expressions are portable.

A **computed default** such as `CURRENT_TIMESTAMP` is typically evaluated by the DBMS when a new row is inserted; do not confuse it with a fixed date placed in the changelog. Support for `defaultValueComputed`, whether an expression counts as a dynamic default, and timezone outcomes all depend on the DBMS. For auto-increment keys, distinguish sequences/identity from ordinary defaults; never assume `defaultValueSequenceNext` reproduces full auto-increment behavior across every DBMS.

### 3.3. `value` for Existing Data Is Not Equivalent to `defaultValue`

```yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-04-add-legacy-marker
      author: database-team
      changes:
        - addColumn:
            tableName: purchase_order
            columns:
              - column:
                  name: origin_marker
                  type: VARCHAR(24)
                  value: LEGACY
```

In the context of `addColumn`, `value: LEGACY` expresses the intent to populate existing rows **without establishing a `LEGACY` default for all future rows**. Use this only when all historical rows genuinely need the same value and you have verified the SQL Liquibase generates. On very large tables, evaluate the cost of updating every row and the risk of long transactions/locks.

This is also an independent example on a separate column. In practice, if existing rows need one value while new rows need another, splitting into `addColumn`, `addDefaultValue`, and a conditional backfill is much clearer.

## 4. Three Design Options When Adding a Column

| Option | Choose When | Benefits | Risks to Manage |
|---|---|---|---|
| **A. Add nullable column without default** | Older app versions temporarily do not know the column; data will be filled later | Fewest assumptions about old data; easy to split deployment phases | Readers may encounter `NULL`; requires fallback/backfill handling |
| **B. Add column with default, still nullable** | Every new record omitting the column must receive a uniform value | Prevents new rows from missing values when `INSERT` omits the column | Explicit `NULL` can still appear; existing-row behavior and DDL cost vary by DBMS |
| **C. Add `NOT NULL` column with default** | The default value is valid for all cases and the DBMS executes the DDL within acceptable limits | Enforces the invariant in a single change | May require updating existing rows; risk of locks/table rewrite; hard for zero-downtime if app is incompatible |

No single option is always best. For continuously running applications and large tables, Option A followed incrementally by defaults, backfill, and constraints is usually safer and easier to verify. For newly created or small tables, Option C may be suitable once tested on the target DBMS.

### 4.1. When to Choose `NOT NULL` Upfront?

Standalone example:

```yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-05-add-review-flag
      author: database-team
      changes:
        - addColumn:
            tableName: purchase_order
            columns:
              - column:
                  name: requires_review
                  type: BOOLEAN
                  defaultValueBoolean: false
                  constraints:
                    nullable: false
      rollback:
        - dropColumn:
            tableName: purchase_order
            columnName: requires_review
```

This design makes sense if `false` has a clear business meaning for every existing order, the running application can read and write the column, and the change has been tested on representative data. If `false` means "verified as not needing review", assigning it to all unreviewed legacy rows can corrupt data semantics. In that case, use an intermediate state or phase the rollout to evaluate rows individually.

## 5. Multi-Phase Workflow: expand → default → backfill → constrain

Consider a `purchase_order` table that already contains many records. Business requirement: every **new** order must have `processing_state = PENDING` when the application omits a value, whereas **existing** orders must be classified as `LEGACY` until data conversion finishes. Long-term, the column must be `NOT NULL`.

This design can be executed across four changesets or multiple release waves. Each step runs only after its prerequisites are met; the snippets below illustrate a DBMS that supports the corresponding change types.

### Phase 1 — Add Nullable Column Without Default

```yaml
databaseChangeLog:
  - changeSet:
      id: order-state-01-expand
      author: database-team
      changes:
        - addColumn:
            tableName: purchase_order
            columns:
              - column:
                  name: processing_state
                  type: VARCHAR(24)
      rollback:
        - dropColumn:
            tableName: purchase_order
            columnName: processing_state
```

During this phase, the application must tolerate the column being absent or `NULL` during transition, or provide appropriate read fallbacks. Rolling back via `dropColumn` is only safe before the application uses the column and writes data worth keeping. Once the column holds new data, dropping it will lose that data.

### Phase 2 — Set Default for New `INSERT` Statements

```yaml
databaseChangeLog:
  - changeSet:
      id: order-state-02-default
      author: database-team
      changes:
        - addDefaultValue:
            tableName: purchase_order
            columnName: processing_state
            columnDataType: VARCHAR(24)
            defaultValue: PENDING
      rollback:
        - dropDefaultValue:
            tableName: purchase_order
            columnName: processing_state
            columnDataType: VARCHAR(24)
```

`addDefaultValue` alters the default property of an **existing column**; it does not update old rows. `dropDefaultValue` removes the default on rollback; the name and required attributes of this command can differ across DBMS engines, so confirm with `update-sql` and `rollback-sql` on your exact Liquibase version. On some DBMS engines, a default is also a named constraint; manage `defaultValueConstraintName` when supported by the DBMS.

During Phase 2, `NULL` rows can still exist from historical data, explicit `NULL` writes from the application, or in-flight transactions during rollout. Therefore, verify the data before adding `NOT NULL`.

### Phase 3 — Backfill Historical Data per Business Rules

```yaml
databaseChangeLog:
  - changeSet:
      id: order-state-03-backfill
      author: database-team
      changes:
        - update:
            tableName: purchase_order
            columns:
              - column:
                  name: processing_state
                  value: LEGACY
            where: "processing_state IS NULL"
```

`where: "processing_state IS NULL"` avoids overwriting rows that already have an explicit value. However, this condition could also update a new order where the application intentionally wrote `NULL`; if you must separate **old rows** from **new rows**, add a reliable criterion such as a cutover timestamp or an agreed-upon key, and verify that logic against real data. Never rely on an unverified date predicate and assume every row is classified accurately.

This `update` changeset **does not have a universally safe rollback to restore old data**: you cannot simply reset every `LEGACY` value back to `NULL`, because some rows may have been legitimately updated by the application after the migration. Before live deployment, prepare a snapshot/backup or an audit table tracking modified rows if data rollback is required, or build a controlled forward-fix plan. Do not mistake the lack of an automatic rollback for a lack of risk.

On large tables, a single `UPDATE` can hold long locks, generate heavy redo/WAL, fill transaction logs, and impact the application. You can move the backfill into a batched operational job with checkpoints and resume capability, **provided completion state is strictly tracked before applying constraints**. Never assume an asynchronous job is "done" merely because Liquibase finished the column-creation changeset.

### Phase 4 — Verify No `NULL` Remains, Then Enforce `NOT NULL`

Before enforcing the constraint, run a query suited to your DBMS:

```sql
SELECT COUNT(*) AS missing_state_count
FROM purchase_order
WHERE processing_state IS NULL;
```

If the result is not `0`, do not add `NOT NULL` yet. Continue backfilling and fix application write paths so they stop producing `NULL` values. Once the condition holds and the deployment window is appropriate:

```yaml
databaseChangeLog:
  - changeSet:
      id: order-state-04-not-null
      author: database-team
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: "SELECT COUNT(*) FROM purchase_order WHERE processing_state IS NULL"
      changes:
        - addNotNullConstraint:
            tableName: purchase_order
            columnName: processing_state
            columnDataType: VARCHAR(24)
      rollback:
        - dropNotNullConstraint:
            tableName: purchase_order
            columnName: processing_state
            columnDataType: VARCHAR(24)
```

`sqlCheck` acts as a safeguard right when the changeset runs, though it does not replace preparing the application or evaluating concurrency. On DBMS engines with relevant transaction/locking semantics, account for race conditions between the check and applying the constraint; the DDL statement itself is the final enforcement mechanism. Never assume the precondition eliminates all concurrent-write risks.

This example illustrates a **sequence of changes**; in real projects, you may need to split it across multiple application releases or use DBMS-specific syntax to minimize locking. Actual changelog files must be ordered properly, with stable `id`/`author` values on every changeset.

### 5.1. Deployment Progression Diagram

```mermaid
flowchart TD
    A[Add nullable column] --> B[Deploy app supporting old and new states]
    B --> C[Set default for INSERTs omitting the column]
    C --> D[Backfill historical data per business rules]
    D --> E{Any NULLs or old writers left?}
    E -- Yes --> D
    E -- No --> F[Apply NOT NULL]
    F --> G[Monitor and clean up old structures only when safe]
```

This sequence preserves backward compatibility (*expand/contract*), though exact timing depends on write flows, data, application deployment strategy, and DBMS. Having "zero NULLs" at one moment is insufficient if an older writer can still insert `NULL` the next moment.

## 6. When Should `defaultNullValue` Be Used?

Liquibase provides a `defaultNullValue` option on certain operations such as `addNotNullConstraint`, used to populate rows that are currently `NULL` before adding the constraint on supported DBMS/versions. Illustrative example:

```yaml
databaseChangeLog:
  - changeSet:
      id: order-state-not-null-with-fill
      author: database-team
      changes:
        - addNotNullConstraint:
            tableName: purchase_order
            columnName: processing_state
            columnDataType: VARCHAR(24)
            defaultNullValue: UNKNOWN
```

This is an **alternative** to the separate backfill and constraint steps in Section 5, not a follow-up changeset to run after `NOT NULL` is already applied. It is suitable when **every `NULL` row must receive the exact same valid value**, the table is small or the data-update cost has been evaluated, and the behavior has been verified on the target DBMS.

Do not confuse `defaultNullValue` with `defaultValue`:

- `defaultNullValue` **fills existing NULL values** while adding the constraint, where supported by the change type/DBMS.
- `defaultValue` sets the **column default** for new writes according to DBMS rules.

Do not apply `defaultNullValue: UNKNOWN` just to get a migration past an error if `UNKNOWN` is not a valid business state. An explicit "unknown" state is sometimes better than a wrong guess, but it must be defined and handled at the application layer.

## 7. Special Scenarios with Default Values

### 7.1. Zero (`0`), Empty String, and `NULL` Are Not Equivalent

- `defaultValueNumeric: 0` is **the number zero**, which might mean "zero retry attempts so far".
- `defaultValue: ""` is an **empty string**, not equivalent to `NULL`, and sometimes masks missing data.
- Having no default does not automatically equate to `NULL` under all constraints: if a column is `NOT NULL` and the application omits a value, the DBMS normally rejects the `INSERT` when no valid default exists.
- Sentinel values like `UNKNOWN` or `-1` require clear business conventions and controls so they are never mistaken for real values.

In YAML, when a value looks easy to misparse as another type (for example `yes`, `on`, numbers with leading zeros, or strings containing `:` or `#`), wrap it in quotes and use the right Liquibase `defaultValue*` variant. Never let the YAML parser accidentally decide your business data type.

### 7.2. Fixed Timestamps vs. Insertion-Time Computed Timestamps

A fixed date in a changelog differs from an expression like `CURRENT_TIMESTAMP`. If the requirement is to record "when the row was created", you generally need a dynamic default supported by the DBMS; if the requirement is to mark a "data migration date", distinguish **migration time** from each row's **insert time**. With `TIMESTAMP`, pay attention to timezones, conversion rules, precision, and DBMS capabilities.

Example:

```yaml
- column:
    name: created_at
    type: TIMESTAMP
    defaultValueComputed: CURRENT_TIMESTAMP
```

This is just a column snippet, not a standalone changelog. Some DBMS engines evaluate transaction-level versus statement-level timestamps differently; therefore, `CURRENT_TIMESTAMP` does not automatically guarantee compliance with the application's time policy.

### 7.3. Defaults Can Change Without Adding Another Column

If the business rule changes from `PENDING` to `QUEUED` for new rows, use `addDefaultValue` in a **new changeset** on the existing column to change the default per DBMS rules, after reviewing impact. The new default **does not automatically convert all old rows** from `PENDING` to `QUEUED`. Changing stored rows is a separate data migration with its own selection criteria and rollback plan.

In some DBMS engines such as SQL Server, a default can be backed by a named constraint; creating, replacing, or dropping defaults requires attention to constraint names and Liquibase support. Never copy a PostgreSQL changelog snippet over to SQL Server assuming the generated SQL and rollback are identical.

## 8. Design Choices by Table Size and DBMS

### 8.1. `ALTER TABLE` Is Not a "Free" Operation

On small tables, adding a column with defaults and constraints is easy to test. On tables with hundreds of millions of rows, the following costs can dictate your strategy:

1. **Metadata lock or schema lock:** DDL may wait on active transactions and block reads/writes for a period.
2. **Table rewrite or bulk updates:** certain column/default/constraint combinations may require scanning or rewriting many rows.
3. **Redo/WAL, replication, and backups:** backfilling increases log volume and replica lag.
4. **DDL atomicity:** not every DBMS rolls back DDL fully inside a transaction.
5. **Application behavior:** old and new versions may write to the table concurrently during a rolling deployment.

For example, modern PostgreSQL versions include optimizations for `ADD COLUMN` with non-volatile defaults per DBMS rules; this **does not mean** every default, every `NOT NULL` constraint, and every backfill avoids touching data or acquiring locks. MySQL, SQL Server, and Oracle each have their own limits, version behaviors, and DDL modes. Testing on the exact target DBMS and version, with representative data volume and load, matters far more than applying a generic "quick trick".

### 8.2. Consider Separating Backfill from the Migration Transaction

For large backfills, a single `update` changeset spanning millions of rows can cause outages even when the column-addition DDL itself is fast. Options include:

- Moving the backfill to an application job or operational tool with batch size limits, throttling, checkpoints, and resumability.
- Iterating over an ascending key or suitable index to avoid repeated full table scans.
- Keeping the job idempotent: re-running a batch never corrupts results.
- Monitoring remaining `NULL` row counts, replica lag, lock waits, and transaction durations.
- Applying `NOT NULL` only after data backfill is complete and active writers can no longer produce invalid values.

If the backfill runs outside Liquibase, `DATABASECHANGELOG` **does not automatically track the completion status** of that job. You need a pipeline gate or a precondition checking actual state. Never mark a backfill changeset as completed while a background job is still running.

### 8.3. Two Different Kinds of Locks

Liquibase's `DATABASECHANGELOGLOCK` serializes Liquibase processes sharing the lock table during migrations. It **does not replace** DBMS locks caused by `ALTER TABLE`, `UPDATE`, or constraint validation. A migration can hold the Liquibase lock exclusively and still wait on a DBMS schema lock or block application queries. When investigating incidents, inspect both types of locks.

## 9. Preconditions, Checksums, and History When Adding Columns

### 9.1. Preconditions to Detect Unexpected State

If your project requires verifying the column does not already exist before adding it, declare explicit halt conditions:

```yaml
databaseChangeLog:
  - changeSet:
      id: add-priority-column
      author: database-team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: purchase_order
        - not:
            - columnExists:
                tableName: purchase_order
                columnName: priority_level
      changes:
        - addColumn:
            tableName: purchase_order
            columns:
              - column:
                  name: priority_level
                  type: INTEGER
```

Preconditions surface whether the table is missing or the column already exists. They do not turn the change into a harmless repeatable operation: if the column already exists due to manual intervention, verify the column definition and history before deciding whether to record the changeset. Never use `onFail: MARK_RAN` merely to bypass an unexplained discrepancy, as that can make `DATABASECHANGELOG` report completion while the schema does not match.

### 9.2. Do Not Edit Deployed Changesets to Change a Default

Liquibase identifies changesets by `id`, `author`, and changelog file identity (which may be affected by `logicalFilePath`), storing execution state and checksums in `DATABASECHANGELOG`. If you deployed an `addColumn` changeset and later alter its `defaultValue` or `constraints` inline, you can trigger a checksum mismatch or leave environments in divergent states.

The safe practice is to **leave executed changesets untouched** and add a new changeset, such as `addDefaultValue`, `dropDefaultValue`, `addNotNullConstraint`, or `dropNotNullConstraint`. Never change `id`/`author` or delete history rows to force Liquibase to re-run an existing structural change.

### 9.3. Contexts and Labels Do Not Replace Functional Dependencies

If `processing_state` is required by the application across all environments, do not attach `contextFilter: development` simply because it was tested in development first. When a subsequent step depending on that column runs in production, the environment missing the column will fail. Use contexts and labels deliberately for seed data or feature toggles; never use them to hide foundational structural changes from environments that require them.

## 10. Verifying Migrations Before and After Execution

A deployment workflow should verify the **changelog**, **planned SQL**, **target schema**, **existing data**, and **rollback safety**. Use the Liquibase CLI commands matching your installed version:

```bash
liquibase --defaults-file=config/liquibase-test.properties validate
liquibase --defaults-file=config/liquibase-test.properties status --verbose
liquibase --defaults-file=config/liquibase-test.properties update-sql
```

`validate` checks the validity of many changelog elements; `status --verbose` lists pending changesets; `update-sql` generates the expected SQL without executing DDL/DML. The goal is to know exactly how Liquibase will add the column, whether the right default/constraint types are generated, and whether any unexpectedly large `UPDATE` statements appear.

For rollback, run the rollback SQL generation command supported by your Liquibase version with an **explicit rollback target** (tag, count, or supported timestamp), then test it on a safe database. Never automatically roll back production simply because one test fails. In particular, `DROP COLUMN` deletes data written after the migration and may be unrecoverable without a backup.

### 10.1. Data Verification Queries

Examples of straightforward read-only SQL verification queries:

```sql
-- 1. How many orders are still missing a state?
SELECT COUNT(*) AS null_count
FROM purchase_order
WHERE processing_state IS NULL;

-- 2. How are current values distributed?
SELECT processing_state, COUNT(*) AS row_count
FROM purchase_order
GROUP BY processing_state
ORDER BY row_count DESC;
```

To verify defaults and nullability, query the DBMS metadata views. Example on PostgreSQL:

```sql
SELECT column_name, data_type, column_default, is_nullable
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'purchase_order'
  AND column_name = 'processing_state';
```

`information_schema` support varies by DBMS; adjust the `schema` and query for your engine. Cross-check metadata against application reality: having a `PENDING` default does not prove the application always sends valid values or that all rows have been backfilled.

### 10.2. Checking Liquibase History

```sql
SELECT ID, AUTHOR, FILENAME, DATEEXECUTED, ORDEREXECUTED,
       EXECTYPE, MD5SUM
FROM DATABASECHANGELOG
ORDER BY ORDEREXECUTED;
```

This query illustrates commonly inspected history fields; the table may reside in a different metadata schema depending on configuration, and syntax should be adjusted for your DBMS. Confirm that the `expand`, `default`, `backfill`, and `not-null` changesets are recorded as planned. Never infer schema correctness from history alone: inspect the actual columns, defaults, constraints, and data.

### 10.3. Minimum Verification Matrix

| Scenario | What to Verify |
|---|---|
| Clean database or newly created table | Changesets run in order; final schema is accurate |
| Table with legacy rows | Backfill classifies accurately and does not overwrite valid values |
| `INSERT` omitting the column | Database applies the chosen default |
| `INSERT` providing an explicit value | Database retains the supplied value if valid |
| `INSERT` providing `NULL` | Behavior matches nullable/NOT NULL and DBMS rules |
| Production-representative data volume | DDL duration, backfill cost, locks, and replication lag stay within limits |
| Re-running `update` | Already-applied changesets do not re-execute unexpectedly |
| Rollback or forward-fix | No unintended data loss; recovery strategy is verified |

## 11. Spring Boot and CI/CD: Coordinating Schema Changes with the Application

When Liquibase is integrated into Spring Boot, the changelog is typically configured via `spring.liquibase.change-log`, for example:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
```

For multi-replica applications, explicitly decide whether migrations run at startup or in a dedicated deployment job. If both can run, all runners must point to the right database and share the same Liquibase metadata. `DATABASECHANGELOGLOCK` coordinates concurrent runners, but it neither guarantees **the application is already compatible with the new column** nor makes backfills faster.

In CI/CD, you can structure verification gates:

1. Validate changelogs and changeset metadata in the pull request.
2. Generate `update-sql` using the target DBMS, driver, Liquibase version, and target configuration.
3. Deploy the **expand** step before new application code requires reading/writing that column.
4. Enable the default or deploy code writing appropriate values; prevent old writers from explicitly sending `NULL`.
5. Run a monitored backfill with data-driven completion verification.
6. Only after all relevant application versions are compatible, enforce `NOT NULL` or stricter constraints.
7. Reconcile `DATABASECHANGELOG`, schema, data, and operational metrics after deployment.

You do not need to put all seven steps into a single `update` run; several steps require multiple application release waves. The pipeline should record the changelog version, reviewed SQL, target environment, and cutover timestamps. For critical migrations, add an approval gate before the constraint or cleanup phase.

## 12. Common Mistakes When Adding Columns and Choosing Defaults

| Mistake | Why It Is Dangerous | How to Fix |
|---|---|---|
| Confusing `defaultValue` with `value` | Mixes up defaults for new rows with updating existing rows | Choose the right attribute and inspect generated SQL |
| Assuming `DEFAULT` always replaces `NULL` | Explicitly written `NULL` may bypass the default | Test real write flows, inspect data and constraints |
| Enforcing `NOT NULL` while legacy data is unhandled | DDL can fail or trigger heavy updates/locks | Expand, then backfill and constrain in phases |
| Applying `PENDING` to all legacy orders without checking business logic | Can turn historical states into false information | Separate historical backfill from new-row defaults |
| Using `CURRENT_TIMESTAMP` without considering timezones | Timestamps may carry unintended meaning | Lock down temporal semantics and test on target DBMS |
| Thinking `rollback: dropColumn` is always safe | Drops post-deployment data as well | Test rollback, keep backups/forward-fixes, protect data |
| Running full-table `UPDATE` during peak hours | Can spike locks/logs and extend replication lag | Assess volume, batch updates, or reschedule window |
| Editing an executed changeset to alter a default | Causes checksum mismatches or environment drift | Add a new changeset with `addDefaultValue`/`dropDefaultValue` |
| Using `MARK_RAN` to skip a column of unknown origin | History may no longer reflect actual schema state | Inspect actual schema and resolve drift under control |
| Checking only `DATABASECHANGELOG` to declare success | Fails to verify null counts, defaults, or actual data | Inspect schema and query data after execution |

## 13. Real-World Scenario and Choosing an Approach

Suppose an order service has 30 million rows, deploys via rolling updates, and has a new requirement to track `processing_state`. One team proposes running `addColumn` immediately with `defaultValue: PENDING` and `nullable: false`. The proposal looks concise, yet lacks critical checks: are legacy orders genuinely pending? Can the database add a column with a default as a fast metadata-only change, or does it require a table rewrite? While two application versions run simultaneously, will the older version explicitly send `NULL`? Will a rollback preserve states of newly created orders?

A more controlled plan:

1. **Lock down semantics:** `LEGACY` for unclassified historical orders; `PENDING` for new orders awaiting processing. Check whether states like `UNKNOWN`, `PROCESSING`, or `COMPLETED` are also needed.
2. **Measure data and DBMS behavior:** verify table size, related indexes, `ALTER TABLE` transaction/locking behavior, and error recovery capabilities.
3. **Expand:** add the nullable column, ensuring both old and new application versions operate cleanly.
4. **Default:** set the default for new `INSERT`s that omit the column, while updating read/write code to handle `NULL` during transition.
5. **Backfill:** update legacy rows in throttled, resumable batches; avoid blindly touching rows created after cutover.
6. **Constrain:** once the null count reaches 0 and all writers uphold the invariant, apply `NOT NULL` during a pre-assessed deployment window.
7. **Verify and recover:** reconcile logs, SQL, schema, and `DATABASECHANGELOG`; test rollback or forward-fix on a copy with representative data.

None of these steps require hand-editing or tampering with Liquibase metadata. Use new changesets for schema changes, controlled jobs for large data processing when needed, and real queries to drive deployment decisions.

## 14. Checklist Before Merging an Add-Column Changeset

- [ ] Data type, length, nullability, and business meaning of the new column are defined.
- [ ] Defaults for new rows are separated from handling of existing rows.
- [ ] `defaultValue*`/`value*` variant matches the data type, intent, and DBMS.
- [ ] Tested `INSERT` omitting the column, providing an explicit value, and providing `NULL`.
- [ ] If historical data exists, the backfill plan separates old from new rows and has measurable completion criteria.
- [ ] Ordering among expand, app deployment, setting default, backfill, and `NOT NULL` is documented.
- [ ] Locking, DDL duration, rewrite potential, transaction log, and replication impact are evaluated for large tables.
- [ ] Rollback will not cause unwanted data loss; if safe rollback is impossible, forward-fix and backup plans are ready.
- [ ] Deployed changesets do not have `id`, `author`, `logicalFilePath`, or content edited just to alter a default.
- [ ] `validate`, `status --verbose`, and `update-sql` were run in verification against the target DBMS and configuration.
- [ ] `DATABASECHANGELOG`, column/default/constraint metadata, and actual data were verified after test migration.
- [ ] Spring Boot/CI/CD agree on migration ownership; replicas do not run incompatible changes simultaneously.

Adding a column with `addColumn` is only the first step. Designing defaults requires distinguishing **new rows, existing rows, and explicit `NULL` writes**, alongside considering business semantics, DBMS capabilities, and application state during rollout. By separating `defaultValue`, `value`, backfill, and `NOT NULL`, using changesets with stable identities, and verifying with SQL and `DATABASECHANGELOG` history, teams can safely evolve schemas within the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` workflow.
