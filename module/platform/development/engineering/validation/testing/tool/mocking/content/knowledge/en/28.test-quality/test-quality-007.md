# Use Test Data and Builders Instead of Complex Mock Graphs

In the **Test Quality** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module, we continue practicing **test doubles and Mockito** to isolate dependencies in Java unit tests. From stubbing and argument matchers to `verify` and `ArgumentCaptor`, every technique only adds value when tests **express the true business contract** and stay resilient under behavior-preserving refactors.

A common design smell is a **complex mock graph**: a test mocks the order, customer, address, product lines, lists, and pricing policies, then configures dozens of `when(a.getB().getC())` calls just to push the SUT down one branch. When object structure changes from `customer.address().region()` to `shippingDestination().region()`, the test breaks even though shipping-fee logic remains right.

The simpler alternative is usually: **use real data objects** (`record`, value objects, real collections), construct them with a **test-data builder** carrying valid defaults, and **mock only collaborators with behavior that needs isolation** such as repositories, HTTP clients, stock gateways, publishers, or ID sources. Tests then state what matters: *GOLD customer, 300,000 VND order, HCM delivery → 30,000 discount, 15,000 shipping, 285,000 total*.

> **Principle:** mock **behavior at boundaries**; use **real values for data**. Builders clarify *what an input changes*, rather than building another elaborate system of fake objects.

## 1. Learning Objectives

After this lesson, you can:

1. Spot smells such as `RETURNS_DEEP_STUBS`, mocking DTOs/records/collections, stubbing getter chains, and verifying implementation details.
2. Classify **mock, stub, fake, and spy** by role and pick the right tool for each SUT dependency.
3. Build a **test-data builder** with valid defaults, `with...`/`gold()`/`outsideCity()` methods, and `build()` returning real data.
4. Write Java 17, JUnit 5, and Mockito unit tests where the SUT runs real code and only external ports are mocked.
5. Use `ArgumentCaptor` to check selected business fields of an object passed to persistence without mocking that object.
6. Avoid sharing mutable state across tests, hiding critical inputs in builders, or duplicating SUT formulas in expectations.
7. Know when a test-data builder, Object Mother, fixture factory, in-memory fake, or parameterized test fits best.
8. Explain the limits of mocked repositories/publishers: verification does not mean data committed or messages reached consumers.
9. Migrate a deep-stub-based test to a real-data-based test without losing business verification.

## 2. Design Smell: Mocking an Entire Data Graph

Suppose a service needs a customer's tier and delivery region. Legacy code traverses multi-level getters:

```java
// Illustrates only a legacy system interface.
interface LegacyOrderView {
    LegacyCustomerView customer();
}
interface LegacyCustomerView {
    CustomerTier tier();
    LegacyShippingView shipping();
}
interface LegacyShippingView {
    ShippingAddressView address();
}
interface ShippingAddressView {
    Region region();
}
```

A test might write:

```java
import org.mockito.Answers;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

LegacyOrderView order =
        mock(LegacyOrderView.class, Answers.RETURNS_DEEP_STUBS);

when(order.customer().tier())
        .thenReturn(CustomerTier.GOLD);

when(order.customer().shipping().address().region())
        .thenReturn(Region.HCM);
```

`RETURNS_DEEP_STUBS` can auto-create intermediate mocks so the call chain keeps working. It is convenient when quickly prototyping against a hard-to-control legacy API, yet creates issues:

- **The test knows every getter path** instead of expressing the required customer data.
- A refactor changing object structure can break tests even when **business outcomes do not change**.
- Unstubbed methods return default answers; bugs can be hidden or produce hard-to-trace `null`/wrong values.
- Distinguishing real objects, intermediate mocks, and stubbed responses becomes difficult.
- Getter verifications like `verify(order.customer().shipping()).address()` usually protect **how data is fetched**, not **the calculated price**.
- If code takes another branch, you must add more stubs just to steer the SUT past a condition.

Mockito has legitimate scenarios for deep stubs, yet they **should not be the default** when levels in the chain are data owned by the application itself.

### Mock Graph Before and After

```mermaid
flowchart TB
    T["Unit test"] --> O["Mock Order"]
    O --> C["Mock Customer"]
    C --> S["Mock Shipping"]
    S --> A["Mock Address"]
    T --> R["Getter-chain stubbing"]
    R -. "Couples to object structure" .-> A
```

Replaced with real data:

```mermaid
flowchart TB
    B["CheckoutRequestBuilder in test"] --> V["Real CheckoutRequest"]
    V --> C["Real CustomerProfile"]
    C --> A["Real ShippingAddress"]
    V --> L["Real List<OrderLine>"]
    V --> SUT["Real OrderCheckoutService"]
    SUT --> M1["StockPort mock"]
    SUT --> M2["OrderStore mock"]
    SUT --> M3["ReceiptPublisher mock"]
```

In the second diagram, **the test mocks only behavioral boundaries**, not each data node. Tests read like business examples rather than lists of getters.

## 3. When to Mock vs. When to Use Real Data?

| Component | Usually Appropriate Choice | Reason |
| --- | --- | --- |
| `CheckoutRequest`, `CustomerProfile`, `ShippingAddress` | **Real record/value object** | Pure data; deterministic construction and value assertions. |
| `OrderLine`, `List<OrderLine>` | **Real object and collection** | No need to stub `size()`, `get()`, or getters. |
| `OrderCheckoutService` | **Real SUT** | Contains the rules under test; do not mock this logic. |
| `StockPort` calling external inventory/network | **Mock/stub** | Controls in-stock/out-of-stock or exceptions. |
| `OrderIds` generating non-deterministic IDs | **Stub/mock** or fake | Returns fixed IDs, avoiding random IDs. |
| `OrderStore` persisting data | **Mock** or in-memory fake | Verifies save request with right object without hitting DB. |
| `ReceiptPublisher` emitting notices | **Mock** or recording fake | Verifies requested event/receipt publication. |
| `Clock` | **Real `Clock.fixed(...)`** | Controls time without static mocking. |
| A simple stateful collaborator | **Fake** | Can read cleaner than many stubs when tracking state. |
| Real HTTP/JPA/broker client | **Do not spy by default** | Spies can run real I/O and cause side effects. |

**Mock/stub/fake/spy are roles**, not strictly tied to one library per role:

- **Stub:** supplies predetermined responses, e.g. `when(stock.hasStock(...)).thenReturn(true)`.
- **Mock:** records interactions to verify, e.g. `verify(store).save(...)`.
- **Fake:** simple implementation with real behavior, e.g. storing orders in an in-memory `List`.
- **Spy:** wraps a real object and can call real methods; use only for intentional partial mocking, not to avoid creating test data.

A test-data builder **is not a test double**. It is a utility for creating **real data** consumed by the SUT.

## 4. Define the Business Contract for the Checkout Example

Let us build a checkout service with deep enough data structures to show builder benefits, while keeping only four boundary collaborators.

**Rules for this lesson:**

1. Customer has `customerId`, tier `STANDARD` or `GOLD`, and delivery address in `HCM` or `OTHER`.
2. Checkout must have at least one `OrderLine`. Each line has non-blank `sku`, `quantity > 0`, `unitPriceVnd > 0`.
3. All inputs must be validated **before calling collaborators**.
4. SUT computes `subtotalVnd = Σ(quantity × unitPriceVnd)` using `Math.multiplyExact`/`Math.addExact` to detect overflow.
5. `GOLD` customers get **10% off subtotal** when subtotal is **at least 200,000 VND**; `STANDARD` gets no discount. Integer VND division by 10 truncates fractional VND per this illustrative rule.
6. If amount **after discount** is **300,000 VND** or more, shipping fee is **0**. Below that, `HCM = 15,000 VND`, `OTHER = 30,000 VND`.
7. System checks stock for each line. If any line is out of stock, **do not generate an ID, save, or publish a receipt**.
8. New order is requested to be saved with state `PENDING_PAYMENT`, ID from `OrderIds`, and timestamp from the injected `Clock`.
9. After `store.save(order)` completes normally, SUT requests the publisher to emit `CheckoutReceipt` and returns the same value.
10. If `save` throws a synchronous exception, do not call the publisher.

Independent expected-data table:

| Scenario | Subtotal | Discount | Shipping | Total Payment |
| --- | ---: | ---: | ---: | ---: |
| GOLD, HCM, 2 × 150,000 | 300,000 | 30,000 | 15,000 | **285,000** |
| STANDARD, HCM, 3 × 100,000 | 300,000 | 0 | 0 | **300,000** |
| STANDARD, OTHER, 1 × 100,000 | 100,000 | 0 | 30,000 | **130,000** |
| GOLD, HCM, 1 × 199,999 | 199,999 | 0 | 15,000 | **214,999** |
| STANDARD, HCM, 2 × 100,000 + 1 × 50,000 | 250,000 | 0 | 15,000 | **265,000** |

*Unit: VND. This is an illustrative policy for the lesson, not an actual retail pricing specification.*

**Key point to protect:** the GOLD case with subtotal 300,000 drops to 270,000 after discount, so it **still** pays 15,000 shipping. A SUT checking the free-shipping threshold against subtotal will fail; the builder lets us construct this case with a tiny `.gold()` change.

## 5. Java 17 Model Using Real Data

Use Java `record` to represent immutable data and value-based `equals`. Definitions below can go into package-level files in a project.

```java
import java.time.Instant;
import java.util.List;

enum CustomerTier {
    STANDARD, GOLD
}

enum Region {
    HCM, OTHER
}

enum OrderState {
    PENDING_PAYMENT
}

record ShippingAddress(String street, Region region) {}

record CustomerProfile(
        String customerId,
        CustomerTier tier,
        ShippingAddress address) {}

record OrderLine(
        String sku,
        int quantity,
        long unitPriceVnd) {}

record CheckoutRequest(
        CustomerProfile customer,
        List<OrderLine> lines) {

    CheckoutRequest {
        // Structurally copy the collection; OrderLine is an immutable record.
        lines = List.copyOf(lines);
    }
}

record StoredOrder(
        String orderId,
        String customerId,
        List<OrderLine> lines,
        long subtotalVnd,
        long discountVnd,
        long shippingFeeVnd,
        long totalVnd,
        OrderState state,
        Instant createdAt) {

    StoredOrder {
        lines = List.copyOf(lines);
    }
}

record CheckoutReceipt(String orderId, long totalVnd) {}
```

Because `CheckoutRequest` and `StoredOrder` copy the `List` in their compact constructors, modifying an external `ArrayList` after record creation does not alter the order's lines. This is a **structural list copy**; it is safe here because `OrderLine` and its components are immutable. If a list holds mutable elements, `List.copyOf` **does not deep-copy each element**.

Using records reduces the temptation to mock getters just to return values:

```java
CheckoutRequest request = new CheckoutRequest(
        new CustomerProfile(
                "C-101",
                CustomerTier.GOLD,
                new ShippingAddress("12 Le Loi", Region.HCM)),
        List.of(new OrderLine("SKU-BAG", 2, 150_000L)));

// Real values, zero mocking/stubbing:
assertEquals(CustomerTier.GOLD, request.customer().tier());
assertEquals(Region.HCM, request.customer().address().region());
assertEquals(2, request.lines().get(0).quantity());
```

This snippet illustrates building objects via constructors. It is already clearer than deep stubs, yet if dozens of tests repeat long data blocks, a **builder** highlights what differs between scenarios.

## 6. Real SUT and Boundaries That Need Mocking

```java
import java.time.Clock;
import java.time.Instant;

interface StockPort {
    boolean hasStock(String sku, int quantity);
}

interface OrderIds {
    String nextOrderId();
}

interface OrderStore {
    void save(StoredOrder order);
}

interface ReceiptPublisher {
    void publish(CheckoutReceipt receipt);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}

final class OrderCheckoutService {
    private static final long GOLD_MIN_VND = 200_000L;
    private static final long FREE_SHIPPING_FROM_VND = 300_000L;
    private static final long HCM_SHIPPING_VND = 15_000L;
    private static final long OTHER_SHIPPING_VND = 30_000L;

    private final StockPort stock;
    private final OrderIds ids;
    private final OrderStore store;
    private final ReceiptPublisher publisher;
    private final Clock clock;

    OrderCheckoutService(
            StockPort stock,
            OrderIds ids,
            OrderStore store,
            ReceiptPublisher publisher,
            Clock clock) {
        this.stock = stock;
        this.ids = ids;
        this.store = store;
        this.publisher = publisher;
        this.clock = clock;
    }

    CheckoutReceipt checkout(CheckoutRequest request) {
        validate(request);

        long subtotal = 0L;
        for (OrderLine line : request.lines()) {
            subtotal = Math.addExact(
                    subtotal,
                    Math.multiplyExact(
                            line.unitPriceVnd(), (long) line.quantity()));
        }

        // Data has already been validated in validate().
        for (OrderLine line : request.lines()) {
            if (!stock.hasStock(line.sku(), line.quantity())) {
                throw new OutOfStockException(line.sku());
            }
        }

        long discount =
                request.customer().tier() == CustomerTier.GOLD
                        && subtotal >= GOLD_MIN_VND
                ? subtotal / 10L
                : 0L;
        long afterDiscount = Math.subtractExact(subtotal, discount);

        long shipping = afterDiscount >= FREE_SHIPPING_FROM_VND
                ? 0L
                : request.customer().address().region() == Region.HCM
                        ? HCM_SHIPPING_VND
                        : OTHER_SHIPPING_VND;

        long total = Math.addExact(afterDiscount, shipping);
        String orderId = ids.nextOrderId();
        Instant now = Instant.now(clock);

        StoredOrder stored = new StoredOrder(
                orderId,
                request.customer().customerId(),
                request.lines(),
                subtotal,
                discount,
                shipping,
                total,
                OrderState.PENDING_PAYMENT,
                now);

        store.save(stored);

        CheckoutReceipt receipt =
                new CheckoutReceipt(orderId, total);
        publisher.publish(receipt);
        return receipt;
    }

    private static void validate(CheckoutRequest request) {
        if (request == null
                || request.customer() == null
                || request.customer().customerId() == null
                || request.customer().customerId().isBlank()
                || request.customer().tier() == null
                || request.customer().address() == null
                || request.customer().address().street() == null
                || request.customer().address().street().isBlank()
                || request.customer().address().region() == null
                || request.lines().isEmpty()) {
            throw new IllegalArgumentException("Invalid checkout");
        }

        for (OrderLine line : request.lines()) {
            if (line.sku() == null || line.sku().isBlank()
                    || line.quantity() <= 0
                    || line.unitPriceVnd() <= 0) {
                throw new IllegalArgumentException("Invalid order line");
            }
        }
    }
}
```

### Why Does This Design Fit Builders Well?

- **Records are data**: tests instantiate them for real; the SUT reads real fields/collections without stubbing getters.
- **`StockPort` and `OrderIds` are external/non-deterministic sources**: tests can stub required responses.
- **`OrderStore` and `ReceiptPublisher` are side-effecting boundaries**: tests verify what the SUT requested to save/publish.
- **`Clock.fixed`** gives deterministic time without static mocking of `Instant.now()`.
- **Business logic stays inside the real SUT**: the builder does not compute discounts/shipping; it only builds inputs.

`OrderStore.save(...)` in the example is a `void` port. Repositories like Spring Data often declare `save` returning the entity; mocks/stubs must follow the signature and behavior of the real adapter when applying this pattern to a project.

`publisher.publish(...)` after `save(...)` describes only **synchronous** call ordering. Mocked unit tests do not prove database commits or broker delivery; for external transactions and reliable delivery guarantees, you need transaction/integration tests or designs like outbox.

## 7. Test-Data Builder: A Valid Default Input

The builder below lives in the **test source set**, not necessarily in production. It creates a real `CheckoutRequest` with valid defaults:

```java
import java.util.ArrayList;
import java.util.List;

final class CheckoutRequestBuilder {
    private String customerId = "C-101";
    private CustomerTier tier = CustomerTier.STANDARD;
    private String street = "12 Le Loi";
    private Region region = Region.HCM;
    private List<OrderLine> lines = new ArrayList<>(
            List.of(new OrderLine("SKU-BAG", 2, 150_000L)));

    private CheckoutRequestBuilder() {}

    static CheckoutRequestBuilder aCheckout() {
        // Create a NEW builder on every call.
        return new CheckoutRequestBuilder();
    }

    CheckoutRequestBuilder customerId(String customerId) {
        this.customerId = customerId;
        return this;
    }

    CheckoutRequestBuilder gold() {
        this.tier = CustomerTier.GOLD;
        return this;
    }

    CheckoutRequestBuilder tier(CustomerTier tier) {
        this.tier = tier;
        return this;
    }

    CheckoutRequestBuilder outsideCity() {
        this.region = Region.OTHER;
        return this;
    }

    CheckoutRequestBuilder region(Region region) {
        this.region = region;
        return this;
    }

    CheckoutRequestBuilder street(String street) {
        this.street = street;
        return this;
    }

    CheckoutRequestBuilder lines(OrderLine... requestedLines) {
        this.lines = new ArrayList<>(List.of(requestedLines));
        return this;
    }

    CheckoutRequest build() {
        CustomerProfile customer = new CustomerProfile(
                customerId,
                tier,
                new ShippingAddress(street, region));

        // CheckoutRequest constructor guards via List.copyOf().
        return new CheckoutRequest(customer, lines);
    }
}
```

Usage:

```java
// Baseline case: STANDARD, HCM, 2 × 150,000.
CheckoutRequest baseline =
        CheckoutRequestBuilder.aCheckout().build();

// Differs only in the tested condition: GOLD customer.
CheckoutRequest gold =
        CheckoutRequestBuilder.aCheckout()
                .gold()
                .build();

// Differs only in delivery region and one order line.
CheckoutRequest outside =
        CheckoutRequestBuilder.aCheckout()
                .outsideCity()
                .lines(new OrderLine("SKU-MUG", 1, 100_000L))
                .build();
```

**Reading tests left-to-right:** `aCheckout().gold().build()` clearly states *the GOLD customer scenario*. No more dozens of `customer.getMembership().getLevel()` or `customer.getAddress().getRegion()` stubs.

### Four Properties of a Good Builder

1. **Valid defaults:** `aCheckout().build()` produces a valid input so tests focus on the exact difference under test.
2. **Named variations:** `gold()`, `outsideCity()`, or `lines(...)` make clear which field/scenario is altered.
3. **Independent each time:** `aCheckout()` always returns a new builder; `build()` returns a new record with copied lists.
4. **Contains no tested business logic:** the builder only populates fields; it never reuses SUT discount/shipping logic to build expected values.

Not every builder is automatically good. If a builder needs 40 method calls before producing one valid input, either **the production model is overly complex** or the builder is modeling too many unrelated responsibilities.

## 8. JUnit 5 and Mockito: Complete Test Class

Place `CheckoutRequestBuilder` in test sources in the same package as the SUT and create `OrderCheckoutServiceTest.java`. Example uses Java 17, JUnit Jupiter, `mockito-core`, and `mockito-junit-jupiter`.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class OrderCheckoutServiceTest {
    private static final Instant FIXED_AT =
            Instant.parse("2026-10-15T09:30:00Z");

    @Mock StockPort stock;
    @Mock OrderIds ids;
    @Mock OrderStore store;
    @Mock ReceiptPublisher publisher;

    @Captor ArgumentCaptor<StoredOrder> savedOrderCaptor;

    private OrderCheckoutService sut;

    @BeforeEach
    void setUp() {
        Clock fixedClock = Clock.fixed(
                FIXED_AT, ZoneOffset.UTC);

        sut = new OrderCheckoutService(
                stock, ids, store, publisher, fixedClock);
    }

    @Test
    void goldCustomerPersistsExpectedBusinessAmounts() {
        // Arrange: real data; builder changes only customer tier.
        CheckoutRequest request =
                CheckoutRequestBuilder.aCheckout()
                        .gold()
                        .build();

        when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
        when(ids.nextOrderId()).thenReturn("ORD-GOLD");

        // Act: calculation from the real SUT.
        CheckoutReceipt receipt = sut.checkout(request);

        // Assert: outcome independent of calculation details.
        assertEquals(
                new CheckoutReceipt("ORD-GOLD", 285_000L),
                receipt);

        // Boundary: inspect the actual entity the SUT asked to save.
        verify(store).save(savedOrderCaptor.capture());
        StoredOrder saved = savedOrderCaptor.getValue();

        assertEquals("ORD-GOLD", saved.orderId());
        assertEquals("C-101", saved.customerId());
        assertEquals(request.lines(), saved.lines());
        assertEquals(300_000L, saved.subtotalVnd());
        assertEquals(30_000L, saved.discountVnd());
        assertEquals(15_000L, saved.shippingFeeVnd());
        assertEquals(285_000L, saved.totalVnd());
        assertEquals(OrderState.PENDING_PAYMENT, saved.state());
        assertEquals(FIXED_AT, saved.createdAt());

        verify(publisher).publish(
                new CheckoutReceipt("ORD-GOLD", 285_000L));
    }

    @Test
    void standardCustomerAtFreeShippingThreshold() {
        CheckoutRequest request =
                CheckoutRequestBuilder.aCheckout()
                        .lines(new OrderLine(
                                "SKU-MUG", 3, 100_000L))
                        .build();

        when(stock.hasStock("SKU-MUG", 3)).thenReturn(true);
        when(ids.nextOrderId()).thenReturn("ORD-FREE");

        CheckoutReceipt receipt = sut.checkout(request);

        assertEquals(
                new CheckoutReceipt("ORD-FREE", 300_000L),
                receipt);

        verify(store).save(savedOrderCaptor.capture());
        StoredOrder saved = savedOrderCaptor.getValue();

        assertEquals(300_000L, saved.subtotalVnd());
        assertEquals(0L, saved.discountVnd());
        assertEquals(0L, saved.shippingFeeVnd());
        assertEquals(300_000L, saved.totalVnd());
    }

    @Test
    void outsideCityHasDifferentDeliveryFee() {
        CheckoutRequest request =
                CheckoutRequestBuilder.aCheckout()
                        .outsideCity()
                        .lines(new OrderLine(
                                "SKU-MUG", 1, 100_000L))
                        .build();

        when(stock.hasStock("SKU-MUG", 1)).thenReturn(true);
        when(ids.nextOrderId()).thenReturn("ORD-OUT");

        CheckoutReceipt receipt = sut.checkout(request);

        assertEquals(
                new CheckoutReceipt("ORD-OUT", 130_000L),
                receipt);

        verify(store).save(savedOrderCaptor.capture());
        assertEquals(
                30_000L,
                savedOrderCaptor.getValue().shippingFeeVnd());
    }

    @Test
    void multipleRealLinesAreAggregatedCorrectly() {
        CheckoutRequest request =
                CheckoutRequestBuilder.aCheckout()
                        .lines(
                                new OrderLine(
                                        "SKU-BAG", 2, 100_000L),
                                new OrderLine(
                                        "SKU-MUG", 1, 50_000L))
                        .build();

        when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
        when(stock.hasStock("SKU-MUG", 1)).thenReturn(true);
        when(ids.nextOrderId()).thenReturn("ORD-MULTI");

        CheckoutReceipt result = sut.checkout(request);

        assertEquals(
                new CheckoutReceipt("ORD-MULTI", 265_000L),
                result);

        verify(store).save(savedOrderCaptor.capture());
        StoredOrder saved = savedOrderCaptor.getValue();

        assertEquals(2, saved.lines().size());
        assertEquals(250_000L, saved.subtotalVnd());
        assertEquals(0L, saved.discountVnd());
        assertEquals(15_000L, saved.shippingFeeVnd());
    }

    @Test
    void invalidLinePreventsCallsToAllCollaborators() {
        // Builder intentionally constructs an invalid input: quantity = 0.
        CheckoutRequest request =
                CheckoutRequestBuilder.aCheckout()
                        .lines(new OrderLine(
                                "SKU-BAG", 0, 150_000L))
                        .build();

        assertThrows(
                IllegalArgumentException.class,
                () -> sut.checkout(request));

        verifyNoInteractions(stock, ids, store, publisher);
    }

    @Test
    void outOfStockDoesNotSaveOrPublish() {
        CheckoutRequest request =
                CheckoutRequestBuilder.aCheckout()
                        .build();

        when(stock.hasStock("SKU-BAG", 2)).thenReturn(false);

        assertThrows(
                OutOfStockException.class,
                () -> sut.checkout(request));

        verify(stock).hasStock("SKU-BAG", 2);
        verifyNoInteractions(ids, store, publisher);
    }

    @Test
    void storeFailureStopsPublishing() {
        CheckoutRequest request =
                CheckoutRequestBuilder.aCheckout()
                        .build();

        when(stock.hasStock("SKU-BAG", 2)).thenReturn(true);
        when(ids.nextOrderId()).thenReturn("ORD-FAIL");
        doThrow(new IllegalStateException("Store unavailable"))
                .when(store).save(any(StoredOrder.class));

        assertThrows(
                IllegalStateException.class,
                () -> sut.checkout(request));

        verify(store).save(any(StoredOrder.class));
        verifyNoInteractions(publisher);
    }

    @Test
    void emptyOrderLinesAreRejectedBeforeIO() {
        CheckoutRequest request =
                CheckoutRequestBuilder.aCheckout()
                        .lines()
                        .build();

        assertThrows(
                IllegalArgumentException.class,
                () -> sut.checkout(request));

        verifyNoInteractions(stock, ids, store, publisher);
    }
}
```

### Eight Tests Without Mocking `CustomerProfile` or `OrderLine`

| Test | Input Difference | What It Protects |
| --- | --- | --- |
| `goldCustomerPersistsExpectedBusinessAmounts` | `.gold()` | Discount, shipping, total, state, and persisted data. |
| `standardCustomerAtFreeShippingThreshold` | One line 3 × 100,000 | Free-shipping threshold and no discount for STANDARD. |
| `outsideCityHasDifferentDeliveryFee` | `.outsideCity()` | Different delivery fee by region. |
| `multipleRealLinesAreAggregatedCorrectly` | Two `OrderLine`s | Real list subtotal aggregation. |
| `invalidLinePreventsCallsToAllCollaborators` | Quantity 0 | Validation before any I/O. |
| `outOfStockDoesNotSaveOrPublish` | Stock stub returns false | No save/publish when out of stock. |
| `storeFailureStopsPublishing` | Store mock throws error | No success receipt emitted after synchronous save failure. |
| `emptyOrderLinesAreRejectedBeforeIO` | `.lines()` | Empty orders disallowed. |

Key point: the builder **controls data**, not the SUT. Mockito stubs only the ports needed for each scenario. There is no `when(customer.tier())`, `when(lines.get(0))`, or `RETURNS_DEEP_STUBS`.

**No need to verify every getter** on `CustomerProfile`: real data went into the SUT; the test checks **outputs and the saved object**. When refactoring from `customer.address().region()` to another value object while keeping shipping policy unchanged, most business checks retain their intent.

## 9. Why Is a Captor Better Than Mocking the Saved Entity?

A design mistake can creep in even after using an input builder well: the test mocks `StoredOrder` or fabricates a fake `StoredOrder` and forces the SUT to use it. Yet the SUT **calculates totals and creates the entity itself**, so what needs verification is **the real object passed into `save`**.

```java
// After SUT completed checkout successfully:
ArgumentCaptor<StoredOrder> captor =
        ArgumentCaptor.forClass(StoredOrder.class);

verify(store).save(captor.capture());
StoredOrder saved = captor.getValue();

assertEquals(30_000L, saved.discountVnd());
assertEquals(15_000L, saved.shippingFeeVnd());
assertEquals(285_000L, saved.totalVnd());
```

This is an excerpt from a test where `store` is mocked and `sut.checkout(...)` has executed. You cannot call `captor.getValue()` before a successful `verify(...capture())`.

Captors have two major uses:

1. Reading multiple fields with **clear assertion failures** when one field is wrong.
2. Comparing the actual saved entity against input data or known business results.

If `StoredOrder` is a record and every field is deterministic, `verify(store).save(new StoredOrder(...))` is also valid. If only one small condition needs checking, `argThat(...)` can be tidier. Choose based on **test clarity**, not the number of Mockito APIs used.

### Do Not Confuse a Captor with Real Persistence

`verify(store).save(...)` only proves the SUT **called the mock store** with that argument. It does not prove the database committed, DB-generated IDs worked, or transactions finished. For Spring Data/JPA and databases, you need integration tests at the proper boundary.

With mutable entities, a captor holds a **reference**, not an automatic snapshot taken at call time. Here, `StoredOrder` and `OrderLine` are immutable records and `List` is copied, so post-Act inspection avoids the mutation pitfalls common to setter-based JPA entities.

## 10. Why Not Use the Builder Itself to Calculate Expected Values?

A good test-data builder **only builds data**; it does not replicate SUT logic. Consider the counterexample:

```java
// COUNTEREXAMPLE: do not use an SUT helper to compute expected values.
long expectedTotal =
        OrderPricing.calculateTotal(request);

assertEquals(expectedTotal, sut.checkout(request).totalVnd());
```

This is a conceptual snippet; `OrderPricing` is not part of the lesson's complete code. If both the expected-computing helper and SUT share **the same wrong formula**, the test passes by comparing wrong against wrong.

Better:

```java
CheckoutRequest request =
        CheckoutRequestBuilder.aCheckout().gold().build();

// Expectation comes from an independent business example:
// subtotal 300,000 - discount 30,000 + shipping 15,000.
assertEquals(
        new CheckoutReceipt("ORD-GOLD", 285_000L),
        sut.checkout(request));
```

This snippet needs `stock`/`ids` stubbing as in the full test. **Expected values are fixed and derived from the contract**, not produced by a pricing helper under test.

### Distinguish Test-Data Builders from Expected-Object Builders

A `CheckoutRequestBuilder` builds **inputs**. If a product saves an entity with very many fields, an **expected entity** builder sometimes helps comparisons, yet carries two risks:

- Defaults in the expected builder accidentally **skip fields** the test actually needs to verify.
- Both input and expected are constructed through the same buggy helper, creating false positives.

For core business fields, direct assertions like `assertEquals(30_000L, saved.discountVnd())` are usually clearer than an expected builder populating 30 fields while hiding what the test actually verifies.

## 11. Valid Defaults and Meaningful Overrides

An effective builder should have **one valid "happy path"**:

```java
CheckoutRequest baseline =
        CheckoutRequestBuilder.aCheckout().build();
```

When testing delivery region:

```java
CheckoutRequest outside =
        CheckoutRequestBuilder.aCheckout()
                .outsideCity()
                .lines(new OrderLine("SKU-MUG", 1, 100_000L))
                .build();
```

When testing quantity validation:

```java
CheckoutRequest invalid =
        CheckoutRequestBuilder.aCheckout()
                .lines(new OrderLine("SKU-BAG", 0, 150_000L))
                .build();
```

**Builders are still allowed to create invalid data** for negative tests. Valid defaults do not mean the builder must reject every bad input inside `build()`. If the builder itself rejects `quantity = 0` before the SUT, the test verifies the builder instead of `OrderCheckoutService` validation.

Put bad data **in the right place**:

- `lines()` for an empty list, testing SUT validation.
- `lines(new OrderLine(..., 0, ...))` for quantity 0.
- `street("")` for invalid address if SUT rules check it.
- Do not call `lines(null)` when record `List.copyOf` already rejects `null` on construction; if a test must check `null` collections in the SUT, design models/validation per the matching contract.

### Builder Names Must Highlight Differences, Not Hide Business Cases

Compare:

```java
// Hard to understand: unclear what "scenario 7" means.
CheckoutRequest request = Fixtures.scenario7();

// Expresses intent:
CheckoutRequest request =
        CheckoutRequestBuilder.aCheckout()
                .gold()
                .outsideCity()
                .build();
```

If two simultaneous overrides affect different branches, consider separate tests so failures remain meaningful. Builders make that **easy**, without forcing every test to override every field.

## 12. Independence: New Builder, New Objects, New Collections

One common bug when sharing test data is **shared mutable state**.

Counterexample:

```java
// COUNTEREXAMPLE: same mutable builder shared across multiple tests.
static final CheckoutRequestBuilder SHARED =
        CheckoutRequestBuilder.aCheckout();

// Test A might call SHARED.gold().
// Test B calls SHARED.build() and accidentally receives GOLD.
```

Under parallel JUnit execution, discrepancies become even less predictable. In this lesson, `aCheckout()` creates a fresh builder:

```java
CheckoutRequest a =
        CheckoutRequestBuilder.aCheckout().gold().build();

CheckoutRequest b =
        CheckoutRequestBuilder.aCheckout().build();

assertEquals(CustomerTier.GOLD, a.customer().tier());
assertEquals(CustomerTier.STANDARD, b.customer().tier());
```

Do not use `static` mutable builders, shared `ArrayList`s, or singleton fixtures with setters. If sharing common configurations, share **factories that create fresh objects**, never an object being mutated.

### Is Calling `build()` Multiple Times on the Same Builder Safe?

In the illustrative implementation, each `build()` creates new `CustomerProfile`/`ShippingAddress` objects and `CheckoutRequest` copies the list, so already-built requests do not mutate if the builder updates `lines`/`tier` later. Still, **the builder itself remains mutable and not thread-safe**. Never share one builder across threads or across tests.

A stricter option is an immutable builder: each `with...` returns a **new builder** and keeps internal structures immutable. Yet that added complexity is only worth it if reusing partial builders across workflows genuinely pays off. For most unit tests, a **local mutable builder created fresh each time** suffices.

## 13. Test-Data Builders and Production Builders Differ

A frequent question is: "If we already have Lombok `@Builder` or a production builder, do we still need a test-data builder?"

The two serve different goals:

| Production Builder | Test-Data Builder |
| --- | --- |
| Helps production code construct objects per designed API. | Helps **tests** build scenario-representative data with valid defaults. |
| May require many mandatory fields. | Usually fills unrelated fields automatically to reduce test noise. |
| Must enforce domain model invariants. | May need to intentionally build edge/invalid cases at validation seams. |
| Part of the production API. | Can live entirely inside `src/test/java`. |
| Should not be altered just because one test got verbose. | Can optimize method names for test vocabulary. |

For example, if production has:

```java
CustomerProfile.builder()
        .customerId("C-101")
        .tier(CustomerTier.GOLD)
        .address(new ShippingAddress("12 Le Loi", Region.HCM))
        .build();
```

that is **illustrative syntax** for a production builder that might exist; our `CustomerProfile` record **does not inherently have a `builder()` method**. Using Lombok or another library requires corresponding dependencies/annotations.

Test-data builders remain helpful when many tests only vary one field while the production builder requires re-specifying all fields. However, if an object takes only two clear arguments, calling the constructor/record directly can be **clearer** than creating an extra builder.

## 14. Object Mother, Fixture Factory, and Builder: Choose by Variety

There are multiple ways to build test data, with no single answer for every project.

### Simple Factory Function

```java
static OrderLine aBagLine() {
    return new OrderLine("SKU-BAG", 2, 150_000L);
}
```

When only one or two objects repeat, a small factory suffices. No need for a long builder DSL.

### Object Mother

An Object Mother names **complete scenarios**:

```java
final class CheckoutSamples {
    static CheckoutRequest goldCustomerInHcm() {
        return CheckoutRequestBuilder.aCheckout()
                .gold()
                .build();
    }

    static CheckoutRequest outsideCitySingleMug() {
        return CheckoutRequestBuilder.aCheckout()
                .outsideCity()
                .lines(new OrderLine("SKU-MUG", 1, 100_000L))
                .build();
    }
}
```

Names express semantics clearly, yet if combinations grow large, the class balloons into `goldWithTwoLinesOutsideCityAnd...`. When multiple attributes vary independently, builders are more flexible.

### Builder with Defaults

```java
CheckoutRequest request =
        CheckoutRequestBuilder.aCheckout()
                .gold()
                .lines(new OrderLine("SKU-BAG", 2, 150_000L))
                .build();
```

A builder names **only what differs** without needing a new factory for every combination. You can combine Object Mother with builders as shown above.

### Parameterized Tests

When multiple inputs differ only in `tier`, `region`, or subtotal, `@ParameterizedTest` reduces repetitive check code. Still, avoid generalizing specialized tests so much that it becomes unclear which scenario failed.

## 15. Parameterized Tests for Thresholds and Variants

Below is a standalone JUnit Jupiter test using `@CsvSource`. It creates fresh mocks per invocation and uses the real-data builder.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class CheckoutPricingExamplesTest {
    @ParameterizedTest(name = "{0}, {1}: total={3}")
    @CsvSource({
            "STANDARD, HCM, 100000, 115000",
            "STANDARD, OTHER, 100000, 130000",
            "GOLD, HCM, 300000, 285000",
            "GOLD, OTHER, 300000, 300000",
            "GOLD, HCM, 199999, 214999"
    })
    void usesBusinessPolicyForRealInput(
            CustomerTier tier,
            Region region,
            long singleLineSubtotalVnd,
            long expectedTotalVnd) {

        StockPort stock = mock(StockPort.class);
        OrderIds ids = mock(OrderIds.class);
        OrderStore store = mock(OrderStore.class);
        ReceiptPublisher publisher = mock(ReceiptPublisher.class);

        CheckoutRequest request =
                CheckoutRequestBuilder.aCheckout()
                        .tier(tier)
                        .region(region)
                        .lines(new OrderLine(
                                "SKU-ONE", 1, singleLineSubtotalVnd))
                        .build();

        when(stock.hasStock("SKU-ONE", 1)).thenReturn(true);
        when(ids.nextOrderId()).thenReturn("ORD-CASE");

        Clock clock = Clock.fixed(
                Instant.parse("2026-10-15T09:30:00Z"),
                ZoneOffset.UTC);

        OrderCheckoutService sut = new OrderCheckoutService(
                stock, ids, store, publisher, clock);

        CheckoutReceipt result = sut.checkout(request);

        assertEquals(expectedTotalVnd, result.totalVnd());

        ArgumentCaptor<StoredOrder> saved =
                ArgumentCaptor.forClass(StoredOrder.class);
        verify(store).save(saved.capture());
        assertEquals(
                expectedTotalVnd, saved.getValue().totalVnd());

        verify(publisher).publish(
                new CheckoutReceipt("ORD-CASE", expectedTotalVnd));
    }
}
```

The `@CsvSource` table **specifies concrete expected amounts**, without calling an SUT helper. For example, GOLD, OTHER, 300,000: discount 30,000, afterDiscount 270,000, shipping 30,000 so total 300,000. This test catches discrepancies between HCM and OTHER even when both inputs share the same subtotal.

**Dependency note:** `@ParameterizedTest` belongs to `junit-jupiter-params`; the project needs that module. This snippet requires no Spring context or database.

### When Should You Not Parameterize?

Do not merge cases with **different contract kinds** into one table, such as "bad input calls no dependencies," "out of stock," and "save throws exception." Those cases have distinct assertions/interactions; clearly named `@Test` methods diagnose failures better.

## 16. Avoid Letting Builders Hide Decisive Data

Good defaults can turn **dangerous** if a test depends on a field that nobody sees in the test name or setup.

Example:

```java
CheckoutRequest request =
        CheckoutRequestBuilder.aCheckout().build();

// Test checks the free-shipping threshold,
// yet relies implicitly on the default 2 × 150,000 = 300,000.
```

If a maintainer changes the builder default to 2 × 100,000 for other tests, the threshold test silently changes meaning. Explicitly show data that **determines the outcome**:

```java
CheckoutRequest request =
        CheckoutRequestBuilder.aCheckout()
                .lines(new OrderLine("SKU-BAG", 3, 100_000L))
                .build();
```

An easy rule to remember:

- **Hide irrelevant details** in builder defaults.
- **Make behavior-determining data explicit** in each test case.
- If using semantically named factories like `goldCustomerInHcm()`, the name must suffice for readers to understand why the case was picked.
- Write expected values independently, without deriving them from the builder/SUT using the same formula.

This keeps tests serving as **living business documentation**, not just a way to shorten code.

## 17. Test Interactions Just Enough Without Checking Every Detail

With a SUT using real data and mocked ports, it is tempting to write:

```java
// Unnecessary unless part of the contract:
verify(stock).hasStock("SKU-BAG", 2);
verify(ids).nextOrderId();
verify(store).save(any(StoredOrder.class));
verify(publisher).publish(any(CheckoutReceipt.class));
verifyNoMoreInteractions(stock, ids, store, publisher);
```

Individual lines can help in specific cases, yet this whole verification chain still fails to guarantee **right amounts** or **right state**. `verifyNoMoreInteractions` across all collaborators can turn tests red when the SUT adds a harmless read.

Instead, usually prefer:

1. **Assert business outcomes**: exact totals, exact exceptions.
2. **Inspect the saved object** when persisted data is part of the contract.
3. **Verify important side effects**: publishing the right receipt, not saving/publishing on invalid input or out of stock.
4. **Count order/frequency only** when duplicate side effects truly cause harm or are explicitly required.

For `StockPort.hasStock(...)`, when the SUT has one line and the test needs to confirm inventory was checked, `verify(stock).hasStock(...)` makes sense. Yet tests should not verify every `OrderLine` getter or how many times the SUT read a field, because those are implementation details.

### Resist Testing Every Interaction Just Because Mockito Lets You

Mockito excels at observing interactions; using that capability indiscriminately turns unit tests into "snapshots" of the algorithm. When production switches from a loop to a stream without changing outputs or side effects, tests should remain valid. A test failing solely because the SUT read `profile` twice instead of once is a sign of **over-verification**.

## 18. In-Memory Fakes When Persisted Data Spans Multiple Actions

Mock + captor works well for a single `save` call with fields to inspect. When a test runs a sequence of checkouts and needs to observe **multiple saved orders**, a recording fake can be simpler than `times(n)`/`getAllValues()`.

```java
import java.util.ArrayList;
import java.util.List;

final class InMemoryOrderStore implements OrderStore {
    private final List<StoredOrder> saved = new ArrayList<>();

    @Override
    public void save(StoredOrder order) {
        saved.add(order);
    }

    List<StoredOrder> savedOrders() {
        return List.copyOf(saved);
    }
}
```

In a synchronous unit test, inject this fake alongside a `CheckoutRequestBuilder` creating fresh requests per action. Then assert `savedOrders()` holds the expected records.

**Limitations:** an `ArrayList`-backed fake is not thread-safe and does not simulate transactions, unique constraints, ORM flushing, or DB-assigned IDs. If callbacks run across multiple threads, use a thread-safe fake and completion synchronization; if you must prove real database commits, use integration tests against an appropriate database.

You can combine approaches:

- Builder for **input data**.
- Fake for **simple stateful storage**.
- Mockito mock for **publisher** to catch unwanted events.
- `Clock.fixed` and stubbed IDs for **determinism**.

There is no reason to mock **every** collaborator just because a test uses Mockito.

## 19. When Does a Mock Graph Actually Have a Reason to Exist?

Do not replace every mock with a builder mechanically. Some legacy APIs only expose multi-level read-only interfaces from external libraries without public constructors or easy real implementations. Deep stubs can serve as a **temporary workaround** to isolate that boundary.

Before deciding, ask:

- Is the deep data **domain values** owned by the application? If yes, construct real objects.
- Is the API merely an **external library view** or hard-to-construct object? A thin adapter/interface can simplify it.
- Do we need **dynamic behavior** at each node, or just reading a few immutable fields? For plain data reads, builders/factories are clearer.
- Are deep stubs coupling tests to a fragile **method chain**? That signals the boundary should be refactored.
- Can a **small fake** replace dozens of `when`s with default answers?
- Does refactoring production "for testability" overcomplicate the production API? Do not warp design just for test-syntax preferences.

If forced to use `RETURNS_DEEP_STUBS`, confine it to one legacy collaborator, limit getter verifications, and name tests after **business behavior**. Later you can move traversal into an adapter/port with simpler data to reduce structural coupling.

## 20. Common Mistakes and Fixes

| Symptom | Cause | Remedy |
| --- | --- | --- |
| Test has 20 `when(...get...get...)` calls | Mocking whole DTO/domain object graph. | Build real value objects/records with a builder. |
| `RETURNS_DEEP_STUBS` makes tests hard to maintain | Test knows too many getter paths. | Switch to real requests or thin adapters. |
| Test mocks `List<OrderLine>` and stubs `size/get` | Collection treated as a collaborator. | Use real `List.of(...)`. |
| Tests mutate a `static` builder across cases | State leaks between tests or parallel runs. | Factory `aCheckout()` creates a fresh builder each time. |
| Test unexpectedly becomes GOLD | Mutable builder was reused. | Never share builders; keep defaults clear. |
| Negative quantity-0 test fails inside builder | Builder performs validation instead of SUT. | Allow intentionally invalid data at the right test seam. |
| `List.copyOf` yet element fields still mutate | List copy does not deep-copy mutable elements. | Use immutable elements or deep snapshots when needed. |
| Free-shipping test breaks when default fixture changes | Decisive field was hidden in default. | Explicitly override relevant line amount/region/tier. |
| Expected uses the same SUT pricing helper | Same buggy formula makes test pass. | Write expected amounts from an independent business table. |
| Test only calls `verify(save(any()))` | Saved contents are not checked. | Captor/record equality asserting important fields. |
| Test runs `verifyNoMoreInteractions` on all mocks | Over-constrains call counts/helpers. | Verify only contractual side effects. |
| In-memory fake used instead of DB integration test | Fake lacks transactions/constraints. | Use integration tests for real persistence. |
| Spying a real repository to record history | Can trigger real I/O. | Mock interface or use fake; test adapter separately. |
| One mega-builder for every aggregate type | Huge DSL, mysterious defaults. | Split builders by object/scenario; keep classes small. |
| Test mocks the SUT itself and checks stubbing | Tested logic never executes. | Instantiate real SUT with fake/mock collaborators. |

## 21. Test Quality Review Checklist

Before accepting a unit test for a workflow with complex data, check:

1. **Does the real SUT run?** Tests must not stub the very method under test.
2. **What is data, what is a collaborator?** Records/DTOs/collections should use real values when possible.
3. **Are you mocking a getter tree?** If so, check if a builder or adapter makes it clearer.
4. **Does the builder have valid defaults?** `aCheckout().build()` should produce a standard valid case.
5. **Does each test get a new builder?** Avoid static mutable fixtures.
6. **Are behavior-determining fields visible?** Tier, region, monetary thresholds, quantities.
7. **Does the builder avoid calculating expected values?** Expectations must be independent of SUT logic.
8. **Is data sufficiently immutable?** Remember collection copy is shallow.
9. **Are failure branches tested too?** Invalid input, out of stock, save failure.
10. **Is `ArgumentCaptor` used properly?** Capture `save(...)` after SUT runs; assert business fields.
11. **Is verification just enough?** Do not count non-contractual getters/helpers.
12. **Are there unused Mockito stubbings?** With `MockitoExtension`, unused stubs trigger `UnnecessaryStubbingException`.
13. **Are matchers too broad?** `any()` makes tests pass while letting wrong data slip through.
14. **Are there dependencies on real clocks or random IDs?** Use `Clock.fixed` and stubbed ID sources.
15. **Did you distinguish mocks from real infrastructure?** Mocked `save` and `publish` do not prove commit/delivery.
16. **Are any tests bloated by fixtures?** Factories/builders should reduce noise, not obscure context.
17. **Does a behavior-preserving refactor break tests?** If yes, check for over-verification.
18. **Would another test type fit better?** Fake, parameterized, repository integration, or contract test.

## 22. Self-Check Exercises

**Exercise 1.** A test writes `when(order.customer().address().region()).thenReturn(Region.HCM)` with deep stubs. Why is a builder usually better if `order/customer/address` is application-owned data?

**Answer:** Builders construct real objects and tests describe business inputs; this reduces coupling to getter chains and mock default answers. Refactors to object structure rarely force test edits just for field traversal.

**Exercise 2.** `CheckoutRequestBuilder.aCheckout().gold().build()` has subtotal 300,000 VND in HCM. What is the total according to this lesson's rules?

**Answer:** 10% discount is 30,000 leaving 270,000, HCM shipping is 15,000, total **285,000 VND**.

**Exercise 3.** A builder has `static final CheckoutRequestBuilder SHARED` and Test A calls `SHARED.gold()`. What issue can Test B face?

**Answer:** Test B accidentally inherits the GOLD state from the shared mutable builder, making tests order-dependent and prone to race conditions when run in parallel. Create a new builder each time.

**Exercise 4.** Why do valid defaults not mean a builder must forbid `quantity = 0`?

**Answer:** Validation tests need to intentionally create invalid inputs to run and test the SUT. Builders should not take over the validation responsibility under test if the model permits constructing such inputs.

**Exercise 5.** If `CheckoutRequest` uses `List.copyOf(lines)` yet `OrderLine` is a class with setters, is the list completely immutable?

**Answer:** No. `List.copyOf` only copies list structure/element references; mutable objects inside can still be modified. Use immutable elements or deep snapshots when needed.

**Exercise 6.** For a multi-field DTO created by the SUT and passed to `store.save(dto)`, should you mock that DTO or capture the real argument?

**Answer:** Usually capture the argument via `verify(store).save(captor.capture())`, then assert important business fields. There is no need to mock an entity/record the SUT created.

**Exercise 7.** A test wants to prove data is **committed** to PostgreSQL. Is Mockito `verify(store).save(...)` enough?

**Answer:** No. That is only an interaction with a mock. You need repository/database integration tests with real transactions and data assertions.

**Exercise 8.** Each checkout test case differs only by `Region`. Should you create three mocks for customer/receiver/shipping, or do what?

**Answer:** Construct a real request via the builder and use `.region(Region.OTHER)` or `.outsideCity()`. Stub only necessary I/O ports.

**Exercise 9.** Why should you not use `OrderPricing.calculateTotal(request)` to compute expected total in unit tests of `OrderPricing` itself or a SUT sharing that helper?

**Answer:** Expected and actual could repeat the same buggy formula, producing a false positive. Use concrete numbers derived independently from the business policy.

**Exercise 10.** A test only needs to confirm a GOLD order receives a 30,000 discount. Should you always use `verifyNoMoreInteractions` across stock, store, IDs, and publisher?

**Answer:** No. Check amounts and critical side effects first; add broad negative verification only when forbidding additional interactions is genuinely part of the contract.

**Exercise 11.** When is Object Mother better than a builder, and when is the reverse true?

**Answer:** Named Object Mother/factory methods fit a small set of fixed scenarios, such as `goldCustomerInHcm()`. Builders fit when varying multiple attributes independently across combinations.

**Exercise 12.** A test has twenty `when(...)` statements stubbing getters of data classes, yet only one HTTP stub genuinely needs isolation. How should you refactor?

**Answer:** Construct real data objects via constructors/builders; keep the mocked HTTP collaborator. Run the real SUT and assert outcomes and boundary interactions.

**Exercise 13.** If an `InMemoryOrderStore` fake stores items in an `ArrayList`, can that exact fake be used as-is to test concurrent writes from multiple workers?

**Answer:** Not by default. `ArrayList` is not thread-safe; you need a properly synchronized fake and completion checks, or test real persistence when concurrency is the goal.

**Exercise 14.** When can a test-data builder make tests harder to understand?

**Answer:** When it hides fields determining outcomes, contains logic computing expected values, has too many methods or mysterious defaults, or is shared mutably. Keep builders small and make business differences explicit.

**Exercise 15.** A project already has a production Lombok builder. Is creating a separate test-data builder mandatory?

**Answer:** No. If the production builder is already clear and concise, use it directly. Add a test-data builder only when you need test defaults/scenarios without changing production APIs.

**Exercise 16.** If `stock.hasStock(...)` is stubbed yet an invalid-request test never reaches stock, what warning might `MockitoExtension` emit?

**Answer:** `UnnecessaryStubbingException` under strict stubbing for an unused stub. Stub only collaborators actually called in that scenario.

**Exercise 17.** A test asserts `verify(store).save(any(StoredOrder.class))`. Will it catch a bug where total 285,000 is saved as 258,000?

**Answer:** No. `any(StoredOrder.class)` does not check fields; use a captor, record equality, or `argThat` matching the contract.

**Exercise 18.** After changing the structure of `ShippingAddress` while keeping shipping-fee policy unchanged, which test retains more value: verifying getter chains or asserting the saved order's shipping fee?

**Answer:** Assertions on `shippingFeeVnd`/`totalVnd` protect the business policy; getter-chain verification is tied to implementation structure and breaks easily on refactoring.

## Key Takeaways

**Test-data builders turn a Mockito test from a "graph of fake objects" into a "business scenario with real data."** Use real records/value objects and real collections for inputs; use builders with **valid defaults, clear overrides, and no shared mutable state**; mock only collaborators whose behavior needs isolation. Run the real SUT, assert independent expected numbers, use `ArgumentCaptor` or value equality to inspect data passed to persistence, and `verify` genuinely important side effects. Avoid `RETURNS_DEEP_STUBS`, mocking DTOs, overly broad matchers, and counting getters/helpers simply because Mockito allows it. When workflows need multi-step state or real I/O, choose appropriate fakes or integration tests. The ultimate goal is **tests that read like behavior specifications and stay trustworthy when implementations are refactored**.
