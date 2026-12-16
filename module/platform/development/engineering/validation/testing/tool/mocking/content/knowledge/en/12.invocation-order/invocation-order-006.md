# Distinguishing Invocation Order from Task Completion Order

In Java unit tests with Mockito, `InOrder.verify(...)` is commonly used to prove that methods on one or more mocks were called in a specific order. However, **"method A was called before method B" does not mean "task A finished before task B started."** This difference becomes especially critical with asynchronous processing, message queues, callbacks, `CompletableFuture`, or operations dispatching requests to external systems.

For instance, a service might call `repository.save(...)` and then `publisher.publish(...)` in that exact order in Java code. If `save(...)` merely *initiates an asynchronous write request*, the `publish(...)` call can easily occur **before the data is successfully saved**. A test using only `InOrder` can still pass, even though the business requirement "emit the event only after saving finishes" has been violated.

This lesson belongs to the **Invocation Order** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. The goal is to use test doubles and Mockito to isolate dependencies, know how to verify interaction order with `InOrder`, verify **completion state** with appropriate tools, and avoid creating tests that become brittle during refactoring by verifying too many implementation steps.

## 1. Three points in time that must not be equated

For an operation that can run asynchronously, distinguish:

| Concept | What happened? | Observed with what in a unit test? |
| --- | --- | --- |
| **Invocation** | Code called `port.save(id)` or `port.send(event)` | Mockito `verify`, `InOrder`; inspect arguments via matchers or `ArgumentCaptor` |
| **Method return** | The Java call returned a value, e.g., `CompletableFuture` | Assertions on the return value, or using a test double to simulate the returned value |
| **Actual completion** | Data write finished, payment succeeded, callback received response, future completed | Check `isDone()`, future/callback result, business state, or a deliberate completion signal |

For **synchronous methods** implemented per contract, two consecutive call statements on one thread typically have sequential timing: the first call returns before the second statement executes. Yet that only says **the method returned**. If the first method only enqueued a request or spawned a background task, the work it started may still be unfinished.

```mermaid
flowchart TD
    A["Call save(id)"] --> B["save returns a pending CompletableFuture"]
    B --> C["Call publish(event)"]
    C --> D["save finally completes"]
    A -. "Observed by InOrder" .-> C
    D -. "Requires separate completion check" .-> E["Future result or business state"]
```

**Foundational conclusion:** `InOrder` observes **the order of calls recorded by Mockito on mocks**. It does not inherently know whether the work behind each call has written to a database, captured payment, sent an email, or finished remote processing.

## 2. What can `InOrder` do?

Mockito lets you create an order verifier via:

```java
import org.mockito.InOrder;
import static org.mockito.Mockito.inOrder;

InOrder order = inOrder(firstMock, secondMock);
order.verify(firstMock).firstMethod();
order.verify(secondMock).secondMethod();
```

In this illustration, `firstMock` and `secondMock` are already-created mocks; `firstMethod()` and `secondMethod()` are methods of their respective interfaces. Meaning: **matching calls were recorded** in the requested order.

- `inOrder(mock1, mock2)` can verify sequence across **multiple mocks**.
- `inOrder(mock)` also works when checking the order of calls on **the same mock**.
- `order.verify(mock).method(...)` still supports `eq`, `argThat`, `anyString`, `times(...)`, and compatible matchers/modes.
- `order.verify(...)` checks interactions; **it does not return the result of completed work**.
- `order.verifyNoMoreInteractions()` can verify no unverified interactions remain **after the current point in the order**; do not add it out of habit when other interactions are not part of the contract.

`InOrder` is not needed if you only want to know a single call occurred:

```java
verify(repository).save("O-42");
```

Here `verify(...)` only checks the `save("O-42")` call, without asserting whether it occurred before or after any other call.

## 3. Synchronous example: call order reflects workflow contract

Suppose a purchasing workflow has three **synchronous** steps: reserve inventory, capture billing, publish receipt. The illustrative code uses Java 17 and JUnit 5.

### Business code

```java
interface InventoryPort {
    String reserve(String sku, int quantity);
}

interface BillingPort {
    String charge(String reservationId);
}

interface ReceiptPort {
    void publish(String paymentId);
}

record PurchaseReceipt(String reservationId, String paymentId) {}

final class PurchaseService {
    private final InventoryPort inventory;
    private final BillingPort billing;
    private final ReceiptPort receiptPort;

    PurchaseService(
        InventoryPort inventory,
        BillingPort billing,
        ReceiptPort receiptPort
    ) {
        this.inventory = inventory;
        this.billing = billing;
        this.receiptPort = receiptPort;
    }

    PurchaseReceipt buy(String sku, int quantity) {
        String reservationId = inventory.reserve(sku, quantity);
        String paymentId = billing.charge(reservationId);
        receiptPort.publish(paymentId);
        return new PurchaseReceipt(reservationId, paymentId);
    }
}
```

### Result and interaction-order test

```java
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class PurchaseServiceTest {
    @Test
    void reservesBeforeChargingAndPublishesReceiptLast() {
        InventoryPort inventory = mock(InventoryPort.class);
        BillingPort billing = mock(BillingPort.class);
        ReceiptPort receiptPort = mock(ReceiptPort.class);

        when(inventory.reserve("SKU-7", 2)).thenReturn("RES-1");
        when(billing.charge("RES-1")).thenReturn("PAY-9");

        PurchaseService service =
            new PurchaseService(inventory, billing, receiptPort);

        PurchaseReceipt result = service.buy("SKU-7", 2);

        assertEquals(new PurchaseReceipt("RES-1", "PAY-9"), result);

        InOrder order = inOrder(inventory, billing, receiptPort);
        order.verify(inventory).reserve("SKU-7", 2);
        order.verify(billing).charge("RES-1");
        order.verify(receiptPort).publish("PAY-9");
    }
}
```

Here `InOrder` is valuable when the requirement **reserve stock before charging, charge before publishing receipt** is a real constraint. Stubbing defines the values returned by dependencies, the assertion checks `PurchaseReceipt`, and `InOrder` verifies the sequence of interactions with external ports.

If the order were merely an implementation choice and the test only needed to ensure the final receipt ID was correct, verifying all three steps could be **over-verification**: valid internal architectural changes would break the test. Confirm whether order is a business contract or data-safety requirement.

**Limitation right within this example:** mock `receiptPort.publish(...)` is `void` and does not publish a real notification. The test verifies that *the publish call was requested*, not that a downstream system received or processed the notification.

## 4. Asynchronous trap: `InOrder` passes while work is unfinished

Instead of returning synchronously, suppose storage returns a `CompletableFuture`. The service invokes saving the document and then notifies that the document was received:

```java
import java.util.concurrent.CompletableFuture;

interface StoragePort {
    CompletableFuture<String> save(String documentId);
}

interface MessagePort {
    void publishSaved(String documentId);
}

final class SubmissionService {
    private final StoragePort storage;
    private final MessagePort messages;

    SubmissionService(StoragePort storage, MessagePort messages) {
        this.storage = storage;
        this.messages = messages;
    }

    CompletableFuture<String> submit(String documentId) {
        CompletableFuture<String> result = storage.save(documentId);
        messages.publishSaved(documentId);
        return result;
    }
}
```

This code **can be business-incorrect** if the `publishSaved` event must appear *only after saving completes*. The `save` call happens before `publishSaved`, yet the `result` future may still be pending.

### Test proving calls ran in order before completion

```java
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class SubmissionServiceInvocationTest {
    @Test
    void showsPublishingCanHappenBeforeSaveCompletes() {
        StoragePort storage = mock(StoragePort.class);
        MessagePort messages = mock(MessagePort.class);
        CompletableFuture<String> pendingSave = new CompletableFuture<>();
        when(storage.save("DOC-1")).thenReturn(pendingSave);

        CompletableFuture<String> result =
            new SubmissionService(storage, messages).submit("DOC-1");

        InOrder order = inOrder(storage, messages);
        order.verify(storage).save("DOC-1");
        order.verify(messages).publishSaved("DOC-1");

        // Even though publish has been called, the save operation is not done.
        assertFalse(pendingSave.isDone());
        assertFalse(result.isDone());

        pendingSave.complete("STORED");
        assertEquals("STORED", result.join());
        verify(messages).publishSaved("DOC-1");
    }
}
```

This illustrative test **passes**, exposing an insufficiently guaranteed design. `InOrder` proves **method invocation** order; the two `isDone()` assertions prove that by the time the notification was sent, the save future had not yet completed.

Having `pendingSave.complete("STORED")` occur **after** the `verify` step is controlled directly by the test. No `Thread.sleep(...)`, real executor, or time-based waiting is needed, so the result is deterministic.

**Distinguish the meaning of the two calls**:

- `storage.save("DOC-1")`: the save request was dispatched to the dependency.
- `pendingSave.complete("STORED")`: the simulated save result was marked completed by the test.

In a real system, a future may complete successfully, complete exceptionally, or never complete; those scenarios must be handled at the application level. `InOrder` does not tell you which state occurred.

## 5. Fixing the flow: notify only after the future completes

If the rule is **emit the event only after saving succeeds**, chain the notification to the completion of `CompletableFuture`:

```java
import java.util.concurrent.CompletableFuture;

final class AfterSaveService {
    private final StoragePort storage;
    private final MessagePort messages;

    AfterSaveService(StoragePort storage, MessagePort messages) {
        this.storage = storage;
        this.messages = messages;
    }

    CompletableFuture<String> submit(String documentId) {
        return storage.save(documentId)
            .thenApply(savedId -> {
                messages.publishSaved(documentId);
                return savedId;
            });
    }
}
```

`thenApply(...)` runs the transformation function after the `save` stage completes **successfully**. In this example, the callback calls `publishSaved` and returns `savedId`; the resulting future completes normally only after the callback finishes. If the save stage completes exceptionally, `thenApply` does not run, so the notification is not sent.

### Testing right at the "not done / done" boundary

```java
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class AfterSaveServiceTest {
    @Test
    void publishesOnlyAfterSaveCompletesSuccessfully() {
        StoragePort storage = mock(StoragePort.class);
        MessagePort messages = mock(MessagePort.class);
        CompletableFuture<String> pendingSave = new CompletableFuture<>();
        when(storage.save("DOC-1")).thenReturn(pendingSave);

        CompletableFuture<String> result =
            new AfterSaveService(storage, messages).submit("DOC-1");

        verify(storage).save("DOC-1");
        verifyNoInteractions(messages); // Save result not available yet.
        assertFalse(result.isDone());

        pendingSave.complete("STORED");

        assertEquals("STORED", result.join());
        verify(messages).publishSaved("DOC-1");

        InOrder order = inOrder(storage, messages);
        order.verify(storage).save("DOC-1");
        order.verify(messages).publishSaved("DOC-1");
    }
}
```

The crucial point is not just the two `InOrder.verify(...)` lines at the end, but **`verifyNoInteractions(messages)` before completing the future**. It proves the notification is not sent prematurely. After `pendingSave.complete(...)`, the test checks both the task result and the notification call.

In another implementation, if `publishSaved` itself is asynchronous and returns `CompletableFuture<Void>`, waiting on the save future alone **still does not guarantee publish completion**. In that case, you need to wait on the publish stage by composing futures, e.g., `thenCompose(...)`.

### Testing the error path: do not emit the event when save fails

```java
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class AfterSaveFailureTest {
    @Test
    void doesNotPublishIfSaveFails() {
        StoragePort storage = mock(StoragePort.class);
        MessagePort messages = mock(MessagePort.class);
        CompletableFuture<String> pending = new CompletableFuture<>();
        when(storage.save("DOC-BAD")).thenReturn(pending);

        CompletableFuture<String> result =
            new AfterSaveService(storage, messages).submit("DOC-BAD");

        pending.completeExceptionally(
            new IllegalStateException("Storage unavailable")
        );

        assertThrows(java.util.concurrent.CompletionException.class, result::join);
        verifyNoInteractions(messages);
    }
}
```

This case guarantees "do not report success if saving fails." It verifies a **business condition**, not an arbitrary implementation order.

## 6. `thenApply`, `thenCompose`, and `thenCombine`: what relationship between tasks?

`CompletableFuture` methods express different relationships:

| Chaining method | Meaning | Imposes completion-order constraint? |
| --- | --- | --- |
| `first.thenApply(value -> transform(value))` | Compute only after `first` completes successfully | Yes, `transform` depends on `first`'s result |
| `first.thenCompose(value -> nextAsync(value))` | Start the next stage only after `first` completes successfully, then **flatten** the nested future | Causal relationship: the next stage starts only when the prior stage succeeds |
| `first.thenCombine(second, (a, b) -> ...)` | Wait for **both** futures to complete successfully and combine results | Does not require `first` to complete before `second` |
| `CompletableFuture.allOf(first, second)` | Wait for both futures to complete | Does not impose a completion order between them |

Example requiring **reservation to succeed before invoking payment**:

```java
import java.util.concurrent.CompletableFuture;

interface ReservationPort {
    CompletableFuture<String> reserve(String orderId);
}

interface ChargePort {
    CompletableFuture<String> charge(String reservationId);
}

final class AsyncCheckoutService {
    private final ReservationPort reservation;
    private final ChargePort charge;

    AsyncCheckoutService(ReservationPort reservation, ChargePort charge) {
        this.reservation = reservation;
        this.charge = charge;
    }

    CompletableFuture<String> checkout(String orderId) {
        return reservation.reserve(orderId)
            .thenCompose(charge::charge);
    }
}
```

`thenCompose(charge::charge)` creates a **dependency constraint**: `charge` cannot be called before `reserve` completes successfully and provides `reservationId`. The returned future from `checkout` also waits for the charge future to complete.

### Testing two completion milestones

```java
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class AsyncCheckoutServiceTest {
    @Test
    void startsChargeOnlyAfterReservationCompletes() {
        ReservationPort reservation = mock(ReservationPort.class);
        ChargePort charge = mock(ChargePort.class);
        CompletableFuture<String> reservationDone = new CompletableFuture<>();
        CompletableFuture<String> chargeDone = new CompletableFuture<>();

        when(reservation.reserve("O-42")).thenReturn(reservationDone);
        when(charge.charge("RES-42")).thenReturn(chargeDone);

        CompletableFuture<String> result =
            new AsyncCheckoutService(reservation, charge).checkout("O-42");

        verify(reservation).reserve("O-42");
        verifyNoInteractions(charge);
        assertFalse(result.isDone());

        reservationDone.complete("RES-42");
        verify(charge).charge("RES-42");
        assertFalse(result.isDone()); // Charge is still pending.

        chargeDone.complete("PAY-42");
        assertEquals("PAY-42", result.join());

        InOrder order = inOrder(reservation, charge);
        order.verify(reservation).reserve("O-42");
        order.verify(charge).charge("RES-42");
    }
}
```

The test verifies **three distinct important facts**: the `reserve` call occurred; `charge` had **not** been called while `reserve` was unfinished; and the returned checkout future completed only after `charge` also completed. `InOrder` verifies call order as supporting evidence, rather than replacing the two future-state assertions.

If you only checked `order.verify(reservation).reserve(...)` followed by `order.verify(charge).charge(...)`, an implementation that invoked payment prematurely could still pass the test.

## 7. Two calls invoked in order A → B yet completing B → A

Sometimes a system deliberately **starts two independent tasks** without waiting for the first to finish before starting the second:

```java
import java.util.concurrent.CompletableFuture;

interface JobPort {
    CompletableFuture<String> run(String jobId);
}

final class ParallelCoordinator {
    private final JobPort jobs;

    ParallelCoordinator(JobPort jobs) {
        this.jobs = jobs;
    }

    CompletableFuture<String> runBoth() {
        CompletableFuture<String> a = jobs.run("A");
        CompletableFuture<String> b = jobs.run("B");
        return a.thenCombine(b, (av, bv) -> av + "+" + bv);
    }
}
```

Test where the two futures complete in **reverse order**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class ParallelCoordinatorTest {
    @Test
    void invocationOrderAndCompletionOrderCanBeOpposite() {
        JobPort jobs = mock(JobPort.class);
        CompletableFuture<String> futureA = new CompletableFuture<>();
        CompletableFuture<String> futureB = new CompletableFuture<>();
        List<String> completions = new ArrayList<>();
        futureA.thenRun(() -> completions.add("A"));
        futureB.thenRun(() -> completions.add("B"));

        when(jobs.run("A")).thenReturn(futureA);
        when(jobs.run("B")).thenReturn(futureB);

        CompletableFuture<String> combined =
            new ParallelCoordinator(jobs).runBoth();

        InOrder order = inOrder(jobs);
        order.verify(jobs).run("A");
        order.verify(jobs).run("B");

        futureB.complete("B-DONE");
        assertFalse(combined.isDone());
        futureA.complete("A-DONE");

        assertEquals(List.of("B", "A"), completions);
        assertEquals("A-DONE+B-DONE", combined.join());
    }
}
```

Here:

- **Invocation order** on the mock: `run("A")` then `run("B")`; `InOrder` verifies it accurately.
- **Completion order** is controlled explicitly by the test: `futureB` completes before `futureA`; `completions` is `["B", "A"]`.
- `thenCombine` produces the result when **both** futures have completed, without requiring A to finish before B.

This is **not** a random race condition: the test executes the two `complete(...)` calls sequentially on the same thread with no `Thread.sleep`. In a real runtime environment, completion order can depend on thread scheduling, network latency, or external systems.

## 8. Testing completion timing: picking the right evidence

| Requirement to prove | Tool/observation to use |
| --- | --- |
| Calling `reserve` before `charge` | `InOrder` across mocks |
| `charge` **not called yet** before `reserve` completes | Test-controlled pending future + `verifyNoInteractions(charge)` prior to completion |
| Workflow not finished while `charge` is pending | `assertFalse(result.isDone())` |
| Workflow completes successfully after `charge` completes | `chargeFuture.complete(...)` + `assertEquals(expected, result.join())` |
| When `reserve` fails, `charge` is not called | `completeExceptionally(...)` + `assertThrows(...)` + `verifyNoInteractions(charge)` |
| Two independent tasks started A then B yet finished B then A | `InOrder` for invocations; manually complete futures and observe outcomes for completion |
| Event emitted only **after** transaction genuinely commits | Confirm commit signal/appropriate result contract; usually also requires integration tests with real resources |

**What `verify(..., timeout(ms))` does NOT prove:** Mockito can wait until **a mock invocation appears** and verify it, yet that API itself **does not wait for asynchronous work behind the call to finish**. Similarly, `after(ms)` relates to verifying interactions over a time window, not a guarantee of business completion.

Therefore, in unit tests, prefer test-controlled futures, callbacks, or schedulers over fixed sleeps followed by guessing the work finished. In integration tests with real tasks, use deadline-bounded waits (such as `get(timeout, unit)`) and observe reliable completion signals to avoid hanging indefinitely.

### When a test spans multiple threads

Mockito records calls received by mocks. If two threads call two independent mocks without a clear *happens-before* relationship, actual order depends on scheduling; using `InOrder` to assert an order **not required by the contract** easily creates flaky tests.

If business logic genuinely requires A before B, design an explicit synchronization relationship (future chaining, appropriate latch/coordination, or service protocol) and test it. Do not rely on log order or runs that "seem to pass."

`InOrder` can help diagnose the observed call order across multiple mocks, but it does not replace the program's concurrency model—and even less does it prove a database commit, Kafka acknowledgment, or email delivery.

## 9. `InOrder` with matchers and `ArgumentCaptor`

When arguments are complex, you can verify order and inspect data at the boundary. For example, a version of `ReceiptPort` with `publish(PaymentEvent)`:

```java
record PaymentEvent(String orderId, String paymentId) {}

interface EventPort {
    void publish(PaymentEvent event);
}
```

If the service emits an event after calling `billing.charge(...)`, the test can use:

```java
import org.mockito.ArgumentCaptor;
import org.mockito.InOrder;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.inOrder;

ArgumentCaptor<PaymentEvent> eventCaptor =
    ArgumentCaptor.forClass(PaymentEvent.class);
InOrder order = inOrder(billing, eventPort);

order.verify(billing).charge("RES-1");
order.verify(eventPort).publish(eventCaptor.capture());

assertEquals("PAY-9", eventCaptor.getValue().paymentId());
```

This snippet assumes a **test context that already has** `billing` and `eventPort` mocks and has executed the service. `ArgumentCaptor` captures the sent argument, while `InOrder` verifies **invocation** order. Neither proves on its own that the event was acknowledged by a message broker.

To match conditions directly:

```java
import static org.mockito.ArgumentMatchers.argThat;

order.verify(eventPort).publish(argThat((PaymentEvent e) ->
    e != null && "PAY-9".equals(e.paymentId())
));
```

The `argThat` example is an **alternative** to `order.verify(eventPort).publish(eventCaptor.capture())`, not an extra verification added to the same sequence when no other call exists. Use `ArgumentCaptor` when you want multiple detailed assertions; use `argThat` when the business predicate is short and clear.

## 10. Common test design mistakes

| Misconception or habit | Risk | Correct approach |
| --- | --- | --- |
| `InOrder` passed, so A finished before B | Starting A does not mean A completed | Inspect future/callback or actual completion state |
| `verify(mock).send(...)` passed, so the receiver surely processed it | Mocks only record an invocation | Distinguish dispatch, acknowledgment, and downstream outcome |
| Using `Thread.sleep(500)` then asserting | Flaky tests, machine-dependent speed | Control futures, callbacks, schedulers, or await signals with deadlines |
| Calling two async APIs sequentially and assuming sequential completion | Tasks may finish in reverse order | Use `thenCompose`/coordination if dependency is mandatory |
| Forcing every internal call into a fixed order | Valid refactoring breaks tests | Use `InOrder` only for sequences truly part of the contract |
| Adding `verifyNoMoreInteractions` to every test | Forbids valid unrelated auxiliary calls | Use only when all interactions outside the verified set are forbidden |
| Verifying only order without asserting results | Test can pass when business output is wrong | Combine assertions on results and state |
| Using a spy to run a workflow with real I/O | Unstubbed calls may trigger side effects | Mock at the boundary; use a minimal fake when state simulation is needed |
| Testing cross-thread order without synchronization | Results depend on scheduling | Design/verify *happens-before* instead of guessing order |

**Do not use `reset(mock)` merely to "clean up" interaction order between phases**, because it wipes both stubbing and verification history, making tests hard to follow. Creating fresh mocks per test with clearly scoped fixtures is usually better.

## 11. Decision workflow for whether `InOrder` is needed

1. **Identify observable behavior.** For example, receipt ID, workflow state, exceptions, or emitted events.
2. **Ask whether order belongs to the contract.** "Do not charge before reservation succeeds" differs from "I want to check every exact line of implementation."
3. **Distinguish invocation from completion.** If a dependency returns `CompletableFuture` or only enqueues commands, method return does not mean work completion.
4. **Choose minimal test doubles.** Simple mock/stub values; small fakes when multi-step state is needed; avoid spies triggering unintended real side effects.
5. **Keep futures pending first.** Invoke the SUT, check disallowed calls and `result.isDone()` while work is unfinished.
6. **Trigger completion deliberately.** `complete(...)` or `completeExceptionally(...)` to test both success and failure branches.
7. **Verify the exact conditions.** Use `InOrder` if call order is required; use assertions on futures/state to prove completion and check the "no earlier than" policy.
8. **Keep tests resilient to refactoring.** Do not tightly lock the order of auxiliary operations that do not affect the contract.

### Self-check questions

**Question 1.** `InOrder` confirms `storage.save("A")` happened before `publisher.publish("A")`. Is it guaranteed that data A finished saving before publishing?

**Answer:** No. If `save` returns a pending future, the publish call can occur before saving finishes. You need to inspect future state or a completion signal.

**Question 2.** Why is testing `verifyNoInteractions(publisher)` **before** `pendingSave.complete(...)` valuable?

**Answer:** It proves the service has not emitted the event while the save result has not yet been provided. This tests a timing boundary, not merely the order of two calls.

**Question 3.** Two tasks are invoked in order A then B. Can B complete before A?

**Answer:** Yes, if the two tasks run independently/asynchronously. `InOrder` can pass while future B completes before future A.

**Question 4.** To start payment only after the reservation future completes successfully, should you use `thenCompose` or call `charge` right after `reserve`?

**Answer:** Use `reserve(...).thenCompose(reservationId -> charge(reservationId))` or an equivalent coordination mechanism. Calling two methods sequentially in code does not guarantee the asynchronous reservation has finished.

**Question 5.** What does `verify(mock, timeout(1000)).send(event)` prove?

**Answer:** Mockito waits up to the timeout to verify that the `send(event)` call was recorded; it **does not** prove the receiver finished processing the event.

**Question 6.** When should `InOrder` NOT be used?

**Answer:** When reordering auxiliary operations does not alter the contract and expected outcomes. In those cases, result assertions or verifying a single key interaction is usually more appropriate.

**Key takeaway:** `InOrder` proves the **observed sequence of mock invocations**, not the **completion sequence of asynchronous work**. For workflows with asynchronous dependencies, enforce real dependencies via `thenCompose` or an equivalent mechanism, then check pending/success/failure milestones via futures or completion signals. Only verify order when it belongs to the contract; combine just-enough assertions and interaction verification so Mockito unit tests reflect real business logic while staying stable across refactorings.
