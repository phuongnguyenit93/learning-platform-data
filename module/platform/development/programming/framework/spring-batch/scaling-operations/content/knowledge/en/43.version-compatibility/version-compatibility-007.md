# Retry Implementation Changes in Spring Batch: Compatibility and Migration from 5.x to 6.x

In the **SPRING_BATCH_SCALING_OPERATIONS** module, Spring Batch is used to process large data volumes via multi-threaded steps, parallel steps, partitioning, and suitable distributed models. When upgrading versions, a change in the **retry** mechanism can cause the same error to be retried more times than expected, wait different durations, or fail the job instead of skipping. That directly impacts throughput, downstream database and API load, idempotency, restartability, and job operations.

This lesson belongs to the **Version Compatibility** chapter, focusing on the transition from **Spring Batch 5.x to Spring Batch 6.x**, where the new chunk-oriented step implementation uses **Spring Framework 7** retry instead of **Spring Retry**. This is a change in libraries, configuration APIs, and several behaviors—not merely a method rename.

> Version scope: new API examples target Spring Batch 6.0/6.1 and the corresponding Spring Framework 7.0. Spring Batch 6 still keeps several legacy chunk APIs deprecated to support transition. When running on a specific version, check the exact API docs for that version and your application's dependency tree.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish item/chunk-level retry, service-call retry, broker redelivery, and `JobExecution` **restart**.
2. Explain why `FaultTolerantStepBuilder` and `org.springframework.retry.RetryPolicy` in legacy config differ from `ChunkOrientedStepBuilder` and `org.springframework.core.retry.RetryPolicy` in the new config.
3. Migrate retry limits, exception classification, and backoff policies without accidentally altering downstream call counts.
4. Recognize behavioral shifts when exceptions occur in listeners, during item reads, and when chunk transactions roll back.
5. Verify compatibility for multi-threaded steps, partitioning, remote workers, and job restarts before deployment.

## 2. Which Layer Does Retry Actually Live In?

Suppose a step reads 1 million orders, processes each order, and writes results to a database. A SQL statement hitting a deadlock may succeed if retried after a pause; conversely, a malformed record usually fails on the tenth attempt too.

```mermaid
flowchart TD
    A[JobExecution / StepExecution] --> B[Read a chunk]
    B --> C[Process and write]
    C --> D{Success?}
    D -- Yes --> E[Commit chunk and save progress]
    D -- Error --> F{RetryPolicy allows?}
    F -- Yes --> G[Backoff and retry]
    G --> C
    F -- No --> H{SkipPolicy allows?}
    H -- Yes --> I[Skip per rules; continue]
    H -- No --> J[Rollback / Step FAILED]
    J --> K[Operator can validly restart job]
```

This diagram illustrates the overall business decision; the internal order of read, process, write, and post-error chunk scanning can be more complex, especially for write errors. Remember that **retry does not equal commit**. Each attempt may execute in a new transaction or a new chunk pass depending on the stage and configuration.

| Mechanism | Triggered By | Scope, Characteristics | Distinct From |
|---|---|---|---|
| **Step retry** | Chunk step retry policy | Retries eligible read/process/write failures; interacts with rollback and skip | Full job restart |
| **Method/service retry** | `RetryTemplate`, `@Retryable`, or HTTP client | Retries a specific call; can sit inside an item processor/writer | Step retry—if both are enabled, attempt counts multiply |
| **Message redelivery/replay** | Broker ack, retry topic, DLQ | A message is redelivered after failure | Spring Batch checkpoints |
| **Job restart** | `JobRepository`, operator/launcher | Resumes a restartable `JobInstance` from persisted state | Retry counters inside a single run |

To operate safely, identify **which layer owns primary retry responsibility**. For instance, if an HTTP client already retries 3 times and the step also retries 3 times, actual requests during sustained outages can far exceed the number visible in batch configuration.

## 3. Timeline and Key Changes Between 5.x and 6.x

| Aspect | Spring Batch 5.x | Spring Batch 6.x, New Chunk Implementation |
|---|---|---|
| Retry mechanism | Based on **Spring Retry** for traditional fault-tolerant chunk processing | Based on **Spring Framework 7** retry |
| Step implementation | Usually `TaskletStep` + `ChunkOrientedTasklet`; `SimpleStepBuilder`/`FaultTolerantStepBuilder` builders | `ChunkOrientedStep`; `ChunkOrientedStepBuilder` builder |
| Chunk creation | `.chunk(100, transactionManager)` | `.chunk(100).transactionManager(transactionManager)` |
| Custom retry policy | `org.springframework.retry.RetryPolicy` | `org.springframework.core.retry.RetryPolicy` |
| Backoff configuration | Typically `org.springframework.retry.backoff.BackOffPolicy` | Typically `delay`, `jitter`, `multiplier`, `maxDelay` on Framework 7 `RetryPolicy` |
| Dedicated retry listener | `org.springframework.retry.RetryListener` when using Spring Retry | `org.springframework.core.retry.RetryListener` via the new retry API |
| Skip | `skip`, `skipLimit`, `SkipPolicy` on fault-tolerant builder | Has `skip`, `skipLimit`, `SkipPolicy`; new implementation organizes skip handling around `SkipPolicy` |
| Legacy APIs | Standard choice | Several APIs still compile but are **deprecated**, scheduled for removal in a future major version |

Milestone: `ChunkOrientedStep` existed experimentally since **5.1** and became the stable choice in **6.0**. Therefore, **upgrading dependencies alone without switching builders** can leave the project running on the legacy path. Never conclude that every Spring Batch 6 application immediately uses the new retry implementation. When evaluating a specific job, check both **which `.chunk(...)` method is called and which builder is returned**.

Official references for this change: [What's new in Spring Batch 6](https://docs.spring.io/spring-batch/reference/6.0/whatsnew.html), [Spring Batch 6.0 Migration Guide](https://github.com/spring-projects/spring-batch/wiki/Spring-Batch-6.0-Migration-Guide).

## 4. Most Common Pitfall: `retryLimit` and `maxRetries` Do Not Count the Same Way

In the traditional Spring Batch 5 builder, `retryLimit(3)` means at most **3 processing attempts** for a failed item, including the initial attempt; in other words, at most **2 retries**.

In **Spring Framework 7**'s `RetryPolicy`, `maxRetries(3)` means at most **3 retries after the initial attempt**, i.e., at most **4 total executions**. Framework 7 Javadoc and documentation state the formula:

```text
totalAttempts = 1 initial attempt + maxRetries

Spring Batch 5 legacy: retryLimit(3)  -> max 3 calls (1 + 2)
Spring Framework 7:   maxRetries(3) -> max 4 calls (1 + 3)
To keep 3 calls with the new policy: maxRetries(2)
```

| Configuration | Max Calls on Continuous Failure | Notes |
|---|---:|---|
| Legacy `.retryLimit(1)` | 1 | No retry |
| Legacy `.retryLimit(3)` | 3 | 1 initial + up to 2 retries |
| New `RetryPolicy.builder().maxRetries(0)` | 1 | No retry |
| New `RetryPolicy.builder().maxRetries(2)` | 3 | Equivalent to three attempts in the legacy example |
| New `RetryPolicy.builder().maxRetries(3)` | 4 | One more attempt than legacy `retryLimit(3)` |

The new `ChunkOrientedStepBuilder` also provides convenience methods `.retry(...)` and `.retryLimit(long)`; the new API Javadoc defines `retryLimit` by number of **retry attempts**. Do not assume the name `retryLimit` guarantees legacy semantics once you switch builders. When you need explicit control over delays, exceptions, and attempt counts, use an explicit `RetryPolicy` as shown below.

**Impact on large workloads:** if 200 partitions each hit errors on 100 items, adding just one extra retry generates tens of thousands of additional requests or transactions. Recalculate limits from **actual call counts** rather than copying raw configuration integers.

## 5. Code Migration: Spring Batch 5 to Spring Batch 6

### 5.1. Spring Batch 5.x Configuration (Legacy)

Example of a step reading and writing `Order`, retrying deadlocks up to 3 attempts with increasing wait between attempts. The snippet illustrates the configuration method; `reader` and `writer` beans are defined elsewhere.

```java
// Spring Batch 5.x
// ItemReader/ItemWriter types live in org.springframework.batch.item.*
// Spring Retry: org.springframework.retry.backoff.ExponentialBackOffPolicy

@Bean
Step legacyOrdersStep(
        JobRepository repository,
        PlatformTransactionManager tx,
        ItemReader<Order> reader,
        ItemWriter<Order> writer) {

    ExponentialBackOffPolicy backoff = new ExponentialBackOffPolicy();
    backoff.setInitialInterval(200L);
    backoff.setMultiplier(2.0);
    backoff.setMaxInterval(2000L);

    return new StepBuilder("ordersStep", repository)
            .<Order, Order>chunk(100, tx)
            .reader(reader)
            .writer(writer)
            .faultTolerant()
            .retry(DeadlockLoserDataAccessException.class)
            .retryLimit(3)
            .backOffPolicy(backoff)
            .build();
}
```

If deadlock errors persist, at most 3 attempts run under the legacy limit. `Order` is an illustrative domain type; the example uses `DeadlockLoserDataAccessException` from `org.springframework.dao` to represent a transient failure.

### 5.2. Spring Batch 6.x Configuration with Spring Framework 7 Retry

Key imports for the **new API path**:

```java
import java.time.Duration;
import org.springframework.batch.core.step.Step;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.infrastructure.item.ItemReader;
import org.springframework.batch.infrastructure.item.ItemWriter;
import org.springframework.core.retry.RetryPolicy;
import org.springframework.dao.DeadlockLoserDataAccessException;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.context.annotation.Bean;
```

In Spring Batch 6, item interfaces such as `ItemReader` and `ItemWriter` reside in package **`org.springframework.batch.infrastructure.item`**; when migrating the whole module, update related imports as well. The method can be written as:

```java
// Spring Batch 6.x + Spring Framework 7.x
@Bean
Step ordersStep(
        JobRepository repository,
        PlatformTransactionManager tx,
        ItemReader<Order> reader,
        ItemWriter<Order> writer) {

    RetryPolicy retryPolicy = RetryPolicy.builder()
            .includes(DeadlockLoserDataAccessException.class)
            .maxRetries(2)                    // 1 initial + 2 retries
            .delay(Duration.ofMillis(200))
            .multiplier(2)
            .maxDelay(Duration.ofSeconds(2))
            .jitter(Duration.ofMillis(50))
            .build();

    return new StepBuilder("ordersStep", repository)
            .<Order, Order>chunk(100)
            .transactionManager(tx)
            .reader(reader)
            .writer(writer)
            .faultTolerant()
            .retryPolicy(retryPolicy)
            .build();
}
```

Here the maximum call count matches legacy; the jitter strategy is an **intentional addition** to reduce synchronized retry bursts across workers. If test comparison requires matching the exact old backoff schedule first, preserve `delay`, `multiplier`, and `maxDelay` identically, then evaluate jitter's impact separately.

In this example, `RetryPolicy` is Framework 7's `org.springframework.core.retry.RetryPolicy`; if the IDE auto-imports `org.springframework.retry.RetryPolicy` from Spring Retry, the new `ChunkOrientedStepBuilder`'s `.retryPolicy(...)` will reject the type. Similarly, `org.springframework.core.retry.RetryListener` is not interchangeable with `org.springframework.retry.RetryListener`.

### 5.3. Do Not Confuse the Two `RetryTemplate`s

An application can simultaneously contain:

- `org.springframework.retry.support.RetryTemplate`: from the **Spring Retry library**; may still be used by other services or the legacy path.
- `org.springframework.core.retry.RetryTemplate`: from **Spring Framework 7**; paired with `org.springframework.core.retry.RetryPolicy`.

The two classes share similar names but are not drop-in replacements in constructors, callbacks, listeners, exceptions, or attempt-count semantics. If the project invokes `RetryTemplate` manually inside a business bean, migrate that code **separately** from batch step configuration and verify where the Spring Retry dependency is still needed. Do not drop the dependency merely because one step changed.

## 6. Which Errors Should Retry? Which Should Skip or Fail?

`RetryPolicy` should only retry errors likely to disappear when re-attempted after a delay. Deterministic failures and invalid data need different handling paths.

| Case | Typically Appropriate Handling | Reason |
|---|---|---|
| Deadlock or transient DB disconnect | Bounded retry with backoff | Lock/connection can recover |
| HTTP 429 or 503 from downstream | Retry with backoff, honoring `Retry-After` when appropriate | Avoid adding load to an already overloaded system |
| Timeout when write outcome is unknown | Retry **only after idempotency/reconciliation** | Receiver may have committed even though client missed the response |
| Deterministic malformed file parse error | Skip/quarantine or fail per data rules | Repeating never fixes the payload |
| Unique constraint violation from duplicate data | Deduplicate or fail depending on business rules | Blind retry repeats the error forever |
| Wrong authorization/credentials | Fail, fix configuration, then restart | Never retry endlessly when credentials do not change |
| `OutOfMemoryError` or severe resource exhaustion | Fail and investigate | Immediate retry can worsen process instability |

Spring Framework 7 lets policies constrain exceptions with `includes(...)` and `excludes(...)`. Matching traverses nested cause chains (*causes*) per Framework docs; therefore, when moving from Spring Retry, inspect real wrapper exceptions from JDBC, HTTP clients, or message handlers so you do not inadvertently widen or narrow the retried exception set.

With the Spring Batch 6 new builder, convenience methods `.retry(...)` and `.retryLimit(...)` still exist. Specifically, **if you set only `retryLimit` without specifying exception types, the new API may broadly retry `Exception` (excluding `Error`)**. In batches with complex input data, explicitly specify the retryable exception set.

If skipping is needed after retries exhaust, declare a **`SkipPolicy`** for the corresponding exceptions and test post-retry-exhaustion behavior. Never use skip as a way to swallow widespread infrastructure failures. Also persist failed records to quarantine/DLQ if operational procedures require later recovery.

## 7. Retry with Chunk Transactions, Side Effects, and Restarts

A fault-tolerant step typically reads multiple items per chunk before processing and writing. When the writer fails, the transaction can roll back; items may be reprocessed or rewritten during recovery. Depending on how failures occur, **the same item can pass through processor/writer multiple times**, even with bounded retries.

```mermaid
sequenceDiagram
    participant B as Batch step
    participant D as Database
    participant S as External service
    B->>D: Begin chunk transaction
    B->>S: Send update for order #42
    S-->>B: Success
    B->>D: Write chunk data
    D--xB: Deadlock
    B->>D: Rollback transaction
    Note over B,S: External side effect may already have occurred
    B->>D: Retry chunk / item per policy
    B->>S: May send order #42 again
```

If actions occur outside the DB managed by the chunk transaction (e.g., REST APIs or brokers), database rollback **cannot roll back external calls**. You need business-key idempotency keys, unique constraints, or a transactional outbox. Switching the retry engine from Spring Retry to Spring Framework 7 does not create an exactly-once guarantee.

With `ItemReader`, the risk is even subtler: retrying `read()` is only safe if the error does not cause the reader to advance past an item before returning it. Example of an **unsafe** design:

```java
@Override
public Order read() throws Exception {
    Order value = delegate.read();  // source already consumed
    validate(value);                // throws -> item lost if read() retry fetches next item
    return value;
}
```

Instead, move deterministic validation into the processor with a skip/quarantine policy, or write the reader so cursor/offset only advances after reading completes safely. JDBC paging readers typically re-query the page if an error occurs before advancing position; cursor readers holding long-lived connections have their own recovery constraints. Never assume merely configuring retry makes every reader retry-safe or restart-safe.

**Restart differs from retry:** job restart relies on `JobRepository`, `ExecutionContext`, step status, and job parameters identifying the same `JobInstance`. Restarting a job can revisit items processed prior to a crash or prior to checkpoint persistence. When upgrading major versions, test restarts against realistic copies of metadata/input, reconcile business outputs, and confirm checkpoint persistence remains compatible. In particular, Spring Batch 6 defaults to *resourceless* infrastructure in some configurations; applications requiring durable restarts must explicitly configure a persistent `JobRepository`.

## 8. Listener Behavior Changes When Upgrading to Spring Batch 6

This difference is easy to miss when only fixing compile-time APIs:

**In v5:** exceptions from certain listeners could be wrapped into `StepListenerFailedException` and flow through retry/skip like item-processing errors.

**In the new v6 chunk implementation:** exceptions thrown from `ItemReadListener`, `ItemProcessListener`, `ItemWriteListener`, and similar step listeners are treated as **extension-point** errors, not read/process/write errors. They can fail the step with `FatalStepExecutionException` and are **not retried or skipped by item policies**.

Example:

```java
// Anti-pattern: expecting the step's retry policy to retry audit listener failures.
@Override
public void afterWrite(Chunk<? extends Order> items) {
    remoteAuditClient.send(items);  // timeout -> v6 step may FAIL immediately
}
```

If an audit action is mandatory and must retry alongside items, place it inside the **reader, processor, or writer** at the right business boundary, or move to a transactional outbox. If a listener is purely observational, handle metric/log errors locally at an appropriate level instead of letting monitoring failures abort the entire batch.

Related change: with the new `ChunkOrientedStep`, `beforeChunk`, `afterChunk`, and `onChunkError` callbacks run **within the chunk transaction context** per the new API. `afterChunk` is called before the actual commit finishes. Never call an un-rollbackable external service inside `afterChunk` assuming the chunk has definitely committed; if post-commit notifications are needed, use a post-commit/outbox mechanism. If `onChunkError` must write an audit record that survives rollback, use an appropriate independent transaction (e.g., `REQUIRES_NEW`) and test it directly.

## 9. Impact on Scaled Systems: Multi-Threading, Parallel Steps, Partitioning

Retries multiply resource consumption proportionally to failing item count, attempt count, and concurrency. Version upgrades require benchmarking the same workload under both configs to detect shifts in throughput as well as dependency pressure.

| Pattern | Risk When Retry Changes | Design Controls |
|---|---|---|
| Multi-threaded chunk step | Multiple threads retry simultaneously, causing lock contention and pool exhaustion | Policies hold no unsafe mutable state; cap task executor, backoff, and connection pool |
| Parallel steps | Multiple steps concurrently retry queries against one table/API | Disjoint data ranges, global throughput budget, and per-step observability |
| Local partitioning | Mass partition failures trigger retry storms | Non-overlapping partition keys, cap `gridSize` and concurrency to capacity |
| Remote partitioning | Workers on mismatched versions interpret policies/exceptions differently | Align worker versions, payload/schema, retry contracts, and restart state |
| Remote chunking | Chunk messages redelivered after failures; side effects may repeat | Correlation IDs, idempotency, transaction-aligned acks, and protocol versioning |

For example: 8 workers × 4 threads/worker = 32 concurrent threads. If each thread calls an API up to 4 attempts instead of 3, a single failure wave can generate up to 128 calls instead of 96 calls for 32 items—not counting HTTP client or broker retries. With a 1-second timeout per attempt, both traffic and worker hold time climb substantially.

For beans shared across multithreading (reader/processor/writer), verify thread safety of each bean. Never share mutable `RetryContext`, hand-rolled retry counters, or shared cursors across partitions without proper synchronization contracts. Per-item state must be clearly isolated so retrying item A does not corrupt item B.

**V6 also changes the concurrency model of the new chunk step** to a producer–consumer architecture with a bounded queue. Consequently, retry benchmark numbers can shift due to both concurrency and retry implementation changes. When measuring, hold chunk size, dataset, worker count, connection pool, latency, and error distribution fixed; only then vary one parameter at a time.

## 10. Avoiding Nested Retries and Retry Storms

```mermaid
flowchart LR
    A[Batch retry: max 3 processor calls] --> B[HTTP client retry: max 3 requests]
    B --> C[Downstream API]
    C --> D{Rate limited?}
    D -- Yes --> E[429 / 503]
    E --> A
```

Suppose an outer batch step allows up to **3 processor calls** (1 initial + 2 retries). Inside the processor, an HTTP client also makes up to **3 requests**. When all attempts fail and the outer layer always re-invokes the inner layer, a single item can generate **9 requests**; if the broker redelivers the message, the total grows even further.

Operational principles:

1. Explicitly choose where primary retry lives and know the total *retry budget* of the entire flow.
2. Use **exponential backoff + jitter** when many workers call a shared service; cap maximum wait time.
3. Distinguish transient failures from deterministic ones; pause or trip a circuit breaker/load-shedding control if downstream does not recover.
4. Size timeouts, thread pools, connection pools, and partition counts so retries do not starve capacity for new data.
5. For operations with side effects, use durable idempotency keys; log attempt counts, correlation IDs, and final outcome statuses.

Do not automatically assume `@Retryable` on a bean method equals Spring Batch retry: proxy invocation, transaction advice, and errors inside read/process/write behave differently. If intentionally using Framework 7's `@Retryable`, examine the AOP/transaction ordering of that method alongside the chunk transaction.

## 11. Pre-Release Compatibility Testing Plan

Implementation changes must be verified through **actual runtime behavior**. A passing build only proves source-level compile compatibility; it does not prove call counts, rollbacks, skips, or restarts stayed equivalent.

| Scenario | Failure Setup | Expectation / Verification |
|---|---|---|
| Immediate success | Writer succeeds on first try | 1 call, chunk commits once |
| Transient recovery | First 2 attempts deadlock, 3rd succeeds | With `maxRetries(2)`: 3 attempts; final data written once |
| Retry exhausted | Continuous deadlocks | Exhausts policy limit then fails/skips per rule; no infinite calls |
| Deterministic data error | Parse/validation failure | Does not burn multiple retries; skips/quarantines/fails per policy |
| Nested-cause exception | Wrapper containing transient cause | Include/exclude matching works on real exception chains |
| Listener throws | Audit or metrics callback throws | V6 treats as listener failure; do not expect item retry/skip |
| Writer rollback | DB write fails after processor called API | Side effect deduplicated, DB commits no partial chunk |
| Reader fails mid-read | Reader throws before returning item | Does not skip records or corrupt checkpoint |
| Restart after crash | Stop before/after chunk commit | No lost items; no duplicated business results |
| High partition/thread count | 8–32 workers hit 429/timeout together | Throttle/backoff works, pools retain capacity, no retry storm |
| Mixed-version rollout | Old/new workers run distributed together | Allowed only after contract verification; prefer uniform runtime |

To verify Spring Framework 7's counting semantics at the unit level, you can test the following policy directly (this is the **Framework retry API**, not the entirety of Batch transaction semantics):

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.core.retry.RetryPolicy;
import org.springframework.core.retry.RetryTemplate;

RetryPolicy policy = RetryPolicy.builder()
        .includes(IllegalStateException.class)
        .maxRetries(2)
        .build();

AtomicInteger attempts = new AtomicInteger();
String result = new RetryTemplate(policy).invoke(() -> {
    if (attempts.incrementAndGet() < 3) {
        throw new IllegalStateException("temporary failure");
    }
    return "OK";
});

// Expected: result = "OK" and attempts.get() = 3.
```

When integration-testing steps, measure retry attempts, transaction rollbacks, committed items, `readCount`, `writeCount`, `skipCount`, latency, and external side effects together. A `retryCount` in custom metrics or logs does not necessarily share the same definition across implementations; clarify measurement units before comparing dashboards.

## 12. Runbook for Upgrading Retry on a Large-Data Batch Job

A migration roadmap applicable in production systems:

1. **Lock baseline:** inventory Spring Batch, Spring Framework, Spring Retry, Spring Boot, and starter versions; document job/step topology, concurrency, and current retry/skip/backoff settings.
2. **Build an error contract matrix:** for each read/process/write stage, define retryable exceptions, max total calls, wait times, and transaction impact.
3. **Switch builders deliberately:** replace legacy `.chunk(size, tx)` with `.chunk(size).transactionManager(tx)` when adopting the new implementation; update `ItemReader`/`ItemWriter`, policy, and listener imports accordingly.
4. **Calibrate attempt counts:** convert legacy `retryLimit` in terms of total executions, specifically avoiding blindly copying 3 to `maxRetries(3)` if the goal remains 3 total calls.
5. **Decouple listener errors:** check whether listeners call external services or write data needing retry; move business work into reader/processor/writer or an outbox where appropriate.
6. **Run controlled fault tests:** deadlock, timeout, 429/503, poison items, nested exceptions, crash between commit and ack, job restart, and concurrent partitions.
7. **Benchmark with representative load:** measure p95/p99 chunk duration, DB contention, transaction rollbacks, API requests/sec, retry exhaustions, DLQ backlog, and total job duration.
8. **Roll out in stages:** verify manager/worker and old checkpoint compatibility before running live data; keep a version rollback plan and plan for in-flight jobs.
9. **Monitor post-upgrade:** compare retry rates, error frequencies, backoff durations, skip counts, efficiency, and final business record counts using identical criteria.

### Migration Decision Example

An ingestion job processes 5 million records using 12 partitions. Before upgrading, `retryLimit(3)` and `ExponentialBackOffPolicy` handled transient deadlocks while parse errors were skipped. When moving to the new `ChunkOrientedStepBuilder`:

- Choose `RetryPolicy.builder().includes(DeadlockLoserDataAccessException.class).maxRetries(2)...` to preserve at most 3 total calls.
- Port backoff parameters to the new policy, adding jitter after establishing a baseline.
- Verify `SkipPolicy` for parse errors and avoid configuring a catch-all retry on `Exception.class`.
- Test writer failures causing rollbacks, ensuring business keys/unique constraints prevent duplicates.
- Test on 1, 4, and 12 partitions while comparing DB connection pool usage, deadlock counts, chunk latency, and restart effectiveness; only increase concurrency once real bottlenecks are measured.

## 13. Common Migration Mistakes and How to Spot Them

| Symptom | Likely Cause | Remediation |
|---|---|---|
| `.retryPolicy(...)` type mismatch | Imported `org.springframework.retry.RetryPolicy` into the new builder | Switch to `org.springframework.core.retry.RetryPolicy` |
| Upgraded to Spring Batch 6 yet retry still runs legacy style | Using deprecated `.chunk(size, tx)` and `FaultTolerantStepBuilder` | Switch to `.chunk(size).transactionManager(tx)` per migration guide |
| Abnormal jump in API call volume | Treated `maxRetries` as total attempts; nested retries active | Measure real attempts, bound budget per layer |
| Listener error marks step FAILED | V6 does not apply item retry/skip to listener exceptions | Handle listener errors locally or move work to proper stage |
| Reader skips rows after transient error | Reader advanced position before throwing | Make reader retry-safe, add zero-record-loss tests |
| Job creates duplicates after restart | Non-transactional side effect or non-idempotent writer | Outbox, unique constraints, business keys, and reconciliation |
| Multiple partitions time out simultaneously | Retry storm and missing backpressure | Backoff with jitter, reduce concurrency, cap connections/rate |
| Jobs fail to restart after version change | Metadata/`ExecutionContext` or repository infra incompatible | Migrate on realistic data copy; verify persistent repository and checkpoints |

## 14. Self-Assessment Questions

1. Why is legacy Spring Batch 5 `.retryLimit(3)` not directly equivalent to Spring Framework 7 `.maxRetries(3)`?
2. How can you tell the legacy path apart from the new implementation path when both run on Spring Batch 6?
3. If an HTTP client's `@Retryable` tries 3 times and batch retry runs 4 attempts, what is the worst-case request count for one item? What configuration limits this?
4. An `ItemReadListener` hits a timeout calling an audit service. Why might outcomes differ between v5 and v6? Where should you move this logic?
5. A reader reads an item, increments its offset, and then `validate()` throws. What bug can happen on retry? What is the right fix?
6. With 16 partitions writing to a deadlock-prone table, which metrics would you measure to decide whether to raise or lower retry/concurrency?

**Hints:** the core formula is `1 + maxRetries` in Framework 7; distinguish builders/APIs by the `.chunk(...)` signature; nested retries multiply attempts; keep mandatory non-transactional side effects out of listeners; keep reader state safe; tune based on error rates, throughput, rollbacks, saturation, and final business outcomes.

## 15. Official Reference Documentation

- [Spring Batch 6.0 — What's new](https://docs.spring.io/spring-batch/reference/6.0/whatsnew.html): new chunk-oriented processing and retry implementation.
- [Spring Batch 6.0 Migration Guide](https://github.com/spring-projects/spring-batch/wiki/Spring-Batch-6.0-Migration-Guide): builder migration and fault-tolerance/listener/transaction changes.
- [Spring Batch 6.1 — ChunkOrientedStepBuilder API](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/step/builder/ChunkOrientedStepBuilder.html): new retry/skip/transaction/concurrency APIs.
- [Spring Batch 6.x — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/6.0/step/chunk-oriented-processing/retry-logic.html): retrying readers, processors, writers, and reader item-loss risks.
- [Spring Framework 7 — Resilience Features](https://docs.spring.io/spring-framework/reference/7.0/core/resilience.html): `RetryPolicy`, `RetryTemplate`, `maxRetries` semantics, delay, jitter, and nested exceptions.
- [Spring Batch 5.2.6 — FaultTolerantStepBuilder API](https://www.springframework.org/spring-batch/docs/current/api/org/springframework/batch/core/step/builder/FaultTolerantStepBuilder.html): legacy API cross-reference.

The most important rule when upgrading retry implementations is **preserving the error-handling contract**: which errors are retried, maximum attempts, inside which transaction, whether exhaustion skips or fails, and whether restarts repeat side effects. Compatibility must be proven with realistic failure scenarios, especially for parallel jobs and large-data workloads.
