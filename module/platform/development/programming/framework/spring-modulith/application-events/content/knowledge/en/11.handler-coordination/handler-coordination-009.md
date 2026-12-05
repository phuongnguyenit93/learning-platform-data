# Avoiding Hidden Orchestration

## 1. How does hidden orchestration emerge?

In **Spring Modulith**, application events help modules communicate without directly calling each other's implementations. The `orders` module can publish `OrderPlaced`; `notifications`, `inventory`, and `reporting` register listeners to react. This works especially well for **independent secondary tasks** such as sending emails or updating reports after commit.

However, turning every business step into a listener **does not automatically produce a better architecture**. When a workflow completes only if handlers execute **in a specific order**, depend on **state produced by another handler**, or need **decisions about the next step after failures**, yet those rules live scattered across listeners, the system suffers from **hidden orchestration**.

Consider a checkout workflow written as the following chain:

~~~mermaid
flowchart LR
    O["orders<br/>OrderPlaced"] --> I["inventory listener<br/>Reserve stock"]
    I --> IR(["StockReserved"])
    IR --> P["payments listener<br/>Capture payment"]
    P --> PC(["PaymentCaptured"])
    PC --> S["shipping listener<br/>Create shipment"]
~~~

The diagram looks simple, yet a reader must trace multiple modules just to answer **"when does the order ship?"** and **"if stock was reserved but payment capture failed, who releases the inventory?"** Nowhere are the coordination rules and workflow state explicitly described.

**Avoiding hidden orchestration** does not mean banning event chains. It means that whenever steps involve **preconditions, waiting states, branching, retries, timeouts, or compensation**, you must make explicit **which module owns the workflow**, **what states exist**, and **who decides the next step**.

In `SPRING_MODULITH_APPLICATION_EVENTS`, this topic connects directly to publishers/listeners, business boundaries, post-commit processing, the Event Publication Registry, and event delivery observability. This lesson will help you design testable handlers without turning application events into an "invisible workflow engine."

## 2. Recognizing hidden orchestration in source code

Hidden orchestration usually appears when **timing and ordering relationships** are not expressed in an explicit contract or state model.

Typical symptoms:

1. **One listener implicitly waits for another listener's output.** For instance, an email handler reads a points table and assumes the points-awarding listener ran first.
2. **Adding `@Order` to "guarantee" a business chain.** Callback order cannot substitute for committed state, especially with async listeners.
3. **Command-named events** like `ChargePaymentNow` emitted as if they were business facts, obscuring who is responsible for deciding and reporting outcomes.
4. **No single place showing overall workflow state.** Each handler holds its own flag, yet no record shows whether checkout is awaiting inventory, awaiting payment, or requiring error handling.
5. **Retrying one listener can retrigger the entire chain**, sending duplicate emails, awarding duplicate points, or deducting stock twice.
6. **Nobody handles permanent step failures.** Publications replay endlessly with no compensation rule or escalation to manual review.
7. **End-to-end tests are brittle.** Tests pass only when listeners happen to run in a specific order or are forced with sleeps.
8. **One module mutates another module's data** to "signal completion," breaking data ownership.

A common anti-pattern:

~~~java
// Illustrates how NOT to depend on another handler's outcome.
@ApplicationModuleListener
void on(OrderPlaced event) {
    // Assumption: the inventory listener already ran and committed first.
    if (inventoryRepository.existsByOrderId(event.orderId())) {
        paymentGateway.capture(event.orderId());
    }
}
~~~

This snippet is flawed in its **coordination model**, not necessarily its syntax: the listener has no contract ensuring the inventory listener finished earlier, and `inventoryRepository` is another module's persistence detail. When listeners run post-commit and asynchronously, completion order can vary across runs.

The fix is not adding an arbitrary delay. State explicitly **"only when a valid `StockReserved` for this checkout exists may we advance to requesting payment"** and decide where that transition decision is persisted.

## 3. Distinguishing choreography and orchestration

Two common coordination styles have different goals:

| Property | Event choreography | Explicit orchestration |
| --- | --- | --- |
| Who decides the next step? | Each module reacts autonomously to facts that occurred | One workflow-owning component decides state transitions and sends requests |
| Best suited for | Relatively independent side effects | Multi-step processes with ordering, branching, deadlines, and compensation |
| Source of progress state | Distributed across consumers | Explicit progress record owned by a process manager/coordinator |
| Direct coupling | Producer knows little about consumers | Coordinator depends on the public APIs it coordinates |
| Primary risk | Business flow gets hidden in a web of handlers | Coordinator can bloat if it absorbs too many responsibilities |
| Observability | Correlate logs, events, registry, and projections | Dedicated workflow state acts as the central lookup point |

Example of **appropriate choreography**:

~~~mermaid
flowchart LR
    C["OrderConfirmed"] --> N["notifications"]
    C --> A["analytics"]
    C --> R["reporting"]
~~~

All three consumers perform work after order confirmation; reporting's success is not a prerequisite for sending the email. They can complete in any order, retry independently, and own their own data.

Example **needing explicit orchestration**:

~~~mermaid
flowchart TB
    W["CheckoutProcessCoordinator<br/>Owns process state"]
    W -->|"reserve stock"| I["inventory API"]
    I -->|"StockReserved / StockRejected"| W
    W -->|"capture payment once stock reserved"| P["payments API"]
    P -->|"PaymentCaptured / PaymentFailed"| W
    W -->|"CheckoutCompleted"| N["notifications / shipping"]
~~~

**Orchestration does not have to be synchronous.** A coordinator can receive post-commit events, update state, and emit a durable *command intent* for a dispatcher to send. The difference is that **transition rules are modeled explicitly**, rather than scattered across handlers calling one another implicitly.

Do not apply orchestration to every minor behavior. If an event merely triggers updating a read model and sending an independent notification, listener fan-out is simpler and better suited.

## 4. Why Spring events do not guarantee workflow order

Understand listener types accurately:

| Mechanism | Typical timing | Automatically guarantees completion order across consumers? |
| --- | --- | --- |
| `@EventListener` | Synchronous at `publishEvent(...)` under default config | `@Order` can affect synchronous listener call order, not workflow rules |
| `@TransactionalEventListener` | Defaults to `AFTER_COMMIT` | Not automatically async; post-commit callback is not a guarantee of durable consumer writes |
| `@ApplicationModuleListener` | Post-commit, async, separate transaction (`REQUIRES_NEW`) | **No**; consumers can finish out of order |

Important consequences:

- When `orders` publishes inside an uncommitted transaction, a synchronous `@EventListener` can run **before commit** and throw an error rolling back the source.
- `@TransactionalEventListener(AFTER_COMMIT)` runs in the post-commit phase only when an appropriate transaction exists; publishing outside a transaction skips the listener by default unless `fallbackExecution` is set.
- Spring Modulith's `@ApplicationModuleListener` suits post-commit reactive tasks; appropriate async/executor configuration is needed in the application. Running in separate transactions gives consumers greater independence but makes completion order unpredictable.
- One consumer finishing does not mean other consumers finished. Calling `publishEvent(...)` is not a barrier waiting for every listener.

What NOT to do:

~~~java
@Order(1)
@ApplicationModuleListener
void reserveStock(OrderPlaced event) {
    // ...
}

@Order(2)
@ApplicationModuleListener
void chargePayment(OrderPlaced event) {
    // MUST NOT assume reserveStock already committed.
}
~~~

With async execution, even if listeners are selected in some registration order, executors and independent transactions can allow `chargePayment` to start or finish before `reserveStock`. Nor does `@Order` turn `OrderPlaced` into confirmation that stock was reserved.

If you need the precondition "stock has been reserved," wait for the **`StockReserved` fact**, or have a coordinator actively invoke a synchronous API and inspect the result when immediate consistency is required.

## 5. Identify the workflow owner before writing handlers

A workflow spanning multiple modules typically has two groups of responsibilities:

- **Domain owners:** each module manages its own data and invariants. `inventory` manages reservations; `payments` manages payment captures; `orders` manages orders.
- **Process owner:** one module—for example, `checkout`—manages overall checkout progress, step transitions, timeouts, and failure policies.

These two responsibilities **do not have to live in the same module**. `checkout` does not need to read/write `payments.transactions` and has no authority to unilaterally "mark payment succeeded." It simply records that **it received a valid `PaymentCaptured`** and transitions its workflow state.

Example workflow states:

| Checkout state | Meaning | Next signal/action |
| --- | --- | --- |
| `WAITING_FOR_STOCK` | Stock reservation requested; no result yet | Await `StockReserved` or `StockReservationRejected` |
| `WAITING_FOR_PAYMENT` | Stock reserved; payment capture scheduled/sent | Await `PaymentCaptured` or `PaymentFailed` |
| `COMPLETED` | Checkout success conditions satisfied | Publish `CheckoutCompleted` |
| `COMPENSATION_REQUIRED` | Later step failed; held resources need releasing | Schedule inventory release/refund per business rules |
| `FAILED` | Workflow ended in failure | Publish `CheckoutFailed` and notify appropriately |

This is an illustrative model: real applications may add `TIMED_OUT`, `CANCELLING`, `MANUAL_REVIEW`, or command-dispatch tracking states. The key is having a **single source of truth for progress**, rather than guessing from whichever handler happened to log success.

~~~mermaid
stateDiagram-v2
    [*] --> WAITING_FOR_STOCK
    WAITING_FOR_STOCK --> WAITING_FOR_PAYMENT: StockReserved
    WAITING_FOR_STOCK --> FAILED: StockReservationRejected
    WAITING_FOR_PAYMENT --> COMPLETED: PaymentCaptured
    WAITING_FOR_PAYMENT --> COMPENSATION_REQUIRED: PaymentFailed
    COMPENSATION_REQUIRED --> FAILED: StockReleased
    COMPLETED --> [*]
    FAILED --> [*]
~~~

With this state machine, operators can look up a `checkoutId` and see which step is incomplete. Listeners merely forward signals to the coordinator; **the coordinator** decides state transitions and issues next-step command intents.

## 6. Commands, events, and outcomes must not be conflated

In an orchestrated process, distinguish clearly:

| Message type | Example | Meaning | Owner |
| --- | --- | --- | --- |
| Command | `ReserveStock(checkoutId, items)` | Instructs inventory to reserve stock | Coordinator calls via inventory's public API |
| Result event | `StockReserved(checkoutId, reservationId)` | Stock **has been reserved** | Inventory emits after state change |
| Failure event | `StockReservationRejected(checkoutId, reason)` | Reservation request rejected | Inventory emits per contract |
| Command | `CapturePayment(checkoutId, paymentKey)` | Instructs payments to capture payment idempotently | Coordinator calls via payments' public API |
| Result event | `PaymentCaptured(checkoutId, paymentId)` | Payment capture succeeded | Payments emits after valid update |
| Workflow result event | `CheckoutCompleted(checkoutId, orderId)` | Checkout workflow completed | Checkout emits |

Naming an event `PaymentCaptureRequested` and letting a listener execute it can be acceptable in systems with an explicitly designed **internal command message bus**. However, if every message is lumped together as a domain event, it becomes very easy to confuse **a request** with **a completed fact**.

In this lesson, **commands** are represented by public APIs or an internal command outbox managed by the coordinator, while **events** carry outcomes confirmed by their owning modules.

## 7. Example Spring Modulith structure with an explicit coordinator

The following module packages sit directly under the root package `com.example.shop`:

~~~text
com.example.shop
├── ShopApplication.java
├── checkout/
│   ├── CheckoutCompleted.java       # Public workflow event
│   └── internal/
│       ├── CheckoutProcess.java     # Progress and transition rules
│       ├── CheckoutProcessRepository.java
│       ├── CheckoutCoordinator.java # Decides the next step
│       ├── CheckoutEventHandlers.java
│       └── CommandOutbox.java       # Durable API call intent
├── inventory/
│   ├── InventoryOperations.java     # Public command API
│   ├── StockReserved.java           # Public outcome event
│   └── internal/
│       └── InventoryReservationService.java
├── payments/
│   ├── PaymentOperations.java       # Public command API
│   ├── PaymentCaptured.java         # Public outcome event
│   └── internal/
│       └── PaymentService.java
└── notifications/
    └── internal/
        └── CheckoutCompletedListener.java
~~~

Source-code dependency direction stays clean:

~~~mermaid
flowchart LR
    C["checkout"] -->|"uses public APIs + events"| I["inventory"]
    C -->|"uses public APIs + events"| P["payments"]
    N["notifications"] -->|"listens to CheckoutCompleted"| C
~~~

`inventory` and `payments` **do not import `checkout`'s implementation**. When executing requests, they accept `checkoutId` as a UUID/value object in their APIs and emit outcome events belonging to **their own APIs**. Sharing the same ID does not mean modules must depend directly on each other's entities.

**Note:** this structure is a reference design, not a built-in process manager library auto-generated by Spring Modulith. You must implement state persistence, concurrency protection, and safe command dispatch.

### 7.1. Outcome events emitted by the responsible module

~~~java
// com/example/shop/inventory/StockReserved.java
package com.example.shop.inventory;

import java.time.Instant;
import java.util.UUID;

public record StockReserved(
        UUID eventId,
        UUID correlationId,
        UUID checkoutId,
        UUID reservationId,
        Instant occurredAt
) {}
~~~

~~~java
// com/example/shop/payments/PaymentCaptured.java
package com.example.shop.payments;

import java.time.Instant;
import java.util.UUID;

public record PaymentCaptured(
        UUID eventId,
        UUID correlationId,
        UUID checkoutId,
        UUID paymentId,
        Instant occurredAt
) {}
~~~

Each `public record` above belongs in its own properly named **Java file**. Events should carry an immutable ID, a correlation ID for tracing, `checkoutId` to locate the right process, and fields needed for the next step. In production systems, constructors should validate required fields and maintain serialization contracts compatible with the Event Publication Registry.

### 7.2. Listeners do not decide the workflow individually

~~~java
// com/example/shop/checkout/internal/CheckoutEventHandlers.java
package com.example.shop.checkout.internal;

import com.example.shop.inventory.StockReserved;
import com.example.shop.payments.PaymentCaptured;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class CheckoutEventHandlers {
    private final CheckoutCoordinator coordinator;

    CheckoutEventHandlers(CheckoutCoordinator coordinator) {
        this.coordinator = coordinator;
    }

    @ApplicationModuleListener
    void on(StockReserved event) {
        coordinator.onStockReserved(event);
    }

    @ApplicationModuleListener
    void on(PaymentCaptured event) {
        coordinator.onPaymentCaptured(event);
    }
}
~~~

Unlike hidden orchestration, handlers here **do not guess another module's state and do not make policy decisions on their own**. They forward events to `CheckoutCoordinator`—the single place holding transition rules and deciding the next action.

### 7.3. The coordinator manages state and command intents

~~~java
// com/example/shop/checkout/internal/CheckoutCoordinator.java
package com.example.shop.checkout.internal;

import com.example.shop.inventory.StockReserved;
import com.example.shop.payments.PaymentCaptured;
import com.example.shop.checkout.CheckoutCompleted;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class CheckoutCoordinator {
    private final CheckoutProcessRepository processes;
    private final CommandOutbox commands;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    CheckoutCoordinator(CheckoutProcessRepository processes,
                        CommandOutbox commands,
                        ApplicationEventPublisher events,
                        Clock clock) {
        this.processes = processes;
        this.commands = commands;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void onStockReserved(StockReserved event) {
        // Repository uses appropriate lock/version to prevent concurrent handlers racing.
        CheckoutProcess process =
                processes.getForUpdate(event.checkoutId());

        // false if already processed or progress does not allow transition.
        if (!process.recordStockReservedOnce(
                event.eventId(), event.reservationId())) {
            return;
        }

        // Persist INTENT to call payment; do not call the payment gateway inside the transaction.
        commands.enqueuePaymentCapture(
                process.checkoutId(),
                process.orderId(),
                process.paymentIdempotencyKey(),
                event.correlationId());
    }

    @Transactional
    public void onPaymentCaptured(PaymentCaptured event) {
        CheckoutProcess process =
                processes.getForUpdate(event.checkoutId());

        if (!process.recordPaymentCapturedOnce(
                event.eventId(), event.paymentId())) {
            return;
        }

        events.publishEvent(new CheckoutCompleted(
                UUID.randomUUID(),
                event.correlationId(),
                process.checkoutId(),
                process.orderId(),
                Instant.now(clock)));
    }
}
~~~

`CheckoutProcess`, `CheckoutProcessRepository`, and `CommandOutbox` are **illustrative abstractions**, not built-in Spring Modulith APIs. In a real implementation, `recordStockReservedOnce` must transition from `WAITING_FOR_STOCK` to `WAITING_FOR_PAYMENT` exactly once and persist processed event IDs or an equivalent unique constraint. Similarly, `recordPaymentCapturedOnce` completes the workflow only from a valid state.

The goal of this code is to demonstrate **transaction boundaries**:

1. The handler receives the outcome event.
2. The coordinator locks/version-checks the workflow row and validates the state transition.
3. The coordinator updates progress and **writes the command intent to the outbox in the same transaction**.
4. A separate dispatcher reads the command post-commit and invokes `PaymentOperations.captureOnce(...)` with a **stable idempotency key**, without holding a database transaction open across network I/O.
5. `payments` confirms the result, updates the data it owns, and emits `PaymentCaptured`; the coordinator receives that event to transition state onward.

`CheckoutCompleted` is also a public event in `checkout`:

~~~java
// com/example/shop/checkout/CheckoutCompleted.java
package com.example.shop.checkout;

import java.time.Instant;
import java.util.UUID;

public record CheckoutCompleted(
        UUID eventId,
        UUID correlationId,
        UUID checkoutId,
        UUID orderId,
        Instant occurredAt
) {}
~~~

`notifications` can listen to `CheckoutCompleted` to send a confirmation; `checkout` does not need to call `notifications`'s implementation. This is where **choreography** remains appropriate: sending notifications is a secondary side effect after the workflow has completed.

## 8. Command outbox: separating the decision from sending the request

A coordinator could update state to `WAITING_FOR_PAYMENT` and directly call the external payment gateway inside the same transaction. That approach is risky:

- If payment succeeds but the DB transaction rolls back, money was captured yet the workflow has no record of it.
- If the network hangs, the transaction holds database resources and locks for too long.
- If the process crashes between saving state and calling payment, it is unclear whether the command was sent.

The **transactional outbox for commands** pattern solves recording the intent:

~~~text
Checkout transaction:
  UPDATE checkout_process SET state = 'WAITING_FOR_PAYMENT'
  INSERT INTO checkout_command_outbox (
      command_id, checkout_id, kind, idempotency_key, status
  ) VALUES (..., 'PAYMENT_CAPTURE', ..., 'PENDING')
COMMIT

Post-commit dispatcher:
  claim a PENDING command via lock/lease
  -> call PaymentOperations.captureOnce(...) with idempotency_key
  -> record dispatch status and await PaymentCaptured/PaymentFailed
~~~

Do not treat an outbox as an exactly-once mechanism: the dispatcher may crash after the receiver processes the command but before marking it sent. Therefore, **the command receiver must be idempotent** on `commandId` or a stable business key. Avoid holding a database transaction open while making HTTP/payment-gateway calls.

**Do not confuse the two storage mechanisms:**

| Component | Purpose | Owner |
| --- | --- | --- |
| Checkout process store | Workflow state and transition preconditions | `checkout` |
| Command outbox | Intent to call next-step API/broker, with redelivery mechanism | `checkout` |
| Event Publication Registry | Tracks delivery of application events to transactional listeners | Spring Modulith infrastructure |
| Payments ledger/transaction | Payment truth and idempotency keys | `payments` |

The Event Publication Registry **does not automatically replace** a workflow's process store or command outbox. It tracks publications to post-commit listeners; rules for "when to call payment" remain the coordinator's responsibility.

## 9. Errors, retries, idempotency, and compensation

An explicitly coordinated workflow must specify how **every step failure** is handled:

| Situation | What NOT to do | Right-direction design |
| --- | --- | --- |
| Stock reservation rejected | Proceed with payment because a payment listener received `OrderPlaced` | Transition checkout to `FAILED`; do not emit payment capture intent |
| Payment capture times out | Create a new command with a new key on every retry | Replay the same command with the stable idempotency key; inspect outcome in payments |
| Payment permanently fails | Leave inventory reserved forever | Transition to `COMPENSATION_REQUIRED`; emit a controlled inventory-release command |
| Listener receives `StockReserved` twice | Send two payment capture commands | Idempotent state transition + unique command key |
| `PaymentCaptured` arrives before `StockReserved` | Silently ignore without logging or "guess" stock was reserved | Choose a policy to buffer pending events, reconcile, or flag anomalous state |
| JVM dies after source commit | Assume listeners definitely ran | Durable registry + publication recovery; process state remains the source of progress |
| Dispatcher crashes after payment received the command | Retry payment with a random second key | Resend with the same idempotency key; `payments` prevents double charging |

**Compensation** differs from database rollback. When the inventory-reservation transaction has committed and payment later cannot complete, you cannot roll back the old transaction with an annotation. You need a **business operation to release the reservation** or an equivalent reversal action. Compensation itself can fail and also requires its own state, retries, and monitoring.

Not every failure should retry infinitely. For example, `PaymentFailed` due to a declined card may need to transition the workflow to `FAILED` or await a new payment method from the user; network timeouts may fit retries with backoff. Classify errors by business meaning, not just exception type.

**Idempotency has two layers:**

1. Handler/process transitions must not advance twice when receiving the same event again: check `eventId`/state and unique constraints.
2. External command execution must not produce two business effects when resent: `paymentIdempotencyKey` is honored by the receiver.

Using only `correlationId` to deduplicate the entire workflow is wrong: many valid events and commands share the same correlation ID.

## 10. How does the Event Publication Registry help when multiple handlers chain together?

Spring Modulith provides the **Event Publication Registry** to track events delivered to transactional listeners. With a properly configured persistent backend, publications can be registered in the source transaction and marked completed once the listener succeeds.

A multi-step event chain can produce several distinct publications:

~~~text
StockReserved(eventId=E1, checkoutId=C42)
    -> CheckoutEventHandlers.on(StockReserved)     COMPLETED

PaymentCaptured(eventId=E2, checkoutId=C42)
    -> CheckoutEventHandlers.on(PaymentCaptured)  INCOMPLETE

CheckoutProcess(C42)
    state = WAITING_FOR_PAYMENT
~~~

If processing `PaymentCaptured` fails, the registry identifies the incomplete publication and supports recovery according to your version and configuration. However, the registry **does not decide on its own** whether to resend a payment command or release inventory; that decision resides in process state and workflow rules.

One event can have multiple listeners. The registry tracks progress of **publications to each individual listener** rather than keeping one shared `processed` flag for the entire event. If `analytics` finishes while the checkout listener fails, the workflow must not be considered advanced.

Limitations to note:

- Choose and configure a genuinely durable registry implementation (e.g., JDBC/JPA) with consistent transactions; listener annotations alone do not guarantee durability.
- `@ApplicationModuleListener` executes post-commit and asynchronously; a failing listener **cannot roll back** the already-committed source transaction.
- Configure resubmission/recovery and appropriate attempt limits rather than assuming infinite automatic retries.
- An event can be reprocessed after performing side effects if a crash occurs before completion is persisted. Hence idempotency is mandatory.
- The Publication Registry does not guarantee exactly-once delivery for payment gateways, emails, or HTTP side effects.

Therefore, **the registry answers "has event delivery to this listener completed?"**, while **the process manager answers "what state is the workflow in and what must happen next?"** These are two different questions requiring two suitable state models.

## 11. Preserving module boundaries when introducing a coordinator

A coordinator easily becomes a "God service" if it starts reading/writing internal entities of other modules. To avoid this:

- Import only the **public APIs** of `inventory`/`payments` and their outcome events, never internal repositories or entities.
- The coordinator owns `checkout_process` and the command outbox, not inventory-reservation or payment-transaction tables.
- Keep domain algorithms inside owning modules: `inventory` decides stock availability; `payments` decides valid payment processing; `checkout` decides step ordering and transition conditions.
- Use public DTOs/value objects, stable IDs, and clear error contracts.
- Verify the module graph has no dependency cycles: the coordinator calls API-providing modules; providing modules **do not call back into the coordinator's implementation**.

Basic architecture verification:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTest {
    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` checks module dependencies and public API rules recognized by Spring Modulith; it does not prove transactions, business compensation, or native SQL are always right. Pair it with code reviews and behavioral tests.

## 12. Observing coordination: workflow state differs from handler logs

When a process stalls, a log line saying `"StockReserved received"` is not enough to diagnose it. Observe:

| Component | Data needed | Purpose |
| --- | --- | --- |
| Workflow | `checkoutId`, state, version, `updatedAt`, deadline | Know the current step and awaited state |
| Event | `eventId`, `correlationId`, causation ID if present | Trace causality across multiple modules |
| Publication | Target listener, completion status, error, publication age | Spot event delivery issues |
| Command outbox | `commandId`, idempotency key, attempt count, error, and lease | Know whether a command was sent or is pending |
| Domain owners | `reservationId`, `paymentId`, and outcome states | Reconcile business truth in each module |

Example diagnostic dashboard:

~~~text
checkoutId     = C42
correlationId  = R8
workflow.state = WAITING_FOR_PAYMENT
workflow.ver   = 3

inventory: reservation confirmed (reservationId=I77)
command:   PAYMENT_CAPTURE, dispatched twice with SAME idempotency key
payments:  result still pending
registry:  no incomplete StockReserved publication

Next action: reconcile payment status and timeout policy
~~~

Do not use `correlationId` or `checkoutId` as high-cardinality metric tags; keep detailed IDs in structured logs/traces and workflow data. Metric tags should use bounded dimensions such as `workflow_type`, `state`, `handler`, `result`, and `error_type`.

## 13. Testing to prevent hidden orchestration

### 13.1. Testing state transitions

Suppose the coordinator receives a `StockReserved` event with a valid `checkoutId`:

~~~java
// Business test pseudocode, not a complete runnable test.
var event = new StockReserved(
        eventId, correlationId, checkoutId, reservationId, occurredAt);

coordinator.onStockReserved(event);

assertThat(processes.find(checkoutId).state())
        .isEqualTo(WAITING_FOR_PAYMENT);
assertThat(outbox.pendingPaymentCommands(checkoutId)).hasSize(1);

// Receiving the same event again -> do not create a second command.
coordinator.onStockReserved(event);
assertThat(outbox.pendingPaymentCommands(checkoutId)).hasSize(1);
~~~

In real tests, `CheckoutProcessRepository` and `CommandOutbox` must be fake repositories simulating transaction semantics or real test database adapters; for concurrent delivery, test against a database with real locks and unique constraints.

### 13.2. Key integration test matrix

| Scenario | Expected outcome |
| --- | --- |
| `StockReserved` arrives once | Workflow transitions to `WAITING_FOR_PAYMENT`; exactly one command intent |
| `StockReserved` arrives twice | Does not overwrite state or create a second command |
| Two listeners handle the same checkout concurrently | Only one transition wins; version/lock protects |
| `PaymentCaptured` arrives before stock reservation | Does not illegally mark `COMPLETED`; triggers reconciliation |
| `PaymentFailed` after stock was reserved | Transitions to the appropriate compensation policy |
| Event-handling transaction rolls back | No transition or outbox entry from the failed attempt commits |
| JVM dies after workflow commit but before command dispatch | Dispatcher recovers the outbox command |
| JVM dies after payment side effect but before command ack | Resends with the same idempotency key; never double-charges |
| Event handler fails before completion | Publication recovers per configured registry |
| A reporting consumer fails | Does not corrupt checkout's workflow decision |

With `@ApplicationModuleListener`, integration tests must **genuinely commit** the source transaction to trigger post-commit callbacks, then await asynchronously with a timeout. A `@Transactional` test method that auto-rolls back can keep `AFTER_COMMIT` listeners from firing. Never use `Thread.sleep` with an arbitrary duration as proof of business ordering.

### 13.3. Structural testing and code review

Beyond `ApplicationModules.verify()`, verify:

1. No listener directly queries another module's internal repository to guess whether a step finished.
2. Neither `@Order` nor thread ordering is used to uphold business invariants.
3. Workflow transition rules are centralized in the process owner and testable independently.
4. Every out-of-transaction command has an idempotency key; every outcome event is handled idempotently.
5. Explicit states and paths exist for permanent failures, timeouts, compensation, and operational intervention.

## 14. Migration plan from hidden listener chains to explicit orchestration

You do not need to rewrite the whole system at once. Migrate incrementally:

1. **Map the actual event chain**, including listeners and the data they read/write. Highlight edges for "A must finish before B" and "if A fails, B must stop."
2. **Separate independent fan-out from constrained workflows.** Keep genuinely independent secondary tasks in simple listeners.
3. **Choose a process owner** aligned with domain language—do not dump every coordination rule into `orders` or one giant `common` module by default.
4. **Define the state machine and explicit outcomes** such as `StockReserved`, `StockReservationRejected`, `PaymentCaptured`, and `PaymentFailed`.
5. **Create a versioned/idempotent process store**, then move next-step decision logic from listeners into the coordinator.
6. **Move command execution out of transactions** when network side effects or slow operations exist; use a command outbox and receiver-side idempotency.
7. **Configure the registry and observability**, verifying restarts/retries neither corrupt state nor duplicate side effects.
8. **Add tests** for rollbacks, redeliveries, out-of-order arrivals, crashes, and compensation before removing old handler chains.

**Deployment warning:** Switching from synchronous API calls to post-commit events changes workflow consistency semantics. Before changing, specify exactly when the UI/API may return "paid," "confirmed," and "checkout completed." Never treat `publishEvent(...)` returning as proof that the entire chain finished.

## 15. Practice exercise

Consider a workflow that reserves stock and then captures payment. Version one has two listeners both listening to `OrderPlaced`: `InventoryListener` reserves stock; `PaymentListener` reads the reservation table and captures payment when it sees stock reserved.

Refactor it according to these requirements:

1. Point out the **hidden orchestration** and risks regarding ordering, rollbacks, retries, and cross-module table access.
2. Design a state machine for `checkout` with `WAITING_FOR_STOCK`, `WAITING_FOR_PAYMENT`, `COMPLETED`, `COMPENSATION_REQUIRED`, and `FAILED`.
3. Identify which module owns `StockReserved`, `PaymentCaptured`, and `CheckoutCompleted`; keep JPA entities out of public events.
4. Write `@ApplicationModuleListener` handlers for the two outcome events, keeping next-step decision rules inside `CheckoutCoordinator`.
5. Model a command outbox persisting payment requests and idempotency keys; explain how recovery works if the dispatcher crashes.
6. Simulate delivering `StockReserved` twice and receiving `PaymentCaptured` earlier than valid. Verify the workflow never transitions incorrectly.
7. Simulate a payment timeout after stock was reserved. Write an explicit compensation policy and compensation tracking states.
8. Verify module boundaries with `ApplicationModules.verify()` and add dashboards/logs keyed by `checkoutId`.

**Self-assessment questions:**

- Why is `@Order` not a safe coordination mechanism across `@ApplicationModuleListener` methods?
- When reporting and notifications are independent, is a process manager needed?
- The registry knows an event was delivered successfully; why is that insufficient to conclude checkout is completed?
- How do you ensure a payment retry does not charge twice after a JVM crash?
- When one step committed and the next step fails, why is compensation needed instead of expecting the old transaction to roll back?

## 16. Remember

**Avoiding hidden orchestration** means keeping workflow rules from scattering across handlers and relying on accidental execution order. For independent tasks, **choreography with application events** is an effective way to reduce coupling. For multi-step processes requiring state, preconditions, retries, and compensation, **model orchestration explicitly** with a process owner, state machine, command APIs/outbox, and outcome events.

Spring Modulith helps publish/receive events, run post-commit listeners, and track processing via the Event Publication Registry; it **does not automatically manage business workflows or guarantee exactly-once external side effects**. The sound rule is: events announce facts, coordinators decide the next step, owning modules retain data ownership, and the system persists enough state to recover transparently after failures.

**Official references:**

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
