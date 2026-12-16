# Injecting Clock to Test Expiration and Time-Based Conditions

> **Chapter:** Time and Determinism  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Focus:** Learn to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable test suites in CI.

An integration test creates a token valid for 15 minutes and then checks an authentication endpoint. The test runs fast on a laptop but occasionally fails in CI because the runner is slow. A cleanup job for old data runs at midnight, yet the test has to wait for the real wall clock to cross into a new day. A lease expires after 30 seconds, yet two workers read time from two machines with skewed clocks. These failures commonly appear when code calls `Instant.now()`, `LocalDate.now()`, or `System.currentTimeMillis()` directly across multiple layers without a controllable time source.

**Injecting `Clock`** is the practice of passing the time source into the application as a replaceable dependency. Production uses the system clock; tests use a fixed or adjustable clock to verify **before-expiry, exact-expiry, and post-expiry** conditions accurately without waiting in real time. When combined with PostgreSQL/Testcontainers, Spring TestContext, JUnit, and an HTTP client, we can verify that time is used consistently across services, database queries, schedulers, and external dependencies.

However, `Clock.fixed` does not make every time-dependent system deterministic. It only controls code that **actually reads the injected Clock**. It does not automatically change the clock of PostgreSQL, containers, reverse proxies, JWT providers, scheduler threads, or external systems. This lesson will clearly distinguish those boundaries.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish `Instant`, `Duration`, `LocalDate`, `LocalDateTime`, `ZonedDateTime`, `ZoneId`, and `Clock`.
2. Explain when to use wall-clock time to record event/expiration timestamps and when to use monotonic time to measure durations/timeouts.
3. Inject `java.time.Clock` via constructors into services, policies, and components that make time-based decisions.
4. Use `Clock.fixed` to test before-expiry, at-expiry, post-expiry, and day/month boundary conditions.
5. Create a safe test-only `MutableClock` to advance or rewind time deliberately without calling `Thread.sleep`.
6. Configure a Clock bean in Spring and replace it with a test clock in Spring TestContext.
7. Test TTL, token expiry, reservations, leases, retry-after, and business time windows against real PostgreSQL.
8. Handle `timestamptz`/UTC, transaction timestamps, precision, and differences between application clocks and database clocks.
9. Distinguish injecting Clock for business logic from controlling `@Scheduled` triggers, cron, time zones, and DST.
10. Design integration tests with deterministic time fixtures, isolation between tests, and no dependence on CI machine speed.
11. Identify clock skew, distributed lease races, timestamps in messages, and limitations when testing external systems.
12. Build a test matrix and clearly report what was verified by the test clock versus what still depends on real clocks.

## 1. The Problem: Hidden Time Makes Integration Tests Hard to Repeat

Consider a service that stores API keys:

```java
public ApiKey create(String owner) {
    Instant now = Instant.now();
    return repository.save(new ApiKey(
        UUID.randomUUID(), owner, now, now.plus(Duration.ofMinutes(15))));
}

public boolean isValid(ApiKey key) {
    return Instant.now().isBefore(key.expiresAt());
}
```

This code looks simple, but time is read **in two different places**. Tests cannot choose the exact instant; if asserting near the 15-minute boundary, execution speed, schedulers, CPU load, and timestamp resolution can alter the outcome. If a test wants to verify an expired token, it must either wait 15 minutes or change the system clock—which can affect the entire process and tests running in parallel.

An even more dangerous variant:

```java
if (System.currentTimeMillis() > expiresAtMillis) {
    repository.delete(tokenId);
}
```

The time logic is tightly coupled to a static system API. Test time cannot be injected; the code may mix milliseconds, seconds, and timestamps; and the `>` comparison creates an unclear boundary policy at the exact expiry instant.

### Questions That Need Answers

- Is a token still valid when `now == expiresAt`?
- Can a reservation be confirmed right at `holdUntil`?
- If a test starts at `23:59:59 UTC` and runs past midnight, which instant determines the business date?
- PostgreSQL uses `CURRENT_TIMESTAMP` while the service uses `Clock.fixed`—do both sides agree?
- If worker A claims a lease on machine A and worker B checks the lease on machine B, can they reach different conclusions due to clock skew?

Injecting Clock turns those questions into explicit, testable inputs.

## 2. Java's Time Model: Choose the Right Type Before Injecting

| Type | Meaning | Appropriate Use |
|---|---|---|
| `Instant` | A point on the UTC timeline | Created-at, expiry instant, event timestamp |
| `Duration` | Amount of time between two instants | 15-minute TTL, deadline budget, elapsed duration |
| `LocalDate` | Calendar date without time or time zone | Invoice date, business date once zone is defined |
| `LocalTime` | Wall-clock time without date or zone | Opening hours 09:00 |
| `LocalDateTime` | Date + time without offset/zone | Local calendar value before zone resolution |
| `OffsetDateTime` | Date-time with a UTC offset | Timestamps exchanged over APIs with offsets |
| `ZonedDateTime` | Date-time with a ZoneId and DST rules | Business schedules in `Asia/Ho_Chi_Minh`, `Europe/Paris` |
| `ZoneId` | Time zone rule set | Converting an Instant into a business date |
| `Clock` | Provider of the current instant and zone | Dependency to get "now" that can be swapped in tests |

### Store an Instant, Not a "Local Time" When You Need a Point in Time

For token expiry or event creation, store an `Instant`. A value like `2026-12-12T10:00:00` without an offset/zone is not enough to identify where it occurred on the timeline. If it represents a business schedule like "10 AM in Paris", you need `LocalDateTime + ZoneId` and DST resolution rules; if it is an instant that already occurred, use `Instant` or `OffsetDateTime`.

### `Clock` Is Not a New Time Type

`Clock` is an abstraction for obtaining the current instant and zone:

```java
Clock clock = Clock.systemUTC();
Instant now = clock.instant();
ZoneId zone = clock.getZone();
LocalDate businessDate =
    LocalDate.now(clock.withZone(ZoneId.of("Asia/Ho_Chi_Minh")));
```

A Clock is typically a **wall-clock source**. It can jump due to NTP/administrator adjustments, has limited resolution, and is not an accurate tool for measuring elapsed time for timeouts.

## 3. Wall-Clock vs. Monotonic Time: Two Different Purposes

This is the most important distinction when designing time handling:

| Purpose | Appropriate Source | Why |
|---|---|---|
| Recording `createdAt`, `expiresAt`, `occurredAt` | `Instant` obtained from Clock | Needs a storable/exchangeable point in time |
| Determining token expiration by instant | Clock + Instant | Compared against a stored timestamp |
| Computing business date by zone | Clock + ZoneId | Date rules depend on geographical region |
| Measuring how long a call takes | `System.nanoTime()` or monotonic timer | Unaffected by wall-clock jumps |
| In-process timeout | Monotonic deadline | Measures elapsed time reliably |
| Distributed lease surviving restarts | Instant/DB-authoritative timestamp + fencing | State must be durable and ordered across nodes |

### Do Not Use Clock to Measure Runtime Duration

```java
// Do not use wall-clock time to measure elapsed duration.
Instant started = clock.instant();
doWork();
Duration elapsed = Duration.between(started, clock.instant());
```

If the system clock is adjusted backwards while `doWork` is running, elapsed time can be negative; if it jumps forward, the duration can be abnormally large. For measuring duration within the same process:

```java
long started = System.nanoTime();
doWork();
long elapsedNanos = System.nanoTime() - started;
Duration elapsed = Duration.ofNanos(elapsedNanos);
```

`System.nanoTime()` does not represent a calendar date/time and must not be stored as a timestamp for another process. Use it to measure durations; use `Instant` to represent instants.

### Clock Injection Does Not Control the Kernel Clock

`Clock.fixed` does not change:

- `System.currentTimeMillis()` or `Instant.now()` called directly without going through Clock.
- `System.nanoTime()` and internal JVM timeouts.
- The clock of PostgreSQL, Docker containers, Kafka brokers, or HTTP providers.
- Scheduler triggers coordinated by frameworks/OS, unless the scheduler is configured with its own clock abstraction.

When testing across multiple systems, identify **which time source each component uses** and choose a single authority for critical decisions.

## 4. Injecting Clock into a Service via Constructor

Refactor the example service:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Optional;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

public record ApiKey(
    UUID id, String ownerId, Instant createdAt, Instant expiresAt) {}

public interface ApiKeyRepository {
    ApiKey save(ApiKey key);
    Optional<ApiKey> findValid(UUID id, Instant now);
}

@Service
public class ApiKeyService {
    private final ApiKeyRepository repository;
    private final Clock clock;
    private final Duration ttl;

    public ApiKeyService(
            ApiKeyRepository repository,
            Clock clock,
            @Value("${security.api-key.ttl:PT15M}") Duration ttl) {
        this.repository = repository;
        this.clock = clock;
        this.ttl = ttl;
    }

    public ApiKey create(String owner) {
        Instant createdAt = clock.instant();
        ApiKey key = new ApiKey(
            UUID.randomUUID(),
            owner,
            createdAt,
            createdAt.plus(ttl));
        return repository.save(key);
    }

    public boolean isValid(ApiKey key) {
        Instant now = clock.instant();
        return now.isBefore(key.expiresAt());
    }

    public boolean isValid(UUID id) {
        Instant now = clock.instant();
        return repository.findValid(id, now).isPresent();
    }
}
```

**Policy in the example:** a key is valid when `now < expiresAt`; at the exact expiry instant, the key has expired. Using `isBefore` makes the boundary rule explicit. If the business requires a grace period or inclusive expiry, express it explicitly in the policy and test the exact boundary.

### Why Constructor Injection?

- The time dependency is immediately visible in the class contract.
- Tests can pass in `Clock.fixed` or a mutable clock.
- Avoids modifying a global static clock or using static mocks.
- Does not depend on Spring to test a simple domain service.
- Prevents the service from calling `Instant.now()` on its own in other methods.

### Do Not Instantiate a New Clock Inside Methods

```java
public boolean expired(ApiKey key) {
    Clock clock = Clock.systemUTC(); // still hard-codes the system clock
    return !clock.instant().isBefore(key.expiresAt());
}
```

This merely shifts the static call into a locally created object; tests still cannot control the time source. Clock must be **injected from the outside**.

## 5. Production Clock in Spring

Declare a single bean for the application's wall-clock:

```java
import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class TimeConfiguration {
    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

`ApiKeyService` was already annotated with `@Service` in the previous example; Spring injects `ApiKeyRepository`, `Clock`, and the TTL from configuration. This is the exact same service used in unit tests and integration tests; do not create a separate application service layer with custom time logic.

### Why Prefer `Clock.systemUTC()`?

`Instant` inherently represents the UTC timeline; using `Clock.systemUTC()` avoids accidentally depending on the JVM default zone when code calls `LocalDate.now(clock)`. When business logic needs a regional business date, create `clock.withZone(zone)` or use `LocalDate.now(clock.withZone(zone))` explicitly. Do not change the timezone of the entire JVM just to handle a single business rule.

### Single Source or Multiple Clocks?

Usually one `Clock` system UTC bean is enough. If a module needs a business zone, pass a separate `ZoneId` or create a clearly named qualifier bean (such as `businessClock`) so it is not injected by mistake. Avoid having multiple unqualified `Clock` beans, because Spring may report an ambiguous dependency or pick `@Primary` unexpectedly.

## 6. Testing Boundaries with `Clock.fixed`

`Clock.fixed` returns the same instant on every read. It is the best choice for tests that do not need time to advance:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class ApiKeyServiceTest {
    @Test
    void keyIsValidImmediatelyBeforeExpiry() {
        Instant expiresAt =
            Instant.parse("2026-12-12T10:15:00Z");
        Clock clock = Clock.fixed(
            expiresAt.minusNanos(1), ZoneOffset.UTC);
        ApiKey key = new ApiKey(
            UUID.randomUUID(), "owner",
            expiresAt.minusSeconds(900), expiresAt);
        ApiKeyService service =
            new ApiKeyService(repositoryStub(), clock,
                Duration.ofMinutes(15));

        assertThat(service.isValid(key)).isTrue();
    }

    @Test
    void keyIsExpiredAtExactExpiryInstant() {
        Instant expiresAt =
            Instant.parse("2026-12-12T10:15:00Z");
        Clock clock = Clock.fixed(expiresAt, ZoneOffset.UTC);
        ApiKey key = new ApiKey(
            UUID.randomUUID(), "owner",
            expiresAt.minusSeconds(900), expiresAt);
        ApiKeyService service =
            new ApiKeyService(repositoryStub(), clock,
                Duration.ofMinutes(15));

        assertThat(service.isValid(key)).isFalse();
    }
}
```

This is an **illustrative unit test**; `ApiKey`, `ApiKeyRepository`, and `repositoryStub()` are hypothetical domain fixtures. For integration tests, replace the stub with the repository + PostgreSQL Testcontainers to verify mapping, queries, and transactions.

### Three Minimum Milestones for Every Expiry Rule

1. `expiresAt - 1 nanosecond`: still valid.
2. `expiresAt`: matches the boundary policy (for example, expired).
3. `expiresAt + 1 nanosecond`: expired.

If the database only stores timestamps down to microseconds or milliseconds, tests must choose a precision matching the schema/driver; do not assert nanosecond round-trips when the column and database do not store that resolution.

## 7. MutableClock: Deliberately Advancing Time in Tests

`Clock.fixed` cannot change its instant. When testing a multi-step lifecycle (create token -> still valid -> advance 15 minutes -> expired), we can create a test-only `MutableClock`. It neither modifies the OS clock nor affects other processes.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.ZoneId;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class MutableClock extends Clock {
    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    public MutableClock(Instant initial, ZoneId zone) {
        this(new AtomicReference<>(Objects.requireNonNull(initial)),
             zone);
    }

    private MutableClock(
            AtomicReference<Instant> current, ZoneId zone) {
        this.current = current;
        this.zone = Objects.requireNonNull(zone);
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        if (zone.equals(newZone)) return this;
        // Share the same instant; only change the zone representation.
        return new MutableClock(current, newZone);
    }

    @Override
    public Instant instant() {
        return current.get();
    }

    public void set(Instant instant) {
        current.set(Objects.requireNonNull(instant));
    }

    public Instant advance(Duration amount) {
        if (amount.isNegative()) {
            throw new IllegalArgumentException(
                "Use set() explicitly when moving backwards");
        }
        return current.updateAndGet(value -> value.plus(amount));
    }
}
```

`AtomicReference` makes reading/writing the instant safe when multiple threads in a test use it concurrently. `withZone` shares the same instant because a zone is a presentation rule, not an independent clock. `advance` only moves time forward; if a scenario needs to simulate a backward clock jump, call `set` explicitly and state the reason. This is a **test utility**, not a production time source.

### Testing a Lifecycle Without Sleeping

```java
import java.util.UUID;
import static org.assertj.core.api.Assertions.assertThat;

@Test
void apiKeyExpiresWhenClockAdvances() {
    Instant start = Instant.parse("2026-12-12T10:00:00Z");
    MutableClock clock =
        new MutableClock(start, ZoneOffset.UTC);
    ApiKeyService service = new ApiKeyService(
        repositoryStub(), clock, Duration.ofMinutes(15));

    ApiKey key = service.create("owner");
    assertThat(key.createdAt()).isEqualTo(start);
    assertThat(service.isValid(key)).isTrue();

    clock.advance(Duration.ofMinutes(14).plusSeconds(59));
    assertThat(service.isValid(key)).isTrue();

    clock.advance(Duration.ofSeconds(1));
    assertThat(clock.instant()).isEqualTo(
        start.plus(Duration.ofMinutes(15)));
    assertThat(service.isValid(key)).isFalse();
}
```

The test shifts the instant directly from 10:00:00 to 10:15:00 without waiting 15 real minutes. If a service reads Clock multiple times within the same operation, consider capturing `now` **once at the start of the operation** and passing it along so intermediate steps do not see inconsistent results if the clock changes mid-operation.

### Do Not Share a MutableClock Across Parallel Tests

If two tests inject the same singleton mutable clock, test A might advance by 1 day while test B is checking a 15-minute expiry. Results can fail even though each test passes in isolation. How to isolate:

- Create a new clock per test instance or test context.
- Use `@Execution(SAME_THREAD)` or disable parallel execution for suites with a mutable singleton.
- Reset the clock in `@BeforeEach`/`@AfterEach` to a known instant.
- Do not share a single test application context across tests that mutate the clock concurrently.

`AtomicReference` protects individual reads/writes; it **does not** protect the business semantics of two tests mutating time concurrently.

## 8. Testing Multiple Business Rules at Time Boundaries

A token is just one example. The same Clock can drive decisions such as:

| Business Rule | Decision Timestamp | Boundaries to Test |
|---|---|---|
| API key/JWT expiry | `expiresAt` | 1 ns before, at deadline, after deadline |
| Reservation/seat hold | `holdUntil` | Confirm right as the hold expires |
| Coupon validity | `validFrom`/`validUntil` | Before/after window, inclusivity |
| Idempotency key retention | `expiresAt` | Duplicate request right before and after purge |
| Password reset token | `expiresAt` + used state | Expiry and reuse race |
| Lease | `leaseUntil` | Old worker and new worker both claiming |
| Retry scheduling | `nextAttemptAt` | Not due yet / exact due / overdue |
| Billing date | LocalDate + ZoneId | Across midnight and DST |
| Data retention | `createdAt` + retention | Inclusive/exclusive cutoff |
| Trial/subscription | `startsAt`/`endsAt` | Activation, renewal, grace period |

### Coupon Policy Example

```java
public record CouponWindow(Instant validFrom, Instant validUntil) {
    public boolean accepts(Instant now) {
        return !now.isBefore(validFrom)
            && now.isBefore(validUntil);
    }
}
```

This policy is **[validFrom, validUntil)**: inclusive start, exclusive end. At exact `validFrom`, the coupon is valid; at exact `validUntil`, the coupon is expired. Document this rule in the API/domain contract so the UI, DB queries, and background cleanup agree on the exact semantics.

### One Source of `now` per Decision

Do not write:

```java
if (clock.instant().isBefore(coupon.validUntil())) {
    auditRepository.save(clock.instant());
}
```

If the clock can change between the two reads, the audit timestamp could fall after the coupon was deemed expired or differ from the instant used for the decision. Replace with:

```java
Instant now = clock.instant();
if (coupon.accepts(now)) {
    auditRepository.save(now);
}
```

An operation should capture **a single time snapshot** for decisions that need consistency. If it spans multiple services/processes or runs over a longer duration, pass the explicit instant/expiry along and re-check against the policy at the commit boundary.

## 9. Time Zones and Business Dates: Clock Must Pair with ZoneId

`Instant` has no concept of a local calendar date. The same instant can fall on different dates depending on the zone:

```java
Instant instant = Instant.parse("2026-12-31T17:30:00Z");
LocalDate utcDate = instant.atZone(ZoneOffset.UTC).toLocalDate();
LocalDate vnDate = instant.atZone(
    ZoneId.of("Asia/Ho_Chi_Minh")).toLocalDate();
```

A report for "December 31 revenue" must state **which zone's date**. Do not rely on the default JVM zone to determine accounting periods because dev/CI/container environments can differ.

### Service Computing Business Date with Clock + ZoneId

```java
public final class BusinessDateService {
    private final Clock clock;
    private final ZoneId businessZone;

    public BusinessDateService(
            Clock clock, ZoneId businessZone) {
        this.clock = clock;
        this.businessZone = businessZone;
    }

    public LocalDate today() {
        return LocalDate.now(clock.withZone(businessZone));
    }
}
```

A test can fix an instant near UTC midnight:

```java
Instant atUtcBoundary =
    Instant.parse("2026-12-31T17:00:00Z");
Clock clock = Clock.fixed(atUtcBoundary, ZoneOffset.UTC);
BusinessDateService service = new BusinessDateService(
    clock, ZoneId.of("Asia/Ho_Chi_Minh"));

assertThat(service.today())
    .isEqualTo(LocalDate.of(2027, 1, 1));
```

The result is January 1 in Vietnam time even though the instant is still December 31 in UTC. This test does not require changing the CI machine's timezone.

### DST: Local Times Can Be Missing or Repeated

In some time zones, daylight saving time introduces:

- **Gap:** certain local times do not exist when clocks spring forward.
- **Overlap:** certain local times occur twice when clocks fall back.

`LocalDateTime.of(2026, 3, 29, 02, 30)` does not carry enough information by itself to identify an instant if the zone has a gap at that hour. When building recurring schedules in a zone, define a policy for gaps/overlaps (skip, shift forward, pick earlier/later offset). `ZonedDateTime`/`ZoneRules` provide APIs to inspect valid offsets and transitions; tests should use a zone with DST to verify the rules, not just `UTC` or `Asia/Ho_Chi_Minh`.

### Clock Zone Does Not Replace Business Zone

`Clock.getZone()` may be UTC in production. If a service computes business dates for customers across multiple countries, pass `ZoneId` per tenant/config and ensure it is validated; do not construct a system-default Clock per request or mutate the default JVM zone.

## 10. Spring TestContext: Replacing the Clock Bean in Tests

A common pattern is having `Clock.systemUTC` in production and importing a `@TestConfiguration` in tests that provides a `@Primary` `MutableClock`:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class FixedTimeTestConfiguration {
    @Bean
    @Primary
    MutableClock testClock() {
        return new MutableClock(
            Instant.parse("2026-12-12T10:00:00Z"),
            ZoneOffset.UTC);
    }
}
```

Integration test:

```java
@SpringBootTest
@Import(FixedTimeTestConfiguration.class)
class ApiKeyApplicationIT {
    @Autowired ApiKeyService service;
    @Autowired MutableClock testClock;

    @BeforeEach
    void resetTime() {
        testClock.set(
            Instant.parse("2026-12-12T10:00:00Z"));
    }

    @Test
    void expiresWithoutWaiting() {
        ApiKey key = service.create("tenant-a");
        assertThat(service.isValid(key.id())).isTrue();

        testClock.advance(Duration.ofMinutes(15));
        assertThat(service.isValid(key.id())).isFalse();
    }
}
```

**Conditions:** This is a Spring Boot Test skeleton; it requires `@Import`, JUnit `@BeforeEach`, service/repository beans, and a matching test schema. If the production config has multiple `Clock` beans or another `@Primary`, use an explicit qualifier/bean override rather than hoping Spring picks the right one. Some Spring Boot versions support bean overriding/`@TestBean`/`@MockitoBean` with different semantics; this example avoids depending on version-specific override APIs by using a test configuration.

### Context Cache and MutableClock

Spring TestContext caches application contexts across test classes when configurations match. If the clock is a singleton and one test advances it to 2030, the next test may inherit that instant. Be sure to:

- Reset the clock in `@BeforeEach` for **every test method** using the context.
- Do not run methods sharing the same mutable singleton clock in parallel, or create separate contexts/test fixtures.
- Avoid `@DirtiesContext` after every method if simple state resets suffice; it slows down the suite.
- When a fixed instant that never changes is enough, prefer `Clock.fixed` to reduce shared mutable state.

### Do Not Use `@MockBean` to Fake Clock When Testing Real Time Behavior

Mocking `Clock.instant()` can be useful for interaction-focused unit tests, but a concrete fake clock is easier to read and adjust without stubbing every call. Integration tests should use `Clock.fixed`/`MutableClock`, unless the test's explicit goal is to verify that a service reads the clock exactly once.

## 11. PostgreSQL and Time: Who Is the Authority?

When a service uses `Clock.fixed` while the repository uses `CURRENT_TIMESTAMP` in SQL, the test is no longer controlled by the service's clock. That can be valid if the **database is chosen as the authority** for time, but it must be intentional.

There are two common designs:

| Design | Expiry Decision Source | Pros | Limitations |
|---|---|---|---|
| **Application-authoritative** | Service reads Clock, passes `now` into SQL | Easy to test with fixed/mutable clock; business logic gets a single snapshot | Multiple app nodes need clock sync; DB does not decide independently |
| **Database-authoritative** | SQL uses `CURRENT_TIMESTAMP`/`clock_timestamp()` | Single shared source for writers on the same DB | Clock injection in app does not control DB; needs separate testing |

### PostgreSQL `timestamptz`

For expiry timestamps:

```sql
CREATE TABLE api_keys (
    id UUID PRIMARY KEY,
    owner_id TEXT NOT NULL,
    created_at TIMESTAMPTZ(6) NOT NULL,
    expires_at TIMESTAMPTZ(6) NOT NULL,
    revoked_at TIMESTAMPTZ(6)
);

CREATE INDEX idx_api_keys_expiry
    ON api_keys(expires_at);
```

`TIMESTAMPTZ` stores an instant; PostgreSQL normalizes the timestamp along the timeline and displays it according to the session timezone. It **does not store the original ZoneId** such as `Asia/Ho_Chi_Minh`. If you need to know the zone a user selected for a schedule, store the ZoneId separately.

Precision `(6)` denotes microseconds. Java `Instant` has nanosecond precision; when written/read through the driver/database, it may be rounded or truncated to the column/driver precision. Choose test values on microsecond boundaries or compare at the schema's actual precision rather than asserting nanosecond round-trips.

### Passing `now` into the Repository

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.sql.PreparedStatement;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;

@org.springframework.stereotype.Repository
public final class ApiKeyJdbcRepository implements ApiKeyRepository {
    private final JdbcTemplate jdbc;

    public ApiKeyJdbcRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public ApiKey save(ApiKey key) {
        jdbc.update(connection -> {
            PreparedStatement ps = connection.prepareStatement("""
                INSERT INTO api_keys
                    (id, owner_id, created_at, expires_at)
                VALUES (?, ?, ?, ?)
                """);
            ps.setObject(1, key.id());
            ps.setString(2, key.ownerId());
            ps.setObject(3, key.createdAt().atOffset(ZoneOffset.UTC));
            ps.setObject(4, key.expiresAt().atOffset(ZoneOffset.UTC));
            return ps;
        });
        return key;
    }

    public Optional<ApiKey> findValid(UUID id, Instant now) {
        var rows = jdbc.query("""
            SELECT id, owner_id, created_at, expires_at
              FROM api_keys
             WHERE id = ?
               AND revoked_at IS NULL
               AND expires_at > ?
            """,
            (rs, rowNum) -> new ApiKey(
                rs.getObject("id", UUID.class),
                rs.getString("owner_id"),
                rs.getObject("created_at", OffsetDateTime.class)
                    .toInstant(),
                rs.getObject("expires_at", OffsetDateTime.class)
                    .toInstant()),
            id,
            now.atOffset(ZoneOffset.UTC));
        return rows.stream().findFirst();
    }

    public int deleteExpired(Instant cutoff) {
        return jdbc.update("""
            DELETE FROM api_keys
             WHERE expires_at <= ?
            """, cutoff.atOffset(ZoneOffset.UTC));
    }
}
```

This example uses the PostgreSQL JDBC driver supporting `OffsetDateTime` for `TIMESTAMPTZ`. The project needs to import `java.time.OffsetDateTime`. If using JPA/Hibernate, `Instant` mapping and precision may differ by provider/version; tests must use the exact production stack.

### Boundary Rules Must Match Between Service and SQL

The service defines validity as `now < expiresAt`. The query `expires_at > :now` matches that policy; the cleanup query `expires_at <= :cutoff` deletes right at expiry. If the repository uses `>=` while the service uses `isBefore`, the API might reject a key while cleanup does not delete it, or vice versa. Integration tests must check both sides at the exact same instant.

### PostgreSQL `CURRENT_TIMESTAMP` and `clock_timestamp()`

- `CURRENT_TIMESTAMP` in PostgreSQL returns the start time of the current transaction; statements within the same transaction see the same timestamp.
- `clock_timestamp()` returns the current wall-clock at the moment the function is called, and can change between statements in the same transaction.
- `statement_timestamp()` is tied to the start time of the statement.

If business logic needs a stable snapshot within a transaction, `CURRENT_TIMESTAMP` may be appropriate. If it needs the wall-clock time at each call, `clock_timestamp()` has different semantics. Do not swap one function for another without checking transaction semantics. When using DB-authoritative time, test against real PostgreSQL and **do not claim that `Clock.fixed` controls the DB clock**.

## 12. Integration Testing with PostgreSQL Testcontainers

Goal: create a key using a fixed application Clock, store `created_at`/`expires_at` in real PostgreSQL, and query at **before-expiry, at-expiry, and post-expiry**. The test does not wait for time to pass.

### PostgreSQL Test Fixture

```java
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(properties = {
    "spring.batch.job.enabled=false"
})
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@Import(FixedTimeTestConfiguration.class)
class ApiKeyPostgresIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("clock_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired MutableClock testClock;
    @Autowired ApiKeyService service;

    @BeforeEach
    void createSchemaAndResetClock() {
        jdbc.execute("""
            CREATE TABLE IF NOT EXISTS api_keys (
                id UUID PRIMARY KEY,
                owner_id TEXT NOT NULL,
                created_at TIMESTAMPTZ(6) NOT NULL,
                expires_at TIMESTAMPTZ(6) NOT NULL,
                revoked_at TIMESTAMPTZ(6)
            )
            """);
        testClock.set(
            Instant.parse("2026-12-12T10:00:00Z"));
    }

    @Test
    void databaseLookupUsesInjectedClockAtExactExpiry() {
        ApiKey key = service.create("tenant-a");

        assertThat(service.isValid(key.id())).isTrue();
        testClock.advance(Duration.ofMinutes(15));
        assertThat(service.isValid(key.id())).isFalse();

        Integer remaining = jdbc.queryForObject(
            "SELECT count(*) FROM api_keys WHERE id = ?",
            Integer.class, key.id());
        assertThat(remaining).isEqualTo(1);
    }
}
```

**Conditions:** This is an integration test skeleton and has not been compiled/executed in a repository. It requires Spring Boot Test, Spring JDBC, the PostgreSQL driver, Testcontainers PostgreSQL/JUnit Jupiter, AssertJ, the `ApiKeyService`/`ApiKeyJdbcRepository` beans, and `FixedTimeTestConfiguration` from earlier sections. The service must pass `clock.instant()` into the repository query; if the repository uses `CURRENT_TIMESTAMP`, this test no longer controls expiry via `MutableClock`. `CREATE TABLE IF NOT EXISTS` is illustrative setup only; real projects should apply production-identical migrations.

### Why Does the Test Not Use `@Transactional`?

The test invokes the service through a Spring bean and queries the DB with `JdbcTemplate`; the goal is to observe committed rows across real transactions. Adding `@Transactional` onto the test method causes the test-managed transaction to roll back after the test and distorts visibility for other workers/threads. In a synchronous test, the test transaction can still see its own writes, but it does not prove the service's commit boundary. This test does not rely on automatic rollback; clean up by UUID or use an isolated database container.

### Data Isolation

- Each test creates a key with a unique UUID.
- Do not truncate shared tables if tests may run in parallel.
- Delete the test's key by UUID in `@AfterEach`, or use a dedicated container/schema per class.
- `@DirtiesContext(AFTER_CLASS)` closes the context after the class to avoid holding connections to a stopped container; it does not automatically delete rows.
- If tests run in parallel, give each test its own clock instance or synchronize mutable clock changes.

### Important Oracle

| Test Clock Instant | Query `expires_at > :now` | Result |
|---|---|---|
| `expiresAt - 1 microsecond` | true | key is still valid |
| `expiresAt` | false | key is expired |
| `expiresAt + 1 microsecond` | false | key is expired |

Microseconds are used in the example because the schema is `TIMESTAMPTZ(6)`. If an application policy requires nanosecond boundaries, the DB schema/driver must support sufficient precision or the policy must be defined according to the actual stored precision.

## 13. Testing Time-Based Cleanup and Transactions

A scheduled cleanup deletes expired API keys:

```java
@org.springframework.stereotype.Service
public final class ApiKeyCleanupService {
    private final Clock clock;
    private final ApiKeyJdbcRepository repository;

    public ApiKeyCleanupService(
            Clock clock, ApiKeyJdbcRepository repository) {
        this.clock = clock;
        this.repository = repository;
    }

    public int purgeExpired() {
        Instant cutoff = clock.instant();
        return repository.deleteExpired(cutoff);
    }
}
```

Test using a fixed/mutable clock:

```java
import java.util.UUID;

@Autowired MutableClock testClock;
@Autowired ApiKeyJdbcRepository apiKeyRepository;
@Autowired ApiKeyCleanupService cleanupService;

@Test
void cleanupDeletesOnlyKeysExpiredAtCutoff() {
    Instant base = Instant.parse("2026-12-12T10:00:00Z");
    testClock.set(base);
    ApiKey expiresSoon = new ApiKey(
        UUID.randomUUID(), "a", base, base.plus(Duration.ofMinutes(15)));
    ApiKey expiresLater = new ApiKey(
        UUID.randomUUID(), "b", base, base.plus(Duration.ofMinutes(30)));
    apiKeyRepository.save(expiresSoon);
    apiKeyRepository.save(expiresLater);

    testClock.advance(Duration.ofMinutes(15));
    int deleted = cleanupService.purgeExpired();

    assertThat(deleted).isEqualTo(1);
    assertThat(apiKeyRepository.findValid(
        expiresLater.id(), testClock.instant())).contains(expiresLater);
}
```

The test creates two different expiries and verifies that only the key at the cutoff is deleted. `apiKeyRepository` and `cleanupService` dependencies are injected in the test; the schema must use the same migration as the repository.

### Transaction Boundaries of Batch Cleanup

If cleanup processes rows in batches/chunks, each chunk may commit separately. A test for a failure in chunk 2 must verify whether chunk 1 committed, how many rows remain, and restart behavior. `Clock.fixed` controls the cutoff **each time the service reads now**; to ensure the entire job uses the same cutoff, capture the instant once at the start of the job and pass it into every chunk rather than reading Clock per chunk and letting the cutoff drift while the job runs.

### Avoiding Races Between Cleanup and Token Usage Requests

An authentication request might check a token right as cleanup deletes it. The policy should rely on atomic authorization queries: the query returns the key only if not revoked and `expires_at > now`. Cleanup is only a storage optimization; it must not be the sole mechanism deciding token validity. Test concurrent operations with appropriate transactions/locking if races affect business correctness.

## 14. Token/JWT Expiry: Issuer and Verifier Clocks

A JWT has `iat` (issued at), `nbf` (not before), and `exp` (expiration) claims. The issuer and resource server may run on two nodes with slightly different clocks. If the verifier uses the system clock directly, tests struggle to check:

- Is a token rejected before `nbf`?
- At exact `exp`, is the token considered expired by policy?
- Is a 30-second clock skew tolerance applied correctly?
- If the issuer creates a token using a test Clock while the verifier uses real wall-clock time, does that produce mismatched results?

### A Timestamp Validator Policy to Verify

In principle:

```text
now = injectedClock.instant()
notBefore = token.nbf
expiresAt = token.exp

Accept only if:
  notBefore is absent OR now + allowedSkew >= notBefore
  expiresAt is absent OR now - allowedSkew < expiresAt
```

This is a conceptual representation; **do not reimplement JWT validation with these comparisons** if your security library already provides a verified validator. Use the framework's validator, inject Clock/skew via the API supported by that version, and verify the library's exact inclusive/exclusive semantics.

### Testing Token Expiry Time

```java
Instant now = Instant.parse("2026-12-12T10:00:00Z");
MutableClock clock = new MutableClock(now, ZoneOffset.UTC);
Duration skew = Duration.ofSeconds(30);

// Test fixture token with exp = now + 5 minutes.
String token = jwtIssuer.issue(
    subjectId, now, now.plus(Duration.ofMinutes(5)));

assertThat(jwtVerifier.isValid(token)).isTrue();

clock.advance(Duration.ofMinutes(5));
assertThat(jwtVerifier.isValid(token)).isFalse();
```

This illustrative snippet requires both `jwtIssuer` and `jwtVerifier` to use the **same test Clock**, or for the verifier to have its own controllable Clock. If the library allows 30 seconds of clock skew, also test `exp - skew - 1`, `exp - skew`, and `exp - skew + 1` according to the contract. Do not sign a token with a fixed time and verify it against the real system clock expecting the test to stay stable across days.

### Clock Skew Tolerance Is a Policy, Not a Way to Hide Unsynchronized Clocks

A grace period helps nodes tolerate minor clock drift, but the wider it is, the longer a token remains accepted after expiry or before activation. Set skew deliberately, monitor NTP/host clocks, and test the boundaries. Never increase skew just to stop CI tests from flaking.

## 15. Reservations, Leases, and Workers: Checking Expiry Does Not Prevent Stale Owners

A worker claims a job with a 30-second lease. When `lease_until <= now`, another worker can reclaim it. Clock injection makes expiry boundary testing easy, but **does not by itself stop the old worker from continuing to write**.

Example schema:

```sql
CREATE TABLE work_items (
    id UUID PRIMARY KEY,
    status TEXT NOT NULL,
    lease_owner TEXT,
    lease_token BIGINT NOT NULL DEFAULT 0,
    lease_until TIMESTAMPTZ(6),
    completed_at TIMESTAMPTZ(6)
);
```

A claim uses `now` from the chosen authority:

```sql
UPDATE work_items
   SET status = 'RUNNING',
       lease_owner = :worker,
       lease_token = lease_token + 1,
       lease_until = :now + INTERVAL '30 seconds'
 WHERE id = :id
   AND (
       status = 'PENDING'
       OR (status = 'RUNNING' AND lease_until <= :now)
   )
RETURNING lease_token, lease_until;
```

Upon completion, the worker must use the fencing token:

```sql
UPDATE work_items
   SET status = 'COMPLETED',
       completed_at = :now
 WHERE id = :id
   AND status = 'RUNNING'
   AND lease_owner = :worker
   AND lease_token = :my_token;
```

If worker A holds token 4, the lease expires, and worker B claims token 5, A must not be able to complete using token 4. **Affected row count = 0** proves A has lost ownership. A fixed Clock makes testing the two claim instants straightforward, while unique/conditional updates + fencing protect against worker races.

### DB Time or Application Clock for Leases?

Leases shared across multiple nodes are usually safer when using **a single unified authority**, such as PostgreSQL time in claim/renew/complete statements, rather than each pod sending `Instant.now()` from its own host clock. If choosing application-authoritative time, you need clock synchronization, a maximum skew policy, and fencing. Testing with a single `MutableClock` in the same JVM **does not simulate clock skew between two pods**; test the authority design or simulate two skewed clocks.

### Testing Leases with MutableClock and PostgreSQL

```java
@Test
void expiredLeaseCanBeClaimedButStaleOwnerCannotComplete() {
    Instant start = Instant.parse("2026-12-12T10:00:00Z");
    testClock.set(start);
    UUID id = seedPendingWorkItem();

    Lease first = workRepository.claim(id, "worker-A",
        testClock.instant(), Duration.ofSeconds(30)).orElseThrow();

    testClock.advance(Duration.ofSeconds(30));
    Lease second = workRepository.claim(id, "worker-B",
        testClock.instant(), Duration.ofSeconds(30)).orElseThrow();

    assertThat(second.token()).isGreaterThan(first.token());
    assertThat(workRepository.complete(
        id, "worker-A", first.token(), testClock.instant()))
        .isZero();
    assertThat(workRepository.complete(
        id, "worker-B", second.token(), testClock.instant()))
        .isEqualTo(1);
}
```

This is a **test skeleton**: `Lease`, `seedPendingWorkItem`, `claim`, and `complete` are hypothetical repository APIs; corresponding SQL must be implemented and run against PostgreSQL Testcontainers. If the repository uses DB time, omit the `testClock.instant()` parameter and write a separate test for database-authoritative behavior. Do not conclude that `Clock.fixed` controlled the DB clock.

## 16. `@Scheduled`, Cron, and Business Time Are Two Separate Layers

A component:

```java
@Component
public class ExpiredKeyJob {
    private final ApiKeyCleanupService cleanupService;

    public ExpiredKeyJob(ApiKeyCleanupService cleanupService) {
        this.cleanupService = cleanupService;
    }

    @Scheduled(
        cron = "${jobs.api-key-cleanup.cron}",
        zone = "${jobs.api-key-cleanup.zone:UTC}")
    public void run() {
        cleanupService.purgeExpired();
    }
}
```

The `Clock` injected into `ApiKeyCleanupService` controls the **business cutoff**. It does not by default control when the cron trigger actually fires. Cron execution is coordinated by Spring's scheduler/`TaskScheduler` and runtime; a `Clock.fixed` bean elsewhere does not make the scheduler wait or jump to a future schedule.

The application must enable scheduling via `@EnableScheduling` in an appropriate configuration; tests for cleanup logic can invoke `run()` directly without waiting for the scheduler trigger.

### Testing Scheduled Job Business Logic Without Waiting for Cron

Invoke `run()` directly in an integration test:

1. Inject a fixed/mutable Clock into the cleanup service.
2. Seed records with expiries before and after the cutoff.
3. Call `job.run()` directly.
4. Query PostgreSQL to verify that the expected records were deleted.

This test proves the **logic of the scheduled task**, not that the cron triggers on schedule.

### Testing the Trigger Separately

If requirements call for verifying the scheduler trigger:

- Test the cron expression configuration, zone, and next-fire time with the schedule/cron API of your exact Spring version.
- For scheduler integration tests, use a controllable test scheduler or a trigger abstraction with its own clock.
- Wait for the trigger using a latch with a finite timeout; never sleep until a real cron time.
- Check timezone/DST and behavior on application restart or missed triggers.

Some Spring versions expose `TaskScheduler.getClock()` or clock-aware trigger mechanisms; the exact API depends on the version. Do not assume the business service's `Clock` bean is automatically used by the scheduler.

### Missed Executions and Multiple Instances

`@Scheduled` across multiple application replicas can run the same cron on every replica. Clock injection does not provide distributed locking, durable trigger history, or exactly-once execution. If cleanup/jobs must not run twice concurrently, use a clustered scheduler/lease/`JobRepository` and idempotent SQL; test multi-instance coordination separately.

## 17. DST and Recurring Schedules: Testing with ZoneRules

A cron job at "02:30 daily local time" can land on a DST gap or overlap. The policy must be documented explicitly:

| Scenario | Consequence | Question to Test |
|---|---|---|
| 02:30 does not exist on DST transition day | Trigger may be skipped or shifted to a valid time depending on scheduler | Should there be a catch-up run? |
| 02:30 occurs twice on DST fall-back | Two instants share the same local time | Run once or twice? |
| Server restarts during scheduled hour | Trigger missed | Catch up or skip? |
| Two nodes trigger together | Duplicate launch | Which shared identity/lock prevents duplicate execution? |

### Checking Gap/Overlap in Java

```java
ZoneId zone = ZoneId.of("Europe/Berlin");
LocalDateTime gapLocal = LocalDateTime.of(2026, 3, 29, 2, 30);
var gapOffsets = zone.getRules().getValidOffsets(gapLocal);
assertThat(gapOffsets).isEmpty();

LocalDateTime overlapLocal =
    LocalDateTime.of(2026, 10, 25, 2, 30);
var overlapOffsets = zone.getRules().getValidOffsets(overlapLocal);
assertThat(overlapOffsets).hasSize(2);
```

The dates in the example depend on the JDK/container tzdb; for integration tests, pin the JDK/container image and update the timezone database deliberately. A `ZoneRules` test proves the JDK applies the zone rules; it **does not** prove Spring scheduler/Quartz triggers the right number of times.

### Storing Business Date and Scheduled Instant

If a job processes "business date 2026-10-25 in Europe/Berlin", store both `business_date` and `zone_id` or an explicit schedule identity. Storing only `LocalDateTime 02:30` makes it ambiguous during a DST overlap whether it is the first or second instant. To prevent duplicate runs, the identifying key should be business date + schedule revision/occurrence ID per contract.

## 18. Clock in Retries, Backoff, and Next Attempt Times

A durable retry record stores `next_attempt_at` as a wall-clock instant so a worker knows when an item becomes eligible:

```sql
CREATE TABLE retry_tasks (
    id UUID PRIMARY KEY,
    status TEXT NOT NULL,
    attempts INTEGER NOT NULL,
    next_attempt_at TIMESTAMPTZ(6) NOT NULL,
    last_error_code TEXT
);

CREATE INDEX idx_retry_tasks_due
    ON retry_tasks(status, next_attempt_at);
```

Application-authoritative worker:

```java
public List<RetryTask> findDue(Clock clock) {
    Instant now = clock.instant();
    return repository.findDue(now);
}
```

Tests can seed `next_attempt_at` at three points:

- `now - 1 microsecond`: already due.
- `now`: due under inclusive condition `next_attempt_at <= now`.
- `now + 1 microsecond`: not due yet.

### Backoff Duration and Wall-Clock

When computing delays inside a process, use `Duration` and monotonic elapsed time for internal timeouts. When persisting a retry schedule across restarts, store `next_attempt_at` as an Instant/UTC. Never store `System.nanoTime()` in the DB because monotonic values have no meaning outside the process and do not survive reboots.

### Jitter Makes Tests Random Unless Injected

If backoff uses random jitter, inject a seeded `RandomGenerator`/jitter strategy or deterministic implementation in tests. A fixed Clock **does not make randomness deterministic**. Policy tests should verify the delay range/upper bound; integration tests need an explicit seed for repeatable results.

## 19. `Clock.offset` and `Clock.tick`: Useful Clock Utilities, Not Policy Replacements

Java provides factories to transform a Clock:

```java
Clock system = Clock.systemUTC();
Clock tenMinutesAhead =
    Clock.offset(system, Duration.ofMinutes(10));
Clock roundedToSeconds =
    Clock.tick(system, Duration.ofSeconds(1));

Clock fixed = Clock.fixed(
    Instant.parse("2026-12-12T10:00:00Z"), ZoneOffset.UTC);
Clock fixedPlusOneDay =
    Clock.offset(fixed, Duration.ofDays(1));
```

- `Clock.offset` creates a clock whose instant equals the base clock plus an offset. Useful for simulating a skewed node clock or creating relative instants.
- `Clock.tick` rounds observed instants to the chosen tick interval (e.g., seconds or minutes), useful when an application intentionally truncates time.
- `Clock.fixed` holds a constant instant, suitable for boundary testing.

### Do Not Use `Clock.tick` to Mask Precision Bugs

If production stores expiry to microseconds, a test using `Clock.tickMinutes` can miss a comparison bug in the final second. Use `tick` only when the application has an explicit rounding/truncation policy; otherwise, use exact instants and test values right next to the boundary.

### Use `Clock.offset` to Simulate Skew, Not to Fix Production Clocks

You can construct:

```java
Clock nodeA = Clock.fixed(
    Instant.parse("2026-12-12T10:00:00Z"), ZoneOffset.UTC);
Clock nodeB = Clock.offset(
    nodeA, Duration.ofSeconds(5));
```

Node B sees time 5 seconds later. This is a test fixture to verify clock skew policies, not a substitute for multi-process testing. If two nodes use different `Instant` values to claim the same lease, tests should verify that fencing/DB authority protects business state.

## 20. Business Windows and Inclusive/Exclusive Intervals

Many time bugs stem from undefined boundaries:

| Policy | Expression | Meaning |
|---|---|---|
| Common TTL | `now < expiresAt` | Expires right at `expiresAt` |
| Reservation window | `now >= startsAt && now < endsAt` | Inclusive start, exclusive end |
| Retry due | `nextAttemptAt <= now` | Eligible right at the due instant |
| Lease expired | `leaseUntil <= now` | Reclaimable right at expiry |
| Retention purge | `createdAt < cutoff` | Deletes only data strictly older than cutoff |
| Date-only coupon | `validFrom <= today && today <= validThrough` | Both dates inclusive |

Do not mix date-based rules with instant-based rules. A coupon "valid until end of December 31 Vietnam time" should be expressed as an instant interval appropriate for that zone, such as from start of `validFrom` inclusive to start of the day after `validThrough` exclusive.

### Computing Date Intervals by ZoneId

```java
LocalDate validThrough = LocalDate.of(2026, 12, 31);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant expiresAtExclusive =
    validThrough.plusDays(1).atStartOfDay(zone).toInstant();
```

Do not add `Duration.ofHours(24)` to compute the next calendar day in arbitrary zones; a DST day can be 23 or 25 hours long. Use `LocalDate.plusDays(1)` and resolve via `ZoneId`.

### Testing Month-End and Year-End Boundaries

With `Clock.fixed`, test:

- Dec 31 23:59:59.999... in the business zone still belongs to the old year.
- Start of Jan 01 in the business zone belongs to the new year.
- Feb 28, 2028 and Feb 29, 2028 in a leap year.
- Last days of months with 28, 29, 30, and 31 days.

Never assume every month has 30 days or that adding 30 × 24 hours equals one calendar month.

## 21. Clock in HTTP Requests, Caches, and Rate Limits

### API Key/Token Expiry over HTTP

Integration tests should use a real Spring Boot server and the same test Clock bean as the service:

1. Send a request to create a token over HTTP and read `expiresAt` from the response.
2. Send a request using the token right before expiry; expect 2xx.
3. Advance the test clock to exact `expiresAt`.
4. Resend the request; expect 401/403 per security contract.
5. Query PostgreSQL to verify the token still exists if the policy only checks expiry, or is marked revoked if cleanup is a separate action.

**Important point:** Spring Security/JWT decoders may use their own library Clock. Replacing the `Clock` bean in the application context does not automatically replace the clock of every security component; you must configure the validator/decoder with the same clock if the API test intends to control token expiry.

### Cache TTL

A cache may compute expiration based on:

- wall-clock `Instant` (when expiry must be stored/exchanged across nodes),
- a monotonic ticker (measuring in-process TTL, immune to clock jumps),
- or a TTL managed by Redis/a cache server.

A `Clock.fixed` test only controls a cache if the cache adapter actually accepts a Clock. When using Caffeine, Redis, or another cache server, test the corresponding abstraction/ticker/TTL API. Do not expect `MutableClock.advance()` to make Redis delete a key immediately; Redis TTL runs on the Redis server's clock.

### Rate Limit Windows

A fixed-window rate limiter based on epoch buckets can be tested with a fixed `Instant`:

```java
long bucket = Math.floorDiv(
    clock.instant().getEpochSecond(), 60);
```

At minute boundaries, the bucket changes. However, distributed rate limiters using Redis Lua/server time or token buckets with monotonic elapsed time must be tested according to their actual implementation. Check two requests at `59.999s` and `60.000s`, concurrent clients, and clock skew across app nodes.

### HTTP `Retry-After`

This header can express seconds or an HTTP-date. When parsing an HTTP-date, handle UTC/GMT, precision, and server/client clock skew. When generating the header, use the injected Clock; when testing client retries, control the retry policy's Clock/jitter separately without waiting in real time.

## 22. Clock in Events/Messages and Distributed Systems

An event may carry:

```json
{
  "eventId": "evt-123",
  "occurredAt": "2026-12-12T10:00:00Z",
  "publishedAt": "2026-12-12T10:00:02Z",
  "schemaVersion": 1
}
```

The two timestamps have different meanings:

- `occurredAt`: when the business event occurred at the producer (per the producer's clock/authority).
- `publishedAt`: when the publisher emitted the event, which may be later due to outbox delay.
- The consumer may record `processedAt` using its own clock; do not use it to infer business ordering across producers if clocks are not synchronized.

### Do Not Use Timestamps for Absolute Event Ordering

Two producers can have clock skew or emit events with identical timestamps. For ordering, use aggregate sequence/version, partition ordering, or domain logical clocks. `occurredAt` is useful for auditing/analytics, not as a replacement for event sequence numbers.

### Testing Event Time with a Fixed Clock

- Producer tests use `Clock.fixed` to verify payload `occurredAt`.
- Outbox integration tests verify the timestamp is written in the same transaction as the business row if required by policy.
- Kafka Testcontainers verify serialized timestamp format, timezone offset, and consumer mapping.
- Consumer tests use their own clock to evaluate "event too old" or SLA rules; verify boundaries with `Duration.between(event.occurredAt(), consumerClock.instant())`.

Do not compare producer and consumer timestamps as if two machines share the exact same wall clock; if policy requires a maximum age, define skew tolerance and monitor source clock health.

### Retention and Event Replay

When replaying old events, preserve the original `occurredAt`; never overwrite it with the replay time. If reprocessing time needs auditing, record separate `replayedAt`/`processedAt` fields. Tests must ensure replay does not turn an old event into a "new" one just because the consumer used `Clock.instant()` to replace the original payload timestamp.

## 23. Testcontainers and Database Clocks: What Tests Can Control

Testcontainers starts real PostgreSQL, but it does not provide a standard Java API to set a container's clock back to 2026 per test. Do not alter system time inside a container using privileged commands just for a simple integration test; doing so can affect the host/container runtime and create privilege-dependent tests.

### Three Strategies

| Strategy | What Tests Can Control | Best Fit |
|---|---|---|
| Application Clock passing `:now` to SQL | Full cutoff chosen by the test | Expiry/queries/business policies decided by the service |
| Database `CURRENT_TIMESTAMP` | Not directly controlled by the Clock bean | Testing real DB time semantics and transaction start |
| Test DB time abstraction via custom SQL function/view | Can inject a test authority if schema permits | Systems with a pre-designed DB time abstraction |

If the database is the authority, comparisons against `CURRENT_TIMESTAMP` can be tested relatively by seeding rows at `now() - interval '1 second'` and `now() + interval '1 hour'` within the same DB transaction/test. However, that is a **relative DB-clock test**, not a fixed-date test. Avoid asserting an absolute calendar timestamp when you do not control the database clock.

### SQL `CURRENT_TIMESTAMP` in a Transaction

PostgreSQL `CURRENT_TIMESTAMP` is the transaction timestamp. If a test opens a transaction and waits 10 seconds, a second query in the same transaction still sees the transaction start time. If you want time to advance between statements, use `clock_timestamp()`, bearing in mind its different semantics and dependence on real time.

Testcontainers helps verify this exact behavior; it does not make database time virtual.

### Using Testcontainers with Applications Having Multiple Datasources

If a business repository uses datasource A while `JobRepository`/outbox uses datasource B, injecting a single Clock bean does not guarantee both DBs record the same cutoff or transaction. Pass an `Instant cutoff` as a `JobParameter` or operation input to both adapters, and test commit/rollback separately. If DB time is the authority, decide explicitly which DB is the canonical source.

## 24. Creating Reusable Test Time Fixtures

A good fixture keeps time instants easy to read:

```java
public final class TestTimes {
    public static final Instant BASE =
        Instant.parse("2026-12-12T10:00:00Z");
    public static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    private TestTimes() {}

    public static Clock fixedBase() {
        return Clock.fixed(BASE, ZoneOffset.UTC);
    }

    public static MutableClock mutableBase() {
        return new MutableClock(BASE, ZoneOffset.UTC);
    }

    public static Instant expiryAfter(Duration ttl) {
        return BASE.plus(ttl);
    }
}
```

### Fixture Rules

- Base instants have explicit date/time and UTC offset.
- Each test creates a fresh clock or resets it before running.
- Use `Duration` for elapsed periods, `Period`/`LocalDate` for calendar days/months.
- Match precision to the DB schema when testing persistence.
- Never use `Instant.now()` inside fixtures to compute expected values.
- Never use a shared mutable clock across parallel tests.
- Never modify the OS or PostgreSQL container clock.

### Fixtures Should Not Hide the Logic Under Test

If a helper `TestTimes.expiryAfter(ttl)` computes expiry one way while the production service computes it differently, the test might validate the helper rather than the service. Use fixtures to supply **inputs/expected values**, while production code reads Clock and produces output itself; assert output against independently computed expectations.

## 25. Time and Determinism Test Matrix

A thorough test suite covers **boundaries, zones, persistence, schedulers, and concurrency**, not just a single token-expiry test.

| ID | Scenario | Clock/Fixture | Oracle |
|---|---|---|---|
| `TIME-01` | Create token | Fixed instant T | `createdAt=T`, `expiresAt=T+TTL` |
| `TIME-02` | Token right before expiry | T=expiry−1 precision unit | Valid |
| `TIME-03` | Token at exact expiry | T=expiry | Expired per policy |
| `TIME-04` | Token after expiry | T=expiry+1 precision unit | Expired |
| `TIME-05` | Mutable clock advance | Advance by exact TTL | State transitions at boundary |
| `TIME-06` | Mutable clock set backwards | Set earlier instant | Clock rollback policy verified |
| `TIME-07` | Coupon validFrom | T=validFrom | Inclusive start |
| `TIME-08` | Coupon validUntil | T=validUntil | Exclusive end |
| `TIME-09` | Business date UTC vs VN | Fixed instant near midnight | LocalDate matches zone |
| `TIME-10` | Leap day | 2028-02-28/29 | Calendar arithmetic correct |
| `TIME-11` | DST gap | ZoneRules at gap | No valid offsets |
| `TIME-12` | DST overlap | ZoneRules at overlap | Two valid offsets |
| `TIME-13` | PostgreSQL TIMESTAMPTZ mapping | Fixed microsecond instant | Round-trip matches schema precision |
| `TIME-14` | Query expiry boundary | SQL `expires_at > :now` | Matches service semantics |
| `TIME-15` | Cleanup cutoff | Rows before/at/after cutoff | Only rows matching policy deleted |
| `TIME-16` | DB transaction timestamp | Real PostgreSQL transaction | `CURRENT_TIMESTAMP` holds transaction start |
| `TIME-17` | Clock vs DB time | App fixed, DB current time | Test proves both sources independent |
| `TIME-18` | Lease expiry | Mutable clock + PostgreSQL | New worker claims at expiry |
| `TIME-19` | Stale lease owner | Fencing token incremented | Old worker updates 0 rows |
| `TIME-20` | Scheduler business logic | Fixed Clock, direct method call | Cleanup cutoff accurate |
| `TIME-21` | Cron trigger | Controlled scheduler/zone | Next fire matches config |
| `TIME-22` | Clock skew nodes | `Clock.offset` two nodes | Fencing/authority prevents double claim |
| `TIME-23` | Retry nextAttemptAt | T−1/T/T+1 | Only due tasks claimed |
| `TIME-24` | Backoff jitter | Seeded random strategy | Delay within range, deterministic |
| `TIME-25` | JWT exp/nbf | Issuer/verifier share test Clock | Claims accepted/rejected properly |
| `TIME-26` | Clock skew tolerance | Points around allowed skew | Policy boundary accurate |
| `TIME-27` | HTTP Retry-After | Fixed server clock | Header date/seconds accurate |
| `TIME-28` | Event occurredAt | Fixed producer clock | Payload timestamp independent of wall clock |
| `TIME-29` | Replay event | Preserve original occurredAt | Does not overwrite timestamp with replay time |
| `TIME-30` | Parallel test isolation | Two independent MutableClocks | Test A does not change test B's clock |
| `TIME-31` | Spring context cache | Shared context reset | Next test starts at expected instant |
| `TIME-32` | Container lifecycle | PostgreSQL Testcontainers | Does not reuse datasource to stopped container |

### Classifying Levels of Evidence

| Level | Example | Claim You Can Make |
|---|---|---|
| Unit | Service + `Clock.fixed` | Business boundary logic is correct for time inputs |
| Spring context | Test Clock bean replaces production bean | Dependency wiring uses the intended Clock |
| Database integration | PostgreSQL Testcontainers + app Clock | Mapping/queries/transactions use the passed instant |
| Scheduler integration | Real trigger + controlled scheduler | Trigger/zone/next-fire match scheduler config |
| Distributed integration | Two processes + shared DB/lock | Clock authority/fencing works across nodes |
| External integration | Real Kafka/Redis/JWT provider | Clock boundary of that specific dependency |

Never write a vague "time integration tested". Reports must specify which clock the test controlled and **which clocks remained real**.

## 26. CI: Avoiding Time-Related Flaky Tests

### Common Causes

| Anti-pattern | Why Flaky/Wrong | Fix |
|---|---|---|
| Calling `Instant.now()` directly in service | Test cannot pick the instant | Inject Clock |
| `Thread.sleep(15 minutes)` to test expiry | Slow, depends on scheduler/CI | Fixed/mutable clock |
| Asserting `now` within a narrow range | CPU load and timestamp resolution | Fixed instant and clear boundary |
| Using `Clock.systemDefaultZone()` | Zone differs across laptop/CI/container | `Clock.systemUTC()` + explicit ZoneId |
| Using `System.nanoTime()` to store expiry | Meaningless across processes/restarts | `Instant` for persistence |
| Using Clock to measure request duration | Wall clock can jump | Monotonic timer |
| One mutable singleton used in parallel | Tests mutate each other's clock | Dedicated clock, reset, or serialize |
| Testing app clock while SQL uses `CURRENT_TIMESTAMP` | DB still uses real time | Pass `:now` or test DB authority separately |
| `@Transactional` on test method | Hides commit boundary from other threads | Query via independent connection |
| Waiting for real cron in CI | Slow, DST/timezone/missed triggers | Test logic directly and trigger abstraction |
| Changing container system clock | Needs privileges, affects runtime | Do not do it; inject instant or test DB time |
| Testing nanosecond timestamps with `TIMESTAMPTZ(6)` | Precision mismatch | Use microseconds or normalize |
| Assuming 24 hours = 1 calendar day | Fails on DST | `LocalDate.plusDays` + ZoneId |
| Assuming two nodes share the same clock | Clock skew | Shared time authority/fencing |
| Using timestamps to order events | Clock skew/ties | Aggregate sequence/version |
| Not resetting test clock | Context cache retains old instant | Reset in `@BeforeEach` |
| Cleaning up by truncating entire tables | Races with other suites | Per-test IDs/container/schema |
| Using `@DirtiesContext` instead of DB cleanup | Closing context does not delete business data | Clean up by resource ownership |

### Sample Test Configuration

```properties
spring.batch.job.enabled=false
spring.datasource.hikari.maximum-pool-size=8
logging.level.org.springframework.jdbc=INFO
```

These properties are examples for Spring Boot integration tests. `spring.batch.job.enabled=false` prevents jobs from auto-launching on context startup; pool size must accommodate both the test observer and workers if two connections are open simultaneously. Do not carry a Hikari value over into production just because a test needed two connections.

### JUnit Lifecycle and Spring TestContext Cache

- Use `@BeforeEach` to reset `MutableClock` to the base instant.
- Use `@AfterEach` to release latches/tasks and clean up test-owned data.
- Do not run parallel methods sharing the same mutable singleton Clock.
- With `@Container static`, ensure the Spring context does not retain a datasource after the container stops.
- If a test uses multiple application contexts, give each context its own Clock bean.
- If a test uses a scheduler/executor, shut it down and await task completion before container teardown.

### Do Not Use `@Transactional` as a Time-Reset Tool

Transaction rollback only reverts DB writes inside that transaction; it does not reset Clock, schedulers, HTTP providers, or Kafka. Clocks must be reset separately, DB data cleaned up separately, and background tasks stopped separately.

### Test Reports


## 27. Practice Exercises with Guided Solutions

**Context:** A platform provides API keys, coupons, and reservations. An API key expires after 15 minutes, a coupon has a business window in Vietnam time, a reservation holds a seat for 30 seconds, a cleanup job runs on cron, and workers claim tasks with leases. PostgreSQL stores timestamps; Kafka receives an event when a reservation is confirmed.

### Exercise 1 — Refactor Code Calling the System Clock Directly

Given the code:

```java
public boolean canRedeem(Coupon coupon) {
    LocalDate today = LocalDate.now();
    return !today.isBefore(coupon.validFrom())
        && !today.isAfter(coupon.validThrough());
}
```

Requirements:

1. Inject `Clock` via constructor.
2. Inject an explicit `ZoneId businessZone`.
3. Read `LocalDate` from `clock.withZone(businessZone)` once.
4. Test before `validFrom`, on `validFrom`, on `validThrough`, and the day after `validThrough`.
5. State explicitly whether the coupon end date is inclusive or exclusive.

**Guided Solution:** With an inclusive end date, the condition is that the current date is not before `validFrom` and not after `validThrough`. If storing expiry as an instant, convert it to an interval from start of `validFrom` inclusive to start of the day after `validThrough` exclusive in the business zone.

### Exercise 2 — Test API Key Expiry with a Fixed Clock

Create a token at `2026-12-12T10:00:00Z` with a 15-minute TTL:

- Test at `10:14:59.999999Z`.
- Test at `10:15:00Z`.
- Test at `10:15:00.000001Z`.
- Verify that the service and SQL query share the same boundary.

**Guided Solution:** If the column is `TIMESTAMPTZ(6)`, use microsecond values. The policy `expires_at > now` and service `now.isBefore(expiresAt)` match; a query using `>=` does not match.

### Exercise 3 — Advance Time with MutableClock

Implement `MutableClock` using `AtomicReference<Instant>`:

1. Create a key at the base clock.
2. Advance 14 minutes 59 seconds; the key is still valid.
3. Advance 1 second; the key is expired.
4. Call `withZone` and verify that the instant is still shared.
5. Create two independent clock instances; advancing clock A does not affect B.

**Guided Solution:** `withZone` is another representation of the same instant in this utility; newly created instances require separate state. Do not use a shared singleton mutable clock for parallel tests.

### Exercise 4 — PostgreSQL Testcontainers and DB Authority

Write two tests:

- Test A: service passes a fixed `now` into `expires_at > now`; advance `MutableClock` and verify the result changes.
- Test B: query uses `CURRENT_TIMESTAMP`; verify that the Clock bean does not control DB results. Use rows relative to current DB time instead of asserting an absolute date.

**Guided Solution:** Test A tests application-authoritative time. Test B tests real PostgreSQL transaction time. Do not conclude that Clock injection controls DB time.

### Exercise 5 — Cleanup Deletes Only Expired Rows

Seed three keys:

| Key | expiresAt Relative to Cutoff | Expected |
|---|---|---|
| A | `cutoff - 1 microsecond` | Delete |
| B | `cutoff` | Delete if rule is less than or equal to cutoff |
| C | `cutoff + 1 microsecond` | Keep |

Run the cleanup service using a fixed clock; assert `affected rows = 2` and that C can still be queried.

**Guided Solution:** Use repository fixtures with distinct expiries; do not create all keys with the same TTL and infer that cleanup kept a subset.

### Exercise 6 — Business Date and DST

1. Use a fixed instant near UTC midnight to compute the date in `Asia/Ho_Chi_Minh`.
2. Use `Europe/Berlin` to test one DST gap and one overlap.
3. Propose a policy for a cron at 02:30 when local time does not exist or occurs twice.
4. Explain how to construct a schedule identity to prevent duplicate execution.

**Guided Solution:** A fixed Clock tests zone-based business logic; `ZoneRules` tests gap/overlap; a separate scheduler integration test verifies trigger behavior.

### Exercise 7 — Leases and Stale Workers

Two workers A and B both claim a row:

1. A claims at T, 30-second lease, token 4.
2. Clock advances 30 seconds.
3. B claims token 5.
4. A attempts to complete using token 4, update count = 0.
5. B completes using token 5, update count = 1.

**Guided Solution:** Clock injection provides deterministic expiry instants; conditional updates/fencing protect ownership. A single clock in a test does not simulate skew between nodes; add a clock-offset scenario if application-authoritative.

### Exercise 8 — Retry Tasks Due

Seed `next_attempt_at` before, at, and after `now`; worker queries eligible tasks.

- Verify the condition `next_attempt_at <= now`.
- Use `MutableClock` advance to transition a task from future to due.
- If jitter is present, inject a deterministic strategy/seed.
- Measure timeouts inside the worker with monotonic time, not wall-clock time.

**Guided Solution:** Persist `next_attempt_at` as `Instant`; use `Duration` for delays; a fixed Clock does not make random jitter deterministic.

### Exercise 9 — Scheduler and Clock

Create scheduled cleanup:

1. Test calling the method directly with a fixed clock, asserting cutoff and rows.
2. Test the cron expression/zone separately with a scheduler abstraction.
3. Simulate two application instances triggering concurrently.
4. Explain why `@Scheduled` does not automatically provide a distributed lock.

**Guided Solution:** Part A tests business logic, Part B tests the trigger, and Part C tests multi-instance coordination. Do not wait for real cron in CI.

### Exercise 10 — Write a Test Scope Report

Complete the template:

```text
Requirement: TIME-EXPIRY-001
Test: ApiKeyPostgresIT.databaseLookupUsesInjectedClockAtExactExpiry
Clock:
  MutableClock at 2026-12-12T10:00:00Z
Real:
  Spring TestContext, ApiKeyService bean, JdbcTemplate,
  PostgreSQL Testcontainers, TIMESTAMPTZ(6)
Stimulus:
  Create key; advance injected clock by 15 minutes
Evidence:
  Service query changes from valid to expired at boundary;
  stored row remains present; query uses expires_at > :now
Excluded:
  PostgreSQL CURRENT_TIMESTAMP, multi-node clock skew,
  real cron trigger, JWT provider clock
Residual:
  Host clock synchronization and external dependency time sources
```

**Passing Criteria:** A reviewer knows precisely which clock the test controlled, whether database time was controlled, what timestamp precision applies, and which dependencies actually ran.

## 28. Checklist Before Accepting Time-Dependent Tests

- [ ] Service/domain code receives `Clock` via constructor or explicit dependency.
- [ ] No direct calls to `Instant.now()`/`LocalDate.now()` in logic under test.
- [ ] Production uses a single clearly configured system Clock source, typically UTC.
- [ ] Business `ZoneId` is passed explicitly rather than relying on the default JVM timezone.
- [ ] Use `Instant` for absolute points in time and `Duration` for elapsed spans.
- [ ] Use `LocalDate`/`Period` for calendar date/month rules.
- [ ] Use `System.nanoTime()` or a monotonic ticker for in-process elapsed time.
- [ ] Do not store `System.nanoTime()` values in the DB or messages.
- [ ] Expiry boundaries are explicitly defined: inclusive or exclusive.
- [ ] Tests cover before-expiry, at-expiry, and post-expiry.
- [ ] Test precision matches the database column/driver.
- [ ] `Clock.fixed` is used for scenarios that do not require advancing time.
- [ ] `MutableClock` lives only in test support and maintains isolated state per test.
- [ ] `MutableClock.withZone` preserves shared-instant semantics.
- [ ] Parallel tests do not share a mutable singleton clock.
- [ ] Clock is reset in `@BeforeEach` or via a context fixture with a clear lifecycle.
- [ ] Spring TestContext selects the test Clock bean via qualifier/primary.
- [ ] Production Clock bean and test Clock bean are not ambiguous.
- [ ] Service and repository use the same cutoff instant if the application is the authority.
- [ ] SQL boundaries match domain policy, e.g., `expires_at > :now`.
- [ ] DB-authoritative time is clearly distinguished from application Clock.
- [ ] Never claim `Clock.fixed` controls PostgreSQL `CURRENT_TIMESTAMP`.
- [ ] `TIMESTAMPTZ` is used for instants; schedule `ZoneId` is stored separately when needed.
- [ ] Timestamp round-trip tests match actual schema precision.
- [ ] Testcontainers uses real PostgreSQL for SQL/transaction semantics that need verification.
- [ ] Do not alter host/container system clocks just to test expiry.
- [ ] Scheduler business logic and scheduler triggers are tested separately.
- [ ] Cron has an explicit zone; DST gaps/overlaps have a defined policy.
- [ ] Missed triggers/catch-up and multiple scheduler instances have coordination.
- [ ] Leases use a unified time authority and fencing tokens when needed.
- [ ] Tests verify stale workers cannot commit after lease ownership changes.
- [ ] Retry schedules store `nextAttemptAt` as `Instant`; internal timeouts use monotonic time.
- [ ] Random jitter is seeded/injected separately; Clock does not fix randomness.
- [ ] JWT issuer/verifier use a controllable clock on the actual validator.
- [ ] Clock skew tolerance is a tested policy, not a workaround for unsynchronized host clocks.
- [ ] Cache/Redis TTLs are tested using their respective abstraction/ticker or server semantics.
- [ ] Original event `occurredAt` is not overwritten with replay time.
- [ ] Event ordering relies on sequence/version when clock skew is possible.
- [ ] JUnit tests do not use long sleeps to wait for expiry or cron.
- [ ] Latches/async waits have finite timeouts and full teardown.
- [ ] Test fixtures have expected instants independent of production code.
- [ ] Each test owns its own data; shared tables are not truncated.
- [ ] Do not use `@Transactional` test methods to hide commit boundaries from worker threads.
- [ ] Spring context/container lifecycle does not hold connections to stopped containers.
- [ ] CI reports confirm the intended test methods executed, not skipped or 0 tests.
- [ ] Reports clearly state which clocks were controlled and which remained real.

## 29. Summary

**Injecting Clock to test expiration and time-based conditions** turns "now" from a hidden dependency into a controllable input. With `Clock.fixed`, tests verify before-expiry, exact-expiry, and post-expiry points accurately. With `MutableClock`, tests step through multi-stage lifecycles without waiting in real time. By injecting Clock into Spring via constructors and swapping the bean in Spring TestContext, integration tests can verify service wiring, PostgreSQL mapping/queries, transactions, and business state together.

However, Clock injection only controls components that actually read that Clock. PostgreSQL `CURRENT_TIMESTAMP`, Redis TTL, Kafka brokers, HTTP providers, scheduler triggers, and kernel monotonic timers each have their own time sources. Therefore, we must separate **wall-clock Instant** for storing absolute instants, **monotonic time** for measuring durations, **ZoneId** for determining business dates, and **DB time** when the database is the chosen authority. DST, precision, clock skew, and lease ownership each require explicit policies.

A reliable test suite combines JUnit for boundary logic, Spring TestContext for Clock beans, PostgreSQL Testcontainers for persistence and SQL semantics, and boundary-appropriate tests for schedulers, messaging, and caches. Use deterministic time fixtures, dedicated IDs, bounded latches, and terminal-state oracles. Avoid long sleeps or mutating CI system clocks. When reporting results, state explicitly which clocks the test controlled, which dependencies ran for real, and which parts still rely on external clocks.

**Self-Assessment Questions:** If a service uses `Clock.fixed` while SQL uses `CURRENT_TIMESTAMP`, which clock is the test actually checking? If a token expires at exact `expiresAt`, do the service and repository make the same decision? If a job scheduled in local time hits a DST gap, does the system skip, shift, or catch up? If worker B claims a lease after A expires, what fencing prevents stale A from committing? A solid test answers with **concrete instants, zones, precision, transactions, and evidence from real dependencies**, not merely fast execution.
