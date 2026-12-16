# jMock: Declarative Expectations Model and the System Under Test

In the **Other Tools and Legacy Code** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module, we continue practicing **test doubles** to isolate dependencies in Java unit tests. The module focuses on Mockito—stubbing, argument matchers, `verify`, `ArgumentCaptor`, and distinguishing mocks, stubs, fakes, and spies—but when maintaining a legacy system, you may also encounter tests written with **jMock**.

jMock is a mock-object library for Java built around a central idea: before running the object under test (*system under test*, **SUT**), we **declare Expectations** for the collaborators that the SUT is allowed or required to call. jMock automatically matches invocations while the SUT executes; afterward, the test verifies that the required expectations were satisfied using `Mockery.assertIsSatisfied()`.

Unlike **EasyMock**, which has an explicit `replay(...)` step, jMock typically operates in the sequence **create context → declare expectations → run SUT → assertIsSatisfied**. Unlike idiomatic Mockito, which places `verify(...)` at the end to describe expected calls, jMock places most of the **interaction contract before the Act step**. These differences matter when reading, modifying, or migrating tests in a legacy codebase.

> **Key takeaway:** jMock verifies the contract of **how the SUT interacts with its collaborators**. It does not replace assertions on business results, and `assertIsSatisfied()` does not prove that a real database, message broker, or API performed I/O.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the roles of `Mockery`, `Expectations`, mock collaborators, and the real SUT in jMock.
2. Write expectations using `oneOf(...)`, `allowing(...)`, and `never(...)`, and configure responses with `will(returnValue(...))` or `will(throwException(...))`.
3. Use `context.checking(...)` **before running the SUT** and `context.assertIsSatisfied()` **after running the SUT**.
4. Distinguish **required** calls, **allowed** calls, and **forbidden** calls, including invocation counts and arguments.
5. Use `Sequence`/`inSequence(...)` only when interaction order belongs to the contract; use matchers or custom actions when inspecting data produced by the SUT.
6. Write JUnit 5 unit tests for a Java 17 SUT covering success, out-of-stock, invalid input, declined payment, and publisher failure branches.
7. Distinguish jMock from Mockito and EasyMock; recognize when overly strict expectations make tests brittle during refactoring.
8. Understand the scope of mocks: they do not prove external side effects, real network calls, or atomicity in asynchronous systems.

## 2. The SUT Is a Real Object; Collaborators Are Test Doubles

Consider an order checkout service:

```mermaid
flowchart TD
    T["JUnit 5 test"] --> S["CheckoutService<br/>Real SUT"]
    S --> I["InventoryPort<br/>jMock mock"]
    S --> P["PaymentGateway<br/>jMock mock"]
    S --> E["ReceiptPublisher<br/>jMock mock"]
    T -. "checking(Expectations)" .-> I
    T -. "assertIsSatisfied()" .-> P
    T -. "assert business result" .-> S
```

The roles must be clearly separated:

| Component | Role in Test | Why |
| --- | --- | --- |
| `CheckoutService` | **Real SUT** | Contains validation, total calculation, and the decision whether to publish a receipt. |
| `InventoryPort` | Mock collaborator, often used as a **stub** | Supplies in-stock/out-of-stock data per scenario. |
| `PaymentGateway` | Mock collaborator, fake payment response | Avoids calling the real payment system. |
| `ReceiptPublisher` | Mock collaborator with verifiable interaction | Publishing a receipt is a business side effect worth protecting. |
| `CheckoutCommand`, `CheckoutReceipt` | **Real data records** | Verified by value; no need to mock DTOs. |
| `Mockery` | Context managing mocks and expectations | Creates mocks, records expectations, and checks expectation satisfaction. |

**A mock is not the object under test.** If a test merely configures `inventory.hasStock(...)` to return `true` and then calls `inventory.hasStock(...)` directly to compare the result, the test only confirms what the test itself set up. We must call the **real `CheckoutService.checkout(...)`** to test a business decision.

jMock belongs to the **interaction-based testing** style. However, do not confuse "having interaction assertions" with "not needing state/result assertions." A successful test should protect both the return value **and** important side effects.

## 3. The Four Steps of jMock in a Test

A basic jMock 2.x test consists of four steps:

```java
import org.jmock.Expectations;
import org.jmock.Mockery;

// 1. Create a context and a mock of an interface.
Mockery context = new Mockery();
InventoryPort inventory = context.mock(InventoryPort.class);

// 2. Declare expectations BEFORE running the SUT.
context.checking(new Expectations() {{
    oneOf(inventory).hasStock("SKU-BAG", 2);
    will(returnValue(true));
}});

// 3. ACT: the real SUT is injected with mocks and executes the call.
// CheckoutService sut = ...;
// CheckoutReceipt result = sut.checkout(...);

// 4. Verify required expectations.
context.assertIsSatisfied();
```

This is a **syntax skeleton**, not a standalone test method because the SUT execution part is omitted. Key points to remember:

- `new Mockery()` creates a context managing the mocks for **one test run**.
- `context.mock(Interface.class)` creates a mock of a collaborator, usually an interface that can be proxied.
- `context.checking(new Expectations() {{ ... }})` **declares** the set of expectations. In jMock, the `{{ ... }}` syntax is an **instance initializer of an anonymous subclass** of `Expectations`, not "two levels of collections" and not a lambda.
- `oneOf(inventory).hasStock(...)` describes a required call. `will(returnValue(true))` describes the response when that call matches.
- `context.assertIsSatisfied()` verifies whether the **required** expectations were fully fulfilled.

There is no `replay(inventory)` step in this jMock pattern. With **EasyMock**, part of the expectation-declaration syntax looks somewhat similar, but you must call `replay(...)` to switch modes. With jMock, `Mockery.checking(...)` itself registers the expectations into the context; you run the SUT right after registering them.

### Note on the Double-Brace Syntax

For example:

```java
context.checking(new Expectations() {{
    oneOf(inventory).hasStock("SKU-BAG", 2);
    will(returnValue(true));
}});
```

The outer `{ ... }` defines an anonymous class extending `Expectations`; the inner `{ ... }` is an **instance initializer block**. Inside that block, methods such as `oneOf`, `allowing`, and `will` belong to jMock's DSL.

This structure differs from modern Java coding style, which generally avoids **double-brace initialization** for collections. Here it is syntax intentionally designed by jMock for its DSL and is not creating a `HashMap` or data list.

## 4. Expectations DSL: Required, Allowed, and Forbidden

jMock describes behavior through expectations before the SUT runs.

| Configuration | Main Meaning | Caution |
| --- | --- | --- |
| `oneOf(mock).method(args)` | Requires **one** matching call. | If the SUT does not call it, `assertIsSatisfied()` may report it missing; if called unexpectedly, it may fail immediately. |
| `exactly(2).of(mock).method(args)` | Requires **two** matching calls. | Use only when the exact count is part of the business contract. |
| `atLeast(1).of(mock).method(args)` | Requires at least one call. | Do not use to ignore repeated side-effecting calls if repetition is a bug. |
| `atMost(2).of(mock).method(args)` | Allows up to two calls. | Does not necessarily require any call to occur. |
| `between(1, 3).of(mock).method(args)` | Allows a range of calls according to the expectation. | Use when that range is genuinely meaningful. |
| `allowing(mock).method(args)` | Allows any number of matching calls with the configured response. | **Does not prove** the method was called. |
| `ignoring(mock)` | Allows interactions with a mock without detailed verification. | Can easily hide unwanted calls. |
| `never(mock).method(args)` | Forbids matching calls. | Needed only to state intent explicitly or control rules alongside other expectations. |

**By default, having no expectations does not mean "allow everything."** jMock generally treats any call that does not match an allowed expectation as an **unexpected invocation**. Therefore, in a test requiring "invalid input must not call inventory/payment/publisher," you simply declare no expectations for those mocks, run the SUT, and check the result/`assertIsSatisfied()`: an unexpected call will fail the test.

This differs from standard Mockito mocks: Mockito typically returns default answers for unstubbed calls and only verifies interactions if the test uses `verify(...)`. Do not directly apply Mockito's "unstubbed mocks can still be called" assumption to jMock.

### `oneOf` vs. `allowing`

Suppose the service must check inventory before charging payment:

```java
context.checking(new Expectations() {{
    oneOf(inventory).hasStock("SKU-BAG", 2);
    will(returnValue(true));
}});
```

If the SUT skips the inventory check, the required expectation is not satisfied. If a test only needs a gateway to return stable data and the lookup count **is not part of the contract**, you can choose:

```java
context.checking(new Expectations() {{
    allowing(inventory).hasStock("SKU-BAG", 2);
    will(returnValue(true));
}});
```

In the second approach, **the SUT might never call** `hasStock` and the expectation still would not be considered missing. Thus, choosing `allowing` versus `oneOf` directly determines **the level of guarantee provided by the test**.

For operations with side effects such as charging money, sending emails, or creating transactions, do not use `allowing` casually. If the contract is "charge only once," an expectation for **exactly one call** is valuable.

## 5. Java 17 SUT: Verifiable Checkout Rules

The running example uses Java 17 and JUnit Jupiter; the types below can be placed in separate files in the same package.

**Business contract of the example:**

1. `orderId` and `sku` must not be `null` or blank; `quantity` and `unitPriceVnd` must be positive.
2. When stock is insufficient, reject **before** calling payment and publisher.
3. Total amount is `quantity × unitPriceVnd`; use `Math.multiplyExact` to avoid silent `long` overflow.
4. If the payment gateway returns a `PaymentAuthorization` with `approved = true` and a non-`null`/non-blank ID, checkout succeeds.
5. If payment is declined or the response is invalid, **do not publish a success receipt**.
6. Both the published receipt and the returned result must contain the exact order ID, total amount, and authorization ID.
7. If the publisher throws a synchronous exception, the service does not return a success result. The payment call has already occurred; the test does not infer whether an external rollback happened.

```java
record CheckoutCommand(
        String orderId,
        String sku,
        int quantity,
        long unitPriceVnd) {}

record PaymentAuthorization(
        String authorizationId,
        boolean approved) {}

record CheckoutReceipt(
        String orderId,
        String sku,
        int quantity,
        long totalVnd,
        String authorizationId) {}

interface InventoryPort {
    boolean hasStock(String sku, int quantity);
}

interface PaymentGateway {
    PaymentAuthorization authorize(
            String orderId, long totalVnd);
}

interface ReceiptPublisher {
    void publish(CheckoutReceipt receipt);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException() {
        super("Payment declined");
    }
}

final class CheckoutService {
    private final InventoryPort inventory;
    private final PaymentGateway payments;
    private final ReceiptPublisher publisher;

    CheckoutService(
            InventoryPort inventory,
            PaymentGateway payments,
            ReceiptPublisher publisher) {
        this.inventory = inventory;
        this.payments = payments;
        this.publisher = publisher;
    }

    CheckoutReceipt checkout(CheckoutCommand command) {
        if (command == null
                || command.orderId() == null
                || command.orderId().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0
                || command.unitPriceVnd() <= 0) {
            throw new IllegalArgumentException("Invalid checkout");
        }

        if (!inventory.hasStock(
                command.sku(), command.quantity())) {
            throw new OutOfStockException(command.sku());
        }

        long totalVnd = Math.multiplyExact(
                (long) command.quantity(), command.unitPriceVnd());

        PaymentAuthorization authorization =
                payments.authorize(command.orderId(), totalVnd);

        if (authorization == null
                || !authorization.approved()
                || authorization.authorizationId() == null
                || authorization.authorizationId().isBlank()) {
            throw new PaymentDeclinedException();
        }

        CheckoutReceipt receipt = new CheckoutReceipt(
                command.orderId(),
                command.sku(),
                command.quantity(),
                totalVnd,
                authorization.authorizationId());

        publisher.publish(receipt);
        return receipt;
    }
}
```

The **real SUT** is `CheckoutService`. The three interfaces are boundaries replaced by jMock mocks. These records have value-based `equals` on their components, so expectations can be written with **real expected objects** instead of mocking records.

The example does not use a Spring context, database, or broker. It tests the service's logic and **the interactions the service requires** from its collaborators. If the real payment gateway handles timeouts, idempotency, or commits, separate adapter/integration tests are needed.

## 6. JUnit 5 and jMock: Manually Managed Lifecycle

jMock has different integration mechanisms across JUnit generations. With **JUnit Jupiter/JUnit 5**, the clearest approach that depends least on version-specific support modules is to create `Mockery` per test or in `@BeforeEach` and call `context.assertIsSatisfied()` **explicitly**.

Do not carry JUnit 4 annotations/runners verbatim from legacy code into JUnit 5 and assume they will work automatically. A runner like `@RunWith(...)` belongs to the JUnit 4 model; if a codebase uses a specialized jMock extension for JUnit Jupiter, verify that extension's version and behavior. This lesson uses **manual Mockery** so all key steps are visible in the test.

### Complete JUnit 5 Class with Five Scenarios

Assuming the project has JUnit Jupiter and a JDK-compatible jMock 2.x, and the interfaces/records from the previous section are in the same package, place `CheckoutServiceJMockTest.java` in the test source set:

```java
import org.jmock.Expectations;
import org.jmock.Mockery;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class CheckoutServiceJMockTest {
    private Mockery context;
    private InventoryPort inventory;
    private PaymentGateway payments;
    private ReceiptPublisher publisher;
    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        context = new Mockery();
        inventory = context.mock(InventoryPort.class);
        payments = context.mock(PaymentGateway.class);
        publisher = context.mock(ReceiptPublisher.class);
        sut = new CheckoutService(inventory, payments, publisher);
    }

    @Test
    void successfulCheckoutHasCorrectReceiptAndInteractions() {
        PaymentAuthorization approved =
                new PaymentAuthorization("AUTH-7", true);
        CheckoutReceipt expected = new CheckoutReceipt(
                "ORD-7", "SKU-BAG", 2, 300_000L, "AUTH-7");

        // Arrange: declare interaction contract BEFORE Act.
        context.checking(new Expectations() {{
            oneOf(inventory).hasStock("SKU-BAG", 2);
            will(returnValue(true));

            oneOf(payments).authorize("ORD-7", 300_000L);
            will(returnValue(approved));

            oneOf(publisher).publish(expected);
        }});

        // Act: only the real SUT runs.
        CheckoutReceipt actual = sut.checkout(
                new CheckoutCommand(
                        "ORD-7", "SKU-BAG", 2, 150_000L));

        // Assert business result.
        assertEquals(expected, actual);

        // Verify: all oneOf expectations have been satisfied.
        context.assertIsSatisfied();
    }

    @Test
    void outOfStockMustNotChargeOrPublish() {
        context.checking(new Expectations() {{
            oneOf(inventory).hasStock("SKU-BAG", 2);
            will(returnValue(false));
            // Do not declare expectations for payments/publisher.
        }});

        OutOfStockException error = assertThrows(
                OutOfStockException.class,
                () -> sut.checkout(new CheckoutCommand(
                        "ORD-7", "SKU-BAG", 2, 150_000L)));

        assertEquals("Out of stock: SKU-BAG", error.getMessage());
        context.assertIsSatisfied();
    }

    @Test
    void invalidInputMustNotCallCollaborators() {
        // No calls need to be declared.
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.checkout(new CheckoutCommand(
                        "ORD-7", " ", 0, 150_000L)));

        assertEquals("Invalid checkout", error.getMessage());
        context.assertIsSatisfied();
    }

    @Test
    void declinedPaymentMustNotPublishSuccessReceipt() {
        context.checking(new Expectations() {{
            oneOf(inventory).hasStock("SKU-BAG", 2);
            will(returnValue(true));

            oneOf(payments).authorize("ORD-7", 300_000L);
            will(returnValue(new PaymentAuthorization(
                    "DECLINED", false)));

            // No expectation for publishing success.
        }});

        assertThrows(
                PaymentDeclinedException.class,
                () -> sut.checkout(new CheckoutCommand(
                        "ORD-7", "SKU-BAG", 2, 150_000L)));

        context.assertIsSatisfied();
    }

    @Test
    void publisherFailureIsPropagatedAfterAuthorization() {
        PaymentAuthorization approved =
                new PaymentAuthorization("AUTH-7", true);
        CheckoutReceipt receipt = new CheckoutReceipt(
                "ORD-7", "SKU-BAG", 2, 300_000L, "AUTH-7");

        IllegalStateException failure =
                new IllegalStateException("Publisher unavailable");

        context.checking(new Expectations() {{
            oneOf(inventory).hasStock("SKU-BAG", 2);
            will(returnValue(true));

            oneOf(payments).authorize("ORD-7", 300_000L);
            will(returnValue(approved));

            oneOf(publisher).publish(receipt);
            will(throwException(failure));
        }});

        IllegalStateException thrown = assertThrows(
                IllegalStateException.class,
                () -> sut.checkout(new CheckoutCommand(
                        "ORD-7", "SKU-BAG", 2, 150_000L)));

        assertEquals("Publisher unavailable", thrown.getMessage());
        context.assertIsSatisfied();
    }
}
```

In the success case, `context.assertIsSatisfied()` checks only the interactions described with jMock; `assertEquals(expected, actual)` checks the **return value**. The two checks complement each other.

In the rejection cases, the `payments` or `publisher` mocks have no corresponding expectations. If the SUT still calls them, jMock treats that as an unexpected invocation and fails. This protects requirements such as "do not charge when out of stock" and "do not publish a receipt when payment is declined."

In the publisher failure case, the test **does not prove** that an external payment transaction was rolled back. It only proves that `authorize(...)` was called, followed by `publish(...)` throwing the simulated exception, and that the SUT propagates the error properly.

### Where Should `assertIsSatisfied` Be Placed?

In each example test, `assertIsSatisfied()` is called **after** running the SUT and checking the result/exception. If an earlier assertion fails, the test is already red, so there is no strict need to invoke verify just to make it fail twice. If a project uses an extension/fixture that automatically verifies after each test, avoid mixing unclear reliance on the extension with redundant verify calls in multiple places; standardize on the project's convention.

For **tests that intentionally throw an exception**, still catch the exception with `assertThrows(...)` and then call `assertIsSatisfied()`. Merely catching the exception does not guarantee all required calls actually occurred.

## 7. Why Doesn't jMock Need `replay` Like EasyMock?

Both libraries let you describe expectations **before** running the SUT, but their state management differs:

| Step | jMock | EasyMock |
| --- | --- | --- |
| Create mock | `Mockery context = new Mockery(); context.mock(Port.class)` | `createMock(Port.class)` |
| Declare expectations | `context.checking(new Expectations() {{ ... }});` | `expect(mock.call()).andReturn(...);` or `expectLastCall()` |
| Mode switch step | **No separate `replay` in the standard pattern** | `replay(mock)` is mandatory before Act |
| Run SUT | `sut.method(...)` | `sut.method(...)` |
| Verify expectations met | `context.assertIsSatisfied()` | `verify(mock)` |
| Control over undeclared calls | Usually reports unexpected invocation | Normal mocks also usually report unexpected invocation |
| Verify business result | Independent JUnit assertions | Independent JUnit assertions |

When moving from EasyMock to jMock, **do not add `replay(context)`**—there is no equivalent API call needed. When reading old jMock tests and you do not see an EasyMock-style `verify(mock)`, look for `context.assertIsSatisfied()` or a JUnit integration mechanism handling it.

**Expectations can be declared across multiple `context.checking(...)` calls**, but that does not mean you should scatter expectations randomly throughout the test. Keeping the Arrange section centralized and readable usually helps maintainers understand the scenario's contract.

## 8. Comparing jMock with Mockito

Typical Mockito lets stubbing and verification stand independently:

```java
// Mockito — illustrative, not part of the jMock class above.
when(inventory.hasStock("SKU-BAG", 2)).thenReturn(true);
when(payments.authorize("ORD-7", 300_000L))
        .thenReturn(new PaymentAuthorization("AUTH-7", true));

CheckoutReceipt actual = sut.checkout(command);

assertEquals(expected, actual);
verify(inventory).hasStock("SKU-BAG", 2);
verify(payments).authorize("ORD-7", 300_000L);
verify(publisher).publish(expected);
```

The same goal in jMock:

```java
// jMock — declare interactions before Act.
context.checking(new Expectations() {{
    oneOf(inventory).hasStock("SKU-BAG", 2);
    will(returnValue(true));

    oneOf(payments).authorize("ORD-7", 300_000L);
    will(returnValue(new PaymentAuthorization("AUTH-7", true)));

    oneOf(publisher).publish(expected);
}});

CheckoutReceipt actual = sut.checkout(command);

assertEquals(expected, actual);
context.assertIsSatisfied();
```

Both snippets are **comparative excerpts**; running them requires the corresponding mocks, SUT, records, and imports.

| Aspect | jMock | Mockito |
| --- | --- | --- |
| Describing expected interactions | Usually **before Act**, via `Expectations`. | Usually **after Act**, via `verify(...)`. |
| Mock context | `Mockery` manages and matches expectations. | Mocks created via `mock`/`@Mock`, no `Mockery` needed. |
| Stubbing | `will(returnValue(...))` inside expectations. | `when(...).thenReturn(...)` or `doReturn`. |
| Exceptions | `will(throwException(...))`. | `thenThrow` / `doThrow`. |
| Undeclared calls | Usually **disallowed**. | Default mocks return default answers if unstubbed. |
| Invocation count | `oneOf`, `exactly(n).of`, `allowing`. | `verify(mock, times(n))`, `never`, etc. |
| Significant ordering | `Sequence`/`inSequence`. | `InOrder`. |
| Final check | `context.assertIsSatisfied()`. | `verify(...)`, JUnit assertions. |
| Capturing arguments | Matchers/custom actions or dedicated utilities. | `ArgumentCaptor` is the familiar API. |

### What Should Guide Library Choice?

If a codebase already has many jMock tests, understanding `Mockery` and the expectations DSL fixes failures faster than immediately rewriting everything to Mockito. When writing new tests, weigh team conventions, existing libraries, and maintainability rather than merely counting lines of code.

There is no mandatory reason to convert every jMock test to Mockito if they **are testing the right contract**, run stably, and are well maintained. Conversely, if an old test tightly locks down every internal helper with `oneOf`, rewriting it around business outcomes may be more valuable than changing libraries while keeping the same brittle coupling.

## 9. Invocation Counts: Verify What Matters, Ignore Helpers

Suppose the requirement is that **the payment gateway must not receive two charge requests for the same checkout**. An expectation:

```java
context.checking(new Expectations() {{
    oneOf(payments).authorize("ORD-7", 300_000L);
    will(returnValue(new PaymentAuthorization("AUTH-7", true)));
}});
```

already requires **one** matching call. An unexpected second `authorize` call can fail immediately as the SUT runs. This is a business-meaningful interaction.

However, if the SUT uses a port to read configuration or a price table whose read count is not part of the contract, writing `oneOf` each time can turn the test red after a valid change. For pure read calls, you can allow them:

```java
context.checking(new Expectations() {{
    allowing(inventory).hasStock("SKU-BAG", 2);
    will(returnValue(true));
}});
```

**Warning:** `allowing` does not check that the call **actually happened**. If "inventory must be checked before charging payment" is a business rule, replacing `oneOf` with `allowing` weakens the test.

### When Is `never` Needed?

For example, to state explicitly that **a success receipt must not be published** on the declined branch:

```java
context.checking(new Expectations() {{
    oneOf(inventory).hasStock("SKU-BAG", 2);
    will(returnValue(true));

    oneOf(payments).authorize("ORD-7", 300_000L);
    will(returnValue(new PaymentAuthorization("DECLINED", false)));

    never(publisher).publish(
            new CheckoutReceipt(
                    "ORD-7", "SKU-BAG", 2, 300_000L, "DECLINED"));
}});
```

This is an **illustrative snippet for a specific prohibition**. In a real declined case, if the goal is **not to call the publisher with any receipt**, simply omitting any expectation for the publisher usually makes jMock reject any unexpected call by default; using `never` with **one specific receipt** would not cover other payloads if you had broadly set `allowing` on the publisher elsewhere.

For broad negative rules, be careful not to accidentally add `allowing(publisher)` and let an erroneous call slip past jMock's default detection.

## 10. Matchers in jMock and Data Verification Concerns

jMock integrates **Hamcrest**-style matchers. If an argument is a record with known values, the simplest approach is usually a **concrete value**:

```java
CheckoutReceipt expected = new CheckoutReceipt(
        "ORD-7", "SKU-BAG", 2, 300_000L, "AUTH-7");

context.checking(new Expectations() {{
    oneOf(publisher).publish(expected);
}});
```

Because records compare by value, this directly catches wrong order IDs, totals, or authorization IDs. There is no need to build a complex matcher just to replicate `equals`.

### Matchers When Only One Condition Should Be Checked

For instance, suppose a test only wants to require that the publisher receives a `CheckoutReceipt` with a non-negative total. You can use a custom Hamcrest matcher:

```java
import org.hamcrest.Description;
import org.hamcrest.TypeSafeDiagnosingMatcher;
import org.jmock.Expectations;
import org.jmock.Mockery;

TypeSafeDiagnosingMatcher<CheckoutReceipt> nonNegativeTotal =
        new TypeSafeDiagnosingMatcher<>() {
    @Override
    protected boolean matchesSafely(
            CheckoutReceipt receipt,
            Description mismatchDescription) {
        if (receipt.totalVnd() >= 0) {
            return true;
        }
        mismatchDescription.appendText("totalVnd was ")
                .appendValue(receipt.totalVnd());
        return false;
    }

    @Override
    public void describeTo(Description description) {
        description.appendText(
                "a CheckoutReceipt with non-negative totalVnd");
    }
};

context.checking(new Expectations() {{
    oneOf(publisher).publish(with(nonNegativeTotal));
}});
```

This is an **excerpt inside a test method** that already has `context` and `publisher`; `TypeSafeDiagnosingMatcher` is imported from Hamcrest, not Mockito. The matcher is registered in jMock's expectations DSL **before running the SUT**.

**Limitation:** a "non-negative total" predicate would let **1 VND pass instead of 300,000 VND**. If the contract requires exactly 300,000 VND, record equality or an exact-value matcher is better. Use a broad matcher only when the ignored portion **truly does not belong to the test case's contract**.

### Do Not Mix Mockito Matcher Semantics

Mockito has its own `ArgumentMatchers.eq(...)` and `any(...)`. jMock's `Expectations.with(...)` accepts Hamcrest matchers according to its DSL. Do not copy lines like `when(mock.method(anyString()))` directly from Mockito into `Expectations` without converting to the appropriate matcher API/type.

If a method takes multiple arguments, the test must distinguish **arguments with specific business rules** from arguments that can be matched flexibly. For instance, `PaymentGateway.authorize(orderId, totalVnd)` has both a critical ID and a critical total, so in the section 6 cases we supply **concrete values for both**, rather than accepting any string or number.

## 11. When You Need to Inspect an Argument: `CustomAction` Instead of `ArgumentCaptor`

Mockito has `ArgumentCaptor<T>`; jMock does not use Mockito's `verify(mock).method(captor.capture())` syntax. One approach in jMock is to **describe the expected argument with a matcher**, like record equality in the previous section. When you need to **record the actual object** to write multiple detailed assertions, you can use a purposeful **Action**.

The following example uses jMock's `CustomAction` to append the record into a local list. To compile this snippet, you need `CheckoutReceipt` and `ReceiptPublisher` from section 5:

```java
import java.util.ArrayList;
import java.util.List;

import org.jmock.Expectations;
import org.jmock.Mockery;
import org.jmock.api.Invocation;
import org.jmock.lib.action.CustomAction;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class JMockActionCaptureTest {
    @Test
    void recordsPayloadPassedToPublisher() {
        Mockery context = new Mockery();
        ReceiptPublisher publisher =
                context.mock(ReceiptPublisher.class);

        List<CheckoutReceipt> seen = new ArrayList<>();

        CustomAction recordReceipt =
                new CustomAction("record checkout receipt") {
            @Override
            public Object invoke(Invocation invocation)
                    throws Throwable {
                seen.add((CheckoutReceipt) invocation.getParameter(0));
                return null; // publish(...) is void.
            }
        };

        context.checking(new Expectations() {{
            oneOf(publisher).publish(
                    with(any(CheckoutReceipt.class)));
            will(recordReceipt);
        }});

        // Illustrates the boundary via a direct call.
        // When testing the real CheckoutService, call sut.checkout(...)
        // instead of the line below so Act goes through the SUT.
        CheckoutReceipt receipt = new CheckoutReceipt(
                "ORD-7", "SKU-BAG", 2, 300_000L, "AUTH-7");
        publisher.publish(receipt);

        context.assertIsSatisfied();
        assertEquals(1, seen.size());
        assertEquals("ORD-7", seen.get(0).orderId());
        assertEquals(300_000L, seen.get(0).totalVnd());
    }
}
```

**Scope warning for the example:** the class above illustrates **the `CustomAction` and parameter mechanism**, not a complete business test, because it directly invokes the mock to trigger the action. In a real `CheckoutService` test, expectations for inventory/payment must also be set up, and then **the SUT is called** instead of calling the publisher directly. Testing business outcomes as in section 6 remains the preferred approach.

Do not use custom actions for every call: it is more verbose than record equality and can tempt the test into simulating an entire workflow inside the action. Use it only when you need to inspect data that matchers or expected objects cannot express clearly.

**Captors and mutable objects:** if an action stores an **object reference** in a `List`, the SUT may mutate that object after the call and the test will observe the new state. That is not a snapshot. Prefer immutable records/DTOs for event payloads; if you truly need the state **at the moment of invocation**, the custom action must copy the inspected fields immediately when invoked.

## 12. Verifying Order with `Sequence` — Only When Part of the Contract

By default, jMock does not require `oneOf` expectations to happen in the exact **order they were declared**, unless you add a constraint. When ordering carries business meaning, jMock provides `Sequence` and `inSequence(...)`.

For example, a session must be opened before it is committed:

```java
interface WorkflowSession {
    void begin(String id);
    void commit(String id);
}

final class WorkflowRunner {
    private final WorkflowSession session;

    WorkflowRunner(WorkflowSession session) {
        this.session = session;
    }

    void run(String id) {
        session.begin(id);
        session.commit(id);
    }
}
```

Test with an ordering constraint:

```java
import org.jmock.Expectations;
import org.jmock.Mockery;
import org.jmock.Sequence;

import org.junit.jupiter.api.Test;

class WorkflowRunnerJMockTest {
    @Test
    void beginMustPrecedeCommit() {
        Mockery context = new Mockery();
        WorkflowSession session =
                context.mock(WorkflowSession.class);
        Sequence steps = context.sequence("transaction steps");

        context.checking(new Expectations() {{
            oneOf(session).begin("JOB-7");
            inSequence(steps);

            oneOf(session).commit("JOB-7");
            inSequence(steps);
        }});

        new WorkflowRunner(session).run("JOB-7");

        context.assertIsSatisfied();
    }
}
```

Here **order is the contract**: calling `commit` before `begin` is an error. jMock uses `Sequence` to reject a call that must happen later if it occurs prematurely.

However, **do not put every interaction on the same sequence out of habit**. For example, if the SUT reads two independent configurations, calling A before B or B before A may not matter. A valid refactoring that swaps their order will turn the test red if you unnecessarily apply `inSequence`.

### `Sequence` Does Not Prove a Real Transaction

`context.sequence("transaction steps")` only checks **invocation order inside the mock context**. It does not create a database transaction, lock threads, guarantee a commit, or solve race conditions. If a requirement involves atomicity across external operations, it must be tested at the storage or real infrastructure layer.

## 13. States and Multi-Phase Protocols: When Is More Than One Call Chain Needed?

jMock also has **state**-based expectation management in appropriate setups/libraries—for example, allowing a mock call only after another operation has transitioned state. For simple `CheckoutService` tests, most scenarios are already protected by:

- One `inventory.hasStock` call with concrete arguments.
- One `payments.authorize` call when stock is available.
- One `publisher.publish` call when payment succeeds.
- No publish expectation when an error occurs.

If you need to test a complex state machine (open connection → authenticate → start transaction → commit), clearly identify **which states belong to the contract** before adding `States` or sequences to the fixture. A hard-to-read test with dozens of expectations may be a sign that the SUT is coordinating too many responsibilities.

### Avoid "Mocking Implementation Details"

Examples not worth hard-coding when the contract is simply accurate checkout:

- The SUT calls an SKU formatting helper exactly twice.
- The SUT reads config A before config B even though both are independent.
- A mapper is called before constructing an intermediate record.
- A getter is called exactly three times or a logger records an exact technical string.
- How many times a cache is read when performance is not the test case's objective.

These are prime sources of **fragile tests** during refactoring. Both jMock and Mockito can produce overly rigid tests, so the safe approach is to protect **results and meaningful boundary interactions**, not every execution step.

## 14. Exceptions, Unexpected Invocations, and Missing Expectations

jMock can report errors at **two distinct times**:

| Symptom | When Can It Happen? | Meaning |
| --- | --- | --- |
| **Unexpected invocation** | While the SUT calls a mock during Act | The call does not match any allowed expectation (wrong method/args/count/order). |
| **Unsatisfied expectations** | When `context.assertIsSatisfied()` runs | One or more required expectations have not been met sufficiently. |
| **JUnit `AssertionError`** | When asserting return values/exceptions | Business outcome does not match requirements, even if interactions were right. |
| **Simulated exception from collaborator** | During Act when an expectation has `will(throwException(...))` | The SUT is receiving a synchronous error injected by the test scenario. |
| **Context/matcher configuration error** | When declaring expectations or running the test | May be due to mock type, matcher, or incompatible APIs, not necessarily an SUT bug. |

### Example of a Missing Required Call

```java
context.checking(new Expectations() {{
    oneOf(publisher).publish(expectedReceipt);
}});

// Suppose the SUT has a bug and skips publish.
// Without calling context.assertIsSatisfied(), the test may
// lack the check confirming the required expectation never happened.
```

This is an **illustrative excerpt**; `expectedReceipt` is a variable from the fixture. When `context.assertIsSatisfied()` is called, the unfulfilled `oneOf(publisher).publish(...)` expectation must be reported as unsatisfied.

### Example of a Call with Wrong Arguments

```java
context.checking(new Expectations() {{
    oneOf(payments).authorize("ORD-7", 300_000L);
    will(returnValue(new PaymentAuthorization("AUTH-7", true)));
}});
```

If the SUT calls `authorize("ORD-7", 30_000L)` due to a calculation bug, jMock does not match the expectation. This is a valuable bug to catch because the amount passed to the payment gateway belongs to the business contract.

**However, review the test when contracts change:** if the SUT intentionally changes its contract and no longer passes an authorization code directly from the service, an old expectation may no longer fit. The goal is not to force production code to preserve legacy implementations forever, but to determine **which contract changed** and update the test accordingly.

## 15. jMock in Legacy Code: What to Check Before Modifying

When encountering a long-lived jMock test, read it in order:

1. **Find the SUT**: where is the real object instantiated? Is the test accidentally mocking the class containing the logic under test?
2. **Find the `Mockery`**: which context creates the mocks? Are mocks held in `static` fields or shared across tests?
3. **Read the entire `checking` block**: which expectations are `oneOf`, `allowing`, or `never`? Which methods return values, and which throw exceptions?
4. **Read the real Act**: does the test run the SUT or just call mocks directly? Some legacy DSL examples only demonstrated syntax.
5. **Find the asserted result**: `assertIsSatisfied()` alone is insufficient if the SUT returns the wrong value.
6. **Find the verification point**: is `assertIsSatisfied()` called directly, or does a test framework runner/rule/extension call it automatically?
7. **Examine order and counts**: are the expectations describing a contract or locking down internal helpers?
8. **Identify external dependencies**: a mocked repository/publisher does not prove data was committed or messages were received by consumers.
9. **Check version environment**: JUnit 4 or 5, Java version, and are the jMock and Hamcrest dependencies compatible?
10. **Refactor in small steps, preserving diagnostics**: fix targeted expectations and add business assertions before considering a full library migration.

**Do not blindly replace every `oneOf` with `allowing` just to make a test green.** That can remove required guarantees and hide lost critical calls. Conversely, if an expectation overly strictly counts auxiliary helpers, replacing it with `allowing` or removing it can be right—provided it is grounded in the **actual contract**.

### Environmental Limitations to Remember

jMock 2.x uses mocking/proxy mechanisms and support libraries that depend on version. The examples in this lesson use **interfaces as boundaries**, avoiding the assumption that jMock on every JDK can mock final classes, static methods, constructors, or records the way certain modern Mockito configurations can.

If a legacy project uses extensions/imposterisers to mock concrete classes, check the exact support for your **jMock version, JDK, module system, and dependencies**. Do not add agents or open up JVM module access just to work around missing interfaces; refactoring to constructor injection/ports is usually more sustainable.

If you want to test the logic of a class containing pure calculations, **do not mock that class**. Run the real logic, assert real values; isolate only I/O boundaries or non-deterministic data sources.

## 16. When to Use Mock, Stub, Fake, or Spy?

The following names describe **roles in a test**; each role does not necessarily require a different library:

| Kind / Role | Example in Checkout | When Appropriate |
| --- | --- | --- |
| **Mock** | `ReceiptPublisher` with `oneOf(publisher).publish(receipt)` | Publishing the receipt is an interaction that must be verified. |
| **Stub** | `InventoryPort` allowed to return `true`/`false` | The SUT needs data to reach a branch; lookup count may not matter. |
| **Fake** | `InMemoryInventory` storing data in a `Map` | You want to simulate simple state across multiple calls without a real DB. |
| **Spy** | Wrapper recording calls on a real object | You need to observe interactions while running real logic; beware of I/O. |

A jMock object can act as a **stub** when configured with `allowing(...).will(returnValue(...))` or as a **mock** when using `oneOf(...).will(...)`. If you only want data responses without verifying call counts, a small fake or stub can be easier to maintain than a wall of expectations.

### Simple Fake for `InventoryPort`

```java
import java.util.HashMap;
import java.util.Map;

final class InMemoryInventory implements InventoryPort {
    private final Map<String, Integer> quantities = new HashMap<>();

    void put(String sku, int quantity) {
        quantities.put(sku, quantity);
    }

    @Override
    public boolean hasStock(String sku, int quantity) {
        return quantities.getOrDefault(sku, 0) >= quantity;
    }
}
```

This fake supports testing multiple SKUs without writing separate expectations for every inventory check. However, it does not simulate transactions, locking, concurrency, or real database stock.

**Do not spy on a real payment client or publisher that performs I/O** just to see if a method was called. A spy can trigger unintended side effects. Place an interface at the boundary, mock it in unit tests, and test the real adapter separately when proving real I/O.

## 17. jMock with Asynchrony and Multithreading: Know the Limits

When the SUT uses `CompletableFuture` or an executor, a jMock mock of a gateway can return a **real Java future**:

```java
import java.util.concurrent.CompletableFuture;

interface AsyncInventoryPort {
    CompletableFuture<Boolean> hasStock(
            String sku, int quantity);
}

// Excerpt inside context.checking(...):
oneOf(asyncInventory).hasStock("SKU-BAG", 2);
will(returnValue(CompletableFuture.completedFuture(true)));
```

Here `asyncInventory` is an `AsyncInventoryPort` mock created by `Mockery`. **There is no need to mock `CompletableFuture` itself**: use a real future to verify completion and propagation.

If callbacks run on another thread, **do not call `assertIsSatisfied()` before the task reaches a meaningful completion point**. Wait on the final future or synchronize with a bounded signal; do not use `Thread.sleep(200)` hoping the callback has finished. Also avoid mutating checking expectations while worker threads are calling the same mock unless you clearly understand your jMock version's concurrency policy.

### Mock Interaction Is Not a Race-Condition Test

If a repository mock returns predetermined results for two reserve attempts, the test only proves how the SUT reacts to those results. It does not prove that two requests on two threads cannot overwrite state or oversell inventory. To test atomicity of reservations, you must run the real synchronization implementation or an integration test against shared storage.

With jMock in legacy code, separate **async orchestration unit tests** from **concurrency/integration tests**. Trying to verify all multithreaded properties through invocation-count expectations on a mock creates false confidence.

## 18. Mistakes That Make jMock Tests Brittle

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `assertIsSatisfied()` reports missing expectations | SUT did not call a `oneOf` method or took another branch | Check the contract and Arrange data; drop unnecessary expectations. |
| Unexpected invocation during Act | Wrong argument, too many calls, undeclared call, or wrong sequence | Inspect the actual call and constraints; do not assume production is wrong. |
| Test only calls `assertIsSatisfied()`; wrong return value slips through | Missing business assertions | Add independent `assertEquals`/`assertThrows`. |
| Used `allowing` for payment and forgot to verify charging | `allowing` does not require a call | Use `oneOf` when charging once is part of the contract. |
| Every helper has `oneOf` and `inSequence` | Locking down implementation details | Reduce expectations; verify only meaningful boundaries and ordering. |
| Matchers are too broad | Wrong ID/total still matches | Compare records or concrete arguments. |
| Shared `static` `Mockery`/mocks | Expectation state leaks across tests | Fresh `Mockery` per test; avoid shared mutable fixtures. |
| JUnit 5 test runs without checking expectations at the end | Mistakenly relying on JUnit 4 runner | Call `context.assertIsSatisfied()` or use a verified JUnit 5 integration. |
| Mocking final classes/constructors/statics fails on newer JDK | Mocking backend lacks support | Use interface ports; check exact version support. |
| Verified mock publish and claimed broker received message | Confusing unit boundary with real I/O | Add adapter/integration tests. |
| Future incomplete when checking expectation satisfaction | Verifying too early | Wait for completion/controlled signal. |
| Migrated library but kept old syntax | Confusing jMock, EasyMock, and Mockito | Consult API comparison tables and use explicit imports. |

### An Easily Overlooked Design Mistake

Suppose a test writes:

```java
context.checking(new Expectations() {{
    allowing(payments).authorize("ORD-7", 300_000L);
    will(returnValue(new PaymentAuthorization("AUTH-7", true)));
}});
```

The SUT could **skip calling payment entirely** and the expectation would still be satisfied, because `allowing` only provides a response if called. If the requirement is that checkout must perform one authorization, use `oneOf`—skipping authorization is a business bug.

Conversely, if a collaborator is just a cache allowed to be read arbitrarily, changing `allowing` to `oneOf` creates an unnecessary constraint. **Call count belongs to the contract when it changes outcomes or side effects**, not in every interaction.

## 19. Checklist Before Finishing a jMock Test

1. **Does the real SUT run?** Do not just call mocks to verify the responses you stubbed.
2. **Is `Mockery` scoped to a single test run?** Avoid static/shared contexts.
3. **Are expectations declared before Act?** `context.checking(...)` must declare the collaborators the test needs.
4. **Which expectations are required?** `oneOf`/`exactly` when calls are mandatory; `allowing` when only responses are needed.
5. **Are there redundant expectations?** Do not record every helper, logger, or mapper.
6. **Do return values match the branch?** `will(returnValue(...))` or `will(throwException(...))` per scenario.
7. **Is the SUT's return value checked?** Use separate JUnit assertions.
8. **Is `context.assertIsSatisfied()` called?** Unless managed by a verified test harness/extension.
9. **Is unnecessary ordering enforced?** `inSequence` only when order matters.
10. **Are matchers too broad?** Totals, order IDs, and business states should be matched precisely.
11. **Are forbidden interactions blocked properly?** Avoid broad `allowing` paired with a narrow `never` for one argument.
12. **If async, did the test wait properly for completion?** Do not use arbitrary sleeps.
13. **Are mock limitations stated clearly?** Verifying publisher/repository does not mean the real broker/DB succeeded.
14. **Are jMock/EasyMock/Mockito kept distinct?** Do not mechanically bring `replay` or `ArgumentCaptor` into jMock.

## 20. Self-Check Exercises

**Exercise 1.** Write a jMock expectation so `InventoryPort.hasStock("SKU-1", 2)` is called exactly once and returns `true`.

**Answer:**

```java
context.checking(new Expectations() {{
    oneOf(inventory).hasStock("SKU-1", 2);
    will(returnValue(true));
}});
```

**Exercise 2.** An expectation `oneOf(publisher).publish(receipt)` is declared, but the SUT does not call `publisher`. When can jMock detect this?

**Answer:** `context.assertIsSatisfied()` detects that the required call did not happen; an unexpected call can fail immediately during Act.

**Exercise 3.** What is the main difference between `oneOf(inventory)` and `allowing(inventory)`?

**Answer:** `oneOf` requires exactly one matching call; `allowing` permits matching calls (often zero or many) and supplies a response, but **does not force the method to be called**.

**Exercise 4.** When converting an EasyMock test to jMock, do you need to call `replay(mock)`?

**Answer:** No. jMock uses `context.checking(new Expectations() {{ ... }})` to register expectations; after Act, use `context.assertIsSatisfied()`.

**Exercise 5.** If a test only calls `context.assertIsSatisfied()` without asserting the returned `CheckoutReceipt`, what bug can slip through?

**Answer:** The SUT could call all collaborators properly yet return a receipt with the wrong total or order ID. Assertions for the result contract are required.

**Exercise 6.** A collaborator is used to read cached values multiple times, and the read count is not part of the contract. Is `oneOf` or `allowing` more appropriate?

**Answer:** `allowing` may be appropriate if reading is not mandatory and has no countable side effects. If the test case genuinely requires a read to happen, use a required expectation.

**Exercise 7.** How do you verify in jMock that a session must `begin` before `commit`?

**Hint:** Create `Sequence steps = context.sequence("steps")`, attach `inSequence(steps)` to both expectations in the required order, then invoke the SUT and call `assertIsSatisfied()`.

**Exercise 8.** Suppose a matcher accepts any `CheckoutReceipt` with total ≥ 0. Will it catch a bug returning 30,000 instead of 300,000?

**Answer:** No. When a specific total is part of the contract, use an expected record object or an exact-value matcher.

**Exercise 9.** Mockito uses `ArgumentCaptor` inside `verify`. In jMock, what tool should you think of?

**Answer:** First compare arguments by value or Hamcrest matcher **inside the checking block**. If you need to store the argument to assert multiple fields, use a `CustomAction` that records the data into the fixture.

**Exercise 10.** Why should you not spy on a real payment gateway to see if it was called?

**Answer:** A spy can execute real I/O and trigger side effects. Mock an interface port in unit tests and test the real adapter in integration tests.

**Exercise 11.** A jMock test verifies `ReceiptPublisher.publish(...)` successfully. Can you conclude that the user received the email?

**Answer:** No. A unit test only proves the SUT called the mock with appropriate arguments; real sending and delivery require adapter/system tests.

**Exercise 12.** A legacy test has 30 expectations verifying the order of getters, mappers, and cache lookups and turns red after refactoring. How should you resolve it?

**Answer:** Identify which outputs/side effects belong to the contract; keep expectations for critical boundaries, remove meaningless helper/order constraints, and add independent output assertions.

## Key Points to Remember

**jMock declares the interaction contract before running the SUT:** `Mockery` creates mocks and manages expectations; `context.checking(new Expectations() {{ ... }})` records expectations such as `oneOf`, `allowing`, `never`, `will(returnValue(...))`, and `will(throwException(...))`; then you run the **real SUT**, assert outputs, and call `context.assertIsSatisfied()`. jMock differs from EasyMock by not needing a separate `replay(...)`, and from Mockito by placing most interaction descriptions **before Act**. Only use invocation counts, matchers, sequences, or custom actions when they protect the **business contract**, rather than locking down implementation details. The scope of mocks remains boundary interactions, not guarantees of external persistence or delivery.
