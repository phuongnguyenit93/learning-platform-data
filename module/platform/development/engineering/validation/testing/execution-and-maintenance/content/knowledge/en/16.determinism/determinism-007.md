# Avoiding Uncontrolled Machine Time or Global State

A test can produce different results even with identical code and input data if it depends on the machine clock, default timezone, environment variables, static caches, or process-wide shared state. An expiration test may pass in the morning and fail after midnight; a test that passes in isolation may fail in parallel because another test mutated global configuration.

Determinism requires tests to control every state source affecting outcomes. For time, applications should receive a clock or time provider through dependency injection. For global state, mutable configuration and data should become dependencies with explicit lifecycles. When mutating global state is unavoidable, isolate it, lock access, and restore state across every exit path of the test.

## 1. Identifying Sources of Nondeterminism

Sources that commonly couple tests to the environment include:

| Source | Example | Why It Causes Variation | How to Control |
|---|---|---|---|
| Machine wall clock | `Instant.now()`, `new Date()`, `Date.now()` | Outcome varies by execution time and clock adjustments. | Inject `Clock` or fake time in tests. |
| Default timezone | `ZoneId.systemDefault()`, `new Date().toString()` | Same instant formats to different dates/times across hosts. | Specify `ZoneId` explicitly. |
| Default locale | Number/date formatting, sorting, or messages | Decimal separators, languages, and formatting rules differ. | Pass an explicit `Locale`. |
| Global mutable state | Static fields, mutable singletons, shared caches | Earlier tests leave state behind for later tests. | Scope dependencies per test, reset, or isolate processes. |
| System properties | `System.getProperty()` and `System.setProperty()` | Changes take effect across the entire JVM. | Inject config; if mutating, lock and restore. |
| Environment variables | `System.getenv()` | Inherited from runner/process and unsafe to mutate mid-JVM. | Supply env at process launch or inject config objects. |
| Shared random generator | `new Random()` or singleton RNG | Outcomes depend on call order and thread interleaving. | Inject generators with explicit seeds. |
| Real schedulers/timers | `Thread.sleep`, timers, cron | Depends on wall time and machine load. | Controllable clocks/schedulers and bounded waits. |
| Shared caches | Static caches, browser caches, local in-memory caches | Tests read stale entries or collide with other tests. | Dedicated cache instances, namespaces, or scoped resets. |
| System resources | Filesystem order, default charset, working directory | Varies across OSes, runners, or host setups. | Sort results, declare encodings and paths explicitly. |

Not every source needs faking. The goal is identifying which sources can alter a test's outcome and deciding whether to inject, pin, isolate, or explicitly assert against them.

## 2. Distinguishing Calendar Time from Elapsed Duration

Two kinds of time serve distinct purposes:

- **Wall clock / calendar time:** represents a point on the calendar, e.g., `2026-12-11T04:00:00Z`. Can be synchronized or adjusted by the OS, NTP, or administrators.
- **Monotonic clock:** measures elapsed duration. Values must not be treated as calendar timestamps and never move backward when the system clock is adjusted.

| Need | Appropriate Source | Java Example |
|---|---|---|
| Record order creation timestamp | Injected wall clock | `clock.instant()` |
| Compute expiry date in business timezone | `Instant` paired with explicit `ZoneId` | `instant.atZone(businessZone)` |
| Measure HTTP timeout or wait duration | Monotonic clock | `System.nanoTime()` |
| Measure execution duration of code | Monotonic clock | `System.nanoTime()` or via timer abstraction |
| Test time-scheduled execution | Controllable clock and scheduler | Clock injection and controllable scheduler |

Never use `Instant.now()` to measure operation duration by subtracting two timestamps. If the clock adjusts between reads, the duration can be negative or wrong. Conversely, never use `System.nanoTime()` as a record creation timestamp, as it carries no calendar meaning and cannot be compared across processes or hosts.

## 3. Injecting `java.time.Clock` Instead of Calling `now()` Directly

In Java, `Clock` is the standard abstraction providing current time and timezone. Production can use `Clock.systemUTC()`; tests pass `Clock.fixed()` to pin the point in time.

### 3.1. Example of Nondeterministic Code

```java
public final class SubscriptionService {
    public boolean isExpired(Instant expiresAt) {
        return Instant.now().isAfter(expiresAt);
    }
}
```

Tests for this method rely on real wall time. When executed right around the expiration boundary, outcomes can flip between runs. Tests also struggle to reproduce exact before, at, and after states.

### 3.2. Passing Clock via Constructor

```java
import java.time.Clock;
import java.time.Instant;

public final class SubscriptionService {
    private final Clock clock;

    public SubscriptionService(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
```

At the application composition root, instantiate the service with the production clock:

```java
Clock applicationClock = Clock.systemUTC();
SubscriptionService subscriptionService =
    new SubscriptionService(applicationClock);
```

In tests, supply a fixed clock. Tests never need to modify the machine clock or wait for real expiration dates.

### 3.3. Testing Before, At, and After Boundaries

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;

class SubscriptionServiceTest {
    private static final Instant EXPIRY =
        Instant.parse("2026-12-31T00:00:00Z");

    @Test
    void isNotExpiredImmediatelyBeforeExpiry() {
        Clock clock = Clock.fixed(
            Instant.parse("2026-12-30T23:59:59.999Z"),
            ZoneOffset.UTC
        );

        assertFalse(new SubscriptionService(clock).isExpired(EXPIRY));
    }

    @Test
    void isExpiredAtTheExpiryInstant() {
        Clock clock = Clock.fixed(EXPIRY, ZoneOffset.UTC);

        assertTrue(new SubscriptionService(clock).isExpired(EXPIRY));
    }

    @Test
    void isExpiredAfterExpiry() {
        Clock clock = Clock.fixed(
            Instant.parse("2026-12-31T00:00:00.001Z"),
            ZoneOffset.UTC
        );

        assertTrue(new SubscriptionService(clock).isExpired(EXPIRY));
    }
}
```

These three tests establish clear boundary semantics: the method treats `expiresAt` itself as expired. If business rules dictate the opposite, update the operator and tests to match the contract. What matters is making boundary behavior explicit.

### 3.4. Fixed Clocks and Offset Clocks

`Clock.fixed()` fits tests needing one unchanging timestamp. `Clock.offset()` creates a clock shifted relative to another clock:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

Clock base = Clock.fixed(
    Instant.parse("2026-01-01T00:00:00Z"),
    ZoneOffset.UTC
);

Clock oneHourLater = Clock.offset(base, Duration.ofHours(1));
```

If a test needs to advance time across multiple steps, use an adjustable test `Clock` or fake scheduler. Never share a mutable clock singleton across parallel tests.

Minimal `AdjustableClock` example for tests:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.concurrent.atomic.AtomicReference;

final class AdjustableClock extends Clock {
    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    AdjustableClock(Instant initial, ZoneId zone) {
        this(new AtomicReference<>(initial), zone);
    }

    private AdjustableClock(AtomicReference<Instant> current, ZoneId zone) {
        this.current = current;
        this.zone = zone;
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new AdjustableClock(current, newZone);
    }

    @Override
    public Instant instant() {
        return current.get();
    }

    void advance(Duration duration) {
        current.updateAndGet(value -> value.plus(duration));
    }
}
```

`AtomicReference` makes reading and advancing the instant safe across threads within the same test. Each test must still instantiate its own clock. Use this clock solely to control logic reading `Clock`; it does not speed up `Thread.sleep`, executors, or real schedulers.

## 4. Rules for Choosing Temporal Types

Do not use a single temporal type for every need. Choose types matching business semantics:

| Type | Meaning | When to Use |
|---|---|---|
| `Instant` | A unique point on the UTC timeline. | Audit timestamps, event times, record creation/update times. |
| `LocalDate` | A calendar date without a timezone. | Birth dates, holidays, local accounting dates. |
| `LocalTime` | Time of day without date or timezone. | Store opening hours, shift start times. |
| `LocalDateTime` | Date and time without timezone/offset. | Local schedule data that must be paired with a business `ZoneId`. |
| `OffsetDateTime` | Date and time with a specific UTC offset. | API payloads needing to capture the offset at that moment. |
| `ZonedDateTime` | Date and time governed by a timezone's rules. | Appointments, regional schedules. |
| `Duration` | Elapsed time in seconds/nanoseconds. | Timeouts, processing durations, duration-based TTLs. |
| `Period` | Calendar span in days/months/years. | One-month contracts, age in years, calendar cycles. |

Do not add `Duration.ofDays(1)` for every "next local calendar day" calculation. Days can be 23 or 25 hours long across DST transitions. For calendar rules, use `LocalDate.plusDays(1)` or calculations anchored on `ZonedDateTime` and `ZoneId`.

## 5. Timezones and Daylight Saving Time

The machine's default timezone is a source of nondeterminism. A developer may run in UTC, CI in UTC, and a QA machine in another timezone. If code calls `ZoneId.systemDefault()`, the same timestamp can resolve to different dates or alter query filters.

### 5.1. Specify Business Timezones Explicitly

```java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant createdAt = clock.instant();
ZonedDateTime localCreatedAt = createdAt.atZone(businessZone);
LocalDate businessDate = localCreatedAt.toLocalDate();
```

Region names such as `Asia/Ho_Chi_Minh` encode full regional rules. Use region IDs rather than hardcoding `+07:00` offsets when business logic ties to a geographic region and historical rules.

### 5.2. DST Creates Nonexistent or Repeated Times

In regions observing Daylight Saving Time, springing forward leaves a gap of nonexistent local times. Falling back causes an hour span to occur twice. For example, a `LocalDateTime` like `02:30` may map to zero instants or two valid instants on a transition day.

When testing appointments or schedules:

- Choose a specific regional timezone.
- Define handling for nonexistent times: reject, shift to next valid time, or apply another business policy.
- Define handling for repeated times: pick the earlier offset, later offset, or prompt the user.
- Write tests for both normal days and DST transition days.
- Never assume every calendar day equals 24 hours.

### 5.3. Avoid Changing JVM Default Timezone in Parallel Tests

`TimeZone.setDefault()` and `ZoneId.systemDefault()` operate on JVM-wide default state. A test modifying this value can corrupt other tests running concurrently. Prefer passing `ZoneId` directly into time-sensitive code.

If legacy code relying on the default timezone must be tested, run that test in an isolated process or lock a shared resource, saving the prior value and restoring it in `finally`. Never restore only on assertion success.

## 6. Never Use Wall Clocks for Waits or Timeouts

A timeout is an elapsed duration, not a calendar timestamp. In Java, use `System.nanoTime()` to compute deadlines:

```text
long timeoutNanos = Duration.ofSeconds(5).toNanos();
long deadline = System.nanoTime() + timeoutNanos;

while (System.nanoTime() < deadline) {
    if (conditionIsSatisfied()) {
        return;
    }
    // Wait a brief bounded interval before the next check.
}

throw new AssertionError("Condition was not satisfied before deadline");
```

In production code, bounded waits should cap per-call duration, poll interval, and terminal error states. Avoid raw busy loops like the minimal illustration above; use proper wait primitives or the project's standardized polling library.

Do not simulate `System.nanoTime()` by shifting a wall clock. Both serve separate purposes. When testing schedulers, inject both `Clock` and a scheduler abstraction if you need to control calendar time as well as scheduled tasks.

## 7. Time in Databases and Distributed Systems

An application may involve multiple clocks: the JVM, database, message broker, downstream services, and client browsers. These clocks can drift. When tests compare absolute timestamps across systems, clock skew and network delay can alter outcomes.

### 7.1. Distinguish Application-Generated vs. Database-Generated Time

If a column uses `DEFAULT CURRENT_TIMESTAMP`, the database assigns the timestamp. Injecting `Clock` in the JVM cannot control it. Tests must decide what they are verifying:

- When testing application business logic, pass timestamps or `Clock` from the application layer.
- When testing database defaults, verify the database-generated value falls within a reasonable window around execution time.
- When an exact timestamp is needed, write an explicit value via a bind parameter instead of relying on defaults.

Example verifying a database-generated timestamp with tolerance:

```java
import java.time.Instant;

import static org.junit.jupiter.api.Assertions.assertFalse;

// Read the clock from the exact database under test.
Instant beforeInsert = readDatabaseClock();
long id = insertRecordUsingDatabaseDefaultTimestamp();
Instant afterInsert = readDatabaseClock();

Instant createdAt = readCreatedAt(id);
assertFalse(createdAt.isBefore(beforeInsert.minusSeconds(1)));
assertFalse(createdAt.isAfter(afterInsert.plusSeconds(1)));
```

This is strictly for integration tests where the database clock itself is under test. `readDatabaseClock()` must query the same database's clock (such as PostgreSQL `SELECT clock_timestamp()`), and operations must respect transaction boundaries matching default timestamp semantics. Tolerance must reflect column and driver precision. When testing business logic, avoid comparing against real clocks in this manner.

### 7.2. Timestamp Semantics Depend on the DBMS

Do not assume every database time function shares identical semantics. For example, PostgreSQL distinguishes `CURRENT_TIMESTAMP`/`transaction_timestamp()` (transaction start time) from `clock_timestamp()` (current wall time at statement execution). A long-running transaction gets the same `CURRENT_TIMESTAMP` across statements while `clock_timestamp()` keeps advancing.

When testing database timestamps, note the exact function used, session timezone, column type (`timestamp with time zone` vs. `timestamp without time zone`), and precision. Avoid assuming one expectation fits every DBMS.

### 7.3. Event Ordering Should Not Rely Solely on Timestamps

Two services can stamp events using skewed clocks; a later event may carry an earlier timestamp than another event. When causal ordering is required, prefer versions, broker-assigned sequences, aggregate versions, or correlation/causation IDs over cross-host wall-clock comparisons.

### 7.4. Clock Skew in Distributed Tests

If the goal is testing clock-skew resilience, simulate skew explicitly through each service's clock abstraction. Never alter the runner's host clock. Tests should specify the skew magnitude, direction, and expected behavior, and record each clock's configuration.

## 8. Schedulers and Time-Triggered Tasks

Injecting `Clock` into scheduling-decision logic is the first step. However, a real scheduler may rely on runtime or OS timers; swapping `Clock` does not make a real scheduler run faster.

### 8.1. Separate Schedule Decisions from Execution Mechanics

Separate two responsibilities:

- Logic deciding "is it time to run yet?" uses the injected `Clock`.
- Mechanics executing or waiting until that time use a scheduler or timer abstraction.

In tests, use a controllable scheduler to advance virtual time and trigger tasks deterministically. When testing with a real executor, enforce bounded timeouts and synchronize with latches, futures, or conditions rather than fixed sleeps.

### 8.2. Do Not Wait for Real Cron Execution in Unit Tests

You do not need to wait until `00:00` to test a daily job. Test next-run calculation logic using `Clock.fixed()` and an explicit timezone. Real scheduler integration needs only targeted smoke tests verifying trigger wiring—not exhaustive branch coverage.

### 8.3. Fake Clocks Do Not Drive Network Timeouts

An application-injected clock does not govern socket, DNS, TLS, or HTTP client internal timers. Configure those timeouts explicitly and test them with dedicated tools. Do not expect `clock.advance()` to immediately expire an in-flight network request.

## 9. Controlling Static Fields, Singletons, and Shared Caches

Static mutable fields and singletons outlive individual test methods. If one test mutates them without restoring them, later tests observe dirty state.

Risky example:

```java
public final class FeatureFlags {
    public static boolean newCheckoutEnabled = false;
}
```

A test flips the flag and forgets to reset it:

```java
@Test
void enablesNewCheckout() {
    FeatureFlags.newCheckoutEnabled = true;
    // Assertions...
}
```

Another test running afterward or concurrently sees the flag enabled. A cleaner design passes immutable configuration into services:

```java
public record CheckoutConfig(boolean newCheckoutEnabled) {}

public final class CheckoutService {
    private final CheckoutConfig config;

    public CheckoutService(CheckoutConfig config) {
        this.config = config;
    }
}
```

Each test creates its own config. No JVM-wide state is mutated.

### 9.1. Singletons Can Retain Stale Caches or Dependencies

Singletons may retain:

- Per-user or per-tenant cached data.
- Feature flags read once at initialization.
- Clients pointing to a previous test's endpoint.
- Clocks or timezones captured from JVM defaults at startup.
- Registries or plugins registered once.

If a test updates configuration without recreating the singleton, stale values persist. Prefer explicit instance scoping and dependency injection. If a singleton is architecturally mandatory, provide a scoped reset/test-fixture API and ensure no concurrent execution occurs during resets.

### 9.2. Caches Must Have Clear Namespaces and Invalidation

Test caches storing mutable data should be partitioned by tenant or run ID. Tests should also verify cache hits, misses, and invalidation when that behavior matters. Never clear a global cache inside `@AfterEach` while other tests are actively using it.

### 9.3. Static Immutable Is Not the Same as Static Mutable

True immutable `static final` constants are safe to share. However, a `static final Map` remains mutable unless wrapped as unmodifiable. Inspect deep mutability rather than just the `final` modifier.

## 10. System Properties, Environment Variables, and Default Locale

### 10.1. System Properties Are JVM-Wide State

`System.setProperty()` alters configuration for all code in the JVM reading that key. If a test must modify a property, capture the prior value and restore it in `finally`:

```java
String key = "app.feature.mode";
String previous = System.getProperty(key);

try {
    System.setProperty(key, "test");
    // Run code under test.
} finally {
    if (previous == null) {
        System.clearProperty(key);
    } else {
        System.setProperty(key, previous);
    }
}
```

Under JUnit parallel execution, tests mutating properties must share the same resource lock or run sequentially. Restoration alone fails if two tests write concurrently.

```java
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

@ResourceLock(
    value = "jvm-system-properties",
    mode = ResourceAccessMode.READ_WRITE
)
class SystemPropertyTest {
    // Tests in this class share this resource lock.
}
```

Any other test accessing the same property inside the same JUnit engine must declare the same resource key. Resource locks coordinate only among tests adhering to the lock; they do not guard code outside the test runner.

### 10.2. Environment Variables Should Be Injected

Environment variables are inherited when the process starts. Java offers no public, portable API to mutate the current process's environment variables. Avoid using reflection to tamper with `System.getenv()` internals.

Instead of reading environment variables everywhere in business code:

```java
String endpoint = System.getenv("PAYMENT_ENDPOINT");
```

read them at the composition root and pass them into config objects:

```java
import java.net.URI;

public record PaymentConfig(URI endpoint) {}
```

Unit tests instantiate `PaymentConfig` directly. Integration tests verifying env parsing can launch a child test process with preset env vars or use a replaceable `Environment` abstraction.

### 10.3. Default Locale

Never rely on `String.format()` or `NumberFormat.getInstance()` without specifying a locale when stable formatting is expected. Example:

```java
import java.text.NumberFormat;
import java.util.Locale;

String amount = NumberFormat
    .getNumberInstance(Locale.US)
    .format(1234.5);
```

When tests verify user-facing localization, pass the target locale explicitly, such as `Locale.forLanguageTag("vi-VN")`. Never call `Locale.setDefault()` for the entire JVM just to satisfy a single test's expected output.

## 11. Randomness and Test Data

Random data makes tests hard to replay if seeds go unrecorded. For example, if a test generates a random email and fails, the next run cannot recreate the exact input.

### 11.1. Inject Random Generators

```java
import java.util.Random;

public final class ReferenceGenerator {
    private final Random random;

    public ReferenceGenerator(Random random) {
        this.random = random;
    }

    public String nextReference() {
        return "REF-" + random.nextInt(1_000_000);
    }
}
```

Tests can supply a fixed seed:

```java
ReferenceGenerator generator = new ReferenceGenerator(new Random(1842L));
```

A fixed seed reproduces the sequence within the same implementation. If multiple tests share one generator, call order still alters results; create a separate generator per test.

### 11.2. Record Seeds When Randomness Is Intentional

When property-based or fuzz tests pick random seeds, save the seed in reports so failing cases can be replayed. Seeds can be derived from a test run ID, provided the actual seed and replay usage are logged.

### 11.3. Never Use Predictable Randomness for Security Paths

Business logic tests may inject a seeded `Random`. Security code requires `SecureRandom`, and tests must not weaken production paths with predictable RNGs. For token/nonce tests, mock abstractions at appropriate boundaries or verify properties without compromising real code security.

## 12. Isolating State Across JUnit Lifecycles and Parallel Execution

Tests should construct their own mutable data and dependencies within test scope. `@BeforeEach` creates fresh fixtures; `@AfterEach` cleans up. However, lifecycle hooks do not automatically isolate static fields, system properties, default locales, or shared databases.

### 12.1. Prefer Per-Method Instances and Fresh Fixtures

In JUnit Jupiter, the default `PER_METHOD` lifecycle instantiates a fresh test class per test method. This isolates instance fields, though it does not reset static fields, singletons, or external state. When using `PER_CLASS`, instance fields are shared across methods; reset mutable state explicitly or keep only immutable dependencies.

### 12.2. Reset in `finally` / Teardown

If a test must alter global state, snapshot prior state first and restore it in a teardown block guaranteed to execute. Ensure cleanup is never skipped when setup or assertions fail.

### 12.3. Lock Global Resources

JUnit `@ResourceLock` serializes tests accessing named shared resources. Use matching resource keys for system properties, default timezones, or specific singletons. Avoid overly broad locks that throttle concurrency, and never assume a lock protects tests that omit the key.

### 12.4. Run Tests Standalone to Detect Order Dependencies

Check tests by:

- Running each test individually.
- Running the entire class in default order.
- Running the suite with parallel execution enabled.
- Rerunning failing tests in a fresh process.
- Running tests repeatedly with identical inputs and seeds.

If a test passes only after another test runs, it likely depends on leftover state. If it fails only in parallel, check for race conditions and shared mutable state.

## 13. JavaScript/TypeScript: Fake Timers and Restoring Global State

In frontend or Node.js tests, time is commonly read via `Date`, `setTimeout`, `setInterval`, and schedulers. Vitest and Jest provide fake timers to control these APIs.

Vitest example:

```typescript
import { afterEach, expect, it, vi } from 'vitest';

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

it('expires a session after the configured duration', () => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date('2026-12-11T00:00:00.000Z'));

  const session = createSession({ ttlMs: 60_000 });
  expect(session.isExpired()).toBe(false);

  vi.advanceTimersByTime(60_000);
  expect(session.isExpired()).toBe(true);
});
```

Fake timers and system time are global state within the test environment. Always restore real timers afterward, and avoid running fake-timer tests in parallel inside the same environment unless the runner isolates them. Do not enable fake timers across tests needing real browser or network timers; fake only the APIs within target scope.

`vi.setSystemTime()` changes the time observed by fake `Date`, whereas `vi.advanceTimersByTime()` advances scheduled timers. Both serve different purposes; clarify whether a test verifies timestamps or scheduled callbacks.

## 14. Other Global Resources Requiring Control

Beyond time and application state, machine defaults can vary test results:

| Resource | Risk | Deterministic Practice |
|---|---|---|
| Default charset | File reads/writes use different encodings. | Specify UTF-8 explicitly in file APIs and fixtures. |
| Current working directory | Relative paths resolve to wrong locations. | Use explicit project root or config paths. |
| Filesystem enumeration | File order is unguaranteed. | Sort listings before asserting or processing. |
| Line endings | Windows uses CRLF, Unix typically LF. | Normalize when logical content does not depend on line endings. |
| Environment | Endpoints or feature flags differ across runners. | Inject configs and record non-sensitive settings in evidence. |
| Process-wide caches | Tests read entries from prior runs. | Use isolated cache instances or ownership-scoped resets. |
| Random ports | Fixed ports collide under parallel execution. | Bind ephemeral ports dynamically and pass actual addresses. |
| PID/thread names | Change across executions. | Never use in business assertions; diagnostics only. |

Do not force every detail across all machines to match if unnecessary. Pin only the factors affecting the behavior under test, and record the rest to explain outcomes.

## 15. Diagnosing Time- or Global-State-Dependent Tests

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Expiration test fails only at certain times of day | Uses real wall clock or default timezone. | Search for `now()`, `systemDefault()` and check instants/zones used. |
| Passes locally, fails on CI | Different timezone, locale, env, or system properties. | Record runtime defaults and inject explicit configs. |
| Fails near midnight, month-end, or year-end | Date/month boundary logic depends on run time. | Use a fixed clock and test explicit boundaries. |
| Fails around DST dates | Adds fixed duration instead of calendar math, or skips gap/overlap handling. | Test with `ZoneId` and DST transition dates. |
| Timestamps across two services diverge | Clock skew or differing time sources. | Clarify clock ownership, tolerance, and correlation/versions. |
| Passes standalone, fails in suite | Static fields, singletons, or caches retain state. | Run in altered order, reset state, and inspect ownership. |
| Fails under parallel execution | Global state mutated concurrently. | Separate instances, apply resource locks, or isolate processes. |
| Uses stale config after property change | Singleton/cache initialized before property update. | Inject config or recreate instances in proper scope. |
| Random test cannot be reproduced | Unrecorded seed or shared RNG. | Log seeds and create per-test generators. |
| File tests differ between Windows and Linux | Encoding, line endings, or filesystem ordering. | Enforce UTF-8, normalize line endings, and sort listings. |

During investigation, capture UTC instant, `ZoneId`, locale, seed, test run ID, worker ID, and non-sensitive config keys. Never dump credentials or full environment blocks into logs.

## 16. Determinism Review Checklist

### Time

- [ ] Business code receives `Clock` or time providers via dependency injection.
- [ ] Tests use `Clock.fixed()` or test-scoped adjustable clocks.
- [ ] Boundaries before, at, and after deadlines are explicitly tested.
- [ ] Business timezones are specified via `ZoneId`.
- [ ] DST, month-end/year-end, and leap-day cases are tested when relevant.
- [ ] Timeouts and durations use a monotonic clock.
- [ ] Schedulers and timers have controllable abstractions when needed.
- [ ] OS clocks or runner default timezones are never mutated.

### Global State and Configuration

- [ ] No unmanaged static mutable state exists.
- [ ] Singletons and caches have clear scope, invalidation, and reset rules.
- [ ] System properties are injected or safely locked and restored.
- [ ] Environment variables are supplied at process start or wrapped in config abstractions.
- [ ] Locale, charset, working directory, and filesystem order are explicitly controlled when needed.
- [ ] Random generators are injected; seeds are recorded when reproducibility is required.

### Parallel Execution and CI

- [ ] Tests have no execution-order dependencies.
- [ ] Parallel tests do not mutate shared global resources uncontrolled.
- [ ] Resource locks share matching keys across tests touching the same resource.
- [ ] Cleanup runs whether tests pass, fail, or are interrupted.
- [ ] CI records timezone, JDK/runtime version, and non-sensitive configuration.
- [ ] Tests are verified standalone, in-suite, and in parallel to catch state leakage.

## 17. Sustaining Determinism in CI/CD

CI should capture environment factors influencing tests: runtime version, configured timezone, locale, database version, test profile, and seeds when randomness is used. Capture only what is necessary without dumping secrets or full environments.

When a test flakes, do not start by raising timeouts or adding retries. First classify the source of variation: wall-clock time, monotonic timeouts, timezone/DST, database clocks, schedulers, global mutable state, configuration, or randomness. Build a reproduction test with a fixed clock or isolated state to prove the root cause.

Whenever changing date/time logic, add boundary tests. Whenever introducing a singleton, cache, or system property, define its owner, scope, reset mechanism, and parallel-execution interaction. When upgrading the JDK, browser, or DBMS, re-verify timezone databases, locales, timestamp precision, and time-function semantics.

Deterministic tests never rely on the machine's current clock or leftover state from prior tests. Injecting clocks, specifying timezones explicitly, using monotonic clocks for durations, and scoping global state keep results reproducible, diagnosable, and trustworthy in CI/CD.
