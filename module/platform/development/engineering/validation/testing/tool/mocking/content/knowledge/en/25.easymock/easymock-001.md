# EasyMock's Record–Replay–Verify Model

In the **EasyMock** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module, we continue practicing the use of **test doubles** to isolate dependencies in Java unit tests. Alongside Mockito—where learners typically write `when(...).thenReturn(...)`, run the SUT, and then call `verify(...)`—the **EasyMock** library uses a distinctive organization: **record → replay → verify**.

With EasyMock, a call to a mock can carry two very different meanings depending on the **phase**. During the **record** phase, the call describes an **expectation**: which method will be called, which arguments are accepted, what it should return or throw, and how many times it needs to occur. After `EasyMock.replay(mock)`, that same call appearing when the SUT runs is **matched** by EasyMock against the recorded expectations. Finally, `EasyMock.verify(mock)` checks whether all required expectations have been satisfied.

This is an **interaction-contract-based** testing model. It is useful when calling the right collaborator is an important part of the business logic, but it can make tests brittle if every implementation detail is recorded. The goal of this lesson is to use EasyMock intentionally, understand how to distinguish **mock, stub, fake, and spy**, and contrast its mindset with Mockito without mixing the two libraries' syntaxes.

> **Standard sequence:** create mock → **record expectations** → `replay` → run the **real SUT** → assert results → `verify`. Do not treat `replay` as executing the SUT, and do not treat `verify` as automatically checking every business rule if you have not written assertions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the three phases **record–replay–verify** and the roles of `EasyMock.createMock(...)`, `expect(...)`, `expectLastCall()`, `replay(...)`, and `verify(...)`.
2. Stub value-returning methods or methods that throw exceptions, define expectations for `void` methods, and verify call counts.
3. Write Java 17/JUnit 5 unit tests with a **real SUT**, mocked collaborators, and independent business assertions.
4. Distinguish **normal mock**, **strict mock**, and **nice mock** in EasyMock; understand the role of call order.
5. Use exact arguments, argument matchers `eq(...)`/`anyString()`, `Capture<T>`, and meaningful verification options.
6. Recognize errors such as missing `replay`, extra calls, missing calls, wrong order, overly tight expectations, and misusing mock reset.
7. Compare EasyMock with Mockito to choose a suitable test structure without conflating the two API systems.

## 2. Mind Map: The Three Phases and Mock Lifecycle

An EasyMock mock starts in the **record state**. You "call" methods to record expectations, **without running the real implementation logic** of the collaborator. For value-returning methods, configure via `EasyMock.expect(...)`. For `void` methods, call the mock and use `EasyMock.expectLastCall()` when you want to define call counts or exceptions.

Once expectations are ready, `EasyMock.replay(...)` transitions the mock to the **replay state**. From then on, the SUT is executed; each call to the mock is compared against the expectation list. When the SUT finishes running, `EasyMock.verify(...)` checks that required expectations have occurred the expected number of times.

```mermaid
flowchart TD
    A["createMock(...): mock in record state"] --> B["Record: expect(...) / expectLastCall()"]
    B --> C["replay(mock)"]
    C --> D["Act: call real SUT"]
    D --> E["Assert result / exception"]
    E --> F["verify(mock): check expectations"]
    F --> G["End test run"]
```

| Phase | Typical EasyMock Code | Meaning |
| --- | --- | --- |
| **Create mock** | `InventoryPort inventory = EasyMock.createMock(InventoryPort.class);` | Creates a test double replacing the real collaborator; initially in record state. |
| **Record** | `EasyMock.expect(inventory.hasStock("SKU-1", 2)).andReturn(true);` | Records an expectation for one call and its desired response. |
| **Replay** | `EasyMock.replay(inventory);` | Ends recording; switches to receiving and matching calls. |
| **Act** | `CheckoutReceipt result = sut.checkout(command);` | Runs the real SUT, which makes calls to the mock. |
| **Assert** | `assertEquals(expected, result);` | Checks business output rather than delegating everything to the mock. |
| **Verify** | `EasyMock.verify(inventory);` | Checks that required expectations were satisfied. |

**Important:** with the default normal mock, a method with a recorded expectation that the SUT **does not call enough times** is usually detected only at `verify`. An **unexpected call**, wrong argument, or exceeding the allowed count can fail **immediately during replay**. These two failure types reflect two opposite directions of contract violation.

### A 15-Line Example

```java
import static org.easymock.EasyMock.*;

interface PricingGateway {
    long priceFor(String sku);
}

// Inside a @Test method:
PricingGateway prices = createMock(PricingGateway.class);

// RECORD
expect(prices.priceFor("SKU-7")).andReturn(150_000L);

// REPLAY
replay(prices);

// ACT + ASSERT (illustrates mock lifecycle only)
long price = prices.priceFor("SKU-7");
assertEquals(150_000L, price);

// VERIFY
verify(prices);
```

This is a **syntax example**, not yet a complete business unit test because it calls the mock directly and reads back what the test itself stubbed. In later sections, **Act will call the real SUT**; results and interactions are verified independently.

## 3. Mock Types in EasyMock and Strictness Levels

EasyMock commonly provides three modes:

| Type | How to Create | Unexpected Calls | Ordering |
| --- | --- | --- | --- |
| **Normal/default mock** | `EasyMock.createMock(Type.class)` | Usually reports an error when the call occurs during replay. | Does not enforce expectation order by default on that mock. |
| **Strict mock** | `EasyMock.createStrictMock(Type.class)` | Reports an error. | Enforces the exact recorded order of calls on that mock. |
| **Nice mock** | `EasyMock.createNiceMock(Type.class)` | Usually allows them, returning type-appropriate default values. | Does not enforce strict ordering. |

**Normal mock** is the sensible choice for most tests: it does not ignore unexpected calls, yet it does not enforce an ordering that is unimportant to the business logic. **Strict mock** is useful when **the order on the same collaborator** is part of the contract—for example, a session must `begin` before `commit`. **Nice mock** can be useful in specialized infrastructure/adapter setups, but it is often dangerous because unexpected calls are ignored, easily hiding implementation bugs.

You should distinguish **EasyMock's strict mock** from **Mockito's strict stubbing**. EasyMock strictness primarily concerns **expectation ordering**; Mockito strict stubbing mainly helps detect unused stubs or argument mismatches. The two concepts are not the same configuration.

### Ordering Across Multiple Mocks Does Not Automatically Become a Global Order

If you create three independent strict mocks, EasyMock enforces ordering **within each mock**, and cannot by default infer an order between a call on `inventory` and a call on `publisher` across two separate mocks. When ordering **between collaborators** truly is part of the contract, choose an appropriate verification mechanism or design a clear coordination boundary; do not assume `createStrictMock` on each interface automatically creates a shared global order.

Nor should you use strict mocks merely thinking "the stricter the test, the better." A refactoring may reorder calls to methods that do not affect outputs or side effects; if too much sequence is enforced, tests turn red even though the product remains correct.

## 4. Production Code: Ordering with Three Collaborators

We will test a small checkout service that still has enough business branches: checking inventory, calculating total, calling a payment gateway, and publishing a receipt. Dependencies are injected via the constructor so tests can replace them with EasyMock mocks.

**Contract of the example:**

1. `orderId` and `sku` must not be `null` or blank; quantity and unit price must be positive.
2. If out of stock, **do not call the payment gateway or the receipt publisher**.
3. For a valid, in-stock order, `totalVnd = quantity * unitPriceVnd`. Use `Math.multiplyExact` to avoid silent overflow.
4. The payment gateway returns an authorization code that must not be `null` or blank. Without a valid code, **do not publish a receipt**.
5. On success, return `CheckoutReceipt` and publish that same receipt via `ReceiptPublisher`.

In the snippets below, each definition can live in its own Java file in the same package; `record` requires Java 16+, and the example uses Java 17.

```java
record CheckoutCommand(
        String orderId,
        String sku,
        int quantity,
        long unitPriceVnd) {}

record CheckoutReceipt(
        String orderId,
        String sku,
        int quantity,
        long totalVnd,
        String authorizationCode) {}

interface InventoryPort {
    boolean hasStock(String sku, int quantity);
}

interface PaymentGateway {
    String authorize(String orderId, long totalVnd);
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

        long total = Math.multiplyExact(
                (long) command.quantity(), command.unitPriceVnd());

        String authorizationCode =
                payments.authorize(command.orderId(), total);

        if (authorizationCode == null
                || authorizationCode.isBlank()) {
            throw new PaymentDeclinedException();
        }

        CheckoutReceipt receipt = new CheckoutReceipt(
                command.orderId(),
                command.sku(),
                command.quantity(),
                total,
                authorizationCode);

        publisher.publish(receipt);
        return receipt;
    }
}
```

**The system under test** is the real `CheckoutService`. `InventoryPort` acts as a **stub** providing stock availability; `PaymentGateway` supplies the payment response; `ReceiptPublisher` is a mock to verify that the receipt is published. `CheckoutCommand` and `CheckoutReceipt` are **real data records**, needing neither mocks nor spies.

`ReceiptPublisher.publish(...)` is a call across a **boundary**: verifying the publisher does not mean the real messaging system/broker actually received the data. Verifying I/O and delivery belongs in separate adapter/integration tests.

## 5. Complete Unit Test with JUnit 5 and EasyMock

Assume the project has **JUnit Jupiter** (API + engine) and an **EasyMock** version compatible with the JDK in use. Place `CheckoutServiceEasyMockTest.java` in the same package as the SUT.

This example intentionally avoids `MockitoExtension`; `EasyMock.createMock`, `replay`, and `verify` directly express the EasyMock lifecycle.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expect;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class CheckoutServiceEasyMockTest {
    private InventoryPort inventory;
    private PaymentGateway payments;
    private ReceiptPublisher publisher;
    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        // Each test gets fresh mocks/fixtures.
        inventory = createMock(InventoryPort.class);
        payments = createMock(PaymentGateway.class);
        publisher = createMock(ReceiptPublisher.class);
        sut = new CheckoutService(inventory, payments, publisher);
    }

    @Test
    void successfulCheckoutPublishesCorrectReceipt() {
        // 1. RECORD: describe collaborator calls and responses.
        expect(inventory.hasStock("SKU-BAG", 2))
                .andReturn(true);
        expect(payments.authorize("ORD-7", 300_000L))
                .andReturn("AUTH-7");

        CheckoutReceipt expected = new CheckoutReceipt(
                "ORD-7", "SKU-BAG", 2, 300_000L, "AUTH-7");

        // Void method: record expectation via direct invocation.
        publisher.publish(expected);
        expectLastCall().once();

        // 2. REPLAY: switch all mocks to matching mode.
        replay(inventory, payments, publisher);

        // 3. ACT: run the real SUT.
        CheckoutReceipt actual = sut.checkout(
                new CheckoutCommand(
                        "ORD-7", "SKU-BAG", 2, 150_000L));

        // 4. ASSERT: business output independent of mock call counts.
        assertEquals(expected, actual);

        // 5. VERIFY: required expectations occurred.
        verify(inventory, payments, publisher);
    }

    @Test
    void outOfStockStopsBeforePaymentOrPublishing() {
        // Only inventory has an expectation.
        expect(inventory.hasStock("SKU-BAG", 2))
                .andReturn(false);
        replay(inventory, payments, publisher);

        OutOfStockException error = assertThrows(
                OutOfStockException.class,
                () -> sut.checkout(new CheckoutCommand(
                        "ORD-7", "SKU-BAG", 2, 150_000L)));
        assertEquals("Out of stock: SKU-BAG", error.getMessage());

        // No expectations on payments/publisher;
        // normal mocks will fail if the SUT makes unexpected calls.
        verify(inventory, payments, publisher);
    }

    @Test
    void invalidInputDoesNotCallAnyDependency() {
        // RECORD contains no calls.
        replay(inventory, payments, publisher);

        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.checkout(new CheckoutCommand(
                        "ORD-7", " ", 0, 150_000L)));
        assertEquals("Invalid checkout", error.getMessage());

        verify(inventory, payments, publisher);
    }

    @Test
    void paymentDeclineMustNotPublishReceipt() {
        expect(inventory.hasStock("SKU-BAG", 2))
                .andReturn(true);
        expect(payments.authorize("ORD-7", 300_000L))
                .andReturn(null);

        // No expectation recorded for publisher.
        replay(inventory, payments, publisher);

        assertThrows(PaymentDeclinedException.class,
                () -> sut.checkout(new CheckoutCommand(
                        "ORD-7", "SKU-BAG", 2, 150_000L)));

        verify(inventory, payments, publisher);
    }

    @Test
    void publisherFailurePropagatesAfterPaymentWasAuthorized() {
        expect(inventory.hasStock("SKU-BAG", 2))
                .andReturn(true);
        expect(payments.authorize("ORD-7", 300_000L))
                .andReturn("AUTH-7");

        CheckoutReceipt expected = new CheckoutReceipt(
                "ORD-7", "SKU-BAG", 2, 300_000L, "AUTH-7");

        // Void method configured to throw when called by SUT.
        publisher.publish(expected);
        expectLastCall().andThrow(
                new IllegalStateException("Publisher unavailable"));

        replay(inventory, payments, publisher);

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.checkout(new CheckoutCommand(
                        "ORD-7", "SKU-BAG", 2, 150_000L)));
        assertEquals("Publisher unavailable", error.getMessage());

        // Even though Act throws as expected, still verify
        // that expectations occurred.
        verify(inventory, payments, publisher);
    }
}
```

### Reading the Happy-Path Test Across the Three Phases

**Record:** the test knows the business rule 2 × 150,000 = 300,000 VND, so it records the expectation that the gateway is queried with `300_000L`. Calling `publisher.publish(expected)` during record **does not send a real receipt**; it only records that EasyMock should expect the corresponding call during replay.

**Replay:** `replay(inventory, payments, publisher)` is the **phase boundary**. Before `replay` is called, calls made by the SUT to mock methods can be interpreted by EasyMock as recording expectations rather than runtime interactions, leading to strange errors.

**Act:** the test calls `sut.checkout(...)`, without calling mocks directly to read back self-stubbed responses. The SUT computes the total and constructs a real receipt.

**Assert:** `assertEquals(expected, actual)` uses Java record `equals` to check the output. EasyMock's `verify` does not replace this assertion.

**Verify:** `verify(...)` checks whether the calls recorded in the record phase were actually executed by the SUT the expected number of times. If the SUT skips `publisher.publish`, `verify(publisher)` catches the missing expectation.

### Why Doesn't the Invalid-Input Test Need `expect(...)`?

In the invalid-input case, the contract is **not to touch any collaborator**. We create **normal mocks** without recording expectations, switch to replay, and then run the SUT. If the SUT unexpectedly calls `inventory.hasStock`, `payments.authorize`, or `publisher.publish`, the EasyMock normal mock reports an error because the call is not among the expectations. This checks blocked interactions without writing a Mockito-style `never()` expectation.

### Why Call `verify` Even When `assertThrows` Is Used?

`assertThrows(...)` proves that the SUT throws the right exception type, but does not guarantee that every other expectation was satisfied. Conversely, `verify(...)` proves the expected calls occurred, but does not itself prove the right exception was thrown. In failure-branch tests, **both** have distinct value.

## 6. Record: Value-Returning Methods, `void`, and Exceptions

An easy rule to remember is that how you record an expectation depends on the method signature.

### 6.1. Value-Returning Methods

```java
// In record state:
expect(inventory.hasStock("SKU-BAG", 2))
        .andReturn(true);

expect(payments.authorize("ORD-7", 300_000L))
        .andReturn("AUTH-7");
```

`expect(...)` takes a **mock invocation expression** and returns an object for declaring the response. By default, `andReturn(...)` here carries an expectation of **one call** unless otherwise specified. During replay, calling the method with mismatched arguments or exceeding the expected count is checked and can fail.

### 6.2. `void` Methods

```java
// In record state:
publisher.publish(expected);
expectLastCall().once();
```

You cannot write `expect(publisher.publish(expected))` because `publish` returns `void`. You invoke the method and then use `expectLastCall()` to configure the just-recorded call. For an ordinary void call, a single-call expectation is the default; writing `.once()` emphasizes the contract.

### 6.3. When a Value-Returning Method Should Throw an Error

```java
// In record state:
expect(payments.authorize("ORD-7", 300_000L))
        .andThrow(new IllegalStateException("Gateway down"));
```

After `replay`, when the SUT calls this method, EasyMock throws the configured exception. This represents a **synchronous collaborator failure**, not a failed `CompletableFuture`; if the contract is asynchronous, return a real failed future instead of conflating the two failure models.

### 6.4. When a `void` Method Should Throw an Error

```java
// In record state:
publisher.publish(expected);
expectLastCall()
        .andThrow(new IllegalStateException("Publisher down"));
```

This is an example of simulating an I/O failure at a boundary; it **does not prove that a real broker failed or did not receive the event**. Side effects and failures outside the scope of the mock must be verified with adapter/integration tests.

## 7. Call Counts: Default Once, `times`, and Repeated Stubs

Counting calls should be tied to the contract, not to a desire to "verify as much as possible."

| Record Configuration | General Meaning |
| --- | --- |
| `expect(gateway.method()).andReturn(value)` | Expects **one** matching call. |
| `expect(gateway.method()).andReturn(value).times(2)` | Expects **two** matching calls. |
| `expectLastCall().once()` | Expects one `void` call. |
| `expectLastCall().times(3)` | Expects three `void` calls. |
| `expect(gateway.method()).andStubReturn(value)` | Provides a stub response usable multiple times without enforcing the same mandatory single-call count as `andReturn`. |
| `expectLastCall().anyTimes()` | Allows the void call to happen any number of times, including zero, for that expectation. |

For example, suppose `RateLookup` is allowed to be queried multiple times in a workflow where the count **is not part of the contract**:

```java
interface RateLookup {
    long rateFor(String sku);
}

// In record state:
RateLookup rates = createMock(RateLookup.class);
expect(rates.rateFor("SKU-BAG"))
        .andStubReturn(150_000L);

replay(rates);

// One or more matching calls receive the response,
// without the test locking an exact count via andReturn(...).times(n).
```

This demonstrates a **stub** rather than running a SUT. You should not turn every cache lookup into an exact-once expectation if a valid refactoring could add or remove reads. Conversely, if the contract is "never charge twice," `times(1)` or a single-call expectation is meaningful.

**Note on ordering:** do not use `andStubReturn` as a way to mask a bug caused by extra calls to a sensitive boundary. Broad stubbing fits auxiliary data or repeatable reads, not operations like charging money, sending emails, or publishing events.

## 8. Argument Matchers: Exact Match or Conditional Match?

By default, expectations use concrete values:

```java
expect(payments.authorize("ORD-7", 300_000L))
        .andReturn("AUTH-7");
```

This works well when `orderId` and `totalVnd` are **business data that must be protected**: if the SUT passes 30,000 instead of 300,000, the test will not match.

When there is a reason to use matchers, EasyMock provides matchers such as `eq(...)`, `anyString()`, and `anyLong()`:

```java
import static org.easymock.EasyMock.anyLong;
import static org.easymock.EasyMock.eq;

// An expectation using matchers on both arguments:
expect(payments.authorize(eq("ORD-7"), anyLong()))
        .andReturn("AUTH-7");
```

In the call above, the test still requires the order ID to match, but **accepts any `long`**. This can let **total-amount calculation bugs slip through** if the test does not check the amount elsewhere. Prefer `eq(300_000L)` or a concrete value whenever the amount is part of the contract.

### Do Not Mix Matchers and Raw Values in the Same Call

Under EasyMock's argument matcher mechanism, if one argument uses a matcher, the remaining arguments in the **same invocation** should also be expressed with corresponding matchers:

```java
// Correct: both use matchers.
expect(payments.authorize(eq("ORD-7"), eq(300_000L)))
        .andReturn("AUTH-7");

// Avoid mixing a raw value into an invocation that uses a matcher:
// expect(payments.authorize("ORD-7", anyLong()))
//         .andReturn("AUTH-7");
```

Do not copy `Mockito.when(...)` or `Mockito.ArgumentMatchers` syntax directly into EasyMock. The two libraries have separate matcher APIs and different record/replay semantics.

### When Is a Matcher Too Broad?

A test that only records `anyString()` and `anyLong()` can pass even when the SUT passes the **wrong ID or total amount**. Choose matchers according to the contract:

- If an ID value must be preserved: use a concrete value or `eq(...)`.
- If any adapter-generated token string should be accepted: a broader matcher may be used and validity checked in another test.
- If an object has multiple important fields: consider **capture** or an expected object checked with `equals`, rather than a matcher that ignores every field.

## 9. Capturing Arguments: Inspecting Data Created by the SUT

Because `CheckoutReceipt` is a record, `publisher.publish(expected)` in the record state is enough when all fields are known. However, sometimes the SUT constructs a multi-field object and you want to **assert each field individually** for clearer diagnostics. EasyMock provides `Capture<T>`—similar in purpose to Mockito's `ArgumentCaptor`, though with different syntax.

Standalone test example:

```java
import org.easymock.Capture;
import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.capture;
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expect;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.newCapture;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CheckoutReceiptCaptureTest {
    @Test
    void capturesReceiptSentToPublisher() {
        InventoryPort inventory = createMock(InventoryPort.class);
        PaymentGateway payments = createMock(PaymentGateway.class);
        ReceiptPublisher publisher =
                createMock(ReceiptPublisher.class);

        CheckoutService sut =
                new CheckoutService(inventory, payments, publisher);

        expect(inventory.hasStock("SKU-BAG", 2))
                .andReturn(true);
        expect(payments.authorize("ORD-7", 300_000L))
                .andReturn("AUTH-7");

        // Capture acts as an argument matcher in the RECORD phase.
        Capture<CheckoutReceipt> receiptCapture = newCapture();
        publisher.publish(capture(receiptCapture));
        expectLastCall().once();

        replay(inventory, payments, publisher);

        CheckoutReceipt returned = sut.checkout(
                new CheckoutCommand(
                        "ORD-7", "SKU-BAG", 2, 150_000L));

        // Verify expectations and read the data passed by the SUT.
        verify(inventory, payments, publisher);
        CheckoutReceipt sent = receiptCapture.getValue();

        assertEquals("ORD-7", sent.orderId());
        assertEquals("SKU-BAG", sent.sku());
        assertEquals(2, sent.quantity());
        assertEquals(300_000L, sent.totalVnd());
        assertEquals("AUTH-7", sent.authorizationCode());

        assertEquals(returned, sent);
    }
}
```

**Differences from Mockito to remember:**

| Purpose | EasyMock | Mockito |
| --- | --- | --- |
| Create argument captor | `Capture<Receipt> capture = newCapture();` | `ArgumentCaptor<Receipt> captor = forClass(...);` |
| Register capture site | In **record**: `publisher.publish(capture(captureObj));` | In **verify**: `verify(publisher).publish(captor.capture());` |
| Retrieve argument | `captureObj.getValue()` | `captor.getValue()` |
| Check call count | Expectation/`expectLastCall().times(n)` + `verify` | `verify(mock, times(n))` |

In EasyMock, `capture(receiptCapture)` is a matcher registered when recording expectations. Do not wait until after `replay` and try to call `capture(...)` as if it were a post-hoc history query. For multiple calls, EasyMock also offers `CaptureType` to control how values are retained; choose the capture type that fits your goal rather than assuming `getValue()` represents all calls.

**Note on mutable objects:** capture usually retains a **reference to the object**, rather than automatically snapshotting its values at call time. If the SUT mutates a mutable DTO after `publish`, the value read at the end of the test may reflect the new state. Use immutable records/DTOs or take a snapshot at the boundary if you need the exact state at the moment of the call.

## 10. Strict Mocks When Order Truly Matters

Some APIs require a strict sequence—for example, a connection must `begin` before it can `commit`. That is a suitable case for a strict mock, because reversing the order is a contract violation.

Simple example:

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

Test:

```java
import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.createStrictMock;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

class WorkflowRunnerTest {
    @Test
    void mustBeginBeforeCommitting() {
        WorkflowSession session = createStrictMock(
                WorkflowSession.class);

        // RECORD: this ordering is part of the contract.
        session.begin("JOB-7");
        expectLastCall().once();
        session.commit("JOB-7");
        expectLastCall().once();

        replay(session);
        new WorkflowRunner(session).run("JOB-7");
        verify(session);
    }
}
```

If the SUT calls `commit("JOB-7")` before `begin("JOB-7")`, the strict mock catches the out-of-order call. With a **normal mock** of the same interface, calling both methods with the right arguments would satisfy the expectations even if the order were reversed, unless order checking is configured.

**Do not extrapolate:** a strict mock does not guarantee execution order across all threads or all collaborators. It checks within the scope/mock control configured. When you need to prove atomicity or multi-threaded outcomes, write appropriate concurrency/integration tests rather than substituting a strict mock.

## 11. Nice Mocks: Easy to Make Tests Green, Easy to Hide Bugs

`createNiceMock(...)` generally accepts calls without recorded expectations and returns type-appropriate default values (e.g., `false` for `boolean`, `0` for primitive numbers). Thus it reduces expectation boilerplate in complex fixtures, but it can also hide bugs:

```java
import static org.easymock.EasyMock.createNiceMock;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

InventoryPort inventory = createNiceMock(InventoryPort.class);

replay(inventory);

// Unrecorded calls are usually allowed.
// The default boolean response can be false:
boolean available = inventory.hasStock("SKU-UNEXPECTED", 99);

verify(inventory);
```

In a test checking that "a valid order must not query a different SKU," an overly permissive nice mock may **not report an error** when the method is called incorrectly. If returning `false` also sends the SUT down the "out of stock" branch, the real root cause can be masked by a different business error.

**Recommendation:** start with a **normal mock**. Only consider a nice mock when requirements genuinely permit auxiliary calls outside the contract, and still assert important outputs and interactions.

## 12. Distinguishing EasyMock from Mockito

Both share the goal of isolating collaborators, but **how expectations and verification are expressed differs**.

| Aspect | EasyMock | Mockito |
| --- | --- | --- |
| Primary model | **Record → replay → verify**. | Typically Arrange stub → Act → Assert/verify, with no separate `replay` step. |
| Creating a mock | `createMock(Port.class)`. | `mock(Port.class)` or `@Mock`. |
| Stubbing a value-returning method | `expect(port.call(...)).andReturn(value)` during record. | `when(port.call(...)).thenReturn(value)`. |
| Stubbing a `void` method to throw | Call `port.voidCall(...)` in record, then `expectLastCall().andThrow(error)`. | `doThrow(error).when(port).voidCall(...)`. |
| Ordinary interactions | Described as expectations **before the SUT runs**. | Usually checked **after the SUT runs** with `verify(mock)`. |
| Phase transition step | `replay(mock)` required on fresh mocks before Act. | No equivalent step. |
| Checking required expectations | `verify(mock)`. | `verify(mock).call(...)`, depending on requirements. |
| Capturing arguments | `Capture<T>` and `capture(...)` in record. | `ArgumentCaptor<T>` and `capture()` in verify. |
| Unexpected calls on default mock | Usually reports an error. | Ordinary mocks return default answers if unstubbed; must verify to forbid. |
| Order enforcement | `createStrictMock(...)` or an appropriate mock control. | `InOrder` when ordering is part of the contract. |

### Two Ways of Writing the Same Business Case

**EasyMock:**

```java
InventoryPort inventory = createMock(InventoryPort.class);

expect(inventory.hasStock("SKU-BAG", 2)).andReturn(true);
replay(inventory);

// SUT calls inventory.hasStock("SKU-BAG", 2).
verify(inventory);
```

**Mockito:**

```java
InventoryPort inventory = org.mockito.Mockito.mock(InventoryPort.class);

org.mockito.Mockito.when(inventory.hasStock("SKU-BAG", 2))
        .thenReturn(true);

// SUT calls inventory.hasStock("SKU-BAG", 2).
org.mockito.Mockito.verify(inventory)
        .hasStock("SKU-BAG", 2);
```

These are **two comparative snippets**, not standalone runnable unit tests; the SUT call is shown as a comment. In a project using both libraries, avoid `import static` of both `expect/verify` sets in ways that hurt readability; qualify class names explicitly when examples need to contrast them.

### Do Not Confuse EasyMock Strict Mock with Mockito Strict Stubbing

Mockito has a strictness mechanism to detect unused stubs or mismatched invocations within a managed context. EasyMock's normal mock already requires expectations for calls, while EasyMock's strict mock additionally **cares about order**. Do not translate "Mockito strict mode" into "EasyMock `createStrictMock`" one-to-one.

**There is no single universally superior library choice for every team.** In a codebase already using EasyMock, understanding record/replay helps you read legacy tests quickly and avoid misinterpreting calls in the record phase. For new projects, choose a library based on conventions, tooling, and test strategy—not merely the line count of a sample test.

## 13. Common Mistakes with Record–Replay–Verify

### Mistake 1 — Forgetting `replay`

```java
InventoryPort inventory = createMock(InventoryPort.class);
expect(inventory.hasStock("SKU-BAG", 2))
        .andReturn(true);

// Forgot replay(inventory).
// Calling the SUT now may still treat mock calls as
// record-state operations or trigger an EasyMock state error.
```

**Fix:** treat `replay(...)` as a clear boundary line between Arrange and Act. When multiple mocks exist, switch **all mocks used by the SUT** to replay before calling the SUT.

### Mistake 2 — Recording Expectations After `replay`

```java
replay(inventory);

// Wrong phase if you try to write:
// expect(inventory.hasStock("SKU-BAG", 2)).andReturn(true);
```

In the replay state, calls to a mock are **interactions being matched**, not commands to record new expectations. To test a different scenario, it is better to create a **new test with fresh mocks** rather than resetting and re-recording inside a hard-to-follow business test.

### Mistake 3 — Forgetting `verify`

```java
InventoryPort inventory = createMock(InventoryPort.class);
expect(inventory.hasStock("SKU-BAG", 2)).andReturn(true);
replay(inventory);

// Without calling the SUT and without verify(inventory),
// required expectations still remain unchecked.
```

This is a snippet inside a test method with appropriate EasyMock imports. A required expectation might **never occur**, yet the test will not catch it if `verify` and equivalent assertions are missing. Always review tests to ensure mocks with expectations are verified after Act.

### Mistake 4 — Using Strict Mocks for Every Detail

Enforcing the order of calls like reading cache, writing logs, calling a mapper, and then converting DTOs can turn tests red on refactorings that do not change any contract. Use strict only for **business-meaningful ordering**.

### Mistake 5 — Using Nice Mocks at Critical Boundaries

A nice mock can let a call to publish the wrong receipt or query inventory with wrong arguments pass silently. For behavior that must be verified, normal mocks and concrete expectations are safer.

### Mistake 6 — Asserting Only Mocks, Not SUT Outputs

A test that calls `verify(...)` on all expectations without asserting return values can miss a bug where the SUT returns a receipt with the wrong total. Write **business assertions** alongside interaction verification.

### Mistake 7 — Over-Tight Interactions Breaking Tests on Refactor

Do not record expectations for every time the SUT calls a helper or cache if that is not part of the contract. Check outputs, exceptions, and side-effect boundaries (charging, persisting, publishing events) first; enforce call counts or ordering only when truly needed.

### Mistake 8 — Using `reset` to "Reuse" the Same Mock Across Tests

EasyMock has an API to reset mock state, but resetting alters/clears the previous phase's expectation setup and call history. Tests with multiple record/replay/reset phases quickly become hard to read and fail to isolate real state in the SUT, database, or external singletons. **Prefer creating fresh mocks per `@Test`**, matching the recommendation for Mockito.

## 14. Diagnosing Unexpected Calls and Missing Calls

Two common error categories make diagnosis fast:

| Symptom | Where the Issue Usually Lies | How to Analyze |
| --- | --- | --- |
| **Unexpected method call** error while SUT runs | SUT called a method/arguments that did not match or exceeded recorded counts. | Check the contract: wrong expectation, buggy SUT, or overly tight expectation? |
| **Missing expected calls** error at `verify` | A required expectation was not called enough times. | Did the SUT skip the boundary, take another branch, or have mismatched test setup? |
| **Call order** error message | Strict mock received calls in a different order than recorded. | Determine whether the order is actually a real contract. |
| Record/replay state error | Called `expect`/`replay`/`verify` in the wrong phase. | Structure Arrange–Act–Assert cleanly; do not record after replay. |
| Unexpected response from a nice mock | An unrecorded call was allowed and returned a default value. | Switch to a normal mock or record complete expectations. |
| `Capture.getValue()` has no value | SUT did not make a matching call or `verify` failed. | Verify expectation/capture was placed in the record phase. |
| Test passes even though business logic returns wrong value | Only interactions were verified without output/field assertions. | Assert results, exceptions, and critical arguments independently. |

A test failure does not necessarily mean a production bug. EasyMock also fails when **the test's expectation is wrong** compared to valid SUT behavior. When changing an algorithm while keeping the contract intact, review expectations that unnecessarily lock down implementation details.

## 15. When to Use a Fake or Spy Instead of an EasyMock Mock?

**Mocks** fit when you need to verify **interactions** with a collaborator, especially at side-effect points. **Stubs** fit when a test only needs to supply controlled responses. A **fake** is a simplified implementation with real behavior and small state, such as an in-memory store. A **spy** typically records or wraps a real object and can execute real logic if not controlled.

Example inventory fake:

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

In a long test that checks inventory quantities multiple times, this fake can be clearer than a string of `expect(...).andReturn(...)` calls. However, a fake **does not verify real transactions, database isolation, or real network interactions**. Nor does it have `replay`/`verify`, because it is not an EasyMock object.

If the goal is **publishing a receipt with the right content**, a mocked `ReceiptPublisher` with an expectation or capture is appropriate. If you want to collect a list of multiple receipts across actions, a recording fake publisher may be simpler.

**Do not spy on a real HTTP client, repository, or publisher with real I/O** just to observe a call: it risks executing real side effects. Isolate behind an interface and test adapters at the integration layer. Choose test doubles by purpose rather than forcing every collaborator into mocks from the same library.

## 16. Writing Valuable Tests: More Than Following a Three-Phase Ritual

Record–replay–verify is a **way to manage mocks**, not the whole of unit test quality. A good test still requires:

1. **Inputs representing business rules:** e.g., 2 × 150,000 = 300,000 VND.
2. **Real SUT execution:** `new CheckoutService(...)` rather than mocking the `checkout` method itself.
3. **Collaborators at the right boundaries:** inventory/payment/publisher are mocked, while data records remain real.
4. **Minimal necessary expectations:** stock available, authorization code returned, and correct receipt published.
5. **Proper mock states:** all mocks in replay before Act; verified after Act.
6. **Independent assertions:** compare exact results and exceptions instead of only calling `verify`.
7. **Forbidden-interaction branches:** invalid input, out of stock, or declined payment must not publish a receipt.
8. **Meaningful calls:** only count calls or enforce ordering when part of the contract.
9. **Self-isolated tests:** create separate mocks per test, avoiding test-order dependencies.
10. **Correct boundaries:** verifying `ReceiptPublisher.publish` does not prove a broker/consumer received the event.

### Practical Workflow

```mermaid
flowchart LR
    P["Identify contract"] --> M["createMock"]
    M --> R["record expectations"]
    R --> Y["replay"]
    Y --> S["run SUT"]
    S --> A["assert result"]
    A --> V["verify"]
    V --> Q["Review: is test too tight?"]
```

When moving from Mockito to EasyMock, it is easy to forget the `replay` step. When moving from EasyMock to Mockito, it is easy to carry over the habit of "recording every call," resulting in tests cluttered with `verifyNoMoreInteractions` and unnecessary constraints. What matters is the **business contract**, not forcing exact call counts on every helper in every paradigm.

## 17. Self-Check Exercises

**Exercise 1.** Fill in the three phases correctly for the snippet below:

```java
InventoryPort inventory = createMock(InventoryPort.class);

// (1) Record expectation that hasStock("SKU-A", 1) returns true.
// (2) Switch mock to replay.
// (3) Run SUT.
// (4) Verify expectations.
```

**Suggested answer:** `expect(inventory.hasStock("SKU-A", 1)).andReturn(true);` → `replay(inventory);` → call the real SUT → `verify(inventory);`, along with business assertions on the SUT's result.

**Exercise 2.** `ReceiptPublisher.publish(...)` returns `void`. Why can't you write `expect(publisher.publish(receipt)).andReturn(...)`?

**Answer:** Java does not allow a `void` expression as an argument to `expect(...)`. In the record phase, call `publisher.publish(receipt)` followed by `expectLastCall().once()` or `expectLastCall().andThrow(error)` when needed.

**Exercise 3.** If the SUT does not call `payments.authorize(...)` even though the record phase required it once, when does EasyMock usually detect it?

**Answer:** At `verify(payments)`, because a required expectation is missing. If the SUT calls a method or passes arguments not in the expectations, a normal mock can report an error immediately during replay.

**Exercise 4.** Why can using `createNiceMock(PaymentGateway.class)` for checkout be dangerous?

**Answer:** An unexpected call may be allowed and return a default value such as `null`. The test can mistakenly enter the payment-declined branch, hiding a bug where the wrong boundary was called; a normal mock is better when payment calls are part of the contract.

**Exercise 5.** The sequence `begin → commit` on the same session is mandatory. Which mock should you choose?

**Answer:** `createStrictMock(WorkflowSession.class)`, record both expectations in the right order, and run the SUT. Do not assume that multiple independent strict mocks will automatically enforce global ordering across one another.

**Exercise 6.** You use `expect(payments.authorize(eq("ORD-7"), anyLong())).andReturn("AUTH-7")` without asserting the total amount. What bug could slip through?

**Answer:** The SUT could pass the wrong total amount. If that amount is part of the contract, use `eq(300_000L)` or a concrete expected value.

**Exercise 7.** A test wants to inspect the fields of the published `CheckoutReceipt`. What does EasyMock use as the counterpart to Mockito's `ArgumentCaptor`?

**Answer:** Use `Capture<CheckoutReceipt> captured = newCapture();` and record `publisher.publish(capture(captured));` in the record phase; after replay/Act/verify, read `captured.getValue()`.

**Exercise 8.** Why does `replay(mock)` not replace `verify(mock)`?

**Answer:** `replay` only transitions state so the mock can accept real calls from the SUT. `verify` checks whether required expectations were actually satisfied.

**Exercise 9.** The SUT calculates the total correctly, but does not send a receipt. Will an assertion checking only the returned receipt catch the bug?

**Answer:** Not necessarily. You need the expectation `publisher.publish(expected)` and `verify(publisher)` if publishing the receipt is a required business side effect.

**Exercise 10.** A test applies a strict mock to getters, logging, and internal helpers, and frequently fails after refactoring. What should be done?

**Answer:** Keep strict ordering only for sequences that genuinely belong to the contract. For helpers that can change without altering outputs, use normal mocks, appropriate stubs, or state/output-based testing.

**Exercise 11.** A test passes `verify(ReceiptPublisher.publish(...))`. Can you conclude the message reached the broker?

**Answer:** No. The test only proves the SUT called the mock. You need adapter/broker integration tests to prove actual sending and acknowledgment.

**Exercise 12.** Why should you avoid resetting and replaying the same mock across multiple `@Test` methods?

**Answer:** It easily mixes expectation state and call history, making tests order-dependent and hiding fixture bugs. Creating fresh mocks per test run keeps tests isolated and readable.

## Key Takeaways

**EasyMock organizes interactions around record–replay–verify:** `createMock` creates a mock in record state; `expect(...).andReturn(...)` or `expectLastCall()` describes expectations; `replay(...)` switches to execution; the real SUT runs; `verify(...)` checks required expectations. Choose **normal mocks** by default, **strict mocks** when call order is truly part of the contract, and be cautious with **nice mocks** because they can ignore unexpected calls. Use matchers and captures intentionally, assert business data, and never equate `verify` with testing external systems. This mindset helps both when reading legacy EasyMock tests and when comparing with Mockito to write unit tests resilient to refactoring.
