# Building an Order Service Unit Test Suite Starting from the Happy Path

An integrated Mockito practice exercise should not begin by calling `mock(...)` on everything and writing dozens of `verify(...)` statements. We need to choose an **observable business behavior**, build a **passing** test strong enough to protect that behavior, and then incrementally add the failure branches that users and the system actually care about.

In this lesson, we build a unit test suite for **`OrderService` — a Java ordering service**. The service validates input, looks up products, checks inventory, calculates the total amount, requests payment, persists the order, and publishes a confirmation. Outbound ports are isolated with Mockito; **the service itself is the real object** invoked by JUnit. Starting from `CONFIRMED`, the test suite expands to missing products, out-of-stock items, declined payments, invalid prices, integer overflow, payment failures, persistence failures, and notification failures.

This lesson belongs to the **Integrated Practice** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module: practicing test doubles and Mockito to isolate dependencies in Java unit tests, including stubbing, argument matchers, `verify`, `ArgumentCaptor`, and choosing mock, stub, fake, or spy for the right goal; importantly, **testing interactions just enough without locking onto implementation details that change easily during refactoring**.

**Illustrative environment:** Java 17, JUnit Jupiter (JUnit 5), Mockito Core, and `mockito-junit-jupiter`. There is no need to start Spring, a database, an HTTP server, or a real payment service for the `OrderService` *unit test* suite.

## 1. Learning Outcomes and Step-by-Step Practice Approach

After this lesson, you should be able to:

1. Draw the SUT–dependency boundary so you **do not mock the service itself** under test.
2. Define a **successful order placement** scenario covering both **return value** and **important side effects**.
3. Construct the real SUT via constructor injection and configure mocks per scenario.
4. Use `when(...).thenReturn(...)` for methods returning data, `thenThrow(...)`/`doThrow(...)` to simulate failures, and `verify(...)`/`verifyNoInteractions(...)` for meaningful interactions.
5. Use `ArgumentCaptor` when you need to inspect arguments constructed by the service; know when `record.equals` is sufficient.
6. Add failure branches **without duplicating massive fixtures or overusing `lenient()`**.
7. Read Mockito failure messages and fix the root cause.
8. Distinguish what the unit test suite proves from what requires separate integration/contract tests.

Lesson roadmap:

~~~mermaid
flowchart TD
    A["Choose the happy-path contract"] --> B["Design OrderService + ports"]
    B --> C["First test: CONFIRMED"]
    C --> D["Assert result + verify save/event"]
    D --> E["Extract minimal shared fixture"]
    E --> F["Add validation / not found / out of stock"]
    F --> G["Add declined / exception / overflow"]
    G --> H["Captor, matcher, interaction order<br/>only when the contract requires it"]
    H --> I["Review coverage, mutation, CI<br/>and integration boundaries"]
~~~

**The expected outcome** is not "every mock is called once." It is: every valid request reaches the right status, the total amount is accurate, forbidden actions do not occur, and on success the critical side effects are requested with **the right data**.

## 2. Analyzing Order Placement Requirements Before Writing Tests

An order placement request contains:

| Field | Example | Rule in this lesson |
| --- | --- | --- |
| `orderId` | `ORD-17` | Not `null`, not empty/blank. |
| `customerId` | `CUS-5` | Not `null`, not empty/blank. |
| `sku` | `" sku-7 "` | Trimmed, uppercased using `Locale.ROOT`; valid normalized SKU. |
| `quantity` | `2` | Must be greater than 0. |

Business flow:

1. Validate the request **before calling any external port**.
2. Normalize the SKU and look up product details in `ProductCatalog`.
3. Product not found → `PRODUCT_NOT_FOUND`, do not check inventory, do not charge, do not save/publish.
4. Insufficient stock → `OUT_OF_STOCK`, do not charge, do not save/publish.
5. Invalid product price → fail before charging payment.
6. Compute the total using `Math.multiplyExact` to avoid silent `long` overflow.
7. Payment declined → `PAYMENT_DECLINED`, do not save/publish.
8. Payment approved → save the order with the right total, publish a confirmation event, then return `CONFIRMED`.
9. Infrastructure errors (payment, order storage, or event publishing) **must never silently turn into success**.

### Happy-Path Example Used Throughout

Input:

~~~text
orderId     = ORD-17
customerId  = CUS-5
sku         = " sku-7 "
quantity    = 2
catalog     = Product("SKU-7", 1_250 minor units)
inventory   = true
payment     = approved
~~~

Expectation:

~~~text
Normalized SKU          = SKU-7
Total amount            = 1_250 × 2 = 2_500 minor units
Result                  = PlacementStatus.CONFIRMED
OrderStore.save(...)    = 1 save request with normalized data
OrderEvents.confirmed   = 1 event for ORD-17 / CUS-5
~~~

`minor units` are the smallest currency unit defined by the system. Using `long` keeps the exercise focused on mocking and exact multiplication; the lesson assumes no specific currency and avoids `double` for monetary amounts.

## 3. Choosing the Real SUT and Defining Test Doubles at Each Boundary

Architecture diagram:

~~~mermaid
flowchart LR
    T["OrderServiceTest<br/>JUnit Jupiter"] --> S["OrderService<br/>Real SUT"]
    S --> C["ProductCatalog<br/>mock"]
    S --> I["InventoryGateway<br/>mock"]
    S --> P["PaymentGateway<br/>mock"]
    S --> O["OrderStore<br/>mock"]
    S --> E["OrderEvents<br/>mock"]
    C -.-> R1["Catalog DB / API"]
    I -.-> R2["Inventory API"]
    P -.-> R3["Payment provider"]
    O -.-> R4["Database"]
    E -.-> R5["Broker / email"]
~~~

Test double responsibilities:

| Dependency | Role in unit tests | Tool |
| --- | --- | --- |
| `ProductCatalog` | Supplies product/price or `Optional.empty()`. | Mock stubbed (acting as a **stub**). |
| `InventoryGateway` | Supplies stock availability true/false. | Stubbed mock. |
| `PaymentGateway` | Supplies approved/declined result, or throws an exception. | Stubbed mock; `verify` when amount/idempotency matters. |
| `OrderStore` | Receives the order save request. | Mock for `verify` or `ArgumentCaptor`. |
| `OrderEvents` | Receives the confirmation publish command. | Mock to verify calls or assert no interactions. |
| `OrderService` | Executes validation, branching, total calculation, orchestration. | **Real instance**, never `@Mock`. |

Mockito can create a mock object for an interface and let us configure responses. In test double terminology, **stub** refers to the role of returning canned data, while **mock** emphasizes verifying interactions. We do not need two different frameworks for those two roles.

**Do not confuse this:** `verify(events).confirmed(...)` proves the service **requested** to emit an event through the Java interface. It does not prove the production broker received, persisted, committed, or delivered the event to consumers. That belongs to separate integration or contract tests.

## 4. Java 17 Domain — Data Models and Dependency Ports

For a self-contained exercise, you can place these package-private types in the same `OrderService.java` file (same package as the tests), or split them into separate files per project structure. `record` gives value-based equality without hand-writing `equals/hashCode`.

~~~java
package example.orders;

import java.util.Optional;

record PlaceOrderCommand(
    String orderId,
    String customerId,
    String sku,
    int quantity
) {}

record Product(
    String sku,
    long unitPriceMinorUnits
) {}

record StoredOrder(
    String orderId,
    String customerId,
    String sku,
    int quantity,
    long totalMinorUnits
) {}

enum PlacementStatus {
    CONFIRMED,
    PRODUCT_NOT_FOUND,
    OUT_OF_STOCK,
    PAYMENT_DECLINED
}

record PlacementResult(
    String orderId,
    PlacementStatus status,
    long totalMinorUnits
) {}

interface ProductCatalog {
    Optional<Product> find(String normalizedSku);
}

interface InventoryGateway {
    boolean hasAvailable(String sku, int quantity);
}

interface PaymentGateway {
    boolean charge(String orderId, long totalMinorUnits);
}

interface OrderStore {
    void save(StoredOrder order);
}

interface OrderEvents {
    void confirmed(String orderId, String customerId);
}

final class PaymentUnavailableException extends RuntimeException {
    PaymentUnavailableException(String message) {
        super(message);
    }
}

final class StorageUnavailableException extends RuntimeException {
    StorageUnavailableException(String message) {
        super(message);
    }
}

final class EventDeliveryException extends RuntimeException {
    EventDeliveryException(String message) {
        super(message);
    }
}
~~~

**Observation:** `OrderStore.save(...)` and `OrderEvents.confirmed(...)` return `void`, whereas `PaymentGateway.charge(...)` returns `boolean`. They require **different stubbing syntax when simulating errors**: `when(...).thenThrow(...)` for methods with a return value; `doThrow(...).when(mock).voidMethod(...)` for `void` methods.

In Java 17, multiple package-private records or interfaces can coexist in one source file. In real applications, organize packages and public APIs according to module requirements; this is simply a minimal layout for the exercise.

## 5. Production SUT: `OrderService` with Clear Branches

The illustrative implementation uses constructor injection to separate I/O. Place it in the same `example.orders` package. If you **combine the code blocks from Sections 4 and 5 into a single `OrderService.java` file**, write `package example.orders;` only once and **group `import java.util.Locale;`, `import java.util.Objects;`, and `import java.util.Optional;` before any `record`/`interface`/`class` declarations**. If you place `OrderService` in its own file, add `package example.orders;` at the top followed by the `import` statements as shown. Never place `import` statements between Java type declarations.

~~~java
import java.util.Locale;
import java.util.Objects;
import java.util.Optional;

public final class OrderService {
    private final ProductCatalog catalog;
    private final InventoryGateway inventory;
    private final PaymentGateway payments;
    private final OrderStore orders;
    private final OrderEvents events;

    public OrderService(
            ProductCatalog catalog,
            InventoryGateway inventory,
            PaymentGateway payments,
            OrderStore orders,
            OrderEvents events) {
        this.catalog = Objects.requireNonNull(catalog);
        this.inventory = Objects.requireNonNull(inventory);
        this.payments = Objects.requireNonNull(payments);
        this.orders = Objects.requireNonNull(orders);
        this.events = Objects.requireNonNull(events);
    }

    public PlacementResult place(PlaceOrderCommand command) {
        Objects.requireNonNull(command, "command");

        if (command.orderId() == null
                || command.orderId().isBlank()
                || command.customerId() == null
                || command.customerId().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Dữ liệu đơn hàng không hợp lệ"
            );
        }

        String sku = command.sku()
            .trim()
            .toUpperCase(Locale.ROOT);
        if (!sku.matches("[A-Z0-9-]{2,24}")) {
            throw new IllegalArgumentException("SKU không hợp lệ");
        }

        Optional<Product> found = catalog.find(sku);

        if (found.isEmpty()) {
            return new PlacementResult(
                command.orderId(),
                PlacementStatus.PRODUCT_NOT_FOUND,
                0L
            );
        }

        if (!inventory.hasAvailable(sku, command.quantity())) {
            return new PlacementResult(
                command.orderId(),
                PlacementStatus.OUT_OF_STOCK,
                0L
            );
        }

        long unitPrice = found.get().unitPriceMinorUnits();
        if (unitPrice <= 0) {
            throw new IllegalStateException(
                "Đơn giá phải lớn hơn 0"
            );
        }

        long total = Math.multiplyExact(
            unitPrice, command.quantity()
        );

        if (!payments.charge(command.orderId(), total)) {
            return new PlacementResult(
                command.orderId(),
                PlacementStatus.PAYMENT_DECLINED,
                0L
            );
        }

        orders.save(new StoredOrder(
            command.orderId(),
            command.customerId(),
            sku,
            command.quantity(),
            total
        ));

        events.confirmed(
            command.orderId(), command.customerId()
        );

        return new PlacementResult(
            command.orderId(),
            PlacementStatus.CONFIRMED,
            total
        );
    }
}
~~~

`OrderService` holds business rules and knows nothing about URLs, SQL, HTTP DTOs, transaction managers, or message formats. Its dependencies can be tested separately via integration/contract tests.

**Intentional limitation of the example:** this is a synchronous flow for practicing Mockito, with no inventory reservation, idempotency key, outbox, or distributed transaction coordinating payment–database–broker. In production, those concerns are critical; the sample service's unit tests **do not solve them** and must not promise "exactly once" guarantees for payment. Section 18 discusses how to extend this once the foundational test suite is stable.

## 6. Starting Right with One Happy-Path Scenario

We write the happy-path test **before expanding to failures**. A good test clearly states all three parts:

- **Given:** product exists, stock is sufficient, payment is approved.
- **When:** call `service.place(...)` on the **real `OrderService`**.
- **Then:** receive `CONFIRMED` with the exact total; request order persistence and confirmation emission with accurate data.

A complete JUnit Jupiter class for the first test:

~~~java
package example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderServiceHappyPathTest {
    @Mock ProductCatalog catalog;
    @Mock InventoryGateway inventory;
    @Mock PaymentGateway payments;
    @Mock OrderStore orders;
    @Mock OrderEvents events;

    private OrderService service;

    @BeforeEach
    void setUp() {
        service = new OrderService(
            catalog, inventory, payments, orders, events
        );
    }

    @Test
    void duHangThanhToanThanhCongThiLuuVaPhatXacNhan() {
        // GIVEN: each stub serves the exact happy-path branch.
        when(catalog.find("SKU-7"))
            .thenReturn(Optional.of(
                new Product("SKU-7", 1_250L)
            ));
        when(inventory.hasAvailable("SKU-7", 2))
            .thenReturn(true);
        when(payments.charge("ORD-17", 2_500L))
            .thenReturn(true);

        PlaceOrderCommand request = new PlaceOrderCommand(
            "ORD-17", "CUS-5", " sku-7 ", 2
        );

        // WHEN: run the real production code of OrderService.
        PlacementResult result = service.place(request);

        // THEN: assert status + business calculation.
        assertEquals(
            new PlacementResult(
                "ORD-17",
                PlacementStatus.CONFIRMED,
                2_500L
            ),
            result
        );

        // THEN: expected side effects occur with exact data.
        verify(orders).save(new StoredOrder(
            "ORD-17", "CUS-5", "SKU-7", 2, 2_500L
        ));
        verify(events).confirmed("ORD-17", "CUS-5");
    }
}
~~~

This test needs no Spring context, HTTP client, database, or broker. `@Mock` creates the fake collaborators; `new OrderService(...)` constructs the **real SUT**. When `service.place(...)` runs, every branch in Section 5 can execute based on the mock outputs.

### Why Does This Test Catch Bugs?

| If the SUT is broken as follows | Evidence that turns the test red |
| --- | --- |
| Does not trim/uppercase SKU | Stub `find("SKU-7")` does not match and the happy path is not satisfied. |
| Uses price `1_250` instead of multiplying by quantity | Returned total `2_500` or saved data is wrong. |
| Charges an amount other than `2_500` | Specific stubbing of `charge("ORD-17", 2_500L)` mismatches; result differs or strict stubbing catches it. |
| Forgets to call `orders.save(...)` | `verify(orders).save(...)` fails. |
| Sends confirmation to the wrong customer | `verify(events).confirmed("ORD-17", "CUS-5")` fails. |
| Skips emitting the event | `verify(events)...` fails. |

Note: the test only proves **Java calls to the ports**. It does not prove the payment provider returned a real response, the DB committed, or the broker received the message. A good test also knows **the scope of what it does not prove**.

## 7. Reading the Happy-Path Test Through Arrange–Act–Assert

A common mistake when reading tests is seeing many Mockito statements and assuming all of them are verifications. In reality:

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as Real OrderService
    participant C as ProductCatalog mock
    participant I as Inventory mock
    participant P as Payment mock
    participant O as OrderStore mock
    participant E as OrderEvents mock
    T->>T: Arrange: stub catalog/inventory/payment
    T->>S: place(request)
    S->>C: find(SKU-7)
    C-->>S: Product(1250)
    S->>I: hasAvailable(SKU-7, 2)
    I-->>S: true
    S->>P: charge(ORD-17, 2500)
    P-->>S: true
    S->>O: save(StoredOrder)
    S->>E: confirmed(ORD-17, CUS-5)
    S-->>T: PlacementResult(CONFIRMED, 2500)
    T->>T: Assert result
    T->>O: verify(save(expected))
    T->>E: verify(confirmed(expected))
~~~

- **Arrange:** `when(...).thenReturn(...)` specifies how ports respond.
- **Act:** `service.place(request)` invokes the real logic under test.
- **Assert:** `assertEquals(...)` checks the output observable by the caller.
- **Verify:** `verify(...)` checks critical side effects requested by the service across dependencies.

Mockito `when(...)` **does not mean the SUT actually called that method**. Never write a test that just calls `catalog.find("SKU-7")` directly and asserts the product the test itself stubbed: that only checks that the mock returns what was configured.

### Should We Also Verify Catalog, Inventory, and Payment?

Not necessarily. The SUT must interact with ports to gather data; if you already use specific stubbing, assert the output, and verify final side effects, a test can be strong enough **without locking down every internal step**.

For payment, `charge` is a costly and risky side effect. If the contract requires charging **exactly once** per request within synchronous execution, you can add:

~~~java
// Add at the end of the happy-path test if this invariant must be protected:
verify(payments).charge("ORD-17", 2_500L);
~~~

`verify(...)` defaults to expecting one matching invocation. However, this still only observes a **mock invocation**, and does not prove idempotency when requests are retried by external systems.

## 8. From One Test to a Suite: Building a Matrix Before Writing More

After the happy path, list branches in **processing order**. Each branch defines the stubbing required and which side effects must never happen:

| Scenario | Required stub | Result/exception | Must not do |
| --- | --- | --- | --- |
| Quantity `0` | **No stubs** | `IllegalArgumentException` | Do not call any port. |
| Whitespace-only SKU | **No stubs** | `IllegalArgumentException` | Do not call any port. |
| Catalog cannot find SKU | Catalog returns `Optional.empty()` | `PRODUCT_NOT_FOUND` | Do not check stock, charge, save, or emit event. |
| Insufficient stock | Catalog has product; inventory `false` | `OUT_OF_STOCK` | Do not charge, save, or emit event. |
| Price `0` or negative | Catalog has bad price; inventory `true` | `IllegalStateException` | Do not charge, save, or emit event. |
| Total amount overflow | Catalog has `Long.MAX_VALUE`; inventory `true` | `ArithmeticException` | Do not charge, save, or emit event. |
| Payment declined | Catalog has price; inventory `true`; payment `false` | `PAYMENT_DECLINED` | Do not save or emit event. |
| Payment exception | Valid catalog, inventory; payment throws | Error propagates | Do not save or emit event. |
| Save exception | Prior ports succeed; save throws | Error propagates | Do not emit event. |
| Event exception | Prior ports succeed; event throws | Error propagates | **Must not conclude save did not occur.** |
| Success | Catalog, inventory, payment all valid | `CONFIRMED`, right total | Save and emit event with right data. |

The table helps avoid two problems: **missing meaningful branches** and **scattering unrelated stubbing**. Not every test needs to set up product, stock, and payment.

### Prioritizing by Risk

Start with success to establish the contract and SUT wiring. Next, typically write validation, out of stock, and payment declined because they protect the rule **do not trigger external side effects without authorization**. Infrastructure failures, overflow, and deeper payload inspections are added once the foundation is in place.

If the domain requires refunds, stock reservation holds, or retries after timeout, add **that exact contract** in the next phase instead of extrapolating it from this simple synchronous example.

## 9. Fixture Design: Share Wiring, Not All Stubbing

An easy anti-pattern after the first passing test:

~~~java
@BeforeEach
void setUp() {
    service = new OrderService(
        catalog, inventory, payments, orders, events
    );

    // ANTI-PATTERN if set for every test:
    when(catalog.find("SKU-7"))
        .thenReturn(Optional.of(new Product("SKU-7", 1_250L)));
    when(inventory.hasAvailable("SKU-7", 2))
        .thenReturn(true);
    when(payments.charge("ORD-17", 2_500L))
        .thenReturn(true);
}
~~~

Invalid-input tests call zero dependencies. Product-not-found tests never touch inventory or payment. If setup stubs everything unconditionally, Mockito `STRICT_STUBS` can fail with `UnnecessaryStubbingException`.

Solution:

- `@BeforeEach` only constructs the **real SUT** from the test run's mocks.
- A `validOrder()` factory returns a valid request without calling the SUT itself.
- Helpers `givenProduct(price)` and `givenStockAvailable()` configure a single condition each.
- Stubbing `payments.charge(...)` and declined outcomes can live directly inside each test because they are the **decisive conditions**.

Small, domain-named helpers:

~~~java
private PlaceOrderCommand validOrder() {
    return new PlaceOrderCommand(
        "ORD-17", "CUS-5", " sku-7 ", 2
    );
}

private void givenProduct(long unitPrice) {
    when(catalog.find("SKU-7")).thenReturn(
        Optional.of(new Product("SKU-7", unitPrice))
    );
}

private void givenStockAvailable() {
    when(inventory.hasAvailable("SKU-7", 2))
        .thenReturn(true);
}
~~~

These helpers **do not** stub payment, do not invoke `service.place(...)`, and do not assert. Therefore each test can describe its own scenario cleanly.

## 10. Complete Test Suite — JUnit Jupiter and Mockito

Here is the test class expanded from the happy path. You may keep `OrderServiceHappyPathTest` as an initial learning step, but in a real project you should **merge or replace it with the complete suite below** to avoid unnecessary happy-path duplication.

Place at `src/test/java/example/orders/OrderServiceTest.java`, in the same package as production code:

~~~java
package example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderServiceTest {
    @Mock ProductCatalog catalog;
    @Mock InventoryGateway inventory;
    @Mock PaymentGateway payments;
    @Mock OrderStore orders;
    @Mock OrderEvents events;

    private OrderService service;

    @BeforeEach
    void setUp() {
        service = new OrderService(
            catalog, inventory, payments, orders, events
        );
    }

    private PlaceOrderCommand validOrder() {
        return new PlaceOrderCommand(
            "ORD-17", "CUS-5", " sku-7 ", 2
        );
    }

    private StoredOrder expectedSavedOrder() {
        return new StoredOrder(
            "ORD-17", "CUS-5", "SKU-7", 2, 2_500L
        );
    }

    private void givenProduct(long unitPrice) {
        when(catalog.find("SKU-7"))
            .thenReturn(Optional.of(
                new Product("SKU-7", unitPrice)
            ));
    }

    private void givenStockAvailable() {
        when(inventory.hasAvailable("SKU-7", 2))
            .thenReturn(true);
    }

    @Test
    void thanhCongThiTraConfirmedVaGhiNhanTacDong() {
        givenProduct(1_250L);
        givenStockAvailable();
        when(payments.charge("ORD-17", 2_500L))
            .thenReturn(true);

        PlacementResult actual = service.place(validOrder());

        assertEquals(
            new PlacementResult(
                "ORD-17", PlacementStatus.CONFIRMED, 2_500L
            ),
            actual
        );
        verify(orders).save(expectedSavedOrder());
        verify(events).confirmed("ORD-17", "CUS-5");
    }

    @Test
    void soLuongKhongHopLeThiDungTruocMoiCong() {
        PlaceOrderCommand invalid = new PlaceOrderCommand(
            "ORD-17", "CUS-5", "SKU-7", 0
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> service.place(invalid)
        );

        verifyNoInteractions(
            catalog, inventory, payments, orders, events
        );
    }

    @Test
    void skuKhongHopLeThiDungTruocMoiCong() {
        PlaceOrderCommand invalid = new PlaceOrderCommand(
            "ORD-17", "CUS-5", "  ", 2
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> service.place(invalid)
        );

        verifyNoInteractions(
            catalog, inventory, payments, orders, events
        );
    }

    @Test
    void khongCoSanPhamThiKhongHoiTonKhoHayThanhToan() {
        when(catalog.find("SKU-7"))
            .thenReturn(Optional.empty());

        PlacementResult actual = service.place(validOrder());

        assertEquals(
            new PlacementResult(
                "ORD-17", PlacementStatus.PRODUCT_NOT_FOUND, 0L
            ),
            actual
        );
        verifyNoInteractions(inventory, payments, orders, events);
    }

    @Test
    void hetHangThiKhongThanhToanLuuHayPhatEvent() {
        givenProduct(1_250L);
        when(inventory.hasAvailable("SKU-7", 2))
            .thenReturn(false);

        PlacementResult actual = service.place(validOrder());

        assertEquals(
            new PlacementResult(
                "ORD-17", PlacementStatus.OUT_OF_STOCK, 0L
            ),
            actual
        );
        verifyNoInteractions(payments, orders, events);
    }

    @Test
    void giaKhongHopLeThiDungTruocThanhToan() {
        givenProduct(-1L);
        givenStockAvailable();

        assertThrows(
            IllegalStateException.class,
            () -> service.place(validOrder())
        );

        verifyNoInteractions(payments, orders, events);
    }

    @Test
    void tranSoTienThiKhongThanhToan() {
        givenProduct(Long.MAX_VALUE);
        givenStockAvailable();

        assertThrows(
            ArithmeticException.class,
            () -> service.place(validOrder())
        );

        verifyNoInteractions(payments, orders, events);
    }

    @Test
    void thanhToanTuChoiThiKhongLuuHayPhatEvent() {
        givenProduct(1_250L);
        givenStockAvailable();
        when(payments.charge("ORD-17", 2_500L))
            .thenReturn(false);

        PlacementResult actual = service.place(validOrder());

        assertEquals(
            new PlacementResult(
                "ORD-17", PlacementStatus.PAYMENT_DECLINED, 0L
            ),
            actual
        );
        verifyNoInteractions(orders, events);
    }

    @Test
    void congThanhToanNemLoiThiKhongLuuHayPhatEvent() {
        givenProduct(1_250L);
        givenStockAvailable();

        when(payments.charge("ORD-17", 2_500L))
            .thenThrow(
                new PaymentUnavailableException("Gateway down")
            );

        PaymentUnavailableException thrown = assertThrows(
            PaymentUnavailableException.class,
            () -> service.place(validOrder())
        );

        assertEquals("Gateway down", thrown.getMessage());
        verifyNoInteractions(orders, events);
    }

    @Test
    void luuDonNemLoiThiKhongPhatEvent() {
        givenProduct(1_250L);
        givenStockAvailable();
        when(payments.charge("ORD-17", 2_500L))
            .thenReturn(true);

        doThrow(new StorageUnavailableException("DB down"))
            .when(orders)
            .save(expectedSavedOrder());

        StorageUnavailableException thrown = assertThrows(
            StorageUnavailableException.class,
            () -> service.place(validOrder())
        );

        assertEquals("DB down", thrown.getMessage());
        verifyNoInteractions(events);
    }

    @Test
    void phatEventNemLoiThiKhongTraThanhCong() {
        givenProduct(1_250L);
        givenStockAvailable();
        when(payments.charge("ORD-17", 2_500L))
            .thenReturn(true);

        doThrow(
            new EventDeliveryException("Broker down")
        ).when(events).confirmed("ORD-17", "CUS-5");

        EventDeliveryException thrown = assertThrows(
            EventDeliveryException.class,
            () -> service.place(validOrder())
        );

        assertEquals("Broker down", thrown.getMessage());

        // Save was already invoked before event emission failed.
        verify(orders).save(expectedSavedOrder());
    }
}
~~~

### Key Takeaways in the Suite

- There is no `@Mock OrderService`; every test runs the **real** `service.place(...)`.
- The `given...` helpers are called only when the branch uses that dependency.
- Validation failure tests set up **zero stubs**, yet still verify no ports were called.
- `verifyNoInteractions(...)` on a subset of dependencies does not mean the SUT did not run; it proves **those ports were untouched** in that scenario.
- `doThrow(...)` is used for `OrderStore.save(...)` and `OrderEvents.confirmed(...)` because both are `void` methods.
- Because `StoredOrder` is a record, `verify(orders).save(expectedSavedOrder())` uses value-based equality. There is no need to use `ArgumentCaptor` in every test.
- `Math.multiplyExact(Long.MAX_VALUE, 2)` throws `ArithmeticException`, verifying the service does not send a corrupted charge due to overflow.

**Important limitation:** Mockito only confirms the service **requested** to save the order / requested to emit an event. In `phatEventNemLoiThiKhongTraThanhCong`, the mock repository received the `save(...)` call. You cannot conclude that a real database committed, rolled back, or remained clean. Do not assume a transaction spans payment–database–broker.

## 11. Why `verifyNoInteractions` Must Target the Right Ports at the Right Time

Suppose we have an out-of-stock test:

~~~java
givenProduct(1_250L);
when(inventory.hasAvailable("SKU-7", 2))
    .thenReturn(false);

PlacementResult result = service.place(validOrder());

assertEquals(PlacementStatus.OUT_OF_STOCK, result.status());
verifyNoInteractions(payments, orders, events);
~~~

Here **catalog and inventory are allowed to be called**. If you write:

~~~java
// Wrong for the out-of-stock branch contract:
verifyNoInteractions(catalog, inventory);
~~~

the test will fail even when the SUT behaves correctly, because the service must look up the product and check inventory to learn that it is out of stock.

Negative verification selection table:

| Branch | Ports **allowed** to be called | Ports **forbidden** from being called |
| --- | --- | --- |
| Invalid input | None | All. |
| Product not found | Catalog | Inventory, payment, store, events. |
| Out of stock | Catalog, inventory | Payment, store, events. |
| Invalid price / overflow | Catalog, inventory | Payment, store, events. |
| Payment declined | Catalog, inventory, payment | Store, events. |
| Save failure | Catalog, inventory, payment, store | Events. |
| Event failure | Catalog, inventory, payment, store, events | Cannot claim "save was not called". |

`verifyNoInteractions(mock)` asserts **zero invocations** on that mock. If another method on the same dependency is permitted to run, use negative verification **for the specific method**:

~~~java
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

// Appropriate only when confirmed is forbidden while other methods on the same mock may be valid:
verify(events, never()).confirmed("ORD-17", "CUS-5");
~~~

When the goal is "never confirm **any** order," `verifyNoInteractions(events)` is usually stronger than `never()` with only `ORD-17`. Sending a confirmation for a wrong order ID is still a bug.

**Timing:** the example here is synchronous, so verifying after `place(...)` returns is appropriate. With async workers, running negative verification right after `submit(...)` only proves "not called *yet at that instant*," not that the forbidden interaction won't happen once the worker finishes.

## 12. `ArgumentCaptor`: When You Want to Inspect Data Created by the SUT

In the suite in Section 10, `StoredOrder` is a record, so:

~~~java
verify(orders).save(new StoredOrder(
    "ORD-17", "CUS-5", "SKU-7", 2, 2_500L
));
~~~

already checks the full payload via `equals`. When an object lacks suitable `equals` or when you want to inspect parts of dynamic data, use `ArgumentCaptor` on a **dependency mock**, after the SUT runs.

Alternative approach for asserting order persistence in the happy-path test:

~~~java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

// After Arrange + Act in the happy-path test:
ArgumentCaptor<StoredOrder> savedCaptor =
    ArgumentCaptor.forClass(StoredOrder.class);

verify(orders).save(savedCaptor.capture());

StoredOrder saved = savedCaptor.getValue();

assertAll(
    () -> assertEquals("ORD-17", saved.orderId()),
    () -> assertEquals("CUS-5", saved.customerId()),
    () -> assertEquals("SKU-7", saved.sku()),
    () -> assertEquals(2, saved.quantity()),
    () -> assertEquals(2_500L, saved.totalMinorUnits())
);
~~~

Do not use a captor to **stub** catalog return values; that is the role of `when(...).thenReturn(...)` or `thenAnswer(...)`. A captor belongs in **verification**, where the SUT has constructed the argument to inspect.

### Cases Where a Captor Loses Its Value

- Capturing a request **passed directly by the test into a mocked SUT**: the test is only observing its own input.
- Capturing the same payload repeatedly just to inflate assertion counts when `record.equals` already suffices.
- Capturing before an async callback has executed.
- Comparing `getAllValues()` in a fixed order when two workers may emit events under varying scheduling and the domain does not require ordering.

Good tests prioritize **business outcomes and critical payloads**, rather than forcing every Mockito feature into use just because the module introduced it.

## 13. Argument Matchers: Making Tests Flexible Without Hiding Bugs

When the price is known and charging the exact amount is part of the contract, concrete stubbing is usually best:

~~~java
when(payments.charge("ORD-17", 2_500L))
    .thenReturn(true);
~~~

If a scenario does not care about the exact order ID but still requires an amount of `2_500L`, you can use a Mockito matcher:

~~~java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;

when(payments.charge(anyString(), eq(2_500L)))
    .thenReturn(true);
~~~

Once you use a matcher for one parameter, you must use a compatible matcher for **all** parameters in that same invocation. Incorrect code:

~~~java
// AVOID: mixing a matcher and a literal in the same invocation:
// when(payments.charge(anyString(), 2_500L)).thenReturn(true);
~~~

Valid form if you need typed matchers:

~~~java
when(payments.charge(eq("ORD-17"), eq(2_500L)))
    .thenReturn(true);
~~~

However, there is no reason to wrap two literals in `eq(...)` in a simple call. Every matcher should express flexibility **permitted by the contract**.

### Overly Broad Matchers Can Cause False Positives

~~~java
import static org.mockito.ArgumentMatchers.anyLong;

// Risky if an accurate amount is a critical requirement:
when(payments.charge(anyString(), anyLong()))
    .thenReturn(true);
~~~

If `OrderService` accidentally miscalculates the total, the payment stub still returns `true`. If the test only asserts status `CONFIRMED` without checking the amount or verifying the saved payload, the bug slips through. On the happy path, keeping the concrete argument `2_500L` usually makes the test stronger and easier to read.

`anyString()`, `eq(...)`, and `anyLong()` are Mockito APIs used in **stubbing/verification**, never real input values for constructing a `PlaceOrderCommand`.

## 14. Exceptions and `void` Methods: Simulating Failures Properly

The test suite in Section 10 illustrates two exception categories:

### Methods With a Return Value: `thenThrow`

`PaymentGateway.charge(...)` returns `boolean`. When the remote call fails, the mock can throw:

~~~java
when(payments.charge("ORD-17", 2_500L))
    .thenThrow(new PaymentUnavailableException("Gateway down"));
~~~

When the SUT calls `charge(...)` during execution, the exception is thrown. In the sample service, there is no `catch`, so the test must call `assertThrows(PaymentUnavailableException.class, ...)` and verify no save/event occurs.

If a production contract requires **returning `RETRY_REQUIRED` instead of propagating the exception**, change the service code and expected result accordingly. Tests should not invent a policy that contradicts the defined implementation.

### `void` Methods: `doThrow`

`OrderStore.save(...)` returns nothing. You cannot write:

~~~java
// DOES NOT COMPILE: void methods cannot produce a return-value expression.
// when(orders.save(order)).thenThrow(error);
~~~

Replace with:

~~~java
doThrow(new StorageUnavailableException("DB down"))
    .when(orders)
    .save(expectedSavedOrder());
~~~

The same syntax applies to `events.confirmed(...)`. When a mock's `void` method needs to do nothing, **you do not need to write `doNothing()`**; a mock's default void behavior already produces no real side effects.

### Save Failure and Event Failure Are Not Equivalent

If `orders.save(...)` throws an exception, the subsequent `events.confirmed(...)` call never runs. But if `events.confirmed(...)` throws an exception, `orders.save(...)` has already been called.

A scenario diagram:

~~~mermaid
flowchart TD
    A["Payment approved"] --> B["OrderStore.save"]
    B -->|Exception| X["Fail: events not called"]
    B -->|Succeeded at mock-call level| C["OrderEvents.confirmed"]
    C -->|Exception| Y["Fail: save was already called"]
    C -->|Completed| Z["CONFIRMED"]
~~~

**Do not conclude** "event failure means the transaction rolled back" from a Mockito test. Transactions/outbox are a separate architectural feature that must be implemented and verified independently.

## 15. When Do We Need `InOrder` and Invocation Count Verification?

`verify(orders).save(expected)` and `verify(events).confirmed(...)` prove both calls occurred, but do not check their order by themselves. If the contract truly requires **requesting order persistence before publishing the event**, you can add a dedicated ordering test:

~~~java
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.when;

import java.util.Optional;
import org.mockito.InOrder;

// After Arrange + Act on the happy path:
InOrder sequence = inOrder(orders, events);

sequence.verify(orders).save(new StoredOrder(
    "ORD-17", "CUS-5", "SKU-7", 2, 2_500L
));
sequence.verify(events).confirmed("ORD-17", "CUS-5");
~~~

This is an **addition to a test that already has stubbing and has called the SUT**, not a standalone method. Only use `InOrder` when ordering is a **meaningful guarantee**, such as avoiding emitting confirmation before requesting persistence. Do not lock down the order of catalog–inventory–payment–logging if reordering them still satisfies business rules.

### Invocation Counts and Idempotency

Mockito's `verify(mock).method(args)` checks for **one matching invocation** by default. For explicit clarity:

~~~java
import static org.mockito.Mockito.times;

verify(payments, times(1))
    .charge("ORD-17", 2_500L);
~~~

is a more explicit way of stating the same single-call expectation. Yet it only proves **within a single test execution, the SUT called the mock once**. It does not prove the payment provider processes once when clients retry, connections drop, or jobs rerun. Protecting those cases requires an idempotency policy, request keys, persisted state, and tests at the right boundary.

Do not add `verifyNoMoreInteractions(...)` to every mock as a default habit. When a refactoring adds a harmless read call, tests can turn red even though the outcome and business side effects are unchanged.

## 16. Fakes Instead of Mocks When Asserting State

Mockito is convenient for verifying `save(...)` calls. However, if many scenarios care about the **list of saved orders**, an in-memory fake can be easier to read.

~~~java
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
~~~

Use a **fresh** fake for each test:

~~~java
InMemoryOrderStore fakeOrders = new InMemoryOrderStore();
OrderService service = new OrderService(
    catalog, inventory, payments, fakeOrders, events
);

// After stubbing the other three ports and calling service.place(validOrder()):
assertEquals(
    List.of(new StoredOrder(
        "ORD-17", "CUS-5", "SKU-7", 2, 2_500L
    )),
    fakeOrders.savedOrders()
);
~~~

Advantage: compares the **final state of the fake**, coupling less to individual invocation details. Limitation: a fake does not execute real SQL, transactions, locks, or database constraints.

A **spy** on a real repository just to avoid building a mock is rarely the right default: spies can execute real I/O, and `when(spy.method())` can invoke the real implementation right during stubbing. Use interface mocks/fakes for unit tests, and reserve real adapters/databases for integration tests.

## 17. Testing Invalid Input with `@ParameterizedTest`

When only the **input data** varies while sharing the same invariant ("invalid input → exception and no port calls"), reduce duplication with JUnit parameterized tests.

Example to add to `OrderServiceTest` with `MockitoExtension`:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

@ParameterizedTest(name = "quantity={0} must be rejected")
@ValueSource(ints = {0, -1, -5})
void soLuongKhongHopLeKhongGoiCongNgoai(int quantity) {
    PlaceOrderCommand invalid = new PlaceOrderCommand(
        "ORD-17", "CUS-5", "SKU-7", quantity
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> service.place(invalid)
    );

    verifyNoInteractions(
        catalog, inventory, payments, orders, events
    );
}
~~~

This test **can replace** the standalone quantity `0` test in the full suite, rather than keeping both just to inflate test counts. Each parameterized invocation runs under JUnit's lifecycle, and `MockitoExtension` creates fresh mocks accordingly.

However, do not cram "out of stock," "negative price," "payment declined," and "save error" into one parameterized test with four booleans and `if/else` branching to pick stubbing and expectations. Those are **four distinct contracts**, so separately named tests are usually clearer and easier to diagnose.

### Using `@MethodSource` When Multiple Fields Are Invalid

For example, blank `orderId`, blank `customerId`, and blank SKU share the same expectation. `@MethodSource` lets you name each case:

~~~java
import static org.junit.jupiter.params.provider.Arguments.arguments;

import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

// Place these methods inside OrderServiceTest:
static Stream<Arguments> invalidCommands() {
    return Stream.of(
        arguments(
            "blank orderId",
            new PlaceOrderCommand(" ", "CUS-5", "SKU-7", 2)
        ),
        arguments(
            "blank customerId",
            new PlaceOrderCommand("ORD-17", " ", "SKU-7", 2)
        ),
        arguments(
            "blank SKU",
            new PlaceOrderCommand("ORD-17", "CUS-5", " ", 2)
        )
    );
}

@ParameterizedTest(name = "{index}: {0}")
@MethodSource("invalidCommands")
void inputSaiKhongDungDependency(
        String scenario, PlaceOrderCommand command) {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.place(command),
        scenario
    );
    verifyNoInteractions(
        catalog, inventory, payments, orders, events
    );
}
~~~

Extract tests like this only when the cases share the same expected behavior. Each case still has a readable name in the test report.

## 18. Test Suite Quality: Strong Enough Yet Resilient to Refactoring

Once the tests are green, check whether they catch **business-meaningful** faulty changes.

| Hypothetical mutation in SUT | Test that will catch it |
| --- | --- |
| Remove quantity validation | Invalid quantity / no-port-calls test. |
| Skip SKU normalization | Happy path stubs `"SKU-7"` and asserts result. |
| Still checks inventory when product is missing | `PRODUCT_NOT_FOUND` test + negative verification. |
| Still charges when out of stock | `OUT_OF_STOCK` test + `verifyNoInteractions(payments)`. |
| Changes multiplication to addition | Happy path asserts total `2_500`. |
| Uses plain `long` multiplication allowing overflow | `Long.MAX_VALUE` test + `Math.multiplyExact` exception. |
| Still saves when payment is declined | `PAYMENT_DECLINED` test + negative verification. |
| Forgets to save | Happy path `verify(orders).save(...)`. |
| Sends confirmation with wrong customerId | Happy path `verify(events).confirmed(...)`. |
| Save fails yet still emits event | Save failure test + `verifyNoInteractions(events)`. |
| Swallows broker exception and returns `CONFIRMED` | Event failure test + `assertThrows`. |

This is **mutation-testing thinking**, not a requirement to modify production code in this lesson. If you apply an actual mutation tool, run it in a dedicated workflow and verify whether **expected outcomes** reflect the contract.

### Three Signs of Oververification

1. Tests insist catalog must be called **before** inventory in all cases even though the business only requires not charging when out of stock.
2. Tests verify every private/helper method, logger, metric, or read-only query count that does not affect the outcome.
3. Tests put `verifyNoMoreInteractions(...)` on every dependency and turn red when a valid call is added that does not change business state.

The goal is **catching real bugs without blocking valid refactoring**. Balance outcome assertions with verification of critical side effects; do not snapshot every implementation step to match against.

### Strict Stubbing Is a Useful Tool

With `MockitoExtension`, strict stubbing helps detect unused stubs or argument mismatches. In "product not found," stub only catalog; for invalid input, stub nothing. A `@BeforeEach` fixture packed with all happy-path stubs will trigger `UnnecessaryStubbingException` in failure branches.

Do not turn on `lenient()` for every stub to hide errors. Move stubbing into the appropriate test or focused helper; use scoped leniency only when there is a clearly understood reason.

## 19. Placing the Suite in a Project and Running the Right Engine

A minimal layout might look like:

~~~text
src/
  main/
    java/
      example/
        orders/
          OrderService.java
  test/
    java/
      example/
        orders/
          OrderServiceTest.java
~~~

`OrderService.java` can contain the package-private models, interfaces, and `public final class OrderService` from the example, or be split into separate files following project conventions.

Typical required dependencies:

| Purpose | Library |
| --- | --- |
| `@Test`, `@BeforeEach`, `assertEquals`, `assertThrows` API | JUnit Jupiter API. |
| Engine executing tests on JUnit Platform | JUnit Jupiter Engine. |
| `mock(...)`, `when(...)`, `verify(...)`, `ArgumentCaptor` | Mockito Core. |
| `@ExtendWith(MockitoExtension.class)` and `@Mock` under Jupiter lifecycle | Mockito JUnit Jupiter. |
| `@ParameterizedTest`, `@ValueSource`, `@MethodSource` | JUnit Jupiter Params. |

**Illustrative** Gradle configuration example using a compatible version catalog/BOM/versions managed by your project; do not copy arbitrary version numbers:

~~~groovy
dependencies {
    testImplementation(platform("org.junit:junit-bom:<version>"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("org.mockito:mockito-core:<version>")
    testImplementation("org.mockito:mockito-junit-jupiter:<version>")
}

tasks.test {
    useJUnitPlatform()
}
~~~

`<version>` is a **placeholder** to replace with an appropriate version, not a ready-to-run build script. For Maven environments, configure equivalent test-scope dependencies and Surefire/JUnit Platform settings.

**Verify test discovery:** a `BUILD SUCCESSFUL` result does not mean every test ran if the runner failed to discover annotations or a test filter excluded everything. Inspect the test report for tests executed, failed, and skipped.

For modern Mockito mock makers, the Java/Byte Buddy/agent versions must match your project's JDK. If you encounter instrumentation errors, diagnose the test runtime configuration separately; **do not** rewrite the entire test design into PowerMock or blindly add `--add-opens` just to mock interfaces.

## 20. Troubleshooting Common Issues When Growing a Suite from the Happy Path

| Symptom | Possible cause | Check |
| --- | --- | --- |
| `Wanted but not invoked` on `orders.save(...)` | SUT exited early, payment was not approved, or a different mock instance was used. | Check Arrange, actual return value, constructor injection. |
| `UnnecessaryStubbingException` | A stub in shared setup was unused by the current branch. | Remove/move the stub into the specific test. |
| `PotentialStubbingProblem` | Method was called with different arguments than stubbed. | Check SKU normalization, amount, quantity; avoid overly broad matchers. |
| Result is `OUT_OF_STOCK` even when test expects success | `inventory.hasAvailable(...)` was unstubbed or mismatched, so mock defaulted to `false`. | Stub exact SKU and quantity; assert result. |
| `NullPointerException` at `catalog.find(...).isEmpty()` | Stub/fake/adapter was configured to return `null`, violating the `Optional` contract; under typical default answers, Mockito can return `Optional.empty()` for an unstubbed call. | Inspect mock, arguments, and non-null `Optional` contract; do not assume a mismatch always causes NPE. |
| `NullPointerException` because `@Mock` field is null | Missing `MockitoExtension` or SUT constructed before mocks were initialized. | Add `@ExtendWith(...)` and instantiate SUT in `@BeforeEach`. |
| `InvalidUseOfMatchersException` | Mixed matcher and literal, or used matcher outside stubbing/verification. | Use `eq(...)` for the remaining arguments. |
| `WrongTypeOfReturnValue` | Stubbed wrong return type, overload, or spy called another method. | Check method signature and target mock. |
| `verifyNoInteractions` fails on catalog/inventory in out-of-stock test | Test forbade the very calls needed to detect out-of-stock. | Only forbid payment/store/events. |
| Save-failure unit test passes yet production DB still commits | Mock only simulates exception; does not test real transactions. | Add database integration tests. |
| Tests green yet events never reach real broker | Events mock does not send messages. | Test publisher adapter, serializer, contract, and broker. |
| Tests fail when run in parallel | Shared mutable fake/fixture, static state, or unfinished worker. | Create per-test fixtures and synchronize/clean up properly. |
| Tests pass when mocking `OrderService` | Test skips SUT logic and tests its own stubs. | Instantiate real service and mock only dependencies. |
| All tests skipped / no tests found | Missing Jupiter engine or misconfigured runner/filter. | Check JUnit Platform setup and reports. |

**Quick diagnostic workflow:** check the actual *Given* conditions, verify **which mock instance is injected**, trace which branch the SUT entered, and only then examine matchers, strictness, or extension lifecycle. Never fix everything by adding `lenient()`, `reset(...)`, or increasing `timeout`.

## 21. Extended Exercises with Suggested Answers

### Exercise A — Write the Happy Path Yourself Before Checking the Sample

Using `OrderService` from the lesson, write a **single test** with `@Mock` for all five ports and the real SUT.

- Catalog returns `Product("SKU-9", 2_000L)`.
- Quantity `3`; inventory reports available.
- Payment approves total `6_000L`.
- Result is `CONFIRMED` with total `6_000L`.
- `OrderStore.save(...)` receives normalized SKU `SKU-9`, quantity `3`, total `6_000L`.
- `OrderEvents.confirmed(...)` receives the right orderId/customerId.

**Hint:** adapt the data in the test; do not blindly copy a fixed `"SKU-7"` helper if it causes SKU-9 to mismatch. A helper accepting `sku` and `quantity` may be helpful, or keep stubbing explicit in this test.

### Exercise B — Write Failure Tests Based on the Matrix

Write the following tests **without putting happy-path stubs in `@BeforeEach`**:

1. Product does not exist → `PRODUCT_NOT_FOUND`; inventory, payment, store, and events are not called.
2. Out of stock → `OUT_OF_STOCK`; payment, store, and events are not called.
3. Price equals `0` → `IllegalStateException`; payment, store, and events are not called.
4. Payment declined → `PAYMENT_DECLINED`; no save/publish.
5. `OrderStore.save(...)` throws `StorageUnavailableException` → exception propagates, no event emitted.

**Hint:** test 5 uses `doThrow(...).when(orders).save(...)` because the save method returns `void`. Test 1 uses `Optional.empty()` for catalog and **does not** need to stub inventory/payment.

### Exercise C — Catch a Real Bug With the Happy-Path Test

Suppose a teammate changes:

~~~java
long total = unitPrice + command.quantity();
~~~

instead of:

~~~java
long total = Math.multiplyExact(
    unitPrice, command.quantity()
);
~~~

Which test must fail and why? Point out at least two detection paths: total output and payment/save calls with a mismatched amount. Explain why stubbing `charge(anyString(), anyLong())` + only asserting status would make the test weaker.

### Exercise D — Scoped Negative Interaction Verification

For the product-not-found branch, someone writes:

~~~java
verifyNoInteractions(
    catalog, inventory, payments, orders, events
);
~~~

Find the bug in this verification. **Answer:** catalog must be called for the service to learn the product does not exist. The correct verification only forbids ports **after** catalog, or additionally verifies catalog was called with the expected SKU if that is part of the contract.

### Exercise E — Captor or Record Equals?

In the happy-path test, one developer uses `ArgumentCaptor<StoredOrder>` and asserts each field. Another uses:

~~~java
verify(orders).save(new StoredOrder(
    "ORD-17", "CUS-5", "SKU-7", 2, 2_500L
));
~~~

Which is easier to read when `StoredOrder` is an immutable record? When does a captor become necessary — for example, a payload with a system-generated timestamp, missing suitable `equals`, or where only a few fields belong to the contract?

**Hint:** do not treat captors as mandatory; choose the tool with just enough assertions.

### Exercise F — Set Boundaries for Unit Tests

When the payment provider returns `true`, the database save succeeds, and the broker loses connection, the current service throws `EventDeliveryException`. What can the unit test suite verify? What can it **not** prove about transactions, event replay capability, or whether the charge was reversed?

**Hint:** consider transactional outbox, saga/compensation, and idempotency as **new architectural requirements**. Additional tests at the transaction and message delivery layers are needed, not just increasing `verify(times(...))`.

## 22. Practical Progression: Moving from Unit Tests to Integration/Contract Tests in the Right Places

Once the service suite protects business branches, add evidence at the boundaries that still lack proof:

| Risk | Test to add | Why Mockito unit tests are insufficient |
| --- | --- | --- |
| HTTP catalog endpoint changes URI or JSON | Integration test of the catalog HTTP adapter against a test server. | `ProductCatalog` in the service test is only a mock. |
| Inventory API returns a different status/unit | Adapter integration or consumer/provider contract verification. | Stub only mirrors the consumer's assumption. |
| Payment API changes amount field or 409/429 errors | Contract test with provider verification and adapter tests. | `when(payment.charge(...))` sends no real HTTP. |
| `OrderStore` implements transactions incorrectly | Integration test against an appropriate test database. | `verify(orders).save(...)` only records an invocation. |
| Event JSON published with wrong schema | Serializer/broker integration and message contract tests. | `verify(events).confirmed(...)` does not serialize messages. |
| Event fails after DB write | Outbox/transaction integration test if the system uses an outbox. | Unit tests do not guarantee atomicity. |
| Payment retry causes duplicate charge | Policy unit tests + provider/integration idempotency tests. | A single run does not prove retry semantics. |

A worthwhile design consideration as the application evolves: replace synchronous **charge → save order → emit event** with a flow featuring idempotency state and an outbox, or compensation if payment/DB are independent systems. However, that is an **extension with its own contract**, and a full distributed system should not be crammed into an introductory Mockito lesson.

## 23. Acceptance Checklist for the Order Placement Unit Test Suite

- **Real SUT:** Does `OrderService` run its real implementation, without `@Mock` on itself?
- **Clear boundaries:** Are catalog, inventory, payment, store, and events isolated behind interfaces?
- **Happy path:** Is there a readable passing test following Given–When–Then?
- **Output:** Does it assert `CONFIRMED`, orderId, and the exact total amount?
- **Normalization:** Is SKU trimmed/uppercased properly, and can the test catch mistakes there?
- **Payment:** Is the amount supplied/verified accurately, avoiding overly broad matchers?
- **Persistence:** Is `StoredOrder` verified with complete, accurate fields?
- **Events:** Does the test confirm the service requests emission with the right orderId/customerId?
- **Validation:** Is invalid input rejected before calling any external port?
- **Early exits:** Do product-not-found, out-of-stock, and declined branches forbid the appropriate downstream side effects?
- **Exceptions:** Do return-value methods use `thenThrow` and `void` methods use `doThrow`?
- **Infrastructure errors:** Do tests avoid claiming rollback/atomicity from Mockito alone?
- **Overflow:** Can the total amount silently overflow?
- **Fixtures:** Does `@BeforeEach` only construct the SUT, keeping stubbing local to each test?
- **Strictness:** Are unused/mismatched stubs fixed at the root instead of enabling global leniency?
- **Captor:** Is it used only when inspecting hard-to-compare arguments?
- **Verification:** Does it protect only contractual behavior, avoiding verifying every internal call?
- **Data:** Are distinct values used so arithmetic bugs turn tests red?
- **Independence:** Do mocks/fakes/SUT avoid sharing state across tests?
- **Runtime-independence:** If switching to async, do tests await completion signals instead of `Thread.sleep`?
- **Test engine:** Are tests discovered and executed by JUnit Platform, not merely compiling green?
- **Maintainability:** Can internal refactorings that preserve behavior pass without spurious red tests?
- **Scope:** Are integration/contract tests planned for real HTTP, transactions, and brokers?

**References:** [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/), [Mockito API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/Mockito.html), [Mockito `ArgumentCaptor`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/ArgumentCaptor.html), [Mockito `MockitoExtension`](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/org/mockito/junit/jupiter/MockitoExtension.html), and [Java 17 `Math.multiplyExact`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Math.html#multiplyExact(long,int)). When applying to a real project, check your actual dependency versions and APIs; the examples here illustrate design and syntax.

**Takeaway:** Build an order placement unit test suite from **one meaningful happy-path scenario**: construct the real `OrderService`, stub the inbound ports accurately, assert `CONFIRMED` and the total amount, and verify order-save and confirmation requests. Then add each failure branch with **only the stubs it needs**, checking which interactions must happen or remain forbidden. Mockito helps isolate dependencies and observe behavior at Java boundaries; it does not replace testing real HTTP, transactions, idempotency, or message delivery. A strong test suite both **catches business bugs** and stays **clear and resilient during refactoring**.
