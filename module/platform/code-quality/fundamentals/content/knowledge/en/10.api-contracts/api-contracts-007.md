# Contracts on Execution Flow, Ordering, and Concurrency

A Java method can declare crystal-clear parameters and return types and still fail to show how to use it safely. For instance, after creating a reservation object, can `confirm()` be called immediately? Is `cancel()` permitted after `confirm()`? If two threads call these two methods simultaneously, what does the system guarantee? Has a method returning `CompletableFuture` already finished the operation or only scheduled execution?

In the **API Contracts** chapter of `CODE_QUALITY_FUNDAMENTALS`, we explore **contracts on execution flow, ordering, and concurrency**: the rules governing *when* an operation may be called, *what state* must exist before/after the call, *how calls may overlap*, and *what is guaranteed during asynchronous processing*. These rules directly affect whether source code is **reliable, understandable, and easy to change**.

The goal of this lesson is to help you design and read APIs that are not just syntactically valid in signature, but also clear on **lifecycle, preconditions, ordering, concurrent access, failure handling, and scope of guarantees**.

## 1. API Contracts Do Not Stop at Parameters and Results

Look at this signature:

```java
void confirm(String reservationId);
```

The signature tells us the operation takes a reservation ID and returns no value, yet leaves many critical questions unanswered:

- May confirmation occur only after the reservation is in `PREPARED` state, or at any time?
- Can confirmation be repeated? If repeated, does the later call cause new side effects?
- How are two concurrent `confirm` calls for the same reservation ID handled?
- When the method returns, has the state been durably persisted or only updated in memory?
- If an exception occurs after calling an external service, might the transaction have partially completed?
- Can it be called from multiple threads? Callbacks, if any, run on which thread?

An **execution contract** describes the rules that both caller and implementation must obey so behavior is predictable. It complements the data-type contract.

| Contract Component | Question to Clarify | Example |
| --- | --- | --- |
| **Precondition** | What must be true before the call? | Only `confirm()` when `prepare()` has succeeded |
| **Postcondition** | After success, what state is guaranteed? | State transitions to `CONFIRMED` |
| **Ordering** | In what sequence must operations occur? | Must persist order successfully before sending confirmation |
| **Atomicity** | Can intermediate states be observed? | Check and transition state under the same lock |
| **Concurrency** | Are concurrent calls allowed and safe? | Each instance allows multiple threads to call, yet only one transitions state successfully |
| **Visibility** | When one thread updates, by what rules do other threads see it? | Access state under the same monitor |
| **Failure semantics** | On error, does state change? | Out-of-order call throws `IllegalStateException` and keeps previous state |
| **Scope of guarantees** | Do rules hold within one object, one JVM, or multiple processes? | `synchronized` only coordinates threads on the same instance |

If the contract leaves key factors unstated, each user may guess differently and write code under conflicting assumptions. Bugs easily surface when a system moves from sequential testing into an environment with concurrent requests.

## 2. Ordering Contracts: An API With a Lifecycle

Some APIs only make sense when methods are called in a valid sequence. Examples:

- Connections: `open → use → close`.
- Transactions: `begin → write → commit/rollback`.
- Reservation workflow: `prepare → confirm/cancel`.
- Multipart file upload: `start → uploadPart → complete`.

This is a **temporal contract**: the validity of a call depends on the **history of prior calls**, not solely on parameter values.

### 2.1. Representing a Lifecycle With a State Machine

Suppose a reservation object has four states:

| State | Meaning | Valid Next Operations |
| --- | --- | --- |
| `NEW` | Newly created, not yet prepared | `prepare(amount)` |
| `PREPARED` | Prepared with a valid amount | `confirm()` or `cancel()` |
| `CONFIRMED` | Confirmed, terminal state | No further state-transitioning operations |
| `CANCELLED` | Cancelled, terminal state | No further state-transitioning operations |

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> PREPARED: prepare(amount)
    PREPARED --> CONFIRMED: confirm()
    PREPARED --> CANCELLED: cancel()
    CONFIRMED --> [*]
    CANCELLED --> [*]
```

Any call that does not match an allowed arrow is **out of order** in this illustrative contract. For example, `confirm()` before `prepare()` or `cancel()` after `confirm()` must be handled explicitly rather than silently ignored.

An API without state boundaries easily suffers from bugs like confirming twice, cancelling an already-completed transaction, or overwriting a terminal state with a late update.

### 2.2. Java 17 Example: Protected States and Transitions

To focus on the contract, the example mutates only **in-memory state of a single instance**, without handling real payments or persistence.

```java
enum ReservationState {
    NEW, PREPARED, CONFIRMED, CANCELLED
}

/**
 * In-memory reservation workflow for a single instance.
 *
 * <p>Lifecycle: NEW -> PREPARED -> CONFIRMED or CANCELLED.
 * Each state-transition method is atomic with respect to other
 * methods on the same instance; multiple threads may call concurrently.
 *
 * <p>Does not guarantee durable persistence or coordination across JVMs.
 */
final class ReservationWorkflow {
    private ReservationState state = ReservationState.NEW;
    private long amountVnd;

    /**
     * @throws IllegalStateException if state is not NEW
     * @throws IllegalArgumentException if amountVnd is not positive
     */
    synchronized void prepare(long amountVnd) {
        requireState(ReservationState.NEW);
        if (amountVnd <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        this.amountVnd = amountVnd;
        state = ReservationState.PREPARED;
    }

    /**
     * @throws IllegalStateException if not PREPARED or already terminal
     */
    synchronized void confirm() {
        requireState(ReservationState.PREPARED);
        state = ReservationState.CONFIRMED;
    }

    /**
     * @throws IllegalStateException if not PREPARED or already terminal
     */
    synchronized void cancel() {
        requireState(ReservationState.PREPARED);
        state = ReservationState.CANCELLED;
    }

    synchronized ReservationState state() {
        return state;
    }

    synchronized long preparedAmountVnd() {
        if (state == ReservationState.NEW) {
            throw new IllegalStateException("Reservation not prepared");
        }
        return amountVnd;
    }

    private void requireState(ReservationState expected) {
        if (state != expected) {
            throw new IllegalStateException(
                    "Expected " + expected + ", actual " + state);
        }
    }
}
```

**Points to observe:**

1. `prepare` succeeds only in `NEW` state and stores only positive amounts.
2. `confirm` and `cancel` succeed only in `PREPARED`. The two operations are **mutually exclusive branches**; each instance enters only one terminal state.
3. Out-of-order calls throw `IllegalStateException`; checks run before mutating state, so errors on this path **do not alter state**.
4. Both state-reading and state-writing methods are `synchronized`, using **the same instance's monitor**.
5. `preparedAmountVnd` illustrates a read contract: before `prepare`, there is no valid amount to return; afterward, the amount can still be read, even in terminal states. That is a concrete choice of this illustrative API.

**Note on semantics:** `confirm()` in the example updates only the in-memory `state` field. Never interpret it as durably confirming a reservation in a database or capturing payment. Obtaining those guarantees requires designing contracts for persistence, transactions, and external services as well.

### 2.3. Names and Javadoc Must Express the Contract

A description like "Confirm reservation" is insufficient when the operation depends on state. Javadoc should state **preconditions**, **success outcomes**, **error reporting**, and **meaningful concurrency characteristics**.

Example:

```java
/**
 * Transitions PREPARED to CONFIRMED in memory.
 *
 * <p>Only one of confirm() or cancel() can transition successfully
 * on the same instance. If two calls arrive concurrently, whichever
 * acquires the monitor first executes first; arrival order across
 * threads is not guaranteed.
 *
 * @throws IllegalStateException if current state is not PREPARED
 */
synchronized void confirm() {
    // State transition implementation shown above.
}
```

This is an **illustrative Javadoc sample**, not a second method definition to add to the class. The text clarifies what callers may rely on and what they must not infer.

Comments should explain rules **hard to infer directly from the signature**. There is no need to write "increment counter" above every addition, yet you must write "cannot be confirmed twice" if that is part of the business contract.

## 3. Concurrency: Thread-Safe Does Not Mean Desired Ordering

**Thread-safe** means a component honors its published contract when accessed concurrently in valid ways. It does **not** mean operations will happen in the order a user expects.

In `ReservationWorkflow`, if two threads simultaneously call `confirm()` and `cancel()` while the state is `PREPARED`:

- One of the two methods acquires the monitor first, checks the state, and transitions to a terminal state.
- The other method acquires the monitor afterward, sees the state already changed, and throws `IllegalStateException`.
- The final result will be `CONFIRMED` **or** `CANCELLED`, depending on actual execution scheduling.
- There is no commitment that the thread calling `confirm()` earlier in wall-clock time will always execute first, unless a dedicated ordering mechanism is designed.

`synchronized` ensures **two successful transitions cannot both happen** on the same instance. It does not decide **which branch wins** if two requests arrive concurrently.

### 3.1. Testing Sequential Ordering

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ReservationWorkflowTest {
    @Test
    void requiresPrepareBeforeConfirmAndRejectsLaterCancel() {
        ReservationWorkflow workflow = new ReservationWorkflow();

        assertThrows(IllegalStateException.class, workflow::confirm);
        assertEquals(ReservationState.NEW, workflow.state());

        workflow.prepare(150_000L);
        assertEquals(150_000L, workflow.preparedAmountVnd());
        workflow.confirm();

        assertEquals(ReservationState.CONFIRMED, workflow.state());
        assertThrows(IllegalStateException.class, workflow::cancel);
        assertEquals(ReservationState.CONFIRMED, workflow.state());
    }

    @Test
    void rejectedPrepareDoesNotAdvanceState() {
        ReservationWorkflow workflow = new ReservationWorkflow();

        assertThrows(IllegalArgumentException.class,
                () -> workflow.prepare(0L));
        assertEquals(ReservationState.NEW, workflow.state());
    }
}
```

JUnit 5 tests verify observable preconditions and postconditions. In particular, after a rejected call, state must remain consistent with the contract.

### 3.2. Testing Contention Without Assuming Which Thread Wins

A multithreaded test should check the **invariant** the system promises, rather than assuming the scheduler will run one specific thread first. The snippet below checks that only one of the two calls finishes successfully:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class ReservationWorkflowConcurrentTest {
    @Test
    void onlyOneTerminalTransitionSucceeds() throws Exception {
        ReservationWorkflow workflow = new ReservationWorkflow();
        workflow.prepare(150_000L);

        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            Future<Boolean> confirmed = pool.submit(() -> {
                start.await();
                try {
                    workflow.confirm();
                    return true;
                } catch (IllegalStateException rejected) {
                    return false;
                }
            });

            Future<Boolean> cancelled = pool.submit(() -> {
                start.await();
                try {
                    workflow.cancel();
                    return true;
                } catch (IllegalStateException rejected) {
                    return false;
                }
            });

            start.countDown();

            int successCount =
                    (confirmed.get(5, TimeUnit.SECONDS) ? 1 : 0)
                    + (cancelled.get(5, TimeUnit.SECONDS) ? 1 : 0);

            assertEquals(1, successCount);
            assertTrue(workflow.state() == ReservationState.CONFIRMED
                    || workflow.state() == ReservationState.CANCELLED);
        } finally {
            pool.shutdownNow();
        }
    }
}
```

`CountDownLatch` makes both tasks wait for the same start signal. It **does not guarantee two CPUs execute at the exact same instant**, yet helps test allowable outcomes under contention. `Future.get(timeout)` prevents hanging indefinitely in tests. This test suite verifies behavior for the executed runs; a single passing run **is not a mathematical proof** that no other race condition can exist.

If the contract requires `confirm` to always take priority over `cancel`, or requires processing in **request arrival order**, the current design **is not enough**. You would then need a queue, an ordering arbitration mechanism, or a sequential processor with an explicit contract.

## 4. Atomicity, Visibility, and Ordering in Java

Three concepts are often conflated when evaluating multithreaded code:

| Property | Question | Example |
| --- | --- | --- |
| **Atomicity** | Can an operation be observed or interleaved in an intermediate state? | Checking `available > 0` and decrementing stock inside the same lock region |
| **Visibility** | Will another thread see the updated value per memory rules? | Writing under a monitor and reading under the same monitor |
| **Ordering** | What before–after relationships between operations are guaranteed? | `prepare` completes before calling `confirm` on the same thread |

The Java Memory Model defines **happens-before** relationships helping developers determine when changes become visible to other threads. An important example: releasing a monitor via `synchronized` *happens-before* a subsequent acquisition of that same monitor. Thus, when all relevant accesses are consistently synchronized, subsequent threads observe updates matching the locking contract.

### 4.1. What Does `volatile` Guarantee?

`volatile` is useful for simple status flags when multiple threads must observe changes:

```java
final class StopSignal {
    private volatile boolean stopRequested;

    void requestStop() {
        stopRequested = true;
    }

    boolean shouldStop() {
        return stopRequested;
    }
}
```

A write to a `volatile` field *happens-before* subsequent reads of that field in the synchronization order of the Java Memory Model. This supports visibility of stop flags across threads.

However, **`volatile` does not automatically make compound read–modify–write operations atomic**:

```java
final class UnsafeCounter {
    private volatile int count;

    void increment() {
        count++;  // Read, add, write: updates can be lost under concurrency.
    }

    int count() {
        return count;
    }
}
```

Two threads can both read `count == 0` and then both write `1`, even though the expected sum is `2`. For a simple counter, `AtomicInteger.incrementAndGet()` can fit. For invariants spanning multiple fields or multiple operations, you need a coordination mechanism protecting **the entire check and transition**, such as a lock or transaction.

### 4.2. Concurrent Collections Do Not Make Whole Business Workflows Atomic

`ConcurrentHashMap` supports thread-safe concurrent access for the operations defined by its API. Yet a sequence like:

```java
if (!cache.containsKey(key)) {
    cache.put(key, computeValue());
}
```

does not guarantee only one thread runs `computeValue()`, because there is a gap between check and write. When the contract requires a combined operation, consider `computeIfAbsent` with matching semantics and verify constraints on the mapping function, side effects, and re-execution possibilities. Do not put hard-to-control I/O operations inside atomic collection callbacks without understanding their semantics and locking/blocking impact.

## 5. Asynchronous Contracts: Dependency Ordering Differs From Parallel Execution

Asynchronous APIs add another contract layer: **when work starts**, **when a stage is considered complete**, **whether the next stage depends on the prior stage**, **how errors propagate**, and **where callbacks run**.

### 5.1. Example: Save Order Before Sending Confirmation

For a simple internal application, suppose an order must be saved first and only then should a confirmation notification be sent.

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

record Order(String id) {}

interface OrderStore {
    void save(Order order);
}

interface ConfirmationSender {
    void send(Order order);
}

final class SaveThenNotify {
    private final OrderStore store;
    private final ConfirmationSender sender;
    private final Executor executor;

    SaveThenNotify(
            OrderStore store,
            ConfirmationSender sender,
            Executor executor) {
        this.store = Objects.requireNonNull(store);
        this.sender = Objects.requireNonNull(sender);
        this.executor = Objects.requireNonNull(executor);
    }

    /**
     * Saves the order and then sends confirmation after saving succeeds.
     *
     * <p>The future completes normally after both operations finish.
     * If saving fails, the send step does not run.
     * If sending fails, the order may already have been saved.
     */
    CompletableFuture<Void> saveThenNotify(Order order) {
        Objects.requireNonNull(order, "order");

        return CompletableFuture
                .runAsync(() -> store.save(order), executor)
                .thenRunAsync(() -> sender.send(order), executor);
    }
}
```

Here:

- `runAsync` schedules the order-saving task onto the passed-in executor.
- `thenRunAsync` runs the send step only after the save stage **completes normally**. It explicitly encodes the **save → notify** dependency.
- If `store.save` throws an exception, the future chain completes exceptionally and the send step is skipped.
- If `sender.send` fails, the returned future fails **after the save step may have completed**. One must not assume the entire workflow was rolled back.
- `Order` is a `record` containing an immutable `String` in this example, so it is not mutated after handoff to async work. For mutable data, clarify who owns a snapshot before queuing.

**Important:** Calling `saveThenNotify(order)` returns a `CompletableFuture` typically **before work completes**. If an HTTP API returns "processed successfully" immediately after this call without tracking the result, the public contract can mislead callers.

### 5.2. What Do Different Future Composition Methods Guarantee?

| Composition Method | Key Behavior | Pitfall |
| --- | --- | --- |
| `thenApply` / `thenRun` | Next step depends on normal completion of prior step | Does not spawn a new thread by default; callback may run on the completing thread or registering thread if already done |
| `thenApplyAsync(..., executor)` / `thenRunAsync(..., executor)` | Next step is scheduled asynchronously on the specified executor once triggered | Scheduling does not mean immediate CPU execution |
| `thenCompose` | Chains a stage returning another `CompletionStage` into one dependent sequence | Must handle both errors and cancellation per contract |
| `CompletableFuture.allOf(a, b)` | Creates an aggregate stage completing when input stages complete, subject to failure semantics | Does not mean `a` runs before `b`; they can run concurrently |
| `exceptionally` / `handle` | Handles errors or outcomes at a stage | Returning a fallback value can turn failure into success; state the policy clearly |

If ordering is a business requirement, **encode the dependency in the future structure** rather than assuming the submission order of two tasks to an executor matches their completion order.

### 5.3. Callbacks, Thread Affinity, and Reentrancy

An API accepting callbacks must clarify at least:

- Can the callback run **synchronously inside the registration call**, or only afterward?
- On **which thread** can the callback run? A dedicated executor, an I/O thread, or the caller's thread?
- Can the callback be invoked multiple times, and can it overlap with itself?
- Can the callback call back into the API executing the callback (**reentrancy**)?
- When the callback throws an exception, how does the API handle it?

For instance, GUI frameworks typically require updating visual state on the UI thread. A library firing events from a background thread without publishing that fact can cause users to inadvertently update the UI on the wrong thread.

In Java, non-`Async` continuations of `CompletableFuture` **do not promise to always run on the calling thread**. If a specific executor is needed, pass an explicit executor to the appropriate `...Async` method; executor lifecycle and backpressure still need management.

## 6. Sharing State Across Asynchronous Tasks

Even when future ordering is clear, data passing across stages still needs an ownership contract.

Example:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;

List<String> mutableSkus = new ArrayList<>(List.of("SKU-A"));

CompletableFuture<Void> work = CompletableFuture.runAsync(() -> {
    // Observed data depends on when the task actually executes.
    System.out.println(mutableSkus);
});

mutableSkus.add("SKU-B");
```

`runAsync` and `add` can interleave. If the caller mutates `mutableSkus` while the task is reading, observed state can vary by schedule and create a data race. A reference captured by a lambda **is not a snapshot**.

If the task needs fixed data as of scheduling time, create a snapshot:

```java
List<String> snapshot = List.copyOf(mutableSkus);

CompletableFuture<Void> work = CompletableFuture.runAsync(() -> {
    System.out.println(snapshot);
});
```

Because `String` elements are immutable and the snapshot list forbids modification, the reading code has a more stable contract. If elements inside are mutable objects, `List.copyOf` **does not deep-copy**; revisit ownership or data types.

## 7. Single-JVM Atomicity Differs From Distributed Transactions

A common design mistake is putting logic inside a `synchronized` method and treating the entire business workflow—including database and external service calls—as atomic.

In reality, instance-level `synchronized` only coordinates **threads sharing that monitor within the same JVM**. It does not provide cross-database transactions, cannot lock a corresponding instance on another server, and does not undo sent emails.

Consider a workflow:

```mermaid
flowchart TD
    A["Receive confirm command"] --> B["Write order to database"]
    B --> C["Send external notification"]
    C --> D["Complete response"]
    B -. "Save succeeded, send failed" .-> E["Partial state"]
```

If `B` succeeds and `C` fails, there must be rules: is the order considered created, should notification be retried, and how are duplicates prevented? Java locks cannot answer these questions.

In distributed systems, the contract may require:

- **Transactions** in the database to preserve invariants within a unit of data.
- **Optimistic locking/versions** to detect concurrent updates to the same resource.
- **Idempotency keys** or operation IDs to avoid repeating actions with side effects.
- **Outboxes or queues** to handle emitting events/notifications when external systems are temporarily unavailable.
- **Status-checking mechanisms** when timeouts leave external service outcomes indeterminate.

None of these solutions automatically makes every distributed operation "exactly once" by name alone. You must describe the **scope of guarantees, failure modes, and duplicate-handling responsibilities** for the concrete architecture.

### 7.1. Update Ordering Across Multiple HTTP Requests

Suppose two clients almost simultaneously send order update commands:

1. Client A changes the shipping address.
2. Client B cancels the order.

Without a concurrency contract, the result can depend on server processing order. Packet arrival order at a proxy or A clicking first **does not by itself** guarantee command A commits first in the database.

A clear contract can use **resource versioning**: the client sends the version it read, and the server updates only if the current version still matches. When versions mismatch, the server returns an appropriate conflict error so the client re-reads and decides. Even so, versioning does not replace the business rule for "if an order is already cancelled, can the address be changed?".

If the API requires "cancellation must be processed before address updates," the team must design an **authoritative ordering mechanism** where state is owned. Never implicitly rely on network speed, callback order, or a single process's lock.

## 8. Misleading Terms in Concurrency Contracts

Certain terms should be used precisely:

| Term | Meaning to Verify | What Must Not Be Inferred |
| --- | --- | --- |
| **Thread-safe** | Behavior honors the contract under proper concurrent thread access | All calls execute in desired business order |
| **Atomic** | Operation scope is observed as a single unit | External side effects outside the JVM roll back with it |
| **Non-blocking** | Algorithm/API does not block threads in the defined sense | Zero latency or zero resource usage |
| **Asynchronous** | Work execution and receiving results can be decoupled in time | Work is complete when the method returns |
| **Idempotent** | Repeating the same operation yields the same observable effect per contract | Zero extra logs, cost, or secondary events in every case |
| **Ordered** | An ordering relationship is defined for a specific scope | Every system-wide request runs in exact wall-clock order |
| **Immutable** | Object's observable state cannot change | Every nested component is automatically deeply immutable |
| **Eventually consistent** | Replicas may converge under specific assumptions | Immediate reads already reflect new updates |

An API labeled "thread-safe" without stating **which instances**, **which operations**, and **when** they may be called is still incomplete documentation. Likewise, "executed in order" must state whether it means **submission order, start order, commit order, or event emission order**.

## 9. Common Mistakes

### 9.1. Thinking Passing a `final` Parameter Makes an Object Immutable

`final` prevents reassigning the variable or reference field, not mutating the contents of an `ArrayList` or mutable object being referenced. If a background task needs a snapshot, design a data-copying and ownership contract.

### 9.2. Checking State Only on the Client Side

A client may check "currently `PREPARED`" and allow `confirm()`, yet server state may have changed due to another request. The **authoritative boundary handling state transitions** must re-verify preconditions using an appropriate atomic mechanism.

### 9.3. Using `Thread.sleep` to "Ensure Step A Finishes Before B"

Pausing for a duration establishes no completion relationship between two tasks. When waiting is needed, use an appropriate completion contract (future, latch, join, message acknowledgment, or transaction); when ordering is needed, encode the dependency directly.

### 9.4. Synchronizing Only Part of a Larger Operation

Locking only around `get` while leaving `put` outside can still let two threads interleave and violate invariants. Locks must protect **the entire check–decide–update sequence**; across multiple shared states, locking rules must be consistent.

### 9.5. Calling Network Services Inside an Overly Broad Lock

Holding a monitor during network calls can block other threads for a long time and increase deadlock or resource-exhaustion risks. Usually, in-memory state updates should be separated from I/O, using intermediate states, transactions, or appropriate coordination mechanisms. The separation must preserve business guarantees, not merely move calls outside `synchronized` mechanically.

### 9.6. Swallowing Errors From Asynchronous Tasks

Calling `saveThenNotify` while ignoring the returned future can leave save or send failures undetected. The design must state who is responsible for observing results, logging errors, retrying, and deciding user responses.

### 9.7. Treating Timeouts as Proof the Operation Never Happened

A timeout only indicates the caller did not receive a result in time. For operations with side effects like payment, you cannot assume failure and immediately resend. The contract needs verification and idempotency mechanisms when appropriate.

## 10. Checklist for Designing and Reviewing Execution Contracts

When writing a stateful or concurrent API, check:

1. **Lifecycle:** Which states exist, and which methods are valid in each state?
2. **Preconditions:** Are they checked by the state owner or merely assumed?
3. **Postconditions:** Does a successful return mean an in-memory update, durable storage, or completion of all side effects?
4. **Ordering:** Which step must precede which? How is this encoded, and what is the scope of the guarantee?
5. **Concurrency:** Are two overlapping calls permitted? If so, which outcomes are valid and who decides ordering?
6. **Atomicity and visibility:** Does synchronization protect the whole invariant or only a single read/write?
7. **Asynchrony:** When do callbacks run, and on which thread? Where do results and exceptions go? Who manages the executor?
8. **Failure:** If one step fails, are prior completed steps kept or undone? Is there duplicate-execution risk on retry?
9. **Shared data:** Are inputs kept by reference or snapshot, and who has permission to mutate them?
10. **Scope of guarantees:** Does the design hold within one object, one JVM, one database, or across services?
11. **Testing:** Are there tests for wrong order, conflicts, boundary data, stage failures, contention, and post-failure behavior?
12. **Documentation:** Can API consumers learn these rules solely from public APIs/Javadoc and related docs?

Prioritize guarantees the application **genuinely needs and can verify**. Overly detailed documentation that is not enforced can be dangerous because it creates a false sense of security.

## 11. Self-Assessment Exercises

**Question 1.** An API has `connect()`, `send()`, and `close()`. The author only documented `send()`'s parameters. What information needs to be added?

*Hint:* Valid ordering, handling of `send` before `connect` or after `close`, idempotency of `close`, post-error state, concurrency properties, and whether `send` returning guarantees transmission completed or merely queued.

**Question 2.** Two threads simultaneously call `confirm` and `cancel` on a `ReservationWorkflow` in `PREPARED` state. Why can we not assert `confirm` always wins?

*Hint:* `synchronized` prevents concurrent execution under the same monitor, yet does not guarantee which thread acquires the monitor first. The contract allows only one transition to succeed, without prioritizing one branch.

**Question 3.** Should all `synchronized` blocks be replaced with `volatile` to speed up a method that checks balance and then deducts money?

*Hint:* No. `volatile` supports visibility and memory ordering, yet does not make the check–deduct sequence atomic. You need a coordination mechanism covering the entire invariant, potentially at the transaction level if data is shared across processes.

**Question 4.** When using `CompletableFuture.allOf(saveFuture, emailFuture)`, can you be sure saving the order finishes before sending the email?

*Hint:* No. `allOf` coordinates completion of results; it does not establish an ordering dependency between two independently started tasks. Build a dependency chain like `thenRunAsync` after saving succeeds, or choose a more reliable mechanism if business rules require it.

**Question 5.** `saveThenNotify` returns a future that failed due to sending email. Does that mean the order was not saved?

*Hint:* No. The save stage may have already succeeded. A failure in the send step does not auto-rollback the save step. Design states, retry mechanisms, or an outbox according to requirements.

**Question 6.** Can `synchronized` on a Java service ensure two servers processing orders concurrently do not oversell inventory?

*Hint:* No. A monitor operates only across threads sharing the same instance in one JVM. Shared data must be protected at the database or the component owning inventory.

**Question 7.** A callback might run immediately inside `registerListener` or later on another thread, yet the docs say nothing. What is the risk?

*Hint:* The caller may not have finished initializing state when the callback fires, or may update data on the wrong thread, causing reentrancy or race conditions. The contract must describe callback timing and execution context.

**Question 8.** Why can a test using `Thread.sleep(100)` and expecting a specific call order be unreliable?

*Hint:* Waiting for a duration does not confirm an event actually completed; slow machines or changing load can produce different schedules. Use completion signals and assert invariants per contract.

## Key Takeaways

**API contracts include temporal conditions and concurrent-access rules.** A method with the right signature is still hard to use safely if it is unclear which states permit calling, which operations must precede others, what is guaranteed after returning, and how concurrent calls interact.

Turn important rules into **contracts expressed in the API, state checks, synchronization mechanisms, and tests**. Use terms accurately: thread-safe does not automatically guarantee business order; asynchronous does not mean completed; single-JVM locks do not replace distributed transactions. When ordering and guarantee scopes are stated clearly, API consumers can build systems that are **easier to understand, easier to modify, and more reliable**.
