# Avoiding Overly Tight Duration Assertions That Fail Due to Jitter

## Learning Objectives

An integration test calls a report-generation API and measures elapsed time from request submission until the job reaches `SUCCEEDED`. On a developer's machine, the job typically finishes in 180–250 ms; the author writes `assertThat(elapsed).isLessThan(300)`. When run in CI, the exact same business behavior sometimes takes 340 ms because of JVM warm-up, container startup, a PostgreSQL checkpoint, CPU contention on the executor, or network stack jitter. The test fails with no functional regression. Conversely, checking only "under 60 seconds" can let a change that slows the job down to 20 seconds slip through.

This lesson explains **how to avoid overly tight duration assertions that fail from jitter**, without trading away detection of real timeout bugs. The content belongs to the **Time and Determinism** chapter of module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**: designing integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies; practicing JUnit 5, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable CI suites. No additional SPECIAL_NOTE requirements apply.

After this lesson, you will be able to:

1. Distinguish **time values that are business rules**, **wait times for completion states**, and **runtimes evaluating performance/SLOs**.
2. Understand jitter from OS, JVM, thread pools, GC, databases, networks, and Testcontainers; avoid treating a single timing sample as a performance contract.
3. Replace `Thread.sleep` and exact-duration assertions with **event-based synchronization**, **bounded polling**, and state-invariant checks.
4. Choose `Clock` for business time, `System.nanoTime()` for elapsed time, and virtual time for logic whose scheduler is genuinely controllable.
5. Set deadlines based on risk and noise sources, avoiding `assertTimeoutPreemptively` that breaks Spring transactions and `ThreadLocal` state.
6. Test HTTP timeouts, retries/backoff, scheduled tasks, Kafka consumers, and database timestamps without long real-time waits.
7. Separate functional regression tests from performance tests with percentiles, realistic load, and controlled measurement environments.
8. Design fixtures, teardowns, and CI diagnostics well enough that you never "fix flaky tests" by blindly inflating timeouts.

## 1. Three Distinct Questions Commonly Collapsed into One Assertion

| Question | Goal | Appropriate Evidence |
| --- | --- | --- |
| **Is the business logic right?** | Job finishes, order reaches right status, event processed | Assert states, DB rows, payloads, side effects |
| **Does the system stop waiting after a deadline?** | No infinite hangs; timeouts/fallbacks/recovery work | Finite deadline, proper error classification, resource release |
| **Does the system meet performance targets?** | Latency/throughput under defined load | Benchmarks/load tests, percentiles, warm-up, baseline, stable environment |

Example where an API returns `202 Accepted` and an async worker saves a file:

~~~java
// Anti-pattern: outcome is right, yet the threshold comes
// from an arbitrary laptop observation.
long start = System.nanoTime();
requestReport();
awaitReportStatus("SUCCEEDED");
long millis = TimeUnit.NANOSECONDS.toMillis(
    System.nanoTime() - start);

assertThat(millis).isLessThan(300);
~~~

If the actual requirement is "return `202` promptly and eventually succeed", the crucial assertions are HTTP status, metadata/outbox, and terminal state. If the operational requirement is "99% of jobs finish within 2 seconds at 100 RPS", a single-request integration test in CI **cannot** prove that percentile criterion.

**Principle:** Assert what the system **promises**, not the timing a writer happened to observe in a single run.

## 2. Why Are Integration Test Durations Noisy?

A Java test traversing an API, Spring, JDBC, PostgreSQL Testcontainers, and Kafka/WireMock absorbs many sources of variance:

| Noise Source | Symptom | Practical Control |
| --- | --- | --- |
| JVM class loading / JIT | First request is slower | Warm up before measuring performance |
| GC | Occasional pauses cross threshold | Size heap adequately; inspect GC logs when analyzing |
| CPU contention in CI | Scheduling delays | Avoid ms-level latency contracts on shared runners |
| Docker/container startup | Very slow first hit | Separate readiness/startup from operation timing |
| PostgreSQL checkpoint/vacuum/locks | Queries occasionally spike | Inspect locks/queries and isolate DB fixtures |
| Connection pool cold start | First borrow takes longer | Warm up; observe Hikari pool |
| DNS/TLS/HTTP keep-alive | Handshake latency varies | Distinguish cold vs. warm requests |
| Broker polling/rebalance | Events arrive after extra ticks | Poll by event ID/offset with a deadline |
| Executor/scheduler queues | Tasks wait for a worker | Use completion signals; measure queue depth if needed |
| Test parallelism | Fixture or thread contention | Per-test namespaces; limit parallel resource-heavy tests |
| VM/CPU quotas | Clock ticks on yet work stalls | Never hardcode laptop-derived thresholds |
| OS timer granularity | Timers do not wake on exact ticks | Never assert "exactly 100 ms" |
| Framework retries | Cumulative backoff delays | Check attempt counts + retry configuration |
| Logging/coverage/profiling | Tests run slower under coverage | Separate performance timing from coverage runs |

Tests fluctuate even on the exact same commit and code. Record **the environment and phase** of any measurement instead of raising timeouts until CI goes green.

### Illustrative Timeline

~~~mermaid
sequenceDiagram
    participant T as JUnit
    participant API as Spring API
    participant D as PostgreSQL
    participant Q as Executor
    participant C as CI scheduler
    T->>API: POST /reports
    API->>D: Commit READY job
    D-->>API: Committed
    API-->>T: 202 + jobId
    C-->>Q: CPU available / scheduling jitter
    Q->>D: Claim + process job
    D-->>Q: SUCCEEDED
    T->>D: Poll status with deadline
    D-->>T: SUCCEEDED
~~~

The span from `POST` to `SUCCEEDED` includes worker scheduling wait time **outside the test's control**. A total-duration assertion within a few milliseconds does not verify service correctness.

## 3. Define Clearly What "Measuring Time" Is Measuring

There are three kinds of time:

- **Wall-clock time**: calendar/real instants used for `created_at`, payment deadlines, UTC, and time zones. Use `Instant`/`Clock`.
- **Elapsed (monotonic) time**: duration elapsed inside the same process, used for test latency and deadlines. Java `System.nanoTime()` fits; never subtract two `Instant.now()` readings for benchmarking when the wall clock can jump.
- **Virtual/business time**: a test/app-controlled clock to verify TTLs, retry due times, and expirations; advances without real waiting. Does not by default control JDBC, Kafka, OS schedulers, or HTTP networks.

~~~mermaid
flowchart LR
    W["Instant / Clock UTC"] --> B["Business rules: due date, expiry"]
    M["System.nanoTime"] --> E["Elapsed latency / deadline in JVM"]
    V["Mutable Clock / virtual scheduler"] --> L["Deterministic retry, TTL, timer logic"]
    N["Real network + PostgreSQL + Kafka"] --> I["Use bounded real-time observation"]
~~~

### Measuring Elapsed Time with a Monotonic Clock

~~~java
long startedNanos = System.nanoTime();

runOperation();

long elapsedNanos = System.nanoTime() - startedNanos;
Duration elapsed = Duration.ofNanos(elapsedNanos);

// Record only as diagnostic in functional tests;
// do not turn a laptop median into a contract.
log.debug("operation_elapsed_ms={}", elapsed.toMillis());
~~~

`System.nanoTime()` has an arbitrary origin and must never be used as a timestamp or saved in a DB; only the **difference between two readings** of the same monotonic clock has meaning. Place measurement boundaries precisely around the operation under observation; do not include container startup when measuring a query.

### Use `Clock` Instead of Scattered `now()` Calls

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

final class ExpiryPolicy {
    private final Clock clock;

    ExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }

    Instant nextRetryAfter(Duration backoff) {
        return clock.instant().plus(backoff);
    }
}
~~~

With `Clock.fixed(...)`, testing expiration boundaries becomes a logical comparison without `Thread.sleep(1000)`. However, if SQL uses PostgreSQL `CURRENT_TIMESTAMP`, advancing `Clock` in Java **does not** advance the DB clock.

## 4. Common Anti-Patterns

| Anti-Pattern | Why Unreliable | Replacement |
| --- | --- | --- |
| `assert elapsed == 200 ms` | Schedulers/timers are imprecise | Assert business invariant or deadline |
| `assert elapsed < 250 ms` from laptop | CI shares CPU | Contract-based bounds or performance suite |
| `Thread.sleep(100)` then check DB | Worker may run after 100 ms | Awaitility + state keyed by correlation ID |
| `Thread.sleep(2000)` to "ensure event arrives" | Wastes time and still flakes under load | Poll Kafka/test observer with deadline |
| `assert message arrives between 90–110 ms` | Poll/broker scheduling jitter | Retry config/attempt order and eventual delivery |
| Using `Instant.now()` for elapsed time | Wall clock can be adjusted | `System.nanoTime()` |
| Asserting nanosecond-exact timestamps | Driver/DB precision differs | Normalize precision/timezone per contract |
| `assertTimeoutPreemptively` on test tx | Runs executable on a different thread | `assertTimeout`/bounded async deadline + cleanup |
| Testing retries with 5 real minutes | Slow CI; non-deterministic | Inject Clock/Sleeper or virtual scheduler |
| Raising timeout from 1s to 120s blindly | Masks regressions, slows suite | Analyze wait source; pick justified budget |
| Removing timeouts to stop flakes | Tests can hang forever | Finite deadline + diagnostics |
| Cleaning up before workers finish | Late writes pollute next test | Await quiescence, then clean up |
| Disabling all retries/schedulers in tests | Misses real behavior needing coverage | Test business path + wiring separately |

### Bad Example: `sleep` Does Not Establish a Sufficient Happens-Before Relation

~~~java
startAsyncJob();
Thread.sleep(100);
assertThat(repository.status(jobId))
    .isEqualTo("SUCCEEDED");
~~~

A sleep does not tell you whether the worker was submitted, ran, committed, or read the fixture accurately. Even sleeping 10 seconds fails uselessly if the job hit a lock or exhausted a pool.

## 5. Turning "Expected Time" into a Test Contract

Before writing assertions, document:

1. **Trigger condition:** after the API returns `202`, after DB commit, after event ACK, or after a scheduler tick?
2. **Success condition:** row `SUCCEEDED`, message consumed, object uploaded, or full response bytes received?
3. **Whose deadline:** client/partner timeout, workflow SLO, or test harness watchdog?
4. **Measurement target:** HTTP response time, time-to-terminal, retry due time, or producer-to-consumer lag?
5. **Permitted jitter:** executor scheduling, DB, network; is a dedicated measurement host available?
6. **Defects to catch:** wrong outcome, missed timeout, duplicate effects, excessive deadline, or hang after cancellation?
7. **Cleanup:** if the deadline expires while the worker is still running, who stops/awaits/reconciles and cleans up fixtures?

### A Useful Formula

- **Functional integration:** `eventually(condition, atMost = finite budget)` plus concrete outcome assertions.
- **Timeout behavior:** inject a fault exceeding the configured deadline; assert deadline error **and bounded return**, then verify recovery.
- **Performance/SLO:** collect many samples under controlled load with percentiles and statistical regression thresholds; never rely on a single test run.

Avoid slapping a blanket "20% buffer" onto every timeout. Budgets should derive from configured timeouts and the real test environment, leaving room for jitter **without** defeating liveness checks.

## 6. Waiting for Meaningful Conditions with Awaitility

Suppose a service creates a PostgreSQL job after returning `202`. The test waits for terminal job state rather than measuring exact elapsed time:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;

@Test
void reportEventuallyCompletes() {
    UUID jobId = submitReportAndReadJobId();

    await()
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            var row = jobs.findById(jobId).orElseThrow();
            assertThat(row.status()).isEqualTo("SUCCEEDED");
            assertThat(row.outputKey()).isNotBlank();
        });

    assertThat(storage.read(jobs.outputKey(jobId)))
        .isNotEmpty();
}
~~~

`submitReportAndReadJobId`, `jobs`, and `storage` are application/test fixture APIs. This is a pattern, not a complete class. In practice, assert bytes or checksums when exported files are business outputs rather than only "not empty".

**What this test proves:** this specific job reached a terminal state within the deadline and its output was persisted. It **does not prove** jobs always finish under 200 ms, nor does it prove P99 distribution from a single run.

### Poll Interval Is Not an SLA

`pollInterval(100 ms)` is the test's observation cadence, not production scheduler configuration or an upper bound on event delivery. When a condition turns true right after a poll, the next poll can be delayed by CI scheduling. Never assert "observed true after exactly 100 ms".

### Wait for the Right State, Not a Meaningless Time-Based Value

~~~java
// Better:
await().atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(jobs.status(jobId))
            .isIn("SUCCEEDED", "FAILED"));

// Then MUST assert the exact expected outcome:
assertThat(jobs.status(jobId)).isEqualTo("SUCCEEDED");
~~~

If the job quickly transitions to `FAILED`, waiting for terminal stops promptly and the final assertion surfaces the error; alternatively combine into `untilAsserted(status == SUCCEEDED)` for direct diagnostics. Never treat "any terminal state" as success.

## 7. Prefer Explicit Event Synchronization Over Polling When Possible

When the test controls a synchronization point, a `CountDownLatch`/`CompletableFuture` gives an exact signal that "the worker reached checkpoint":

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

final class WorkerCheckpoint {
    private final CountDownLatch committed =
        new CountDownLatch(1);

    void markCommitted() {
        committed.countDown();
    }

    boolean awaitCommitted() throws InterruptedException {
        return committed.await(10, TimeUnit.SECONDS);
    }
}
~~~

Test:

~~~java
WorkerCheckpoint checkpoint =
    checkpoints.installFor(jobId);

try {
    triggerDispatcherFor(jobId);

    assertThat(checkpoint.awaitCommitted()).isTrue();
    assertThat(jobs.status(jobId)).isEqualTo("SUCCEEDED");

} finally {
    checkpoints.remove(jobId);
}
~~~

**Crucial:** Call `markCommitted()` **only after the real transaction commits** if the test intends to prove DB visibility. If a callback runs inside `@Transactional` prior to commit, the latch fires while the test thread still reads stale state. Use Spring transaction synchronization `afterCommit`/outbox ACK, or query PostgreSQL on a separate transaction after the callback.

### A Latch Is Not a Production API Timeout

The test's 10-second cap prevents the suite from hanging; it does not replace configured HTTP client or job retry timeouts. Key latches by **job ID / test case**, never a shared singleton across parallel tests.

## 8. Never Use `Thread.sleep` to "Synchronize" Threads

`Thread.sleep` merely pauses the current thread for an approximate minimum interval; it **does not** guarantee:

- A worker has started.
- The database has committed.
- A Kafka consumer has processed the message.
- An HTTP server has received the request.
- A scheduler tick has fired.
- Every task in an executor has exited.
- Once sleep ends, a background worker can no longer write data.

Replace with the proper tool:

| What You Are Waiting For | Better Synchronization |
| --- | --- |
| HTTP server ready | Testcontainers/server readiness probe or health check |
| Worker started | `CountDownLatch` at worker entry |
| Job DB terminal | Awaitility polling committed rows |
| Kafka event consumed | Test consumer/listener probe keyed by correlation ID |
| Lock acquired | Barrier placed after SQL `SELECT FOR UPDATE` |
| HTTP request hit mock server | WireMock request journal verification / latch in handler |
| Scheduled tick ran | Dispatcher counter/event with bounded await |
| Test-owned executor finished | `shutdown` + `awaitTermination` |
| Remote side effect finished | Provider response/reconciliation with operation ID |
| No remaining queued work | Submission/completion probe with scheduler disabled |

Some tests genuinely need real-time waiting when verifying **the delay mechanism itself** (connect timeouts, retry timer wiring). Isolate those cases with clear deadlines and observable conditions; never make sleeps your default synchronization tool.

## 9. Positive and Negative Time Assertions

**Positive event:** "Event eventually occurs" — check via event/poll up to a finite deadline.  
**Negative event:** "Event must not occur before deadline X" — distinguish a logic invariant from temporary absence.

Example:

~~~java
// Positive: job eventually succeeds.
await().atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(jobStatus(id)).isEqualTo("SUCCEEDED"));
~~~

~~~java
// Avoid: asserting "no event" after exactly 50 ms.
// Scheduler may simply not have ticked yet, making this meaningless.
Thread.sleep(50);
assertThat(eventCount(id)).isZero();
~~~

If the business rule says "do not process before `nextRunAt`", a stronger approach is:

1. Inject a fixed `Clock` set before `nextRunAt`.
2. Invoke dispatcher `runDueOnce()` directly at that logical instant.
3. Assert no claim and no event occurred.
4. Advance `Clock` to the exact boundary, invoke the dispatcher again, and assert claim/event.
5. If the system uses a real scheduler, write a separate integration test for wiring/delay with a jitter-tolerant deadline.

This tests **the eligibility rule** rather than merely showing the worker hadn't gotten CPU time yet.

## 10. JUnit `assertTimeout` vs. `assertTimeoutPreemptively`

JUnit 5 provides two key mechanisms:

~~~java
import static org.junit.jupiter.api.Assertions.assertTimeout;
import static org.junit.jupiter.api.Assertions.assertTimeoutPreemptively;

assertTimeout(
    Duration.ofSeconds(5),
    () -> synchronousOperation());

assertTimeoutPreemptively(
    Duration.ofSeconds(5),
    () -> synchronousOperation());
~~~

| API | Mechanism | Risks and Implications |
| --- | --- | --- |
| `assertTimeout` | Runs executable **on current thread**, checks duration after return | Preserves `ThreadLocal`/Spring transaction context; **cannot interrupt** an infinite hang |
| `assertTimeoutPreemptively` | Runs executable on a **different** thread and stops waiting at timeout | Can break thread-bound transaction/security contexts; background task may keep running |
| Awaitility `atMost` | Polls condition until finite deadline | Does not actively cancel underlying workers |
| `Future.get(timeout)` | Blocks caller up to deadline | Does not automatically cancel submitted tasks |
| `@Timeout` | JUnit lifecycle timeout per configuration | Must understand threading mode and actual cleanup |
| HTTP/JDBC timeout | Enforced by client/driver/server | Must be configured at each layer |

### Why Is Preemptive Timeout Especially Dangerous with Spring TestContext?

Spring's test-managed `@Transactional` binds transaction state and rollback to the test thread. If `assertTimeoutPreemptively` runs service code on another thread, that code may **bypass the test transaction** and commit real rows despite the rollback annotation:

~~~java
// Anti-pattern inside a transactional integration test:
@Transactional
@Test
void dangerousPreemptiveTimeout() {
    assertTimeoutPreemptively(
        Duration.ofSeconds(1),
        () -> repository.save(new Entity(...)));
    // Save executes on another thread and may escape
    // the test thread's rollback.
}
~~~

As a result, data persists and pollutes the next test. Omit outer test transactions and use service/HTTP/driver timeouts when verifying commit boundaries; use `assertTimeout` only when the operation is guaranteed not to hang forever (or already enforces inner timeouts).

**Mandatory:** Whenever a test runs asynchronous work that can time out, implement owner-scoped shutdown, cancellation, and awaiting; never assume a timeout assertion stopped the worker or rolled back external resources.

## 11. How Should Deadlines Be Asserted?

Suppose an HTTP client has an 800 ms read timeout. In CI, never write:

~~~java
assertThat(elapsed.toMillis())
    .isBetween(790L, 810L);
~~~

JVM scheduling, socket timers, and error handling can yield 840–1050 ms even when timeout logic works accurately. Equally, do not assert only "under 60 seconds" when a user request deadline is 1 second.

Separate two layers of contracts:

1. **Client error semantics:** request raises the right timeout error type, executes fallback/retry properly, and creates no duplicate side effects.
2. **End-to-end boundedness:** request/worker completes within a **justified test watchdog**, such as a few seconds covering jitter plus cleanup, yet small enough to catch real hangs.

For truly strict business deadlines, write tests with **controlled clocks/faults** proving timeouts trigger once valid time expires, and run a separate performance/reliability gate in a trustworthy environment to measure real latency.

### A Rule for Choosing Thresholds

`testDeadline = configured component budgets + bounded scheduling slack + expected cleanup allowance`.

This is a **reasoning framework**, not a mechanical sum for every workflow: timeouts can run in parallel, retries carry backoff, and some deadlines cover the entire operation. Trace the actual critical path of the flow before setting a threshold.

## 12. Testing HTTP Timeouts with Controlled Faults

Suppose a Partner API can become slow or unresponsive. An integration test should verify:

- The request actually reached the mock partner, unless an open circuit breaker intentionally blocked it.
- The client applied the configured connect/read/overall timeouts.
- The application returns a normalized business error or executes retry/fallback per policy.
- HTTP response bodies and connections are released.
- A subsequent healthy request succeeds.
- No side effects from the timed-out attempt write after test cleanup.

### WireMock Example with Fixed Delay

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;

@Test
void slowPartnerIsBoundedAndAHealthyCallStillWorks() {
    partner.stubFor(get(urlEqualTo("/partners/slow"))
        .willReturn(aResponse()
            .withFixedDelay(2000)
            .withStatus(200)
            .withBody("{\"status\":\"OK\"}")));

    // restClient/adapter is configured with a request timeout
    // shorter than 2000ms per production/test profile.
    var result = service.checkPartner("slow");

    assertThat(result.kind())
        .isEqualTo(PartnerCheckKind.UNAVAILABLE);

    partner.verify(
        getRequestedFor(urlEqualTo("/partners/slow")));

    await().atMost(Duration.ofSeconds(5))
        .untilAsserted(() ->
            assertThat(httpPoolLeasedConnections())
                .isZero());

    partner.stubFor(get(urlEqualTo("/partners/healthy"))
        .willReturn(okJson("{\"status\":\"OK\"}")));

    assertThat(service.checkPartner("healthy").kind())
        .isEqualTo(PartnerCheckKind.OK);
}
~~~

`partner`, `service`, `PartnerCheckKind`, and `httpPoolLeasedConnections()` are fixture/adapter APIs you implement. With keep-alive enabled, **idle sockets staying open is normal**: the test checks *leased* connections, not total sockets equal to zero. If the service has a retry policy, `verify` the attempt count matching the policy instead of assuming a single request.

**Setting the deadline:** the 2-second mock delay guarantees the lower component timeout triggers; polling the pool for up to 5 seconds is a watchdog, not a 5-second production latency claim. Never assert "returned within 790–810 ms" for an 800 ms client timeout.

### Two Tests with Different Responsibilities

| Test | Condition | Assertion |
| --- | --- | --- |
| Timeout contract | Partner deliberately delayed beyond configured timeout | Error classification, no hang, recovery, cleanup |
| Performance benchmark | Normal partner under defined load | Percentile latency, throughput, resource budget |

If you must guarantee a **hard 1-second end-to-end upper bound** for a user-facing API, do not simply change a test threshold to 5 seconds. Use a dedicated latency testing environment and critical-path analysis while keeping functional integration tests focused on behavior and liveness.

## 13. Retries and Exponential Backoff: Test the Rules, Not OS Sleeps

A retry policy may specify:

- Attempt 1 immediately upon receiving the request.
- Attempt 2 after 200 ms nominal backoff.
- Attempt 3 after 400 ms nominal backoff.
- Jitter so concurrent clients do not retry in lockstep.
- Overall operation deadline of 3 seconds.
- Retry only transient errors safe to replay.

**Mistake:** measuring the gap between two HTTP requests and asserting exact 200/400 ms intervals. Requests can hit the server late due to thread scheduling, HTTP client queues, and network delays. Even when the backoff formula is exact, observed gaps will not match configuration cleanly.

### Separate Backoff Computation from the Real Scheduler

~~~java
import java.time.Duration;

final class RetryBackoffPolicy {
    Duration nominalDelay(int retryIndex) {
        if (retryIndex < 1) {
            throw new IllegalArgumentException(
                "retryIndex starts at 1");
        }
        long baseMillis = 200L;
        long exponent = 1L << Math.min(retryIndex - 1, 10);
        return Duration.ofMillis(
            Math.min(baseMillis * exponent, 5000L));
    }
}
~~~

This is a **pure** delay calculation policy. Test it instantaneously:

~~~java
@Test
void backoffValuesAreDeterministic() {
    var policy = new RetryBackoffPolicy();

    assertThat(policy.nominalDelay(1))
        .isEqualTo(Duration.ofMillis(200));
    assertThat(policy.nominalDelay(2))
        .isEqualTo(Duration.ofMillis(400));
    assertThat(policy.nominalDelay(3))
        .isEqualTo(Duration.ofMillis(800));
}
~~~

This is a **unit test** of the calculation, so exact assertions are completely appropriate. The mistake happens only when real-world scheduling/network timings are used as a proxy for **logical** backoff values.

### Backoff with Jitter

When jitter is added:

- Inject a deterministically seeded random source when unit-testing the function.
- Or assert delays fall within the **policy-defined range** alongside the right attempt count.
- Never assert a random draw must yield exact 237 ms when that is not a published rule.
- Even with a fixed seed, test jitter bounds and retry counts.
- In production retries, guard against retry storms with overall deadlines and idempotency.

### What Should the Integration Test Assert?

At the integration layer: WireMock/HTTP fake returns `503` twice then `200`; verify the service makes exactly 3 attempts (per policy) with identical payload/idempotency key, succeeds at the end, and closes response bodies from failed attempts. If the scheduler and retry orchestration themselves are under test, use an **injectable sleeper/scheduler** to advance virtual time for retry logic, paired with a wiring test using real timers and generous deadlines.

## 14. Mutable Clock for Business Time

`Clock.fixed` handles a single unchanging instant; many tests need to simulate "before due" and "due" using the same injected clock. A thread-safe `MutableClock`:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.concurrent.atomic.AtomicReference;

final class MutableClock extends Clock {
    private final AtomicReference<Instant> now;
    private final ZoneId zone;

    MutableClock(Instant initial) {
        this(new AtomicReference<>(initial),
            ZoneId.of("UTC"));
    }

    private MutableClock(
            AtomicReference<Instant> now, ZoneId zone) {
        this.now = now;
        this.zone = zone;
    }

    void advance(Duration duration) {
        now.updateAndGet(value -> value.plus(duration));
    }

    void set(Instant instant) {
        now.set(instant);
    }

    @Override
    public Instant instant() {
        return now.get();
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new MutableClock(now, newZone);
    }
}
~~~

`withZone` shares the same underlying `AtomicReference`: all Clock instances reflect the same UTC instant while presenting different zones. To isolate test clocks, instantiate fresh instances instead of sharing a global static mutable singleton.

### Testing Expiry Boundaries Without Sleeping

~~~java
@Test
void tokenExpiresExactlyAtExpiryInstant() {
    MutableClock clock = new MutableClock(
        Instant.parse("2026-01-01T00:00:00Z"));

    ExpiryPolicy policy = new ExpiryPolicy(clock);
    Instant expiry =
        Instant.parse("2026-01-01T00:05:00Z");

    assertThat(policy.isExpired(expiry)).isFalse();

    clock.advance(Duration.ofMinutes(5));
    assertThat(policy.isExpired(expiry)).isTrue();
}
~~~

Here **asserting the exact 5-minute boundary** is completely appropriate: it tests code-driven time logic rather than measuring scheduler latency. The test never waits 5 real minutes.

### Clock Cannot Replace Everything

- Hikari connection timeouts normally use monotonic runtime/driver clocks, not the business `MutableClock`.
- PostgreSQL `CURRENT_TIMESTAMP` is managed by the DB; if SQL computes due times via `NOW()`, a fake Java `Clock` does not control it.
- `@Scheduled` runs on Spring/JVM schedulers rather than automatically reading the business `Clock` injected into services.
- WireMock fixed delays still run in real time.
- Kafka consumer polls/rebalances still run on runtime/network timers.
- All external out-of-process services keep their own clocks.

## 15. Spring TestContext: Supplying `Clock` to the Application in Isolation

Provide a test clock via `@TestConfiguration` and `@Primary`:

~~~java
import java.time.Instant;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration
class TimeTestConfiguration {
    @Bean
    @Primary
    MutableClock testClock() {
        return new MutableClock(
            Instant.parse("2026-01-01T00:00:00Z"));
    }
}
~~~

In the test class:

~~~java
@SpringBootTest
@Import(TimeTestConfiguration.class)
class RetryDueIntegrationIT {

    @Autowired MutableClock clock;
    @Autowired JobDispatcher dispatcher;

    @BeforeEach
    void resetTime() {
        clock.set(Instant.parse(
            "2026-01-01T00:00:00Z"));
    }

    // Test asserts job eligibility and DB state.
}
~~~

`JobDispatcher` is the application service that must read the injected `Clock` for `now`. Include the corresponding JUnit/Spring imports; these short snippets illustrate the pattern rather than a full Java file.

**Spring context cache warning:** A `MutableClock` bean can outlive individual test methods/classes when the context is cached; if test A advances the clock without resetting, test B starts "tomorrow". Reset `clock.set(BASE)` in `@BeforeEach`, avoid parallel execution across tests sharing a mutable clock, or configure per-test contexts/clocks. Resetting the clock prematurely while a job is still running also gives that job inconsistent time; await quiescence before cleanup.

### Combining `Clock` with Committed PostgreSQL Fixtures

In a Spring integration test:

1. Seed `job.next_run_at` from `MutableClock.instant()` and commit the row.
2. Invoke the real dispatcher bean's public method.
3. Assert the job is not claimed before due time.
4. Advance the clock to the boundary.
5. Invoke the dispatcher again; await async worker terminal state with Awaitility.
6. Clean up after tasks finish; reset the clock.

Do not put `@Transactional` on the whole JUnit method if the dispatcher/worker runs on another thread, because the worker will not see uncommitted rows and the test may falsely time out.

## 16. `@Scheduled`: Testing Business Logic Differs from Testing Timer Wiring

A component:

~~~java
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(
    name = "app.jobs.scheduler.enabled",
    havingValue = "true",
    matchIfMissing = true)
class JobScheduledTrigger {
    private final JobDispatcher dispatcher;

    JobScheduledTrigger(JobDispatcher dispatcher) {
        this.dispatcher = dispatcher;
    }

    @Scheduled(
        fixedDelayString =
            "${app.jobs.scheduler.fixed-delay-ms:10000}")
    public void tick() {
        dispatcher.runDueOnce();
    }
}
~~~

For most integration tests, set:

~~~yaml
app:
  jobs:
    scheduler:
      enabled: false
~~~

Then invoke **the real dispatcher** directly to verify job claiming, transactions, workers, queues, and DB updates. That makes business behavior deterministic because you control each tick.

### A Separate Scheduler Wiring Test

When verifying that `@Scheduled` actually fires:

- Use a dedicated context with `enabled=true` and a reasonably short interval (e.g., 200–500 ms).
- Seed a committed job with a unique ID.
- Use Awaitility to wait for the worker to finish within a **deadline covering startup and thread scheduling**.
- Observe a counter/event recording ticks or DB output; do not assert the tick ran at exact 200 ms after startup.
- Ensure no stray ticks/workers touch fixtures after cleanup.
- If the context is intentionally dirtied, use `@DirtiesContext(classMode=AFTER_CLASS)` on that dedicated class while still cleaning up external resources.

**Never** disable the scheduler in every test and claim production timer wiring was verified. Equally, **never** leave the scheduler running automatically in every PR integration class where it races uncommitted fixtures and states.

### `fixedRate` and `fixedDelay` Are Not the Same

- `fixedRate` schedules periodically from invocation start times; when tasks overrun, overlap/queuing behavior depends on the scheduler and config.
- `fixedDelay` measures from the end of the previous run to the start of the next.
- Cron follows calendar/timezone rules (including DST behavior).
- Actual firing times can lag due to busy scheduler threads, resource contention, or process pauses.

Tests should verify **no job is processed twice** plus scheduler wiring, rather than demanding real intervals match config down to the millisecond.

## 17. `@Async`, Executors, and Waiting on `Future`

With `@Async`, the request thread may return before the worker commits:

~~~java
@Service
class ExportWorker {
    private final ExportProcessor processor;

    ExportWorker(ExportProcessor processor) {
        this.processor = processor;
    }

    @Async("exportExecutor")
    public CompletableFuture<Void> execute(
            UUID jobId) {

        processor.run(jobId);
        return CompletableFuture.completedFuture(null);
    }
}
~~~

`@EnableAsync` must be active and invocations must go through the Spring proxy (never `this.execute(...)`) to actually hop threads. `processor.run` is business logic that commits results/outbox per contract.

Integration test:

~~~java
CompletableFuture<Void> future =
    exportWorker.execute(jobId);

// Bounded wait for async method completion.
future.get(10, TimeUnit.SECONDS);

// Read committed DB state, not just Future completion.
await().atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(jobRepository.status(jobId))
            .isEqualTo("SUCCEEDED"));
~~~

Never assert `future.get(...)` takes exactly 250 ms. When `future.get(timeout)` times out, the worker **may still be running**. `CompletableFuture.cancel(true)` does not guarantee interrupting underlying work in every implementation; pair it with a worker completion probe, bounded cancellation/reconciliation, and owner-scoped teardown.

### Measuring Executor Queuing

If latency stems from queuing rather than business logic, instrument:

- Submission time and start time (monotonic).
- Execution duration.
- Completion time and exceptions.
- Queue depth and active workers.
- `jobId`/correlation ID.

That telemetry aids diagnosis, while functional integration tests should still assert **accurate job status and eventual completion**. Dedicated performance tests measure queue latency and throughput under defined load.

## 18. Reactor Virtual Time: Powerful Within Its Scope

For reactive timing logic controlled by Reactor schedulers, `StepVerifier.withVirtualTime` advances 5 minutes instantaneously:

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void reactorDelayUsesVirtualTime() {
    StepVerifier.withVirtualTime(
            () -> Mono.delay(Duration.ofMinutes(5))
                .map(ignored -> "DONE"))
        .expectSubscription()
        .expectNoEvent(Duration.ofMinutes(4))
        .thenAwait(Duration.ofMinutes(1))
        .expectNext("DONE")
        .verifyComplete();
}
~~~

**Why create the Publisher inside a supplier?** The virtual-time scheduler must be installed before reactive operators initialize and capture schedulers; if a `Mono`/timer was created ahead of time and bound to a real scheduler, virtual time may not control it as expected.

### Distinguish Virtual Time from Real Integration

Virtual time controls only operators using the substituted virtual scheduler (or an appropriately injected scheduler). It **does not** speed up PostgreSQL Testcontainers, Kafka brokers, TCP sockets, file I/O, or external REST calls. If a `Mono` wraps a blocking JDBC call, a virtual-time test neither makes it non-blocking nor finishes it immediately.

Split tests cleanly:

1. Reactive operator/time-policy tests with `StepVerifier` virtual time.
2. Integration tests using `WebClient` and real HTTP test servers with `Awaitility`/`StepVerifier` and finite real-time deadlines.
3. Performance tests under defined load when SLOs are required.

### Do Not Misuse `expectNoEvent`

In Reactor tests, subscription itself counts as a signal; call `expectSubscription()` before `expectNoEvent(...)`. Calling `expectNoEvent(Duration...)` right at the start fails on the subscription signal rather than a timer bug.

## 19. Database Time: Precision, Transaction Timestamps, and Time Zones

PostgreSQL has distinct concepts:

- `CURRENT_TIMESTAMP`/`transaction_timestamp()`: typically fixed for the duration of a transaction.
- `statement_timestamp()`: start time of the current statement.
- `clock_timestamp()`: real wall-clock at invocation, advancing within a transaction.
- `TIMESTAMPTZ`: stores an absolute point in time, rendered in the session timezone.
- PostgreSQL typically has microsecond timestamp resolution, whereas Java `Instant` carries nanoseconds.

Tests must never assume:

~~~java
assertThat(entity.getCreatedAt())
    .isEqualTo(Instant.now());
~~~

Two `now()` calls happen at different instants; drivers, JDBC conversions, DB precision, and time zones can also alter equality.

### Approaches by Timestamp Source

| Timestamp Source | Appropriate Test |
| --- | --- |
| Java injected `Clock` | Exact match against `clock.instant()` if mapping does not round |
| PostgreSQL `DEFAULT now()` | Assert within bounded transaction window; normalize precision |
| Business `created_at` must be UTC | Use `Instant`, test zone conversions |
| `expires_at` from duration | With fixed `Clock`: assert exact business boundary |
| DB-commit audit timestamp | Observe from separate transaction; verify ordering/monotonicity |
| "No earlier than timestamp" | Assert ordering invariant, never "exact 10 ms apart" |

Example for DB default timestamps, bracketing before/after with a reliable system clock (absent leap jumps) and justified measurement slack:

~~~java
Instant before = Instant.now();
insertRowWithDatabaseDefaultTimestamp();
Instant after = Instant.now();

Instant saved = loadCreatedAtFromPostgres();

assertThat(saved)
    .isAfterOrEqualTo(before.minusMillis(100))
    .isBeforeOrEqualTo(after.plusMillis(100));
~~~

**This is only an illustrative assertion when clocks are trustworthy**, not a universal recipe for distributed clocks. If the DB clock skews relative to the JVM, this range can fail even when the DB works fine; in that case, enforce a clock-sync contract or query PostgreSQL's own time source within the workflow to bracket bounds.

### Normalize Precision When Contracts Require Exact Matches

When persisting an `Instant` to a microsecond-resolution column, tests may call `truncatedTo(ChronoUnit.MICROS)` **only if** the app's ORM/driver/DB mapping demonstrably truncates identically. If the DB rounds instead of truncating on edge cases, test the actual rounding logic rather than loosening assertions arbitrarily.

## 20. Time Zones and DST: Right Point in Time Differs from Fixed Duration

A job running "daily at 09:00 local time" is a calendar rule, not "every 24 hours" in every timezone. Across daylight saving transitions, the span between two local 09:00 instants can be 23 or 25 hours depending on zone.

~~~java
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZoneId zone = ZoneId.of("Europe/Berlin");

ZonedDateTime first = ZonedDateTime.of(
    LocalDate.of(2026, 3, 28),
    LocalTime.of(9, 0),
    zone);

ZonedDateTime second = ZonedDateTime.of(
    LocalDate.of(2026, 3, 29),
    LocalTime.of(9, 0),
    zone);

assertThat(Duration.between(first, second))
    .isEqualTo(Duration.ofHours(23));
~~~

This is a **valid exact-duration assertion** because it verifies deterministic calendar/DST rules between two fixed instants rather than measuring network runtime. Likewise, cron timezone tests must use explicit `ZoneId` values and dates across DST gaps/overlaps without depending on the CI runner's timezone.

### Pragmatic Rules

- Store absolute timestamps as `Instant`/UTC in DBs and event payloads where appropriate.
- Apply explicit `ZoneId` values for local-time rules.
- Never use timezone-less `LocalDateTime` to represent global instants.
- Test DST, leap days, and month-ends using `Clock` and controlled calculations.
- When asserting event timestamps, check source, precision, and zone normalization per contract.

## 21. Kafka and Messaging: Never Assert "Message Arrives in Exactly 150 ms"

Once a producer sends an event to Kafka, immediate consumer processing is not guaranteed; delivery depends on batching, polling, partition assignment/rebalancing, broker scheduling, listener threads, and retries.

~~~mermaid
sequenceDiagram
    participant T as Test
    participant S as Service
    participant DB as PostgreSQL
    participant K as Kafka
    participant C as Consumer
    T->>S: Trigger domain operation
    S->>DB: Write aggregate + outbox
    DB-->>S: COMMIT
    S-->>T: 202 / 201
    S->>K: Publish after commit
    K-->>C: Deliver when polled/assigned
    C->>DB: Consumer transaction/update
    T->>DB: Await expected projection by event ID
    DB-->>T: Projection updated
~~~

### Right Way to Test Eventual Delivery

~~~java
@Test
void publishedEventEventuallyUpdatesProjection() {
    UUID operationId = submitOrderAndCommit();

    await().atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(150))
        .untilAsserted(() -> {
            var projection =
                projectionRepository.findByOperationId(operationId);

            assertThat(projection).isPresent();
            assertThat(projection.get().status())
                .isEqualTo("CONFIRMED");
        });

    assertThat(outboxRepository.countFor(operationId))
        .isEqualTo(1);
}
~~~

`submitOrderAndCommit`, `projectionRepository`, and `outboxRepository` are test fixture/service APIs. Never assert in a functional test that the consumer "must commit within 200 ms" when no such SLA exists.

### Testing Message Absence Requires Strong Conditions

Not seeing a message within 100 ms **does not prove it will never arrive**. To assert "never publish on DB rollback", verify no outbox row exists after rollback and observe Kafka over a bounded window only once the producer is guaranteed quiescent. For scheduled messages/retries, use a fake clock/timer if supported and assert ineligibility before due time.

### Consumer Observers and Isolation

If a test listener shares **the same consumer group** as the application consumer, they can compete for partitions, causing the test to miss events even though the app consumed fine. Use dedicated group IDs, explicit offset policies, and correlation IDs/test namespaces; never "wait longer" to hide a group configuration bug.

## 22. Testcontainers Startup/Readiness Is Not Business Latency

A PostgreSQL/Kafka/Redis Testcontainer can start slowly on a cold image pull, busy Docker daemon, or CPU-starved CI runner. Startup time must never be lumped into business endpoint latency measurements.

~~~mermaid
flowchart LR
    A["Pull image/start container"] --> B["Wait readiness"]
    B --> C["Spring context & Flyway migrations"]
    C --> D["Warm-up HTTP/DB clients"]
    D --> E["Seed committed fixture"]
    E --> F["Start operation measurement"]
    F --> G["Observe outcome / deadline"]
~~~

### Container Readiness Example

~~~java
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class JobIntegrationIT {
    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
}
~~~

`PostgreSQLContainer` integrates startup/readiness checks per the Testcontainers module; when execution reaches `@Test`, the container has completed its extension lifecycle readiness. Never run `Thread.sleep(2000)` assuming the DB is ready. If startup truly fails, inspect Docker/container logs rather than inflating business endpoint timeouts.

### Separate Three Deadlines

1. **Container startup timeout**: depends on image and service readiness.
2. **Spring context initialization timeout**: Flyway, bean creation, client init, health checks.
3. **Application operation deadline**: measured from request/event trigger to business outcome.

These deadlines carry distinct responsibilities and must not be merged into "test class finishes under 5 seconds".

## 23. Cold Start, Warm Start, and Spring Context Caching

In Spring TestContext, `ApplicationContext` instances are cached across test classes with matching configurations. Consequently:

- The first test pays context creation, connection-pool initialization, and JIT costs.
- Later tests reuse the cached context and run faster.
- `@DirtiesContext` forces fresh context creation, shifting timings and raising overhead.
- Contexts differing in properties, profiles, or mock beans trigger cache misses.
- Heavy test parallelism creates CPU/DB contention, shifting elapsed durations.
- JUnit test ordering can make whichever job runs first slower than subsequent ones.

**Never** take the warm-cache runtime of an isolated test class as a cold-startup latency guarantee, and never force every test method under 250 ms across differing context lifecycles.

### Organizing the Suite

- Unit tests: verify time/expiry/backoff calculations; ultra-fast and exact.
- Integration tests: real Testcontainers + Spring; assert outcomes and bounded deadlines.
- Wiring tests: verify scheduler/@Async/context wiring separately with bounded waits.
- Performance tests: fixed environment/lifecycle, controlled warm-up, metrics, and percentiles.

If the goal is optimizing CI build speed rather than API SLOs, measure **total suite duration**, startup vs. execution breakdown, and resource utilization—never turn every functional assertion into a stopwatch.

## 24. Failing on Real Time Bugs: Control Faults, Do Not Rely on Luck

A timeout integration test is untrustworthy if the partner stub is merely "occasionally slow". Inject explicit fault conditions:

- HTTP response delay **exceeding** the configured read timeout.
- Database statement executing `pg_sleep` longer than `statement_timeout`.
- Job retries claimed only once the injected `Clock` reaches `next_run_at`.
- Kafka consumer deliberately held at a checkpoint with a bounded wait, then released.
- Executor queue saturation created by latches holding workers, then released.
- Expiry logic tested with fixed/advanced `Clock` rather than multi-minute `Thread.sleep`.

### SQL Timeout on Real PostgreSQL

~~~sql
-- Run on a dedicated connection inside a transaction;
-- statement_timeout set well below pg_sleep duration.
BEGIN;
SET LOCAL statement_timeout = '250ms';
SELECT pg_sleep(2);
-- PostgreSQL raises SQLSTATE 57014;
-- transaction must roll back before reuse.
ROLLBACK;
~~~

**In Java tests:** Once PostgreSQL cancels a statement inside a transaction, the connection enters an aborted state until rolled back. Use `try`/`finally` or a transaction manager to roll back and release; verify a subsequent query succeeds rather than asserting `SQLSTATE` alone.

**Never** assert "exception arrives at `250 ms ± 10 ms`". Assert error type, rollback/release, and bounded completion. If real SQL response SLAs need evaluation, measure them separately under proper load and environment controls.

### Fault Injection Must Prove It Fired

A WireMock timeout stub behind an already-open circuit breaker tricks the test into thinking it exercised HTTP timeouts. Use the request journal/verification to prove **a request was actually sent**; for databases, use query/correlation telemetry or a latch placed past connection acquisition. Ensure you test the exact branch claimed rather than any arbitrary 503.

## 25. Bounded Polling: Tests Still Have Timeouts Without Asserting Absolute Latency

A reliable pattern:

~~~java
await()
    .atMost(Duration.ofSeconds(10))
    .pollDelay(Duration.ZERO)
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        assertThat(jobRepository.getStatus(jobId))
            .isEqualTo("SUCCEEDED");
        assertThat(outputRepository.countByJobId(jobId))
            .isEqualTo(1);
    });
~~~

Choose parameters deliberately:

- `atMost` must be finite: generous enough for CI/container scheduling, tight enough to catch real hangs.
- `pollInterval` governs query cost and detection lag; it **does not** speed up the job itself.
- `pollDelay` can usually be zero when completion may happen quickly, while avoiding polling so tightly that the DB chokes.
- `untilAsserted` retries assertions until passing or hitting the deadline; timeouts should display the last state and correlation ID.
- For non-retryable errors (schema/permission bugs), fail fast instead of polling pointlessly.
- For reversible intermediate states, enforce transaction/terminal-state invariants rather than catching a fleeting good value.

### Never Let Polling Mask Transaction Bugs

If a worker marks `SUCCEEDED` **before external effects finish** or before DB commit, polling can observe premature "success". State machines must record `SUCCEEDED` only after real outcomes and commits; tests should query from a separate (committed) transaction and inspect outputs/external effects.

### Awaitility Can Observe Sustained States

When a state must remain unchanged for a real duration, Awaitility offers `during(Duration)`. Still, holding true for 300 ms **does not prove it stays true forever**. For "never publish before expiry", fake-clock/eligibility tests are stronger than wall-clock negative polling.

## 26. Full Integration Test Example: Committed DB Row + Mutable Clock

An example combining the core pieces into one design.

**Application contract:** `retry_jobs` has `job_id UUID`, `next_run_at TIMESTAMPTZ`, and `status`; the dispatcher reads committed rows and uses an injected `Clock` to select due jobs. Real workers run on an executor and update `SUCCEEDED` in PostgreSQL.

Sample migration:

~~~sql
CREATE TABLE retry_jobs (
    job_id UUID PRIMARY KEY,
    status VARCHAR(20) NOT NULL
        CHECK (status IN (
            'READY', 'RUNNING', 'SUCCEEDED', 'FAILED')),
    next_run_at TIMESTAMPTZ NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_retry_jobs_due
    ON retry_jobs(next_run_at, job_id)
    WHERE status = 'READY';
~~~

Repository using the application's injected `Clock` (partially simplified to stay focused):

~~~java
import java.sql.Timestamp;
import java.time.Clock;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class RetryJobDueRepository {
    private final JdbcTemplate jdbc;
    private final Clock clock;

    RetryJobDueRepository(JdbcTemplate jdbc, Clock clock) {
        this.jdbc = jdbc;
        this.clock = clock;
    }

    boolean isDue(UUID id) {
        Boolean due = jdbc.queryForObject(
            """
            SELECT status = 'READY'
               AND next_run_at <= ?
            FROM retry_jobs
            WHERE job_id = ?
            """,
            Boolean.class,
            Timestamp.from(clock.instant()), id);

        return Boolean.TRUE.equals(due);
    }
}
~~~

This snippet **checks eligibility only**—it does not claim atomically or prevent double-processing. Production dispatchers need `SELECT ... FOR UPDATE SKIP LOCKED`/CAS and proper transactions; concurrency requires dedicated tests. The point here is showing the business `Clock` controlling the `TIMESTAMPTZ` comparison instead of relying on database `NOW()`.

Integration test:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.TestPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
@Import(TimeTestConfiguration.class)
@TestPropertySource(properties = {
    "app.jobs.scheduler.enabled=false"
})
class RetryDueClockIT {
    private static final Instant BASE =
        Instant.parse("2026-01-01T00:00:00Z");

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired JdbcTemplate jdbc;
    @Autowired MutableClock clock;
    @Autowired RetryJobDueRepository dueRepository;

    @BeforeEach
    void resetClock() {
        clock.set(BASE);
    }

    @Test
    void dueAtBoundaryWithoutRealTimeSleep() {
        UUID id = UUID.randomUUID();
        Instant dueAt = BASE.plus(Duration.ofMinutes(5));

        try {
            // JdbcTemplate call commits automatically outside
            // an outer Spring test-managed transaction.
            jdbc.update(
                """
                INSERT INTO retry_jobs(
                    job_id, status, next_run_at, updated_at)
                VALUES (?, 'READY', ?, ?)
                """,
                id,
                Timestamp.from(dueAt),
                Timestamp.from(BASE));

            assertThat(dueRepository.isDue(id)).isFalse();

            clock.advance(Duration.ofMinutes(5));

            assertThat(dueRepository.isDue(id)).isTrue();

        } finally {
            // Delete only the test-owned row, with no async
            // worker actively touching the fixture.
            jdbc.update(
                "DELETE FROM retry_jobs WHERE job_id = ?", id);
        }
    }
}
~~~

**Value of this test:** compares real `next_run_at` in PostgreSQL against the application's `Clock` at the 5-minute boundary **without waiting 5 real minutes**. Because the sample runs no scheduler, it does not prove `@Scheduled` ticks; scheduler wiring belongs in a separate class. To test the dispatcher/worker end to end, invoke the real dispatcher and await `SUCCEEDED` with Awaitility after commit, without trapping rows inside an uncommitted test transaction.

### Why Clean Up Only One Row?

This example launches no async tasks. When a real dispatcher/worker runs, teardown must **block new attempts, await quiescence, and only then delete**; never blindly copy immediate-delete teardown into async tests.

## 27. Deadline Budgets: Calculating the Request's Critical Path

Suppose an HTTP request allows up to three attempts against a partner:

| Component | Assumed Configuration |
| --- | --- |
| Connect + read timeout per attempt | Up to 600 ms |
| Backoff before attempt 2 | 200 ms |
| Backoff before attempt 3 | 400 ms |
| Deserialization/DB work | Separate budget |
| Overall business deadline | 2,000 ms |

If all three attempts consume their full 600 ms, adding two backoffs already totals 2,400 ms **before counting DB/serialization**. A 2,000 ms business deadline must **cap or skip** attempts that exceed remaining budget. Do not assert that each attempt ran for exactly 600 ms and call it done.

A solid budget test:

1. Injects a deadline/remaining-budget abstraction or controllable `Clock`/scheduler when supported.
2. Verifies no new attempt starts when remaining budget is insufficient—no sleeping/backing off only to launch a final attempt past deadline.
3. Verifies the request stops waiting within finite bounds when downstream stalls.
4. Verifies attempt counts, idempotency keys, returned errors, and cleanup.
5. Uses real elapsed time strictly as a sanity/liveness guard, not as sole proof of the policy.

### Deadline Propagation

When an API accepts a client deadline, it can propagate **remaining time** down to HTTP clients, DB query timeouts, or workers; not every dependency honors a shared deadline. Tests should verify timeouts stay within budget at each layer and that cancellations/state transitions follow contract, not just run a single outer stopwatch.

### Timeouts in Async Chains

A request may return `202` in 50 ms while the background job runs for 15 seconds. Those are two different deadlines. `POST` tests verify the response/metadata and API contract; worker tests use job-specific completion deadlines; performance suites measure time-to-terminal separately.

## 28. Distinguishing Timing Correctness from Performance Regressions

Not every timing assertion is bad. The issue is **arbitrary thresholds** or **measuring in an environment unable to support the claim**.

| Assertion Type | Recommended? | Why |
| --- | --- | --- |
| Token expires right when `Clock` hits expiry | **Yes** | Deterministic logic invariant |
| Backoff policy returns 200/400/800 ms | **Yes** | Pure configuration/calculation test |
| UTC timestamp keeps instant across DB | **Yes**, with needed normalization | Data contract |
| Daily 09:00 cron across DST stays on schedule | **Yes** | Deterministic calendar rule |
| HTTP client does not hang when remote stalls | **Yes** | Resilience/liveness contract |
| `202` returns under 300 ms on shared CI | Usually **no** | Environment noise, no load model |
| Kafka consumer always processes in 100 ms | Usually **no** | Poll/assignment/network jitter |
| P99 under 200 ms at 100 RPS | **Yes, test**, via performance suite | Many samples, controlled environment and load |
| Testcontainers boots in under 2 seconds | Usually **no** | Cold images, Docker/CI variance |
| No event within 50 ms | **Insufficient** | Absence so far does not prove never emitted |
| Service times out in exact 800±5 ms | Usually **no** | OS timer and transport jitter |
| Timeout error + pool recovered + bounded wait | **Yes** | Verifies full behavior |

### SLOs Require Statistical Rigor

A service may set an SLO of "P99 under 200 ms at 100 RPS". Verifying it requires:

- Controlled CPU, memory, network, and dependencies.
- Warmed-up JIT, caches, and connection pools.
- Realistic request mixes, payload sizes, and concurrency.
- Enough samples for meaningful percentiles, confidence intervals, and run-to-run variance.
- Separating or excluding container startup and load-generator overhead.
- Agreed baselines and regression thresholds.
- Telemetry for GC, DB waits/locks, pool saturation, and downstream behavior.
- Server-side or client-side metrics aligned with the SLO boundary.

Running **one** request on a shared CI runner does not produce a P99. Conversely, if a real SLO is violated, "relaxing the functional test deadline" is no substitute for investigating a performance regression.

## 29. When "Did Not Happen" Is What Needs Testing

Negative assertions are harder than positive ones because seeing nothing in a short window does not prove nothing happened.

### Proving No Early Retries

Instead of sleeping:

~~~java
// READY/RETRY row has next_run_at = BASE + 5min.
assertThat(dispatcher.runDueOnce()).isZero();
assertThat(outbox.countFor(jobId)).isZero();

clock.advance(Duration.ofMinutes(5));

assertThat(dispatcher.runDueOnce()).isEqualTo(1);
await().atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(jobs.status(jobId))
            .isEqualTo("SUCCEEDED"));
~~~

By **invoking the dispatcher manually before and after the boundary**, the test proves the eligibility rule. If the policy is "never emit events on DB rollback", assert no outbox row exists at the transaction boundary and that listeners have no alternate emission path; a quiet `poll(Duration.ofMillis(50))` proves nothing.

### When Negative Tests Must Use Real Timers

Sometimes an app must "never send reminders before 09:00". You can:

1. Test the rule with `Clock.fixed` and exact boundaries at unit/service integration level.
2. Test scheduler wiring separately to confirm timers register/tick properly.
3. In staging, use controllable clocks/time sources when supported, observing by correlation ID.
4. When only real-time observation is possible, state the observation window and conclusion limits explicitly—never claim perpetual proof.

## 30. Time Is Part of Fixtures and Test Isolation

Tests using mutable clocks, delay gates, retry timers, or crons can pollute each other unless cleaned up.

| Fixture / Resource | Sharing Failure | Cleanup |
| --- | --- | --- |
| `MutableClock` singleton | Test B sees time shifted by A | Reset after worker A is quiescent |
| `ScheduledFuture` | Old timer ticks into next test | Cancel by owner and await in-flight |
| `@Async` worker | Late DB write after test ends | Await future/job terminal + probe |
| Kafka consumer group | Old events / unclear offsets | Per-test event ID / group namespace |
| WireMock fixed delay | Stale stub blocks new test request | Reset per class/test after in-flight |
| Hikari pool | Held active by unclosed test tx | Omit outer tx; bounded quiescence |
| PostgreSQL `NOW()` vs. fake Clock | Skewed due times | One explicitly chosen time source |
| Global virtual scheduler | Other tests' timers affected | Scope/restore scheduler per library lifecycle |
| HTTP client timeout config | Prior test mutated singleton bean | Test-owned config/context |
| Container startup/caching | First test slow, next fast | Separate readiness from latency |
| Retry fault gate | Test A fault fires on operation B | Keyed per operation ID, removed in `finally` |
| Parallel CI runs | Colliding keys/rows/event IDs | Unique namespaces, workload isolation |

A test stopping on timeout does not guarantee the underlying worker stopped. With `Future.get(timeout)`, handle cancellation/awaiting/reconciliation. For cached `@Scheduled` Spring beans, never shut down a shared executor in `@AfterEach`; disable ticks via test properties or use isolated contexts with proper lifecycles.

### Minimal Teardown Rule

~~~mermaid
flowchart TD
    A["Test result observed / deadline reached"] --> B["Prevent new work for fixture"]
    B --> C["Release delay gates / test latches"]
    C --> D["Await futures and consumer attempts"]
    D --> E{"Quiescent?"}
    E -->|No| F["Fail + diagnostics, avoid blind delete"]
    E -->|Yes| G["Cleanup DB/outbox/external resources by ID"]
    G --> H["Reset clock, mocks, probes"]
    H --> I["Leave Spring-managed pools to context lifecycle"]
~~~

Never delete job rows while a worker may still write after the deadline. If cleanup times out, fail the test and capture diagnostics; never "fix flakes" by unconditionally ignoring cleanup errors.

## 31. Diagnosing Flaky Timing Tests: Gather Evidence Before Adjusting Thresholds

When a timing test fails, capture:

- Test case/operation ID, run ID, code revision.
- Actual deadline/timeout configs and attempt counts.
- Trigger, commit, and terminal timestamps (keeping wall-clock separate from monotonic durations).
- Java executor active/queue metrics, worker completion, and retry state.
- PostgreSQL query/lock waits, `pg_stat_activity`, Hikari active/awaiting connections.
- Kafka consumer group, lag, and partition assignment if applicable.
- HTTP client leased/idle counts, WireMock request journal, injected delays.
- Container readiness time, Spring context startup, and first-request warm-up.
- CPU/GC clues if measuring performance latency.
- Awaitility poll interval, timeout, and final exception.
- Fixture cleanup status, late writes, and rerun outcomes.

### Root-Cause Matrix

| Symptom | Questions Before Raising Thresholds |
| --- | --- |
| Passes locally, fails in CI | Is the runner CPU-throttled or pulling a cold container? |
| Fails only on first run after startup | Were context/pool/JIT warm-ups counted inside operation timing? |
| Awaitility times out, DB still `READY` | Is scheduler disabled, fixture uncommitted, or wrong clock used? |
| Awaitility times out, DB says `FAILED` | Business failure, not jitter |
| Kafka event arrives late | Group assignment, poll interval, or consumer backlog? |
| Unexpected early timeout | Open circuit breaker or client canceling ahead of remote? |
| Test never finishes | Unbounded `Future`, network call, or DB query? |
| Fails on rerun | Leftover timers, fault gates, or dirty clock from prior test? |
| `SUCCEEDED` observed yet output missing | State persisted before side effect or commit? |
| High Hikari active count during poll | Test-managed transaction or background connection borrower? |

**Fix the real cause:** If a test waits on the wrong event, fix the wait condition; if SQL ignores the injected clock, fix time ownership; if a race exists, add a barrier; if a real SLO broke, optimize the app; adjust deadlines only with **evidence** that the old budget failed to cover legitimate jitter.

## 32. Time and Determinism Test Matrix

| Scenario | Deterministic Verification | Avoid |
| --- | --- | --- |
| Exact TTL/expiry boundary | `Clock.fixed` / `MutableClock` | Sleeping until expiry |
| Retry backoff arithmetic | Pure policy unit test | Measuring gaps between HTTP packets |
| Retry with jitter | Seeded RNG / range assertion | Asserting one fixed random number |
| Job due time | Inject `Clock` + manual dispatcher | Sleeping 5 minutes |
| `@Scheduled` wiring | Dedicated context + bounded await | Asserting exact millisecond tick timing |
| `@Async` completion | `Future` + committed DB state | Asserting duration `< 300 ms` |
| HTTP read timeout | Fault delay `>` configured limit | Asserting `800±5 ms` |
| Post-timeout HTTP cleanup | Leased pool metrics + healthy follow-up | Asserting HTTP 503 alone |
| DB statement timeout | PostgreSQL Testcontainers + rollback | Sleeping and reading `Instant.now` |
| DB timestamp precision | Normalize to schema/driver precision | Exact nanoseconds |
| DST daily schedule | `ZonedDateTime` + explicit `ZoneId` | Assuming "every day = 24 hours" |
| Kafka eventual delivery | Per-ID projection + Awaitility | `sleep(500)` |
| Kafka non-delivery on rollback | Outbox boundary + quiescent producer | Checking empty within 50 ms |
| Reactor delay | `StepVerifier.withVirtualTime` | Waiting 5 real minutes |
| Timer without virtual clock support | Real wiring smoke test | Assuming business Clock controls all timers |
| Testcontainers readiness | Built-in wait strategy/health check | Arbitrary sleeps |
| Context cold start | Measure startup separately | Mixing into API latency |
| Performance SLO | Load test + P95/P99 in controlled env | Single-request assertion on shared runner |
| Repeated CI runs | Namespaces, reset clocks/gates, await work | Unbounded timeouts |
| Canceled worker | Bounded completion/reconciliation | Assuming `cancel=true` stopped work |

## 33. Practice Exercise

**Context:** A Spring Boot Order & Notification Service persists orders in PostgreSQL, writes an outbox, emits Kafka events, and runs scheduled retries; an API calls an HTTP partner with a read timeout. CI tests are flaking because they assert every operation completes under 250 ms.

Tasks:

1. Classify existing assertions into business correctness, timeout contracts, and performance/SLO; document why each time threshold exists.
2. Replace "under 250 ms" assertions on async workflows with HTTP status assertions + Awaitility over committed DB state with a finite deadline.
3. Set up PostgreSQL Testcontainers and rows with unique operation IDs; seed via committed transactions.
4. Configure a mutable `Clock` in Spring test context, resetting in `@BeforeEach` after prior workers are quiescent.
5. Write retry due-time tests before and at boundary by invoking the dispatcher manually without `Thread.sleep`.
6. Write unit tests asserting exact 200/400/800 ms values for `RetryBackoffPolicy`; add seeded/bounded jitter tests.
7. Use WireMock to simulate slow HTTP responses and connection resets; assert timeouts/fallbacks/recovery instead of `800±5 ms`.
8. Check Hikari/HTTP pools after timeout to ensure connections are released and subsequent requests succeed.
9. Write a separate scheduler wiring test with `enabled=true`, using Awaitility, context isolation, and owner-scoped cleanup.
10. Use Kafka Testcontainers and per-event correlation IDs to await consumer projections; never poll in the app's consumer group.
11. Write Reactor `StepVerifier.withVirtualTime` tests for pure delay operators while keeping HTTP/Kafka integration on real-time bounds.
12. Add timestamp tests with PostgreSQL `TIMESTAMPTZ` and Java `Instant`; explain microsecond precision and UTC.
13. Write calendar tests across DST with explicit `ZoneId` instead of relying on CI's local timezone.
14. Write a test with an intentionally failing assertion while a worker is held by a latch; prove `finally` releases the latch and the worker stops before cleanup.
15. Run the suite twice in different orders and on a CPU-contended runner; replace "raise timeout" with diagnostic evidence on any failure.
16. If a latency SLO exists, design a separate performance suite with warm-up, fixed load, sufficient samples, and P99 thresholds rather than a single integration request.
17. Write a short report: condition awaited, clock source, deadline, jitter sources, completion signal, cleanup strategy, and threshold rationale.

**Completion Criteria:** Tests never infer correctness from an arbitrary short real-time window; business time advances logically; async states show committed/terminal evidence; timeout faults enforce bounded waits; pools and workers are cleaned up; and genuine performance requirements live in an appropriate suite.

## 34. Pre-Review Checklist

| Question | Expected Evidence |
| --- | --- |
| Are business time, elapsed time, and performance latency separated? | Clear test purpose |
| Do assertions derive from contracts rather than a single measurement? | Requirement/decision link |
| Are exact millisecond elapsed assertions avoided on shared CI runners? | No accidental stopwatch assertions |
| Is `System.nanoTime()` used when measuring elapsed time? | Proper monotonic source |
| Is an injected `Clock` used for expiry/retry? | Deterministic boundaries |
| Is business `Clock` kept distinct from PostgreSQL `NOW()`? | Clear time-source design |
| Are mutable clocks reset and isolated? | No stale time across tests |
| Is `Thread.sleep` avoided as synchronization? | Event/condition waits |
| Does Awaitility check real committed state? | Status/output assertions |
| Does polling have a bounded deadline? | Finite `atMost` |
| Is it clear that poll interval is not an SLA? | Explicit test timing semantics |
| Are negative pre-expiry cases verified by logic? | Eligibility before/after boundary |
| Is `assertTimeoutPreemptively` avoided inside test transactions? | Thread-bound context preserved |
| Do `Future` timeouts clean up underlying tasks? | Await quiescence |
| Do HTTP timeout tests inject faults exceeding configured timeout? | WireMock request evidence |
| Do HTTP pools/streams release after errors? | Leased metrics + next healthy call |
| Do retry tests avoid asserting real packet intervals? | Attempt counts + backoff policy |
| Do retries enforce total deadlines and idempotency? | Bounded attempts/effects |
| Do scheduler business tests use manual triggers? | Property `enabled=false` |
| Is there a separate scheduler wiring test? | Enabled context + bounded await |
| Do `@Async` tests verify DB/worker terminal state? | `Future` + committed state |
| Is Reactor virtual time used only where applicable? | Operator vs. real-I/O separation |
| Are PostgreSQL timestamp precision and timezones right? | `Instant`/driver schema alignment |
| Are DST tests present for calendar scheduling? | Explicit `ZoneId` |
| Is Kafka delivery awaited by correlation ID? | Projection/outbox evidence |
| Does Testcontainers readiness avoid sleeps? | Wait strategy/container lifecycle |
| Are startup and warm-up separated from operation timing? | Explicit measurement phases |
| Do performance SLOs have a dedicated suite when required? | Load/percentiles/baselines |
| Is CI parallelism/GC/container noise accounted for? | Failure diagnostics |
| Do test timeouts trigger root-cause investigation? | Metrics, logs, operation IDs |
| Does teardown block new work and await existing work? | No late writes |
| Are Spring-managed beans left intact across methods? | Proper context lifecycle |
| Are fixtures kept intact while workers still run? | Quiescence before cleanup |
| Do suite reruns avoid stale clocks, gates, or events? | Repeated-run evidence |
| Are deadlines never inflated indefinitely to mask bugs? | Budget rationale |

## 35. Summary

**Observed duration** in an integration test is always the sum of many factors outside the feature under test: scheduling, CI CPU contention, networks, databases, JVMs, brokers, and startup. An assertion like "job must finish in 250 ms" easily turns into a test of runner load rather than application correctness.

Use **exact assertions for deterministic time rules** (expiry boundaries, backoff calculations, timezone/calendar math), **Awaitility or event signals to wait on asynchronous outcomes with deadlines**, and **controlled fault injection to verify timeouts and recovery**. For latency SLOs, build a performance suite using sufficient samples in a controlled environment. Even when a test fails on a deadline, clean up workers, connections, schedulers, messaging, and fixtures by ownership.

**Remember:** Avoiding overly tight duration assertions **does not mean ignoring timeouts**. What matters is choosing the right thing to prove: *state correctness, time rules, bounded waiting, and recovery*, rather than expecting an integrated system to run down to the exact millisecond across every CI machine.
