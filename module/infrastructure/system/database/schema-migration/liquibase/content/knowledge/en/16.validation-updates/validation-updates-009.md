# Distinguishing Changelog Validation from Database Result Verification

## 1. Objectives and context

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, learners master managing schema and data changes with Liquibase through changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. In the **Validation and Updates** chapter, a critical boundary is: **a valid changelog does not mean the database has reached the desired state**.

A deployment can pass through the following stages:

1. Liquibase reads the changelog, parses the changes, and detects no validation errors it checks for.
2. Liquibase determines which changesets need processing based on history and filters.
3. SQL is sent to the database; the DBMS executes it, either succeeding or failing.
4. Data, structure, and the application may satisfy—or **fail to satisfy**—the business invariants expected by the system.

For instance, an `UPDATE` changeset may have valid syntax yet affect **0 rows** due to a mismatched `WHERE` condition. A changeset may create a column successfully while required backfill data remains incomplete. A deployment may finish while the application uses the wrong schema, or a table may have been manually altered by a DBA post-migration. None of these cases can be declared safe solely because `validate` returned success.

This lesson helps you:

- Distinguish validating migration definitions, previewing execution plans, and verifying DBMS state post-execution.
- Understand the limits of `validate`, `status`, `update-sql`, checksums, and `DATABASECHANGELOG`.
- Write post-migration checks for schema, constraints, data, and business invariants.
- Combine pre-changeset preconditions with independent postchecks after `update`.
- Design deployment evidence and quality gates in Spring Boot or CI/CD.
- Detect and address schema drift, partial application errors, or cross-environment discrepancies.

**Core message:** `validate` answers "are the change descriptions valid under the rules Liquibase checks?", whereas DBMS queries/postchecks answer "are the actual objects and data right?". Both are necessary, and neither replaces the other.

## 2. Three verification layers to separate

| Layer | Primary question | Tools / evidence | What it **does not** prove |
|---|---|---|---|
| **A. Changelog validation** | Are changeset definitions and history valid within Liquibase's check scope? | `liquibase validate`, YAML/XML/JSON/SQL review, checksums | That SQL is guaranteed to execute and data is right |
| **B. Update plan verification** | Running on this database with these filters, what does Liquibase plan to process? | `status --verbose`, `update-sql`, matching `DATABASECHANGELOG` | That SQL already ran or preconditions will still hold at runtime |
| **C. Result verification** | After updating, do schema and data meet technical/business criteria? | Metadata queries, data checks, constraints, integration tests, logs, and reconciliation | That all downstream systems are healthy if only a few tables were checked |

The three layers correspond to three distinct points in time: **before running**, **immediately before execution**, and **after the DBMS processes the changes**. For complex migrations, reviewing results on staging is insufficient for production, since the two environments can differ in data, history, privileges, or configuration.

### 2.1. Workflow diagram with stopping conditions

```mermaid
flowchart TD
    A["Changelog + artifact + environment config"] --> B["Validate changelog"]
    B --> C{"Valid?"}
    C -- "No" --> X["Stop and fix root cause"]
    C -- "Yes" --> D["Status / update-sql / review selection"]
    D --> E{"Matches deployment plan?"}
    E -- "No" --> X
    E -- "Yes" --> F["Preflight schema, data, backup"]
    F --> G{"Conditions met?"}
    G -- "No" --> X
    G -- "Yes" --> H["Liquibase update"]
    H --> I["Postcheck database, history, application"]
    I --> J{"Invariants and operational thresholds pass?"}
    J -- "Yes" --> K["Accept release + record evidence"]
    J -- "No" --> L["Halt rollout, diagnose, compensate/recover"]
```

Never build a pipeline assuming "`update` exit code 0 → deployment meets all requirements." The exit code reflects tool execution within the processed scope, not business state measurements.

## 3. What does `liquibase validate` actually check?

The `validate` command asks Liquibase to check the changelog under the rules supported by its version and changelog format. Example CLI invocation once a secure connection is configured:

```bash
liquibase --changelog-file=db/changelog.yaml validate
```

Depending on configuration, version, and integration mode, Liquibase may need to connect to the database to verify certain details. Checks may cover changelog formatting, validity of certain changes, changeset identity issues, and checksums against stored history. Its exact scope is not the same as real SQL execution.

### 3.1. Issues `validate` can help detect

- Malformed changelog structure or invalid Liquibase attributes for the active version.
- Changeset definitions failing certain mandatory rules.
- Duplicate changeset identities in certain scenarios.
- Changeset integrity, checksum, resource, and configuration issues that Liquibase actually checks in the current context.
- Differences between deployed content and recorded history if validation cross-checks the database.

**Do not turn this list into an absolute guarantee.** Some errors surface only when reading a specific resource, resolving parameters, running preconditions, or when the DBMS processes statements. Input conditions and tool versions must be pinned when evaluating results.

### 3.2. Issues `validate` cannot verify on its own

`validate` does not automatically prove:

1. That schema `app` or table `orders` is truly in the business-desired state.
2. That an `UPDATE` statement will affect the right number of rows or right data.
3. That the migration account has privileges for every SQL operation at runtime.
4. That a data-dependent precondition will remain true until execution time.
5. That DDL will not cause long locks, deadlocks, or downtime.
6. That views, stored procedures, triggers, or DBMS-specific SQL behave properly.
7. That Java/Spring Boot apps and legacy workers are compatible with the new schema.
8. That rollback and accurate data recovery are possible after a failure.
9. That all manual edits outside Liquibase are detected.
10. That backups/PITR and downstream consumers can recover during an incident.

For example, a `sql` changeset containing `UPDATE app.orders SET status = 'OPEN' WHERE legacy_status = 'WAITING'` can be definitionally valid, yet if actual legacy values are `PENDING`, zero rows change. The changelog is valid, while the data objective fails.

## 4. `status`, `update-sql`, and history: verifying the plan, not yet the outcome

Once definitions are checked, you need to know **which changesets Liquibase is about to process on the target database**.

### 4.1. `status --verbose`

```bash
liquibase --changelog-file=db/changelog.yaml status --verbose
```

`status` identifies changesets needing processing in the current context based on changelog, connection, history, and filters. Output detail varies by Liquibase version and can be affected by `runAlways`, `runOnChange`, or changeset selection rules.

When reading `status`, verify:

- Right root changelog and release commit/artifact.
- Right database, catalog, schema, and connected user.
- Context/label/dbms filters matching the environment.
- ID, author, and filename of changesets in the plan.
- No unexpected, missing, or altered changesets.
- Intentionally re-runnable changesets reviewed for idempotency.

If `status` shows no pending changesets, that may simply mean **no changes were selected to run at check time**. It does not prove the database schema matches the release: you might be connected to the wrong database, filters might have excluded everything, or a DBA may have edited the schema outside Liquibase.

### 4.2. `update-sql`: seeing SQL statements ahead of time

```bash
liquibase --changelog-file=db/changelog.yaml update-sql
```

`update-sql` generates expected SQL output in the configured context. Inspect:

- `CREATE`, `ALTER`, `DROP`, `INSERT`, `UPDATE`, `DELETE` statements and affected schemas.
- Object names after property substitution.
- SQL generated by Liquibase change types for the target DBMS.
- Statement ordering and the number of potentially destructive changes.
- Metadata operations on `DATABASECHANGELOG` if present in output.

**Preview is not execution.** You cannot deduce how many rows will change from the SQL script without checking real data. The DBMS may reject SQL due to constraints, privileges, locks, or specific syntax. Preconditions and data can change between preview and `update`; hence final SQL and runtime state must still be observed.

Command and option names in examples use standard Liquibase CLI style; confirm against your active Liquibase version and keep connection/secret settings in a protected source.

### 4.3. `DATABASECHANGELOG` and checksums

The `DATABASECHANGELOG` table stores changeset history, typically including columns such as `ID`, `AUTHOR`, `FILENAME`, `DATEEXECUTED`, `EXECTYPE`, and `MD5SUM`.

Example history query:

```sql
SELECT ID, AUTHOR, FILENAME, DATEEXECUTED, EXECTYPE, MD5SUM
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
```

Changeset identity relies primarily on `id`, `author`, and changelog path identity (potentially influenced by `logicalFilePath`). Checksums check whether recorded changeset content stays consistent with the current definition under Liquibase's mechanism.

Distinguish clearly:

| Evidence | Can conclude | Cannot conclude |
|---|---|---|
| Row exists in `DATABASECHANGELOG` | Liquibase recorded the changeset with that `EXECTYPE` | All business data is correct |
| `MD5SUM` accepted | Changeset definition satisfies checksum verification | Real schema was never hand-edited |
| `EXECTYPE = EXECUTED` | Changeset was recorded as executed | Every data row satisfies required invariants |
| `EXECTYPE = MARK_RAN` | Changeset was marked processed under policy | SQL inside the changeset executed |
| No pending changesets left | Liquibase plans no further corresponding changesets | Database has no schema drift or missing data |

**A history row is not a snapshot.** `DATABASECHANGELOG` does not store old values of rows modified by `UPDATE` or `DELETE`. Likewise, `clearCheckSums` is not a tool for fixing corrupted data.

## 5. Criteria for verifying database results

Postchecks must measure **actual state** using criteria independent of the change code. A completed changeset only tells you when to measure, not the measurement result itself.

### 5.1. Verifying objects and structure

Typical questions:

- Do tables/columns/indexes/constraints/views have the right names and schemas?
- Are data types, lengths, nullability, defaults, and foreign keys right?
- Were deprecated objects dropped at the proper time?
- Were any unintended objects altered or dropped?
- Does actual schema diverge across dev, staging, and production?

For PostgreSQL, inspect columns via `information_schema.columns`; complex indexes or constraints may require `pg_catalog`. Other DBMSs provide their own metadata views. Never run a PostgreSQL query and assume Oracle, MySQL, or SQL Server expose identical columns/types.

### 5.2. Verifying data

Observe:

- Number of rows within impact scope and rows not yet migrated.
- Input → output mapping **per key**, not just total row counts.
- Unexpected NULL values, duplicate records, orphaned records.
- Referential integrity, uniqueness, and active constraints.
- Business invariants such as total balances, order counts per status, transaction counts, and time conditions.
- New data continues to be written properly after the application switches to the new schema.

An equal `COUNT(*)` check can hide errors: two different datasets can share the exact same row count. For high confidence, reconcile by ID, values, versions, and cross-table constraints.

### 5.3. Verifying usability

A schema can look right yet the application can still fail if:

- ORM mappings mismatch column types or names.
- Queries in workers, batch jobs, BI, or other services still reference old names.
- Views/functions/triggers were created successfully yet behave incorrectly.
- DBMS access privileges were not granted to the runtime account.
- Long locks or transactions cause application timeouts.
- Replication/CDC/caches and reports do not reflect new data yet.

Therefore, postchecks usually require **DBMS queries + integration/smoke tests + runtime monitoring**. Never rely on a single signal.

## 6. End-to-end example: adding a column and normalizing order statuses

Suppose a PostgreSQL system has table `app.orders`:

| order_id | legacy_status |
|---:|---|
| 101 | NEW |
| 102 | PENDING |
| 103 | PAID |
| 104 | NEW |

Requirement: add column `status_normalized varchar(24)` and map `NEW` and `PENDING` to `OPEN`, leaving other statuses unchanged. The application retains `legacy_status` during the transition period as a reconciliation source.

**Pre-practice assumptions:**

- PostgreSQL is the target DBMS, and schema `app` and table `orders` already exist.
- `order_id` is a unique primary key; `legacy_status` has an appropriate string type.
- Column `status_normalized` does not exist yet.
- The `NEW/PENDING → OPEN` mapping is business-approved.
- During backfill and reconciliation, data is not modified concurrently, or a reliable sync mechanism is in place.
- The example illustrates one release cycle; test in a non-production environment first.

### 6.1. YAML changelog with two changesets

```yaml
databaseChangeLog:
  - changeSet:
      id: 001-add-status-normalized
      author: migration-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: orders
        - columnExists:
            schemaName: app
            tableName: orders
            columnName: legacy_status
        - not:
            - columnExists:
                schemaName: app
                tableName: orders
                columnName: status_normalized
      changes:
        - addColumn:
            schemaName: app
            tableName: orders
            columns:
              - column:
                  name: status_normalized
                  type: varchar(24)

  - changeSet:
      id: 002-backfill-status-normalized
      author: migration-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - columnExists:
            schemaName: app
            tableName: orders
            columnName: status_normalized
        - columnExists:
            schemaName: app
            tableName: orders
            columnName: legacy_status
      changes:
        - sql:
            sql: >
              UPDATE app.orders
              SET status_normalized =
                CASE
                  WHEN legacy_status IN ('NEW', 'PENDING') THEN 'OPEN'
                  ELSE legacy_status
                END
              WHERE status_normalized IS NULL
```

**What can `validate` check?** Changelog structure and changeset fields within the Liquibase version's capabilities.

**What can `status` observe?** If the database has not deployed the two changesets, both appear in the pending set under matching filters.

**What can `update-sql` inspect?** The `ALTER TABLE ... ADD COLUMN` and `UPDATE` SQL Liquibase expects to send, plus history management statements depending on context.

**What must be postchecked?** Whether the column has the right type, whether every row holds the mapped `status_normalized`, whether unexpected NULLs or out-of-plan edits exist, and whether the application can read the new column.

> The example avoids putting `NOT NULL` on the new column upfront because some `legacy_status` rows may be NULL. If the business requires `NOT NULL`, verify data and add the constraint in a separate changeset after backfill instead of imposing constraints prematurely.

### 6.2. Caution with `WHERE status_normalized IS NULL`

This condition prevents already-populated rows from being overwritten. It reduces certain impacts on reruns, yet does not automatically fix **wrongly populated** values. A column holding `status_normalized = 'INVALID'` is skipped by the `UPDATE`, allowing the changeset to finish while data remains wrong. Postchecks must catch such discrepancies.

If the first deployment completed and the team revises mapping logic, **never arbitrarily edit the old changeset to force it to re-run**. Create a new changeset with a distinct ID and exact data-correction conditions, paired with pre/post checks.

## 7. Verifying structure via database queries

### 7.1. Checking that a column exists with the expected type

PostgreSQL example using `information_schema`:

```sql
SELECT
    table_schema,
    table_name,
    column_name,
    data_type,
    character_maximum_length,
    is_nullable
FROM information_schema.columns
WHERE table_schema = 'app'
  AND table_name = 'orders'
  AND column_name = 'status_normalized';
```

Expected values in this example:

- **Exactly one** row describing the column.
- `data_type = 'character varying'`.
- `character_maximum_length = 24`.
- `is_nullable = 'YES'` at the current stage.

To use as an automated gate, count **exact definition matches**:

```sql
SELECT COUNT(*) AS matching_columns
FROM information_schema.columns
WHERE table_schema = 'app'
  AND table_name = 'orders'
  AND column_name = 'status_normalized'
  AND data_type = 'character varying'
  AND character_maximum_length = 24
  AND is_nullable = 'YES';
```

Expected result is `1`. A result of `0` may mean the column is missing, has the wrong type, wrong length, or different nullability. Run detailed queries to pinpoint the cause.

**Limitation:** `information_schema` only exposes objects visible to the querying user's privileges; if the verification account lacks privileges or queries the wrong database/schema, results can mislead. Always verify connection and permissions rather than inferring "does not exist" from an untrusted metadata query.

### 7.2. More complex objects

For indexes, foreign keys, check constraints, or views, an "object exists" check may be insufficient. For example, an index might have the right name yet miss a column, a constraint might be unvalidated, a view might point to the wrong source, or SELECT privileges might be missing. Depending on DBMS, you may need:

- Detailed metadata from system catalogs and DDL definitions.
- Running a simple test query against views/functions.
- Verifying constraints are actively enforced by the DBMS.
- Confirming the runtime account can access the object.
- Measuring lock impact and execution plans for performance-sensitive migrations.

Postchecks should verify the **intended properties** of objects, not merely their names.

## 8. Verifying data and business invariants

### 8.1. Checking mapping row by row

PostgreSQL supports the NULL-safe `IS DISTINCT FROM` operator:

```sql
SELECT COUNT(*) AS mismatched_rows
FROM app.orders
WHERE status_normalized IS DISTINCT FROM
      CASE
        WHEN legacy_status IN ('NEW', 'PENDING') THEN 'OPEN'
        ELSE legacy_status
      END;
```

Expect `mismatched_rows = 0`. This query catches all of:

- `NEW` rows where `status_normalized` is not `OPEN`.
- `PENDING` rows where the new column was not backfilled.
- `PAID` rows where the new column holds something other than `PAID`.
- NULL mismatches between old and new columns per the mapping.

On other DBMSs, NULL-safe comparison syntax differs. Never copy this query verbatim to Oracle/MySQL/SQL Server without testing.

### 8.2. Checking input and output distributions

```sql
SELECT legacy_status, status_normalized, COUNT(*) AS row_count
FROM app.orders
GROUP BY legacy_status, status_normalized
ORDER BY legacy_status, status_normalized;
```

A distribution table helps operators spot unexpected new values, rare statuses, or mis-mapped record groups. It supplements `mismatched_rows`, without replacing row-by-row verification.

### 8.3. Checking NULL values explicitly

```sql
SELECT
    COUNT(*) AS total_orders,
    COUNT(*) FILTER (WHERE legacy_status IS NULL) AS legacy_null_rows,
    COUNT(*) FILTER (WHERE status_normalized IS NULL) AS normalized_null_rows
FROM app.orders;
```

In this example, if `legacy_status` is NULL, the mapping also leaves it NULL; hence `normalized_null_rows` **is not necessarily 0**. Expectations must come from business specifications. If new requirements forbid NULLs, decide how to handle statusless rows before adding the constraint.

### 8.4. Row counts alone are not enough

Suppose there were 1,000 rows before update and still 1,000 rows after update. That does not prove data is right: 200 rows could have received wrong statuses while the total count remained unchanged. Similarly, a whole-table checksum may miss errors if normalization, ordering, or sampling scope is loosely defined.

When risk is high, combine:

- Key-and-value reconciliation.
- Mismatch counts via invariant expressions.
- Group distributions, monetary totals, or relevant business invariants.
- Testing edge cases, rare values, NULLs, and historical records.
- Querying the same consistent data source and state, avoiding uncontrolled concurrent writes across two read timestamps.

### 8.5. When does this postcheck expire?

The `mismatched_rows` query above assumes `legacy_status` remains the source of truth and no new business flow mutates `status_normalized` independently yet. Once the application cuts over fully to the new column, the old column may stop being synced. At that point, "the two columns always match" **is no longer a valid invariant**.

Postchecks must align with the **migration phase**. Run source-to-target reconciliation only while the source still reflects comparable data. Later, switch to new invariants independent of the old column alongside appropriate archive/rollback plans.

## 9. Pre-migration preconditions vs. post-migration postchecks

A **precondition** is a check Liquibase evaluates while processing a changeset. It is suited for halting a change if the database is not in the assumed starting state.

Example:

```yaml
preConditions:
  - onFail: HALT
  - tableExists:
      schemaName: app
      tableName: orders
  - columnExists:
      schemaName: app
      tableName: orders
      columnName: legacy_status
```

Preconditions help answer: "before executing, do the source objects exist?". They **do not** verify the SQL outcome after the changeset. A passing `preCondition` followed by a completed update does not mean every row is right.

### 9.1. Should you put postchecks in the next changeset?

You can organize a subsequent changeset using `sqlCheck` as a processing-time checkpoint. However, that approach has limitations:

- Using preconditions alone means measurements execute before that checking changeset's `changes` block—**it is not a general automatic `postConditions` mechanism in Liquibase**.
- Checkpoints depend on ordering and execution rules; certain precondition handlers can record the changeset without running changes.
- A changeset recorded as already run normally does not re-run on subsequent deployments.
- If business invariants evolve over time, a check frozen inside the changelog can become obsolete.
- Avoid creating `SELECT`-only changesets without a clear purpose, history impact, and error-handling policy.

In practice, it is usually more reliable to run **independent postchecks in CI/CD or test suites** for key invariants, while keeping preconditions to block invalid starting states.

### 9.2. Point-in-time checks and race conditions

Even if a `sqlCheck` precondition passes at 10:00, another transaction could modify the table before the SQL executes at 10:01. Similarly, a postcheck passing at 10:05 can be invalidated at 10:06 if the application continues writing. For changes requiring consistent proof, design transaction boundaries, snapshot isolation, write pauses, or versioning/CDC mechanisms; never assume two consecutive `SELECT`s observe identical data state.

## 10. Schema drift: matching Liquibase history is still insufficient

**Schema drift** is when actual database definitions diverge from expected state, for example:

- A DBA manually creates/drops an index or alters a column type.
- A table is modified by another tool with no corresponding changeset.
- A database is restored from a snapshot out of sync with migration history.
- A script partially executes outside a transaction and fails.
- Two environments accumulate different out-of-band edits.

`DATABASECHANGELOG` describes which changesets Liquibase has recorded. It does not continuously monitor or lock all DDL changes executed by tools outside Liquibase.

### 10.1. Approach to checking drift

A workflow can include:

1. Define the **expected model**: applying the changelog from scratch on a clean database or a controlled reference database.
2. Snapshot/read metadata from the target database.
3. Compare relevant objects: tables, columns, constraints, indexes, views, sequences, etc.
4. Investigate differences: intentional edits, deployment errors, or out-of-band changes.
5. Never auto-generate and run a schema-sync script before confirming the source of truth.

Liquibase provides mechanisms such as `snapshot`, `diff`, or `diffChangelog` in appropriate versions/features to assist database comparison. However, diff results depend on object/DBMS support, privileges, and configuration; **a schema diff does not prove business data is right**, and auto-generated scripts require thorough review before running.

### 10.2. Right structure yet wrong data

Two databases can have identical tables and columns while holding different data. Schema comparison tools will not catch an incorrect value in `orders.status_normalized`. Therefore:

- Use schema metadata to verify **structure**.
- Use invariant queries and key reconciliation to verify **data**.
- Use integration tests to verify **system behavior**.

These three layers complement one another; never use a tool from one layer to draw conclusions for another layer.

## 11. Runtime failure scenarios and intermediate states

### 11.1. SQL succeeds yet fails business intent

For example, an `UPDATE` has the wrong `WHERE` clause or targets the wrong schema. Liquibase may record success. Postchecks must compare results against an invariant defined **prior to deployment** rather than copying the SQL's own assumptions verbatim if those assumptions might be wrong.

### 11.2. SQL rejected by the DBMS

Statements can fail due to data types, foreign keys, privileges, locks, SQL dialect, or constraints. `validate` does not guarantee catching these runtime errors. Read DBMS/Liquibase logs and identify the changeset and object before retrying.

### 11.3. Partially applied changes

A DBMS may support transactional DDL for many operations, yet not all DBMSs and change types share the same behavior. If a changeset contains multiple statements, non-atomic transactions, or `runInTransaction: false`, some SQL may already commit before an error occurs.

Consequences may include:

- Data changed while history did not record completion.
- Table created while its index was not created.
- Preconditions failing on rerun because the object already exists.
- Part of a DML batch committed while the remainder did not run.

Inspect actual DBMS state, transactions, logs, and history before choosing a rerun/recovery plan. **Never delete rows in `DATABASECHANGELOG`, change changeset IDs, or run `clearCheckSums` to bypass data errors.**

### 11.4. Postcheck step fails

If `update` succeeds while postchecks fail, the release process must have a **reject release** branch: halt rollout, preserve evidence, scope the impact, and choose an appropriate forward-fix, verified rollback, or restore.

Never automatically invoke `liquibase rollback` for every postcheck failure. A data change that lost information or already accepted new writes may not be recoverable via rollback SQL. Have backup/PITR plans, preserve old values, and coordinate external systems when needed.

## 12. Spring Boot: the application starting is not enough to prove migration correctness

When Spring Boot integrates Liquibase, migrations normally trigger during startup per project configuration. Example:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
```

This configuration only illustrates selecting the changelog. The actual connection source may come from the application datasource or dedicated Liquibase settings. Never infer which database was updated solely from the changelog path.

### 12.1. Layers to inspect on startup

1. **Liquibase:** were there any changelog loading, checksum, or changeset errors?
2. **DBMS:** do post-migration schema and data match the application version?
3. **Application:** do ORM mappings, repositories, and endpoints work with the new schema?
4. **Multiple replicas:** are old app instances still connecting to the new schema during rolling deployment?
5. **Operations:** are DBMS locks, connection pools, and startup duration within bounds?

A successful application startup only shows that startup-time checks did not block booting. A monthly batch job or rarely used query can still fail once an old column is dropped.

### 12.2. Separating migration from startup when needed

For production requiring explicit approvals and postchecks, run Liquibase in a CI/CD job before deploying the application:

- The migration job has controlled DDL/DML privileges.
- The postcheck job uses metadata/data read privileges as needed.
- The application uses a more restricted runtime user if architecture allows.
- Only once postchecks pass do you roll out application versions depending on the new schema.

Depending on design, Spring Boot can still run Liquibase at startup. The core rule is **never confuse a lifecycle event with complete database state verification**.

## 13. Designing quality gates in CI/CD

A solid pipeline must define stopping conditions and evidence for every step.

| Gate | Minimum evidence | Action if failed |
|---|---|---|
| **Artifact** | Changelog, SQL files, Liquibase version, driver, and commit match | Stop; never use inconsistent resources |
| **Validate** | Changelog passes supported checks | Stop; fix definitions/checksums per process |
| **Plan review** | Changeset set and expected SQL match target environment and filters | Stop if unexpected or unplanned destructive changes appear |
| **Preflight DB** | Source objects, data, and privileges sufficient; backup ready | Stop if starting state is unsuitable |
| **Update** | Liquibase succeeds per logs and history | Stop; analyze commits/locks and partial changes |
| **Schema verification** | Metadata and constraints match requirements | Halt rollout; investigate drift |
| **Data verification** | Invariant/mismatch counts and distribution checks pass | Pause or trigger fix/recovery plan |
| **Application verification** | Smoke/integration tests and metrics pass | Halt rollout; ensure compatibility |
| **Evidence** | Verification record with timestamp, commit, target DB, reviewer | Do not mark release passed without mandatory evidence |

### 13.1. A conceptual CI/CD flow

```mermaid
flowchart LR
    A["Pin artifact"] --> B["validate"]
    B --> C["status + update-sql"]
    C --> D["Approve plan"]
    D --> E["Data/schema preflight"]
    E --> F["update"]
    F --> G["Schema + invariant postcheck"]
    G --> H["Smoke test"]
    H --> I["Accept or recover"]
```

Use the exact same configuration across steps: database URL, changelog, context/label filters, property substitution, schema, and Liquibase/driver versions. A SQL preview generated on staging does not prove production will execute identically, because `DATABASECHANGELOG` and target data may differ.

### 13.2. Limiting privileges and sensitive information

The postcheck account should have sufficient privileges to read relevant metadata and data without automatically holding production write privileges. Logs must never expose passwords, tokens, or personal data. If row-level check evidence is needed, store minimal data under retention policies rather than copying entire sensitive datasets into pipeline artifacts.

### 13.3. Designing idempotent, re-runnable checks

Postcheck scripts should prefer **read-only queries** returning stable results within controlled time windows and data versions. If a check query has side effects, pipeline retries can create extra data or obscure state.

In the `mismatched_rows` example, a good postcheck returns the mismatch count; the CI/CD gate must have logic distinguishing `0` as pass from `> 0` as fail. Merely printing a result table without asserting its value **is not an automated quality gate**.

## 14. Post-deployment reconciliation of history, schema, and data

Organize a **triad of evidence** for every migration:

1. **Liquibase record:** which changesets were recorded, at what timestamp, with which checksum and execution type.
2. **Actual schema:** objects and attributes matching the application contract.
3. **Actual data:** rows and invariants matching business specifications.

Example internal migration report (illustrative documentation format, not default Liquibase output):

```yaml
release: orders-normalization
environment: staging
changelog_revision: reviewed-commit
dbms: postgresql
changesets_reviewed:
  - 001-add-status-normalized
  - 002-backfill-status-normalized
validation:
  changelog: pass
  selected_changesets: pass
  schema_column_matching_count: 1
  mapping_mismatched_rows: 0
  smoke_tests: pass
```

These values must come from real measurements. Never write `pass` without running the tools or evaluating results. For production, add timestamps, environment, approvers, backup/restore status, and stopping conditions.

## 15. Common pitfalls and diagnostic methods

| Symptom | Wrong conclusion to avoid | Right investigation method |
|---|---|---|
| `validate` passes yet `update` fails SQL | "Validate is broken" | Separate definition checks from DBMS, privilege, data, and lock errors |
| `update` passes yet row counts are wrong | "Liquibase guaranteed the data" | Check `WHERE`, scope, mapping, and invariant queries |
| `status` has no pending changesets | "Schema is completely right" | Verify target DB, filters, metadata, and drift |
| `DATABASECHANGELOG` row exists | "SQL definitely executed" | Check `EXECTYPE`, preconditions, logs, and object |
| Valid checksum | "Nobody edited the database" | Compare actual schema and out-of-band changes outside Liquibase |
| Column name matches yet app fails | "Schema migration is complete" | Check type, nullability, ORM mapping, privileges, and queries |
| Pre/post counts match | "Data was not corrupted" | Compare IDs, values, invariants, and edge cases |
| Postcheck query fails | "Just re-run the migration" | Determine commits, DBMS state, rerun safety, and new writes |
| SQL preview differs from update outcome | "The tool rewrote the SQL" | Check data/history/config changes between the two points |
| Staging passes, production fails | "Both environments must behave alike" | Compare DBMS/version, data, privileges, filters, and history |
| Metadata query returns empty | "The object definitely does not exist" | Verify metadata read privileges, database/schema, and query |
| Postcheck passes yet downstream fails | "Only needed to check the DB" | Check CDC, caches, ETL, APIs, and application versions |

### 15.1. Short investigation workflow

1. Confirm the actual connected database/schema.
2. Identify root changelog, commit, filters, and parameters.
3. Reconcile `status`/logs/`DATABASECHANGELOG` to see which changesets were processed.
4. Re-run **read-only postcheck queries** against an appropriate data state.
5. Inspect actual SQL and change scope, including triggers/constraints.
6. Check application and external system dependencies.
7. Choose a new corrective changeset, verified rollback, or restore depending on state; never edit history blindly.

## 16. Self-check practice exercise

**Scenario:** A PostgreSQL service has `app.orders` with 100,000 rows. The team deploys the two changesets from section 6. Both `validate` and `update` succeed, yet after migration a group of orders has `status_normalized` differing from the mapping.

### Question 1: What did `validate` passing prove?

It proved the changelog definition passed the rules enforced by that Liquibase version in that context. It **did not prove** the SQL mapping fits business requirements or that every row was updated accurately.

### Question 2: What is the first query to run?

You can run:

```sql
SELECT COUNT(*) AS mismatched_rows
FROM app.orders
WHERE status_normalized IS DISTINCT FROM
      CASE
        WHEN legacy_status IN ('NEW', 'PENDING') THEN 'OPEN'
        ELSE legacy_status
      END;
```

Then run a limited detail query grouped by status and inspect a representative set of keys to determine why values differ. Avoid printing sensitive data into logs.

### Question 3: Why could the column exist yet hold wrong data?

Possibilities include: legacy data contained values outside the mapping, `WHERE status_normalized IS NULL` skipped rows already holding bad values, an application mutated rows concurrently, or deployment ran the exact SQL on the database while the business specification itself was inaccurate.

### Question 4: Should you edit changeset 002 and re-run it?

Do not directly edit an already-deployed changeset without an approved exceptional process. Investigate checksums, history, and real data; normally use a **new compensating changeset** with clear conditions and invariants, or restore from a trusted source if original information was lost.

### Question 5: Which checks should be added?

- Existence and exact definition of column `status_normalized`.
- Mismatch count by key and status distribution.
- NULL state and out-of-domain values.
- Evidence that no concurrent writes skewed reconciliation.
- Smoke tests for the application and workers reading the new column.
- Verification of Liquibase history and recoverability before expanding rollout.

### Question 6: Is `status` returning 0 pending enough to close the incident?

No. `status` tells you which changesets Liquibase still plans to process per changelog and history; it does not check `status_normalized` values. Only close the incident once all required data, schema, business, and operational measurements pass.

## 17. Real-project adoption checklist

Before `update`:

- [ ] Right root changelog, commit/artifact, and Liquibase version.
- [ ] Right URL, catalog/schema, user, and context/label/dbms filters.
- [ ] `validate` passes for the target environment.
- [ ] `status` and `update-sql` match the release plan.
- [ ] Source DBMS state, preconditions, and data baseline verified.
- [ ] Backup/rollback/forward-fix plan prepared matching risk level.
- [ ] Postcheck queries and expected values written **before** running the migration.
- [ ] Approval step and privilege/secret limits verified.

After `update`:

- [ ] Logs, changeset identity, checksums, and `EXECTYPE` reconciled.
- [ ] Metadata for tables/columns/indexes/constraints inspected directly.
- [ ] Data checks, invariants, and mismatch counts pass.
- [ ] Application, worker, batch/CDC/downstream compatibility tests pass.
- [ ] No unresolved schema drift, transaction errors, or abnormal locks.
- [ ] Results recorded with timestamp and environment; failure remediation branch defined.

## 18. Summary

A safe Liquibase workflow does not stop at asking "is the changelog valid?". It must answer three questions:

1. **Valid definitions?** — use review and `validate`.
2. **Right execution plan?** — use `status`, `update-sql`, filters, checksums, and changeset history.
3. **Right database outcome?** — use metadata, data-verification SQL, business invariants, and application tests.

`DATABASECHANGELOG` shows **which changes Liquibase recorded**; it cannot prove the actual state of every table or row. SQL preview shows intent; it does not guarantee results. Preconditions block certain bad starting states; they do not replace postchecks.

**Conclusion:** By separating changelog validation from database result verification, teams turn migrations from a single deployment command into a process with evidence and stopping conditions. Liquibase coordinates and records change history; the DBMS, invariant queries, integration tests, and operational procedures confirm that schema, data, and applications truly meet approved objectives.
