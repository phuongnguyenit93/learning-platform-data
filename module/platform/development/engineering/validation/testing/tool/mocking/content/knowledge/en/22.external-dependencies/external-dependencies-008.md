# Controlling UUIDs, Random Numbers, and Auto-Generated Data

> **External Dependencies — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> A Java unit test must be repeatable: identical inputs and dependency conditions must lead to a predictable outcome. That is hard to achieve if the SUT calls `UUID.randomUUID()`, `Math.random()`, `new Random()`, or reads current time directly to generate IDs, promo codes, sequence numbers, or request payloads. Getting different results on every run is not a Mockito flaw; it is a sign of **uncontrolled data generators**. This lesson shows how to push nondeterministic sources behind dependency boundaries, use stubs/fakes or `Clock.fixed` in the right places, verify outcomes with assertions, and use `ArgumentCaptor`/`verify` when inspecting outgoing data—while distinguishing **determinism in tests** from **randomness, uniqueness, and security in production**.

## 1. Hard-to-See Dependencies

The following code does not appear to call HTTP or a database:

```java
class OrderService {
    Order create(OrderRequest request) {
        UUID id = UUID.randomUUID();
        int discountPercent = (int) (Math.random() * 21);
        Instant createdAt = Instant.now();
        // Compute total, save order, and publish event...
        return null; // Illustrates structure only.
    }
}
```

Yet the SUT depends on three data sources **outside the test's control**:

- `UUID.randomUUID()` creates a new UUID, typically different on every call.
- `Math.random()` produces pseudorandom numbers not supplied directly by the test.
- `Instant.now()` depends on the system clock.

If there are also DB-sequence invoice numbers, `AUTO_INCREMENT` values, gateway transaction IDs, or server-stamped timestamps, those are likewise **dependency-generated data**. They are not necessarily random, yet can still make test expectations unstable.

**Common symptoms:**

1. A test tries to compare against a UUID literal, while the SUT generates a different UUID each run.
2. A test passes locally yet occasionally fails on CI because the random discount changes.
3. A test calls `Thread.sleep(...)` because timestamps come from wall-clock time.
4. A test depends on exact `Random.nextInt(...)` call ordering, and a refactor adding one extra draw breaks the entire suite.
5. A test mocks the repository yet still asserts a database-assigned order number as if it were a constant.

The core issue is not "we need more mocks," but **identifying every point where the system receives varying data**.

## 2. Distinguishing Types of Auto-Generated Data

| Data Source | Characteristics | Usually Appropriate Control Strategy |
| --- | --- | --- |
| `UUID.randomUUID()` | JDK-generated UUID; unpredictable value. | Inject `UuidSource` or `Supplier<UUID>`; test returns a fixed UUID. |
| `Random.nextInt(bound)` | Pseudorandom integer in range; stateful across calls. | Inject `RandomGenerator`, stub `nextInt(bound)` or use a sequence fake. |
| `Math.random()` | Static utility function; hard to control via DI if called directly in SUT. | Move behind an injectable random abstraction. |
| `Instant.now()` / `LocalDateTime.now()` | Environment- and timezone-dependent time. | Inject `java.time.Clock`; use `Clock.fixed(...)`. |
| DB sequence / auto-generated ID | Value assigned by the database. | Stub adapter to return a deterministic ID; use integration tests for real sequences. |
| ID returned by an HTTP gateway | External system data. | Mock gateway to return intentional response codes/IDs. |
| In-memory incrementing counter | Stateful across multiple calls. | Test-isolated fake/counter; assert monotonicity or uniqueness. |
| Auth/security token | Requires entropy and unpredictability in production. | Inject token generator port; test with fixed values, production uses an appropriate CSPRNG. |

**Not every auto-generated value should use a UUID.** Accounting invoice numbers, idempotency keys, public identifiers, DB primary keys, and secret tokens each have different contracts. Choose the right kind of generator before picking Mockito tools.

## 3. Principle: The SUT Decides *When an ID Is Needed*; the Generator Decides *Which ID*

A testable design separates two responsibilities:

```java
interface UuidSource {
    UUID nextUuid();
}
```

The SUT uses the abstraction:

```java
final class OrderService {
    private final UuidSource ids;

    OrderService(UuidSource ids) {
        this.ids = ids;
    }

    UUID newOrderId() {
        return ids.nextUuid();
    }
}
```

Production supplies the implementation:

```java
final class RandomUuidSource implements UuidSource {
    @Override
    public UUID nextUuid() {
        return UUID.randomUUID();
    }
}
```

In tests, use Mockito:

```java
UuidSource ids = mock(UuidSource.class);

UUID expected = UUID.fromString(
        "123e4567-e89b-42d3-a456-426614174000");

when(ids.nextUuid()).thenReturn(expected);

OrderService sut = new OrderService(ids);

assertEquals(expected, sut.newOrderId());
```

Static imports `Mockito.mock`, `Mockito.when`, and `Assertions.assertEquals` are assumed in the snippet. The code above is a minimal dependency injection example; Section 7 presents a complete business SUT rather than merely testing a pass-through method.

### Why Not `@Mock UUID`?

`UUID` is an **identifier value**, not an infrastructure port to mock. Tests should use real yet fixed UUIDs via `UUID.fromString(...)` and mock only the **UUID generator source**. That preserves real `equals`/`hashCode` semantics and UUID passing behavior.

There is no need to stub `UUID.toString()`, `equals(...)`, or value-object methods. Mocking value objects adds complexity for little benefit.

### You Do Not Always Need a New Interface

For small applications, you can inject a standard Java functional interface:

```java
import java.util.UUID;
import java.util.function.Supplier;

final class OrderIdFactory {
    private final Supplier<UUID> source;

    OrderIdFactory(Supplier<UUID> source) {
        this.source = source;
    }

    UUID createId() {
        return source.get();
    }
}

// Production:
OrderIdFactory production =
        new OrderIdFactory(UUID::randomUUID);

// Test:
UUID fixed = UUID.fromString(
        "123e4567-e89b-42d3-a456-426614174000");

OrderIdFactory sut = new OrderIdFactory(() -> fixed);
assertEquals(fixed, sut.createId());
```

`Supplier<UUID>` works well if the contract is simply "return a UUID." `UuidSource` carries clearer domain naming when you need dedicated rules, error handling, telemetry, or future ID-type changes. Both are far better than letting the SUT call `UUID.randomUUID()` in multiple places beyond test control.

## 4. UUIDs: Determinism in Tests Does Not Guarantee Uniqueness in Production

A version 4 UUID from `UUID.randomUUID()` has a huge value space and an extremely low collision probability under proper generation. Yet **low collision probability is not an absolute guarantee** and does not replace database unique constraints.

In unit tests, what usually needs to be proven is:

- The SUT **uses the ID returned by the source**, without mutating or replacing it.
- The ID is attached consistently to entities, events, and outgoing port requests.
- For two separate operations, the SUT can use **two distinct IDs** when the source supplies two distinct IDs.
- The SUT handles generator contract failures (such as returning `null`) per policy.

What you **should not** assert in business unit tests:

```java
// Brittle and misses the point if the SUT actually calls UUID.randomUUID():
assertEquals(
        UUID.fromString("123e4567-e89b-42d3-a456-426614174000"),
        sut.createOrder(...).id());
```

Without an injected fake source, that literal will almost certainly never match. If a test only needs a valid ID, assert `assertNotNull(id)` and relevant invariants; if you need to correlate the exact ID across multiple ports, **inject a fixed UUID**.

### Compare UUIDs by Value

```java
UUID first = UUID.fromString(
        "123e4567-e89b-42d3-a456-426614174000");
UUID second = UUID.fromString(
        "123e4567-e89b-42d3-a456-426614174000");

assertEquals(first, second);
```

Two UUID instances with identical contents compare equal by value. Never use `assertSame(...)` or Mockito `same(...)` unless the contract genuinely requires object identity (extremely rare for UUIDs).

### Fixed UUIDs in Tests Must Be Properly Formatted

`UUID.fromString(...)` throws `IllegalArgumentException` on invalid input. Use valid UUID literals and extract them into descriptively named constants:

```java
static final UUID ORDER_ID = UUID.fromString(
        "123e4567-e89b-42d3-a456-426614174000");
```

Never use real production customer or order IDs; fake constants in tests are both clearer and avoid leaking data.

## 5. `RandomGenerator`: Controlling Both Value and Bound

Java 17 includes the `java.util.random.RandomGenerator` interface. A service picking a 0–20% discount can be written as:

```java
import java.util.random.RandomGenerator;

final class DiscountPicker {
    private final RandomGenerator random;

    DiscountPicker(RandomGenerator random) {
        this.random = random;
    }

    int choosePercent() {
        return random.nextInt(21);
    }
}
```

`nextInt(21)` uses an **exclusive upper bound**, so valid values are `0..20`. This is an easy place for off-by-one errors:

| Call | Expected Result Range |
| --- | --- |
| `random.nextInt(1)` | Only `0`. |
| `random.nextInt(6)` | `0..5`. |
| `random.nextInt(21)` | `0..20`. |
| `random.nextInt(10, 21)` | `10..20` with the corresponding Java 17 overload. |

In unit tests:

```java
RandomGenerator random = mock(RandomGenerator.class);
when(random.nextInt(21)).thenReturn(10);

DiscountPicker sut = new DiscountPicker(random);

assertEquals(10, sut.choosePercent());
verify(random).nextInt(21);
```

This makes clear that the SUT requires **the exact bound 21**. If the SUT accidentally changes to `nextInt(20)`, the stub for `nextInt(21)` no longer matches; the test either gets the default `0` or a strict-stubbing mismatch, exposing the bug quickly.

**Values returned by Mockito are not validated by the real generator.** For example, you could still configure `thenReturn(99)` for `nextInt(21)`. That produces a response **violating the real generator's contract**. You can use it for defensive testing if the SUT guards against faulty dependencies, but never use an impossible value in a happy-path test.

### Default Primitive `0` Is a Source of False Positives

On a mock returning `int`, if you forget to stub:

```java
int percent = random.nextInt(21); // Mock may return 0 by default.
```

A test asserting only `percent >= 0` can **pass even without stubbing**. To verify the SUT actually uses the generated value, stub a **non-default** value such as `10` and assert a business result that depends on it.

## 6. Should You Use `new Random(42)` in Tests?

A pseudorandom generator with a fixed seed produces a **reproducible sequence**:

```java
import java.util.Random;

Random seeded = new Random(42L);

int first = seeded.nextInt(21);
int second = seeded.nextInt(21);
```

Pros:

- No mocking needed when testing an algorithm that draws many numbers.
- The same implementation and seed reproduce the sequence.
- Useful for simulations or property-based testing needing replayable inputs.

Limitations:

1. **Results depend on the generator algorithm**, call count, and **call order**. A refactor adding one extra draw shifts all subsequent values.
2. A fixed seed is **not proof of correctness** for random generation or probability distributions.
3. A fixed seed gives reproducibility only within a defined generator/algorithm; do not assume every `RandomGenerator` implementation yields the same sequence.
4. `java.util.Random` is unsuitable for generating security tokens or unpredictable secrets.

**Selection rule:** If a business test just needs `discount = 10%`, Mockito `when(random.nextInt(21)).thenReturn(10)` is clearer. If testing an algorithm consuming a random stream, injecting a seeded generator or fake sequence fits better.

### Do Not Static-Mock `Math.random()` by Default

Intercepting every `Math.random()` or `UUID.randomUUID()` call with static mocking ties tests to Mockito's instrumentation mechanism and interception scope. On core JDK classes and widely used static methods, static mocking can also face restrictions or cause side effects for library code running on the same thread.

A more stable technique is **wrapping the static call in a small adapter and injecting the adapter**. When legacy code truly cannot be refactored yet, static/constructor mocking can serve as a controlled transition step, not the default unit-testing architecture.

## 7. Complete Example: Order with UUID, Random Discount, and Fixed Timestamp

Problem: when creating an order, the service must:

1. Validate SKU, quantity, and unit price.
2. Fetch an ID from `UuidSource`.
3. Pick a discount percentage in `0..20` from `RandomGenerator`.
4. Compute total using `BigDecimal`, rounded to two decimal places.
5. Get the creation timestamp from `Clock`.
6. Save `GeneratedOrder`, then publish `OrderCreated`.

We keep the **real SUT**, mock only the two generators + two side-effect ports, and use `Clock.fixed` for time. The Java 17+ code below is a **self-contained test file** using JUnit Jupiter and `MockitoExtension`:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import java.util.random.RandomGenerator;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class GeneratedOrderServiceTest {

    static final UUID ORDER_ID = UUID.fromString(
            "123e4567-e89b-42d3-a456-426614174000");

    static final UUID NEXT_ORDER_ID = UUID.fromString(
            "123e4567-e89b-42d3-a456-426614174001");

    static final Instant FIXED_TIME =
            Instant.parse("2026-03-18T10:15:30Z");

    record OrderRequest(
            String sku,
            int quantity,
            BigDecimal unitPrice) { }

    record GeneratedOrder(
            UUID id,
            String sku,
            int quantity,
            int discountPercent,
            BigDecimal total,
            Instant createdAt) { }

    record OrderCreated(UUID orderId, Instant timestamp) { }

    interface UuidSource {
        UUID nextUuid();
    }

    interface OrderRepository {
        void save(GeneratedOrder order);
    }

    interface EventPublisher {
        void publish(OrderCreated event);
    }

    static final class GeneratedOrderService {
        private final UuidSource uuids;
        private final RandomGenerator random;
        private final Clock clock;
        private final OrderRepository repository;
        private final EventPublisher publisher;

        GeneratedOrderService(
                UuidSource uuids,
                RandomGenerator random,
                Clock clock,
                OrderRepository repository,
                EventPublisher publisher) {
            this.uuids = uuids;
            this.random = random;
            this.clock = clock;
            this.repository = repository;
            this.publisher = publisher;
        }

        GeneratedOrder create(OrderRequest request) {
            if (request == null
                    || request.sku() == null
                    || request.sku().isBlank()
                    || request.quantity() <= 0
                    || request.unitPrice() == null
                    || request.unitPrice().signum() <= 0) {
                throw new IllegalArgumentException("invalid order");
            }

            UUID id = uuids.nextUuid();
            if (id == null) {
                throw new IllegalStateException(
                        "UUID source returned null");
            }

            // nextInt(bound) uses an EXCLUSIVE upper bound.
            int discount = random.nextInt(21);
            if (discount < 0 || discount > 20) {
                throw new IllegalStateException(
                        "discount outside allowed range");
            }

            BigDecimal base = request.unitPrice().multiply(
                    BigDecimal.valueOf(request.quantity()));

            BigDecimal total = base
                    .multiply(BigDecimal.valueOf(100 - discount))
                    .divide(BigDecimal.valueOf(100),
                            2, RoundingMode.HALF_UP);

            Instant now = clock.instant();

            GeneratedOrder order = new GeneratedOrder(
                    id,
                    request.sku(),
                    request.quantity(),
                    discount,
                    total,
                    now);

            // Illustrative contract: persist before publishing event.
            repository.save(order);
            publisher.publish(new OrderCreated(id, now));

            return order;
        }
    }

    @Mock UuidSource uuids;
    @Mock RandomGenerator random;
    @Mock OrderRepository repository;
    @Mock EventPublisher publisher;

    @Captor ArgumentCaptor<GeneratedOrder> savedOrderCaptor;

    private GeneratedOrderService sut;

    @BeforeEach
    void setUp() {
        Clock fixedClock = Clock.fixed(
                FIXED_TIME, ZoneOffset.UTC);

        sut = new GeneratedOrderService(
                uuids, random, fixedClock, repository, publisher);
    }

    static OrderRequest validRequest() {
        return new OrderRequest(
                "BOOK", 2, new BigDecimal("125.00"));
    }

    @Test
    void dung_uuid_va_random_da_cap_de_tinh_tien_that() {
        when(uuids.nextUuid()).thenReturn(ORDER_ID);
        when(random.nextInt(21)).thenReturn(10);

        GeneratedOrder actual = sut.create(validRequest());

        // Check public output of the SUT.
        assertAll("generated order",
                () -> assertEquals(ORDER_ID, actual.id()),
                () -> assertEquals("BOOK", actual.sku()),
                () -> assertEquals(2, actual.quantity()),
                () -> assertEquals(10, actual.discountPercent()),
                () -> assertEquals(
                        new BigDecimal("225.00"), actual.total()),
                () -> assertEquals(FIXED_TIME, actual.createdAt())
        );

        // Verify cross-boundary side effects per contract.
        InOrder sequence = inOrder(repository, publisher);
        sequence.verify(repository).save(
                savedOrderCaptor.capture());

        GeneratedOrder stored = savedOrderCaptor.getValue();
        assertEquals(actual, stored);

        sequence.verify(publisher).publish(
                new OrderCreated(ORDER_ID, FIXED_TIME));
    }

    @Test
    void giam_gia_bang_khong_giu_nguyen_tong_tien() {
        when(uuids.nextUuid()).thenReturn(ORDER_ID);
        when(random.nextInt(21)).thenReturn(0);

        GeneratedOrder result = sut.create(validRequest());

        assertAll("zero discount",
                () -> assertEquals(
                        0, result.discountPercent()),
                () -> assertEquals(
                        new BigDecimal("250.00"), result.total())
        );

        verify(repository).save(result);
    }

    @Test
    void giam_gia_cao_nhat_hop_le_la_hai_muoi_phan_tram() {
        when(uuids.nextUuid()).thenReturn(ORDER_ID);
        when(random.nextInt(21)).thenReturn(20);

        GeneratedOrder result = sut.create(validRequest());

        assertAll("upper discount boundary",
                () -> assertEquals(
                        20, result.discountPercent()),
                () -> assertEquals(
                        new BigDecimal("200.00"), result.total())
        );

        // Verifying the bound matters for the 0..20 contract.
        verify(random).nextInt(21);
    }

    @Test
    void du_lieu_sai_khong_sinh_id_hay_tao_hieu_ung() {
        OrderRequest invalid = new OrderRequest(
                "BOOK", 0, new BigDecimal("125.00"));

        IllegalArgumentException error = assertThrowsExactly(
                IllegalArgumentException.class,
                () -> sut.create(invalid));

        assertEquals("invalid order", error.getMessage());

        verifyNoInteractions(
                uuids, random, repository, publisher);
    }

    @Test
    void nguon_uuid_tra_null_phai_dung_truoc_random() {
        when(uuids.nextUuid()).thenReturn(null);

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.create(validRequest()));

        assertEquals(
                "UUID source returned null", error.getMessage());

        verify(uuids).nextUuid();
        verifyNoInteractions(random, repository, publisher);
    }

    @Test
    void nguon_random_tra_ngoai_mien_khong_duoc_luu() {
        when(uuids.nextUuid()).thenReturn(ORDER_ID);
        // Simulate a faulty collaborator, not a real RandomGenerator.
        when(random.nextInt(21)).thenReturn(99);

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.create(validRequest()));

        assertEquals(
                "discount outside allowed range",
                error.getMessage());

        verifyNoInteractions(repository, publisher);
    }

    @Test
    void luu_that_bai_thi_khong_duoc_phat_event_thanh_cong() {
        when(uuids.nextUuid()).thenReturn(ORDER_ID);
        when(random.nextInt(21)).thenReturn(10);

        IllegalStateException storageError =
                new IllegalStateException("storage unavailable");

        doThrow(storageError).when(repository)
                .save(any(GeneratedOrder.class));

        IllegalStateException actual = assertThrows(
                IllegalStateException.class,
                () -> sut.create(validRequest()));

        assertSame(storageError, actual);
        verify(repository).save(any(GeneratedOrder.class));
        verifyNoInteractions(publisher);
    }

    @Test
    void hai_yeu_cau_nhan_hai_uuid_tu_nguon() {
        when(uuids.nextUuid())
                .thenReturn(ORDER_ID, NEXT_ORDER_ID);
        when(random.nextInt(21)).thenReturn(10, 20);

        GeneratedOrder first = sut.create(validRequest());
        GeneratedOrder second = sut.create(validRequest());

        assertAll("two generated IDs",
                () -> assertEquals(ORDER_ID, first.id()),
                () -> assertEquals(NEXT_ORDER_ID, second.id()),
                () -> assertNotEquals(first.id(), second.id()),
                () -> assertEquals(
                        new BigDecimal("225.00"), first.total()),
                () -> assertEquals(
                        new BigDecimal("200.00"), second.total())
        );

        verify(repository, times(2))
                .save(any(GeneratedOrder.class));
        verify(publisher, times(2))
                .publish(any(OrderCreated.class));
    }
}
```

### Why Is This Business Testing Rather Than Testing Mockito?

- `GeneratedOrderService.create(...)` **runs for real**: validation, monetary multiplication, percentage application, rounding, repository call, and event emission.
- Tests do not stub the SUT's `create(...)` method. `225.00` is the **result of real arithmetic**, given the fake `10%` response.
- `UuidSource` and `RandomGenerator` supply only two varying values. Stubbing them makes the environment **deterministic** without replacing the SUT's pricing logic.
- `Clock.fixed` uses a real JDK object to provide a fixed timestamp; no need to Mockito-mock everything.
- `ArgumentCaptor<GeneratedOrder>` captures the entity sent to the repository by the SUT and compares it against the returned value.
- `InOrder` verifies only **persist before publishing**, treated as a contract in this example. If production uses an outbox and asynchronous events, update the test to the new contract.
- Validation, null UUID, and out-of-range discount branches ensure **no bad data is persisted or success event emitted when the SUT has failed**.

### Why Does Testing Two UUIDs Not Prove Absolute Uniqueness?

Mockito returns `ORDER_ID` then `NEXT_ORDER_ID` as configured; the test proves the SUT **consumes and preserves the two values supplied by the source**. It **does not prove** the production generator will never collide. Storage-level uniqueness typically requires unique constraints and an appropriate collision-handling policy.

## 8. `ArgumentCaptor`: Checking Generated Data Is Passed to the Right Place

When the SUT creates an ID and passes both an entity and an event, an overly broad verification:

```java
verify(repository).save(any(GeneratedOrder.class));
verify(publisher).publish(any(OrderCreated.class));
```

proves only that calls happened with objects of those types. It **does not prove** the ID in the entity and event match.

You can pass an expected object because `record` supports component-wise equality:

```java
verify(repository).save(expectedOrder);
verify(publisher).publish(
        new OrderCreated(ORDER_ID, FIXED_TIME));
```

Or use a captor when checking fields individually:

```java
ArgumentCaptor<GeneratedOrder> orderCaptor =
        ArgumentCaptor.forClass(GeneratedOrder.class);

ArgumentCaptor<OrderCreated> eventCaptor =
        ArgumentCaptor.forClass(OrderCreated.class);

verify(repository).save(orderCaptor.capture());
verify(publisher).publish(eventCaptor.capture());

GeneratedOrder order = orderCaptor.getValue();
OrderCreated event = eventCaptor.getValue();

assertAll("generated data consistency",
        () -> assertEquals(ORDER_ID, order.id()),
        () -> assertEquals(order.id(), event.orderId()),
        () -> assertEquals(
                order.createdAt(), event.timestamp())
);
```

`GeneratedOrder`, `OrderCreated`, `ORDER_ID`, and `FIXED_TIME` come from the Section 7 example. When fields are immutable `UUID` or `Instant`, holding references causes no issues unlike capturing a mutable array. If a DTO contains mutable collections or arrays, a captor **does not deep-copy**; make defensive copies or snapshots if you must inspect exact state at call time.

### Do Not Verify Every Generator Call Just Because You Can

```java
verify(uuids).nextUuid();
verify(random).nextInt(21);
```

can be justified when invocation count and bounds are truly part of the contract. Yet in pricing tests, asserting the resulting ID and applied rate is usually more valuable than locking tests to how many times the ID generator was invoked. Do not add `verifyNoMoreInteractions(...)` on every generator if a legitimate change might later generate correlation IDs or metrics.

## 9. Multiple Generations: `thenReturn(a, b)` and `Answer`

If the SUT must generate two IDs:

```java
when(uuids.nextUuid())
        .thenReturn(ORDER_ID, NEXT_ORDER_ID);
```

Mockito returns the first ID on the first call, and the second ID on the next call. **Once the sequence is exhausted**, consecutive stubbing like this typically continues returning the last value on subsequent calls. Thus it fits scenarios with a **known call count**, though it can hide an unexpected third call.

When you want a **fail-fast** fake sequence if the SUT asks for too many IDs:

```java
Deque<UUID> ids = new ArrayDeque<>(
        List.of(ORDER_ID, NEXT_ORDER_ID));

when(uuids.nextUuid()).thenAnswer(invocation -> {
    if (ids.isEmpty()) {
        throw new AssertionError(
                "Unexpected extra UUID generation");
    }
    return ids.removeFirst();
});
```

This snippet needs `java.util.Deque`, `java.util.ArrayDeque`, and `java.util.List`. It is an example of a small, focused `Answer`. Avoid putting business logic such as total calculations, order state decisions, or promo eligibility inside an `Answer` just to mimic the SUT.

### For Multiple ID Types, Use Named Ports or Factories

If the application generates `orderId`, `requestId`, and `paymentId`, using one generic source where tests rely on call order ("call 1 order, call 2 payment") can be brittle. Consider an explicit API:

```java
interface BusinessIds {
    UUID newOrderId();
    UUID newCorrelationId();
}
```

Test:

```java
when(ids.newOrderId()).thenReturn(ORDER_ID);
when(ids.newCorrelationId()).thenReturn(CORRELATION_ID);
```

`CORRELATION_ID` is another valid UUID constant in the corresponding test. When the distinction between IDs has business meaning, named methods make tests easier to read and less fragile to the total call count on a shared `nextUuid()`.

## 10. Clocks and Time-Generated Data

Although the title focuses on UUIDs and random numbers, **auto-generated timestamps** frequently appear alongside them in entities or events. Never replace real time with `sleep` and "approximately equal" assertions when you can inject `Clock`.

### Using `Clock.fixed`

```java
Clock clock = Clock.fixed(
        Instant.parse("2026-03-18T10:15:30Z"),
        ZoneOffset.UTC);

Instant first = clock.instant();
Instant second = clock.instant();

assertEquals(first, second);
```

In production:

```java
Clock productionClock = Clock.systemUTC();
```

Key properties:

- Tests do not depend on when the CI machine runs.
- No waiting for the clock to tick to the next second.
- Expiration, TTL, and `expired` states can be tested with distinct fixed instants.
- Time zone handling stays explicit, especially when converting between `Instant` and `LocalDate`.

**Do not use `Clock.fixed` to conclude a scheduler will automatically trigger at that time.** `Clock` only provides time to code reading it; real schedulers need separate testing if they are part of the system.

### If Time Needs to Advance Step by Step

You can provide a test-controlled `Clock` or simple fake, while preserving consistent semantics. For most unit tests, **re-instantiating the SUT with a different `Clock.fixed(...)`** per scenario is simpler than mocking every method of `Clock`.

### Do Not Let the Machine's Default Time Zone Decide Outcomes

If the contract is storing UTC `Instant`s, use `Instant` and `Clock.systemUTC()` or `Clock.fixed(..., ZoneOffset.UTC)`. If the contract is local calendar dates, define `ZoneId` explicitly and use `LocalDate.now(clock)`; never let differing developer and CI machine time zones break tests.

## 11. Testing the Random Range Properly Without Brittle Distribution Tests

There are two distinct questions:

**Question A — Does business logic apply the chosen value accurately?**

This is the lesson's focus: stub `0`, `10`, `20` and assert the total amount. These tests are deterministic.

**Question B — Does the real generator produce a suitable random distribution?**

That is an implementation/algorithm question and should not be "proven" inside a single business unit test by counting a handful of draws.

Anti-pattern example:

```java
RandomGenerator random = new Random();

// Brittle if expecting an exact percentage in a few runs:
assertEquals(10, random.nextInt(21));
```

There is no reason a real draw will return `10`. Even asserting "in 100 runs, 20 must appear at least once" carries probabilistic failure risk, creating flaky tests.

If distribution evaluation is needed, use proper statistical testing with justified thresholds and reproducible seeds, without mixing statistical assertions into simple business tests. In pricing unit tests, **test boundary values 0 and 20 deterministically**.

### Testing Invariants Instead of Hitting a Random Sample

An algorithm using a real generator can be tested for the invariant `0 <= percent && percent <= 20` over many iterations, yet that test does not verify total calculations for each specific rate. The two test styles **complement one another**; neither replaces the other.

## 12. Auto-Generated Data from Databases or Gateways

Not every ID is created by `UUID.randomUUID()` in Java. For example, a repository may return an entity with a DB-assigned key:

```java
interface OrderRepository {
    SavedOrder insert(NewOrder order);
}

record NewOrder(String sku, int quantity) { }

record SavedOrder(long id, String sku, int quantity) { }
```

The SUT must pass the ID into an event after saving:

```java
SavedOrder saved = repository.insert(
        new NewOrder("BOOK", 2));

events.publish(new OrderCreated(saved.id()));
```

In unit tests, **stub the repository to return an intentional ID**:

```java
when(repository.insert(
        new NewOrder("BOOK", 2)))
        .thenReturn(new SavedOrder(501L, "BOOK", 2));
```

And verify the event carries `501L`. The event types in this snippet are a separate example, distinct from `OrderCreated(UUID, Instant)` in Section 7.

Do not hardcode expectations for an exact database sequence inside business-code unit tests; that is the adapter/DB's responsibility. If you must test migrations, unique indexes, or sequence increments, use integration tests with a real DB or appropriate environment.

### Gateway Returning a Transaction ID

```java
interface PaymentGateway {
    ChargeResult charge(ChargeRequest request);
}

record ChargeResult(String paymentId, boolean accepted) { }
```

The test can stub `paymentId` with a fixed string `"PAY-501"`, then verify the SUT preserves and forwards that ID accurately. Do not try to mock the **gateway's internal ID generator** that the test does not own; the gateway port is the proper boundary.

### Stateful Test Fakes

If a repository test needs incrementing sequence numbers, a fake can keep an internal counter:

```java
final class InMemoryOrderNumberSource {
    private long next = 501L;

    long nextNumber() {
        return next++;
    }
}
```

This is a simple fake with **no durability, transactions, or multi-thread synchronization**. Create a fresh fake per test so test order never affects results. Never infer that an in-memory incrementing counter behaves like a real database sequence under rollbacks or concurrent requests.

## 13. Duplicate UUIDs, `null` Returns, and Retry Policies

For external generators, the SUT should have a clear contract when the source returns an unusable value. In the complete example, returning `null` leads to:

```java
throw new IllegalStateException("UUID source returned null");
```

Tests prove **no entity is saved and no event is published** when no ID is obtained. That is a sensible policy for an order-creation service; other applications may retry, generate a fallback ID, or report a configuration error.

### When Collision Handling Is Required

One approach is trying a new ID if the repository reports the ID already exists:

```java
interface UuidSource {
    UUID nextUuid();
}

interface IdRegistry {
    boolean exists(UUID id);
}

final class UniqueIdAllocator {
    private final UuidSource source;
    private final IdRegistry registry;

    UniqueIdAllocator(UuidSource source, IdRegistry registry) {
        this.source = source;
        this.registry = registry;
    }

    UUID allocate() {
        for (int attempt = 0; attempt < 3; attempt++) {
            UUID candidate = source.nextUuid();

            if (candidate != null && !registry.exists(candidate)) {
                return candidate;
            }
        }
        throw new IllegalStateException("no available ID");
    }
}
```

Testing with Mockito:

```java
UUID duplicate = UUID.fromString(
        "123e4567-e89b-42d3-a456-426614174000");
UUID available = UUID.fromString(
        "123e4567-e89b-42d3-a456-426614174001");

UuidSource ids = mock(UuidSource.class);
IdRegistry registry = mock(IdRegistry.class);

when(ids.nextUuid()).thenReturn(duplicate, available);
when(registry.exists(duplicate)).thenReturn(true);
when(registry.exists(available)).thenReturn(false);

UniqueIdAllocator sut = new UniqueIdAllocator(ids, registry);

assertEquals(available, sut.allocate());

verify(ids, times(2)).nextUuid();
verify(registry).exists(duplicate);
verify(registry).exists(available);
```

**Important:** checking `exists` before inserting can still suffer from **race conditions** when multiple threads allocate IDs concurrently. This is only an example of **tested retry logic**, not a uniqueness guarantee for distributed systems. In production, use unique constraints/atomic inserts and handle uniqueness violations or proper ID allocation protocols. Integration tests must protect that policy.

### Do Not Assume UUID v4 Is a Counter

Two consecutive UUIDs imply neither time order nor monotonic increase. Never assert that the second ID must be "greater than" the first ID. If business rules require monotonicity, pick an ID type/generator designed for it rather than forcing `UUID.randomUUID()` to comply.

## 14. Idempotency Keys Differ from Internal IDs

A payment request may be resent after a timeout. If every retry generates a brand-new idempotency key:

```java
// Risk: every retry gets a new key so the gateway may treat it as a distinct request.
String key = UUID.randomUUID().toString();
gateway.charge(key, request);
```

then the same business action could be processed multiple times, depending on the gateway contract.

**The proper contract** is typically:

- Create one stable key for **one business intent**.
- **Reuse that key** when retrying the same intent.
- Create a new key only when it is a **different business transaction**.

Example API:

```java
interface PaymentGateway {
    ChargeResult charge(
            String idempotencyKey, ChargeRequest request);
}
```

The test needs no real random generation. Have `UuidSource` return a fixed key, then simulate the first send failing with a timeout:

```java
String stableKey = ORDER_ID.toString();

when(ids.nextUuid()).thenReturn(ORDER_ID);

// Illustrative assertion when the SUT supports retries:
// verify(gateway, times(2)).charge(eq(stableKey), any());
```

This is a **requirement skeleton**, not a complete unit test: to prove key reuse, the SUT must contain retry logic using the same key, and the test must stub the timeout/success responses per contract. Never put a commented verification with no Act code into a test and treat it as evidence.

Idempotency must also be enforced by the gateway and storage at the integration layer. Merely generating a fixed UUID in a unit test **does not make an API idempotent**.

## 15. Secret Tokens and OTP Codes: The Security Boundary

Not every random source shares the same requirements.

| Purpose | Production Source Choice | Testing Approach |
| --- | --- | --- |
| Pick a demo branch or discount rate | `RandomGenerator` / appropriate source. | Stub specific rates and boundary values. |
| Generate ordinary order UUIDs | `UUID.randomUUID()` if matching identity contract. | Inject `UuidSource`, return fixed UUID. |
| Generate session tokens, reset tokens, or secret keys | CSPRNG source such as `SecureRandom` and secure token design. | Inject token generator port; test fake values, never use seeded RNG in production. |
| Generate OTPs | CSPRNG, length/range policy, expiry, rate limits, protected storage. | Test format, expiry, and workflow using controlled source/`Clock`. |

**Never copy `new Random(42)` from tests into production** to generate tokens. A predictable seed makes outputs guessable. Tests can still supply a fixed token through a dependency to verify the SUT hashes/stores it, sends a notice, or rejects expired tokens properly; unpredictability must be ensured in the production implementation and verified via dedicated security review.

### Never Log Real Secrets in Tests

If the system generates sensitive tokens, avoid placing real tokens into logs or failure assertions containing PII or production data. In tests, use clearly fake strings such as `"test-token-value"`, never real credentials. Ensure test logs contain only fake fixtures.

## 16. Anti-Patterns and How to Fix Them

| Anti-Pattern | Why It Is Dangerous | Solution |
| --- | --- | --- |
| SUT calls `UUID.randomUUID()` directly and test asserts a UUID literal | Value is unpredictable. | Inject `UuidSource`/`Supplier<UUID>`. |
| SUT calls `Math.random()` in multiple places | Hard to control branches; flaky. | Use injectable `RandomGenerator`/abstraction. |
| Stub `random.nextInt(21)` yet assert only `discount >= 0` | Default `0` can pass by accident. | Stub a non-zero value and assert computed result. |
| Use `new Random(42)` and assert values at fixed positions in business tests | Random consumption order becomes an implementation detail. | Stub target values, or use a fake sequence when truly needed. |
| Use `Thread.sleep` to wait for a different timestamp | Slow and dependent on scheduling/CI. | Inject `Clock.fixed` or controllable clock. |
| Use `any(UUID.class)` in every verification | Fails to verify entity and event share the same ID. | Verify fixed UUID or captor + consistency assertions. |
| Mockito-mock `UUID` and stub `toString` | Unnecessary mocking of a value object. | Use real UUIDs; control the source. |
| Only verify `repository.save(any())` | Fails to check data generated by the SUT. | Captor/`eq` on specific entity. |
| Static-mock `UUID.randomUUID` in every test | Couples to instrumentation and interception scope. | Extract an injectable adapter/source. |
| Seed ordinary RNG for security codes | Tokens become predictable. | CSPRNG in production, deterministic source in tests. |
| Use `verify(times(1))` as proof UUIDs never collide system-wide | Observes only one test call. | Unique constraints and collision/retry policy. |
| Share a stateful sequence fake across multiple tests | State is consumed depending on execution order. | Give each test its own fake or isolated mock lifecycle. |
| Reuse the same UUID across operations while asserting uniqueness | Test fails to reflect distinct-ID requirement. | Supply distinct UUIDs per intent under test. |
| Publish event before checking persistence succeeded | May emit false success events. | Test storage failure branch and verify no event emitted; consider outbox. |

## 17. Organizing Tests with `MockitoExtension` and Strict Stubbing

Hard-to-maintain tests often pre-stub everything:

```java
@BeforeEach
void setUp() {
    when(uuids.nextUuid()).thenReturn(ORDER_ID);
    when(random.nextInt(21)).thenReturn(10);
    // Plus many more stubs for every case...
}
```

Yet validation tests must not call the generators. With `MockitoExtension` under strict stubbing, unused stubs raise `UnnecessaryStubbingException`. Therefore:

1. Let `@BeforeEach` construct the **real SUT** and test clock.
2. Place generator stubbing inside **the tests that actually generate IDs/random numbers**.
3. Keep validation tests free of stubbing and use `verifyNoInteractions(...)`.
4. Choose `when(...).thenReturn(...)` for value-returning methods; `doThrow(...)` for `void` methods simulating errors.
5. When multiple calls happen, use `thenReturn(a, b)` only when call count is part of the scenario.
6. Do not enable `lenient()` or `reset(...)` broadly to mask mismatched stubbing.

### Mismatch on `nextInt(bound)` Can Be a Real Bug

```java
when(random.nextInt(21)).thenReturn(10);
```

If the SUT accidentally changes to `nextInt(20)`, the test may receive a strictness mismatch warning, or receive a mock default if the mismatch is not caught by the test layout. Either way, asserting **discount = 10** and **total = 225.00** directly protects behavior. If the exact bound is part of the contract, add:

```java
verify(random).nextInt(21);
```

Yet avoid checking every other helper if they do not affect output or business safety.

## 18. When to Use Mocks, Fakes, or Fixed Real Data?

```mermaid
flowchart TD
    A[SUT needs generated data] --> B{Source type?}
    B -->|UUID / ID| C[Inject UuidSource or Supplier]
    B -->|Random number| D[Inject RandomGenerator]
    B -->|Timestamp| E[Inject Clock]
    B -->|DB/gateway ID| F[Mock adapter returning result]
    C --> G{One or multiple results?}
    D --> G
    G -->|Single fixed value| H[Mockito thenReturn]
    G -->|Known-length sequence| I[thenReturn a,b / sequence fake]
    G -->|Multi-step state| J[Dedicated fake with clear contract]
    E --> K[Clock.fixed / controllable clock]
    F --> L[Stub returned ID then assert forwarding]
    H --> M[Run real SUT, assert outcomes]
    I --> M
    J --> M
    K --> M
    L --> M
    M --> N[Verify key effects, avoid internal details]
```

| Scenario | Usually Best Choice |
| --- | --- |
| Test service calculating price with 10% discount | `when(random.nextInt(21)).thenReturn(10)`. |
| Test ID consistency between entity and event | `when(ids.nextUuid()).thenReturn(fixedUuid)`; assert/captor. |
| Test two order creations get two IDs from source | `thenReturn(id1, id2)` or sequence fake. |
| Test token expiring at a deterministic time | `Clock.fixed(...)` and fake token source. |
| Test simulation algorithm drawing many random values | Seeded generator or sequence fake, per contract. |
| Test database assigning primary key | Stub repository to return entity with fixed ID. |
| Test unique constraints / race conditions on save | Integration test against appropriate database. |
| Test token entropy strength | Evaluate CSPRNG algorithm/source separately; never use a few Mockito values as proof. |

## 19. Checklist Before Completing Unit Tests

1. **List every source of nondeterminism** on the SUT's path: UUIDs, random numbers, clocks, sequences, HTTP responses.
2. **Do not mock the SUT.** Instantiate the real SUT and inject data sources and dependency ports.
3. **Extract generators behind small ports** if the SUT currently calls static helpers directly.
4. **Use valid fixed fixture values** for IDs, rates, and timestamps.
5. **Match method signatures accurately**: `nextInt(21)` requires the right bound; `anyInt()` does not cover every count/overload.
6. **Stub per branch locally**, avoiding redundant stubbing in `@BeforeEach`.
7. **Test boundary values** of random ranges, such as `0` and `20`.
8. **Assert business outcomes**, not merely that the generator was called.
9. **Check consistency across return values, saved entities, and events**, using captors/expected values appropriately.
10. **Block side effects on invalid data**, such as null ID, out-of-range random value, or bad input.
11. **Use `Clock.fixed` when timestamps affect outcomes**, never real wall-clock time or `sleep`.
12. **When multiple IDs are generated**, distinguish needing distinct IDs vs. needing one stable idempotency key.
13. **Never treat mocks/captors as proof of system-wide uniqueness**; enforce unique constraints and DB-layer tests.
14. **Never swap ordinary RNG for CSPRNG** when generating security tokens.
15. **Verify test environment and lifecycle**, avoiding shared fake state, leaking static mocks, or disabled strictness.
16. **Place verifications at business boundaries**, avoiding locking algorithms to irrelevant generator call counts.

## 20. Self-Check Questions

**1. Why do unit tests comparing a specific UUID against `UUID.randomUUID()` usually fail?**  
Because the SUT generates unpredictable values. Inject a UUID source and stub a fixed UUID, or assert contract invariants if exact ID correlation is unnecessary.

**2. Should you create `@Mock UUID` to control IDs?**  
Not in most cases. Use a real, fixed UUID and mock the **ID generator source**. `UUID` is a value object.

**3. What range of values does `random.nextInt(21)` return?**  
From `0` to `20`, because the upper bound is exclusive. Tests should cover boundaries according to this range.

**4. Why can a test asserting only non-negative discount pass even if you forgot to stub `nextInt`?**  
A mock method returning `int` returns `0` by default, and `0` is non-negative. Stub `10` and assert the actually computed amount.

**5. Is `new Random(42L)` always better than Mockito `thenReturn(10)`?**  
No. Fixed seeds help when reproducing a sequence, whereas single-value business tests are usually clearer with `thenReturn(10)` and less coupled to random consumption order.

**6. How does `Clock.fixed(...)` help?**  
It makes the time observed by the SUT deterministic. Tests do not have to wait or depend on timezone/CI when checking `Instant`.

**7. Why verify that the ID in the saved entity and emitted event are equal?**  
Because a bug could make the SUT assign two different IDs to the same order. Use the stubbed UUID, expected object, or `ArgumentCaptor` to compare them.

**8. Does `verify(repository).save(any())` prove the total and UUID are right?**  
No. It proves only that a call matched the matcher. Assert the returned value and/or capture the object sent to the repository.

**9. If Mockito returns two UUIDs via `thenReturn(id1, id2)`, does the test prove production will never generate duplicate IDs?**  
No. It proves only that the SUT used the two values supplied in the test. Uniqueness requires an appropriate ID source, unique constraints, and collision handling.

**10. Can `Math.random()` be used to generate secure reset tokens?**  
No. Sensitive tokens require a cryptographic random source such as `SecureRandom`; tests can still inject fake tokens to verify the workflow.

**11. Should a new idempotency key be used on every retry of the same transaction?**  
Usually no. If the gateway contract relies on idempotency keys, retries of the same business intent should reuse a stable key; tests must verify this.

**12. Do validation tests need to stub UUID and random generators?**  
No, if validation must stop before calling those sources. Assert the exception and call `verifyNoInteractions(...)` for forbidden ports.

**13. Why is `UUID.fromString(...)` in tests better than an arbitrary ID string?**  
It produces a real, properly typed `UUID` object with value equality. Literals must be properly formatted to avoid fixture errors.

**14. If the SUT uses `random.nextInt(20)` instead of `nextInt(21)`, what should tests do?**  
Keep stubbing/verification specific enough—alongside outcome assertions—to catch the wrong bound. Do not loosen matchers to `anyInt()` just to make the test pass if `0..20` is the contract.

**15. Can an in-memory counter fake replace a real database sequence?**  
Not completely. It works for testing coordination in unit tests, yet does not simulate DB durability, transactions, or concurrent contention.

**16. If a generator returns `null` or an out-of-range value, what should be verified?**  
Per the chosen contract, assert the SUT throws or transitions to the appropriate state, and ensure **no bad data is persisted or success event published**.

**Conclusion:** UUIDs, random numbers, and auto-generated data are **external dependencies in the sense of test determinism**, even when not involving HTTP or databases. The most durable approach is passing them through **injectable sources** (`UuidSource`/`Supplier<UUID>`, `RandomGenerator`, `Clock`, or data adapters), stubbing/faking only needed responses, letting the **real SUT** run its calculations, and asserting outcomes/effects with JUnit + Mockito. When tests require uniqueness, idempotency, or entropy, verify the true contract at the right layer rather than mistaking a fixed test value for a production guarantee.
