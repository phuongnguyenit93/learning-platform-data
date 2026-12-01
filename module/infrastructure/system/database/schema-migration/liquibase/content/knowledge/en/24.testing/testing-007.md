# Testing Re-Execution, `runOnChange`, and `runAlways`

## 1. Why Must We Test Re-Execution Behavior?

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, learners master how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. A standard changeset is designed to execute once per database. However, some objects need updating whenever their definitions change, while certain operational actions must execute on every Liquibase `update`. Liquibase provides two distinct attributes for those two needs: `runOnChange` and `runAlways`.

Misusing these two attributes can introduce repeated side effects. A data-loading changeset may insert duplicate records; an additive update may repeatedly increment balances; a migration running on every Spring Boot startup may bulk-update data or generate unnecessary load. Conversely, without properly testing re-execution behavior, a team might edit a view or procedure definition while the database still retains the old definition.

This lesson focuses on intentionally testing:

- Default changesets that execute once and are recorded in history.
- `runOnChange` re-executing when changeset content changes under Liquibase's checksum mechanism.
- `runAlways` executing on every applicable `update` operation, even when content is unchanged.
- Combining both attributes so a changeset runs on every update while also accepting content modifications via `runOnChange`.
- How both attributes remain governed by the root changelog, identity, filters, preconditions, target database, and execution errors.

### Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish single-run changesets, `runOnChange`, and `runAlways`.
2. Explain how checksums govern re-execution.
3. Choose the right changeset mode for views, stored procedures, configuration, or repeatable operations.
4. Design tests proving initial execution, unchanged re-runs, modified-content re-runs, and repeated updates.
5. Evaluate idempotency, transactions, concurrency, and side effects of repeatable operations.
6. Verify history in `DATABASECHANGELOG` and actual database outcomes.
7. Detect risks when multiple Spring Boot replicas or multiple pipelines invoke Liquibase concurrently.
8. Integrate re-execution testing into CI/CD and manage changes across multiple environments.

**Principle:** Only enable re-execution modes once you have clearly defined what event triggers re-execution, which side effects are safe to repeat, and what evidence proves the behavior works properly.

## 2. Default Changeset Behavior

A Liquibase changeset is typically identified by `id`, `author`, and its logical changelog path. Upon successful execution, Liquibase records history in `DATABASECHANGELOG`. On subsequent `update` runs, a changeset already recorded under that identity generally does not re-execute.

Example:

```yaml
databaseChangeLog:
  - changeSet:
      id: 100-create-customer-table
      author: customer-team
      changes:
        - createTable:
            schemaName: app
            tableName: customers
            columns:
              - column:
                  name: customer_id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: display_name
                  type: varchar(160)
```

Normal behavior:

1. First `update`: Liquibase sees the changeset is absent from history and executes it.
2. Subsequent `update` with the same changelog and database: the changeset is already recorded, so it does not re-execute.
3. If an already-executed changeset's content is modified: Liquibase checks the checksum and may raise a validation error instead of treating it as a new migration.

The default mechanism protects migration history: deployed schema changes stay preserved in history; subsequent changes should be expressed as new changesets.

### 2.1. Why Not Treat Every Changeset as a Re-Runnable Initialization Script?

SQL can have vastly different effects when run a second time:

- `CREATE TABLE` may fail because the table already exists.
- `INSERT` may create duplicate rows or violate unique constraints.
- `UPDATE balance = balance + amount` may credit funds multiple times.
- `ALTER TABLE ADD COLUMN` may fail because the column already exists.
- `CREATE OR REPLACE VIEW` may overwrite the view definition with the new content.
- `GRANT` may repeat harmlessly on some DBMS engines, yet effective privileges still require verification.

A change can be syntactically repeatable while being unsafe functionally. Therefore, distinguish **re-runnable without syntax error**, **free of unintended side effects**, and **reversible back to prior state**. These three concepts are not synonymous.

## 3. Distinguishing `runOnChange` and `runAlways`

| Criterion | Default | `runOnChange: true` | `runAlways: true` |
|---|---|---|---|
| First run (absent from history) | Runs | Runs | Runs |
| Subsequent `update`, unchanged content | Does not re-run | Does not re-run | Re-runs |
| Changeset content modified | Checksum validation may fail | Re-runs if checksum changes per Liquibase rules | Needs `runOnChange` combined to accept edits to deployed content |
| Primary purpose | One-time migration | Sync replaceable definitions when content changes | Execute an operation on every `update` |
| Primary risk | Accidentally editing old changesets | Side effects when definition changes | Repeated side effects on every `update` |

### 3.1. `runOnChange`

`runOnChange: true` instructs Liquibase to re-run a changeset whenever its content checksum changes under Liquibase's rules. When content has not changed, the changeset does not re-run merely because a new `update` is issued.

It typically fits replaceable definitions such as:

- Views.
- Stored procedures.
- Functions.
- Certain SQL objects where the new body represents the complete definition to re-install.

Changes affecting only whitespace or comments usually do not trigger re-execution because Liquibase does not treat them as meaningful checksum changes in this mechanism. Verify exact behavior on your project's Liquibase version and change types.

### 3.2. `runAlways`

`runAlways: true` instructs Liquibase to execute the changeset on every applicable `update`, even when content is unchanged and the changeset already exists in history.

It can fit operations that must be re-applied on every database release, such as ensuring an access grant or configuration setting always remains at a desired state. However, the operation must be designed to repeat safely.

`runAlways` does not mean running continuously on a timer. It runs whenever an applicable Liquibase operation executes, such as CLI `update` or Spring Boot initializing Liquibase and calling `update`. Each new application startup can count as a new `update`.

### 3.3. Combining Both Attributes

If a changeset has both `runAlways: true` and `runOnChange: true`:

- It executes on every applicable `update`.
- Edits to deployed content are handled via `runOnChange` rather than failing with a checksum validation error.
- Each execution still depends on changelog loading, filters, preconditions, and database connectivity.

Combine them only when both behaviors are genuinely needed. Do not enable both out of habit or to bypass an uninvestigated checksum error.

## 4. Checksums and Re-Execution Triggers

Liquibase computes a checksum for each changeset and stores it in `DATABASECHANGELOG`. On later runs, the checksum detects whether content changed relative to what was recorded.

For default changesets, content edits can fail validation. For `runOnChange`, a checksum change signals re-execution. For `runAlways`, the changeset runs on every `update`; if a deployed `runAlways` changeset must be edited, consider `runOnChange` as well so Liquibase accepts the updated checksum.

### 4.1. Not Every File Edit Triggers `runOnChange`

Edits that usually do not change the Liquibase checksum include whitespace or comments. Therefore, never use formatting edits to test `runOnChange`.

A valid test must make a meaningful content change, such as:

- Changing a view's `SELECT` projection.
- Changing logic inside a procedure or function.
- Updating an SQL definition referenced by the changeset.
- Editing change type properties that genuinely contribute to the checksum.

### 4.2. A Checksum Is Not a Hash of the Entire Database State

Checksums reflect changeset content according to the Liquibase algorithm and version. They do not prove the live database object matches that definition, detect manual database edits, or verify business data invariants.

Testing must therefore observe all of:

1. Changeset history and checksums.
2. Actual executed SQL/DDL.
3. Objects or data after execution.
4. Application behavior consuming those objects.

### 4.3. Identities Must Remain Stable

`runOnChange` and `runAlways` do not replace changeset identity. Keep `id`, `author`, and logical filename stable. Renaming/moving a changelog or changing `logicalFilePath` can cause Liquibase to treat it as a different identity and evaluate it as a brand-new changeset.

Do not create a new file with the same `id`/`author` as an old file to force re-execution. Manage a single changeset with a stable identity and test content updates on a test database.

## 5. Choosing the Right Change Mode

| Change Type | Typical Appropriate Choice | Rationale |
|---|---|---|
| Create table, add column, add FK | Default changeset | One-time structural migration |
| Historical data backfill | Default changeset or dedicated job | Requires controlling scope, progress, and history |
| Update view definition | `runOnChange` | View body is a replaceable definition |
| Update procedure/function | `runOnChange` | Must reinstall when logic changes |
| Enforce repeatable op on every `update` | `runAlways` | Explicitly required on each `update` |
| Always run and allow content edits | Consider combining both | Only when both behaviors are truly required |
| Seed sample data once | Default changeset | Avoid duplicate loading |
| Send email/HTTP call/publish message | Generally keep out of `runAlways` | External side effects are hard to control and easily duplicated |

Decisions must rest on change semantics. Do not pick attributes hoping `update` will "just handle everything automatically."

## 6. Testing `runOnChange` with a View

A fitting example is a customer summary view. When the view definition evolves, the database must replace the old definition.

### 6.1. Changeset

```yaml
databaseChangeLog:
  - changeSet:
      id: 200-refresh-customer-summary
      author: customer-team
      runOnChange: true
      changes:
        - createView:
            schemaName: app
            viewName: v_customer_summary
            replaceIfExists: true
            selectQuery: >
              SELECT customer_id, display_name
              FROM app.customers
```

`replaceIfExists` and view replacement capabilities depend on the DBMS, change type, and Liquibase version. If the DBMS does not support the generated replacement syntax, use appropriate SQL and test on the exact engine.

### 6.2. First-Run Test Scenario

1. Create a clean test database/schema.
2. Prepare the `app.customers` table and sample data.
3. Run `validate`.
4. Run `update-sql` and inspect the view creation SQL.
5. Run `update`.
6. Query `app.v_customer_summary`, confirming expected columns and rows.
7. Verify the changeset is recorded in `DATABASECHANGELOG`.

Expected outcome: the view is created and the changeset is recorded as executed.

### 6.3. Unchanged-Update Test Scenario

1. Leave changeset content untouched.
2. Run `status` and `update-sql`.
3. Run `update` a second time.
4. Confirm the view is not unnecessarily replaced simply because `update` ran again.
5. Confirm query results remain accurate.

Expected outcome: `runOnChange` does not re-run the changeset on every `update` when the checksum has not changed.

### 6.4. Modified-Content Test Scenario

In an isolated test changelog or dedicated test database, make a meaningful edit to the view definition—for example, adding `created_at` to the projection. Then:

1. Keep `id`, `author`, and logical filename unchanged.
2. Confirm only the definition content changed.
3. Run `validate` and `update-sql`.
4. Confirm Liquibase detects the changeset must re-run.
5. Run `update`.
6. Verify the view now holds the updated definition and returns expected columns.
7. Verify recorded history, checksum, and execution type.

Never edit an already-deployed production changeset just to experiment. Perform this on an isolated database using a controlled test changelog.

### 6.5. Comment- or Whitespace-Only Edit Scenario

Run a separate test modifying only comments or formatting. Observe checksums and status to verify formatting changes do not act as view-update triggers. Do not extrapolate a single run across all change types or versions; record results tied to the Liquibase version under test.

## 7. Testing `runAlways` with Repeatable Operations

`runAlways` fits situations where an operation must execute on every `update`. The attribute itself does not make SQL idempotent.

PostgreSQL example ensuring `SELECT` privilege:

```yaml
databaseChangeLog:
  - changeSet:
      id: 300-ensure-report-reader-grant
      author: platform
      runAlways: true
      dbms: postgresql
      changes:
        - sql:
            sql: GRANT SELECT ON app.orders TO report_reader;
```

Repeating `GRANT` in PostgreSQL generally does not create duplicate privilege rows like `INSERT`; still, verify roles, objects, schemas, inherited privileges, and security policies. This example suits systems requiring explicit privilege checks/enforcement on every `update`, not advice to run all `GRANT`s on every replica startup.

Another DML example in a test database:

```yaml
databaseChangeLog:
  - changeSet:
      id: 301-ensure-feature-enabled
      author: platform
      runAlways: true
      changes:
        - sql:
            sql: >
              UPDATE app.feature_flags
              SET enabled = TRUE
              WHERE feature_key = 'new-checkout'
                AND enabled = FALSE;
```

This statement only flips rows currently `FALSE` to `TRUE`. Once `TRUE`, subsequent runs leave that row untouched. A primary/unique key must guarantee at most one row per `feature_key`; if operators ever want to disable the feature, this `runAlways` changeset will re-enable it on the next `update`. That must be an approved design intent.

### 7.1. `runAlways` Test Scenario

Use an isolated database/schema and pick an operation whose execution count is observable—for instance, a test audit table:

1. Run `update` the first time; confirm the operation executed.
2. Add no new changesets and make no changelog edits.
3. Run `update` a second time; confirm the changeset re-executed.
4. Run `update` a third time; confirm repeatable execution continues.
5. Inspect data after each run and evaluate side effects.
6. Run with non-matching preconditions or filters to confirm the changeset still obeys selection/execution rules.

If using a counter to prove execution count, do so strictly inside a test database. A statement like `counter = counter + 1` is intentionally non-idempotent; it helps observe execution counts in tests, not as a safe production pattern.

### 7.2. Testing Safe Repeatability

For every `runAlways` changeset, test:

- Initial execution.
- Re-execution with unchanged config.
- Execution when data is already in the target state.
- Execution when target objects or roles do not exist.
- Execution with insufficient privileges.
- Execution after legitimate business data changes.
- Concurrent execution from multiple Liquibase processes.
- Execution when a prior run failed mid-way.

A safely repeatable statement must have proper predicates, constraints, and transactions—never hope that the database will simply ignore duplicate errors.

## 8. Idempotency, Atomicity, and Side Effects

### 8.1. Idempotency

An operation is idempotent when running it multiple times yields the exact same final state as running it once, given the same initial conditions.

Example:

```sql
UPDATE app.feature_flags
SET enabled = TRUE
WHERE feature_key = 'new-checkout'
  AND enabled = FALSE;
```

After the first run, the row is already `TRUE`, so later runs leave it untouched. Conversely:

```sql
UPDATE app.accounts
SET balance = balance + 100
WHERE account_id = 42;
```

adds 100 to the balance on every run. Placing the second query in a `runAlways` changeset can cause severe financial defects.

Idempotency must also be evaluated at the level of DBMS triggers, audit tables, CDC streams, and events. Even an `UPDATE` changing zero columns may still fire triggers or write logs depending on the system.

### 8.2. Atomicity and Transactions

If a changeset contains multiple statements, determine whether they execute in a single transaction. DBMS engines and DDL types follow different transaction rules. `runInTransaction` governs part of Liquibase's behavior, yet cannot make non-transactional DBMS statements atomic.

When a repeatable operation fails halfway through, check:

- Which statements committed?
- Was history updated?
- Were objects or data partially created/mutated?
- Is retrying safe from the current state?
- Are preconditions, repairs, or forward-fixes needed?

Never assume re-execution forms an automatically reversible transaction across all DBMS engines.

### 8.3. External Side Effects Outside the Database

Never send emails, make HTTP calls, publish messages, or write external files inside a `runAlways` changeset without dedicated idempotency and deduplication mechanisms. Every application startup or pipeline `update` could duplicate those side effects.

If events must be emitted post-migration, use a separate deployment step with event keys, an outbox pattern, or processed-state confirmation. Liquibase manages schema and history; it does not provide exactly-once delivery to external systems.

## 9. Impact When Running via Multi-Replica Spring Boot

Spring Boot can auto-initialize Liquibase and invoke `update` during startup. When an application runs multiple replicas and a changeset has `runAlways: true`, every replica startup invoking Liquibase `update` can trigger that changeset.

Liquibase locks serialize operations sharing the same lock table. Locks do not turn `runAlways` into "once per deployment." If four replicas start sequentially and each invokes `update`, a `runAlways` changeset can execute multiple times across those updates.

### 9.1. Patterns to Consider

- For one-time structural migrations, consider a dedicated migration job or controlled startup orchestration.
- For `runAlways`, prefer a single explicit migration owner if the operation carries significant side effects.
- If app replicas still invoke `update` themselves, prove `runAlways` operations remain safe across arbitrary startup counts.
- Never rely on locks to prevent functional repetition.
- Log update counts and executed changesets to spot unexpected execution frequency.

### 9.2. Multi-Instance Testing

In a test environment:

1. Start two instances pointing at the same test database.
2. Ensure both share the same changelog and lock table.
3. Observe lock acquisition order and how many times the `runAlways` changeset executes.
4. Confirm no conflicting SQL or corrupted data occurs.
5. Restart one instance and check whether the changeset runs again.
6. Compare behavior against the intended production model.

Never run concurrency tests against production. If multiple pipelines or DBA scripts operate alongside Spring Boot, factor them into the ownership model.

## 10. Preconditions, Contexts, Labels, and DBMS Filters Still Apply

`runOnChange` and `runAlways` do not bypass other changeset gates.

A changeset can still be skipped when:

- It is not included from the root changelog.
- It is already in history without an active re-run condition.
- It is excluded by `context` or `label` filters.
- Its `dbms` attribute does not match.
- A precondition halts or skips via `onFail`/`onError`.
- Liquibase fails to connect or hits a validation error.

Example `runAlways` with a `context`:

```yaml
- changeSet:
    id: 400-refresh-report-permissions
    author: platform
    context: reporting
    runAlways: true
    changes:
      - sql:
          sql: GRANT SELECT ON app.order_summary TO report_reader;
```

If an `update` does not include the `reporting` context, never assume `runAlways` forces execution. Tests must use the exact filters and configuration of the target environment.

### 10.1. Testing Preconditions Across States

- Condition passes: changeset executes according to `runOnChange`/`runAlways` mode.
- Condition fails with `HALT`: operation halts per configuration.
- Condition fails with `CONTINUE`: changeset may be re-evaluated on subsequent runs.
- Condition fails with `MARK_RAN`: history may mark the changeset without executing its body.
- Error evaluating precondition: handled per `onError`.

Specifically with `runAlways`, avoid using `MARK_RAN` to mask unmet states. If an operation must run on every `update`, marking it ran when prerequisites fail defeats the operational intent.

## 11. Inspecting History in `DATABASECHANGELOG`

`DATABASECHANGELOG` confirms how Liquibase recorded executions. Key columns to inspect:

- `ID`, `AUTHOR`, `FILENAME`: changeset identity.
- `DATEEXECUTED`, `ORDEREXECUTED`: execution timestamp and sequence.
- `EXECTYPE`: recorded execution type, such as `EXECUTED`, `RERAN`, or `MARK_RAN`.
- `MD5SUM`: Liquibase-managed checksum.

Example query:

```sql
SELECT
    ID,
    AUTHOR,
    FILENAME,
    DATEEXECUTED,
    ORDEREXECUTED,
    EXECTYPE,
    MD5SUM
FROM DATABASECHANGELOG
WHERE ID IN (
    '200-refresh-customer-summary',
    '300-ensure-report-reader-grant'
)
ORDER BY DATEEXECUTED, ORDEREXECUTED;
```

Verify table/schema and column names against your actual configuration. Some modes update the existing history row rather than inserting a new row per run; therefore, never count rows alone to measure how many times `runAlways` ran. Combine Liquibase logs, SQL effects, and a controlled audit marker in tests.

### 11.1. Never Edit History to Simulate Re-Execution Tests

Never delete rows from `DATABASECHANGELOG`, edit `MD5SUM`, or run `changelog-sync` to force a changeset to re-run. Those actions alter how Liquibase interprets history and can trigger unintended DDL/DML re-execution.

To test `runOnChange`, use a test database and make intentional content changes. To test `runAlways`, run `update` multiple times on an isolated database and observe effects. Keep history intact so tests reflect real operations.

## 12. Comprehensive Test Scenario Suite

A solid test suite should cover at least the following cases:

| ID | Mode | Scenario | Expected Outcome |
|---|---|---|---|
| T01 | Default | First `update` | Executes and records history |
| T02 | Default | Second `update`, unchanged | Does not re-run |
| T03 | Default | Edit already-run content | Validation detects checksum mismatch per config |
| T04 | `runOnChange` | First `update` | Executes |
| T05 | `runOnChange` | Second `update`, unchanged content | Does not re-run |
| T06 | `runOnChange` | Meaningful content change | Re-runs |
| T07 | `runOnChange` | Whitespace/comment-only edit | Typically does not re-run |
| T08 | `runAlways` | First `update` | Executes |
| T09 | `runAlways` | Second `update`, unchanged content | Re-runs |
| T10 | `runAlways` | Third `update` | Continues re-running |
| T11 | Combined | `runAlways` + `runOnChange`, content changed | Satisfies both requirements |
| T12 | Filter | `context`/`label`/`dbms` mismatch | Not selected |
| T13 | Precondition | Condition fails | Exact `onFail`/`onError` behavior |
| T14 | Concurrency | Two instances call `update` | Lock serializes; side effects remain safe |
| T15 | Recovery | One run fails | History/schema inspected prior to retry |

All cases do not need to live in one test class. Split into unit tests for configuration, DBMS integration tests, and pipeline tests for release ordering.

## 13. Designing Integration Tests with Isolated Databases

### 13.1. Each Scenario Needs a Known Initial State

Use a dedicated database or schema per scenario so results never depend on prior tests. Record:

- DBMS and version.
- Liquibase version.
- Root changelog and artifact revision.
- `context`/`label`/`dbms` filters.
- Initial schema history.
- Fixture data.
- Precondition settings.

`runOnChange` tests must control content across runs. `runAlways` tests must invoke `update` multiple times against the same accumulated history to prove re-execution.

### 13.2. Test on the Target DBMS

If production uses PostgreSQL, test on matching PostgreSQL rather than H2 alone. SQL, view replacement, procedure delimiters, transactions, and locking vary across DBMS engines.

For `dbms`-scoped changesets, run tests on each supported engine. For `sqlFile` scripts, verify files exist inside the artifact with the right encoding and paths.

### 13.3. Test Both Upgrade Paths and Fresh Installs

- Fresh install: empty database, run the entire changelog.
- Upgrade path: database with prior changesets, apply new updates.
- Repeated `update`: run `update` multiple times to verify `runAlways` and `runOnChange`.
- App restart: boot Spring Boot multiple times against the same database.
- Concurrency: multiple instances or pipelines requesting `update` in a test environment.

Testing only on an empty database fails to prove re-execution behavior on a database with existing history.

## 14. Observing Outcomes via CLI

The commands below are illustrative; flags and invocation may vary by Liquibase version. Use the exact URL, changelog, filters, and schema of the target test environment.

### 14.1. Validate Changelog

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  validate
```

`validate` checks changelog structure and resource references per version capabilities. It does not prove runtime SQL or safe re-execution side effects.

### 14.2. Check Status

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --url="jdbc:postgresql://localhost:5432/liquibase_test" \
  --username=migration_user \
  status --verbose
```

`status` shows pending changesets under the current configuration. With `runAlways`, inspect `update` behavior and logs as well; do not infer execution counts solely from the pending list.

### 14.3. Preview Planned SQL

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --url="jdbc:postgresql://localhost:5432/liquibase_test" \
  --username=migration_user \
  update-sql
```

`update-sql` previews the SQL Liquibase plans to run. With `runOnChange`, content edits bring SQL back into the plan; with `runAlways`, changesets configured for every `update` can appear in the plan again. Confirm via actual output on your version.

### 14.4. Run `update` and Post-Verify

```bash
liquibase \
  --changelog-file=db/changelog/db.changelog-master.yaml \
  --url="jdbc:postgresql://localhost:5432/liquibase_test" \
  --username=migration_user \
  update
```

After each `update`, capture logs, verify objects/data, and inspect history. Never run `update` in production solely to test an unvetted `runAlways` changeset with unknown side effects.

## 15. Testing via Spring Boot

In Spring Boot, Liquibase can run at startup via auto-configured beans. This triggers an `update` call whenever an application context initializes per configuration.

### 15.1. Testing Context Startup

An integration test can boot the Spring context against a test database and verify Liquibase completes. Check:

- Whether `spring.liquibase.enabled` is active in migration test profiles.
- Correct root changelog.
- Expected `context`/`label` values passed.
- Target database is the test database.
- Schema-dependent beans initialize only after migration completes per Spring Boot lifecycle.

### 15.2. Testing Restarts

To test `runAlways`, boot the context, close it, and reboot it against the same database. The `runAlways` changeset should execute again on the second startup. Use an audit marker or observable SQL effect as proof.

With `runOnChange`, restarting without content edits should not re-run the changeset. Next, update the definition in the test fixture, boot a new context, and verify the object updated.

### 15.3. Multiple Replicas

Do not assume a deployment invokes Liquibase only once. In multi-replica production, each context may invoke `update`; locks only serialize them. If `runAlways` alters data or grants, prove repeated execution causes no errors and consider moving migrations to a dedicated job.

## 16. Common Bugs and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `runOnChange` does not run after edit | Only comment/whitespace changed or checksum unchanged | Make a meaningful content edit and check `update-sql` |
| `runOnChange` throws checksum error | Missing attribute or unexpected identity/config | Inspect deployed changeset, `runOnChange`, and version |
| `runAlways` does not run | Changeset not loaded/selected, filtered out, or `update` not called | Check root changelog, `context`, `label`, `dbms`, and logs |
| `runAlways` runs more often than expected | Multiple app contexts/replicas/pipelines calling `update` | Identify migration owner; inspect startup/update counts |
| `runAlways` creates duplicate data | Non-idempotent `INSERT` or missing unique constraint | Design upsert/guards and check data |
| `runAlways` keeps mutating data | DML causes side effects on every run | Switch to a single-run changeset or dedicated job |
| View unchanged after `runOnChange` | Wrong SQL file/resource, or DBMS lacks expected replace behavior | Check artifact, executed SQL, and live view definition |
| Second test run fails | Test data not reset or operation non-idempotent | Isolate schemas and establish initial state before each test |
| Two instances wait on locks | Concurrent Liquibase runs against one DB | Inspect locks, ownership, and concurrency policy |
| History shows `RERAN` yet result wrong | Changeset re-ran with buggy logic | Check SQL, data, transactions, and post-checks |

### 16.1. When to Create a New Changeset?

If a change is an already-deployed one-time migration, the standard practice is creating a new changeset. Never convert an old DML changeset into `runOnChange` merely to patch logic that already ran. For views/procedures designed from the start as replaceable definitions, `runOnChange` fits naturally and should be tested across content updates.

If you ever need to alter `runAlways` or `runOnChange` on an already-executed changeset, verify version behavior and test on a representative database copy before deploying.

## 17. Rollback and Recovery for Repeatable Changesets

Rollback for `runOnChange` or `runAlways` must be evaluated against what actually executed.

- For views/procedures, rollback can restore the prior definition if saved and tested.
- For `GRANT` operations, rollback may be `REVOKE`, though grants managed by external systems must be considered.
- For state-updating DML, rollback needs prior values and must distinguish migration writes from later business writes.
- For external side effects, rollback SQL cannot un-send emails, messages, or API calls.

A `runAlways` changeset having executed multiple times does not mean rollback executes that many times in reverse. Treat rollback as an independent operation, assessing current state and any data modified since prior runs.

Never use `release-locks`, `clear-checksums`, or history deletion to recover from a repeatable changeset incident. Those commands do not undo side effects.

## 18. CI/CD: Quality Gates for Re-Execution Behavior

A pipeline testing `runOnChange`/`runAlways` should include:

1. Build the artifact containing changelogs and SQL resources.
2. Validate the changelog.
3. Run integration tests on the target DBMS.
4. Test initial `update` and unchanged repeated `update`.
5. For `runOnChange`, make a meaningful content edit in a fixture and verify re-run.
6. For `runAlways`, run `update` multiple times and verify intended side effects.
7. Test filters, preconditions, and failure cases.
8. Review `update-sql` and history.
9. Run the migration job with clear ownership.
10. Post-verify schema/data before rolling out the application.

### 18.1. Artifacts Must Be Consistent

Changelogs and SQL files must come from the same commit/artifact. If CI tests the source tree while production runs a JAR missing SQL resources, behavior will diverge. Verify resource paths, encoding, checksums, and Liquibase version.

### 18.2. Never Use Tests to Wipe Production History

Tests require isolated databases or dedicated schemas. Never run `clear-checksums`, delete `DATABASECHANGELOG` rows, or run `changelog-sync` on production just to recreate test conditions.

### 18.3. Retaining Evidence

Store:

- DBMS/version and Liquibase version.
- Artifact/changelog revision.
- `context`/`label`/filters.
- Number of `update` invocations.
- Changeset `ID`/`author`/`filename`.
- Matching `EXECTYPE`/checksums.
- Execution logs and post-verification results.
- Observed side-effect counts.
- Concurrency/restart results if applicable.

## 19. Hands-On Exercise: Testing All Three Execution Modes

**Context:** A team manages a customer reporting view and an operation ensuring read privileges for a reporting role. You need to prove a view updates on content edits, a privilege operation runs on every `update`, and a table-creation migration runs only once.

### 19.1. Preparation

Create a dedicated test database with table `app.customers`, a test role, and a changelog containing:

- A default changeset creating the fixture table.
- A view changeset with `runOnChange: true`.
- A `GRANT` changeset with `runAlways: true`, scoped to the appropriate DBMS.

Never use production roles or databases. Record Liquibase version and DBMS version.

### 19.2. Execution

1. Run `update` the first time; verify all three changesets execute.
2. Run `update` a second time unchanged; the default changeset does not re-run, the `runOnChange` view does not re-run, and the `runAlways` `GRANT` re-runs.
3. Edit the view's `SELECT` in the test changelog while keeping identity fixed; run `update` and confirm the view updates.
4. Edit only comments/whitespace in a separate test; confirm formatting edits are not relied upon to trigger `runOnChange`.
5. Run `update` once more; `GRANT` still applies, while the view does not re-run when its checksum is unchanged.
6. Boot two Spring contexts sequentially against the test database; observe `runAlways` executing per `update`.
7. Inspect history, view definition, role privileges, and fixture data.

### 19.3. Acceptance Criteria

- Default changeset runs once and never re-runs.
- `runOnChange` does not re-run when content is unchanged, yet re-runs on meaningful definition edits.
- `runAlways` re-runs on every applicable `update`.
- Filters and preconditions continue governing selection/execution.
- Zero duplicate data, unintended side effects, or lock contention.
- History and database outcomes match test evidence.

## 20. Pre-Release Checklist for Re-Runnable Changesets

### Design

- [ ] Determined whether each changeset needs default, `runOnChange`, or `runAlways`.
- [ ] `id`, `author`, and logical filename kept stable.
- [ ] `runOnChange` reserved for replaceable definitions, not arbitrarily applied to DML.
- [ ] `runAlways` has a clear operational rationale and known update frequency.
- [ ] If `runAlways` content can change, combining `runOnChange` has been evaluated.
- [ ] No external side effects placed in repeatable changesets without idempotency/deduplication.

### Testing

- [ ] Initial run tested on a clean database.
- [ ] Second `update` tested with unchanged content.
- [ ] Meaningful content edit tested for `runOnChange`.
- [ ] Comment/whitespace edit tested separately.
- [ ] Multiple `update` runs tested for `runAlways`.
- [ ] Preconditions, `context`, `label`, and `dbms` filters tested.
- [ ] Failure/retry and transaction behavior tested.
- [ ] Restarts/multiple replicas tested if using Spring Boot auto-run.
- [ ] Tested on production-matching DBMS/version.

### Operations

- [ ] Migration owner and concurrency policy defined.
- [ ] SQL previews and logs reviewed.
- [ ] Target database and artifact verified.
- [ ] History/checksums post-verified.
- [ ] Metrics exist to spot unexpected execution counts.
- [ ] Rollback/forward-fix plan in place.
- [ ] Production history never manipulated to simulate tests.

## 21. Self-Check Questions

1. How is a default changeset handled on the second `update`?
2. How do the trigger conditions of `runOnChange` and `runAlways` differ?
3. Why do comment/whitespace edits typically not trigger `runOnChange`?
4. Which object types typically fit `runOnChange`?
5. Why does `runAlways` require idempotent operations?
6. What can happen if `runAlways` executes `balance = balance + amount`?
7. When should `runAlways` and `runOnChange` be combined?
8. Why does the Liquibase lock not stop `runAlways` from executing on each replica's `update`?
9. Do `runAlways` changesets bypass `context`, `label`, and preconditions?
10. Why should you never delete `DATABASECHANGELOG` rows to test re-execution?
11. What must you observe beyond `EXECTYPE`/checksum to prove a view changed?
12. When is creating a new changeset safer than modifying an old changeset?
13. Why is empty-database testing insufficient for restart behavior?
14. What mechanism do external side effects require to avoid duplication?

## 22. Key Principles to Remember

- Default changesets are one-time migrations; history prevents re-running in normal updates.
- `runOnChange` re-runs when changeset content changes by checksum; unchanged content does not run on every `update`.
- Comment/whitespace-only edits normally do not trigger `runOnChange`.
- `runAlways` re-runs on every applicable `update`, even when content is unchanged.
- When needing both per-update execution and acceptance of edits to deployed content, evaluate combining both attributes and test on your exact version.
- `runOnChange` typically suits views/procedures/functions; `runAlways` requires operational justification and repeat-safe operations.
- Idempotency must be evaluated across SQL, triggers, auditing, CDC, and external side effects.
- Locks serialize Liquibase operations but do not collapse `runAlways` into once-per-deployment.
- Multi-replica Spring Boot startups can generate multiple `update` calls; consider a dedicated migration job.
- Filters and preconditions remain active for repeatable changesets.
- Checksums do not prove live object/data state is accurate.
- Test first runs, unchanged repeats, modified content, failures, retries, and concurrency.
- Never edit history or use `clear-checksums`/`changelog-sync` to force re-execution.
- For already-deployed one-time migrations, creating a new changeset is normally safer than editing old content.

**Conclusion:** `runOnChange` and `runAlways` solve two distinct problems. `runOnChange` re-syncs definitions when content changes; `runAlways` runs an operation on every applicable `update`. Testing must prove trigger conditions as well as database outcomes, side effects, history, and behavior across multiple Spring Boot startups. Picking the right mode, keeping identities stable, and verifying repeat safety let Liquibase maintain traceable migration history while supporting objects that require ongoing updates.
