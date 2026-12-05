# Isolation Levels for Parallel Workloads in Spring Batch

> **Chapter:** Database scaling
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed processing models. This lesson analyzes database transaction isolation when multiple workers read and write concurrently, balancing **correctness, contention, throughput, retries/restarts, and operations** within real resource constraints.

When scaling from one sequential step to 8–32 concurrent workers, bugs do not come solely from Java thread safety. Multiple database transactions can concurrently observe and mutate records: items get read twice, counts drift, one worker overwrites another, or the job stalls behind locks. **Isolation levels** are a vital piece of the puzzle, yet **no single isolation level replaces a sound partition plan, transaction boundaries, unique constraints, checkpoints, and idempotency**.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain `READ_UNCOMMITTED`, `READ_COMMITTED`, `REPEATABLE_READ`, and `SERIALIZABLE` in terms of dirty reads, non-repeatable reads, phantoms, and update anomalies.
2. Distinguish **chunk transaction isolation** from **`JobRepository` isolation when creating `JobExecution`s** and from a **job-wide input snapshot**.
3. Recognize lost updates, write skew, duplicate claims, and input drift across multi-threaded steps, parallel steps, and local/remote partitioning.
4. Apply optimistic locking, unique business keys, row claims, and `FOR UPDATE SKIP LOCKED` in the right contexts, understanding their limits.
5. Configure isolation levels on Spring Batch steps, establish stable snapshot/partition reading plans, and design retries for deadlocks and serialization failures.
6. Measure throughput, lock waits, connection pools, and rollbacks, and test concurrency against real databases before scaling worker counts.

## 1. Why Adding Workers Exposes Isolation Bugs

Suppose an `orders` table contains four million orders. A job reads rows, computes fees, and writes outputs:

~~~text
Before: 1 worker
  read 1..4,000,000 -> process -> write

After: 8 workers
  W0 reads [1, 500001)
  W1 reads [500001, 1000001)
  ...
  W7 reads [3500001, 4000001)

Meanwhile, operational APIs keep inserting/updating orders
and another job updates payment statuses.
~~~

The challenge extends beyond splitting non-overlapping ranges. While W0 reads:

- Another transaction flips `status` from `NEW` to `CANCELLED`.
- Another worker claims the same `order_id` due to a flawed query or message redelivery.
- One chunk `COMMIT`s while another `ROLLBACK`s and retries.
- The next page query observes newly mutated data if the source isn't frozen.
- The writer and `JobRepository` use separate datasources or transaction managers.

Increasing `gridSize` or thread pools can force **many transactions to contend over the same rows/indexes**, hurting throughput or corrupting results even when Java code has zero in-memory data races.

~~~mermaid
flowchart TB
    M["Batch manager"] --> A["Worker A / chunk TX A"]
    M --> B["Worker B / chunk TX B"]
    M --> C["Worker C / chunk TX C"]
    A --> DB[("Business database<br/>MVCC / locks / indexes")]
    B --> DB
    C --> DB
    API["API/OLTP transactions"] --> DB
    DB --> J["Visible consistency<br/>and contention to control"]
~~~

**Distinction:** DB isolation governs **interactions between transactions**. It cannot fix overlapping partition ranges, non-thread-safe readers, or writers firing non-idempotent HTTP requests.

## 2. Isolation Levels Are Contracts Between Transactions

Transaction T1 may read the same row multiple times while T2 updates the table concurrently. **Isolation levels** govern what changes from T2 become visible to T1 and which conflicts the database must prevent or detect.

Isolation names in JDBC/Spring:

| SQL / JDBC | Core idea | Typical trade-off |
| --- | --- | --- |
| `READ_UNCOMMITTED` | Lowest isolation; per SQL standard may see uncommitted changes | Dirty-read risk; **not all engines actually implement it literally** |
| `READ_COMMITTED` | Reads only committed data; each `SELECT` may see a fresher snapshot | Good throughput; no snapshot stability across statements |
| `REPEATABLE_READ` | Re-reading a row within a transaction stays stable per DB semantics | May hold snapshots/locks longer; remaining anomalies vary by engine |
| `SERIALIZABLE` | Concurrent outcomes match some valid serial order | More conflicts wait or abort/retry; higher cost under contention |

**Identical isolation names do not guarantee identical implementations across databases.** For instance, PostgreSQL uses MVCC and treats `READ_UNCOMMITTED` as `READ_COMMITTED`; PostgreSQL `REPEATABLE_READ` maintains a transaction-wide snapshot and prevents phantoms under its snapshot rules. MySQL InnoDB combines MVCC with locking/next-key locks; SQL Server offers row-versioning options like `READ_COMMITTED_SNAPSHOT`. Always verify **your actual database, version, and configuration** rather than guessing from JDBC constant names.

### Key Phenomena to Know

| Phenomenon | Description | Batch impact example |
| --- | --- | --- |
| **Dirty read** | T1 reads T2's uncommitted changes before T2 commits | Writing outputs derived from an order later rolled back |
| **Non-repeatable read** | T1 re-reads the same row and sees a newer committed value | Validator and writer evaluate two different versions |
| **Phantom** | T1 re-runs the same predicate and sees a different set of rows | Count of `NEW` orders differs between start and end of transaction |
| **Lost update** | Two flows update from the same stale value and one overwrites the other | Two workers accumulate a total via unguarded read–modify–write |
| **Write skew** | Two transactions read the same aggregate condition then update disjoint rows, breaking an invariant | Both workers see "someone else is on call" and both take their doctor off call |
| **Serialization failure** | DB rejects a commit to preserve serializability | Chunk must roll back and retry safely |

Note: The SQL standard's phenomena table **does not fully capture** lost updates, write skew, or vendor-specific MVCC/locking behavior. Never assume `REPEATABLE_READ` eliminates every business race condition.

## 3. `READ_COMMITTED` Example: One Transaction Sees Two Versions

Using PostgreSQL `READ COMMITTED`, Transaction A checks order `42` while Transaction B updates it:

~~~sql
-- Session A
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;
SELECT status FROM orders WHERE id = 42;
-- Result: NEW

-- Session B, running concurrently
BEGIN;
UPDATE orders SET status = 'CANCELLED' WHERE id = 42;
COMMIT;

-- Session A
SELECT status FROM orders WHERE id = 42;
-- Now may observe CANCELLED
COMMIT;
~~~

This is a **non-repeatable read**. There is no dirty read: Session A never saw B's **uncommitted** change. Yet reading committed data does not mean reading **a single frozen snapshot** across the entire transaction.

### Spring Batch Also Has Chunk Boundaries

With `chunk(200, transactionManager)`:

~~~text
Chunk 1 transaction: read/process/write 200 items -> COMMIT
Chunk 2 transaction: read/process/write 200 items -> COMMIT
Chunk 3 transaction: read/process/write 200 items -> COMMIT
...
~~~

Even if you configure `REPEATABLE_READ` on **each chunk transaction**, Chunk 2 and Chunk 3 still start **brand-new transactions** and can observe newer data than Chunk 1. Therefore:

> **Stable isolation inside a single chunk does not give you a stable snapshot across the entire job.**

If inputs mutate between chunks or partitions, you need an immutable input snapshot, manifest, watermark, or business versioning. Raising per-chunk isolation **never creates one giant job-long transaction**.

## 4. Lost Updates: Isolation Does Not Replace Optimistic Locking

Suppose two workers both read `processed_count=100` and each adds 1 in Java:

~~~text
Worker A: SELECT processed_count -> 100
Worker B: SELECT processed_count -> 100
Worker A: UPDATE ... SET processed_count=101
Worker B: UPDATE ... SET processed_count=101

Result is 101, even though two events succeeded.
~~~

Never expect `READ_COMMITTED` to protect **read → compute in memory → `UPDATE` absolute value**.

### Approach 1: Atomic SQL Update

~~~sql
UPDATE batch_metrics
SET processed_count = processed_count + 1
WHERE metric_id = :id;
~~~

An expression update against the current row value under proper locking prevents lost updates between two concurrent writers both writing `101`. However, **if the same message or operation is replayed**, the `UPDATE` still increments **twice**: atomicity does not replace business-event idempotency.

### Approach 2: Optimistic Version Check

~~~sql
UPDATE orders
SET status = 'PROCESSING',
    version = version + 1
WHERE id = :orderId
  AND status = 'NEW'
  AND version = :expectedVersion;
~~~

The application must inspect the **updated row count**:

- `1`: claimed/transitioned at the expected version.
- `0`: row was modified, missing, or no longer `NEW`; **re-read and classify**—never assume success.

Optimistic locking shines under low contention. Under heavy contention, frequent retries hurt throughput; measure conflict rates. When operations trigger external non-DB side effects, never retry with a new key without reconciling first.

### Approach 3: Unique Business Operation Key

When processing financial transactions, a unique constraint on `(tenant_id, operation_id)` guards against **duplicate commits** across retries, restarts, or two workers reading the same item:

~~~sql
CREATE TABLE operation_result (
    tenant_id VARCHAR(80) NOT NULL,
    operation_id VARCHAR(160) NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    result_status VARCHAR(30) NOT NULL,
    PRIMARY KEY (tenant_id, operation_id)
);
~~~

When encountering an existing key, validate the payload and status; never run `ON CONFLICT DO NOTHING` blindly if the same key arrives with a different amount. A unique key is a **business** safeguard, distinct from transaction isolation.

## 5. Write Skew: Snapshots Do Not Always Protect Aggregate Invariants

Consider two doctors A and B on call under a policy requiring **at least one doctor on call**. Both transactions observe A and B on call and take one doctor off duty:

~~~text
T1 (worker 1): SELECT COUNT(on_call)=2 → sets A to OFF
T2 (worker 2): SELECT COUNT(on_call)=2 → sets B to OFF

T1 and T2 update two different rows,
yet the final on-call doctor count drops to 0.
~~~

This is classic **write skew** under snapshot isolation variants. Locking only the row you intend to modify does not protect an aggregate predicate.

In Batch workloads, similar invariants include:

- Total claimed orders for an account must not exceed a quota.
- An invoice must not spawn conflicting capture amounts.
- A tenant must have at most one active batch owner per processing period.
- Inventory stock remains non-negative as concurrent workers decrement it.

Remedies depend on business rules:

1. **`SERIALIZABLE`** on transactions enforcing the invariant, paired with bounded serialization-failure retries.
2. **Locking a parent/representative row** for the invariant or using an atomic claim/lease guard.
3. **Database constraints** whenever the invariant maps to unique, check, or exclusion constraints.
4. **Optimistic versioning** on a shared aggregate root every worker must touch.

Never treat a Java `SELECT COUNT(*)` check as thread/concurrency-safe merely because you enabled `REPEATABLE_READ`.

## 6. `SERIALIZABLE` Does Not Mean "Never Fails"

`SERIALIZABLE` guarantees outcomes match some valid serial transaction schedule, yet databases often enforce this by **aborting/retrying transactions** rather than queuing every operation up front.

For instance, PostgreSQL raises `SQLSTATE 40001` on serialization failures. The transaction must **roll back completely** and re-execute the unit of work from clean inputs and state.

### Common Misconceptions

| Misconception | Reality |
| --- | --- |
| `SERIALIZABLE` is always fast and safe, so use it everywhere | Can raise conflicts, lock waits, and aborts; throughput often drops |
| Enabling serializable removes the need for unique business keys | Retries after crashes or new `JobExecution`s can still duplicate writes without business keys |
| Serializable per chunk gives a job-wide snapshot | No; separate chunks are separate transactions |
| Serialization failure is bad data to skip | No; it signals the transaction must retry/fail—**never skip valid items** |
| Serializable protects external HTTP/API calls | No; HTTP side effects live outside the DB transaction |
| Retrying serialization failures is always safe | Only when the transaction and all accompanying side effects are replayable/idempotent |

**Operational principle:** Apply stricter isolation only where a **specific invariant requires it**, then benchmark under real concurrency. When conflicts stem from workers hitting one hot key, throttling concurrency or partitioning by key often beats raising global isolation.

## 7. `JobRepository` Isolation Differs from Business Data Isolation

Spring Batch separates two data tiers that are often confused:

| Tier | Role | Which transaction matters? |
| --- | --- | --- |
| **`JobRepository` metadata** | Creates/queries `JobInstance` & `JobExecution`, stores `StepExecution`, counters, and `ExecutionContext` | Repository transaction, especially during execution/instance creation |
| **Business reader/writer** | Reads inputs, transforms data, and writes business outputs | Chunk/tasklet transaction configured on the step |

Spring Batch defaults to strict isolation for **creating `JobExecution`/`JobInstance` records** (traditionally `SERIALIZABLE` for create in reference defaults) so concurrent processes do not initialize invalid duplicate instances. However, that **does not** make worker `SELECT` and `UPDATE` statements run at `SERIALIZABLE`.

### Two Separate `DataSource`s May Exist

~~~mermaid
flowchart TB
    L["JobLauncher / Manager"] --> R[("JobRepository DB<br/>job/step metadata")]
    L --> W["Worker Step"]
    W --> T["Chunk TransactionManager"]
    T --> B[("Business DB<br/>orders / output / work queue")]
    W --> R
    N["Other OLTP transactions"] --> B
~~~

If `JobRepository` and business data use **two independent databases or transaction managers**, metadata checkpoints and business writes are **not atomic by default**. When one commits and the other fails, restarts can replay already-written items or miss items if checkpoints drift.

Robustness still requires restartable readers, business idempotency, and outboxes/reconciliation for external effects. Never raise repository isolation hoping to cure races in the business database.

### Changing Create-Isolation Is Not the First Optimization Step

When facing lock contention on `JobRepository`, first determine:

- Does contention hit **`JobExecution` creation** or **`StepExecution`/context updates**?
- Are too many workers hammering metadata on the same DB/pool?
- Are duplicate jobs launching concurrently with identical identifying `JobParameters`?
- Are the DB backend and transaction manager configured per framework guidelines?

Consider tuning the repository's `isolation-level-for-create` only after understanding uniqueness/launch-concurrency guarantees and testing on your Spring Batch version. It is an **isolated setting**—it never changes business transaction isolation.

## 8. Configuring Chunk Step Isolation in Spring Batch 5.x

On a `TaskletStep`/chunk-oriented step, pass a `TransactionAttribute` to the builder. Example choosing `READ_COMMITTED` for chunk transactions after protecting business effects with unique keys and stable partitions:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.interceptor.DefaultTransactionAttribute;

@Bean
Step ordersWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<OrderRow> reader,
        ItemWriter<OrderRow> writer) {

    DefaultTransactionAttribute tx = new DefaultTransactionAttribute();
    tx.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRED);
    tx.setIsolationLevel(TransactionDefinition.ISOLATION_READ_COMMITTED);

    return new StepBuilder("ordersWorkerStep", jobRepository)
            .<OrderRow, OrderRow>chunk(200, transactionManager)
            .reader(reader)
            .writer(writer)
            .transactionAttribute(tx)
            .build();
}
~~~

`OrderRow` and the reader/writer beans come from your application. This targets Spring Batch **5.x** and compatible Spring Framework; production workers also need a `Job`, `Partitioner`, and a datasource-matched `PlatformTransactionManager`. The snippet omits `@Configuration` and supporting beans to focus on step setup.

### Points to Verify

1. `transactionAttribute(tx)` governs **the transaction created by the step for chunks/tasklets**—it does not override separate JDBC transactions elsewhere in the app.
2. If application code opens a separate transaction via `REQUIRES_NEW` or calls `@Transactional` services through a Spring proxy, verify **which transaction actually wraps the SQL**.
3. With JPA, connection pooling, or custom transaction managers, verify supported isolation levels and application behavior at the driver/DB layer; never assume Java constants guarantee DB enforcement.
4. If a resource reads via a cursor or connection outside the chunk transaction, reader SQL may run under **a different connection/transaction's isolation**. Never assume the reader automatically shares the writer's snapshot.
5. Never wrap an entire job in one massive `SERIALIZABLE` transaction; Spring Batch chunking is designed for incremental checkpoints and commits, not holding locks for hours.

### Does `@Transactional` on a Service Helper Upgrade the Chunk Transaction?

~~~java
@Transactional(isolation = Isolation.SERIALIZABLE)
public void applyBusinessRule(...) {
    // Business SQL
}
~~~

This Spring Framework annotation applies when invoked through a transaction proxy. If the method **joins an existing transaction** under default `REQUIRED` propagation, you cannot assume it upgrades the isolation level of an already started chunk transaction; isolation settings primarily take effect when starting a new transaction, subject to transaction manager config and `validateExistingTransactions`.

Therefore, define **transaction boundaries explicitly at the step level** or intentionally open an independent transaction; never sprinkle `@Transactional(isolation = SERIALIZABLE)` on helper methods expecting the DB to silently upgrade every chunk.

## 9. Reading a Consistent Snapshot in Multi-Hour Jobs

Suppose workers use `JdbcPagingItemReader` on an `orders` table while OLTP workloads continuously insert/update orders. Each page query may see a different database state, especially under `READ_COMMITTED` without a job-wide snapshot.

### Problems with `OFFSET` Pagination on Mutating Data

~~~text
SELECT ... ORDER BY id LIMIT 100 OFFSET 0
SELECT ... ORDER BY id LIMIT 100 OFFSET 100
~~~

If rows are inserted or deleted between `SELECT`s, offsets shift over mutated regions, causing **duplicate reads or skipped items**. Stable sort keys and keyset/cursor reading reduce some drift, yet **do not turn a live mutating source into an immutable snapshot**.

### Three Common Strategies

| Strategy | How it works | Notes |
| --- | --- | --- |
| **Materialized input manifest** | Lock eligible primary keys/versions at job start; workers read via manifest | If row columns themselves mutate, capture payload/versions or validate snapshots |
| **Watermark + stable key** | Read only `id <= maxId` captured at start; sort uniquely | Blocks newer high IDs, yet does **not** block updates/deletes or low-ID backfills |
| **Immutable source / snapshot export** | Read from a snapshot table, file export, or versioned dataset | Easiest to reconcile; costs extra storage and preparation |

A **long-lived `REPEATABLE_READ` transaction** spanning an entire job can provide a frozen snapshot in some DBs, yet it is rarely viable for multi-hour pipelines: connections stay pinned, MVCC version history bloats, and locks/maintenance suffer. Prefer durable snapshots or manifests processed across independent chunks.

### Example Manifest

~~~sql
-- PostgreSQL, example schema
CREATE TABLE batch_input_manifest (
    snapshot_id VARCHAR(120) NOT NULL,
    tenant_id VARCHAR(80) NOT NULL,
    order_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    PRIMARY KEY (snapshot_id, tenant_id, order_id)
);
~~~

Storing only `order_id`/`source_version` freezes identity, **not row contents**. When reading business attributes, either:

- Copy needed input columns into staging snapshots;
- Query temporal/versioned tables for the exact `source_version`;
- Or reject rows whose version shifted and log conflicts for reconciliation.

Never read arbitrary live `orders` rows via a stale manifest key and call it a consistent snapshot.

## 10. Partitioning: Isolation Does Not Fix Overlapping Ranges

A `Partitioner` creates `ExecutionContext` entries with `minId` and `maxIdExclusive`:

| Partition | `minId` | `maxIdExclusive` |
| --- | ---: | ---: |
| `range-0000` | 1 | 250001 |
| `range-0001` | 250001 | 500001 |
| `range-0002` | 500001 | 750001 |
| `range-0003` | 750001 | 1000001 |

The reader must enforce the **exact same half-open predicate**:

~~~sql
SELECT id, tenant_id, status
FROM orders
WHERE id >= :minId
  AND id < :maxIdExclusive
ORDER BY id;
~~~

If two workers run overlapping predicates, `SERIALIZABLE` will not magically merge two **reads** of the same item into one logical task; it may flag certain write conflicts, yet it does not understand business deduplication semantics.

### Partition Plan Requirements

1. Slices must be **disjoint** and cover the required snapshot completely.
2. Partition key → range/input version remains fixed across restarts of the same `JobInstance`.
3. Sort/paging keys are **unique and deterministic**; if sorting by non-unique `created_at`, append `id` as a tie-breaker.
4. `@StepScope` workers receive isolated contexts; never use a mutable singleton `currentMinId`.
5. Writers tolerate replays via **business operation keys**, not `StepExecutionId`.
6. Never change `gridSize` and reassign an existing partition key to a different slice while old checkpoints exist.

### `@StepScope` Is Not Transaction Isolation

`@StepScope` isolates target beans per `StepExecution` in Spring Batch, yet it **does not** alter database isolation levels; workers still hit shared tables/indexes and can contend on rows. In multi-threaded chunks **within one `StepExecution`**, multiple threads can still hit the same scoped target concurrently; evaluate stateful readers/writers separately.

## 11. Two Work-Splitting Models: Static Ranges vs. Dynamic Claim Queues

### Static Ranges

When a `Partitioner` splits immutable data into disjoint slices, each worker can read its range under `READ_COMMITTED` combined with a stable snapshot, unique keys, and solid checkpoints—minimizing row-claim contention.

### Dynamic Claim Queues

When multiple workers pull unclaimed items from **a single shared table**, a dangerous anti-pattern is:

~~~text
Worker A: SELECT id FROM work_queue WHERE state='PENDING' LIMIT 100
Worker B: SELECT id FROM work_queue WHERE state='PENDING' LIMIT 100
Both Worker A and B see the same 100 rows -> duplicate processing
~~~

`READ_COMMITTED` does not stop two `SELECT`s from reading identical rows. You need an **atomic claim** or appropriate locking mechanism.

## 12. PostgreSQL `FOR UPDATE SKIP LOCKED` for Claiming Work

On a queue table, PostgreSQL `FOR UPDATE SKIP LOCKED` lets concurrent consumers claim unlocked rows without waiting:

~~~sql
-- PostgreSQL: execute inside a SHORT claim transaction.
WITH picked AS (
    SELECT id
    FROM batch_work_queue
    WHERE state = 'PENDING'
    ORDER BY id
    FOR UPDATE SKIP LOCKED
    LIMIT :batchSize
)
UPDATE batch_work_queue AS q
SET state = 'CLAIMED',
    worker_id = :workerId,
    claimed_at = CURRENT_TIMESTAMP
FROM picked
WHERE q.id = picked.id
RETURNING q.id;
~~~

This **assumes a schema** with unique `id`, `state`, `worker_id`, and `claimed_at`. `:batchSize` and `:workerId` are application-layer placeholders; the SQL and syntax above are **PostgreSQL-specific**. Do not copy verbatim to Oracle, MySQL, or SQL Server without checking their equivalent clauses.

### Why Claim Transactions Must Stay Short

- Row locks persist until the **claim transaction commits or rolls back**.
- Once committed, rows switch to `CLAIMED`, hiding them from other workers querying `state='PENDING'`.
- If a worker dies **after committing the claim but before finishing**, rows stay stuck in `CLAIMED` unless you build **lease/claim expiration, heartbeats, and requeue recovery**.
- Never hold a DB transaction and row locks across a multi-minute HTTP call just to prevent another worker from picking up the row.

### `SKIP LOCKED` Is Not a Universal Solution

| Risk | Limitation |
| --- | --- |
| Row locked long by a slow worker | Other workers skip it; can cause item starvation |
| `ORDER BY` + locks | Strict global ordering is not guaranteed as in a single sequential queue |
| Lease expires while old worker is still alive | Two workers can execute the same work concurrently |
| Worker calls external APIs | DB row locks cannot roll back already-sent API requests |
| Same operation message redelivered | Requires destination idempotency, not just row claiming |
| Huge queue with hot status index | Lock/index write contention can cap throughput |

When strict single-active-owner guarantees are needed, enforce **fencing tokens or version generations** checked at the write sink, paired with destination idempotency for external calls.

## 13. `READ_COMMITTED` + Claim + Unique Key: A Pragmatic Architecture

For a work-queue processing pipeline:

~~~mermaid
flowchart LR
    Q[("Work queue<br/>PENDING/CLAIMED/DONE")] --> C["Worker: atomic claim<br/>READ COMMITTED"]
    C --> P["Process input<br/>stable operation ID"]
    P --> D[("Business output<br/>unique operation key")]
    D --> A["Commit / outcome"]
    A --> Q
    A --> R[("JobRepository<br/>StepExecution/checkpoint")]
~~~

This flow stays safe only when state transitions are consistent. If `business output` and `queue DONE` live in the **same DB transaction**, commit both together. Across separate DBs, use durable intent records, reconciliation, and idempotent writers.

### Minimum State Machine

~~~text
PENDING -> CLAIMED -> DONE
               |
               +--> RETRYABLE / PENDING when lease expires and verified
               +--> FAILED_FINAL / QUARANTINED on clear business error
               +--> UNKNOWN when external non-DB side effect is unconfirmed
~~~

Locking a row does not mean business work succeeded. A `DONE` state requires proof that outputs committed; if an external API did not confirm, do not blindly mark `DONE`.

### Locks and Version Guards

Example status transition guarded by owner token:

~~~sql
UPDATE batch_work_queue
SET state = 'DONE',
    completed_at = CURRENT_TIMESTAMP
WHERE id = :workId
  AND state = 'CLAIMED'
  AND worker_id = :workerId
  AND claim_version = :claimVersion;
~~~

Only when update count equals `1` may the worker complete that claim. If `0`, ownership moved or state changed; never overwrite blindly. To stop a zombie worker from **continuing external side effects**, you still need provider-side idempotency or fencing at the target.

## 14. Retrying Deadlocks and Serialization Failures

Under concurrency, transactions can fail to commit due to **deadlocks**, **serialization failures**, or lock timeouts. These are **concurrency/transaction errors**, not corrupt items to skip.

### Distinguishing Error Types

| Error | Likely cause | Appropriate action |
| --- | --- | --- |
| Deadlock victim | Two or more transactions acquire locks in conflicting order | Roll back and retry transaction with backoff if safe |
| Serialization failure | DB cannot maintain a serializable schedule | Retry the entire transaction/unit of work |
| Lock timeout | Lock wait exceeded threshold | Inspect hot rows/queries, cap concurrency, run budgeted retries |
| Connection pool exhaustion | Too many workers/transactions requesting connections | Lower concurrency, size pools, eliminate long transactions |
| Unique key violation | Valid duplicate replay or payload conflict | Inspect operation key + payload; never skip whole batches |
| Permanent SQL/schema error | Broken query or migration | Fail fast and fix code/schema |

### Retries Must Cover the Proper Transaction Scope

After a serialization failure, you cannot retry only **the final `UPDATE` statement** inside a transaction already flagged for rollback. You must:

1. Roll back the failed transaction.
2. Open a fresh transaction.
3. Re-read required data/conditions under the new snapshot.
4. Re-run the decision logic and writes in the new transaction.
5. Keep business operation IDs fixed and guard external side effects.

With Spring Batch fault-tolerant steps, check exception translation and retry behavior across read/process/write/rollback. Test **actual retry attempts and state** rather than assuming the framework retries every error at the intended boundary.

### Set Clear Retry Caps

~~~java
// Declaration pattern depending on the exact exception translated by DB/driver.
.faultTolerant()
.retry(ConcurrencyFailureException.class)
.retryLimit(3)
~~~

`ConcurrencyFailureException` is Spring DAO's parent type covering various concurrency errors. This is an **illustrative snippet**, not a substitute for verifying real exceptions emitted by your JDBC/JPA stack. If the same operation calls external APIs outside the transaction, pair retries with idempotency/reconciliation or fail safely.

Never configure `skip(ConcurrencyFailureException.class)` merely to push past deadlocks: the item may be completely valid, and skipping drops output silently.

## 15. Isolation vs. Performance: Higher Is Not Always Better

Suppose 16 workers write concurrently to `orders_output`:

- `READ_COMMITTED` generally shortens snapshot/lock lifetimes compared to long consistent reads, though row and index contention still apply.
- `REPEATABLE_READ` keeps a steadier **in-transaction** view, which can trigger engine-specific update/lock conflicts.
- `SERIALIZABLE` increases aborts from serialization conflicts; net throughput can actually **drop as worker count grows**.
- Isolation levels do not remove CPU, I/O, WAL/redo, connection pool, or index limits.

### Experiments Before Locking In an Isolation Level

| Experiment | Variable changed | What to measure |
| --- | --- | --- |
| Baseline | 1 worker, `READ_COMMITTED` | Throughput, latency, data accuracy |
| Gradual scaling | 4, 8, 16 workers | Does throughput rise or do lock waits dominate? |
| Isolation sweep | `READ_COMMITTED` / `REPEATABLE_READ` / `SERIALIZABLE` | Aborts/retries/deadlocks and correctness |
| Chunk size | 50, 200, 500 items | Commit overhead vs. rework/lock hold time |
| Hot-key mix | Majority of workers hit one tenant/aggregate | Conflict rates and fairness |
| Outage / restart | DB failover, worker kill | Checkpoints, idempotency, exact committed effects |
| Pool constraint | Small / sized / oversubscribed pool | Queue waits and transaction duration |

### Key Metrics

- Items/sec, chunks/sec, and p95/p99 commit latency.
- Active DB connections, pool waits, and timeouts.
- Lock waits, deadlocks, serialization failures, retry counts, and rollback rates.
- Buffer cache hits, I/O, CPU, WAL/redo throughput, and index contention.
- Per-worker `StepExecution.readCount`, `writeCount`, `rollbackCount`, `commitCount`.
- **Distinct** committed business operation IDs, prevented duplicates, and source/output mismatches.

**Never optimize items/sec in isolation.** A fast job that drops items or double-charges customers fails correctness. Measure both **throughput and correctness under realistic faults**.

## 16. Connection Pools and Resource Limits

A worker does not necessarily hold one single connection for the entire job. Readers, writers, transactions, metadata repositories, and HTTP clients can draw from different pools and resources.

~~~text
12 worker threads writing to business DB
  + manager/OLTP connections
  + job repository transactions
  + admin/monitoring connections

If total demand > DB/pool capacity:
  -> pool wait -> timeouts -> retry storm -> throughput drops
~~~

Never blindly equate pool size to `gridSize`. Account for:

1. Actual chunk and partition-worker concurrency.
2. Independent datasources and transaction managers.
3. Whether readers hold cursors/connections outside chunks.
4. Transaction duration and timely connection return.
5. Headroom for OLTP traffic and shared services on the same DB.

Concurrency caps on `TaskExecutor`, `PartitionHandler`, or worker consumers must align with **pool sizing, backpressure, and DB capacity** so batch scaling never starves OLTP workloads.

## 17. Testing Isolation Against Real Databases

Mocked repository unit tests prove nothing about isolation. Transaction anomalies require **at least two independent connections and transactions**, ideally on the production DB engine and version.

### 17.1. Testing `READ_COMMITTED` Visibility Between Two `SELECT`s

Using PostgreSQL Testcontainers or a real test DB:

~~~text
T1: BEGIN READ COMMITTED
T1: SELECT status WHERE id=42 -> NEW

T2: BEGIN
T2: UPDATE orders SET status='CANCELLED' WHERE id=42
T2: COMMIT

T1: SELECT status WHERE id=42 -> CANCELLED
T1: COMMIT
~~~

Coordinate both transactions with latches/barriers so **T2 commits strictly between T1's two `SELECT`s**. Under PostgreSQL `REPEATABLE_READ`, both `SELECT`s in T1 see the older snapshot unless T1 updates that row itself. On Oracle/MySQL/SQL Server, verify exact engine behavior.

### 17.2. Testing Optimistic Locking

Two workers read `version=4`:

~~~text
Worker A: UPDATE ... WHERE version=4 -> updateCount=1
Worker B: UPDATE ... WHERE version=4 -> updateCount=0
~~~

Expected assertions:

- Zero lost updates.
- Worker B **does not** treat `updateCount=0` as success.
- Worker B re-reads the record and decides retry/skip/fail per business rules.
- If an operation event replays, unique business keys remain intact.

### 17.3. Testing Serializable / Write Skew

Have two connections/transactions concurrently:

1. Read the same aggregate invariant.
2. Update two disjoint rows that violate the invariant under snapshot isolation.
3. Run at the target DB's isolation levels.
4. Under `SERIALIZABLE`, assert the invariant holds at the end and at least one transaction aborts/retries cleanly.

**Never write a test expecting both conflicting transactions to commit** and claim serializable worked. Assert both the business invariant and expected concurrency exception.

### 17.4. Testing `SKIP LOCKED` with Two Consumers

Seed 100 `PENDING` queue rows and run two concurrent transactions claiming up to 40 rows each:

- Returned sets for Worker A and B are **disjoint** in the same claim round.
- After commits, `CLAIMED` count matches claimed rows.
- When one claim transaction rolls back, its rows remain claimable by the other worker.
- A worker crashing post-claim is recovered via lease expiration, never stuck `CLAIMED` forever.
- Exercise hot rows and constrained pools to measure real lock waits.

### 17.5. Testing Spring Batch Chunks and Restarts

With a reader using an immutable manifest snapshot, chunk size 200, and a writer guarded by unique operation keys:

1. Run until several chunks commit.
2. Inject a DB failure on the next chunk; verify worker `FAILED` metadata when the repository remains reachable.
3. Restore DB, **restart the exact same `JobInstance`** with identical partition key → range mappings.
4. Verify every expected source key has a valid outcome.
5. Verify unique business effects with zero duplicates after replay.
6. Check `readCount`/`writeCount`/`rollbackCount`, without substituting counters for business-ledger reconciliation.

If an outage hits the **`JobRepository` DB itself**, the framework may fail to persist final status at crash time; test recovery and operational procedures for stale metadata without manually editing DB rows to force restarts.

### 17.6. Concurrency and Failure Test Matrix

| Scenario | What to prove |
| --- | --- |
| Two workers updating same version | Zero lost updates; `updateCount`/conflict handled properly |
| Two workers claiming same queue row | Never two valid owners after atomic claim |
| Worker dies post-claim commit | Lease/recovery prevents orphaned rows |
| Zombie worker runs past lease expiry | Fencing/idempotency blocks stale effects |
| `SERIALIZABLE` transaction aborted | Safe whole-transaction retry, zero skipped items |
| DB deadlock | Bounded rollback/retry, zero duplicate writes |
| Chunk commits then manager loses reply | Replay creates zero extra business operations |
| Restart while inputs mutate | Snapshot/version drift detected rather than silently skipped |
| Overlapping partition ranges | Test flags duplicate source keys even at strict isolation |
| `REPEATABLE_READ` per chunk | Test proves it does **not** create a job-wide snapshot |
| Dual business/repository datasources | Tests crash window and idempotency when commits aren't atomic |
| 16 workers on a small pool | Observes backpressure/timeouts instead of infinite retries |
| SQL update count = 0 | Never treated as silent business success |
| HTTP side effect + DB rollback | Same-key retry/reconciliation never doubles external effects |

## 18. Runbook When Parallel Workloads Hit Locks, Duplicates, or Missing Data

When adding workers slows a job down or corrupts outputs:

1. **Freeze input identity:** capture `JobInstance`, identifying parameters, input snapshot, partition keys, and source ranges.
2. **Verify transactions:** do business DB and `JobRepository` share a datasource or differ? What isolation does the driver actually apply? Are long transactions present?
3. **Read DB errors accurately:** deadlock, serialization failure, lock timeout, pool timeout, or schema error? Never lump these into bad records.
4. **Audit queries:** verify unique deterministic sort keys, half-open ranges, tenant predicates, indexes, and snapshots/watermarks.
5. **Audit claims:** if using work queues, verify atomic claims, check for `SKIP LOCKED` starvation, and confirm lease requeuing.
6. **Audit writers:** verify unique operation keys, optimistic locks/versions, constraint handling, and idempotent external effects.
7. **Inspect metadata:** review `JobExecution`/`StepExecution` statuses, rollback/commit counts, checkpoints, and retry history.
8. **Measure bottlenecks:** track active connections, lock waits, transaction duration, DB CPU/I/O, pool queues, and throughput across worker counts.
9. **Throttle concurrency safely:** never raise `gridSize` when the DB is saturated; apply backpressure and test smaller concurrency.
10. **Recover cleanly:** restart the same `JobInstance` when appropriate, keep the partition plan fixed, reconcile ambiguous effects, and never edit `JobRepository` schema/counters manually.
11. **Reconcile before publishing:** manifest source keys, unique business output keys, skips/filters/quarantines, pending/unknown items, and amounts/checksums must match invariants.
12. **Persist operational learnings:** document DB version/isolation config, retry policies, benchmarks, and fault-injection cases to prevent recurrence.

### When to Choose Higher Isolation

Raise isolation only after identifying an **unprotected invariant** not covered by constraints, versioning, or atomic claims—or when a workload genuinely needs a consistent snapshot **inside one specific transaction**. If the problem is inputs mutating across chunks, the cure is usually **a manifest or snapshot**, not slapping `SERIALIZABLE` on every chunk.

### When to Reduce Workers Instead of Raising Isolation

If lock waits, serialization aborts, pool waits, or WAL/redo I/O climb sharply while items/sec stalls, the bottleneck is already in the database. Lowering concurrency, partitioning by hot keys, tuning indexes/queries, shortening transactions, or switching to staging/merge pipelines will help far more.

## 19. Case Study Exercise

A job ingests **3 million transactions** split across 12 partitions. Each worker uses `chunk(500)` and pages `orders WHERE status='NEW'`, while OLTP continuously flips `NEW → PAID`. Operations observes:

- Several orders are missing from output even though job-wide `readCount` looks high.
- Two workers both update `account_balance` from previously `SELECT`ed values, causing lost updates.
- Setting `SERIALIZABLE` on all chunks triggers heavy serialization failures and drops throughput.
- A worker restarts after the target DB committed, before `JobRepository` saved the latest checkpoint.
- Because the manager uses `isolation-level-for-create=SERIALIZABLE`, the team assumes all workers already run at serializable.

**Questions:**

1. Why does `READ_COMMITTED` with paging on a live mutating OLTP table shift the input set?
2. Does `REPEATABLE_READ` on each chunk create one consistent snapshot across all 3 million rows?
3. How should queries and inputs change so every worker processes a fixed dataset?
4. How do you stop lost updates without running every operation at `SERIALIZABLE`?
5. Why doesn't `JobRepository`'s create-isolation setting govern the business writer's isolation?
6. When a chunk commits before the checkpoint saves, what prevents duplicate side effects?
7. What metrics and tests would you run to pick worker count, chunk size, and isolation levels?

**Answer guidelines:** Paging over mutating rows never guarantees an immutable set; use a materialized manifest/staging snapshot or a watermark with explicit version rules. `REPEATABLE_READ` only freezes visibility within the **current transaction**, never across chunks. Prevent lost updates with `UPDATE ... WHERE version = :expected`, atomic SQL updates, and unique business operation keys; for multi-row invariants, consider a **narrow** `SERIALIZABLE` transaction with retries. Repository create-isolation is a separate metadata setting. Worker replays require idempotent writers and reconciliation. Measure lock waits, rollbacks/serialization failures, pool waits, throughput, missing/duplicate business IDs, and test crash windows.

## References

- [Spring Batch Reference — Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): transaction boundaries and chunk commits.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints and `ItemStream`.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, partitioning.
- [Spring Batch Reference — JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): repository configuration and isolation on creation.
- [Spring Batch Reference — Metadata Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): `BATCH_STEP_EXECUTION` and metadata tables.
- [Spring Framework Reference — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): `@Transactional`, propagation, isolation, and transaction managers.
- [Spring Framework API — TransactionDefinition](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/TransactionDefinition.html): Spring isolation constants.
- [PostgreSQL Documentation — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` in PostgreSQL.
- [PostgreSQL Documentation — SELECT / Locking Clause](https://www.postgresql.org/docs/current/sql-select.html): `FOR UPDATE SKIP LOCKED` and limitations.
- [MySQL InnoDB — Transaction Isolation Levels](https://dev.mysql.com/doc/refman/8.4/en/innodb-transaction-isolation-levels.html): InnoDB MVCC and locking differences.

> **Remember:** **Isolation levels control transaction behavior—they are not a "make the whole job safe" toggle.** In parallel Spring Batch jobs, define clear chunk and repository boundaries, keep input snapshots and partition plans stable, apply atomic claims, optimistic locking, and unique business keys for required invariants, bound retries on conflicted transactions, and measure real database contention. Never trade away correctness for throughput, and never assume `SERIALIZABLE` on one DB transaction guarantees exactly-once across distributed side effects.
