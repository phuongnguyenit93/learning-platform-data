# Verifying Interaction Order When Needed

## 1. When Is Call Order Part of the Contract?

In the **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** module, we use test doubles and Mockito to isolate dependencies in Java unit tests: stubbing, argument matchers, `verify`, `ArgumentCaptor`, and choosing between mock, stub, fake, or spy. An advanced question is: **when does a test need to verify the order in which collaborators are called?**

Not every execution order in code is a contract. However, there are sequences that carry business meaning or protect side effects:

- Reserve inventory **before** charging payment.
- Confirm payment **before** saving the paid order.
- Persist data **before** publishing a completion notification event.
- Open a resource **before** using it and close it afterward.
- Authorize permissions **before** performing a side-effecting operation.

In such cases, simply checking that each method was called may not be enough. The test also needs to check the **relative order** between critical calls.

Conversely, if two independent reads or two internal helpers can swap places without changing the outcome, locking a test to their order makes the test brittle during refactoring.

### Learning Objectives

After this lesson, you will be able to:

- Explain the difference between checking **whether calls occurred** and checking **call order**.
- Understand EasyMock's record → replay → verify cycle.
- Distinguish default mock, strict mock, and nice mock.
- Use `createStrictControl()` to verify ordering across multiple collaborators under the same control.
- Write expectations for value-returning methods and `void` methods.
- Verify ordering on success, rejection, and failure-compensation branches.
- Compare EasyMock's strict ordering with Mockito's `InOrder`.
- Recognize when order is a public contract, when it is merely an implementation detail, and when concurrency has no fixed total order.
- Keep tests clear, meaningful, and resilient to refactoring.

> Examples use **Java 17+, JUnit Jupiter, and EasyMock 5.x**. EasyMock is a separate mocking framework; this lesson's examples use EasyMock APIs directly. Mockito remains the main tool in the module, so the final sections compare ordering checks using Mockito `InOrder`. Use library versions compatible with your project's dependency management.

## 2. Calling Correctly vs. Calling in the Right Order Are Two Different Assertions

Suppose an order-placement service calls three collaborators:

~~~text
InventoryPort.reserve(...)
PaymentGateway.charge(...)
OrderRepository.save(...)
~~~

A test that only verifies all three calls occurred can miss a bug if the implementation charges payment before reserving stock. If the business requirement is **never charge for out-of-stock items**, the order must be protected.

~~~mermaid
sequenceDiagram
    participant S as PlaceOrderService
    participant I as InventoryPort
    participant P as PaymentGateway
    participant R as OrderRepository
    S->>I: reserve(sku, quantity)
    I-->>S: reserved
    S->>P: charge(orderId, total)
    P-->>S: paymentRef
    S->>R: save(order)
    R-->>S: saved
    S-->>S: return Order
~~~

There are two kinds of checks:

| Check | Question | Example |
| --- | --- | --- |
| Invocation | Was the method called with the right arguments? | `verify(gateway).charge("ORD-1", 2500)` |
| Invocation order | Did critical calls happen in the right sequence? | Reserve must happen before charge |

**Order should only be checked when it affects the contract.** If code reorders two independent operations without altering external behavior, tests should not fail just because of refactoring.

## 3. EasyMock's Record–Replay–Verify

EasyMock uses a different cycle from the Arrange–Act–Assert flow typically seen with Mockito:

1. **Record:** declare expected calls and expected responses.
2. **Replay:** switch mocks into a mode that accepts calls from the code under test.
3. **Exercise:** run the real service.
4. **Verify:** confirm required expectations were executed.

Suppose a collaborator is a small interface:

~~~java
interface PriceCatalog {
    int unitPriceCents(String sku);
}
~~~

~~~java
import static org.easymock.EasyMock.*;

PriceCatalog catalog = mock(PriceCatalog.class);

// Record
expect(catalog.unitPriceCents("SKU-BOOK"))
    .andReturn(1_250);

// Replay
replay(catalog);

// Exercise
int actual = catalog.unitPriceCents("SKU-BOOK");

// Verify
verify(catalog);
~~~

In EasyMock, calls during record are used to declare expectations. After `replay(...)`, the mock switches to checking actual calls. Finally, `verify(...)` checks whether recorded expectations were called the expected number of times.

### Quick Comparison with Mockito

| EasyMock | Mockito |
| --- | --- |
| Record expectations via mock calls and `expect(...)` | Stub with `when(...).thenReturn(...)` |
| `replay(mock)` | No replay step |
| Run real code | Run real code |
| `verify(mock)` | `verify(mock)` |
| Strict mock/control enforces order during replay | `InOrder` verifies order after exercising |

Do not mix the two lifecycles on one mock. If using EasyMock, follow record/replay/verify; if using Mockito, use arrange/act/assert and `verify`.

## 4. Default Mock, Strict Mock, and Nice Mock

EasyMock provides three common behavioral modes:

| Mode | Declared Expectations | Undeclared Calls | Order Checking |
| --- | --- | --- | --- |
| Default mock (`createMock`) | Must be called the expected number of times | Usually reports an error | Order not enforced |
| Strict mock (`createStrictMock`) | Must be called in the recorded order | Reports an error | Yes |
| Nice mock (`createNiceMock`) | Expectations can still be declared | Accepted and return default values | Not suitable for enforcing order |

With a nice mock, an unrecorded call can return a default value such as `null`, `0`, or `false`. This is convenient in some scenarios, but can hide unexpected interactions.

**Do not pick strict just to make a test look "serious."** Choose it when sequence is part of the behavior you must protect. When there is no ordering requirement, default mocks are usually better; nice mocks should only be used when unrecorded calls are explicitly acceptable.

Common factories:

~~~java
PriceCatalog ordinary = createMock(PriceCatalog.class);
PriceCatalog strict = createStrictMock(PriceCatalog.class);
PriceCatalog nice = createNiceMock(PriceCatalog.class);
~~~

EasyMock also provides corresponding controls. When you need to check ordering **across multiple collaborators**, use a single shared strict control, as shown in the next section.

## 5. Using One Strict Control Across Multiple Collaborators

This is the most important part of the lesson. If you create separate strict mocks independently, each mock checks only its own call order. To enforce order across different mocks, create them from **the same `IMocksControl`**.

~~~java
import org.easymock.IMocksControl;

IMocksControl control = createStrictControl();

InventoryPort inventory =
    control.createMock(InventoryPort.class);
PaymentGateway payments =
    control.createMock(PaymentGateway.class);
OrderRepository orders =
    control.createMock(OrderRepository.class);
~~~

The control tracks the order of expectations recorded across all mocks belonging to that control. When `control.replay()` is called, that order becomes the sequence that must be followed when the code runs. `control.verify()` confirms all expectations were fulfilled.

~~~java
expect(inventory.reserve("SKU-BOOK", 2))
    .andReturn(true);
expect(payments.charge("ORD-101", 2_500L))
    .andReturn("PAY-101");
orders.save(new Order(
    "ORD-101", "SKU-BOOK", 2, 2_500L, "PAY-101"
));
expectLastCall().once();

control.replay();

// Call the real service here.

control.verify();
~~~

In this example, expectations are recorded in the sequence:

1. `inventory.reserve(...)`
2. `payments.charge(...)`
3. `orders.save(...)`

The strict control checks that calls during replay follow that sequence. If the code calls `payments.charge(...)` before `inventory.reserve(...)`, the test fails immediately at the out-of-order interaction.

**Important condition:** the mocks must belong to the same control. If each collaborator is created from its own control, the test cannot enforce a shared sequence across their interactions.

## 6. Running Example: Placing an Order, Reserving Stock, Charging, and Saving

Let us build a service with a sequence that carries business meaning. Data types are real records:

~~~java
package example.easymock;

record Order(
    String orderId,
    String sku,
    int quantity,
    long totalCents,
    String paymentReference
) {}

record PlaceOrderCommand(
    String orderId,
    String sku,
    int quantity,
    long unitPriceCents
) {}
~~~

Three collaborators:

~~~java
package example.easymock;

interface InventoryPort {
    boolean reserve(String sku, int quantity);
    void release(String sku, int quantity);
}

interface PaymentGateway {
    String charge(String orderId, long amountCents);
}

interface OrderRepository {
    void save(Order order);
}
~~~

Exceptions:

~~~java
package example.easymock;

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}

final class PaymentFailedException extends RuntimeException {
    PaymentFailedException(String orderId) {
        super("Payment failed: " + orderId);
    }
}
~~~

Service implementation:

~~~java
package example.easymock;

final class PlaceOrderService {
    private final InventoryPort inventory;
    private final PaymentGateway payments;
    private final OrderRepository orders;

    PlaceOrderService(
        InventoryPort inventory,
        PaymentGateway payments,
        OrderRepository orders
    ) {
        this.inventory = inventory;
        this.payments = payments;
        this.orders = orders;
    }

    Order place(PlaceOrderCommand command) {
        if (command == null
                || command.orderId() == null
                || command.orderId().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0
                || command.unitPriceCents() <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        if (!inventory.reserve(command.sku(), command.quantity())) {
            throw new OutOfStockException(command.sku());
        }

        long total = Math.multiplyExact(
            command.unitPriceCents(), command.quantity()
        );

        final String paymentReference;
        try {
            paymentReference = payments.charge(
                command.orderId(), total
            );
        } catch (RuntimeException failure) {
            inventory.release(command.sku(), command.quantity());
            throw failure;
        }

        Order order = new Order(
            command.orderId(),
            command.sku(),
            command.quantity(),
            total,
            paymentReference
        );

        orders.save(order);
        return order;
    }
}
~~~

Contract illustrated:

- If out of stock, stop before charging.
- Reserve stock successfully before charging.
- If charging throws an error, release the reserved stock.
- Save the order only after charging succeeds.

This simple example assumes `charge` throwing an exception means payment did not complete. In a real system, timeouts can produce an indeterminate state; idempotency, reconciliation, or compensation must be designed per the specific payment contract.

## 7. Happy-Path Test with `createStrictControl`

Complete test using JUnit Jupiter and EasyMock:

~~~java
package example.easymock;

import static org.easymock.EasyMock.*;
import static org.junit.jupiter.api.Assertions.*;

import org.easymock.IMocksControl;
import org.junit.jupiter.api.Test;

class PlaceOrderServiceEasyMockTest {
    @Test
    void reservesThenChargesThenSavesOrder() {
        IMocksControl control = createStrictControl();

        InventoryPort inventory =
            control.createMock(InventoryPort.class);
        PaymentGateway payments =
            control.createMock(PaymentGateway.class);
        OrderRepository orders =
            control.createMock(OrderRepository.class);

        PlaceOrderService service =
            new PlaceOrderService(inventory, payments, orders);

        PlaceOrderCommand command = new PlaceOrderCommand(
            "ORD-101", "SKU-BOOK", 2, 1_250L
        );

        Order expected = new Order(
            "ORD-101", "SKU-BOOK", 2, 2_500L, "PAY-101"
        );

        // Record: expectation order is part of the contract.
        expect(inventory.reserve("SKU-BOOK", 2))
            .andReturn(true);
        expect(payments.charge("ORD-101", 2_500L))
            .andReturn("PAY-101");
        orders.save(expected);
        expectLastCall().once();

        // Replay -> exercise -> verify.
        control.replay();

        Order actual = service.place(command);

        assertEquals(expected, actual);
        control.verify();
    }
}
~~~

This test checks both aspects:

- **Outcome:** the returned `Order` has the right total and payment reference.
- **Interaction sequence:** reserve → charge → save, because all three mocks share the same strict control.

If the service changes to charge before reserving, the strict control catches it. If the service skips `orders.save`, `control.verify()` reports the unmet expectation.

There is no need for Mockito's `verifyNoMoreInteractions`: in an EasyMock strict control, unexpected calls fail during replay. Record only contractual calls and avoid recording meaningless getters or helpers.

## 8. Out-of-Stock Branch Test: Payment Must Not Be Called

Ordering also helps verify that an operation is not allowed to happen before its precondition is satisfied.

~~~java
@Test
void outOfStockStopsBeforeChargingOrSaving() {
    IMocksControl control = createStrictControl();

    InventoryPort inventory =
        control.createMock(InventoryPort.class);
    PaymentGateway payments =
        control.createMock(PaymentGateway.class);
    OrderRepository orders =
        control.createMock(OrderRepository.class);

    PlaceOrderService service =
        new PlaceOrderService(inventory, payments, orders);

    expect(inventory.reserve("SKU-OUT", 1))
        .andReturn(false);

    control.replay();

    assertThrows(
        OutOfStockException.class,
        () -> service.place(new PlaceOrderCommand(
            "ORD-OUT", "SKU-OUT", 1, 900L
        ))
    );

    control.verify();
}
~~~

In this test, only the reserve expectation is recorded. If the service still calls the gateway or repository after `reserve` returns `false`, it is an unexpected invocation and the strict mock fails. `control.verify()` also confirms the reserve call actually happened.

This is a case where ordering and **absence of interaction** are closely linked: not charging when out of stock is part of the contract.

## 9. Compensation Test: Release Stock When Payment Fails

Another important sequence happens when a collaborator throws an error. The service already reserved stock, so it must release it before propagating the error.

~~~java
@Test
void releasesInventoryAfterPaymentFailure() {
    IMocksControl control = createStrictControl();

    InventoryPort inventory =
        control.createMock(InventoryPort.class);
    PaymentGateway payments =
        control.createMock(PaymentGateway.class);
    OrderRepository orders =
        control.createMock(OrderRepository.class);

    PlaceOrderService service =
        new PlaceOrderService(inventory, payments, orders);

    expect(inventory.reserve("SKU-BOOK", 2))
        .andReturn(true);
    expect(payments.charge("ORD-102", 2_500L))
        .andThrow(new PaymentFailedException("ORD-102"));
    inventory.release("SKU-BOOK", 2);
    expectLastCall().once();

    control.replay();

    assertThrows(
        PaymentFailedException.class,
        () -> service.place(new PlaceOrderCommand(
            "ORD-102", "SKU-BOOK", 2, 1_250L
        ))
    );

    control.verify();
}
~~~

Expectations in sequence:

1. `reserve` returns true.
2. `charge` throws `PaymentFailedException`.
3. `release` is called once.
4. No `orders.save`, because payment did not succeed.

EasyMock's strict control both enforces the sequence and makes compensation explicit as behavior to protect.

If `release` itself could fail in real code, you must specify which exception is kept, which is suppressed, and how retries work. This illustrative test does not replace designing failure semantics.

## 10. Expectations for `void` Methods

For value-returning methods, EasyMock records expectations via `expect(...).andReturn(...)` or `andThrow(...)`.

For `void` methods, invoke the mock in the record phase and then declare the expectation with `expectLastCall()`:

~~~java
orders.save(expectedOrder);
expectLastCall().once();
~~~

Common modifiers:

~~~java
orders.save(expectedOrder);
expectLastCall().times(2);
~~~

or:

~~~java
orders.save(expectedOrder);
expectLastCall().andThrow(
    new IllegalStateException("storage unavailable")
);
~~~

Call-count modifiers like `once()`, `times(n)`, `atLeastOnce()`, or `anyTimes()` specify the number of calls. Pick constraints according to the contract; do not use `anyTimes()` to turn a test green before understanding why the service calls multiple times.

### Common Mistake with `expectLastCall`

`expectLastCall()` applies to **the most recently recorded void mock call**. If you call it after another invocation or misplace it, the expectation can attach to the wrong call. Always place it immediately after the corresponding void call.

## 11. Single Strict Mock or Strict Control?

You can create a single strict mock:

~~~java
InventoryPort inventory =
    createStrictMock(InventoryPort.class);
~~~

This checks call order on `inventory`. However, if you need to check order **across inventory, payment, and repository**, share a single control:

~~~java
IMocksControl control = createStrictControl();

InventoryPort inventory = control.createMock(InventoryPort.class);
PaymentGateway payments = control.createMock(PaymentGateway.class);
OrderRepository orders = control.createMock(OrderRepository.class);
~~~

| Creation Method | Ordering Scope |
| --- | --- |
| `createStrictMock(Type.class)` | Call order on that mock alone |
| Multiple independent `createStrictMock`s | Each mock has its own order; no shared cross-mock sequence |
| Multiple mocks from `createStrictControl()` | Shared expectation order across the control |
| Ordinary `createMock` | Expectations are not forced into order |
| `createNiceMock` | Accepts unrecorded calls; unsuitable for enforcing order |

This is an important design choice. Having three collaborators in a test does not automatically call for a strict control; use it only when **the ordering relationship across them truly needs verification**.

## 12. EasyMock Default Mocks When Order Does Not Matter

If the requirement is simply that the service calls the right collaborators without any ordering rule, use default mocks:

~~~java
@Test
void verifiesCollaboratorsWithoutOrderingContract() {
    InventoryPort inventory = createMock(InventoryPort.class);
    PaymentGateway payments = createMock(PaymentGateway.class);

    expect(inventory.reserve("SKU-BOOK", 1))
        .andReturn(true);
    expect(payments.charge("ORD-1", 1_250L))
        .andReturn("PAY-1");

    replay(inventory, payments);

    // Call the real service here.
    // Order between the two calls is not enforced by expectations.

    verify(inventory, payments);
}
~~~

This snippet illustrates default mocks. In a real test, instantiate the service and run the command before verifying. `replay(inventory, payments)` transitions both mocks to replay; `verify(inventory, payments)` checks expectations on both.

Swapping the order of the two expectations in the record phase does not turn that order into a contract on default mocks. On a strict mock/control, it does.

## 13. Nice Mocks Are Not a Safe Way to Ignore Ordering

Nice mocks accept undeclared calls and return default values. Example:

~~~java
PriceCatalog catalog = createNiceMock(PriceCatalog.class);
replay(catalog);

int price = catalog.unitPriceCents("SKU-UNKNOWN");

verify(catalog);
~~~

If a method returns `int`, an unexpected call returns `0`. This helps in some fixtures but carries a risk: code calling the wrong method might not fail immediately, and the default value can be silently accepted.

**Do not use nice mocks to avoid declaring required interactions.** When dependency behavior affects business outcomes, record explicit expectations so the test stays meaningful.

Nor is a nice mock a tool for verifying order. When order is needed, use a strict mock/control.

## 14. Recording Order with Exceptions and Failure Branches

EasyMock lets you declare exceptions on expectations:

~~~java
expect(payments.charge("ORD-102", 2_500L))
    .andThrow(new PaymentFailedException("ORD-102"));
~~~

When the service calls that method with matching arguments during replay, the exception is thrown. The strict control continues verifying subsequent interactions against the recorded expectations.

The compensation example in Section 9 proves:

- Inventory was reserved before charging.
- Charging threw an error.
- Inventory was released after the error.
- Repository was not called.

Do not record an expectation for `orders.save` in that test if the contract forbids saving when payment fails. If the code accidentally calls save, the strict mock catches the unexpected invocation.

If an exception is thrown asynchronously or in a callback on another thread, a strict control does not automatically synchronize threads. Await completion signals and design concurrency tests separately.

## 15. Mockito `InOrder`: The Corresponding Option in the Module

Because this module primarily teaches Mockito, you should know the equivalent with `InOrder`. Mockito has no record/replay. You stub normally, run the service, and then verify calls in sequence.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.mockito.InOrder;
import org.junit.jupiter.api.Test;

class PlaceOrderServiceMockitoOrderTest {
    @Test
    void verifiesReservationBeforeChargeAndSave() {
        InventoryPort inventory = mock(InventoryPort.class);
        PaymentGateway payments = mock(PaymentGateway.class);
        OrderRepository orders = mock(OrderRepository.class);

        when(inventory.reserve("SKU-BOOK", 2))
            .thenReturn(true);
        when(payments.charge("ORD-101", 2_500L))
            .thenReturn("PAY-101");

        PlaceOrderService service =
            new PlaceOrderService(inventory, payments, orders);

        Order expected = new Order(
            "ORD-101", "SKU-BOOK", 2, 2_500L, "PAY-101"
        );

        Order actual = service.place(new PlaceOrderCommand(
            "ORD-101", "SKU-BOOK", 2, 1_250L
        ));

        assertEquals(expected, actual);

        InOrder inOrder = inOrder(inventory, payments, orders);
        inOrder.verify(inventory).reserve("SKU-BOOK", 2);
        inOrder.verify(payments).charge("ORD-101", 2_500L);
        inOrder.verify(orders).save(expected);
    }
}
~~~

`InOrder` takes the mocks to observe; `inOrder.verify(...)` calls check the relative order of the selected invocations.

Key differences:

- EasyMock strict control enforces expectations during replay in the recorded sequence.
- Mockito `InOrder` verifies after exercising that the verified invocations occurred in sequence.
- Mockito `InOrder` can verify an ordered subset of calls; it does not automatically forbid every other invocation.
- If you want to forbid extra interactions, consider `verifyNoMoreInteractions` or appropriate assertions, but only when that belongs to the contract being protected.

You do not need to switch an entire Mockito suite to EasyMock just to verify one sequence. In this module, Mockito `InOrder` is usually more consistent when existing tests already use Mockito.

## 16. EasyMock and Mockito: Choosing Based on Your Existing Tests

| Aspect | EasyMock Strict Control | Mockito `InOrder` |
| --- | --- | --- |
| Declaring behavior | Record expectations directly on mocks | Stub with `when/thenReturn` |
| Mode switch | `replay()` | None |
| Order checking | While mocks run during replay | When calling `inOrder.verify(...)` |
| Multiple collaborators | Share `createStrictControl()` | Pass multiple mocks to `inOrder(...)` |
| Unexpected calls | Strict mock fails | Usually requires additional verify/checks if forbidden |
| Integration with existing Mockito tests | Must manage separate EasyMock lifecycle | More natural fit |
| Style | Expectation-first | Arrange–Act–Assert, verify afterward |

EasyMock and Mockito are separate libraries; never pass a mock created by one library into the verification API of the other. Stick to one framework per test group so the lifecycle stays readable.

## 17. When Should You NOT Verify Order?

Do not verify order just because the current code happens to call methods in a certain sequence. Examples that usually do not need strict ordering:

- Reading two independent configurations and combining them.
- Calling two pure calculations with no side effects.
- Fetching two fields from the same object.
- Calling two collaborators whose order does not affect output or state.
- Operations designed to run in parallel.
- Internal helpers split or merged during refactoring without changing external behavior.

An overly strict test fails when the implementation makes a valid reordering. That discourages refactoring and reduces the value of the test suite.

### Decision Questions

Before adding strict ordering, ask yourself:

1. If the two calls swap order, does it violate a business rule or cause a wrong side effect?
2. Can an external caller observe any difference?
3. Is there a way to assert the final result/state without locking internal ordering?
4. Is the order documented by the API, domain, or transaction contract?
5. If the system is concurrent, is there truly a total order, or only happens-before relationships?

Add order assertions only when there is a clear reason.

## 18. Ordering in Asynchronous and Concurrent Systems

Strict controls fit when a test has a synchronous, deterministic call sequence. With multiple threads or async callbacks, invocations can interleave differently across runs.

For example, two independent tasks submitted to an executor:

~~~java
executor.submit(() -> inventory.refresh("SKU-A"));
executor.submit(() -> inventory.refresh("SKU-B"));
~~~

If the contract does not require SKU-A to run before SKU-B, strict ordering between the two calls creates a flaky test. Instead:

- Wait for both tasks to finish using `Future`/`CompletionStage`/latch.
- Assert the final state or individual results.
- Check happens-before relationships only if the business logic requires them.
- Use fakes or deterministic executors when controlling concurrency.
- Do not verify concurrently on the same mock from multiple threads arbitrarily.

The order in which **calls start**, **calls are recorded**, and **side effects complete** can all differ. Neither `InOrder` nor a strict mock substitutes for synchronization, nor does it prove a transaction committed or a broker received a message.

## 19. Common Mistakes When Writing Strict Expectations

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Unexpected method call | Code called an unrecorded method | Check the contract and record an expectation if the call is needed |
| Expectation not met | Code did not call enough methods or exited early | Check inputs, conditions, and call counts |
| Invocation in wrong position | Code order differs from recorded order | Determine whether the order is genuinely part of the contract |
| Strict test fails after refactoring | Test locked implementation details | Switch to default mock or verify only critical ordering |
| `expectLastCall()` applied to wrong call | Not placed immediately after the void call being configured | Move immediately after the void invocation |
| Multiple mocks not jointly ordered | Each mock was created from an independent control | Create the mocks from the same `createStrictControl()` |
| Flaky async test | Scheduler does not guarantee total order | Await completion and assert required relationships |
| Nice mock hides errors | Unrecorded calls return default values | Use default/strict mocks and explicit expectations |

### A Frequent Design Mistake

Do not record the order of every call just to mirror the source code line for line. Identify crucial state transitions such as **reserve before charge** or **charge succeeds before save**. If a test only cares that the order is constructed properly, asserting on the record may be enough without checking every getter and helper.

## 20. Practice Exercises

**Exercise A — record/replay/verify:** Write an EasyMock test for `PriceCatalog.unitPriceCents("SKU-1")` returning 500. State the role of each of the three phases.

**Exercise B — default vs. strict:** A service calls two independent read-only collaborators. Why is a default mock better than a strict mock if order is not part of the contract?

**Exercise C — strict control:** Create `InventoryPort`, `PaymentGateway`, and `OrderRepository` from the same `createStrictControl()`. Record reserve → charge → save. What happens if the service charges before reserving?

**Exercise D — `void` method:** Record an expectation for `orders.save(order)` with `expectLastCall().once()`. Where must `expectLastCall()` be placed?

**Exercise E — out of stock:** Write a test recording only `inventory.reserve(...)` returning false. Why does an unexpected call to `payments.charge(...)` fail the test?

**Exercise F — compensation:** Payment throws an exception after reserving. Record `reserve → charge → release`. Why is there no `orders.save(...)` expectation?

**Exercise G — multiple controls:** Can three independently created strict mocks enforce a single cross-mock ordering sequence across all three? What is the right way to create them?

**Exercise H — Mockito:** Write the equivalent test using `InOrder` with three mocks. What is the difference in verification timing compared to EasyMock strict control?

**Exercise I — refactoring:** An implementation swaps the order of two independent config-reading calls. A strict test fails. Should you fix the implementation or the test? Explain based on the contract.

**Exercise J — concurrency:** Two tasks run independently and call the same collaborator. Why shouldn't you enforce A before B if the system makes no such guarantee?

**Exercise K — nice mock:** A method with no expectation returns `0`. Why can a business-logic test accidentally pass falsely when using a nice mock?

**Exercise L — choosing a framework:** An existing test suite uses Mockito. One test needs to verify reserve before charge. Why is `InOrder` usually better than introducing EasyMock just for that one test?

### Suggested Answers

| Exercise | Key Point |
| --- | --- |
| A | Record expectation, replay, call code, verify |
| B | Avoids locking meaningless order, reducing brittleness |
| C | Shared strict control catches the out-of-order invocation |
| D | Immediately after the void invocation being configured |
| E | Strict mock/control rejects unrecorded invocations |
| F | Release is compensation; without successful payment, do not save order |
| G | No; create all three mocks from the same `createStrictControl()` |
| H | Mockito verifies order after Act; EasyMock enforces during replay |
| I | Keep the test flexible if order is not part of the contract |
| J | Scheduler does not guarantee total order; await completion and assert outcomes |
| K | Default values can mask unexpected calls or missing stubs |
| L | Keeps one consistent framework/lifecycle; use `InOrder` on Mockito mocks |

## 21. Checklist Before Verifying Call Order

- [ ] I have confirmed call order is **part of the business contract**.
- [ ] Reordering the calls causes an observable failure or wrong side effect.
- [ ] I verify only critical interactions, without recording every internal helper.
- [ ] I understand EasyMock's record → replay → verify.
- [ ] I choose default, strict, or nice mock according to desired behavior.
- [ ] When ordering spans multiple collaborators, they are created from the same `createStrictControl()`.
- [ ] I configure `void` method expectations immediately with `expectLastCall()`.
- [ ] Tests check outputs or required state, not just call order.
- [ ] I do not use nice mocks to hide unexpected calls.
- [ ] Error/compensation branches have meaningful sequential expectations.
- [ ] I do not impose a total order on concurrent operations that make no such guarantee.
- [ ] For async code, I await completion before verifying.
- [ ] If the suite already uses Mockito, I consider `InOrder` before adding EasyMock.
- [ ] I do not mix EasyMock and Mockito mocks in the same lifecycle.
- [ ] Tests still allow refactoring internal steps that do not affect the contract.

### References

- [EasyMock — User Guide](https://easymock.org/user-guide.html)
- [EasyMock — API IMocksControl](https://easymock.org/api/org.easymock/org/easymock/IMocksControl.html)
- [EasyMock — API EasyMock](https://easymock.org/api/org.easymock/org/easymock/EasyMock.html)
- [Mockito — InOrder verification](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/InOrder.html)
- [Mockito — Mockito API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/)

---

**Key Takeaways:** Verify call order when it protects a meaningful rule, such as **reserving stock before charging payment**. EasyMock strict controls record expectations sequentially and enforce them during replay; Mockito `InOrder` verifies selected invocations after code runs. If order is not part of the contract or operations run concurrently, check outcomes and required relationships rather than locking tests to an incidental execution schedule.
