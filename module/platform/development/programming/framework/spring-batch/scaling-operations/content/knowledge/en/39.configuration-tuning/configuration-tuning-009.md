# Tuning Retry Backoff When Scaling Spring Batch

## Learning objectives

After this lesson, you will be able to:

- Understand **retry**, **backoff**, **jitter**, **retry budgets**, and **retry amplification** in batch jobs with multiple threads, partitions, or remote workers.
- Classify **transient, retryable** errors versus errors **unrecoverable via retry**, avoiding retrying bad data or non-idempotent side effects.
- Configure Spring Batch **5.x / Java 17** with `FaultTolerantStepBuilder.retry(...)`, `retryLimit(...)`, and Spring Retry `backOffPolicy(...)`.
- Distinguish fixed delay, exponential backoff, and exponential random backoff, and choose caps aligned with SLAs, transaction timeouts, and DB/broker load.
- Recognize that retries occur across **item/chunk/step/message/job** layers rather than blindly applying one retry limit everywhere.
- Calculate wait cost, max attempts, and retry impact on throughput, HikariCP connection usage, and RTO/RPO.
- Design retries alongside **rollback, checkpoint, restart, idempotency, and duplicate delivery** across multi-threaded steps, parallel steps, partitioning, and remote chunking.
- Test using **JUnit 5, Spring Retry `RetryTemplate`, and fake `BackOffPolicy` implementations** instead of guessing timings with `Thread.sleep`.
- Instrument retry attempts, backoff durations, exhausted retries, and successful business commits to tune from metrics rather than raising limits by guesswork.
- Build tuning tables, fault-injection experiments, and runbooks for production DB/HTTP/broker incidents.

## 1. Scenario: adding workers triggers a system-wide retry storm

The **SPRING_BATCH_SCALING_OPERATIONS** module targets large workloads via multi-threaded steps, parallel steps, partitioning, and multi-JVM setups. High throughput requires measuring bottlenecks, guaranteeing thread safety, preserving retry/restart correctness, and sizing to real resources.

Suppose a job ingests **8 million orders** from an immutable snapshot into PostgreSQL using 16 workers. A contention burst causes roughly 40 transactions to fail simultaneously trying to acquire locks. If each worker immediately retries 5 times:

~~~text
Initial try: 40 contending requests
Retry #1:    40 requests nearly simultaneously
Retry #2:    40 requests nearly simultaneously
Retry #3:    40 requests nearly simultaneously
Retry #4:    40 requests nearly simultaneously
Retry #5:    40 requests nearly simultaneously
~~~

Instead of letting the DB recover, unspaced retries drive up **lock waits, connection pending counts, transaction latencies, and retry counts**. Attempt rate/s looks impressive while **business goodput**—valid committed records—drops.

~~~mermaid
flowchart TD
    F["Temporary DB slowdown / lock contention"] --> R["Multiple chunks fail"]
    R --> I["Immediate retry"]
    I --> Q["Extra DB requests, locks, pool contention"]
    Q --> F
    R --> B["Bounded backoff + jitter"]
    B --> S["Spread retry attempts over time"]
    S --> C["DB gets breathing room, useful commits"]
~~~

**Retry backoff** is a policy spacing delays **between attempts after an error**; it does not turn invalid data into valid data, increase database capacity on its own, or provide exactly-once semantics. Its goal is preventing cascading feedback loops, improving the odds a retry succeeds, and preserving recoverability.

## 2. Where do retry and backoff differ?

| Term | Meaning | Limit |
| --- | --- | --- |
| **Attempt** | One invocation of read/process/write or retryable action | May not commit |
| **Retry** | Re-executing after a classified failure | Can duplicate side effects if operation is non-idempotent |
| **Retry limit** | Ceiling on attempts per policy within one retry scope | Does not synchronize automatically across restarts, pods, or brokers |
| **Backoff** | Waiting interval between two attempts | Cannot make the DB faster long-term if load exceeds capacity |
| **Initial delay** | First wait interval when a retry is needed | Not synonymous with query timeout |
| **Multiplier** | Growth factor between consecutive retry delays | Does not keep waits exact when jitter is active |
| **Maximum interval (cap)** | Ceiling for a single backoff wait | Distinct from total elapsed retry time |
| **Jitter** | Randomization to avoid lockstep retries | Does not replace concurrency control or circuit breakers |
| **Retry budget** | Cap on retry volume per window/target/system | Requires coordination when multiple JVMs share a DB |
| **Exhausted retry** | Policy has no remaining retries | Step may fail or invoke skip/recovery if configured |
| **Idempotency** | Re-running an operation creates no duplicate business errors | Does not waive keeping inputs/snapshots stable |

Example policy with **at most four attempts, including the initial try** (explicitly defined for this example):

~~~text
Attempt 1 --fail--> wait 250 ms
Attempt 2 --fail--> wait 500 ms
Attempt 3 --fail--> wait 1000 ms
Attempt 4 --fail--> exhausted

Max 4 attempts
At most 3 waits before subsequent attempts
Total wait time if all fail = 1750 ms
~~~

This timeline counts **backoff only**; total duration also includes SQL execution, transaction rollbacks, queue waits, serialization, and other costs.

**API note:** exact terminology and counting semantics of `retryLimit` in Spring Batch/Spring Retry must be checked against your exact version and configuration; never infer from the "4 attempts including initial try" example that every layer shares identical counting semantics. Always test actual invocation counts.

## 3. Classify errors before deciding to retry

Retries help only when an error has a realistic chance of clearing within a bounded window and the operation can safely re-run.

| Error group | Example | Typically appropriate policy |
| --- | --- | --- |
| **Transient DB concurrency** | Deadlock, lock acquisition failure, serialization conflict | Retry with backoff and bounded attempts; verify transaction rollback |
| **Transient DB connectivity** | Connection reset / brief DB failover | Bounded backoff, reconnect attempts; pair with health/circuit breakers |
| **API rate limit** | HTTP 429 with `Retry-After` | Honor server hint and quotas; add jitter/rate limiter |
| **Server overloaded** | HTTP 503, broker temporarily unavailable | Exponential backoff with cap and retry budget |
| **Transient network timeout** | Lost reply/timeout calling an API | Retry **only if** valid dedup/idempotency exists; timeouts do not prove no commit |
| **Data validation** | Invalid schema, missing required field | Never retry blindly; fail/skip per business policy |
| **Business constraint** | Unique violation from bad data/mismatch | Never blanket retry; separate valid duplicates from true errors |
| **Authentication/permission** | HTTP 401/403, DB permission denied | Usually fail fast; fix credentials/permissions and restart |
| **Serialization incompatibility** | Missing class, mismatched metadata codec version | Fail explicitly and migrate; backoff cannot fix it |
| **Poison item** | One record always throws in processor | Never retry infinitely; enforce clear fail/skip/DLQ policy |
| **Sustained capacity exhaustion** | Disk full, exhausted DB quota | Backoff may briefly ease load, yet root cause must be fixed and job stopped safely |

Never treat **every `SQLException`** or **every `RuntimeException`** as retryable. Spring's `DataAccessException` separates transient from non-transient categories, yet actual mapping still depends on JDBC drivers, SQLSTATE codes, and Spring versions.

### Separate retryable from skippable

- **Retryable:** likely to succeed on another attempt, e.g., a transient deadlock.
- **Skippable:** business rules permit dropping an item from results with auditing and bounds, e.g., malformed lines in a skip-tolerant ingest job.
- **Fatal:** the job cannot continue accurately, e.g., wrong input snapshot version, missing access credentials, or conflicting immutable business invariants.

An item may be retried first and then skipped **only if** the skip policy allows it. Never widen `skipLimit` just to make a job appear faster while dropping mandatory records.

### Uncertain-commit errors

An HTTP call, broker publish, or database write can **succeed at the target and then lose the reply**. This is not simply "transient error, so call again"; you need stable business operation identities with idempotency guards, reconciliation, or explicit confirmation protocols.

## 4. Which layer retries? Avoid multi-layer multiplication

Spring Batch and distributed applications can retry across multiple layers:

~~~mermaid
flowchart TD
    J["Scheduler / whole Job retry"] --> ST["Step restart / replay"]
    ST --> C["Fault-tolerant chunk retry"]
    C --> S["HTTP/DAO client retry"]
    S --> Q["Broker redelivery / consumer retry"]
    Q --> DB["Business database/API"]
~~~

If **each layer retries up to four times**, a worst-case operation can generate **4 × 4 × 4 = 64 downstream attempts** (when three layers apply sequentially without deduplication)—or even more across job restarts and broker redeliveries. This is an **illustrative bound**, not a claim that Spring Batch always multiplies retries identically.

### Example separation of responsibilities

- Step `FaultTolerantStepBuilder`: bounded retries for transient DB errors during read/process/write per contract.
- HTTP client: retry only with idempotency keys, quotas, and dedicated policies; avoid accidental stacking.
- Broker: ACK/NACK, delayed retries/DLQs per message delivery semantics, distinct from chunk retries.
- Scheduler: restart only genuinely failed jobs with verified `JobInstance`/snapshot/metadata; never mint a new `run.id` on every failure.
- Business ledger table: unique operation IDs and reconciliation so retries/replays never create duplicate effects.

**Principle:** assign a single owner of retry policy per **failure class** and enforce an aggregate budget; never enable independent retries at every layer simply because each library supports them.

## 5. Fixed, exponential, randomized: which policy to choose?

| Backoff policy | Illustrative delays | Strength | Risk |
| --- | --- | --- | --- |
| **No backoff** | 0,0,0 | Low latency for isolated blips | Thundering herd, retry storm |
| **Fixed** | 500,500,500 ms | Simple, predictable | Synchronized workers retry in lockstep |
| **Exponential** | 250,500,1000,2000 ms | Backs off during sustained faults | Lockstep waves if starting together |
| **Capped exponential** | 250,500,1000,2000,4000,4000... ms | Prevents unbounded single waits | Still herds without jitter |
| **Exponential randomized** | Exponentially growing variable waits | Spreads attempts across workers | Needs cap and distribution verification |
| **Full jitter over envelope** | Random in `[0, cappedDelay]` | Strong desynchronization | Can produce very short waits; needs cluster rate budget |
| **Delay from `Retry-After`** | Bounded server hint | Honors downstream quotas | Header may be missing/bogus; still needs cap and policy |

Delay sequences are illustrative. Spring Retry's `ExponentialRandomBackOffPolicy` is **not automatically identical** to "full jitter from 0 to cap"; if you require a specific jitter algorithm, implement/select and test that exact policy.

### Capped exponential formula

Let initial wait be `d0`, growth multiplier `m`, and ceiling `dmax`:

\[
d_k = \min(d_{\max}, d_0 \times m^{k-1}),\quad k = 1,2,\ldots
\]

With `d0=250 ms`, `m=2`, `dmax=4,000 ms`:

~~~text
Retry wait #1: 250 ms
Retry wait #2: 500 ms
Retry wait #3: 1000 ms
Retry wait #4: 2000 ms
Retry wait #5: 4000 ms
Retry wait #6: 4000 ms (cap reached)
~~~

A cap on **each wait** is not a cap on total elapsed time. If a failing request spends 10 seconds timing out across 5 attempts, total latency stays high even with a 4-second `maxInterval`.

### Jitter matters across multiple JVMs

If 50 workers fail at the exact same instant using identical fixed or exponential delays, they retry at identical timestamps:

~~~text
t = 0s       50 workers fail
t = 0.25s    50 workers retry
t = 0.75s    50 workers retry
t = 1.75s    50 workers retry
~~~

With jitter, attempts spread across intervals, lowering the chance all workers collide on the same index/lock/connection. **Jitter does not replace throttling**: if arrival rate continuously exceeds DB service rate, backlogs still accumulate.

## 6. Spring Batch 5.x config: retry + capped exponential backoff

In Spring Batch 5.x, a fault-tolerant chunk step can use `FaultTolerantStepBuilder` with a Spring Retry `BackOffPolicy`. Java 17 example:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Bean;
import org.springframework.beans.factory.annotation.Configuration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.dao.CannotAcquireLockException;
import org.springframework.dao.TransientDataAccessResourceException;
import org.springframework.retry.backoff.BackOffPolicy;
import org.springframework.retry.backoff.ExponentialBackOffPolicy;
import org.springframework.transaction.PlatformTransactionManager;

record OrderEvent(String snapshotId, long orderId, String payload) {}

@Configuration
class RetryBackoffStepConfiguration {

    @Bean("dbRetryBackOffPolicy")
    BackOffPolicy dbRetryBackOffPolicy() {
        ExponentialBackOffPolicy policy =
                new ExponentialBackOffPolicy();
        policy.setInitialInterval(250L);   // milliseconds
        policy.setMultiplier(2.0);
        policy.setMaxInterval(4000L);
        return policy;
    }

    @Bean("retryingImportStep")
    Step retryingImportStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager,
            @Qualifier("orderEventReader")
                ItemReader<OrderEvent> reader,
            @Qualifier("orderEventProcessor")
                ItemProcessor<OrderEvent, OrderEvent> processor,
            @Qualifier("orderEventWriter")
                ItemWriter<OrderEvent> writer,
            @Qualifier("dbRetryBackOffPolicy")
                BackOffPolicy backOffPolicy) {

        return new StepBuilder("retryingImportStep", repository)
                .<OrderEvent, OrderEvent>chunk(
                        200, transactionManager)
                .reader(reader)
                .processor(processor)
                .writer(writer)
                .faultTolerant()
                .retry(CannotAcquireLockException.class)
                .retry(TransientDataAccessResourceException.class)
                .retryLimit(4)
                .backOffPolicy(backOffPolicy)
                .build();
    }
}
~~~

### Interpreting the example accurately

- `chunk(200, transactionManager)` defines the chunk transaction boundary—**not** "every 200 items is guaranteed a successful transaction."
- `retry(...)` specifies retryable exception classes. This example intentionally targets **two specific exception types**, not a blanket `Exception` retry.
- `retryLimit(4)` sets the retry threshold per your Spring Batch version's semantics; to size SLAs accurately, **integration-test actual attempt counts**.
- `backOffPolicy(...)` accepts a Spring Retry policy. `ExponentialBackOffPolicy` above uses a 250 ms initial delay, multiplier 2, and 4,000 ms cap for **backoff waits**.
- Once retries exhaust without a `skip`/recovery rule, the step transitions to **`FAILED`** per lifecycle. Never catch all errors and return fake success.
- This snippet requires separate reader/processor/writer beans, repository, transaction manager, and DB schema. It is **not** a standalone runnable application in one class.
- For `ItemStream` readers, ensure proper scoping/proxying so the framework calls `open/update/close`. `@StepScope` does not make a reader thread-safe if multiple chunk threads share one `StepExecution`.
- Across Spring Batch 5.x minor versions, confirm exact builder methods/dependencies from your dependency tree and run compilation/integration tests.

### Not every failure should share the same policy

A DB deadlock may retry faster than an HTTP 503 caused by external maintenance. Split **Steps or operations** by dependency class where appropriate rather than sharing one retry limit and delay across every exception out of convenience.

## 7. Jitter in Spring Retry: avoiding synchronized retry waves

To use Spring Retry's randomized exponential backoff:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.retry.backoff.BackOffPolicy;
import org.springframework.retry.backoff.ExponentialRandomBackOffPolicy;

@Configuration
class RandomizedBackOffConfiguration {

    @Bean("randomizedDbBackOffPolicy")
    BackOffPolicy randomizedDbBackOffPolicy() {
        ExponentialRandomBackOffPolicy policy =
                new ExponentialRandomBackOffPolicy();
        policy.setInitialInterval(250L);
        policy.setMultiplier(2.0);
        policy.setMaxInterval(5000L);
        return policy;
    }
}
~~~

Wire this bean into `.backOffPolicy(...)` instead of the deterministic policy when **many workers are likely to fail together**. Spring Retry uses its own randomization algorithm in `ExponentialRandomBackOffPolicy`; **do not describe it as exact `random(0, cap)` full jitter**.

### Signals to decide whether jitter is needed

- Do multiple pods fail within the same 1–2 seconds during DB failovers?
- Do retry attempts and lock waits form periodic "waves" matching fixed delays?
- Does Hikari `pending` spike simultaneously across all pods at retry marks?
- After enabling jitter, does `goodput` recover more smoothly, p95 DB commit drop, and retry exhaustion decline?
- Does jitter risk exceeding message deadlines or RTOs, triggering redeliveries?

Randomization pays off when clients contend on **a shared downstream resource**. For a single-worker job, jitter's benefit may be minor; always measure against real resources and workloads.

## 8. Rollback, transactions, and checkpoints: retries require correctness

A chunk error can trigger rollback and retry inside the fault-tolerant step lifecycle. Key points:

~~~mermaid
sequenceDiagram
    participant S as Chunk Step
    participant R as Reader
    participant W as Writer
    participant D as Business DB
    participant J as JobRepository
    S->>R: read items
    S->>W: write chunk
    W->>D: SQL fails (transient)
    S->>D: Rollback transaction
    S->>S: Retry policy / bounded backoff
    S->>W: Re-attempt eligible work
    W->>D: Commit business result
    S->>J: Persist checkpoint per configured transaction boundary
~~~

This diagram is **conceptual** and does not mandate exact rollback/backoff ordering for every reader/processor/writer, stateful retry config, transaction propagation, or `DataSource` setup. Spring Batch routes chunks/items through different retry/recovery paths; instrument transactions and verify in real tests.

### Risk of holding connections and locks during backoff

Synchronous `BackOffPolicy` typically blocks **the current thread**. If the wait occurs while a JDBC transaction/connection/lock remains held under your retry configuration, backoff can **worsen** DB contention rather than relieve it. Never assume "adding backoff automatically frees connections"; measure Hikari usage, PostgreSQL `pg_stat_activity`/lock waits, and real transaction boundaries.

### `ItemStream` state can roll back differently from business side effects

- `ExecutionContext` and reader checkpoints persist per chunk lifecycle. Never edit contexts directly or jump offsets to "skip a bad chunk."
- If a reader lacks clean restart support, item retries can reread or drop inputs.
- When the business DB and `JobRepository` use separate transaction resources, business commits can occur before metadata checkpoints persist.
- On restart, a chunk may replay from the **last durable checkpoint**; writers must be idempotent by business key and snapshot.
- In-memory retry limits for one attempt do not necessarily persist across JVM crashes or job restarts. **Never treat `retryLimit` as a lifetime execution cap for a business key.**

## 9. Retry, skip, and rollback: which configurations lose data?

A fault-tolerant step can use both retry and skip, though they are **two distinct decisions**.

~~~java
// Illustrative policy logic; DO NOT enable skip for mandatory data.
return new StepBuilder("optional-data-step", repository)
        .<InputRow, OutputRow>chunk(100, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .faultTolerant()
        .retry(CannotAcquireLockException.class)
        .retryLimit(4)
        .backOffPolicy(backOffPolicy)
        .skip(BadOptionalRowException.class)
        .skipLimit(10)
        .build();
~~~

Here `BadOptionalRowException` is an application-defined **custom exception**, skipped only if business contracts allow up to 10 bad rows. Never enable `skip(Exception.class)` for mandatory financial orders—the job could report `COMPLETED` with missing business keys.

### When does rollback happen?

Rollback behavior depends on exception type, phase (read/process/write), transaction manager, and fault-tolerant setup. Skipping rollback on an exception may be unsafe for business writers. **Never configure `noRollback(...)` for DB errors just to shave retry latency** if the transaction/database is already aborted or needs rollback for valid retry.

### When must you NOT retry?

An `ItemProcessor` mutating external state on every call (e.g., creating invoices or sending emails) should not be retried blindly. Move side effects to an idempotent writer or transactional outbox, keeping processors pure whenever possible.

## 10. Idempotent writers: retries never duplicate records

A writer may have committed side effects before a crash or lost reply. Use a **business operation identity** stable across retries and restarts:

~~~sql
CREATE TABLE imported_order (
    snapshot_id VARCHAR(100) NOT NULL,
    order_id BIGINT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, order_id)
);

INSERT INTO imported_order(snapshot_id, order_id, payload)
VALUES (:snapshotId, :orderId, :payload)
ON CONFLICT (snapshot_id, order_id)
DO UPDATE SET payload = EXCLUDED.payload;
~~~

If the snapshot is immutable and payloads are consistent, retrying `(snapshot_id, order_id)` creates no duplicate rows. However:

- `UPSERT` can re-fire **triggers/audits** even when final rows stay unique.
- An external payment/charge/email API does not automatically become idempotent just because your DB table has a unique key.
- If inputs mutate between runs, retries can overwrite records with stale or mismatched versions. Enforce snapshot/version guards.
- Spring Batch's `writeCount` counts items processed by the writer, not necessarily **newly committed unique rows**.
- With multiple writers targeting the same order key, define conflict resolution; backoff does not replace locks or ordering contracts.

### Idempotency keys for external calls

A stable key might look like:

~~~text
operationKey = snapshotId + ":" + businessOrderId + ":" + operationType
~~~

The target must deduplicate by that key, or the system must use a ledger/outbox. Generating a fresh random UUID per **retry attempt** defeats duplicate protection.

### Distinguish retries from valid reprocessing

If a business order is reprocessed under a newer snapshot/version, it may be a **valid new operation**, not an accidental duplicate. Scope idempotency keys to the exact business boundary rather than choosing overly broad keys that block legitimate updates.

## 11. Testing retry and backoff without real sleeps

Good unit tests verify **attempt counts, exceptions, and backoff invocations** without relying on OS thread schedulers waking up after 250 ms.

The Java 17/JUnit 5 snippet below uses Spring Retry `RetryTemplate` with a fake `BackOffPolicy` to observe callbacks without `Thread.sleep`:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.dao.CannotAcquireLockException;
import org.springframework.retry.RetryContext;
import org.springframework.retry.backoff.BackOffContext;
import org.springframework.retry.backoff.BackOffPolicy;
import org.springframework.retry.policy.SimpleRetryPolicy;
import org.springframework.retry.support.RetryTemplate;

class RetryPolicyTest {

    static class RecordingBackOffPolicy implements BackOffPolicy {
        final AtomicInteger backoffs = new AtomicInteger();

        @Override
        public BackOffContext start(RetryContext context) {
            return new BackOffContext() {};
        }

        @Override
        public void backOff(BackOffContext context) {
            backoffs.incrementAndGet();
        }
    }

    static RetryTemplate template(BackOffPolicy backOff) {
        Map<Class<? extends Throwable>, Boolean> retryable =
                Map.of(CannotAcquireLockException.class, true);
        var template = new RetryTemplate();
        template.setRetryPolicy(new SimpleRetryPolicy(4, retryable));
        template.setBackOffPolicy(backOff);
        return template;
    }

    @Test
    void succeedsAfterTwoTransientErrors() {
        var policy = new RecordingBackOffPolicy();
        var attempts = new AtomicInteger();

        String value = template(policy).execute(context -> {
            if (attempts.incrementAndGet() < 3) {
                throw new CannotAcquireLockException("Transient");
            }
            return "ok";
        });

        assertEquals("ok", value);
        assertEquals(3, attempts.get());
        assertEquals(2, policy.backoffs.get());
    }

    @Test
    void exhaustsAfterFourTotalAttempts() {
        var policy = new RecordingBackOffPolicy();
        var attempts = new AtomicInteger();

        assertThrows(CannotAcquireLockException.class, () ->
            template(policy).execute(context -> {
                attempts.incrementAndGet();
                throw new CannotAcquireLockException("Still locked");
            })
        );

        assertEquals(4, attempts.get());
        assertEquals(3, policy.backoffs.get());
    }

    @Test
    void doesNotRetryValidationException() {
        var policy = new RecordingBackOffPolicy();
        var attempts = new AtomicInteger();

        assertThrows(IllegalArgumentException.class, () ->
            template(policy).execute(context -> {
                attempts.incrementAndGet();
                throw new IllegalArgumentException("Invalid business row");
            })
        );

        assertEquals(1, attempts.get());
        assertEquals(0, policy.backoffs.get());
    }
}
~~~

**Important:** this tests `RetryTemplate` and `SimpleRetryPolicy`, where max attempts = 4 **includes the initial attempt**. Never assume `FaultTolerantStepBuilder.retryLimit(4)` invokes read/process/write strictly four times across every chunk rollback, reader state, or item-buffering scenario.

### Integration tests with real Spring Batch steps

- Use `JobLauncher` and a JDBC `JobRepository` against a test database instead of mocking `StepBuilder`.
- Have a test writer throw `CannotAcquireLockException` a controlled number of times before committing to an application table.
- Assert invocation counts, rollbacks/commits, and final `StepExecution` status.
- Test errors originating in reader, processor, and writer; retry semantics can differ.
- Use latches/barriers to orchestrate DB-lock or failover windows rather than `Thread.sleep`.
- A `@Transactional` test method does not propagate its transaction to worker threads; ensure seed data is committed and visible.
- Verify business outputs after restarts instead of inferring unique record counts from attempt counts.

## 12. Understanding jitter through pure math, decoupled from wall time

The snippet below illustrates **full jitter** over a capped exponential envelope; it does **not** claim Spring Retry's `ExponentialRandomBackOffPolicy` uses the exact same distribution.

~~~java
import java.util.random.RandomGenerator;

public final class RetryDelayMath {

    private RetryDelayMath() {}

    public static long cappedExponential(
            long initialMillis, long maxMillis, int waitNumber) {

        if (initialMillis <= 0 || maxMillis < initialMillis
                || waitNumber < 1) {
            throw new IllegalArgumentException("Invalid backoff");
        }

        long delay = initialMillis;
        for (int n = 1; n < waitNumber; n++) {
            // Saturating multiplication to avoid overflow when doubling.
            delay = delay > maxMillis / 2
                    ? maxMillis
                    : Math.min(maxMillis, delay * 2);
        }
        return delay;
    }

    public static long fullJitter(
            long delayEnvelopeMillis, RandomGenerator rng) {

        if (delayEnvelopeMillis <= 0 || rng == null) {
            throw new IllegalArgumentException("Invalid jitter");
        }

        // Uniformly distributed on [0, delayEnvelopeMillis).
        return rng.nextLong(delayEnvelopeMillis);
    }
}
~~~

Pure unit test without spawning threads or sleeping:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.SplittableRandom;
import org.junit.jupiter.api.Test;

class RetryDelayMathTest {

    @Test
    void envelopeDoublesAndIsCapped() {
        assertEquals(250, RetryDelayMath.cappedExponential(
                250, 4000, 1));
        assertEquals(500, RetryDelayMath.cappedExponential(
                250, 4000, 2));
        assertEquals(1000, RetryDelayMath.cappedExponential(
                250, 4000, 3));
        assertEquals(4000, RetryDelayMath.cappedExponential(
                250, 4000, 20));
    }

    @Test
    void sampleIsInsideEnvelope() {
        var random = new SplittableRandom(42);
        for (int i = 0; i < 1000; i++) {
            long v = RetryDelayMath.fullJitter(1000, random);
            assertTrue(v >= 0 && v < 1000);
        }
    }
}
~~~

This example uses a modest `maxMillis` suited to batch jobs. If promoting such a helper to production, guard edge cases (huge caps, overflows, invalid inputs); Spring Retry already ships standard policies, so avoid reinventing them for routine randomized exponential backoff. Randomized tests should assert **bounds and invariants**, not exact sleep durations.

## 13. Retry budgets and load amplification as workers scale

Suppose 24 workers run concurrently under a policy allowing **4 total attempts including the initial try** as defined here:

~~~text
24 workers × 4 attempts = up to 96 cumulative attempts
24 workers × 3 retries  = up to 72 extra attempts
~~~

These are not 96 queries **running at the exact same instant**, yet synchronized backoff schedules can still fire 24 requests in lockstep waves.

Suppose each failed attempt takes 100 ms, with three waits of 250, 500, and 1000 ms:

~~~text
Attempt time: 4 × 100 = 400 ms
Waiting time: 250 + 500 + 1000 = 1750 ms
Total idealized duration = 2150 ms
~~~

Real elapsed time also includes connection acquisition, rollbacks, scheduling, metadata commits, and brokers. If each SQL call blocks on locks for 10 seconds before failing, retries can blow past job deadlines even with a small `maxInterval`.

### Cluster-wide retry budget policy

An illustrative design:

- Cap total retry calls hitting PostgreSQL at **150 requests/s cluster-wide**, not per JVM.
- Allow at most four attempts per logical operation with a stable **idempotency key**.
- Never permit unbounded parallel attempts on the same business key.
- When lock waits, Hikari pending waits, or error rates climb, **halt scale-out** and throttle admission/concurrency.
- Enforce an overall **elapsed-time** limit alongside attempt limits; fail/defer per policy once deadlines pass.

These numbers are **not Spring Batch defaults**. Per-JVM limiters do not automatically enforce cluster-wide caps: scaling replicas can still overwhelm the database.

### Measure goodput alongside attempts

If attempt rates jump from 1,000 to 2,000/s while unique committed items/s drop from 900 to 500, retries are burning resources without finishing more business work. Never tune from `writeCount` or `readCount` alone.

## 14. Multi-threaded steps: backoff can occupy worker slots

With synchronous backoff, threads block while waiting to retry. Example:

~~~text
Executor slots = 8
5 threads in backoff after DB lock error
2 threads waiting for a JDBC connection
1 thread committing business output

CPU looks idle, yet useful concurrency is ~1.
~~~

Scaling to 32 threads when the DB is already out of connections simply adds lock waits, pending queues, and retry storms. Correlate `TaskExecutor.activeCount`, queue depth, Hikari `active/pending`, JDBC acquisition/usage times, and PostgreSQL wait events on one timeline.

**Never assume a thread in backoff released its connection.** Retry scope and transaction boundaries dictate whether backoff executes while connections/locks remain held; inspect runtime behavior, shorten transactions, or restructure if needed.

### Thread safety and checkpoints

- `@StepScope` does not give each **thread** its own `ItemReader` inside the same `StepExecution`.
- Readers with mutable cursors must be safe under real concurrency.
- Chunk completions can finish out of order when one chunk retries longer than peers.
- Test checkpoints/restarts after crashes; wrapping a reader in a coarse lock does not guarantee exactly-once processing.
- Never add `RetryTemplate` inside every processor/writer when the step already uses `faultTolerant()`, as nested retries multiply attempts.
- Standard Spring Retry policies track retry/backoff state per execution; never mutate a shared policy bean while threads are actively using it.

## 15. Parallel steps and partitioning: per-worker retries, shared DB budget

A single `Job` may run multiple flows or partitions against the same PostgreSQL instance:

~~~text
64 input partitions
8 worker JVMs × 4 execution slots/JVM = 32 concurrent partitions
RetryPolicy applies per worker Step
Shared downstream remains one database
~~~

`gridSize=64` does not mean 64 concurrent threads. Partition count and execution slots are separate; the handler's scheduling decides actual overlap.

When all 32 partitions hit locks/errors together, retries bunch up. Jitter and admission control smooth spikes, yet if the DB stays **continuously** saturated, lower concurrency, resolve hot keys, or shrink transaction scopes.

### Restart is not the same as retry

- Chunk retries happen while the Step is still running under its retry policy.
- Partition restart/redispatch orchestrates a `StepExecution`/partition that failed or lost its owner.
- Job restarts create a new `JobExecution` within the **same `JobInstance`** when valid; never alter identifying parameters just to re-run.
- Never change snapshot IDs, partition names/ranges, or reader ordering for a resuming `JobInstance`.
- If Worker A is still alive while the manager lost contact, only reassign the partition to B after confirming A stopped or is fenced.
- One partition retrying endlessly becomes a **straggler** delaying the entire job; failing fast for controlled recovery often beats infinite retry limits.

## 16. Remote chunking: broker retries are not Step retries

In remote chunking, the manager typically owns the reader and dispatches chunk items via middleware. Workers process/write and send replies. A `BackOffPolicy` on Spring Batch's `StepBuilder` **does not configure** broker delayed retries, NACK/requeue behavior, DLQs, or manager request timeouts.

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant A as Worker A
    participant D as Business DB
    participant B as Worker B
    M->>Q: Publish chunk K
    Q->>A: Deliver K
    A->>D: Commit business output
    Note over A,M: ACK / reply lost
    Q->>B: Redeliver K
    B->>D: Idempotent replay by business key
    B-->>M: Correlated reply K
~~~

| Retry level | Trigger | Must control |
| --- | --- | --- |
| Batch chunk retry | Retryable read/process/write exception | Backoff, limits, rollbacks, checkpoints |
| Broker retry/redelivery | Unacked/NACK, consumer crash, delivery timeout | Delivery count, delayed queues, DLQ |
| Remote partition redispatch | Partition worker lost or reply missing | `StepExecution` ID, ownership/fencing |
| Job restart | Job/step failed/stopped, eligible to resume | `JobInstance`, snapshot, checkpoints |

**A timeout does not prove the business commit failed.** A chunk may commit cleanly before its reply vanishes; retrying the same message or re-sliced chunk must carry a stable business operation ID rather than generating a fresh UUID per publish.

Routing a message to a **DLQ** does not mean business output is complete. For mandatory data, maintain runbooks checking commits, retries/reconciliation, and block report publication while keys remain missing. Never purge DLQs or reply queues blindly, as messages may correspond to committed outputs.

## 17. HTTP 429/503: Retry-After, limiters, and circuit breakers

When Spring Batch calls an external API, responses may look like:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
~~~

`Retry-After` can be seconds or an HTTP date; parse it properly via your HTTP client, validate bounds, and enforce caps and deadlines. Never blindly trust an arbitrarily huge server-supplied header.

Illustrative application-layer policy:

~~~text
clientDelay = exponentialWithJitter(retryIndex)
serverHint = parsed Retry-After if valid
chosenDelay = min(maxAllowedDelay, max(clientDelay, serverHint))

If total elapsed budget or deadline exceeded:
    stop retrying, fail, or route to deferred queue
~~~

This is **not built-in behavior** of `ExponentialBackOffPolicy` in `StepBuilder`; honoring `Retry-After` normally lives in the HTTP client layer or a custom policy.

- **Rate limiters** cap calls/s to quotas, especially when multiple pods call one API.
- **Circuit breakers** pause calls during prolonged downstream outages with half-open recovery probes.
- **Bulkheads** cap concurrent operations within budgets so one failing API does not starve every thread.
- **Idempotency keys** are mandatory for payments/`POST`s that might succeed before timing out.
- **Backpressure** throttles intake when downstream slows down rather than merely stretching delays.

HTTP 401/403 or malformed schemas rarely self-heal on retry. Never blanket-retry all HTTP 4xx errors or all `RuntimeException`s.

## 18. Externalizing retry settings to application properties

An **application-defined** configuration example (not built-in Spring Boot/Spring Batch properties):

~~~yaml
app:
  batch:
    retry:
      retry-limit: 4
      initial-delay: 250ms
      max-delay: 5s
      multiplier: 2.0
      randomized: true
~~~

Bind via `@ConfigurationProperties`:

~~~java
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.batch.retry")
public record RetryTuningProperties(
        int retryLimit,
        Duration initialDelay,
        Duration maxDelay,
        double multiplier,
        boolean randomized) {

    public RetryTuningProperties {
        if (retryLimit < 1 || initialDelay == null
                || maxDelay == null || initialDelay.isNegative()
                || initialDelay.isZero()
                || maxDelay.compareTo(initialDelay) < 0
                || !Double.isFinite(multiplier)
                || multiplier < 1.0) {
            throw new IllegalArgumentException(
                    "Invalid batch retry configuration");
        }
    }
}
~~~

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.retry.backoff.BackOffPolicy;
import org.springframework.retry.backoff.ExponentialBackOffPolicy;
import org.springframework.retry.backoff.ExponentialRandomBackOffPolicy;

@Configuration
@EnableConfigurationProperties(RetryTuningProperties.class)
class BackOffFromPropertiesConfiguration {

    @Bean("configuredBackOff")
    BackOffPolicy configuredBackOff(RetryTuningProperties p) {
        ExponentialBackOffPolicy policy = p.randomized()
                ? new ExponentialRandomBackOffPolicy()
                : new ExponentialBackOffPolicy();

        policy.setInitialInterval(p.initialDelay().toMillis());
        policy.setMaxInterval(p.maxDelay().toMillis());
        policy.setMultiplier(p.multiplier());
        return policy;
    }
}
~~~

Inject `configuredBackOff` into `backOffPolicy(...)`, and wire `retryLimit()` into `retryLimit(...)` when constructing the Step. Validate positivity/caps/overflows on `Duration.toMillis()` and verify actual attempts with integration tests.

**Never call setters on a shared policy bean while multiple chunk threads use it.** Select effective configs per run/release, log policy versions, and budget combined load during rolling deploys when old and new workers temporarily run different retry configs.

## 19. Metrics: tell whether retries relieve load or make it worse

| Suggested metric | Unit | Meaning |
| --- | --- | --- |
| `batch_retry_attempts_total` | attempts | Retry attempts executed at a given layer |
| `batch_retry_exhausted_total` | operations | Operations that ran out of retries |
| `batch_retry_backoff_calls_total` | calls | Backoff invocations |
| `batch_retry_backoff_wait_seconds` | time | Total/distribution of wait durations |
| `batch_chunk_commit_seconds` | time | Chunk commit latency |
| `batch_chunk_rollback_total` | chunks | Rollback count |
| `batch_business_unique_commits_total` | items | Goodput without replay double-counting |
| `hikaricp_connections_pending` | threads | Workers waiting on JDBC connections |
| `db_lock_wait_seconds` | time | DB contention |
| `broker_redelivery_total` | messages | Broker-level retries, separate from chunk retries |
| `batch_recovery_duration_seconds` | time | RTO from failure to useful progress |

Exact metric names depend on instrumentation/registries and are **not present out of the box** with these exact names in Spring Batch.

### Measuring backoff duration with a wrapper

~~~java
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.retry.RetryContext;
import org.springframework.retry.backoff.BackOffContext;
import org.springframework.retry.backoff.BackOffPolicy;

public final class MeasuredBackOffPolicy implements BackOffPolicy {

    private final BackOffPolicy delegate;
    private final Counter calls;
    private final Timer waitTimer;

    public MeasuredBackOffPolicy(
            BackOffPolicy delegate, MeterRegistry registry) {
        this.delegate = delegate;
        this.calls = Counter.builder("batch.retry.backoff.calls")
                .tag("dependency", "orders-db")
                .register(registry);
        this.waitTimer = Timer.builder("batch.retry.backoff.wait")
                .tag("dependency", "orders-db")
                .register(registry);
    }

    @Override
    public BackOffContext start(RetryContext context) {
        return delegate.start(context);
    }

    @Override
    public void backOff(BackOffContext context) {
        calls.increment();
        long start = System.nanoTime();
        try {
            delegate.backOff(context);
        } finally {
            waitTimer.record(
                    System.nanoTime() - start,
                    TimeUnit.NANOSECONDS);
        }
    }
}
~~~

**Metric limitations:** this wrapper measures *backoff calls* and callback wait durations, not every business attempt or commit result. If the process crashes immediately after committing, in-JVM telemetry may fail to flush; business audit/reconciliation requires durable storage.

Example PromQL when counters are exported as shown:

~~~promql
sum by (dependency) (
  rate(batch_retry_backoff_calls_total[5m])
)
~~~

Plot alongside `batch_business_unique_commits_total`, `hikaricp_connections_pending`, database lock waits, and chunk p95. Never put `orderId`/`JobExecutionId` in Prometheus labels due to cardinality growth; keep specific IDs in controlled structured logs/traces.

## 20. SLOs and backoff cost against total job runtime

A job ingesting **2.4 million items in 40 minutes**:

~~~text
Whole-job required average:
2,400,000 / (40 * 60) = 1,000 unique items/s

If capture + reconciliation takes 5 minutes:
processing budget = 35 minutes
required processing goodput:
2,400,000 / (35 * 60) ≈ 1,143 unique items/s
~~~

Backoffs that are too short starve DB recovery; backoffs that are too long tie up worker slots and stretch job tails, especially if one partition loops on errors. Tune for **stability and time-to-recovery**, not solely minimal retry wait.

An illustrative SLO can cover: fraction of 5-minute windows hitting target goodput while inputs remain, retry exhaustion within bounds, bounded JDBC pending and p95 commits, RTO after short DB outages, total job runtime including reconciliation, and **zero missing or duplicate business effects**.

Thresholds are valid only when workload and warmup/steady/drain policies are declared upfront. Never trim bad windows post-measurement just to make SLOs look green.

## 21. Fault-injection matrix: retry policies must be tested under real faults

A backoff test showing a policy waits the right milliseconds is not enough. You must test **transaction boundaries, message delivery, multiple workers, and data correctness**.

| Scenario | Where to inject | Expected pass criteria |
| --- | --- | --- |
| Transient DB deadlock | Writer chunk throws lock exception on first try | Bounded retry, valid commit, zero duplicates |
| Brief DB disconnect | Source/target datasource or proxy | Bounded backoff, clean connection cleanup, recovery |
| Prolonged DB outage | Block DB beyond total retry budget | Exhausts and Step transitions to `FAILED`/`STOPPED` per policy, no infinite loops |
| HTTP 429 with `Retry-After` | Fake external client | Honors quota/deadlines, does not flood API |
| HTTP 401/403 | Fake external client | Never blindly retries permission errors |
| Deterministic validation failure | Processor throws non-retryable error | Fails/skips with audit per business contract |
| Poison record | One input always throws | Zero retry storms or silent drops |
| Jitter across many workers | Synchronize failures with barrier | Retry attempts spread out instead of firing in lockstep |
| Hikari pool saturation | Shrink pool / raise concurrency in staging | Backoff does not hold transactions/locks too long; pending measured |
| Chunk commit then lost metadata | Two resources, crash right in gap window | Restart replays safely by business key |
| Lost broker ACK/reply | Drop reply after worker commit | Redelivery produces zero double effects |
| Worker network partition | Block control plane while DB path stays open | Never two uncontrolled active owners writing |
| Manager dies mid-partition | Kill test manager | Recovers accurate `StepExecution` state |
| Partition skew | One partition holds many difficult records | Tail finishes within SLA or fails cleanly |
| Dual-layer retry limits | Enable both client and Step retries in fixture | Measure multiplied attempts; fix policy to avoid stacking |
| Rolling deploy | Old/new workers run differing configs | Aggregate retry load stays within DB budget |
| Expired snapshot retention | Reopen reader after failure | Fails cleanly instead of reading live mutating source |
| Missing/duplicate output data | Inject fault into app-owned output | Reconciliation FAILS even if job status is `COMPLETED` |

### Controlled tests instead of impacting production

- Use PostgreSQL Testcontainers or an **isolated** staging DB with representative data.
- Use `SELECT` only to inspect `BATCH_*` tables. Never edit `VERSION`, `STATUS`, or serialized contexts directly to simulate faults.
- Use `CountDownLatch`/test doubles/transaction proxies to force failure windows rather than relying on `Thread.sleep`.
- Log attempts per layer and outcome; separate item retries from broker redeliveries.
- Post-recovery, compare outputs by **unique business key**, payload/version, and external side effects.
- If a Step remains orphaned in `STARTED`, follow valid runbooks and confirm the old process is stopped/fenced before restarting.
- Include test timeouts and cleanup so broken policies never hang CI.

### Non-retryable tests are a safety gate

A validation error will never succeed even after 1,000 retries. For mandatory data, fail explicitly so operators fix inputs. Never convert every error to `skip` just to hit superficial throughput/SLA targets.

## 22. Benchmark tuning one variable at a time and long enough

To select `retryLimit`/initial/cap/multiplier/jitter, test on an immutable workload under realistic quotas.

### Baseline before changing policy

1. Lock snapshot/partition manifest, output target, and business constraints.
2. Measure baseline workers, chunk size, reader/processor/writer, and transaction manager.
3. Record DB settings: max connections, indexes, lock timeouts, pool/IO/CPU.
4. Verify metrics: goodput, p95/p99 chunk latency, rollbacks/retries, Hikari pending, DB wait events.
5. Run without fault injection to measure zero-error policy overhead.

### Illustrative parameter matrix

| Trial | Attempts budget | Initial backoff | Max interval | Jitter | When useful |
| --- | ---: | ---: | ---: | --- | --- |
| A – baseline | 3 | 0 ms | 0 ms | No | Measures retry-storm risk; not a recommended config |
| B – fixed | 3 | 500 ms | 500 ms | No | Simple faults, few workers |
| C – exponential | 4 | 250 ms | 4 s | No | Paces retries during longer faults |
| D – exponential randomized | 4 | 250 ms | 4 s | Yes | Multiple workers failing together |
| E – slower recovery | 4 | 1 s | 10 s | Yes | Downstream needs longer recovery windows |
| F – fail fast | 1 | N/A | N/A | No | Non-retryable errors or unsafe-to-replay transactions |

Numbers are solely for **experimental design**, not direct recommendations. "Attempts budget" in this table means total logical attempts including the initial try; map to your API via tests. For "initial=0", do not configure `ExponentialBackOffPolicy` with 0 ms if your library version rejects it; use a dedicated **no-backoff policy**.

### Measure both stress and recovery

- Zero-error baseline.
- 5–15 second error bursts under scaled worker counts.
- Sustained downstream outages verifying exhaustion/fail behavior.
- DB lock/hot-key and long-transaction scenarios.
- Restarts after commit–checkpoint uncertainty windows.
- Soaks long enough to expose pooling, GC, and cumulative retry amplification.
- Multiple repetitions to filter cache/IO/noisy-neighbor variance.
- Vary **one variable at a time**: max attempts, initial, cap, multiplier, jitter, worker slots, or chunk size; never change everything together and guess causes.

### Pick configs from business goals

If the job SLO is 30 minutes and per-partition retries can stall 10 minutes, tail latency easily breaks SLAs. If faults normally clear in 200 ms, a 30-second initial wait adds needless downtime. Weigh **worker slot occupancy**, connection usage, cluster retry load, success rates, and business reconciliation to pick the balance.

### Never optimize "success after retry" in isolation

A policy can achieve 99% retry success while tying up thousands of connections/threads or yielding lower goodput than a fail-fast policy. Compare time-to-recovery, completed business items/s, job duration, and tail percentiles—not just disappearance of exceptions.

## 23. Runbook when a production retry storm hits

If retry attempts, pending pool waits, and rollbacks climb together:

1. **Isolate scope:** `JobInstance`/`JobExecution`, affected `StepExecution`s, snapshot, worker count, config version.
2. **Classify errors:** DB locks, connectivity, API 429/503, validation, broker redelivery, serializer/schema mismatches.
3. **Identify which layer is retrying:** `StepBuilder`, `RetryTemplate`/HTTP client, broker, or scheduler; check for nested retries.
4. **Read metrics on one timeline:** goodput vs. attempts, chunk latency, Hikari active/pending, DB locks/IO, broker ready/unacked/DLQ.
5. **Inspect transactions:** are retries holding JDBC connections/locks? Might business effects have committed before failing?
6. **Check quotas:** worker JVMs × threads, aggregate DB pools, external rate limits, and cluster-wide retry budgets.
7. **Never blindly add workers** when an overloaded DB/broker/API is the bottleneck; prioritize bounded dispatch, backpressure, or temporary concurrency cuts.
8. **Stop blanket-retrying non-retryable errors:** validation/permission/schema errors must fail clearly and fix root causes.
9. **During prolonged downstream outages**, fail/stop per policy rather than leaving every worker sleeping endlessly.
10. **Verify ownership** when remote partitions time out; redispatch only after fencing/stopping the previous worker.
11. **Inspect inputs and checkpoints** before restarting; never alter snapshots/ranges or raw-edit `BATCH_*`.
12. **Reconcile outputs and side effects** after rolling out a new backoff policy; never just watch exceptions drop.
13. **Benchmark/canary** the new policy on representative workloads observing full recovery.
14. **Document root cause and add tests** for the exact error class, failure window, and config behind the incident.

### Things NOT to do

- Retrying every `SQLException` endlessly without checking SQLSTATE and transaction state.
- Raising `retryLimit` from 3 to 50 while the DB is deadlocked/connection-starved.
- Enabling `@Retryable` on clients alongside chunk retries while forgetting multiplied budgets.
- Minting a fresh identifying `run.id` to dodge `JobExecutionAlreadyRunningException` without a reprocessing plan.
- Purging broker DLQs or `StepExecutionContext` just to clear dashboard backlogs.
- Enabling `noRollback` on severe DB errors to dodge rollback overhead.
- Minting a fresh idempotency key on every retry attempt of the same payment.
- Enlarging `ThreadPoolTaskExecutor` to compensate for threads sleeping in backoff when the DB is out of quota.

### Distinguishing positive from negative signals

If backoff/jitter lowers lock waits, cuts exhausted retries, **increases goodput**, and meets recovery SLOs, the change helped. If attempts drop only because workers sleep longer while backlogs pile up and jobs miss SLAs, rethink the policy or fix the underlying bottleneck.

## 24. Case study exercise: 32 workers hit a lock storm

A Spring Batch job processes an immutable snapshot of **6 million orders**, split into 64 partitions across 8 JVMs × 4 worker slots. The writer is idempotent on `(snapshotId, orderId)`; repository and business DB use two separate transaction managers.

At 02:00, an external transaction holds a row lock long. All 32 active partitions hit `CannotAcquireLockException` nearly simultaneously. The dev team proposes:

~~~text
Policy P1:
  retries with no backoff
  max 4 total attempts
  32 concurrent workers

Policy P2:
  initial delay=250ms
  multiplier=2
  max delay=4s
  randomized=true
  max 4 total attempts

Broker:
  3 redeliveries if reply is lost

HTTP client inside ItemProcessor:
  independently retries up to 4 attempts
~~~

**Questions:**

1. Under four attempts/partition, how many maximum total writer attempts can 32 partitions generate in one chunk-retry round alone?
2. How many extra retry attempts occur beyond the initial tries?
3. With three delays of 250/500/1000 ms (no jitter), what is the total wait time before the final attempt?
4. Why does P1 trigger a thundering herd faster than P2?
5. Does `max delay=4s` guarantee total retry time never exceeds 4 seconds?
6. When the broker redelivers three times and the HTTP client retries independently, what amplification can occur?
7. If 32 worker threads sit sleeping in backoff, does low CPU mean the system has spare processing capacity?
8. Does raising HikariCP `connectionTimeout` cure lock contention?
9. If a worker commits to the DB and loses its reply before checkpointing, what key enables safe retry and what must be checked?
10. If a record fails schema validation, should you raise retry limit or fail/skip controllably?
11. If one partition stalls retrying too long, what is the end-to-end impact on the job?
12. Name five metrics to compare side by side when evaluating P2.
13. After deploying P2, exceptions drop 80% while backlog climbs and goodput drops. Is tuning successful?
14. Specify three fault-injection tests to validate the policy in a test environment.

### Answer hints

- **(1)** `32 × 4 = 128` total attempts in a one-operation-per-partition model.
- **(2)** `32 × (4−1) = 96` additional retry attempts.
- **(3)** `250+500+1000 = 1,750 ms`, excluding DB/rollback/metadata overhead and jitter.
- **(4)** P1 replays in lockstep; P2 spaces and randomizes attempts, dampening synchronized bursts.
- **(5)** No. `maxInterval` caps **each individual wait**, not total elapsed retry time.
- **(6)** Nested retries multiply downstream calls; measure end-to-end and budget at the owning layer.
- **(7)** No. Threads may be blocked sleeping or waiting on JDBC; worker slots are producing zero useful work.
- **(8)** No. It only lets threads wait longer for connections without releasing DB locks.
- **(9)** Use a stable key tied to snapshot/business operation, verify repository/ledger state, source–target reconciliation, and valid ownership.
- **(10)** Validation never heals on retry; fail clearly, or skip only if business policy allows and audit.
- **(11)** The straggler stretches the critical path and can breach the entire `JobInstance`'s SLA.
- **(12)** Goodput, retry attempts/exhausted, Hikari pending/acquisition p95, DB locks, chunk latency p95; plus broker DLQ/RTO.
- **(13)** No. Fewer exceptions while useful progress shrinks and backlogs grow fails the goal.
- **(14)** Transient DB deadlock followed by recovery, sustained outage hitting exhaustion, lost reply after writer commit to verify idempotency.

## 25. Pre-production checklist

- [ ] Retryable exceptions are **explicitly** classified, never blanket `Exception`/`SQLException`.
- [ ] Retry, skip, fail-fast, and restart behaviors are separated by business contract.
- [ ] Bounded `retryLimit` is configured and real Spring Batch step attempt counts are integration-tested.
- [ ] Fixed/exponential/randomized policy matches resources and worker counts.
- [ ] Initial delay, multiplier, and max interval are bounded without integer overflow.
- [ ] Total elapsed retry time stays within SLAs/job deadlines with stop policies.
- [ ] Cluster-wide retry budgets and nested retry amplification are calculated.
- [ ] Jitter or retry spreading is enabled when multiple workers contend on shared DB/APIs.
- [ ] Bounded executors/DB pools, admission control, backpressure, or circuit breakers are in place as needed.
- [ ] Verified whether backoff holds open JDBC connections or transaction locks.
- [ ] Readers/writers are thread-safe for the concurrency model; checkpoints/restarts tested.
- [ ] Idempotency keys remain stable across retries, restarts, and message redeliveries.
- [ ] External side effects use ledgers/outboxes/fencing as needed; never equate `UPSERT` with end-to-end exactly-once.
- [ ] Snapshots, partition maps, and reader ordering remain unchanged when resuming a `JobInstance`.
- [ ] Broker retries/DLQs are decoupled from chunk retries with clear correlation/ACK rules.
- [ ] HTTP 429/503/`Retry-After` handling honors deadlines, quotas, and rate limiters.
- [ ] App properties are bound/validated; shared live policy beans are never mutated mid-run.
- [ ] Metrics distinguish attempts, exhausted retries, backoff waits, rollbacks, and unique commits.
- [ ] Sleep-free pure policy unit tests and JDBC `JobRepository` integration tests pass.
- [ ] Fault-injected DB outages, locks, worker crashes, lost replies, and rolling deploys.
- [ ] Tuning evaluates sustained goodput, RTO, chunk p95, and data correctness—not exception rate alone.
- [ ] Runbooks exist for retry storms, orphaned executions, DLQs, and rollback/recovery.

## 26. References

- [Spring Batch Reference – Retry Logic](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/retry-logic.html): retryable exceptions and retry limits in fault-tolerant steps.
- [Spring Batch Reference – Configuring Skip](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/configuring-skip.html): retry vs. skip and `skipLimit`.
- [Spring Batch Reference – Controlling Rollback](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/controlling-rollback.html): rollback semantics for fault-tolerant processing.
- [Spring Batch Reference – Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): chunk/commit/transaction boundaries.
- [Spring Batch Reference – Transaction Attributes](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/transaction-attributes.html): transaction timeout/isolation configuration.
- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, partitioning, distributed processing.
- [Spring Batch Reference – Job Restart](https://docs.spring.io/spring-batch/reference/job.html): `JobInstance`/`JobExecution` and restart semantics.
- [Spring Batch Reference – ItemStream](https://docs.spring.io/spring-batch/reference/readers-and-writers/item-stream.html): `open/update/close` checkpoints.
- [Spring Batch Reference – Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/monitoring-and-metrics.html): Batch observability.
- [Spring Retry repository](https://github.com/spring-projects/spring-retry): `RetryTemplate`, `BackOffPolicy`, and policy implementations.
- [Spring Retry API – ExponentialBackOffPolicy](https://docs.spring.io/spring-retry/docs/current/apidocs/org/springframework/retry/backoff/ExponentialBackOffPolicy.html): initial interval, multiplier, and cap.
- [Spring Retry API – ExponentialRandomBackOffPolicy](https://docs.spring.io/spring-retry/docs/current/apidocs/org/springframework/retry/backoff/ExponentialRandomBackOffPolicy.html): randomized exponential policy.
- [Spring Framework – Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transactions, rollbacks, and resource lifecycles.
- [Spring Boot – Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): `@ConfigurationProperties` and binding.
- [Micrometer – Instrument Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html): `Counter`/`Timer`.
- [Prometheus – Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, and time windows.
- [PostgreSQL – Error Codes](https://www.postgresql.org/docs/current/errcodes-appendix.html): SQLSTATE classes for categorizing DB errors.
- [PostgreSQL – Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): deadlock/serialization/transaction semantics.

## Key takeaway

**Tuning retry backoff means controlling the timing, frequency, and aggregate load of recoverable operations—not hiding failures behind infinite retries.** In Spring Batch, use `retry(...)`/`retryLimit(...)` with a capped `BackOffPolicy`, adding jitter whenever multiple workers share DB/API targets. Keep chunk retries distinct from broker redeliveries, partition redispatches, and whole-job restarts; **attempts multiply whenever retry layers stack**. Measure retry calls/exhaustions, JDBC/DB contention, and chunk latency alongside **business goodput**; test transaction rollbacks, crashes/restarts, and uncertain-commit side effects using idempotency. **A sound configuration lets the system recover cleanly with accurate data inside SLAs, rather than merely lowering exception counts on a dashboard.**
