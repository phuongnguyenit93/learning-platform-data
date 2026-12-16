# Capturing Saved Objects and Verifying Business Fields

In the **Business Logic Testing** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module, we practice using **test doubles** and **Mockito** to isolate dependencies in Java unit tests, from stubbing and argument matchers to `verify` and `ArgumentCaptor`. A very common situation is when **the system under test (SUT) computes values and creates an entity/record to pass to a repository for saving**. The test holds no reference to the newly created object, yet still needs to know **what data was requested to be saved**: amounts, discounts, status, order ID, timestamp, and other business fields.

`ArgumentCaptor<T>` solves that need. We place `captor.capture()` inside `verify(repository).save(...)`, then read the actual argument via `captor.getValue()` and write assertions according to **business rules**. This approach is stronger than merely verifying `save(any())` occurred, yet does not force the test to inspect every internal step inside the SUT.

> **Limitation to remember:** capturing the object passed into `save(...)` proves the SUT **requested the repository to save that data**. It **does not by itself prove** the database committed, a DB-generated ID was assigned, triggers ran, or the transaction completed. Those require integration tests at the real persistence boundary.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify boundaries between **real business logic**, **repository mocks**, **test data**, and **saved objects**.
2. Use `@Captor ArgumentCaptor<StoredOrder>` or `ArgumentCaptor.forClass(...)` to capture arguments to `save(...)`.
3. Verify meaningful business fields: subtotal, discount, shipping fee, total, status, ID, and creation timestamp.
4. Distinguish `verify(repository).save(any(...))`, verification with an expected object, `argThat(...)`, and `ArgumentCaptor`.
5. Verify failure branches **must not call save**, as well as downstream steps not running when save throws an error.
6. Recognize limitations of captors with mutable objects, multiple `save` calls, repositories returning entities, and real persistence capabilities.
7. Write tests resilient to refactoring by asserting **business contracts**, without checking every helper or intermediate calculation.

## 2. Why Is Merely Verifying `save` Was Called Not Enough?

Suppose a buyer orders 2 bags at 150,000 VND each, receives a 10% discount, and must pay a shipping fee. A unit test only writes:

```java
verify(orderStore).save(any(StoredOrder.class));
```

This check proves `save` was called once with a non-null `StoredOrder`, yet **fails to catch** bugs such as:

- The SUT computes the right total to return, yet writes **a different value** into the entity.
- The 30,000 VND discount is mistakenly recorded as 3,000 VND.
- The shipping fee is missing or charged twice.
- A new order is saved with status `PAID` despite having no payment confirmation.
- The order ID obtained from the ID generator is not attached to the entity.
- The save timestamp uses an uncontrolled `Instant.now()`, causing data drift.

When **data written to a repository** is a business outcome to protect, we must inspect the actual argument the SUT passed to the repository.

| Testing question | Appropriate observation method |
| --- | --- |
| Was saving an order requested? | `verify(store).save(any(StoredOrder.class))` or `verifyNoInteractions(store)`. |
| Are all expected values known precisely? | `verify(store).save(new StoredOrder(...))` if the class has value-based `equals`. |
| Need to check several fields and relationships between fields? | `ArgumentCaptor<StoredOrder>` + assertions on `getValue()`. |
| Only need one simple predicate? | `verify(store).save(argThat(o -> ...))`. |
| Does the SUT save multiple records in one scenario? | `verify(store, times(n)).save(captor.capture())` and `getAllValues()`. |
| Need to prove the real DB received/committed the data? | Repository/database integration test, not mocks alone. |

**A captor is not a new kind of test double.** The repository is the collaborator replaced by a mock; the captor is a tool for **reading interactions** with that mock.

## 3. Defining a Testable Business Contract

We build an order-placement scenario with rules **clearly defined before writing tests**:

1. `sku` must be non-null/non-blank; `quantity` and `unitPriceVnd` must be positive; `tier` must be present.
2. Inventory must be checked **before creating and saving the order**. Out of stock means do not save and do not publish events.
3. `subtotalVnd = quantity × unitPriceVnd`; use `long` and `Math.multiplyExact` to catch overflow.
4. `GOLD` customers with a subtotal **of 200,000 VND or more** receive **10% off subtotal** (integer VND division, rounded down per the example rule). `REGULAR` customers receive no discount.
5. Shipping fee is **15,000 VND** if the amount **after discount** is less than 300,000 VND; otherwise shipping is free.
6. `totalVnd = subtotalVnd - discountVnd + shippingFeeVnd`.
7. A new order has `OrderStatus.PENDING_PAYMENT`, not `PAID`. The SUT obtains the ID from an injected `OrderIdSource` and timestamp from an injected `Clock`.
8. Only after repository `save(...)` finishes normally is `OrderCreated` published and the receipt returned to the caller.

Expected values table:

| Case | Subtotal | Discount | Shipping | Total |
| --- | ---: | ---: | ---: | ---: |
| GOLD, 2 × 150,000 | 300,000 | 30,000 | 15,000 | **285,000** |
| REGULAR, 3 × 100,000 | 300,000 | 0 | 0 | **300,000** |
| GOLD, 1 × 199,999 | 199,999 | 0 | 15,000 | **214,999** |
| GOLD, 2 × 200,000 | 400,000 | 40,000 | 0 | **360,000** |

*Unit: VND. These are hypothetical rules for this lesson, not a universal payment/shipping policy.*

**Notably:** free shipping is evaluated on the **post-discount amount**, not the subtotal. Testing the GOLD 300,000 VND case is very valuable: subtotal reaches 300,000, yet after discount it drops to 270,000, so the 15,000 shipping fee still applies. If the SUT mistakenly checks subtotal, the test catches the bug.

## 4. Organizing the SUT and Collaborators

```mermaid
flowchart LR
    T["JUnit 5 + Mockito"] --> S["PlaceOrderService<br/>real business logic"]
    S --> I["InventoryPort mock<br/>returns stock"]
    S --> ID["OrderIdSource mock<br/>returns fixed ID"]
    S --> C["Clock.fixed<br/>deterministic time"]
    S --> R["OrderStore mock<br/>save(StoredOrder)"]
    R -. "ArgumentCaptor in verify" .-> A["Check fields<br/>on sent StoredOrder"]
    S --> E["OrderEventPublisher mock<br/>publishes OrderCreated"]
```

In this model:

- **SUT:** real `PlaceOrderService`, including validation, discount calculation, shipping fee, status, and save/event orchestration.
- **Stubs:** `InventoryPort` and `OrderIdSource` are mocked and configured with concrete responses via `when(...).thenReturn(...)`.
- **Mocks for verification:** `OrderStore` and `OrderEventPublisher` record interactions; no real data is stored or messages sent.
- **Real data objects:** `PlaceOrderCommand`, `StoredOrder`, `OrderCreated`, and `OrderReceipt` are Java 17 records.
- **Real yet deterministic time source:** `Clock.fixed(...)`, avoiding static mocking of `Instant.now()`.

One Mockito mock can both hold stubs and record calls; **stub/mock/test spy** are roles, not mandatory names of separate library classes. Here we use the same Mockito library for different collaborators while verifying each object's proper responsibility.

## 5. Java 17 Production Code

For ease of presentation, the definitions below are placed in one code block; in real projects they can be split into files in the same package.

```java
import java.time.Clock;
import java.time.Instant;

enum CustomerTier {
    REGULAR, GOLD
}

enum OrderStatus {
    PENDING_PAYMENT
}

record PlaceOrderCommand(
        String sku,
        int quantity,
        long unitPriceVnd,
        CustomerTier tier) {}

record StoredOrder(
        String id,
        String sku,
        int quantity,
        long unitPriceVnd,
        long subtotalVnd,
        long discountVnd,
        long shippingFeeVnd,
        long totalVnd,
        CustomerTier tier,
        OrderStatus status,
        Instant createdAt) {}

record OrderCreated(String orderId, long totalVnd) {}

record OrderReceipt(String orderId, long totalVnd) {}

interface InventoryPort {
    boolean inStock(String sku, int quantity);
}

interface OrderIdSource {
    String nextId();
}

interface OrderStore {
    void save(StoredOrder order);
}

interface OrderEventPublisher {
    void publish(OrderCreated event);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}

final class PlaceOrderService {
    private static final long GOLD_MIN_SUBTOTAL_VND = 200_000L;
    private static final long FREE_SHIPPING_FROM_VND = 300_000L;
    private static final long SHIPPING_FEE_VND = 15_000L;

    private final InventoryPort inventory;
    private final OrderIdSource ids;
    private final OrderStore store;
    private final OrderEventPublisher events;
    private final Clock clock;

    PlaceOrderService(
            InventoryPort inventory,
            OrderIdSource ids,
            OrderStore store,
            OrderEventPublisher events,
            Clock clock) {
        this.inventory = inventory;
        this.ids = ids;
        this.store = store;
        this.events = events;
        this.clock = clock;
    }

    OrderReceipt place(PlaceOrderCommand command) {
        if (command == null
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0
                || command.unitPriceVnd() <= 0
                || command.tier() == null) {
            throw new IllegalArgumentException("Invalid order");
        }

        if (!inventory.inStock(command.sku(), command.quantity())) {
            throw new OutOfStockException(command.sku());
        }

        long subtotal = Math.multiplyExact(
                (long) command.quantity(), command.unitPriceVnd());

        long discount =
                command.tier() == CustomerTier.GOLD
                && subtotal >= GOLD_MIN_SUBTOTAL_VND
                ? subtotal / 10L
                : 0L;

        long afterDiscount = Math.subtractExact(subtotal, discount);
        long shipping = afterDiscount >= FREE_SHIPPING_FROM_VND
                ? 0L
                : SHIPPING_FEE_VND;
        long total = Math.addExact(afterDiscount, shipping);

        StoredOrder order = new StoredOrder(
                ids.nextId(),
                command.sku(),
                command.quantity(),
                command.unitPriceVnd(),
                subtotal,
                discount,
                shipping,
                total,
                command.tier(),
                OrderStatus.PENDING_PAYMENT,
                Instant.now(clock));

        store.save(order);
        events.publish(new OrderCreated(order.id(), order.totalVnd()));

        return new OrderReceipt(order.id(), order.totalVnd());
    }
}
```

### Why is this design easy to test?

`PlaceOrderService` does not call `new JdbcTemplate(...)`, open database connections, or invoke a static repository. Dependencies use **constructor injection**, so each test can construct the real SUT with controlled fake/mock collaborators. `StoredOrder` is an immutable record across its components in the example (strings, primitives, enums, and `Instant` are all immutable), so the captured value cannot silently mutate after the call.

`OrderStore.save(...)` here **returns `void`**, a simplified port for the lesson. Many real repositories (such as Spring Data) use `save(entity)` **with a return value**; that difference is covered in Section 10. Do not copy this `void` signature and assume it matches every repository.

**Note:** publishing the event after `save` only illustrates command order in a unit test. In a real system, `save` returning normally does not guarantee the transaction committed; an appropriate transaction/outbox design or reliable mechanism is needed if events must never be lost.

## 6. JUnit 5 + Mockito Test: Capturing the Object Passed to `save`

Assume the project already has JUnit Jupiter, `mockito-core`, and `mockito-junit-jupiter`. Place `PlaceOrderServiceTest.java` in the same package as the code above:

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
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class PlaceOrderServiceTest {
    private static final Instant FIXED_AT =
            Instant.parse("2026-10-15T09:30:00Z");

    @Mock InventoryPort inventory;
    @Mock OrderIdSource ids;
    @Mock OrderStore store;
    @Mock OrderEventPublisher events;
    @Captor ArgumentCaptor<StoredOrder> savedCaptor;

    private PlaceOrderService sut;

    @BeforeEach
    void setUp() {
        Clock clock = Clock.fixed(FIXED_AT, ZoneOffset.UTC);
        sut = new PlaceOrderService(
                inventory, ids, store, events, clock);
    }

    @Test
    void capturesGoldOrderWithCorrectBusinessFields() {
        // Arrange: external data controlled by the test.
        when(inventory.inStock("SKU-BAG", 2)).thenReturn(true);
        when(ids.nextId()).thenReturn("ORD-101");

        // Act: real SUT executes discount/shipping rules.
        OrderReceipt result = sut.place(new PlaceOrderCommand(
                "SKU-BAG", 2, 150_000L, CustomerTier.GOLD));

        // Assert the result observed by the caller.
        assertEquals(new OrderReceipt("ORD-101", 285_000L), result);

        // Verify exactly one save and capture the entity the SUT built.
        verify(store).save(savedCaptor.capture());
        StoredOrder saved = savedCaptor.getValue();

        // Source and identity fields.
        assertEquals("ORD-101", saved.id());
        assertEquals("SKU-BAG", saved.sku());
        assertEquals(2, saved.quantity());
        assertEquals(150_000L, saved.unitPriceVnd());
        assertEquals(CustomerTier.GOLD, saved.tier());

        // Fields computed from the business contract.
        assertEquals(300_000L, saved.subtotalVnd());
        assertEquals(30_000L, saved.discountVnd());
        assertEquals(15_000L, saved.shippingFeeVnd());
        assertEquals(285_000L, saved.totalVnd());

        // Status/timestamp that must remain accurate.
        assertEquals(OrderStatus.PENDING_PAYMENT, saved.status());
        assertEquals(FIXED_AT, saved.createdAt());

        // Post-save interaction belonging to the event contract.
        verify(events).publish(new OrderCreated("ORD-101", 285_000L));
    }

    @Test
    void storesRegularOrderWithoutDiscountOrShippingFee() {
        when(inventory.inStock("SKU-MUG", 3)).thenReturn(true);
        when(ids.nextId()).thenReturn("ORD-102");

        OrderReceipt actual = sut.place(new PlaceOrderCommand(
                "SKU-MUG", 3, 100_000L, CustomerTier.REGULAR));

        assertEquals(new OrderReceipt("ORD-102", 300_000L), actual);

        // Record has value-based equals: captor is not mandatory.
        verify(store).save(new StoredOrder(
                "ORD-102",
                "SKU-MUG",
                3,
                100_000L,
                300_000L,
                0L,
                0L,
                300_000L,
                CustomerTier.REGULAR,
                OrderStatus.PENDING_PAYMENT,
                FIXED_AT));
        verify(events).publish(new OrderCreated("ORD-102", 300_000L));
    }

    @Test
    void invalidRequestMustNotContactCollaborators() {
        PlaceOrderCommand invalid =
                new PlaceOrderCommand(" ", 0, -1L, null);

        assertThrows(
                IllegalArgumentException.class,
                () -> sut.place(invalid));

        // Validation must stop before stock check/ID gen/save/publish.
        verifyNoInteractions(inventory, ids, store, events);
    }

    @Test
    void outOfStockOrderMustNotBeSaved() {
        when(inventory.inStock("SKU-BAG", 2)).thenReturn(false);

        assertThrows(
                OutOfStockException.class,
                () -> sut.place(new PlaceOrderCommand(
                        "SKU-BAG", 2, 150_000L, CustomerTier.GOLD)));

        verify(inventory).inStock("SKU-BAG", 2);
        verifyNoInteractions(ids, store, events);
    }

    @Test
    void failureDuringSaveMustBlockPublishing() {
        when(inventory.inStock("SKU-BAG", 2)).thenReturn(true);
        when(ids.nextId()).thenReturn("ORD-103");

        doThrow(new IllegalStateException("Storage unavailable"))
                .when(store).save(any(StoredOrder.class));

        assertThrows(
                IllegalStateException.class,
                () -> sut.place(new PlaceOrderCommand(
                        "SKU-BAG", 2, 150_000L, CustomerTier.GOLD)));

        // Save was requested, but no success event was published.
        verify(store).save(any(StoredOrder.class));
        verifyNoInteractions(events);
    }

    @Test
    void getAllValuesObservesMultipleSavedOrders() {
        when(inventory.inStock("SKU-A", 1)).thenReturn(true);
        when(inventory.inStock("SKU-B", 1)).thenReturn(true);
        when(ids.nextId()).thenReturn("ORD-A", "ORD-B");

        sut.place(new PlaceOrderCommand(
                "SKU-A", 1, 100_000L, CustomerTier.REGULAR));
        sut.place(new PlaceOrderCommand(
                "SKU-B", 1, 200_000L, CustomerTier.REGULAR));

        verify(store, times(2)).save(savedCaptor.capture());

        List<StoredOrder> saved = savedCaptor.getAllValues();
        assertEquals(2, saved.size());
        assertEquals("ORD-A", saved.get(0).id());
        assertEquals(115_000L, saved.get(0).totalVnd());
        assertEquals("ORD-B", saved.get(1).id());
        assertEquals(215_000L, saved.get(1).totalVnd());

        // getValue only returns the most recently captured value.
        assertEquals(saved.get(1), savedCaptor.getValue());
    }
}
```

### How to read the successful capture case

1. **Arrange:** configure `inventory` to return in-stock and `ids` to return a deterministic ID. `Clock.fixed` freezes time; no real environment calls needed.
2. **Act:** `sut.place(...)` runs total, discount, and shipping fee rules, constructs `StoredOrder`, and calls `store.save(order)`.
3. **Verify the call:** `verify(store).save(savedCaptor.capture())` requires one matching `save` call and captures the **actual argument** passed by the SUT.
4. **Read the captured object:** `StoredOrder saved = savedCaptor.getValue();` retrieves the captured entity.
5. **Assert business fields:** verify **concrete values** for subtotal, discount, shipping, total, tier, status, ID, and timestamp.
6. **Assert subsequent interaction:** the publisher receives the exact `OrderCreated`, not merely "any publish once."

If `save` did not occur, `verify(...)` fails—**never call `getValue()` before verification succeeds**. If `save` happened twice in a case designed for once, `verify(store)` also fails by default. When the contract permits two saves, state it explicitly with `times(2)` and read `getAllValues()`.

## 7. How to Write Useful Business-Field Assertions

A saved object can have dozens of fields. A captor lets you read all of them, yet tests should start from **why the saved object exists**:

| Field group | Example | Rule to protect |
| --- | --- | --- |
| Source data | `sku`, `quantity`, `unitPriceVnd`, `tier` | Input data is not lost/corrupted or attached to the wrong customer. |
| Computed values | `subtotalVnd`, `discountVnd`, `shippingFeeVnd`, `totalVnd` | Pricing policy is correct; total matches its components. |
| Status | `PENDING_PAYMENT` | Do not mark `PAID` before payment proof exists. |
| Identifier | `id` | Uses the ID supplied by the ID source, not an arbitrary generated one. |
| Timestamp | `createdAt` | Reflects the injected time source, independent of test machine clock. |
| Technical metadata | trace ID, version, internal audit flag | Assert only if part of the test case's contract. |

**Do not merely assert self-repeating formulas.** For example:

```java
assertEquals(
        saved.subtotalVnd()
                - saved.discountVnd()
                + saved.shippingFeeVnd(),
        saved.totalVnd());
```

This is a useful invariant, yet **insufficient**. If both `discountVnd` and `totalVnd` were miscomputed by the SUT under the same flawed rule, this check could still pass. Combine it with **independent expected numbers**, such as `assertEquals(30_000L, saved.discountVnd())` and `assertEquals(285_000L, saved.totalVnd())` for the GOLD case.

### Why use `long` for money?

The example stores currency in whole VND, so `long` represents amounts without fractional parts. For systems with multiple currencies, decimals, rounding rules, or complex taxes, use a `Money`/`BigDecimal` model with explicit currency and scale; avoid `double` for money.

`Math.multiplyExact` and `Math.addExact` catch arithmetic overflow instead of silently producing wrong amounts. If arithmetic raises `ArithmeticException` before the save step, an additional test can assert `verifyNoInteractions(store, events)`; that test should choose inputs that do not trigger collaborator errors prior to the arithmetic step.

## 8. Choosing Captor, Record Equality, or `argThat`?

Do not turn `ArgumentCaptor` into a mandatory ritual for every repository call.

### Option A — direct record comparison

If **every** expected field is known, `StoredOrder` is a record and compares by value:

```java
// Excerpt from the success test; FIXED_AT and mocks are already configured.
verify(store).save(new StoredOrder(
        "ORD-101", "SKU-BAG", 2, 150_000L,
        300_000L, 30_000L, 15_000L, 285_000L,
        CustomerTier.GOLD, OrderStatus.PENDING_PAYMENT, FIXED_AT));
```

This is concise when the record has few fields and all data is deterministic. With records having many fields, failure messages can sometimes obscure which field was wrong; captor assertions pinpoint whether `discountVnd` or `status` failed.

### Option B — `argThat` for a short predicate

```java
import static org.mockito.ArgumentMatchers.argThat;

verify(store).save(argThat(order ->
        order != null
                && order.status() == OrderStatus.PENDING_PAYMENT
                && order.totalVnd() == 285_000L));
```

`argThat` fits a small predicate, especially when you only need to assert one property belonging to the contract. However, broad predicates can **let wrong order IDs or discounts slip through**; when multiple fields matter, a captor and separate assertions are usually easier to read.

### Option C — `ArgumentCaptor` to inspect the real argument

```java
ArgumentCaptor<StoredOrder> captor =
        ArgumentCaptor.forClass(StoredOrder.class);

verify(store).save(captor.capture());
StoredOrder stored = captor.getValue();

assertEquals("ORD-101", stored.id());
assertEquals(30_000L, stored.discountVnd());
assertEquals(285_000L, stored.totalVnd());
```

This is an excerpt **after running the SUT**. In a full test you can use `@Captor` so the extension creates the captor per test:

```java
@Captor ArgumentCaptor<StoredOrder> savedCaptor;
```

**Choosing the tool:** concrete value if short and fully known; `argThat` if one clear predicate suffices; captor if you need to read several fields or compare relationships. The choice depends not on which syntax is "most powerful," but on **what business facts the test must prove**.

## 9. `getValue` and `getAllValues` When the Repository Is Called Multiple Times

`getValue()` returns the **most recently captured argument**, which is not enough to conclude all saves were right. When the SUT saves multiple orders:

```java
// After the SUT created two orders and called store.save(...) twice:
verify(store, times(2)).save(savedCaptor.capture());

List<StoredOrder> storedOrders = savedCaptor.getAllValues();
assertEquals(2, storedOrders.size());
assertEquals("ORD-A", storedOrders.get(0).id());
assertEquals("ORD-B", storedOrders.get(1).id());

// Only the last capture:
assertEquals(storedOrders.get(1), savedCaptor.getValue());
```

These snippets are **part of a test with two SUT calls**, not a standalone test. If the contract mandates records be saved **in order**, list comparison is meaningful. If two saves are independent or order is not required, use set/collection assertions or look up by ID rather than coupling the test to order simply because Mockito recorded it.

Do not use `times(2)` as a "strictness metric" unless the contract requires exactly two calls. A valid refactor might change write counts when the storage layer uses batching or an outbox; tests at this layer should protect behavior fitting the boundary they own.

### Note on the same object across multiple calls

If the SUT calls `save(entity)` twice with **the same reference** and mutates the entity between calls, both entries in `getAllValues()` may point to the same mutable object in its **final state**. A captor **does not take snapshots** at call time. The next section examines this specifically.

## 10. Mutable Entities, JPA, and Captured Arguments Are Not Snapshots

The `StoredOrder` record in the main example has immutable components, making it easy to inspect. Yet JPA code often uses mutable entities with setters, audit fields, optimistic versions, and database/provider-generated IDs.

Suppose we have a mutable DTO:

```java
final class MutableOrder {
    String state;

    MutableOrder(String state) {
        this.state = state;
    }
}

interface MutableOrderStore {
    void save(MutableOrder order);
}
```

A standalone snippet illustrating capture semantics:

```java
import org.mockito.ArgumentCaptor;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

MutableOrderStore store = mock(MutableOrderStore.class);
MutableOrder order = new MutableOrder("CREATED");

store.save(order);
order.state = "CHANGED_AFTER_SAVE";

ArgumentCaptor<MutableOrder> captor =
        ArgumentCaptor.forClass(MutableOrder.class);
verify(store).save(captor.capture());

// Captor holds the object reference, not a snapshot at save time.
assertEquals("CHANGED_AFTER_SAVE", captor.getValue().state);
```

Therefore, if you need to check the **exact state at the moment `save` was called**, and the SUT keeps mutating the object afterward, you have options:

- **Immutable design:** pass immutable records/DTOs to the persistence boundary where appropriate; removes test ambiguity.
- **Snapshot-recording fake:** use a test implementation of `OrderStore` that copies values into an immutable record as soon as `save(...)` is called.
- **Snapshot-recording `Answer`:** use `doAnswer(invocation -> { ...; return null; })` on the mock and copy the needed fields **right when the call occurs**, instead of relying on a captor read after Act.
- **Integration test:** if the goal is how the entity is flushed/committed by JPA, test with a real ORM/database.

In Spring Data systems, the signature is typically `<S extends T> S save(S entity)`. If the SUT **uses the return value** from `save` (especially infrastructure-generated IDs), the mock must be stubbed appropriately; otherwise, an unstubbed call may return `null` or a default value and fail elsewhere.

Illustrative example on an **interface returning a record**, not Spring Data's full signature:

```java
interface ReturningOrderStore {
    StoredOrder save(StoredOrder order);
}

// In a test where ReturningOrderStore returningStore is a mock:
when(returningStore.save(any(StoredOrder.class)))
        .thenAnswer(invocation -> invocation.getArgument(0));
```

This only models "the repository returns the exact argument it received." **Do not use echo-back responses to simulate IDs/timestamps/fields that a real database generates itself**; stub according to the repository's concrete contract or verify via integration tests. If the SUT only cares about the object **passed** into `save`, `verify(...captor.capture())` suffices without needing `thenAnswer` just to record the argument.

### Capturing does not prove persistence or transactions

`verify(store).save(captor.capture())` states that a call happened with the captured data. It **does not guarantee**:

- SQL `INSERT`/`UPDATE` executed or how many rows were affected.
- Database constraints/indexes were respected.
- The entity was cascaded, flushed, refreshed, or assigned an ID by the ORM as expected.
- The transaction committed and did not roll back after the SUT returned.
- Events were successfully sent via a broker or processed by consumers.

When the goal shifts from **the argument the SUT asked to save** to **actually committed state**, move to repository/integration tests, transaction tests, or appropriate contract tests.

## 11. Testing Failure Branches: When Must Nothing Be Saved?

Sometimes **not saving** is a more important business requirement than inspecting fields inside a save call.

### Invalid data

If input is invalid, the service stops before all collaborators:

```java
assertThrows(IllegalArgumentException.class,
        () -> sut.place(new PlaceOrderCommand(
                "", 0, 0L, null)));
verifyNoInteractions(inventory, ids, store, events);
```

Do not stub inventory or IDs in this branch: they **must not be called**. Configuring extra stubs with `MockitoExtension` in strict stubbing mode can raise `UnnecessaryStubbingException`.

### Out of stock

```java
when(inventory.inStock("SKU-BAG", 2)).thenReturn(false);

assertThrows(OutOfStockException.class,
        () -> sut.place(new PlaceOrderCommand(
                "SKU-BAG", 2, 150_000L, CustomerTier.GOLD)));

verify(inventory).inStock("SKU-BAG", 2);
verifyNoInteractions(ids, store, events);
```

This test confirms **no ID is generated, no order is saved, and no event is published** once out-of-stock is detected. There is no `save` argument to capture here; do not attempt to call `captor.getValue()`.

### Save throws an exception

```java
doThrow(new IllegalStateException("Storage unavailable"))
        .when(store).save(any(StoredOrder.class));

// After stubbing inventory/ids and calling SUT inside assertThrows:
verify(store).save(any(StoredOrder.class));
verifyNoInteractions(events);
```

This is an excerpt from `failureDuringSaveMustBlockPublishing` in the full test class. `OrderStore.save` is `void`, so `doThrow(...).when(store).save(...)` is the proper syntax. Data may have been **requested to be saved**, yet the publisher is not called if the repository fails synchronously.

**Do not over-conclude:** in a transactional application, errors can occur at flush/commit after `save` returns. This test does not model every commit and event-publishing hazard, so it does not replace a transactional outbox or integration tests.

## 12. Just Enough Verification So Tests Are Not Brittle

Some checks **are genuinely meaningful**:

- GOLD orders are saved with the **exact** discount, shipping fee, and total.
- New orders have status **PENDING_PAYMENT**, not a paid status.
- Order ID, ID source, timestamp, and order items are passed accurately to the repository.
- Out-of-stock or invalid input is **never saved**.
- If the repository throws an error, **no `OrderCreated` is published** in the synchronous flow under test.

But the following checks easily become a burden:

- `verifyNoMoreInteractions(...)` on every mock simply to look "clean."
- Counting calls to every internal fee helper, mapper, getter, or builder.
- Checking specific entity constructor calls when the product still saves the right data per contract.
- Enforcing `inventory → ids → save` ordering when that ordering carries no business meaning.
- Capturing the whole object and asserting every technical audit field unnecessarily.

### When should `InOrder` be used?

If the business requires **saving successfully before publishing the event**, you can verify order across those two collaborators:

```java
import org.mockito.InOrder;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.inOrder;

// After a successful order placement has called save and publish:
InOrder order = inOrder(store, events);
order.verify(store).save(any(StoredOrder.class));
order.verify(events).publish(
        new OrderCreated("ORD-101", 285_000L));
```

`InOrder` only makes sense when interaction order is a requirement. If you only need to prove "when save fails, do not publish the event," a failure-branch test with `verifyNoInteractions(events)` usually expresses the intent more directly.

### Do not verify internal results in place of observable consequences

If a test only runs `verify(priceCalculator).compute(...)` without checking the actual data passed to `save`, the SUT might call the right calculator yet **save the wrong total**. The goal of this lesson is to anchor tests on observable consequences: **what record the repository was asked to save**.

## 13. When to Use a Fake Instead of Mock + Captor?

For tests needing to observe multiple records or stateful behavior, a small **in-memory fake** can be clearer than multiple captors and resetting mock history.

For example:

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

Then the test can inject a real `InMemoryOrderStore` into `PlaceOrderService`, execute several actions, and inspect `savedOrders()`. With `StoredOrder` in this lesson being an immutable value, this is predictable.

**Trade-off:** a fake does not reproduce all real DB behavior: constraints, locks, transactions, flushes, generated IDs, or isolation. It is appropriate for observing business logic across a boundary, not for proving the persistence engine.

Choosing by goal:

| Goal | Suitable approach |
| --- | --- |
| One `save` call with multiple fields to inspect | Mockito mock + `ArgumentCaptor`. |
| One exact expected record known upfront | Mockito mock + `verify(save(expected))`. |
| A simple stateful sequence of saves | Transparent in-memory fake. |
| Blocking a single operation or simulating I/O errors | Mockito stubbing/`doThrow`. |
| Proving real committed data | Database integration test. |

**Do not confuse mock, stub, fake, and spy:** the same Mockito mock can both stub `inStock` and record `save`; a fake is a simplified working implementation; a spy can invoke real methods of an object, so **never spy on a real I/O repository** just to capture saved arguments.

## 14. Common Mistakes and How to Fix Them

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Test only runs `verify(store).save(any())` and misses pricing bugs | Only confirms call occurred, not content | Capture and assert subtotal, discount, shipping, total. |
| Calling `getValue()` before `verify(...capture())` | Captor has not received data yet | Run SUT, verify, then read. |
| `verify(store)` fails because of two saves | Default `verify` expects one matching call | Specify count per contract; use `times(n)`/`getAllValues()` when appropriate. |
| Test only uses `getValue()` after multiple saves | Only sees the last argument | Use `getAllValues()` to inspect all. |
| Captor on mutable entity sees different data than at save time | Captor holds a reference, not a snapshot | Pass immutable DTOs or copy at call time. |
| Test expects DB-assigned ID but mock returns `null` | Repository mock does not run DB logic | Stub intentionally or use an integration test. |
| Test uses `when(store.save(...))` on `void save` | Java `void` is not a value-returning expression | Use `doThrow`/`doAnswer` if needed; no stubbing needed just to verify. |
| Test uses system clock directly | Non-deterministic data | Inject `Clock.fixed` in tests. |
| Test asserts every unnecessary audit field | Over-coupled to implementation | Check only fields belonging to the business contract. |
| Test captures at repository level and concludes DB committed | Confuses mock interaction with real persistence | Add integration/transaction tests. |
| Test calls `verifyNoInteractions(store)` after `clearInvocations(store)` | Cleared interaction history | Do not clear before asserting save is forbidden. |

### Another trap: the test computes expected using the formula under test

```java
// Weak if both expected and SUT copy the same buggy formula:
long expectedDiscount = subtotal / 10;
assertEquals(expectedDiscount, saved.discountVnd());
```

Do not derive expected values from the same SUT helper and compare two outputs. An **independent business data table** (e.g., GOLD 300,000 → discount 30,000 → shipping 15,000 → total 285,000) helps tests catch boundary-condition or rule-ordering bugs.

## 15. Checklist for Testing Saved Objects

Before finishing a data-saving unit test, ask:

1. **Who is the SUT?** Is the real `PlaceOrderService` running, or was the service accidentally mocked?
2. **Who created the saved object?** Does the test observe the actual record the SUT passed to the repository?
3. **Are independent business outcomes defined?** Are there concrete numbers for subtotal, discount, shipping, and total?
4. **Are mock boundaries in the right place?** Inventory/ID/repository/events are collaborators; `StoredOrder` should be a real value.
5. **Is the captor placed inside `verify`?** `verify(store).save(captor.capture())`, then `getValue()`.
6. **Does save count match the contract?** Once, multiple times, or forbidden on failure?
7. **Which fields are worth asserting?** Source data, monetary fields, status, ID, timestamp; no need for every audit detail.
8. **Are time and IDs controlled?** Use `Clock.fixed` and stub `OrderIdSource` to avoid flaky tests.
9. **Is data mutable?** Could the captor accidentally see state after the object was mutated?
10. **Does the test distinguish a `save` call from a real commit?** When persistence guarantees matter, add integration tests.
11. **Are there too many internal verifications?** Remove assertions that do not protect the contract.
12. **Are failure branches tested?** Invalid input, out of stock, save failure, and not publishing events when save did not succeed.

## 16. Self-Check Exercises

**Exercise 1.** After the SUT calls `store.save(new StoredOrder(...))`, write the Mockito snippet to capture the passed object and check its status.

**Hint:**

```java
ArgumentCaptor<StoredOrder> captor =
        ArgumentCaptor.forClass(StoredOrder.class);
verify(store).save(captor.capture());
assertEquals(
        OrderStatus.PENDING_PAYMENT,
        captor.getValue().status());
```

**Exercise 2.** For a GOLD customer buying 2 items at 150,000 VND each, with shipping fee decided **after discount**, which fields must be saved under the lesson's rules?

**Answer:** `subtotalVnd = 300_000L`, `discountVnd = 30_000L`, post-discount amount `270_000L`, `shippingFeeVnd = 15_000L`, and `totalVnd = 285_000L`. Initial status is `PENDING_PAYMENT`.

**Exercise 3.** Why is `verify(store).save(any(StoredOrder.class))` insufficient to prove discount calculation is right?

**Answer:** It only confirms an object of the right type was passed. Internal data could be wrong. Compare against an expected record or capture and assert the necessary fields.

**Exercise 4.** A scenario calls `save` three times. How do `captor.getValue()` and `captor.getAllValues()` differ?

**Answer:** After verifying/capturing three matching calls, `getValue()` retrieves the last argument; `getAllValues()` gives a list of all three arguments in capture order.

**Exercise 5.** The SUT calls `save(entity)` and then mutates the mutable entity. Does a captor read at the end of the test guarantee the state at save time?

**Answer:** No. The captor holds a reference. Use an immutable DTO or a snapshot copied right when the repository/fake receives the call.

**Exercise 6.** Invalid input is rejected by the SUT before checking inventory. What should be asserted on the mocks?

**Answer:** `assertThrows(IllegalArgumentException.class, ...)` and `verifyNoInteractions(inventory, ids, store, events)`, with no captor needed because no `save` argument should exist.

**Exercise 7.** The repository mock was verified to have `save` called. Does that prove the record committed to PostgreSQL?

**Answer:** No. An integration test connected to an appropriate DB is required to verify actual stored state and transaction/commit behavior.

**Exercise 8.** If a record already has value-based `equals` and all fields are known upfront, is using a captor mandatory?

**Answer:** No. `verify(store).save(new StoredOrder(...))` can be cleaner. Use a captor when you need to assert individual fields or relationships separately.

**Exercise 9.** When `save` throws an exception, why should the test check `verifyNoInteractions(events)`?

**Answer:** Because the example contract requires publishing events only after `save` completes normally. This verifies a blocked side effect, not pointless helper counting.

**Exercise 10.** A test verifies the right total amount yet omits checking `OrderStatus`. What bug could slip through?

**Answer:** An unpaid order could accidentally be saved with status `PAID`. Correct financial values do not guarantee correct business status.

## Remember

**To inspect data the SUT requests to save, place `ArgumentCaptor` directly on the repository call:** `verify(store).save(captor.capture())`, then use `getValue()` or `getAllValues()` to assert **critical business fields**. Combine input values, independent expected figures, status, ID, and deterministic time; test **not saving** on failure branches. Captors observe **mock invocations**, not real DB transactions/commits, and do not snapshot mutable objects. Choose record equality, `argThat`, captor, fake, or integration tests according to your goal to keep Mockito unit tests clear, accurate, and resilient to refactoring.
