# Backoff Between Retries in Spring Batch

> **Chapter:** Retry  
> **Goal:** Design wait intervals (*backoff*) between retry attempts during chunk processing, prevent retry storms on databases/APIs, choose among fixed/exponential/jitter policies, calculate time budgets, and verify thread safety, rollbacks, and restarts when Spring Batch runs in parallel or distributed setups. Illustrative examples use **Spring Batch 5.2.x**, Java 17, and compatible Spring Retry.

## 1. The Problem: Immediate Retries Can Make Failures Worse

A reconciliation job processing 8 million transactions uses eight workers to read, process, and write to PostgreSQL. During peak hours, the writer hits occasional `TransientDataAccessException` errors from deadlocks or temporarily unavailable connections.

A simple configuration:

```java
.faultTolerant()
.retry(TransientDataAccessException.class)
.retryLimit(4)
```

allows a failing item up to **four attempts including the initial try**. However, if the failure stems from overload, workers retrying immediately can trigger a vicious cycle:

```text
Worker A: deadlock → immediate retry → deadlock → immediate retry
Worker B: deadlock → immediate retry → deadlock → immediate retry
Worker C: timeout  → immediate retry → timeout  → immediate retry
Database: remains saturated, connection pool continues draining
```

**Backoff** adds a pause before the next attempt. The purpose is not "slowing the job down to be safe," but **giving resources time to recover, reducing contention, and spreading out retry waves**, especially when scaling across multiple threads, partitions, or remote workers.

With external services, backoff also helps honor rate limits. With databases, backoff reduces the likelihood of multiple transactions colliding again on the exact same lock set that just triggered a deadlock.

**Core takeaway:** `retryLimit` decides **how many tries remain**, while `BackOffPolicy` decides **how long to wait between those tries**. The two mechanisms work together and do not replace each other.

## 2. Definition and Lifecycle of a Retry

Suppose item `INV-10042` fails on the first try and succeeds on the third:

```mermaid
sequenceDiagram
    participant B as Batch worker thread
    participant R as Retry policy
    participant P as BackOffPolicy
    participant DB as PostgreSQL
    B->>DB: Attempt #1: write item/chunk
    DB-->>B: Transient failure
    B->>R: Is exception retryable? Quota left?
    R-->>B: Yes
    B->>P: backOff(context)
    Note over B,P: Wait first interval
    B->>DB: Attempt #2
    DB-->>B: Transient failure
    B->>R: Quota left?
    R-->>B: Yes
    B->>P: backOff(context)
    Note over B,P: Wait second interval
    B->>DB: Attempt #3
    DB-->>B: Write succeeded
    Note over B: No additional wait after success
```

In this lifecycle:

- **The first attempt has no backoff before it** from the step's retry policy itself.
- **Backoff occurs when the error qualifies for retry and a next attempt remains.**
- Once an attempt succeeds, there is no reason to wait further.
- When an exception is non-retryable or the retry budget is exhausted, there is no next attempt to wait for; the step follows the corresponding fail/skip/recovery branch.
- Backoff **does not fix a rollback-only transaction by itself**. The framework must handle rollback properly and establish a valid transaction for the next try.

The diagram above is a conceptual explanation. With `ItemWriter` failures, Spring Batch may roll back the chunk transaction, re-invoke processor/writer, and perform a recovery scan; actual method call counts do not always correspond one-to-one with *one item*'s attempt count.

## 3. Four Quantities to Keep Separate

| Quantity | Question Answered | Example |
| --- | --- | --- |
| **Retryable exception** | Should this error be retried? | `TransientDataAccessException` |
| **Retry limit** | How many times at most can it be tried? | `retryLimit(4)` = max 4 attempts |
| **Backoff policy** | How long to wait before the next attempt? | 200 ms → 400 ms → 800 ms |
| **Execution deadline** | How long may the entire operation last? | 30-second SLA for a downstream operation |

In addition, there are **chunk size**, **transaction timeout**, **worker concurrency**, and **message redelivery policy**. These parameters affect real-world duration yet **are not configured automatically by `backOffPolicy(...)`**.

An arithmetic example with `retryLimit(4)`:

```text
Attempt #1  → fail
Backoff #1  → 200 ms
Attempt #2  → fail
Backoff #2  → 400 ms
Attempt #3  → fail
Backoff #3  → 800 ms
Attempt #4  → succeed or exhaust attempts

Planned total delay = 200 + 400 + 800 = 1,400 ms
```

**1,400 ms is only the wait time**, excluding DB latency, transaction rollbacks, chunk re-reads/reprocessing, scheduling, or queue waits. If an earlier attempt succeeds, fewer waits occur.

### Backoff Is Not a Total Duration Limit

If a single attempt stalls for 20 seconds on a socket timeout, `backOffPolicy(200 ms)` will not cut that attempt short to 200 ms. Configure proper timeouts at the JDBC driver, HTTP client, transaction, and runtime environment. Job-wide deadlines must be designed and monitored separately.

## 4. Spring Batch 5.2: Where to Configure BackOffPolicy

In Spring Batch 5.2, `FaultTolerantStepBuilder` provides:

```java
backOffPolicy(org.springframework.retry.backoff.BackOffPolicy policy)
```

This policy applies to a **fault-tolerant chunk processing step**, not as a setting on `JobLauncher` or `TaskExecutorPartitionHandler`.

Configuration template:

```java
return new StepBuilder("invoiceImportStep", jobRepository)
        .<Invoice, Invoice>chunk(100, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .faultTolerant()
        .retry(TransientDataAccessException.class)
        .retryLimit(4)
        .backOffPolicy(backOffPolicy)
        .build();
```

`reader`, `processor`, `writer`, and `backOffPolicy` are application-supplied dependencies. You must declare a proper `JobRepository`, `PlatformTransactionManager`, datasource, and job before running.

**Important API note:** Per the Spring Batch 5.2 `FaultTolerantStepBuilder` Javadoc, configuring `backOffPolicy(...)` on the builder **is ignored when an explicit `retryPolicy(...)` is supplied**. Do not assume the two options are independent settings that always combine automatically; choose one consistent configuration path and test actual retries.

## 5. Fixed Backoff: Waiting an Equal Interval

Spring Retry's `FixedBackOffPolicy` is an easy choice to start with and test. Every time a wait is needed, the policy uses the same interval.

```java
import org.springframework.retry.backoff.BackOffPolicy;
import org.springframework.retry.backoff.FixedBackOffPolicy;
import org.springframework.context.annotation.Bean;

@Bean
BackOffPolicy invoiceFixedBackoff() {
    FixedBackOffPolicy policy = new FixedBackOffPolicy();
    policy.setBackOffPeriod(250L); // milliseconds
    return policy;
}
```

With `retryLimit(4)` and an item failing the first three attempts:

| Logical Step | Action | Delay Before Action |
| --- | --- | ---: |
| Try 1 | Attempt #1 | 0 ms |
| Try 2 | Attempt #2 | 250 ms |
| Try 3 | Attempt #3 | 250 ms |
| Try 4 | Attempt #4 | 250 ms |
| Total delay | Three waits | **750 ms** |

**Pros:** Simple, predictable latency planning, and easy to verify in integration tests. Fits when errors normally clear after a relatively fixed duration.

**Cons:** If 100 workers fail at the exact same instant, all 100 can wake up together 250 ms later and contend for the resource again. This is the **thundering herd** problem: fixed backoff lowers retry frequency, yet does not separate retry timestamps across workers.

With a small worker pool and mild DB contention, fixed backoff may suffice. For large clusters or rate-limited APIs, consider exponential + jitter.

## 6. Exponential Backoff: Growing Wait Intervals

`ExponentialBackOffPolicy` increases the delay after each retry in the same context, using `initialInterval`, `multiplier`, and `maxInterval`.

```java
import org.springframework.retry.backoff.BackOffPolicy;
import org.springframework.retry.backoff.ExponentialBackOffPolicy;
import org.springframework.context.annotation.Bean;

@Bean
BackOffPolicy invoiceExponentialBackoff() {
    ExponentialBackOffPolicy policy = new ExponentialBackOffPolicy();
    policy.setInitialInterval(200L); // 200 ms
    policy.setMultiplier(2.0);       // Each subsequent delay doubles
    policy.setMaxInterval(2_000L);   // Capped at 2 seconds
    return policy;
}
```

With exponential backoff **without jitter**, the ideal formula for the `k`-th wait interval (starting at `k=1`) is:

\[
d_k = \min(d_{\max},\ d_0 \times m^{k-1})
\]

Where:

- `d_0`: `initialInterval`, e.g., 200 ms;
- `m`: `multiplier`, e.g., 2;
- `d_max`: `maxInterval`, e.g., 2,000 ms;
- `k`: wait interval index, **not** attempt number.

| Wait # | Formula | Delay |
| ---: | --- | ---: |
| #1 | 200 × 2⁰ | 200 ms |
| #2 | 200 × 2¹ | 400 ms |
| #3 | 200 × 2² | 800 ms |
| #4 | 200 × 2³ | 1,600 ms |
| #5 | min(200 × 2⁴, 2,000) | 2,000 ms |
| #6 | Cap reached | 2,000 ms |

With `retryLimit(4)`, there are **at most three wait intervals** (200 + 400 + 800 = 1,400 ms); configuring `maxInterval(2_000)` does not guarantee a 2-second wait will actually occur.

**Benefit:** When a service has not recovered yet, subsequent attempts space further apart, easing load compared to constant retries.

**Limitation:** Multiple workers starting at the same time can still follow identical delays (200 → 400 → 800) and **reproduce synchronized load waves**. Exponential without jitter **does not completely solve** the thundering herd.

## 7. Jitter: Spreading Out Retry Timing Across Workers

In distributed workloads, workers A, B, and C can hit the same "HTTP 503" or "DB connection exhausted" error almost simultaneously. If all wait exactly 500 ms, they can send a synchronized burst of requests again.

**Jitter** adds randomness to wait times so workers return at staggered times.

Spring Retry provides `ExponentialRandomBackOffPolicy`:

```java
import org.springframework.retry.backoff.BackOffPolicy;
import org.springframework.retry.backoff.ExponentialRandomBackOffPolicy;
import org.springframework.context.annotation.Bean;

@Bean
BackOffPolicy invoiceBackoffWithJitter() {
    ExponentialRandomBackOffPolicy policy =
            new ExponentialRandomBackOffPolicy();
    policy.setInitialInterval(200L);
    policy.setMultiplier(2.0);
    policy.setMaxInterval(2_000L);
    return policy;
}
```

**Important detail:** Spring Retry 2.x's `ExponentialRandomBackOffPolicy` is not a "full jitter" algorithm sampling uniformly from 0 to cap. Per its Javadoc, it applies a **random factor between 1 and multiplier** to the deterministic exponential interval. Thus:

- With `initialInterval=200`, `multiplier=2.0`, the first wait can fall roughly in 200–400 ms.
- Subsequent waits are randomized within the corresponding exponential ranges.
- Never assert a fixed deterministic delay table when using jitter.
- When setting a cap, check the exact semantics of your library version and measure observed delays; if a **hard deadline** is required, enforce an explicit timeout/deadline rather than relying solely on max interval.

Example **hypothetical** values for visualization:

```text
Retry round      Worker A     Worker B     Worker C
Delay #1         235 ms       378 ms       294 ms
Delay #2         540 ms       720 ms       435 ms
Delay #3         920 ms     1,410 ms     1,150 ms
```

These values are not measured output from Spring Retry and do not represent a fixed seed. They show how three workers avoid waking up after the exact same interval.

### When Is Jitter Especially Useful?

- Clusters with dozens or hundreds of remote workers.
- Downstream services enforcing rate limits or shedding load during outages.
- Workers commonly starting together after a deploy/restart.
- Databases experiencing hotspots on specific business keys.
- All requests failing nearly simultaneously due to a network blip or service restart.

Jitter does not replace a **circuit breaker** or **backpressure**. When an API is completely down, thousands of evenly spread retries are still thousands of wasted requests if total deadlines and quotas are left unchecked.

## 8. Complete Configuration for a Chunk Step

The example below uses invoice data, PostgreSQL, and an idempotent writer. This is an instructional configuration for Spring Batch 5.2.x; reader, job, and datasource must be supplied by the application.

```java
package com.example.batch.retry;

import java.math.BigDecimal;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.retry.backoff.BackOffPolicy;
import org.springframework.retry.backoff.ExponentialRandomBackOffPolicy;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration(proxyBeanMethods = false)
public class InvoiceChunkRetryConfig {

    public record Invoice(
            String eventId,
            String invoiceId,
            BigDecimal amount) {
    }

    public static final class InvalidInvoiceException
            extends RuntimeException {
        public InvalidInvoiceException(String eventId) {
            super("Invalid invoice: " + eventId);
        }
    }

    @Bean
    BackOffPolicy chunkRetryBackoffPolicy() {
        ExponentialRandomBackOffPolicy policy =
                new ExponentialRandomBackOffPolicy();
        policy.setInitialInterval(200L);
        policy.setMultiplier(2.0);
        policy.setMaxInterval(2_000L);
        return policy;
    }

    @Bean
    ItemProcessor<Invoice, Invoice> invoiceValidator() {
        return invoice -> {
            if (invoice.eventId() == null
                    || invoice.eventId().isBlank()
                    || invoice.invoiceId() == null
                    || invoice.amount() == null
                    || invoice.amount().signum() < 0) {
                throw new InvalidInvoiceException(invoice.eventId());
            }
            return invoice;
        };
    }

    @Bean
    ItemWriter<Invoice> invoiceWriter(JdbcTemplate jdbc) {
        return chunk -> {
            for (Invoice item : chunk) {
                jdbc.update("""
                    INSERT INTO invoice_import
                        (event_id, invoice_id, amount)
                    VALUES (?, ?, ?)
                    ON CONFLICT (event_id) DO NOTHING
                    """,
                    item.eventId(), item.invoiceId(), item.amount());
            }
        };
    }

    @Bean
    Step invoiceImportStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager,
            @Qualifier("invoiceReader") ItemReader<Invoice> reader,
            @Qualifier("invoiceValidator") ItemProcessor<Invoice, Invoice> processor,
            @Qualifier("invoiceWriter") ItemWriter<Invoice> writer,
            @Qualifier("chunkRetryBackoffPolicy") BackOffPolicy backoff) {

        return new StepBuilder("invoiceImportStep", repository)
                .<Invoice, Invoice>chunk(100, transactionManager)
                .reader(reader)
                .processor(processor)
                .writer(writer)
                .faultTolerant()
                .retry(TransientDataAccessException.class)
                .retryLimit(4)
                .backOffPolicy(backoff)
                .skip(InvalidInvoiceException.class)
                .skipLimit(5)
                .build();
    }
}
```

Minimal PostgreSQL table for the example:

```sql
CREATE TABLE invoice_import (
    event_id VARCHAR(128) PRIMARY KEY,
    invoice_id VARCHAR(128) NOT NULL,
    amount NUMERIC(18, 2) NOT NULL
);
```

**Explanation:**

1. `@Bean BackOffPolicy` creates a policy instance whose configuration is immutable after startup. Spring Retry exponential policies support concurrent use because each retry set gets an independent context; never mutate bean settings while workloads run assuming in-flight retries update dynamically.
2. `retry(TransientDataAccessException.class)` retries only transient data access errors. `InvalidInvoiceException` is skipped within quota because it is a data error, not an infrastructure glitch worth waiting on.
3. `retryLimit(4)` grants at most four attempts for an item per retry policy, including the first attempt.
4. `backOffPolicy(backoff)` applies the policy in the fault-tolerant builder; no `Thread.sleep()` is needed inside `ItemProcessor` or `ItemWriter`.
5. `chunk(100, transactionManager)` defines transaction boundaries; the JDBC writer must use the datasource managed by this transaction manager.
6. `ON CONFLICT DO NOTHING` ensures re-inserting the same event ID does not create a second row, yet **does not verify payload equivalence**. Production must compare fingerprints/versions, especially for invoices/payments.
7. `retryLimit` and `skipLimit` are two separate policies; skip quota is tracked per `StepExecution` and may need a job-wide aggregation step when partitioning.
8. The example omits `invoiceReader`, `Job`, `DataSource`, or migration tools. It is a **configuration snippet** to integrate and test, not a ready-to-run app.

If the backend uses an external API instead of a DB, rather than retrying every HTTP response, use an exception classifier distinguishing `429/503` from `400/409` and verify idempotency of the remote operation.

## 9. Fixed vs. Exponential+Jitter: Choosing by Error Type

| Situation | Recommended Initial Policy | Reason |
| --- | --- | --- |
| Rare SQL deadlocks, short transactions | Low fixed (e.g., 100–300 ms) or gentle exponential | Locks are likely released quickly |
| Connection pool exhausted by spike | Exponential + jitter, while reducing concurrency | Avoids simultaneous re-acquisition of connections |
| HTTP 429 with `Retry-After` | Honor server hint, add jitter if contract allows | Avoids repeated quota violations |
| HTTP 503 during service restart | Exponential + jitter with cap and deadline | Lowers load during recovery |
| Malformed file parse error | **Do not retry** | Backoff cannot fix bad data |
| Violated business constraint | **Do not retry** | Must fail or skip/quarantine |
| Duplicate business key with different payload | **Do not retry** | This is a data conflict |
| DB permission/syntax/schema error | **Do not retry** | Requires fixing system or SQL |
| Metadata `OptimisticLockingFailureException` | Investigate ownership, do not retry blindly | Likely two updaters touching one `StepExecution` |
| Payment API with irreversible effects | Retry only with idempotency key and reconciliation | Prevents double-charging |

**Never apply one backoff policy to every exception** merely because they share `RuntimeException`. When retries cannot help, waiting only delays error reporting and ties up workers.

### Evidence-Based Initial Selection

- If an error usually clears in a few hundred milliseconds and worker count is small: fixed backoff is easy to operate.
- If outage duration is unpredictable and many workers retry together: exponential+jitter pays off.
- If upstream explicitly specifies retry timing (`Retry-After`): prioritize the upstream contract.
- If an outage lasts several minutes: stop the job or requeue with appropriate delay instead of keeping hundreds of threads asleep.

No magic numbers like 200 ms, multiplier 2, or 2-second cap are optimal for every organization. They are **starting points for benchmarking**, not mandatory production constants.

## 10. Backoff Can Tie Up Threads and Resources

Common Spring Retry `BackOffPolicy` implementations use a `Sleeper`, which defaults to thread waiting. In a chunk step running on a `TaskExecutor`, **a waiting worker thread does not process other chunks**.

```mermaid
flowchart LR
    EX["TaskExecutor: 4 threads"] --> A["Thread 1<br/>process chunk"]
    EX --> B["Thread 2<br/>backoff 800 ms"]
    EX --> C["Thread 3<br/>backoff 1,600 ms"]
    EX --> D["Thread 4<br/>process chunk"]
    A --> DB[("DB")]
    B -. "waiting" .-> DB
    C -. "waiting" .-> DB
    D --> DB
```

If 2 of 4 threads are sleeping, only 2 threads can do useful work during that window. Spinning up more workers to compensate can overload the DB again.

**Two things not to conflate:**

- "Thread waiting" **does not guarantee** transactions/connections were released. It depends on which phase backoff runs in, transaction boundaries, and resource management. For writer exceptions causing rollback, the transaction may roll back before the next try; for other branches, observe actual behavior.
- "Backoff improves throughput" does not mean each individual item is faster. It can **increase single-item latency** while lowering contention, error counts, and overall job completion time.

### When to Use Non-Blocking Delay Mechanisms?

For outages lasting minutes, consider:

- Stopping the worker/job and relaunching on a scheduler with backoff;
- routing requests to a middleware **delayed retry queue** with proper TTL/DLQ;
- using durable workflow orchestration with scheduled wakeups.

These strategies belong to a **different retry layer** than `FaultTolerantStepBuilder.backOffPolicy(...)`. They require their own delivery protocols, idempotency, and tracking; you cannot swap a `BackOffPolicy` directly for a delayed queue while keeping chunk/restart semantics identical.

## 11. Backoff, Transactions, and Writer Rollbacks

In chunk-oriented processing, when `ItemWriter.write(chunk)` throws, Spring Batch normally rolls back the **chunk transaction**, then runs retry/recovery per policy.

Example chunk with four items:

```text
Chunk = [A, B, C, D]
BEGIN TX
  INSERT A
  INSERT B
  INSERT C → deadlock / transient error
ROLLBACK TX
BACKOFF (if retryable and budget left)
BEGIN valid TX
  Writer is re-invoked with items to process
COMMIT if successful
```

This is a conceptual sequence. Inside `FaultTolerantChunkProcessor`, write scanning, replays, and distinct retry paths can occur; do not assume every writer retry is a fresh transaction with **exactly** the initial four items and a single `write()` call.

### Why Never Sleep Inside the Writer Yourself?

```java
// ANTI-PATTERN — avoid writing your own retry loop inside the writer.
for (int attempt = 0; attempt < 100; attempt++) {
    try {
        jdbc.update(sql);
        return;
    } catch (Exception ignored) {
        Thread.sleep(500);
    }
}
```

Problems:

- Fails to classify exceptions;
- may hold onto a transaction already marked rollback-only;
- swallows root causes and reports misleading status;
- blinds the framework from observing retries;
- stacks two retry layers if the Step also configures `.retry(...)`;
- risks continuing after the thread was signaled to stop;
- fails to handle idempotency if the statement committed on an external system.

**Let the framework manage retries, transactions, and backoff** at the proper layer. Keep the writer focused on side effects that are safe when re-invoked.

### InterruptedException and Stop Signals

When a job/step is stopped or a thread is interrupted, a sleeping policy can raise an interruption-related error. Never catch `InterruptedException` and ignore it to keep retrying forever. Workers must respect Spring Batch's stop lifecycle and ensure outcomes/metadata reflect non-completion.

## 12. Stateful Retry: Where Does Backoff Context Live?

In a chunk step with rollbacks, retrying processor/writer errors is typically **stateful** across transactions. Spring Batch/Spring Retry can retain a retry context tracking how many times an item has failed.

```text
Execution #1:
  item X try 1 → FAIL
  X's retry context records failure
  chunk rolls back

Next execution within the same step:
  item X returns
  restores matching retry context
  applies retry limit and backoff policy
```

Spring Batch 5.2 extension points:

- `keyGenerator(KeyGenerator)`: defines item identity for stateful retry;
- `retryContextCache(RetryContextCache)`: retains retry contexts across transactions;
- `retryPolicy(RetryPolicy)`: decides whether further retries are allowed;
- `backOffPolicy(BackOffPolicy)`: controls delays on the default builder retry path.

**Important:** Not every item receives a fresh retry context if objects are reconstructed. If `equals`/`hashCode` depends on a field mutated by the processor, matching the item again becomes unreliable. Use stable business identities or configure a key generator as needed.

**Backoff context is not a durable checkpoint.** When a JVM/process dies, in-memory retry history and wait progression are lost. `JobRepository`/`ExecutionContext` serves metadata-based restarts; it does not automatically persist "slept 800 ms, next wait must be 1,600 ms" per item.

If business rules require delaying retries across hours/days and multiple processes, maintain a **persistent retry schedule/attempt ledger** or an external orchestration mechanism.

## 13. Custom retryPolicy: An Important API Trap

The Spring Batch 5.2 `FaultTolerantStepBuilder` Javadoc states:

- `retryLimit(...)` sets max attempts; it may be ignored once an explicit `retryPolicy(...)` is set.
- `backOffPolicy(...)` is **also ignored when an explicit `retryPolicy(...)` is configured**.

Misleading example:

```java
// ANTI-PATTERN — do not assume builder configs automatically merge.
.faultTolerant()
.retry(TransientDataAccessException.class)
.retryLimit(4)
.backOffPolicy(invoiceBackoffWithJitter)
.retryPolicy(customRetryPolicy)
```

If you need a fully custom retry policy (e.g., distinct attempt caps per exception), check the builder contract for your **exact version**, wire a compatible retry/backoff path, and **measure wait times in integration tests**. Never assume backoff is running solely by glancing at Java code.

**Simpler and less error-prone when a custom policy is not yet needed:**

```java
.faultTolerant()
.retry(TransientDataAccessException.class)
.retryLimit(4)
.backOffPolicy(invoiceBackoffWithJitter)
```

`noRetry(FatalException.class)` can exclude an error type from the retry classifier when using the basic policy. However, `noRetry(...)` **is not equivalent to skip**, and does not resolve configuration conflicts with a custom `retryPolicy(...)`.

### Do Not Arbitrarily Mix `@Retryable` with Step Retry

If an HTTP client method uses `@Retryable(maxAttempts=3)` and the Spring Batch Step also sets `retryLimit(4)`, in the worst case the client operation can be called up to **12 times** on one failure path (4 step attempts × 3 client attempts), before even counting broker redeliveries or job restarts.

If both layers back off, total latency/calls can far exceed single-layer configuration. **Designate one retry-owning layer** and enforce overall deadlines and load caps.

## 14. Backoff in Multi-Threaded Steps and Partitioning

A multi-threaded step runs multiple chunks concurrently, each chunk/item with its own retry progression. Backoff on one thread **does not pause other threads**.

Example with an 8-thread pool, `retryLimit=4`, exponential policy:

- Worker 1 processes chunk A with zero errors.
- Worker 2 retries chunk B after a 400 ms delay.
- Worker 3 retries chunk C after an 800 ms delay.
- Workers 4–8 keep processing other chunks.
- The database may remain contended because total concurrency hardly drops when only a few workers sleep.

In **local partitioning** with `TaskExecutorPartitionHandler`, each partition has its own `StepExecution` and worker step. While partition 3 backs off, partition 4 can keep writing to the database.

In **remote partitioning**, workers on separate JVMs run their own retry/backoff policies; the manager does not coordinate a single cluster-wide backoff clock.

### The Hot Key Problem

If 100 partitions all update a single "end-of-day total balance" row, even cleanly split input reads still collide on **the same business key**. Jitter reduces synchronized retries, yet redesigning (partition-local aggregation then merge) is usually far more effective.

| Issue | Does Backoff Help? | Architectural Change Potentially Needed |
| --- | --- | --- |
| Mild/occasional contention | Yes | Keep concurrency reasonable |
| Same row updated continuously by 100 workers | Treats symptom only | Partition-local aggregation + merge |
| DB pool has 8 connections, 32 workers | Dampens retry bursts | Reduce workers and fix pool sizing |
| One partition holds 90% of data | Minimal effect | Rebalance workload, reduce data skew |
| 10-minute network partition | Delays only | Circuit breaker, fail/requeue, check SLA |
| Deadlock from reversed lock order | Does not fix root cause | Standardize write/lock acquisition order |

## 15. Backoff in Remote Chunking: Do Not Confuse with Broker Redelivery

In remote chunking, the manager sends `ChunkRequest`s to workers via Spring Integration and middleware such as RabbitMQ/JMS. There are **at least two** distinct retry loops:

1. **Business retry during chunk processing:** Retries at the Spring Batch/Spring Retry layer if configured on the processing worker/step.
2. **Broker redelivery:** Messages are redelivered because a consumer disconnected, missed ACK, rolled back messaging transactions, or hit broker policies.

`backOffPolicy(...)` on a fault-tolerant step **does not configure broker delays**. Conversely, a broker's delayed queue/dead-letter exchange **does not tune Spring Batch's retry policy**.

```mermaid
flowchart TD
    M["Manager"] --> Q[("Request queue")]
    Q --> W["Worker receives ChunkRequest"]
    W --> PROC["Process/write chunk"]
    PROC -->|Internal retryable error| BO["Worker backoff + retry<br/>if contract supports"]
    BO --> PROC
    PROC -->|Success| REP["Reply/ACK"]
    W -->|Crash/no ACK| REQ["Broker redelivery delay"]
    REQ --> Q
```

**Danger window:** A worker commits to the DB and crashes before sending `ChunkResponse`/ACK. The broker redelivers and another worker writes again. Backoff **never prevents duplicate effects**; you need idempotent business keys, unique constraints, or ledger/outbox designs depending on the side effects.

If middleware is configured for 5 redeliveries and the worker retries up to 4 attempts internally, one request can trigger far more than 4 business invocations, excluding restarts. Maintain an end-to-end view of **retry amplification** across all layers.

### Poison Messages

If a chunk holds a permanent schema/data error, very long backoffs merely delay failure. Classify permanent vs. transient errors, cap delivery attempts, route to DLQ/quarantine, and report accurate job status. Never let a worker ACK a broken request so the manager mistakenly thinks the chunk completed.

## 16. Timeouts, SLAs, and the Retry Budget Problem

To pick grounded delays, bound **the entire attempt cycle**, not just each individual backoff interval.

Estimation model:

\[
T_{\text{total}} \lesssim \sum_{i=1}^{N} T_{\text{attempt},i}
 + \sum_{i=1}^{N-1} d_i
 + T_{\text{rollback/recovery/queue}}
\]

Where:

- `N` is maximum attempts under the retry policy;
- `T_attempt,i` is the duration of the i-th attempt, including DB/API latency;
- `d_i` is the backoff before the next attempt;
- overhead includes rollbacks, item/chunk reprocessing, scheduling, and metadata updates.

The `≲` symbol is an estimate when input terms are bounded by explicit timeouts; it is not a hard cap if network calls can hang.

### Calculation Example

Suppose:

- `retryLimit(4)`;
- each attempt has its own 1-second max timeout;
- exponential without jitter, delays of 200, 400, and 800 ms;
- rollback/recovery assumed at most 500 ms across the whole chain.

Total **theoretical budget**:

```text
4 × 1,000 ms   = 4,000 ms for attempts
200+400+800    = 1,400 ms for backoff
Rollback/extra =   500 ms (assumed)
-------------------------------------
Total          ≈ 5,900 ms
```

If the whole-operation SLA is 3 seconds, these parameters **violate it**, even though each timeout and backoff individually sounds small.

With jitter, wait time is non-deterministic; compute envelopes or simulate the delay distribution under your real policy and measure P95/P99 rather than adding a single deterministic table.

### On Transaction Timeouts

Do not assume a 3-second transaction timeout covers an entire retry chain and post-rollback transactions. Fresh transactions/connections can be opened by the framework's retry mechanics. Define timeouts at the proper layer, measure wall-clock duration of items/chunks/jobs, and enforce orchestration deadlines when needed.

## 17. Observability: Measure Real Delays, Not Just rollbackCount

A common mistake is inspecting `StepExecution.rollbackCount` and concluding "retried 17 times." This is inaccurate:

- Rollbacks can happen from retries, skip scans, transaction timeouts, or other failures.
- One retry attempt can invoke processors/writers multiple times.
- Backoff can happen without adding another immediate rollback right at the wait step.
- Retries in HTTP clients, brokers, or external workflows are not counted automatically into `StepExecution`.

Separate three groups of telemetry:

| Group | Metric/Log | Meaning |
| --- | --- | --- |
| Retry | `retry_attempt_total`, `retry_exhausted_total` | How many retries occurred and how many exhausted budget |
| Backoff | `retry_backoff_seconds` histogram, P95/P99 | How long workers spent waiting |
| Chunk/DB | `rollbackCount`, `chunk_duration`, `db_lock_wait` | Transaction overhead and bottlenecks |
| Workload | `items_committed_per_second` | Successful business throughput |
| Worker | `executor_active`, `queue_depth` | How many threads are active/queued |
| Network | `http_429/503`, `db_pool_pending` | Is downstream overloaded? |
| Messaging | `redelivery_total`, `DLQ_depth` | Broker-layer retries |

Illustrative log:

```text
INFO  job=invoiceImportJob step=invoiceImportStep
      eventKeyHash=... worker=partition-2
      retryAttempt=2 exception=TransientDataAccessException
      plannedBackoffMs=426

INFO  job=invoiceImportJob step=invoiceImportStep
      retryAttempt=3 outcome=SUCCESS elapsedMs=1150

WARN  job=invoiceImportJob step=invoiceImportStep
      retryAttempt=4 outcome=EXHAUSTED
      downstream=db-primary errorFamily=transient-db
```

These fields are **not default Spring Batch logs**; you need listeners/instrumentation to emit them. Spring Retry provides `RetryListener` to observe attempts; to measure backoff accurately, instrument the policy or a compatible `Sleeper` in tests instead of subtracting log timestamps as exact delay (since rollbacks and thread scheduling interfere).

**Never use** `jobExecutionId`, `stepExecutionId`, `eventId`, or raw payloads as Prometheus metric labels due to extreme cardinality. Keep them in access-controlled structured logs/traces; use stable metric tags for job, step, exception family, and worker role.

## 18. Testing: Is Backoff Actually Running?

A meaningful test must distinguish **the policy computes the right delay** from **the Step actually invokes the policy on retry**.

### Test A — Fixed Backoff

Configuration:

```text
chunkSize=1
retryable=TransientDataAccessResourceException
retryLimit=3
fixedBackoff=100 ms
Writer: fails first two times, succeeds on third
```

Logical expectations:

- At most three attempts for the item;
- two wait intervals before attempt #2 and #3;
- total **planned delay** of 200 ms;
- wall-clock time must not be asserted as exact proof of 200 ms due to scheduling/transaction overhead;
- writer is invoked multiple times, yet the business effect commits only once.

### Test B — Exponential

Configure initial 100 ms, multiplier 2.0, cap 1,000 ms, with enough attempts for four backoffs.

```text
Backoff #1 = 100 ms
Backoff #2 = 200 ms
Backoff #3 = 400 ms
Backoff #4 = 800 ms
Planned sum = 1,500 ms
```

Use an instrumented/stubbed `Sleeper` supported by your project's Spring Retry version to verify **the requested intervals**, rather than running `Thread.sleep` and asserting elapsed time against tight bounds that make tests flaky.

### Test C — Jitter

With the same exponential random parameters, execute multiple retry sets and record delays. Verify:

1. Delay sequences are not identical across every retry set;
2. delays match the random multiplier semantics in Javadoc;
3. zero negative delays;
4. overall task duration stays bounded if required by the system.

**Never assert "retry #2 must be 400 ms"** for a randomized policy.

### Test D — No Retry on Data Errors

Have `ItemProcessor` throw `InvalidInvoiceException`. Configure retry only for `TransientDataAccessException`. Verify the policy **does not back off** on non-retryable errors and handles skip/fail properly.

### Test E — Exhausting Retries

With `retryLimit(3)`, have the writer always throw a transient error. Verify retry exhaustion occurs, the step does not loop forever, failure reporting is complete, and business outputs have no gaps or duplicates.

### Test F — Two Wiring Styles

Compare a step using `retryLimit(3).backOffPolicy(exponential)` with one passing an explicit `retryPolicy(custom)`. Use instrumentation to verify how the builder applies or ignores backoff; never assume both configs behave identically.

### Test G — DB Outage Under Load

Run a 2/4/8-worker pool. Inject controlled infrastructure failures. Measure:

- total retry attempts;
- P95 worker wait / DB connection pending waits;
- throughput after the DB recovers;
- rollbacks and completion time;
- whether fixed delay causes synchronized "wake-up waves";
- how much difference jitter makes.

### Test H — Kill/Restart

Kill a worker right after a chunk commit in a test environment. Restart the same `JobInstance`, verify business keys are not double-written, and confirm you do not assume in-RAM `RetryContext`/backoff counters survive.

## 19. Tuning Choices by Workload

| Workload | Starting Suggestion | Additional Checks |
| --- | --- | --- |
| Rare JDBC deadlocks | 2–4 attempts, fixed 100–300 ms | Lock ordering, indexes, DB lock waits |
| JDBC pool exhausted by too many partitions | Reduce concurrency, bounded exponential+jitter | Pool pending, connection lifetime, chunk size |
| API with explicit rate limit | Honor `Retry-After` plus cap + deadline | Idempotency key, 429 rate, SLA |
| Transient API 503s | Exponential+jitter, 2–5 attempts per SLI | Circuit breaker, P95/P99 latency |
| Hundreds of remote worker JVMs | Jitter + max in-flight + total retry budget | Retry amplification, broker redelivery |
| CPU-heavy file ETL | Usually do not retry CPU/deterministic data errors | Data quality, partitioning |
| Job with strict deadline | Derive delays and attempts from remaining window | Never let retries exceed deadline |
| Payment-system integration batch | Retry extremely conservatively | Provider dedup/idempotency and reconciliation |

These settings are **starting hypotheses for testing**, not rigid universal defaults. A system with 3 workers, a small DB, and a nightly job may run optimally with fixed backoff; a system with 300 workers and a rate-limited API generally needs jitter and better load coordination.

### Three Questions Before Raising the Multiplier

1. Is the error truly transient, or does waiting longer merely mask bad data/schema?
2. Are **sleeping** workers holding scarce resources?
3. Can the total deadline/throughput tolerate the added delays?

If you cannot answer these, measure before cranking multiplier from 2 to 5 just because "retries weren't long enough."

## 20. Common Configuration Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Configured `backOffPolicy(...)` yet no delay happens | Retry not enabled or exception non-retryable | Check `faultTolerant()`, `retry(...)`, classifier, and retry limit |
| Configured `retryPolicy(custom)` and backoff is ignored | 5.2 builder prioritizes explicit retry policy | Check Javadoc and design tested wiring |
| `retryLimit(3)` yet only two waits observed | Initial attempt counts toward the three attempts | Expected behavior |
| Exponential policy triggers synchronized request spikes | Workers share deterministic delays | Add jitter or fix coordination |
| Jitter delays do not match 200/400/800 table | Policy uses a random multiplier | Check range/distribution, not exact constants |
| Worker pool full of sleeping threads | Blocking backoff holds slots | Reduce concurrency, enforce deadlines, or use delayed queues |
| Retries prolong transactions/DB locks | Poorly placed backoff and transaction boundaries | Inspect locks/connections, adjust workflow |
| Data errors keep retrying slowly | Retry classifier too broad (`Exception.class`) | Whitelist transient errors; `noRetry`/fail/quarantine |
| HTTP 429 retries too fast | Ignoring `Retry-After` | Honor server hints and total quota |
| Huge cap chosen, job misses SLA | Counted retries but forgot total delay | Calculate time budget and stop conditions |
| Worker commits then reply is lost, output duplicated | Backoff does not guarantee idempotency | Unique business keys, outbox, replay tests |
| Broker keeps redelivering many times | Broker retries independently of Spring Batch | Configure message retry/DLQ/ACK separately |
| Restart resets backoff cadence | In-RAM retry context is non-durable | Persistent attempt ledger/delayed scheduling if needed |
| High `rollbackCount` yet low retry metric | Rollbacks are not caused solely by retries | Separate retry and rollback metrics |
| Deadlocks appear after adding workers | Shared keys/lock order or DB saturation | Reduce parallelism, fix transaction/partitioning strategy |

## 21. Comprehensive Hands-On Exercises

**Exercise 1 — Fixed delay.** Build a `chunk(1)` step with a stub writer failing transiently twice. Configure `retryLimit(3)` and fixed 100 ms backoff. Confirm at most two waits occur, not three.

**Exercise 2 — Capped exponential.** Configure initial 150 ms, multiplier 2, max 900 ms with enough attempts to trigger 150, 300, 600, 900 ms waits. Calculate the planned sum and verify with instrumentation.

**Exercise 3 — Jitter and thundering herd.** Start 16 workers simultaneously against a simulated 503 downstream. Compare retry timestamp distributions across fixed, exponential, and `ExponentialRandomBackOffPolicy`. Count requests landing in a 100 ms window.

**Exercise 4 — Deterministic failure.** Feed a schema-invalid CSV record with retry configured only for transient DB exceptions. Prove zero backoff occurs on parse errors; route to fail or quota-limited skip.

**Exercise 5 — Exhausting budget.** Stub writer always fails, `retryLimit(4)`. Verify no fifth attempt occurs in the item's retry context and the job fails/skips per policy.

**Exercise 6 — Transactions.** Write to a PostgreSQL table inside the chunk TX and fail after a few items. Verify rollback and zero partial commits. Try a non-transactional side effect to see why idempotency is mandatory.

**Exercise 7 — Multi-threaded Step.** Run pools of 1/4/8 under simulated DB contention. Measure successful throughput, retry attempts, backoff wait time, pool utilization, and lock waits.

**Exercise 8 — Remote chunking.** Have a worker commit and then crash before ACK/reply. Verify broker redelivery can still occur despite worker backoff; confirm the writer is idempotent.

**Exercise 9 — Custom RetryPolicy.** Add `retryPolicy(custom)` in a step and measure whether builder-level backoff still takes effect per 5.2 Javadoc. Write a test preventing accidental config regressions.

**Exercise 10 — SLA.** Given "an item must finish within 5 seconds," test `retryLimit(4)`, 1-second attempt timeout, 200/400/800 ms exponential delays, and assumed rollback overhead. Prove when the config breaches the deadline and propose a fix.

**Exercise 11 — Restart.** Kill a worker during an attempt's backoff wait and restart. Observe checkpoints, committed event counts, and verify that in-memory retry context is not a durable recovery store.

### Pre-Operations Checklist

- [ ] Retryable exceptions are whitelisted; permanent errors are not delayed pointlessly.
- [ ] `retryLimit` is understood as **total attempts**, including the initial attempt.
- [ ] Backoff policy fits worker count, error type, and SLA.
- [ ] Explicit caps and/or deadlines exist; not just single-interval sizing.
- [ ] Jitter considered to avoid synchronized worker wake-ups.
- [ ] Active threads/queues/DB waits measured when backoff holds threads.
- [ ] Custom `retryPolicy(...)` tested explicitly alongside backoff.
- [ ] Reader, processor, and writer handle rollbacks/retries safely; side effects are idempotent.
- [ ] Item retries, broker redeliveries, and `JobInstance` restarts are separated cleanly.
- [ ] Metrics track attempts, exhausted retries, backoff duration, and successful throughput.
- [ ] Practiced DB/API outages, lost replies, kill/restart, and verified target data.

## 22. Official References

- [Spring Batch 5.2 — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html)
- [Spring Batch 5.2.6 — FaultTolerantStepBuilder Javadoc](https://docs.spring.io/spring-batch/docs/5.2.6/api/org/springframework/batch/core/step/builder/FaultTolerantStepBuilder.html)
- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html)
- [Spring Batch 5.2 — Batch Processing and Transactions](https://docs.spring.io/spring-batch/reference/5.2/transaction-appendix.html)
- [Spring Batch 5.2 — Controlling Rollback](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/controlling-rollback.html)
- [Spring Batch 5.2 — Configuring Skip Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring-skip.html)
- [Spring Batch 5.2 — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html)
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Retry 2.x — FixedBackOffPolicy Javadoc](https://docs.spring.io/spring-retry/docs/2.0.x/apidocs/spring.retry/org/springframework/retry/backoff/FixedBackOffPolicy.html)
- [Spring Retry 2.x — ExponentialBackOffPolicy Javadoc](https://docs.spring.io/spring-retry/docs/2.0.x/apidocs/spring.retry/org/springframework/retry/backoff/ExponentialBackOffPolicy.html)
- [Spring Retry 2.x — ExponentialRandomBackOffPolicy Javadoc](https://docs.spring.io/spring-retry/docs/2.0.x/apidocs/spring.retry/org/springframework/retry/backoff/ExponentialRandomBackOffPolicy.html)
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)

> **Version Note:** Examples use **Spring Batch 5.2.x** and Spring Retry 2.x. The Spring Batch 5.2 `FaultTolerantStepBuilder` Javadoc states explicitly that builder-level `backOffPolicy` is ignored when an explicit `retryPolicy` is configured; re-verify in your deployed version, especially when upgrading to Spring Batch 6. Delay tables and benchmarks in this article are illustrative calculations, **not live measurements** from the reader's system.

**Remember:** Backoff does not turn a permanent error into a recoverable one; it only spaces **when to try again** to ease contention and protect downstream systems. A solid configuration combines **exception classifiers + retry limits + fixed/exponential/jitter + deadlines + concurrency caps**, while keeping transactions/checkpoints accurate and writers idempotent. When multiple workers and middleware retry together, measure total load rather than inspecting a single step's `backOffPolicy(...)` in isolation.
