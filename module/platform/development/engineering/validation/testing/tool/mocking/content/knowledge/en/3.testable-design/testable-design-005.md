# Encapsulating Clocks, ID Generators, and Random Number Generators

## Learning Objectives

Current time, random IDs, and random numbers are hard-to-control inputs in unit tests. If a class directly calls `Instant.now()`, `UUID.randomUUID()`, or `new Random()` deep inside business logic, the same test can produce different results across runs or depend on the actual wall-clock time.

Design for testability by turning these input sources into **explicit dependencies** and passing them into the object under test. After this lesson, you can:

- Encapsulate time with `java.time.Clock` and fix time in tests.
- Route ID generation through an interface or `Supplier` so tests use deterministic IDs.
- Pass random number generators into logic, using seeds or stubs to control outcomes.
- Choose the right tool for ordinary random data versus security-sensitive data.
- Verify business behavior without waiting for a real clock, relying on fresh IDs, or depending on luck.

## 1. Why Encapsulate Non-Deterministic Sources?

A business class often needs to know "what time is it now?", "what ID does this order have?", or "which element should be picked at random?". These questions have answers that change by environment or execution.

```java
final class CouponService {
    Coupon create(String customerId) {
        Instant createdAt = Instant.now();
        UUID id = UUID.randomUUID();
        int suffix = new Random().nextInt(1_000);
        return new Coupon(id, customerId, createdAt, suffix);
    }
}
```

The code above couples coupon creation logic to the system clock, ID source, and a concrete random number generator. Tests struggle to control the creation timestamp, cannot choose the ID ahead of time, and cannot deliberately force a branch to process a specific random value. Tests may end up comparing time ranges, checking ID formats, or running loops repeatedly hoping to hit an edge case.

The design principle is to **let the business class use a time, ID, or randomness source supplied from the outside**. The application startup wires production implementations; tests pass deterministic implementations.

```mermaid
flowchart LR
    A[Composition root] --> B[CouponService]
    C[Clock] --> B
    D[IdGenerator] --> B
    E[RandomGenerator] --> B
    F[Test: fixed clock, fixed ID, stub random] -. replaces in tests .-> B
```

There is no need to build a custom framework for each source. Java already provides appropriate abstractions for time and random numbers; for IDs, a small functional interface or `Supplier<UUID>` usually suffices.

## 2. Passing a Clock into Objects via `java.time.Clock`

Instead of calling `Instant.now()` directly, call `Instant.now(clock)` with a `Clock` passed through the constructor.

```java
import java.time.Clock;
import java.time.Instant;

final class ExpirationService {
    private final Clock clock;

    ExpirationService(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return !Instant.now(clock).isBefore(expiresAt);
    }
}
```

In production, the application supplies the system clock:

```java
ExpirationService service = new ExpirationService(Clock.systemUTC());
```

In tests, `Clock.fixed(...)` returns an unchanging time:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class ExpirationServiceTest {
    @Test
    void checksExpirationAtTheProvidedInstant() {
        Instant now = Instant.parse("2025-04-10T10:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        ExpirationService service = new ExpirationService(clock);

        assertFalse(service.isExpired(now.plusSeconds(60)));
        assertTrue(service.isExpired(now));
        assertTrue(service.isExpired(now.minusSeconds(60)));
    }
}
```

Tests do not need `Thread.sleep(...)`, are not slowed down waiting for time to elapse, and do not depend on the machine's execution time. Before-expiration, exact-expiration, and past-expiration cases can all be verified accurately.

### Choosing Time Zones Intentionally

`Instant` represents an absolute point in time in UTC. When business rules depend on local dates or times, the time zone must be specified explicitly:

```java
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
Clock businessClock = Clock.system(businessZone);
LocalDate businessDate = LocalDate.now(businessClock);
```

For example, a "daily" quota should be evaluated in the business's time zone, not necessarily the server's default time zone. In tests, construct `Clock.fixed(instant, businessZone)` to verify exact day-rollover boundaries. When storing timestamps, typically store `Instant`; convert to the business time zone only when applying calendar rules.

`Clock.offset(...)` can create a clock offset by a duration relative to another clock, which is useful for certain test scenarios. However, `Clock.fixed(...)` is usually the simplest choice for unit tests. Only write a custom mutable clock when the logic genuinely requires simulating time advancing within a single test.

## 3. Passing an ID Generator into Objects

IDs are typically generated when an entity is created. If `UUID.randomUUID()` is called inside the service, tests cannot choose a specific ID to assert against or link with other data. We can introduce a small interface as a boundary:

```java
import java.util.UUID;

@FunctionalInterface
interface ReservationIdGenerator {
    UUID nextId();
}
```

The service knows only this abstraction:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

record Reservation(UUID id, Instant createdAt) {}

final class ReservationService {
    private final Clock clock;
    private final ReservationIdGenerator idGenerator;

    ReservationService(Clock clock, ReservationIdGenerator idGenerator) {
        this.clock = clock;
        this.idGenerator = idGenerator;
    }

    Reservation create() {
        return new Reservation(idGenerator.nextId(), Instant.now(clock));
    }
}
```

Production can wire in random UUIDs:

```java
ReservationService service = new ReservationService(
    Clock.systemUTC(),
    UUID::randomUUID
);
```

Tests supply a fixed ID:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class ReservationServiceTest {
    @Test
    void createsReservationWithKnownIdAndTime() {
        UUID expectedId = UUID.fromString("123e4567-e89b-12d3-a456-426614174000");
        Instant expectedTime = Instant.parse("2025-04-10T10:00:00Z");
        Clock clock = Clock.fixed(expectedTime, ZoneOffset.UTC);
        ReservationIdGenerator ids = () -> expectedId;
        ReservationService service = new ReservationService(clock, ids);

        Reservation result = service.create();

        assertEquals(new Reservation(expectedId, expectedTime), result);
    }
}
```

Because the interface has a single method, the test can use a lambda instead of Mockito. This is a **simple stub**: each time it is called, it returns the known ID. If a test needs multiple IDs, you can use a list and an iterator to dispense IDs in sequence; initialize a separate iterator inside each test to avoid sharing state across parallel tests.

When no domain-specific name is needed, `Supplier<UUID>` from `java.util.function` also fits:

```java
import java.util.UUID;
import java.util.function.Supplier;

Supplier<UUID> idGenerator = UUID::randomUUID; // production
Supplier<UUID> fixedId = () -> expectedId;     // test
```

Prefer domain-named interfaces when a project has multiple ID types, IDs have dedicated types like `OrderId`/`CustomerId`, or ID generation has rules to express. Avoid using a generic `Supplier<String>` for many purposes because an overly broad type makes it easy to pass the wrong dependency by mistake.

## 4. Passing a Random Number Generator into Objects

Random numbers are often used to pick items, split experiment groups, add jitter to retries, or simulate data. In Java 17+, `java.util.random.RandomGenerator` provides a common abstraction for random number generators.

For example, a service picking a seat among available seats:

```java
import java.util.random.RandomGenerator;

final class SeatPicker {
    private final RandomGenerator random;

    SeatPicker(RandomGenerator random) {
        this.random = random;
    }

    int chooseSeat(int seatCount) {
        if (seatCount <= 0) {
            throw new IllegalArgumentException("seatCount must be positive");
        }
        // nextInt(bound) returns a value from 0 (inclusive) to bound (exclusive).
        return random.nextInt(seatCount) + 1;
    }
}
```

Production can use the default implementation:

```java
SeatPicker picker = new SeatPicker(RandomGenerator.getDefault());
```

In tests, use Mockito to force a result at a specific position:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import java.util.random.RandomGenerator;
import org.junit.jupiter.api.Test;

class SeatPickerTest {
    @Test
    void convertsZeroBasedRandomIndexToSeatNumber() {
        RandomGenerator random = mock(RandomGenerator.class);
        when(random.nextInt(5)).thenReturn(2);
        SeatPicker picker = new SeatPicker(random);

        assertEquals(3, picker.chooseSeat(5));
    }
}
```

This stub makes the test deterministic: with five seats and a random index of `2`, the service must return seat `3`. The test can intentionally verify boundary values by stubbing `0` or `seatCount - 1`. There is no waiting for a real generator to happen to produce the value under test.

### When to Use a Seed Instead of a Mock?

`java.util.Random` is an implementation of `RandomGenerator`. You can create a generator with a fixed seed:

```java
RandomGenerator random = new java.util.Random(42L);
SeatPicker picker = new SeatPicker(random);
```

The same seed and the same sequence of calls produce the same sequence of results, suitable for simulations or tests aiming to replay a random sequence. However, a test that only needs to force one specific branch is usually clearer using a stub returning the exact desired value. If a test relies on a generated sequence, changing the order of random calls can break the test even when business logic remains correct.

Do not write tests requiring "run repeatedly until the desired result appears." That makes tests slow, hard to reproduce, and prone to random failures. Verify the handling rules for each value using stubs or deterministic input data.

## 5. Combining Clock, ID Generator, and Random Generator

All three dependencies can be passed together via the constructor. The following example creates a booking with controlled ID, timestamp, and seat number:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import java.util.random.RandomGenerator;

record Booking(UUID id, Instant createdAt, int seatNumber) {}

final class BookingService {
    private final Clock clock;
    private final ReservationIdGenerator ids;
    private final RandomGenerator random;

    BookingService(Clock clock, ReservationIdGenerator ids,
                   RandomGenerator random) {
        this.clock = clock;
        this.ids = ids;
        this.random = random;
    }

    Booking createBooking(int seatCount) {
        if (seatCount <= 0) {
            throw new IllegalArgumentException("seatCount must be positive");
        }
        return new Booking(
            ids.nextId(),
            Instant.now(clock),
            random.nextInt(seatCount) + 1
        );
    }
}
```

The key point is that `BookingService` does not decide how to obtain time from the OS, which algorithm generates UUIDs, or which random implementation to use. Those decisions belong to the application wiring site:

```java
BookingService service = new BookingService(
    Clock.systemUTC(),
    UUID::randomUUID,
    RandomGenerator.getDefault()
);
```

The test replaces all three dependencies with controllable values:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import java.util.random.RandomGenerator;
import org.junit.jupiter.api.Test;

class BookingServiceTest {
    @Test
    void createsBookingFromControlledDependencies() {
        UUID id = UUID.fromString("123e4567-e89b-12d3-a456-426614174000");
        Instant now = Instant.parse("2025-04-10T10:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        ReservationIdGenerator ids = () -> id;
        RandomGenerator random = mock(RandomGenerator.class);
        when(random.nextInt(4)).thenReturn(1);
        BookingService service = new BookingService(clock, ids, random);

        Booking result = service.createBooking(4);

        assertEquals(new Booking(id, now, 2), result);
    }
}
```

The test does not need to compare timestamps against an allowable range, skip newly generated UUIDs, or retry multiple times to get the desired seat number. All relevant values are declared right in the test.

## 6. Notes on Randomness and Security

Not every random number generator is suitable for every purpose:

| Need | Typically appropriate choice | Notes |
|---|---|---|
| Picking elements, simulations, ordinary jitter | `RandomGenerator` or `Random` | Can use a seed to reproduce test results |
| Generating ordinary UUID identifiers | `UUID.randomUUID()` behind a `ReservationIdGenerator` | Tests should supply fixed IDs; do not test randomness by guessing UUIDs |
| Auth tokens, secret keys, security nonces | `SecureRandom` | Do not use `Random` or `RandomGenerator.getDefault()` as a source of secrets |

`SecureRandom` is the choice for data requiring unpredictability. You can inject a `SecureRandom` instance at the composition root and pass it through an appropriate abstraction; in modern Java, `SecureRandom` can also be used where `RandomGenerator` is accepted. Never replace `SecureRandom` with a publicly seeded generator in production configuration "for test convenience."

Additionally, do not assume every `RandomGenerator` implementation is thread-safe when shared across multiple threads. If an object is used concurrently, choose an implementation with appropriate concurrency characteristics or scope the generator appropriately. Tests should create fresh dependencies per test so runs do not affect each other's state.

## 7. Practices That Make Tests Hard to Maintain

| Problematic practice | More testable design |
|---|---|
| Calling `Instant.now()` directly in business logic | Inject `Clock`, call `Instant.now(clock)` |
| Calling `UUID.randomUUID()` scattered across services | Inject an ID generator or `Supplier<UUID>` |
| Creating `new Random()` every time a number is needed | Inject `RandomGenerator` at the appropriate scope |
| Using `Thread.sleep(...)` to wait for expiration | Use `Clock.fixed(...)` to test time milestones |
| Waiting for random to naturally produce boundary values | Stub specific values or use an intentional seed |
| Using a shared mutable static clock across all tests | Create a separate clock in each test and pass via constructor |
| Using ordinary pseudo-random generators for secret tokens | Use `SecureRandom` for security purposes |

You do not need to mock every dependency. `Clock.fixed(...)` is already a useful implementation for tests; an ID generator can be a lambda; use Mockito for dependencies only when stubbing or interaction verification is needed. The simplest approach is usually the easiest to read and least costly to maintain.

## 8. Process for Applying to an Existing Class

1. Find direct calls to `Instant.now()`, `LocalDate.now()`, `UUID.randomUUID()`, `Math.random()`, or instantiations of random generators.
2. Identify which classes actually need those values; do not pass dependencies through classes that do not use them.
3. Choose narrow abstractions: `Clock` for time, a domain-named interface or `Supplier` for IDs, `RandomGenerator` for ordinary randomness.
4. Add constructor injection and update production wiring sites to supply real implementations.
5. In unit tests, use a fixed clock, fixed IDs, and stubbed or seeded randomness.
6. Verify business outcomes and boundary cases; only `verify` calls when the interaction itself is part of the contract to protect.

When refactoring legacy code, you may keep a convenience constructor that builds production dependencies if it fits the project structure, while ensuring business logic goes through the injected dependencies. Avoid creating static setters for tests to swap global clocks or generators because parallel tests can overwrite each other's state.

## 9. Knowledge Self-Check

**Scenario A:** A coupon expires at an exact point in time. What should you use to test before expiration, at expiration, and past expiration without waiting for real time?

**Answer:** Inject `Clock` and use `Clock.fixed(...)` with different `Instant` values for each case.

**Scenario B:** A test needs to confirm a reservation is created with a known ID. Do you need to mock `UUID` or verify that the UUID looks random?

**Answer:** No. Inject `ReservationIdGenerator` or `Supplier<UUID>` and use a lambda returning a fixed UUID.

**Scenario C:** A branch only executes when the number generator returns the last index. How do you test that branch stably?

**Answer:** Stub `RandomGenerator.nextInt(bound)` to return `bound - 1`, then assert the result. Do not loop tests waiting for random chance to produce that value.

**Scenario D:** A system needs to generate authentication tokens. Should you use `RandomGenerator.getDefault()` because it is easy to inject and seed?

**Answer:** No. Use `SecureRandom` for values requiring unpredictability; tests can swap the dependency with a dedicated stub or fake without changing production security configuration.

### Key Takeaways

- Time, IDs, and randomness are inputs; turn them into explicit dependencies.
- `Clock.fixed(...)` enables exact time testing without `sleep` or fragile time-window comparisons.
- An ID generator can be a domain interface or `Supplier`; tests use fixed IDs.
- `RandomGenerator` allows choosing implementations, using seeds, or stubbing values to test specific branches.
- Choose `SecureRandom` for data requiring unpredictability and manage generators according to application concurrency characteristics.
- Keep tests focused on business outcomes; only verify interactions when they belong to the contract being protected.
