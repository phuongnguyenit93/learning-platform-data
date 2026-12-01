# Controlling Repeated Execution with `runAlways` in Liquibase

## 1. Objectives and context

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we learn how to manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; while also practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on the **`runAlways`** attribute of a **changeset**: when Liquibase re-runs an already-recorded changeset, how history records are updated, and how to design changes so repetition does not introduce dangerous side effects.

After this lesson, readers will be able to:

- Explain the difference between default changesets, `runAlways`, and `runOnChange`.
- Predict whether a changeset will execute across consecutive `update` invocations.
- Write YAML changesets with `runAlways: true` and appropriate preconditions.
- Read results in `DATABASECHANGELOG`, understand checksums, and handle editing already-deployed content.
- Design controlled repeatable operations, test them, plan recovery, and decide how they run across environments.

**Key takeaway:** `runAlways` instructs Liquibase to **execute the changeset every time the update process evaluates it**, provided the changeset is selected by applicable filters and not blocked by other conditions. It is a feature of the migration deployment system, not a cron job or continuous SQL scheduler.

## 2. Default changeset behavior and why `runAlways` exists

Liquibase identifies a changeset primarily by the combination **`id` + `author` + changelog path identifier** (potentially affected by logical file path configuration). For normal changesets, Liquibase compares identity and checksum against historical records in `DATABASECHANGELOG` to decide whether to run or verify integrity.

Consider this example:

```yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-products
      author: team
      changes:
        - createTable:
            tableName: products
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
```

On the first `update`, the changeset creates the `products` table if not yet deployed. After Liquibase records success, subsequent `update` runs with an unchanged changelog normally skip that changeset. This makes sense for DDL: creating the same table multiple times normally triggers a "table already exists" error.

However, some operations need to **execute on every deployment pass** even when the migration code itself has not changed—such as updating a schema check timestamp in an operational marker row or synchronizing an overwritable state. Placing such an operation in a standard changeset causes it to run only once. `runAlways` enables intentional re-execution.

### 2.1. Declaring `runAlways`

In a YAML changelog, place the attribute at the same level as `id`, `author`, and `changes`:

```yaml
databaseChangeLog:
  - changeSet:
      id: refresh-migration-marker
      author: team
      runAlways: true
      changes:
        - sql:
            sql: >
              UPDATE migration_execution_marker
              SET last_run_at = CURRENT_TIMESTAMP
              WHERE marker_key = 'liquibase_update'
```

The example above **assumes the table and row already exist**. The practice section below provides a self-contained changelog that creates them.

Be careful to write `runAlways: true` at the right level—do not place it inside `changes` or `sql`. The XML equivalent is `runAlways="true"` on the `changeSet` element. By default, if `runAlways` is omitted, Liquibase processes the changeset once and records history.

### 2.2. When does `runAlways` run?

Suppose we have a changeset with `runAlways: true`, no blocking filters or preconditions, and every command completes:

| Event | Standard changeset | Changeset with `runAlways: true` |
|---|---|---|
| 1st `update` run | Runs if not yet deployed | Runs |
| 2nd `update` run, unchanged changelog | Skipped | Re-runs |
| 3rd `update` run, no new changesets | Skipped | Re-runs |
| Application executes a normal SQL query | Does not run automatically | Does not run automatically |
| Liquibase process is not invoked | Does not run | Does not run |

"Always" means **every time Liquibase evaluates the changeset during an update run**; it does not mean "at all times", "every minute", "every request", or "every time the database changes".

If the changeset is excluded by a context/label/DBMS filter, not included in the loaded changelog, or blocked by execution conditions, `runAlways` does not force it to run. Therefore, you cannot conclude "enabling `runAlways` guarantees this SQL runs on every deploy" without checking selection filters and deployment state.

## 3. Comparing `runAlways` and `runOnChange`

These two attributes serve different purposes:

| Configuration | Re-execution trigger | Suitable use cases |
|---|---|---|
| Default (neither flag) | Does not re-run if already deployed and valid | One-time DDL, initial seed data |
| `runAlways: true` | Every time Liquibase `update` evaluates the selected changeset | Intentional operational status updates |
| `runOnChange: true` | When checksum-significant content changes | View definitions, stored procedures, or updatable logic |
| Both `true` | Every update; also allows definition edits to follow `runOnChange` handling | Special cases requiring both per-deploy execution and intentional changeset edits |

**Example:** Using `runOnChange: true` on a changeset that creates or replaces a view means Liquibase only needs to re-execute when the view definition changes. Using `runAlways: true` instead executes that operation on every `update` even when the view is unchanged, which can introduce extra locks, overhead, or unwanted side effects.

Never use `runAlways` to "fix" non-repeatable DDL. For instance, adding a column via `addColumn` will fail on the second run if the column already exists unless proper guard logic is in place. `runAlways` does not automatically add `IF NOT EXISTS` or change DBMS SQL semantics.

## 4. Complete example: recording a timestamp on every Liquibase update

Suppose the team wants to store a timestamp showing that the migration process reached a status-update check in the database. Use a dedicated table with one row identified by a primary key. The changelog below targets environments supporting `CURRENT_TIMESTAMP` and the `timestamp` type; test on your target DBMS.

```yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-migration-marker
      author: team
      changes:
        - createTable:
            tableName: migration_execution_marker
            columns:
              - column:
                  name: marker_key
                  type: varchar(64)
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: last_run_at
                  type: timestamp
        - insert:
            tableName: migration_execution_marker
            columns:
              - column:
                  name: marker_key
                  value: liquibase_update

  - changeSet:
      id: 002-refresh-marker
      author: team
      runAlways: true
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: migration_execution_marker
        - sqlCheck:
            expectedResult: "1"
            sql: >
              SELECT COUNT(*)
              FROM migration_execution_marker
              WHERE marker_key = 'liquibase_update'
      changes:
        - sql:
            sql: >
              UPDATE migration_execution_marker
              SET last_run_at = CURRENT_TIMESTAMP
              WHERE marker_key = 'liquibase_update'
```

### 4.1. Role of each changeset

**Changeset `001-create-migration-marker`** runs only once by default:

1. Creates the `migration_execution_marker` table.
2. Inserts the row `marker_key = 'liquibase_update'`.
3. Thanks to the primary key, the table allows only one row with this key.

**Changeset `002-refresh-marker`** is marked `runAlways: true`:

1. Whenever `update` selects this changeset, Liquibase checks whether the table exists.
2. The `sqlCheck` precondition confirms there is exactly one row with the designated key.
3. When conditions pass, the `UPDATE` statement sets `last_run_at` using the DBMS-computed time.
4. Liquibase updates the changeset's execution history using re-execution handling.

`onFail: HALT` forces a stop if the precondition fails, preventing the `UPDATE` from silently affecting 0 rows if the marker record was deleted. This precondition does **not** prove the change will always succeed: locks, connection drops, or concurrent modifications can still happen after the check. The DBMS determines the actual execution result.

If you only want to record a deployment timestamp, this illustrates `runAlways` well. If you need to prove which exact version was deployed, who approved it, or the full deployment sequence, use a dedicated release/audit system; a single timestamp column is insufficient.

### 4.2. What happens across three updates?

Suppose `update` is invoked three times with the same changelog against the same database, with no errors and no filters:

| Invocation | Changeset 001 | Changeset 002 | Marker table state |
|---|---|---|---|
| First | Creates table and row | Updates timestamp | One row exists; `last_run_at` populated |
| Second | Skipped | Updates timestamp again | Still one row; value updated |
| Third | Skipped | Updates timestamp again | Still one row; value updated |

You can observe it with SQL:

```sql
SELECT marker_key, last_run_at
FROM migration_execution_marker
WHERE marker_key = 'liquibase_update';
```

Some DBMSs compute `CURRENT_TIMESTAMP` at transaction start, and displayed resolution depends on column/client precision. Two runs close together might display the same timestamp. Therefore, to verify **with certainty** that the changeset was selected and executed, inspect Liquibase logs and history rather than relying solely on timestamp deltas.

### 4.3. Illustrative execution commands

With Liquibase CLI, after configuring URL, username, password, and driver from a secure environment source, you can run twice in a row:

```bash
liquibase --changelog-file=db/changelog/db.changelog-master.yaml update
liquibase --changelog-file=db/changelog/db.changelog-master.yaml update
```

Place the example changelog at the path referenced by `--changelog-file`. These two commands are **illustrative usage**, not proof of live execution in this article. Never embed real passwords in changelogs or source code; supply secrets from CI/CD environment variables or a secret manager per system policy.

## 5. How does `DATABASECHANGELOG` record re-runs?

Liquibase stores changeset history in the `DATABASECHANGELOG` table. For a changeset with `runAlways`, the corresponding history record is typically **updated with the latest execution metadata** when it re-runs, rather than inserting a new row for every run.

Example history inspection query using default table/column names:

```sql
SELECT ID, AUTHOR, FILENAME, DATEEXECUTED, EXECTYPE, MD5SUM
FROM DATABASECHANGELOG
WHERE ID = '002-refresh-marker'
  AND AUTHOR = 'team';
```

Key columns:

- `ID`, `AUTHOR`, `FILENAME`: form the changeset's identity within the changelog.
- `DATEEXECUTED`: timestamp recorded by Liquibase for the corresponding run.
- `EXECTYPE`: recorded execution type; after re-running, you may see a status such as `RERAN`.
- `MD5SUM`: checksum of the changeset definition used by Liquibase to track integrity and detect content changes.

Do not use row counts in `DATABASECHANGELOG` to infer how many times a `runAlways` changeset ran. Even after running ten times, a changeset typically retains a single identifying row. If you need a full execution count, design a dedicated log table or use pipeline audit logs; accept and control the risk of duplicate log writes on retries.

### 5.1. Deployment lock

Liquibase uses `DATABASECHANGELOGLOCK` to coordinate concurrent Liquibase processes applying a changelog to the same database. If two processes start near each other, they should not freely modify history simultaneously. Still, once one process finishes and another starts, a `runAlways` changeset can run **again**.

Liquibase's lock does not replace DBMS transactions/locks, and it does not block direct access from applications or external SQL tools. Thus, if a changeset modifies data that the application also writes, design appropriate concurrency controls and permissions.

## 6. `runAlways` and checksums when editing a changeset

A common misconception is "with `runAlways`, you can edit an already-run changeset's content however you want." Not true: Liquibase still tracks checksums and checks the integrity of deployed changesets.

Suppose changeset `002-refresh-marker` has already run. Later, a developer edits the SQL or logic inside that same changeset while keeping `id`, `author`, and file unchanged. Liquibase may detect a checksum mismatch and report a validation error even though `runAlways: true` is declared.

There are two ways to handle this, depending on intent:

**Preferred when history preservation matters:** Keep the deployed changeset stable and create a new changeset with a different ID for the next version of the logic. This lets operators trace changes across deployments.

**Intentional when the changeset is meant to be mutable:** If business requirements and team processes confirm the same changeset content may change, combine `runOnChange: true` with `runAlways: true`:

```yaml
databaseChangeLog:
  - changeSet:
      id: refresh-migration-marker
      author: team
      runAlways: true
      runOnChange: true
      changes:
        - sql:
            sql: >
              UPDATE migration_execution_marker
              SET last_run_at = CURRENT_TIMESTAMP
              WHERE marker_key = 'liquibase_update'
```

With both flags set, `runAlways` continues executing the changeset on every update that selects it; `runOnChange` lets Liquibase handle content changes accordingly. Enabling this flag does not make every edit safe: the new SQL can still write bad data or incur heavy cost. Validity must be evaluated at both the checksum level and the database behavior level.

Never change ID/author/path to trick Liquibase into treating an old changeset as new unless you genuinely intend a new migration. Never arbitrarily delete `DATABASECHANGELOG` rows or reset checksums just to silence errors. Those actions corrupt history and deployment predictability.

## 7. Designing safe repetition: idempotency and side effects

**Idempotency** is the property of an operation where applying it multiple times leaves the target state equivalent to applying it once, within the scope of concern. With `runAlways`, this property is especially critical because re-execution is built into the design.

A relatively safe example, assuming the table and row are guaranteed to exist:

```sql
UPDATE feature_settings
SET enabled = TRUE
WHERE feature_key = 'new_checkout';
```

Repeating this statement may still generate extra log writes or locks, but the final data target remains stable. However, this statement could also overwrite changes made by operators or the application, so establish a clear source of truth before applying it.

Examples that are generally **unsafe to re-run without protection**:

```sql
-- Each run adds 100 again; very easy to double-credit.
UPDATE account_balance
SET balance = balance + 100
WHERE account_id = 42;

-- Can cause duplicate rows or unique constraint errors on the second run.
INSERT INTO notification_queue(event_type)
VALUES ('SEND_WELCOME_EMAIL');

-- Usually fails once the column already exists.
ALTER TABLE orders ADD COLUMN status VARCHAR(20);
```

Avoid `runAlways` for financial changes, sending notifications, creating external jobs, or one-time effects without business keys, deduplication conditions, and strict recovery mechanisms. A failed update that gets retried can cause non-atomic operations to run multiple times.

### 7.1. Principles for writing repeatable changesets

1. **Clear justification:** Explain why it must run on every update instead of only when content changes or just once.
2. **Choose durable operations:** Prefer setting a stable target state, conditional checks, or controlled `UPSERT` where supported by the DBMS.
3. **Check prerequisites:** Use preconditions to catch missing tables, columns, objects, or rows; consider `HALT` for critical conditions.
4. **Limit data scope:** Use `WHERE`, primary keys, explicit schemas, and least-privilege permissions.
5. **Assess per-run cost:** Operations involving large table scans, index rebuilds, or wide locks should not run unintentionally at application startup.
6. **Separate repeatability from recoverability:** A repeatable statement is not automatically safely rollbackable.

Preconditions do not guarantee idempotency on their own. An `INSERT` guarded by a "table exists" precondition can still insert duplicate rows on every run; condition checks and SQL behavior must align.

### 7.2. Limitations of preconditions

Preconditions are evaluated by Liquibase before running a changeset according to configured policy. With `onFail: HALT`, Liquibase stops if the check fails. Other handlers such as `WARN`, `CONTINUE`, and `MARK_RAN` affect execution or recording and must be thoroughly understood before use.

In particular, `MARK_RAN` can mark a changeset as processed even though its changes did not run. For a changeset meant to re-run to maintain operational state, that behavior can hide failures without extra observability.

Preconditions also carry a race-condition risk if state changes between the check and DBMS execution. When duplicate prevention is truly critical, use constraints, transactions, or DBMS-enforced synchronization alongside preconditions.

## 8. Transactions, mid-run failures, and rollback

### 8.1. Changeset transactions

Liquibase generally tries to wrap each changeset in a transaction when the DBMS and statement types support it; `runInTransaction` influences this behavior. However, certain DBMSs or DDL statements implicitly commit, restrict transactions, or do not support full undo. JDBC issues transaction commands; the DBMS enforces the real semantics.

With `runAlways`, a failure on a later run can leave state that requires inspection:

- Data changes committed while the history record failed to update.
- Some statements in the changeset executed while others failed due to non-atomic execution.
- Retrying re-executes the same statement that already produced side effects.

Never assume that because a changeset was previously recorded in `DATABASECHANGELOG`, the current run carries no risk. `runAlways` intentionally takes the re-execution path.

### 8.2. Liquibase rollback differs from transaction rollback

`liquibase rollback` is a process for reversing migrations using Liquibase-supported changes or `rollback` blocks; it is not equivalent to JDBC `Connection.rollback()` on an uncommitted transaction.

In the `last_run_at` example, re-running `UPDATE` overwrites the prior timestamp. To restore **the exact previous timestamp value**, you need a mechanism storing old values or an appropriate compensating design. A naive rollback setting `last_run_at = NULL` does not genuinely restore pre-change information; therefore, do not claim full rollback capability without building a real recovery strategy.

Repeatable operations that adjust balances, emit events, or trigger external side effects are nearly impossible to undo with simple reverse SQL alone. Dedicated transaction design, auditing, and recovery procedures are required. If a `runAlways` changeset should not be rolled back like a schema migration, establish clear team conventions and test rollback behavior on the target DBMS.

## 9. Filters, contexts, labels, and environment conditions

`runAlways` controls execution frequency **within the set of changesets selected by Liquibase**. Selection still depends on the changelog, context filters, label filters, DBMS, and deployment parameters.

Example changeset intended for test environments:

```yaml
databaseChangeLog:
  - changeSet:
      id: test-only-refresh-marker
      author: team
      contextFilter: test
      runAlways: true
      changes:
        - sql:
            sql: >
              UPDATE migration_execution_marker
              SET last_run_at = CURRENT_TIMESTAMP
              WHERE marker_key = 'liquibase_update'
```

When Liquibase configuration selects the matching `test` context, the changeset can re-run each pass. When the context is excluded, `runAlways` does not bypass the filter to force execution. Context/label expression syntax and Liquibase version behavior have specific nuances; always test with your exact version and commands.

Do not rely on contexts/labels as the sole safeguard for high-risk operations. Pair them with environment-scoped database permissions, dedicated pipelines, protected connection configs, and proper approvals.

If a changeset uses DBMS-specific SQL, consider restricting it with `dbms` or separating branches. `runAlways` does not make PostgreSQL SQL compatible with Oracle, MySQL, or SQL Server.

## 10. Integrating with Spring Boot and CI/CD

### 10.1. Liquibase running on Spring Boot startup

When a Spring Boot application integrates Liquibase and runs migrations on startup, every time the app executes its Liquibase update cycle, `runAlways` changesets can be triggered again. Consequences include:

- Restarting the application executes SQL even though the changelog did not change.
- Multi-replica environments can trigger multiple sequential update passes; Liquibase locking serializes access, yet does not collapse them into a single execution across the entire rollout.
- Expensive changesets can slow startup times or increase lock contention.
- Startup retries can re-apply side effects to data.

For example, if a system has three replicas and each invokes Liquibase on startup, a `runAlways` changeset can execute three times depending on configuration and startup timing. Thus, "one deploy" does not necessarily mean "one Liquibase run".

In production, migrations can be run in a dedicated job before scaling replicas, depending on architecture. The application can then use a restricted DML account while the migration job uses an account with DDL permissions as needed. This decision must align with rollout order and schema compatibility across app versions.

### 10.2. CI/CD pipelines

In a pipeline, `runAlways` re-runs whenever a job actually executes `liquibase update` and selects the changeset. If a pipeline retries, is manually re-run, or re-applies the same artifact, the SQL can run again. The process should verify:

- Database URL, schema, identity, and DBMS version match the target environment.
- Changelogs and changesets are version-controlled; IDs, authors, and paths are stable.
- Repeatable SQL statements have been evaluated for safe repetition.
- No out-of-process checksum modifications occurred.
- Logs suffice to trace runs without leaking secrets.
- A handling plan exists if changes are partially applied.

For large tables or resource-heavy SQL, do not treat `runAlways` as a default for every deploy. If the goal is scheduled jobs or routine data processing, a scheduler or domain job system with its own state tracking may be better suited. Liquibase is designed primarily to coordinate database change history.

## 11. Observability, testing, and troubleshooting

### 11.1. Minimum test scenario

On a test database, verify in order:

1. Prepare a clean database with required migration privileges.
2. Load the example changelog and run `update` for the first time.
3. Inspect the `migration_execution_marker` table and corresponding rows in `DATABASECHANGELOG`.
4. Run `update` a second time without modifying the changelog.
5. Check logs: changeset `001` is skipped while changeset `002` executes again.
6. Inspect `DATABASECHANGELOG` to confirm changeset `002` retains its identity with updated execution info.
7. Test with a context/label that excludes the changeset (if filtered) to confirm it is not forced to run.
8. Simulate a missing marker row and verify the precondition halts before `UPDATE` executes.
9. Test modifying deployed changeset content in a sandbox: observe the checksum error with only `runAlways`, then test intentionally adding `runOnChange`.
10. Inspect logs and final state after each test; do not infer results solely from `DATABASECHANGELOG` row counts.

The steps above are a practical guide; this article does not claim live commands were executed against an actual database.

### 11.2. Common issues

| Symptom | Causes to check | How to handle |
|---|---|---|
| Changeset does not re-run | Missing `runAlways: true`, wrong YAML nesting level, filtered out, or not loaded | Check actual YAML, filters, root changelog, and logs |
| Second run fails with "already exists" | Non-repeatable SQL/DDL | Switch to a run-once changeset, or redesign as a guarded repeatable operation |
| Changelog reports checksum error | Already-executed changeset content was edited | Create a new changeset; if intentional definition updates are desired, evaluate `runOnChange` |
| SQL runs but updates zero rows | Target table/row missing, wrong `WHERE`, or wrong schema | Add prerequisite checks, verify schema and data |
| Timestamp does not change as expected | Transaction timestamp, display precision, or changeset not selected | Inspect logs, history, and actual execution timestamps |
| Runs more times than one per deploy | Multiple replicas, multiple pipeline jobs, or retries | Centralize migration job, monitor `update` invocations |
| Slow deploys or locking | Expensive repeatable SQL holding transactions open | Measure duration/locks, optimize SQL, reconsider `runAlways` |
| Rollback does not restore prior data | Old values not saved or rollback not corresponding | Design compensating logic, backups, and test recovery before deploying |

Never "fix" repetition errors by deleting history in `DATABASECHANGELOG`, arbitrarily changing IDs, or disabling checksums. Those actions cause Liquibase to misread which migrations have been applied.

## 12. Checklist for choosing `runAlways`

Before declaring `runAlways: true`, answer each in turn:

1. **Must it re-run on every Liquibase update?** If only needed when SQL changes, consider `runOnChange`. If only needed once to create/alter schema, use a default changeset.
2. **Is the operation safe to run two, three, or many times?** Check data, constraints, concurrency, and external side effects.
3. **Is retrying after a failed update safe?** Consider transactions, DBMS behavior, partial state, and auditing.
4. **Could multiple processes invoke Liquibase concurrently?** Check multi-replica Spring Boot setups and parallel pipelines.
5. **Will the changeset content need changes later?** Prefer a new changeset; if there is a valid reason to reuse the same changeset, evaluate controlled `runOnChange`.
6. **Do you need to roll back to exact prior data?** If yes, store the data needed for restoration or build an appropriate compensating mechanism.
7. **Is there test evidence on the exact target DBMS and a production-like environment?** Check not only valid YAML, but also SQL, permissions, and locks.

`runAlways` is a useful tool when the goal truly is repeating a change on every Liquibase deployment pass. Using it safely requires understanding changeset identity, checksums, `DATABASECHANGELOG` history, preconditions, transactions, and the effects of CI/CD or Spring Boot invoking `update` multiple times. When an action should happen only once or on a business schedule, choose an appropriate mechanism rather than enabling `runAlways` out of habit.
