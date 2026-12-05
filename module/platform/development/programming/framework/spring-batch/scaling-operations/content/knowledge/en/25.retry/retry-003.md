# Retrying Database Deadlocks in Spring Batch: Proper Rollback, Safe Retries, and Load Control

When scaling Spring Batch using a **multi-threaded step**, **parallel steps**, **partitioning**, or multiple remote workers, transactions can contend for locks on the same rows and tables. A common failure is a **database deadlock**: transaction A waits for a resource held by B, while B waits for a resource held by A. The database must pick one transaction as the *victim* to roll back; if the application lacks a proper retry strategy, a fleeting contention incident can fail the entire batch.

**Retrying database deadlocks** is not merely catching an exception and re-running the SQL statement. In chunk-oriented Spring Batch, you must understand **transaction boundaries**, rolling back all affected work, checkpoints, writer idempotency, attempt limits, backoff, and restart behavior. This lesson belongs to the **Retry** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, focused on safely operating large-data jobs as concurrency increases.

Learning goals: distinguish deadlocks from lock timeouts/serialization failures; configure retry in Spring Batch 5.x; properly handle a failed chunk; reduce deadlock probability via lock ordering and SQL design; and measure failure rates to decide whether to increase or decrease parallelism.

## 1. What Is a Deadlock and How Does It Differ from a "Slow Query"?

A database transaction can hold one or more locks until commit or rollback. When transactions wait on one another in a **dependency cycle**, none can progress unless held locks are released.

A simple example with two account records:

- Transaction **A** locks account 101, then attempts to update account 202.
- Transaction **B** locks account 202, then attempts to update account 101.
- A waits for B; B waits for A → deadlock cycle.

The database typically detects the wait cycle, chooses one transaction to fail, and rolls it back so the other transaction can proceed. **Victim selection is not a fixed promise**; the same code may have a different winning transaction across runs.

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as Database
    participant B as Transaction B
    A->>DB: UPDATE account 101 (holds lock 101)
    B->>DB: UPDATE account 202 (holds lock 202)
    A->>DB: UPDATE account 202 (waits for lock 202)
    B->>DB: UPDATE account 101 (waits for lock 101)
    Note over A,B: Cycle: A waits for B, B waits for A
    DB-->>B: Deadlock error; roll back B (example)
    DB-->>A: A continues once lock is released
```

Deadlocks often arise when processing **multiple items/chunks or partitions concurrently** and each transaction touches multiple business keys. They can occur even if each individual step runs cleanly on a single thread.

### How Do Deadlocks Differ from Other Phenomena?

| Phenomenon | Nature | Retryable? |
| --- | --- | --- |
| **Deadlock** | Lock wait cycle exists; database rolls back a victim | Usually yes, after the transaction has rolled back completely |
| **Lock wait** | Transaction is waiting for a lock without forming a cycle | May simply need to wait; depends on latency/SLA |
| **Lock timeout** | Waiting for a lock exceeded the allowed deadline | May retry, but requires classification and contention tuning |
| **Serialization failure** | DB rejects a transaction to preserve isolation, common in SERIALIZABLE | Usually retry the **entire transaction**, not assumed to be a deadlock |
| **Statement/query timeout** | Query exceeded deadline, which can have many causes | Only retry if the root cause and commit outcome are understood |
| **Unique constraint violation** | Duplicate key data or business error | Usually not solved by blind retries |
| **Connection/network failure** | Connection dropped; transaction outcome may be unknown | Must determine commit status and idempotency before replaying |

**Do not use a single "database transient error" label for all error types without distinction.** A rolled-back deadlock victim differs from a connection drop **after** the DB may have already committed.

## 2. SQL Example: Wait Cycle Caused by Inverted Update Order

Illustrative PostgreSQL scenario assuming two records exist for accounts 101 and 202.

**Session A:**

```sql
BEGIN;
UPDATE account_balance
SET balance = balance + 10
WHERE account_id = 101;

-- Session B updates account 202 first.
UPDATE account_balance
SET balance = balance - 10
WHERE account_id = 202;

COMMIT;
```

**Session B, running concurrently:**

```sql
BEGIN;
UPDATE account_balance
SET balance = balance + 20
WHERE account_id = 202;

-- Session A has already locked account 101.
UPDATE account_balance
SET balance = balance - 20
WHERE account_id = 101;

COMMIT;
```

If both sessions hold their first lock before touching the second lock, one session may hit:

```text
ERROR: deadlock detected
SQLSTATE: 40P01
```

This example only illustrates **lock ordering**, not a complete business money-transfer transaction. In production you must also enforce balance invariants, unique operation IDs, invariant checks, and audit logs.

**Direct prevention:** Both transactions acquire locks in **the same deterministic order** (e.g., ascending account ID), rather than relying on the arrival order from a reader, thread scheduling, or a message broker. This reduces deadlocks caused by reversed updates, though it does not guarantee eliminating all deadlocks: index locks, foreign keys, triggers, range locks, or other transactions can still form wait cycles.

## 3. Identifying Deadlocks by Database and Java Exception

Spring applications typically do not work directly with raw JDBC driver text messages. Spring JDBC/ORM uses exception translation to convert `SQLException` into the `DataAccessException` hierarchy.

| Database | Common Signal | Notes |
| --- | --- | --- |
| PostgreSQL | SQLSTATE **40P01** (*deadlock_detected*) | Distinct from **40001** (*serialization_failure*) |
| MySQL/InnoDB | Error code **1213**, typically SQLSTATE **40001** (*deadlock*) | Not identical to lock wait timeout |
| MySQL/InnoDB lock timeout | Error code **1205**, typically SQLSTATE **HY000** | Verify rollback behavior per engine/configuration |
| SQL Server | Error number **1205** (deadlock victim), typically SQLSTATE **40001** via driver | SQL Server 1205 does **not** mean the same as MySQL 1205 |
| Oracle | **ORA-00060** (*deadlock detected*) | Verify rollback/statement behavior against real transactions |
| JDBC/Spring | May see `CannotAcquireLockException` or a subtype of `PessimisticLockingFailureException` | Exact type depends on dialect, translator, and version |

**Important:** `40001` is the "serialization failure" class code, not exclusively deadlocks. Some databases reuse the same SQLSTATE across several concurrency failures. If business policy only permits retrying **deadlocks**, classify by **SQLSTATE + vendor error code + dialect** and verify the underlying exception in integration tests; do not just parse English text and match the substring `"deadlock"`.

In Spring Framework 6.x, exceptions under `PessimisticLockingFailureException` can include lock acquisition failures and other variants. Selecting too broadly will retry cases you want to fail fast. This article uses a **lock error family** retry configuration for illustration, then shows how to tighten it for production.

## 4. Proper Retry Means Re-Running After the Old Transaction Has Rolled Back

When PostgreSQL reports SQLSTATE 40P01, the transaction chosen as victim is no longer valid to keep executing as if nothing happened. If the application catches the exception and **re-runs the same SQL inside the aborted transaction**, subsequent statements will continue failing, for example:

```text
ERROR: current transaction is aborted,
commands ignored until end of transaction block
SQLSTATE: 25P02
```

Common mistake:

```java
// ANTI-PATTERN: do not retry SQL inside the same
// aborted transaction after the database detects a deadlock.
try {
    jdbcTemplate.update(sql, args);
} catch (DataAccessException ex) {
    jdbcTemplate.update(sql, args); // Still using the broken transaction.
}
```

**Correct approach:** Let the current transaction roll back and allow Spring Batch/the fault-tolerant step to **re-attempt the work in a fresh valid transaction** according to the retry policy. Step-level retries must be tested for rollback/re-read/write behavior because readers and writers may hold state.

Never swallow the exception and return success: if part of a chunk did not commit yet the step marks `COMPLETED`, checkpoints can advance past skipped items.

### Lifecycle of a Chunk Encountering a Deadlock

```mermaid
flowchart TD
    A["Start chunk and transaction"] --> B["Reader / Processor"]
    B --> C["ItemWriter runs SQL"]
    C --> D{"Deadlock occurred?"}
    D -->|"No"| E["Commit chunk and checkpoint"]
    D -->|"Yes"| F["DB picks victim; transaction rolls back"]
    F --> G{"Retryable and attempts remaining?"}
    G -->|"Yes"| H["Bounded backoff"]
    H --> I["Re-execute per retry semantics in valid transaction"]
    I --> C
    G -->|"No"| J["Step FAILED or skip if business permits"]
```

This diagram is a **conceptual flow**, not an exact trace of every internal processor/reader call loop in Spring Batch. In particular, after a rollback, the framework may re-initialize state, re-read items, or retry writes according to configuration. Never design business logic assuming `ItemProcessor.process()` is called exactly once.

## 5. Choosing the Right Retry Scope: One Transaction or Individual SQL Statements?

For deadlocks, **the retry boundary must generally match the rolled-back transaction unit**. If a writer executes 10 SQL updates in one transaction and the 9th deadlocks, retrying only the 9th statement cannot restore the eight earlier updates that were rolled back.

| Approach | Recommended? | Reason |
| --- | --- | --- |
| Retry the chunk step's entire transaction unit of work | Usually appropriate | Framework manages rollback, checkpoints, and retry policy |
| Retry a single SQL statement inside an aborted transaction | **No** | The old transaction is already rolled back/invalid |
| Retry a separate transaction at service/repository layer | Possible, if the new transaction wraps **all affected logic** | Must avoid nested retries and lost checkpoints |
| Silent retry in driver/client without app awareness | Only under tight control | Risks multi-layer retry amplification, load spikes, and unexpected side effects |
| Restart the entire `JobInstance` after exhausting retries | Recovery option | Must reconcile commits/checkpoints and ensure idempotency |

Note for Spring Batch: the writer is typically called **inside the transaction managed by the chunk step**, so do not arbitrarily wrap *each item* in a `TransactionTemplate` if doing so breaks chunk atomicity. If one item in a chunk fails, transaction commits on other items must follow a unified policy.

## 6. Configuring Deadlock Retry in Spring Batch 5.x

Spring Batch 5.x uses `StepBuilder` and `.faultTolerant()` for chunk steps. The example below retries the lock-acquisition failure exception family up to **3 attempts, including the initial try**.

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.dao.PessimisticLockingFailureException;
import org.springframework.retry.backoff.ExponentialBackOffPolicy;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class DeadlockRetryStepConfiguration {

    @Bean
    public ExponentialBackOffPolicy deadlockBackOffPolicy() {
        ExponentialBackOffPolicy policy =
                new ExponentialBackOffPolicy();
        policy.setInitialInterval(200L);
        policy.setMultiplier(2.0);
        policy.setMaxInterval(2_000L);
        return policy;
    }

    @Bean
    public Step applyAdjustmentsStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<AccountAdjustment> reader,
            ItemProcessor<AccountAdjustment, AccountAdjustment> processor,
            ItemWriter<AccountAdjustment> writer,
            ExponentialBackOffPolicy deadlockBackOffPolicy) {

        return new StepBuilder("applyAdjustmentsStep", jobRepository)
                .<AccountAdjustment, AccountAdjustment>chunk(
                        50, transactionManager)
                .reader(reader)
                .processor(processor)
                .writer(writer)
                .faultTolerant()
                .retry(PessimisticLockingFailureException.class)
                .retryLimit(3)
                .backOffPolicy(deadlockBackOffPolicy)
                .build();
    }
}
```

**Understand accurately:**

- `.chunk(50, transactionManager)`: commit interval of 50 items; not 50 retry attempts.
- `.faultTolerant()`: enables the step's fault-tolerant semantics.
- `.retry(PessimisticLockingFailureException.class)`: **broad example** for the locking-error family. This hierarchy may include non-deadlock errors. In production, inspect exceptions generated by your database/dialect and **narrow the retryable list** (or translate to a dedicated exception) if you only want to retry deadlocks.
- `.retryLimit(3)`: caps at **three attempts including the initial attempt** per the framework's retry semantics, not three extra retries.
- `.backOffPolicy(...)`: bounded pause between attempts; Spring Retry is the dependency providing backoff in this configuration.
- `ItemReader`, processor, writer, repository, and transaction manager are supplied by the application; the snippet is an **illustrative configuration**, not a standalone batch program.

If your project's translator returns `CannotAcquireLockException`, it is a subtype of `PessimisticLockingFailureException` and is matched by the policy above. However, if a driver/ORM throws a different exception, translate or declare it appropriately: **do not assume every 40P01 is wrapped identically across all JDBC/JPA stacks**.

### Why Use a Low retryLimit?

Deadlocks are normally transient contention glitches; a couple of retries with backoff usually help. If 50% of chunks continuously deadlock, raising the limit to 50 attempts only masks lock ordering flaws, overly long transactions, or too many workers. Retry limits should be chosen based on SLA, contention, timeouts, and target data capacity.

## 7. Illustrative Writer: Chunk Transactions and Idempotency

Suppose the batch applies balance adjustments, each with a unique `operationId`. If a chunk must re-run due to a deadlock, money must not be added twice. We use two tables in the same PostgreSQL database:

```sql
CREATE TABLE account_balance (
    account_id BIGINT PRIMARY KEY,
    balance NUMERIC(19, 2) NOT NULL
);

CREATE TABLE applied_account_adjustment (
    operation_id VARCHAR(100) PRIMARY KEY,
    account_id BIGINT NOT NULL,
    amount_delta NUMERIC(19, 2) NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Depending on business rules, account_balance needs existing account rows
-- before the job starts and appropriate balance constraints.
```

Sample `ItemWriter` using `JdbcTemplate` inside the **transaction managed by the Spring Batch chunk step**. The writer does not commit between items. If the same `operation_id` has already committed, the delta is not re-applied:

```java
import java.math.BigDecimal;
import java.util.Comparator;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.JdbcTemplate;

record AccountAdjustment(
        String operationId,
        long accountId,
        BigDecimal delta) {}

@Bean
public ItemWriter<AccountAdjustment> adjustmentWriter(
        JdbcTemplate jdbc) {

    return chunk -> {
        // Intentional lock ordering to reduce wait cycles across workers.
        var adjustments = chunk.getItems().stream()
                .sorted(Comparator
                        .comparingLong(AccountAdjustment::accountId)
                        .thenComparing(AccountAdjustment::operationId))
                .toList();

        for (AccountAdjustment item : adjustments) {
            int inserted = jdbc.update(
                """
                INSERT INTO applied_account_adjustment
                    (operation_id, account_id, amount_delta)
                VALUES (?, ?, ?)
                ON CONFLICT (operation_id) DO NOTHING
                """,
                item.operationId(), item.accountId(), item.delta());

            if (inserted == 0) {
                // Production must verify the existing operationId has the same
                // accountId, amountDelta, and business version;
                // if they differ, fail rather than silently ignoring.
                continue;
            }

            int changed = jdbc.update(
                """
                UPDATE account_balance
                SET balance = balance + ?
                WHERE account_id = ?
                """,
                item.delta(), item.accountId());

            if (changed != 1) {
                throw new IllegalStateException(
                    "Missing account " + item.accountId());
            }
        }
    };
}
```

**Key assumptions:**

1. `JdbcTemplate`, the ledger table, and the balance table **share the same `DataSource`/transaction manager**, so each chunk inserts into the ledger and updates balances in the same DB transaction.
2. Accounts already exist, business rules allow adding the delta, and adjustments do not require updating multiple accounts under another invariant.
3. `operationId` is an immutable key of the **business operation**, unchanged across retries, restarts, or redeliveries.
4. Producers **do not reuse the same `operationId` with a different payload**. Production code must verify that an existing ledger row matches account/delta/version; the example merely comments that check to keep the focus on deadlocks.
5. Sorting by `accountId` establishes a relatively consistent acquisition order for **balance row locks**. Unique indexes, foreign keys, and triggers can still cause other forms of contention.
6. `ON CONFLICT` is PostgreSQL syntax. Other databases need an equivalent upsert/dedup construct and dedicated transaction tests.

On a database deadlock, the chunk transaction rolls back **both the ledger insert and the balance update** for that attempt. On retry in a fresh transaction, the rolled-back ledger row does not exist. If the system already committed data successfully but the client/metadata lost the acknowledgment, the ledger prevents applying the delta a second time. These are two distinct failure modes and both must be tested.

### Why Never Swallow SQL Exceptions in the Writer?

If the writer catches `DataAccessException` and merely logs it, Spring Batch may believe the chunk succeeded even though the database rolled back. Let the exception propagate to the retry layer or translate it into an exception recognized by the policy. Only record success after the transaction commit is genuinely confirmed by the framework.

## 8. Building Processors and Readers That Do Not Break Retries

A re-invoked writer can mean the reader/processor is also re-invoked per the fault-tolerant step lifecycle. Therefore:

- **Processors should be stateless/pure** whenever possible; do not send emails or call money-transfer APIs and expect a DB rollback to undo them.
- **Stateful readers** must persist checkpoints properly in `ExecutionContext`; do not permanently advance offsets before the chunk commits.
- When using `@StepScope` with partitioning, create a dedicated reader per `StepExecution`, receiving `minId`/`maxId` (or key range) from the context.
- Never share a mutable cursor/iterator across multiple threads of a multi-threaded step if the reader is not thread-safe.
- When an SQL writer hits a deadlock, do not "skip the offending item" to keep moving if business rules forbid dropping items.

Illustrative side-effect-free processor:

```java
@Bean
public ItemProcessor<AccountAdjustment, AccountAdjustment>
        validateAdjustment() {
    return adjustment -> {
        if (adjustment.operationId() == null
                || adjustment.operationId().isBlank()
                || adjustment.delta() == null) {
            throw new IllegalArgumentException(
                "Invalid adjustment");
        }
        return adjustment;
    };
}
```

For permanently invalid data, use a dedicated data-error policy (fail/quarantine/skip per business rules); do not classify it as a deadlock to retry repeatedly.

## 9. Backoff, Jitter, and Containing Retry Storms

A deadlock has already been resolved by the database rolling back a victim. Retrying immediately can cause workers to **recreate the exact same contention** in nearly the exact same order and timing.

With exponential backoff:

\[
d_n=\min(d_{\max},d_0\times m^{n-1})
\]

Where `d_0` is the initial delay, `m` is the multiplier, and `d_max` is the maximum delay.

With the prior configuration example: 200 ms then 400 ms before the two retries; total backoff is about 600 ms across three attempts. This is a policy-level estimate excluding query time, rollback, and overhead.

**Jitter** adds a bounded random component so 20 workers do not all retry at exactly 200 ms. You can use a built-in randomized backoff policy compatible with your Spring Retry version or implement a tested custom policy.

```text
Without jitter: worker A --200ms-- retry
                worker B --200ms-- retry
                worker C --200ms-- retry

With jitter:    worker A --180ms---- retry
                worker B --310ms------- retry
                worker C --245ms----- retry
```

Jitter reduces synchronization, but it cannot cure **conflicting lock designs** or an already overloaded target DB.

### Total Retry Budget

If a chunk takes 4 seconds on average under normal conditions, three attempts with two backoffs can take nearly:

\[
T_{\mathrm{chunk}}\approx
3\times4\text{ s}+0.2\text{ s}+0.4\text{ s}
=12.6\text{ s}
\]

Actual time may be longer due to lock waits, deadlock detection, transaction rollbacks, GC, or jitter. A few slow straggler chunks can dictate the completion time of the entire job. Cap **total retry duration against the SLA**, not just attempt counts.

## 10. Choosing Retry at Item, Chunk, Partition, or Job Level?

Spring Batch has several execution levels to distinguish:

| Level | Example | What Is Being Re-Done |
| --- | --- | --- |
| SQL call inside transaction | Repository self-retries | Dangerous if the transaction is already aborted and not re-started |
| Chunk-oriented fault-tolerant step | Writer fails inside chunk | Reprocessed per chunk/transaction semantics with retry policy |
| Partition worker step | Partition 3 processes its chunks | Chunks retry first; once retries exhaust, partition can go `FAILED` |
| Job restart | Unfinished partitions/job from prior run | Only parts needed per status and configuration |
| Remote chunking redelivery | Broker redelivers `ChunkRequest` | Can re-run entire chunk **outside** worker's JDBC retry policy |

**Do not blindly stack retries:** a repository retrying 5 times, a chunk step retrying 3 times, and broker redelivery adding 4 more attempts can execute the same operation far too many times during an incident. Designate which layer "owns" transaction retry, which layers merely transport, and bound the overall total.

For a database deadlock **in a chunk step's writer**, letting Spring Batch manage rollback/retry at the step level is usually the right starting point. If transactions are managed by a separate service, verify that retries open a fresh transaction for the **entire business operation**; never silently split a transaction.

## 11. Prevention Beats Retry: Consistent Lock Acquisition Order

Retry is only a safety net. Deadlocks drop sharply when every code path updates resources in **the same order**.

For example, when transferring funds between two accounts, always acquire locks in ascending account ID order regardless of transfer direction:

```java
long firstId = Math.min(fromAccountId, toAccountId);
long secondId = Math.max(fromAccountId, toAccountId);

// Within an open transaction, lock in the same order across every code path.
lockAccount(firstId);
lockAccount(secondId);
applyTransfer(fromAccountId, toAccountId, amount);
```

`lockAccount(...)` and `applyTransfer(...)` are application-defined business methods; the snippet only demonstrates the **lock-ordering rule**, not complete implementation code.

An illustrative PostgreSQL SQL version:

```sql
-- Called inside a business transaction with two deterministically ordered IDs.
SELECT account_id
FROM account_balance
WHERE account_id IN (:firstId, :secondId)
ORDER BY account_id
FOR UPDATE;
```

**Warning:** The query planner, storage engine, isolation level, joins, and indexes can all affect actual lock order. Do not treat a single `ORDER BY ... FOR UPDATE` statement as an absolute guarantee of lock order across all queries/dialects. For critical invariants, verify with concurrency tests against a real DB and prevent other code paths from acquiring locks in reverse order.

Beyond ordering:

- Keep transactions short; avoid slow HTTP calls while holding DB locks whenever possible.
- Reduce the number of rows updated per transaction when business rules permit.
- Use selective predicates/indexes to avoid locking excessive rows or performing unnecessary scans.
- Partition by business key so multiple partitions do not update the same hot account/aggregate concurrently.
- Evaluate foreign keys, triggers, cascades, index maintenance, and locks on shared target rows.
- Design "single owner per key" at the partitioning layer if the workload permits.

## 12. How Do Chunk Size and Transaction Duration Affect Contention?

When chunk size is 1,000, the writer can update thousands of records in one transaction. Locks are held longer, the lock footprint is larger, and the probability that another transaction needs one of those locks rises.

| Chunk size | Upside | Risk |
| ---: | --- | --- |
| 10 | Short transactions, few locks per commit | Many commits, metadata/log overhead |
| 50 | Moderate benchmark starting point | Must measure actual duration and lock count |
| 500 | Fewer commits, may boost throughput | Longer lock lifetimes, costlier rollbacks |
| 5,000 | Minimal commit overhead | Tail latency, huge transactions/WAL, expensive deadlocks/timeouts and retries |

These numbers are **not official thresholds**. If each item is tiny and keys are disjoint, large chunks can be efficient. If chunks update many hot rows, shrinking chunk size can help.

Reducing from 500 to 50 does not guarantee eliminating deadlocks if two transactions still acquire locks in opposite orders. Tuning chunk size must go hand-in-hand with lock ordering and throughput measurements.

### Lock Ordering Inside the Writer

If the reader returns items in random order, the writer can sort items by business key before writing; this makes lock acquisition order more predictable. However, **never alter business semantics**: if items must be processed in strict chronological/sequence order, sorting by `accountId` may be wrong. In that case, partition by account or process via queues with per-key ordering.

## 13. Isolation Level Is Not a "Deadlock Off-Switch"

Isolation levels govern which concurrency anomalies the database permits, not simply "higher isolation means fewer errors."

- `READ COMMITTED` can reduce certain contention compared to higher isolation levels, yet deadlocks still occur when two transactions take locks in opposite orders.
- `REPEATABLE READ` has different snapshot/locking semantics across databases and can hold locks longer in some scenarios.
- `SERIALIZABLE` enforces stricter semantics but can produce **serialization failures** requiring full transaction retries, such as PostgreSQL SQLSTATE **40001**.
- Pre-locking with `SELECT ... FOR UPDATE` can help enforce ordering, but also increases lock waiting if overused.

**Never lower isolation to mask business errors** when processing requires a strong invariant like preventing overdrafts. Choose isolation for correctness, then optimize transactions/SQL and concurrency accordingly.

### Deadlock vs. Serialization Failure

A PostgreSQL transaction receiving `40P01` (deadlock) and one receiving `40001` (serialization failure) both typically require **re-executing the entire transaction**. However, their root causes, frequency, and mitigations differ; dashboards and retry classification should keep them distinct.

### Lock Timeout Is a Distinct Failure

Configuring a lock timeout prevents indefinite waiting, yet setting it too low causes normal hot rows to time out and triggers retry storms. Measure P95/P99 transaction/lock wait times and pick a deadline aligned with SLAs; do not use ultra-short timeouts as a substitute for reducing contention.

## 14. Local Partitioning, Remote Partitioning, and Multi-Threaded Steps

Scaling Spring Batch raises the likelihood of multiple transactions hitting the DB together:

| Architecture | Where Concurrency Originates | Typical Deadlock Risk |
| --- | --- | --- |
| Single-thread chunk step | Can still contend with transactions from other systems | Low intra-job deadlock risk, but can still collide with online traffic |
| Multi-threaded step | Multiple threads inside one step/JVM | Reader/writer thread safety, multiple chunks writing the same keys |
| Parallel steps | Multiple independent flows running concurrently | Seemingly independent flows updating shared tables/aggregates |
| Local partitioning | Partition `StepExecution` instances in one JVM | Overlapping data ranges or writing to shared summary tables |
| Remote partitioning | Multiple worker JVMs reading and writing independently | High aggregate concurrency, lock hotspots, and pool saturation |
| Remote chunking | Multiple workers processing/writing chunk requests | Broker chunk distribution does not imply disjoint business keys |

**Partitioning does not eliminate deadlocks by itself.** Splitting non-overlapping source ID ranges while updating the same `daily_summary` row at the end of every chunk still creates a destination hotspot. Likewise, remote chunking does not guarantee two chunks hold disjoint business keys.

An effective approach is **partitioning by the target locking key** (account/tenant/shard) so a key has only one owner at a time; however, watch out for data skew and slow straggler workers. When you cannot partition by key, enforce concurrency limits/DB locking strategies or stage deltas and merge sequentially at the end.

## 15. Observing Deadlocks and Lock State in PostgreSQL

PostgreSQL typically logs deadlock errors with SQLSTATE `40P01`. Observation techniques:

- Enable appropriate logging such as `log_lock_waits` and tune `deadlock_timeout` per DBA policy without flooding production logs.
- Analyze database error logs when a transaction is chosen as a deadlock victim; examine the statements, relations, and process IDs involved.
- Query `pg_stat_activity`, `pg_locks`, and `pg_blocking_pids(...)` to inspect **ongoing** lock waits.
- Correlate application traces by `JobExecution`, `StepExecution`, partition, thread, and statement ID.

Example query to inspect **currently blocked sessions**:

```sql
SELECT
    a.pid,
    a.application_name,
    a.state,
    a.wait_event_type,
    a.wait_event,
    a.query_start,
    pg_blocking_pids(a.pid) AS blocking_pids,
    a.query
FROM pg_stat_activity AS a
WHERE cardinality(pg_blocking_pids(a.pid)) > 0
ORDER BY a.query_start;
```

This query shows lock waits at the instant it runs, **not a historical list of deadlocks already resolved by the database**. Once a deadlock victim rolls back, the wait cycle vanishes rapidly; server logs or systematic telemetry are required to pinpoint the root cause.

**Security:** The `query` column may contain literals/PII depending on how the application submits SQL and logging settings. Restrict access, retention, and masking before surfacing data on dashboards.

### On Other Databases

- **MySQL/InnoDB:** inspect the latest deadlock in `SHOW ENGINE INNODB STATUS` and related monitoring tools; error 1213 is usually the deadlock victim. Distinguish it from lock wait timeout error 1205.
- **SQL Server:** use Extended Events/deadlock graphs to inspect transactions/statements; error number 1205 indicates a deadlock victim.
- **Oracle:** inspect ORA-00060, traces, and lock/SQL diagnostics with DBA privileges.
- **Spring JDBC/JPA:** log the translated exception type, original SQLSTATE/error code when available, and the associated transaction/step name.

Do not simply bump `retryLimit` before capturing the deadlock graph: that graph is direct evidence for spotting code paths acquiring locks in opposite orders.

## 16. Spring Batch Metrics and Useful Alert Definitions

Alongside database logs, monitor job/step health:

| Metric | Meaning | How to Use |
| --- | --- | --- |
| Deadlock errors / minute by database, statement group | Wait-cycle frequency | Catch regressions after adding workers |
| Retry attempts / item or chunk | Recovery cost | Verify whether retries resolve errors or just repeat failures |
| Retries exhausted / `StepExecution` | Final retry exhaustion | Alert for triage and recovery |
| `rollbackCount` | Rollbacks recorded by step | Not a dedicated deadlock-only counter |
| `commitCount` | Step commits | Measure progress and transaction overhead |
| Chunk duration P50/P95/P99 | Transaction/processing time | Tail latency impacts SLA |
| DB lock wait P95/locks | Lock contention level | Detect hot locks before deadlocks occur |
| Active worker threads/partitions | Effective concurrency | Correlate worker scale-up with deadlock spikes |
| Connection pool pending | Threads waiting for connections | Distinguish deadlocks from connection exhaustion |
| End-to-end `JobExecution` duration | Whole-job outcome | Retries must still fit the batch window |

Sample SQL to inspect standard `StepExecution` metadata (adjust table prefix for your environment):

```sql
SELECT
    STEP_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    START_TIME,
    END_TIME,
    EXIT_CODE
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
```

With partitioning, each partition typically has its own `StepExecution`. You can compare `rollbackCount` and duration across partitions to find hot data ranges. **A rollback is not necessarily a deadlock**, and not every retry is represented as a separate row in `BATCH_STEP_EXECUTION`. Counting actual deadlocks requires exception/dialect metrics at the JDBC/ORM layer.

An actionable operational alert combines conditions: sustained deadlock rate rise + rising rollbacks/retries + dropping throughput or threatened SLA; do not page on a single deadlock that retried and succeeded cleanly.

## 17. Capacity and Retry Probability as Worker Count Scales

A conditional calculation helps reveal retry overhead.

Assume each attempt has an independent deadlock failure probability **p**, capped at `A` attempts:

\[
E[\mathrm{attempts}]
=\sum_{i=0}^{A-1}p^i
=\frac{1-p^A}{1-p}\quad(p\ne1)
\]

For example, `p=0.05` and `A=3`:

\[
E[\mathrm{attempts}]=1+0.05+0.0025=1.0525
\]

In an idealized model, each chunk incurs roughly **5.25%** extra attempts. However, **deadlock attempts are not independent**: they can be correlated by the same lock hotspot, synchronized retry timing, or batch window. When a database becomes overloaded, `p` can climb with worker count.

Suppose 2,000 chunks of 50 items each, average processing time 150 ms, and effective concurrency of 8 threads:

\[
T_{\mathrm{ideal}}\approx
\left\lceil\frac{2{,}000}{8}\right\rceil\times0.15
=37.5\text{ seconds}
\]

This figure is only the ideal chunk processing time **with zero contention or overhead**. When deadlocks increase attempts and backoff, wall-clock duration climbs. If transactions simultaneously contend on a shared summary table, scaling from 8 to 32 workers can **reduce** throughput due to lock waits and rollbacks.

### Measure Speed Instead of Counting Threads

Benchmark with 1, 2, 4, 8, and 16 workers holding dataset and workload equivalent. Record:

- **Committed** items/second, not merely items read.
- Deadlock errors per 1,000 transactions.
- Retry attempts/chunk and retries exhausted.
- Lock wait P95/P99, chunk duration P95.
- CPU, DB I/O, WAL/logs, pool pending waits, GC.
- Total job duration and business record count.

If throughput barely rises while deadlock rate spikes sharply, optimize lock ordering/partitioning or reduce concurrency rather than increasing attempts.

## 18. Deadlock Testing Must Include Real Transactions

Unit testing a retry classifier is helpful, yet **does not prove** transaction rollback and checkpoints work properly. Maintain at least three test layers.

### 18.1. Exception Classification Tests

Verify your exact DB/driver/JDBC stack translator: for a real deadlock error, which Java exception subtype is thrown? For lock timeouts or unique constraints, does the policy accidentally retry them?

You can mock exceptions in a writer, but with a Spring Batch fault-tolerant step you must verify **actual attempts**. For instance, create a stub writer throwing `CannotAcquireLockException` twice and succeeding on the third attempt; assert the job finishes `COMPLETED` and target data is written once. That is still only a logic test, not a real SQL deadlock.

### 18.2. Integration Test with Two Out-of-Order Transactions

Use PostgreSQL/MySQL/SQL Server matching production versions in a test environment. Two separate connections intentionally take cross-locks to trigger a deadlock. Use synchronization primitives to coordinate the intersection point (do not rely on `Thread.sleep` and luck).

```text
Connection A: BEGIN; lock(account 101); signal A_READY;
Connection B: BEGIN; lock(account 202); signal B_READY;
Barrier: wait for both A_READY and B_READY;
Connection A: lock(account 202); -- waits on B
Connection B: lock(account 101); -- forms wait cycle
DB: picks victim, aborts transaction
Application: rolls back and retries in a fresh transaction
```

The test must verify:

1. It is genuinely a **deadlock** by SQLSTATE/vendor error code, not merely a timeout.
2. The victim transaction rolls back all uncommitted changes.
3. Retry is triggered via exception translation and step policy.
4. The writer does not apply the same operation ID twice.
5. `JobRepository` metadata reflects accurate results and checkpoints.
6. When retries are exhausted, the step/job fails according to the business contract.

### 18.3. Restart Test After Crash

Set up a scenario where some chunks commit, a subsequent chunk deadlocks/fails, and the JVM/worker stops. Restart the same `JobInstance` (without altering identifying parameters to create a new job). Reconcile:

- Already-committed chunks are not double-applied.
- Uncommitted chunks are re-processed accurately.
- Ledger operation IDs are not duplicated.
- The reader does not drop records due to checkpoints/snapshots.
- With partitioning, partition names/ranges do not change arbitrarily across restarts.

**Never run intentional deadlock tests in production.** Isolate test data and timeouts so they never stall other systems' databases.

## 19. Runbook When Deadlocks Spike Abnormally

A practical runbook can follow this sequence:

1. **Confirm it is a real deadlock:** capture SQLSTATE/vendor code, error logs/deadlock graphs; distinguish 40P01, 40001, lock timeouts, and connection pool waits.
2. **Assess impact:** which `StepExecution` failed, how many workers/partitions, write throughput, rollback rate, and remaining SLA.
3. **Stabilize load:** cap concurrency, pause contending jobs/partitions if operations allow; do not immediately raise `retryLimit`.
4. **Identify the SQL pair and lock order:** analyze deadlock graphs, triggers, foreign keys, indexes, and transaction boundaries.
5. **Verify data correctness:** if chunks rolled back, reconcile ledger and output; if timeouts/connection drops happened after commit, handle indeterminate outcomes.
6. **Apply fixes:** standardize lock ordering, optimize queries/indexes, shrink transaction size, or partition by business key.
7. **Re-verify:** run integration tests and load tests at production-like concurrency; measure deadlock rate and job duration.
8. **Recover the job:** restart via `JobRepository` and reconciliation procedures; never manually edit metadata while old workers might still be running.
9. **Monitor post-change:** compare before/after throughput, `rollbackCount`, lock waits, and duplicate operations.
10. **Document incident learnings:** offending statement types/hot keys, safe concurrency limits, and verified retry/backoff policies.

If database logs show the errors are primarily **serialization failures** rather than deadlocks, the investigation plan may differ. Do not treat an unverified issue as a deadlock merely because the exception text contains "transaction rollback."

## 20. Case Study: Increasing Partitions Causes Deadlocks to Explode

A job computes balance adjustments for 1,200,000 records. Initially it had 4 partitions and 4 worker threads; it was later scaled to 16 partitions and 16 threads to shorten the batch window.

Illustrative post-measurement numbers:

| Configuration | Committed Throughput | Deadlocks / 1,000 chunk attempts | Chunk P95 | DB lock wait |
| --- | ---: | ---: | ---: | --- |
| 4 workers, chunk 100 | 1,500 items/s | 2 | 200 ms | Low |
| 8 workers, chunk 100 | 2,200 items/s | 12 | 330 ms | Rising |
| 16 workers, chunk 100 | 1,900 items/s | 65 | 1,100 ms | Very high |
| 8 workers, chunk 50, key-sorted | 2,500 items/s | 3 | 180 ms | Reduced |

These numbers are **hypothetical data for analysis**, not an official Spring Batch benchmark.

### Question 1: Why are 16 workers slower than 8?

More chunks simultaneously update accounts belonging to the same customer subset. Lock hotspots, transaction rollbacks, and retries increase, causing committed throughput to drop despite a higher worker count.

### Question 2: Is raising retryLimit from 3 to 10 the best solution?

No. Retries can ride out occasional transient deadlocks, but the data shows structural contention. You need to reduce overlapping update ranges, standardize lock ordering, optimize SQL, and cap concurrency. Raising attempts risks stretching latency and delaying the job further.

### Question 3: Why did both shrinking chunk size and sorting by account ID help?

Shrinking chunk size shortens transactions and holds fewer locks; sorting by key makes transactions acquire locks in a more consistent order. Together they lower wait-cycle probability, though you must evaluate business impact and reconcile inputs/outputs.

### Question 4: If 10% of chunks must try twice, how much extra work is added?

In a simple model where 10% of chunks perform **one extra attempt** and the rest succeed on the first try, total chunk attempts rise by about **10%**. However, throughput can drop by much more than 10% due to lock waits, backoff, rollbacks, and transactions re-contending after retries.

### Question 5: How do you distinguish a job that is merely slow from one hitting deadlocks?

Inspect DB error codes/logs/deadlock graphs, check `rollbackCount` and exception counters, and correlate lock waits, transaction duration, and `StepExecution`. Workers waiting on locks without a cycle are not necessarily deadlocked.

### Question 6: When a deadlock marks one partition FAILED, will restarting the whole job duplicate writes?

There is a risk if the writer is non-idempotent or checkpoints are inaccurate. Design an operation ID ledger in the same transaction as updates as shown, keep partition ranges stable, and reconcile data after restarts; never assume Spring Batch makes external non-DB side effects exactly-once.

## 21. Pre-Production Checklist

- [ ] Classified deadlocks by SQLSTATE/vendor error code, not merely string-matching messages.
- [ ] Verified exception translation of the JDBC/JPA/driver/dialect stack is caught accurately by Spring Batch policy.
- [ ] Retries occur after rollback inside a **fresh valid transaction**, never retrying SQL inside an aborted transaction.
- [ ] Configured `faultTolerant()`, `retry(...)`, and `retryLimit(...)` appropriate for the Spring Batch version.
- [ ] Configured bounded backoff, considered jitter, and capped total duration against SLAs.
- [ ] Verified no multiple stacked retry layers accidentally multiply attempt counts too high.
- [ ] Writer never swallows exceptions; checkpoints only reflect committed transactions.
- [ ] Operation IDs and idempotency protect against retries/restarts/redeliveries, including payload checks on duplicate IDs.
- [ ] Reader/processor/writer thread safety fits multi-threaded/partitioned steps.
- [ ] Code paths updating shared resources acquire locks in consistent order where business rules permit.
- [ ] Measured transaction duration/chunk size, DB indexes/query plans, hot keys, and lock waits.
- [ ] Verified isolation levels and separated deadlocks from serialization failures.
- [ ] Instrumented metrics for deadlock rate, retries exhausted, rollbacks, committed throughput, and job SLA.
- [ ] Integration tests trigger real deadlocks and test restarts in an isolated environment.
- [ ] Tested scaling up workers/partitions and sharing the DB with online traffic.
- [ ] Runbook covers throttling load, analyzing deadlock graphs, and restarting the right `JobInstance`.
- [ ] No direct edits to `JobRepository` metadata to "skip" incidents without reconciliation.

## 22. References

- [Spring Batch Reference — Retry Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/retry-logic.html): retry mechanisms in chunk-oriented processing.
- [Spring Batch Reference — Configuring Retry](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/configuring-retry.html): configuring retryable exceptions and retry limits.
- [Spring Batch Reference — Transactions and Retry](https://docs.spring.io/spring-batch/reference/transaction-appendix.html): interactions among transactions, retries, and rollbacks.
- [Spring Batch API — FaultTolerantStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/step/builder/FaultTolerantStepBuilder.html): `retry`, `retryLimit`, `backOffPolicy`, and related policies.
- [Spring Framework — Data Access Exception Hierarchy](https://docs.spring.io/spring-framework/reference/data-access/dao.html): exception translation and persistence error classification.
- [Spring Retry — Backoff Policies](https://docs.spring.io/spring-retry/docs/current/apidocs/org/springframework/retry/backoff/ExponentialBackOffPolicy.html): exponential backoff.
- [PostgreSQL — Deadlocks](https://www.postgresql.org/docs/current/explicit-locking.html#LOCKING-DEADLOCKS): deadlock detection mechanism and prevention guidance.
- [PostgreSQL — Error Codes](https://www.postgresql.org/docs/current/errcodes-appendix.html): SQLSTATE 40P01 and 40001.
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): `pg_stat_activity` and lock monitoring.
- [MySQL — InnoDB Deadlocks](https://dev.mysql.com/doc/refman/8.4/en/innodb-deadlocks.html): deadlocks, victims, and reducing contention.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): concurrency and partitioning increasing parallel transactions.

> **Remember:** Retrying database deadlocks is only safe when the **failing transaction has rolled back**, work is re-executed in a valid transaction, and every side effect has duplicate protection across retries and restarts. Enabling retry in Spring Batch is necessary for transient glitches, but **lock acquisition order, short transactions, partitioning by business key, concurrency limits, and deadlock-rate monitoring** are what determine stability as workload grows. Never optimize worker counts while ignoring committed throughput and data correctness.
