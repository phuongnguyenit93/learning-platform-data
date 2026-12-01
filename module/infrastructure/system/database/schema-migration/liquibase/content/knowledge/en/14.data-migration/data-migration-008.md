# Chunking Large-Table Backfill Tasks

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, **Data Migration** chapter, backfilling a large table is a very different problem from merely adding a column to a schema. A single **UPDATE** statement may be logically valid yet trigger long transactions, hold locks for too long, bloat transaction logs/WAL, lag replicas, and make deployment duration unpredictable. Therefore, you must know how to **chunk data into small batches, process under controlled load, and resume cleanly after failures**.

The module's scope covers managing schema and data changes with Liquibase via **changelogs, changesets, preconditions, checksums, and deployment history**, practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. Within that scope, Liquibase declares target structures, records migration milestones, and gates subsequent steps if data is not ready. For backfilling millions of rows, a **batch-processing job** orchestrated outside Liquibase is usually far better than one massive UPDATE changeset. What matters is drawing clean responsibility boundaries between steps.

After this lesson, you will be able to decide when batching is needed, design algorithms using primary keys and checkpoints, build re-runnable updates, handle concurrent writes, throttle database load, and feed backfill completion evidence into your Liquibase deployment workflow.

## 1. What Is Backfilling and Why Do Large Tables Need Special Handling?

**Backfilling** is the process of populating or recalculating values for **already-existing records** to satisfy a new schema or business rule. Examples:

- Adding a **search_name** column and computing values from **full_name** for legacy customers.
- Adding an **order_channel** column and deriving order sources from historical data.
- Copying values from an old column to a new column before changing types or dropping the old column.
- Normalizing status codes before adding **CHECK** or **NOT NULL**.
- Building lookup keys or summary data to serve new queries.

A schema change can be instantaneous if it only touches metadata, whereas processing the associated data can touch millions of rows. Example:

~~~sql
UPDATE customer
SET search_name = LOWER(TRIM(full_name))
WHERE search_name IS NULL;
~~~

The illustrative SQL above could update nearly the entire **customer** table if search_name was just added and every row is NULL. Despite being short SQL, running it on a large table can:

- Create a massive transaction or a huge burst of writes in a short window.
- Hold row locks for a long time, contending with live user transactions.
- Generate heavy WAL/redo/transaction log volume and spike replication lag.
- Put pressure on CPU, I/O, cache, and vacuum/garbage collection depending on the DBMS.
- Hit timeouts, exhaust resources, or stall application deployments.
- Lose all progress and be expensive to undo if a failure occurs before commit.

Not every large UPDATE fails; impact depends on DBMS, indexes, table layout, isolation level, fraction of rows modified, and live load. Still, **data volume must be an input to migration design**, never inferred from the number of lines of SQL.

## 2. Principle: Each Batch Is a Verifiable Unit of Work

Instead of updating all rows in one transaction, divide the work into bounded **batches**. Each batch should have:

1. **Deterministic scope**: which set of rows is processed, such as a primary-key range or an ordered slice of keys.
2. **Explicit commit unit**: finish and commit one batch before moving to the next.
3. **Safe re-execution**: retries never produce corrupted data or overwrite valid updates.
4. **Durable progress**: track which batches committed and where to resume.
5. **Throttling mechanism**: adjust batch size, worker count, and pause intervals based on database health.
6. **Verifiable completion criteria**: never rely solely on the loop reaching the final key.

**A batch is not the same thing as a changeset.** A changeset is Liquibase's migration history unit tracked by ID, author, and changelog; a batch is a runtime data unit processed during backfilling. A changeset may define a fixed slice, yet thousands of dynamic batches should generally not be turned into thousands of dynamically generated or post-deploy edited changesets.

Visualizing the deployment flow:

~~~text
Expand schema (Liquibase)
         |
         v
New application maintains data for new records
         |
         v
Backfill worker runs small batches
         |
         +--> batch 1 --> COMMIT --> save checkpoint
         +--> batch 2 --> COMMIT --> save checkpoint
         +--> batch 3 --> retry on error
         |       ...
         v
Verify zero missing/invalid rows remain
         |
         v
Contract schema (Liquibase: precondition + constraint)
~~~

Steps can span **multiple releases**. Merely splitting into multiple changesets inside a single changelog does not automatically pause for a backfill to finish.

## 3. Choosing a Chunking Criterion: Prefer Stable, Ordered Keys

The most common pattern when a table has an ascending primary key is **keyset batching**: scanning rows by primary key without relying on ever-growing OFFSETs.

Suppose table **customer** has:

~~~text
id BIGINT PRIMARY KEY
full_name VARCHAR(200) NOT NULL
search_name VARCHAR(200) NULL       -- new column
~~~

Goal: populate **search_name = lower(trim(full_name))** for legacy rows; the new application maintains accurate search_name values on future changes.

### 3.1. Scanning by Primary Key

Inside a worker job:

1. Capture a **high-water mark** (e.g., MAX(id)) to bound the initial backfill range.
2. Initialize a cursor before the minimum key or from a saved checkpoint.
3. Fetch up to N keys satisfying **id > cursor** and **id <= highWater** in ascending order.
4. Update rows needing backfill within that selected slice.
5. Commit data updates together with the checkpoint.
6. Advance from the highest key in the committed batch.
7. After the main pass, run full-condition checks and sweep any straggling rows.

Example query fetching batch boundaries:

~~~sql
SELECT id
FROM customer
WHERE id > :last_id
  AND id <= :high_water_id
ORDER BY id
LIMIT :batch_size;
~~~

This syntax illustrates PostgreSQL and several similar DBMSs. On SQL Server, Oracle, or other engines, row-limiting syntax differs. Colon-prefixed parameters are passed by the job, **not special variables automatically understood by Liquibase**.

If the returned IDs are 101, 104, 109, then **batch_end_id = 109**, not 103. Never assume consecutive IDs just because batch_size is 3.

### 3.2. Why Is OFFSET Usually a Poor Choice?

Example:

~~~sql
SELECT id
FROM customer
ORDER BY id
LIMIT 1000 OFFSET 900000;
~~~

As OFFSET grows, the database must walk past enormous numbers of rows before returning the tail batch. Beyond performance, concurrent INSERT/DELETEs shift row positions, causing rows to be processed twice or skipped entirely. Keysets anchored on stable keys are faster and easier to checkpoint.

### 3.3. When Tables Lack Sequential IDs

Not every table has a sequential BIGINT key:

- **UUIDs**: can order by UUID if index/DBMS-friendly, or partition by key ranges/hashes with dedicated logic.
- **Composite keys**: order across multiple columns with a composite cursor, e.g., **(created_at, id)** as a tie-breaker.
- **Partitioned data**: split by partition/time window and run a cursor within each partition.
- **No stable key**: build an explicit work-marking/claiming mechanism; never rely on arbitrary scan order.
- **Time ranges with identical timestamps**: never filter solely by created_at because ties on identical timestamps get skipped; pair with a stable secondary tie-breaker key.

Key selection must account for **mutations during execution**. A frequently updated column makes a bad cursor if order shifts cause rows to be missed.

## 4. High-Water Marks and Concurrent Writes

Suppose at start time the maximum ID is **8,000,000**. Backfill picks **high_water_id = 8,000,000** to process data created at or before that snapshot.

Meanwhile, the application continues inserting IDs 8,000,001, 8,000,002... If the new application populates search_name properly from the start, those new records need no backfilling. That is a major reason to deploy **dual-write or writer-compatible code** before starting the job.

However, a high-water mark **does not automatically prevent every missing value**:

- An earlier transaction that created a row may commit late, after the mark was sampled.
- An older application instance might still INSERT a row without search_name.
- A legacy UPDATE path might modify full_name without updating search_name.
- With non-monotonic keys, newly inserted rows can land inside key ranges already scanned.

Consequently, the algorithm needs **a sweep pass and final verification**, rather than declaring completion when the cursor reaches the high-water mark. If concurrent mutations happen, coordinate write paths or design stale-record recalculation.

The safe rule is:

> Backfill fixes history; the application or a synchronization mechanism must preserve correctness after backfill passes through.

If legacy writers are not yet under control, extend the transition period or deploy an appropriate sync mechanism; never rush to add NOT NULL just because the worker finished one pass.

## 5. Primary-Key-Range Batch SQL Example

Suppose a batch establishes the range **id > :last_id AND id <= :batch_end_id**. A re-runnable update statement:

~~~sql
UPDATE customer
SET search_name = LOWER(TRIM(full_name))
WHERE id > :last_id
  AND id <= :batch_end_id
  AND search_name IS NULL;
~~~

The predicate **search_name IS NULL** avoids overwriting rows already processed by the worker or populated by the new application. It provides a useful form of **idempotency**, though it is insufficient for every scenario:

- If a new formula must correct flawed values written by an older formula, updating only NULLs misses non-NULL yet wrong values.
- If full_name changes after search_name was computed, search_name becomes stale. The application must update consistently, or the job needs additional staleness checks.
- If full_name is invalid or NULL, the expression might yield NULL; define data rules and separate checks.
- If multiple workers touch the same row, transactions contend. Use explicit partitioning/claiming instead of hoping WHERE resolves race conditions.

For "fill missing values," **IS NULL** fits well. For "re-normalize all values," define a different predicate—comparing current values against expected values using your DBMS syntax—and evaluate concurrent writes.

### Note on Operation Ordering

Each batch should commit **both data updates and progress** or use an equivalent recovery mechanism. If the checkpoint advances while data fails to commit, the job skips unprocessed rows. If data commits while the checkpoint fails to save, the job re-runs the batch; idempotency keeps that safe.

Ideal model when checkpoints live **inside the same database**:

~~~text
BEGIN TRANSACTION
    read current checkpoint
    select batch_end_id
    UPDATE rows in batch
    UPDATE checkpoint.last_processed_id = batch_end_id
COMMIT
~~~

The snippet above is **conceptual pseudocode**, not literal SQL to run verbatim. Locking the checkpoint row, preventing two workers from grabbing the same batch, and controlling commit boundaries must be implemented per your DBMS and transaction isolation level.

## 6. Saving Checkpoints to Resume After Failures

A backfill can run for hours or days. Durable state is essential—never keep the cursor solely in RAM.

Example job metadata schema:

| Field | Example | Meaning |
|---|---|---|
| **job_key** | customer-search-name-v1 | Identifies the backfill logic version |
| **high_water_id** | 8000000 | Upper bound of initial main scan |
| **last_processed_id** | 1200456 | Boundary already processed and committed |
| **batch_size** | 2000 | Configurable batch limit, tunable at runtime |
| **rows_updated** | 1140120 | Cumulative rows actually modified |
| **status** | RUNNING / PAUSED / VERIFIED | Operational status; does not replace data verification |
| **updated_at** | latest timestamp | Detects stalled or non-progressing jobs |

A checkpoint table, if used, is a **data object managed by the backfill system**; it is neither **DATABASECHANGELOG** nor a built-in feature available automatically to all Liquibase jobs.

Core principles:

1. **Advance the checkpoint only after the batch commits successfully.**
2. **Never run the same job key concurrently under two different backfill logics.** When changing formulas or update conditions, bump the logic/job version and reassess old checkpoints.
3. **Retries resume from the last committed checkpoint**; define clearly which batch may be reprocessed.
4. **Tolerate key gaps**: keysets must never require contiguous IDs.
5. **Never mark VERIFIED merely because the cursor reached high-water mark**; run full-table verification queries.
6. **Never delete checkpoints to "start over from scratch" in production** without assessing data and load impacts.

If progress is stored outside the database (queue, file, or orchestrator), analyze desynchronization between data commits and checkpoint writes. Without a shared transaction, **at-least-once + idempotent update** is far more reliable than assuming exactly-once.

## 7. Designing a Resumable Backfill Worker

The pseudocode below illustrates a **single-worker** job scanning customer by ID. This is not a literal deployment script or Liquibase API.

~~~text
config:
    job_key = "customer-search-name-v1"
    initial_batch_size = 2000
    pause_between_batches = adaptive

startup:
    ensure all application writers maintain search_name
    load or initialize durable checkpoint
    if first run:
        checkpoint.high_water_id = SELECT MAX(id) FROM customer
        checkpoint.last_processed_id = lower_bound
    retain same high_water_id on resume

loop:
    begin transaction
    lock checkpoint row for this job
    read last_processed_id and high_water_id

    ids = SELECT id FROM customer
          WHERE id > last_processed_id AND id <= high_water_id
          ORDER BY id
          LIMIT batch_size

    if ids is empty:
        commit
        break

    batch_end_id = maximum id from ids

    UPDATE customer
    SET search_name = normalized(full_name)
    WHERE id > last_processed_id
      AND id <= batch_end_id
      AND search_name IS NULL

    save checkpoint.last_processed_id = batch_end_id
    save rows_updated based on actual affected rows
    commit transaction

    observe latency, locks, CPU/I/O and replica lag
    pause or adjust batch_size when required

verification:
    verify no missing or incorrect search_name remains
    reconcile late commits and concurrent writers
    if needed, run a targeted cleanup/sweep then reverify
    only after successful verification mark job VERIFIED
~~~

In real SQL, **normalized(full_name)** must be replaced by a valid expression such as **LOWER(TRIM(full_name))** on supported DBMSs.

### Why Lock the Checkpoint?

Suppose two workers read **last_processed_id = 1000** simultaneously. Without claiming/locking, both can pick the exact same range 1001–3000, causing duplicate work, lock contention, and confusing progress. Locking the checkpoint row in a transaction or partitioning work cleanly avoids this.

Run multiple workers only with explicit batch assignment. You can use DBMS features like **FOR UPDATE SKIP LOCKED** where supported, or an ID-claim queue. Beware: if a cursor advances past rows skipped by SKIP LOCKED, the job **risks never revisiting them**; persist individual claims/chunks, retry incomplete batches, and run a final full scan. Never mix **SKIP LOCKED** with a naive cursor assuming no rows are dropped.

## 8. Choosing Batch Size and Pacing

There is no universal fixed batch size for every table. **1,000 or 2,000 rows** is just an initial trial starting point, not a blanket recommendation for all environments. Optimal batching depends on:

- Column count and byte size written per row.
- Number of indexes, foreign keys, triggers, or replication hooks involved.
- Fraction of rows within the scanned key range actually needing updates.
- Transaction isolation and DBMS lock-escalation behavior.
- Disk I/O, CPU, network bandwidth, and concurrent app traffic.
- Replica lag, WAL/redo log capacity, and transaction rollback cost.
- Application SLOs/SLIs and maintenance windows if any.

A practical tuning loop:

1. Start with a small batch on a **representative database** with production-like data and indexes.
2. Measure transaction duration, updated rows, lock waits, log growth, and replication lag.
3. Gradually raise batch size while app latency stays healthy and transactions remain short.
4. Shrink batch size, increase pauses, or halt the job if alerts fire.
5. Record configurations and observations to justify why that batch size was chosen.

Hypothetical tracking table example:

| Batch | Rows Scanned | Rows Updated | Transaction Time | Decision |
|---|---:|---:|---:|---|
| 1 | 1,000 | 980 | 180 ms | Proceed |
| 2 | 2,000 | 1,950 | 420 ms | Safe to test higher |
| 3 | 5,000 | 4,960 | 3,200 ms | Reduce size |
| 4 | 2,000 | 1,940 | 450 ms | Hold steady if stable |

**These numbers illustrate decision-making only, not benchmarks or performance guarantees.**

When data distribution is skewed, batches bounded strictly by **row count** can still incur wildly different costs. Monitor both **processing duration** and **actual bytes/log volume**, not just batch_size.

## 9. What Should Liquibase Handle in a Large Backfill Pipeline?

Liquibase excels at managing **changes with discrete deployment states**: adding columns, indexes, constraints, bounded SQL steps, preconditions, and changeset history. By contrast, a multi-million-row backfill loop needing pacing, checkpoints, and pause/resume usually fits a **dedicated job** better.

Three common deployment approaches:

| Approach | When to Use | Limitations |
|---|---|---|
| **One changeset with a full-table UPDATE** | Small tables, fast execution, verified safe | Huge transactions as scale grows; hard to checkpoint per batch |
| **Multiple changesets with static ID ranges** | A finite number of fixed ranges needing discrete history | Bloats changelog; lacks dynamic throttling; ranges must be maintained |
| **Liquibase for schema, external job for batches** | Very large tables needing throttling, retry/checkpoint, and long monitoring | Must coordinate job completion with contract step, retain completion proof, and handle job errors |

**Never put thousands of UPDATEs into one changeset thinking Liquibase commits after each statement.** Liquibase normally runs one changeset in one transaction when supported by the DBMS and **runInTransaction** defaults to **true**. Per-batch commits require real transaction boundaries; merely splitting SQL statements inside one changeset does not create separate commits.

Nor should you abuse **runAlways** or **runOnChange** as a job loop to "run the next batch" on every update. Those flags govern changeset re-execution and checksums, not safe large-scale checkpointing.

### 9.1. Example of Static Ranges in Changesets

For smaller tasks with known ID bounds, you can use a few independent changesets, each updating one range:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-101-search-name-range-1"
      author: "platform"
      changes:
        - sql:
            sql: |
              UPDATE customer
              SET search_name = LOWER(TRIM(full_name))
              WHERE id >= 1 AND id < 1001
                AND search_name IS NULL;

  - changeSet:
      id: "20261119-102-search-name-range-2"
      author: "platform"
      changes:
        - sql:
            sql: |
              UPDATE customer
              SET search_name = LOWER(TRIM(full_name))
              WHERE id >= 1001 AND id < 2001
                AND search_name IS NULL;
~~~

This SQL depends on string functions and syntax of the **target DBMS**; test on your exact runtime. These ranges are illustrative and do not cover rows outside IDs 1–2000.

Because the two changesets have distinct identities and histories, on a DBMS supporting transactions as expected, a failure in the second changeset does not erase the first changeset's success. Still, if both are eligible in **one update run**, Liquibase runs them back-to-back without pausing or throttling. At millions of IDs, static per-range changesets are far harder to manage than a checkpointed batch job.

Static changesets like these must stay immutable once deployed: editing the WHERE range in an executed changeset causes **checksum** errors.

## 10. Full Scenario: Expand → Maintain New Data → Backfill → Contract

Suppose table **customer** has **id** and **full_name** already populated validly. The system wants to add **search_name** for search, and once migration finishes, search_name becomes required.

### Step A — Expand Schema with Liquibase

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001-customer-search-name-expand"
      author: "platform"
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: search_name
                  type: VARCHAR(200)
~~~

Keep the new column nullable so older app instances keep working during transition. Never add NOT NULL immediately while legacy rows remain un-backfilled.

### Step B — Deploy Compatible Writers

The new application computes search_name whenever creating or modifying full_name. If using dual-write, ensure both writes share consistent transaction semantics. During rolling deployments, legacy instances may still insert rows lacking search_name; plan for the overlap window rather than running backfill once and assuming you're done.

### Step C — Run the Batch Job

The job uses primary keys, high-water marks, and checkpoints as in Sections 3–7. Update only missing or invalid rows per confirmed criteria. Monitor remaining missing counts, retry failed batches, and throttle based on live conditions.

When the job runs outside Liquibase, never record a "backfill complete" changeset merely because the job was **triggered**. Distinguish **job scheduled**, **job running**, **job finished without error**, and **data verified**. Only the final state backed by data proof unlocks the contract step.

### Step D — Verify Data Before Constraints

Minimum check:

~~~sql
SELECT COUNT(*) AS missing_search_name
FROM customer
WHERE search_name IS NULL;
~~~

If search_name must match the normalization function on full_name, on **PostgreSQL** you can also check:

~~~sql
SELECT COUNT(*) AS mismatched_search_name
FROM customer
WHERE search_name IS DISTINCT FROM LOWER(BTRIM(full_name));
~~~

**IS DISTINCT FROM** is PostgreSQL's NULL-safe inequality operator; on other DBMSs, choose equivalent syntax. Verification queries on huge tables can be costly; measure impact and run at appropriate times. If mismatches appear, diagnose the cause: anomalous data, writer races, formula bugs, or missed batches.

Some differences may be intentional per business rules. If search_name uses a complex normalization algorithm, the verification query must apply the **exact agreed rules**, rather than flagging valid rows via an oversimplified expression.

### Step E — Contract with Liquibase, Only Once Data Is Ready

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-002-customer-search-name-not-null"
      author: "platform"
      preConditions:
        - onFail: HALT
        - sqlCheck:
            expectedResult: "0"
            sql: SELECT COUNT(*) FROM customer WHERE search_name IS NULL
      changes:
        - addNotNullConstraint:
            tableName: customer
            columnName: search_name
            columnDataType: VARCHAR(200)
      rollback:
        - dropNotNullConstraint:
            tableName: customer
            columnName: search_name
            columnDataType: VARCHAR(200)
~~~

The precondition lets Liquibase **halt** if any NULL row remains, preventing recording success before data complies. Still, keep in mind:

- **`COUNT(*)` can be expensive** on large tables; account for runtime and load.
- Preconditions do not permanently lock out writers. An older writer could insert NULL between the check and the ALTER; coordinate app rollouts and race conditions.
- NOT NULL guarantees non-nullability, **not** that search_name matches full_name. Enforce and verify semantic consistency separately.
- Rolling back NOT NULL **does not undo the backfill**, nor does it restore legacy row state.

### Step F — Clean Up Transition Phase

Once schema and application are stable, remove legacy compatibility logic, fallback columns, or obsolete jobs in a separate release. Never bundle breaking cleanup with the initial expand step.

## 11. Why Is Idempotency Needed on Retries?

In operations, a batch outcome can fail or become ambiguous from the worker's viewpoint:

- The database committed, yet the network dropped before the client got the response.
- The worker crashed after commit, before saving progress in an external store.
- The process was restarted by an orchestrator.
- An operator manually re-runs an ID range to repair an error.

If an update looks like:

~~~sql
UPDATE customer
SET backfill_counter = backfill_counter + 1
WHERE id BETWEEN :start_id AND :end_id;
~~~

then a retry **increments twice**: not idempotent. Conversely, setting a deterministic value:

~~~sql
UPDATE customer
SET search_name = LOWER(TRIM(full_name))
WHERE id BETWEEN :start_id AND :end_id
  AND search_name IS NULL;
~~~

means retrying already-populated rows is a no-op. However, if a revised formula must fix flawed non-NULL values, IS NULL is insufficient; version the formula and run a compensating migration.

A practical idempotency checklist:

- Are the input columns used to compute the output stable during the processing window?
- If the same batch runs twice, is the final state identical to running once?
- Are there external side effects such as sending emails, billing, or publishing events?
- If a batch commits partially (depending on transaction boundaries), can you identify the slice needing retry?
- Are there valid NULLs or user-edited values that the job must never overwrite?

**Not every backfill should rewrite every row on every run.** Identify rows genuinely needing updates with a verifiable transformation, rather than assuming "re-running everything is fine."

## 12. Bounding Transactions, Locks, and Availability

By default, Liquibase tries to run each changeset inside a transaction when supported by the DBMS, though DDL transactionality varies by engine. For **batch DML jobs**, explicit commit boundaries are a primary design element.

### Short Transactions

Short batches minimize row-lock hold times and create frequent recovery points. Conversely, batches that are too small inflate commit overhead, connection round-trips, and checkpoint writes. Pick a balanced size via measurement, not guesswork.

### Avoid Unnecessary Lock Contention

With multiple workers, assign non-overlapping ID ranges. Transactions touching overlapping rows in different orders cause deadlocks. On deadlocks or timeouts, retry batches with bounded backoff, log root causes, and never spin in an infinite silent loop.

### Throttling

Reduce batch size, insert pauses between batches, lower worker concurrency, or pause completely when:

- Application p95/p99 latency spikes sharply;
- CPU, I/O, or lock waits exceed operational thresholds;
- WAL/redo logs or disk usage grow too fast;
- Replica lag climbs;
- Scheduled maintenance, backups, or other migrations are starting.

Thresholds must reflect live telemetry. A job reporting **100% CPU utilization** does not mean the backfill is safe for a production service under load.

### Indexes and Scan Ranges

Keyset scans over an **indexed primary key** outperform large OFFSET scans. Yet predicates like **search_name IS NULL** may lack a supporting index; building a temporary index specifically for backfilling carries its own build, storage, and write overhead. Inspect execution plans before adding temporary indexes, and weigh total cost before creating a large index for a short job.

## 13. Tracking Progress: Rows Scanned Is Not Rows Updated

A batch of 2,000 IDs might update only 300 rows because 1,700 already have search_name. Distinguish:

| Metric | Meaning |
|---|---|
| **rows_scanned** | Rows/keys inspected in the batch range |
| **rows_updated** | Rows actually modified in the batch |
| **last_processed_id** | Highest key processed and committed |
| **high_water_id** | Upper bound of the initial scan |
| **remaining_missing** | Rows still lacking values per business rules |
| **remaining_invalid** | Rows holding wrong/inconsistent values, not necessarily NULL |
| **batch_latency** | Execution and commit time per batch |
| **retry_count** | Number of retries required |
| **replica_lag / lock_wait** | Signals of database and application impact |

Never compute percent progress as **last_processed_id / MAX(id)** when IDs have large gaps or skew and report it as exact rows processed. It can estimate cursor position, yet completion must be judged by data conditions.

Example SQL checking remaining missing rows:

~~~sql
SELECT COUNT(*) AS remaining
FROM customer
WHERE search_name IS NULL;
~~~

When reporting "done," include proof of **remaining = 0** or the equivalent business acceptance query. Under continuous writes, a point-in-time count does not replace preventing new bad rows afterward.

## 14. Common Failures and Recovery

| Scenario | Typical Cause | Resolution |
|---|---|---|
| Backfill runs slowly, app degrades | Batches too large, lock/I/O/log pressure | Shrink batch size/concurrency, pause, and re-measure |
| Cursor hits high-water mark yet NULLs remain | Legacy writers, late commits, skipped keys | Run verified sweep, fix writers, hold off on contract |
| Worker crashes mid-batch | Process or connection failure | Resume from committed checkpoint relying on idempotency |
| DB committed yet external checkpoint missed | Two systems lack a shared transaction | Retry safely; avoid assuming exactly-once |
| Some rows processed twice | Overlapping worker claims or retries | Partition/claim cleanly and make updates idempotent |
| Non-NULL rows violate formula | Update only filtered IS NULL | Add mismatch checks and a dedicated corrective migration |
| OFFSET-based UPDATE misses rows | Data shifts while paginating | Switch to keyset/checkpointing and re-scan |
| CI/CD runs NOT NULL before job finishes | Missing pause/completion gate | Separate releases, use HALT preconditions, gate on data proof |
| Backfilled data cannot roll back cleanly | Lossy transform without snapshot | Prefer roll-forward fix or restore from trusted source |
| Edited old changeset to expand ID range | Alters checksum/history | Leave executed changesets intact; add a new migration step |
| Put each batch as SQL inside one giant changeset | Still one giant transaction when DBMS wraps it | Create real transaction boundaries or move to a batch job |
| Missing supporting index | Range lookups or full scans are costly | Inspect execution plans and weigh net benefit of an index |

Avoid **marking a job successful merely because the pipeline exited without error** while rows remain unprocessed or miscalculated. Backfill outcomes require independent verification.

## 15. Verification with Liquibase and Deployment Pipelines

For the Liquibase-managed steps, common commands are:

~~~bash
liquibase --version
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

**validate** checks changelog structure within engine capabilities; **status --verbose** lists pending changesets; **update-sql** prints planned SQL. Always point commands at the right changelog, URL, and environment properties. Passing validate or update-sql **does not prove** large updates will run fast or external jobs finished.

After verification, a pipeline might orchestrate:

~~~text
Release A:
    liquibase update  # expand schema
    deploy application that maintains new values

Backfill phase:
    start/resume batch worker
    monitor progress and database load
    verify all required rows and invariants

Release B:
    require verified backfill evidence
    liquibase update  # contract changesets
    verify schema and application behavior
~~~

This is an **orchestration diagram**, not a copy-paste script. Separate the two update runs via artifact configuration, release stages, or explicit filters. If both expand and contract changesets qualify in a single update pass, Liquibase executes them sequentially. Test exact context/label filters and changeset history used by your pipeline; missing filters can unintentionally widen scope.

In Spring Boot, Liquibase can run at application startup. Huge changesets prolong startup or fail under live load; consider a **dedicated migration job** or explicit release coordination. Liquibase locks its own migration process, but it neither throttles long backfills nor replaces application write consistency.

## 16. Correctness and Rollback Capabilities

Backfilling is usually a **data transformation** that may lack a safe inverse. Computing search_name from full_name can be recomputed if full_name stays intact. However, if a migration overwrites or drops legacy data, rolling back the schema alone will not restore original values.

Separate three questions:

1. **Schema rollback**: can NOT NULL or the new column be dropped without losing newly written data?
2. **Data rollback**: can original values be restored accurately from a snapshot or authoritative source?
3. **Application rollback**: can the older app version interpret data written by the newer version?

When safe reversal is impossible, **roll-forward** with a corrective migration is often better. Test every recovery path on representative data before releasing.

In audited systems, log per-batch counts, ID ranges, timestamps, transformation formulas, and job versions—while keeping unnecessary sensitive data out of logs.

Liquibase itself records changeset execution in DATABASECHANGELOG, yet **does not automatically track row counts and checkpoints of external workers**. Maintain job history independently and link it to commits/releases for traceability.

## 17. Hands-On Lab: Simulating a Safe Backfill

**Problem:** A database has a customer table with a few million rows where full_name is populated; search_name was just added and is mostly NULL. Every customer must receive an accurate search_name, followed by a NOT NULL constraint.

### Step 1 — Estimate Volume and Risk

- Count total rows and rows with NULL search_name.
- Inspect primary key, data types, and execution plans for ID-range queries.
- Identify all write paths and any triggers/indexes affected.
- Pick an initial batch size via empirical testing, not theoretical row counts.

### Step 2 — Write Expand Schema Change

Use **addColumn** to add nullable search_name with a stable changeset ID, testing upgrades against a populated database. Never edit released changesets when moving to the contract step.

### Step 3 — Build a Checkpointed Worker

- Persist high-water mark and durable cursor.
- Fetch keys using **id > last_id**, ORDER BY id, LIMIT N.
- UPDATE only rows genuinely needing backfill.
- Commit data and checkpoint consistently.
- Configure retries, pauses, and transaction-latency monitoring.

### Step 4 — Inject Intentional Failures

- Kill the worker mid-batch and verify restart loses or corrupts nothing.
- Simulate a connection drop right after commit to verify idempotent retries.
- Run concurrent app writes to catch missing or stale new rows.
- If testing multiple workers, confirm no duplicate claims or skipped locked rows.

### Step 5 — Final Verification

- Count remaining NULLs.
- Validate the formula against live data, including non-NULL incorrect rows.
- Inspect checkpoints and job metadata: scan coverage, batch count, unresolved errors.
- Run a sweep pass if needed and re-verify.

### Step 6 — Contract Schema

Only after proof is collected and writers are compatible, run **addNotNullConstraint** with preconditions. Verify the schema post-update and test a violating INSERT/UPDATE in the test DB to confirm enforcement.

### Step 7 — Recovery

Test rolling back the schema constraint on the test DB and explain why rollback does not automatically restore old data. If the job used a flawed formula, propose a new versioned changeset/job fix rather than editing deployed changeset history.

## 18. Pre-Run Review Checklist for Large Tables

Before merging or starting a backfill job, reviewers should be able to answer:

- Are row counts, table size, update ratio, and locking risks known?
- Are source columns, transformation formula, and edge cases defined?
- Are concurrent INSERT/UPDATE paths maintaining the new column?
- Is a stable indexed key/cursor chosen, avoiding large OFFSETs?
- Are high-water mark and sweep passes designed for late-arriving rows?
- Does each batch have its own transaction with consistent commit and checkpointing?
- Are retries idempotent without double-incrementing counters or duplicating side effects?
- With multiple workers, is claiming non-overlapping and non-skipping?
- Have batch size, transaction duration, lock waits, WAL/logs, replica lag, and throttling been measured/planned?
- Is Liquibase changeset history cleanly separated from data-job checkpoints?
- Is there independent verification for **remaining_missing** and **remaining_invalid**?
- Does the pipeline enforce real gates between expand, backfill, and contract?
- Does the contract step use a **HALT** precondition if data is not ready?
- Was it tested on a populated database with history, not just an empty DB?
- Are rollback/roll-forward plans ready across schema, data, and app versions?
- Are executed changesets kept intact without tampering with checksums to hide errors?

**Conclusion:** on large tables, backfilling must be treated as a **long-running stateful workflow**, not a single UPDATE in a changelog. Chunking by stable keys, short transactions, durable checkpoints, idempotent retries, telemetry-driven throttling, and final data verification are the core pillars. Let Liquibase manage schema milestones, contract gates, and changeset history while batch jobs handle heavy data volume when needed. This coordination lets migrations resume after failures, protects live system availability, and keeps deployments safe across Spring Boot, CI/CD, and multiple environments.
