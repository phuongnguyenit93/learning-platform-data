# Controlled Triggering of Scheduled Tasks Instead of Waiting for Real Time

## 1. The Problem: A Job Runs Nightly, Tests Cannot Wait Until Night

An Order Service application has a periodic task scanning `PENDING_PAYMENT` orders overdue by 15 minutes, transitioning them to `EXPIRED`, releasing inventory, writing an outbox event, and emitting notifications. In production, the task is scheduled every minute. If a test boots Spring Boot at 10:00 and calls `Thread.sleep(Duration.ofMinutes(1))` waiting for the scheduler to run, the CI suite becomes both slow and flaky: runners can overload, cron ticks can slip, the machine clock can have a different time zone, workers can run concurrently, or the test can finish before asynchronous side effects commit.

Conversely, if a test calls `expireOrder(orderId)` directly, it can prove the business logic but **does not prove the schedule actually triggers the job, does not prove the executor/resources/transaction wiring is correct, and does not test contention between two runs**.

This lesson belongs to the **Background and Scheduled Tasks** chapter in the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module. The module aims at designing integration tests to verify real interactions between API, service, database, messaging, and external dependencies, practicing **JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation** to build a stable test suite in CI. The focus of this lesson is **actively triggering the job at a test-controlled time**, rather than waiting for wall-clock time to elapse, while remaining honest about the evidence each triggering approach provides.

After this lesson, you will be able to:

- Distinguish **system time (wall clock)**, **business clock**, **scheduler trigger**, **executor**, **job invocation**, and **transaction/side effect**.
- Decouple `@Scheduled` layers from use cases so tests do not have to sleep for a minute or a day.
- Use `java.time.Clock`, `Instant`, `Duration`, `ZonedDateTime`, and time zones properly to test time boundaries.
- Actively trigger a one-shot run via a job runner, test-only trigger, Spring `TaskScheduler`, or Quartz `triggerJob` depending on the goal.
- Verify PostgreSQL state, outbox/Kafka, idempotency, distributed locks, retries, timeouts, and job overlaps with JUnit 5 and Testcontainers.
- Distinguish tests of **job business flow** from tests of **real scheduling mechanisms**; do not use fake test triggers to claim cron or cluster scheduling is verified.
- Design fixtures and cleanup so scheduled work does not leak into other tests when Spring `ApplicationContext` is cached.

**Key takeaway:** actively control **when** the job is invoked, but observe **real dependencies** at the exact boundaries. Never take "a method was called" as proof that "the scheduler works properly", nor take waiting a few seconds as proof that "no further run will ever happen".

## 2. Running Example: Expiring Unpaid Orders

Suppose the product flow is as follows:

```mermaid
flowchart LR
    SCH["Cron / TaskScheduler / Quartz"] --> TR["ExpireOrdersTrigger"]
    TEST["Test-controlled trigger"] --> RUN["ExpireOrdersRunner"]
    TR --> RUN
    RUN --> DB[("PostgreSQL: orders")]
    RUN --> OUT[("PostgreSQL: outbox")]
    OUT --> K["Kafka: order.expired"]
    RUN --> INV["Inventory release / compensating action"]
```

An `Order` entity has these fields:

```text
order_id        = 8ce4...
tenant_id       = tenant-A
status          = PENDING_PAYMENT
expires_at      = 2026-12-12T10:15:00Z
version         = 3
expired_at      = null
```

Illustrative business rule:

\[
\text{expire}(o,t) \iff o.status=\text{PENDING\\_PAYMENT} \land o.expiresAt\leq t
\]

At the **exact instant `expiresAt`**, an order is considered overdue if the policy is "now greater than or equal to expiry"; if the product requires "strictly after", replace `<=` with `<` and test that exact boundary. Tests must state the rule explicitly rather than relying on a vague phrase like "expired".

### 2.1. Two Layers to Separate

```text
Scheduler infrastructure:
  When does the system decide to call runOnce()?
  Does it double-fire when 2 nodes tick together?
  How do time zones, DST, misfires, and shutdown affect it?

Business execution:
  When runOnce() runs with cutoff T, which rows are selected?
  Does the transaction commit properly?
  Are outbox/inventory updates accurate and idempotent?
```

A unit test for `Clock` only verifies time logic. A manual-trigger test of `runOnce()` with real PostgreSQL can verify business logic and transactions. A real scheduler startup/trigger test verifies the job is invoked via the right mechanism. All three have value, yet **do not substitute for one another**.

### 2.2. Invariants Before Choosing Tools

- Orders in a status other than `PENDING_PAYMENT` are not expired, even if `expires_at` is in the past.
- Orders with `expires_at > now` are not expired.
- An eligible order undergoes only one **transition** from `PENDING_PAYMENT` to `EXPIRED`.
- Re-running the job with the same or a later cutoff does not emit duplicate `order.expired` business events.
- Do not misread time across DB/JVM/UTC/tenant time zones.
- Two competing job executions do not overwrite a newly confirmed payment update.
- When a job fails, metadata/outbox remains in a retryable/reconcilable state; tests do not treat a failed attempt as success.

## 3. Types of "Time" Commonly Conflated in Tests

| Concept | Purpose | Example | Evidence Needed |
| --- | --- | --- | --- |
| OS/JVM wall-clock | Current time of the running machine | `Instant.now()` | Unstable if CI clocks differ |
| Business clock | Source of `now` to decide expiry | Injected `Clock` | Can be fixed/advanced by test |
| Scheduler clock | Time the scheduler uses to pick next run | Cron/Trigger evaluation | Does test clock actually drive the scheduler? |
| Monotonic elapsed time | Measuring duration/timeout | `System.nanoTime()` | Never use as a calendar timestamp |
| DB server clock | Time of SQL statements | `now()`/`CURRENT_TIMESTAMP` | May differ from fake test clock |
| Event time | Time when an event occurred | `occurredAt` | Not identical to processing time |
| Processing time | When consumer actually processes | Job execution timestamp | Delayed by queues/load |
| Schedule time | Cron trigger instant | 00:00 Europe/Berlin | Tied to time zone/DST |

### 3.1. Injecting Clock Does Not Make @Scheduled Run

`Clock.fixed(...)` makes `Instant.now(clock)` return an instant you pick. **It does not speed up JVM timers or cron schedulers**, and by default does not change how Spring `TaskScheduler` computes time. A test setting `clock = fixed(T+1 day)` and waiting does not mean "tomorrow's" cron has arrived.

### 3.2. `Thread.sleep` Is Not a Business Clock

```java
Thread.sleep(60_000L);
assertThat(orderRepository.findById(id).orElseThrow().status())
    .isEqualTo(EXPIRED);
```

This is an anti-pattern in most integration tests: waiting 60 seconds still does not guarantee the worker finished its DB transaction or network request; meanwhile every failing test can take at least a minute. Replace with **controlled triggering** and **waiting for terminal state conditions with a reasonable timeout**.

### 3.3. Delay Budget and Event Time Are Not the Same

If an Order is created at 10:00 with a 15-minute business timeout, `expiresAt=10:15` is the domain timestamp. A scheduler ticking at 10:15:37 can still expire the order properly. Tests should not assert that the scheduler ran at exactly 10:15:00.000 on the runner; assert the **selection condition** and a separate latency SLA when timely execution is the goal.

## 4. Testable Design: Thin Trigger, Business-Owning Runner

Put `@Scheduled` on a small adapter while keeping the business operation in another bean:

```java
@Component
final class ExpireOrdersSchedule {
    private final ExpireOrdersRunner runner;

    ExpireOrdersSchedule(ExpireOrdersRunner runner) {
        this.runner = runner;
    }

    @Scheduled(cron = "0 */1 * * * *", zone = "UTC")
    void runEveryMinute() {
        runner.runOnce();
    }
}
```

```java
@Service
final class ExpireOrdersRunner {
    private final Clock clock;
    private final ExpirationService expirationService;

    ExpireOrdersRunner(
            Clock clock,
            ExpirationService expirationService) {
        this.clock = clock;
        this.expirationService = expirationService;
    }

    public ExpirationSummary runOnce() {
        Instant cutoff = clock.instant();
        return expirationService.expireDueOrders(cutoff);
    }
}
```

**Design rationale:**

1. Production scheduler calls the exact `runner.runOnce()`.
2. Integration tests can also call `runner.runOnce()` **immediately** with `Clock.fixed` and a real test DB.
3. Transaction logic, retries, outbox, and error policies can be tested independently of wall-clock triggers.
4. A separate scheduler test verifies the `@Scheduled` method is discovered and dispatched properly; do not assume (2) proves that.

### 4.1. Do Not Put All Side Effects Inside the Scheduled Adapter

Anti-pattern:

```java
@Scheduled(cron = "0 0 0 * * *")
@Transactional
public void expireEverything() {
    // 200 lines of queries, HTTP calls, publishing, logging, retries...
}
```

With this design, tests struggle to separate "cron didn't run" from "DB query was wrong" and easily run into `@Transactional` proxy semantics traps. Separate **scheduling concern** from **business use case** so transactional methods are invoked via the proper Spring bean/proxy rather than self-invocation.

### 4.2. A Single Run Does Not Necessarily Process Every Order

If the DB holds millions of orders, the runner typically processes batch size \(N\), using keyset pagination, `SKIP LOCKED`, checkpoints, or retry queues. Tests must know whether `runOnce()` processes **one batch**, **drains until empty**, or **triggers async workers**; PASS criteria differ. Never assert "100% of orders expired after one call" if the API contract processes at most 100 rows per run.

## 5. Choosing Test Level by What Needs to Be Proven

| Test Type | How Triggered | What Is Proven | What Is Not Proven |
| --- | --- | --- | --- |
| Domain unit | Call pure policy at `Instant T` | Comparison boundary on `expiresAt` | DB/cron |
| Runner integration | Call `runner.runOnce()` | Logic + PostgreSQL/outbox + real/fake deps per setup | Cron calling the runner |
| Adapter delegation | Call `schedule.runEveryMinute()` on bean/test seam | Adapter delegates properly | Natural timer/cron firing |
| TaskScheduler immediate | Real scheduler `schedule(runner::runOnce, instant)` | Executor/scheduling dispatch, async completion | Cron expression is bound |
| Quartz one-shot | `scheduler.triggerJob(jobKey)` on real scheduler | Quartz job detail, `JobFactory`, execution listeners | Cron trigger misfire unless tested separately |
| Cron calculation | Parse/evaluate cron by zone, test clock | Computed fire instants | Worker actually executed at those instants |
| Scheduler lifecycle IT | Real scheduler and controlled short schedule | Cron registration, start/stop, dispatch | All DST/cluster cases |
| Full-flow CI | Controlled trigger + Postgres/Kafka/Testcontainers | Durable workflow effects and idempotency | Production operating at exact 02:00 mark |

A good test states explicitly **real vs. fake trigger**, **real vs. fake clock**, **real vs. mocked DB/broker**, and **synchronous vs. asynchronous job execution**. The clearer it is, the less chance of a "false PASS".

## 6. Using java.time.Clock to Test Business Time

In Spring, provide `Clock` as a dependency instead of scattering `Instant.now()` across the domain:

```java
@Configuration
class TimeConfiguration {
    @Bean
    Clock businessClock() {
        return Clock.systemUTC();
    }
}
```

In a dedicated test context, intentionally override the bean using `@TestConfiguration` or a test bean override mechanism compatible with the Spring Boot/Spring Framework version:

```java
@TestConfiguration(proxyBeanMethods = false)
class FixedClockTestConfig {
    @Bean
    @Primary
    Clock fixedTestClock() {
        return Clock.fixed(
            Instant.parse("2026-12-12T10:15:00Z"),
            ZoneOffset.UTC
        );
    }
}
```

`@Primary` resolves injection when multiple `Clock` beans exist; there is no need to set `spring.main.allow-bean-definition-overriding=true` just to arbitrarily swap beans. Do not let production component scan pick up `FixedClockTestConfig`; `@Import(FixedClockTestConfig.class)` only in tests that need it.

### 6.1. Testing Before, Equal to, and After Expiry

```java
@ParameterizedTest
@CsvSource({
    "2026-12-12T10:14:59Z, false",
    "2026-12-12T10:15:00Z, true",
    "2026-12-12T10:15:01Z, true"
})
void expiryBoundary(String nowValue, boolean expected) {
    Instant expiry = Instant.parse("2026-12-12T10:15:00Z");
    Instant now = Instant.parse(nowValue);

    boolean due = !expiry.isAfter(now);
    assertThat(due).isEqualTo(expected);
}
```

This test is pure logic, extremely fast, and helpful for edge conditions. It **does not test the SQL WHERE clause or DB state**. Supplement it with real PostgreSQL tests to ensure `expires_at <= :cutoff` and transactions follow the same policy.

### 6.2. Be Careful with Time Inside SQL

If a query writes:

```sql
UPDATE orders SET status = 'EXPIRED'
WHERE status = 'PENDING_PAYMENT'
  AND expires_at <= NOW();
```

`NOW()` is **database transaction time**, independent of the JVM's `Clock.fixed`. A test can fail because fixtures use the year 2030 while the DB is in another year. When testing a cutoff supplied by the scheduler/runner, pass a parameter:

```sql
UPDATE orders SET status = 'EXPIRED'
WHERE status = 'PENDING_PAYMENT'
  AND expires_at <= :cutoff;
```

If the product requires the DB to be the authoritative clock, test using the corresponding DB clock mechanism and do not claim you controlled DB time solely with `Clock`.

## 7. Testing with Explicit Cutoff Instead of Mutating a Global Clock

An easily testable internal API:

```java
public interface ExpirationService {
    ExpirationSummary expireDueOrders(Instant cutoff);
}
```

And in the test:

```java
Instant cutoff = Instant.parse("2026-12-12T10:15:00Z");
arrangeOrders(
    pending("before", cutoff.minusSeconds(1)),
    pending("exact", cutoff),
    pending("after", cutoff.plusSeconds(1)),
    paid("paid", cutoff.minusSeconds(1))
);

ExpirationSummary summary =
    expirationService.expireDueOrders(cutoff);

assertCommittedStatus("before", "EXPIRED");
assertCommittedStatus("exact", "EXPIRED");
assertCommittedStatus("after", "PENDING_PAYMENT");
assertCommittedStatus("paid", "PAID");
```

Helpers `arrangeOrders`, `pending`, `paid`, and `assertCommittedStatus` are **illustrative test fixture/domain methods**; they must be backed by PostgreSQL Testcontainers and read in an independent transaction. If calling a `@Transactional` service inside a test annotated with `@Transactional` rollback, note that fixtures/test transactions may not commit; do not infer that as proof across HTTP/job executor threads.

### 7.1. Why No Clock Advancement Is Needed in This Test?

Every decision depends on the **cutoff argument**, so the test does not need to modify global time. This avoids polluting the shared Spring `ApplicationContext`. For code that reads `Clock` across multiple steps, inject a controlled clock so steps share one time source; avoid mutating a global static mutable clock where parallel tests interfere with each other.

### 7.2. Re-Running with the Same Cutoff

After the first run, invoke `expireDueOrders(cutoff)` again. The query must not re-expire orders already `EXPIRED`; outbox unique keys/transition guards prevent duplicate events. If the method returns `ExpirationSummary.expiredCount()`, the second run is typically `0` per contract. Count actual committed events/outbox rows; do not just assert the summary.

## 8. Enable Scheduling in Production, Disable Automatic Ticks in Active Integration Tests

An integration test calling `runner.runOnce()` at time T will be unstable if a real `@Scheduled` also ticks concurrently, reads fixtures, and writes to the DB before assertions. The test needs **ownership of trigger timing**.

### 8.1. Cron Property with an Explicit Disabled State

Spring supports the special cron value `"-"` to **disable the cron trigger** of `@Scheduled`. You can write:

```java
@Component
class ExpireOrdersSchedule {
    private final ExpireOrdersRunner runner;

    ExpireOrdersSchedule(ExpireOrdersRunner runner) {
        this.runner = runner;
    }

    @Scheduled(
        cron = "${app.jobs.expiry.cron:-}",
        zone = "${app.jobs.expiry.zone:UTC}"
    )
    public void tick() {
        runner.runOnce();
    }
}
```

```yaml
# application-integration.yml
app:
  jobs:
    expiry:
      cron: "-"
      zone: UTC
```

```yaml
# application-production.yml (model; configure per deployment)
app:
  jobs:
    expiry:
      cron: "0 */1 * * * *"
      zone: UTC
```

In Spring, `cron = "${app.jobs.expiry.cron:-}"` references configuration with default value `"-"`. This value only disables **this cron task**, not other `fixedRate`/`fixedDelay` tasks. Verify the property reached the **effective ApplicationContext** and check how integration vs. production profiles take precedence.

### 8.2. Another Option: Conditional Scheduling Adapter

```java
@Component
@ConditionalOnProperty(
    prefix = "app.jobs.expiry",
    name = "schedule-enabled",
    havingValue = "true"
)
class ExpireOrdersScheduledAdapter {
    private final ExpireOrdersRunner runner;

    ExpireOrdersScheduledAdapter(ExpireOrdersRunner runner) {
        this.runner = runner;
    }

    @Scheduled(cron = "0 */1 * * * *", zone = "UTC")
    public void onTick() {
        runner.runOnce();
    }
}
```

In production set `schedule-enabled=true`; in runner integration tests set `false` or omit it (defaults to non-matching). With this option, **the entire adapter bean is not created**; testing `@Scheduled` registration requires enabling the property in a **separate context**. Do not mix multiple disable mechanisms simultaneously without verifying effective behavior.

### 8.3. Do Not Overuse an Imaginary Property

Do not assume `spring.task.scheduling.enabled=false` is a universal Spring Boot switch across every version/configuration. Spring Boot provides properties to tune the executor/pool, whereas `@EnableScheduling`, `@Scheduled`, or `SchedulingConfigurer` depend on the application. Use a **feature flag on the adapter itself** or a **disabled cron value** that you control and can test.

### 8.4. Disabling Automatic Ticks Does Not Mean Skipping Scheduler Tests

There should be two test classes or slices:

- **RunnerIntegrationTest:** cron disabled, test calls `runner.runOnce()` with controlled clock/cutoff; no auto-running job interferes.
- **SchedulingWiringTest:** cron enabled in a dedicated context, proving the `@Scheduled` adapter is registered, executes through the executor, and dispatches to the runner. This is a focused test and should not require waiting until real 00:00.

With only the first class, the valid conclusion is "the runner handles work correctly when invoked", not "cron runs properly in production".

## 9. Per-Test MutableClock: Advancing Time Without Sleeping

`Clock.fixed` fits a single instant, but to simulate multiple instants within **one flow**, you can use a test-only `Clock` that shifts time:

```java
final class TestClock extends Clock {
    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    TestClock(Instant initial, ZoneId zone) {
        this.current = new AtomicReference<>(initial);
        this.zone = zone;
    }

    void advance(Duration duration) {
        current.updateAndGet(now -> now.plus(duration));
    }

    void set(Instant instant) {
        current.set(instant);
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId requestedZone) {
        TestClock copy = new TestClock(instant(), requestedZone);
        return copy; // Snapshot clock; does not share mutable state.
    }

    @Override
    public Instant instant() {
        return current.get();
    }
}
```

The example uses `AtomicReference` to avoid simple data races across threads, though it does not guarantee deterministic ordering for all business logic if a thread pool processes concurrently. If `withZone` and `advance` need to share **the same timeline** across views, design shared state instead of the snapshot above. In practice, use **one `TestClock` per context/test** with a fixed zone rather than relying on unspecified behavior.

### 9.1. Testing Two Runs at Two Instants

```java
TestClock clock = new TestClock(
    Instant.parse("2026-12-12T10:00:00Z"),
    ZoneOffset.UTC
);

// Fixture: order expires at 10:15 UTC.
arrangePendingOrder(
    orderId,
    Instant.parse("2026-12-12T10:15:00Z")
);

runner.runOnce(); // Cutoff 10:00.
assertCommittedStatus(orderId, "PENDING_PAYMENT");

clock.advance(Duration.ofMinutes(15));
runner.runOnce(); // Cutoff 10:15.
assertCommittedStatus(orderId, "EXPIRED");
```

`runner` must receive **the exact clock instance** being advanced. If the bean was created earlier with `Clock.systemUTC()`, a local `clock` variable in the test will not affect it. Wire the clock explicitly via Spring context or constructor DI in the test.

### 9.2. Mutable Singleton Clock and Parallelism

If a `TestClock` is a singleton in a cached Spring context, test A calling `clock.set(T1)` while test B calls `clock.set(T2)` causes both to read each other's time. Solutions:

- Avoid mutating a shared context clock by using an **explicit cutoff parameter**.
- Or dedicate an isolated context/clock bean per class/test scenario and serialize destructive cases.
- Or use a test-scoped/clock abstraction designed for isolation, avoiding a global static `Clock`.

Do not "fix" this by adding `Thread.sleep`; the race comes from **shared mutable state**, not fast/slow CPUs.

## 10. Using TaskScheduler to Dispatch Once Nearly Immediately

When you want to test **real scheduler dispatch/executor** without waiting for cron, Spring `TaskScheduler` has an API to schedule once at an `Instant`:

```java
@Autowired TaskScheduler taskScheduler;
@Autowired ExpireOrdersRunner runner;

@Test
void scheduleOnceDispatchesJobWithoutWaitingForCron()
        throws Exception {
    CountDownLatch completed = new CountDownLatch(1);
    AtomicReference<Throwable> failure =
        new AtomicReference<>();

    Runnable task = () -> {
        try {
            runner.runOnce();
        } catch (Throwable ex) {
            failure.set(ex);
        } finally {
            completed.countDown();
        }
    };

    ScheduledFuture<?> scheduled = taskScheduler.schedule(
        task,
        Instant.now()
    );

    assertThat(scheduled).isNotNull();
    assertThat(completed.await(10, TimeUnit.SECONDS)).isTrue();
    assertThat(failure.get()).isNull();
    assertCommittedBusinessState();
}
```

**Scope of evidence:** a real `TaskScheduler` accepted and dispatched the `Runnable` via the bean's scheduling mechanism, the runner executed, and DB state was verified. **Not proven:** that `@Scheduled(cron=...)` registered the right expression, zone, or production time; `Instant.now()` here is used to **request immediate execution**, not as business `now` (the runner still uses its own `Clock`).

### 10.1. Asynchronous Execution: Await Completion, Do Not Sleep

`schedule(..., now)` normally submits work to the scheduler executor; the test method can continue **before the runnable runs**. `CountDownLatch`, `CompletableFuture`, or Awaitility is needed to await completion. Set a fixed timeout so failing tests produce diagnostics instead of hanging indefinitely; clean up in `finally` if the test allocated dedicated resources.

### 10.2. Real TaskScheduler Does Not Guarantee Business Transactions

If the runnable calls a `@Transactional` service through the Spring proxy, the service transaction runs on the scheduler worker thread. The test thread may have its own transaction; `@Transactional` on a JUnit test does not roll back transactions committed on the scheduler thread. Use an independent committed reader.

### 10.3. A Scheduled Task Layer Can Fail Without the Test Seeing It

Spring scheduler has `ErrorHandler`/logging behavior depending on implementation. An exception inside an `@Scheduled` method may be logged/suppressed differently from calling the method directly from a test. In the `schedule Runnable` test above, capture errors into an `AtomicReference` to avoid a **false PASS** merely because the latch counted down. For production scheduling, inspect error reporting, retry/health state, and the job-run ledger rather than trusting the executor to forward errors to the JUnit thread.

## 11. Testing `@Scheduled` Registration Without Waiting Until Tomorrow

To prove Spring actually detects the annotation rather than calling `schedule.tick()` directly:

1. Build a test context with **scheduling enabled** (`@EnableScheduling` in app config or explicit test config).
2. Provide a suitable short test cron/schedule or test-only trigger registration.
3. Inject a **probe runner** or job-run ledger to observe invocations from the scheduler worker.
4. Wait with a bounded `CountDownLatch`/Awaitility timeout.
5. Assert at least one trigger actually dispatches the expected runner, then close the context/cancel the task so it does not repeat.

### 11.1. Why You Don't Need to Wait for the Production Schedule

Production cron might be `0 0 2 * * *` (2 AM). A wiring test does not need to wait for that mark; it can run a context with a **1-second test cron** solely to verify registration/dispatch. However, such a test **does not prove the exact production cron string**; parse/verify the production cron expression separately (next section).

A 1-second cron can produce multiple unintended invocations. Test with a probe/latch, stop/close the scheduler right after the assertion passes, or use a time-controlling `TestTaskScheduler` if supported by the implementation, and ensure tests do not share DB fixtures with auto-ticks.

### 11.2. Do Not Abuse TestContext Side Effects

Do not let an integration profile simultaneously enable a 1-second cron for all jobs while sharing a database with other tests. Isolate context/properties, narrow scope, lock ownership, and clean up. `@DirtiesContext` can address some context cache leakage, but does not delete committed PostgreSQL rows or Kafka events.

### 11.3. A Test Probe Is Not Business Evidence

```java
CountDownLatch fired = new CountDownLatch(1);
// Test-only runner or listener signals fired.countDown().
assertThat(fired.await(5, TimeUnit.SECONDS)).isTrue();
```

This proves the scheduler invoked the probe; it **does not prove** the business task updated the DB if the business runner was replaced with a mock. Run focused wiring tests and runner integration tests separately, or use a full-flow scenario with committed state.

## 12. Cron Expressions, Time Zones, and DST: Test the Schedule Instead of Guessing by Machine

Spring `@Scheduled` cron normally has **6 fields**, including seconds, unlike many OS crons that use 5 fields. For example:

```text
0 */1 * * * *  = at second 0, every minute
0 0 2 * * *    = at 02:00:00 every day in the chosen zone
0 0 0 * * MON  = at 00:00:00 every Monday
```

Check the actual Spring parser/version before using special operators; do not mix Spring cron syntax with Quartz cron even though they look similar.

### 12.1. Parsing and Computing Next Fire Without a Scheduler Thread

```java
CronExpression cron =
    CronExpression.parse("0 */15 * * * *");

LocalDateTime base =
    LocalDateTime.of(2026, 12, 12, 10, 7);

LocalDateTime next = cron.next(base);
assertThat(next).isEqualTo(
    LocalDateTime.of(2026, 12, 12, 10, 15)
);
```

This tests Spring Framework's `CronExpression` calculation in versions supporting this API; it checks **next execution logic** on `LocalDateTime`, **not time zones**, because `LocalDateTime` has no zone. To test zone/DST, use `ZonedDateTime` and the exact library/API semantics.

### 12.2. Schedule Time Zone Is Not Database Time Zone

Orders store `expires_at` as a UTC `Instant`. A cron running daily in `Asia/Ho_Chi_Minh`, `Europe/Berlin`, or UTC is **the job's firing schedule**. A job running at 02:00 local can still use `clock.instant()` as its UTC cutoff. Never store a business event's `LocalDateTime` as an absolute timestamp without a zone.

### 12.3. DST Makes Local Hours Disappear or Repeat

In zones with daylight saving time, 02:30 may **not exist** on a spring-forward day or occur **twice** on a fall-back day. Tests must define policy:

- Skip runs at nonexistent local times, or shift to another instant?
- Should a repeated local time run once or twice?
- Does a daily business operation require a unique `businessDate` to be idempotent regardless of trigger count?

Do not implicitly assume "every day = 24 hours exactly". `Duration.ofDays(1)` adding 24 hours on an `Instant` differs from `ZonedDateTime.plusDays(1)` by local calendar when DST shifts.

### 12.4. Choosing ZoneId Explicitly

```java
ZoneId zone = ZoneId.of("Europe/Berlin");
ZonedDateTime local =
    Instant.parse("2026-10-25T00:30:00Z").atZone(zone);
```

This illustrates a DST-observing zone, not an assertion that all local schedules follow one universal rule. Check exact `CronExpression.next(ZonedDateTime)`/Quartz `CronTrigger` behavior for the chosen framework/version; distinguish product policy from library defaults.

## 13. Fixed-Rate and Fixed-Delay: Not Two Names for the Same Schedule

Spring provides common modes:

```java
@Scheduled(fixedRate = 10_000L)
public void atFixedRate() { /* ... */ }

@Scheduled(fixedDelay = 10_000L)
public void withFixedDelay() { /* ... */ }
```

| Mode | Next Instant Measured From | Impact When Task Runs Long |
| --- | --- | --- |
| `fixedRate` | Scheduled/start instant per rate | May bunch/lag if executor busy; concurrency depends on config |
| `fixedDelay` | End of previous run | Waits delay after completion before next run |
| `cron` | Calendar expression + zone | May skip/misfire; does not catch up missed ticks by default |

Do not infer that `fixedRate` always runs multiple instances concurrently. That depends on the scheduler implementation, pool size, and whether multiple scheduled registrations/replicas exist. Measure **actual overlap** using latches/job-run IDs rather than guessing from annotations.

### 13.1. Testing Rate/Delay Without Sleeping Minutes

With a controllable executor design, use short delays and controlled barriers to test start/finish order; if a library offers a virtual scheduler capable of advancing time, use it for policy-level tests. However, Reactor's `VirtualTimeScheduler` **only controls timers scheduled on that Reactor scheduler**—it does not advance `@Scheduled`/Quartz/OS timers in virtual time.

### 13.2. A Job Taking 90 Seconds on a 60-Second Schedule

Define whether the system allows overlap, skips the tick, or queues a backlog. A good test **holds the first run at a checkpoint**, fires a controlled second trigger, and asserts exactly one defined behavior:

- Run two instances with proper isolation/locks.
- Skip the second trigger with audit.
- Queue the second trigger to run afterward.
- Reject the trigger because the job is already running.

Do not just `Thread.sleep(90_000)` hoping to catch an overlap; use latches and explicit execution/run IDs.

## 14. When Tests Cannot Wait: Trigger Business Services, Not Reflection Tricks

A clear internal API:

```java
public record JobExecutionRequest(
    String requestedBy,
    String operationId,
    Instant cutoff
) {}

public record ExpirationSummary(
    int expiredCount,
    int retryableFailures
) {}

@Service
class ExpireOrdersRunner {
    private final ExpirationService service;
    private final Clock clock;

    // Constructor omitted.

    public ExpirationSummary runOnce() {
        return service.expireDueOrders(clock.instant());
    }

    public ExpirationSummary runAt(Instant cutoff) {
        return service.expireDueOrders(cutoff);
    }
}
```

This is an **illustrative API pattern**, not a requirement to expose both overloads in every product. `runAt` should only be exposed as an internal/test service method if the business does not allow external callers to pick an arbitrary cutoff; if an admin manual trigger endpoint exists, it must have proper authorization/audit/idempotency.

**Never** use reflection to call a private `@Scheduled` method to "test the scheduler", as that only proves the method body executes. If scheduling wiring needs verification, write a dedicated test for adapter/framework dispatch.

## 15. PostgreSQL Transactions of Scheduled Jobs and Reading Committed Results

An order expiration task must update `orders` and write `outbox` **in the same transaction** if the contract requires emitting one event per transition. PostgreSQL can use optimistic updates or row locking.

### 15.1. Minimal Schema

```sql
CREATE TABLE orders (
    order_id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    status TEXT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    expired_at TIMESTAMPTZ,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE outbox_events (
    event_id TEXT PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);

CREATE INDEX orders_expiry_scan_idx
    ON orders (expires_at, order_id)
    WHERE status = 'PENDING_PAYMENT';
```

This schema is illustrative; production needs tenancy/access policies, foreign keys, partitioning/retention, and event schema contracts. A partial index fits when the job scans pending orders; benchmark with real data and queries rather than assuming it is always optimal.

### 15.2. Batching with Row Locks and Transactions

```java
@Service
class JdbcExpirationService {
    private final JdbcTemplate jdbc;

    JdbcExpirationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public ExpirationSummary expireDueOrders(Instant cutoff) {
        List<UUID> selected = jdbc.query(
            """
            SELECT order_id
            FROM orders
            WHERE status = 'PENDING_PAYMENT'
              AND expires_at <= ?
            ORDER BY expires_at, order_id
            LIMIT 100
            FOR UPDATE SKIP LOCKED
            """,
            (rs, rowNum) ->
                (UUID) rs.getObject("order_id"),
            Timestamp.from(cutoff)
        );

        int expired = 0;
        for (UUID id : selected) {
            int updated = jdbc.update(
                """
                UPDATE orders
                SET status = 'EXPIRED',
                    expired_at = ?,
                    version = version + 1
                WHERE order_id = ?
                  AND status = 'PENDING_PAYMENT'
                  AND expires_at <= ?
                """,
                Timestamp.from(cutoff),
                id,
                Timestamp.from(cutoff)
            );

            if (updated == 1) {
                jdbc.update(
                    """
                    INSERT INTO outbox_events
                        (event_id, aggregate_id,
                         event_type, payload)
                    VALUES (?, ?, 'order.expired',
                            jsonb_build_object('orderId', ?))
                    ON CONFLICT (event_id) DO NOTHING
                    """,
                    "order-expired:" + id,
                    id,
                    id.toString()
                );
                expired++;
            }
        }
        return new ExpirationSummary(expired, 0);
    }
}
```

This is **model code for PostgreSQL**; `ExpirationSummary` is the type defined earlier, `expires_at`/schema require migrations, and `FOR UPDATE SKIP LOCKED` is PostgreSQL-specific. Using a per-order event ID as above is appropriate **only if each order has at most one valid `PENDING_PAYMENT -> EXPIRED` transition**; if the domain allows reopening/re-expiring multiple times, the event identity must include transition/version. Put outbox publisher retry/DLT/error handling in its own layer.

**Key point:** if `UPDATE orders` or outbox insert fails, both roll back when running under the same Spring transaction manager and `@Transactional` is applied via proxy. A test calling `repository.saveAndFlush()` directly and querying in the same transaction **does not prove commit**. The service transaction does not cover external Inventory HTTP calls or Kafka producer sends outside the DB transaction.

### 15.3. Job Transactions Do Not Bind to the Test Thread

If a JUnit test has `@Transactional` defaulting to rollback at test end, it **does not roll back** a transaction committed on a `TaskScheduler`, RabbitMQ/Kafka listener, or embedded HTTP server thread. Likewise, fixtures created in an uncommitted JUnit transaction may be **invisible** to jobs running on another thread.

To test:

1. Seed data using `TransactionTemplate` that finishes/commits before triggering, or use a setup method without a test-managed transaction.
2. Trigger the job via runner/scheduler.
3. Await job completion.
4. Query committed state with an independent transaction/connection, avoiding stale persistence contexts.
5. Clean up exact IDs after background work is quiescent.

### 15.4. `@Transactional` on Adapter and Self-Invocation

```java
@Scheduled(...)
void tick() {
    this.expireAllInSameBean();  // Risk of bypassing transactional proxy
}
```

With Spring proxy-based transaction management, internal self-invocation can bypass transaction advice. Move transactional work into a **separate injected bean** such as `ExpirationService` or use `TransactionTemplate`; test transaction boundaries from committed DB state, not just by inspecting annotations.

## 16. One Runner Invocation Must Be Measured Across Three Data Sources

For the Order system:

| Source | Assertion | Do Not Infer |
| --- | --- | --- |
| Return value `ExpirationSummary` | Recorded counts and errors | DB definitely committed if method returns before async work |
| PostgreSQL orders | Expected rows moved from pending to expired | Kafka received the event |
| PostgreSQL outbox | Exactly one publish intent for the transition | Downstream consumer processed it |
| Kafka topic | Real event was published | Inventory released stock |
| Inventory/provider ledger | One release effect per operation key | HTTP client sent only one request |
| Job-run ledger | Run status COMPLETED/FAILED | All downstream work finished if model is async |

### 16.1. Do Not Just `verify(mock).runOnce()`

```java
verify(runner, times(1)).runOnce();
```

This only proves a **mock/spy observed an invocation**. It does not guarantee transaction commit, update counts, outbox uniqueness, or correct time-zone scheduling. For integration tests, add independent committed-state assertions as appropriate.

### 16.2. Checking Eventual State via Bounded Polling

If the job writes an outbox and a worker publishes to Kafka asynchronously, a test can do:

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        assertThat(
            readCommittedOrderStatus(orderId)
        ).isEqualTo("EXPIRED");
        assertThat(
            countCommittedOutboxEvents(orderId)
        ).isEqualTo(1);
    });
```

This is the Awaitility pattern using helpers with fresh DB transactions. If the test also requires Kafka delivery, await an event with the matching `eventId` via a real consumer. Do not hard-wait 2 seconds and check once; under high CI load, an async job may still be valid yet unfinished.

### 16.3. Verifying Absence Is Harder Than Presence

To assert "an unexpired order **was not expired**", ensure the run finished via a completion checkpoint before reading the DB. Checking immediately after `schedule(...)` might see `PENDING` simply because the task has not run yet. Use a **synchronous runner** or completion latch before asserting negative results.

## 17. Schedule Overlap: Two Triggers While One Job Has Not Finished

A job may run longer than its schedule interval. If two nodes both have `@Scheduled` or a test manually triggers twice, we must know the **concurrency policy**:

- **Allow overlap:** two job executions run in parallel, but DB updates/outbox are idempotent.
- **Skip if running:** only one execution at a time; others record status SKIPPED.
- **Queue:** accept the second request, but process after the first run finishes.
- **Fail/reject:** reject with reason code `ALREADY_RUNNING`.

There is no single right answer for every product. Define semantics from business requirements and test accordingly.

### 17.1. Checkpoints to Reproduce Overlap

```java
CountDownLatch firstEntered = new CountDownLatch(1);
CountDownLatch releaseFirst = new CountDownLatch(1);
AtomicInteger concurrent = new AtomicInteger();
AtomicInteger peak = new AtomicInteger();

Runnable controlledJob = () -> {
    int active = concurrent.incrementAndGet();
    peak.accumulateAndGet(active, Math::max);
    try {
        firstEntered.countDown();
        if (!releaseFirst.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                "Test did not release first execution"
            );
        }
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new RuntimeException(e);
    } finally {
        concurrent.decrementAndGet();
    }
};
```

This is a **test probe skeleton**; running two executions concurrently requires an executor/scheduler with suitable concurrency, using futures and awaiting completion. With only a single scheduler thread, the second run might queue rather than overlap. Tests must specify whether they measure **scheduler pool behavior** or **business locking**.

### 17.2. Unique DB Keys Are the Last Line of Defense

Even when a distributed lock promises "only one job runs", the lock can expire/lose connectivity; a DB update with `WHERE status='PENDING_PAYMENT'` and a unique outbox event ID still prevent an order transition from being written twice. Combine **application locks** with **idempotent data writes** rather than relying solely on an in-memory mutex.

### 17.3. Testing Two Real Runner Instances

To prove cluster-safe scheduling:

1. Start **two Spring Boot worker instances** or two executors connected to a shared PostgreSQL test database.
2. Seed the same set of orders and job state.
3. Trigger both nearly simultaneously using a barrier.
4. Observe lock claim/lease or `SKIP LOCKED` row allocation.
5. Assert no double-transitions and no duplicate outbox/business effects.
6. Also test killing the holder before release.

Calling the same `synchronized` Java method twice inside **one JVM** does not prove distributed locking across two application instances.

## 18. Distributed Locks, Leases, and Fencing: Do Not Test with Just Two Statements

In a multi-replica environment, each replica may register the same `@Scheduled` annotation and tick together. Pick a strategy suited to requirements:

| Mechanism | Capability | Limits to Test |
| --- | --- | --- |
| In-memory `synchronized`/`Lock` | Protects within one JVM | Does not protect across two pods |
| PostgreSQL `FOR UPDATE SKIP LOCKED` | Distributes rows across concurrent workers | Does not enforce a single **whole-job** instance |
| DB lease table | Can claim a job at a given point | Lease expiry, clock skew, stale owner |
| ShedLock-like library | Locks scheduled execution via shared store | Lock TTL, crash recovery, DB connectivity |
| Redis lock | Coordination using Redis | TTL, failover, stale owner, and fencing |
| Quartz clustered JDBC store | Cluster-aware job acquisition | Misfire, store config, instance IDs, DB availability |

### 18.1. Lease Expiring While Job Still Runs

Suppose job A acquires a 30-second lease but blocks for 50 seconds. Job B sees the expired lease and starts processing. If A recovers and resumes writing, **two owners** are active simultaneously. A `SET NX PX` lock or DB lease **does not automatically eliminate stale workers**. For effects demanding strict exclusivity, require a **fencing token/generation** checked by the resource writer or conditional DB versioning, in addition to idempotency.

### 18.2. Testing Lock Holder Crash

1. Have holder A acquire the lock and pause at a checkpoint.
2. Trigger runner B and assert B respects policy while A holds it.
3. Kill A (ungracefully) and advance/fake the lease clock or wait a short TTL in an **isolated test**.
4. B can claim/recover after lease expiry per contract.
5. If A wakes up/resumes (network pause rather than kill), stale A must not overwrite B's results.

Do not shrink TTL to 1 millisecond and hope CI tests accurately: use a controllable clock/lease interface or appropriate checkpoint. Testing against a real Redis/Postgres store is vital when claiming **distributed coordination**.

### 18.3. Lock Differs from Idempotency

Locks reduce concurrent workers; idempotency prevents **duplicate business effects** across retries, overlapping triggers, or crash recovery. If a job loses its lock after sending an Inventory request, "single holder" does not revoke the remote effect. Tests should inspect the external provider's ledger whenever jobs have off-DB side effects.

## 19. Fixing Run Identity: One Business Day/Point Differs from One Attempt

A scheduler can trigger the same logical operation multiple times, especially after restarts, retries, or admin manual triggers. Distinguish:

```text
logicalJobKey = expire-pending-orders:2026-12-12:tenant-A
attemptId     = 0a6b...   (changes every attempt)
scheduleId    = production-expiry-cron
triggerSource = CRON / MANUAL / RECOVERY
cutoff        = 2026-12-12T10:15:00Z
```

A retry of the same logical operation usually retains the logical key while `attemptId` changes for tracing. When scanning the entire backlog by cutoff, there is not necessarily just one logical job per day: define identity **by business period, partition, entity transition, or batch**.

### 19.1. Job-Run Ledger

```sql
CREATE TABLE job_runs (
    run_id UUID PRIMARY KEY,
    job_name TEXT NOT NULL,
    logical_key TEXT NOT NULL,
    status TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    error_code TEXT
);

CREATE INDEX job_runs_logical_idx
    ON job_runs(job_name, logical_key);
```

If the business contract requires **one COMPLETED result per logical operation** regardless of retries, the schema usually needs additional unique/conditional constraints or a separate operation state table. **Do not** place `UNIQUE(job_name, logical_key)` directly on an attempts table if you want to record multiple attempts for the same logical key; separate `job_operations` and `job_attempts` or use an appropriate partial constraint.

### 19.2. Testing the Run Ledger Does Not Replace Business State

`job_runs.status=COMPLETED` might only mean "the job runner finished enqueueing work", not that consumers updated Inventory/Kafka. Define completion semantics and assert committed orders/outbox/provider ledger per scope. If a job fails midway, the ledger must record `FAILED/RETRYABLE` per transaction strategy rather than rolling back all trace because the business transaction failed.

## 20. Quartz: triggerJob Instead of Waiting for Real CronTrigger Times

In Quartz applications, you can keep a production-like `JobDetail` while testing **immediate execution** via the Quartz API:

```java
@Component
public class ExpireOrdersQuartzJob implements Job {
    private final ExpireOrdersRunner runner;

    public ExpireOrdersQuartzJob(ExpireOrdersRunner runner) {
        this.runner = runner;
    }

    @Override
    public void execute(JobExecutionContext context)
            throws JobExecutionException {
        try {
            runner.runOnce();
        } catch (RuntimeException ex) {
            throw new JobExecutionException(ex);
        }
    }
}
```

A job using constructor DI assumes Quartz `JobFactory`/Spring integration is properly configured. Not every Quartz configuration automatically constructor-injects this; check `SpringBeanJobFactory`/auto-configuration and create the `JobDetail` matching the application setup.

### 20.1. Triggering Quartz from JUnit

```java
@Autowired Scheduler quartzScheduler;
@Autowired JdbcTemplate jdbc;

@Test
void quartzTriggerJobRunsImmediately() throws Exception {
    JobKey key = JobKey.jobKey(
        "expireOrders", "maintenance"
    );
    assertThat(quartzScheduler.checkExists(key)).isTrue();

    // If test profile disables auto-start, start explicitly.
    if (!quartzScheduler.isStarted()) {
        quartzScheduler.start();
    }
    quartzScheduler.triggerJob(key);

    await()
        .atMost(Duration.ofSeconds(15))
        .untilAsserted(() -> {
            assertThat(readCommittedExpiredOrderCount())
                .isEqualTo(1);
        });
}
```

`triggerJob(JobKey)` requires the `JobDetail` to exist; if a `JobDetail` has no cron trigger and needs to persist standalone, declare it as a **durable job**. In real Quartz dispatch tests, use a `JobListener`/run ledger to detect completion. Checking only the expired count can PASS because another auto trigger ran; disable/control cron triggers and use dedicated fixture/run IDs.

### 20.2. Do Not Equate triggerJob with CronTrigger Semantics

`triggerJob` proves Quartz Scheduler can dispatch a job with proper `JobDetail` and `JobFactory`. It **does not prove** cron strings, time zones, misfire instructions, persisted triggers, or cluster failover. Write dedicated tests for `CronTrigger`, `getNextFireTime()`, `misfireInstruction`, JDBC job stores, and cluster behavior when part of the contract.

### 20.3. Quartz Job Concurrency

`@DisallowConcurrentExecution` on a Quartz Job class prevents concurrent executions of the **same JobDetail/JobKey** per Quartz configuration, not as a universal distributed mutex across the whole system. Test two triggers on the same job key, different job keys, and (if clustered) two scheduler instances sharing a JDBC store; verify effective behavior. Do not infer from the annotation's presence that all external off-DB effects are exactly-once.

### 20.4. Misfire Differs from Manual Trigger

If the scheduler is down at the 02:00 cron and restarts at 03:00, Quartz may apply a **misfire policy**: fire now, skip, or reschedule per configuration. `triggerJob` in a test explicitly creates a manual firing; it **does not automatically reproduce** misfire decisions. To test misfires, create an overdue persisted trigger in a controlled Quartz store/clock/setup, restart a real scheduler, and observe trigger state/results.

## 21. Spring Batch, Quartz, and @Scheduled: Different Tools, Different Test Oracles

| System | Coordination Unit | State to Verify |
| --- | --- | --- |
| Spring `@Scheduled` | Method + timer/cron registration | Tick, delegate, completion (app-defined) |
| Spring `TaskScheduler` | Scheduled Runnable/Trigger task | Future, dispatch, exception |
| Quartz | `JobDetail`, `Trigger`, `Scheduler`, `JobStore` | `JobKey`, trigger state, misfire, recovery |
| Spring Batch | `Job`, `JobExecution`, `StepExecution`, `JobRepository` | Job parameters, status, read/write counts, restartability |
| External Kubernetes CronJob | Pod/job created by cluster controller | Schedule, `concurrencyPolicy`, deadline, pod result |
| External cloud scheduler | Event/HTTP/pubsub invocation | Delivery/retry/identity, downstream idempotency |

Spring Batch `JobLauncher.run(job, params)` triggers a batch job directly; it proves batch execution and repository/steps under the setup, **not that external cron fired**. If production uses a Kubernetes CronJob, a Spring `@Scheduled` test does not replace verifying CronJob manifest/controller behavior. Choose adapter tests matching **the real deployed mechanism**, rather than forcing everything into one annotation.

## 22. When a Task Restarts Midway: Checkpoints and Resumability

A scheduled batch job might look like this:

```text
10:00:00  Trigger starts run 15
10:00:01  Job selects 100 pending orders
10:00:04  First 40 orders committed
10:00:05  Worker process crashes
10:01:00  New trigger starts run 16
```

If all 100 orders are processed in one DB transaction, a crash before commit can roll back all local DB changes. If the job commits in chunks, the 40 committed orders **do not vanish**. If the job also sent Inventory HTTP calls before crashing, provider results may have committed even though the DB transaction rolled back.

### 22.1. Choosing Resume Semantics

| Design | After Crash | Test Must Verify |
| --- | --- | --- |
| Single large transaction | Entire batch rolls back on crash | No partially committed DB rows, appropriate lock timeouts |
| Chunk transactions | Committed chunks persist | Restart does not double-process completed chunks |
| Cursor/checkpoint | Resume after last processed key | Cursor is atomically consistent with data mutations |
| Status-based retry | Scan rows not yet `EXPIRED` | No skipped rows or duplicate transitions |
| Durable workflow state | Resume via `PENDING/PROCESSING/DONE` | Lease timeout/recovery never sticks forever |
| Spring Batch `JobRepository` | `JobExecution`/`StepExecution` persisted | Restart same `JobInstance` per `JobParameters` policy |

### 22.2. Crash Tests with Checkpoints, Not Random Sleeps

To verify resuming at chunk 40/100:

1. Seed 100 rows in a PostgreSQL Testcontainer.
2. Start a separate job worker process with chunk size 20.
3. Use a test-only checkpoint after 2 chunks have committed.
4. Observe the 40 committed rows from an independent connection.
5. Kill the worker ungracefully.
6. Start a new worker with the same durable state/key and trigger recovery.
7. Assert all 100 rows finish and **each transition/outbox event occurs exactly once**.

Simply calling `runner.runOnce()` and seeing it return cleanly does not test crash/restart. If the job worker lives in the same JVM as JUnit, you cannot kill the whole JVM and continue asserting; use a separate process/container or a test seam simulating failure with explicitly documented limitations.

### 22.3. Be Careful with Persisted Cursors

Counter-example: saving `last_processed_id=40` **before** updating row 40 commits; a crash skips row 40 on restart. Conversely, committing row updates before saving the cursor can cause replay; idempotency guards handle that. Test fault injection in **both orders** of cursor/data commit to prove correctness.

### 22.4. Retrying a Job Must Not Randomly Regenerate Operation IDs

If each retry publishes an event with a new random ID for the same business transition, consumers may treat it as multiple valid events. Derive a stable event ID per entity transition or unique outbox record, keeping attempt IDs separate for tracing. For external Inventory releases, preserve the idempotency key across retries of the same logical operation.

## 23. Outbox, Kafka, and Periodic Tasks: Creating Intent in the Same Transaction

A task may mutate PostgreSQL and then publish to Kafka. No automatic distributed transaction spans both:

```mermaid
flowchart LR
    R["ExpireOrdersRunner"] --> TX["PostgreSQL transaction"]
    TX --> ORD[("orders.status=EXPIRED")]
    TX --> OUT[("outbox order.expired")]
    OUT --> PUB["Outbox publisher scheduled / event-driven"]
    PUB --> K[("Kafka broker")]
    K --> C["Downstream consumer"]
    C --> INV["Inventory release, idempotent"]
```

### 23.1. Why Not Publish Directly Inside the Transaction and Assume Synchronous Completion?

If the producer send succeeds but PostgreSQL rolls back, downstream sees an event for an order that did not actually expire. If PostgreSQL commits first and then the broker goes down, the Order is EXPIRED while the event is missing from Kafka. With a **transactional outbox**, the job writes the order transition and publish intent in the same DB transaction; the publisher retries after broker recovery. This reduces lost intents, though events can still be redelivered if Kafka ack succeeds before `published_at` commits.

### 23.2. A Test with Two Controlled Triggers

1. **Expire job trigger:** invoke the runner at cutoff T; assert Order EXPIRED and outbox event E committed.
2. **Outbox publish trigger:** drive the publisher once (or run real worker/broker); assert Kafka received E.
3. **Downstream completion:** wait for consumer to read E; assert Inventory release occurred once per operation key.

Separating these avoids waiting for two scheduled jobs to accidentally tick together in CI. When a system uses an event-driven publisher, trigger via the appropriate event/worker API rather than adding fake `@Scheduled` annotations to production just for testing.

### 23.3. Broker Failure and Recovery

When the Kafka Testcontainer is unreachable, the expire job can still commit Order + outbox if policy allows; the outbox publisher must not mark sent as successful. Once the broker recovers, the publisher re-sends the same E and the consumer handles duplicates safely via inbox/idempotency. Tests must verify committed DB/outbox, producer acknowledgment, and consumer effects separately; do not rely solely on `verify(kafkaTemplate).send(...)`.

### 23.4. HTTP Dependencies Inside a Job

If the expire job calls Inventory HTTP release, a **timeout after provider commit** is an unknown outcome: retrying preserves the old operation key, so the provider may receive two requests yet perform only one release effect. This requires a provider-side ledger or stateful Inventory test service; a WireMock stub returning 200 twice does not prove provider idempotency.

## 24. Failure Injection: Testing Boundaries Instead of Sleeping to Catch Races

A task has multiple milestones:

```text
t0  Scheduler decides task is due
t1  Job execution is dispatched
t2  Business lock acquired (if any)
t3  Database candidates selected
t4  Database transaction committed
t5  Outbox publisher picked event
t6  Kafka broker acknowledged event
t7  Downstream consumer committed effect
t8  Job-run ledger marked COMPLETED
```

Do not assume `t8` follows `t7` in an async workflow. Define `COMPLETED` per contract: "local expire pass completed" may precede "Inventory released".

### 24.1. Injecting Faults at the Exact Point

| Fault Point | Possible Outcome | What to Verify |
| --- | --- | --- |
| Before `t1` | Job has not started | No business side effects; trigger can retry |
| After `t1`, before `t2` | Execution waiting for lock | No double-run/resource starvation |
| After `t2`, before `t4` | DB transaction rolls back on crash | No orphan outbox |
| After `t4`, before `t5` | Order+outbox committed, unpublished | Publisher recovers |
| After `t6`, before published marker | Kafka has event even though DB hasn't marked published | Duplicate delivery tolerated |
| After Inventory commit, before HTTP response | Remote effect happened, job missed ack | Idempotent retry/reconciliation |
| After completion, before manual caller response | Job succeeded, manual trigger timed out | Stable logical key, no duplicates |
| Before shutdown/lease expiry | Job running, node lost | Recovery, stale-owner protection |

### 24.2. Test Seam: Signal, Block, Release

```java
interface JobCheckpoint {
    void reached(String phase, String runId);
}

final class BlockingCheckpoint implements JobCheckpoint {
    final CountDownLatch reached = new CountDownLatch(1);
    final CountDownLatch release = new CountDownLatch(1);

    @Override
    public void reached(String phase, String runId) {
        if (!"after-db-commit".equals(phase)) return;
        reached.countDown();
        try {
            if (!release.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Test never released job checkpoint"
                );
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new RuntimeException(ex);
        }
    }
}
```

This is a **test-only synchronization design**, not a built-in Spring API. Only call `checkpoint.reached("after-db-commit", runId)` **after the transactional method has returned and truly committed**, not right after `saveAndFlush()` inside the transaction. For multi-process tests, JUnit needs IPC/test endpoints receiving signals rather than a `CountDownLatch` across two JVMs.

### 24.3. Releasing Checkpoints Safely

```java
try {
    triggerInBackground();
    assertThat(checkpoint.reached.await(5, TimeUnit.SECONDS))
        .isTrue();
    assertDatabaseCommitted();
    injectFaultOrTriggerCompetitor();
} finally {
    checkpoint.release.countDown();
}
```

If a test fails before releasing the latch, the job thread can hold connections/locks and hang subsequent tests. Put bounded timeouts on checkpoints, release in `finally`, close futures/executors, and ensure fixtures belong exclusively to the test.

### 24.4. Injected Exceptions Differ from Real Network Outages

A Mockito mock `InventoryClient` throwing `SocketTimeoutException` is useful for testing retry classification; it **does not prove** TCP timeouts, TLS, DNS, connection-pool recovery, or provider commits. For network boundaries, use an HTTP stub listening on a socket or Toxiproxy/Testcontainers and identify the exact fault phase.

## 25. Spring Batch: Running via JobLauncher, Checking Real JobRepository

If the product uses Spring Batch, `JobLauncher` is the test trigger that avoids waiting for `@Scheduled`:

```java
@Autowired JobLauncher jobLauncher;
@Autowired Job expireOrdersBatchJob;

@Test
void batchJobCanBeLaunchedOnDemand() throws Exception {
    JobParameters params = new JobParametersBuilder()
        .addString("businessDate", "2026-12-12")
        .addString("testRunId", UUID.randomUUID().toString())
        .toJobParameters();

    JobExecution execution =
        jobLauncher.run(expireOrdersBatchJob, params);

    await()
        .atMost(Duration.ofSeconds(15))
        .untilAsserted(() ->
            assertThat(execution.getStatus())
                .isEqualTo(BatchStatus.COMPLETED)
        );
    assertCommittedBusinessState();
}
```

`Job`, `JobParameters`, `JobExecution`, and `BatchStatus` belong to Spring Batch. Some `JobLauncher` implementations run synchronously, others asynchronously; with async launches, reload `JobExecution` from **`JobRepository`/`JobExplorer`** rather than assuming the local object always reflects the latest changes. This is a skeleton: `expireOrdersBatchJob` and business fixtures must be provisioned, and `JobRepository` needs a datasource/schema matching the Batch version.

### 25.1. JobParameters Are JobInstance Identity

Spring Batch distinguishes `JobInstance` by job name and **identifying `JobParameters`**. Adding `testRunId=UUID` as an identifying parameter on every retry creates a **new `JobInstance`**, not a restart of the failed instance. To test **restartability**, preserve identifying parameters for the logical run and use Batch start/restart APIs per semantics; use non-identifying metadata for attempts when needed.

### 25.2. Testing JobRepository Needs a Real DB

With a PostgreSQL Testcontainer/Spring Batch JDBC `JobRepository`, you can assert `JobExecution`, `StepExecution`, read/write/skip counts, failure statuses, and persisted execution contexts across kills/restarts. In-memory test repositories/fake launchers do not prove transaction/checkpoint persistence across process restarts.

### 25.3. Do Not Equate Step Skipped with Business Already Done

A restarted job might skip a step per Batch metadata, yet external HTTP side effects prior to the crash still need idempotency. Test the true sources: DB row state, outbox records, provider ledger, and `JobRepository` status. Do not only assert `BatchStatus.COMPLETED`.

## 26. Schedule Points Tied to Business Day, Tenant, and Calendar

A "daily job" does not necessarily run at UTC midnight. For instance, a product may aggregate tenant revenue by business day in the tenant's time zone:

```text
tenant-A zone = Asia/Ho_Chi_Minh
tenant-B zone = Europe/Berlin
jobName = close-day
businessDate = 2026-12-12 (in tenant zone)
```

### 26.1. Computing Boundaries with ZonedDateTime

```java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate businessDate = LocalDate.of(2026, 12, 12);

Instant start = businessDate
    .atStartOfDay(zone).toInstant();
Instant endExclusive = businessDate
    .plusDays(1)
    .atStartOfDay(zone).toInstant();
```

The half-open interval `[start, endExclusive)` avoids `"23:59:59.999"` comparison bugs and handles 23- or 25-hour DST days in DST zones. SQL queries use `created_at >= :start AND created_at < :endExclusive`, passing `Instant`/time-zone-aware types rather than forcing all tenants into one zone.

### 26.2. BusinessDate Differs from Execution Timestamp

If daily aggregation for 2026-12-12 is delayed until 2026-12-13, `businessDate` remains 2026-12-12. Do not rely on `LocalDate.now()` when re-running a job so the business date shifts unexpectedly; manual triggers/recovery must specify the logical period explicitly. Test "catching up yesterday" using a cutoff/period argument and DB fixtures rather than turning back the OS clock.

### 26.3. Calendar Exceptions

If jobs run on month-end, business days, or holidays, a dedicated calendar service/contract is needed: business holidays, weekends, end-of-month, leap days, time zones. Tests inject a **versioned/explicitly sourced calendar fixture** to determine due periods rather than driving schedules from static assumptions. Cron only understands clock/date fields per its parser, not every business calendar.

### 26.4. Misfire and Catch-Up Policy

If the system is offline for three days, upon return it might **skip** old ticks, **fire once** to process the backlog, **run once per missed `businessDate`**, or **batch catch-up** using a wider cutoff. A test that only checks "the job runs again on startup" does not prove the catch-up policy. Seed multiple logical periods, manually trigger/recover each period, and assert the job-run ledger and business state per policy.

## 27. Testing Asynchronous Post-Job Events: Never Use Sleep as a Success Condition

When a job runs:

```text
ExpireOrdersRunner -> PostgreSQL orders/outbox
OutboxPublisher     -> Kafka
InventoryConsumer   -> external Inventory
```

A test can have three completion points: **local completion** (orders/outbox commit), **publish completion** (Kafka ack), and **downstream completion** (provider commit).

### 27.1. Awaitility on Invariants

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        assertThat(
            readCommittedOrderStatus(orderId)
        ).isEqualTo("EXPIRED");
        assertThat(
            readCommittedInventoryReleaseCount(operationKey)
        ).isEqualTo(1);
    });
```

Final conditions must read the real **source of truth**, not mock counters instead of external provider state. If Inventory is a stateless stub with only an HTTP request journal, evidence reaches only **"request sent"**, not provider effect commit.

### 27.2. Poison Events and Permanent Failures

Downstream consumers can fail due to malformed event schemas. A scheduled job that committed outbox properly may still require DLT/alerts/retries; tests should distinguish `Job COMPLETED locally` from `End-to-end completed`. If the job runner swallows exceptions and returns success, the job-run ledger/metrics must reflect partial failures per contract.

### 27.3. Avoid Premature Negative Assertions

After a manual trigger, `countEvents("order.expired")=0` within 100 ms does not prove an event will never be published. To test that no event is created for an unexpired order, wait for **expiry transaction completion** and assert no outbox record exists in the database. If the publisher has background queues, a quiescent checkpoint or meaningful observation window is needed.

## 28. Manual Trigger Endpoints: Useful When Needed, Dangerous If Exposed Externally

Some products allow operators to trigger jobs on demand (backfill, retry, maintenance). An internal API can be defined:

```http
POST /internal/jobs/expire-orders/runs
Authorization: Bearer <operator-test-token>
Idempotency-Key: expire-orders:tenant-A:2026-12-12
Content-Type: application/json

{"tenantId":"tenant-A","cutoff":"2026-12-12T10:15:00Z"}
```

The response may be `202 Accepted` with `runId` if the job runs asynchronously, or `200 OK` with `ExpirationSummary` if synchronous per contract. Do not arbitrarily pick 200 or 202 without consulting workflow semantics.

### 28.1. Do Not Accidentally Enable Test-Only Endpoints in Production

If an endpoint is strictly for integration tests, place it under `@Profile("integration")`/conditional test configuration **disabled by default in production**, with network restrictions and test-only credentials. Avoid `@Profile("!prod")` if developer/staging environments share resources you do not want arbitrarily triggered.

If manual triggering is a **real production feature**, protect it with Spring Security authorization, rate limiting, request validation, audit, concurrency control, and tenant scoping. A client must never supply an arbitrary tenant/cutoff outside its granted scope.

### 28.2. Separating Trigger Acceptance from Completion

```text
POST /runs -> 202 Accepted, runId=R
GET /runs/R -> RUNNING
GET /runs/R -> COMPLETED / FAILED / RETRYABLE
```

A test checking `202` proves the request **was accepted**, not business completion. Poll the job-run endpoint or read the committed ledger with a timeout and correlation ID; if `GET /runs/R` returns COMPLETED immediately upon enqueueing, state that clearly in the contract.

### 28.3. Manual Retries Need Idempotency Keys

A client may time out after `POST /runs` was accepted by the server, and then retry. Use a stable operation key for the same logical run, DB uniqueness/claim state, and a clear `ALREADY_RUNNING`/`COMPLETED` policy so two parallel executions are not unintentionally spawned.

### 28.4. Endpoint Unit Tests Do Not Replace Scheduler Integration

A `MockMvc` test calling a manual endpoint proves HTTP controller/security mapping in the test environment. It does not prove production `@Scheduled` or Quartz `CronTrigger` will dispatch. Separate manual API tests, runner integration, and scheduler wiring/cron tests.

## 29. Observability and Test Oracles: Which Run Processed Which Order?

For background tasks, logs often appear after the test's HTTP request has finished; tests need **correlation IDs** sufficient to attribute outcomes to the right run.

```text
testRunId          = it-20261212-7ca2
jobName            = expire-orders
logicalJobKey      = expire-orders:tenant-A:2026-12-12
runId              = 45cf...
attemptId          = 3eea...
triggerSource      = TEST_MANUAL
configuredZone     = UTC
cutoff             = 2026-12-12T10:15:00Z
startedAt          = 2026-12-12T10:15:01Z
completedAt        = 2026-12-12T10:15:01Z
selectedCount      = 4
expiredCount       = 3
skippedCount       = 1
outboxEventCount   = 3
failureCode        = null
commitStatus       = COMMITTED
```

The values above are **illustrative logs**. Chosen timestamps do not force tests to match that exact millisecond; the job-run ledger and committed state are the true outcome evidence. Do not log passwords, bearer tokens, PII payloads, or raw tenant personal data; use aliases/sanitized IDs per policy.

### 29.1. States Must Be Defined

| Status | Suggested Meaning | What Is Not Yet Inferred |
| --- | --- | --- |
| `SCHEDULED` | Trigger/run request recorded | Executor accepted it |
| `QUEUED` | Request enqueued | Task started |
| `RUNNING` | Worker claimed execution | DB business commit completed |
| `SKIPPED` | Policy skipped due to lock/no work | All rows already processed previously |
| `COMPLETED` | Scope completed per contract | Downstream async effects if not awaited |
| `FAILED` | Attempt failed permanently per policy | Zero partial committed side effects |
| `RETRYABLE` | Needs retry/recovery | Retry has run |

Do not treat these status names as a fixed API for every library; names/meanings belong to the domain, while Quartz and Spring Batch have their own status models.

### 29.2. Job Metrics Do Not Replace DB Assertions

A counter `job_runs_total{status="success"}` is useful for monitoring, yet might be incremented before commit or lost on process crash depending on implementation. Tests must verify the **run ledger / business DB / broker/provider** in critical scenarios. Metrics/traces assist diagnostics, not as a replacement source of truth for transactions.

### 29.3. Recording Expected vs. Actual Times

For cron, record **scheduled fire time**, **actual start time**, and **finished time** separately when supported by the framework. If actual start is delayed because the executor is busy, that differs from a cron time-zone calculation bug. For manual triggers, record explicit `triggerSource=MANUAL` so it is never mistaken as evidence for production cron.

### 29.4. Failure Diagnostics Must Name the Boundary

A failure report might include:

```text
SCHEDULER_DISPATCH_TIMEOUT
JOB_LOCK_NOT_ACQUIRED
DB_TRANSACTION_ROLLBACK
OUTBOX_PUBLISH_RETRYABLE
KAFKA_ACK_TIMEOUT
INVENTORY_OUTCOME_UNKNOWN
JOB_RUN_COMPLETED_WITH_WARNINGS
```

Do not map everything to "cron did not run"; if the task dispatched and the DB timed out, editing the cron expression will not fix the root cause.

## 30. CI Isolation: An Invisible Scheduler Can Pollute the Whole Suite

When Spring `@EnableScheduling` is active in a cached `ApplicationContext`, scheduled tasks can keep running **across multiple test classes** or continue while JUnit cleans up fixtures. If tests share a database, a task may expire rows before test B asserts the initial state.

| Shared Resource | Risk | Mitigation |
| --- | --- | --- |
| Spring cached context | Unexpected cron ticks | Disable via cron `"-"` in runner IT; dedicated context for wiring |
| Mutable singleton `TestClock` | Test A advance affects B | Per-test clock/context or explicit cutoff |
| `TaskScheduler` thread pool | Previous test job runs late | Cancel futures, await completion, ownership |
| Quartz JDBC JobStore | Old triggers/jobs fire | Namespace `JobKey`/group, pause/cleanup owned triggers |
| PostgreSQL orders | Job A scans test B's rows | Unique tenant/run IDs or test-owned schema, targeted selection |
| Job lock table/Redis | Stale holder/TTL affects next test | Lock namespace, controlled lease cleanup |
| Kafka topic/outbox | Late events after teardown | Event IDs, listener quiescence, isolated topic/group |
| Inventory HTTP stub | Mixed request journal across tests | Per-test stub or reset when non-concurrent |
| Spring Batch `JobRepository` | Identifying `JobParameters` collision | Unique run identity for fresh runs; stable for restart tests |
| Docker Testcontainers | Context holds stopped mapped port | Container lifetime aligned with `ApplicationContext` cache |

### 30.1. Profile Configuration Must Be Consistent

```yaml
app:
  jobs:
    expiry:
      cron: "-"
```

In runner ITs, the cron adapter does not auto-fire. If the application has **multiple scheduled jobs**, disable or isolate **all jobs that can affect test fixtures**, not just expire-orders. A housekeeping, purge, reconciliation, or outbox publisher job will still run if it has its own schedule.

### 30.2. Shared Context Tests and Mutable Resources

A `@TestConfiguration` providing a singleton `TestClock` can be reused across the same Spring context. Calling `clock.set` in one test makes all app components see the new time. With parallel tests, this is a data race on logical time. Prefer an explicit `cutoff` per invocation and dedicated contexts per distinct clock fixture when needed.

### 30.3. Safe Teardown

1. Stop accepting new manual job requests from the test.
2. Stop/pause scheduled adapters or cancel **test-owned** futures/Quartz triggers.
3. Await completion of in-flight job executions, or intentionally kill isolated worker processes.
4. Release latches/locks/fault proxies in `finally`.
5. Ensure publishers/consumers are no longer processing test events after cleanup.
6. Delete exact test-owned rows/job-runs/outbox/keys or dispose isolated containers.
7. Do not shut down shared scheduler thread pools/DB/Redis used by other tests.

`ScheduledFuture.cancel(true)` only sends an interruption request per executor semantics; **it does not guarantee remote HTTP/database operations roll back** or all side effects stop instantly. Test cleanup must rely on completion/quiescence/owner-safe isolation.

### 30.4. `@Transactional` on the JUnit Thread Is Insufficient

If a job runs on a scheduler thread, `@Transactional` on the JUnit test normally does not cover the job's transaction. Commits persist after the test and affect other classes unless cleaned up. Seed committed fixtures, observe committed state from an independent connection, and clean up exact IDs.

### 30.5. Do Not Test Production Cron on Shared Environments by Waiting

Never let CI tests connect to production or shared staging with credentials permitted to expire all orders and `sleep` waiting for the job. Use PostgreSQL Testcontainers, test tenants/namespaces, and scoped credentials; if verifying a real deployment scheduler, use an authorized smoke environment with harmless/test-owned operations.

## 31. Diagnosing Failures in Scheduled-Job Integration Tests

```mermaid
flowchart TD
    A["Test did not see expected result"] --> B{"Was trigger registered/accepted?"}
    B -->|No| C["Profile, cron '-', conditional bean, Quartz JobDetail"]
    B -->|Yes| D{"Did executor/job actually start?"}
    D -->|No| E["Pool, scheduler lifecycle, JobStore, lock, queue"]
    D -->|Yes| F{"Did business transaction commit?"}
    F -->|No| G["Clock cutoff, fixture visibility, SQL, transaction, permissions"]
    F -->|Yes| H{"Did outbox/broker/provider finish?"}
    H -->|No| I["Async publisher, Kafka, HTTP timeout, idempotency"]
    H -->|Yes| J{"Did test read the right run/state?"}
    J -->|No| K["Correlation IDs, stale context, cleanup, reader transaction"]
    J -->|Yes| L["PASS within test scope"]
```

### A. `Clock.fixed` Advanced by One Day Yet Cron Didn't Run

An injected domain `Clock` does not advance Spring's scheduler timer. If testing business expiry, invoke the runner directly with the new cutoff. To test cron, use a focused scheduler registration/dispatch test or a scheduler implementation whose clock is truly controllable.

### B. Job Didn't Run Because `cron="-"`

That is the **expected behavior** of the runner IT profile with auto-ticks disabled. If a test needs scheduler wiring, create a dedicated context enabling a test cron and observe the probe. Do not remove `"-"` from the global integration profile and let the whole suite run jobs unpredictably.

### C. Test Calls Runner Yet Order Remains `PENDING`

Check cutoff/zone, `expires_at`, status predicates, SQL queries using `NOW()` instead of cutoff parameters, uncommitted seeded data, and batch limits. An `@Transactional` JUnit test can leave fixtures invisible to job threads. Do not simply raise the Awaitility timeout when the query will never match.

### D. `@Scheduled` Ran Twice

Possible causes: multiple app instances, bean registered twice, repeatable `@Scheduled` annotations, cron + manual trigger both active, or a broken distributed lock. Log `runId`, `triggerSource`, instance ID, and lock state; assert business idempotency, not just invocation counts.

### E. Quartz `triggerJob` Shows No Result

Check that `JobDetail` exists, `Scheduler` is started, `JobFactory` injects Spring collaborators, `JobKey` group/name match, and job exception/error listeners are checked. If using a JDBC job store, inspect Quartz tables/migrations/instance IDs. `triggerJob` may dispatch asynchronously—do not assume the job finished as soon as the API returns.

### F. Job Ran Yet No Kafka Event Appeared

If the runner commits outbox and the publisher is async, trigger/await the publisher. If the broker is down, outbox may remain retryable; a Kafka ack does not mean the consumer processed it. Inspect outbox IDs, producer acks, topic/group, and consumer readiness at each boundary.

### G. Test Passes Alone, Fails Randomly in Full Suite

A cached Spring context has another cron running, a shared `TestClock` was mutated, Quartz triggers from a prior test were not cleaned up, latches held threads, or fixture IDs were not unique. Check effective config, scheduler state, job-run ledger, and test ownership before increasing timeouts.

### H. Second Run Created Duplicate Notifications/Releases

DB status guards may prevent repeat updates while outbox event IDs are non-unique or external Inventory HTTP retries create new operation keys. Check event identity per transition, inbox uniqueness, provider ledger, and logical job key. `synchronized` in one JVM does not replace multi-replica idempotency.

### I. DST Transition Day Returns Wrong Results

Check for zoneless `LocalDateTime`, `Duration.ofDays(1)` instead of calendar days, cron zones defaulting to server time, or DB `NOW()` ignoring policy time zones. Assert `[start, endExclusive)` `Instant` boundaries for business dates and next-fire logic using `ZonedDateTime`.

### J. Test Reports COMPLETED Yet Only Half the Orders Expired

The runner has batch size 100 and scanned one batch before returning; completion may mean "one batch finished" rather than "entire backlog cleared". Or a chunk transaction partially committed before a crash. Read the `runOnce` contract, job-run summary, selection cursor, and remaining rows; design tests for full backlog draining if required.

### K. Mock Time Test Passes Yet DB Dates Use Real Time

Domain code uses injected `Clock`, while SQL uses `CURRENT_TIMESTAMP` or DB triggers set `updated_at`; the time source of truth is split in two. Use explicit cutoff parameters or test the DB server clock policy separately; do not claim `Clock.fixed` controls every timestamp.

### L. Consumer Receives Late Event After Test Deleted Fixtures

A background outbox publisher/consumer was still running and cleanup ran before quiescence. Stop/cancel test-owned workers properly, wait for processing terminal checkpoints, and then clean up. Never delete shared Kafka topics/rows while other jobs are active.

## 32. Test Matrix: Controlled Triggering and Observing the Right Boundaries

This matrix prioritizes **conditions and evidence** rather than running everything as one full-flow test. Some scenarios are unit/domain; others need `@SpringBootTest`, PostgreSQL/Kafka Testcontainers, Quartz `JobStore`, or multiple worker instances.

| Code | Given | When | Then / Evidence |
| --- | --- | --- | --- |
| `TIME01` | `expiresAt=T` | Run with cutoff `T-1ns` | Order not expired |
| `TIME02` | `expiresAt=T` | Run with cutoff `T` | Order expires per inclusive policy |
| `TIME03` | `expiresAt=T` | Run with cutoff `T+1ns` | Expires once |
| `TIME04` | Order already PAID before T | Run cutoff after T | Not expired |
| `TIME05` | Two orders in different tenants | Run tenant-scoped job | Does not touch wrong tenant |
| `TIME06` | Injected `Clock.fixed(T)` | Runner reads business clock | Cutoff equals T, OS-independent |
| `TIME07` | Mutable `TestClock` at T | Advance 15 min then run | Domain logic shifts with fake clock |
| `TIME08` | SQL uses explicit cutoff | DB server clock differs | Selection follows passed cutoff |
| `TIME09` | Cron every 15 min | `CronExpression.next` | Exact next fire instant |
| `TIME10` | Daily cron zone UTC | Evaluate local/UTC day | Zone semantics accurate |
| `TIME11` | DST spring-forward zone | Compute next schedule | Policy for nonexistent hour |
| `TIME12` | DST fall-back zone | Compute next schedule | Policy for repeated hour |
| `TIME13` | Business day zone differs from UTC | Close-day job cutoff | Correct start/end-exclusive Instants |
| `TIME14` | Missed three daily runs | Controlled catch-up | Skip/fire-once/per-day per contract |
| `SCHED01` | Integration cron set `"-"` | Start test context | No auto-tick pollutes DB |
| `SCHED02` | Separate wiring context | Short test cron ticks | `@Scheduled` actually dispatches probe |
| `SCHED03` | Runner context, no cron | Call `runOnce()` | DB/outbox committed accurately |
| `SCHED04` | `TaskScheduler` available | Schedule Runnable at now | Executor dispatch/completion observed |
| `SCHED05` | Task runs longer than rate | Trigger second time | Overlap/queue/skip per policy |
| `SCHED06` | `fixedDelay` scheduler | Complete first run | Next relative to completion per framework |
| `SCHED07` | `fixedRate` scheduler | Block first run | Queue/overlap per effective pool |
| `SCHED08` | Scheduler thread throws | Dispatch job | Error captured/health/audit accurate |
| `SCHED09` | App shutdown while job running | Graceful stop | Completion/cancel state clear, no lost side effect |
| `SCHED10` | Spring context cached | Test class changes profile/clock | No reuse of out-of-scope auto-ticks |
| `DB01` | Three pending around cutoff | Run once | Correct rows updated in PostgreSQL |
| `DB02` | Expire transition successful | Commit transaction | Exactly one outbox row per transition |
| `DB03` | Outbox insert fails | Run job | Order transition rolls back with outbox |
| `DB04` | Retry same cutoff | Run twice | No duplicate transition/event |
| `DB05` | Batch size 100, 250 eligible | Run once | Processes exactly one batch per contract |
| `DB06` | 250 eligible and drain policy | Trigger repeatedly | Eventually 250 processed, no duplicates |
| `DB07` | Payment commits before expiry lock | Run expiry | Does not expire PAID order |
| `DB08` | Payment and expiry concurrent | Two transactions race | Only one valid state transition |
| `DB09` | Test fixture uncommitted | Scheduler job thread starts | Test identifies cross-thread isolation |
| `DB10` | Job DB transaction rollback | Retry | No stuck marker or orphan outbox |
| `LOCK01` | Two triggers same JVM | Hit barrier concurrently | Skip/overlap per policy |
| `LOCK02` | Two worker replicas shared DB | Fire same logical run | At most one protected effect |
| `LOCK03` | Lease expires while worker A paused | Worker B claims | Stale A cannot overwrite B if fencing required |
| `LOCK04` | Lock holder crashes | Trigger after lease timeout | Recovery does not stick forever |
| `LOCK05` | Redis/DB lock temporarily unavailable | Run job | Proper fail/retry policy, never silently runs unlocked |
| `QUARTZ01` | `JobDetail` registered | `triggerJob(JobKey)` | Quartz dispatches job without cron wait |
| `QUARTZ02` | `JobDetail` missing | Try `triggerJob` | Structured failure, no silent pass |
| `QUARTZ03` | Quartz cron + zone configured | Calculate next fire | Calendar policy accurate |
| `QUARTZ04` | Persisted missed trigger | Restart scheduler | Misfire policy applied |
| `QUARTZ05` | Clustered JDBC JobStore | Two schedulers same DB | Cluster trigger ownership accurate |
| `BATCH01` | Batch Job and fresh params | `JobLauncher.run` | `JobExecution`/Steps committed |
| `BATCH02` | Batch fails after 2 chunks | Restart same `JobInstance` | Resumes without double writes |
| `BATCH03` | Identifying params changed | Relaunch | New `JobInstance`, not called a restart |
| `BATCH04` | Async `JobLauncher` | Request returns | Await `JobRepository` completion |
| `FLOW01` | Expiry committed, Kafka down | Trigger outbox publisher | Event remains retryable |
| `FLOW02` | Kafka recovers | Trigger publisher again | E eventually acknowledged |
| `FLOW03` | Kafka ack lost after publish | Publisher retries | Duplicate message tolerated |
| `FLOW04` | Inventory commits, HTTP ack lost | Retry release | Same key, one provider effect |
| `FLOW05` | Job runner completed | Async consumer still running | Local completion distinguished from end-to-end |
| `FLOW06` | Manual endpoint accepts run | Return 202 | User polls status, does not assume immediate commit |
| `FLOW07` | Duplicate manual request same key | Trigger twice | One logical operation, attempts per policy |
| `CI01` | Clock singleton across tests | Parallel advance | Test detects isolation problem |
| `CI02` | Two test job namespaces | Run concurrently | No cross-test data cleanup |
| `CI03` | Fault before job completion | Assertion fails | Barriers released, executor/futures cleaned |
| `CI04` | Cached context + stopped Testcontainer | Next class begins | No stale DB/broker endpoint |
| `CI05` | Scheduled task unexpectedly active | Test runner IT | Guard detects unauthorized auto tick |

### 32.1. Each Scenario Must Declare Its Scope Explicitly

For each test, describe:

1. **Given:** fixture, clock/cutoff, job identity, scheduler state, and real/fake dependencies.
2. **When:** manual trigger, Quartz `triggerJob`, `TaskScheduler` one-shot, direct runner call, or real cron tick.
3. **Then at dispatch:** whether the job started/accepted the run.
4. **Then at durable state:** PostgreSQL, job ledger, outbox, Kafka, Inventory.
5. **Then on isolation:** whether resources/futures/locks still belong exclusively to the test.
6. **Not proven:** which boundaries remain untested (e.g., production cron not yet verified).

### 32.2. Grouping Suites by Cost

- **Domain/time unit (very fast):** UTC boundaries, time zones, status predicates, idempotency keys.
- **Runner + PostgreSQL Testcontainers:** transactions, outbox, batching, concurrency.
- **Scheduler-focused Spring TestContext:** cron registration, `TaskScheduler` dispatch, error handling.
- **Quartz/Spring Batch job store:** manual trigger and persisted restart semantics.
- **Fault/full-flow:** worker process kill, broker/Inventory failures, distributed locks, reconciliation.
- **CI smoke:** real schedules in an authorized test environment, logs/traces, and no unexpected shared side effects.

Good coverage is not the largest test count, but **every critical failure mode having evidence from the right boundary**.

## 33. Hands-On Exercises from Simple Runner to Multi-Component Recovery

### Exercise A — Decoupling @Scheduled from Order Expiration Logic

**Goal:** test business logic immediately without waiting for ticks.

1. Create `ExpireOrdersSchedule` that only delegates to `ExpireOrdersRunner`.
2. Runner retrieves `clock.instant()` and passes an explicit cutoff to the service.
3. Service expires only `PENDING_PAYMENT` orders with `expires_at <= cutoff`.
4. Configure the integration profile with `app.jobs.expiry.cron="-"`, ensuring no auto-running cron.
5. Seed four orders: before cutoff, exact cutoff, after cutoff, PAID before cutoff.
6. Call `runner.runOnce()` directly once.
7. Using a committed PostgreSQL reader, assert exactly two orders expired and the others are unchanged.
8. Call a second time with the same cutoff; assert no duplicate `order.expired` outbox event.

**Acceptance criteria:** no `Thread.sleep`, deterministic business cutoff, accurate committed state, and idempotent repeat invocation. Conclusion: **runner integration PASS**, cron wiring not yet concluded.

### Exercise B — Test Clock and Simulated Instants

**Goal:** test multiple instants within the same scenario.

- Use a per-test `TestClock` initialized at `2026-12-12T10:00:00Z`.
- Seed an order expiring at 10:15 UTC.
- Trigger runner at 10:00; assert still pending.
- Advance `TestClock` 15 minutes, trigger again, assert expired.
- Advance another 1 hour, trigger a third time, assert no additional event/release.
- Add a JUnit parameterized test for `T-1ns`, `T`, `T+1ns`.
- Explain why advancing `TestClock` does not make a real `@Scheduled` timer "run into the future".

**Acceptance criteria:** controlled time decisions, no global JVM clock mutation, no shared context state leakage.

### Exercise C — One-Shot TaskScheduler with Committed DB Effects

**Goal:** prove dispatch through a real scheduler executor.

1. Set up a PostgreSQL Testcontainer and committed fixtures.
2. Use `TaskScheduler.schedule(task, Instant.now())` to execute once at the earliest moment.
3. Runnable invokes the Spring runner bean and signals a `CountDownLatch` in `finally`.
4. Capture any task errors into an `AtomicReference<Throwable>`.
5. Test awaits the latch with a deadline and asserts no failure.
6. Query the DB from a fresh transaction; assert expected expired rows/outbox.
7. Close/cancel test-owned task resources.

**Acceptance criteria:** real scheduler dispatch and accurate business state. Does not yet assert the production cron string is registered.

### Exercise D — Cron and Time Zones Are Not Always 24 Hours

**Goal:** test schedule calculation decoupled from wall-clock.

1. Use Spring `CronExpression` to test next-fire for an every-15-minute schedule.
2. Parse a production cron at 02:30 in `Europe/Berlin` if the product uses that zone.
3. Check next-fire instants before/after DST transitions in a concrete calendar year.
4. Define policy for a nonexistent 02:30 day and a repeated 02:30 day, comparing against actual library behavior.
5. Build business date ranges `[startOfDay(zone), nextStartOfDay(zone))`.
6. Compare a 23/25-hour day against `Duration.ofDays(1)` on `Instant`.
7. Have a focused scheduling context with a short test cron; assert `@Scheduled` actually dispatches the probe.

**Acceptance criteria:** cron parser/zone and actual dispatch are tested **separately**, without waiting for production 02:30.

### Exercise E — Two Jobs Competing for the Same Order

**Goal:** prevent double-transitions under concurrency.

- Seed a PENDING order in PostgreSQL Testcontainer.
- Create two runner instances with transaction managers connecting to the same DB.
- Put both at a barrier and release simultaneously.
- Use `UPDATE ... WHERE status='PENDING_PAYMENT'` or a row-lock strategy.
- Assert only one status transition and one business outbox event.
- Scale fixture to multiple rows; verify `SKIP LOCKED` partitions batches reasonably.
- Add a concurrent payment updating status to `PAID`; assert no order is both PAID and EXPIRED.

**Acceptance criteria:** real DB transactions/constraints handle the race; do not use Mockito verify counts as sole evidence.

### Exercise F — Distributed Lock/Lease and Stale Worker

**Goal:** verify multiple replicas do not run outside concurrency policy.

1. Set up a shared lock store (PostgreSQL/Redis Testcontainer) and two worker instances.
2. A claims the lock and pauses at a checkpoint before business writes.
3. B triggers the same logical key; assert skip/reject/queue per contract.
4. Simulate A losing heartbeat/lease expiring.
5. B claims the lock and processes.
6. If A resumes (network pause scenario), fencing/version checks block stale writes when policy requires.
7. Use unique business keys/outbox constraints to protect even if the lock fails.

**Acceptance criteria:** lock ownership/recovery tested on a **shared real store**; a JVM `synchronized` lock is not presented as distributed proof.

### Exercise G — Quartz Manual Trigger and Separate Misfire Test

**Goal:** verify Quartz `JobDetail`/`JobFactory` without waiting for `CronTrigger`.

- Use Spring Boot + Quartz; register durable `ExpireOrdersQuartzJob` with an explicit `JobKey`.
- In the test context, do not enable production cron; call `scheduler.triggerJob(jobKey)` after the scheduler starts.
- Await `JobListener` or job-run ledger for completion; assert PostgreSQL state.
- Write another test for `CronTrigger` expression/time zone.
- If production needs misfire handling, use JDBC `JobStore` + controlled persisted past-due trigger, restart the scheduler, and inspect the misfire instruction.
- Test `@DisallowConcurrentExecution` with the same `JobKey` and document its exact scope.

**Acceptance criteria:** real Quartz dispatch evidence; do not call a manual trigger proof of misfire handling.

### Exercise H — Spring Batch Restart After Two Chunks

**Goal:** verify persisted `JobRepository` and no double-writes.

1. Start a PostgreSQL Testcontainer for business tables + Batch metadata.
2. Seed 100 orders, chunk size 20, fixed identifying `JobParameters` for the business run.
3. Start `JobExecution`, inject a checkpoint after 40 committed rows.
4. Fail/kill the worker process per test harness; query DB/`JobRepository` from an independent reader.
5. Restart the **same `JobInstance`** per Spring Batch semantics.
6. Assert 100 total rows at the end, no duplicate events, and accurate `StepExecution` counts/chunk checkpoints.
7. Run again with different identifying `JobParameters` and explain why that is a new `JobInstance`.

**Acceptance criteria:** real process restart and persisted checkpoints, rather than inferring every failure window from one successful `JobLauncher.run`.

### Exercise I — Expire Job, Outbox, Kafka, and Inventory

**Goal:** verify full flow without waiting for two scheduled ticks.

1. Set up PostgreSQL and Kafka Testcontainers, plus a stateful Inventory test provider.
2. Seed an overdue order in a committed transaction.
3. Trigger the expire runner at cutoff T; assert DB/outbox.
4. Temporarily block Kafka publishing via fault test setup; assert the event remains retryable.
5. Restore the broker and **trigger the publisher directly**; await producer ack.
6. Real consumer processes E and calls Inventory with stable operation key K.
7. Drop the HTTP response after provider commit; let consumer retry/redeliver.
8. Assert the provider has only one release effect and final Order/ledger state is accurate.

**Acceptance criteria:** do not equate invocation counts with committed effects; provide evidence in DB, broker, and provider state.

### Exercise J — CI Parallelism and Unexpected Schedulers

**Goal:** repeatable suites without cross-contamination.

- Create two test classes using distinct namespaces/runIds while sharing the Spring context.
- Enable a scheduled adapter in an explicit context and observe whether it mutates out-of-scope fixtures.
- Switch runner ITs back to disabled cron, ensuring only manual triggers execute.
- Test a mutable singleton `TestClock` to observe the race, then fix it with explicit cutoffs or context isolation.
- Fail a test mid-checkpoint; ensure `finally` releases latches and cleans up.
- Run the suite in parallel test mode and repeat multiple times in CI if the environment permits.

**Acceptance criteria:** no stray scheduled effects, no leaked threads/locks, proper ownership-based cleanup.

### Self-Check Questions

1. Why does `Thread.sleep(60_000)` not prove a job committed?
2. Does `Clock.fixed` make `@Scheduled` fire sooner?
3. What does `TaskScheduler.schedule(task, Instant.now())` prove, and what does it not prove?
4. When calling `runner.runOnce()` directly, does the test go through scheduler annotation dispatch?
5. Why should the `@Scheduled` adapter be separated from transactional business services?
6. What does configuring cron `"-"` do in Spring?
7. How do you enable a focused scheduling test without making all runner ITs auto-tick?
8. How does `Instant.now(clock)` differ from PostgreSQL `NOW()` when tests use a fake clock?
9. How do `LocalDateTime` and `ZonedDateTime` differ when testing DST?
10. How do `fixedRate` and `fixedDelay` compute the next execution time differently?
11. Does a single-thread executor necessarily run two fixed-rate tasks concurrently?
12. Why does `@Transactional` on a JUnit test not roll back commits made on a scheduler thread?
13. If a job processes in batches of 100 rows, does one `runOnce()` prove 250 rows are finished?
14. Why does `SKIP LOCKED` distribute rows yet not equal a singleton whole-job lock?
15. What risk arises when a distributed lease expires while the owner is still running?
16. How does a fencing token differ in purpose from an idempotency key?
17. Does Quartz `triggerJob(JobKey)` test misfire policies or just manual dispatch?
18. Which Spring Batch `JobParameters` define a `JobInstance`?
19. Which failure window between PostgreSQL and Kafka does an outbox solve?
20. Why does a Kafka producer ack not prove Inventory was released?
21. When a manual trigger returns 202, when can the test assert the job is COMPLETED?
22. If the job expired an Order yet the Inventory HTTP response was lost, what must retries keep stable?
23. If cleanup deletes rows as soon as the runner returns while the Kafka consumer is still running, what can happen?
24. When must a test use two worker processes instead of two threads in one JVM?

## 34. Pre-Merge Checklist for Scheduled Job Integration Tests

### 34.1. Time and Business Logic

- [ ] Distinguishes wall-clock, business clock, scheduler clock, and DB server time.
- [ ] Business logic takes an injected `Clock` or `Instant cutoff` parameter; no scattered uncontrollable `Instant.now()`.
- [ ] Tests cover cutoffs **before / equal to / after** `expiresAt` with `<=` vs `<` semantics matching the contract.
- [ ] Orders in `PAID/CANCELLED/EXPIRED` states do not undergo unauthorized transitions.
- [ ] Fake-clock tests do not claim to control `@Scheduled`/Quartz timers.
- [ ] Does not use `Thread.sleep` as proof that a job committed.
- [ ] For DB SQL, specifies explicit cutoff vs DB clock (`NOW()`) and tests the real source.
- [ ] Distinguishes Spring/Quartz 6-field cron syntax; production cron/zone verified with the parser.
- [ ] DST, local business dates, end-exclusive intervals, and special months/days considered for calendar scheduling.
- [ ] Catch-up/misfire policies when the app is offline are defined and tested separately.

### 34.2. Scheduling Adapter and Manual Trigger

- [ ] `@Scheduled` adapter is thin; runner/job transactions live in cleanly injected beans.
- [ ] Integration runner suites disable auto-ticks with cron `"-"` or an appropriate conditional adapter.
- [ ] Dedicated test verifies `@Scheduled` registration/dispatch through the real scheduler when in scope.
- [ ] `TaskScheduler` one-shot tests await a **completion signal**, not just calling `schedule()`.
- [ ] Exceptions in scheduler workers are observed via test probe, run ledger, or error reporting.
- [ ] `fixedRate` vs `fixedDelay` is properly understood without assuming guaranteed overlap.
- [ ] Manual trigger APIs are protected with authentication/authorization, namespaces, audit, and idempotency when real.
- [ ] 202 manual endpoint tests do not claim business completion before downstream work finishes.
- [ ] Direct runner invocation tests are not described as proof of cron timing.
- [ ] Does not use reflection to invoke private scheduled methods and call it a framework scheduling test.

### 34.3. Transactions, Outbox, and Idempotency

- [ ] PostgreSQL Testcontainers runs real schema/migrations and committed readers.
- [ ] Seeded fixtures are committed **before** the job runs on another thread/process.
- [ ] `@Transactional` services are called via Spring proxies or `TransactionTemplate` properly.
- [ ] Order status transitions and outbox intents commit in the same DB transaction when required by contract.
- [ ] Retrying the same logical key creates no duplicate Order transitions/outbox events.
- [ ] Event IDs stay stable per business transition; attempt IDs may vary for tracing.
- [ ] Kafka publish/consumer completion is measured separately from PostgreSQL transaction commit.
- [ ] Inventory HTTP timeouts after provider commit are treated as ambiguous outcomes, retried with stable idempotency keys.
- [ ] For batch/chunk processing, partial commits and restart cursors are tested.
- [ ] Job-run ledger `COMPLETED` has a clear semantic scope, not conflated with all downstream effects.

### 34.4. Concurrency, Locking, and Crash Recovery

- [ ] Simultaneous triggers have an explicit allow/skip/queue/reject policy.
- [ ] Concurrency tests use latches/barriers rather than sleeping to guess ordering.
- [ ] For multi-replica products, lock tests include at least two workers sharing a store.
- [ ] Does not use `synchronized` as evidence of distributed locking.
- [ ] Lease expiry, stale workers, and fencing/version policies are tested if exclusivity is needed.
- [ ] Conditional DB updates/unique constraints support idempotency even if locks fail.
- [ ] Faults after DB commit and before outbox/broker/publisher ack are placed using exact checkpoints.
- [ ] Process crash tests actually restart a worker/process when durability must be proven.
- [ ] For Spring Batch, `JobInstance` and `JobExecution` are distinguished; restarts use exact identifying parameters.
- [ ] For Quartz, `triggerJob` is distinguished from `CronTrigger`/misfires; real `JobDetail`, `JobFactory`, and `JobStore` are tested.

### 34.5. Testcontainers, CI, and Teardown

- [ ] Scheduled jobs capable of dirtying fixtures are disabled/isolated in the runner IT profile.
- [ ] Does not mutate a context-shared `TestClock` singleton across unisolated parallel tests.
- [ ] Each test has unique `testRunId`, order IDs, job-run IDs, and logical keys.
- [ ] Quartz job/trigger groups and Batch `JobParameters` do not collide across suites.
- [ ] `TaskScheduler`/Quartz futures, triggers, latches, and locks are released/cleaned up in `finally`.
- [ ] Does not stop shared broker/Postgres/Redis used by other tests.
- [ ] Spring TestContext cache and Testcontainers lifecycle align; no holding onto stopped ports/containers.
- [ ] Does not wait minutes/hours for real cron in CI; uses controlled triggers and bounded condition awaits.
- [ ] Test-wide `@Timeout` is not mistaken for a scheduler/business deadline.
- [ ] Background workers do not write into cleaned-up rows; uses quiescent checkpoints or isolated disposal.
- [ ] Does not use production DB/Redis/broker/credentials to test destructive scheduled jobs.
- [ ] Diagnostics include `runId`, cutoff, `triggerSource`, instance, selected/committed counts, failure phase, and correlation IDs.
- [ ] Secrets/PII never appear in logs, test reports, or inappropriate metric labels.

### 34.6. Evidence Boundaries Before Reporting PASS

- [ ] Unit policy tests only conclude cutoff/status logic is correct.
- [ ] Runner ITs assert **committed PostgreSQL state**, not merely return values.
- [ ] Scheduler-focused tests genuinely go through framework dispatch rather than manual method calls claiming cron works.
- [ ] Quartz/Spring Batch tests use persisted job metadata when restartability is required.
- [ ] Distributed lock tests use shared storage/cluster topology when multi-node is required.
- [ ] Full-flow Kafka/Inventory tests observe broker/provider state, not just Mockito invocations.
- [ ] **No-effect** scenarios assert after completion/quiescence or via durable invariants, not right away before the job may have run.
- [ ] Reports state clearly what remains unproven, e.g., production 02:00 cron precision, cloud scheduler SLAs, or real deployment leader election.

## 35. Summary

**Controlled triggering of scheduled tasks instead of waiting for real time** keeps integration test suites both fast and capable of proving what matters. Start by **decoupling the trigger adapter from the business runner**: cron, `fixedRate`, `fixedDelay`, Quartz, or external schedulers are merely sources requesting execution; the runner takes an explicit `Clock` or `Instant cutoff`, updates PostgreSQL/outbox transactionally, and protects business effects via idempotency.

To test **logic at instant T**, use `Clock.fixed`, `TestClock`, or an explicit cutoff and call the runner immediately. To test **framework dispatch**, use `TaskScheduler.schedule(..., Instant.now())`, a focused `@Scheduled` registration test, or Quartz `scheduler.triggerJob(jobKey)`; await completion with latches/Awaitility and verify committed state. **Do not equate** these manual triggers with proof that production 02:00 cron, time zones/DST, Quartz misfires, or Kubernetes CronJobs operate properly; those requirements need framework-specific tests.

At the data and integration layers, test failure windows across **job dispatch → DB commit → outbox publish → Kafka ack → downstream provider effect**. `@Transactional` on a JUnit thread does not roll back scheduler worker transactions; automatic `@Scheduled` can race with fixtures; distributed locks/leases do not replace row-level guards, unique outbox events, and provider-side idempotency. For multi-replica or crash recovery, use checkpoints, two-worker tests, and real Testcontainers instead of `Thread.sleep` or `verify(mock)`.

Within the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, combine **JUnit 5, Spring TestContext, PostgreSQL/Kafka/Redis Testcontainers, Spring TaskScheduler/Quartz/Spring Batch, isolated fixtures, transactions, and bounded polling**. A test suite meeting its goal answers clearly: **what triggered the task, at which cutoff, on which instance, whether time rules held, which transactions committed, which side effects remain pending, whether retries duplicate anything, and whether CI is protected from unintended ticks and background workers.**
