# Avoid Re-Testing Your Own Mock Behavior Configuration

## 1. The Problem: A Test Always Passes Yet Protects No Business Logic

In the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, we practice using **test doubles and Mockito to isolate dependencies in Java unit tests**, from stubbing and argument matchers to `verify` and `ArgumentCaptor`. We also distinguish mocks, stubs, fakes, and spies, test interactions just enough, and avoid creating tests that break easily during refactoring.

In the **Test Quality** chapter, a dangerous mistake is writing a test that looks complete with Arrange–Act–Assert, yet actually **re-verifies the very statement that configured the mock's behavior**.

Example:

~~~java
interface PriceCatalog {
    long unitPriceCents(String sku);
}

PriceCatalog catalog = mock(PriceCatalog.class);

when(catalog.unitPriceCents("SKU-BOOK"))
    .thenReturn(1_250L);

assertEquals(
    1_250L,
    catalog.unitPriceCents("SKU-BOOK")
);
~~~

The test passes because Mockito was told to return `1_250L` and then did exactly that. **No production logic was invoked.** If tomorrow the service miscalculates the total, skips validation, or calls the wrong dependency, this test still passes.

An equally weak variant:

~~~java
PaymentPort payments = mock(PaymentPort.class);

payments.charge("ORD-1", 3_750L, "VND");

verify(payments).charge("ORD-1", 3_750L, "VND");
~~~

Here the test calls the mock itself, then verifies the call that **the test itself** made. `verify` succeeds, yet there is zero evidence that the real service ever issued a charge command.

**Lesson message:** a test has value when it checks **the behavior of the system under test (SUT)** against an independent expectation derived from business requirements; it should not merely confirm what Arrange instructed a mock to do.

### After This Lesson, You Can

- Recognize *tautological* (circular-reasoning) tests across stubbing, `verify`, and assertions.
- Distinguish **condition setup data** from **evidence that the system works properly**.
- Instantiate a real SUT and use mocks only at dependency boundaries.
- Design an *oracle* (pass/fail criterion) independent of stubs and implementations.
- Choose assertions on outcomes, state, and side-effect interactions.
- Use matchers, captors, and strict stubbing tightly enough without making tests brittle.
- Test error paths, non-interaction rules, and hypothetical faulty business mutations.
- Evaluate test quality even when coverage is high and tests are always green.

> Examples use **Java 17+, JUnit Jupiter, Mockito 5.x**, and constructor injection. These are self-contained examples without Spring context, network, or database. Code snippets marked as counterexamples are for analysis only, not tests to keep in a project.

## 2. Where Do the SUT, Test Double, Stub, and Oracle Live?

Call the **SUT** (*system under test*) the real class or behavior the test aims to verify. When testing `CheckoutService`, the SUT must be `new CheckoutService(...)`; external ports such as the catalog or payment gateway are what get mocked.

| Component | Role in Test | Is It Business Evidence? |
| --- | --- | --- |
| Real SUT | Runs real logic for the test case | Yes, if exercised and observed |
| Stub on mock | Supplies data/exceptions so SUT enters a branch | Does not prove the branch is right by itself |
| Assertion on SUT output | Compares result against contract | Yes |
| Verification on mock | Observes interactions **made by the SUT** | Yes, when the interaction is contractual |
| Return value from mock when called directly by test | Reflects only mock configuration | No |
| Captor after direct test call | Captures only data the test itself just sent | No |
| Oracle | Expected value/rule derived from requirements | Serves as evaluation standard |

### Diagram of a Meaningful Path

~~~mermaid
flowchart LR
    Input["Business input"] --> SUT["Real SUT"]
    Stub["Stub on dependency"] --> SUT
    SUT --> Output["Output / state"]
    SUT --> Effect["Call to port"]
    Spec["Business rules"] --> Oracle["Independent expected / oracle"]
    Oracle --> Assert["Assert / verify"]
    Output --> Assert
    Effect --> Assert
~~~

Wrong tests bypass the SUT: `Stub → call mock again → assert mock`. Right tests go through the SUT: `Input + Stub → Real SUT → Output/Interaction → assertion from contract`.

**Terminology note:** a Mockito object can simultaneously be *stubbed* to provide responses and *mocked* in the sense of verifying interactions. Its role in a test matters more than the label.

## 3. Recognizing Circular Tests

A circular test follows this pattern:

1. Test declares `when(mock.method(x)).thenReturn(y)`.
2. Test directly calls `mock.method(x)`.
3. Test asserts the result equals `y`.

~~~java
@Test
void badTestOnlyChecksTheStub() {
    PriceCatalog catalog = mock(PriceCatalog.class);

    when(catalog.unitPriceCents("SKU-A")).thenReturn(99L);

    long actual = catalog.unitPriceCents("SKU-A");

    assertEquals(99L, actual);
}
~~~

This test is useful if the goal is learning **how to use the Mockito API**, not as a unit test proving `OrderService` computes totals properly. Do not count it as evidence of production feature quality.

### Four Variants of the Same Problem

**Variant A — assert stub returns what was stubbed:**

~~~java
PriceCatalog catalog = mock(PriceCatalog.class);
when(catalog.unitPriceCents("SKU-BOOK"))
    .thenReturn(1_250L);
assertEquals(
    1_250L,
    catalog.unitPriceCents("SKU-BOOK")
);
~~~

**Variant B — verify a call the test made itself:**

~~~java
ReceiptPublisher publisher = mock(ReceiptPublisher.class);
CheckoutReceipt expected = new CheckoutReceipt(
    "ORD-1", "SKU-BOOK", 1, 1_250L, "VND", "PAY-1"
);
publisher.publish(expected);
verify(publisher).publish(expected);
~~~

**Variant C — capture an argument the test just passed in:**

~~~java
ReceiptPublisher publisher = mock(ReceiptPublisher.class);
CheckoutReceipt expected = new CheckoutReceipt(
    "ORD-1", "SKU-BOOK", 1, 1_250L, "VND", "PAY-1"
);
publisher.publish(expected);
ArgumentCaptor<CheckoutReceipt> captor =
    ArgumentCaptor.forClass(CheckoutReceipt.class);
verify(publisher).publish(captor.capture());
assertEquals(expected, captor.getValue());
~~~

**Variant D — only check that Mockito created a mock:**

~~~java
PaymentPort payments = mock(PaymentPort.class);
assertNotNull(payments);
~~~

All four execute no SUT. To fix them, identify the **production behavior under test**, construct the real SUT, and make actions originate from the SUT.

## 4. Before Writing Tests: State Contracts That Could Be Violated

Suppose a checkout application needs to:

1. Reject requests missing `orderId`, `sku`, or with invalid `quantity`.
2. Query the catalog for unit price and currency.
3. Compute `totalCents = unitPriceCents × quantity`, guarding against overflow.
4. Call the payment gateway with the **exact `orderId`, total amount, and currency**.
5. Create and publish a receipt only after payment succeeds.
6. If the catalog has no product or payment fails, **do not publish a receipt**.

These statements are the test *oracles*. They are independent of how the implementation creates helpers, maps DTOs in constructors, splits methods, or renames variables.

| Contract | Input/Condition | Observation Sufficient to Catch Bugs |
| --- | --- | --- |
| Compute right total | Unit price 1,250, quantity 3 | Total amount 3,750 |
| Do not charge on invalid input | Quantity 0 | No calls to catalog/payment/notifier |
| Charge right currency | Quote has currency VND | Payment receives VND |
| Do not send receipt on payment error | Gateway throws exception | No call to notifier |
| One valid receipt on success | Gateway returns reference | Receipt matches order, total, currency, paymentRef |

Without defining the contract first, it is easy to pick the easiest assertion — calling the mock back. When the contract is clear, we know exactly what to observe.

## 5. Real Java Models for the Examples

Create types in package `example.quality`. Records are **real value objects**, not mocks:

~~~java
package example.quality;

record CheckoutRequest(
    String orderId,
    String sku,
    int quantity
) {}

record Quote(
    String sku,
    long unitPriceCents,
    String currency
) {}

record CheckoutReceipt(
    String orderId,
    String sku,
    int quantity,
    long totalCents,
    String currency,
    String paymentReference
) {}
~~~

Dependencies are interfaces:

~~~java
package example.quality;

interface CatalogPort {
    Quote findQuote(String sku);
}

interface PaymentPort {
    String charge(
        String orderId, long amountCents, String currency
    );
}

interface ReceiptPublisher {
    void publish(CheckoutReceipt receipt);
}
~~~

Domain exceptions:

~~~java
package example.quality;

final class QuoteUnavailableException extends RuntimeException {
    QuoteUnavailableException(String sku) {
        super("Quote unavailable: " + sku);
    }
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String orderId) {
        super("Payment declined: " + orderId);
    }
}
~~~

Why use real records? `Quote` and `CheckoutReceipt` are data with value equality; tests can compare expected/actual clearly. Mocking a record and stubbing each getter/`sku()`, `unitPriceCents()`, `currency()` only complicates fixtures and risks echoing fake behavior instead of checking logic.

## 6. `CheckoutService` Is the Real Object Under Test

Minimal implementation:

~~~java
package example.quality;

final class CheckoutService {
    private final CatalogPort catalog;
    private final PaymentPort payments;
    private final ReceiptPublisher publisher;

    CheckoutService(
        CatalogPort catalog,
        PaymentPort payments,
        ReceiptPublisher publisher
    ) {
        this.catalog = catalog;
        this.payments = payments;
        this.publisher = publisher;
    }

    CheckoutReceipt checkout(CheckoutRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Invalid checkout request"
            );
        }

        Quote quote = catalog.findQuote(request.sku());
        if (quote == null
                || quote.unitPriceCents() <= 0
                || quote.currency() == null
                || quote.currency().isBlank()) {
            throw new QuoteUnavailableException(request.sku());
        }

        long total = Math.multiplyExact(
            quote.unitPriceCents(), request.quantity()
        );

        String paymentReference = payments.charge(
            request.orderId(), total, quote.currency()
        );

        CheckoutReceipt receipt = new CheckoutReceipt(
            request.orderId(),
            request.sku(),
            request.quantity(),
            total,
            quote.currency(),
            paymentReference
        );

        publisher.publish(receipt);
        return receipt;
    }
}
~~~

This is the **real** service to test: it validates inputs, calls the catalog, computes totals, passes data to payment, and publishes the result. In a unit test, ports are mocked, while multiplication, error conditions, receipt creation, and side-effect ordering come from `CheckoutService`.

These examples assume `PaymentPort.charge` returns a payment reference on success and throws `PaymentDeclinedException` when declined; timeouts with ambiguous payment states are not covered here. Real-world scenarios like that need their own contracts and tests.

## 7. Writing the Wrong Test: Confirming Only the Catalog Stub

A test with valid form yet testing nothing about checkout:

~~~java
@Test
void badOnlyRepeatsConfiguredQuote() {
    CatalogPort catalog = mock(CatalogPort.class);

    when(catalog.findQuote("SKU-BOOK")).thenReturn(
        new Quote("SKU-BOOK", 1_250L, "VND")
    );

    assertEquals(
        new Quote("SKU-BOOK", 1_250L, "VND"),
        catalog.findQuote("SKU-BOOK")
    );
}
~~~

There is no `CheckoutService` in the test. If the service switches from multiplication to addition, the test remains oblivious.

Another mistake: creating the SUT yet **never calling it**.

~~~java
@Test
void badCreatesSutButNeverUsesIt() {
    CatalogPort catalog = mock(CatalogPort.class);
    PaymentPort payments = mock(PaymentPort.class);
    ReceiptPublisher publisher = mock(ReceiptPublisher.class);

    CheckoutService service =
        new CheckoutService(catalog, payments, publisher);

    when(catalog.findQuote("SKU-BOOK"))
        .thenReturn(new Quote("SKU-BOOK", 1_250L, "VND"));

    assertNotNull(service);
    assertEquals(
        1_250L,
        catalog.findQuote("SKU-BOOK").unitPriceCents()
    );
}
~~~

Even though `service` exists, the test never calls `service.checkout(...)`. A constructor producing an instance is an initialization prerequisite, not a replacement for business assertions.

## 8. Writing the Right Test: Use Stubs as Conditions, Test the SUT

Using JUnit Jupiter and `MockitoExtension`:

~~~java
package example.quality;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock CatalogPort catalog;
    @Mock PaymentPort payments;
    @Mock ReceiptPublisher publisher;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(
            catalog, payments, publisher
        );
    }

    @Test
    void chargesCalculatedTotalAndPublishesReceipt() {
        when(catalog.findQuote("SKU-BOOK"))
            .thenReturn(new Quote(
                "SKU-BOOK", 1_250L, "VND"
            ));

        // Broad enough stub to let the SUT run even if
        // the amount changes. Verification below catches
        // a business error.
        when(payments.charge(
            anyString(), anyLong(), anyString()
        )).thenReturn("PAY-101");

        CheckoutReceipt actual = service.checkout(
            new CheckoutRequest("ORD-101", "SKU-BOOK", 3)
        );

        CheckoutReceipt expected = new CheckoutReceipt(
            "ORD-101", "SKU-BOOK", 3,
            3_750L, "VND", "PAY-101"
        );

        assertEquals(expected, actual);
        verify(catalog).findQuote("SKU-BOOK");
        verify(payments).charge(
            "ORD-101", 3_750L, "VND"
        );
        verify(publisher).publish(expected);
    }
}
~~~

Decisive differences from weak tests:

- `CheckoutService` is instantiated for real and **invoked**.
- `CatalogPort` is stubbed to supply unit price, not used as output to assert against itself.
- `PaymentPort` is stubbed to return a payment reference so the SUT proceeds.
- `assertEquals(expected, actual)` verifies the receipt produced by the SUT.
- `verify(payments)` checks the amount and currency **that the SUT actually sent**.
- `verify(publisher)` checks an important side effect the SUT is responsible for triggering.

If the SUT miscalculates `1_250 × 3` as `1_250` or `3_751`, the assertion/verification catches it. If the SUT omits calling the publisher, the test fails even though catalog and payment mocks return stubbed values.

### Why Not Assert Directly on the Mock?

Mocks are sources of **simulated data** controlled by the test author. The oracle must come from requirements: 3 books at 1,250 cents each → must charge 3,750 cents. Expected values must not merely copy `thenReturn`.

## 9. Mutation Thinking: Does the Test Catch Hypothetical Business Bugs?

A powerful way to evaluate a test is imagining someone deliberately breaking production code and asking whether the test turns red. This is mutation testing thinking, without necessarily running a mutation tool.

| Hypothetical Faulty Change in `CheckoutService` | Test That Only Re-Reads Catalog Stub | Proper Test in Section 8 |
| --- | --- | --- |
| Drop multiplication by quantity; use unit price directly | Still green | Fails because total/charge is wrong |
| Accidentally add 1 to total amount | Still green | Fails because amount mismatches |
| Send currency `USD` instead of `VND` | Still green | Fails on payment/receipt verification |
| Hardcode `orderId` to `ORD-X` | Still green | Fails because `orderId` is wrong |
| Skip calling payment gateway | Still green | Fails on missing verification |
| Skip publishing receipt | Still green | Fails on missing verification |
| Remove quantity validation | Still green | Needs dedicated validation test |
| Publish even after payment throws | Still green | Needs dedicated failure-path test |

This table shows **a single meaningful test does not have to catch every bug**. The happy-path test protects the contracts it asserts; error paths need corresponding tests.

### Pick Meaningful Mutants

Good mutants are changes with business consequences: wrong money, wrong order ID, skipped notification, sending notifications when payment fails. There is no need to write tests solely to distinguish two helper implementations yielding the same valid result.

## 10. Broad Stub to Let the SUT Proceed, Tight Verification at the Boundary

A test can configure payment with exact parameters:

~~~java
when(payments.charge("ORD-101", 3_750L, "VND"))
    .thenReturn("PAY-101");
~~~

This approach is **not wrong**. If code calls with another amount, the stubbing will not match or strict stubbing flags a mismatch. However, when a test wants to separate **triggering the branch** from **verifying the contract**, it can use a sufficiently broad stub:

~~~java
when(payments.charge(
    anyString(), anyLong(), anyString()
)).thenReturn("PAY-101");
~~~

After invoking the **real service**:

~~~java
verify(payments).charge(
    "ORD-101", 3_750L, "VND"
);
~~~

Result: the stub allows the service to run, and verification catches all three critical parameters. This is especially helpful so a wrong amount does not accidentally stop the test with a harder-to-diagnose secondary error.

**Do not misunderstand:** broad stubbing does not replace exact verification. Writing only `when(payments.charge(anyString(), anyLong(), anyString())).thenReturn(...)` and then asserting the receipt contains `paymentRef` lets wrong totals or currencies slip through.

### Argument Matcher Boundaries

`anyString()` does not match `null` in modern Mockito versions; thus broad stubs still have limits. When business logic allows or intends to simulate `null`, pick the contract-appropriate matcher. Never use `any()` just to get a green test.

## 11. When Is Asserting Output Enough, and When Must You Verify?

There is no rule forcing every test to both `assertEquals` and `verify`. Choose according to what needs protection:

| Behavior | Preferred Check | Why |
| --- | --- | --- |
| Calculation function with return value | Assert output | It is the public contract |
| Service sends payment request | Verify arguments at payment port | Side effect not necessarily fully visible in output |
| Service persists a transaction | Check fake/repository state or verify save | Depends on test level |
| Do not send email when payment fails | Verify no interactions with publisher | **Absence** of side effect is the contract |
| Map DTO from request to event | Verify event/payload or capture | Outbound payload is the contract |
| Call internal helper | Usually do not verify | Not an externally observable boundary |
| Setters/getters on mocked data objects | Usually should not mock | Use real value objects |

**Do not absolutize "`verify` is testing implementation details."** Verifying a charge command at a side-effecting port is a very valuable check. The problem is **verifying things outside the contract** or verifying calls made by the test itself.

## 12. Validation Tests: Do Not Stub What Will Not Be Called

The `quantity = 0` branch must stop before calling any dependency:

~~~java
@Test
void invalidQuantityDoesNotContactDependencies() {
    CheckoutRequest request =
        new CheckoutRequest("ORD-101", "SKU-BOOK", 0);

    assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(request)
    );

    verifyNoInteractions(catalog, payments, publisher);
}
~~~

This is a meaningful test because:

1. The real SUT is invoked with bad input.
2. The test checks the exception belonging to the validation contract.
3. The test protects against unintended side effects.

**No need** to create `when(catalog.findQuote(...)).thenReturn(...)`: if validation works, the catalog is never called. Extra stubbing can trigger strict-stubbing warnings and mislead readers into thinking the test needs the catalog to execute the error branch.

### Counterexample

~~~java
@Test
void badValidationTestOnlyChecksMockDefault() {
    CatalogPort catalog = mock(CatalogPort.class);

    assertNull(catalog.findQuote("UNKNOWN"));
}
~~~

Checking a mock's default `null` value has nothing to do with `CheckoutService` validation. It cannot catch the service accidentally calling payment when `quantity = 0`.

## 13. Missing Catalog Quote Test: Observe the SUT Branch

Catalog returning `null` is a **test condition**, not a result to verify against itself.

~~~java
@Test
void missingQuoteStopsBeforeCharging() {
    when(catalog.findQuote("SKU-MISSING"))
        .thenReturn(null);

    QuoteUnavailableException exception = assertThrows(
        QuoteUnavailableException.class,
        () -> service.checkout(new CheckoutRequest(
            "ORD-102", "SKU-MISSING", 1
        ))
    );

    assertEquals(
        "Quote unavailable: SKU-MISSING",
        exception.getMessage()
    );
    verify(catalog).findQuote("SKU-MISSING");
    verifyNoInteractions(payments, publisher);
}
~~~

These assertions fail if the SUT tries to charge payment even though the catalog lacks the product. By contrast, a test writing only:

~~~java
assertNull(catalog.findQuote("SKU-MISSING"));
~~~

merely repeats the `thenReturn(null)` stub.

If the port interface is designed to return `Optional<Quote>` instead of `null`, use **real** `Optional.empty()`/`Optional.of(...)` as fixture data and keep the test focused on how the SUT handles it.

## 14. Failed Payment Test: Verify Side Effect Did Not Occur

When the gateway throws `PaymentDeclinedException`, the current service must not publish a receipt:

~~~java
@Test
void declinedPaymentDoesNotPublishReceipt() {
    when(catalog.findQuote("SKU-BOOK"))
        .thenReturn(new Quote(
            "SKU-BOOK", 1_250L, "VND"
        ));

    when(payments.charge(
        "ORD-103", 2_500L, "VND"
    )).thenThrow(new PaymentDeclinedException("ORD-103"));

    PaymentDeclinedException exception = assertThrows(
        PaymentDeclinedException.class,
        () -> service.checkout(new CheckoutRequest(
            "ORD-103", "SKU-BOOK", 2
        ))
    );

    assertEquals(
        "Payment declined: ORD-103",
        exception.getMessage()
    );
    verify(payments).charge("ORD-103", 2_500L, "VND");
    verifyNoInteractions(publisher);
}
~~~

The test protects all three things: the service computes the right amount, propagates the payment error per the example contract, and does not send a success notification.

### Common Wrong Test with `thenThrow`

~~~java
PaymentPort payments = mock(PaymentPort.class);
when(payments.charge("ORD-103", 2_500L, "VND"))
    .thenThrow(new PaymentDeclinedException("ORD-103"));

assertThrows(
    PaymentDeclinedException.class,
    () -> payments.charge("ORD-103", 2_500L, "VND")
);
~~~

This test only proves **Mockito threw the stubbed exception**. It does not prove the service stops publishing or handles errors properly. To have value, the call inside `assertThrows` must run the **real SUT**.

## 15. Matchers: Too Broad Causes False Passes, Too Tight Causes Fragile Failures

Matchers relate directly to the "re-testing your mock" pitfall.

**Too broad:**

~~~java
verify(payments).charge(
    anyString(), anyLong(), anyString()
);
~~~

This check proves a call occurred with three arguments of matching types, yet misses wrong amounts or wrong currencies.

**Tight to the contract:**

~~~java
verify(payments).charge(
    "ORD-101", 3_750L, "VND"
);
~~~

Or using `eq(...)` to illustrate matcher usage:

~~~java
verify(payments).charge(
    eq("ORD-101"), eq(3_750L), eq("VND")
);
~~~

**Overly tight:**

~~~java
verify(publisher).publish(same(expectedReceipt));
~~~

If the SUT constructs a new record with identical content, `same` requires the exact same *instance* and can fail even though the business contract holds. Because `CheckoutReceipt` is a record with value equality, use:

~~~java
verify(publisher).publish(expectedReceipt);
~~~

### Matcher Selection Rules

- Literals or `eq` for `orderId`, `amount`, `currency` when that is business data needing mismatch detection.
- `argThat` when the contract is a predicate on an object rather than the whole object.
- `ArgumentCaptor` when you want to assert multiple fields with clear failure messages.
- `any/anyString/anyLong` for non-target fields **when an appropriate oracle exists elsewhere**.
- Avoid `same` unless object identity itself is contractual.
- When using a matcher for one parameter of a method, per Mockito rules, all remaining parameters must also use matchers.

## 16. `ArgumentCaptor`: Capture SUT-Generated Data, Not Test-Passed Fixtures

A captor is meaningful when observing a payload **the SUT actually passed to a dependency**. In the success test:

~~~java
ArgumentCaptor<CheckoutReceipt> captor =
    ArgumentCaptor.forClass(CheckoutReceipt.class);

CheckoutReceipt result = service.checkout(
    new CheckoutRequest("ORD-101", "SKU-BOOK", 3)
);

verify(publisher).publish(captor.capture());

CheckoutReceipt sent = captor.getValue();
assertNotNull(sent);

assertAll(
    () -> assertEquals("ORD-101", sent.orderId()),
    () -> assertEquals("SKU-BOOK", sent.sku()),
    () -> assertEquals(3, sent.quantity()),
    () -> assertEquals(3_750L, sent.totalCents()),
    () -> assertEquals("VND", sent.currency()),
    () -> assertEquals("PAY-101", sent.paymentReference())
);
assertEquals(result, sent);
~~~

This snippet assumes Arrange already stubbed catalog/payment as in section 8. It requires importing `org.mockito.ArgumentCaptor` and JUnit/Mockito static imports. The captor captures **the receipt sent by the service**, unlike calling `publisher.publish(expected)` directly in the test just to read it back with a captor.

### Do Not Capture Only to Assert a Value the Test Passed In

Meaningless example:

~~~java
CheckoutReceipt expected = new CheckoutReceipt(
    "ORD-101", "SKU-BOOK", 3,
    3_750L, "VND", "PAY-101"
);

publisher.publish(expected);
verify(publisher).publish(captor.capture());
assertEquals(expected, captor.getValue());
~~~

No SUT, no business transformation, no independent oracle. A captor becomes a quality tool only when the observed call originates from **real code**.

## 17. A Test Double Is Not the System Under Test

In a checkout unit test, roles are typically:

~~~text
Real CheckoutService
    |-- mock CatalogPort (stub quote)
    |-- mock PaymentPort (stub receipt/reference)
    |-- mock ReceiptPublisher (verify side effect)
~~~

Alternatives can also fit:

- **Handwritten stub:** a `CatalogPort` returning a fixed quote without needing verification.
- **Fake:** an in-memory repository holding real state to assert saved data.
- **Mock:** a payment gateway to verify no incorrect charges happen.
- **Spy:** an object mostly using real behavior, selectively observing or overriding behavior; use cautiously because real methods can execute during stubbing.

**There is no rule that "the more you mock, the better the isolation."** Mocking the very class under test eliminates the exact logic that needs testing.

### Counterexample: Mocking the SUT

~~~java
CheckoutService service = mock(CheckoutService.class);

CheckoutReceipt expected = new CheckoutReceipt(
    "ORD-1", "SKU-BOOK", 1,
    1_250L, "VND", "PAY-1"
);

when(service.checkout(any(CheckoutRequest.class)))
    .thenReturn(expected);

assertEquals(
    expected,
    service.checkout(new CheckoutRequest(
        "ORD-1", "SKU-BOOK", 1
    ))
);
~~~

Even though the method name is `checkout`, **`CheckoutService`'s implementation does not run**. The test only checks the SUT's own stub, so it cannot detect bugs in `CheckoutService.checkout`.

## 18. When the SUT Is Purely an Adapter/Delegator, `verify` Can Be the Right Oracle

Do not misread this lesson as "every test using only `verify` is meaningless." Some classes have the primary responsibility of **forwarding commands to a dependency**; in those cases, the right outbound call is the observable output.

Example handler that simply forwards normalized requests:

~~~java
package example.quality;

interface AuditSink {
    void write(String eventType, String orderId);
}

final class AuditHandler {
    private final AuditSink sink;

    AuditHandler(AuditSink sink) {
        this.sink = sink;
    }

    void orderCreated(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException(
                "Missing orderId"
            );
        }
        sink.write("ORDER_CREATED", orderId.trim());
    }
}
~~~

Meaningful test:

~~~java
@Test
void delegatesNormalizedAuditEvent() {
    AuditSink sink = mock(AuditSink.class);
    AuditHandler handler = new AuditHandler(sink);

    handler.orderCreated("  ORD-101  ");

    verify(sink).write("ORDER_CREATED", "ORD-101");
}
~~~

The test **does not call `sink.write` itself**; the real handler does. The call to `AuditSink` is the handler's contract, so verification is a strong check.

You can add a blank-input test: `assertThrows(...)` on `handler.orderCreated(" ")` and `verifyNoInteractions(sink)`.

### Principle

Interaction-based testing is valuable when **the interaction is the SUT's responsibility**. It is meaningless when the interaction is triggered by the test itself or only checks that mock getters return stubbed values.

## 19. Strict Stubbing and Coverage Do Not Automatically Create Quality

`MockitoExtension` typically provides strict stubbing to help catch unused stubs or parameter mismatches.

That helps:

~~~java
// If a validation test does not call catalog,
// this stub is unused and may trigger a warning.
when(catalog.findQuote("SKU-BOOK"))
    .thenReturn(new Quote("SKU-BOOK", 1_250L, "VND"));
~~~

Yet strictness **does not write your oracle for you**. A test that merely calls the stubbed mock can have zero unused stubbings while still being completely worthless for the production feature.

Similarly:

- High line coverage only proves code ran, not that expected values are right.
- Branch coverage shows which branches executed, without replacing assertions.
- The number of `verify` calls is not a quality metric.
- A test passing once does not prove it is non-flaky or refactor-resilient.
- `lenient()` should not be enabled just to hide unnecessary stubs.
- `verifyNoMoreInteractions(...)` only fits when **no other interaction** is genuinely contractual; using it everywhere easily locks tests to implementation details.

### Self-Check with Three Questions

1. If you replace the implementation with a broken version while keeping mock stubs identical, does the test turn red?
2. If you remove the entire Act section calling the SUT, does the test still pass?
3. Did this expected value come from business requirements, or was it copied straight from `thenReturn`?

If question 1 is "no," question 2 is "yes," or question 3 is "just copied from the stub," the test risks testing mocks instead of the SUT.

## 20. Test Data and Expected Values Must Have Clear Origins

A good test chooses data that exposes bugs:

~~~text
SKU-BOOK
Unit price: 1,250 cents
Quantity:   3
Currency:   VND
Total:      3,750 cents
~~~

Choosing `quantity = 1` arbitrarily is risky: with 1, a mutant that forgets to multiply by quantity still returns the right number. Picking `3` separates right from wrong clearly.

### Avoid Computing Expected Values with the Same Algorithm as the SUT

If the goal is catching multiplication bugs, do not obtain expected values from `service` itself or a helper the SUT uses:

~~~java
long expected = pricingHelper.computeTotal(
    quote.unitPriceCents(), request.quantity()
);
~~~

If the SUT uses the same buggy helper, both actual and expected can be equally wrong while the test passes.

Use easily verified literals or an independent calculation from the contract:

~~~java
assertEquals(3_750L, actual.totalCents());
~~~

### Do Not Assert Only Data Copied Directly from a Mock

A test asserting only `actual.paymentReference() == "PAY-101"` passes through the stub while letting wrong amounts and currencies slip past. Choose an oracle tied to SUT logic:

~~~java
assertEquals(3_750L, actual.totalCents());
verify(payments).charge(
    "ORD-101", 3_750L, "VND"
);
~~~

For money, time, or collections, use real JDK value objects and compare per contract. For example, `BigDecimal.equals` is scale-sensitive whereas `compareTo` compares numeric value: pick the right assertion instead of merely echoing stubbed objects.

## 21. Anti-Patterns and Fixes Table

| Anti-Pattern | Why the Test Is Weak | Fix |
| --- | --- | --- |
| Stub mock then assert mock returns stub | Production code does not run | Call real SUT and assert output |
| Test calls mock itself then `verify` | Only verifies the test's own action | Let SUT call mock via dependency injection |
| Mock SUT itself then stub method under test | Implementation is replaced | Mock dependencies only |
| Capture argument test passed itself | Captor only reads fixture | Capture payload created by SUT |
| Assert only `paymentReference` from stub | Misses wrong amount/currency | Assert total, verify payment request |
| `verify(anyString(), anyLong())` for business fields | Catches "was called" but not "right money" | Literal/`eq`/`argThat` per contract |
| `same` for value-semantic DTOs | Fails when refactor creates equivalent new instance | `equals`/`eq` |
| Stub every dependency even in validation tests | Unused stubs, unclear test intent | Stub only the exercised branch |
| Verify every helper or getter call count | Locks implementation details | Verify important side effects/ports |
| Enable `lenient()` to hide unused stubs | Loses warning signal | Remove or fix setup |
| Test only passes with `quantity=1` | Cannot detect omitted multiplication | Choose data distinguishing right/wrong |
| Expected calls the same production helper | Non-independent oracle | Determine expected from requirements |
| Test exceptions by calling mock directly | Only tests `thenThrow` | `assertThrows` on the SUT |
| Look only at line coverage | Does not evaluate assertion strength | Think of faulty business mutants; strengthen oracle |

## 22. Workflow to Review and Upgrade a Weak Test

When encountering a Mockito test of uncertain value, use a short workflow:

1. **Mark the SUT.** Find `new CheckoutService(...)` or a real framework-injected instance. If the SUT is `mock(...)`, revisit immediately.
2. **Bracket Arrange.** List `when(...).thenReturn`, `doThrow`, fake data. This is setup, not test verification.
3. **Bracket Act.** Find the line calling a production method. If Act only calls a mock, the test is likely circular.
4. **Bracket Assert.** Classify each assertion: SUT output, mutated state, SUT-initiated interaction, or stub echo?
5. **Restate the contract in one sentence.** E.g. "three items at unit price 1,250 must charge 3,750 VND."
6. **Pick discriminating data.** Quantity greater than 1, distinct SKUs, distinct currencies; avoid data where mutants and right code match.
7. **Choose minimal observation points.** Assert the receipt and verify the payment command; avoid checking every helper.
8. **Add risk-covering branches.** Invalid quantity, missing quote, declined payment, no publish.
9. **Try imaginary mutants.** Drop multiplication, swap currency, drop publish, publish before payment.
10. **Check refactor resilience.** Renaming helpers, merging mappers, creating new DTO instances should not fail tests when the contract holds.
11. **Clean unused stubs.** Strict stubbing is a helpful signal; tests only need fixtures relevant to the chosen branch.
12. **Read the test name as a promise.** A name like `chargesCalculatedTotalAndPublishesReceipt` must be proven by assertions, not just claimed in the name.

### Transformation Example

**Before:**

~~~java
when(catalog.findQuote("SKU-BOOK"))
    .thenReturn(new Quote("SKU-BOOK", 1_250L, "VND"));

assertEquals(
    1_250L,
    catalog.findQuote("SKU-BOOK").unitPriceCents()
);
~~~

**After (in section 8's fixture):**

~~~java
when(catalog.findQuote("SKU-BOOK"))
    .thenReturn(new Quote("SKU-BOOK", 1_250L, "VND"));

when(payments.charge(
    anyString(), anyLong(), anyString()
)).thenReturn("PAY-101");

CheckoutReceipt actual = service.checkout(
    new CheckoutRequest("ORD-101", "SKU-BOOK", 3)
);

assertEquals(3_750L, actual.totalCents());
verify(payments).charge("ORD-101", 3_750L, "VND");
~~~

The improvement is not more lines of code; it is **executing the SUT and having an oracle capable of catching production bugs**.

## 23. Practice Exercises

**Exercise A — Find the circle.** With `when(catalog.findQuote("A")).thenReturn(quote)` then `assertEquals(quote, catalog.findQuote("A"))`, what is the test proving? Which object is missing?

**Exercise B — Fake SUT.** A test uses `CheckoutService service = mock(CheckoutService.class)`, stubs `service.checkout(...)` to return a receipt, then asserts the receipt. Why does the test fail to protect checkout logic?

**Exercise C — Discriminating data.** Choose unit price 1,250, quantity 3. Write an assertion that detects the mutant `total = unitPriceCents`.

**Exercise D — Who made the verify call?** `publisher.publish(expected)` sits inside the test right before `verify(publisher).publish(expected)`. How do you verify that production code actually publishes?

**Exercise E — Stub and verify.** Stub payment broadly enough to return `PAY-101`, then after Act verify exact amount/currency. Explain why stub and oracle should remain two distinct concepts.

**Exercise F — Validation branch.** Quantity 0 must not call any dependency. Write `assertThrows` on the service and `verifyNoInteractions` for the three mocks; is stubbing the catalog needed?

**Exercise G — Missing catalog quote branch.** Stub `catalog.findQuote("MISSING")` to return `null`. Write a test checking the service throws `QuoteUnavailableException` and neither charges nor publishes.

**Exercise H — Payment failure.** Stub payment to throw an exception. Write a test ensuring the service does not publish. Why is calling the payment mock directly inside `assertThrows` meaningless?

**Exercise I — Matchers.** A test uses `verify(payments).charge(anyString(), anyLong(), anyString())`. What business discrepancies can slip through? How should you fix the matchers?

**Exercise J — Captor.** Capture `CheckoutReceipt` sent to `ReceiptPublisher`. Which method must be called before `verify(publisher).publish(captor.capture())` for the test to be meaningful?

**Exercise K — Delegator.** `AuditHandler.orderCreated(" ORD-1 ")` translates into `sink.write("ORDER_CREATED", "ORD-1")`. Why can a test with only `verify(sink)` still be good?

**Exercise L — Mutation matrix.** For a test asserting only `paymentReference`, list four faulty changes it can miss. Add the necessary oracle for each change.

**Exercise M — Strict stubbing.** A validation test stubs catalog and payment even though the service stops at the input check. Why is removing unused stubs better than enabling `lenient()`?

**Exercise N — Refactoring.** A service is refactored from constructing `CheckoutReceipt` directly to calling a mapper while output data stays identical. Which kind of assertions should stay green, and which verifications are brittle?

### Answer Key Hints

| Exercise | Target Point |
| --- | --- |
| A | Only tests Mockito stub behavior; missing the real SUT |
| B | Real `checkout` method never executes |
| C | Assert `3_750L`; mutant forgetting multiplication returns 1,250 |
| D | Call `service.checkout(...)` so the SUT produces the invocation |
| E | Stub sets conditions; verify checks the amount/currency contract |
| F | `assertThrows` on SUT and `verifyNoInteractions`; no stubbing needed |
| G | Assert exception and forbid interactions with payment/publisher |
| H | `assertThrows` must run the SUT; verify publisher is not called |
| I | Wrong `orderId`, `amount`, `currency`; verify literals/`eq` per contract |
| J | Configure fixture then run real SUT before capturing |
| K | Delegation is the handler's observable responsibility |
| L | Wrong total, wrong currency, wrong order, missing publish; assert/verify accordingly |
| M | Unused stubs obscure intent; `lenient` suppresses useful warnings |
| N | Output equality stays green; unnecessary helper/constructor verifications break easily |

## 24. Pre-Merge Quality Checklist

- [ ] The SUT in the test is a real object, not a mock of the method under test.
- [ ] The test has an **Act step calling the SUT**; it does not just call mocks in Assert.
- [ ] Stubs only set input conditions for the branch under test.
- [ ] Expected values are derived from business requirements, not copied from `thenReturn`.
- [ ] At least one assertion can detect deviations in SUT behavior.
- [ ] Test data distinguishes right code from likely mutants.
- [ ] Primary assertions observe contractual outputs/state or side effects.
- [ ] `verify` checks only calls **made by the SUT**, not calls made directly by the test.
- [ ] Value objects/records/JDK collections are not mocked when real objects are simpler.
- [ ] Matchers are tight enough for `orderId`, `amount`, `currency`, or critical business fields.
- [ ] `same` is not used when value equality suffices.
- [ ] Captors are used only after the SUT actually triggers the invocation.
- [ ] Error-branch tests verify forbidden side effects **did not occur**.
- [ ] Dependencies that validation never calls are not stubbed.
- [ ] I understand strict stubbing and coverage do not replace an oracle.
- [ ] I do not verify helpers, getters, or non-contractual invocation counts.
- [ ] Tests stay green after valid implementation refactorings.
- [ ] A clear faulty change in business logic turns at least one test red.
- [ ] If a class is strictly delegating, interaction verification checks proper delegation.
- [ ] Each test name describes what is asserted, not just the prepared stubs.

### References

- [Mockito — Official documentation and examples](https://site.mockito.org/)
- [Mockito API — Stubbing, verification, argument matchers](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [Mockito API — ArgumentCaptor](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentCaptor.html)
- [Mockito JUnit Jupiter — MockitoExtension](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/org.mockito.junit.jupiter/org/mockito/junit/jupiter/MockitoExtension.html)
- [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/)
- [Martin Fowler — Test Double](https://martinfowler.com/bliki/TestDouble.html)

---

**Key takeaway:** **A stub is how you set up conditions, not business evidence.** A test that only confirms a mock returns declared values or verifies calls made by the test itself can stay green forever without protecting a single line of production logic. Run the **real SUT**, derive expected values from an independent contract, assert outputs/state, and verify important side effects. A valuable test turns red when business logic breaks, yet stays green when the implementation is validly refactored.
