# jMock: Matching, Cardinality, and Interaction Sequences

> **Other Tools and Legacy Code — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> In long-lived Java projects, unit tests may use **jMock** instead of Mockito. Both libraries isolate dependencies with test doubles, but they express expectations differently: jMock describes **which invocations are accepted or required**, how many times they are allowed, argument data, and ordering across invocations via `Mockery` and `Expectations`. This lesson focuses on three core capabilities: **argument matching**, **cardinality constraints**, and **interaction sequence verification**. It also shows when to use a mock, stub, or fake, and how to translate your thinking from jMock to Mockito without creating tests that break on refactoring.

## 1. Why Understand jMock in a Mockito Practice Module?

A Java codebase can contain different kinds of tests:

- New tests written with JUnit Jupiter and `Mockito.mock(...)`, `when(...)`, `verify(...)`.
- Legacy tests using **jMock 2**, with `Mockery`, `Expectations`, and `assertIsSatisfied()`.
- Other tests using EasyMock or hand-written fakes.
- Production classes still using the same interfaces such as `InventoryPort`, `PaymentPort`, and `AuditPort`.

To work safely in a legacy codebase, you need to understand **what contract a test proves**, not just recognize method names. jMock often expresses the **collaboration protocol** between the SUT and its dependencies quite strictly: which method is called, how many times, with which parameters, and at what step. This is an advantage when order and correctness of external effects genuinely matter, but it is also a source of brittle tests if every internal call is locked down.

### Core Terms Throughout This Lesson

| Term | In This Lesson |
| --- | --- |
| **SUT — System Under Test** | The **real** business class called by the test, e.g., `CheckoutService`. |
| **Mock** | An object created by jMock to record and match invocations against expectations. |
| **Stubbing** | Preparing a response, e.g., `will(returnValue(...))` or `will(throwException(...))`. |
| **Matcher** | A rule for accepting arguments, such as value equality or a string prefix. |
| **Cardinality** | A rule specifying how many times a call is allowed/required, e.g., `oneOf`, `exactly(2)`, `allowing`. |
| **Sequence** | An ordering constraint across expectations, potentially spanning multiple mocks in the same `Mockery`. |
| **State machine** | Constraining invocations based on state using `States`, `when(...)`, and `then(...)`. |
| **Fake** | A simplified stateful implementation, useful when final state matters more than individual invocations. |

**Main objective:** run the **real SUT**, verify return values with JUnit, and use jMock only to describe dependency constraints that truly belong to the contract.

## 2. The jMock Mental Model: Expectations First, Behavior Second

A typical jMock test has this structure:

```java
Mockery context = new Mockery();
PriceCatalog catalog = context.mock(PriceCatalog.class);

context.checking(new Expectations() {{
    oneOf(catalog).priceOf("BOOK");
    will(returnValue(new BigDecimal("125.00")));
}});

// Act: real service injected with catalog.
BigDecimal result = sut.calculate("BOOK");

assertEquals(new BigDecimal("125.00"), result);
context.assertIsSatisfied();
```

This is a **structural example**, not a complete test file: `PriceCatalog` and `sut` are assumed to be defined in a hypothetical application. Section 9 provides a self-contained Java 17 + JUnit 5 test.

The steps:

1. **Create `Mockery`**: the environment managing related mocks and expectations.
2. **Create mocks from the context**: `context.mock(Interface.class)` returns a test double.
3. **Declare expectations**: `context.checking(new Expectations() {{ ... }})` records invocation rules.
4. **Call the real SUT**: the SUT calls the mocks along normal Java execution paths.
5. **Assert business outcomes**: verify the SUT's returned data or exceptions.
6. **`context.assertIsSatisfied()`**: confirm that required expectations were met.

### Timeline Diagram

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant M as Mockery
    participant S as Real SUT
    participant P as PriceCatalog mock
    T->>M: mock(PriceCatalog.class)
    T->>M: checking(new Expectations {...})
    Note over M,P: Record matchers, counts, Actions, Sequences
    T->>S: calculate("BOOK")
    S->>P: priceOf("BOOK")
    P-->>S: 125.00 per returnValue
    S-->>T: calculated result
    T->>T: assertEquals / assertAll
    T->>M: assertIsSatisfied()
    M-->>T: PASS or unsatisfied expectation
```

### Fundamental Difference from EasyMock

jMock **does not have a separate `replay(mock)` step** like EasyMock. Expectations are established when calling `context.checking(...)`; subsequent calls to mocks are handled according to the active expectations. Do not copy EasyMock's `replay/verify` syntax assuming it belongs to jMock.

### Fundamental Difference from Mockito

Mockito typically reads:

```java
when(catalog.priceOf("BOOK"))
        .thenReturn(new BigDecimal("125.00"));

BigDecimal result = sut.calculate("BOOK");

assertEquals(new BigDecimal("125.00"), result);
verify(catalog).priceOf("BOOK");
```

In jMock, `oneOf(catalog).priceOf("BOOK")` itself declares that the invocation is **required once**, and `assertIsSatisfied()` enforces it. In Mockito, stubbing and calling `verify` on an invocation are two separate intents.

## 3. What Are `Mockery` and `Expectations`?

### `Mockery`

`Mockery` stores the mocks, expectations, sequences, and states declared by the test:

```java
import org.jmock.Mockery;

Mockery context = new Mockery();
InventoryPort inventory =
        context.mock(InventoryPort.class);
PaymentPort payment =
        context.mock(PaymentPort.class);
```

In a standard setup, jMock 2 mocks **interfaces** most conveniently. For concrete classes, final classes, or behaviors with heavy constructors, mocking capability depends on the mock object/imposteriser mechanism and the jMock/JVM version. Do not try to mock a complex infrastructure class just because it exists; prefer **small interfaces/adapters** injected into the SUT through its constructor.

### `Expectations`

`Expectations` is the DSL for recording constraints:

```java
import org.jmock.Expectations;

context.checking(new Expectations() {{
    oneOf(inventory).reserve("ORD-11", "BOOK", 2);
    will(returnValue(true));

    oneOf(payment).charge(
            "ORD-11", new BigDecimal("250.00"));
    will(returnValue("PAY-11"));
}});
```

**Why `{{ ... }}`?** It is an anonymous subclass of `Expectations` with an **instance initializer**, often called *double-brace initialization*. It allows direct access to DSL methods like `oneOf` and `will` inside the block.

Because it is a Java anonymous inner class, local variables referenced inside must be **final or effectively final**. In the full example, collaborators are fields of the test class to keep the syntax readable. Do not use double-brace initializers indiscriminately in production code; here it is the DSL style built by jMock.

### One Mock, One Meaningful Name

If there are two mocks of the same interface:

```java
Gateway primary = context.mock(
        Gateway.class, "primary-gateway");

Gateway backup = context.mock(
        Gateway.class, "backup-gateway");
```

Naming helps make error messages readable when an expectation is violated. A mock's name is only for diagnostics; it does not alter dependency injection, request routing, or gateway priority.

### Scope of `Mockery`

Use **a fresh context for each test**, and do not share mutable expectations across tests:

```java
@BeforeEach
void setUp() {
    context = new Mockery();
    inventory = context.mock(InventoryPort.class);
    payment = context.mock(PaymentPort.class);
}
```

Never create a `static` context shared across an entire suite. Doing so lets expectations and state from earlier tests affect later tests, especially under parallel execution.

## 4. Cardinality: Invocation Count as Part of the Contract

Each expectation describes **method/arguments** and the **allowed or required count**. jMock provides common options:

| jMock DSL | Meaning | When to Use |
| --- | --- | --- |
| `oneOf(mock).method(...)` | Exactly one matching invocation. | One charge with the right payment ID/order. |
| `exactly(2).of(mock).method(...)` | Exactly two invocations. | A clearly defined two-attempt policy. |
| `atLeast(1).of(mock).method(...)` | At least one time. | A required event that may legitimately repeat. |
| `atMost(2).of(mock).method(...)` | At most two times, possibly zero. | A retry cap, without requiring any call. |
| `between(1, 3).of(mock).method(...)` | Between one and three times. | Called at least once, with a bounded number of attempts. |
| `allowing(mock).method(...)` | Allows 0 to many matching invocations. | Stubbing read-only data without locking query count. |
| `never(mock).method(...)` | Forbids matching invocations. | Prohibiting sending a success receipt in an error branch. |
| `ignoring(mock)` | Accepts any calls to a mock, usually with default actions. | Auxiliary dependencies that genuinely need no observation. |

These DSL constructs can substantially change how strict a test is. Choose based on the **actual contract**, not a gut feeling that "more assertions are better."

### `oneOf` and `exactly(1)`

```java
context.checking(new Expectations() {{
    oneOf(payment).refund("PAY-11");
}});
```

is equivalent in required count to:

```java
context.checking(new Expectations() {{
    exactly(1).of(payment).refund("PAY-11");
}});
```

If the method is called **zero times**, `context.assertIsSatisfied()` reports an unsatisfied expectation. If called **more than the allowed count**, jMock typically reports an unexpected invocation when it occurs.

### `atMost(2)` Does Not Require Any Call

A common DSL trap:

```java
atMost(2).of(retryPort).retry("REQ-1");
```

If `retry(...)` is never called, the expectation can still pass because **0 ≤ 2**. If the business rule requires at least one attempt, use `between(1, 2)` or `atLeast(1)` according to policy.

### `atLeast(1)` Does Not Bound the Maximum Count

If a dependency has an expensive side effect such as `charge`/`refund`, `atLeast(1)` can accidentally permit two or three calls. For **charging money**, you should define real retry/idempotency policies; in a simple unit test, `oneOf` or an appropriate exact constraint is generally safer.

### `allowing` Does Not Prove the Method Was Called

```java
allowing(catalog).unitPrice("BOOK");
will(returnValue(new BigDecimal("125.00")));
```

This expectation allows the SUT to call catalog 0, 1, or many times. If the SUT ignores the catalog completely and returns a hard-coded constant, `assertIsSatisfied()` **will not catch the missing catalog invocation**. Therefore, the test must **assert business output** driven by the stubbed data, and use `oneOf` if calling the catalog is genuinely mandatory.

### `never` vs. "No Expectation Declared"

With standard jMock mocks, an invocation that matches no allowed expectation can fail immediately. Thus, in an error branch, **declaring no expectation** for payment can be enough to forbid charging.

```java
context.checking(new Expectations() {{
    oneOf(inventory).reserve("ORD-11", "BOOK", 2);
    will(returnValue(false));
    // No expectation for payment.
}});
```

`never(payment).charge(...)` makes the prohibition more explicit when the mock has other permissive expectations. However, do not layer `never` on top of an overly broad `allowing` for the same invocation without understanding how jMock selects expectations; minimize overlap so the contract stays easy to analyze.

## 5. Cardinality and Refactoring Brittleness

Suppose a `PricingService` fetches a price twice to compute two items. Initially the test writes:

```java
exactly(2).of(catalog).unitPrice("BOOK");
will(returnValue(new BigDecimal("125.00")));
```

After refactoring, the SUT consolidates the two lookups into one query and reuses the result, and the total remains correct. The test above fails because the **read count** changed.

Questions to ask:

1. **Does the price lookup count belong to the contract?** If not, use `allowing` or a fake catalog and assert the total.
2. **Is there a rate-limit or per-request billing risk?** If so, a call-count cap might genuinely be needed.
3. **Does the call have financial side effects?** Charging should not be casually allowed to repeat just to keep a test green.
4. **Is `exactly(2)` recording current implementation rather than a business requirement?** If so, the test breaks needlessly.

### Recommendation Matrix

| Collaborator Type | Typically Appropriate Strictness | Rationale |
| --- | --- | --- |
| Catalog reading immutable data in a request | `allowing` + output assertion, or a fake. | Read count does not necessarily matter. |
| Payment gateway | `oneOf` or exact count per retry protocol. | External effects are critical. |
| Success event publisher | `oneOf` if single-orchestration exactly-once is required. | Avoid missing or duplicating within a single call. |
| Logger/debug telemetry | Can be ignored, or use fake/log capture if truly needed. | Do not lock down log details. |
| Rate-limited retry API | `between(1, max)` or specific count. | Retry limit policy is explicitly stated. |
| Notification port disallowed in error branch | No expectation or `never`. | Prevent wrong side effects. |

**Note:** `oneOf(payment).charge(...)` in a single SUT invocation does not prove exactly-once semantics in a distributed system. If transactions can be retried after timeouts, you need idempotency keys, durable state, and proper integration tests.

## 6. Argument Matching: Literals, `equal`, and Hamcrest Matchers

jMock uses **Hamcrest matchers** to express argument acceptance rules.

Suppose:

```java
interface CatalogPort {
    BigDecimal priceOf(String sku);
}

interface AuditPort {
    void event(String type, String orderId);
}
```

You can write an expectation with a literal:

```java
context.checking(new Expectations() {{
    oneOf(catalog).priceOf("BOOK");
    will(returnValue(new BigDecimal("125.00")));
}});
```

Or explicitly with a matcher:

```java
context.checking(new Expectations() {{
    oneOf(catalog).priceOf(with(equal("BOOK")));
    will(returnValue(new BigDecimal("125.00")));
}});
```

Inside `Expectations`, the `with(...)` DSL method takes a matcher and returns a correctly typed placeholder so jMock can record the constraint. `equal(...)` expresses value comparison.

### Commonly Useful Matchers

| Matcher | Interpretation | When to Use |
| --- | --- | --- |
| Literal `"BOOK"` | Matches exact expected value. | SKU or command code must be exact. |
| `with(equal("BOOK"))` | Equality comparison. | Consistent syntax alongside other matchers. |
| `with(any(String.class))` | Accepts an argument of the specified type. | Only the data type matters; content is determined elsewhere. |
| `with(org.hamcrest.Matchers.startsWith("ORD-"))` | String starts with prefix. | Generated ID has a known prefix but unpredictable suffix. |
| `with(org.hamcrest.Matchers.notNullValue())` | Must not be `null`. | Contract requires a non-null object. |
| `with(org.hamcrest.Matchers.equalTo(expected))` | Equality via Hamcrest. | DTO `record`/value object with appropriate `equals`. |
| Custom Hamcrest matcher | Checks multi-field invariants. | No single simple expected object exists. |

**Do not broaden a matcher just to silence a mismatch failure.** If payment must charge the right `orderId`, `with(any(String.class))` can hide a bug where the SUT passes the wrong order.

### Combined Matcher Example

```java
import static org.hamcrest.Matchers.startsWith;

context.checking(new Expectations() {{
    oneOf(audit).event(
            with(equal("PAYMENT_CAPTURED")),
            with(startsWith("ORD-")));
}});
```

This allows `orderId` values starting with `ORD-`, while still requiring the exact event type. Combine it with output assertions if the SUT's exact `orderId` must remain consistent across other ports.

### Hamcrest Matchers Differ from Mockito Matchers

In Mockito:

```java
verify(audit).event(
        eq("PAYMENT_CAPTURED"),
        startsWith("ORD-"));
```

In jMock:

```java
context.checking(new Expectations() {{
    oneOf(audit).event(
            with(equal("PAYMENT_CAPTURED")),
            with(org.hamcrest.Matchers.startsWith("ORD-")));
}});
```

Names like `startsWith` can collide between `org.mockito.ArgumentMatchers` and `org.hamcrest.Matchers`. **Do not mix static imports** in the same class when illustrating both libraries. jMock requires Hamcrest matchers passed through `with(...)`; Mockito matchers have their own API and recording mechanism.

## 7. Matching Monetary Amounts: `BigDecimal.equals` vs. `compareTo`

This is a common trap when verifying payment requests:

```java
new BigDecimal("250.0")
        .equals(new BigDecimal("250.00")); // false
```

Both objects have the same numeric value but different scales. If the SUT produces `250.0` while the expectation requires `250.00` via `equals`, the test can fail.

### When Scale Belongs to the Contract

If the payment gateway requires an amount with exactly two decimal places, use a concrete expected value:

```java
oneOf(payments).charge(new ChargeRequest(
        "ORD-11", new BigDecimal("250.00"), "VND"));
will(returnValue("PAY-11"));
```

A `ChargeRequest` `record` uses `BigDecimal.equals`, so it will enforce scale as well.

### When Only Numeric Equality Is Needed

You can write a custom Hamcrest matcher comparing `compareTo(...) == 0`, or normalize data before constructing expected objects:

```java
BigDecimal expectedAmount =
        new BigDecimal("250.00");

boolean sameNumericValue =
        actualAmount.compareTo(expectedAmount) == 0;
```

This is a **contract-driven choice**, not a trick to make a test green. If scale matters to a financial API, do not relax matchers to the point of ignoring real formatting bugs.

## 8. Custom Matchers for Complex DTOs

When the SUT builds a multi-field command internally, you can use `Hamcrest TypeSafeDiagnosingMatcher` to verify it without tying to object identity.

Example data type:

```java
record ChargeRequest(
        String orderId,
        BigDecimal amount,
        String currency) { }
```

Matcher checking total numerically and fixed currency:

```java
import org.hamcrest.Description;
import org.hamcrest.TypeSafeDiagnosingMatcher;

final class ValidChargeMatcher
        extends TypeSafeDiagnosingMatcher<ChargeRequest> {

    @Override
    public void describeTo(Description description) {
        description.appendText(
                "charge request for ORD-11, amount 250, currency VND");
    }

    @Override
    protected boolean matchesSafely(
            ChargeRequest request,
            Description mismatchDescription) {

        boolean accepted = "ORD-11".equals(request.orderId())
                && request.amount() != null
                && request.amount().compareTo(
                        new BigDecimal("250.00")) == 0
                && "VND".equals(request.currency());

        if (!accepted) {
            mismatchDescription.appendText(
                    "was ").appendValue(request);
        }
        return accepted;
    }
}
```

Used in jMock:

```java
context.checking(new Expectations() {{
    oneOf(payments).charge(
            with(new ValidChargeMatcher()));
    will(returnValue("PAY-11"));
}});
```

The snippets above are **supplementary examples**; section 9 uses an exact `ChargeRequest` in the main test to keep code short and easy to run. Custom matchers are useful for numeric comparison, format checks, or multi-field invariants. They should not append to lists or mutate working state inside `matchesSafely`, because frameworks may call a matcher multiple times to test or describe mismatches.

### Do Not Treat Matchers as `ArgumentCaptor`

Mockito's `ArgumentCaptor` is frequently used after `verify` to **extract the actual argument** and assert multiple fields. jMock primarily states **argument constraints within the expectation**.

If you simply need to confirm the request has the exact expected content, `with(equal(expected))` or a clear diagnostic matcher usually suffices. If you genuinely need to retain a dynamically generated argument to cross-check against multiple outputs, design a dedicated fake/spy port or a controlled recording action. Do not create matchers with unpredictable side effects just to mimic capturing.

## 9. Complete Example: Java 17 + JUnit Jupiter + jMock 2

This example uses a standalone Java 17+ test class; it requires **JUnit Jupiter**, **jMock 2**, and a compatible Hamcrest version on the test classpath. It does not require a JUnit 4 runner or MockitoExtension.

### Business Requirements

A `CheckoutService` performs:

1. Request validation before any side effect.
2. Price lookup from the catalog.
3. If the price is invalid, fail and **do not charge**.
4. Compute total amount from quantity and unit price.
5. Send `ChargeRequest` to the payment gateway.
6. If the gateway declines, fail and **do not send a success email**.
7. If charging succeeds, send a receipt and return `Receipt`.

The test uses jMock to declare expectations on **the ports**; `CheckoutService` is the real object. `Sequence` appears **only in the test that has an ordering contract**.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.math.RoundingMode;

import org.jmock.Expectations;
import org.jmock.Mockery;
import org.jmock.Sequence;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CheckoutServiceJMockTest {

    interface CatalogPort {
        BigDecimal unitPrice(String sku);
    }

    interface PaymentPort {
        String charge(ChargeRequest request);
    }

    interface NotificationPort {
        void sendReceipt(
                String email, String orderId, String paymentId);
    }

    record CheckoutRequest(
            String orderId,
            String sku,
            int quantity,
            String email) { }

    record ChargeRequest(
            String orderId,
            BigDecimal amount,
            String currency) { }

    record Receipt(
            String orderId,
            BigDecimal total,
            String paymentId) { }

    static final class PaymentDeclinedException
            extends RuntimeException {
        PaymentDeclinedException(String message) {
            super(message);
        }
    }

    static final class CheckoutService {
        private final CatalogPort catalog;
        private final PaymentPort payments;
        private final NotificationPort notifications;

        CheckoutService(
                CatalogPort catalog,
                PaymentPort payments,
                NotificationPort notifications) {
            this.catalog = catalog;
            this.payments = payments;
            this.notifications = notifications;
        }

        Receipt checkout(CheckoutRequest request) {
            if (request == null
                    || request.orderId() == null
                    || request.orderId().isBlank()
                    || request.sku() == null
                    || request.sku().isBlank()
                    || request.quantity() <= 0
                    || request.email() == null
                    || request.email().isBlank()) {
                throw new IllegalArgumentException(
                        "invalid checkout");
            }

            BigDecimal unitPrice =
                    catalog.unitPrice(request.sku());

            if (unitPrice == null || unitPrice.signum() < 0) {
                throw new IllegalStateException(
                        "invalid catalog price");
            }

            BigDecimal total = unitPrice.multiply(
                    BigDecimal.valueOf(request.quantity()))
                    .setScale(2, RoundingMode.HALF_UP);

            ChargeRequest charge = new ChargeRequest(
                    request.orderId(), total, "VND");

            String paymentId = payments.charge(charge);
            if (paymentId == null || paymentId.isBlank()) {
                throw new IllegalStateException(
                        "missing payment reference");
            }

            notifications.sendReceipt(
                    request.email(),
                    request.orderId(),
                    paymentId);

            return new Receipt(
                    request.orderId(), total, paymentId);
        }
    }

    private Mockery context;
    private CatalogPort catalog;
    private PaymentPort payments;
    private NotificationPort notifications;
    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        context = new Mockery();

        catalog = context.mock(CatalogPort.class, "catalog");
        payments = context.mock(PaymentPort.class, "payments");
        notifications = context.mock(
                NotificationPort.class, "notifications");

        sut = new CheckoutService(
                catalog, payments, notifications);
    }

    static CheckoutRequest validRequest() {
        return new CheckoutRequest(
                "ORD-11", "BOOK", 2,
                "buyer@example.test");
    }

    static ChargeRequest expectedCharge() {
        return new ChargeRequest(
                "ORD-11",
                new BigDecimal("250.00"),
                "VND");
    }

    @Test
    void successMustChargeAndSendReceiptInOrder() {
        // All expectations in this sequence are checked
        // in the recorded order across mocks of the same context.
        Sequence flow = context.sequence("checkout-flow");

        context.checking(new Expectations() {{
            oneOf(catalog).unitPrice("BOOK");
            will(returnValue(new BigDecimal("125.00")));
            inSequence(flow);

            oneOf(payments).charge(expectedCharge());
            will(returnValue("PAY-11"));
            inSequence(flow);

            oneOf(notifications).sendReceipt(
                    "buyer@example.test", "ORD-11", "PAY-11");
            inSequence(flow);
        }});

        // ACT: run real business code.
        Receipt actual = sut.checkout(validRequest());

        // ASSERT: verify output independently of interactions.
        assertAll("receipt",
                () -> assertEquals(
                        "ORD-11", actual.orderId()),
                () -> assertEquals(
                        new BigDecimal("250.00"), actual.total()),
                () -> assertEquals(
                        "PAY-11", actual.paymentId())
        );

        // jMock verifies required expectations occurred.
        context.assertIsSatisfied();
    }

    @Test
    void invalidInputMustNotCallExternalPorts() {
        // No expectations declared; any invocation
        // to these mocks is unexpected.
        CheckoutRequest invalid = new CheckoutRequest(
                "ORD-11", "BOOK", 0,
                "buyer@example.test");

        IllegalArgumentException error =
                assertThrowsExactly(
                        IllegalArgumentException.class,
                        () -> sut.checkout(invalid));

        assertEquals("invalid checkout", error.getMessage());
        context.assertIsSatisfied();
    }

    @Test
    void invalidPriceStopsBeforePayment() {
        context.checking(new Expectations() {{
            oneOf(catalog).unitPrice("BOOK");
            will(returnValue(null));
        }});

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.checkout(validRequest()));

        assertEquals(
                "invalid catalog price", error.getMessage());

        // No expectations for payments/notifications:
        // SUT must not call them in this branch.
        context.assertIsSatisfied();
    }

    @Test
    void declinedPaymentMustNotSendReceipt() {
        PaymentDeclinedException declined =
                new PaymentDeclinedException("card declined");

        context.checking(new Expectations() {{
            oneOf(catalog).unitPrice("BOOK");
            will(returnValue(new BigDecimal("125.00")));

            oneOf(payments).charge(expectedCharge());
            will(throwException(declined));

            // Forbid sending receipt in error branch.
            never(notifications).sendReceipt(
                    "buyer@example.test", "ORD-11", "PAY-11");
        }});

        PaymentDeclinedException actual = assertThrows(
                PaymentDeclinedException.class,
                () -> sut.checkout(validRequest()));

        assertSame(declined, actual);
        context.assertIsSatisfied();
    }

    @Test
    void multiplePriceLookupsAllowedButOnlyOneCharge() {
        // Allows 0..n price lookups: use when lookup count
        // is not part of the contract.
        context.checking(new Expectations() {{
            allowing(catalog).unitPrice("BOOK");
            will(returnValue(new BigDecimal("125.00")));

            oneOf(payments).charge(expectedCharge());
            will(returnValue("PAY-11"));

            oneOf(notifications).sendReceipt(
                    "buyer@example.test", "ORD-11", "PAY-11");
        }});

        Receipt result = sut.checkout(validRequest());

        assertEquals(
                new BigDecimal("250.00"), result.total());

        // oneOf still forces critical effects to occur.
        context.assertIsSatisfied();
    }

    @Test
    void missingPaymentIdStopsBeforeEmail() {
        context.checking(new Expectations() {{
            oneOf(catalog).unitPrice("BOOK");
            will(returnValue(new BigDecimal("125.00")));

            oneOf(payments).charge(expectedCharge());
            will(returnValue(""));
        }});

        IllegalStateException failure = assertThrows(
                IllegalStateException.class,
                () -> sut.checkout(validRequest()));

        assertEquals(
                "missing payment reference",
                failure.getMessage());

        context.assertIsSatisfied();
    }
}
```

### Reading Each Test by Contract

| Scenario | Required Expectations | Forbidden Calls | Public Assertion |
| --- | --- | --- | --- |
| Success | Price lookup, charge, send email; all in `Sequence`. | No unexpected invocations. | Receipt matches ID, total, payment ID. |
| Invalid validation | No expectations. | All dependency interactions. | Exact `IllegalArgumentException`. |
| Null price | One price lookup. | Payment and notification. | `IllegalStateException` with meaningful message. |
| Gateway declined | Lookup price then attempt charge. | Sending receipt. | Correct exception type and exact stubbed instance. |
| Price read count unimportant | `allowing` catalog lookup; charge/email required. | Charge/email with wrong args or excess calls. | Correct total amount. |
| Blank payment ID | Price lookup and charge with exact request. | Sending email. | Missing payment reference error. |

**These are unit tests of business logic**, not tests checking whether `returnValue` returns the stubbed data. The real SUT multiplies quantity by price, constructs `ChargeRequest`, handles invalid prices and payment IDs, and sends email on the success branch.

### Why Not Mock `CheckoutService` Itself?

If `CheckoutService` were a mock with an expectation for `checkout(...)`, the validation rules, total calculation, and stopping before sending email would **not run**. Mock the **dependency ports**, inject them into the real SUT, and assert outputs.

### Why Doesn't `context.assertIsSatisfied()` Replace JUnit Assertions?

It ensures interaction expectations were met. However, if the SUT returns a `Receipt` with the wrong total while still calling payment with the right request, jMock will not automatically detect the mistake in the returned object. Tests need `assertAll(...)` or specific assertions.

## 10. `Sequence`: Expressing Protocol Order Across Multiple Mocks

A strong feature of jMock is building a **sequence** and placing expectations from **multiple collaborators** into the same sequence:

```java
Sequence sequence = context.sequence("payment-before-notice");

context.checking(new Expectations() {{
    oneOf(payments).charge(expectedCharge());
    will(returnValue("PAY-11"));
    inSequence(sequence);

    oneOf(notifications).sendReceipt(
            "buyer@example.test", "ORD-11", "PAY-11");
    inSequence(sequence);
}});
```

If the SUT calls notification **before** payment, the notification expectation is not yet in turn and jMock can report an unexpected invocation. This protects the rule "do not confirm payment before the gateway succeeds."

### Should Every Invocation Go into a `Sequence`?

No. If reading the catalog and recording metrics can swap order without affecting business logic, do not put them into the same sequence. Focus on milestones that truly carry ordering constraints:

```text
1. Verify prerequisites
2. Issue payment request
3. Only after charge succeeds, send success notification
```

Avoid locking down helper order such as `formatCurrency`, `buildCorrelationId`, or logging unless it is part of the public contract.

### Multiple Independent Sequences

If a service has two independent event streams, you can declare two sequences:

```java
Sequence paymentFlow = context.sequence("payment-flow");
Sequence auditFlow = context.sequence("audit-flow");
```

Place each expectation only in its relevant sequence. If a single combined order is truly required, put those milestones into the same sequence rather than assuming two independent sequences synchronize order with each other.

### `Sequence` vs. Mockito `InOrder`

| Point | jMock `Sequence` | Mockito `InOrder` |
| --- | --- | --- |
| When configured | Inside `context.checking(new Expectations() {{ ... }})` before Act. | Usually verifies invocations **after Act**. |
| Meaning | Specifies the permitted order of expectations in the protocol. | Checks recorded invocation history in a chosen order. |
| Scope | Can span multiple mocks in the same `Mockery`. | Can span multiple Mockito mocks in one `InOrder`. |
| Strictness | Early out-of-order invocations can be rejected immediately. | Out-of-order calls are detected during verification. |
| Brittleness risk | Putting non-contract helpers into the sequence. | Verifying every implementation detail and excess invocation. |

Both should be used **sparingly**: only where order matters for business correctness or safety.

## 11. `States`: Pre/Post Constraints via State

A `Sequence` describes linear order. Yet some protocols only require **state conditions**, without imposing a total order across every method.

For example: only after `reserve` succeeds can `charge` run; only after `charge` succeeds can `notify` run. jMock can express this with `States`:

```java
import org.jmock.States;

States lifecycle = context.states("checkout")
        .startsAs("new");

context.checking(new Expectations() {{
    oneOf(workflow).reserve("ORD-11");
    when(lifecycle.is("new"));
    then(lifecycle.is("reserved"));

    oneOf(workflow).charge("ORD-11");
    when(lifecycle.is("reserved"));
    then(lifecycle.is("charged"));

    oneOf(workflow).notifyCustomer("ORD-11");
    when(lifecycle.is("charged"));
    then(lifecycle.is("notified"));
}});
```

`workflow` is a hypothetical interface with three `void` methods: `reserve`, `charge`, `notifyCustomer`. Those states belong to the **mock expectation engine** and do not synchronize automatically with a database or the SUT's domain state.

### Difference Between `Sequence` and `States`

- **Sequence**: constrains expectation order, suited to a clear linear chain of steps.
- **States**: constrains validity using *state predicates*, suited to protocols with multiple branches or multiple invocations allowed between milestones.

If business logic has three linear steps and simply needs ordering, `Sequence` is usually shorter and easier to read. Use `States` when there is a **specific state machine** to model, not just because the framework supports it.

### Do Not Use Mock States to Claim Real System State

When `then(lifecycle.is("charged"))` executes, it updates **jMock's expectation state**, not proof that a transaction committed at the gateway. If you need to prove data is durable, use integration/contract tests or a fake store asserted by recorded behavior.

## 12. When the Same Method Has Multiple Expectations

For instance, a gateway checks status multiple times:

```java
context.checking(new Expectations() {{
    oneOf(status).read("REQ-1");
    will(returnValue("PENDING"));

    oneOf(status).read("REQ-1");
    will(returnValue("DONE"));
}});
```

When expectations share the same method and parameters, be **careful about how jMock selects expectations**. Do not assume that writing two identical lines guarantees responses are emitted in sequence in every case; expectation organization, counts, and matching rules can influence behavior.

### Making Response Order Explicit When Order Matters

Use a sequence with two identically signed expectations to make intent explicit:

```java
Sequence polling = context.sequence("polling");

context.checking(new Expectations() {{
    oneOf(status).read("REQ-1");
    will(returnValue("PENDING"));
    inSequence(polling);

    oneOf(status).read("REQ-1");
    will(returnValue("DONE"));
    inSequence(polling);
}});
```

This intentionally models a scenario that **must poll twice in sequence**. If the goal is simply "once completed, return `DONE`," an `allowing(status).read("REQ-1")` stub with a stable value or a fake state machine can be easier to understand.

### Risks of Overlapping Matchers

```java
allowing(status).read(with(any(String.class)));
will(returnValue("UNKNOWN"));

oneOf(status).read("REQ-1");
will(returnValue("DONE"));
```

If one invocation can match multiple expectations, expectation selection order/strategy becomes critical and the test becomes hard to read. Avoid unnecessary overlap:

- Separate fallback stubs from required expectations using a small abstraction.
- Choose more specific matchers where possible.
- Do not add `allowing(any(...))` just to dodge unexpected calls.

The key is that **each invocation in the contract should have one unambiguous expectation**.

## 13. `never(...)` and Prohibiting Effects on Error Branches

With an SUT that produces side effects such as `charge`, `release`, or sending email, tests must check not only what **must happen**, but also what **must not happen**.

Example of validation failure:

```java
CheckoutRequest invalid = new CheckoutRequest(
        "ORD-11", "BOOK", 0, "buyer@example.test");

assertThrowsExactly(
        IllegalArgumentException.class,
        () -> sut.checkout(invalid));

context.assertIsSatisfied();
```

No expectations are declared. With standard jMock mocks, an unexpected invocation causes an error; asserting the exact exception type prevents accidentally accepting a mock error instead of a validation error.

In a declined-payment scenario:

```java
context.checking(new Expectations() {{
    oneOf(catalog).unitPrice("BOOK");
    will(returnValue(new BigDecimal("125.00")));

    oneOf(payments).charge(expectedCharge());
    will(throwException(new PaymentDeclinedException("declined")));

    never(notifications).sendReceipt(
            "buyer@example.test", "ORD-11", "PAY-11");
}});
```

The `never` expectation explicitly states **do not send a success receipt** on this branch.

**Watch the scope:** `never(notifications).sendReceipt(...)` matches only the specified arguments; a `sendReceipt(...)` call with different arguments must also be prohibited if the requirement is "do not send any receipt." On a default jMock mock with no expectations for other invocations, such a call would also be rejected as unexpected; however, if `ignoring(notifications)` or a broad `allowing` was used, review the policy so nothing slips through.

## 14. `allowing` and `ignoring`: Convenient, Yet Able to Hide Signals

### Controlled `allowing`

```java
context.checking(new Expectations() {{
    allowing(catalog).unitPrice("BOOK");
    will(returnValue(new BigDecimal("125.00")));
}});
```

Reasonable when the catalog is a **test data source** and lookup count is not part of the contract. However, without business-result assertions, the test might not prove the SUT actually used the right price.

### `ignoring` Relaxes an Entire Mock

```java
context.checking(new Expectations() {{
    ignoring(telemetry);
}});
```

Better suited to debug/telemetry ports whose behavior does not matter to the current test. For `PaymentPort`, `InventoryPort`, or `NotificationPort`, ignoring all calls is dangerous: the SUT could issue unintended transactions while the test stays green.

### Reducing Brittleness Without "Allowing Everything"

If `CatalogPort` simply returns prices but a mock expectation breaks on a caching refactor:

1. Confirm that the lookup count genuinely does not belong to the contract.
2. Switch the lookup to `allowing` for the specific SKU.
3. Keep `oneOf` for side-effecting charges or events.
4. Assert monetary results and payment requests.
5. Do not use `ignoring(payment)` to "simplify" a payment protocol.

## 15. Matcher Mismatch vs. Missing Call

jMock can fail at two points:

1. **The SUT calls a disallowed method/argument**: the error occurs immediately when that invocation hits the mock.
2. **The SUT fails to call a required method**: only at `context.assertIsSatisfied()` is the expectation reported as unsatisfied.

For example:

```java
oneOf(catalog).unitPrice("BOOK");
will(returnValue(new BigDecimal("125.00")));
```

If the SUT calls `unitPrice("PEN")`, that is an **unexpected invocation**. If the SUT never calls the catalog because it took a different branch, the `oneOf` expectation remains unsatisfied and `assertIsSatisfied()` fails.

### Error-Reading Workflow

- Identify **which mock** was violated.
- Read the actual method and arguments.
- Read the expected literal/matcher/cardinality.
- Check whether the SUT sent wrong arguments or **Arrange recorded the wrong expectation**.
- Check `Sequence` ordering if the method is right but arrived too early.
- Check `States.when(...)` if the invocation is invalid in the current state.
- Do not relax to `any(String.class)` or `ignoring(mock)` before understanding the mismatch.

If the program is supposed to normalize SKUs to uppercase, the test must decide whether the contract is `"vip"` or `"VIP"`. Loosening the matcher to accept both is not automatically good: it can hide an input-normalization bug in the SUT.

## 16. Comparing jMock, EasyMock, and Mockito

| Requirement | jMock 2 | EasyMock | Mockito |
| --- | --- | --- | --- |
| Create mock | `context.mock(Port.class)` | `createMock(Port.class)` | `mock(Port.class)` / `@Mock`. |
| Define response | `oneOf(port).read(...); will(returnValue(x));` | `expect(port.read(...)).andReturn(x)` | `when(port.read(...)).thenReturn(x)`. |
| Failure from dependency | `will(throwException(ex))` | `andThrow(ex)` | `thenThrow(ex)`. |
| Required once `void` method | `oneOf(port).send(...)` | Call `send(...)` in record mode then `expectLastCall()` | `verify(port).send(...)` after Act. |
| `replay` phase? | No separate `replay`. | **Yes**, mandatory mode switch. | No. |
| Verify expectations | `context.assertIsSatisfied()` | `verify(mock)` | `verify(mock).method(...)`. |
| Cardinality | `oneOf`, `exactly`, `between`, `allowing`, `never`. | `once`, `times`, `atLeastOnce`, `anyTimes`. | `times`, `atLeast`, `atMost`, `never`. |
| Matchers | Hamcrest via `with(...)` inside `Expectations`. | EasyMock argument matchers in record mode. | `ArgumentMatchers` at stubbing/verify. |
| Ordering | `Sequence`, occasionally `States`. | Strict mock/control. | `InOrder`. |
| "Undeclared call" strictness | Usually treated as unexpected unless permissive expectation exists. | Standard mock usually rejects; nice mock may ignore. | Default mocks can return defaults; verify when needed. |
| Testing focus | Interaction contract declared upfront. | Record → replay → verify. | Stubbing upfront, assertions/verification afterward. |

All three have their place. **Do not mix objects from one framework with verification APIs from another**: a jMock mock is not automatically a Mockito mock that `Mockito.verify(mock)` can operate on.

### Example: Same Contract, Three Ways of Expressing It

jMock:

```java
context.checking(new Expectations() {{
    oneOf(payment).charge("ORD-11", amount);
    will(returnValue("PAY-11"));
}});
```

EasyMock:

```java
expect(payment.charge("ORD-11", amount))
        .andReturn("PAY-11");
replay(payment);
```

Mockito:

```java
when(payment.charge("ORD-11", amount))
        .thenReturn("PAY-11");
// After calling the real SUT:
verify(payment).charge("ORD-11", amount);
```

These snippets only **illustrate equivalent intent** for a two-argument API. In the runnable example in section 9, `PaymentPort.charge` takes `ChargeRequest`; do not mix signatures directly across snippets.

## 17. jMock in Legacy Code Testing: Keep or Migrate to Mockito?

The decision depends on goals, costs, and risks:

| Situation | Sensible Approach |
| --- | --- |
| Existing jMock tests are clear, stable, and protect critical contracts. | No mandatory rewrite just to unify syntax. |
| Fixing a small business bug in the SUT. | Add tests following the module's current convention; do not rewrite the whole test suite unprompted. |
| Many tests lock down internal methods/helpers with huge sequences. | Review the contract; reduce expectations, use fakes, or shift tests toward outcomes. |
| Team is gradually adopting Mockito for new code. | Migrate tests when touching an area for clear reasons; avoid mixing APIs inside one test. |
| A legacy class is hard to inject dependencies into. | Prefer extracting interfaces/constructor injection; partial mocks are a risky temporary workaround. |
| Tests depend on real threading/transactions. | Neither jMock nor Mockito proves concurrency or infrastructure transactions on its own. |

### When Migrating Tests, Preserve What Is Proven

Do not mechanically translate:

```java
allowing(catalog).unitPrice("BOOK");
will(returnValue(price));
```

into:

```java
when(catalog.unitPrice("BOOK")).thenReturn(price);
verify(catalog).unitPrice("BOOK");
```

Because jMock's `allowing` permits **0 or more** calls, adding Mockito's default `verify` (**requiring exactly one** call) **changes the test contract**. A closer equivalent is stubbing without enforcing call-count verification, then asserting the SUT's output.

Similarly, `oneOf(payment).charge(...)` usually corresponds to stubbing (if a return value is needed) **and** verifying once after Act in Mockito. `Sequence` should become `InOrder` **only for milestones that truly belong to the contract**.

## 18. Outcome Unit Tests vs. Interaction Verification

A test that only sets up:

```java
context.checking(new Expectations() {{
    oneOf(catalog).unitPrice("BOOK");
    will(returnValue(new BigDecimal("125.00")));
}});
```

and then directly calls `catalog.unitPrice("BOOK")` mainly tests the mocking library. A business test needs:

```java
Receipt result = sut.checkout(validRequest());

assertAll("receipt",
        () -> assertEquals("ORD-11", result.orderId()),
        () -> assertEquals(
                new BigDecimal("250.00"), result.total()),
        () -> assertEquals("PAY-11", result.paymentId())
);

context.assertIsSatisfied();
```

**Two complementary perspectives:**

- **Public outcome assertions** prove the SUT produces the right values or errors.
- **Interaction expectations** prove required effects across dependency ports occurred with the right data, counts, and order.

If you only care about the calculated total, a fake catalog can be more stable than jMock cardinality. If you must guarantee "charge only after a valid price," mocks with a sequence are valuable.

## 19. Common Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| SUT calls an undeclared dependency and fails immediately. | Unexpected invocation. | Compare method/arguments with expectations; if the effect is valid, update the contract intentionally. |
| `assertIsSatisfied()` reports remaining expectations. | Required `oneOf` or `exactly` was not called enough times. | Remove unnecessary expectations or fix the business branch per requirements. |
| Test passes even though the SUT never called catalog. | Used `allowing` or `atMost` whose minimum is 0. | Assert output; choose `oneOf` if calling is mandatory. |
| Test breaks when query count changes. | `exactly(n)` locked a non-contract detail. | Use `allowing` or a fake for read-only collaborators. |
| Email sent on wrong branch goes undetected. | `ignoring(notifications)` or overly broad matcher. | Remove permissive expectations on critical side effects. |
| Right method arrives too early. | `inSequence(...)` or `States.when(...)` does not permit it yet. | Check ordering contract; do not drop constraints that genuinely matter. |
| Numerically equal `BigDecimal` fails to match. | `equals` considers scale. | Choose comparison matching contract and DTO type. |
| Test uses Mockito matchers inside jMock. | The two matcher DSLs are incompatible. | Use Hamcrest via `with(...)` in jMock. |
| Test does not use the mock it created. | SUT instantiates dependencies with `new` or injects wrong instance. | Use constructor injection and pass the object returned by `context.mock(...)`. |
| Using `Sequence` for all helpers. | Test over-specification. | Reserve sequences for business milestones. |
| One mock shared across multiple tests. | Invocation history and expectations leak. | Create fresh `Mockery` and mocks in `@BeforeEach`. |
| Async test asserts satisfaction too early. | Task has not finished running. | Await future/latch or inject a test executor; test concurrency separately. |

### Do Not Fix a Mismatch by Immediately Switching to `allowing(any(...))`

If the SUT actually sends the wrong payment ID, changing:

```java
oneOf(payment).charge(
        with(equal(expectedCharge)));
```

to:

```java
allowing(payment).charge(
        with(any(ChargeRequest.class)));
```

might turn the test green while erasing an important contract. Instead, inspect the mismatch log to determine whether **test setup is wrong** or **the SUT has a bug**.

## 20. A Redesign Example: Replacing an Overly Strict Mock with a Fake

Suppose business code just needs to look up prices by SKU and does not care about call counts. A small fake:

```java
interface CatalogPort {
    BigDecimal unitPrice(String sku);
}

final class InMemoryCatalog implements CatalogPort {
    private final Map<String, BigDecimal> prices;

    InMemoryCatalog(Map<String, BigDecimal> prices) {
        this.prices = Map.copyOf(prices);
    }

    @Override
    public BigDecimal unitPrice(String sku) {
        return prices.get(sku);
    }
}
```

Requires imports for `java.util.Map` and `java.math.BigDecimal`. In the test:

```java
CatalogPort catalog = new InMemoryCatalog(
        Map.of("BOOK", new BigDecimal("125.00")));
```

The real SUT still executes, without any lookup cardinality expectation. The test can focus on `Receipt` and `PaymentPort`—where financial interactions matter more.

**Do not use fakes for everything just because they are convenient.** An overly simplistic payment fake cannot reproduce timeouts, idempotency, or settlement states. Choose test doubles by contract and test layer.

## 21. Async, Multithreading, and `Mockery` Lifecycle

jMock does not automatically make interactions deterministic when the SUT runs background work. If a service submits a task and the test immediately calls:

```java
context.assertIsSatisfied();
```

expectations may remain unmet because the task has not executed yet, even though the SUT is correct.

### Approaches

1. **If only testing orchestration**, inject an `Executor` and use a manual executor to run callbacks at controlled moments.
2. **If using `CompletableFuture`**, wait for completion via `join` or `get(timeout, unit)` before asserting satisfaction.
3. **If genuinely testing concurrency**, use `CountDownLatch`, `Future`, timeouts, and an appropriate threading policy.
4. Consult jMock's threading policy APIs such as `org.jmock.lib.concurrent.Synchroniser` if the project uses jMock across threads. Synchronizing the expectation engine **does not prove business state is thread-safe**.
5. Do not mutate expectations/mocks while worker threads are calling them unless your setup supports concurrent mutation.
6. Do not use `Thread.sleep(100)` to guess whether a task ran; the test remains flaky.

Separate **logic testing** from **real multithreaded protocol testing**. A mock receiving the expected invocations does not prove data is race-free or that transaction contexts propagate across threads.

## 22. Notes on JUnit 5 and End-of-Test Verification

You can use `@AfterEach`:

```java
@AfterEach
void assertMockerySatisfied() {
    context.assertIsSatisfied();
}
```

This is a reasonable choice to avoid forgetting verification. However:

- If a JUnit assertion fails mid-test, an extra verification during cleanup can produce a **second failure**, cluttering the report.
- For tests expecting exceptions, catch the right error type and inspect the exception before finishing.
- With asynchronous tasks, ensure **tasks have completed** before `@AfterEach` runs.
- If a test intentionally uses a different `Mockery`, check the right context.

In this lesson, tests call `context.assertIsSatisfied()` explicitly after assertions so learners see the full cycle without relying on a specialized extension.

### Do Not Mix JUnit 4 Runners with JUnit 5

Some legacy jMock documentation uses JUnit 4 runners or rules. This lesson's examples use **JUnit Jupiter `org.junit.jupiter.api.Test` and `@BeforeEach`**, so do not copy `@RunWith(...)` from JUnit 4. When upgrading old tests, verify library versions and actual integrations; do not assume runner/extension names correspond between JUnit 4 and JUnit 5.

## 23. Checklist for Choosing Matchers, Cardinality, and Sequences

1. **Read the business contract** before writing expectations.
2. **Use the real SUT**, mocking injected dependency ports.
3. **Create a fresh `Mockery` per test** and use the exact references returned by `context.mock(...)`.
4. **Define responses only for the branch under test**, without setting up every failure mode at once.
5. **Use literals/`equal` when parameters must be exact**, instead of swapping in `any` to bypass mismatches.
6. **For DTOs, prefer `record`/value objects with proper equality** or Hamcrest matchers with clear diagnostics.
7. **Choose `oneOf` for mandatory single-occurrence effects**, especially charges/events.
8. **Distinguish `atMost` from `atLeast`**: one allows 0, while the other can leave the maximum unbounded.
9. **Reserve `allowing` for optional invocations**, typically data reads; assert outputs to confirm the data actually took effect.
10. **Never `ignoring` ports with critical side effects**.
11. **Use `Sequence` only when ordering is required**, without locking down every helper.
12. **Use `States` when there is a real state protocol**, not to replace SUT state.
13. **Avoid overlapping matchers/expectations** that let one invocation match multiple rules.
14. **Assert public outcomes and exceptions with JUnit**, not relying solely on `assertIsSatisfied()`.
15. **Call `context.assertIsSatisfied()` after Act** once required invocations have had a chance to execute.
16. **For async code, wait for task completion before verification**.
17. **When refactoring**, preserve contract requirements rather than every internal query count.
18. **Never mix jMock APIs with Mockito or EasyMock** on the same mock.
19. **When switching frameworks**, re-evaluate cardinality/ordering semantics rather than translating methods mechanically.
20. **Leave real DB/gateway verification to integration tests**, because mock interactions do not confirm external commits.

## 24. Practice Exercises

### Exercise 1 — One or Multiple Price Lookups?

Write a test for an order of two `BOOK` items. The first version uses `oneOf(catalog).unitPrice("BOOK")`. Then assume the SUT optimizes with caching or queries the catalog twice while still computing the right total.

Decide: is lookup count part of the contract? If not, switch to `allowing(catalog).unitPrice("BOOK")` and keep the total assertion. If there is a request cap, keep the appropriate cardinality and explain why.

### Exercise 2 — Distinguishing `atMost` and `between`

A retry policy permits up to three attempts **and requires at least one attempt**. Write the right expectation:

```java
between(1, 3).of(retryPort).attempt("REQ-1");
```

Explain why `atMost(3)` is insufficient if the test must require an attempt.

### Exercise 3 — No Email After Failure

In the payment-declined test, intentionally make the SUT call `notifications.sendReceipt(...)`. Observe the unexpected invocation failure or violated `never` expectation. Then fix the SUT to send only on the success branch.

### Exercise 4 — Protecting Payment-Before-Notification Order

Put the `charge` and `sendReceipt` expectations into the same `Sequence`. Imagine the SUT sends email before charging and then charges. The test must catch the ordering error because it is a business constraint.

### Exercise 5 — Matcher for Monetary Amount

Construct a `ChargeRequest` with `BigDecimal("250.0")`. Write a matcher checking numeric value via `compareTo`, then explain why scale-sensitive equality can also be right if the API requires two decimal places.

### Exercise 6 — Migrating jMock `allowing` to Mockito

Convert a jMock `allowing(catalog)...will(returnValue(price))` test into Mockito `when(...).thenReturn(...)`. Do not add a mandatory single-call `verify(catalog)` when jMock previously allowed 0 or more calls. Keep the SUT outcome assertion to verify the result stays correct.

## 25. Self-Check Questions

**1. What is `Mockery` used for in jMock?**  
It manages mocks, expectations, and related sequences/states, and verifies required expectations via `assertIsSatisfied()`.

**2. Does jMock need `replay(...)` like EasyMock?**  
No. jMock uses `context.checking(...)` to declare expectations and processes subsequent invocations; there is no separate `replay` phase like EasyMock.

**3. How does `oneOf(mock).method(...)` differ from `allowing(mock).method(...)`?**  
`oneOf` requires exactly one matching invocation. `allowing` allows 0 or more invocations and does not itself prove the method was called.

**4. Does `atMost(2)` require the method to be called at least once?**  
No. It allows 0 calls as well. If you need at least once and at most twice, use `between(1, 2)`.

**5. Does `atLeast(1)` cap the maximum number of charges?**  
No. That is why it should not be the default for side-effecting ports like payments.

**6. Why can `with(any(String.class))` be dangerous for an order ID?**  
Because it accepts any string value, potentially hiding an SUT bug passing the wrong order ID. Use literals or equality when the ID must match exactly.

**7. Is `BigDecimal("250.0").equals(BigDecimal("250.00"))` true or false?**  
False because their scales differ. Choose comparison by `equals` or `compareTo` based on the contract.

**8. When should `Sequence` be used?**  
When milestones such as charging successfully before calling `sendReceipt` must occur in exact order. Do not use it to lock down unimportant internal helpers.

**9. Can a `Sequence` span multiple mocks?**  
Yes, provided the expectations of those mocks belong to the same `Mockery` and are placed into the same sequence.

**10. Does `States` replace database transactions or real state?**  
No. `States` controls which expectations are allowed in which mock states; it does not prove external data was committed.

**11. If the SUT fails to call a `oneOf` expectation, when does the test detect it?**  
Usually at `context.assertIsSatisfied()` when required expectations remain unmet.

**12. If the SUT calls a disallowed method, what happens?**  
jMock normally reports an unexpected invocation as soon as the call occurs.

**13. Is `ignoring(payment)` safe in a test where charging must not occur on a validation error?**  
No. It can ignore the very forbidden payment call. Use a mock with no permissive expectations for critical ports.

**14. Why does `allowing` not replace outcome assertions?**  
Because the SUT might not use the stub at all while the expectation still passes. You must assert business outputs that depend on that data.

**15. Can Mockito's `verify(...)` be used on a jMock mock?**  
Not by default. Each framework manages its own mocks and verification.

**16. Why do multiple expectations with overlapping matchers make tests hard to read?**  
One invocation can match multiple expectations. It becomes hard to predict which expectation is selected; minimize overlap.

**17. Does a jMock unit test prove money was collected or refunded by the real gateway?**  
No. It proves the call at the boundary. The real adapter/gateway requires integration or contract tests.

**18. Why should `@BeforeEach` create a fresh `Mockery`?**  
So each test is independent without sharing invocation history, expectations, or mutable state across tests.

**19. With `CompletableFuture`, should you call `assertIsSatisfied()` right after submitting the task?**  
Not if the task has not finished. Control the executor or wait for the future before verifying.

**20. When migrating from jMock to Mockito, should you add `verify` for every `allowing`?**  
No. That inadvertently changes "0 or more times" into "exactly once," altering the test contract.

**21. If a test just calls a mock directly to receive a `returnValue`, has it tested the SUT?**  
No. You must call the real SUT, assert business results, and use mocks only to isolate collaborators.

**22. What is the essence of jMock matchers, cardinality, and sequences?**  
They are three orthogonal axes: **which arguments are accepted, how many times an invocation occurs, and when it may occur relative to other invocations**. Constrain only the axes that are meaningful in the contract.

**Conclusion:** jMock 2 lets you describe high-level interactions with `Mockery` and `Expectations`. **Matchers** select the right arguments; **cardinality** such as `oneOf`, `exactly`, `between`, and `allowing` specifies counts; and **`Sequence`/`States`** control ordering or state conditions. Apply them to protect important business protocols, combine them with JUnit assertions on the **real SUT**, and avoid locking down every internal call. When working with Mockito in the same codebase, keep the boundaries between the two frameworks clear and preserve contract semantics during migration instead of translating syntax mechanically.
