# Completion Status of the Event Publication Registry in Spring Modulith

## 1. Why Track Completion Status?

In a Spring Boot application organized with **Spring Modulith**, the `orders` module may save an order and emit `OrderPlaced`. The `inventory` module receives the event to reserve stock, while `reporting` receives the same event to update reports. These two modules have their own processing times, transactions, and failures.

Suppose the order has committed. The `inventory` listener succeeds, whereas the `reporting` listener hits a database connection error. The operational question is not "Was `OrderPlaced` published?" but rather:

- **Which publication** completed processing?
- **Which listener** still has an incomplete publication?
- If the system restarts, can the unfinished work be found again?
- When reprocessing, how do we avoid reserving stock or writing reports twice?

Spring Modulith's **Event Publication Registry** supports tracking publications registered for eligible transactional event listeners. When used with an appropriate storage mechanism, the registry can record publications, track successful processing, and help the application identify incomplete publications for recovery according to policy.

In the `SPRING_MODULITH_APPLICATION_EVENTS` learning path, the **completion status** topic directly connects publishers, post-commit listeners, separate transactions, the registry, retries, testing, and observability of event delivery reliability.

> **Core Principle:** "Publication completed" is a conclusion about processing **one event for one target listener**, according to the registry's confirmation mechanism. It does not by itself prove the entire ordering process is finished, and it does not mean an external service executed it exactly once.

## 2. Distinguishing Event, Publication, Listener, and Business Outcome

To interpret status correctly, distinguish four entities:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Business event** | A business fact that has occurred | `OrderPlaced(eventId=E1, orderId=O1)` |
| **Target listener** | Component responsible for reacting to the event | `InventoryOnOrderPlaced`, `ReportingOnOrderPlaced` |
| **Event publication** | The task of delivering a specific event to a specific target listener tracked by the registry | Publication of `E1 → Inventory` |
| **Business outcome** | The business result produced or contributed to by the listener | Reservation saved, report updated |

**One event can lead to multiple publications.** If `OrderPlaced` has two transactional listeners within the registry's scope, the registry can track two independent publications.

```mermaid
flowchart LR
    E["OrderPlaced<br/>eventId = E1"] --> P1["Publication P1<br/>target = Inventory"]
    E --> P2["Publication P2<br/>target = Reporting"]
    P1 --> L1["Inventory listener"]
    P2 --> L2["Reporting listener"]
    L1 --> S1["Stock reserved"]
    L2 --> S2["Report updated"]
```

In the illustrative case:

| Publication | Event | Target Listener | Registry Status | Outcome to Track |
| --- | --- | --- | --- | --- |
| P1 | E1 | Inventory | **Completed** | Reservation persisted successfully |
| P2 | E1 | Reporting | **Incomplete** | Report update failed; needs reprocessing |

You should not use **a single shared `eventProcessed` boolean across all modules**. The inventory listener completing does not mean the reporting listener completed. Similarly, a consumer must not use the marker "event E1 processed in inventory" to skip a valid reporting task.

### 2.1. The Event ID Is Not Necessarily the Publication ID

`eventId` is usually a value declared by the application inside the event record to help correlate logs and prevent duplicate processing. The registry may use its own publication record ID, target listener information, and storage metadata. **Do not assume `eventId` in the payload equals the registry record's ID.**

Therefore, the questions "which event?" and "which publication to which consumer?" should be traced using their respective fields, rather than treating one ID as covering every responsibility.

## 3. Basic Lifecycle of a Publication

Conceptually, a tracked publication typically goes through these steps:

1. **Registration:** When the application emits an event within a transaction and the registry is configured, a publication is recorded for each matching target listener.
2. **Pending / incomplete:** The publication still has work to be performed by the listener or needs completion confirmation.
3. **Listener processing:** The listener is triggered under its chosen semantics, such as `AFTER_COMMIT` and running in its own transaction.
4. **Recording completion:** When the processing mechanism considers the listener successful, the registry marks the publication completed.
5. **Recovery if incomplete:** Remaining unfinished publications are observed or replayed according to the chosen API, version, and configuration.

```mermaid
stateDiagram-v2
    [*] --> Registered: Register publication
    Registered --> Incomplete: Waiting for target listener
    Incomplete --> Completed: Listener succeeds and completion recorded
    Incomplete --> Incomplete: Listener fails / incomplete
    Incomplete --> Recovery: Recovery mechanism selects publication
    Recovery --> Incomplete: Retry processing
    Completed --> [*]
```

**This is a logical state diagram for learning**, not an enum name, database column, or fixed public state set across all Spring Modulith versions. A storage implementation may represent completion via a completion timestamp, a flag, or other metadata, and may have policies for retaining history or purging completed data.

### 3.1. Completion Is a Recorded State, Not Just a Log Line

A log saying "Received OrderPlaced" only proves the listener **started**. A log saying "Saving reservation" only proves the listener **intended to perform** the operation. Even a log saying "Saved successfully" does not substitute for a confirmed transaction commit and the corresponding completion-recording mechanism.

Conversely, a publication record marked completed under the registry's rules carries greater operational significance than a log line: it indicates that the processing infrastructure confirmed **the target listener completed according to its configured semantics**. Still, if listener code returns before the work is truly done or swallows an exception, the completion marker may still fail to reflect the desired business outcome.

## 4. Relationship Between Publisher Transaction and Publication Registry

A typical publisher:

```java
// orders/events/OrderPlaced.java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt) {

    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
```

```java
// orders/internal/OrderService.java (excerpt)
@Transactional
public UUID placeOrder(PlaceOrderCommand command) {
    Order order = orderRepository.create(command);

    var event = new OrderPlaced(
        UUID.randomUUID(),
        order.id(),
        clock.instant()
    );

    publisher.publishEvent(event);
    return order.id();
}
```

In this snippet, `publisher` is `ApplicationEventPublisher`; `Order`, repository, command, and `clock` are assumed application components. `@Transactional` must actually be applied through Spring's infrastructure and an appropriate transaction manager; this is an illustrative example, not a complete service.

When the registry is integrated with appropriate persistence, a key goal is to **record the publication inside the originating business transaction** to avoid the gap where "the order committed, yet no trace of the work to deliver remains."

```mermaid
sequenceDiagram
    participant O as Orders publisher
    participant DB as Database transaction
    participant R as Publication Registry
    participant I as Inventory listener
    O->>DB: Save order in transaction T1
    O->>R: publishEvent(E1), write publication P1
    Note over DB,R: Assumes registry persistence participates in T1
    alt T1 rolls back
        DB-->>O: Rollback
        Note over R,I: P1 in T1 is not committed
    else T1 commits successfully
        DB-->>O: Commit
        R-->>I: Deliver E1 after commit
        I->>I: Execute business logic in transaction T2
        I-->>R: Confirm completion per registry mechanism
    end
```

If the publisher transaction rolls back, `AFTER_COMMIT` listeners are not executed for that transaction. Do not conclude that `ApplicationEventPublisher.publishEvent(...)` alone guarantees durable publication storage; you need **the registry, storage, and transactions properly integrated**.

### 4.1. Do Not Confuse Publish and Commit

| Milestone | What Is Certain Within the Example Scope | What Cannot Yet Be Concluded |
| --- | --- | --- |
| Call `publishEvent(E1)` | Publisher requested event publication | Source transaction committed; all listeners finished |
| Transaction T1 commits | Business changes of T1 committed | Whether listener T2 completed |
| Listener starts | Consumer received event for processing | Business effect committed |
| Business effect in T2 commits | Data owned by T2 has been saved | Registry completion marker has been durably persisted |
| Publication completes | Registry recorded target processed successfully | Other targets and external systems are also done |

With listeners that run only after commit, **transaction T1 cannot roll back** simply because listener T2 encountered an error. The system can be temporarily inconsistent across modules, so pending publications must be monitored and compensating workflows applied if business rules require them.

## 5. When Is a Publication Considered Completed?

A publication should only be recorded as **completed** when the target listener has succeeded according to the processing contract established by the framework and application. With Spring Modulith's publication tracking mechanism, the infrastructure monitors listener invocation and marks completion when processing is deemed successful; if processing fails, the publication can remain in an incomplete state.

This is not a guarantee independent of **transaction boundaries**, **how listeners report errors**, **async behavior**, or **where completion is persisted**. It must be verified by integration tests using the exact deployed version and configuration.

### 5.1. Synchronous Listeners, Post-Commit Listeners, and Separate Transactions

| How Listener Is Declared | Processing Semantics | Relation to Publication Registry |
| --- | --- | --- |
| Standard `@EventListener` | Typically runs synchronously on dispatch, possibly before commit | Does not by default have a tracked durable publication |
| Standard `ApplicationListener<E>` | Follows multicaster, typically synchronous by default | Not by default within registry scope for transactional listeners |
| `@TransactionalEventListener(AFTER_COMMIT)` | Triggers only when source transaction commits, unless fallback configured | Can fall within registry scope when the proper mechanism is configured |
| `@ApplicationModuleListener` | Spring Modulith pattern for post-commit, async, separate-transaction listener | Fits Spring Modulith's publication tracking mechanism when configured |

Example of two listeners with different responsibilities consuming the same `OrderPlaced` contract:

```java
// inventory/internal/InventoryOnOrderPlaced.java
package com.example.shop.inventory.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryOnOrderPlaced {

    private final StockReservationService reservations;

    InventoryOnOrderPlaced(StockReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        reservations.reserveOnce(event.eventId(), event.orderId());
    }
}
```

```java
// reporting/internal/ReportingOnOrderPlaced.java
package com.example.shop.reporting.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ReportingOnOrderPlaced {

    private final OrderReportProjection reports;

    ReportingOnOrderPlaced(OrderReportProjection reports) {
        this.reports = reports;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        reports.upsertForOrder(event.orderId());
    }
}
```

The `Service`/`Projection` types in the examples are **application-built components**, not Spring Modulith APIs. When one listener succeeds, the publication corresponding to that listener can be marked completed even while another listener's publication remains incomplete.

### 5.2. Do Not Hide Errors and Accidentally Record Completion

This is a dangerous anti-pattern:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        reservations.reserveOnce(event.eventId(), event.orderId());
    } catch (Exception ex) {
        logger.error("Reservation failed", ex);
        // Swallows error and returns as if processing succeeded.
    }
}
```

If the handler **returns normally**, the infrastructure may treat processing as successful and mark the publication completed even though no reservation occurred. Afterwards, the registry no longer holds an incomplete publication for automatic or configured recovery.

Handling depends on the nature of the failure:

- **Transient infrastructure errors** (database timeout, network, deadlock): let the error be signaled via the proper listener/transaction mechanism so the publication still requires reprocessing.
- **Intentional terminal business failures** (e.g., out of stock and workflow must move to `REJECTED`): persist the **business failure outcome** or publish a contract-compliant compensating event, then allow the listener to complete because processing the incoming event truly finished.
- **Unrecoverable errors** (incompatible payload): keep a trail/alert and an intervention procedure. Do not retry the exact same error infinitely without a resolution path.

**Distinguish publication completion from business success:** A listener validly recording `ReservationRejected` can complete **processing the input event**, even though the stock-reservation step did not succeed. Completion does not always mean `SUCCESS` for the entire order.

### 5.3. Do Not Return Before Work Requiring Confirmation Finishes

Another anti-pattern is a handler starting off-thread work and immediately returning:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    externalExecutor.submit(() ->
        reservations.reserveOnce(event.eventId(), event.orderId()));
    // Method already returned; actual work is still running.
}
```

The listener-tracking infrastructure may mark completion when the invocation returns normally, while the off-thread task has not run yet or will fail later. **Do not detach mandatory work from the success boundary observed by the registry.**

If long-running work or external calls are needed, design a **durable handoff** step (for instance, persisting a job/outbox entry to the database in the proper transaction), and consider that durable persistence the listener's completed work. Another worker processing the job/outbox needs its own status, retries, and idempotency.

## 6. Completion Status Per Target Listener

Suppose an event `E1` is emitted and the registry creates two corresponding publications. The two listeners may finish at different times:

```mermaid
sequenceDiagram
    participant O as Orders
    participant R as Publication Registry
    participant I as Inventory listener
    participant P as Reporting listener
    O->>R: OrderPlaced(E1) - register P1 and P2
    O-->>O: Source commit succeeded
    R-->>I: Deliver E1 to P1
    R-->>P: Deliver E1 to P2
    I-->>R: P1 processed successfully
    Note over R: P1 COMPLETED
    P--xR: P2 hit database error
    Note over R: P2 still INCOMPLETE
    R-->>P: Recover P2 per policy
    P-->>R: P2 processed successfully
    Note over R: P2 COMPLETED
```

The diagram uses **P1/P2** as illustrative names for independent publications; they are not mandatory framework statuses or IDs. Delivery and recovery commands can only occur when the registry, listener infrastructure, and recovery mechanism are configured.

Do not write business control logic like:

```text
if (registry says event E1 is completed) {
    assume inventory, reporting, billing and email all finished;
}
```

The registry manages **per-target publications** and processing status at each target. Whether the overall workflow is confirmed must rely on the **business state** of the workflow-owning module, such as `OrderStatus.PENDING` / `CONFIRMED` and the conditions actually approved.

### 6.1. Do Not Duplicate Events to Replay a Single Listener

If a publication to `reporting` is incomplete, recovery must target **the unfinished work**. Emitting a new `OrderPlaced` with a new `eventId` just to "retry" can create additional publications for listeners that already succeeded, increasing the risk of duplicate execution.

When replaying a stored publication, preserve the original event content and identity per the contract. For custom application events, `eventId` **stays the same when redelivering that same event**. A genuinely new business event about the same `orderId` must have a new ID and be consumed under different rules.

## 7. Failure Windows Around Completion

For a publication that exists after commit, there are at least four milestones:

1. `T1`: publisher transaction commits successfully.
2. `T2-start`: listener begins processing.
3. `T2-commit`: side effect is persisted in the consumer's transaction.
4. `completion`: registry records the publication as completed.

These milestones do not necessarily belong to **one** transaction. Consider typical cases:

| Failure Timing | Business State | Observable Publication State | Safe Handling |
| --- | --- | --- | --- |
| T1 rolls back before commit | Order not committed | Publication participating in T1 also rolls back | `AFTER_COMMIT` listener performs no business work |
| T1 commits, crash before listener starts | Order exists, consumer has not acted | Incomplete | Recover durable publication per configuration |
| Listener fails before T2 commits | T2 rolls back; no valid result yet | Incomplete | Retry, classify error, and monitor |
| T2 commits, crash before writing completion | Business result **already exists** | May still appear incomplete | Replay may repeat; consumer must be idempotent |
| Completion recorded, external system has not received | Registry may treat listener as completed | Completed | Needs separate outbox/ack/retry for external work |
| Completion recorded, another listener still failing | One consumer finished | One publication completed, another incomplete | Handle the specific incomplete target publication |

In particular, the case where **T2 has committed but completion has not been durably recorded** is why the registry must not be viewed as an end-to-end exactly-once mechanism. When reprocessing that publication, the handler must detect that the business side effect already exists and return success without repeating the mutation.

## 8. How Do Idempotency and Completion Complement Each Other?

**Completion tracking** answers "which publication has not yet been processed to the point of acknowledged completion?" **Idempotency** answers "if the listener is invoked again, will the side effect be applied twice?"

Both layers must work together:

| Layer | Responsibility | If Missing |
| --- | --- | --- |
| Durable registry | Never lose track of pending publications and support recovery | Work can be lost if the process stops after commit |
| Dedup by event + consumer | Detect reprocessing of the same business event in the same listener | Retries can re-run business logic |
| Business invariant by business ID | Ensure final state is not duplicated/corrupted by another event | New event ID with the same effect could duplicate outcomes |
| Consumer transaction | Persist processing marker and business update atomically within the DB | Crash between two writes causes missing or duplicate side effects |

Example **illustrative schema for the inventory module**, not a Spring Modulith schema:

```sql
-- PostgreSQL; table/column names defined by the application.
CREATE TABLE inventory_processed_event (
    consumer_name VARCHAR(80) NOT NULL,
    event_id UUID NOT NULL,
    order_id UUID NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE inventory_reservation (
    order_id UUID PRIMARY KEY,
    status VARCHAR(24) NOT NULL,
    reserved_at TIMESTAMP WITH TIME ZONE NOT NULL
);
```

The handler writes the dedup marker and reservation in the same transaction, with a unique constraint preventing races when multiple instances process concurrently:

```java
// inventory/internal/StockReservationService.java (sketch)
@Service
class StockReservationService {

    private final ProcessedEventStore events;
    private final ReservationStore reservations;

    StockReservationService(
            ProcessedEventStore events, ReservationStore reservations) {
        this.events = events;
        this.reservations = reservations;
    }

    @Transactional // REQUIRED: joins the transaction already opened by the module listener.
    public void reserveOnce(UUID eventId, UUID orderId) {
        if (!events.insertIfAbsent("inventory-order-placed", eventId, orderId)) {
            return;
        }

        // Must perform appropriate state checks and atomic updates.
        reservations.reserveForOrderIfAbsent(orderId);
    }
}
```

`ProcessedEventStore`, `ReservationStore`, and the methods in the example **are not built-in Spring Modulith APIs**; the project implements them itself. `insertIfAbsent` must be protected by a database unique key / atomic insert. `reserveForOrderIfAbsent` must obey business rules and never deduct stock twice.

If the reservation operation throws an exception causing the transaction to roll back, the processed-event marker written in the same transaction must also roll back. If the error is caught and code still commits the processed-event marker, the registry may mark the publication completed even though the side effect failed.

**Note:** When using `@ApplicationModuleListener`, the listener is designed to run in its own transaction; an inner service method annotated with `@Transactional` using `REQUIRED` propagation joins that transaction under normal configuration. Do not blindly add `REQUIRES_NEW` to every method, as that easily splits two operations that must be atomic into separate transactions.

## 9. Observing Completion Status from Persistence

The registry can use a publication store such as JDBC, JPA, or another storage mechanism supported by the **Spring Modulith version and configured dependencies**. The purpose is to have durable evidence of registered and unfinished work, independent of a single JVM's memory.

At a **model** level, a publication typically needs equivalent information to:

| Conceptual Field | Illustrative Value | What Is It Needed For? |
| --- | --- | --- |
| Publication identifier | `P1` | Distinguishes publications and aids investigation |
| Event content/type | `OrderPlaced(E1, O1)` | Provides data for reprocessing |
| Target identifier | `InventoryOnOrderPlaced` | Identifies the exact target listener |
| Publication date | `2026-01-01T10:00:00Z` | Measures publication age and latency |
| Completion date / completion state | Empty or populated | Identifies unfinished work |

**The table above is not official Spring Modulith column/schema names.** Column names, serializers, target storage, and completion rules vary by backend and version. Real implementations must rely on public APIs, migrations/schemas, and corresponding documentation; do not write production queries based on column names illustrated in this lesson.

### 9.1. Completed Records May Be Retained or Purged from the Table

Depending on configuration and completion policy, the system may keep publications with completion metadata, move them to a history store, or delete completed records. Consequently:

- **Publication still in store in incomplete state:** likely work needing inspection/reprocessing.
- **Publication with completion metadata:** the registry recorded target completion per its semantics.
- **Record no longer visible in the queried table:** **do not jump to the conclusion** that the event was never emitted, or that it definitely succeeded. The record may have been purged, stored elsewhere, or never created due to a transaction rollback or configuration issue.

In operational reports, separate **current incomplete publication count** from **completions over a time interval**, and clarify the historical retention policy. These are two different types of metrics.

### 9.2. Completion Timestamp Differs from Business Time

`OrderPlaced.occurredAt` is when the publisher recorded the order placement; `publishedAt` (if any) is the publication timestamp. The publication completion timestamp tells **when the registry recorded processing completion at the target listener**. With async/retries, these three timestamps can be far apart.

Example:

```text
10:00:00  orders creates OrderPlaced(E1)
10:00:01  orders transaction commits
10:00:02  inventory finishes processing, publication P1 completes
10:00:02  reporting hits database error, P2 remains incomplete
10:15:00  reporting reprocesses P2 successfully
10:15:01  publication P2 is recorded as completed
```

Never overwrite the original event's `occurredAt` with the retry timestamp. If latency must be measured, use consistently defined and stored timestamps, and do not assume two timestamps from different clocks are always strictly synchronized.

## 10. When Should Completion Not Be Marked?

In a registry-tracked listener, distinguish three kinds of outcomes:

| Processing Situation | Should Event Processing Be Considered Completed? | Reason |
| --- | --- | --- |
| Data updated successfully, transaction commits | Yes, per registry mechanism | Listener's responsibility is fulfilled |
| Transient connection error, update not committed | No | Must preserve ability to reprocess |
| Valid data but business-rejected, `REJECTED` saved per rules | Possibly yes | Listener processed the event and persisted a **valid business outcome**, even though it was not a positive outcome |
| Exception thrown after external side effect occurred | Cannot conclude end-to-end | Needs idempotency or compensation since next attempt may repeat side effect |
| Only submitted work to an in-memory executor and returned | Should not consider work truly completed | Task can be lost if JVM stops |
| Persisted a **durable** outbox job in a successful transaction | Can consider listener's **handoff** responsibility completed | Relaying the job externally has its own state and retries |

The final case is very important: "Listener completed" can be defined as **having handed off work to another durable mechanism**, not "every external email, broker, and report is finished." To be precise, document whether the listener's contract is "persist notification job" or "send notification to provider."

### 10.1. Completion Does Not Replace Business State

For example, an order has `OrderStatus.PENDING`, `CONFIRMED`, `REJECTED`. A publication `OrderPlaced → InventoryListener` is marked completed because the listener decided stock was insufficient and wrote `InventoryReservationRejected`. That does not automatically move the order to `CONFIRMED`.

The business workflow may require fanning in `InventoryReserved` + `PaymentAuthorized` or a process manager coordinating multi-step state. The registry does not inherently understand these conditions; it is not a saga orchestration engine.

### 10.2. Completion Does Not Automatically Confirm External Email or HTTP Handling

Consider a listener calling HTTP and timing out:

```text
InventoryListener -> ExternalProvider: request X
ExternalProvider: executed X
Network: response lost
InventoryListener: exception/timeout
Registry: publication may remain incomplete
Retry: X is called again
```

To prevent duplicate outcomes, the external API should support a stable `idempotencyKey`, or the system needs an outbox and a reconciliation/compensation process. **No local database transaction automatically rolls back an action already executed by an external service.**

If a listener is marked completed immediately after calling an async send API without checking transport confirmation mechanisms, that is only evidence that **the API was invoked**, not certainty that the message was processed by the broker or final consumer.

## 11. Recovering Incomplete Publications

An incomplete publication is a **candidate for investigation/recovery**, though it does not mean calling it again infinitely right away. The reprocessing mechanism depends on the Spring Modulith version, storage backend, and configured application policy.

An operational procedure should include:

1. **Detect** incomplete publications through the registry's capabilities and supported observability tools.
2. **Classify** the cause: transient (network, deadlock), configuration (missing listener bean), contract (unreadable old payload), or business (invalid data).
3. **Decide recovery:** automatic bounded scheduled retry, recovery after deploy, or controlled manual action once root cause is addressed.
4. **Redeliver the exact work:** use stored event and target information; do not emit a fake new business event to replay.
5. **Verify completion:** after retry, the corresponding publication records completion; business state and metrics are consistent as well.

```mermaid
flowchart TD
    A["Incomplete publication"] --> B{"Classify cause"}
    B -->|"Transient error"| C["Retry per policy"]
    B -->|"Data/schema error"| D["Fix compatibility / intervene"]
    B -->|"Business error"| E["Record outcome or compensate"]
    C --> F{"Consumer completed?"}
    D --> F
    E --> F
    F -->|"Yes"| G["Registry records completion"]
    F -->|"No"| H["Monitor, alert, bound retries"]
    H --> B
```

This is a **conceptual operational flow**, not a default scheduler with all those branches built into Spring Modulith.

### 11.1. Do Not Assume Automatic Retries Are Enabled

The registry provides publication tracking; **how backlogged publications are replayed** must be configured per your actual version and infrastructure. Do not assume an application with the registry automatically gets exponential backoff, jitter, a dead-letter queue, or infinite retries.

When configuring, explicitly specify attempt limits, intervals, time bounds, error-skipping criteria, and intervention procedures. If you retry a poison event whose payload cannot deserialize, retrying it unchanged repeats the error without progress.

### 11.2. Caution When Deploying a New Version

The registry may hold **serialized events and target listener identification** while publications remain incomplete. Changing classes, packages, record structures, serializers, or listener identifiers while old publications remain can affect recovery.

Before deploying breaking contract changes, check:

- Are any publications still incomplete for this event type?
- Can old records be deserialized by the new code?
- Is the old target listener still recognized?
- Are parallel support, version adapters, or publication data migrations needed?
- Has the post-restart reprocessing scenario been tested against old data?

Do not simply wipe out incomplete publications to "clean up state" during upgrades. Doing so can erase the trail of unprocessed business work.

## 12. Testing Completion Status and Failure Windows

A test that merely calls `listener.on(event)` directly and asserts saved data **does not verify** the Event Publication Registry's registration/completion mechanism. Tests must be placed at the corresponding boundaries:

| Testing Level | What Must Be Proven |
| --- | --- |
| Handler unit test | Consumer uses `eventId`/`orderId` properly, does not swallow transient errors, causes no duplicate side effects |
| Transaction test | Publisher rollback prevents `AFTER_COMMIT` listener execution; failing consumer transaction rolls back |
| Registry integration test | Publications for each listener are registered, complete independently, or remain unfinished based on outcome |
| Recovery test | Unfinished publications survive restart and are reprocessed per the configured mechanism |
| Concurrency test | Two concurrent runs of the same event do not create two reservations or two processed-event markers |
| Migration test | Old publications can still be read/recovered after version upgrades, or corresponding migrations exist |
| Failure-injection test | Crashes at commit/completion boundaries do not cause lost business work or invalid side effects |

### 12.1. Mandatory Scenario: Two Listeners, One Fails

With `OrderPlaced(E1, O1)`, register two listeners whose outcomes can be controlled in tests:

```text
Preconditions:
  - Spring Modulith event publication persistence is configured.
  - Inventory listener processes successfully.
  - Reporting listener is configured to simulate failure.
  - Publisher emits OrderPlaced(E1, O1) in a transaction and genuinely commits.

Verification:
  - Publication targeting Inventory reaches completed status
    or is no longer in the incomplete publications set.
  - Publication targeting Reporting remains incomplete.
  - Inventory has exactly one reservation for O1.

Recovery:
  - Remove simulated failure on Reporting.
  - Trigger recovery of incomplete publications per version API/config.
  - Verify Reporting succeeds and its publication completes.
  - Inventory does not create a second reservation.
```

Do not strictly assert "a `COMPLETED` row exists" because the backend or completion policy may delete/archive completed rows. **Define assertions according to the contract of the running storage**, especially whether the publication remains in the **incomplete** set.

### 12.2. A Real Commit Is Required on the Publisher

A listener with `@TransactionalEventListener(AFTER_COMMIT)` typically does not fire if the test automatically rolls back its transaction on completion. You can control commit with `TransactionTemplate`:

```java
// Integration test excerpt, assuming transactionManager and publisher exist.
var transaction = new TransactionTemplate(transactionManager);

UUID eventId = UUID.randomUUID();
UUID orderId = UUID.randomUUID();

transaction.executeWithoutResult(status ->
    publisher.publishEvent(new OrderPlaced(
        eventId, orderId,
        Instant.parse("2026-01-01T10:00:00Z")
    ))
);

// For async listeners, wait conditionally until the expected
// publication status/consumer result is observed.
// Do not use fixed Thread.sleep instead of condition assertions.
```

This is a **test excerpt**, not a standalone test class: an actual test needs a Spring context, proper imports, and the registry query/observation mechanism of the version in use. Emitting an event in a transaction and **genuinely committing** is a prerequisite to testing post-commit listeners with true semantics.

### 12.3. Simulating a Crash After Consumer Commit, Before Completion

This is the most critical case for reliability:

```text
1. Publisher T1 commits OrderPlaced(E1).
2. Inventory T2 saves reservation for O1 and COMMITS.
3. Simulate application stopping before registry records completion for P1.
4. Restart and find incomplete publication P1.
5. Replay per configured recovery mechanism.
6. Consumer sees E1/O1 already has an outcome and does not reserve stock again.
7. Publication P1 is eventually recorded as completed.
```

In a test environment, if you cannot force a crash at step 3 precisely, you can simulate **delivering the same event again** after the business transaction already committed, then verify invariants. This is a necessary idempotency check, though it **does not replace** testing persistent registry recovery across restarts.

### 12.4. Do Not Infer Registry State from Callback Count

A listener might be invoked twice: failing first, succeeding second. Or it might be invoked once while completion fails to persist. Thus:

- Handler invocation count **is not** completed publication count.
- Committed business effects **do not necessarily** mean the publication completed.
- One completed publication **does not prove** other consumers finished too.
- Missing rows in the queried publication table **are not enough** to conclude, because retention/cleanup rules vary.

## 13. Observing and Alerting on Completion Status

The registry is useful when its state is monitored. Metrics should focus on **incomplete backlog**, **publication age**, **processing duration**, and **target listeners that fail frequently**.

| Metric or Log | Operational Meaning |
| --- | --- |
| Incomplete publications per listener/target | Which consumer has a backlog? |
| Age of oldest incomplete publication | Is any work stuck for too long? |
| Latency from publish/commit to completion | How long does an event take to finish processing? |
| Completed publications in time window | Work-drain throughput |
| Retry attempts and error reasons | Transient glitches or continuous poison events? |
| Duplicate events skipped by consumer | Is replay happening and is idempotency working? |
| `eventId`, `orderId`, target listener | Correlate each publication with business state |
| Overdue `PENDING` order status | Is a business workflow stuck even though publications completed? |

For example, a backlog in `ReportingOnOrderPlaced` might tolerate a few minutes' delay, whereas `InventoryOnOrderPlaced` exceeding its threshold stalls the order. Alert thresholds must be driven by SLAs and business invariants; do not apply one fixed threshold to every listener.

One way to structure a dashboard:

```text
Event delivery / Publication Registry

inventory:
    incomplete publications: 3
    oldest incomplete: 2m 15s
    recent completion rate: 99.9%

reporting:
    incomplete publications: 84
    oldest incomplete: 28m
    last error: database unavailable
```

**All numbers above are hypothetical data for illustration**, not built-in metrics with fixed names. Depending on your setup, you must build queries/metrics or use the observability tools supported by your Spring Modulith version.

When logging, record only necessary details such as event ID, business ID, target, timestamps, and sanitized errors. Do not put JPA entities, tokens, passwords, or payloads containing unnecessary personal information into logs or metrics.

## 14. Common Misconceptions About Completion Status

| Misconception | Accurate Understanding |
| --- | --- |
| "`publishEvent` succeeded means the publication completed." | Publish only registers/dispatches the event; listeners may not have processed it yet |
| "One event has one shared completion flag." | The registry tracks publications per eligible target listener |
| "Inventory completed means reporting also completed." | Each target has its own outcomes and failures |
| "Listener method returning means the email was definitely sent." | The method may swallow errors, fire-and-forget, or lack external confirmation |
| "Completion guarantees exactly-once." | A crash between business commit and completion can trigger retries; idempotency is needed |
| "No row in the table means the event never happened." | Retention/completion policies, rollbacks, or cleanup can affect visibility |
| "The registry manages order state automatically." | The registry tracks publications; it does not replace a business state machine |
| "Having the registry enables retries and DLQ automatically." | Depends on persistence, version, recovery configuration, and application policy |
| "Swallowing errors to avoid a backlog is fine." | It can erase the trail of failed business work |
| "Replay should generate a new eventId." | Replaying **the same event** must preserve original ID and data per contract |
| "Moving a listener to a new package does not affect old publications." | Stored target identifiers may require compatibility/migration |

## 15. Checklist and Practice Exercise

Before putting a registry-tracked listener into production:

1. **Define the listener's job clearly:** Should it commit a business effect, write an outbox entry, or just record a valid rejection state?
2. **Publish in the right source transaction:** Ensure a real transaction is open and commits; do not emit success signals for uncommitted business changes.
3. **Enable proper registry persistence:** Verify tracked publications are durably stored and participate in transactions as designed.
4. **Identify targets:** Distinguish publications per listener and avoid inter-module dependencies on internal implementations.
5. **Define success/failure:** Do not swallow transient errors or return early while mandatory work is still running.
6. **Keep consumer transactions atomic:** Dedup markers and business mutations should commit/roll back together within a controllable DB boundary.
7. **Design recovery:** Configure incomplete-publication detection, retries, backoff, and poison-event handling.
8. **Be careful with external systems:** If a listener sends to a broker/email/HTTP, use an outbox/idempotency key or appropriate compensation policy.
9. **Test realistically:** Commit, rollback, single-listener failure, crash before completion, replay, concurrency, and new code/schema deploys.
10. **Make it observable:** Measure backlog, publication age, errors per target, and compare against business state.

### Exercise

An order `O42` emits `OrderPlaced(E42)`. `InventoryListener` commits a reservation successfully; `ReportingListener` hits a database error. Then the application stops before the registry marks `InventoryListener`'s publication completed.

Answer the following:

1. How many logical publications must be tracked if both listeners are within registry scope? Which states **could** each publication be in after the crash?
2. After restart, why might `InventoryListener` receive `E42` again even though the reservation already exists?
3. What key helps `InventoryListener` avoid creating a duplicate reservation, and why must the dedup marker be written in the same business transaction?
4. If `ReportingListener` catches the exception and returns normally, how might the registry interpret the status? Is that design correct?
5. If a listener switches to writing a notification outbox record and completing, what conditions allow the publication to be considered completed while preserving the ability to send the external message later?
6. If a new version renames the event record and the listener's package, what must be checked before replaying old publications?

**Remember:** **The completion status of the Event Publication Registry is the processing status of a publication for one target listener**, not the success status of the whole system. A publication may be incomplete even though the consumer already committed data, or marked completed while another business workflow is still waiting. Combine a durable registry, post-commit processing, separate transactions, stable event IDs, idempotency, a retry strategy, failure-window testing, and backlog observability to deliver events between Spring Modulith modules reliably.
