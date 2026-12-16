# Creating `InOrder` for One or Multiple Mocks

## 1. When do we need to verify invocation order?

In Java unit tests, **Mockito** helps create mocks for dependencies such as repositories, payment gateways, and event-publishing systems. `verify(mock).method(...)` checks whether a call occurred and defaults to requiring it exactly once, but **it does not automatically check order** relative to other calls.

Some business requirements genuinely depend on order. For example, in a simple processing flow:

1. Capture payment via the payment gateway.
2. Mark the order as paid.
3. Publish a payment-succeeded notification event.

Publishing the event **before** updating state may cause event consumers to read stale data. When this ordering is part of the contract of the class under test, Mockito provides **`InOrder`** to verify that interactions occurred in the expected sequence.

The goals of this lesson in the **Invocation Order** chapter are to:

- Create `InOrder` via `inOrder(mock)` for **one mock** or `inOrder(mock1, mock2, ...)` for **multiple mocks**.
- Use `inOrder.verify(...)` to verify the order of selected invocations.
- Distinguish regular verification from ordered verification.
- Understand that `InOrder` **does not by default require all calls to be adjacent** or forbid other interactions.
- Lock order into tests only when order has business significance, avoiding tests that become brittle during refactoring.

## 2. Syntax for creating `InOrder`

`InOrder` lives in package `org.mockito`, while the factory method `inOrder(...)` is a static API on `Mockito`:

~~~java
import org.mockito.InOrder;
import static org.mockito.Mockito.inOrder;

// Assume repository, payments, and events are mocks.
InOrder onlyRepository = inOrder(repository);
InOrder acrossPorts = inOrder(repository, payments, events);
~~~

After creating it, call `verify(...)` **on the `InOrder` object**, not just `Mockito.verify(...)`:

~~~java
InOrder order = inOrder(payments, repository, events);

order.verify(payments).capture("order-17", 125_000L);
order.verify(repository).markPaid("order-17");
order.verify(events).paymentCaptured("order-17", "receipt-9");
~~~

The snippet above requires the `capture` call to be found **before** `markPaid`, and `markPaid` to be found **before** `paymentCaptured` in the interaction history. The calls must actually occur during the **Act** phase of the test; `InOrder` does not invoke these ports on behalf of the application.

### One mock or multiple mocks?

| Creation style | Verification scope | Example |
| --- | --- | --- |
| `inOrder(repository)` | Order between methods on the same mock. | `findById` before `markPaid`. |
| `inOrder(payments, events)` | Interaction order spanning two mocks. | `capture` before `paymentCaptured`. |
| `inOrder(repository, payments, events)` | Interaction order involving three mocks. | Read data, capture payment, update, publish event. |

You can only call `inOrder.verify(aMock)` for **a mock that was passed into `inOrder(...)`**. If a mock is not in the tracked list, add it when creating `InOrder` or verify it using regular `verify(mock)`.

## 3. Self-contained JUnit 5 and Mockito example

The example uses **Java 17**, **JUnit Jupiter**, and **Mockito 5**. In a Maven project, declare the corresponding test dependencies (a test runner supporting JUnit Platform is required):

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-junit-jupiter</artifactId>
    <version>5.15.2</version>
    <scope>test</scope>
</dependency>
~~~

These are **pinned illustrative versions**, not a claim about the latest versions. If your project already manages dependencies via Maven/Gradle, use the versions chosen by the project.

Create `src/test/java/demo/InvocationOrderTest.java`:

~~~java
package demo;

import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class InvocationOrderTest {

    record Order(String id, long amountCents) {}
    record Receipt(String id) {}

    interface OrderRepository {
        Optional<Order> findById(String orderId);
        void markPaid(String orderId);
    }

    interface PaymentPort {
        Receipt capture(String orderId, long amountCents);
    }

    interface EventPublisher {
        void paymentCaptured(String orderId, String receiptId);
    }

    // Real object containing business rules and ordering.
    static final class PaymentService {
        private final OrderRepository orders;
        private final PaymentPort payments;
        private final EventPublisher events;

        PaymentService(OrderRepository orders,
                       PaymentPort payments,
                       EventPublisher events) {
            this.orders = orders;
            this.payments = payments;
            this.events = events;
        }

        void confirm(String orderId) {
            Order order = orders.findById(orderId)
                .orElseThrow(() ->
                    new IllegalArgumentException("Order not found"));

            Receipt receipt = payments.capture(
                order.id(), order.amountCents());

            orders.markPaid(order.id());
            events.paymentCaptured(order.id(), receipt.id());
        }
    }

    @Mock OrderRepository orders;
    @Mock PaymentPort payments;
    @Mock EventPublisher events;

    @Test
    void verifiesOrderAcrossThreeMocks() {
        when(orders.findById("order-17"))
            .thenReturn(Optional.of(new Order("order-17", 125_000L)));
        when(payments.capture("order-17", 125_000L))
            .thenReturn(new Receipt("receipt-9"));

        PaymentService service = new PaymentService(
            orders, payments, events);

        // Act: invoke real service; Mockito only records interactions.
        service.confirm("order-17");

        // Assert: only check the effect sequence that must follow order.
        InOrder order = inOrder(payments, orders, events);
        order.verify(payments).capture("order-17", 125_000L);
        order.verify(orders).markPaid("order-17");
        order.verify(events)
            .paymentCaptured("order-17", "receipt-9");
    }

    @Test
    void verifiesTwoMethodsOnTheSameMock() {
        when(orders.findById("order-18"))
            .thenReturn(Optional.of(new Order("order-18", 45_000L)));
        when(payments.capture("order-18", 45_000L))
            .thenReturn(new Receipt("receipt-10"));

        PaymentService service = new PaymentService(
            orders, payments, events);
        service.confirm("order-18");

        InOrder repositoryOrder = inOrder(orders);
        repositoryOrder.verify(orders).findById("order-18");
        repositoryOrder.verify(orders).markPaid("order-18");
    }

    @Test
    void failedCaptureDoesNotUpdateStateOrPublish() {
        when(orders.findById("order-19"))
            .thenReturn(Optional.of(new Order("order-19", 70_000L)));
        when(payments.capture("order-19", 70_000L))
            .thenThrow(new IllegalStateException("Payment unavailable"));

        PaymentService service = new PaymentService(
            orders, payments, events);

        assertThrows(IllegalStateException.class,
            () -> service.confirm("order-19"));

        // On the error branch, order verification is unnecessary.
        verify(orders, never()).markPaid("order-19");
        verifyNoInteractions(events);
    }
}
~~~

In the first test, `findById(...)` occurs before `capture(...)` but **is not verified with `InOrder`**. The test remains valid because the intent is to verify the **three critical effects**: capturing payment, updating state, and publishing the event.

In the second test, the same `orders` object receives two methods; `inOrder(orders)` is sufficient to verify that `findById` precedes `markPaid`. There is no need to include `payments` or `events` if their order is not part of this scenario's goal.

In the third test, the service throws an exception when the payment port fails. What matters is **not recording the payment and not publishing the event**. `never()` and `verifyNoInteractions(...)` express this requirement more directly than trying to construct an `InOrder` sequence for calls that did not happen.

Run the example in a Maven project with Surefire supporting JUnit Jupiter:

~~~powershell
mvn -Dtest=InvocationOrderTest test
~~~

The expected output is **3 tests, 0 failures, 0 errors**. This is a unit test example only; it does not open connections to a real database, payment provider, or message broker.

## 4. How does `InOrder.verify` differ from `Mockito.verify`?

Suppose the service performs the calls in the **wrong order**:

~~~java
events.paymentCaptured("order-17", "receipt-9");
payments.capture("order-17", 125_000L);
orders.markPaid("order-17");
~~~

The following order-insensitive checks **can all pass**:

~~~java
verify(payments).capture("order-17", 125_000L);
verify(orders).markPaid("order-17");
verify(events).paymentCaptured("order-17", "receipt-9");
~~~

They only ask whether each call occurred the expected number of times with the right arguments. To verify the **capture → markPaid → publish** relationship, use:

~~~java
InOrder order = inOrder(payments, orders, events);
order.verify(payments).capture("order-17", 125_000L);
order.verify(orders).markPaid("order-17");
order.verify(events).paymentCaptured("order-17", "receipt-9");
~~~

This `InOrder` sequence will fail the expected order check if `paymentCaptured` actually happened before the actions required to precede it.

**Do not infer** that having `InOrder` makes a test better. If the order of two operations can be swapped without affecting the contract, regular verification or state assertions may be more resilient.

## 5. `InOrder` does not require calls to be adjacent

Suppose the interaction history across mocks looks like:

~~~text
1. orders.findById("order-17")
2. payments.capture("order-17", 125000)
3. orders.markPaid("order-17")
4. events.paymentCaptured("order-17", "receipt-9")
~~~

Verifying steps **2 → 3 → 4** in sequence can pass even though step 1 sits between the start of the workflow and the `capture` call. `InOrder` verifies that **the selected calls appear in sequence**, without requiring them to be the only calls present.

A simple example on the same mock:

~~~java
interface AuditPort {
    void record(String event);
}

AuditPort audit = mock(AuditPort.class);
audit.record("BEGIN");
audit.record("DETAIL");
audit.record("DONE");

InOrder order = inOrder(audit);
order.verify(audit).record("BEGIN");
order.verify(audit).record("DONE");
~~~

This snippet illustrates **non-adjacent** verification: `DETAIL` may sit between the two verified events. However, this example **does not check** the value `DETAIL` or require that call's presence or absence.

If you need to verify all three events in order, add:

~~~java
InOrder fullOrder = inOrder(audit);
fullOrder.verify(audit).record("BEGIN");
fullOrder.verify(audit).record("DETAIL");
fullOrder.verify(audit).record("DONE");
~~~

A new `InOrder` instance starts its own check over the mocks' history. You do not create a new instance for **each** `verify` call; within a single ordered check sequence, reuse the **same `InOrder` object**.

## 6. Can `times(n)`, matchers, and captors be used in `InOrder`?

`InOrder.verify(...)` also supports verification modes such as `times(n)`:

~~~java
AuditPort audit = mock(AuditPort.class);
audit.record("TRY");
audit.record("TRY");
audit.record("DONE");

InOrder order = inOrder(audit);
order.verify(audit, times(2)).record("TRY");
order.verify(audit).record("DONE");
~~~

This example makes sense **if the retry count and completion order are requirements that must be proven**. Do not count every call if a valid refactoring could change the count without affecting observable behavior.

For arguments, regular argument matcher rules still apply:

~~~java
InOrder order = inOrder(payments, orders);
order.verify(payments)
    .capture(eq("order-17"), eq(125_000L));
order.verify(orders)
    .markPaid(eq("order-17"));
~~~

In a mock invocation with multiple arguments, if a matcher is used for one argument, **all remaining arguments of that call must also use matchers**, such as `eq(...)`. In this example, `eq(...)` is not mandatory because checking all literals directly is also valid.

`ArgumentCaptor` can also be used in ordered verification:

~~~java
ArgumentCaptor<String> idCaptor =
    ArgumentCaptor.forClass(String.class);

InOrder order = inOrder(payments, orders);
order.verify(payments).capture("order-17", 125_000L);
order.verify(orders).markPaid(idCaptor.capture());

assertEquals("order-17", idCaptor.getValue());
~~~

In the snippet above, the two mocks are assumed to have already received interactions from a real service; `org.mockito.ArgumentCaptor` and JUnit assertions must be imported. If you only need to verify a specific order ID, `markPaid("order-17")` is usually more concise than a captor. Use a captor when the payload is complex or multiple business fields must be inspected.

## 7. `InOrder.verifyNoMoreInteractions()` and the over-verification trap

After verifying the expected order, you can require that no unverified interactions remain **after the last verified interaction** on the tracked mocks:

~~~java
InOrder order = inOrder(orders, payments, events);
order.verify(orders).findById("order-17");
order.verify(payments).capture("order-17", 125_000L);
order.verify(orders).markPaid("order-17");
order.verify(events)
    .paymentCaptured("order-17", "receipt-9");
order.verifyNoMoreInteractions();
~~~

However, `InOrder.verifyNoMoreInteractions()` is **not the same** as `Mockito.verifyNoMoreInteractions(mock1, ...)`. The `InOrder` version focuses on calls **after the last verified position**, so unverified interactions **before it** do not necessarily fail this check. For example:

~~~java
AuditPort audit = mock(AuditPort.class);
audit.record("START");
audit.record("DONE");

InOrder order = inOrder(audit);
order.verify(audit).record("DONE");
order.verifyNoMoreInteractions(); // May pass: START happened before DONE.
~~~

Conversely, `Mockito.verifyNoMoreInteractions(audit)` can detect `START` as an unverified interaction.

To avoid misunderstandings, remember:

- `InOrder.verifyNoMoreInteractions()` is a check relative to the **last position in the ordered sequence**.
- `Mockito.verifyNoMoreInteractions(mock)` examines **unverified interactions** on that mock regardless of whether they came before or after.
- Both can make tests brittle when valid interactions are added. Use them only if **producing no additional calls** is truly part of the contract.

## 8. Common mistakes when creating or using `InOrder`

| Scenario | Why does it happen? | How to fix it |
| --- | --- | --- |
| Using `verify(mock)` for each call and assuming order was checked | `Mockito.verify` imposes no ordering constraint between independent calls. | Create one `InOrder` and call `order.verify(...)` sequentially per the contract. |
| Calling `order.verify(otherMock)` on an unregistered mock | `otherMock` is not in the list passed to `inOrder(...)`. | Add the mock when creating `InOrder` or use separate verification. |
| Verifying the reverse order of effects | The test expects a different workflow than actual execution. | Check against the **business contract** and fix the service if the order is genuinely wrong. |
| Adding `verifyNoMoreInteractions()` to every test | A single valid extra call can break the test. | Only check "no more calls" when that is a mandatory condition. |
| Using `InOrder` to prove transaction/atomicity | Mocks only record method-call order in unit tests. | Integration tests with a real database, outbox, or message broker are needed. |
| Creating `InOrder` and verifying only one single call | There is no ordering relationship between two actions to prove. | Regular `verify(mock).method(...)` is sufficient. |
| Testing concurrent execution by forcing a global order | Actual order may be non-deterministic and not part of the contract. | Check invariants, synchronization, or truly contracted ordering bounds. |
| Creating a new mock after running the service and verifying that mock | The new mock does not contain the service's invocation history. | Pass the exact same mock instances to the service and `inOrder(...)`. |

### How to diagnose test failures

When `InOrder` cannot find an expected call after already-verified calls, Mockito usually outputs details about the wanted call, actual calls, and ordering mismatch. Check:

1. Was the real service invoked in the **Act** step?
2. Are you verifying the exact same mock instances passed into the service?
3. Did `InOrder` register all mocks that need to be tracked?
4. Do the `verify` arguments match? Is a matcher too broad or violating matcher rules?
5. Does the verified order truly belong to the contract, or is it just an implementation detail?

If the service did not call a method at all, that is a **missing interaction** error, not necessarily a **reversed order** error. If the service called it with different arguments, that may be a data bug; distinguish these before editing code.

## 9. Use `InOrder` sparingly to keep tests resilient

The `PaymentService` example places `capture` before `markPaid` and `paymentCaptured`. If this is the application's commitment, verifying order is helpful. However, real systems may use a transactional outbox, retry mechanisms, or other rules. In those cases, tests must follow the **actual contract** rather than forcing every system into the exact three steps of this example.

Use `InOrder` when:

- Order directly affects the correctness of the business workflow.
- An operation may only occur after a preceding condition or effect has completed.
- A later call must not precede an earlier call on the same protocol.

You usually **do not need** `InOrder` when:

- Two independent calls can be reordered without changing the outcome.
- The test only needs to confirm a notification was sent with the right data or not sent on failure.
- The goal is to check output values, exceptions, or state without committing to method-call order.

Do not try to use `InOrder` as a replacement for **integration** tests. For instance, observing `markPaid` called before `paymentCaptured` does not prove a transaction committed before a real broker received the event, nor does it prove idempotency or resilience under network failures.

## 10. Practice exercises

Using `InvocationOrderTest` from section 3, perform each experiment individually:

1. In `verifiesOrderAcrossThreeMocks`, swap the order of `order.verify(orders).markPaid(...)` and `order.verify(events).paymentCaptured(...)`. Observe verification failing because the expected order no longer matches history; then restore it.
2. Add `order.verify(orders).findById("order-17")` **before** `order.verify(payments).capture(...)` using an `InOrder` created with all three mocks. The full sequence will also verify the initial data read step.
3. Try creating `InOrder onlyPayments = inOrder(payments)`, then calling `onlyPayments.verify(orders).markPaid(...)`. Observe the error because `orders` is not part of `onlyPayments`'s mock set.
4. Use a new `InOrder` for `orders` alone to verify `findById` before `markPaid`, then verify the event emission using regular `verify(events)`. Explain why only part of the test carries an ordering constraint.
5. Try adding a `orders.findById("order-17")` call at the beginning or end of the history (in a separate experimental test) and compare `InOrder.verifyNoMoreInteractions()` with `Mockito.verifyNoMoreInteractions(orders)`. Only keep a "no more interactions" assertion if the business requires it.

**Completion criteria:** learners can create `InOrder` for one or multiple mocks, use `order.verify(mock).method(...)` sequentially, understand that `verify(mock)` does not verify order, and explain why **only genuinely important ordering constraints should be verified**.

**Key takeaway:** `InOrder` is a tool for **verifying interaction sequence**, not a tool for executing calls in sequence, and it does not guarantee real-system effects. Use one `InOrder` for the relevant mocks, verify only the milestones belonging to the contract, and combine with regular assertions/verifications when order does not matter. That keeps unit tests meaningful and less likely to break during refactoring.
