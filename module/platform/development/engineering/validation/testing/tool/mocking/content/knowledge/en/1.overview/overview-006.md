# End-to-End Example: Testing an Order Service with Multiple Dependencies

## 1. Problem and Objectives

Suppose a Java application has an **order placement** feature. The placement method looks simple from the caller's perspective, but internally it must coordinate multiple systems: looking up prices, reserving inventory, charging payment, saving the order, and sending confirmation. If a unit test calls the database, payment gateway, and notification service directly, a network glitch or environment data issue can fail the test even when the ordering logic is correct.

This lesson uses a single running example to practice **test doubles** and **Mockito**. After studying it, you will be able to:

- Define the boundary of a unit test for a service orchestrating multiple dependencies.
- Choose a mock, stub, fake, or spy based on the testing objective.
- Use Mockito to **stub** outputs, **verify** interactions, write **argument matchers**, and capture arguments with **ArgumentCaptor**.
- Verify both return values and critical side effects: order saved, confirmation sent, or reserved stock released when payment is declined.
- Recognize testing styles that depend too heavily on implementation details and break easily during refactoring.

Technical scope: **Java 17 or higher** (using records), **JUnit Jupiter (JUnit 5)**, and **Mockito** with the **mockito-junit-jupiter** integration. The Java snippets below share a single package; for readability, `package` declarations are omitted.

## 2. Defining the Test Boundary

The unit under test (system under test, **SUT**) is **OrderService**. The components called by the service are *ports* or interfaces:

| Dependency | Responsibility | How to isolate in unit tests |
| --- | --- | --- |
| PriceCatalog | Returns the unit price of a product | Stub price so calculations are deterministic |
| InventoryGateway | Reserves and releases inventory stock | Stub reservation result; verify release command when needed |
| PaymentGateway | Charges customer, returns transaction ID | Stub payment success or throw exception |
| OrderRepository | Persists the order | Verify passed data, or use an in-memory fake |
| ConfirmationSender | Sends order confirmation | Verify a business-meaningful notification was requested |
| OrderIdGenerator | Generates order IDs | Stub a fixed ID so assertions stay stable |

Business rules for the example:

1. Customer ID and SKU must be non-blank, and quantity must be greater than 0. Invalid requests are rejected before calling any dependencies.
2. The service looks up the unit price, computes **total = unit price × quantity**, and requests stock reservation.
3. If stock cannot be reserved, throw **OutOfStockException** without charging payment, saving the order, or sending notification.
4. If stock reservation succeeds, the service charges payment. If the payment gateway throws **PaymentDeclinedException**, the service releases the exact reserved quantity and stops.
5. If payment succeeds, the service generates an order ID, saves the payment info, requests sending confirmation, and returns **OrderReceipt**.

~~~mermaid
flowchart TD
    A["Receive OrderRequest"] --> B{"Valid data?"}
    B -- "No" --> C["IllegalArgumentException"]
    B -- "Yes" --> D["Look up price, calculate total"]
    D --> E{"Stock reserved?"}
    E -- "No" --> F["OutOfStockException"]
    E -- "Yes" --> G["Charge payment"]
    G --> H{"Payment declined?"}
    H -- "Yes" --> I["Release reserved stock"]
    I --> J["Rethrow PaymentDeclinedException"]
    H -- "No" --> K["Generate ID and save order"]
    K --> L["Request confirmation send"]
    L --> M["Return OrderReceipt"]
~~~

**Important boundary:** this is a unit test for OrderService's orchestration logic, not an integration test for inventory, payment, or email systems. Real contracts with HTTP, DB, and messaging systems must be verified separately using integration/contract tests.

## 3. Service Code Under Test

In **OrderService.java**, interfaces describe the behaviors the service depends on. Constructor injection lets tests pass doubles explicitly without spinning up servers or databases.

~~~java
import java.math.BigDecimal;
import java.util.Objects;

public final class OrderService {
    private final PriceCatalog prices;
    private final InventoryGateway inventory;
    private final PaymentGateway payments;
    private final OrderRepository orders;
    private final ConfirmationSender confirmations;
    private final OrderIdGenerator ids;

    public OrderService(
            PriceCatalog prices,
            InventoryGateway inventory,
            PaymentGateway payments,
            OrderRepository orders,
            ConfirmationSender confirmations,
            OrderIdGenerator ids) {
        this.prices = Objects.requireNonNull(prices);
        this.inventory = Objects.requireNonNull(inventory);
        this.payments = Objects.requireNonNull(payments);
        this.orders = Objects.requireNonNull(orders);
        this.confirmations = Objects.requireNonNull(confirmations);
        this.ids = Objects.requireNonNull(ids);
    }

    public OrderReceipt place(OrderRequest request) {
        Objects.requireNonNull(request, "request");
        if (request.customerId() == null || request.customerId().isBlank()
                || request.sku() == null || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid order request");
        }

        BigDecimal unitPrice = Objects.requireNonNull(
                prices.unitPrice(request.sku()), "Unit price is required");
        BigDecimal total = unitPrice.multiply(
                BigDecimal.valueOf(request.quantity()));

        if (!inventory.reserve(request.sku(), request.quantity())) {
            throw new OutOfStockException(request.sku());
        }

        final String paymentId;
        try {
            paymentId = payments.charge(request.customerId(), total);
        } catch (PaymentDeclinedException ex) {
            inventory.release(request.sku(), request.quantity());
            throw ex;
        }

        String orderId = ids.nextId();
        Order order = new Order(
                orderId, request.customerId(), request.sku(),
                request.quantity(), total, paymentId);
        orders.save(order);
        confirmations.send(request.customerId(), orderId, total);

        return new OrderReceipt(orderId, total);
    }
}

record OrderRequest(String customerId, String sku, int quantity) {}

record OrderReceipt(String orderId, BigDecimal total) {}

record Order(
        String orderId,
        String customerId,
        String sku,
        int quantity,
        BigDecimal total,
        String paymentId) {}

interface PriceCatalog {
    BigDecimal unitPrice(String sku);
}

interface InventoryGateway {
    boolean reserve(String sku, int quantity);
    void release(String sku, int quantity);
}

interface PaymentGateway {
    String charge(String customerId, BigDecimal amount);
}

interface OrderRepository {
    void save(Order order);
}

interface ConfirmationSender {
    void send(String customerId, String orderId, BigDecimal total);
}

interface OrderIdGenerator {
    String nextId();
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String message) {
        super(message);
    }
}
~~~

**Intentional limitation of the model:** the example only handles compensation for the *declined payment* case as specified by the business rules. In a real system, network errors where payment outcome is uncertain, DB save failures after charging, and confirmation failures require state modeling, idempotency, refund/reconciliation mechanisms, or a transactional outbox. Do not use this simplified code as a production payment workflow without addressing those scenarios.

## 4. Testing All Important Branches with JUnit 5 and Mockito

Create **OrderServiceTest.java** in the same package. With **@ExtendWith(MockitoExtension.class)**, Mockito manages mocks per test and detects many unused stubs. The **@BeforeEach** method only instantiates the SUT; each test declares the data needed for its own branch.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderServiceTest {
    @Mock PriceCatalog prices;
    @Mock InventoryGateway inventory;
    @Mock PaymentGateway payments;
    @Mock OrderRepository orders;
    @Mock ConfirmationSender confirmations;
    @Mock OrderIdGenerator ids;

    private OrderService service;

    @BeforeEach
    void setUp() {
        service = new OrderService(
                prices, inventory, payments, orders, confirmations, ids);
    }

    @Test
    void savesAndConfirmsOrderWhenPaymentSucceeds() {
        OrderRequest request = new OrderRequest("cust-01", "SKU-BOOK", 2);

        when(prices.unitPrice("SKU-BOOK")).thenReturn(money("120.00"));
        when(inventory.reserve("SKU-BOOK", 2)).thenReturn(true);
        when(payments.charge("cust-01", money("240.00")))
                .thenReturn("pay-001");
        when(ids.nextId()).thenReturn("ord-001");

        OrderReceipt receipt = service.place(request);

        assertEquals(
                new OrderReceipt("ord-001", money("240.00")),
                receipt);

        ArgumentCaptor<Order> saved = ArgumentCaptor.forClass(Order.class);
        verify(orders).save(saved.capture());

        assertAll(
                () -> assertEquals("ord-001", saved.getValue().orderId()),
                () -> assertEquals("cust-01", saved.getValue().customerId()),
                () -> assertEquals("SKU-BOOK", saved.getValue().sku()),
                () -> assertEquals(2, saved.getValue().quantity()),
                () -> assertEquals(money("240.00"), saved.getValue().total()),
                () -> assertEquals("pay-001", saved.getValue().paymentId()));

        verify(confirmations).send(
                "cust-01", "ord-001", money("240.00"));
    }

    @Test
    void doesNotChargeOrPersistWhenStockIsUnavailable() {
        OrderRequest request = new OrderRequest("cust-01", "SKU-BOOK", 2);

        when(prices.unitPrice("SKU-BOOK")).thenReturn(money("120.00"));
        when(inventory.reserve("SKU-BOOK", 2)).thenReturn(false);

        assertThrows(OutOfStockException.class,
                () -> service.place(request));

        verify(inventory).reserve("SKU-BOOK", 2);
        verifyNoInteractions(payments, orders, confirmations, ids);
    }

    @Test
    void releasesReservedStockWhenPaymentIsDeclined() {
        OrderRequest request = new OrderRequest("cust-01", "SKU-BOOK", 2);

        when(prices.unitPrice("SKU-BOOK")).thenReturn(money("120.00"));
        when(inventory.reserve("SKU-BOOK", 2)).thenReturn(true);
        when(payments.charge("cust-01", money("240.00")))
                .thenThrow(new PaymentDeclinedException("Declined"));

        assertThrows(PaymentDeclinedException.class,
                () -> service.place(request));

        verify(inventory).release("SKU-BOOK", 2);
        verifyNoInteractions(orders, confirmations, ids);
    }

    @Test
    void rejectsInvalidQuantityBeforeCallingDependencies() {
        OrderRequest request = new OrderRequest("cust-01", "SKU-BOOK", 0);

        assertThrows(IllegalArgumentException.class,
                () -> service.place(request));

        verifyNoInteractions(
                prices, inventory, payments, orders, confirmations, ids);
    }

    private static BigDecimal money(String value) {
        return new BigDecimal(value);
    }
}
~~~

Evaluate the test results with three questions:

- **Is the business outcome right?** On success, the receipt contains the order ID and calculated total; on failure, the exception type matches.
- **Are important state/effects right?** The order is saved with SKU, quantity, and payment ID; confirmation uses the right order ID.
- **On failure branches, was any forbidden action executed?** When out of stock, no charge occurs; when payment is declined, reserved stock is released and the order is not saved.

These assertions reflect the *business contract*. The tests do not attempt to check every statement, every getter method, or the order of all interactions.

## 5. Distinguishing Mock, Stub, Fake, and Spy Directly on This Example

**Test double** is the general term for an object replacing a real collaborator in a test. The terms describe testing *roles*, not necessarily four separate APIs:

| Type | In the ordering example | When to use |
| --- | --- | --- |
| **Stub** | PriceCatalog returns 120.00; InventoryGateway returns true | Only need controlled data/responses to drive a branch |
| **Mock** | OrderRepository is verified to have received `save`; ConfirmationSender is verified to have received `send` | Interaction with the collaborator is an essential part of the contract |
| **Fake** | Repository storing orders in an in-memory Map | Want a simple implementation with real state that can be read back |
| **Spy** | Wrapping the fake repository to run real behavior while tracking calls | Have a specific reason to keep real behavior and observe interactions |

In Mockito, **mock(PriceCatalog.class)** can be used as a *stub* via **when(...).thenReturn(...)**. Conversely, an OrderRepository mock becomes an interaction-verification tool when using **verify(...)**. Do not interpret the function name **mock()** as meaning every test must verify calls.

A fake storing orders entirely in RAM can be written as follows:

~~~java
import java.util.HashMap;
import java.util.Map;

final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> saved = new HashMap<>();

    @Override
    public void save(Order order) {
        saved.put(order.orderId(), order);
    }

    Order findById(String orderId) {
        return saved.get(orderId);
    }
}
~~~

When replacing **orders** with **new InMemoryOrderRepository()** while constructing OrderService, the test can read back the record using **findById(...)** instead of **verify(save(...))**. Fakes are often helpful if you want to verify state without coupling tests to individual calls. However, a fake must maintain behavior faithful to the real contract; the simple Map above does not automatically simulate transactions, concurrency locks, or DB constraints.

A short spy example (using the fake class just defined):

~~~java
InMemoryOrderRepository repositorySpy =
        spy(new InMemoryOrderRepository());

Order order = new Order(
        "ord-001", "cust-01", "SKU-BOOK", 2,
        new BigDecimal("240.00"), "pay-001");

repositorySpy.save(order);  // Still runs the real implementation.
assertEquals(order, repositorySpy.findById("ord-001"));
verify(repositorySpy).save(order);
~~~

**Note on spies:** the expression **when(spy.someMethod()).thenReturn(...)** can invoke the real method immediately when setting up the stub. If that has side effects or throws errors, use the **doReturn(value).when(spy).someMethod()** pattern. Do not choose spy out of habit; a pure mock or fake is usually easier to understand.

## 6. Stubbing and Argument Matchers: Just Specific Enough

Stubbing defines a dependency's response in a given scenario:

~~~java
when(prices.unitPrice("SKU-BOOK")).thenReturn(
        new BigDecimal("120.00"));
when(inventory.reserve("SKU-BOOK", 2)).thenReturn(true);
when(payments.charge("cust-01", new BigDecimal("240.00")))
        .thenThrow(new PaymentDeclinedException("Declined"));
~~~

In the example above, **when(...).thenThrow(...)** simulates a payment failure without needing a test bank account. Only stub the calls that the executed branch requires; preparing every stub for every test upfront can trigger Mockito strict stubbing unused-stub errors and make tests harder to read.

When part of an input needs conditional matching, use **argument matchers**:

~~~java
when(payments.charge(
        eq("cust-01"),
        argThat(amount ->
                amount != null
                && amount.compareTo(new BigDecimal("240.00")) == 0)))
        .thenReturn("pay-001");
~~~

This snippet accepts a total with numeric value 240 even if the BigDecimal scales differ (e.g., 240.0 and 240.00). Distinguish clearly: **BigDecimal.equals** compares both value and scale; **BigDecimal.compareTo** compares numeric value. Choose the comparison matching your business requirements for currency and rounding.

Important rules:

- Once you use a matcher for one parameter in a call, the remaining parameters must also use matchers: **eq("cust-01")** paired with **argThat(...)**. Mixing matchers with raw values in the same call commonly triggers **InvalidUseOfMatchersException**.
- **any()**, **anyInt()**, and **anyString()** do not mean the same thing; typed matchers have rules regarding null. Use **isNull()** or **nullable(...)** when null must be allowed.
- Avoid broad matchers like **any()** when the SKU, quantity, or total itself is what the test needs to catch mistakes on. Overly broad matchers can mask bugs where wrong arguments are passed.
- For **void** methods, you can use **doThrow(exception).when(gateway).method(...)** to simulate errors; do not write **when(voidCall)**.

## 7. Verify and ArgumentCaptor: Test the Contract, Not the Implementation

**verify(...)** answers the question: was the collaborator asked to perform an important side effect? On the declined-payment branch, what must be guaranteed is that the service sends a stock-release request:

~~~java
verify(inventory).release("SKU-BOOK", 2);
verifyNoInteractions(orders, confirmations, ids);
~~~

On the success branch, **ArgumentCaptor<Order>** collects the **actual object** passed to the repository so the test can inspect key fields. This is especially useful when the SUT constructs an **Order** internally, meaning the test has no pre-existing reference to compare against.

~~~java
ArgumentCaptor<Order> orderCaptor = ArgumentCaptor.forClass(Order.class);
verify(orders).save(orderCaptor.capture());

Order persisted = orderCaptor.getValue();
assertEquals("SKU-BOOK", persisted.sku());
assertEquals(2, persisted.quantity());
assertEquals("pay-001", persisted.paymentId());
~~~

Use a captor in the **verify** step after running the SUT. Avoid abusing captors inside stubbing if it makes tests hard to read. For simple checks, **eq(...)** or **argThat(...)** usually suffices; when inspecting multiple fields of a record created inside the service, a captor keeps assertions clearer.

Distinguish three levels of interaction checking:

| Statement | Example | Assessment |
| --- | --- | --- |
| Business contract | When payment is declined, must **release** the exact SKU and quantity | Should verify |
| Data crossing a boundary | Repository receives the exact **Order** with paymentId and total | Captor is very suitable |
| Implementation detail | PriceCatalog must be called exactly once and before all other calls | Check only if order/count is a genuine requirement |

By default, **verify(mock).method(...)** already checks for an invocation count of one. **verify(mock, never())** and **verifyNoInteractions(...)** are valuable when expressing *forbidden* actions; avoid scattering **verifyNoMoreInteractions(...)** into every test, because adding a valid log, metric, or internal step can unnecessarily break tests.

If execution order is a genuine contract (for example, the system **must** reserve stock before charging payment), Mockito supports **InOrder**. Only add ordering assertions when changing the order would cause a business bug:

~~~java
org.mockito.InOrder order = inOrder(inventory, payments);
order.verify(inventory).reserve("SKU-BOOK", 2);
order.verify(payments).charge(
        "cust-01", new BigDecimal("240.00"));
~~~

## 8. Common Mistakes and Fixes

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Receipt returns null or throws NPE | Mock returns default value when no stub matches | Stub exact arguments for the active branch; check matchers/BigDecimal scale |
| Test reports UnnecessaryStubbingException | Stubs placed in shared setup aren't used by some tests | Move stubbing into individual tests; avoid lenient to hide unclear design |
| InvalidUseOfMatchersException | Mixing matchers and raw arguments in one call | Wrap fixed arguments in eq(...) |
| Test passes despite wrong SKU or quantity | Overly broad anyString()/anyInt() | Use exact arguments or captors/business assertions |
| Verify fails on refactor though behavior is right | Checking call order, counts, or internal calls outside the contract | Prefer outcomes and critical effects; drop redundant assertions |
| Spy runs unexpectedly during stubbing | when(spy.method()) invokes real code | Use doReturn/doThrow on spies when needed |
| Test is flaky due to data/network/time | Unit test calls real DB, HTTP, notification system, or random IDs | Hide dependencies behind interfaces and use deterministic doubles |

A design signal worth watching: if a test must stub a dozen sequential calls just to place one order, the service may carry too many responsibilities. Consider extracting pricing logic into a pure object, reducing dependencies, and checking interactions only at boundaries with external side effects. The goal is for tests to reflect user behavior and business rules, not lock down the current structure of individual functions.

## 9. Practice Exercises on the Same Scenario

1. Add a **rejectsBlankSku** test and verify no dependencies are called.
2. Write a test for an order with quantity 3 and unit price 19.90; verify total is **59.70** and OrderRepository receives quantity 3.
3. Temporarily remove the **inventory.release(...)** call in the declined-payment branch. Identify which assertion fails and why that represents a business bug.
4. Try replacing the OrderRepository mock with **InMemoryOrderRepository**. Compare the test reading persisted state with the test using **ArgumentCaptor**.
5. Try adding an internal verification call that does not alter behavior. Identify which assertions should stay green and which count/order assertions might be overly tight.
6. Discuss how to handle the case where payment succeeds but **orders.save(...)** fails: what state, compensation, and testing level are needed to avoid losing money or orders?

**Knowledge self-check:** you should be able to explain why PriceCatalog is **stubbed**, why OrderRepository is **verified** or replaced with a **fake**, why PaymentGateway can **thenThrow**, and why ArgumentCaptor inspects Order data constructed inside the SUT. When your answers always tie back to a specific business rule, tests become more useful and less brittle during refactoring.
