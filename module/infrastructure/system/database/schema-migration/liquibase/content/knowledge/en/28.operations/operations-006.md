# Evaluating Performance of Large Changelogs and Expensive Preconditions

As a Liquibase project grows over the years, changelogs can accumulate hundreds or thousands of changesets, multiple layers of includes, SQL scripts, seed data, and preconditions guarding each change. An update command that once finished in seconds can gradually stretch out, consume connections, hold locks for long periods, and slow down application startup. The culprit is not always the main DDL/DML statement itself: reading changelogs, validating checksums, taking metadata snapshots, evaluating preconditions, or waiting on locks can also account for a significant share.

Effective optimization requires measuring **the duration of each phase**, pinpointing high-cost changesets or preconditions, and restructuring checks without compromising safety. Dropping preconditions just to run faster can allow migrations to apply against the wrong schema or skip unready data. Splitting a changelog into more files also does not automatically speed up updates if the total number of changesets and check queries remains unchanged.

This lesson belongs to the **Operations** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module's goal is managing schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This content focuses on evaluating large changelog performance, identifying expensive preconditions, optimizing metadata reads and SQL checks, and preserving migration correctness.

## 1. Breaking Down the Duration of a Liquibase Run

The total duration of an update run can consist of multiple components:

\[
T_{run} =
T_{startup} +
T_{resource} +
T_{validation} +
T_{lock} +
T_{precondition} +
T_{changes} +
T_{history}
\]

This is an analytical model for asking diagnostic questions, not built-in counters emitted by every Liquibase version. In practice, some phases may overlap or run within the same step.

| Phase | Work Performed | Signs of Slowness |
|---|---|---|
| Startup | JVM, Spring context, DataSource, driver initialization | Application starts slowly before any migration SQL runs |
| Resource loading | Locating root changelog, includes, SQL, and CSV files | Many files, remote paths, or missing resources |
| Parse/validation | Reading changelog structure, checking format and identity | Large changelogs, deep include trees, many changesets |
| Checksum/history | Reconciling changesets against DATABASECHANGELOG | Many changesets, large history, or slow DB access |
| Lock wait | Waiting on DATABASECHANGELOGLOCK | Another Liquibase process is running |
| Preconditions | Checking DBMS, schema, metadata, or data | Large snapshots, expensive SQL queries, repeated identical checks |
| Changes | Executing DDL/DML | Slow SQL, DBMS locks, I/O, large backfills |
| History/finalization | Recording changesets and releasing lock | Overloaded transactions, connections, or DBMS |

Never start optimizing by editing changelogs before knowing which phase consumes the time. If a run waits 90 seconds on a lock and spends 5 seconds executing SQL, rewriting preconditions will not address the primary cause.

## 2. Measuring a Baseline Before Optimizing

A baseline is the reference dataset used to compare before and after changes. Record at least:

- Liquibase version, Java version, JDBC driver, and DBMS version.
- Root changelog, number of selected changesets, and number of pending changesets.
- Target database/schema and context/label/DBMS filters.
- Start/end timestamps and total duration.
- Lock-wait duration if observable.
- Slowest changeset and its execution time.
- Preconditions or SQL checks with noticeable cost.
- DBMS load, connection counts, and blocking sessions.
- Post-update results: schema, data, and DATABASECHANGELOG.

Compare runs under identical conditions: same machine class, DBMS version, data volume, connection settings, artifact, and history state. If one run tests an empty database and another tests a production-like database with millions of rows, timing differences cannot reliably be attributed to changelog changes.

### 2.1. Use Percentiles Instead of a Single Run

One unusually fast or slow run is not enough to change thresholds. In environments with frequent deployments, track median, p90, and p95 durations for runs or changesets. Record lock-wait time separately from SQL time so the two causes never blur together.

Example:

| Metric | Before Optimization | After Optimization |
|---|---:|---:|
| Median total duration | 82 seconds | 41 seconds |
| Median lock wait | 2 seconds | 2 seconds |
| Median preconditions | 31 seconds | 8 seconds |
| Median changes execution | 38 seconds | 27 seconds |
| Median post-check | 11 seconds | 4 seconds |

These numbers merely illustrate the analysis method. When precondition duration drops sharply while lock wait stays flat, you have evidence the change hit the right phase.

## 3. Where Do Large Changelogs Incur Cost?

A large changelog can increase overhead in several ways:

- Many files must be located and read.
- Deep include hierarchies make structural tracing harder.
- `includeAll` scans directories containing many resources.
- Many changesets must be parsed and reconciled against history.
- Many preconditions must be evaluated.
- Many changesets carry individual checksums or filters.
- Many SQL/CSV resources must be loaded.
- Certain changesets re-run via `runAlways` or `runOnChange`.

Not all costs scale linearly with file count. The DBMS, resource accessor, caching, filesystem/JAR layout, metadata size, and precondition types all matter. Measure on your actual Liquibase version and architecture.

### 3.1. File Count Does Not Equal Database Query Count

Splitting a changelog into multiple files helps organization and code review, but does not necessarily reduce the number of changesets or how often Liquibase reads history. If 1,000 changesets are still included and inspected, parsing and reconciliation costs remain.

Conversely, one giant file is not always faster either: it is hard to review, prone to merge conflicts, hard to assign ownership, and encourages oversized changesets. The goal is an understandable, stable, measurable structure—not minimizing file count at all costs.

## 4. Organizing include and includeAll with Control

Explicit `include`:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/002-orders.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/003-indexes.yaml
      relativeToChangelogFile: true
~~~

`includeAll`:

~~~yaml
databaseChangeLog:
  - includeAll:
      path: changes
      relativeToChangelogFile: true
~~~

Explicit `include` makes order and file inventory immediately visible in the master file. `includeAll` reduces effort updating the master when adding files, but requires strict control over scanned directories, ordering rules, and allowed file types.

Recommendations:

- Keep the root changelog compact, organized by domain or release phase.
- Do not place non-changelog SQL files inside directories scanned by `includeAll` if the configuration could pick them up by mistake.
- Do not mix docs, backups, temporary files, or generated outputs into `includeAll` directories.
- Enforce consistent file naming conventions and deterministic ordering.
- Avoid overly deep include trees that obscure which changesets get loaded.
- Keep file paths stable once changesets have been deployed.
- Measure parse/resource loading times before and after restructuring.

If a directory holds thousands of unrelated files, narrowing `includeAll` scope can cut resource scanning overhead. However, changing how files are included can affect ordering and changeset identity; test against existing history before deploying.

## 5. Understanding Precondition Costs

Preconditions are checks evaluated before Liquibase executes a changelog or changeset. They protect migrations from running in unsuitable states, though the checks themselves carry cost.

Commonly used preconditions:

- `dbms` and `runningAs`.
- `tableExists`, `columnExists`, `viewExists`.
- `sequenceExists`, `indexExists`.
- `primaryKeyExists`, `foreignKeyConstraintExists`, `uniqueConstraintExists`.
- `changeSetExecuted` and `changeLogPropertyDefined`.
- `sqlCheck`.
- Custom preconditions.

Cost depends on how each precondition is implemented, the DBMS, driver, schema scope, object count, and Liquibase version. Some checks query simple metadata; others require taking snapshots or querying broader system catalogs. Never assume every precondition is just a tiny `SELECT`.

### 5.1. Metadata Snapshots Can Be Expensive

Preconditions inspecting schema objects may require Liquibase to collect metadata to locate tables, columns, indexes, or constraints. On databases with many schemas and tens of thousands of objects, snapshots can take significant time and memory.

If consecutive changesets repeatedly request similar schema checks, snapshot/metadata overhead can compound or become a major portion of update time. Exact behavior depends on precondition type and Liquibase version; verify with logs, profiling, or DBMS query inspection rather than guessing.

Do not delete `tableExists` or `columnExists` purely because they are slow. Identify what they protect, whether a narrower check is possible, and whether the check truly needs to be re-evaluated on every single changeset.

## 6. Distinguishing Changelog-Level and Changeset-Level Preconditions

A changelog-level precondition guards the entire changelog. It suits global conditions for the whole deployment, such as requiring the right DBMS or verifying environment readiness.

A changeset-level precondition guards a specific change. It fits when only one changeset depends on a particular table, column, or data state.

Example global condition:

~~~yaml
databaseChangeLog:
  - preConditions:
      - onFail: HALT
      - dbms:
          type: postgresql

  - changeSet:
      id: 001-create-customer
      author: database-team
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

Example specific condition:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-add-customer-status
      author: database-team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: status
                  type: VARCHAR(20)
~~~

Do not hoist every precondition up to the changelog level just to cut evaluation counts. A global precondition must genuinely hold for every changeset. If a table is only required by one changeset, keeping the condition at that scope preserves clearer error messages and safety semantics.

## 7. Avoiding Repeated Expensive Checks

Suppose 40 changesets all check the same staging table or migration state. If each changeset executes a complex SQL check, the total cost can become substantial.

Before changing them, ask:

1. Does this condition genuinely need re-evaluation before every changeset?
2. Can it be checked once at the changelog level?
3. Can it be expressed using a standard metadata precondition rather than a broad data query?
4. Can one preparatory changeset establish the state so subsequent changesets rely on execution order?
5. Must it be re-checked because state could change between changesets?

If the condition is a release-wide invariant that does not change mid-migration, checking once at the changelog level can make sense. If the condition guards a specific operation against data hazards, keep the precondition on that changeset.

Do not rely on assuming Liquibase automatically caches all preconditions across changesets. Caching/snapshot behavior varies by implementation and version. Measure actual query counts and keep designs correct even if no caching occurs.

## 8. Designing Efficient sqlCheck Queries

`sqlCheck` is useful when verifying business or data conditions that standard metadata preconditions cannot express.

Example checking for remaining NULL emails before adding NOT NULL:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 010-require-customer-email
      author: database-team
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: |
              SELECT COUNT(*)
              FROM customer
              WHERE email IS NULL
      changes:
        - addNotNullConstraint:
            tableName: customer
            columnName: email
            columnDataType: VARCHAR(255)
~~~

A `COUNT(*)` query may scan many rows depending on the DBMS, indexes, and predicates. On large tables, an `EXISTS` query can often short-circuit on the very first matching row:

~~~sql
SELECT CASE
         WHEN EXISTS (
           SELECT 1
           FROM customer
           WHERE email IS NULL
         )
         THEN 1
         ELSE 0
       END;
~~~

The precondition can set `expectedResult` to `"0"` when no violating rows exist. Verify return types and how the JDBC driver formats the scalar result on your actual DBMS.

Optimization guidelines:

- Select only needed columns; avoid `SELECT *`.
- Avoid `COUNT(*)` when you only need to know whether at least one violating row exists.
- Write filter predicates that can leverage indexes where appropriate.
- Restrict schema/table scope.
- Do not run full-table-scan queries repeatedly for the same invariant.
- Inspect execution plans on representative data.
- Measure both runtime and I/O/lock impact.
- Never add `LIMIT` arbitrarily if doing so changes condition semantics.

If you need an exact count of violating rows for reporting, `COUNT(*)` may be right. But if the goal is solely to `HALT` when any violating row exists, `EXISTS` states the intent more clearly and allows early termination.

## 9. Avoid Scanning All Data When Only Necessary Conditions Matter

A precondition can unintentionally slow a migration by scanning an entire large table.

Inefficient example for "does any row needing processing exist":

~~~sql
SELECT COUNT(*)
FROM orders
WHERE status = 'PENDING';
~~~

If the table holds hundreds of millions of rows without a suitable index, this query incurs heavy I/O. If you only need to know at least one row exists, use `EXISTS`. If checking data for a single partition or tenant, restrict the query to that scope.

However, query optimization must never weaken the condition. Checking a 100-row sample does not prove the full table has no violating rows. Use sampling only if business rules permit it and another complete check exists.

## 10. Prefer Standard Preconditions Over Custom SQL

When checking a schema object, standard preconditions are usually easier to read and less DBMS-dependent than custom SQL.

Example:

~~~yaml
preConditions:
  - onFail: HALT
  - columnExists:
      tableName: customer
      columnName: email
~~~

This expresses intent more directly than querying PostgreSQL system catalogs. However, if a standard precondition triggers a broad metadata snapshot on a huge database, a tightly schema-scoped catalog SQL query might be cheaper. Base the decision on measurements for your specific DBMS and Liquibase version.

Do not replace every standard precondition with custom catalog SQL just because a single benchmark ran faster. Catalog SQL depends on DBMS, privileges, versions, and identifier casing; maintenance cost and semantic bug risk also count.

## 11. Ordering Conditions Intentionally

Inside an AND/OR group, you can order conditions for readability from simplest to most complex, but do not rely on short-circuit evaluation as a performance optimization unless verified for your Liquibase version.

Example of a changeset requiring PostgreSQL and an existing `customer` table:

~~~yaml
preConditions:
  - onFail: HALT
  - dbms:
      type: postgresql
  - tableExists:
      tableName: customer
~~~

The `dbms` check may be cheap, yet verify how Liquibase evaluates and logs conditions in practice. Never rely on condition ordering to mask bugs in later conditions. Every precondition should stand correctly on its own and emit clear error messages explaining why a changeset did not run.

## 12. onFail and onError: Choosing Behavior Rather Than Skipping Cost

A precondition can fail because the condition was not met or because evaluating it threw an error. These are two distinct cases.

- `onFail` defines how to handle a precondition that evaluated successfully but returned false.
- `onError` defines how to handle an error thrown while evaluating the precondition.

Common policies include `HALT`, `WARN`, `CONTINUE`, and `MARK_RAN` depending on scope and version support. Check documentation for your Liquibase version before picking values.

| Policy | General Operational Meaning | Risk |
|---|---|---|
| HALT | Stop when condition fails/errors per config | Deployment stops; root cause must be resolved |
| WARN | Log warning and continue per supported behavior | May proceed in an undesired state |
| CONTINUE | Skip current changeset for this run and continue | Required change might remain unapplied |
| MARK_RAN | Record changeset as run without executing change | History claims run while schema/data may be missing |

Never switch `HALT` to `WARN` or `MARK_RAN` just to save time or make a pipeline green. An expensive precondition may still be guarding critical data. Optimize the query or redesign check scope, while keeping safe failure policies intact.

## 13. Using context, label, and dbms Filters Purposefully

Contexts and labels select the right subset of changesets for an environment or deployment wave. The `dbms` attribute restricts changesets to matching database engines.

These filters reduce how many changesets must execute or be checked during a run. However, they are not meant to hide unfinished work and do not replace preconditions.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 020-seed-demo-data
      author: database-team
      context: dev
      changes:
        - insert:
            tableName: demo_category
            columns:
              - column:
                  name: name
                  value: Example
~~~

Before optimizing with contexts/labels, confirm production pipelines pass the exact intended filters. A critical changeset omitted by a context filter will simply not run rather than appearing as a performance issue.

## 14. Splitting Data Migrations Instead of One Giant Query

A changeset backfilling millions of rows can dominate run time, hold long transactions, and generate heavy load. This is a SQL execution issue, not changelog parsing.

Strategies:

- Split backfills into bounded batches.
- Process by primary key or stable ID ranges.
- Checkpoint progress so work can resume safely.
- Avoid re-updating rows already completed.
- Verify indexes supporting filter predicates.
- Bound lock and transaction durations per DBMS guidelines.
- Separate adding columns, backfilling, verifying, and adding constraints.
- Monitor WAL/redo generation, replication lag, and log volume.

Illustrative PostgreSQL batch query example:

~~~sql
WITH batch AS (
    SELECT id
    FROM customer
    WHERE email_normalized IS NULL
    ORDER BY id
    LIMIT 5000
)
UPDATE customer c
SET email_normalized = lower(c.email)
FROM batch
WHERE c.id = batch.id;
~~~

This represents a single batch; you need a controlled loop and termination condition. Do not assume a plain SQL changeset loops automatically until all rows are processed. You can use a dedicated migration job, stored procedure, or staged changesets depending on audit and resumability needs.

Preconditions should verify prerequisite state before a batch or phase, rather than running a heavy full-table scan before every single batch if that condition has not changed.

## 15. Optimizing Changeset Ordering and Dependencies

Changelogs should place small, independent, verifiable changes before heavy operations when dependencies allow. Never reorder changesets merely because a benchmark shows one ordering runs faster.

Expand–migrate–contract example:

1. Add new nullable column.
2. Deploy application able to read/write both old and new columns.
3. Backfill data in batches.
4. Verify no missing values remain.
5. Add appropriate constraints or indexes.
6. Cut over application reads/writes to the new column.
7. Drop the old column in a later release after confirming zero remaining consumers.

Phasing avoids one long changeset holding locks too long and lets you verify each stage. Ensure each phase has clear history and completion criteria; never let the application depend on unbackfilled data.

## 16. Checking Indexes and Execution Plans of Preconditions

A `sqlCheck` with a `WHERE` clause can be very slow if the filtered column lacks an index or DBMS statistics are stale.

On PostgreSQL, `EXPLAIN` lets you inspect the execution plan:

~~~sql
EXPLAIN
SELECT 1
FROM customer
WHERE email IS NULL;
~~~

`EXPLAIN` does not execute the query the way `EXPLAIN ANALYZE` does; it shows the estimated plan based on statistics. Never run `EXPLAIN ANALYZE` casually on data-modifying queries or heavily loaded production tables.

Consider:

- Does an index support the filter predicate?
- Can the predicate use the index?
- Does an implicit type cast prevent an index seek/scan?
- Are table statistics up to date?
- Does the query scan too many partitions?
- Does the plan change dramatically at much larger data volumes?

Do not create an index solely to speed up a single precondition if that index offers no operational value and adds significant migration/write overhead. Instead, rethink the check or rely on an already verified state.

## 17. Large Changelogs and Checksums/History

Liquibase must reconcile changesets against history in `DATABASECHANGELOG`. As changelogs grow, changeset count and file layout can increase validation/history lookup duration.

Principles:

- Keep IDs, authors, and paths stable.
- Never edit already-deployed changesets to "optimize" old content.
- Add new changesets for subsequent changes.
- Avoid `runAlways`/`runOnChange` unless genuinely required.
- Ensure appropriate indexes/primary keys exist on history tables within Liquibase-managed schemas; do not arbitrarily alter internal table definitions.
- Track validate/history timing separately if instrumented.
- Never run `clear-checksums` as a speedup tactic.

`clear-checksums` does not meaningfully reduce the number of changesets processed and alters checksum state that may need investigation. Never use it to hide checksum mismatches or rewrite old changesets.

## 18. Do Not Run Parallel Liquibase Updates on the Same History/Lock

`DATABASECHANGELOGLOCK` coordinates Liquibase processes sharing the same lock scope. Running multiple updates in parallel against the same database and lock table generally does not make migrations faster; subsequent processes simply wait.

If a pipeline targets multiple independent databases, you can parallelize across targets when resources permit. Within a single database, however, account for locks, DBMS workload, and dependencies.

When a run appears slow, distinguish:

- Waiting on `DATABASECHANGELOGLOCK`.
- Waiting on internal DBMS locks.
- Waiting on the connection pool.
- Executing SQL.
- Building metadata snapshots.
- Writing history.

Never release locks to "speed things up." Handle stale locks only after proving the holder process stopped and the database is safe.

## 19. Optimizing Spring Boot Startup When Liquibase Runs at Boot

When Spring Boot runs Liquibase automatically at startup, migration time counts toward application readiness time. A large changelog or slow precondition can stretch readiness checks and trigger pod restarts by the orchestrator.

Measure separately:

- JVM startup.
- DataSource initialization.
- Liquibase initialization.
- Lock wait.
- Preconditions and SQL changes.
- ApplicationContext completion.
- Readiness transition.

For long migrations, consider running Liquibase in an independent deployment job prior to rolling out the application. That keeps individual replicas from running migrations themselves. When adopting this pattern, the pipeline must guarantee the migration job succeeds before the new application receives traffic.

Never disable Liquibase auto-run without a replacement migration step. Clearly establish who owns migrations, where DDL privileges live, and how the application verifies schema readiness.

## 20. Monitoring Performance Across Multiple Environments

The same changelog can run fast in dev yet slowly in production due to differences in data volume, schema count, load, indexes, locks, and privileges.

Every benchmark should record:

| Field | Purpose |
|---|---|
| target/environment | Know which database was measured |
| DBMS/version | Explain engine differences |
| Liquibase/driver version | Ensure comparable runtime |
| changelog artifact | Identify exact migration content |
| context/label/DBMS filter | Know which changesets were selected |
| row count/data volume | Contextualize results by data size |
| run duration | Total elapsed measurement |
| lock wait | Separate lock waiting |
| precondition duration | Spot expensive checks |
| changeset duration | Spot slow SQL |
| post-check duration | Know verification overhead |

Never expose production metrics containing sensitive data on public dashboards. Collect only needed operational metadata and restrict access.

## 21. Dangerous Optimizations to Avoid

| Practice | Why It Is Dangerous | Safe Alternative |
|---|---|---|
| Deleting preconditions because they are slow | Migration may run against wrong schema | Optimize query or narrow check scope |
| Changing `HALT` to `WARN` | Pipeline continues when invariant fails | Keep safe policy, fix root cause |
| Using `MARK_RAN` to skip changesets | History records run even though change never executed | Evidence-based baseline or corrective changeset |
| Replacing `COUNT` with a sample | May miss violating rows | `EXISTS` or full check with proper predicate |
| Skipping checksum validation | Masks edits to deployed changesets | Investigate checksum and issue new changeset |
| Running parallel updates on same DB | Lock contention, extra load, no throughput gain | Coordinate one runner per database |
| Merging all migrations into one changeset | Long transactions/locks, hard recovery | Split into verifiable steps |
| Switching `include` to `includeAll` casually | Can alter ordering or load unintended files | Enforce folder rules, comparators, and tests |
| Creating an index solely for one precondition | Write and storage overhead | Revisit predicate or metadata check |
| Increasing timeouts infinitely | Hides blocked processes | Set thresholds, alerts, and runbooks |

Optimizations must preserve data invariants. A fast migration that bypasses essential guards is an unsafe migration.

## 22. Verified Benchmarking and Optimization Workflow

An optimization cycle should be reproducible:

1. Select a test database with representative size and data distribution.
2. Pin Liquibase, JDBC driver, and DBMS versions.
3. Record the changelog artifact, filters, and target identity.
4. Run multiple baseline iterations, capturing total duration, lock wait, and measurable phase timings.
5. Pinpoint one specific bottleneck: parsing, snapshot, `sqlCheck`, DDL, backfill, or locking.
6. Change one variable at a time.
7. Re-run the identical scenario and compare.
8. Verify schema, data, history, and rollback are unimpaired.
9. Test on both a fresh install and an upgrade database with history.
10. Document results, risks, and the decision to ship the optimization.

Never change multiple variables at once—such as switching to `includeAll`, deleting preconditions, altering contexts, and merging changesets; if it runs faster, you will not know why and cannot prove safety.

## 23. Diagnostic Tools and Commands

Liquibase commands commonly used during analysis:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
liquibase list-locks
~~~

Purpose:

- `validate` checks structural/configuration errors in the changelog.
- `status` shows pending changesets under the current configuration.
- `update-sql` displays planned SQL for review before updating.
- `update` executes selected changesets.
- `list-locks` inspects lock state in versions supporting the command.

Exact syntax and behavior depend on Liquibase version. None of these commands automatically output a breakdown of every precondition's duration. For deeper profiling, combine timestamped logs, pipeline timings, DBMS session/statement statistics, and appropriate instrumentation.

On PostgreSQL, you can observe running queries:

~~~sql
SELECT pid, application_name, state,
       wait_event_type, wait_event,
       query_start, LEFT(query, 200) AS query_preview
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY query_start NULLS LAST;
~~~

You can inspect execution plans for check queries using `EXPLAIN`. For other DBMSs, use corresponding catalogs and performance tools. Never share query previews containing literals or sensitive information.

## 24. Common Pitfalls When Optimizing Large Changelogs

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Update slow despite zero pending SQL | Startup, resource loading, validation/history, or preconditions | Measure each phase, inspect `status` and logs |
| One precondition takes many seconds | Broad metadata snapshot or table-scanning SQL check | Narrow schema/predicate, inspect execution plan |
| Many changesets repeat the same SQL check | Global check placed on every changeset | Evaluate hoisting to changelog level |
| `includeAll` scans too many files | Directory contains non-changelog resources | Narrow folder scope, group files, consider explicit `include` |
| Run duration fluctuates wildly | Lock waits or varying DBMS load | Inspect `DATABASECHANGELOGLOCK` and sessions |
| Fast in dev, slow in production | Larger data and metadata volumes | Benchmark on representative datasets |
| `sqlCheck` `COUNT(*)` is very slow | Scans large table even though existence suffices | Use `EXISTS` if semantically equivalent |
| Speedup via `WARN` causes data errors | Safety guard bypassed | Restore `HALT` and fix predicate |
| Old changesets re-run | `runAlways`/`runOnChange` or history/path changed | Verify identity and configuration |
| Retry after timeout creates duplicate objects | SQL partially committed | Inspect schema/history before retrying |
| Spring Boot startup timeout | Long migration inside ApplicationContext | Measure migration separately; consider standalone job |
| Parallel updates do not run faster | Shared `DATABASECHANGELOGLOCK` or DBMS contention | Serialize per database, limit concurrency |

## 25. Lab Exercise: Finding an Expensive Precondition

Use a lab database or Testcontainers with sufficiently large simulated data. Never run destructive benchmarks in production.

### Part A — Creating a Baseline

1. Create a `customer` table with a representative row count.
2. Create a changelog with multiple changesets and several preconditions.
3. Run `update` on both a clean database and a database with existing history.
4. Record total duration, lock wait, and logs.
5. Identify the slowest precondition or changeset.

### Part B — Comparing COUNT and EXISTS

1. Generate datasets both with and without violating rows.
2. Run the `COUNT(*)` query with the predicate.
3. Run the `EXISTS` query with the same predicate.
4. Use `EXPLAIN` to compare execution plans.
5. Verify both express the exact same logical condition in all cases.
6. Select the better approach and re-test the precondition.

### Part C — Comparing Changelog-Level and Changeset-Level Preconditions

1. Create multiple changesets requiring the same global condition.
2. Measure repeated checks on every changeset.
3. Move the genuinely global condition to the changelog level.
4. Re-run and compare durations.
5. Test failure when the condition is unmet and confirm the whole changelog halts per policy.

Never hoist a changeset-specific condition to the changelog level just to cut execution count.

### Part D — Checking include and History

1. Organize the same changeset set using explicit `include` vs. `includeAll` in two separate fixtures.
2. Compare resource loading, parse time, and ordering clarity.
3. Inspect ID/author/path and `DATABASECHANGELOG`.
4. Confirm no changeset is missing or loaded twice.

### Part E — Safety Verification

1. Insert data violating a constraint.
2. Confirm the `HALT` precondition stops the migration.
3. Adjust the predicate to optimize while keeping identical semantics.
4. Test on both valid and violating datasets.
5. Cross-check schema/data/history after each run.

Completion criteria: the learner identifies the bottleneck with measurements, explains precondition costs, proves optimization did not weaken checks, and confirms history/schema remain accurate.

## 26. Checklist Before Shipping Performance Optimizations to Production

| Question | Required Evidence |
|---|---|
| Was the baseline measured on the same DBMS and representative data? | Pre-optimization measurements |
| Were startup, lock wait, preconditions, and SQL execution separated? | Timings/logs/DBMS sessions |
| Was the specific expensive precondition identified? | Predicate, snapshot, or query details |
| Can schema/object scope be narrowed? | Verified check scope |
| Does the SQL check preserve semantics with a good execution plan? | Tests on valid/violating data |
| Are there unnecessary repeated checks? | Changelog/changeset level analysis |
| Do `include`/`includeAll` have deterministic ordering? | Structure and history tests |
| Do context/label/DBMS filters avoid skipping required migrations? | Effective filters and `status` |
| Are `onFail`/`onError` policies still safe? | Fail/error branch tests |
| Are released changesets kept immutable? | History/checksum review |
| Do backfills and DDL bound locks/transactions? | Tests on large datasets |
| Were rollback/forward-fix verified? | Test results |
| Do both fresh install and upgrade paths pass? | Two independent test suites |
| Are schema/data/history post-checks in place? | Post-migration assertions |
| Are alerts configured when duration exceeds baseline? | Thresholds and runbook |

**Final principle:** optimizing large changelogs must begin with measurement, then target the true bottleneck: resource loading, history/checksums, lock waits, metadata snapshots, SQL preconditions, or DDL/DML. Keep preconditions guarding data invariants, narrow scope and query cost, eliminate unnecessary repeated checks, and re-test against representative datasets. A migration is only truly optimized when execution time improves while schema, data, history, and recoverability remain intact.
