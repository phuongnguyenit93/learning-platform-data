# Testing retry backoff under concurrent load in Spring Batch

A job reconciling millions of invoices runs across 8 workers. When a partner API returns `503 Service Unavailable` for 20 seconds, thousands of requests fail together. If every worker retries immediately, request volume hitting the failing system can **multiply several-fold** instead of dropping. If all use exponential backoff on identical schedules, they can **wake up together at 1s, 2s, and 4s**, forming a fresh "retry wave". If backoff runs `Thread.sleep` on threads holding chunk transactions and connection pools, the job can stall despite low CPU.

The **"Test retry backoff"** lesson belongs to the **Testing concurrency** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The goal is **empirically verifying** retry/backoff mechanisms when scaling Spring Batch via multi-threaded steps, parallel steps, partitioning, and distributed workers. It covers error classification, retry schedules, jitter, concurrency, transactions, restarts, idempotency, broker redelivery, metrics, and overload runbooks.

Code examples assume **Spring Batch 5.2.x, Spring Retry 2.x, Java 17+, JUnit 5, PostgreSQL, and Micrometer**. Diagrams, figures, and thresholds in tables are **hypothetical scenarios**, not measured benchmark results. Any standalone snippet must be combined with your application's Job/`JobRepository`/worker configuration before production use.

## 1. Retry, backoff, and concurrency are three separate questions

| Mechanism | Question answered | Example |
| --- | --- | --- |
| **Retry policy** | Should we retry? How many times? | Retry connection timeouts at most 3 attempts |
| **Backoff policy** | How long to wait between attempts? | 250ms, 500ms, 1000ms, then cap |
| **Jitter** | Are retry times spread across workers? | Randomize delay within a valid range |
| **Concurrency limit** | How many requests/chunks are in flight? | Max 8 active chunks/worker |
| **Rate limit** | How many requests may be sent per second? | 100 requests/s across the whole partner |
| **Retry budget** | At most what share of capacity goes to retries? | ≤10% of request attempts during upstream errors |
| **Circuit breaker** | When to pause sending to a failing target? | Open after consecutive failures, probe recovery controllably |
| **Restart** | When a job/worker dies, which execution recovers? | Restart a `FAILED`/`STOPPED` `JobInstance` |

**Backoff does not by itself limit retry counts, concurrency, or cluster-wide retry storms.** A policy that sleeps for a very long time may lower request rates while filling the thread pool; a policy with jitter but unbounded attempts can still burn millions of requests.

## 2. From one item to one job: defining retry boundaries

In Spring Batch chunk-oriented processing:

```mermaid
flowchart LR
    A["ItemReader"] --> B["ItemProcessor"]
    B --> C["ItemWriter.write(Chunk)"]
    C --> T["Chunk transaction/commit"]
    B --> R["Retry/backoff if transient failure"]
    C --> R
    R --> B
```

In practice, **stateful writer retry can go through rollback and a fresh chunk transaction**, rather than a harmless loop re-invoking the writer in the same transaction. Measure accurately:

- **Attempt:** one actual invocation of a failable operation (DB command/API call).
- **Retry:** an additional attempt after the initial attempt.
- **Backoff interval:** wait time between attempts, excluding execution duration.
- **Chunk rollback:** chunk transaction rolled back; may affect multiple items.
- **Job restart:** a new `JobExecution` for the same eligible `JobInstance`.
- **Broker redelivery:** a message redelivered to a consumer, potentially overlapping already-committed work.

**Do not equate `retryCount` with `JobExecution` restart count.** One logical operation can experience 3 in-process retries, 2 broker redeliveries, and 1 job restart. Without global idempotency and attempt budgets, total attempts can far exceed expectations.

## 3. Which errors are worth retrying?

| Error type | Usually retried? | Rationale |
| --- | --- | --- |
| DB deadlock / serialization conflict | Yes, bounded | Competing transaction finishing may clear contention |
| Temporary DB connection reset | Yes, if transaction is safe | Service may recover |
| HTTP 429 Too Many Requests | Yes, honoring `Retry-After`/quota | Server explicitly asks to slow down |
| HTTP 502/503/504 | Yes, if contract allows | Upstream temporarily unavailable |
| HTTP read timeout after POST | **Only when replay is safe** | Server may have already processed the POST |
| HTTP 400/422 due to invalid payload | Not by default | Retrying identical data will not fix it |
| Auth 401/403 from bad permissions | Never retry blindly | Fix credentials/policies |
| Deterministically invalid CSV parse/validation | No | Data does not change by waiting |
| Constraint violation from business duplicate | Not normally retried | Needs deduplication/reconciliation |
| `OutOfMemoryError` or misconfiguration | Do not treat as transient per item | Fix resources/code and perform controlled restart |

**Never retry all `Exception.class` in a high-volume batch.** For bad item data, retrying only ties up threads and resources. For errors involving external non-DB side effects, verify **idempotency** before retrying.

## 4. Counting attempts accurately

In Spring Retry 2.x `RetryTemplate`/`SimpleRetryPolicy`:

```text
maxAttempts = 4
attempt 1: initial call
attempt 2: 1st retry
attempt 3: 2nd retry
attempt 4: 3rd retry

Maximum backoff intervals = 3
```

For Spring Batch 5.2's `FaultTolerantStepBuilder.retryLimit(int)`, the Javadoc states **maximum times to try failed item**: both `0` and `1` mean **try only once**, with zero retries. Setting `retryLimit(4)` and claiming "4 retries beyond the initial attempt" is wrong. With stateful retries across transactions, one failure can trigger extra processor/writer invocations, so callbacks and counters do not map simply 1:1.

### 4.1. Retrying across three layers can multiply attempts

```text
HTTP library retry       = 3 attempts/call
Spring Retry wrapper     = 3 attempts/wrapper
Broker redelivery limit  = 2 deliveries

Worst-case rough upper bound = 3 × 3 × 2 = 18 HTTP attempts
```

This model is only an **estimate when each layer genuinely wraps the next and hits its maximum**; Spring Batch retry/rollback mechanics can alter actual invocation counts. Tests must **instrument HTTP calls at the deepest layer** to uncover hidden SDK/HTTP-client retries rather than counting only one layer's `RetryListener`.

## 5. Fixed, exponential, and jitter: scheduling retries

Given `initialDelay=d₀`, multiplier `m>1`, cap `dmax`, and retry index `k=0,1,2,...`:

```text
d_k = min(dmax, d0 × m^k)

Example d0=250ms, m=2, dmax=2000ms:
k=0 -> 250ms
k=1 -> 500ms
k=2 -> 1000ms
k=3 -> 2000ms
k=4 -> 2000ms (cap)
```

**No backoff:** all attempts can fire immediately → severe burst.

**Fixed delay:** every retry waits 500ms; simple, yet creates synchronized rhythms across workers.

**Deterministic exponential:** widens intervals as failures persist, yet hundreds of workers failing together at `t0` all wake up together at `t0+250ms`, `+750ms`, `+1750ms`.

**Randomized jitter:** spreads attempt schedules across workers. However, **many jitter variants exist** (full, equal, decorrelated, exponential-random multiplier); do not assume all share identical distributions. Spring Retry's `ExponentialRandomBackOffPolicy` randomizes its multiplier per that class's contract, **not necessarily identical to full jitter `[0,d_k]`**.

## 6. Why do synchronized retries create a "thundering herd"?

Suppose 1,000 concurrent requests hit 503 simultaneously with deterministic retry:

```text
time=0.00s  -> 1000 failed attempts
time=0.25s  -> ~1000 repeated attempts
time=0.75s  -> ~1000 repeated attempts
time=1.75s  -> ~1000 repeated attempts
```

If upstream can handle only 200 requests/s, retry waves themselves keep forcing it into 503. With jitter, retries spread across a wider window; tests must observe **requests-per-100ms/second** and peaks, not merely total request counts.

```mermaid
flowchart LR
    A["N workers all receive 503"] --> B["Same retry schedule"]
    B --> C["Simultaneous burst"]
    C --> D["Upstream stays saturated"]
    D --> A
    A --> E["Jitter + retry budget"]
    E --> F["Attempts spread out and bounded"]
```

Backoff and jitter reduce synchronization, yet **do not fix the root cause** if long-term arrival rate still exceeds capacity. Combine concurrency limits, rate limits, retry budgets, and circuit breakers.

## 7. When does backoff help, and when does it backfire?

| Bottleneck | How backoff helps | What it fails to solve |
| --- | --- | --- |
| DB deadlock | Waits for competing transaction to release locks | Poor SQL, indexing, or lock ordering |
| HTTP 429 | Slows retries down to allowed quota | Total new request volume exceeding quota |
| Transient 503 | Waits for upstream recovery | Worker thread exhaustion from long sleeps |
| Broker reconnect | Spreads connection attempts | Lost queue durability or routing |
| Service failover | Waits for new leader readiness | Owner fencing and duplicate side effects |
| Poison message | Almost nothing | Broken schemas/data never self-heal |

**Trade-off:** backoff waits consume part of the **latency budget** and can pin **active worker threads**. Across thousands of operations, moving long waits to durable delayed retries in a broker/work ledger frees worker slots, provided durable intent, checkpoints, idempotency, and ACK/transaction boundaries are preserved.

## 8. Designing tests around six mandatory questions

1. **Retry conditions:** which exact exceptions/statuses trigger retries?
2. **Limits:** what are actual total attempts and total retry duration?
3. **Schedule:** do wait intervals honor exponential caps and jitter per policy?
4. **Concurrency:** do 8/32/128 workers trigger bursts, pool starvation, or deadlocks?
5. **Correctness:** do commit-before-timeout/retry/redelivery cases ever double business operations?
6. **Operations:** when budgets exhaust, can steps fail/skip/quarantine, restart, and alert cleanly?

Run **non-sleeping unit tests** first; then barrier-based concurrency tests, then integration tests with fault-controllable DB/broker/upstream, and finally performance/stress tests under production-like resource limits.

## 9. Minimum test matrix

| Axis | Test levels | What to compare |
| --- | --- | --- |
| Concurrency | 1 / 8 / 32 / 128 | Peak attempts, pool waits, starvation |
| Retry max attempts | 1 / 2 / 4 | Actual attempts and failure outcomes |
| Backoff | None / fixed / exponential | Delay vector, throughput, latency |
| Jitter | None / exponential-random / custom full jitter | Retry burst concentration |
| Failure duration | 0 / 1 / 10 / 60 seconds | Recovery success vs. budget exhaustion |
| Failure type | 429 / 503 / timeout / 400 / deadlock | Retry classification |
| Workload | CPU-bound / DB-bound / HTTP-bound | True bottleneck |
| Processing model | Single-thread / multi-thread / local/remote partition / chunking | Context and restart semantics |
| Injection point | Before commit / after commit before ACK / during backoff | Idempotency, rollback/recovery |
| Downstream quotas | Generous / moderate / tight | Backpressure and retry amplification |

**Hold input snapshot, chunk size, worker count, pool sizes, and DB/API capacity fixed when comparing backoff policies alone.** Once baselines are clear, run a multi-variable matrix of `backoff × concurrency × chunk size`.

## 10. Spring Batch 5.2 fault-tolerant chunk retry configuration

A test configuration for **transient DB errors**:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.retry.backoff.ExponentialRandomBackOffPolicy;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step invoiceRetryStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<Invoice> reader,
        ItemProcessor<Invoice, InvoiceResult> processor,
        ItemWriter<InvoiceResult> writer) {

    ExponentialRandomBackOffPolicy backoff =
            new ExponentialRandomBackOffPolicy();
    backoff.setInitialInterval(250L);
    backoff.setMultiplier(2.0);
    backoff.setMaxInterval(5_000L);

    return new StepBuilder("invoiceRetryStep", jobRepository)
            .<Invoice, InvoiceResult>chunk(100, transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .faultTolerant()
            .retry(TransientDataAccessException.class)
            .noRetry(IllegalArgumentException.class)
            .retryLimit(4)
            .backOffPolicy(backoff)
            .build();
}
```

`Invoice`, `InvoiceResult`, and reader/processor/writer are application beans; this snippet alone does not build a full Job. `TransientDataAccessException` is Spring JDBC's superclass for transient DB errors; verify how your database driver/dialect translates errors. **Never use `retryLimit(4)` for business operations lacking idempotency.**

**Crucial note from Javadoc 5.2:** `FaultTolerantStepBuilder.backOffPolicy(...)` is documented as **ignored if an explicit `retryPolicy(...)` is configured**. Thus the example combines `retry(...)` + `retryLimit(...)` with `backOffPolicy(...)` rather than attaching a custom `retryPolicy` and assuming backoff still applies. For complex custom retry/backoff policies, verify actual runtime behavior via integration tests for your version.

### 10.1. Why not put every error into retry?

`retryLimit(4)` generates extra attempts whenever exceptions match. If errors stem from duplicate keys or invalid payloads that cannot self-heal, 4 attempts only prolong transactions, increase rollbacks, and occupy concurrency slots. Classify errors **before** enabling `faultTolerant`; handle deterministic bad data via fail/skip per business contract and auditing.

## 11. RetryTemplate for a standalone API call

Sometimes a batch processor calls an API that returns transient `503`s and needs an independent client policy (separate from step retry):

```java
import java.util.Map;

import org.springframework.retry.support.RetryTemplate;
import org.springframework.retry.policy.SimpleRetryPolicy;
import org.springframework.retry.backoff.ExponentialRandomBackOffPolicy;

public final class RetryTemplates {
    public static RetryTemplate upstreamTemplate() {
        RetryTemplate template = new RetryTemplate();

        template.setRetryPolicy(new SimpleRetryPolicy(
                4,
                Map.<Class<? extends Throwable>, Boolean>of(
                        TemporaryUpstreamException.class, true),
                true,    // traverse causes
                false)); // other types are not retried by default

        ExponentialRandomBackOffPolicy policy =
                new ExponentialRandomBackOffPolicy();
        policy.setInitialInterval(200L);
        policy.setMultiplier(2.0);
        policy.setMaxInterval(2_000L);
        template.setBackOffPolicy(policy);
        return template;
    }
}
```

`TemporaryUpstreamException` is an application exception mapped from API client responses with a clear contract; it is not generated by Spring. This `RetryTemplate` can be used as:

```java
String outcome = template.execute(context ->
        upstreamClient.fetchStatus(invoiceId));
```

**Do not nest a retry template inside the processor if the Spring Batch step already retries the same HTTP operation without accounting for total attempts.** When two layers are needed, budget total attempts, measure requests at the network layer, guard idempotency, and factor in `JobExecution` restarts and broker redeliveries.

### 11.1. Retrying HTTP GET vs. POST is not the same

Read-only `GET` requests are usually easy to retry when contracts are idempotent. A `POST /charge` may have **already succeeded on the server while the client timed out before receiving the response**. Safe retries require the **same idempotency key** across all attempts; when downstreams lack keys/reconciliation, never blindly retry financial mutations.

## 12. Transactions and stateful retry in Spring Batch

A DB-updating writer can hit a deadlock exception at the end of a chunk:

```text
BEGIN chunk transaction
  read/process N items
  write N output records
  DB deadlock -> exception
ROLLBACK transaction
retry state re-identifies work/context
  wait according to retry backoff
  next chunk attempt/transaction if permitted
```

With Spring Batch fault tolerance, write/process retries can be **stateful across transaction boundaries**, requiring stable item identification. `StepExecution.rollbackCount`, `writeCount`, retry callbacks, and SQL attempt counts **do not necessarily** match. A multi-item chunk can roll back completely even when only one item triggered a deadlock.

With transactional readers or destructive queues, replay also depends on how the reader and transaction manager interact. **Never assume every retry re-invokes the exact same item in the exact same order as the prior attempt**; test `ItemReader` restart/read states and immutable input snapshots.

### 12.1. Keep transactions short when backoff is long

Spring Retry backoff normally runs via `Sleeper` on the calling thread. When retrying inside a caller's active transaction, waiting can **hold DB connections and locks** unnecessarily. With Spring Batch stateful retry, rollback can precede the next retry; **never infer lock-release ordering from pseudocode**. When wrapping `RetryTemplate` inside `ItemProcessor`, test actual transaction boundaries and pool utilization.

If an API goes down for 5 minutes, rather than holding thousands of chunk threads asleep for 5 minutes, consider **offloading work intent to durable delayed retries** at safe boundaries to free worker slots—ensuring `JobRepository` checkpoints, ACKs, broker redeliveries, and idempotency neither drop nor duplicate work.

## 13. Separating policy tests from job tests

**Unit/policy tests:** verify classification, attempt counts, delay vectors, caps, and interrupts **without running a Spring Batch job**. Inject a mock `Sleeper` so there is no `Thread.sleep` and assert exact schedules.

**Integration tests:** run the step/job with `JobRepository`, transaction manager, mocked HTTP / real test DB; verify `BatchStatus`, retry listeners, real DB commits, rollbacks, and restarts.

**Concurrency tests:** make many logical operations fail within the same window; measure collisions, peak in-flight, pool waits, thread liveness, starvation, and retry waves.

**Failure injection:** kill workers/managers, drop broker replies, test `Retry-After` windows, DB failovers, and commit-before-ACK; verify idempotency and recovery.

**Never write a test that fakes time with a mock sleeper and uses its throughput numbers to forecast production.** A fake sleeper proves **policy calculation**, whereas wall-clock throughput must be measured in integration/load tests with real waits.

## 14. Unit test: backoff vectors without real sleeping

Spring Retry's `ExponentialBackOffPolicy` lets you swap `Sleeper`; tests record wait intervals instead of sleeping. JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.retry.backoff.ExponentialBackOffPolicy;
import org.springframework.retry.policy.SimpleRetryPolicy;
import org.springframework.retry.support.RetryTemplate;

class RetryDelayPolicyTest {
    static final class TemporaryFailure extends RuntimeException {}

    @Test
    void delaysAreExponentialAndAttemptsAreBounded() {
        List<Long> observedSleeps = new ArrayList<>();
        ExponentialBackOffPolicy backoff =
                new ExponentialBackOffPolicy();
        backoff.setInitialInterval(100);
        backoff.setMultiplier(2.0);
        backoff.setMaxInterval(250);
        backoff.setSleeper(ms -> observedSleeps.add(ms));

        RetryTemplate template = new RetryTemplate();
        template.setRetryPolicy(new SimpleRetryPolicy(
                4,
                Map.<Class<? extends Throwable>, Boolean>of(
                        TemporaryFailure.class, true),
                false,
                false));
        template.setBackOffPolicy(backoff);

        AtomicInteger attempts = new AtomicInteger();
        String result = template.execute(context -> {
            if (attempts.incrementAndGet() <= 3) {
                throw new TemporaryFailure();
            }
            return "OK";
        });

        assertEquals("OK", result);
        assertEquals(4, attempts.get());
        assertEquals(List.of(100L, 200L, 250L), observedSleeps);
    }
}
```

**Meaning:** 4 total attempts → 3 waits, capped at 250ms. The test is immune to CI scheduler/CPU jitter, making it fast and stable. Never cite this fake `Sleeper` as proof that exact 100ms/200ms wall-clock sleeps execute accurately at runtime.

### 14.1. Testing non-retriable errors

```java
@Test
void validationFailureIsNotRetried() {
    RetryTemplate template = RetryTemplates.upstreamTemplate();
    AtomicInteger attempts = new AtomicInteger();

    assertThrows(IllegalArgumentException.class,
            () -> template.execute(context -> {
                attempts.incrementAndGet();
                throw new IllegalArgumentException("invalid payload");
            }));

    assertEquals(1, attempts.get());
}
```

Place this second snippet **inside the same test class** with JUnit `assertThrows`, `AtomicInteger`, and `RetryTemplate` imports; it reuses the factory from section 11. Only retry explicitly declared retriable exceptions; never retry validation errors simply because they extend `RuntimeException`.

## 15. Unit testing jitter: verify bounds, never assert fixed timestamps

Spring Retry's `ExponentialRandomBackOffPolicy` picks random multipliers per its contract, so **do not assert fixed vectors** like `[100,200,400]` in deterministic tests. Test at two levels:

- **Policy contract test:** all waits are positive, obey policy upper bounds, and avoid complete synchronization across large sample sets; never assert one specific random value.
- **Deterministic algorithm test:** if your application implements custom `full jitter`, inject a seeded pseudo-random generator to test formulas and bounds.

Illustrative **custom full jitter** algorithm:

```java
import java.util.SplittableRandom;

public final class JitterMath {
    private JitterMath() {}

    // precondition: capMillis >= 0, small enough that +1 does not overflow.
    public static long fullJitter(
            long capMillis, SplittableRandom random) {
        return random.nextLong(capMillis + 1);
    }
}
```

With a 1,000ms cap, outcomes fall in `[0,1000]`; 0 allows immediate retry, so choosing a **minimum delay >0** or another jitter variant depends on SLOs and server contracts. Never label this snippet a built-in Spring Retry policy: it is an **illustrative function** that requires integrating with `BackOffPolicy`/schedulers and checking overflow, interrupts, and concurrent RNG sharing.

### 15.1. Testing how jitter breaks synchronization

Simulate 1,000 logical operations sharing a 1,000ms cap with a fixed random seed. Bin delays into 100ms buckets and verify **not all fall into one bucket** and distribution is not abnormally clustered. This is an **algorithmic/simulation test**, not a substitute for real requests/s load tests. Never assert "every bucket must hold exactly 100 retries": random distributions naturally fluctuate.

## 16. Concurrency test with CountDownLatch: starting simultaneously

`CountDownLatch` induces a concurrent failure burst instead of submitting items sequentially and accidentally avoiding contention. The test below shares **one configured `RetryTemplate`**, while creating isolated `RetryContext`s and counters **per logical operation**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.retry.backoff.ExponentialRandomBackOffPolicy;
import org.springframework.retry.policy.SimpleRetryPolicy;
import org.springframework.retry.support.RetryTemplate;

class ConcurrentRetryTest {
    static final class TransientFailure extends RuntimeException {}

    @Test
    void operationsRetryIndependentlyWithoutUnboundedAttempts()
            throws Exception {

        final int workCount = 16;
        RetryTemplate retry = new RetryTemplate();
        retry.setRetryPolicy(new SimpleRetryPolicy(
                3,
                Map.<Class<? extends Throwable>, Boolean>of(
                        TransientFailure.class, true),
                false,
                false));

        ExponentialRandomBackOffPolicy backoff =
                new ExponentialRandomBackOffPolicy();
        backoff.setInitialInterval(10);
        backoff.setMultiplier(2.0);
        backoff.setMaxInterval(50);
        retry.setBackOffPolicy(backoff);

        ConcurrentHashMap<Integer, AtomicInteger> attemptsById =
                new ConcurrentHashMap<>();
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(workCount);

        try {
            List<Future<Integer>> results = new ArrayList<>();
            for (int id = 0; id < workCount; id++) {
                final int workId = id;
                results.add(pool.submit(() -> {
                    start.await();
                    return retry.execute(context -> {
                        int count = attemptsById
                                .computeIfAbsent(workId,
                                        k -> new AtomicInteger())
                                .incrementAndGet();
                        if (count <= 2) {
                            throw new TransientFailure();
                        }
                        return workId;
                    });
                }));
            }

            start.countDown();
            for (int i = 0; i < workCount; i++) {
                assertEquals(i, results.get(i)
                        .get(10, TimeUnit.SECONDS));
                assertEquals(3, attemptsById.get(i).get());
            }
        } finally {
            pool.shutdownNow();
        }
    }
}
```

**This test verifies** 16 logical operations running simultaneously, each taking up to 3 attempts, with the shared `RetryTemplate` avoiding any global retry counter leak. It **does not yet prove** upstream avoids overload or that wall-clock jitter spreads well. Under noisy CI, the 10-second timeout is a **safety timeout**, not a latency SLA; never assert millisecond-exact sleep durations.

### 16.1. What remains unproven in single-JVM tests

- Whether the HTTP client library performs hidden retries.
- Real DB deadlock and rollback semantics.
- Whether broker ACKs/redeliveries behave as in production.
- Cluster-wide request bursts across multiple JVMs and clock skew.
- Whether retry state survives a process kill mid-backoff.

That is why **integration + distributed failure injection** comes next.

## 17. Measuring "retry waves" with time buckets

When load-testing an API, include a **request-attempt ID** in logs/traces (never as a Prometheus label). Collect **server-received HTTP request** timestamps from a mock upstream. Group into 100ms buckets:

```text
time bucket      attempts received
0.0–0.1s         500       <- initial burst
0.1–0.2s           4
0.2–0.3s         495       <- synchronized retry wave
0.3–0.4s           8
0.4–0.5s          12
...
```

These numbers **illustrate the phenomenon**, not a real benchmark. With jitter enabled, retries should cluster far less than the deterministic baseline; also inspect:

- **Peak attempts/s** and **peak requests/100ms** (not just averages).
- p50/p95/p99 **logical completion time**.
- Upstream recovery time and post-recovery success count.
- Total attempts per logical work ID; which IDs hit max attempts.
- In-flight HTTP calls, pending executor/queue counts, CPU/GC, and upstream 429/503s.
- Starvation/fairness across tenants when one tenant triggers heavy retries.

Measuring at the **server or network boundary** exposes hidden HTTP SDK retries. Measuring only calls into `RetryTemplate.execute` misses multiple HTTP calls hidden inside one callback.

## 18. Designing a fake upstream with failure windows

A test fake API should provide a **controllable clock** and failure modes:

```text
T0..T1: 503 on every request
T1..T2: 429 + Retry-After: 2
T2..end: 200 success

Side effects:
  operationId -> request count received
  operationId -> business effect commit count
  request log -> (timestamp, clientId, attemptId, status, latency)
```

For real HTTP integration tests, use **WireMock/MockWebServer or a dedicated fake service** and extract request logs. Never rely on `Thread.sleep(60_000)` in unit tests; use virtual/manual clocks in policy tests, while keeping failure windows short and total runtime bounded in network tests.

### 18.1. Multiple concurrent clients reveal real behavior

If a fake upstream is called by one worker JVM, attempts may be serialized by an internal thread pool, failing to reflect 20 worker processes calling the partner concurrently. Run tests across:

- **Single JVM:** 1, 8, 32 concurrent tasks to verify policies and pools.
- **Multi-process:** ≥2 worker JVMs hitting the same retry target to test synchronization, clock skew, and quotas.
- **Distributed broker:** multiple consumers, reply routing, and broker redelivery.
- **Degraded downstream:** low-capacity DB/API to expose feedback loops.

Never host the fake server on an underpowered box and blame client backoff for "network" bottlenecks: monitor the **test server's** CPU/queues so it does not skew results.

## 19. Retry-After for HTTP 429/503: honoring server contracts

Per HTTP, `Retry-After` can be **delta-seconds** or an **HTTP-date**. Example:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
```

If the client uses 200ms exponential backoff while the server instructs waiting 3 seconds, the client must not retry early on its 200ms schedule. Strategy:

```text
serverDelay = parse Retry-After if valid
clientDelay = exponentialBackoffWithJitter(...)

effectiveEarliestRetry = max(serverDelay, clientDelay)
```

**Operational bound:** if the header asks to wait longer than the job deadline, do not silently clamp down to 1 second and violate the server contract. Mark as **defer/quarantine/schedule delayed retry** per SLA and durable handoff, or fail the job cleanly for restart. Some APIs publish additional rate-limit headers with custom semantics; read target contracts carefully.

### 19.1. Four Retry-After test cases

| Header | Behavior to verify |
| --- | --- |
| `Retry-After: 3` | Do not send a new attempt before 3s (within explicit clock tolerance) |
| Future HTTP-date | Parse timezone/timestamp accurately; handle clock skew |
| Invalid header | Log/metric + declared fallback policy |
| Header exceeds global retry deadline | Defer/fail controllably; never sleep indefinitely |

In tests with a fake clock, assert `effectiveEarliestRetry` calculation **without sleeping**; in network integration tests, inspect server-observed arrival times with scheduler tolerance. With date-based headers, client/server clock skew creates variance; never assert 1ms precision across two hosts.

## 20. Total backoff duration must fit inside the latency budget

With `maxAttempts=5` and deterministic exponential delays `[250ms, 500ms, 1s, 2s]`:

```text
T_wait_total = 0.25 + 0.5 + 1 + 2 = 3.75s
T_operation_total ≈ Σ attempt_durations + T_wait_total + queue_wait
```

If each failed attempt hits a 5s HTTP timeout, the rough worst-case upper bound for five attempts **can** exceed 25s before even adding 3.75s of delays. Across stacked layers, total job SLA can easily exceed what operators expect from `maxInterval=2s`.

### 20.1. Adding an overall deadline

Configure all of:

- **Per-attempt timeout** (client connect/read/write/response).
- **Max attempts**.
- **Backoff cap and total wait budget**.
- **Overall operation deadline**.
- **Job SLA and worker termination grace period**.

Never set backoff longer than worker shutdown grace expecting graceful stop to handle it. On interrupt, stop retrying per contract—never swallow `InterruptedException` and keep sleeping.

## 21. Overload scenario: backoff can still saturate the thread pool

Suppose 32 worker threads each enter a 10-second retry backoff while holding a 4 MiB `Chunk` object graph:

```text
32 × 4 MiB = 128 MiB of chunk payloads pinned
32 threads sleeping = 0 slots left for new work
```

And that excludes JVM baseline, retry contexts, reader buffers, HTTP connections, and DB transaction resources. `Low CPU` can indicate **starvation** rather than spare capacity.

Measure:

- `activeThreadCount`, executor queue depth/rejections.
- `sleeping/waiting threads` and stack traces.
- Heap/cgroup memory and GC pressure.
- JDBC/HTTP pool active/pending counts and connection hold durations.
- Queue oldest-message age and committed business throughput.

If all active threads end up sleeping, consider **scheduling delayed retries in a broker or DB work ledger** to release worker slots—preserving stable identities, idempotency, ACK/transaction boundaries, and retry budgets across redeliveries.

## 22. Retry budgets apply cluster-wide, not to one JVM

Consider a **200 requests/s** API quota across 10 worker instances, each receiving 50 new operations/s. If all retry on 503, attempts/s can severely exceed the quota even when each `RetryTemplate` retries only 3 times.

A sound admission policy includes:

1. **Global rate limits** or per-worker quota slices with headroom.
2. **Bounded in-flight concurrency** at callers and broker consumers.
3. Retry budgets per **logical operation**, tenant, or job.
4. Backoff + jitter plus server `Retry-After`.
5. Circuit breakers for prolonged outages.
6. Separate metrics for **original request rate** and **retry attempt rate**.

A per-JVM `Semaphore(10)` **does not** limit the cluster to 10 concurrent attempts. To enforce a global limit, use a shared quota governor or divide budgets explicitly across replicas and verify under autoscaling.

## 23. Multi-threaded step: thread safety of retry state

A multi-threaded `Step` uses `TaskExecutor` across multiple chunks. One `BackOffPolicy` instance can be shared; Spring Retry's built-in `ExponentialBackOffPolicy` is documented as **thread-safe** and creates a `BackOffContext` per retry operation. Still:

- Never keep a mutable singleton `int retryCounter` in `ItemProcessor` treating it as a per-item counter.
- Never share one `RetryContext` across multiple logical operations.
- Never share stateful `ItemReader`s like `JdbcCursorItemReader` across threads without verifying thread safety; `@StepScope` **does not create a separate instance per thread**.
- Never track requests in a `ConcurrentHashMap` and forget cleanup on success/failure/restart.
- Never store payloads/counters in `ThreadLocal` without `remove()` when thread pools reuse threads.

A shared `RetryTemplate` **is safe to use** when its policies, listeners, and underlying client are thread-safe and fully configured before workers start; **mutating policy settings mid-job** causes inconsistent, unreproducible test behavior.

### 23.1. Backoff + chunk concurrency is not automatic backpressure

If an executor has 8 worker threads and `queueCapacity=10,000`, 8 threads sleeping in retry while the manager keeps submitting will steadily inflate the queue. Use bounded queues, rejection policies tied to **durable work intent**, right-sized concurrency/windows, and measure `committed items/s` rather than active thread counts alone.

## 24. Local/remote partitioning: retry budgets per partition and item

In partitioning, each partition typically owns its own `StepExecution`/`ExecutionContext`. If 100 partitions hit DB deadlocks simultaneously, retries can synchronize across all workers:

```text
100 partitions
 × 2 active chunks per worker (topology-dependent)
 × 4 attempts per transient failure
 = hundreds of attempts in a short window
```

This is not an exact attempt formula: chunk transactions, retry states, and actual concurrency vary. **Measure actual network/SQL operations.**

Tests must verify:

1. Each `StepExecution` scopes its retry state and checkpoints properly.
2. Partitions never share mutable reader state or `RetryContext`.
3. When one partition fails permanently, other partitions complete per job failure policy.
4. Restarts of the same `JobInstance` keep **stable partition names/ranges/snapshots**.
5. A worker killed mid-backoff **does not cause overlapping manager dispatches** while the old owner might still write.
6. Aggregate DB connection pool capacity across **all worker replicas** is not exhausted by sleeping/blocked operations.

`gridSize` is a partition count hint; it does **not** equal active concurrency or retry concurrency. When testing 1/4/8 worker JVMs, measure active partitions alongside DB locks and pool waits.

## 25. Remote chunking: retries span at least three layers

With remote chunking:

```mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Request broker
    participant W as Worker
    participant DB as Business database
    participant R as Reply broker
    M->>Q: ChunkRequest (items 100..199)
    Q->>W: Deliver (unacked)
    W->>DB: Transaction attempt 1
    DB-->>W: Deadlock
    Note over W: Local retry/backoff per policy
    W->>DB: Transaction attempt 2
    DB-->>W: Commit succeeded
    Note over W: Crash before ACK/reply
    Q->>W: Redelivery to another worker
    W->>DB: Replay must be idempotent
    W->>R: ChunkResponse
    R->>M: Reply correlated
```

Three layers:

- **Worker-local retry:** inside writer/processor/DB/API calls.
- **Broker redelivery:** via consumer/channel/ACK policies.
- **Manager/job restart:** via `JobExecution`/reader checkpoints/pending replies.

**`retryLimit(4)` on a step does not cap total attempts once broker redelivery and manager restarts kick in.** You need idempotency keys, bounded redelivery policies, alerts, and business outcome reconciliation.

Never treat the remote chunk manager's `maxWaitTimeouts` as a worker retry limit. It governs waiting for pending replies at the manager, not a global retry budget. When the manager misses a `ChunkResponse`, the worker may have already committed to the DB; never blindly requeue all chunks on timeout.

## 26. Broker NACK/requeue: backoff cannot be just a worker sleep

If a permanently failing message is immediately `NACK(requeue=true)`:

```text
deliver -> fail -> NACK requeue -> deliver -> fail -> ...
```

The broker can redeliver continuously without waiting for the Spring Batch step's `BackOffPolicy`, especially when listeners throw and containers requeue per error-handling config. This triggers a retry storm regardless of `faultTolerant().retryLimit(3)`.

**Transport policies requiring dedicated tests:**

- Manual/automatic ACK modes, consumer prefetch, and exception handlers.
- Reject/requeue semantics and retry attempt counts (`x-death` headers or application attempt ledgers per queue topology).
- Delayed retry queues/TTL/DLX or delayed-message plugins where available.
- DLQ/quarantine when attempts exhaust or payloads are unfixable.
- Message TTL and retention exceeding business recovery windows where appropriate.
- Duplicate/out-of-order replies and correlation to the right `JobExecution`.

**Avoid holding unacked deliveries with `Thread.sleep(30_000)` across hundreds of RabbitMQ listeners**: it pins consumer slots, spikes lag, and risks consumer acknowledgment timeouts. For long delays, use **durable delayed retries** with idempotency and reconciliation; never ACK the original before confirming durable handoff per contract.

## 27. Idempotency under concurrency: exactly one business outcome

Classic scenario:

```text
T0 worker A sends POST /charge(opKey=X)
T1 server completes charge
T2 response lost; A hits HTTP timeout
T3 worker B receives redelivered message
T4 A and B both retry(opKey=X)
```

**Backoff only reduces collision probability; it never prevents double charges.** The business layer must recognize **the same logical operation key** and return one consistent outcome regardless of attempt, `JobExecution`, or worker process.

Example for deterministic transform outputs (not payments):

```sql
CREATE TABLE invoice_normalized (
    snapshot_id        VARCHAR(100) NOT NULL,
    invoice_id         BIGINT NOT NULL,
    normalized_amount  NUMERIC(18,2) NOT NULL,
    PRIMARY KEY (snapshot_id, invoice_id)
);

INSERT INTO invoice_normalized(
    snapshot_id, invoice_id, normalized_amount)
VALUES (:snapshotId, :invoiceId, :amount)
ON CONFLICT (snapshot_id, invoice_id)
DO UPDATE
SET normalized_amount = EXCLUDED.normalized_amount;
```

An upsert is idempotent only when **the same snapshot + input** always yields the same amount and DB triggers/audits have no non-idempotent side effects. For `balance = balance + amount` or payment APIs, enforce a dedicated operation ledger, conditional update, or downstream idempotency key—not `ON CONFLICT DO UPDATE` alone.

### 27.1. Concurrent duplicate test

Have 32 worker threads process **the same operation key X**, simulating timeouts after commit. Minimum assertions:

```text
HTTP attempts / broker deliveries >= 1  (duplicates permitted)
Committed business operations for X = 1
Final normalized/payment outcome    = expected value
No missing logical operations        = true
```

In the DB, use proper unique constraints and transactions to prevent check-then-insert races. For external payments, test against a downstream sandbox **supporting idempotency** and verify outcomes directly on the target system.

## 28. Retry/backoff when workers die and restart

If a process dies mid-backoff:

1. In-RAM sleep intervals **are not persisted** in `JobRepository` as a durable retry schedule.
2. Current retry contexts and pending futures are lost.
3. The broker may redeliver unacked messages.
4. `JobExecution` may remain `STARTED` if the crash prevented updating the repository.
5. Business side effects may have committed before the crash.

Therefore tests must verify restarts with the same **`JobInstance`/identifying `JobParameters`**, `ExecutionContext` checkpoints, and idempotent outcomes. To preserve `nextAttemptAt` across process crashes, implement an application-level **durable retry ledger or delayed broker messages** rather than assuming Spring Batch persists backoff schedules automatically.

**Never manually flip `BATCH_STEP_EXECUTION.STATUS` from `STARTED` to `FAILED` simply because a process missed heartbeats for a few seconds**; verify old workers/managers are stopped or fenced and that transaction/checkpoint/business state is safe to restart.

## 29. Do DB deadlock integration tests require a real database?

Test at two tiers:

- **Unit:** manually throw `DeadlockLoserDataAccessException` to test retry exception classification and backoff math.
- **Integration:** run **PostgreSQL/Testcontainers** or a production-equivalent DB, make two transactions update rows in opposite orders, and verify DB deadlock SQLStates, exception translation, rollback/retry success, and zero duplicates.

H2/in-memory DBs **do not faithfully reproduce** PostgreSQL lock levels, MVCC, deadlocks, or WAL contention. Never cite a mocked exception as proof that production deadlock recovery works.

### 29.1. DB transaction matrix

| Condition | Test / observation |
| --- | --- |
| Two transactions lock in inverse order | One side fails, retries cleanly after rollback |
| Transaction timeout | Error classified properly; locks never held indefinitely |
| Pool exhausted | Backoff does not grow queues/threads unboundedly |
| Retry after rollback | Writer writes neither missing nor duplicate rows |
| Retries exhausted | Step `FAILED` or business-approved skip, full audit |
| Restart failed execution | Only remaining work reprocessed; total output accurate |

In real tests, ensure every transaction rolls back/closes cleanly; prevent test threads from holding locks and timing out the harness. Never induce deadlocks in production to test policies.

## 30. Observability: which metrics prove backoff works?

| Metric | Unit | Role |
| --- | --- | --- |
| `retry_attempts_total` | attempts | Actual network/DB retries |
| `original_requests_total` | logical work | Baseline request flow |
| `retry_exhausted_total` | logical work | Exhausted budgets requiring action |
| `retry_wait_seconds` | seconds/histogram | Distribution of executed delays |
| `attempt_latency_seconds` | seconds/histogram | Execution time per attempt |
| `logical_completion_seconds` | seconds/histogram | End-to-end latency across retries |
| `retry_in_flight` | gauge | Active retrying operations |
| `upstream_requests_per_second` | attempts/s | True peak load hitting downstream |
| `upstream_429_503_rate` | errors/s | Recovering vs. saturating further |
| `executor_queued/active/rejected` | tasks | Starvation/backpressure |
| `db_pool_pending/lock_waits` | requests/time | DB contention |
| `broker_ready/unacked/redelivered` | messages | Transport retry storms |
| `business_duplicate_suppressed` | operations | Idempotency and redeliveries |
| `StepExecution.rollbackCount` | transactions | Batch failures/rollbacks |

The top names are **application metric conventions**, not all emitted out of the box. Spring Batch/Micrometer, HikariCP, RabbitMQ, and HTTP clients export their own metrics; inspect exact names/labels on `/actuator/prometheus`. Never put `jobExecutionId`/`invoiceId`/`messageId` into metric labels due to cardinality explosion; keep them in structured logs/traces.

### 30.1. Instrumenting RetryListener

Spring Retry 2.x example:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.retry.RetryCallback;
import org.springframework.retry.RetryContext;
import org.springframework.retry.RetryListener;

public final class RetryFailureMeter implements RetryListener {
    private final Counter attemptErrors;

    public RetryFailureMeter(MeterRegistry registry) {
        this.attemptErrors = Counter.builder("batch.retry.attempt.error")
                .tag("flow", "invoice")
                .description("Retry callback errors including terminal failure")
                .register(registry);
    }

    @Override
    public <T, E extends Throwable> void onError(
            RetryContext context, RetryCallback<T, E> callback,
            Throwable throwable) {
        attemptErrors.increment();
    }
}
```

Register with `template.registerListener(...)` or `FaultTolerantStepBuilder.listener(retryListener)` depending on where retries execute. `onError` fires on **every callback error**, including terminal failures; it **does not equal successful retry counts** or DB commit counts. If the underlying network call performs hidden SDK retries, the listener metric misses them. Count actual HTTP/SQL attempts in dedicated client instrumentation.

### 30.2. Measure wait timers separately from attempt execution

If your application builds a custom `Sleeper`, measure **actual elapsed time** with `System.nanoTime()` around `sleep(...)` in-process; on interrupt, record status and preserve thread interrupt state. A timer around `RetryTemplate.execute` captures **attempt durations + waits + callbacks**: never label it pure "backoff duration".

## 31. Which charts belong on a retry/backoff dashboard?

```mermaid
flowchart TD
    A["Traffic: original + retry attempts/s"] --> D["Correlated retry incident"]
    B["Time: wait p95, completion p99, deadline"] --> D
    C["Capacity: active threads, DB/HTTP pools, queue"] --> D
    E["Correctness: rollback, DLQ, duplicate suppression"] --> D
```

A minimal dashboard:

- **Original vs. retry rate** by service/role on the same timeline.
- **Retry ratio** = retries / (originals + retries), with well-defined counters.
- **Peak attempt requests/100ms**, not merely 5-minute averages.
- **Attempts per logical operation** histogram or aggregated summary.
- **Actual backoff waits p50/p95/p99**, sample counts, and in-process timers.
- **Logical completion p95/p99** against SLA, paired with a no-data alert.
- **Circuit breaker state and `Retry-After` decisions**, where applicable.
- **Worker active/queued/sleeping threads**, DB/HTTP pool pending counts, CPU/GC.
- **Broker ready/unacked/redeliveries/DLQ** for distributed workers.
- **Job/step statuses**, checkpoints, rollbacks, and unique committed business keys.

When workers get killed and stop sending attempts, retry histograms can go **empty** rather than zero-latency. Alert on **worker liveness and oldest pending business work age** too, so you never declare "recovered" simply because request rates fell to zero.

### 31.1. Sample PromQL — mind counter semantics

Assuming the application exports low-cardinality counters `batch_retry_attempt_total` and `batch_original_request_total` (verify actual names at `/actuator/prometheus`):

```promql
sum(rate(batch_retry_attempt_total{flow="invoice"}[5m]))
```

```promql
sum(rate(batch_retry_attempt_total{flow="invoice"}[5m]))
/
clamp_min(
  sum(rate(batch_retry_attempt_total{flow="invoice"}[5m]))
  +
  sum(rate(batch_original_request_total{flow="invoice"}[5m])),
  1e-9
)
```

This is **PromQL for hypothetical metrics**, not guaranteed Spring Batch metric names. Across multi-replica brokers, avoid double-counting if exporters already aggregate. `rate` applies to counters and handles resets; never apply it to queue-depth gauges. For brief spikes, a 5-minute window smooths peaks: also inspect 30s/1m windows with sufficient samples or high-resolution server logs.

## 32. Baseline and hypothetical outcome matrix

Suppose 1,000 logical operations, 32 concurrent workers, and a fake upstream returning `503` for 1.5 seconds before recovering; max 4 attempts per operation.

| Policy | Peak attempts/s | Success % | p95 end-to-end | Avg attempts/op | Notes |
| --- | ---: | ---: | ---: | ---: | --- |
| No retry | 900 | 10% | 0.2s among completed | 1.0 | Fails fast, drops lots of work |
| Immediate retry, 4 attempts | 2,900 | 35% | 1.1s | 3.4 | Retry storm |
| Fixed 250ms | 1,500 | 55% | 2.2s | 3.0 | Retry waves appear |
| Exponential 250/500/1000ms | 1,200 | 85% | 3.0s | 2.6 | Waits longer, still synchronized |
| Randomized exponential | 850 | 91% | 3.2s | 2.5 | Less burst clustering |

**All figures in this table are hypothetical for analytical practice, not real measurements.** Success rates and latencies depend on failure windows, timeouts, schedulers, jitter distributions, upstream capacity, and counting methods. Never copy this table as production thresholds.

### 32.1. The best policy is not simply the one with the highest success rate

Randomized exponential may recover better by dampening bursts, yet its p95 completion is slower and pins more in-flight work if blocking sleeps are used. If the SLA demands ≤2 seconds, pick a different design: lower concurrency, fail fast + durable delayed retry with clear alerting, or increase upstream capacity. **Never optimize success rates by blowing past deadlines and hiding job failures.**

## 33. Fault-injection plan: 20 scenarios you must test

| # | Scenario | Mandatory observation | Expected outcome |
| --- | --- | --- | --- |
| 1 | One transient exception then success | Attempt count, waits | 2 attempts, 1 wait |
| 2 | Always transient, `maxAttempts=4` | Count, final error | 4 attempts, 3 waits, exhausted |
| 3 | Permanent validation failure | `RetryListener` count | Exactly 1 attempt, fail/skip per policy |
| 4 | Deterministic exponential d0=100, cap=250 | Fake `Sleeper` vector | `[100,200,250]` |
| 5 | Random jitter across 1,000 logical items | Time buckets, mean/max | Valid delays, less synchronization |
| 6 | 32 threads start on one latch | Per-operation attempt map | No shared retry counter |
| 7 | 128 requests hit 503 simultaneously | Upstream peak rate | Stays within approved budget |
| 8 | 429 + `Retry-After: 3` | Server arrival timestamps | No retry before min delay |
| 9 | HTTP-date `Retry-After` | Clock offset and parsing | Accurate decision or controlled defer/fail |
| 10 | Invalid `Retry-After` | Invalid header metric | Clear fallback policy |
| 11 | HTTP connect timeout | Client retries, pool usage | Bounded retries, zero pool leaks |
| 12 | POST committed, response lost | Business operation log | Zero double side effects |
| 13 | DB deadlock between 2 transactions | Rollbacks, SQLState | Retries after rollback, accurate output |
| 14 | Database pool exhausted | Pending/active + thread states | No unbounded queues/retries |
| 15 | Worker killed mid-backoff | `JobRepository` + broker state | Restart/replay loses/duplicates no work |
| 16 | Broker redelivery after commit-before-ACK | Duplicate suppression | Business result applied once |
| 17 | Reply queue delayed/dropped | Manager pending, stale replies | No unconditional overlapping dispatches |
| 18 | Poison message triggers endless NACK | DLQ/retry counters | Bounded retries and quarantine |
| 19 | Scale workers 2→4→8→16 | Throughput, DB/API load | No retry storm when scaling |
| 20 | 6-hour soak across many `JobInstance`s | Memory, active contexts, lag | Zero leaked retry states or pending futures |

### 33.1. Recording reproducible test results

```text
test_id,git_sha,jdk_version,framework_version,
input_snapshot,job_instance,worker_count,chunk_size,
retry_policy,initial_delay_ms,multiplier,max_delay_ms,
max_attempts,jitter_kind,seed_if_custom,
failure_kind,failure_start,failure_end,
original_requests,retry_attempts,attempts_per_operation,
peak_attempts_per_second,peak_attempts_per_100ms,
wait_p95_ms,completion_p95_ms,completion_p99_ms,
executor_active_peak,executor_queue_peak,db_pool_pending_peak,
broker_redelivered,dlq_count,step_status,rollback_count,
expected_business_operations,actual_unique_operations,
duplicate_effects,correctness_pass
```

If a metric is unavailable, log `N/A` and why; **never fabricate numbers** to compare variants. For reproducibility, pin code/drivers/JVM flags, CPU quotas, DB schemas/indexes, broker topology, payload distributions, and custom jitter simulator seeds.

## 34. Assertions that matter more than runtime

```text
For transient then success:
  attempts <= configured maxAttempts
  waits = attempts - 1
  final result = expected

For permanent failure:
  attempts = 1
  final status = FAILED or approved SKIPPED

For distributed replay:
  unique business outcomes = expected unique operations
  missing business keys = 0
  duplicated committed external side effects = 0

For overload:
  bounded in-flight/queue (no unbounded growth)
  retries within rate + deadline budget
  no deadlock/worker starvation
  JobExecution restart semantics valid
```

**Do not require every retry case to end `COMPLETED` within the same `JobExecution`**: once budgets exhaust, controlled `FAILED` followed by post-incident recovery can be the right behavior. What is wrong is silently skipping/losing work or reporting `COMPLETED` while committed business outcomes are missing.

### 34.1. Count retries per logical operation, not just per thread

If `RetryListener.onError` fires three times while the HTTP client internally tries twice per callback, the server can receive **six attempts**. Tests should track:

1. `RetryListener` counts per wrapper.
2. Actual HTTP client/server attempts.
3. Business idempotency/outcome counts.
4. Broker deliveries/ACKs.
5. Job/`StepExecution` rollback/restart states.

Divergence across these five layers is **diagnostic evidence**, not necessarily a bug. The bug is remaining unaware of it and assuming `maxAttempts=4` caps the entire end-to-end pipeline.

## 35. Runbook when a retry storm hits production

### Step 1 — Identify the error and scope

Gather `JobInstance`/`JobExecutionId`, step/partition names, worker replicas, upstream URL/service, SQLState/HTTP status, first-failure timestamp, deployment version, and retry policy config. Pinpoint whether the issue is a **DB deadlock, 429, 503, broker redelivery, or application bug**, never lumping every failure under "network".

### Step 2 — Compare original rate vs. retry rate

Plot **original requests/s**, **actual network-layer attempts/s**, error rates, p95/p99 completion, queue depth/age, and committed business throughput on the same timeline. If attempts/s climb while committed throughput nears 0, the system is **amplifying the incident**.

### Step 3 — Inspect downstreams and pools

Gather DB lock waits, Hikari pending counts, HTTP pool leased/pending counts, CPU quotas/GC, thread dumps, and broker unacked/redeliveries. If all threads are sleeping in backoff, never add unlimited workers to "speed up"; switch to delayed retries, circuit breakers, or tighter admission control.

### Step 4 — Shed load without losing work

Temporarily reduce new dispatches/prefetch or concurrency at safe boundaries, enforce bounded backoff/jitter and retry budgets, and keep unprocessed operations in the **durable source/broker/outbox**. Never ACK messages or advance checkpoints as completed merely because retries were rejected. Never swallow exceptions with `catch (Exception e) { return null; }` just to make success charts look clean.

### Step 5 — Resolve ownership before reassigning

If workers/managers die or lose connectivity, inspect process/heartbeats, `JobRepository`, broker pending/unacked counts, business DB, and external side effects. Old workers may still be committing when the manager times out; enforce stop/fencing/leases/idempotency before launching overlapping partitions/chunks.

### Step 6 — As upstream recovers

Restore traffic **gradually**, watching committed throughput, p95/p99 latency, and DB/API saturation. Keep jitter active, cap concurrent retries, and prioritize fresh/pending work per business SLA. Never dump the entire DLQ/backlog into the main queue the instant upstream returns 200.

### Step 7 — Close the incident once business outcomes reconcile

Verify missing/duplicate business IDs, idempotency keys, step statuses, exhausted/quarantined retries, stale broker replies, and final `JobExecution`s. Document **MTTD/MTTR**, max retry amplification, false positives, deadline lessons, and how to reproduce the failure injection in staging.

## 36. Common mistakes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| "More retries always increase success." | Retry storms, pool starvation, SLA breaches | Budget by attempts and elapsed time |
| "Backoff fixes permanent errors." | Same bad item fails repeatedly | Exception classification and quarantine |
| "4 retries means `maxAttempts=4`." | Confuses 4 attempts with 4 extra tries | Assert attempts and wait counts |
| "Increase multiplier without a max interval." | Sleeps grow huge | Cap + total deadline |
| "Exponential alone breaks synchronized retries." | Workers on matching schedules still form waves | Jitter + rate/concurrency limits |
| "`ExponentialRandomBackOffPolicy` = full jitter." | Wrong distribution, wrong test assumptions | Check each policy's contract |
| "Assert exact 100ms sleeps in CI." | Flaky due to schedulers/GC | Fake `Sleeper` for unit tests |
| "Passing fake-Sleeper tests proves prod throughput." | Ignores real network/DB latency | Dedicated integration & load tests |
| "Counting `RetryListener` equals HTTP calls." | Hidden HTTP SDK retries | Instrument network attempts |
| "Put every exception into retry." | Validation/permission errors never self-heal | Retry only transient failures |
| "POST timeout means server didn't process." | Duplicate charges/emails | Stable idempotency keys |
| "`retryLimit` caps broker redeliveries." | Multi-layer attempt multiplication | Separate transport retry budgets |
| "Sleeping in backoff inside a TX doesn't hurt DB." | Holds connections/locks too long | Check TX boundaries; use delayed retries |
| "`@StepScope` means per-thread." | Mutable shared reader races | Thread-safe readers or isolated partitions |
| "Infinite queues prevent dropping retries." | OOM before workers drain backlog | Durable bounded backlogs/admission |
| "On 429, stick to client 100ms delay." | Violates `Retry-After` | Honor server delay or defer/fail |
| "Add workers to fix 503." | Increases load on failing upstream | Scale to downstream headroom |
| "Backoff state survives JVM crashes." | Retry timing/state is lost | Durable ledgers/deferred work when needed |
| "Step `COMPLETED` proves single payment." | Out-of-TX external side effects | Downstream reconciliation |
| "Retry metrics dropping means incident ended." | Workers may have crashed | Track liveness + oldest work age |
| "A failed job justifies editing `BATCH_*` directly." | Corrupts checkpoints/metadata | `JobOperator` / valid orphan-execution runbooks |
| "Comparing average RPS alone is enough." | Misses 100ms spikes and fairness | Histograms/buckets + per-operation outcomes |

## 37. Self-check questions

**Q1.** With `maxAttempts=4`, how many retries occur beyond the initial attempt?

**Answer:** At most 3 retries, for 4 total attempts. In an always-failing scenario, there are at most 3 backoff waits between attempts.

**Q2.** With `d0=250ms`, `m=2`, `cap=1000ms`, what are the first three waits?

**Answer:** 250ms, 500ms, 1000ms. Subsequent waits stay at the 1000ms cap under deterministic exponential backoff.

**Q3.** Why can 1,000 workers using deterministic exponential retry still trigger 503s?

**Answer:** Starting together at `t0`, they wake up on identical schedules and form retry waves; jitter plus rate/concurrency budgets are required.

**Q4.** Should an exception from an invalid JSON payload be retried?

**Answer:** Not by default. It is a deterministic error; retrying the same data cannot fix it and requires validation, quarantine, or a business skip policy.

**Q5.** How do you unit-test exact backoff vectors without waiting 3.75 seconds?

**Answer:** Swap `Sleeper` with a fake/recorder in `ExponentialBackOffPolicy` and assert the recorded intervals; save real-time waits for load tests.

**Q6.** Why avoid asserting exact random jitter values?

**Answer:** Values and distributions depend on the generator/policy; unit tests should assert bounds/contracts or inject a seeded RNG for custom jitter, while measuring real bursts in concurrency tests.

**Q7.** Does `retryLimit(4)` in Spring Batch cap total redeliveries when RabbitMQ consumers crash?

**Answer:** No. Step retry differs from broker redelivery and manager restart; you need transport policies, business deduplication, and reconciliation.

**Q8.** Worker A sends `POST /charge`, the server completes it, and A times out. Can you retry with a fresh key to bypass caches?

**Answer:** No. A fresh key breaks deduplication. Keep the same idempotency key and query outcome when the response is uncertain.

**Q9.** Does a Spring Batch fault-tolerant chunk rolling back before retry differ from a `RetryTemplate` loop inside one method?

**Answer:** Yes. Stateful retries, transaction boundaries, and chunk replays differ; test with a real `JobRepository` and DB.

**Q10.** Why should concurrency tests use `CountDownLatch`?

**Answer:** To launch multiple operations in the exact same window and expose contention/retry waves, instead of sequential submissions that mask races.

**Q11.** While 32 threads sleep in 10s retries, CPU is very low yet queue age climbs. Does the host have plenty of spare capacity?

**Answer:** No. Threads may be sleeping while pinning chunks, connections, or permits; measure active/queued workers, pool waits, memory, and committed throughput.

**Q12.** Server returns `Retry-After: 3` while client exponential asks for 200ms. When should the client retry?

**Answer:** Not before 3 seconds per server contract if still eligible; if that exceeds the job deadline, defer or fail controllably rather than sneaking in an early retry.

**Q13.** Why doesn't `RetryListener.onError` equal actual HTTP request counts?

**Answer:** One callback may invoke an HTTP SDK with hidden internal retries, and broker redelivery may recreate the operation on another JVM; instrument network attempts directly.

**Q14.** What must stay constant when restarting a partitioned `JobInstance`?

**Answer:** Identifying parameters, partition names/ranges, input snapshot, and valid `ExecutionContext`/checkpoints; protect business side effects with stable idempotency.

**Q15.** Can production declare "recovery achieved" because retry errors dropped after a worker crash?

**Answer:** No. Attempts may have dropped simply because workers died. Check committed throughput, oldest pending age, broker state, and business reconciliation.

**Q16.** Between policy A—10% faster yet causing double charges—and slower policy B, which should you choose?

**Answer:** Policy A **fails correctness**. Pick a configuration that never duplicates side effects while meeting SLA and resource budgets; optimize throughput only after correctness holds.

## 38. Checklist before approving retry backoff for large-data jobs

- [ ] Transient vs. permanent exception classes are classified and tested.
- [ ] Max attempts are counted **including the initial attempt**; retry counts/layers are documented.
- [ ] Delays are verified with fake `Sleeper`/clocks; caps and overflow cases are tested.
- [ ] Jitter kind and distribution are explicit; exponential-random is not confused with full jitter.
- [ ] Tested 1/8/32/128 concurrent operations simultaneously with harness timeouts.
- [ ] Measured peak requests/s and 100ms buckets at the upstream network boundary.
- [ ] Tested HTTP `Retry-After` delta-seconds, HTTP-date, invalid headers, and over-deadline cases.
- [ ] Bounded per-attempt timeouts, total retry wait, and overall job SLA.
- [ ] Zero unbounded queueing; concurrency, pools, queues, and retry budgets are capped.
- [ ] Never hold DB locks/connections during long backoffs without knowing transaction scope.
- [ ] Tested real PostgreSQL deadlocks/rollbacks if production uses PostgreSQL.
- [ ] Tested reader/writer thread safety, partition isolation, and `@StepScope` assumptions.
- [ ] Tested broker ACK/requeue/DLQ/poison messages on a production-like topology.
- [ ] Tested worker crash after DB commit before ACK/reply with working business deduplication.
- [ ] Tested restarting the right `JobInstance`/`ExecutionContext` without creating a new `JobInstance` to fake resume.
- [ ] Tested distributed worker counts and global API quotas, not single-JVM runs alone.
- [ ] Metrics track attempt/original rates, exhaustions, waits, completions, and worker capacity.
- [ ] Zero per-item/per-job-execution metric labels; debug IDs stay in logs/traces.
- [ ] Dashboards and alerts cover retry storms, oldest pending work, pool starvation, and no-data cases.
- [ ] Runbook covers pausing/admission, draining, reassignment/fencing, compensation, and reconciliation.
- [ ] Final output contains all unique business work with zero duplicated committed external effects.

## 39. References

- [Spring Batch 5.2 — Configuring Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html): retriable exceptions and `retryLimit`.
- [Spring Batch 5.2 — FaultTolerantStepBuilder Javadoc](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/step/builder/FaultTolerantStepBuilder.html): `backOffPolicy`, `retryLimit`, `retryPolicy`, and `RetryListener`.
- [Spring Batch 5.2 — Batch Processing and Transactions](https://docs.spring.io/spring-batch/reference/5.2/transaction-appendix.html): stateful retry, rollback, and chunk retry/recovery.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded steps and partitioning.
- [Spring Batch 5.2 — Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): checkpoints and restart semantics.
- [Spring Retry 2.x — ExponentialBackOffPolicy](https://docs.spring.io/spring-retry/docs/current/apidocs/spring.retry/org/springframework/retry/backoff/ExponentialBackOffPolicy.html): initial/multiplier/max, `setSleeper`, and thread safety.
- [Spring Retry 2.x — ExponentialRandomBackOffPolicy](https://docs.spring.io/spring-retry/docs/current/apidocs/spring.retry/org/springframework/retry/backoff/ExponentialRandomBackOffPolicy.html): randomized exponential multiplier.
- [Spring Retry 2.x — SimpleRetryPolicy](https://docs.spring.io/spring-retry/docs/current/apidocs/spring.retry/org/springframework/retry/policy/SimpleRetryPolicy.html): `maxAttempts` including initial attempt and classification.
- [Spring Retry 2.x — RetryTemplateBuilder](https://docs.spring.io/spring-retry/docs/2.0.x/apidocs/spring.retry/org/springframework/retry/support/RetryTemplateBuilder.html): fixed/exponential backoff configuration.
- [Spring Retry — BackOffPolicy](https://docs.spring.io/spring-retry/docs/current/apidocs/spring.retry/org/springframework/retry/backoff/BackOffPolicy.html): `BackOffContext` per retry operation and concurrency contract.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): redelivery, ACK/NACK, and publisher confirms.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): capping unacknowledged deliveries.
- [Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html): attempt/error counters and metric conventions.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): latency/wait distributions.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): p95/p99 and aggregation.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row locks and deadlocks.
- [HTTP Semantics — Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#name-retry-after): delta-seconds and HTTP-date.

**Remember:** **Testing retry backoff** is not merely checking "did it wait 250ms and try again". It must prove **only the right error classes retry, attempt counts and total deadlines are bounded, jitter genuinely dampens retry waves, concurrency never exhausts pools, and every business operation stays accurate across rollbacks, redeliveries, and restarts**. Start with policy unit tests using a fake `Sleeper`, step up to multi-worker load tests with upstream failure windows, inject post-commit pre-ACK crashes, and reconcile `JobRepository` against business outputs. A sound retry policy **helps services recover without turning transient blips into retry storms or lasting data corruption**.
