# Lock Contention in Large Jobs: Identifying and Optimizing JobRepository

A Spring Batch job can read and write business data very quickly yet **slow down on metadata updates**. When many chunks, steps, partitions, or launchers access a JDBC `JobRepository` simultaneously, transactions can contend for locks on `BATCH_*` tables; some must wait, time out, or get rolled back by the database. Adding more workers in that situation sometimes makes total job duration **longer**.

This lesson belongs to the **JobRepository** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. It focuses on *lock contention in large jobs*: distinguishing metadata locks from business-table locks, pinpointing blocking transactions and SQL statements, understanding the impact of chunk size, parallelism, and partitioning, measuring on a real database, and choosing contention-reduction fixes **without breaking checkpoints or restarts**.

After this lesson, you should be able to answer: *"Is the job slow because the pool is out of connections, the database is waiting on locks, optimistic locking is colliding, or the business writer is contending?"* and *"Which change reduces contention, backed by what evidence?"* Crucially, never "fix" the problem by disabling metadata updates or manually altering repository table statuses.

## 1. What is lock contention?

**Lock contention** happens when multiple transactions need incompatible locks on the same resource, forcing one or more transactions to wait. In a database, that resource can be a row, index/key, table, range, or another internal structure. Lock contention is **not synonymous with deadlock**:

| Phenomenon | How to recognize | Meaning |
| --- | --- | --- |
| Lock wait | Transaction waits for another to release a lock | Can still succeed if the holder commits promptly |
| Lock timeout | Lock wait exceeds policy threshold | One operation errors; does not prove a wait cycle |
| Deadlock | Multiple transactions wait on each other in a cycle | Database usually aborts a victim to break the cycle |
| Serialization failure | Database cannot commit under required isolation | May require retrying the whole transaction; not necessarily a deadlock |
| Optimistic locking conflict | Metadata row `VERSION` changed before update | Version check detected concurrent modification; not always caused by lock waits |

For example, two partitions writing concurrently to a business summary table can contend for locks in the **target database**. Meanwhile, two threads updating the same `StepExecution` can collide in **JobRepository**. These two sources of contention require different remedies.

## 2. When does JobRepository write metadata?

With a JDBC repository, Spring Batch uses the metadata tables as follows:

| Table | Stored information | Typical access points |
| --- | --- | --- |
| `BATCH_JOB_INSTANCE` | Logical JobInstance by job name and identifying parameters | Create/look up instance on launch/restart |
| `BATCH_JOB_EXECUTION` | Status of one job run | Launch, status transitions, completion |
| `BATCH_JOB_EXECUTION_PARAMS` | JobParameters of an execution | Create/look up execution |
| `BATCH_STEP_EXECUTION` | Step status, counters, version, and timestamps | Step creation, commit/checkpoint, completion |
| `BATCH_JOB_EXECUTION_CONTEXT` | Job-level checkpoint state | Save/read context |
| `BATCH_STEP_EXECUTION_CONTEXT` | Step-level checkpoint state | Periodically updated at appropriate boundaries |

The number of transactions and SQL statements **does not map strictly one-to-one** with chunk counts across all configurations: it depends on step type, transaction manager, reader, `ExecutionContext`, listeners, and infrastructure wiring.

In typical chunk-oriented steps, `StepExecution` and context updates align with commit boundaries. Thus, **small chunk sizes can generate more metadata writes**, while many concurrent steps/partitions create many simultaneous repository access points.

However, **not every commit contends on the same row**. Each partition has its own `StepExecution`; they can update different rows even in the same table, whereas other patterns concentrate updates onto a single execution. Measure first before labeling `BATCH_STEP_EXECUTION` a "hot row."

## 3. Two kinds of contention that must be separated

In a large data job, bottlenecks can occur on two distinct paths:

```mermaid
flowchart LR
    JOB["Job / Step / Partitions"] --> META["JDBC JobRepository"]
    META --> BATCH[("Metadata DB: BATCH_*")]
    JOB --> RW["ItemReader / Processor / Writer"]
    RW --> DATA[("Business DB / API")]
    BATCH --> MS["Metadata lock waits / connection pool"]
    DATA --> DS["Business key locks / API throttling"]
```

| Question | Metadata contention | Business-data contention |
| --- | --- | --- |
| Where is the blocked query? | `BATCH_*` or metadata schema | Order tables, balances, reports, downstream targets |
| Who holds the lock? | Launcher/step/repository metadata transaction | Writer/reader, online traffic, or another worker |
| What breaks if the update fails? | Status, counters, or checkpoint may lag | Business write/side effect may roll back or become ambiguous |
| Key optimizations | Metadata transactions, update rate, sizing, concurrency | SQL/indexes, business keys, isolation, chunk size, lock ordering |
| Can lowering create isolation fix it? | Only if contention is confirmed at `create*` | Usually **no** |

Both can also happen together when the repository and writer share **the same database/pool**. In that case, inspect **actual SQL, DB sessions, and transaction boundaries**, not merely the exception class name in the stack trace.

## 4. Why do more workers increase contention risk?

Adding workers can increase three quantities:

1. **Concurrent active transactions**, across threads, steps, and partitions.
2. **Commit/checkpoint frequency**, if aggregate item throughput rises.
3. **Concurrent database connections and SQL queries** hitting JobRepository, sources, and targets.

Meanwhile, DB CPU, I/O, WAL/redo logs, connection limits, and lock-processing capacity do not automatically scale with the number of JVMs.

```mermaid
flowchart TD
    A["Add workers/partitions"] --> B["More active StepExecutions/chunks"]
    B --> C["Higher commits + metadata updates/s"]
    C --> D{"Metadata DB still has headroom?"}
    D -->|"Yes"| E["Throughput can increase"]
    D -->|"No"| F["Lock waits / pool waits / I/O saturation"]
    F --> G["Longer transactions, more retries/rollbacks"]
    G --> H["Committed throughput can drop"]
```

A simple planning relation:

\[
\text{metadata write demand}\ \propto\
\text{active steps}\times\text{checkpoint rate per step}
\]

This is a **qualitative relationship**, not a formula for exact SQL counts. Listeners and repository implementations can issue additional statements.

**Increasing concurrency helps only when added useful capacity outweighs contention overhead.** If JobRepository is already saturated, adding workers can reduce *committed items per second* even while every thread looks busy.

## 5. "Hot row" in metadata: understanding StepExecution properly

A `StepExecution` stores `readCount`, `writeCount`, `commitCount`, `rollbackCount`, `VERSION`, and other state. When multiple threads update **the same StepExecution record** with inconsistent versions or timing, you can see:

- Row lock waits while another transaction updates the row.
- `OptimisticLockingFailureException` when updating against an older `VERSION`.
- Counters that diverge from operator expectations if custom code mutates state unsynchronized.
- Higher commit latency when a transaction holds the lock too long.

A pattern requiring extra care is a **multi-threaded step**: multiple chunks can run concurrently inside the same logical step. Spring Batch manages metadata internally, but **custom beans and listeners must not arbitrarily mutate the same `StepExecution` or `ExecutionContext` across threads**.

In **partitioning**, each partition normally gets its own StepExecution:

```text
managerStep
  managerStep:partition0  -> StepExecution ID 901
  managerStep:partition1  -> StepExecution ID 902
  managerStep:partition2  -> StepExecution ID 903
  managerStep:partition3  -> StepExecution ID 904
```

This separates metadata by unit of work. Still, a huge partition count increases total rows, metadata operations, transaction/connection demand, and aggregation work; **you cannot assume partitioning is always immune to metadata lock contention**.

## 6. Lock waits, deadlocks, and optimistic locking are not the same error

| Signal | Typical PostgreSQL/JDBC/Spring symptom | Investigation path |
| --- | --- | --- |
| Deadlock | PostgreSQL SQLSTATE `40P01`, `DeadlockLoserDataAccessException` or equivalent translated exception | Read deadlock graph/server logs; check lock ordering |
| Serialization failure | PostgreSQL SQLSTATE `40001` | Inspect isolation/transactions and retry the full transaction cleanly |
| Lock not available | PostgreSQL `55P03` (e.g., `NOWAIT`/lock timeout depending on context) | Identify lock-holding transaction and deadline |
| Statement canceled | PostgreSQL `57014`, possibly statement timeout/cancel | Do not assume deadlock without reading the cause |
| Optimistic lock conflict | `OptimisticLockingFailureException` tied to metadata `VERSION` | Identify who updated the same execution/version |
| Unable to acquire connection | Hikari connection acquisition timeout, DataSource connection error | Check `active/pending/max` and DB connection budget |

Exact Java exception classes depend on Spring Framework, JDBC driver, ORM, and exception translators. **Never retry every `DataAccessException` as if it were a deadlock.** A unique-constraint violation or configuration bug will not heal after waiting a few hundred milliseconds.

An `OptimisticLockingFailureException` **may involve negligible lock waiting**: another transaction already committed a newer version before our update ran. Conversely, a transaction can wait on a lock and still succeed afterward. Both phenomena require distinct metrics and actions.

## 7. Transaction isolation on create* does not govern all locks

In Spring Batch 5.x JDBC `JobRepository`, the **create** metadata methods are typically configured with `isolationLevelForCreate`, commonly defaulting to `SERIALIZABLE`. The main goal is protecting two launchers from concurrently creating a `JobInstance` for the same identifying `JobParameters`.

However:

- `createJobExecution(...)` is not every `updateStepExecution(...)`.
- The isolation level of the metadata creation transaction **does not apply** to business writer transactions.
- Lowering create isolation is **not a default fix** for lock waits while thousands of chunks update `StepExecution`.
- `SERIALIZABLE` does not mean errors never occur; the database can abort a transaction to preserve serializability.

If logs show errors right when multiple schedulers launch jobs simultaneously, investigate **duplicate triggers**, identifying JobParameters, create transactions, and schema unique constraints. If errors occur continuously during chunk processing, analyze the metadata update path or business database.

**Never replace `SERIALIZABLE` with `READ_UNCOMMITTED` just to reduce locking.** Choose isolation based on repository semantics, DB vendor behavior, and concurrent-launch integration tests.

## 8. Commit cadence and metadata write volume

Suppose `N` items are processed with chunk size `C`; the ideal chunk count is roughly:

\[
M_{\mathrm{chunk}}=
\left\lceil\frac{N}{C}\right\rceil
\]

Example with **6,000,000 items**:

| Chunk size | Approx. chunks | Potential impact |
| ---: | ---: | --- |
| 20 | 300,000 | Heavy transaction/checkpoint and metadata overhead |
| 100 | 60,000 | Fewer updates compared to chunk size 20 |
| 500 | 12,000 | Fewer commits, longer transactions |
| 2,000 | 3,000 | Lighter metadata load, but higher rollback/lock duration, memory, and restart replay |

Assuming metadata operations per chunk stay roughly constant, moving from `C=20` to `C=500` can cut **checkpoint cycles by roughly 25x**. Do not conclude that **job duration drops 25x**, because business read/write cost, locks, source/target I/O, and tail latency can still dominate.

**Trade-off:** Large chunks hold business transaction locks longer and force rollbacks to redo more items. Raising chunk size to cut repository writes can make business DB deadlocks **increase**. Tune by measuring both sides.

### With remote chunking

The manager creates `ChunkRequest` payloads from read items and aggregates replies; request/chunk counts also depend on chunk size. Workers may not have individual `StepExecution` records per request. **Do not equate broker message counts with metadata rows to create.**

### With remote partitioning

Each partition usually has its own `StepExecution` and executes multiple chunks; increasing partitions raises the number of tracked steps, while shrinking chunk size raises commit/update frequency inside each partition.

## 9. Concurrency: gridSize is not the number of running threads

In partitioning, `gridSize` is passed to `Partitioner.partition(gridSize)` as a hint for splitting data. **How many partitions are created** depends on the partitioner implementation; **how many run concurrently** depends on the local executor or available remote workers.

Example:

- `gridSize=32`; the partitioner creates 32 partitions.
- Local `ThreadPoolTaskExecutor` caps worker threads at 8.
- At any instant, at most 8 partitions execute concurrently, even though metadata holds 32 partition StepExecutions.

In remote partitioning, 32 partitions may be distributed across varying numbers of worker JVMs and thread pools. Each JVM owns its own metadata pool, and total connections must be budgeted cluster-wide.

If each partition holds few items yet gets its own `StepExecution`, an excessive partition count adds creation and aggregation overhead. If partitions are too large and skewed, one slow partition dictates total completion time. **Balance data distribution, unit count, and repository capacity**, rather than setting `gridSize` blindly from CPU cores.

## 10. Spring Batch 5.x example: chunk step and local partition manager

Core chunk-oriented step configuration:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step orderWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager businessTxManager,
        ItemReader<OrderInput> reader,
        ItemProcessor<OrderInput, OrderOutput> processor,
        ItemWriter<OrderOutput> writer) {

    return new StepBuilder("orderWorkerStep", jobRepository)
            .<OrderInput, OrderOutput>chunk(200, businessTxManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
}
```

Here the commit interval is **200**, though that alone does not dictate that JobRepository holds one connection per 200 items. That depends on transaction scopes, the repository transaction manager, and the reader/processor/writer.

Local partitioning for the same worker step with a bounded thread pool:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;

@Bean
public Step orderPartitionManager(
        JobRepository repository,
        Partitioner orderPartitioner,
        @Qualifier("orderWorkerStep") Step orderWorkerStep,
        @Qualifier("partitionExecutor") TaskExecutor executor) {

    return new StepBuilder("orderPartitionManager", repository)
            .partitioner("orderWorkerStep", orderPartitioner)
            .step(orderWorkerStep)
            .gridSize(16)
            .taskExecutor(executor)
            .build();
}
```

You can use a **bounded** `ThreadPoolTaskExecutor`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.core.task.TaskExecutor;

@Bean(name = "partitionExecutor")
public TaskExecutor partitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(8);
    executor.setQueueCapacity(16);
    executor.setThreadNamePrefix("partition-");
    executor.initialize();
    return executor;
}
```

These Java snippets show **core configuration**; a full application must define `OrderInput`/`OrderOutput`, `Partitioner`, step-scoped readers, DataSources/TMs, Job, and dependencies. A sound partitioner assigns non-overlapping contexts by range, file, or tenant; if the reader holds state, annotate it `@StepScope` so each `StepExecution` gets its own instance.

**Why is this example helpful for lock contention?** It lets you vary **one variable**—pool concurrency (4/8)—without spawning unbounded workers. Start benchmarking with a small thread count and scale up gradually while measuring the metadata DB before expanding further.

## 11. Separating metadata contention from connection pool exhaustion

A commonly misdiagnosed sequence:

```text
JobRepository.update(stepExecution)
    -> borrow connection from pool
    -> UPDATE BATCH_STEP_EXECUTION
    -> wait for another transaction to release lock
    -> commit / timeout
```

When each transaction holds a connection while waiting on a lock, **active** connections climb and **pending** threads follow. Operators see Hikari pool timeouts, yet the root trigger is **a blocked SQL/transaction**, not simply an undersized pool.

| Metric | Pool too small while DB has headroom | Metadata DB blocked by locks / slow SQL |
| --- | --- | --- |
| Hikari `active` near `max` | Possible | Possible |
| Hikari `pending` rising | Possible | Possible |
| Acquisition latency rising | Possible | Possible |
| Connection usage/hold time rising | Not necessarily | Usually yes |
| DB lock waits, blocked sessions | Usually low | Can rise sharply |
| DB CPU/IO/transaction latency | Usually has headroom | Can be high |
| Does enlarging the pool help? | Possible if DB can handle it | Likely no; may make it worse |

Do not adjust `maximumPoolSize` before answering **"what are connections held waiting for?"** If many sessions sit `idle in transaction`, check transaction/listener code and lock lifetimes. If `UPDATE BATCH_*` statements are waiting, identify the **blocking PID** and the blocker's query.

## 12. PostgreSQL: identifying blocking sessions

If JobRepository runs on PostgreSQL, start with `pg_stat_activity` and `pg_blocking_pids(...)`.

```sql
SELECT
    a.pid AS blocked_pid,
    a.application_name AS blocked_app,
    a.state AS blocked_state,
    a.wait_event_type,
    a.wait_event,
    a.query_start AS blocked_since,
    pg_blocking_pids(a.pid) AS blocking_pids,
    LEFT(a.query, 180) AS blocked_query
FROM pg_stat_activity AS a
WHERE cardinality(pg_blocking_pids(a.pid)) > 0
ORDER BY a.query_start;
```

This query gives a **snapshot of currently blocked sessions**. Once the DB rolls back a deadlock victim, the cycle disappears; inspect server logs for historical deadlocks.

To inspect what the blocker is doing:

```sql
SELECT
    blocked.pid AS blocked_pid,
    blocked.application_name AS blocked_app,
    blocker.pid AS blocker_pid,
    blocker.application_name AS blocker_app,
    blocker.state AS blocker_state,
    blocker.xact_start AS blocker_transaction_started,
    NOW() - blocker.xact_start AS blocker_transaction_age,
    LEFT(blocked.query, 160) AS blocked_query,
    LEFT(blocker.query, 160) AS blocker_query
FROM pg_stat_activity AS blocked
CROSS JOIN LATERAL unnest(pg_blocking_pids(blocked.pid))
    AS waiting(blocker_pid)
JOIN pg_stat_activity AS blocker
    ON blocker.pid = waiting.blocker_pid
ORDER BY blocker.xact_start NULLS LAST;
```

Check:

- Is `blocked.query` an `UPDATE BATCH_STEP_EXECUTION` or a business table?
- Is `blocker.query` a metadata SQL statement, a locking `SELECT`, or a business query?
- Is the blocker actively running or **idle in transaction**?
- How long has the blocker transaction held locks, and which code path opened it?
- Do both sessions belong to the same service or to another application/dashboard?

**Do not immediately terminate PIDs in production.** Killing a transaction can roll back a chain of changes, mark a step `FAILED`, or trigger worker retries. Coordinate with the DBA and follow a runbook if intervention is truly necessary.

**Security:** `query` text can include sensitive values. Restrict viewing privileges, mask parameters, and enforce log retention when exporting diagnostics.

## 13. PostgreSQL: counting deadlocks and checking transaction health

Inspect database-level counters:

```sql
SELECT
    datname,
    xact_commit,
    xact_rollback,
    deadlocks,
    temp_files,
    blks_read,
    blks_hit,
    stats_reset
FROM pg_stat_database
WHERE datname = current_database();
```

`deadlocks` counts all deadlocks detected in the database since `stats_reset`, **not just Spring Batch deadlocks**. Nor does it reveal which transaction became the victim or which table contended. Correlate with logs containing SQLSTATEs and job traces.

Find sessions with long-running transactions:

```sql
SELECT
    pid,
    application_name,
    state,
    NOW() - xact_start AS transaction_age,
    wait_event_type,
    wait_event,
    LEFT(query, 160) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start;
```

When multiple transactions hold locks too long, inspect SQL execution plans, triggers/indexes, transaction scopes, and listeners performing external I/O. Never raise lock or statement timeouts indefinitely just to mask the symptom.

Enabling `log_lock_waits` and error logging per DBA guidelines can pinpoint long lock waits. Avoid overly verbose logging under peak load where log volume adds DB/I/O strain.

## 14. Analyzing metadata table locks without corrupting data

You can aggregate lock modes on `BATCH_*` relations for orientation—e.g., on PostgreSQL:

```sql
SELECT
    c.relname AS relation_name,
    l.mode AS lock_mode,
    l.granted,
    COUNT(*) AS lock_count
FROM pg_locks AS l
JOIN pg_class AS c
  ON c.oid = l.relation
WHERE c.relname LIKE 'batch_%'
GROUP BY c.relname, l.mode, l.granted
ORDER BY lock_count DESC;
```

**Query limitation:** Relation-level lock modes do not prove row-level conflicts; in PostgreSQL, row locks normally do not appear as one entry per row in `pg_locks`. Relation names may also be uppercase or in another schema/prefix, so `batch_%` only matches lowercase names in the expected convention.

If `pg_stat_statements` is installed and accessible, it measures frequency and total execution time of metadata queries. Never use this extension as an excuse to tweak production database settings without operational approval.

### Do not run arbitrary SELECT FOR UPDATE to "verify locks"

Running `SELECT ... FOR UPDATE` on `BATCH_STEP_EXECUTION` **creates contention itself**, especially inside a long transaction. Prefer read-only database monitoring views and logs rather than taking fresh locks on metadata rows actively used by running jobs.

### Never edit BATCH_* directly

Metadata tables have their own `VERSION` and Spring Batch lifecycle rules. Never run `UPDATE BATCH_STEP_EXECUTION SET VERSION=...` or alter `STATUS` to clear optimistic locking errors. Doing so can break restarts and let two workers execute the same logical step concurrently.

## 15. Distinguishing launch contention from chunk-execution contention

Two distinct phases exist:

| Phase | Metadata typically accessed | Contention pattern to watch |
| --- | --- | --- |
| Multiple schedulers launch concurrently | `JOB_INSTANCE`, `JOB_EXECUTION`, parameters | Check/create race on same identifying params, unique constraints, `SERIALIZABLE` conflicts |
| Many steps/partitions initialize | `STEP_EXECUTION`, context | Burst inserts/updates, connection demand |
| Thousands of chunks committing | `STEP_EXECUTION` counters/version, context | Update/checkpoint rate, SQL latency, transaction overlap |
| Manager aggregates partitions/steps | `StepExecution` status/exit code | Aggregation delay, heavy metadata reads/updates |
| Restart after failure | `JobExecution`/`StepExecution`/context reads and creates | Incomplete status, stale execution, collision with lingering worker |
| Dashboard polling | `JobExplorer` and metadata queries | Read load, connection/CPU/I/O pressure |

**When errors appear only at launch**, do not shrink chunk size or add partitions to "reduce locks." **When errors appear only during chunk commits**, lowering `isolationLevelForCreate` is usually irrelevant.

Rule: record the exact method call/SQL operation and timing of the incident before deciding which parameter may be changed.

## 16. Anti-patterns that stretch metadata transactions unnecessarily

Common mistakes to audit in scaled Spring Batch code:

- Calling remote HTTP/APIs **inside** a transaction holding a connection without a tight deadline.
- Listeners executing heavy SQL or I/O right at commit checkpoints.
- Accidentally mixing the metadata transaction manager with the business transaction manager.
- Wrapping `JobLauncher.run(...)` in a long-running outer `@Transactional`.
- Custom DAOs issuing `SELECT ... FOR UPDATE` against `BATCH_*` tables.
- Multiple threads mutating a shared `ExecutionContext` or the same `StepExecution` without clear design.
- Increasing `gridSize` to tens of thousands of tiny partitions without benchmarking the repository.
- Dashboards polling `JobRepository` too frequently or running full scans across massive history.

Conceptual anti-pattern example:

```java
// ANTI-PATTERN: slow network call inside an outer business transaction.
@Transactional
public void updateOrderAndNotify(long id) {
    orderDao.markPending(id);
    remoteNotificationClient.send(id); // Can take several seconds.
    orderDao.markComplete(id);
}
```

When a transaction holds DB connections and locks from the first update to the last, slow networks stretch lock lifetimes. While this is primarily **business DB contention**, if both share a pool/DB it also starves the metadata repository.

Fixes must preserve **business invariants**—for example using a transactional outbox, separating network calls, and building an idempotent workflow—rather than blindly removing `@Transactional` without checking consistency.

## 17. Choosing remedies based on evidence

| Evidence | Remedies to evaluate | Do not do immediately |
| --- | --- | --- |
| Contention creating job with same identity | Scheduler dedup, unique constraints, test create isolation | Bump `run.id` to bypass already-running |
| `UPDATE BATCH_STEP_EXECUTION` waiting on locks | Find blocker/transaction duration, remove competing custom updates, measure commit rate | Disable context saving or edit `VERSION` |
| Each chunk commit spends significant metadata time | Benchmark reasonable chunk sizes, trim excess listeners/polling | Set huge chunk sizes ignoring rollback cost |
| Many tiny partitions where overhead exceeds work | Make work slices larger, cap active partitions | Raise `gridSize` further |
| High pool pending while DB has headroom | Evaluate pool sizing/splitting and HPA limits | Assume every timeout is lock contention |
| High pool pending while DB locks/CPU are also high | Optimize transactions/SQL/concurrency first | Increase `maximumPoolSize` unboundedly |
| Optimistic locking from editing shared `StepExecution` | Isolate state; stop external updates to the same execution | Retry `Exception.class` everywhere |
| Business table deadlocks | Lock ordering, key partitioning, short transactions, valid writer retries | Simply lower JobRepository create isolation |
| DBA observes huge historical metadata | Check indexes, query plans, structured archival/retention | Ad-hoc `DELETE` on active `BATCH_*` tables |

**No single change fixes every type of contention.** Pair each change with a measurable hypothesis—*"Reduce active partitions from 24 to 12 to cut lock wait P95 by 40% while keeping committed throughput within 10%"*—and verify with benchmarks.

## 18. Raising chunk size can cut metadata contention while raising other risks

Consider the same 6 million items with roughly constant per-item reader/writer cost, moving from 300,000 chunks (size 20) to 12,000 chunks (size 500).

**Measurable benefits:**

- Fewer commits and checkpoints.
- Fewer counter/context updates under comparable state-saving settings.
- Less transaction setup/teardown and fewer metadata/source/target round-trips.
- Potentially lower contention on certain metadata tables.

**Trade-offs:**

- Business transactions hold more locks for longer durations.
- A worker failing on item 499 rolls back far more work.
- Reader/page state, heap usage, and writer buffers grow.
- Restarts may reprocess more uncommitted items.
- In remote chunking, messages carry more items and can exceed broker limits.
- With hot business keys, larger chunks can **increase** deadlocks and lock waits.

Choose **chunk size using measurements on both metadata and the business DB**; if JobRepository is already fast while the writer is slow, repository tuning will not help.

Another option is partitioning by business key while keeping moderate chunks so multiple workers do not write to the same aggregate. Partitioning by source ID does not guarantee non-overlapping hot keys at the destination.

## 19. Lock contention and retry/restart: failure windows must be tested

A failed metadata update does not mean the business write did not happen.

```mermaid
sequenceDiagram
    autonumber
    participant S as Chunk Step / Worker
    participant B as Business DB
    participant R as JobRepository
    S->>B: Write business data
    B-->>S: Business transaction commits
    S->>R: Update StepExecution / ExecutionContext
    R-->>S: Lock/connection error or metadata transaction fails
    Note over S,R: Checkpoint may not reflect business commit
    S-->>S: Job fails / crashes / restarts
    S->>B: May reprocess items if checkpoint is stale
```

This diagram illustrates an **architecture where metadata and business transactions are separate**, such as using two DataSources/transaction managers. In a setup using **one shared JDBC transaction properly**, data and metadata updates can commit or roll back together; do not treat this diagram as mandatory for every chunk step.

Even when sharing one database, always verify actual transaction propagation and resource enlistment. Across HTTP APIs, brokers, or two separate DBs, there is no automatic global ACID guarantee.

**Safety rules:**

1. Business operations carry stable idempotency keys across retries/restarts.
2. Writers/processors produce no duplicate side effects when chunks replay.
3. Readers use stable checkpoints/sort keys, and source data uses snapshots/watermarks where needed.
4. Never replay a partition if the old worker might still be processing the same `StepExecution`.
5. Retrying deadlocks/serialization failures must re-run **the entire transaction scope** after rollback, never executing SQL inside an aborted transaction.
6. Use the JobRepository lifecycle to restart; never manually edit `STARTED/FAILED/COMPLETED` via SQL.

### Retrying repository errors vs. retrying writer errors

`.faultTolerant().retry(...)` in a chunk step is designed for read/process/write exceptions per framework semantics. It **does not guarantee** that errors in metadata DAOs or interceptors outside the item loop will retry under the same policy. Analyze error boundaries and use recovery mechanisms suited to your Spring Batch version.

## 20. Recoverability when StepExecution remains STARTED after an incident

In a cluster, a worker can crash or lose connectivity before persisting final metadata. The repository still showing `STARTED` neither proves "the worker is definitely alive" nor proves "the worker is definitely dead."

Check:

- `JobExecution` ID, `StepExecution` ID, node/worker logs, and timestamps.
- Whether the `JobLauncher`/manager is alive, and whether the worker is running, waiting on network I/O, or disconnected.
- Whether the broker still has in-flight, queued, or unacknowledged requests/replies.
- Up to which operation ID/checkpoint the business DB committed.
- Whether restarting the same `JobInstance` complies with Spring Batch policies or requires an operator-managed recovery procedure.

In remote partitioning, each partition has its own `StepExecution`; when a worker dies mid-run, prevent **two workers from concurrently updating the same `StepExecution`** unless an explicit ownership/leasing mechanism exists. In remote chunking, the manager owns the step/replies; a missing `ChunkResponse` does not prove the writer did not persist data.

Never run `UPDATE BATCH_STEP_EXECUTION SET STATUS='COMPLETED'` directly to "speed things along": doing so detaches metadata from real data and can break restarts.

## 21. Observability: minimal dashboard to spot metadata contention

A useful dashboard places related metrics side by side instead of looking solely at Hikari or query times in isolation.

| Layer | Metrics | Question answered |
| --- | --- | --- |
| Job | Job duration, active JobExecutions, SLA remaining | Is the whole job slow or just one stage? |
| Step | `readCount/writeCount/commitCount/rollbackCount`, status | Which step sees stalled progress or rising rollbacks? |
| Partition | Active partition count, duration, failed/stale partitions | Is tail latency from skew or contention? |
| JDBC JobRepository | Latency of create/update/context writes, error categories | Which metadata operations are blocked? |
| Hikari pool | `active/idle/pending/max`, acquisition/usage/timeouts | Is the pool starved or are connections held too long? |
| Database | Lock waits, blocking PIDs, deadlock/serialization rates, CPU/IO | Is the DB lock-contended or saturated? |
| Business writer | Commit latency, deadlocks, idempotency collisions | Is the bottleneck at the business target? |
| Broker (remote) | Request/reply backlog, redeliveries, oldest message age | Is the distributed pipeline waiting on messages? |

SQL to inspect StepExecutions in a JobExecution:

```sql
SELECT
    STEP_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    VERSION,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME,
    LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
```

**Do not use `LAST_UPDATED` as the sole real-time heartbeat**: a long-running chunk may not have updated state yet, and a dead worker leaves an old timestamp behind. This query inspects state, not row locks directly.

With Spring Boot/Actuator + Hikari/Micrometer metrics enabled:

- `hikaricp.connections.active` and `hikaricp.connections.pending` show pool saturation.
- `hikaricp.connections.acquire` and `hikaricp.connections.usage` show wait and hold durations.
- `hikaricp.connections.timeout` reports checkout timeouts.
- DB-specific lock waits and transaction durations come from database monitoring.

Tag pool names to separate metadata from business pools. Do not put `JobExecution` ID or `StepExecution` ID into every metric label where cardinality explodes; put detailed identifiers in structured logs and traces.

## 22. Benchmarking contention: measure accurately before and after scaling

Benchmark runs should keep the exact same representative dataset and workload. Include at least these configurations:

| Run | Active workers/partitions | Chunk size | What to verify |
| --- | ---: | ---: | --- |
| A | 1 | 100 | Single-worker baseline with no internal contention |
| B | 4 | 100 | Initial scaling and metadata latency |
| C | 8 | 100 | Does throughput rise or do lock waits rise? |
| D | 16 | 100 | Where DB/pool/locks begin saturating |
| E | 8 | 500 | Does lowering checkpoint rate help? |
| F | 8 | 20 | Compare commit overhead vs. recovery cost |
| G | 8 | 100 | Simulate repository DB outage/restart |

Record **at least**:

1. *Committed business items/s*, not merely items read.
2. *Job duration* and tail straggler partition duration.
3. *Metadata SQL operation latency* P50/P95/P99 and calls/s.
4. *Lock waits/blocked sessions/deadlocks*, plus optimistic locking conflicts.
5. Hikari *pending/active/acquisition P95/usage P95/timeouts*.
6. DB CPU, I/O, connection count, WAL/redo log, and resource pressure.
7. Output correctness: unique business keys, missing/duplicate items after retry/restart.
8. Rollback counts, checkpoint progress, and job/step statuses.

Change **one variable per run** under identical load conditions. If scaling to 16 workers drops throughput to 90% of 8 workers while lock waits quadruple, fix the contention/design rather than raising `retryLimit`.

## 23. Case study: 10 million transactions, metadata DB bottlenecked

A reconciliation job processes **10,000,000 transactions** with a 45-minute SLA window. Initially it runs local partitioning with 8 workers and chunk size 100. After scaling to 32 workers, measurements show:

| Metric (illustrative) | 8 workers | 32 workers |
| --- | ---: | ---: |
| Chunk size | 100 | 100 |
| Committed business throughput | 5,200 items/s | 4,100 items/s |
| JobRepository update P95 | 25 ms | 390 ms |
| Blocked metadata transactions (P95) | 1 | 14 |
| Hikari pending (P95) | 0 | 11 |
| Metadata DB CPU | 48% | 92% |
| Step `rollbackCount` | Low | Rising |
| Approx. job duration | 32 minutes | 41 minutes |

These are **illustrative figures**, not an official Spring Batch benchmark.

**Question 1 — Why are 32 workers slower?** Total chunk commits/metadata updates and concurrent transactions exceeded DB headroom; lock waits, pool waits, and retries eroded the benefit of parallel execution. Inspect actual blockers to separate lock waiting from CPU/I/O saturation.

**Question 2 — Will increasing the Hikari pool definitely help?** No. Metadata DB CPU is already at 92% and blocked transactions are high; enlarging the pool can admit even more concurrent transactions into the DB and worsen congestion. Inspect connection hold times, blockers, and capacity first.

**Question 3 — What if chunk size changes from 100 to 500?** Ideal chunks drop from 100,000 to 20,000, potentially cutting metadata overhead roughly fivefold **in cycle count**, but business transactions grow larger. Measure lock waits on both metadata and target tables, retry costs, and restart impact.

**Question 4 — Should `isolationLevelForCreate` change from `SERIALIZABLE` to `READ_COMMITTED`?** There is no evidence of launch/create contention. Failures occur during chunk metadata updates; lowering create isolation misses the root cause.

**Question 5 — If reducing workers to 12 achieves 5,800 items/s, is a 45-minute SLA safe?** Minimum required throughput:

\[
R_{\mathrm{required}}=\frac{10{,}000{,}000}{45\times60}
\approx 3{,}704\text{ items/s}
\]

At 5,800 items/s, ideal payload processing time is roughly 28.7 minutes. Meeting the real SLA also includes startup, skew, retries, checkpoints, DB contention, and validation; preserve headroom for incidents rather than sizing strictly to ideal payload time.

**Question 6 — After a metadata commit failure, can `StepExecution` be manually marked `COMPLETED`?** No. Reconcile outputs, verify whether the worker actually stopped, inspect `JobRepository`/`ExecutionContext`, and use valid restart/recovery mechanisms.

## 24. Runbook for handling metadata lock contention

**Step 1 — Isolate scope.** Record job name, `StepExecution`/`JobExecution` IDs, when slowdowns began, worker/partition counts, chunk size, database/schema, and SQLSTATEs.

**Step 2 — Confirm metadata vs. business.** Capture waiting queries and blocking PIDs; verify `BATCH_*` vs. business tables and inspect the full error chain.

**Step 3 — Separate locks, pools, and optimistic locking.** Measure `pg_blocking_pids`, Hikari pending/usage, `VERSION` conflicts, and CPU/IO.

**Step 4 — Check DB resources.** Review cluster-wide connection budgets, long transactions, deadlock rates, WAL/redo, index scans, slow queries, and maintenance tasks.

**Step 5 — Stabilize the system.** Reduce active workers/partition concurrency or dashboard polling if needed; avoid changing multiple knobs at once during an incident.

**Step 6 — Identify structural causes.** Is custom code mutating a shared `ExecutionContext`? Are transactions too long? Are there too many tiny partitions? Is chunk size too small? Is a shared DB/pool overloaded?

**Step 7 — Choose targeted fixes.** Optimize queries/transactions, cap concurrency, redesign partitioning, test-adjust commit intervals, or scale pools/DB capacity when headroom exists.

**Step 8 — Reconcile state.** Compare `JobRepository` checkpoints against business operations; account for remote workers and in-flight messages; never edit statuses manually.

**Step 9 — Test failure/restart.** Rehearse DB outages, lock timeouts, post-business-commit crashes, and duplicate requests in an isolated environment.

**Step 10 — Verify with metrics.** Confirm improvements across committed items/s, lock wait P95, JobRepository latency, SLA compliance, and output correctness.

## 25. Common operational mistakes

1. **Assuming every database deadlock belongs to JobRepository** without checking tables and queries.
2. **Changing `isolationLevelForCreate` to fix a blocked `UPDATE StepExecution`**, confusing two separate transaction paths.
3. **Increasing Hikari max when the DB is saturated**, creating even more blocked sessions.
4. **Looking only at pool pending**, ignoring connection usage, lock waits, or blockers.
5. **Treating optimistic locking conflicts as lock timeouts** and blindly retrying the entire job.
6. **Writing directly to `BATCH_*` from custom listeners**, bypassing `VERSION` and lifecycle guarantees.
7. **Abusing `SELECT FOR UPDATE` on metadata**, inadvertently introducing new locks.
8. **Multiplying `gridSize` while keeping the old connection budget**, overloading the metadata DB.
9. **Using tiny chunk sizes on huge datasets**, driving excessive checkpoint/commit overhead.
10. **Using huge chunk sizes solely to cut metadata writes**, stretching business transactions.
11. **Failing to step-scope stateful readers per partition**, causing duplicate or missing items on restart.
12. **Letting multiple workers update the same `StepExecution`** due to broken ownership design.
13. **Using remote partitioning while workers point to different repositories**, losing shared state.
14. **Losing a reply and replaying a chunk without reconciliation**, duplicating business side effects.
15. **Treating `LAST_UPDATED` as a guaranteed heartbeat**, falsely assuming a worker died.
16. **Deleting/truncating metadata tables to speed up a running job**, destroying checkpoints.
17. **Ignoring SLAs in benchmarks**, optimizing SQL P95 while total job duration fails to improve.
18. **Skipping before/after baselines**, leaving no proof that concurrency changes helped.

## 26. Pre-production design and monitoring checklist

- [ ] Identified metadata tables, repository DataSource, transaction manager, and DB engine/version.
- [ ] Separated `BATCH_*` lock contention from business DB/API contention.
- [ ] Logged SQLSTATE/vendor error codes distinguishing deadlocks, serialization failures, lock timeouts, and optimistic conflicts.
- [ ] Understood `isolationLevelForCreate` covers metadata creation, not every update/transaction.
- [ ] Preserved JobRepository unique constraints and `VERSION` columns.
- [ ] Verified thread safety of readers, processors, writers, and custom listeners under higher concurrency.
- [ ] Ensured partitioning assigns separate worker `StepExecution`/`ExecutionContext` records and clear ownership.
- [ ] Measured chunk size, commit rate, metadata SQL operations/s, and transaction hold times.
- [ ] Configured Hikari pool metrics tagged by metadata pool name, DB lock waits, and blocking PIDs.
- [ ] Calculated cluster-wide pool limits under remote partitioning and HPA scaling.
- [ ] Avoided raising max pool or retry limits when the DB is saturated before finding root causes.
- [ ] Benchmarked across multiple concurrency/chunk-size levels on representative datasets and workloads.
- [ ] Capped active partitions and addressed data skew/stragglers.
- [ ] Prohibited ad-hoc direct SQL against `BATCH_*` in application/diagnostic code.
- [ ] Enforced writer idempotency or business reconciliation when checkpoints/retries diverge.
- [ ] Tested deadlocks, lock timeouts, metadata outages, worker crashes, and restarts.
- [ ] Prohibited direct status/`VERSION` edits to "unblock" `StepExecution`.
- [ ] Maintained runbooks and load-shedding/stop criteria based on committed throughput, SLAs, and data correctness.

## 27. References

- [Spring Batch Reference — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): metadata persistence setup and create transaction isolation.
- [Spring Batch Reference — Meta-Data Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): `BATCH_*` tables, counters, versioning, and `ExecutionContext`.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, partitioning, and remote chunking.
- [Spring Batch Reference — Transactions and Retry](https://docs.spring.io/spring-batch/reference/transaction-appendix.html): rollbacks, retries, and transaction boundaries.
- [Spring Batch Reference — Step Execution](https://docs.spring.io/spring-batch/reference/domain.html): `JobExecution`, `StepExecution`, and statuses.
- [Spring Batch 5.2 API — StepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/step/builder/StepBuilder.html): chunk and partitioning configuration.
- [Spring Batch 5.2 API — JobRepository](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/repository/JobRepository.html): create/update operations and metadata lifecycle.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row/table locks and deadlocks.
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): `pg_stat_activity`, `pg_locks`, and `pg_stat_database`.
- [PostgreSQL — Error Codes](https://www.postgresql.org/docs/current/errcodes-appendix.html): SQLSTATE 40P01, 40001, 55P03, and 57014.
- [HikariCP — About Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing): distinguishing more connections from more DB capacity.
- [Spring Framework — Data Access Exceptions](https://docs.spring.io/spring-framework/reference/data-access/dao.html): JDBC/ORM exception translation.

> **Remember:** Lock contention in large jobs must be **pinpointed to the exact SQL statement, transaction, and blocked resource** before changing configuration. `JobRepository` metadata contention differs from business writer locks; pool exhaustion differs from deadlocks; optimistic locking differs from row lock waits. Trimming redundant updates/checkpoints, capping concurrency, picking an appropriate chunk size, and monitoring blocking transactions can raise throughput—while preserving **checkpoints, transactions, retry/restart, and data accuracy**. The target is steady *committed throughput* and jobs finishing within SLA, not simply running more workers.
