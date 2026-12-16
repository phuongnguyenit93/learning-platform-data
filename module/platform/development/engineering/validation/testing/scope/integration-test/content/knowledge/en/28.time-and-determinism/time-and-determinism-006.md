# Distinguishing Virtual Time from Real Time of External Dependencies

## 1. The Problem: Adjusting the Clock in Tests While Dependencies Still Run on Real Time

A learning platform lets students generate certificate download links valid for 15 minutes. The API stores the expiration timestamp in PostgreSQL, emits a `CertificateLinkCreated` event, and runs a worker that cleans up expired links. For fast tests, the team uses `Clock.fixed(...)`, then "fast-forwards" 16 minutes and expects the link to expire immediately.

Yet the test suite can still fail:

- The Spring service using the fake `Clock` sees 16 minutes have passed, whereas `WHERE expires_at <= now()` still reads PostgreSQL's real clock.
- `@Scheduled(fixedDelay = ...)` does not automatically run just because the application's `Clock` was incremented.
- Kafka/RabbitMQ, Redis, object storage, or external auth services still use their own clocks and timers.
- `Mono.delay` may run under Reactor's virtual scheduler, yet HTTP sockets and broker consumers still need real time to finish.
- WireMock configured with an 800 ms delay still holds responses for that real duration even if the test advances the application's `Clock` by an hour.
- `Future.get(200, MILLISECONDS)` expires by thread wait time, not by the business logic's fake `Clock`.
- Local machines and CI differ in time zones, latencies, scheduling, and timezone databases, making millisecond-exact assertions unstable.

Every one of these situations stems from **lumping multiple meanings of "time" together**. In integration tests, changing the application's clock does not mean you control the clocks of all dependencies.

This lesson belongs to the **Time and Determinism** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. The module teaches integration testing for real interactions across APIs, services, databases, messaging, and external dependencies, practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to create stable CI suites.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish business time (wall-clock), elapsed time (monotonic), fake clocks, virtual schedulers, and external system time.
2. Identify which dependencies read the application's `java.time.Clock` and which keep their own timers or clocks.
3. Test expiry, deadlines, cron, retries/backoff, and timeouts at the right level of virtualization.
4. Design integration tests using PostgreSQL, Kafka/RabbitMQ, Redis, HTTP/WireMock, and Testcontainers without mixing the two kinds of time.
5. Distinguish deterministic assertions on business timestamps from asynchronous assertions requiring real-time timeouts.
6. Avoid false positives caused by fake time, time zones, clock skew, transactions, and cleanup.
7. Construct a deliberate test matrix: virtual business time for speed and precision; real time at external dependencies to verify boundaries.

## 2. Map of Time Types

| Kind | Example API | Meaning | Affected When Replacing Spring `Clock`? |
| --- | --- | --- | --- |
| **Wall-clock / UTC instant** | `Instant.now(clock)` | "What time is it right now?" in UTC | Yes, **if the code actually reads that Clock bean** |
| **Local/civil time** | `LocalDate.now(clock)` and `ZoneId` | Calendar dates, local schedules, DST | Yes, when paired with the right Clock + ZoneId |
| **Elapsed/monotonic time** | `System.nanoTime()`, OS timers | Duration elapsed | No |
| **Virtual scheduler time** | Reactor `VirtualTimeScheduler` | When scheduler-managed tasks/operators fire | Only the scheduler replaced by the virtual scheduler |
| **HTTP client timeout** | connect/read/response timeout | How long to wait for network I/O | Usually no |
| **Database server clock** | PostgreSQL `now()` | DB/transaction time | No |
| **Broker timer/clock** | Kafka retention, RabbitMQ TTL | Message/partition/queue lifecycles | No |
| **External service clock** | Redis TTL, S3 URL expiry, OAuth/JWT verifier | Expiration decisions made by that service | No, unless the service provides its own test-clock mechanism |
| **Test harness deadline** | JUnit `assertTimeout`, Awaitility | Wait limit before test fails | Not affected by swapping the business Clock alone |

The table answers one foundational question: **who owns the time being observed?** If a Spring service computes a timestamp using an injected `Clock`, it can be virtualized directly. If ordering or timeouts are decided by a broker, socket, database, or library scheduler, you must either control that exact mechanism or test with real time.

### "Virtual Time" Has More Than One Form

There are two distinct mechanisms:

- **Fake/fixed/mutable Clock:** replaces the value returned when code asks "what time is it?". It never triggers any background task on its own.
- **Virtual execution scheduler:** controls both the scheduler's clock and when tasks registered on that scheduler fire. Advancing virtual time can fire many timers almost instantly, but only timers bound to that scheduler.

You cannot infer that because a service uses `Clock.fixed`, `@Scheduled`, `Thread.sleep`, `CompletableFuture`, or HTTP clients will run faster.

## 3. Running Example: Certificate Link Expiring After 15 Minutes

A system issues certificates when students finish a course:

```mermaid
flowchart LR
    API["POST /certificates/links"] --> S["CertificateLinkService"]
    S --> DB[("PostgreSQL link + expires_at")]
    S --> O[("Outbox")]
    O --> K["Kafka / RabbitMQ"]
    K --> W["Cleanup / notification worker"]
    S --> URL["Storage pre-signed URL"]
    U["Student"] --> READ["GET /certificates/links/{id}"]
    READ --> DB
    READ --> EXT["Object storage"]
```

A single link involves multiple time points:

- `createdAt` recorded by the application.
- `expiresAt = createdAt + 15 minutes` calculated by the application.
- PostgreSQL stores the timestamp in a DB column type.
- A cleanup job runs on its own scheduler.
- The broker attaches timestamps or enforces TTL/retention.
- Object storage checks URL expiration against the remote storage service's clock.
- HTTP requests have network wait timeouts.
- JUnit has a deadline to abort hung tests.

**Never assume these timestamps are synchronized or share one clock.** Define the contract explicitly: does the API reject as soon as `clock.instant() >= expiresAt`, or does the DB enforce it via `now()`? Does a link expire by application policy or by object storage URL signature? Does the cleanup worker run immediately, minutely, or eventually?

## 4. First Principle: Identify the "Time Source" of Each Decision

Before writing tests, map out dependencies:

| Decision / State | Time Source | Appropriate Test |
| --- | --- | --- |
| "Has the 7-day trial ended?" | `Clock` inside domain service | Fake Clock asserting exact boundaries |
| "Is application cache entry stale?" | Specific cache's clock/scheduler | Inject clock/scheduler if supported; else test real TTL |
| "DB finds overdue rows via `now()`" | DB clock | Pass explicit timestamp or test against real DB time |
| "Did cleanup cron trigger?" | Spring scheduler | Control scheduler/trigger or test short schedule in real time |
| "Was Kafka record deleted by retention?" | Broker config, broker log/clock | Real broker, real timeout, shortened test config |
| "Did RabbitMQ message route to DLQ after TTL?" | RabbitMQ timer/queue policy | Real broker, await event with real deadline |
| "How long did WireMock delay?" | Real server timer | Verify via HTTP client timeout with slack |
| "Has the JWT expired?" | Clock/verifier actually checking the token | Control verifier clock (if supported) or issue matching `exp` |
| "Is S3 presigned URL accepted?" | Storage clock and signing logic | Test URL against real compatible storage or dedicated seam |
| "Awaitility waits for worker completion" | Test process clock | Real wait with deadline; unaffected by fake Clock |

**Rule:** a test must state explicitly *which parts are virtualized* and *which remain real*. An integration test may intentionally mix both, as long as assertions never assume the entire system reads one shared source.

## 5. Wall-Clock vs. Monotonic Clock: Both Measure Time, Answering Different Questions

### Wall-Clock: Absolute Point in Time

`Instant.now(clock)` returns a timestamp you can store in a database, compare against `expiresAt`, print in audit logs, and emit in events. Wall-clocks are subject to clock skew, NTP adjustments, or display timezone misconfigurations.

Example:

```java
Instant createdAt = clock.instant();
Instant expiresAt = createdAt.plus(Duration.ofMinutes(15));
boolean expired = !clock.instant().isBefore(expiresAt);
```

At exact `expiresAt`, this predicate returns **expired = true**. Boundary contracts must be explicit: `now >= expiresAt` versus `now > expiresAt`.

### Monotonic/Elapsed Time: Duration Elapsed

Timeouts and latency measurements typically use an elapsed-time source like `System.nanoTime()` or OS-level timers. This source represents neither calendar dates nor wall-clock times and cannot be converted directly into an `Instant`.

```java
long startNanos = System.nanoTime();
operation();
long elapsedNanos = System.nanoTime() - startNanos;
Duration elapsed = Duration.ofNanos(elapsedNanos);
```

This value is meaningful only as the **difference between two readings** from the same monotonic clock. Never store `nanoTime` as a business timestamp or compare values across two machines.

### Why Does This Matter for Tests?

If a test advances `MutableClock` by two hours in one microsecond, the business rule "certificate expired" flips immediately; yet a 300 ms network timeout must not be treated as expired just because the Clock jumped. Conversely, `Thread.sleep(300)` does not make a `Clock.fixed` move toward expiration.

## 6. Designing a Spring `Clock` Bean as the Business Time Source

Production uses the real clock; tests swap in a controllable clock. Java 17+ and Spring Boot example:

```java
import java.time.Clock;
import java.time.ZoneOffset;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TimeConfiguration {
    @Bean
    public Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

Business service receives `Clock` via constructor:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import org.springframework.stereotype.Service;

@Service
public class CertificateExpiryPolicy {
    private static final Duration TTL = Duration.ofMinutes(15);
    private final Clock clock;

    public CertificateExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    public Instant computeExpiry() {
        return clock.instant().plus(TTL);
    }

    public boolean expired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
```

Because this code uses the Spring-injected `Clock`, tests control it. Any other spot calling `Instant.now()`, `new Date()`, or `System.currentTimeMillis()` directly still uses the system clock. Audit and standardize time sources across decision-making layers.

### Why UTC and `Instant`?

- `Instant` represents absolute points in time, reducing DST confusion.
- `Clock.systemUTC()` keeps defaults consistent between developer workstations and CI.
- `ZonedDateTime`/`ZoneId` are still required for local course schedules, though converting to `Instant` at persistence or event boundaries is preferable when schemas allow.
- A service may require a dedicated business clock and time zone; never silently rely on the test runner's default time zone.

## 7. JUnit: Using `Clock.fixed` to Test Exact Boundaries

`Clock.fixed` is the simplest choice when time does not need to advance within a test. It overrides only the clock of the object under test without touching the system clock.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class CertificateExpiryPolicyTest {

    private static final Instant T0 =
            Instant.parse("2030-01-01T12:00:00Z");

    @Test
    void expiresExactlyAtTheDeadline() {
        Clock beforeDeadline = Clock.fixed(
                T0.plus(Duration.ofMinutes(15)).minusNanos(1),
                ZoneOffset.UTC);
        Clock exactlyAtDeadline = Clock.fixed(
                T0.plus(Duration.ofMinutes(15)),
                ZoneOffset.UTC);

        var before = new CertificateExpiryPolicy(beforeDeadline);
        var at = new CertificateExpiryPolicy(exactlyAtDeadline);
        Instant expiry = T0.plus(Duration.ofMinutes(15));

        assertFalse(before.expired(expiry));
        assertTrue(at.expired(expiry));
    }
}
```

This is a **policy unit test**, not a PostgreSQL or scheduler test. It exercises two points hard to hit with real time: "1 ns before deadline" and "right at deadline".

Strength: runs instantly and independently of machine speed. Limitation: does not prove APIs, DB, or brokers apply the same rule or that background tasks have executed.

## 8. `Clock.offset` and `MutableClock`: Only Affect What Actually Reads `Clock`

`Clock.offset(baseClock, offset)` creates a clock shifted relative to a base clock. If `baseClock = Clock.systemUTC()`, it **still ticks in real time**, just shifted by the offset; thus tests are not fully deterministic. When you need to step time forward explicitly, use a test Clock holding an `Instant` in an `AtomicReference`.

Pure Java test-support example:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class MutableClock extends Clock {
    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    public MutableClock(Instant initial, ZoneId zone) {
        this(new AtomicReference<>(Objects.requireNonNull(initial)), zone);
    }

    private MutableClock(AtomicReference<Instant> current, ZoneId zone) {
        this.current = current;
        this.zone = Objects.requireNonNull(zone);
    }

    public void advance(Duration duration) {
        current.updateAndGet(value -> value.plus(duration));
    }

    public void set(Instant value) {
        current.set(Objects.requireNonNull(value));
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId zone) {
        // Share the underlying instant when changing time-zone view.
        return new MutableClock(current, zone);
    }

    @Override
    public Instant instant() {
        return current.get();
    }
}
```

`AtomicReference` makes reads, sets, and advances atomic; it **does not** synchronize entire multi-service/multi-thread workflows. If a worker reads the clock before the test calls `advance`, the worker proceeds with the older snapshot. To test exact interleavings, add latches/barriers or business state checks.

Boundary test:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class MutableClockTest {

    @Test
    void advancesBusinessTimeWithoutSleeping() {
        Instant t0 = Instant.parse("2030-06-01T00:00:00Z");
        MutableClock clock = new MutableClock(t0, ZoneOffset.UTC);
        CertificateExpiryPolicy policy = new CertificateExpiryPolicy(clock);

        Instant expiry = policy.computeExpiry();
        assertFalse(policy.expired(expiry));

        clock.advance(Duration.ofMinutes(14));
        assertFalse(policy.expired(expiry));

        clock.advance(Duration.ofMinutes(1));
        assertTrue(policy.expired(expiry));
    }
}
```

No `Thread.sleep(15 * 60 * 1000)` needed. Yet this test still **does not** expire Redis key TTLs or purge Kafka log segments via retention.

## 9. Spring TestContext: Replacing `Clock` Without Leaking State Across Test Classes

In Spring tests, you can declare a `@Primary` bean in a test configuration. For example, when `CertificateExpiryPolicy` and `TimeConfiguration` are scanned by `@SpringBootTest`:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;

@SpringBootTest
@Import(FixedClockIntegrationIT.FrozenTime.class)
class FixedClockIntegrationIT {

    @TestConfiguration(proxyBeanMethods = false)
    static class FrozenTime {
        @Bean
        @Primary
        Clock fixedTestClock() {
            return Clock.fixed(
                Instant.parse("2030-05-20T10:00:00Z"), ZoneOffset.UTC);
        }
    }

    @Autowired CertificateExpiryPolicy policy;
    @Autowired Clock clock;

    @Test
    void springServiceReadsTheInjectedClock() {
        assertEquals(
            Instant.parse("2030-05-20T10:15:00Z"),
            policy.computeExpiry());
        assertEquals(
            Instant.parse("2030-05-20T10:00:00Z"),
            clock.instant());
    }
}
```

This illustrates wiring without traversing HTTP/DB. Tests needing time to shift between methods can inject a `MutableClock` bean. However, Spring TestContext **caches `ApplicationContext` instances**; a mutable singleton `Clock` can retain an instant altered by a previous test, especially under parallel execution.

Good practices:

- Prefer immutable `Clock.fixed` with isolated configurations per test class/context.
- If sharing a mutable `Clock` across one context, reset it in `@BeforeEach`/`@AfterEach` and disable parallel execution for methods touching that clock.
- If multiple test classes need different instants, use separate configurations/contexts; use `@DirtiesContext` sparingly since recreating Spring contexts is expensive.
- Never call `TimeZone.setDefault` or alter JVM-wide system properties inside parallel tests.
- Ensure the code under test receives the right qualified Clock bean; if multiple beans exist, use `@Qualifier` or explicit clock separation.

**Note:** `@DirtiesContext` manages only the Spring context; it does not reset clocks in PostgreSQL, brokers, Redis, containers, or the CI host.

## 10. Reactor Virtual Time: Controlling the Scheduler Rather Than Only `Clock`

Some reactive flows use `Mono.delay`, `Flux.interval`, `timeout`, `delayElements`, or `retryWhen`. These are driven by a **Scheduler**, which can be swapped out with Reactor Test's `VirtualTimeScheduler`.

Pure Reactor example (`reactor-test`):

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveTimeTest {

    @Test
    void delayedMonoCompletesUnderVirtualScheduler() {
        StepVerifier.withVirtualTime(
                () -> Mono.delay(Duration.ofHours(2))
                          .map(tick -> "READY"))
            .expectSubscription()
            .expectNoEvent(Duration.ofHours(1))
            .thenAwait(Duration.ofHours(1))
            .expectNext("READY")
            .verifyComplete();
    }
}
```

This test does not wait two real hours because `Mono.delay` runs under the virtual scheduler. However, that works only when the operator/scheduler is constructed inside the setup or wired to that virtual scheduler. If the publisher was created eagerly, or uses a hardcoded/custom non-virtualized executor, the test will still wait in real time or time out.

You can replace `expectNoEvent` with `thenAwait(...)` when you only want to advance time and read results; `expectNoEvent` adds an assertion that no signal fired before the duration elapsed.

### Limits When Combining with WebClient, R2DBC, Kafka, or Real HTTP

- A virtual scheduler does not make HTTP sockets finish instantaneously.
- Reactor Netty `WebClient` and connection timeouts use their own event loops/timers rather than being driven by `StepVerifier` like `Mono.delay`.
- Kafka listeners, Redis, and databases still perform real work.
- A reactive stream containing both `Mono.delay` and `WebClient.get()` involves **two time sources**; tests can fast-forward the delay yet still must wait for real network I/O, data, and commits.
- Virtual-time unit tests make sense for pure pipeline operators; real-network integration tests need finite wall/elapsed-time timeouts to catch failures.

Never try to "fix" a failing `WebClient` test by advancing virtual time further when the HTTP connection is failing. First identify which external parts of the publisher lie outside the virtual scheduler.

## 11. `@Scheduled` and Cron: A Fake Clock Does Not Invoke Scheduled Methods

Suppose Spring defines a job:

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class CertificateCleanupSchedule {
    private final CertificateCleanupService service;

    public CertificateCleanupSchedule(CertificateCleanupService service) {
        this.service = service;
    }

    @Scheduled(cron = "0 0 * * * *", zone = "UTC")
    public void hourlyCleanup() {
        service.cleanupExpiredLinks();
    }
}
```

If the app injects `Clock.fixed` and a test advances that clock to tomorrow, Spring's scheduler **does not suddenly invoke** `hourlyCleanup()`. Cron firing depends on `TaskScheduler`/triggers and their own clock/scheduler, not by default on the business service's custom `Clock` bean.

### Separate the Two Concerns to Verify

1. **Cleanup rules:** Given a controlled timestamp, does the service select and delete the right expired links? Tests can invoke the service directly with a fake Clock and real DB, ensuring queries receive an explicit "now" instant.
2. **Scheduler adapter:** Does the trigger actually invoke the service on the configured schedule, with proper timezone, concurrency, and lifecycle? Test separately with a controllable scheduler or a short test interval on a real scheduler with a deadline.

Never use `Thread.sleep(3600000)` to wait for an hourly cron. Integration tests can trigger the scheduler adapter explicitly, while cron expressions are verified separately via next-execution calculations.

### Do Not Call the Service Directly and Claim the Scheduler Works

Calling `cleanupService.cleanupExpiredLinks()` through a Spring bean proves **business cleanup** and DB integration. It does not prove `@Scheduled` fired. Name and scope tests accurately to avoid false positives.

## 12. Synchronizing Virtual Clock with PostgreSQL: The Most Common Trap

When a service calculates `expiresAt` with a fake Clock while SQL queries use PostgreSQL `now()`:

```sql
SELECT id
FROM certificate_links
WHERE expires_at <= now()
  AND status = 'ACTIVE';
```

`now()` belongs to the **database server**, not Spring's `Clock`. Advancing the app Clock from `2030-05-20` to `2030-05-21` does not change `PostgreSQLContainer`'s `now()`. Tests assuming the two clocks stay in sync draw false conclusions about cleanup logic.

### Approach A: Pass an Explicit `asOf` Instant into the Query

Instead of letting SQL read its own clock, have the service read the injected Clock and pass it as a parameter:

```java
public int expireLinks() {
    Instant asOf = clock.instant();
    return repository.markExpiredAsOf(asOf);
}
```

Example SQL:

```sql
UPDATE certificate_links
SET status = 'EXPIRED'
WHERE expires_at <= :asOf
  AND status = 'ACTIVE';
```

This fits **application-clock business expiration** especially well. Tests advance `MutableClock`, invoke the Spring service, and inspect committed rows in real PostgreSQL; the database simply compares the parameter against the column without needing OS clock manipulation.

### Approach B: Use the DB Clock as the Source of Truth

When business rules dictate the DB is the source of truth (e.g., server-recorded transaction instants), keep real `now()` semantics or design a database injection seam. Seed fixture timestamps safely in the past or future relative to the DB clock instead of waiting 15 minutes:

```sql
-- Fixture: link already expired relative to the current DB clock.
INSERT INTO certificate_links (id, expires_at, status)
VALUES (:id, now() - interval '1 hour', 'ACTIVE');
```

To test "not yet expired", seed `expires_at = now() + interval '1 hour'`. Never assert millisecond differences between app and DB; clock skew, precision, and transaction snapshots separate the two.

### Distinguishing PostgreSQL `now()` and `clock_timestamp()`

In PostgreSQL, `now()`/`CURRENT_TIMESTAMP` are fixed to **transaction start time**; their value does not advance across statements within the same transaction. `clock_timestamp()` returns real wall-clock time at invocation (and can advance within a transaction).

If a test holds a transaction open and expects `now()` to advance after `Thread.sleep`, that is a **misunderstanding of PostgreSQL semantics**, not a bug in Spring's `Clock`.

## 13. `@Transactional` in Integration Tests Alters Time Observations

A Spring test method annotated with `@Transactional` typically rolls back at test completion. This hides two bugs:

- Fixtures inserted on the test thread remain uncommitted and invisible to other workers/HTTP server threads; the test mistakenly thinks "expired cleanup did not run".
- Workers run in independent transactions and commit real results while the test rolls back the fixture, leaving orphaned state or foreign-key errors.

A cleanup-job integration test should:

1. Seed committed fixtures through application transactions.
2. Persist `expiresAt` under a clear contract (app-clock or DB-clock).
3. Trigger the service/scheduler within the scope under test.
4. Wait for async worker completion with a real timeout if asynchronous.
5. Query the DB after commit via an independent transaction/connection.
6. Clean up by exact fixture ID rather than `deleteAll()` on a shared database.

**Never use test-managed rollback as an oracle to prove worker transaction rollback.** They are two separate transactions.

### Boundary Matrix Example

| Fixture `expiresAt` | Clock `asOf` | Expectation |
| --- | --- | --- |
| `2030-01-01T09:59:59Z` | `2030-01-01T10:00:00Z` | Expired |
| `2030-01-01T10:00:00Z` | `2030-01-01T10:00:00Z` | Expired if predicate is `<=` |
| `2030-01-01T10:00:00.001Z` | `2030-01-01T10:00:00Z` | Not yet expired |
| `2030-01-01T11:00:00Z` | `2030-01-01T10:00:00Z` | Not yet expired |

When PostgreSQL stores timestamps at microsecond precision while Java `Instant` holds nanoseconds, avoid 1 ns differences in **DB persistence assertions** if the schema/driver rounds or truncates. Put 1 ns checks in policy unit tests; in integration tests, pick offsets matching stored precision or verify the exact conversion rules required.

## 14. Kafka and RabbitMQ: Brokers Do Not Use the Application's Fake Clock

### Kafka

Kafka records carry a timestamp; depending on topic config, it reflects producer `CreateTime` or broker `LogAppendTime`. Retention, segment cleanup, broker management, and consumer offsets do not speed up just because Spring's fake `Clock` advances.

- `retention.ms` is enforced by the broker on log/segment lifecycles; never assume records vanish at the exact configured millisecond.
- Consumer/listener error-handler retries use client/runtime schedulers, backoffs, and clocks—rarely the business `Clock` bean.
- `KafkaTemplate.send(...).get()` confirms only producer send results; it does not wait for consumer processing or DB commits.
- Tests evaluating payload `eventTime` can test expiry logic with a fake `Clock`, while **broker retention** must be verified separately against a real broker.
- Two Kafka consumers sharing a group ID steal partitions, flaking on overlapping fixtures; isolate topic/group namespaces per test.

### RabbitMQ

RabbitMQ TTL and dead-lettering are broker-managed policies:

- `x-message-ttl` and per-message expiration run on the broker's real-time timers.
- Nack/requeue/retry queues with TTL have their own lifecycles and routing.
- Advancing Spring's `MutableClock` does not route messages to a DLQ immediately.
- Dead-lettering does not happen at an exact instant assertable via `Thread.sleep(100)`; wait with a bounded timeout and observe the target queue/event.

### Two Different Tests

| Objective | Time Source to Control |
| --- | --- |
| Consumer rejects event whose `expiresAt` passed per app policy | Fake Clock in consumer; isolated event timestamp fixture |
| Broker deletes records via retention or routes messages via TTL/DLQ | Real broker timers/clocks and real test timeouts |
| Application-managed backoff with injectable scheduler | Virtualize scheduler **only if backed by that implementation** |
| Broker, plugin, or external library backoff | Configure short test durations and observe in real time |

For retry libraries lacking an injectable scheduler, inspect their actual timing mechanism and configuration before deciding between virtual time and real time.

## 15. Redis TTL and Caches: Test the Actual Expiration Owner

Redis TTL is managed by the Redis server. If the application executes:

```text
SET certificate:abc payload EX 900
```

those 900 seconds are enforced by Redis. Changing `Clock` in Spring does not reduce `TTL certificate:abc` by 900 seconds. Conversely, if a cache is an in-app map checking `expiresAt` via `Clock`, a fake `Clock` works.

Three testing options:

1. **Application expiry logic:** store `expiresAt` and test with fake `Clock`, independent of Redis TTL.
2. **Real Redis TTL:** configure a short TTL in test config, query real Redis via Testcontainers, and await key disappearance within a real timeout.
3. **Combined:** test business policy and Redis eviction separately; in end-to-end tests, set deadlines/buffers accommodating both timers.

Do not test Redis TTL by assuming `Thread.sleep(900)` guarantees deletion at an exact moment. Redis expires keys per server semantics and query commands; measure outcomes by polling keys/TTLs within a deadline.

Client-side caches can have their own schedulers/clocks separate from Redis. Check which clock/ticker `Caffeine`/Ehcache/custom caches use in your exact version rather than assuming every cache obeys the `Clock` bean.

## 16. HTTP/WireMock: Fixed Delays Are Real Time

Slow WireMock responses are a reliable way to test real HTTP client timeouts.

Example:

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.Test;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;

class HttpClockBoundaryTest {

    @Test
    void fakeBusinessClockDoesNotSkipSocketTimeout() {
        WireMockServer stub = new WireMockServer(options().dynamicPort());
        stub.start();
        try {
            stub.stubFor(get(urlEqualTo("/catalog/slow"))
                    .willReturn(aResponse()
                            .withStatus(200)
                            .withFixedDelay(1000)
                            .withBody("late")));

            var transport = new SimpleClientHttpRequestFactory();
            transport.setConnectTimeout(250);
            transport.setReadTimeout(250);

            RestClient client = RestClient.builder()
                    .baseUrl(stub.baseUrl())
                    .requestFactory(transport)
                    .build();

            assertThrows(ResourceAccessException.class,
                    () -> client.get()
                            .uri("/catalog/slow")
                            .retrieve()
                            .body(String.class));

            stub.verify(1, getRequestedFor(
                    urlEqualTo("/catalog/slow")));
        } finally {
            stub.stop();
        }
    }
}
```

This is a minimal HTTP integration test using Spring `RestClient` (Spring Framework 6.1+/Boot 3.2+ compatible) and WireMock. The test itself needs no `Clock` because it verifies **transport timeout**, not business expiry.

To demonstrate that a fake clock has no effect, you could inspect `MutableClock` in a service before/after the call; the HTTP client still enforces its real timeout. Never use sleeps inside tests to measure durations. Assert **the exception, request journal, and finite bounds**, never "must take exactly 250 ms" in CI.

### Important Details

- Stub delay must significantly exceed the read timeout to avoid boundary races.
- Timeout settings must apply to **the exact HTTP client bean** invoked; WebClient, Feign, and JDK `HttpClient` expose distinct timeout APIs.
- If retries are enabled, multiple HTTP attempts can fire. When testing pure transport timeouts, disable retries or assert the exact retry budget.
- `Future.get(timeout)` bounds only how long the calling thread waits; it does not replace connect/read timeouts.
- For streaming responses, headers and bodies can have separate timeout semantics; inject faults in the intended phase.
- `WireMockServer` needs dynamic ports and clear ownership; never reset or stop a server shared with another test.

## 17. Toxiproxy and Real Connections: Network Delays Cannot Be Fast-Forwarded by `Clock`

Toxiproxy injects latency, bandwidth caps, packet loss, or connection resets between the application and a dependency. Proxy toxics affect traffic traversing the proxy in real time.

```mermaid
flowchart LR
    A["App with fake Clock"] --> P["Toxiproxy: 500 ms latency"]
    P --> R["Redis / Catalog / DB"]
    C["JUnit + Awaitility"] --> A
```

Even if `MutableClock` jumps a full day, network packets do not cross the proxy any faster. Depending on the toxic, HTTP/JDBC clients may time out before receiving data.

Test organization rules:

- Use a test-owned proxy/container; never inject toxics onto network paths shared across tests.
- Confirm the application actually routes **through the proxy**, not directly to the dependency.
- Verify a healthy baseline before injecting faults; enable toxic; invoke the target request; remove toxic in `finally`; verify recovery.
- Assert exceptions, request counts, transaction states, and business outcomes rather than measuring wall-clock timings alone.
- To test a 60-second retry policy when CI cannot wait, put the retry policy/scheduler behind a controllable seam rather than shifting business clocks to fake socket timeouts.

## 18. External Authentication and Object Storage: The Verifier's Clock Decides

JWTs carry `iat`, `nbf`, and `exp` claims. A token minted by a service using a fake `Clock` will not necessarily be accepted by another verifier; verifiers use real time and their own clock-skew tolerance.

Example:

- Service A mints a token with `exp = 2030-01-01T11:00Z` using `Clock.fixed`.
- Service B runs in another year per real wall clock, rejecting the token as expired or not yet valid.
- Tests using `@WithMockUser` bypass JWT parsing/validation entirely and can pass falsely with respect to token expiry.

Solution: test **token issuers** and **verifiers** at the appropriate boundaries. For verifiers supporting clock injection or time overrides, test boundaries deterministically. Against real external auth systems, issue short-TTL test tokens or test claim validation at the component level; never assume changing one service's `Clock` changes the IdP or JWT decoder's clock.

Similarly, S3-compatible presigned URLs can be rejected based on signatures, lifetimes, clock skew, and the storage server's clock. A fake `Clock` in the URL-issuing service **does not** make MinIO/S3 trust that timestamp. Separate:

1. Application URL lifetime calculation logic.
2. Actual SDK signing logic.
3. When real storage accepts vs. rejects the URL.

Storage integration tests must clarify whether they use MinIO/Testcontainers, a real AWS endpoint, or a mock; never use a fake `Clock` to claim a remote storage service expired a URL.

## 19. Retries, Backoff, and Circuit Breakers: Who Owns the Scheduler?

Resilience4j, Spring Retry, Reactor Retry, and HTTP clients maintain distinct retry timers. Some support injecting a scheduler, while others rely on executors, sleeps, or internal library timers.

| Operation | Typical Time Source | Appropriate Test |
| --- | --- | --- |
| Business rule "do not retry after 15 minutes" | App Clock or job timestamp | Fake Clock + policy oracle |
| Backoff between HTTP attempts | Retry library scheduler/thread | Short test config or injectable scheduler |
| Circuit breaker OPEN for 30 seconds | Library's CircuitBreaker state/clock | Inspect real config/state; virtualize only if API supports |
| Kafka retry topic delay | Broker/consumer processing | Real broker + bounded wait/poll |
| RabbitMQ delayed queue | Broker TTL/plugin | Real broker + real time |
| Overall request deadline | HTTP client/operation timeout | Real timeout + attempt count assertions |

**Do not infer from the name `TimeLimiter` that it uses the business `Clock`.** A time limiter can complete a `Future` with `TimeoutException` while the underlying network task keeps running; cancellation does not guarantee I/O or transactions halted. Advancing a fake `Clock` only affects deadline calculations if the implementation was explicitly written to use it.

### Distinguishing Logical Duration from Physical Wait

Suppose `Retry` allows three attempts with 100 ms backoff. Tests can verify:

- The "should retry?" decision via a policy unit test with fake time.
- Spring AOP/wiring and attempt counts via WireMock in real time with short backoff configs.
- Scheduling mechanics via a virtual scheduler if the library supports it.
- Side effects (DB/outbox) after retries via independent queries and Awaitility.

Do not collapse all four goals into one assertion that "the test finishes under 300 ms".

## 20. Awaitility, `Future`, and Test Timeouts: Waiting for Real External Conditions

When a dependency lies outside virtual clocks, tests must wait for an observable state with a finite deadline. `Awaitility` and `CompletableFuture.get(timeout)` normally use the test process's real wait time.

Example where a worker processes an event and updates PostgreSQL:

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;

await()
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        CertificateJob job = repository.findByJobId(jobId).orElseThrow();
        assertEquals("COMPLETED", job.getStatus());
    });
```

`CertificateJob` and `repository` belong to the illustrative application. This is an **oracle for asynchronous completion**, distinct from the business expiry predicate. You can use a fake `Clock` to make the job eligible, then wait for the real worker/broker/DB commit.

### Coordinating the Two Clocks

```text
1. Seed fixture and commit to DB.
2. MutableClock.advance(15 minutes) to change business eligibility.
3. Explicitly trigger job or publish event if within scope.
4. Awaitility waits for DB/consumer result up to 10 REAL seconds.
5. Assert final data by fixture ID and clean up resources.
```

In tests using a virtual scheduler, calling `thenAwait` can make virtual operators emit immediately, yet an `Awaitility` loop waiting on a real DB still uses real time. Never mix time sources inside the same deadline comparison without knowing each component's exact clock.

## 21. Time Zones, DST, and Clock Skew: Bugs Fake Time Still Must Cover

**Absolute instants** should be stored and transmitted as `Instant` or explicit UTC formats. Yet business rules like "exam opens at 8:00 local time" also require an explicit time zone.

### Different Time Zones Yield Different Results

```java
import java.time.*;

Instant event = Instant.parse("2030-03-31T00:30:00Z");
LocalDate londonDate =
    event.atZone(ZoneId.of("Europe/London")).toLocalDate();
LocalDate vietnamDate =
    event.atZone(ZoneId.of("Asia/Ho_Chi_Minh")).toLocalDate();
```

Two regions can fall on different local dates/times; DST transitions create **non-existent** or **repeated** local hours in some zones. `LocalDateTime` alone cannot determine a unique `Instant` in a DST-observing zone.

### Required Test Cases

- Exactly at `expiresAt`.
- 1 second (or schema-supported precision unit) before/after expiry.
- Across midnight in the tenant's time zone.
- Across month-end and leap-year boundaries.
- DST gap/overlap cases when serving DST-observing zones.
- Small clock skew between issuer and verifier if contract allows tolerance.
- On DB/serialization layers, verify offsets, precision, and real JDBC mappings.

Never mutate the JVM default time zone and forget to restore it; parallel tests read the same global setting. Pass `ZoneId` as a parameter or immutable bean instead of calling `TimeZone.setDefault` in parallel suites.

## 22. Isolating Clocks and Schedulers in CI

Virtual time speeds up tests, yet introduces shared mutable state if misused.

Risks:

- A singleton `MutableClock` gets `advance(1 day)` in test A while test B computes a token TTL.
- Reactor `VirtualTimeScheduler` or scheduler hooks are reset while another reactive test is still running.
- Spring context cache retains a Clock advanced by a previous method.
- Test A stops an executor, scheduler, or container that test B still uses.
- Test picks a fixed date too far away, causing real dependencies to reject JWTs or pre-signed URLs.
- Test alters OS time or system-wide timezone on a shared CI runner.
- JUnit `@Timeout` expires, yet background work keeps running and writes to fixtures after teardown.

### Controls

1. Never alter OS clocks, NTP, or host-wide timezones for ordinary integration tests.
2. Scope clock/scheduler ownership per test or Spring context; reset on teardown and avoid parallel execution on shared mutable state.
3. When sharing servers/containers, give each test its own run ID, tenant ID, event ID, and topic/group/queue.
4. Keep the Spring context alive at least as long as any active executors/clients using it.
5. Reusing containers requires cleaning namespaces and leftover state; a fake `Clock` does not reset Redis, Kafka, or the DB.
6. Separate test harness deadlines from business deadlines; real timeouts must be finite to avoid hanging CI.
7. On failure, log fake time, real time, zone, test ID, and dependency endpoints (masking sensitive data).

**Never treat `@ResourceLock` as a distributed lock.** It is scoped to the current JUnit JVM/launcher execution; two Gradle worker processes or two CI shards can still collide on shared external resources. Across multi-process runs, enforce true resource isolation.

## 23. Matrix for Coordinating Fake Time and External Real Time

| Scenario | App Clock | External Dependency | Primary Oracle | What Must Not Be Assumed |
| --- | --- | --- | --- | --- |
| Certificate expiry policy | Fixed/mutable | None needed | Boundary predicate | Does not prove DB cleanup |
| Spring service + explicit Postgres `:asOf` | Mutable | Real PostgreSQL | Row status after commit | DB `now()` did not jump |
| SQL `expires_at <= now()` | No fake needed | Real PostgreSQL | Query results with past/future fixtures | `now()` advances within same tx |
| Reactive `Mono.delay` | Virtual Scheduler | No I/O | Signal after virtual delay | Network finishes instantaneously too |
| HTTP read timeout | Unrelated | Real WireMock delay | Exception + request count | Fake Clock causes socket timeout |
| Redis TTL | Unaffected | Real Redis | Key expires within real deadline | Redis clock follows Spring Clock |
| RabbitMQ TTL/DLQ | Unaffected | Real RabbitMQ | Message reaches expected DLQ | Fake Clock triggers TTL |
| Kafka retention | Unaffected | Real Kafka | Log/retention per policy | Record disappears at exact `retention.ms` |
| Scheduled cleanup job | Mutable (eligibility) | Real scheduler or manual trigger | Service picks rows and adapter fires | `Clock.advance` runs cron automatically |
| OAuth/JWT expiry | Can fake issuer | Real verifier | Token valid/expired per verifier | Issuer clock == verifier clock |
| S3/MinIO presigned URL | App Clock for lifetime | Real storage service | HTTP GET accepted/rejected | Storage uses issuer's fake clock |
| Distributed async workflow | Fake Clock for business rules | Real DB/broker/worker | Final state by ID + Awaitility | Callbacks finished when test clock jumped |

## 24. Practice Exercise: Certificate Links and Cleanup Worker

### Context

`CertificateLinkService` generates links with a 15-minute TTL and writes `expiresAt` to PostgreSQL. The API returns `linkId` and `expiresAt`. An hourly cleanup job purges expired links; once expired, downstream downloads are denied and the outbox emits `CertificateLinkExpired`. Some links point to MinIO pre-signed URLs; Redis caches metadata keys for 15 minutes.

### Design the Contract First

1. Application rule: link expires when `clock.instant() >= expiresAt`.
2. Source of truth: `expiresAt` is stored as a UTC timestamp; SQL cleanup accepts `:asOf` from the service's Clock.
3. Scheduled adapter: sole job is calling the cleanup service; trigger has its own separate test.
4. Redis TTL: server eviction behavior, **not** the authorization authority when business policy relies on PostgreSQL.
5. Pre-signed URL: storage service enforces its own expiry policy, verified at a real compatible MinIO/S3 boundary.
6. Outbox: one `CertificateLinkExpired` event per link per contract; consumer is idempotent.

### Implementation Steps

1. Register production `Clock` bean as `Clock.systemUTC()`.
2. Inject `Clock` into `CertificateLinkService` and `CertificateExpiryPolicy` instead of calling `Instant.now()` directly.
3. Test the policy with `Clock.fixed` before, at, and after expiry.
4. Test PostgreSQL integration via Testcontainers: committed fixtures, query `expires_at <= :asOf`, assert final committed state on an independent connection.
5. Test the scheduled adapter triggering the service via a controlled scheduler/test trigger; **never** wait one real hour.
6. Test Redis TTL on a Redis container: configure a short test TTL, poll until the key disappears within a real deadline, without advancing `Clock`.
7. Test HTTP timeout with a WireMock fixed delay exceeding the HTTP client read timeout; assert exception and request journal.
8. Test broker events: emit `CertificateLinkExpired` over real Kafka/RabbitMQ and verify consumer side effects post-commit using Awaitility.
9. Test MinIO/S3 URLs against a real storage endpoint if in scope; check token/signature expiry on the storage service's clock, avoiding conflicting fake clock jumps.
10. Run test methods/classes in parallel with isolated Clocks, fixtures, and consumer namespaces; never reset shared schedulers or stop shared containers mid-run.
11. Log `testRunId`, `linkId`, `clock.instant()`, and real `Instant.now()` to distinguish both sources without leaking signed URLs.
12. Clean up only DB rows, topics/groups/queues, Redis keys, and object prefixes owned by the test.

### Given–When–Then

| Case | Given | When | Then |
| --- | --- | --- | --- |
| Policy before expiry | `T0 + 14m59s` | Check access | Valid |
| Policy at expiry | `T0 + 15m` | Check access | Denied |
| PostgreSQL explicit time | Row `expiresAt=T0+15m`, app `asOf=T0+16m` | Cleanup service | Row `EXPIRED` committed |
| PostgreSQL clock independence | App fake Clock advances, query uses `now()` | Query directly | Outcome follows real DB clock |
| Scheduled adapter | Test scheduler triggers | Run adapter | Service called exactly once |
| Redis TTL | Key with 1–3s test TTL | Poll Redis | Key disappears in real time |
| HTTP delay | WireMock delay 1s, client timeout 250 ms | HTTP call | `ResourceAccessException` or mapped timeout error |
| Kafka/Rabbit event | Event with isolated `linkId` | Publish | Consumer commits side effect for ID |
| MinIO URL | Presigned URL with short real lifetime | GET before/after expiry | Matches storage verifier behavior |
| CI isolation | Two tests with dedicated clocks/IDs | Run in parallel | Neither reads the other's clock or state |

### Self-Check Questions

1. How does `Clock.fixed` differ from `VirtualTimeScheduler` in ability to trigger tasks?
2. Why does `Clock.advance` not trigger `@Scheduled` methods?
3. Why does `now()` in PostgreSQL not advance within a single long transaction?
4. Does replacing Spring's `Clock` affect Redis TTL?
5. Why does WireMock `withFixedDelay` not run faster when advancing a fake `Clock`?
6. When `StepVerifier` fast-forwards two hours, does `WebClient` automatically receive an HTTP response?
7. What is the difference between testing app `expiresAt` and testing Kafka retention?
8. When using a `JWT exp` minted by an issuer's fake `Clock`, what problem can a real verifier encounter?
9. How do you test SQL expired-link queries without waiting 15 real minutes?
10. Why does Awaitility still need a real-time deadline when workers use Kafka/PostgreSQL?
11. When a test has `@Transactional`, why do workers fail to see uncommitted fixtures?
12. Why should you never compare `Instant.now(clock)` directly with `System.nanoTime()`?
13. Is a 1-nanosecond unit boundary test around expiry appropriate against a microsecond-precision PostgreSQL column?
14. What risk does a mutable singleton `Clock` in Spring TestContext cache pose under parallel runs?
15. How do you separate a real network timeout bug from an expiry logic bug using fake time?

## 25. Workflow for Diagnosing a Flaky Time-Related Test

When a test fails, answer in order:

1. **Which decision failed?** Business expiry, cron trigger, retry backoff, network timeout, DB query, broker TTL, or test harness timeout?
2. **Which component owns the clock?** Spring bean, Reactor scheduler, database, Redis, RabbitMQ, Kafka, HTTP client, or test framework?
3. **Was the Clock injected in the right place?** Check constructors/qualifiers, direct `Instant.now()` calls, and hardcoded schedulers.
4. **Are multiple clocks drifting apart?** Log the app's fake instant and DB/server instants separately.
5. **Is a real dependency still running?** Inspect threads, pending `Future`s, retry queues, broker lag, and transaction states.
6. **Did precision or timezone change the result?** Check UTC, DB timestamp column types, and DST.
7. **Did the fixture commit?** Query from an independent worker/server transaction.
8. **Does the test use sleeps and tight thresholds?** Switch to observable conditions with sensible deadlines.
9. **Did a prior test leak state?** Check `MutableClock`, scheduler hooks, Spring contexts, Redis keys, Kafka offsets, topics, and object prefixes.
10. **Should the target be tested virtually or for real?** Split into a policy test and a boundary integration test if checking two time sources at once.

### Symptom Table

| Symptom | Common Possibility | First Check |
| --- | --- | --- |
| Fake Clock advances yet SQL unchanged | Query uses DB `now()` | Actual SQL and bind parameters |
| `@Scheduled` does not run after advance | Scheduler uses its own clock/timer | `TaskScheduler` and trigger |
| Reactor test hangs | Scheduler created before virtual setup; real I/O unfinished | Operator setup and HTTP clients |
| Redis key still exists | Real Redis server TTL | TTL query / Redis server time |
| Rabbit DLQ empty | Broker-driven TTL/dead-lettering | Queue policy, acks, exchange bindings |
| Kafka record still present | Broker retention/segment policy | Topic config and segment cleanup |
| Unexpected JWT failure | Issuer/verifier clock skew or `exp`/`nbf` | Verifier clock and allowed skew |
| S3 URL fails at fake timestamp | Storage verifier uses different clock | Actual signing time and service clock |
| Timeout test passes yet DB row appears later | `Future` timeout did not cancel worker/DB tx | Worker logs and post-deadline side effects |
| Passes locally, fails in suite | Shared `MutableClock`/context/scheduler or fixture | Context lifecycle and parallelism |
| Fails by 1 ns in DB test | JDBC/PostgreSQL precision conversion | Column type, rounding/truncation |
| Needs multi-minute waits | Using real time for pure business policy | Separate Clock policy test, trigger manually |

## 26. Pre-CI Review Checklist

- [ ] Every time-dependent decision documents **which clock/timer owns it**.
- [ ] Wall-clock, elapsed/monotonic time, and virtual schedulers are kept distinct.
- [ ] Business services use an injected `Clock` instead of scattered `Instant.now()` calls.
- [ ] Timezone/UTC rules are explicit; DST and boundary cases are tested where relevant.
- [ ] Unit/component tests use `Clock.fixed` or `MutableClock` for expiry/eligibility.
- [ ] Spring TestContext does not unintentionally share a mutable `Clock` across parallel tests.
- [ ] A fake `Clock` is never assumed to trigger Spring `@Scheduled`.
- [ ] Reactor virtual schedulers are used only for timers/operators genuinely virtualized.
- [ ] PostgreSQL `now()`/`CURRENT_TIMESTAMP` are understood as transaction start time.
- [ ] DB tests seed committed fixtures and assert post-commit via independent transactions.
- [ ] Query `:asOf` parameters are read from the domain service's actual `Clock`.
- [ ] Redis TTL, Kafka retention, RabbitMQ TTL, and object storage expiry are verified against their real service clocks.
- [ ] HTTP/Toxiproxy/WireMock timeouts are tested at real network boundaries.
- [ ] Cancellation/`TimeLimiter` is not confused with aborting I/O or rolling back DB transactions.
- [ ] Awaitility/`Future`/JUnit timeouts use finite deadlines over observable states.
- [ ] Long `Thread.sleep` calls or tight timing assertions are never used to "wait" on externals.
- [ ] Fixtures use isolated IDs and test/run-scoped topics, groups, queues, cache keys, and object prefixes.
- [ ] Containers, contexts, executors, schedulers, and background tasks have consistent lifecycles.
- [ ] CI logs record both business clock and real clock without leaking secrets/tokens.
- [ ] Virtual-time policy tests and real-time external-dependency tests have clear names and scopes.

## 27. Summary

**Virtual time controls only the components that actually read the replaced clock or scheduler.** `Clock.fixed` and `MutableClock` let you test expirations, time rules, zoned calendar dates, and business boundaries accurately without waiting. Reactor's `VirtualTimeScheduler` fast-forwards timers on properly wired reactive pipelines. Yet HTTP sockets, PostgreSQL `now()`, Redis TTL, Kafka retention, RabbitMQ TTL, object storage, and external auth services each keep their own clocks, schedulers, and lifecycles.

For integration tests spanning APIs, services, databases, and messaging, identify the owner of each time source, separate policy tests from boundary tests, pass `asOf` explicitly where business contracts allow, and use real-time deadlines to wait for external side effects to finish. Combining JUnit, Spring TestContext, Testcontainers, isolated fixtures, and post-commit oracles produces tests that are fast and deterministic in logic while staying honest about external dependencies in CI.
