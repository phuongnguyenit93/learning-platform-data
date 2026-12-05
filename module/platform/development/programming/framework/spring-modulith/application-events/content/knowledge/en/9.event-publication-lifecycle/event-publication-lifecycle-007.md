# Marking Publications in Spring Modulith

## 1. Why are publications marked?

In Spring Modulith, an **event publication** represents delivering an application event to a **target listener** that publication-management infrastructure can track. When an event is emitted inside a business transaction, the event publication registry (when backed by a suitable persistence implementation) helps record the pending work; once the listener finishes successfully, the corresponding publication can be **marked completed** (*mark completed*).

The **Marking Publications** lesson belongs to the **Event Publication Lifecycle** chapter in the `SPRING_MODULITH_APPLICATION_EVENTS` module. The overarching goal is building inter-module communication with application events: publishers emit events, listeners receive them after commit, the registry records progress, and when errors happen the system can inspect, retry, test, and observe work so nothing is lost.

Consider the `OrderConfirmed` event:

- The `orders` module confirms an order and emits the event.
- The `notifications` module receives the event to send a notification.
- The `reporting` module receives the event to update analytics data.

Two independent listeners have two separate outcomes. If `notifications` succeeds while `reporting` fails, we cannot conclude "this event has been completely processed." To enable accurate recovery, status generally must be tracked **per event-and-listener pair**, not via a single flag on the event.

~~~mermaid
flowchart LR
    Orders[orders: OrderConfirmed] --> Registry[(Event Publication Registry)]
    Registry --> N[Publication for notifications]
    Registry --> R[Publication for reporting]
    N --> NS[Listener succeeds]
    NS --> NC[Mark completed]
    R --> RF[Listener fails]
    RF --> RI[Incomplete / needs reprocessing]
~~~

The diagram depicts the **logical responsibilities** of the registry. The state labels in the diagram are conceptual descriptions; actual persisted status names and tables/collections depend on the Spring Modulith version and backend.

### 1.1. Distinguishing four key milestones

| Milestone | Interpretation | Does it mean the publication is completed? |
| --- | --- | --- |
| **Event emitted** | `ApplicationEventPublisher.publishEvent(...)` was called | No |
| **Publication recorded** | Registry records that the event needs delivery to the target listener per config | No |
| **Listener triggered** | Dispatch mechanism begins invoking handler logic | Not yet certain |
| **Publication marked completed** | Registry records that the listener finished successfully per active tracking semantics | Yes, for that publication |

"Completed" here must also be **scoped accurately**: a listener reporting success **does not prove** a broker delivered to every external consumer or that an out-of-system task completed strictly once.

### 1.2. Why persist status?

Default application events operate inside the Spring application. If the process dies after the order transaction commits yet before an after-commit listener finishes, relying solely on in-memory events can drop work. The registry provides data to **identify incomplete publications** and support appropriate reprocessing mechanisms.

However, the registry does not automatically make every listener durable. To persist progress, you must use the right transactional listener type, configure the event publication registry module with a real backend, and verify the source transaction. Simply placing `@EventListener` or calling `publishEvent(...)` is not enough to get a durable queue.

## 2. What gets marked: one publication per listener

Suppose a publisher emits an event E that has two listeners:

~~~text
OrderConfirmed(eventId = E)
    |
    +---> Publication P1: E -> notifications listener
    |
    +---> Publication P2: E -> reporting listener
~~~

Each publication represents a **separate processing obligation**. For example:

| Event | Target listener | Post-processing situation | Conclusion |
| --- | --- | --- | --- |
| E | `notifications.on(OrderConfirmed)` | Finished | P1 recorded as successful |
| E | `reporting.on(OrderConfirmed)` | Exception | P2 has no completion proof |
| E | `loyalty.on(OrderConfirmed)` | Listener not registered at emission time | Do not assume historical publications exist for the new listener |

Adding a new listener after events were already created **does not mean the registry automatically creates publications for all historical events**. Backfilling is a separate problem and may require an explicitly designed business process.

Depending on version and backend, a publication identifier may include the publication record ID, event, target listener type, timestamps, and status. Never build custom logic to "mark all publications for the same `orderId` completed" because:

- One order can emit multiple distinct events.
- One event type can be emitted multiple times with different data and timestamps.
- One event can succeed in one listener while failing in another.
- Listeners own independent data and retry policies.

### 2.1. Event ID and publication ID are not the same

An **Event ID** identifies a business event or an emission per the application contract. A **Publication ID** identifies a record tracking delivery of an event to a listener in the registry. One event can correspond to multiple publications.

Do not assume `eventId` is present on every event automatically or that the registry always uses that exact field as its key. If the application needs business deduplication, deliberately design a stable `eventId` across retries and never generate a new ID when merely reprocessing the same event.

## 3. Publication lifecycle from emission to completion marking

A typical flow with Spring Modulith:

1. An application service starts or joins a transaction.
2. The service updates business state, such as confirming an order.
3. The service calls `publishEvent(...)`.
4. The registry records publications for the transactional listeners it manages, tied to the transaction according to the configured backend.
5. The business transaction commits successfully.
6. After-commit listeners perform their registered work.
7. If a listener finishes successfully, the registry mechanism marks the corresponding publication completed.
8. If a listener errors or the process stops during a vulnerable window, the publication may remain incomplete and require recovery review.

~~~mermaid
sequenceDiagram
    participant Client as Client
    participant Orders as orders
    participant DB as Transaction / DB
    participant Pub as ApplicationEventPublisher
    participant Reg as Publication Registry
    participant Listener as reporting listener

    Client->>Orders: confirmOrder(orderId)
    Orders->>DB: Begin / join transaction
    Orders->>DB: Transition Order to CONFIRMED
    Orders->>Pub: publishEvent(OrderConfirmed)
    Pub->>Reg: Record pending publication
    Orders->>DB: Commit
    alt Commit succeeds
        Pub-->>Listener: Invoke listener after commit
        Listener->>Listener: Update projection
        alt Processing succeeds
            Listener-->>Reg: Complete via tracking mechanism
            Reg->>Reg: Record completed marker
        else Exception or process crash
            Note over Reg,Listener: Publication may remain incomplete
        end
    else Rollback
        Note over Reg,Listener: Transactional publication is not committed
    end
~~~

**Diagram boundaries:** Exact ordering of callbacks, separate listener transaction commits, status persistence, dispatch mechanics, and failure handling depend on the Spring Modulith version, persistence infrastructure, and listener type. The diagram conveys lifecycle intent rather than asserting that every arrow represents a public API or separate transaction.

### 3.1. Conceptual states to understand

~~~mermaid
stateDiagram-v2
    [*] --> Registered: Source transaction records
    Registered --> PendingDelivery: Commit succeeds
    Registered --> [*]: Transaction rolls back
    PendingDelivery --> InProgress: Listener starts
    InProgress --> Completed: Listener reports success
    InProgress --> Incomplete: Failure / interruption
    Incomplete --> InProgress: Resubmission / retry
    Completed --> [*]: Historical cleanup per policy
~~~

The nodes `Registered`, `PendingDelivery`, `InProgress`, and `Incomplete` are **explanatory labels**. Never assume a Spring Modulith database stores all of these exact states or matches enum names in a particular version. The core principle to remember: **a publication is tracked until it reaches completion or subsequent handling policy**.

### 3.2. What happens when the transaction rolls back?

If the registry uses a compatible transactional backend, publications written alongside the source transaction do not become committed work when that transaction rolls back. A listener with the `AFTER_COMMIT` phase is not triggered to create side effects for rolled-back changes.

By contrast, a default synchronous `@EventListener` may execute while the transaction is still open. Thus, sending an email or calling HTTP from a synchronous listener can still occur before the transaction fails. Publication marking cannot **undo** a side effect that already happened outside the database.

## 4. What does "Completed" mean precisely?

**Publication completed** essentially means **the tracking mechanism recorded a successful outcome for processing the event at the target listener**. It is a dispatch/listener-layer result, not an unconditional guarantee across all downstream systems beyond the listener.

For example, a `notifications` listener calls an SMTP provider:

~~~text
OrderConfirmed
    -> NotificationListener
        -> send email / request provider
    -> listener returns normally
    -> registry marks publication completed
~~~

When the listener returns normally, the marking mechanism may consider processing successful. Yet if the provider merely **accepted the send request** and actual email delivery is delayed, completion does not prove the customer read or received the email.

| Case | What "Completed" on the publication asserts | What still needs verification |
| --- | --- | --- |
| Listener updates local DB only | Listener finished normally per tracking mechanism | Did the DB-changing transaction genuinely commit? |
| Listener sends message to broker | Send step acknowledged by adapter per configured semantics | Has the consumer processed the message? |
| Listener calls email API | Listener completed the call flow per implementation | Did the provider deliver it, and were there duplicate side effects? |
| Listener spawns async task and returns | Listener method may have exited early | Did the async work actually finish or only start? |

### 4.1. Success marking must match the listener's contract

If a listener's contract is "update the projection in the database," returning normally makes sense only **after the write has actually committed in the appropriate transaction**. If a listener's contract is strictly "enqueue work into a durable internal queue," the enqueue step can be marked succeeded, provided a **separate tracking lifecycle** monitors jobs in that queue.

Do not name or log "notification sent successfully" simply because a `CompletableFuture` was created to send it while the real task has not finished yet.

### 4.2. Completion does not mean exactly-once

Suppose a listener sends an email successfully, then the process stops **before the registry saves the completed marker**. When the incomplete publication is resubmitted, the listener may send the email a second time. From the consumer's perspective, **duplicate execution** is an expected possibility.

The registry improves **tracking and recovery**, whereas **idempotency** determines whether repeated execution causes unintended side effects.

## 5. How Spring Modulith marks publications when listeners succeed

Spring Modulith integrates the publication registry infrastructure with **transactional application event listener** execution. With appropriate storage configured, when a tracked listener finishes successfully, the framework can automatically record the completion marker for that publication.

For normal application flows, the standard practice is **letting the framework manage completion** and writing listeners with unambiguous success/failure semantics. There is no need to manually call a "mark completed" method inside every listener.

### 5.1. Business publisher

Condensed example in the `orders` module:

~~~java
package com.example.shop.orders.internal;

import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderManagement {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    OrderManagement(OrderRepository orders,
                    ApplicationEventPublisher publisher,
                    Clock clock) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        var order = orders.findById(orderId).orElseThrow();
        order.requireCanConfirm();
        order.confirm();

        publisher.publishEvent(new OrderConfirmed(
            UUID.randomUUID(), orderId, clock.instant()
        ));
    }
}
~~~

`OrderRepository`, `OrderConfirmed`, and the `Clock` bean are components of the illustrative application, not Spring Modulith-generated APIs. Depending on persistence technology, the service must save through the repository or let JPA flush/commit managed entities.

This code **only emits the event**. It does not call the registry to "mark completed," because listener outcomes do not exist yet when `publishEvent(...)` is invoked.

### 5.2. After-commit listener with its own transaction

Example of the `reporting` module using `@ApplicationModuleListener`:

~~~java
package com.example.shop.reporting.internal;

import com.example.shop.orders.events.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class SalesProjectionListener {

    private final SalesProjectionService projections;

    SalesProjectionListener(SalesProjectionService projections) {
        this.projections = projections;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        projections.applyOrderConfirmed(event);
    }
}
~~~

`@ApplicationModuleListener` is Spring Modulith's convenience annotation for asynchronous, after-commit listeners executing in their own transaction according to framework semantics and configuration. Suitable dependencies, transaction manager, executor, and backend are required; the listener above illustrates responsibilities rather than a complete standalone application.

In this setup:

1. `orders` does not import `reporting` services.
2. `reporting` imports only a **published event contract** from `orders`.
3. `projections.applyOrderConfirmed(...)` performs work owned by `reporting`.
4. If the listener completes normally per the tracking mechanism, the corresponding publication is marked completed.
5. If an error propagates out of the listener, the publication is not recorded as succeeded along that completion path.

If the event lives in `orders.events`, the `orders` module must expose that package as a named interface or place the contract in an appropriate API package. Example:

~~~java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

### 5.3. Automatic marking depends on execution outcome, not logs

The following snippet shows an **error-handling anti-pattern**:

~~~java
@ApplicationModuleListener
void on(OrderConfirmed event) {
    try {
        projections.applyOrderConfirmed(event);
    } catch (Exception ex) {
        log.error("Projection failed", ex);
        // Returns normally => framework may consider the listener completed.
    }
}
~~~

If the listener is tracked and the call returns **normally**, the framework may mark the publication completed while the projection was never updated. This is **false completion**: the registry claims it was processed, yet the business task was never achieved.

The right pattern when failures need retry is logging with context and **letting the exception propagate**:

~~~java
@ApplicationModuleListener
void on(OrderConfirmed event) {
    try {
        projections.applyOrderConfirmed(event);
    } catch (RuntimeException ex) {
        log.error(
            "Cannot update projection, eventId={}",
            event.eventId(),
            ex
        );
        throw ex;
    }
}
~~~

If an error is **unrecoverable** (such as an invalid schema or invalid input data), apply a dedicated policy: classify, alert, route to an investigation queue, or terminate in a controlled manner following a business decision. Never swallow exceptions just to make the registry show "completed."

### 5.4. When not to rely on default completion

Some integrations require **manual orchestration** of task status—such as custom adapters, multi-step workflows, or flows awaiting external confirmation. In those cases, you may need to manage publications through the API provided by your Spring Modulith version and backend.

Guidelines:

- Identify the exact **specific publication and target listener** being processed.
- Mark complete only when the completion criteria for that responsibility are genuinely met.
- Ensure completion/commit operations carry required transactional guarantees.
- Never sweep-mark all publications sharing the same event or the same `orderId`.
- Account for reprocessing risks if side effects succeeded before completion was saved.

**Class names, methods, and signatures of publication management APIs can change across versions.** This lesson does not invent an unverified Java call like `markCompleted(id)`. Whenever controlling completion manually, check the public API and backend behavior of your exact project version and write matching integration tests.

## 6. How do transactions relate to completion marking?

At least **two transaction regions** must be distinguished:

1. **Source transaction:** confirms the order and records related publications prior to commit.
2. **Listener processing transaction:** updates the receiving module's projection or data, after which the registry mechanism records the processing outcome.

Never assume these two transactions are the same one. With after-commit listeners, the source transaction has already completed before the receiving module's task begins or finishes.

### 6.1. Why might `REQUIRES_NEW` be needed?

With pure Spring `@TransactionalEventListener(phase = AFTER_COMMIT)`, the callback runs after commit, yet resources from the previous transaction may still be bound to the thread. Writing via a repository directly in the callback **does not guarantee a new transaction will commit**.

If a listener must write to the database, delegate to a Spring bean configured with:

~~~java
@Service
class SalesProjectionService {

    private final SalesProjectionRepository repository;

    SalesProjectionService(SalesProjectionRepository repository) {
        this.repository = repository;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void applyOrderConfirmed(OrderConfirmed event) {
        repository.applyIdempotently(
            event.eventId(), event.orderId()
        );
    }
}
~~~

`SalesProjectionRepository.applyIdempotently(...)` is an application-defined method with safe repeat-processing semantics; Spring Data does not provide it automatically. The application must import `Transactional`, `Propagation`, and the event/repository types.

Take care to invoke **a separate bean** so the `@Transactional` interceptor applies in standard Spring proxy-based apps. Calling a `REQUIRES_NEW` method on `this` will bypass the proxy.

`@ApplicationModuleListener` already provides its own transaction semantics, so do not blindly add `REQUIRES_NEW` without understanding your project's configuration and execution flow. The table below outlines what to verify per option:

| Listening style | Transaction concern to check |
| --- | --- |
| Synchronous `@EventListener` | May join the source transaction; exceptions affect the publisher |
| `@TransactionalEventListener(AFTER_COMMIT)` | Runs after commit; new DB writes need a proper transaction |
| `@ApplicationModuleListener` | After-commit, asynchronous, own processing transaction per Spring Modulith |
| Calling `CompletableFuture.runAsync(...)` inside listener | Breaks alignment between listener method outcome and actual job outcome |

### 6.2. A critical failure window: business write committed, completed marker not yet saved

~~~mermaid
sequenceDiagram
    participant Registry as Registry
    participant Listener as reporting listener
    participant DB as Reporting DB

    Registry-->>Listener: Deliver publication P1
    Listener->>DB: Update projection
    DB-->>Listener: Commit succeeds
    Note over Listener,Registry: Process crashes before marking completed
    Registry->>Registry: P1 still needs processing per persisted state
    Registry-->>Listener: Resubmit P1 on recovery
    Listener->>DB: Apply event a second time?
~~~

If the second run increments totals unchecked, the projection doubles. Even when the listener's transaction is well designed, **the business operation and the completed marker can have separate failure windows** depending on backend and transaction ordering. Therefore, always design verifiable duplicate-handling logic.

### 6.3. Completion markers cannot replace the source transaction

If `orders` changes state in the database without durably persisting publications, the process could die before the registry knows work must be delivered. Marking a publication completed **is meaningful only when the publication was properly created**.

Hence, a reliable system needs all of:

- Persisting relevant publications aligned with the source transaction.
- Running listeners with explicit transaction semantics.
- Recording completion outcomes with a recovery plan for interruptions.
- Idempotency for re-running tasks that already produced side effects.

## 7. Which failures should leave a publication incomplete?

Define **success criteria** before deciding whether an error can be ignored.

| Situation | Usually appropriate handling | Expected effect on completion |
| --- | --- | --- |
| Reporting database unavailable | Propagate exception, retry later | Not marked succeeded yet |
| Transient connection failure to email provider | Log with ID, controlled retry | Remains incomplete if listener owns email delivery |
| Event reprocessed after already being applied | Verify idempotency, return normally | Can record completed for this publication pass |
| Payload missing required field | Classify data error, alert, follow repair/investigation workflow | Never silently mark succeeded |
| Non-critical metric task fails | Explicitly specify telemetry may be skipped without affecting business logic | Listener objective may complete if that is truly the contract |
| Successfully enqueued into listener-owned durable queue | Track work in that separate queue | Enqueue stage can complete; do not claim downstream job finished |
| Listener spawns background task and returns before durable save | Fix design; wait or save verifiable outcome | Must not mark publication completed prematurely |

### 7.1. Do not use `catch (Exception) { return; }` to "stabilize" the system

This pattern makes real failures vanish from tracking. After a restart, the registry may have no publication left to resubmit, even though the data the listener was supposed to produce is still missing.

Instead:

1. Log with `eventId`, listener, and root cause.
2. Separate retryable errors from permanent data errors.
3. For retryable errors, let the publication management mechanism observe the failure.
4. For unrecoverable errors, transition to a controlled, audited handling workflow.
5. Let the listener complete normally only when business policy accepts that terminal state.

### 7.2. Distinguish retries across three layers

A single flow can have multiple retry layers:

- **HTTP/DB client library:** retries a failed network call within the same listener invocation.
- **Publication resubmission:** re-invokes the listener with an event persisted in the registry.
- **External consumer:** redelivers a message from a broker per the consumer's ACK/offset/retry rules.

These layers can compound and multiply side-effect attempts. Set attempt caps, backoff, permanent-error handling, and idempotency; never let each layer retry indefinitely.

## 8. Marking completion when multiple listeners exist

A single `OrderConfirmed` event can be handled in parallel or through different mechanisms:

~~~text
OrderConfirmed E-42
    |
    +-- notifications.on(E-42)  [completed]
    |
    +-- reporting.on(E-42)      [incomplete]
    |
    +-- loyalty.on(E-42)        [completed]
~~~

If operations only counts "how many events were published," they miss that `reporting`'s projection is stale. Good observability surfaces **incomplete publications broken down by event type and listener**.

### 8.1. Mistake: marking the event "done" after the first listener succeeds

In the flow above, `notifications` succeeding does not substitute for `reporting`'s work. Each owns distinct data and outcomes.

Similarly, two distinct events for the same order—such as `OrderConfirmed` and `OrderCancelled`—are not one publication. If events must execute in business order, listeners must use a state machine or version checks rather than inferring order from another event's completion marker.

### 8.2. Mistake: inferring zero consumer backlog from "completed"

With externalization, "publication completed" may only mean the adapter successfully handed the message to the transport under configured semantics. The broker may still hold messages unread by external consumers.

To know external consumer progress, inspect ACKs/offsets, consumer lag, the consumer's database, or dedicated business confirmation messages, depending on architecture.

### 8.3. Mistake: deleting historical records immediately on completion

Some backends or versions may retain or purge completed publications by policy. Never delete records still needed for audits or investigations, and never let tracking tables grow unboundedly.

A retention policy should answer: how long incident investigation requires records, what compliance/audit rules apply, whether completed publications must retain full payloads, and what cleanup procedure preserves safe resubmission.

## 9. Idempotency so completion and retries stay safe together

### 9.1. `eventId` is a useful candidate key

An event can be designed as:

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}
~~~

When each genuine event emission carries a stable `eventId`, listeners can recognize reprocessing of the same event. Never call `UUID.randomUUID()` **inside the listener on every retry** to generate a deduplication key, as each processing attempt of the same event would get a different key.

### 9.2. Recording processed status alongside the business change

In the `reporting` module, an example table:

~~~sql
CREATE TABLE reporting_processed_events (
    event_id VARCHAR(36) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
~~~

Pseudocode:

~~~text
handle(event):
    BEGIN local transaction
      INSERT event.eventId into reporting_processed_events (unique)
      If unique conflict:
          treat event as already applied; do not increment metrics again
      If new insert:
          update reporting's report projection
    COMMIT
    return normally so the publication mechanism can complete
~~~

Inserting the key and updating the projection must live inside **the receiving module's appropriate transaction** to avoid "marked processed without updating metrics." Use a unique constraint or equivalent atomic mechanism to remain safe under concurrent execution.

With an external email provider, a database transaction cannot commit atomically alongside sending an email. Use a provider idempotency key (if supported), a stateful sending workflow, or reconciliation to curb duplicates. Never claim the pattern above guarantees once-only execution for all external side effects.

### 9.3. Re-completing a publication whose business work already finished

A typical scenario:

1. The listener applied the projection and committed.
2. The app stopped before the registry saved the completed marker.
3. The registry recovers the unfinished publication.
4. The listener receives the event again, sees `eventId` was already processed, and **skips repeating the update**.
5. The listener exits normally; the registry can mark the publication completed.

This is how you **close the failure window** between business side effects and completion marking without demanding unrealistic end-to-end exactly-once guarantees.

## 10. Do not mark early success when spawning async work

Spring Modulith may already invoke the listener asynchronously via `@ApplicationModuleListener`. If the listener spawns yet another async task inside and returns immediately, the registry sees **the method's success** while the actual work has not finished.

### 10.1. Problematic example

~~~java
@ApplicationModuleListener
void on(OrderConfirmed event) {
    CompletableFuture.runAsync(() ->
        notificationSender.send(event.orderId())
    );
    // Method returns before send(...) actually finishes.
}
~~~

If `send(...)` fails inside `CompletableFuture`, the exception may never propagate to the listener's execution path, causing the publication to be marked completed even though sending failed.

### 10.2. Safer alternative

If the work does not need further splitting, run it synchronously **inside the listener's execution**:

~~~java
@ApplicationModuleListener
void on(OrderConfirmed event) {
    notificationSender.send(event.orderId());
    // Returns only after sender finishes according to its contract.
}
~~~

If splitting into a separate job is truly required, the listener must **persist a durable job** and only complete the enqueue responsibility; the downstream job then has its own lifecycle, observability, retries, and idempotency. Never mark "email sent successfully" merely because an in-memory job was created.

### 10.3. Listeners returning Future/Publisher must also have semantics verified

Never assume the framework always waits for every `CompletionStage`, reactive publisher, or custom callback before marking completion. Verify support for your exact annotation, Spring version, and adapter, and write an integration test injecting a failure **after the Java method returns** to confirm the publication is not marked completed prematurely.

## 11. Resubmission: marking completion after reprocessing

Recovering incomplete publications is a **lifecycle management operation**, not proof that replaying the event itself is always safe.

### 11.1. Illustrative recovery flow

~~~mermaid
flowchart TD
    A[Incomplete publication] --> B{Valid retry condition?}
    B -->|Not yet| C[Log alert / await intervention]
    B -->|Yes| D[Redeliver to listener]
    D --> E{Listener finished?}
    E -->|Yes| F[Mark publication completed]
    E -->|No| G[Record failure / preserve recoverability]
    G --> H[Backoff / attempt limit]
    H --> B
~~~

Spring Modulith provides APIs to manage incomplete publications and supports resubmission per your version and backend. **Do not assume** all publications are automatically retried forever or always replayed on every startup; recovery policy must be explicitly configured or operated.

### 11.2. What to verify before resubmitting?

Check:

- Does the target listener still exist and handle the same event type?
- Can legacy payloads still deserialize after schema upgrades or package renames?
- Is the failure transient (DB/network) or permanent (invalid data)?
- Was listener data partially or fully updated on the prior attempt?
- Does the listener enforce idempotency when receiving the same event again?
- Should retry rates be throttled so a newly recovered system is not overwhelmed?

An uncategorized "retry all" command can cause load spikes, duplicate side effects, and endless data-error loops.

### 11.3. Resubmission differs from emitting a new event

**Resubmission** means reprocessing a recorded publication for an existing event. **Emitting a new event** means publishing a new business fact or fresh occurrence.

If a failure occurred in `reporting`'s listener for `OrderConfirmed E-42`, prioritize recovering publication E-42 for that target. Emitting a brand-new `OrderConfirmed E-43` just to compensate can trigger already-succeeded listeners again, producing duplicate emails or reward points unless every listener is idempotent.

## 12. Observing publication status in production

To see why marking completion matters—and why guessing from logs falls short—consider a dashboard:

| Metric | Helps answer |
| --- | --- |
| Incomplete publications per listener | Which receiving module is backlogged? |
| Age of oldest incomplete publication | Is any job stuck past acceptable thresholds? |
| Publication completion rate | How many obligations complete in a given window? |
| Time from emission to completion | Is post-commit latency spiking abnormally? |
| Attempts/resubmissions count | Is there a retry storm or prolonged outage? |
| Errors by event type, listener, cause | Is the failure contract-, DB-, network-, or business-related? |
| Duplicate events suppressed | Is idempotency triggering frequently? |

These are **recommended metric groups**, not a claim that Spring Modulith provides these exact metric names or fields by default. When instrumenting, include event/publication identifiers, receiving module, listener, timestamps, and error; avoid logging sensitive payloads.

### 12.1. Example structured log

~~~json
{
  "eventType": "OrderConfirmed",
  "eventId": "e620f311-89ed-408b-ad8f-9ecbfc1d14d5",
  "target": "reporting.SalesProjectionListener",
  "publicationStatus": "incomplete",
  "attempt": 3,
  "failureCategory": "database_unavailable"
}
~~~

The schema and values above are **application-designed for observability**, not a fixed schema of the publication registry. If using OpenTelemetry/Micrometer or an observability module, ensure correlation IDs propagate and bind to the right event without leaking unnecessary customer details.

### 12.2. Does "incomplete publications = 0" guarantee safety?

Not entirely. Zero can be a good sign when all tracked work finished, yet it can also happen because:

- The registry was never configured, so no publications are persisted.
- The listener is not among managed listener types.
- The listener caught an exception and returned as if successful.
- The event was emitted before a transaction existed or outside the expected lifecycle.
- A child async task is still running after the listener method returned.

Cross-check business event counts, expected publications, actual listener results, and other error signals. Never treat a single registry metric as end-to-end proof.

## 13. Distinguishing mark completed from message broker ACKs

When Spring Modulith externalizes events to Kafka, AMQP, or another supported transport, **multiple independent completion milestones** can exist:

~~~text
orders transaction COMMITTED
    |
    v
Spring Modulith publication registered
    |
    v
Externalization adapter sends message
    |
    +--> Broker accepted (per adapter semantics)
    |        |
    |        +--> Publication completed on producer side
    |
    v
Consumer service receives and processes
    |
    +--> Consumer local transaction committed
    +--> Consumer ACK / offset updated
~~~

Completion in the producer's registry typically describes the **externalizer's responsibility** succeeding, not that the external consuming service created destination data. The consumer needs its own ACK/offset and idempotency handling.

| Marker / signal | Owning component | Meaning |
| --- | --- | --- |
| Publication completed | Spring Modulith producer/registry | Target listener or externalizer completed per tracking mechanism |
| Kafka producer send acknowledged | Producer/broker | Broker acknowledged send per configured acks |
| Kafka consumer offset committed | Consumer group | Consumer updated read progress; does not prove business DB is right |
| Business process completed | Target module/service | Consumer's business work satisfied the contract |

Never conflate these milestones to claim "exactly-once" or "all systems are in sync." Every transaction or network boundary can fail and retry independently.

## 14. Properly testing publication marking

Be sure to distinguish **testing that a listener succeeds** from **testing that the registry genuinely persists and updates status**. For the registry, tests must use persistence and transaction configurations resembling production; unit tests invoking a listener method directly cannot prove integration wiring.

### 14.1. Foundational test suite

| Case | Action | Result to verify |
| --- | --- | --- |
| **Successful commit** | Emit event inside source transaction and commit | Publication recorded, listener runs, completed marker matches |
| **Source rollback** | Emit event then roll back transaction | No committed publication exists for an unhappened fact |
| **Listener succeeds** | Execute valid task | That listener's publication is completed |
| **Listener fails** | Simulate DB/network error and let exception propagate | No false completion; incomplete publication is observable |
| **Two listeners, divergent results** | Listener A succeeds, B fails | Only A's publication is completed |
| **Resubmission** | Recover B after fixing the error | B processes and is marked completed |
| **Duplicate** | Re-run B with already-applied event | No duplicate side effects; publication can complete |
| **Failure after side effect** | Commit target work then simulate crash before completed marker | Retry does not corrupt data |
| **Nested async** | Listener spawns background task failing after return | Detect premature completion to fix listener implementation |
| **Application restart** | Leave incomplete publication then restart | Publication persists and can be recovered per policy |

### 14.2. Avoiding test transaction traps

If a test is annotated with `@Transactional` and defaults to **rolling back after the test**, `AFTER_COMMIT` listeners may never fire. Use a test where the source transaction **genuinely commits** or use appropriate test transaction tools, and only then check completion markers.

When listeners run asynchronously, wait on a condition with a timeout to verify the final outcome rather than using fixed `Thread.sleep(...)`. Moreover, do not assert only that the event was published; verify **receiving-module side effects and registry state**.

### 14.3. Distinguishing which layer you are testing

~~~mermaid
flowchart TD
    A[Testing] --> B[Publisher/domain]
    A --> C[Listener logic]
    A --> D[Transaction + registry integration]
    A --> E[Resubmission / restart]
    B --> B1[Does event have right payload and timing?]
    C --> C1[Are operations idempotent and errors surfaced?]
    D --> D1[Are publications marked per listener?]
    E --> E1[No lost work, no duplicates on retry?]
~~~

Spring Modulith tests can use `@ApplicationModuleTest` to scope context by module and inspect emitted events via tools like `PublishedEvents`. Still, to verify real completion with a JDBC/JPA/Mongo registry, load the registry/transaction configuration and exercise real persistence in tests.

### 14.4. Testing a listener that catches exceptions wrongly

Create a hypothetical listener:

~~~java
@ApplicationModuleListener
void on(OrderConfirmed event) {
    try {
        repository.failOnPurpose();
    } catch (RuntimeException ex) {
        log.error("Failed but swallowed", ex);
    }
}
~~~

In an integration test, inspect whether the publication gets marked completed despite the business failure. This is a crucial test demonstrating **why proper return/exception semantics must be preserved**. After confirming the behavior, fix the listener so retryable errors keep propagating or route to a clearly modeled failure workflow.

## 15. Hands-on scenario: two listeners, one failing publication

Suppose an e-commerce application has these modules:

- `orders`: manages order state.
- `notifications`: sends confirmations.
- `reporting`: updates revenue projections.

An API call creates `OrderConfirmed(eventId = E-100)`. The source transaction commits successfully. `notifications` sends successfully, while `reporting` hits a database error.

### 15.1. Expected state

| Object | Outcome | Sensible state |
| --- | --- | --- |
| Order | Confirmed | `CONFIRMED` |
| Notification listener | Succeeded | Publication completed |
| Reporting listener | DB failure, no projection yet | Publication incomplete |
| Event E-100 | Dispatched to relevant listeners | Not collapsed into "all done" |

Operations must be able to answer **which listener still has pending work**, without forcing `orders` to roll back merely because one post-commit task failed.

### 15.2. Recovery plan

1. Restore `reporting`'s database or configuration.
2. Inspect the incomplete publication corresponding to `reporting`.
3. Verify the legacy payload still deserializes and projection logic handles duplicates safely.
4. Execute resubmission via the API/policy configured for your version.
5. Re-read projection data to verify the business result.
6. Verify the corresponding publication is now marked completed.
7. Confirm `notifications` did not send the email a second time simply because `reporting` was retried.

### 15.3. What if reporting already committed yet was not marked?

Upon resubmission, the listener checks the processed marker `eventId = E-100` and detects the projection was already applied. It skips the duplicate update, returns normally, and lets the publication close as completed. This is how **idempotency supports completion**.

If `reporting` never stored a processed marker, a crash right between updating data and marking completion would cause reports to double-count.

### 15.4. What if a retry fails permanently?

Never infinitely retry an event with an incompatible schema. Instead:

- Record the error category and blast radius.
- Choose a data repair, payload migration, or manual investigation procedure.
- Define whether skipping is permitted, who approves it, and what business evidence is required.
- Close the publication only through an auditable mechanism once termination criteria are defined.

Never use false completion just to make the "pending" table look prettier.

## 16. Checklist for reliable publication marking

- [ ] Publisher emits an event with clear business meaning after required conditions are satisfied.
- [ ] Source transaction and registry backend are configured to record publications properly.
- [ ] Listeners use the right transactional mechanism for the required timing.
- [ ] Each publication is identified per listener/target, never merging listeners of the same event.
- [ ] "Listener success" criteria are explicitly specified and tested.
- [ ] Exceptions for retryable tasks are not caught and swallowed causing false completion.
- [ ] After-commit listeners writing to databases use proper transactions and verifiable commits.
- [ ] Nested async does not make a listener return before its responsible work finishes.
- [ ] Idempotency exists for any side effect that may be re-executed.
- [ ] Policy covers error classification, retry limits, resubmission, and permanent failures.
- [ ] Backlogged publications are checked on application restarts and after schema upgrades.
- [ ] Producer-side completion is distinguished from external consumer completion.
- [ ] Logs and metrics include event ID, listener, status, and timestamps without exposing sensitive data.
- [ ] Integration tests cover commit, rollback, completion, failure, retry, duplicates, and crash windows.

## 17. Self-check questions

1. Why can one event with three listeners correspond to three distinct publications?
2. Does `publishEvent(...)` returning normally prove listeners have finished?
3. When a listener catches an exception, logs it, and returns, where can completion marking go wrong?
4. What is the difference between the source transaction and the listener's processing transaction?
5. Why can committing a projection while failing to save the completed marker cause duplicate updates?
6. What roles do `eventId` and unique constraints play in a consumer?
7. Why can `CompletableFuture.runAsync(...)` inside a listener cause false completion?
8. If `notifications` succeeds and `reporting` fails, which publication needs recovery?
9. How does resubmitting a publication differ from emitting a new business event?
10. When an externalizer is marked completed, why might a Kafka consumer still be lagging?
11. Why might an integration test with `@Transactional` default rollback fail to test `AFTER_COMMIT`?
12. What information should be observed to investigate a publication that has stayed incomplete for hours?

**Key takeaway:** Marking a publication means **recording that a listener's processing obligation completed per its contract**, not magic that turns event emission into exactly-once execution across all systems. A reliable flow combines source transactions, a durable registry, listeners reporting truth about success and failure, controlled retries, idempotency, and tests covering potential interruption points.
