# Separating Pure Business Logic from I/O Operations

In Java unit tests, Mockito lets us replace repositories, HTTP clients, message publishers, or other collaborators with test doubles. However, if a single method queries data, reads the clock, computes pricing rules, and sends notifications, tests can easily turn into a long chain of `when(...)` and `verify(...)` calls just to verify a simple calculation.

A more testable design is to **separate pure business logic** from **I/O operations**. The pure part takes input data and returns predictable results without depending on databases, networks, or execution timing. The orchestration part is responsible for fetching data, calling the pure logic, and performing the necessary side effects.

This mindset is commonly called **functional core, imperative shell**. You do not need to convert an entire application to functional programming. With Java and Mockito, this is a pragmatic way to **reduce the number of mocks needed**, increase unit test clarity, and avoid coupling tests to implementation details.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish business calculations, business decisions, and I/O tasks with side effects.
2. Identify hidden dependencies such as `Instant.now()`, `System.getenv(...)`, HTTP clients, or repositories called inside calculation functions.
3. Design a **pure business function** with clear inputs and outputs that behaves deterministically.
4. Separate the **application service** that orchestrates reading/writing data from the class that applies rules.
5. Write JUnit 5 tests **without Mockito** for the business core, and use Mockito **only at the I/O boundary**.
6. Test exceptions, side effects, and understand the difference between unit tests and integration tests.
7. Refactor incrementally from code mixing multiple responsibilities without breaking business contracts.

## 2. Two Kinds of Work in the Same Use Case

Suppose an application needs to quote an order: read the order from a data store, determine whether a discount applies, calculate shipping fees, and publish a quote event. Let's distinguish:

| Task | Which part does it belong to? | Why? |
| --- | --- | --- |
| Read order from database/API | **I/O** | Outcome depends on out-of-process state; may time out or fail to connect |
| Get current timestamp | **External data source** | Calling it at two different times can yield different results |
| Check GOLD customer tier and active promotion | **Pure business rule** if the timestamp is passed in | Same inputs always lead to the same conclusion |
| Calculate discount percentage, shipping fee, grand total | **Pure calculation** | Needs only the input values |
| Send quote event to a message broker | **I/O with side effects** | Affects another component; may fail |
| Read configuration from environment or filesystem | **I/O / configuration** | Depends on runtime environment; values should be supplied to logic |
| Write logs, metrics, or external audits | **Side effect** | Can be invoked from the shell instead of embedding directly in calculations |

**Not every method call is I/O.** Creating `new PriceQuote(...)`, processing an immutable `List`, comparing a provided `Instant`, or calling another pure function is still work for the pure core. Conversely, `Instant.now()` is not a network operation, yet it is still a data source that changes over time.

### What Does "Pure" Mean?

A function is considered pure in a practical sense when:

- **Deterministic:** given the same input values, it returns the same result or the same deterministic error.
- **No observable side effects:** does not make network calls, write to databases, mutate global variables, or modify input objects.
- **Dependencies expressed as parameters:** the rule does not secretly read the clock, environment configuration, or singleton state.

A pure function **can return a value describing an action to take**; actually sending an email or persisting data should live in the shell. A function can also throw deterministic exceptions for invalid data; such exceptions differ from environment-dependent network errors.

## 3. Signs of Design Mixing Logic and I/O

The example below uses hypothetical APIs to illustrate a service before refactoring:

```java
final class LegacyQuoteService {
    private final OrderRepository orders;
    private final EventClient events;

    LegacyQuoteService(OrderRepository orders, EventClient events) {
        this.orders = orders;
        this.events = events;
    }

    long quoteAndPublish(String orderId) {
        OrderEntity order = orders.load(orderId); // I/O
        java.time.Instant now = java.time.Instant.now(); // Hidden time

        long discount = 0;
        if (order.isGold()
                && order.isPromotionEnabled()
                && now.isBefore(order.getPromotionEndsAt())) {
            discount = order.getSubtotalVnd() / 10;
        }

        long afterDiscount = order.getSubtotalVnd() - discount;
        long shipping = afterDiscount >= 300_000L ? 0L : 25_000L;
        long total = afterDiscount + shipping;

        events.publish(orderId, total); // I/O
        return total;
    }
}
```

The types `OrderRepository`, `OrderEntity`, and `EventClient` in this snippet are **illustrative APIs of a hypothetical system**, not built-in Mockito classes. The goal is to point out four tasks co-located in one method:

1. Reading data from an external source.
2. Obtaining the current time.
3. Making decisions and calculating prices.
4. Publishing an event to another system.

To test the "expired promotion" branch, the test author may have to construct an entity, stub the repository, control the system clock, and intercept the event publisher. If the pricing formula changes while I/O stays the same, all those simulation steps still appear. This makes **the complexity of the test greater than the complexity of the rule it protects**.

The problem is not the `when(...)` statement itself. The root cause is that **pricing logic does not exist independently of I/O**, so tests cannot invoke the rule directly and check the result.

## 4. Refactoring Direction: Functional Core and Imperative Shell

Split into two parts:

**Functional core — pure business core**

- Receives input values such as amounts, customer tier, current timestamp, and promotion deadline.
- Performs validation and calculation.
- Returns an immutable result value, such as `PriceQuote`.
- Knows nothing about databases, message brokers, or how system time is obtained.

**Imperative shell — orchestration shell**

- Receives requests from a controller, job, or handler.
- Uses repositories/APIs to fetch required data.
- Gets the time from `Clock` or an appropriate time source.
- Calls the pure core with prepared data.
- Persists outputs, saves results, or publishes notifications.
- Decides how to handle I/O errors, retries, transactions, or idempotency at the appropriate layer.

```mermaid
flowchart LR
    U["Controller / job"] --> S["QuoteService (imperative shell)"]
    S --> R["OrderReader (I/O port)"]
    S --> C["Clock: time source"]
    R -. "Production" .-> DB["Database / API"]
    S --> P["PricingPolicy.calculate (pure core)"]
    P --> Q["Immutable PriceQuote"]
    Q --> S
    S --> E["QuotePublisher (I/O port)"]
    E -. "Production" .-> MQ["Broker / notification"]
```

When testing:

- **Core unit tests:** pass real `OrderFacts` and `Instant`, assert `PriceQuote`; **no mocks needed**.
- **Shell unit tests:** use mocks for `OrderReader` and `QuotePublisher`, use `Clock.fixed(...)` for fixed time; run the real `PricingPolicy`.
- **Integration tests:** verify real adapters read the database, write to the broker, or handle mapping accurately.

This is a separation by **responsibility**, not a requirement to have exactly two classes in every application.

## 5. Designing Immutable Input and Output Values

To stay focused on the principle, this Java 17+ example uses `record`, `enum`, and `Instant`. The four input facts will be treated as already fetched from other systems:

```java
import java.time.Instant;

enum CustomerTier {
    STANDARD,
    GOLD
}

record OrderFacts(
        String orderId,
        long subtotalVnd,
        CustomerTier tier,
        boolean promotionEnabled,
        Instant promotionEndsAt) {
}

record PriceQuote(
        String orderId,
        long discountVnd,
        long shippingVnd,
        long totalVnd) {
}
```

The fields here are `String`, `long`, `enum`, `boolean`, and `Instant` — immutable values suitable as inputs to a pure function. A `record` only guarantees **shallow immutability**: if a field is a `List` or a mutable object, proactively copy/defensively guard it to prevent unintended mutation of inputs.

The example explicitly defines the rules:

- Only `GOLD` customers, with the promotion enabled and **current time strictly before the end deadline**, receive a 10% merchandise discount.
- Discount rounds down to whole VND: `subtotalVnd / 10`.
- Shipping fee is **0 VND** if the merchandise amount **after discount** is 300,000 VND or more; if lower, it is **25,000 VND**.
- A timestamp **equal to the end deadline** is considered expired.
- Orders with non-positive subtotal, missing order ID, customer tier, or promotion deadline are rejected.

Time boundary rules, rounding rules, and fee application order must be agreed upon with the business. They are stated explicitly in this example so tests can verify them accurately.

## 6. Writing the Pure Core Without I/O Calls

```java
import java.time.Instant;
import java.util.Objects;

final class PricingPolicy {
    private PricingPolicy() {
        // Class holds only calculations; no instantiation needed.
    }

    static PriceQuote calculate(OrderFacts order, Instant now) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(now, "now");

        if (order.orderId() == null || order.orderId().isBlank()) {
            throw new IllegalArgumentException("Thiếu mã đơn hàng");
        }
        if (order.subtotalVnd() <= 0) {
            throw new IllegalArgumentException("Tiền hàng phải dương");
        }
        Objects.requireNonNull(order.tier(), "tier");
        Objects.requireNonNull(order.promotionEndsAt(), "promotionEndsAt");

        boolean eligible =
                order.tier() == CustomerTier.GOLD
                && order.promotionEnabled()
                && now.isBefore(order.promotionEndsAt());

        long discountVnd = eligible ? order.subtotalVnd() / 10 : 0L;
        long afterDiscount = order.subtotalVnd() - discountVnd;
        long shippingVnd = afterDiscount >= 300_000L ? 0L : 25_000L;
        long totalVnd = Math.addExact(afterDiscount, shippingVnd);

        return new PriceQuote(
                order.orderId(), discountVnd, shippingVnd, totalVnd);
    }
}
```

This core has **no `@Mock`, `@InjectMocks`, `System.getenv`, `Instant.now`, repositories, HTTP, or publishers**. It merely computes from inputs and returns `PriceQuote`. Given the same `OrderFacts` and `Instant`, the result will always be identical.

`Math.addExact(...)` ensures arithmetic overflow is caught via an exception instead of silently returning a wrong value. In real financial systems, consider money representation types, data bounds, rounding rules, and domain error policies; `long` in VND units is simply an illustrative choice.

## 7. Pure Core Unit Tests: JUnit 5 Without Mockito

Because `PricingPolicy.calculate(...)` has no I/O, tests only need to construct data and assert values. The following tests use JUnit Jupiter and run independently of Mockito.

```java
import org.junit.jupiter.api.Test;
import java.time.Instant;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PricingPolicyTest {
    private static final Instant NOW =
            Instant.parse("2026-08-01T10:00:00Z");
    private static final Instant ENDS_LATER =
            Instant.parse("2026-09-01T00:00:00Z");

    @Test
    void goldTrongHanDuocGiamGiaVaMienShip() {
        OrderFacts order = new OrderFacts(
                "O-101", 400_000L, CustomerTier.GOLD, true, ENDS_LATER);

        PriceQuote actual = PricingPolicy.calculate(order, NOW);

        assertEquals(
                new PriceQuote("O-101", 40_000L, 0L, 360_000L),
                actual);
    }

    @Test
    void tinhPhiShipTheoTienSauGiamGia() {
        OrderFacts order = new OrderFacts(
                "O-102", 300_000L, CustomerTier.GOLD, true, ENDS_LATER);

        PriceQuote actual = PricingPolicy.calculate(order, NOW);

        // After discount, only 270,000 VND remains < 300,000 VND.
        assertEquals(
                new PriceQuote("O-102", 30_000L, 25_000L, 295_000L),
                actual);
    }

    @Test
    void dungNgayHanKetThucThiKhongDuocGiam() {
        OrderFacts order = new OrderFacts(
                "O-103", 400_000L, CustomerTier.GOLD, true, NOW);

        assertEquals(
                new PriceQuote("O-103", 0L, 0L, 400_000L),
                PricingPolicy.calculate(order, NOW));
    }

    @Test
    void standardKhongDuocGiamDuKhuyenMaiDangBat() {
        OrderFacts order = new OrderFacts(
                "O-104", 200_000L, CustomerTier.STANDARD,
                true, ENDS_LATER);

        assertEquals(
                new PriceQuote("O-104", 0L, 25_000L, 225_000L),
                PricingPolicy.calculate(order, NOW));
    }

    @Test
    void tienHangKhongHopLeBiTuChoi() {
        OrderFacts order = new OrderFacts(
                "O-105", 0L, CustomerTier.GOLD, true, ENDS_LATER);

        assertThrows(
                IllegalArgumentException.class,
                () -> PricingPolicy.calculate(order, NOW));
    }
}
```

Each test focuses on **one rule or boundary**. There is no lengthy stubbing, no verifying getters, no starting servers, and no interfering with the system clock.

Notable points:

- The 300,000 VND test verifies **the free-shipping threshold must be evaluated after the discount**, avoiding the bug of checking against the initial subtotal.
- The `now == promotionEndsAt` test protects the expiration rule right at the boundary, independent of when the test runs.
- The `STANDARD` tier test distinguishes the customer tier condition from the promotion-enabled flag.
- The invalid-data test checks a **business invariant** without pulling in a repository or publisher.

When adding new rules, you can add corresponding core tests without expanding a mock graph.

## 8. Placing I/O in the Application Service

Now write the orchestration part. It knows how to call **I/O ports** without containing the pricing formula.

```java
import java.time.Clock;
import java.util.Objects;
import java.util.Optional;

interface OrderReader {
    Optional<OrderFacts> findById(String orderId);
}

interface QuotePublisher {
    void publish(PriceQuote quote);
}

final class OrderNotFoundException extends RuntimeException {
    OrderNotFoundException(String orderId) {
        super("Không tìm thấy đơn hàng: " + orderId);
    }
}

final class QuoteService {
    private final OrderReader orders;
    private final QuotePublisher publisher;
    private final Clock clock;

    QuoteService(OrderReader orders, QuotePublisher publisher, Clock clock) {
        this.orders = Objects.requireNonNull(orders, "orders");
        this.publisher = Objects.requireNonNull(publisher, "publisher");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    PriceQuote quoteAndPublish(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Thiếu mã đơn hàng");
        }

        OrderFacts facts = orders.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        PriceQuote quote = PricingPolicy.calculate(facts, clock.instant());
        publisher.publish(quote);
        return quote;
    }
}
```

This part performs **two real I/O operations**: reading the order and publishing the quote. `Clock` is the time data source, passed via the constructor so tests can control it. `PricingPolicy.calculate(...)` still runs for real inside the service.

Some choices belonging to the application contract:

- When an order is not found, throw `OrderNotFoundException`; another system might return an error result modeled as a value object.
- Publish the quote **only after** data is validated and the calculation succeeds.
- If `publisher.publish(...)` throws an exception, this method does not return a successful result. **There is no transaction, retry, or outbox mechanism yet** in the example; those are responsibilities to design separately if event-publishing reliability is a requirement.

### Wiring Dependencies in Production

```java
// At the composition root; the adapters below are hypothetical APIs.
OrderReader orders = new DatabaseOrderReader(dataSource);
QuotePublisher publisher = new BrokerQuotePublisher(messageClient);
Clock clock = Clock.systemUTC();
QuoteService service = new QuoteService(orders, publisher, clock);
```

The classes `DatabaseOrderReader`, `BrokerQuotePublisher`, and variables `dataSource` and `messageClient` in the configuration snippet only illustrate the wiring point; they are not part of the self-contained classes in the example above. Constructor injection lets unit tests replace the two I/O adapters with mocks and pass a fixed clock.

## 9. Shell Unit Tests: Mockito Only at the I/O Boundary

The next JUnit 5 tests use `@Mock` for `OrderReader` and `QuotePublisher`. For time, `Clock.fixed(...)` is a **real object with stable behavior**, simpler than mocking every call on `Clock`.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    private static final Instant NOW =
            Instant.parse("2026-08-01T10:00:00Z");
    private static final Instant ENDS_LATER =
            Instant.parse("2026-09-01T00:00:00Z");

    @Mock OrderReader orders;
    @Mock QuotePublisher publisher;

    QuoteService service;

    @BeforeEach
    void setUp() {
        Clock clock = Clock.fixed(NOW, ZoneOffset.UTC);
        service = new QuoteService(orders, publisher, clock);
    }

    @Test
    void timDonTinhGiaVaPhatDungKetQua() {
        OrderFacts facts = new OrderFacts(
                "O-101", 400_000L, CustomerTier.GOLD, true, ENDS_LATER);
        when(orders.findById("O-101")).thenReturn(Optional.of(facts));

        PriceQuote actual = service.quoteAndPublish("O-101");

        PriceQuote expected =
                new PriceQuote("O-101", 40_000L, 0L, 360_000L);
        assertEquals(expected, actual);
        verify(publisher).publish(expected);
    }

    @Test
    void khongTimThayDonThiKhongPhatBaoGia() {
        when(orders.findById("O-404")).thenReturn(Optional.empty());

        assertThrows(
                OrderNotFoundException.class,
                () -> service.quoteAndPublish("O-404"));

        verifyNoInteractions(publisher);
    }

    @Test
    void maDonRongKhongGoiHeThongNgoai() {
        assertThrows(
                IllegalArgumentException.class,
                () -> service.quoteAndPublish(" "));

        verifyNoInteractions(orders, publisher);
    }
}
```

Here:

1. Both `QuoteService` and `PricingPolicy` are **real**; the test can catch calculation bugs on the happy path.
2. The repository is a mock: stub `findById(...)` only in the test that needs to fetch data.
3. The publisher is a mock: since a successful `void` method needs no stubbing, only `verify(publisher).publish(expected)` is used to protect the important side effect.
4. `Clock.fixed(...)` guarantees identical results when run at different times.
5. Failure branches verify **no event is published**; they do not stub calls that will not happen.

The first test example checks the calculation again to verify how the shell coordinates components. In large applications, you can keep **most boundary tests** in `PricingPolicyTest` and only a few orchestration tests in `QuoteServiceTest`, avoiding duplicating the full business matrix across both layers.

## 10. Where to Use Mockito, and Where Not To?

| Subject under check | Use test doubles? | Typically appropriate verification |
| --- | --- | --- |
| `PricingPolicy.calculate(...)` — pure rule | **No** | Call directly, assert value/exception |
| `OrderFacts`, `PriceQuote` — value objects | **No** | Instantiate real `new record(...)` |
| `OrderReader` in `QuoteService` unit tests | **Can mock/fake** | Stub input data matching the scenario |
| `QuotePublisher` in `QuoteService` unit tests | **Mock** | Verify exact payload published and nothing published on error branches |
| `Clock` | Usually **no mock needed** | Use `Clock.fixed(...)` |
| Real `DatabaseOrderReader` | Do not replace with mock when testing the adapter | Integration test with controllable data and infrastructure |
| Real `BrokerQuotePublisher` | Do not replace with mock when testing integration | Integration/contract test as required |

Mockito is a means to isolate dependencies, not a measure of test quality. The fact that a test does not use Mockito **can be an advantage**: when the subject under test is pure and easy to construct, using real objects gives a stronger signal with less setup.

## 11. Time, Randomness, and Configuration Sources: Turn Them Into Inputs

### 11.1. Time

Do not write `Instant.now()` directly inside `PricingPolicy` calculations. When logic depends on a promotion deadline, every test run can yield different results.

Instead of:

```java
boolean active = Instant.now().isBefore(promotionEndsAt);
```

Compute from a parameter:

```java
boolean active = now.isBefore(promotionEndsAt);
```

And let the shell supply `clock.instant()`. That way, the exact expiration boundary can be tested using a fixed `Instant`.

### 11.2. Randomness and Identifiers

If business rules depend on a randomly generated ID, separate the **ID generation source** from the **decision rule using that ID**. For example, the shell uses an `OrderIdGenerator` or `Supplier<String>` and passes the generated ID into the core. There is no need to statically mock `UUID.randomUUID()` to test every business rule.

### 11.3. Configuration and Feature Flags

Calling `System.getenv("PROMO_PERCENT")` inside a pure function brings the runtime environment into the result. You can read and validate configuration once at startup, represent it with an immutable object such as `PricingSettings`, and pass the configuration into `PricingPolicy.calculate(...)`. If the discount rate is business data that changes over time, an adapter supplies the configuration for the right point in time; the core still receives only **already-determined values**.

Turning data sources into parameters saves tests from modifying environment variables, the global clock, or JVM static state.

## 12. Common Mistakes After Separation

| Mistake | Why it misses the goal | How to address |
| --- | --- | --- |
| Moving the calculation to another class, yet the new class still calls the repository | Only relocated I/O; did not create a pure core | Pass already-fetched data into the calculation function |
| Moving `Instant.now()` into a static helper called by the core | Time dependency remains hidden | Pass `Instant now` or obtain from `Clock` in the shell |
| Also mocking `PricingPolicy` in `QuoteService` tests and not testing the core | Real rules on the path are never exercised | Test the core directly; mock only I/O boundaries |
| Also mocking `OrderFacts` and its getters | Tests depend on structure instead of values | Use real records/value objects |
| Using `RETURNS_DEEP_STUBS` for multi-level repository chains | Tests must know object graph details | Use a port that provides the exact data needed |
| Verifying every internal call | Tests turn red when refactoring even though outcomes stay the same | Assert results and verify meaningful side effects |
| Allowing the pure function to mutate input objects | Results may depend on order and external state | Use immutable inputs or defensive copies |
| Assuming mocking the publisher guarantees real event delivery | Mocks only confirm the call inside the test JVM | Add integration tests for the adapter |

Note on **transactions and reliability**: after refactoring, the shell may read the database and then publish an event. Pure pricing calculations do not automatically solve failures between I/O steps. If the problem requires consistency between database writes and the message broker, consider transactions, outbox, retry/idempotency, and appropriate error design. Do not use `verify(publisher).publish(...)` as proof of distributed consistency.

## 13. Step-by-Step Refactoring from Code Mixing Responsibilities

For a service already running in production, you can separate it gradually without rewriting everything:

1. **Lock down observable behavior.** List several scenarios: discount applied, expired, STANDARD tier, right at the fee threshold, invalid data, order not found.
2. **Draw I/O boundaries.** Mark where repositories are read, HTTP calls are made, the clock is accessed, data is written, and events are published. Note the exact data the logic actually needs.
3. **Create input and output types.** Use records or immutable DTOs; avoid passing stateful/lazy-loading entities directly into the core if they could trigger queries.
4. **Extract pure calculations.** Move conditions, formulas, and invariant checks into `PricingPolicy.calculate(...)`, accepting time as a parameter.
5. **Write core unit tests** with real data and boundary values; do not mock the object performing calculations.
6. **Slim down the shell** so it only reads data, calls the core, and performs I/O; inject ports via constructor injection.
7. **Write shell unit tests** with mocks only for external adapters, checking happy paths and ensuring no side effects on error branches.
8. **Keep necessary integration tests** for data mapping, queries, brokers, and transaction/retry behavior.
9. **Review after refactoring:** if you change database storage or entity structure while pricing rules stay unchanged, does `PricingPolicyTest` remain intact?

In practice, some rules depend on multiple data sources; gathering data upfront may require multiple I/O steps. That remains a legitimate responsibility of the shell. Do not force an entire workflow into one giant pure function if it requires an external interaction loop; instead, split into **pure decision steps** interleaved between controlled I/O steps.

## 14. Self-Practice Exercise

Suppose `SubscriptionRenewalService` currently:

- Calls `subscriptionRepository.load(id)` to find the subscription plan.
- Reads `LocalDate.now()` to decide whether the plan is overdue.
- Calculates the renewal fee based on plan type and days overdue.
- Calls `paymentClient.charge(...)` and then `notificationClient.send(...)`.

Redesign it into:

- **`RenewalPolicy.calculate(SubscriptionFacts, LocalDate today)`** — a pure function returning `RenewalDecision` containing eligibility status, renewal fee, and reason.
- **`RenewalService`** — the shell that fetches data, gets the date from `Clock`, computes the decision, and calls payment/notification when eligible.
- **Ports** for repository, payment, and notification, injected via constructor.

Write at least five tests:

| Scenario | Recommended test type | Key assertion |
| --- | --- | --- |
| Active (not yet due) plan | Core unit test, no Mockito | Decision not to renew, or fee per contract |
| Overdue right on boundary date | Core unit test, no Mockito | Accurate result at the boundary |
| Premium plan with discount | Core unit test, no Mockito | Fee calculated accurately |
| Subscription does not exist | Shell unit test, mock repository | Payment/notification not called |
| Eligible for renewal | Shell unit test, mock external ports | Payment and notification called with accurate data |

Then self-check: if the database changes from SQL to an HTTP API, do the `RenewalPolicy` tests need to change? If the answer is **yes**, the core may still contain or depend on I/O details that have not been cleanly separated.

## 15. Summary

**Separating pure business logic from I/O** gives code two clear areas of responsibility. The pure core only takes data and returns decisions, so it can be tested fast and repeatably with JUnit using concrete input and output values. The orchestration shell connects with repositories, the clock, and publishers; that is where Mockito shines to isolate dependencies and verify side effects.

When applied properly, you do not need to mock everything. **Use real objects for values and pure calculations, mock necessary I/O boundaries, stub per scenario, and verify just enough**. Such tests protect business rules while remaining resilient to internal structural changes or infrastructure technology changes.
