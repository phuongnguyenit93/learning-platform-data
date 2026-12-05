# Deadlocks During Concurrent Updates in Spring Batch

## Lesson Objectives

When a Spring Batch job moves from single-threaded execution to a multi-threaded step, parallel steps, local partitioning, or multiple worker JVMs, database writes execute **concurrently**. A job that ran cleanly in sequence can suddenly start throwing deadlock errors, rolling back chunks, looping on retries, or missing SLAs when multiple workers update overlapping records.

**A deadlock during concurrent updates** occurs when transactions hold locks needed by other transactions and form a **circular wait dependency**, leaving none of the involved transactions able to progress. The database typically detects the cycle and aborts one transaction to break it. This is not simply a "slow database," nor is it reliably cured by enlarging the JDBC connection pool.

This lesson belongs to the **Database scaling** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module covers scaling Spring Batch for large data workloads with multi-threaded steps, parallel steps, partitioning, and distributed architectures while profiling bottlenecks, ensuring thread safety, handling retries/restarts, operating jobs, and matching architecture to real resources.

After this lesson, you will be able to:

- Distinguish **deadlocks**, lock waits, lock timeouts, serialization failures, and optimistic locking conflicts.
- Use a wait-for graph to explain why two concurrent `UPDATE` workers can cross-lock.
- Understand how row locks, indexes, foreign keys, uniqueness, and isolation levels influence deadlocks.
- Spot risks across chunk transactions, overlapping partitions, and hot-row contention.
- Design **consistent lock ordering**, short transactions, and clear data ownership boundaries.
- Configure retries and backoff at the **right transaction boundary** in Spring Batch 5.x.
- Avoid confusing retry, skip, restart, and idempotency; protect external side effects on retry.
- Build a deterministic deadlock reproduction with two database sessions and integration tests.
- Use logs, metrics, and DB diagnostics to investigate and reduce deadlocks without sacrificing data correctness.

## 1. What Is a Deadlock?

Suppose a batch business step must update both `account_id=10` and `account_id=20`:

~~~text
Transaction A:
  holds lock on account 10
  waits for lock on account 20

Transaction B:
  holds lock on account 20
  waits for lock on account 10
~~~

Neither transaction can release its lock before finishing, yet both wait on each other.

~~~mermaid
flowchart LR
    A["Tx A holds row 10"] -->|"Waits for row 20"| B["Tx B holds row 20"]
    B -->|"Waits for row 10"| A
~~~

This is a **wait-for cycle**. In databases with deadlock detection, the engine picks one transaction as the **victim**, rolling it back or returning an error forcing the application to roll back. The surviving transaction can then proceed.

### Distinguishing from Normal Lock Waits

~~~text
Tx A holds row 10, executing normally
Tx B waits for row 10
Tx A commits → Tx B can proceed
~~~

Waiting on a lock is **not necessarily a deadlock** when there is no dependency cycle. Lock waits become problematic when latency exceeds budgets or cycles form; each case demands different remediation.

## 2. Deadlock Conditions and the Wait-For Graph

Four classic conditions explain resource deadlocks:

1. **Mutual exclusion:** locks prevent conflicting operations from holding the resource simultaneously.
2. **Hold and wait:** a transaction retains one lock while requesting another.
3. **No preemption:** another transaction cannot forcibly steal a held lock; release requires commit, rollback, or DB abort.
4. **Circular wait:** a closed chain of transactions wait on one another.

In databases, the practical focus is **cycles among incompatible lock requests**, which can span more than two transactions.

~~~mermaid
flowchart LR
    T1["Tx 1"] -->|"waits for lock held by"| T2["Tx 2"]
    T2 -->|"waits for lock held by"| T3["Tx 3"]
    T3 -->|"waits for lock held by"| T1
~~~

**Diagnosis:** two transactions waiting on the same row is not a deadlock if the holder isn't waiting on anyone. Deadlocks depend on the **wait-for relationship**, not merely blocked session counts.

In practice, databases acquire varied lock types (row, table, index/key-range, advisory, metadata); not every wait maps neatly to a single row lock.

## 3. Reproducing a Deadlock with Two PostgreSQL Sessions

Create a table in a **dedicated test database**:

~~~sql
CREATE TABLE account_balance (
    account_id BIGINT PRIMARY KEY,
    balance_cents BIGINT NOT NULL
);

INSERT INTO account_balance (account_id, balance_cents)
VALUES (10, 100000), (20, 200000);
~~~

Open **two independent SQL connections** (Session A and Session B) and interleave the following statements.

Session A:

~~~sql
BEGIN;

UPDATE account_balance
SET balance_cents = balance_cents - 100
WHERE account_id = 10;
-- Holds lock on row account_id=10
~~~

Session B:

~~~sql
BEGIN;

UPDATE account_balance
SET balance_cents = balance_cents + 100
WHERE account_id = 20;
-- Holds lock on row account_id=20
~~~

Next, in Session A:

~~~sql
UPDATE account_balance
SET balance_cents = balance_cents + 100
WHERE account_id = 20;
-- Blocks because Session B holds row 20
~~~

While Session A is blocked, run in Session B:

~~~sql
UPDATE account_balance
SET balance_cents = balance_cents - 100
WHERE account_id = 10;
-- Creates wait cycle: A waits for B, B waits for A
~~~

PostgreSQL detects the cycle and aborts **one of the two** transactions with a deadlock error, typically SQLSTATE `40P01`. After the error, the victim transaction must roll back/clean up per driver and transaction manager rules; the other transaction can proceed.

### Notes for Safe Reproduction

- You must use **two separate database sessions/transactions**; running all SQL sequentially on one connection will not reproduce a deadlock.
- Never run this in production; it can stall real traffic.
- Do not assume Session A is always chosen as the victim. The engine decides based on runtime state and detector timing.
- If a statement times out before the deadlock detector runs, you may receive a timeout error instead of `40P01`.
- After a transaction fails, roll it back cleanly before retrying the entire appropriate **transaction unit**.
- With real data changes, only the surviving committed transaction takes effect; reset fixtures or roll back properly afterward.

## 4. How Deadlocks Differ from Other Concurrency Errors

| Phenomenon | Characteristics | Appropriate response |
| --- | --- | --- |
| **Deadlock** | Circular lock wait; DB picks a victim | Fix lock order/transactions; run bounded whole-transaction retries |
| **Lock wait** | Waiting while the lock holder can finish normally | Shorten lock duration; profile SQL and contention |
| **Lock timeout** | Wait exceeded cap; not necessarily a cycle | Investigate blocker, timeout thresholds, and transaction sizing |
| **Serialization failure** | DB cannot preserve a serializable schedule | Retry transaction safely with idempotent side effects |
| **Optimistic locking conflict** | Row version changed prior to `UPDATE` | Resolve version conflict per business policy |
| **Unique constraint violation** | Two requests insert the same key | Handle duplicate keys/idempotency; never retry blindly |
| **Connection acquisition timeout** | Failed to borrow a connection from pool | Check pool/downstream capacity; do not assume deadlock |
| **Application deadlock** | Java threads holding monitors/mutexes wait on each other | Fix JVM lock ordering; DB detector cannot see this |

**An error message containing "lock" does not automatically mean deadlock.** Over-broad catch-and-retry policies on every SQL exception can create retry storms against permanent data errors.

## 5. Row Locks, Indexes, and Foreign Keys Can Form Wait Cycles

Two direct `UPDATE`s on two rows are easy to picture, yet in production deadlocks also arise when:

- Two writers update multiple rows in **different orders**.
- An `UPDATE` modifies indexed keys or updates multiple index entries.
- Two transactions concurrently `INSERT`/`UPSERT` the same business key.
- Foreign-key validation acquires locks/waits on parent records.
- Triggers fire hidden `UPDATE`s on secondary tables unseen in application SQL.
- Cascading updates/deletes touch shared related records.
- Transactions acquire advisory locks or higher lock modes alongside row locks.
- Certain DBs/isolation levels acquire gap or key-range locks during range scans.

**DBMS caveat:** PostgreSQL and MySQL/InnoDB locking behave differently. PostgreSQL uses row-level tuple locks and predicate locking for relevant isolation levels; InnoDB uses record, gap, and next-key locks depending on access paths and isolation. Never treat PostgreSQL locking descriptions as universal rules for MySQL or SQL Server.

### Why Indexes Matter

An unindexed `UPDATE` can scan many rows, burn resources, lengthen transactions, and in some engines/plans broaden lock footprints unexpectedly. Indexes locate target rows faster, yet **they do not guarantee deadlocks disappear**, because cycles still stem from lock ordering and overlapping transactions.

## 6. Isolation Levels Are Not a "Disable Deadlocks" Switch

Isolation levels (`READ_COMMITTED`, `REPEATABLE_READ`, `SERIALIZABLE`) govern consistency guarantees and conflict handling:

- `READ_COMMITTED` can shorten certain read/lock lifetimes depending on the DBMS, yet concurrent `UPDATE`s on shared rows can still deadlock.
- `REPEATABLE_READ` differs fundamentally between PostgreSQL and MySQL; never equate them.
- `SERIALIZABLE` enforces stricter scheduling, raising **serialization failures** that require retries.
- MVCC snapshots let reads avoid blocking writes, yet conflicting `UPDATE`s still serialize on locks.

**Never raise isolation to `SERIALIZABLE` solely to fix deadlocks.** Stricter isolation may be needed for business invariants, yet it increases aborts and demands whole-transaction retries.

Separate two questions: **what business consistency level is mandatory?** and **how do we minimize lock-cycle risk?**

## 7. How Spring Batch Chunk Transactions Interact with Deadlocks

In chunk-oriented processing, a worker typically:

1. Reads a group of items via `ItemReader`.
2. Normalizes/filters via `ItemProcessor`.
3. Writes the group via `ItemWriter`.
4. Commits the chunk through the transaction manager.
5. Persists progress/checkpoints to `JobRepository` per the `Step`/`ItemStream` contract.

~~~mermaid
flowchart LR
    R["Read items"] --> P["Process"]
    P --> W["Write chunk"]
    W --> C{"Commit"}
    C -->|Success| CP["Checkpoint / progress"]
    C -->|Deadlock victim| RB["Rollback"]
    RB --> RET["Retry / fail per policy"]
~~~

A deadlock in the writer can **roll back the entire chunk transaction**. When retries are configured, Spring Batch replays the affected scope per fault-tolerant semantics; reader/processor/writer invocation counts may differ from committed business rows.

### Do Not Misunderstand Checkpoint Atomicity

Atomicity between metadata checkpoints and business writes depends on the transaction manager, `DataSource`, and repository/step configuration. When metadata and business DBs use separate resource managers, never assume distributed atomic commits.

On job restart, rely on **`JobRepository`/`ExecutionContext` combined with business DB state**—never treat a log line saying "read 500 items" as a guaranteed checkpoint.

### When Can SQL Deadlocks Hit the Reader?

Readers using cursors, paging, or locking queries can participate in wait cycles too. Never assume deadlocks only hit writers: `SELECT ... FOR UPDATE` readers, lookup updates, or listeners can also hold or wait on locks.

## 8. Scaling Patterns Most Likely to Trigger Deadlocks

| Pattern | Concurrency unit | Deadlock risk |
| --- | --- | --- |
| **Multi-threaded step** | Multiple chunk threads in one `StepExecution` | Shared reader/writer state; chunks updating overlapping keys out of order |
| **Parallel steps** | Concurrent `StepExecution`s in a flow | Two steps updating dependent tables/rows in opposite orders |
| **Local partitioning** | Multiple worker `StepExecution`s in one JVM | Range overlaps, hot keys, shared summary tables |
| **Remote partitioning** | Worker `StepExecution`s across JVMs | Separate heaps, yet still contending on the same DB rows/indexes/locks |
| **Remote chunking** | Chunk requests dispatched over a broker | Out-of-order chunk execution, redeliveries, writer lock contention |
| **Multiple `JobInstance`s** | Concurrent jobs for the same business date | Not one job, yet still writing to shared target tables |

**Thread and JVM boundaries are not data boundaries.** Two workers in separate containers can still collide on the same account, invoice summary, or partition metadata row.

Even a "disjoint input partition" pipeline can deadlock if every partition updates a **shared summary table**, foreign-key parent row, or hot index key.

## 9. Most Common Root Cause: Inconsistent Lock Ordering

Suppose two chunks contain the same two account IDs in opposite input order:

~~~text
Chunk A: [account 10, account 20]
Chunk B: [account 20, account 10]
~~~

If the writer issues updates in input list order, they can form a wait cycle. The foundational fix is enforcing **one global canonical order** when locking resources:

~~~text
Shared convention:
  ascending account_id
  parent table before child table
  within same table, ascending ID
~~~

When transactions acquire locks across shared resources in one consistent order, lock-inversion cycles between those paths drop dramatically.

### Ordering Must Cover Indirect Steps Too

Sorting items inside a single writer is insufficient if:

- An `AFTER UPDATE` trigger writes another table in arbitrary order.
- Foreign keys or cascades acquire secondary locks.
- Two distinct code paths lock two tables in opposite orders.
- Query plans or batch drivers execute row updates differently than assumed.
- Another part of the application updates the same tables outside the batch writer.

**Lock ordering is a cross-codebase design rule**, not just a local `Collections.sort`.

## 10. Java Example: Writer Updating in Ascending ID Order

Spring Batch 5.x example with an `ItemWriter<InvoiceUpdate>` writing to PostgreSQL. The goal is **ordering business keys before issuing SQL** inside the step-managed transaction.

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;
import org.springframework.jdbc.core.JdbcTemplate;

record InvoiceUpdate(long invoiceId, long amountCents) {}

public final class OrderedInvoiceWriter
        implements ItemWriter<InvoiceUpdate> {

    private final JdbcTemplate jdbc;

    public OrderedInvoiceWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void write(Chunk<? extends InvoiceUpdate> chunk) {
        List<InvoiceUpdate> updates =
                new ArrayList<>(chunk.getItems());

        updates.sort(
                Comparator.comparingLong(InvoiceUpdate::invoiceId));

        for (InvoiceUpdate row : updates) {
            jdbc.update(
                """
                UPDATE invoice_summary
                SET amount_cents = ?
                WHERE invoice_id = ?
                """,
                row.amountCents(),
                row.invoiceId());
        }
    }
}
~~~

### Why Copy the List?

Avoid mutating `Chunk.getItems()` in place; copying preserves the original chunk order if downstream listeners or fault-tolerance logic depend on it. The writer also keeps no mutable `currentInvoice` or `List` in singleton fields.

### Limitations of This Example

- Keyed SQL `UPDATE` is valid only when each `InvoiceUpdate` is a **final value snapshot**; additive deltas require idempotency and business ordering.
- Repeated updates to the same key inside one chunk need a rule selecting the winning version/value before execution.
- Looping `jdbc.update` causes many round trips; production code can use JDBC batching, staging tables, or stored procedures **after verifying execution order and locking**.
- Application-level ordering does not guarantee triggers, foreign keys, or query plans acquire every internal lock in that order.
- This snippet omits `Step`, `DataSource`, `Job`, and transaction wiring.
- If a record is missing, `jdbc.update` returns `0`; the app must decide whether a missing row is an error or valid no-op.

**Testing against a real DB** remains essential. Lock ordering reduces deadlock probability; it is not an absolute proof that deadlocks can never occur.

## 11. Non-Overlapping Partition Ranges Can Still Share Hot Keys

Suppose a `Partitioner` splits `invoice_id` as:

~~~text
p0: [1, 500001)
p1: [500001, 1000001)
p2: [1000001, 1500001)
p3: [1500001, 2000001)
~~~

Half-open `[fromInclusive, toExclusive)` ensures each invoice belongs to one partition. Yet if every writer also executes:

~~~sql
UPDATE daily_summary
SET total_cents = total_cents + :delta
WHERE business_date = :businessDate;
~~~

Then all four partitions contend over **the exact same `daily_summary` row**. Worse, if one writer locks invoice rows then updates `daily_summary`, while another transaction locks `daily_summary` then touches invoice rows, deadlocks emerge.

### Restructuring Options

- Write detailed records independently by `invoice_id`.
- Compute partial sums per partition or shard, then merge in a **final step**.
- If atomic increments on summaries are unavoidable, keep transactions brief and align lock ordering.
- Enforce uniqueness/idempotency across chunk retries.
- Verify whether DB partitioning or aggregation resolves the hot row rather than merely tweaking partition counts.

**Never split a single business key across partitions** if business rules demand ordered updates without proper sequencing or merge logic.

## 12. Data Loss from Bad Range Bounds Is Not a Deadlock

Two partitions with faulty boundaries:

~~~text
p0: id BETWEEN 1 AND 500000       -- inclusive
p1: id BETWEEN 500000 AND 1000000 -- inclusive, overlaps id 500000
~~~

Both can update `invoice_id=500000`, raising contention and duplicates. However, **overlap alone does not prove a deadlock**; a deadlock still requires a circular lock wait.

Enforce clean half-open boundaries:

~~~sql
SELECT invoice_id, amount_cents
FROM invoice_source
WHERE invoice_id >= :fromInclusive
  AND invoice_id <  :toExclusive
ORDER BY invoice_id;
~~~

`Partitioner` tests must verify the union covers the input with zero gaps or overlaps and keeps partition names stable on restart.

**Never rely on total `readCount` alone.** Two partitions can duplicate ten records while skipping ten others, leaving total counts deceptively exact.

## 13. `UPDATE`/`UPSERT` on the Same Key Is Not Automatically Retry-Safe

In remote chunking or remote partitioning, the same business event can arrive twice after timeouts or broker redeliveries. Deadlock retries also re-invoke processors and writers.

Distinguish two side-effect shapes:

**State assignment (snapshot):**

~~~sql
INSERT INTO invoice_projection
    (invoice_id, source_version, normalized_amount_cents)
VALUES (:id, :version, :amount)
ON CONFLICT (invoice_id)
DO UPDATE SET
    source_version = EXCLUDED.source_version,
    normalized_amount_cents =
        EXCLUDED.normalized_amount_cents
WHERE invoice_projection.source_version
      < EXCLUDED.source_version;
~~~

In PostgreSQL, this works when events carry **complete snapshots**, versions increase monotonically, and intermediate deltas aren't needed. Equal versions with differing payloads require **conflict detection**, never silent ignores.

**Cumulative arithmetic (delta):**

~~~sql
UPDATE account_balance
SET balance_cents = balance_cents + :delta
WHERE account_id = :accountId;
~~~

This statement is **not idempotent** if replayed. Use an event ledger with a unique constraint inside **the exact same DB transaction** as the balance update, plus payload conflict checks.

Deadlock retries are safe only when the prior transaction genuinely rolled back completely. Broker redelivery or restarts can happen **after a prior commit**—a separate risk requiring independent business idempotency.

## 14. Never Hold Database Locks While Waiting on the Network

Anti-pattern:

~~~text
BEGIN transaction
  SELECT/UPDATE account 10 (holds lock)
  call HTTP API waiting 15 seconds
  UPDATE account 20
COMMIT
~~~

During that 15-second HTTP stall, other workers block. If another worker holds row 20 and wants row 10, deadlocks become likely.

Improvements:

- Perform read-only HTTP lookups **before** opening the write transaction when rules permit.
- Keep DB transactions tight, executing only required atomic SQL.
- Offload external side effects via outbox/inbox patterns or idempotent/reconciled workflows.
- Enforce HTTP client timeouts and backpressure; never hold JDBC connections waiting indefinitely.
- Minimize simultaneously held resources.

**Never simply push an HTTP call outside the transaction and declare exactly-once.** If the API mutates external state, handle cases where the API succeeded while the DB rolled back or vice versa.

## 15. Chunk Size Governs Lock Lifetime and Retry Cost

Let chunk size be `N`. Large chunks cut transaction count and boost JDBC batching, yet they also:

- Hold many row locks simultaneously.
- Lengthen time from first lock acquisition to commit.
- Raise overlap probability between concurrent transactions.
- Inflate rollback and retry work on deadlocks.
- Increase buffer/payload heap usage.
- Obscure progress on stalled workers.

Smaller chunks release locks sooner at the cost of more commits, metadata writes, and potential throughput drops.

| Configuration | Typical impact | Risk |
| --- | --- | --- |
| Chunk 50 | Short transactions, few row locks | High commit overhead |
| Chunk 500 | Balances latency and commit overhead | Needs benchmarking |
| Chunk 5,000 | Fewer commits, strong JDBC batching | Long lock holds, costly rollbacks |
| Chunk 50,000 | Huge transactions | Severe WAL/undo/lock/resource pressure |

This table shows directional trade-offs, **not universal thresholds**. For indexed 1 ms updates, chunk 5,000 might fly; with hot rows or slow callbacks, even chunk 50 can crawl.

**Method:** freeze the dataset and measure deadlocks per 1,000 commits, useful throughput, p95 chunk latency, lock waits, rollbacks, and DB metrics before and after every change.

## 16. Larger Connection Pools Do Not Solve Wait Cycles

Suppose a worker JVM has 8 handler threads and HikariCP max 4 connections; threads wait on connections. Raising the pool to 16:

- Cuts JDBC borrow waits.
- Yet increases concurrent SQL transactions holding locks.
- Under hot-row contention, deadlocks and lock waits can actually climb.
- Cluster-wide connections multiply as JVMs autoscale.

Configuration ceiling formula:

\[
C_{\mathrm{worker,total}}=P\times C_{\mathrm{pool,max}}
\]

With 12 worker JVMs and pool max 12:

\[
12\times12=144\text{ potential connections}
\]

Also add managers, `JobRepository`, and other services. Keeping configured connections below DB `max_connections` does not prove DB I/O or locks can sustain the concurrency.

### How to Size Pools and Concurrency

1. Determine whether the DB has headroom or is saturated.
2. Monitor Hikari active/idle/pending and acquire latency.
3. Monitor DB lock waits, deadlocks, and transaction durations.
4. Step concurrency up incrementally.
5. If useful throughput stalls while lock waits climb, lower concurrency or fix SQL/hot keys.
6. Never change pool size, chunk size, indexes, and worker count at once and guess the cause.

## 17. `SELECT ... FOR UPDATE`, Lock Ordering, and `SKIP LOCKED`

Sometimes applications pre-lock rows in deterministic order:

~~~sql
BEGIN;

SELECT account_id
FROM account_balance
WHERE account_id IN (10, 20)
ORDER BY account_id
FOR UPDATE;

-- After acquiring locks per policy and query plan
-- execute UPDATEs on the identified records

COMMIT;
~~~

Still, treat this SQL as a **technique to verify against real plans and engines**: planners, locking semantics, triggers, foreign keys, and other SQL in the transaction can still alter actual lock acquisition order. Never treat `ORDER BY ... FOR UPDATE` as mathematical proof against all deadlocks.

### What Is `SKIP LOCKED` For?

In supported DBs, `FOR UPDATE SKIP LOCKED` grabs **currently unlocked rows** so queue-style consumers don't block each other:

~~~sql
SELECT task_id
FROM work_queue
WHERE state = 'PENDING'
ORDER BY task_id
FOR UPDATE SKIP LOCKED
LIMIT 100;
~~~

Limitations:

- Requires a proper claim transaction/protocol so two workers don't grab the same task after locks release.
- `SKIP LOCKED` returns **an inconsistent partial view** relative to a global snapshot—fitting queue claims, never arbitrary batch scans required to read **every** invoice in a snapshot.
- Locked rows skipped in one pass need lease/revisit/recovery mechanisms.
- Offers no strict fairness or business ordering when workers process out of order.
- Cannot cure deadlocks caused later when writers lock multiple tables.

**Never slap `SKIP LOCKED` onto a partitioned reader and treat skipped work as done.** Prove coverage, checkpoints, and restartability.

## 18. SQLSTATE and Exception Classification

Depending on DBMS and driver, the same error surfaces differently:

| DBMS | Common indicators | Must distinguish |
| --- | --- | --- |
| PostgreSQL | SQLSTATE `40P01` = deadlock detected | `40001` = serialization failure; `55P03` = lock not available; `57014` = query canceled/statement timeout |
| MySQL / InnoDB | Error code `1213` typically deadlock, SQLSTATE often `40001` | Error `1205` typically lock wait timeout; depends on driver/version |
| SQL Server | Error number `1205` = deadlock victim | Distinct from lock timeout or client-side timeout |
| Oracle | `ORA-00060` = deadlock detected | Distinct from `ORA-00054` resource busy (`NOWAIT`) |

These codes are common examples; **never write generic logic matching raw `1205`** because SQL Server `1205` is a deadlock while MySQL/InnoDB `1205` is usually a lock wait timeout.

Spring JDBC translates errors per driver and DB vendor into exceptions like `DeadlockLoserDataAccessException`, `CannotAcquireLockException`, and subclasses of `PessimisticLockingFailureException`. Verify the exact exception class emitted by your DB, driver, and Spring Framework version.

### Safe Classification Guidelines

- Log SQLSTATE/vendor codes, exception class, and transaction phase.
- Retry only allow-listed retryable errors per *policy*—never catch and retry all `SQLException`s.
- Test what translated `Throwable` actually reaches the fault-tolerant step.
- Never infinitely retry unique constraint or data validation failures.
- When commit outcomes are indeterminate, treat state as **`UNKNOWN`** rather than assuming rollback.

## 19. Deadlock Victims Must Roll Back Before Retrying

Once a database reports a deadlock, that transaction generally cannot continue cleanly. In PostgreSQL, any statement error puts the transaction into an aborted state requiring rollback before further work.

~~~mermaid
flowchart TD
    W["Writer UPDATE"] --> R{"SQL result"}
    R -->|Commit OK| C["Chunk COMMITTED"]
    R -->|Deadlock| RB["Rollback transaction"]
    RB --> F{"Retryable + budget left?"}
    F -->|Yes| B["Backoff + new transaction"]
    B --> W
    F -->|No| FAIL["Step FAILED / other policy"]
~~~

### Why Retrying a Single Statement Is Broken

Suppose a writer inserted row A, then deadlocked updating row B. Retrying only the `UPDATE` on row B inside the failed transaction—without rolling back and replaying the full **atomic unit**—breaks consistency between A and B.

Spring Batch provides chunk transactions and fault-tolerant retries, provided you configure **the transaction manager, writer, and exception allow-list** properly. Never put a `while (retry)` loop inside a writer keeping an aborted transaction alive.

### Watch Processors with Side Effects

If a processor sends emails or calls external APIs outside the DB transaction before the writer deadlocks, chunk retries re-invoke those external calls. Move side effects to an outbox/idempotent stage and audit re-execution semantics. Processor re-invocation does not mean the DB transaction committed twice—track each resource separately.

## 20. Configuring Deadlock Retries in Spring Batch 5.x

Spring Batch supports fault-tolerant chunk steps. For deadlocks classified as **transient and rollback-safe**, enable bounded retries on the verified Spring JDBC exception types.

Example for Java 17, Spring Batch 5.x, Spring Framework 6.x:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.dao.CannotAcquireLockException;
import org.springframework.dao.DeadlockLoserDataAccessException;
import org.springframework.retry.backoff.ExponentialBackOffPolicy;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step updateInvoiceStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<InvoiceUpdate> reader,
        ItemWriter<InvoiceUpdate> writer) {

    ExponentialBackOffPolicy backoff =
            new ExponentialBackOffPolicy();

    backoff.setInitialInterval(200L); // ms
    backoff.setMultiplier(2.0);
    backoff.setMaxInterval(3000L);    // ms

    return new StepBuilder("updateInvoiceStep", jobRepository)
            .<InvoiceUpdate, InvoiceUpdate>chunk(
                    200, transactionManager)
            .reader(reader)
            .writer(writer)
            .faultTolerant()
            .retry(DeadlockLoserDataAccessException.class)
            .retry(CannotAcquireLockException.class)
            .retryLimit(3)
            .backOffPolicy(backoff)
            .build();
}
~~~

### Explanation and Caveats

- `chunk(200, transactionManager)` defines the chunk transaction boundary.
- `faultTolerant()` enables retry/skip support on the step builder.
- `retry(...)` allow-lists retryable exception classes; **verify the exact classes thrown** by your DB/driver setup.
- `retryLimit(3)` caps attempts per Spring Retry/Spring Batch semantics. Test exact invocation counts on your version and retry configuration; never assume a SQL statement runs exactly three times in every path.
- Backoff paces retries; numbers here are illustrative, not universal production defaults.
- **Never configure `skip` for deadlocks as a routine way to "get the job to complete."** Skipping drops required records.
- This snippet omits reader/writer/Job beans, `DataSource`, schema, and full project configuration.
- Accurate transaction retry semantics depend on writer, reader state, metadata, and Step configuration; integration-test against a real DB.

### Why Avoid Manual Retries Inside the Writer?

Never catch a deadlock inside the writer and re-run `jdbc.update` on the same PostgreSQL transaction already flagged as aborted. Let Spring Batch and the transaction manager finish rolling back and retry the **well-defined unit of work**.

When writers invoke nested transactions or external services that do not roll back with the DB, audit every boundary rather than assuming full rollback.

## 21. Backoff, Jitter, and System-Wide Retry Budgets

If 20 workers deadlock together and retry immediately with zero delay, they collide again. Exponential backoff spreads retries out.

Illustrative delay sequence:

~~~text
Attempt 1: immediate
Attempt 2: wait ~200 ms
Attempt 3: wait ~400 ms
Subsequent attempts (if policy allows): grow up to cap
~~~

**Jitter** adds bounded randomness so workers don't wake up in lockstep. A plain `ExponentialBackOffPolicy` does not add jitter merely by setting a multiplier; if jitter is needed, pick a jitter-capable policy and test its bounds.

### Multi-Layer Retry Budgets

| Layer | Why it might retry | Guardrail |
| --- | --- | --- |
| Spring Batch chunk | Transaction deadlock | Bounded retry post-rollback |
| Spring Integration handler | Request handling error | Do not nest unboundedly around chunk retries |
| Broker | Worker died before ACK | Redelivery may hit an already-committed request |
| Manager | Reply timeout | Never assume business transaction didn't commit |
| Job restart | `StepExecution FAILED` | Preserve inputs/checkpoints; enforce idempotency |
| JDBC client / driver | May have internal retries depending on config | Know exact driver/SDK behavior |

Two layers each allowing 3 attempts can trigger far more writer calls than operators anticipate. **Verify effective attempt counts from actual configuration** rather than assuming simple multiplication across callbacks and commit policies.

### Coordinate Timeouts End-to-End

Backoff windows must fit inside chunk, job, and broker delivery deadlines. If the manager times out a request at 5 seconds while a worker retries with backoff for 30 seconds, the manager marks a timeout before the worker finishes.

Align `retry budget`, transaction timeouts, message visibility/ACKs, request-reply timeouts, and worker shutdown grace periods into one coherent policy.

## 22. Skip vs. Retry vs. Restart: Three Distinct Concepts

**Retry** re-executes work likely to succeed once transient contention clears. **Skip** bypasses bad items per data policy. **Restart** resumes a failed `JobInstance` using persisted metadata and checkpoints.

| Situation | Typical policy | Why |
| --- | --- | --- |
| Transient writer deadlock | Bounded chunk/transaction retry | Data is valid; only hit lock contention |
| Prolonged DB connection outage | Short retry, then controlled fail/restart | Avoid hanging workers indefinitely |
| Permitted malformed input | Audited skip / quarantine | Retries won't fix corrupt syntax |
| Fixed business constraint violation | Fail or quarantine per rules | Retries won't make invalid data valid |
| Worker dies post-commit before ACK | Idempotency + reconciliation/recovery | Unclear whether work already applied |
| Exhausted deadlock retries | Step `FAILED`, alert, restart when ready | Never silently assume items processed |

### Be Careful with Counters

- Listener-observed `retryCount` may differ from transaction rollback counts.
- `writeCount` does not necessarily equal writer invocations; it follows Step execution semantics.
- `readCount` and `writeCount` diverge due to filters and skips.
- `JobExecution COMPLETED` never replaces business reconciliation.

**Never attach a `skipPolicy` for `DeadlockLoserDataAccessException` just to force completion.** Doing so silently drops valid transactions.

## 23. Designing Writers to Prevent Duplicate Side Effects on Retry

A resilient writer handles at least two retry paths:

**Path A — Deadlock rollback:** the uncommitted DB transaction rolls back, and the chunk replays.

**Path B — Post-commit redelivery/restart:** the DB committed, yet the manager/broker missed the reply, so the same event arrives again.

Path B is not solved by "deadlocks roll back." It demands **durable idempotency**.

Ledger example:

~~~sql
CREATE TABLE applied_event (
    event_id UUID PRIMARY KEY,
    payload_hash CHAR(64) NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE account_balance (
    account_id BIGINT PRIMARY KEY,
    balance_cents BIGINT NOT NULL
);
~~~

Inside one DB transaction:

1. Claim the `event_id` via unique constraint / atomic insert.
2. If the ID exists, verify `payload_hash` matches; for valid duplicates, skip applying the delta again.
3. If new, apply `balance = balance + delta` once.
4. Commit both ledger and balance update **in the same transaction**.
5. On deadlock, roll back both and let the framework retry cleanly.

Never run `SELECT event_id` followed by `INSERT` **without a unique constraint**: two workers can both see absent and apply the delta twice.

### Ordering Within Ledgers

If events carry sequential deltas per account, per-event idempotency alone does not guarantee **ordered execution**. Depending on business rules, enforce sequence guards, per-key serialization, or proven commutative aggregations.

### HTTP Side Effects

If a writer also calls a payment API, PostgreSQL transactions will not roll back the API call. Use API idempotency keys, outboxes/inboxes, or reconciliation—never blindly resend a payment request because a later SQL statement deadlocked.

## 24. Optimistic Locking and Isolation by Business Version

To shorten row-lock hold times on suitable workloads, use **optimistic concurrency control** when business rules permit conflict detection and retries.

Versioned projection update example:

~~~sql
UPDATE invoice_projection
SET normalized_amount_cents = :amount,
    source_version = :nextVersion
WHERE invoice_id = :invoiceId
  AND source_version = :expectedVersion;
~~~

If affected rows = 0:

- The version may have advanced.
- The row may not exist.
- The event may be duplicate or stale.

Classify all three outcomes explicitly; never loop infinitely retrying with an obsolete version.

### Does Optimistic Locking Eliminate Deadlocks?

**No.** `UPDATE` still acquires write locks. Optimistic concurrency catches stale writes and can avoid long pre-read locks, yet concurrent writers, indexes, foreign keys, and triggers can still deadlock.

### When to Use It

- Snapshot/versioned projections.
- Low conflict rates.
- Business logic can safely reload the latest version and recompute.
- Clear conflict rules that never drop delta events.

On a continuously mutated hot account, optimistic retries can degrade into an **optimistic retry storm**. Use key-based sharding, per-key ordering, queue partitioning, or proper atomic updates instead.

## 25. Reducing Contention Through Data Architecture

Architectural fixes usually outperform enlarging connection pools:

| Measure | When effective | What to verify |
| --- | --- | --- |
| **Partition by business key** | Keys are independent | No hidden cross-partition updates |
| **Range / ID partitioning** | Stable dataset bounds | Disjoint bounds; no shared hot rows outside range |
| **Staging table then merge** | Writing many aggregate outputs | Merge order, uniqueness, transaction length |
| **Per-shard aggregate then finalize** | Many workers contend on one summary row | Accurate finalizer, checkpoints, and retries |
| **Consistent lock order** | Transactions touch multiple rows/tables | All code paths, triggers, and foreign keys |
| **Short DB operations** | Transactions hold locks too long | External APIs, batch sizes, commit overhead |
| **Per-key serialization** | One hot key demands strict ordering | Worker throughput, queue lag, fairness |
| **Idempotent upserts** | Duplicates/restarts are expected | Version conflicts, payload hashes |
| **Lower worker concurrency** | DB is saturated | SLAs, resource budgets, queued partitions |

### Data Skew Holding Resources Long

If one partition holds 10 million items while others hold 100,000, the job stalls on that **straggler**. Adding worker JVMs won't split one giant indivisible partition. Measure row counts and elapsed times per partition and rebalance slice bounds—keeping partition identities stable across restarts.

### Avoiding a Hot Summary Table

Instead of every worker incrementing the same daily summary row, write per-partition/shard summaries and aggregate them in a final step. Ensure the finalizer is idempotent: if it retries after commit, it must never double-count totals.

## 26. Lock Timeouts and Transaction Timeouts: Pick Thresholds by Purpose

Deadlock detection, lock timeout, statement timeout, Spring transaction timeout, and message request timeout are **separate timers**.

| Timeout | Scope | Common misconception |
| --- | --- | --- |
| DB deadlock detector | Breaks wait cycles | Not a job-level deadline |
| DB lock timeout | Caps waiting on a lock | Does not prove a deadlock occurred |
| Statement timeout | Caps single SQL execution | Could trigger from slow scans, I/O, or locks |
| Spring transaction timeout | Caps managed transaction duration | Does not automatically interrupt external non-DB APIs |
| JDBC pool connection timeout | Caps pool borrow wait | Not a SQL deadlock |
| Broker request/reply timeout | Caps waiting for worker reply | Does not prove the worker stopped |
| Worker shutdown grace | Time allowed to drain process | Does not guarantee all in-flight chunks commit |

### PostgreSQL Example in a Test Transaction

~~~sql
BEGIN;

SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '10s';

UPDATE invoice_summary
SET amount_cents = amount_cents + 1
WHERE invoice_id = 42;

COMMIT;
~~~

`SET LOCAL` scopes settings to the current PostgreSQL transaction. Setting `lock_timeout` too short can trip timeouts before the deadlock detector fires; setting it too long leaves workers stalled. Tune against real data distributions, p95 SQL latencies, and SLAs.

**Never shorten timeouts to hide deadlocks without fixing root causes.** Shorter timeouts fail faster—they do not fix inverted lock orders.

## 27. PostgreSQL Diagnostics: Who Is Waiting on Whom?

When lock contention hits PostgreSQL, inspect active sessions and blockers using system views and functions.

Diagnostic query example:

~~~sql
SELECT
    pid,
    usename,
    state,
    wait_event_type,
    wait_event,
    now() - xact_start AS transaction_age,
    pg_blocking_pids(pid) AS blocking_pids
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY transaction_age DESC NULLS LAST;
~~~

This reveals **currently blocked sessions at the moment of inspection** and their blocking PIDs. It does not reconstruct historical deadlocks already aborted by the engine; check DB logs and deadlock reports for past cycles.

### Counting Deadlocks per Database

~~~sql
SELECT datname, deadlocks
FROM pg_stat_database
WHERE datname = current_database();
~~~

`pg_stat_database.deadlocks` is a **cumulative counter**; track deltas over time or across stat resets rather than attributing the raw total to one job.

### Application Telemetry to Log

- `jobExecutionId`, `stepExecutionId`, partition name.
- `workerInstance` and transaction phase.
- SQLSTATE `40P01` and translated exception class.
- Chunk size, rows touched, elapsed time.
- Retry attempt, rollback outcome, backoff.
- DB pool acquire latency and lock wait.
- Business keys in a log-safe, masked, or hashed form.

**Access control:** databases restrict viewing other sessions' query text. Never capture raw SQL containing sensitive literals without authorization. Never arbitrarily kill production DB backends by PID without an approved runbook.

## 28. MySQL/InnoDB and SQL Server Diagnostics

In MySQL/InnoDB, inspect:

- `SHOW ENGINE INNODB STATUS` for recent deadlock details and engine state.
- `performance_schema.data_locks` and `performance_schema.data_lock_waits` on supported versions.
- Logs for deadlocks, transaction durations, and InnoDB row lock waits.
- Error `1213` for deadlocks and `1205` typically for lock wait timeouts.

In SQL Server, inspect:

- Deadlock graphs from Extended Events / `system_health` or DBA-configured monitoring.
- Error `1205` for deadlock victims.
- Dynamic management views for blocked sessions and wait stats per permissions.

**No single diagnostic SQL works across every DBMS.** Confirm exact dialect, driver version, and retry/rollback semantics before setting alerts.

### Why DB Deadlock Graphs Matter

A log entry saying merely "deadlock detected" doesn't identify which tables or statements formed the cycle. Deadlock graphs expose **processes, resources, lock modes, and SQL statements**, enabling you to fix lock ordering and access paths rather than blindly bumping `retryLimit`.

## 29. Metrics: Cutting Deadlocks While Preserving Useful Throughput

Evaluate these metrics together:

| Metric | Meaning |
| --- | --- |
| Deadlock victims/sec or per 1,000 commits | Frequency of broken lock cycles |
| Lock wait p95/p99 | Contention even without deadlocks |
| DB transaction duration | How long locks remain held |
| Chunk p95/p99 latency | Impact on worker forward progress |
| Retry attempts/chunk | Load amplification factor |
| Rollback count | Aborted transactions |
| JDBC pool pending / acquire latency | Resource waiting pressure |
| DB CPU/IOPS/WAL/locks | Headroom vs. saturation |
| Broker queue age / unacked / lag | Backlog from stalled workers |
| `JobExecution` elapsed time | SLA compliance |
| Unique business keys committed | **Useful** throughput excluding duplicates |
| Reconciliation mismatches | Data or side-effect errors |

A setup with 0 deadlocks achieving only 10% of SLA is **not a scaling success**. Conversely, occasional safely retried deadlocks may be acceptable if throughput, latency, and correctness meet targets.

### Useful Throughput Formula

\[
R_{\mathrm{useful}}=
\frac{N_{\mathrm{unique\ valid\ business\ items\ committed}}}
{T_{\mathrm{end-to-end}}}
\]

Never use `handlerInvocationsTotal` or `messagesProcessedTotal` as the numerator if they include retries, redeliveries, and rolled-back chunks.

## 30. Designing a Real PostgreSQL Deadlock Integration Test

Mocking exceptions in unit tests only tests retry wiring. To verify real deadlocks, run **two real database transactions** acquiring locks in inverted order.

Use Testcontainers PostgreSQL or an isolated integration DB. A test far more deterministic than random stress loops does:

1. Open two independent JDBC connections.
2. Have each transaction lock a different row first.
3. Synchronize on a `CountDownLatch` until **both hold their first lock**.
4. Have each request the opposite row's lock.
5. Assert a deadlock victim (`40P01` in PostgreSQL).
6. Roll back the victim; confirm the survivor commits.
7. Test retry inside a **fresh transaction**, never the aborted one.

JUnit 5 + Testcontainers example reproducing a DB lock cycle (without running a Spring Batch job):

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class ActualPostgresDeadlockTest {

    @Container
    static final PostgreSQLContainer<?> pg =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void twoTransactionsOppositeOrderCauseDeadlock()
            throws Exception {

        try (Connection setup = open();
             Statement statement = setup.createStatement()) {

            statement.execute(
                """
                CREATE TABLE account_balance (
                    account_id BIGINT PRIMARY KEY,
                    balance_cents BIGINT NOT NULL
                )
                """);
            statement.execute(
                """
                INSERT INTO account_balance VALUES
                (10, 100000), (20, 200000)
                """);
        }

        CountDownLatch firstLocksTaken = new CountDownLatch(2);
        var executor = Executors.newFixedThreadPool(2);

        try {
            Callable<String> a =
                    () -> attempt(10, 20, firstLocksTaken);
            Callable<String> b =
                    () -> attempt(20, 10, firstLocksTaken);

            var futureA = executor.submit(a);
            var futureB = executor.submit(b);

            String resultA =
                    futureA.get(20, TimeUnit.SECONDS);
            String resultB =
                    futureB.get(20, TimeUnit.SECONDS);

            long victims = java.util.stream.Stream
                    .of(resultA, resultB)
                    .filter("DEADLOCK"::equals)
                    .count();

            assertEquals(1L, victims);
        } finally {
            executor.shutdownNow();
        }
    }

    private static Connection open() throws SQLException {
        return DriverManager.getConnection(
                pg.getJdbcUrl(),
                pg.getUsername(),
                pg.getPassword());
    }

    private static String attempt(
            long firstId,
            long secondId,
            CountDownLatch firstLocksTaken) throws Exception {

        try (Connection connection = open()) {
            connection.setAutoCommit(false);

            try {
                updateRow(connection, firstId);
                firstLocksTaken.countDown();

                if (!firstLocksTaken.await(
                        5, TimeUnit.SECONDS)) {
                    throw new AssertionError(
                            "Both sessions did not reach first lock");
                }

                updateRow(connection, secondId);
                connection.commit();
                return "COMMITTED";

            } catch (SQLException ex) {
                connection.rollback();

                if ("40P01".equals(ex.getSQLState())) {
                    return "DEADLOCK";
                }
                throw ex;

            } catch (Exception ex) {
                connection.rollback();
                throw ex;
            }
        }
    }

    private static void updateRow(
            Connection c, long accountId) throws SQLException {

        try (PreparedStatement ps = c.prepareStatement(
                """
                UPDATE account_balance
                SET balance_cents = balance_cents
                WHERE account_id = ?
                """)) {

            ps.setLong(1, accountId);
            ps.executeUpdate();
        }
    }
}
~~~

### What This Test Proves

Both sessions lock one row independently, synchronize, and request the other's row, forming a wait cycle. PostgreSQL aborts one victim with SQLSTATE `40P01` while the other commits.

### Important Caveats

- Requires Docker, Testcontainers, JUnit, and compatible JDBC drivers; will not run in containerless CI environments.
- Uses a fixed table name: isolate per container or clean/namespace per test; never run multiple tests against the same table concurrently.
- Scheduling or DB timeouts can alter outcomes; latches and deadlines minimize flakiness without making every environment 100% deterministic.
- Proves **DB-level deadlocks only**—not `StepExecution` behavior, chunk rollbacks, reader checkpoints, or business idempotency.
- Non-SQL errors or test timeouts must fail loudly; never report "PASS" simply because a future threw an exception.
- `balance_cents = balance_cents` acquires a PostgreSQL row lock in this test; never emit no-op updates in production just to hold locks.

## 31. Testing Spring Batch Retries and Checkpoints Properly

Once DB deadlock tests exist, add an integration test running a **real Spring Batch job/step**:

1. Seed a dataset with deterministic business keys and expected outputs.
2. Run worker `StepExecution`s concurrently via local or remote partitioning.
3. Use test hooks or transaction barriers to induce a controlled deadlock at the writer boundary.
4. Capture the Spring-translated exception reaching the fault-tolerant step.
5. Assert victim rollback, budgeted retry, and eventual success or policy-compliant failure.
6. Assert `JobRepository` status, `rollbackCount`, `commitCount`, and restart state.
7. Reconcile **output business keys and values**, not merely row counts.
8. If retries exhaust and the job fails, restart with identical identifying `JobParameters` to verify **`JobInstance` recovery**.
9. If using a message broker, simulate lost ACK/reply post-commit to verify idempotent redelivery.

### Testing Against "Double-Counting"

Send an event with delta `+100` and business ID `E-42` twice across two workers. Under an idempotent exactly-once contract, final state must increase by `+100` **once**.

An increase of `+200` is a bug even if `JobExecution` reports `COMPLETED` and the retry handler succeeded.

### Never Rely on Fake Retries to Claim Deadlocks Are Solved

A mocked writer throwing `DeadlockLoserDataAccessException` once and succeeding on attempt two proves **retry policy wiring**, not lock ordering, DB SQLSTATE handling, rollback integrity, or isolation. You still need the real DB tests from Section 30.

## 32. Interpreting Failures in Multi-Threaded Steps

In a multi-threaded step, multiple chunk threads execute within **one `StepExecution`**. Risks go beyond DB locking:

- Reader cursors may not be thread-safe.
- `@StepScope` scopes beans per **`StepExecution`**, not per chunk thread.
- Mutable singleton processor/writer fields race across threads.
- Chunk commit and retry ordering can diverge from input order.
- Thread scheduling alters DB lock acquisition order.
- `ItemStream` callbacks may assume single-threaded execution.

**DB deadlocks and JVM data races are separate bugs.** Enlarging JDBC pools will not fix shared reader state. For stateful readers, partitioning into separate `StepExecution`s clarifies ownership far better than multi-threaded chunks—though you must still audit shared singletons and DB locks.

### A Simpler Alternative

If 4 partition threads already meet throughput targets, do not layer an extra `taskExecutor` with 8 chunk threads inside each worker step. Two nested concurrency layers flood the DB with unpredictable concurrent transactions, increasing deadlocks without proportional throughput gains.

## 33. Production Deadlock Incident Runbook

A concise, sequential runbook:

**Step 1 — Confirm the error type.** Capture SQLSTATE, vendor code, and exception class. Separate deadlocks from lock timeouts, serialization failures, and pool acquisition timeouts.

**Step 2 — Define the blast radius.** Record `JobName`, `JobExecutionId`, `StepExecutionId`, partition, worker instance, input snapshot/cutoff, and phase (`READ`/`PROCESS`/`WRITE`/`COMMIT`).

**Step 3 — Preserve DB evidence.** Save deadlock graphs/logs, blocking sessions, SQL statements, lock modes, and transaction ages. Never kill DB backends casually.

**Step 4 — Measure impact.** Track deadlock rate, retries, rollbacks, DB lock waits, p95 chunk latency, backlog, and `JobExecution` duration.

**Step 5 — Prioritize safe recovery.** For transient deadlocks, allow bounded rollback + retry; under saturation, lower concurrency or pause dispatch. Never skip silently.

**Step 6 — Fix root causes.** Audit `UPDATE` ordering, triggers/FKs, hot keys, missing indexes, chunk sizes, and transaction lifetimes.

**Step 7 — Test before scaling back up.** Reproduce with two sessions/partitions, and verify restarts and redeliveries. Increase workers only when data accuracy and DB headroom are proven.

**Step 8 — Reconcile.** Verify business keys/values, `JobRepository`, DLQs/quarantine, and deduplication; close the incident only after reconciling outputs.

### When Should You Stop the Job?

If deadlock retries continuously overload the DB or outputs cannot be verified, a controlled stop/throttle beats "retrying blindly until done." Cancellation must follow Spring Batch's stop/restart protocol to preserve active chunks; never assume every in-flight transaction rolled back if a process died before replying.

## 34. Case Study: 18 Million Payments in 30 Minutes

A system must normalize and write **18,000,000 payment records** within **30 minutes**. The manager partitions by `payment_id`; eight worker JVMs consume partitions via a broker and write to PostgreSQL.

Minimum ideal throughput:

\[
R_{\mathrm{required}}=
\frac{18.000.000}{30\times60}
=10.000\ \mathrm{items/s}
\]

Real deployments also require headroom for startup, retries, checkpoints, tail partitions, and final aggregation.

### Initial Design

- Disjoint partition ranges by `payment_id`.
- Each worker writes `payment_projection` keyed by `payment_id`.
- Within the same transaction, workers also update `merchant_daily_total` keyed by `merchant_id`.
- Chunks containing multiple merchants issue `UPDATE`s in inconsistent input order.
- Across eight JVMs, chunks from separate partitions collide on hot merchant keys.
- Deadlock victims and rollbacks spike alongside high DB lock waits.

**Lesson:** disjoint detail records do **not** guarantee disjoint aggregate tables.

### Step 1 — Measure Baseline State

Illustrative dashboard snapshot:

~~~text
workerJvms=8
concurrentWriters=32
chunkSize=1000
jdbcPoolMaxPerJVM=12
deadlockVictimsPerMinute=140
chunkRollbackRatio=9%
dbLockWaitP95Ms=950
usefulThroughputItemsPerSecond=7200
~~~

Illustrative metrics; not inherent Spring Batch/PostgreSQL characteristics.

### Step 2 — Identify the Lock Cycle

Deadlock reports reveal:

~~~text
Tx A: merchant 17 → merchant 42
Tx B: merchant 42 → merchant 17
~~~

Two chunks updated merchant IDs in opposite orders. Bumping retries from 3 to 20 attempts masks symptoms while piling more load onto the DB.

### Step 3 — Fix the Design

1. Sort merchant IDs consistently before issuing `UPDATE`s.
2. Remove HTTP side effects from the write transaction.
3. Evaluate writing per-partition partial aggregates followed by a safe finalizer step.
4. Lower concurrent writers if the DB is lock-bound.
5. Keep deadlock retries bounded with backoff and jitter.
6. Handle broker redeliveries via a business event ledger / unique constraint.
7. Keep input partition mappings fixed when restarting the same `JobInstance`.

### Hypothetical Benchmark

| Approach | Deadlocks/min | Useful throughput | Ideal `N/R` time | Reconciliation |
| --- | ---: | ---: | ---: | --- |
| 8 JVMs, input-order `UPDATE` | 140 | 7,200 items/s | 41.7 min | PASS after heavy retries |
| 8 JVMs, higher `retryLimit`, unfixed order | 130 | 7,400 items/s | 40.5 min | PASS, heavy DB load |
| 8 JVMs, consistent lock order | 12 | 10,500 items/s | 28.6 min | PASS |
| 8 JVMs, partial aggregate + finalizer | 4 | 12,800 items/s | 23.4 min | PASS |
| 12 JVMs, unfixed hot keys | 230 | 6,800 items/s | 44.1 min | PASS but slower |
| 8 JVMs, retries duplicating side effects | 15 | 13,000 reported attempts/s | Unreliable | **FAIL** |

All figures are **hypothetical**. `N/R` time is an ideal lower bound; measure end-to-end `JobExecution` runtime to verify SLAs.

### Step 4 — Test Failure Scenarios

- Kill worker mid-chunk pre-commit → clean rollback/restart with zero lost items.
- Kill worker post-commit pre-ACK/reply → merchant totals never increment twice.
- Same payment ID delivered to two workers → ledger/upsert blocks duplicates.
- One partition exhausts retry budget → job/step status reflects failure without silent skips.
- Restart on same input snapshot → partition scope stays fixed, all 18M business keys accounted for.
- Test pool/concurrency increases after fixing lock order → stays within DB resource budget.

**Case study conclusion:** eliminating deadlocks via lock ordering and data architecture delivers far greater throughput gains than adding workers or raising retry counts.

## 35. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Two slow `UPDATE`s are definitely a deadlock." | May simply be lock wait or I/O; deadlocks require a cycle. |
| "Too small a connection pool causes all deadlocks." | Pool waits differ from DB lock cycles; larger pools can increase contention. |
| "Non-overlapping partitions are enough." | Partitions can still collide on hot summary or FK parent rows. |
| "`@StepScope` makes every writer thread-safe." | Scoped per `StepExecution`, not per chunk thread. |
| "Enabling `SERIALIZABLE` eliminates deadlocks." | Introduces serialization failures and extra retries. |
| "`ORDER BY` always prevents deadlocks." | Triggers, FKs, query plans, and other paths can still cross-lock. |
| "`SKIP LOCKED` works for every batch job." | Skips locked rows; requires claim/revisit/coverage guarantees. |
| "Retrying on the same failed JDBC transaction works." | Aborted PostgreSQL transactions require rollback before retrying. |
| "Setting `retryLimit` to 100 fixes the root cause." | Masks bugs and fuels retry amplification. |
| "Just skip deadlocked items so the job completes." | Silently drops required business records. |
| "`writeCount` equals writer call count." | Framework item counters and retry attempts differ. |
| "DB commit before reply means manager knows it's done." | Lost replies trigger redeliveries. |
| "Every UPSERT is automatically idempotent." | Delta updates and version conflicts can still corrupt state. |
| "Optimistic locking takes zero DB locks." | `UPDATE` still acquires write locks. |
| "Counting processed messages measures throughput." | Retries and duplicates inflate attempts above useful work. |
| "PostgreSQL deadlock reports match MySQL." | SQLSTATEs, locking internals, and dialects differ. |
| "Adding JVMs always improves scaling." | The DB is shared; lock contention can worsen. |

## 36. Design and Testing Checklist

- [ ] Distinguished deadlocks, lock timeouts, serialization failures, and optimistic conflicts.
- [ ] Wait-for graphs / DB logs verify genuine lock cycles.
- [ ] Multi-row / multi-table business operations acquire locks in consistent order.
- [ ] Audited triggers, foreign keys, indexes, cascades, and indirect side effects.
- [ ] `Partitioner` produces disjoint ranges with stable names and `ExecutionContext`s.
- [ ] Logical input partitioning is not mistaken for full write-key isolation.
- [ ] Writers hold no unsafe mutable shared state across threads.
- [ ] DB transactions stay free of long network waits wherever safely separable.
- [ ] Unique constraints / idempotent writers guard against duplicates and restarts.
- [ ] Delta events use an event ledger or equivalent guard against double-application.
- [ ] Correlation/message IDs are never casually substituted for business event IDs.
- [ ] Chunk size benchmarked against lock duration, rollback cost, and commit overhead.
- [ ] Cluster-wide JDBC pool and concurrency budget enforced.
- [ ] Retries target verified exception classes post-rollback with budget, backoff, and jitter.
- [ ] Deadlocks are never silently skipped to force `COMPLETED`.
- [ ] SQLSTATE/vendor codes logged and classified per DB driver.
- [ ] DB, transaction, broker, and job timeouts aligned consistently.
- [ ] Two-session DB deadlock reproduction test exists.
- [ ] Spring Batch integration test verifies chunk rollback, retry, and restart.
- [ ] Fault-injection test covers worker death post-commit pre-ACK/reply.
- [ ] Data reconciliation test checks business key sets, not just row counts.
- [ ] Monitoring tracks deadlocks, lock waits, retries, and rollbacks.
- [ ] Runbook documents analyzing deadlock graphs and reducing contention.
- [ ] Benchmarks measure useful throughput and end-to-end `JobExecution` time.
- [ ] Worker concurrency scales only when correctness and SLAs pass.

## 37. Self-Check Questions

**1. If two transactions both wait on row 10, is it definitely a deadlock?**

No. If both wait on a third transaction that can finish and commit normally, that is a lock wait. Deadlocks require a circular dependency among incompatible resources.

**2. Why do two workers updating rows 10 and 20 in opposite orders deadlock easily?**

Because A holds row 10 waiting for row 20 while B holds row 20 waiting for row 10, forming a wait-for cycle.

**3. Which SQLSTATE does PostgreSQL report for deadlocks?**

`40P01`. Do not confuse it with `40001` (serialization failure) or `55P03` (lock not available).

**4. Why shouldn't MySQL error 1205 and SQL Server error 1205 share the same classifier?**

Because in MySQL/InnoDB error 1205 is typically a lock wait timeout, whereas in SQL Server error 1205 is a deadlock victim. Classification must account for dialect and driver.

**5. If a `StepExecution` fails from a deadlock, should we skip the whole chunk?**

Not by default. Deadlocks are transient concurrency failures: roll back and run bounded retries per policy, or fail for safe restart if retries exhaust. Improper skipping loses data.

**6. Why can enlarging a JDBC pool increase deadlocks?**

More concurrent transactions run simultaneously, increasing overlapping lock holds and contentions on the same hot rows even as pool borrow waits drop.

**7. Does `@StepScope` protect a stateful reader when multi-threaded chunks run inside one `StepExecution`?**

Not automatically. A bean scoped per `StepExecution` is still shared across all chunk threads inside that execution. Verify thread safety and checkpoints explicitly.

**8. Can splitting each invoice into a unique partition still deadlock if workers update a shared daily summary?**

Yes. Transactions can still contend on the summary row or secondary locks even when invoice IDs never overlap.

**9. Why isn't `ORDER BY` in one query enough to prove deadlocks are impossible?**

Because triggers, foreign keys, multiple SQL statements, query planners, and unrelated code paths can introduce different or additional lock orders.

**10. When a PostgreSQL transaction becomes a deadlock victim, can you retry a single `UPDATE` on that same transaction?**

No. The transaction must roll back first, then retry inside a fresh transaction per your unit-of-work policy.

**11. Can `SKIP LOCKED` be used to partition every large table?**

No. It skips currently locked rows, making it great for queue claiming with revisit recovery, yet unsuitable for guaranteeing complete coverage of a fixed snapshot.

**12. Does optimistic locking eliminate all deadlocks?**

No. `UPDATE` still takes locks, and index/FK operations can still deadlock. Optimistic conflicts also require explicit business handling.

**13. Why is retrying after a post-commit lost reply different from retrying a deadlock?**

Deadlocks roll back transactions; commit-before-reply means the side effect already committed while the manager doesn't know, risking double execution if replayed.

**14. A job processes 1 million messages/s yet writes only 700,000 valid business records/s. Which throughput governs SLAs?**

Useful committed valid throughput—excluding retries and duplicates from counting as new work.

**15. When is a low-deadlock configuration still unacceptable?**

When throughput misses SLAs, business keys are missing or duplicated, restarts are unsafe, or DB resources saturate. Never optimize deadlock counts in isolation from correctness and performance.

**16. How do you prove a real deadlock in tests?**

Use two independent DB transactions, have each lock a separate row, synchronize on a barrier, then request each other's row; assert SQLSTATE, rollback, retry, and final business state.

---

**Remember:** **A deadlock is a circular lock wait between transactions**, not a catch-all label for slow queries or connection timeouts. In Spring Batch, adding concurrency, partitioning, or worker JVMs scales throughput only when the database has headroom and writers enforce **consistent update ordering, short transactions, explicit business keys, and idempotent duplicate handling**. Read deadlock graphs, classify errors accurately per dialect, roll back before retrying with backoff and budgets, test two DB sessions alongside `JobRepository` restarts, and measure **useful throughput plus data correctness**. Well-scaled systems are not ones where **deadlocks never happen**, but ones that **eliminate root causes, recover safely, and meet SLAs under real contention**.
