# Reducing Repetitive Setup While Keeping Each Scenario Readable

In a Java unit test suite, multiple tests often need to instantiate the service, create input data, and prepare dependency responses. Repeating all those steps makes the test file long; however, **grouping everything into one `@BeforeEach` or an "arrange everything" helper** makes individual scenarios hard to understand and easily triggers `UnnecessaryStubbingException`. This is a maintenance problem: **reduce mechanical repetition while still letting the reader see the condition, action, and expectation of each test**.

With Mockito, the goal is not "zero repeated lines", but rather that **each test clearly states why the SUT takes that branch**. You should use test doubles for external dependency ports, keep the *system under test* (SUT) real, stub only the required calls, and verify behavior belonging to the business contract. A small amount of intentional duplication is sometimes worth more than an abstraction layer of helpers that obscures the entire meaning.

This lesson belongs to the **Refactoring and Maintenance** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module: practicing test doubles and Mockito for Java, from stubbing, argument matchers, and `verify` to `ArgumentCaptor`; distinguishing mocks, stubs, fakes, and spies; and writing tests that rarely break during refactoring. Examples use **Java 17, JUnit Jupiter (JUnit 5), and Mockito**.

## 1. DRY Is Not the Sole Goal of Test Code

In production code, the **DRY (Don't Repeat Yourself)** principle advises avoiding duplicating a business rule across multiple places. However, a test is both executable code and **documentation describing behavior**.

Suppose you need to read two scenarios:

~~~java
@Test
void outOfStockStopsBeforePayment() {
    when(inventory.hasStock("SKU-7", 2))
        .thenReturn(false);

    CheckoutOutcome actual = service.checkout(validRequest());

    assertEquals(CheckoutStatus.OUT_OF_STOCK, actual.status());
    verifyNoInteractions(prices, payments, store, notices);
}

@Test
void declinedPaymentDoesNotSaveOrNotify() {
    when(inventory.hasStock("SKU-7", 2))
        .thenReturn(true);
    when(prices.unitPriceCents("SKU-7"))
        .thenReturn(1_500L);
    when(payments.authorize("ORD-17", 3_000L))
        .thenReturn(false);

    CheckoutOutcome actual = service.checkout(validRequest());

    assertEquals(CheckoutStatus.PAYMENT_DECLINED, actual.status());
    verifyNoInteractions(store, notices);
}
~~~

Both tests share some similar lines, but **their conditions differ**. Repeating the price, quantity, or the `service.checkout(...)` call lets the reader immediately see the logic of each branch. If you move everything into:

~~~java
@Test
void paymentDeclined() {
    prepareEverything(Scenario.PAYMENT_DECLINED);
    runAndAssert(Scenario.PAYMENT_DECLINED);
}
~~~

then the test is shorter, but the reader has to jump through several helpers just to find out what *Given*, *When*, and *Then* actually are.

A common phrasing in test design is **DAMP — Descriptive And Meaningful Phrases**: prioritizing readable and meaningful tests. DRY and DAMP **are not mutually exclusive**, but when they conflict, the self-describing nature of a scenario can be more important than removing a few similar lines.

### Three Questions to Decide Whether to Extract

1. Is the repeated code **fixed mechanical plumbing** (instantiating the SUT, wiring dependencies) or **scenario semantics** (sufficient stock, negative price, declined payment)?
2. When reading the helper name, can you infer the condition it sets up **without opening its implementation**?
3. If one branch changes, will a shared helper cause many unrelated tests to change as well?

**Principle:** Abstract *stable repetition*; keep *differences that determine the outcome* right inside the test.

## 2. Identifying Five Types of Repetitive Setup

Not every kind of repetition should be handled the same way:

| Repeated Part | Example | Usually Reasonable Handling |
| --- | --- | --- |
| Mock creation and wiring | `new CheckoutService(inventory, prices, ...)` | Create in `@BeforeEach`, real SUT. |
| Default valid input data | Order ID, customer ID, SKU, quantity | Small immutable factory/fixture, named `validRequest()`. |
| Stubbing for a single branch | In stock, specific price, payment declined | Write in each test or a helper **named after the condition**. |
| Execution step | `service.checkout(request)` | Usually **kept in the test**, easy to see what is being tested. |
| Assertions/verification | Status, amount, not saved/not sent | Prefer **keeping key expectations in the test**. |

A helpful diagram:

~~~mermaid
flowchart TD
    A["Encounter repeated setup"] --> B{"Is it fixed wiring?"}
    B -->|Yes| W["@BeforeEach creates SUT<br/>no scenario stubbing"]
    B -->|No| C{"Is it immutable input data<br/>that repeats stably?"}
    C -->|Yes| D["Small fixture factory / builder"]
    C -->|No| E{"Do multiple tests need the exact<br/>same precondition?"}
    E -->|Yes| H["Helper given...<br/>name expresses business meaning"]
    E -->|No| I["Keep directly in test<br/>so scenario is self-describing"]
~~~

Shortcuts that often degrade quality are: turning every Arrange into `setupHappyPath()` even when the test only runs an error branch; or placing `assertAllBusinessRules()` at the end of every test, which stops each test from clearly stating its own contract.

## 3. Running Example: Checkout with Early-Exit Branches

To see the impact of repetitive setup, we use a real service with mocked Java ports:

~~~mermaid
flowchart LR
    T["JUnit Jupiter test"] --> S["CheckoutService<br/>real SUT"]
    S --> I["InventoryPort mock"]
    S --> P["PricePort mock"]
    S --> G["PaymentPort mock"]
    S --> O["OrderStore mock"]
    S --> N["NoticePort mock"]
    I -.-> R1["External inventory"]
    P -.-> R2["Pricing API"]
    G -.-> R3["Payment provider"]
    O -.-> R4["Database"]
    N -.-> R5["Email / broker"]
~~~

Java 17 models:

~~~java
record CheckoutRequest(
    String orderId,
    String customerId,
    String sku,
    int quantity
) {}

record StoredOrder(
    String orderId,
    String customerId,
    String sku,
    int quantity,
    long totalCents
) {}

enum CheckoutStatus {
    CONFIRMED,
    OUT_OF_STOCK,
    PAYMENT_DECLINED
}

record CheckoutOutcome(
    String orderId,
    CheckoutStatus status,
    long totalCents
) {}

interface InventoryPort {
    boolean hasStock(String sku, int quantity);
}

interface PricePort {
    long unitPriceCents(String sku);
}

interface PaymentPort {
    boolean authorize(String orderId, long totalCents);
}

interface OrderStore {
    void save(StoredOrder order);
}

interface NoticePort {
    void sendConfirmation(String orderId, String customerId);
}
~~~

The service performs validation, normalizes the SKU, checks inventory, checks price, processes payment, saves, and sends confirmation:

~~~java
import java.util.Locale;
import java.util.Objects;

final class CheckoutService {
    private final InventoryPort inventory;
    private final PricePort prices;
    private final PaymentPort payments;
    private final OrderStore store;
    private final NoticePort notices;

    CheckoutService(
            InventoryPort inventory,
            PricePort prices,
            PaymentPort payments,
            OrderStore store,
            NoticePort notices) {
        this.inventory = Objects.requireNonNull(inventory);
        this.prices = Objects.requireNonNull(prices);
        this.payments = Objects.requireNonNull(payments);
        this.store = Objects.requireNonNull(store);
        this.notices = Objects.requireNonNull(notices);
    }

    CheckoutOutcome checkout(CheckoutRequest request) {
        Objects.requireNonNull(request, "request");

        if (request.orderId() == null
                || request.orderId().isBlank()
                || request.customerId() == null
                || request.customerId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Invalid order"
            );
        }

        String sku = request.sku()
            .trim().toUpperCase(Locale.ROOT);

        if (!inventory.hasStock(sku, request.quantity())) {
            return new CheckoutOutcome(
                request.orderId(),
                CheckoutStatus.OUT_OF_STOCK,
                0L
            );
        }

        long unitPrice = prices.unitPriceCents(sku);
        if (unitPrice < 0) {
            throw new IllegalStateException(
                "Invalid unit price"
            );
        }

        long total = Math.multiplyExact(
            unitPrice, request.quantity()
        );

        if (!payments.authorize(request.orderId(), total)) {
            return new CheckoutOutcome(
                request.orderId(),
                CheckoutStatus.PAYMENT_DECLINED,
                0L
            );
        }

        store.save(new StoredOrder(
            request.orderId(),
            request.customerId(),
            sku,
            request.quantity(),
            total
        ));

        notices.sendConfirmation(
            request.orderId(), request.customerId()
        );

        return new CheckoutOutcome(
            request.orderId(),
            CheckoutStatus.CONFIRMED,
            total
        );
    }
}
~~~

This is **production logic running for real** in tests. The I/O ports are replaced by Mockito mocks; mocking `CheckoutService` itself and stubbing `checkout(...)` would not test any of the rules above.

### Matrix of Required Conditions per Test

| Scenario | Inventory | Price | Payment | What to Check |
| --- | --- | --- | --- | --- |
| Invalid input | Not called | Not called | Not called | Throws `IllegalArgumentException`, touches no ports. |
| Out of stock | `false` | Not called | Not called | `OUT_OF_STOCK`; no payment/save/send. |
| Negative price | `true` | `-1` | Not called | Throws `IllegalStateException`; no payment/save/send. |
| Overflowing total | `true` | `Long.MAX_VALUE` with quantity 2 | Not called | Throws `ArithmeticException`, no subsequent side effects. |
| Payment declined | `true` | `1_500` | `false` | `PAYMENT_DECLINED`; no save/send. |
| Success | `true` | `1_500` | `true` | `CONFIRMED`; saves exact order and sends confirmation. |

**Key point:** No scenario needs stubbing on *all five ports*. The two ports `store` and `notices` have `void` methods on mocks, which by default produce no real side effects; they **do not need** `doNothing()` just to make the test run.

## 4. Repetitive Setup Done Wrong: Every Test Builds All Objects from Scratch

For example, a team calls `mock(...)` five times inside every test:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

@Test
void outOfStock() {
    InventoryPort inventory = mock(InventoryPort.class);
    PricePort prices = mock(PricePort.class);
    PaymentPort payments = mock(PaymentPort.class);
    OrderStore store = mock(OrderStore.class);
    NoticePort notices = mock(NoticePort.class);

    CheckoutService service = new CheckoutService(
        inventory, prices, payments, store, notices
    );

    when(inventory.hasStock("SKU-7", 2))
        .thenReturn(false);

    // Act, assert, verify...
}
~~~

This code is **not mechanically wrong**: the test still runs the real service. However, if a class has 30 tests all building five dependencies and the same constructor, the wiring lines multiply and are easily missed when the service adds a new port.

This type of repetition is appropriate to extract because all tests need **the same invariant structure**: which mocks are created and where they are passed.

Conversely, these lines:

~~~java
when(inventory.hasStock("SKU-7", 2))
    .thenReturn(false);
~~~

express **why the test takes the out-of-stock branch**. Do not move them out of the test just because other tests also call `hasStock(...)` with a **different** value.

## 5. Another Way Repetitive Setup Goes Wrong: `@BeforeEach` Stubs Everything

An over-eager attempt at DRY:

~~~java
@ExtendWith(MockitoExtension.class)
class OverConfiguredCheckoutTest {
    @Mock InventoryPort inventory;
    @Mock PricePort prices;
    @Mock PaymentPort payments;
    @Mock OrderStore store;
    @Mock NoticePort notices;

    CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(
            inventory, prices, payments, store, notices
        );

        // Not every test passes through these ports.
        when(inventory.hasStock("SKU-7", 2))
            .thenReturn(true);
        when(prices.unitPriceCents("SKU-7"))
            .thenReturn(1_500L);
        when(payments.authorize("ORD-17", 3_000L))
            .thenReturn(true);
    }

    @Test
    void invalidQuantity() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout(new CheckoutRequest(
                "ORD-17", "C-5", "SKU-7", 0
            ))
        );
    }
}
~~~

The `invalidQuantity` test stops at validation, so **it uses none of the three stubs**. With `MockitoExtension` and strict stubbing enabled, Mockito may report `UnnecessaryStubbingException` at the end of the test.

The wrong direction to fix this is using:

~~~java
// Anti-pattern: only masks the symptom of an overly broad setup.
// @MockitoSettings(strictness = Strictness.LENIENT)
~~~

or marking all three stubs `lenient()` for every scenario. That does not help the reader understand why an invalid-input test needs stock, pricing, or payment.

**Better fix:** Only create mocks/SUT in `@BeforeEach`, while `when(...)` lives in each test that **actually uses** that response. A helper called from the test is also fine, provided the helper name expresses the condition and creates no unused stubs.

## 6. Clean Fixture: Keep `@BeforeEach` for Wiring

With JUnit Jupiter and Mockito:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock InventoryPort inventory;
    @Mock PricePort prices;
    @Mock PaymentPort payments;
    @Mock OrderStore store;
    @Mock NoticePort notices;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        // Only wire the real SUT with this test run's mocks.
        service = new CheckoutService(
            inventory, prices, payments, store, notices
        );
    }

    private CheckoutRequest validRequest() {
        return new CheckoutRequest(
            "ORD-17", "C-5", " sku-7 ", 2
        );
    }

    // The @Test methods below can be placed in this class.
}
~~~

Each test still gets a fresh SUT with proper dependencies. `@Mock` fields are initialized by `MockitoExtension` according to the Jupiter lifecycle, so there is no need to repeatedly write `Mockito.mock(...)`.

### Should You Replace `new` with `@InjectMocks`?

~~~java
@Mock InventoryPort inventory;
@Mock PricePort prices;
@Mock PaymentPort payments;
@Mock OrderStore store;
@Mock NoticePort notices;

@InjectMocks CheckoutService service;
~~~

`@InjectMocks` can reduce the constructor wiring snippet when Mockito can construct and inject the SUT. However, it is **not a full dependency injection container**, and a missing or mismatched injection case can be harder to diagnose. With the five-parameter constructor shown here, either approach is readable; when you need to clearly see dependency boundaries and required collaborators, `new CheckoutService(...)` is the transparent choice.

Do not use `@Mock CheckoutService service` to shorten setup: doing so **replaces the SUT itself** and prevents business logic from running.

## 7. Valid-Data Factory: Use Clear Defaults, Override Few Fields

A reasonable piece of repetition to extract is a **standard valid data set**:

~~~java
private CheckoutRequest validRequest() {
    return new CheckoutRequest(
        "ORD-17", "C-5", " sku-7 ", 2
    );
}
~~~

Thanks to the immutable `record`, each call creates a new `CheckoutRequest`; there is no mutable object shared across the entire suite. When testing a different input, make the difference explicit:

~~~java
@Test
void zeroQuantityIsRejected() {
    CheckoutRequest invalid = new CheckoutRequest(
        "ORD-17", "C-5", "SKU-7", 0
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(invalid)
    );

    verifyNoInteractions(
        inventory, prices, payments, store, notices
    );
}
~~~

In this example, rewriting all four fields of `CheckoutRequest` is **acceptable**, because the value `0` is the essence of the test. If a model has 20 fields and copying the constructor makes the test hard to read, consider a dedicated **Test Data Builder** for tests.

### A Small Builder Should Express Intent

~~~java
final class CheckoutRequestBuilder {
    private String orderId = "ORD-17";
    private String customerId = "C-5";
    private String sku = " sku-7 ";
    private int quantity = 2;

    CheckoutRequestBuilder withQuantity(int value) {
        quantity = value;
        return this;
    }

    CheckoutRequestBuilder withSku(String value) {
        sku = value;
        return this;
    }

    CheckoutRequestBuilder withOrderId(String value) {
        orderId = value;
        return this;
    }

    CheckoutRequest build() {
        return new CheckoutRequest(
            orderId, customerId, sku, quantity
        );
    }
}
~~~

The test becomes:

~~~java
CheckoutRequest invalid =
    new CheckoutRequestBuilder().withQuantity(0).build();
~~~

**Warning:** The builder shown is **mutable**, so a **new instance** must be created for each test run. Do not keep a static builder and keep mutating its quantity across tests. There is no need to put this builder into production; it can live as a support class in `src/test/java`, not as a domain abstraction.

For a `record` with only four fields as in this example, calling the constructor directly can be **more readable** than a builder. Add a builder only when data complexity genuinely creates repetition and errors.

## 8. `given...` Helpers Named by Condition, Not by Mockito Syntax

When multiple tests need the same precondition, clearly named helpers reduce boilerplate while still expressing meaning:

~~~java
private void givenStockAvailable() {
    when(inventory.hasStock("SKU-7", 2))
        .thenReturn(true);
}

private void givenUnitPrice(long cents) {
    when(prices.unitPriceCents("SKU-7"))
        .thenReturn(cents);
}

private void givenPaymentApproved(long totalCents) {
    when(payments.authorize("ORD-17", totalCents))
        .thenReturn(true);
}

private void givenPaymentDeclined(long totalCents) {
    when(payments.authorize("ORD-17", totalCents))
        .thenReturn(false);
}
~~~

These helpers are intended for the `CheckoutServiceTest` class in section 6; they use the exact `@Mock` fields injected into the service. They **only declare stubbing**—they do not call `service.checkout(...)`, do not assert, and do not verify.

Example at the call site:

~~~java
@Test
void negativePriceDoesNotChargePayment() {
    givenStockAvailable();
    givenUnitPrice(-1L);

    assertThrows(
        IllegalStateException.class,
        () -> service.checkout(validRequest())
    );

    verifyNoInteractions(payments, store, notices);
}
~~~

The reader immediately sees the Given: **stock is available and price is negative**. There is no need to open the helper to know why the test expects an exception.

### Good Helpers vs. Vague Helpers

| Worth Considering | Worth Avoiding |
| --- | --- |
| `givenStockAvailable()` | `setup1()` |
| `givenUnitPrice(1_500L)` | `stubData()` |
| `givenPaymentDeclined(3_000L)` | `configureFailureMode(2)` |
| `validRequest()` | `request(1, 0, false, true)` |
| `new CheckoutService(mockPorts...)` | `createEverythingAndAssertDefaults()` |
| `verifyNoInteractions(store, notices)` written in test | `assertNoBadThingsHappened()` if it hides forbidden ports |

When a helper takes boolean parameters like `givenCheckout(true, false, true)`, the reader does not know whether they stand for "in stock", "enough balance", or "send email". Prefer explicit names or split into small helpers.

## 9. Refactored JUnit Test Suite: Each Branch Still Tells Its Own Story

The snippet below is a structurally complete class; it uses the models, interfaces, and `CheckoutService` from section 3. Each test calls only the helpers it actually needs.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceRefactoredTest {
    @Mock InventoryPort inventory;
    @Mock PricePort prices;
    @Mock PaymentPort payments;
    @Mock OrderStore store;
    @Mock NoticePort notices;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(
            inventory, prices, payments, store, notices
        );
    }

    private CheckoutRequest validRequest() {
        return new CheckoutRequest(
            "ORD-17", "C-5", " sku-7 ", 2
        );
    }

    private void givenStockAvailable() {
        when(inventory.hasStock("SKU-7", 2))
            .thenReturn(true);
    }

    private void givenUnitPrice(long cents) {
        when(prices.unitPriceCents("SKU-7"))
            .thenReturn(cents);
    }

    private void givenPaymentApproved(long totalCents) {
        when(payments.authorize("ORD-17", totalCents))
            .thenReturn(true);
    }

    @Test
    void invalidInputDoesNotCallDependencies() {
        CheckoutRequest invalid = new CheckoutRequest(
            "ORD-17", "C-5", "SKU-7", 0
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout(invalid)
        );

        verifyNoInteractions(
            inventory, prices, payments, store, notices
        );
    }

    @Test
    void outOfStockStopsBeforePricing() {
        when(inventory.hasStock("SKU-7", 2))
            .thenReturn(false);

        CheckoutOutcome result =
            service.checkout(validRequest());

        assertEquals(
            new CheckoutOutcome(
                "ORD-17", CheckoutStatus.OUT_OF_STOCK, 0L
            ),
            result
        );

        verifyNoInteractions(prices, payments, store, notices);
    }

    @Test
    void negativePriceDoesNotChargePayment() {
        givenStockAvailable();
        givenUnitPrice(-1L);

        assertThrows(
            IllegalStateException.class,
            () -> service.checkout(validRequest())
        );

        verifyNoInteractions(payments, store, notices);
    }

    @Test
    void declinedPaymentDoesNotSaveOrNotify() {
        givenStockAvailable();
        givenUnitPrice(1_500L);
        when(payments.authorize("ORD-17", 3_000L))
            .thenReturn(false);

        CheckoutOutcome result =
            service.checkout(validRequest());

        assertEquals(
            new CheckoutOutcome(
                "ORD-17", CheckoutStatus.PAYMENT_DECLINED, 0L
            ),
            result
        );

        verifyNoInteractions(store, notices);
    }

    @Test
    void successSavesOrderAndSendsExpectedConfirmation() {
        givenStockAvailable();
        givenUnitPrice(1_500L);
        givenPaymentApproved(3_000L);

        CheckoutOutcome result =
            service.checkout(validRequest());

        assertEquals(
            new CheckoutOutcome(
                "ORD-17", CheckoutStatus.CONFIRMED, 3_000L
            ),
            result
        );

        verify(store).save(new StoredOrder(
            "ORD-17", "C-5", "SKU-7", 2, 3_000L
        ));
        verify(notices)
            .sendConfirmation("ORD-17", "C-5");
    }

    @Test
    void arithmeticOverflowStopsBeforeCharging() {
        givenStockAvailable();
        givenUnitPrice(Long.MAX_VALUE);

        assertThrows(
            ArithmeticException.class,
            () -> service.checkout(validRequest())
        );

        verifyNoInteractions(payments, store, notices);
    }
}
~~~

### Why Is This a Good Refactor?

- `@BeforeEach` only performs **fixed wiring**, so it creates no unused stubs for invalid-input or out-of-stock tests.
- `validRequest()` centralizes valid input data while still letting the invalid test change the **critical value** openly.
- `given...` helpers have business-oriented names. The payment-declined test still writes `thenReturn(false)` directly because **the declined value is the cause** of the branch under test.
- Each test has an easily recognizable Act step, followed by **asserting the outcome or exception**.
- Verification is placed after Act and focuses only on **required or forbidden side effects**.
- It avoids `Mockito.reset(...)`, avoids enabling `lenient()` across the suite, and avoids mocking the SUT itself.

### Do Not Eliminate Every Similar Line

Two tests both calling `givenStockAvailable()` and `givenUnitPrice(1_500L)` is acceptable. The conditions remain crystal clear. If you extract that further into `givenEverythingReady()`, the payment-declined test might accidentally get stubbed with payment `true` and then overwritten with `false`, making the test hard to diagnose.

A few **informative** repeated lines are cheaper than adding another helper layer that hides the business branch.

## 10. When Should Multiple Stubs Be Grouped into a "Happy Path" Helper?

A composite helper can make sense if multiple tests **truly need the exact same full set of conditions**, for example sharing a successful operation and differing only in input data that does not change those conditions.

~~~java
private void givenSuccessfulCheckout() {
    givenStockAvailable();
    givenUnitPrice(1_500L);
    givenPaymentApproved(3_000L);
}
~~~

Use it in tests where **all three calls are guaranteed to be executed by the SUT**:

~~~java
@Test
void successReturnsThreeThousandTotal() {
    givenSuccessfulCheckout();

    CheckoutOutcome result =
        service.checkout(validRequest());

    assertEquals(
        CheckoutStatus.CONFIRMED, result.status()
    );
    assertEquals(3_000L, result.totalCents());
}
~~~

Do not use `givenSuccessfulCheckout()` in validation, out-of-stock, or negative-price tests. Otherwise, unused stubs may be flagged by `MockitoExtension` strict stubbing.

**Helper design rules:**

- The name must express **input preconditions**, without promising the outcome as well.
- Do not use it when it forces tests to "override" some default stubs.
- Do not invoke the SUT, assert, verify, or cause unintended side effects.
- If helpers start nesting 4–5 levels deep, step back: the tests may have become too terse and lost their meaning.

A `givenSuccessfulCheckout()` helper is not a general helper for all tests; it is valid only for **one real group of scenarios**.

## 11. Parameterized Tests: Reduce Repetition When Data Differs, Not Behavior

Three input tests with quantity `0`, `-1`, and `-50` expect **the same rule**: reject before I/O. This is a good fit for JUnit Jupiter's `@ParameterizedTest`.

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

// Place this method inside CheckoutServiceRefactoredTest.
@ParameterizedTest(name = "quantity={0} must be rejected")
@ValueSource(ints = {0, -1, -50})
void invalidQuantityNeverTouchesExternalPorts(int quantity) {
    CheckoutRequest request = new CheckoutRequest(
        "ORD-17", "C-5", "SKU-7", quantity
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(request)
    );

    verifyNoInteractions(
        inventory, prices, payments, store, notices
    );
}
~~~

This is a **justified** reduction in repetition: the test runs share the same Act step, the same exception, and the same negative invariant. `MockitoExtension` manages mocks per test invocation according to the extension lifecycle, preventing cases from sharing invocation history.

### When Invalid Data Differs Across Multiple Fields

Use `@MethodSource` to name each scenario:

~~~java
import static org.junit.jupiter.params.provider.Arguments.arguments;

import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

// Place inside the same test class:
static Stream<Arguments> invalidRequests() {
    return Stream.of(
        arguments(
            "blank orderId",
            new CheckoutRequest(" ", "C-5", "SKU-7", 2)
        ),
        arguments(
            "empty customerId",
            new CheckoutRequest("ORD-17", "", "SKU-7", 2)
        ),
        arguments(
            "blank SKU",
            new CheckoutRequest("ORD-17", "C-5", "  ", 2)
        ),
        arguments(
            "zero quantity",
            new CheckoutRequest("ORD-17", "C-5", "SKU-7", 0)
        )
    );
}

@ParameterizedTest(name = "{index}: {0}")
@MethodSource("invalidRequests")
void invalidInputNeverCallsDependencies(
        String scenario, CheckoutRequest request) {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(request),
        scenario
    );

    verifyNoInteractions(
        inventory, prices, payments, store, notices
    );
}
~~~

**Do not merge** "out of stock", "negative price", "payment declined", and "success" into one parameterized test with four booleans and `if/switch` logic to decide both stubbing and assertions. Those branches protect **different invariants**, so separate tests are usually clearer.

Parameterized tests are a tool to **reduce data repetition with the same expectation**, not a tool to cram every business flow into one method.

## 12. `@Nested`: Group by Context, Do Not Hide Overly Broad Stubbing

JUnit Jupiter's `@Nested` can divide a large class into behavioral groups:

~~~java
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;

@Nested
class WhenStockExists {
    @Test
    void negativePriceDoesNotChargePayment() {
        givenStockAvailable();
        givenUnitPrice(-1L);

        assertThrows(
            IllegalStateException.class,
            () -> service.checkout(validRequest())
        );

        verifyNoInteractions(payments, store, notices);
    }
}
~~~

The snippet above is placed **inside `CheckoutServiceRefactoredTest`**, using the `@Mock` fields and helpers of the outer class.

You can place a `@BeforeEach` inside a nested group to set up conditions **only when every test in the group truly uses them**, such as a group dedicated to testing operations when stock is sufficient. However:

~~~java
@Nested
class AllScenarios {
    @BeforeEach
    void setUpAllScenarios() {
        givenStockAvailable();
        givenUnitPrice(1_500L);
        givenPaymentApproved(3_000L);
    }

    // Anti-pattern if this group contains validation/out-of-stock/negative-price tests:
    // many stubs are declared but never used.
}
~~~

JUnit runs the outer class's `@BeforeEach` and then the nested class's setup according to the appropriate lifecycle. Therefore, an overly broad setup in the parent class will **spill over to child tests**, including tests that do not need it. Keep mock/SUT wiring in the outer class and stubbing in the subgroup **only when it is genuinely a shared precondition for every member**.

### Do You Need `@TestInstance(PER_CLASS)`?

Not just to "avoid recreating the fixture". With JUnit Jupiter, `PER_CLASS` causes the test instance to be reused across methods, risking mutable state from fakes, builders, or the SUT leaking between tests. Mockito mocks and the lifecycle extension must be understood according to the exact configuration in use. For simple independent unit tests, the **default `PER_METHOD`** and fresh fixtures are the safer choice.

## 13. Keep Assertions Where the Contract Is Clearly Visible

A helper checking outcomes can also reduce repetition:

~~~java
private void assertConfirmed(CheckoutOutcome result) {
    assertEquals(CheckoutStatus.CONFIRMED, result.status());
}
~~~

But if the test is reduced to:

~~~java
givenSuccessfulCheckout();
assertConfirmed(service.checkout(validRequest()));
~~~

the reader **cannot see** the requirements for `orderId`, `totalCents`, or the save/send side effects. The "shortening" has stripped the test of its proving power.

With a `record`, an assertion comparing the whole object is often easy to read:

~~~java
assertEquals(
    new CheckoutOutcome(
        "ORD-17", CheckoutStatus.CONFIRMED, 3_000L
    ),
    result
);
~~~

If there are many fields and you need detailed failure messages, you can use `assertAll(...)`:

~~~java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;

assertAll(
    () -> assertEquals("ORD-17", result.orderId()),
    () -> assertEquals(
        CheckoutStatus.CONFIRMED, result.status()
    ),
    () -> assertEquals(3_000L, result.totalCents())
);
~~~

However, avoid creating an `assertEntireWorld(result, store, notices)` so tests automatically assert dozens of generic conditions: an overly broad helper can make tests fail due to unrelated changes, or conversely miss specific requirements because the author assumed the helper checked everything.

**The Assert step should be where the test's requirement is readable.** Extracting complex data comparison is fine, but do not hide **the expectation that determines the outcome**.

## 14. Verification: Avoid Unnecessarily Duplicating Expectations

Mockito allows verifying many kinds of interactions:

~~~java
verify(store).save(expectedOrder);
verify(notices).sendConfirmation("ORD-17", "C-5");
~~~

These checks are meaningful if the application requires persisting the order and sending a notification. Conversely:

~~~java
verify(inventory).hasStock("SKU-7", 2);
verify(prices).unitPriceCents("SKU-7");
verify(payments).authorize("ORD-17", 3_000L);
verify(store).save(expectedOrder);
verify(notices).sendConfirmation("ORD-17", "C-5");
verifyNoMoreInteractions(
    inventory, prices, payments, store, notices
);
~~~

is not always better. If a test only needs to protect **the outcome and the two final effects**, verifying all three lookup calls may simply duplicate the existing stubbing. `verifyNoMoreInteractions(...)` also makes the test fragile when adding metrics or valid read-only checks.

### Choosing Verification Depth by Risk

| Risk | Appropriate Verification |
| --- | --- |
| Insufficient stock yet payment is charged | `verifyNoInteractions(payments)` in the out-of-stock test. |
| Payment declined yet order is saved/notified | `verifyNoInteractions(store, notices)`. |
| Success yet order is not saved | `verify(store).save(expectedOrder)`. |
| Success yet confirmation is not sent | `verify(notices).sendConfirmation(id, customer)`. |
| Inventory queried twice instead of once without changing result | Only use `times(1)` when **the call count is actually part of the contract** (cost/side effect/idempotency). |
| Save-then-send ordering is a mandatory requirement | Intentional `InOrder` on store/notices; do not apply to all collaborators. |

**Do not create a `verifyAllExpectedInteractions()` helper** applied uniformly to every test. Each branch is allowed to call different ports; such a helper will either forbid calls mistakenly or become too broad to be valuable.

## 15. `ArgumentCaptor`: When to Use It and What to Extract

When the stored object does not have a convenient `equals` or is constructed from many meaningful fields, `ArgumentCaptor` helps inspect the payload the SUT sends to the port:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

// After service.checkout(validRequest()) returns successfully:
ArgumentCaptor<StoredOrder> captor =
    ArgumentCaptor.forClass(StoredOrder.class);

verify(store).save(captor.capture());

StoredOrder saved = captor.getValue();
assertEquals("SKU-7", saved.sku());
assertEquals(2, saved.quantity());
assertEquals(3_000L, saved.totalCents());
~~~

This is an **alternative** to `verify(store).save(expectedOrder)`. `StoredOrder` in the example is a `record` with value-based `equals`, so verifying with an expected record is shorter and usually sufficient.

If multiple tests need to assert a complex payload, you can create a helper that **only compares data**:

~~~java
private void assertSavedOrder(
        StoredOrder saved,
        String expectedSku,
        long expectedTotal) {
    assertEquals(expectedSku, saved.sku());
    assertEquals(expectedTotal, saved.totalCents());
}
~~~

However, **do not put the SUT invocation inside the assertion helper**. The test must still show when `checkout(...)` is called and whether saving is expected once or multiple times.

A captor is used after the interaction has occurred; it does not automatically wait for async callbacks. If a test needs `getAllValues()` for multiple saves, only compare **order** when order is part of the contract. With workers running in parallel, calls may arrive in a different order even though the business logic is still correct.

## 16. How Default Answers, Matchers, and Strict Stubbing Affect Refactoring

When extracting stubs, some test bugs can become hidden that were previously obvious:

### Default Boolean `false` Does Not Prove Proper Setup

A Mockito mock normally returns `false` for an unstubbed `boolean` method. If you forget to stub `inventory.hasStock(...)`, the service may enter the out-of-stock branch and the `OUT_OF_STOCK` test **passes by accident**.

You should express the condition intentionally:

~~~java
when(inventory.hasStock("SKU-7", 2))
    .thenReturn(false);
~~~

Even though this is the default value, the stub line expresses **the out-of-stock intent** and is used by the SUT. More importantly, assertions and negative verifications must be strong enough to catch another branch being taken.

### Overly Broad Matchers Make Helpers Miss Bugs

~~~java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;

// Only use if any SKU/quantity is truly valid for the scenario:
when(inventory.hasStock(anyString(), anyInt()))
    .thenReturn(true);
~~~

If the business rule requires the SKU to be normalized to `"SKU-7"` and quantity to equal `2`, a broad stub can let a routing bug slip through. Prefer specific values when that is the contract, or choose matchers with clear conditions.

Within a call that already uses a matcher, use `eq(...)` for the other literals in the same invocation:

~~~java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.anyInt;

when(inventory.hasStock(eq("SKU-7"), anyInt()))
    .thenReturn(true);
~~~

Do not pass Mockito matchers as data when constructing a `CheckoutRequest`.

### Strict Stubbing Is a Maintenance Signal, Not an Enemy

When `MockitoExtension` enforces strict stubbing, `UnnecessaryStubbingException` usually indicates that shared setup declared a stub the scenario did not use. `PotentialStubbingProblem` can signal a call that does not match a stub's arguments. Both should be **investigated for root cause** before enabling leniency.

Priority order:

1. Remove stubs that do not belong to the requirement.
2. Move stubs from `@BeforeEach` or composite helpers into the test that needs them.
3. Check that the right mock instance was injected, with the right method and arguments.
4. For async code, wait for the workflow to complete before Mockito teardown.
5. Only consider `lenient().when(...)` for a **justified exception**, rather than `@MockitoSettings(strictness = LENIENT)` on the entire class.

Do not use `Mockito.reset(mock)` or `clearInvocations(mock)` just to make a test pass; they can erase diagnostic information or wipe out interaction history.

## 17. Over-Abstraction: Signs It Is Time to Stop

A test suite becomes hard to read when many custom "DSL layers" appear:

~~~java
@Test
void paymentDeclined() {
    flow()
        .withCustomer()
        .withCart()
        .prepareDefaults()
        .run(Status.DECLINED)
        .assertStandardFailures();
}
~~~

It looks short, yet you cannot tell:

- Which mocks `prepareDefaults()` stubs and whether there are unused stubs?
- Does `run(...)` call the SUT or only a mock?
- Does `assertStandardFailures()` verify no save/no send?
- If price or stock changes, where do you edit?
- If the test fails, does the stack trace point to the scenario or a shared helper?

A simple review rule is **"read the test without opening three helper files"**. If the preconditions that determine the branch are hidden behind a complex DSL, bring them back into the test or split the helper into small `given...` steps.

### Abstractions Usually Not Worth It

- A builder with 30 options to construct a four-field record.
- A helper taking three booleans and two mode numbers instead of a scenario name.
- A helper that instantiates the SUT, stubs, invokes the SUT, and asserts all at once.
- A base class for all tests with dozens of stubbings in `@BeforeEach`.
- `Mockito.reset(...)` after each test instead of fresh mocks per lifecycle.
- `verifyNoMoreInteractions(...)` used by default on every dependency.
- A `MockedStatic` or spy of the SUT just to avoid constructor injection design.

### Abstractions Usually Helpful

- A fixture building the SUT from mock ports.
- A factory for a multi-field, immutable valid request.
- Specific `givenStockAvailable()` / `givenPrice(...)` helpers.
- A small test data builder when many fields need independent overrides.
- `@ParameterizedTest` for inputs with **the same expected outcome**.
- An in-memory fake sharing **an implementation type**, without **sharing a mutable instance** across tests.

## 18. When to Use a Fake Instead of Heavy Mockito Stubbing

A fake repository class can make checking **final state** more natural than many `when/verify` calls:

~~~java
import java.util.ArrayList;
import java.util.List;

final class InMemoryOrderStore implements OrderStore {
    private final List<StoredOrder> saved =
        new ArrayList<>();

    @Override
    public void save(StoredOrder order) {
        saved.add(order);
    }

    List<StoredOrder> savedOrders() {
        return List.copyOf(saved);
    }
}
~~~

For tests that need to assert the final saved data, replace the `OrderStore` mock with the fake:

~~~java
InMemoryOrderStore store = new InMemoryOrderStore();

CheckoutService service = new CheckoutService(
    inventory, prices, payments, store, notices
);

// After Arrange and Act:
assertEquals(
    List.of(new StoredOrder(
        "ORD-17", "C-5", "SKU-7", 2, 3_000L
    )),
    store.savedOrders()
);
~~~

A fake reduces verification repetition when many tests care about **persisted data**, though it only verifies the **fake's state**—it does not prove SQL, JPA mapping, or real transactions. If a test needs to prove `save(...)` was **never called** even when a fake might ignore invalid calls, a regular mock with `verify(..., never())` can be better.

**Maintenance condition:** create a fresh fake per test; a fake with a shared mutable `List` or `Map` causes order dependence and flakiness. If the fake turns into a full replica of a database engine, consider integration tests at the real boundary instead of building a "second database" inside tests.

## 19. Async and Spring: Same Setup Problem, Different Lifecycle

### Asynchronous Code

Suppose async checkout returns `CompletionStage<CheckoutOutcome>`. Stubbed data may be consumed **after the test method returns**, so the test not only needs proper setup but also needs to know when the workflow finishes:

~~~java
import java.util.concurrent.TimeUnit;

// Conceptual skeleton: asyncService belongs to another SUT
// whose completion API represents the whole workflow.
CheckoutOutcome result = asyncService.checkoutAsync(validRequest())
    .toCompletableFuture()
    .get(2, TimeUnit.SECONDS);

assertEquals(CheckoutStatus.CONFIRMED, result.status());
verify(store).save(expectedStoredOrder);
~~~

Here `asyncService` and `expectedStoredOrder` are variables from a separate async fixture; this illustrative snippet **does not run standalone with the synchronous `CheckoutService`** from section 3.

`Thread.sleep(100)` does not prove the callback finished and cannot replace a completion signal. Using an `awaitWork()` helper is only good if the helper truly **waits for the contract's completion condition**, rather than hiding an arbitrary sleep.

### Spring Context

In `@SpringBootTest`, a local `@Mock PricePort prices` field **does not automatically replace a bean** in the Spring `ApplicationContext`. When a test genuinely needs the context, use the bean override mechanism appropriate to your version, such as `@MockitoBean` in Spring Framework 6.2+ or `@MockBean` in some older Spring Boot versions.

**Do not boot an entire Spring context** just to save a few lines of constructor setup in a pure business-logic unit test. `@SpringBootTest` carries startup cost, context caching, and singleton bean state; it is not a free DRY mechanism. Use Spring tests when the goal is verifying bean wiring, HTTP MVC, transactions, or a real integration slice.

In `@WebMvcTest`, mocking the service can be right because the controller is the SUT; in `CheckoutService` tests, keep the service itself real. Always identify **the unit under test** before deciding to extract setup or mock a bean.

## 20. Process for Refactoring an Unmaintainable Test Suite

A controlled approach:

~~~mermaid
flowchart TD
    A["Pick a few representative tests"] --> B["Record each test's contract<br/>input / branch / output / side effect"]
    B --> C["Categorize repeated fragments"]
    C --> D["Extract fixed wiring<br/>into @BeforeEach"]
    D --> E["Extract valid data<br/>into a small factory/builder"]
    E --> F["Keep branch stubbing<br/>in each test/given helper"]
    F --> G["Keep Act + key assertions<br/>visible in the test"]
    G --> H["Run individual tests + suite<br/>read strictness diagnostics"]
    H --> I["Review mutation/risk<br/>and stop at the right point"]
~~~

**Step 1 — record the contract before editing.** For each test, fill out the table:

| Scenario | Input / Precondition | Outcome | Required or Forbidden Interactions |
| --- | --- | --- | --- |
| Invalid | Quantity is `0` | Exception | Call no dependencies. |
| Out of stock | Stock `false` | `OUT_OF_STOCK` | Do not check price, charge, save, or notify. |
| Payment declined | Stock `true`, price `1_500`, payment `false` | `PAYMENT_DECLINED` | Do not save/notify. |
| Success | Stock `true`, price `1_500`, payment `true` | `CONFIRMED`, total `3_000` | Save and notify with exact data. |

**Step 2 — make small changes.** Extract wiring first. Re-run tests. Then extract standard data, then individual helpers if the repetition genuinely adds value. Do not migrate Arrange–Act–Assert wholesale into a new DSL in one giant commit.

**Step 3 — preserve meaning in the diff.** If tests are green both before and after refactoring, still ask: "Do the tests still fail if the SUT forgets to save, charges despite being out of stock, or miscalculates the total?" Consider an intentional fault injection in an isolated experiment to verify bug-catching ability.

**Step 4 — evaluate the degree of improvement.** Do not measure only lines removed. Observe the time needed to read a test, the strict stubbing noise, how many tests are impacted when changing one helper, execution speed, and CI stability.

### Before and After Comparison

| Criterion | Setup Repeated per Test | Oversized Helper | Balanced Refactor |
| --- | --- | --- | --- |
| Wiring | Long repetition | Hidden | Clear `@BeforeEach`. |
| Conditions per branch | Clear but verbose | Hidden | Visible via `when`/`given...`. |
| Assertions | In test | Hidden in helper | In test. |
| Strict stubbing | May be fine but repetitive | Prone to unused stubs | Stubbed per branch. |
| Changing one scenario | Edit in test | May affect many tests | Edit in test or small helper. |
| Failure diagnosis | Easy to locate but long | Hard to trace origin | Easy to locate and concise. |

**Do not optimize "line count" at all costs.** Test code is an asset that protects behavior; what matters is understandability and the cost of safe change.

## 21. Common Mistakes When Consolidating Fixtures

| Symptom | Cause | Remedy |
| --- | --- | --- |
| `UnnecessaryStubbingException` after refactor | Shared helper/setup creates stubs unused by the test. | Move stubbing to the right branch; remove unnecessary defaults. |
| `PotentialStubbingProblem` | SUT calls with different arguments from stub, or helper assumes wrong SKU/quantity. | Check contract and matchers; do not immediately enable lenient. |
| Payment-declined test unexpectedly succeeds | Happy-path helper stubs payment `true` and test overrides wrong or not at all. | Do not use composite helper for declined branch. |
| Invalid input still calls external ports | Broken validation or service uses a different mock. | Keep `verifyNoInteractions(...)` for the right ports and right SUT. |
| Test passes despite forgetting `store.save` | Asserts status only; verification helper skipped. | Verify critical side effects in the success test. |
| Test passes despite wrong quantity | Broad `anyInt()` matcher hides bug. | Use concrete input or meaningful verification. |
| Unclear what test is verifying | Helpers named `setupAll`/`runAndAssert` hide Given–When–Then. | Split into small helpers; keep Act/Assert in the test. |
| Suite fails randomly | Mutable fake/builder/SUT shared across tests. | Create per-test instances; never share state arbitrarily. |
| Mockito mock reset before verification | Helper calls `reset(...)` or `clearInvocations(...)`. | Remove reset; construct fresh fixture. |
| `ArgumentCaptor` captures nothing | Verification runs before Act or SUT uses another mock. | Synchronize workflow and inject the right dependency. |
| Async test flakes intermittently | Helper waits via `Thread.sleep` instead of completion signal. | Use future/latch/controllable executor. |
| `@Nested` shares too many stubs | Parent/nested `@BeforeEach` provides steps that never execute. | Keep wiring shared, stubbing local. |
| `@InjectMocks` leaves null dependency | Mockito does not construct/inject as expected. | Use explicit constructor and inspect fixture. |
| Spring test ignores local mock | `@Mock` does not override bean in context. | Use appropriate bean override or plain JUnit test. |
| Test only verifies internal methods | Oververification traded for fewer helper lines. | Return to business outputs and side effects. |

## 22. Exercise: Trim Setup While Keeping Scenarios Self-Describing

A `SubscriptionService` accepts three ports:

~~~java
interface PlanCatalog {
    long monthlyPriceCents(String planCode);
}

interface PaymentGateway {
    boolean charge(String accountId, long amountCents);
}

interface SubscriptionStore {
    void activate(String accountId, String planCode);
}
~~~

Policy:

- Blank plan code → `IllegalArgumentException` and **calls no ports**.
- Negative plan price → throws error, no charge, no activate.
- Charge `false` → outcome `PAYMENT_DECLINED`, no activate.
- Charge `true` → activates subscription for the exact account/plan; outcome `ACTIVE`.

A legacy fixture has the following `@BeforeEach`:

~~~java
@BeforeEach
void prepareEverything() {
    service = new SubscriptionService(catalog, gateway, store);

    when(catalog.monthlyPriceCents("PRO"))
        .thenReturn(99_000L);
    when(gateway.charge("ACC-17", 99_000L))
        .thenReturn(true);
}
~~~

This snippet is a **scenario skeleton**, assuming `SubscriptionService`, `service`, and the `@Mock` fields are already defined by the learner. It intentionally suffers from **overly broad shared stubbing**.

### Requirements

1. Keep `@BeforeEach` solely to instantiate the real `SubscriptionService`.
2. Write `validRequest()` or a small `SubscriptionRequestBuilder`, with account `ACC-17` and plan `PRO`, without using a static mutable object.
3. Write four tests corresponding to the four branches; each test **stubs only the methods actually called**.
4. For a blank plan, assert the exception and `verifyNoInteractions(catalog, gateway, store)`.
5. For a negative price, stub catalog `-1L`, assert the error, and verify no charge/activate.
6. For a declined charge, stub catalog `99_000L` and gateway `false`, assert `PAYMENT_DECLINED`, and no activate.
7. For a successful charge, stub catalog `99_000L`, gateway `true`, assert `ACTIVE`, and `verify(store).activate("ACC-17", "PRO")`.
8. If there are five invalid plan codes sharing the same expectation, consider `@ParameterizedTest`. Do not merge the four **distinct business branches** just to reduce test method count.
9. Try changing the implementation to call `store.activate(...)` even when payment returns `false`. Which test must turn red?
10. Review: which helpers shorten tests usefully, and which helpers prevent readers from seeing the test's conditions?

### Suggested Refactoring Skeleton

~~~java
@BeforeEach
void setUp() {
    service = new SubscriptionService(catalog, gateway, store);
}

// Each test defines its own conditions:
// when(catalog.monthlyPriceCents("PRO")).thenReturn(...);
// when(gateway.charge("ACC-17", ...)).thenReturn(...);

// Do not put all of them into @BeforeEach just because several tests use them.
~~~

Tip for reading the result after refactoring: Someone unfamiliar with the code should be able to open the `declinedChargeDoesNotActivate` test alone and immediately see **the plan price, the payment decision, the returned outcome, and the forbidden action**. If they have to trace back through multiple helpers to learn that the gateway returned `false`, extraction has gone too far.

## 23. Post-Deduplication Test Suite Maintenance Checklist

- **Real SUT:** Do tests run the real business class, mocking only dependencies?
- **Intentional:** Can each test be described in *Given–When–Then* without opening multiple helpers?
- **Wiring:** Does `@BeforeEach` primarily build the fixture, without stubbing the entire scenario?
- **Data:** Is default input placed in an understandable, per-test immutable factory/builder?
- **Clear overrides:** Are key differences (quantity, price, payment response) visible in the test?
- **Helpers:** Do `given...` names state the condition clearly, avoiding three mysterious booleans or mode codes?
- **Act visible:** Is the call to the SUT's public API still visible in the test?
- **Assertions:** Are expected status/exception/key totals still clearly visible?
- **Verification:** Do you verify only contract-bound side effects, including forbidden interactions?
- **No oververification:** Do you avoid adding `verifyNoMoreInteractions`/`InOrder` just to lock down the whole implementation?
- **Strict stubbing:** Are there no unused stubs from shared setup, and no global `lenient` hiding errors?
- **Matchers:** Do you avoid overly broad matchers that let bad data pass?
- **Captor:** Used only when payload inspection is needed; not added when `equals` suffices?
- **Parameterized:** Do you group only inputs sharing **the same rule and expectation**?
- **Nested:** Is stubbing in group setup truly required by **every child test**?
- **Test isolation:** Do you avoid sharing mutable fakes/builders, SUT state, or in-flight tasks across tests?
- **Async:** Do you await workflow completion before assertions/verification?
- **Spring:** Do you choose the test context fitting the goal, not confusing local `@Mock` with a bean override?
- **Strength:** If a save/send call is removed or total calculation is broken, does a test fail?
- **Maintenance value:** Are there fewer repeated lines **while** keeping each scenario quick to read and failures easy to diagnose?

**References:** [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/), [Mockito API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/Mockito.html), [Mockito JUnit Jupiter Extension](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/org/mockito/junit/jupiter/MockitoExtension.html), [Mockito Strictness](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/quality/Strictness.html). Cross-check APIs and strictness behavior against your project's actual library versions.

**Takeaway:** Good test refactoring **does not mean eliminating every bit of duplication**. Group *wiring and stably repeated valid data* into a small fixture, leave *stubbing that expresses each branch's condition* directly in the test or clearly named `given...` helpers, and keep key *Act–Assert–Verify* steps easy to see. Avoid `@BeforeEach` stubbing everything, "do-it-all" helpers, global `lenient`, and oververification. When each scenario remains self-describing, Java unit tests have both less repetitive setup and greater reliability and resilience when production code is refactored.
