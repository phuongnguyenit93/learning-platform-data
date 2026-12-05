# Per-Listener Tracking with the Event Publication Registry in Spring Modulith

## 1. Why Must Tracking Go Down to Each Individual Listener?

An application event in Spring Modulith can be emitted **once** yet processed by **multiple listeners**. When `orders` confirms an order and emits `OrderConfirmed`, three different modules may react:

- `notifications` sends a confirmation notification.
- `reporting` builds sales-report data.
- `loyalty` awards reward points to the customer.

If `notifications` succeeds, `reporting` hits a database error, and `loyalty` is waiting in an executor, the question "is this event done?" **does not have a single yes/no answer for the whole system**. You need to know **which listener completed, which listener has not completed, and which listener needs reprocessing**.

That is the focus of **Per-Listener Tracking**, in the **Publication Registry** chapter of the `SPRING_MODULITH_APPLICATION_EVENTS` learning module. This module focuses on organizing communication between Spring Modulith application modules using application events to reduce coupling, protect boundaries, and improve reliable emission, listening, post-commit processing, retries, testing, and observability.

### 1.1. One Event, Three Independent Responsibilities

~~~mermaid
flowchart LR
    P[orders: OrderConfirmed E-100] --> R[(Event Publication Registry)]
    R --> N[Publication P-N: notifications]
    R --> B[Publication P-B: reporting]
    R --> L[Publication P-L: loyalty]
    N --> NC[Completed]
    B --> BF[Failed / incomplete]
    L --> LC[No completion evidence yet]
~~~

The diagram uses **conceptual** status labels. The actual registry may store timestamps, target identities, or statuses with different structures depending on the Spring Modulith version and persistence backend. Do not assume an enum `FAILED` or `IN_PROGRESS` exists matching every arrow.

**Key point:** an event is **an emitted business fact**; a publication is **the obligation to deliver that fact to a managed listener/target**. One event can relate to multiple publications.

### 1.2. When Is This Tracking Useful?

Per-listener tracking is especially critical when:

1. Listeners update data in different modules and have separate transactions.
2. Listeners run asynchronously or post-commit.
3. One listener fails while other listeners must keep working normally.
4. There is a need to resubmit just the failed publication without re-running every reaction.
5. The application restarts while some publications remain incomplete.
6. Operations needs to spot backlogs per module, listener, and task age.
7. An event is externalized to a broker while external consumers have their own processing states.

Not every internal event needs the registry. A synchronous `@EventListener` merely computing auxiliary data without recovery requirements might not need persisted publications. Choose durability according to **the impact of losing one execution**, not merely because the project uses Spring Modulith.

## 2. Distinguishing Event, Publication, Listener, and Target

To read registry metrics accurately, distinguish four concepts:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Event** | Object describing a business fact | `OrderConfirmed(eventId=E-100)` |
| **Listener** | Method/component receiving that event type | `ReportingOrderListener.on(...)` |
| **Target identifier** | Target identity used by the publication mechanism to link a publication to a listener | Identity matching the reporting listener per framework version |
| **Publication** | Record tracking one event intended for one specific target | P-B: E-100 → reporting listener |

One listener subscribed to multiple **different events** can have multiple publications. One event received by multiple listeners can also have multiple publications. Thus, relying only on `eventType` or `orderId` to assess completion is inaccurate.

### 2.1. Distinguishing the ID Types

~~~text
Order:
  orderId = O-17

Event:
  eventId = E-100
  orderId = O-17

Publications:
  P-N: event E-100 -> notifications target
  P-B: event E-100 -> reporting target
  P-L: event E-100 -> loyalty target
~~~

**`orderId`** identifies the aggregate; one order can emit many events and undergo many state transitions.

**`eventId`** is an identifier placed by the application in the event contract (if the design includes this field), useful for correlation and idempotency. Do not assume Spring Modulith uses this exact field as the registry's primary key.

**Publication ID** (if the backend stores records with their own ID) identifies one processing obligation. It is not synonymous with `eventId`, because event E-100 may be delivered to three different targets.

**Target identifier** links a publication record to its target listener. How the identifier is represented and resolved is a detail you must verify against your Spring Modulith API/version; never assume it always equals the Java class name.

### 2.2. Why Not Put a Single `processed` Flag on the Event?

Suppose you added `processed = true` to the event record after `notifications` finished. This creates false assumptions:

- `reporting` is still failing, yet the event is already marked "processed."
- Unfinished `loyalty` might also be skipped.
- Retrying one target independently becomes harder because you do not know precisely who needs processing.
- You cannot analyze downtime per module from one global flag.

The accurate view is **completion per publication**, and when an aggregate result is needed, compute it over **the set of expected targets**.

## 3. What Does the Publication Registry Record?

Spring Modulith provides the **Event Publication Registry** mechanism to track publications for transactional event listeners it manages when an appropriate storage backend is configured.

Logically, a publication can be inspected across:

- **Emitted event:** type and event data needed for processing.
- **Target:** which listener is responsible for receiving the event.
- **Registration/publication time:** when the work was registered.
- **Completion:** whether the target's work has been recorded as completed.
- **Other operational data:** depending on backend/version, there may be IDs, completion timestamps, or extra status metadata.

Do not assume the registry always stores retry counts, exception messages, or a durable "in-progress" state out of the box. Some metrics and error logs must be supplemented by the application or external observability tools.

### 3.1. Lifecycle Milestones Involving One Listener

~~~mermaid
sequenceDiagram
    participant Orders as orders
    participant TX as Business transaction
    participant Reg as Publication Registry
    participant Report as reporting listener
    participant DB as Reporting data

    Orders->>TX: Begin + confirm order
    Orders->>Reg: Register publication for reporting
    Orders->>TX: Commit
    alt Commit succeeds
        Reg-->>Report: Event dispatched after commit
        Report->>DB: Update projection
        alt Listener succeeds
            DB-->>Report: Appropriate commit/ack
            Report-->>Reg: Completion via framework mechanism
        else Listener fails or interrupted
            Note over Reg,Report: Publication lacks completed mark
        end
    else Rollback
        Note over TX,Reg: Publication from rolled-back TX does not commit if properly sharing TX
    end
~~~

This is a **semantic** diagram, not a guarantee of identical callback order and internal APIs across every version. Specifically, whether publications persist atomically with business data depends on the **backend and transaction manager** the project actually uses.

### 3.2. States That Must Be Interpreted Cautiously

| Observation | Safe Conclusion | What Must Not Be Inferred |
| --- | --- | --- |
| Publication present, not completed | Target has no completion proof per registry | That the listener never started running |
| Publication completed | Target's work recorded as successful per listener contract | That external systems definitely executed end-to-end |
| No incomplete publications seen | No incomplete backlog currently visible under that query | That the event was definitely registered and delivered cleanly |
| Publication disappeared from store | May be due to storage/cleanup policy | Automatically means processing succeeded |
| One target completed, another incomplete | Two responsibilities have different outcomes | Global event "fully completed" |

Different backends/versions retain completed publications differently; a query reading only "incomplete" cannot prove **how many publications were ever registered**.

## 4. Prerequisites for Per-Listener Tracking

You cannot observe work that was never registered. Before relying on the registry, verify these prerequisites:

1. The publisher emits events inside a business transaction with the right semantics.
2. Listeners are registered by Spring and belong to the **transactional event listener category managed by the registry**.
3. A persistent event publication backend is configured, such as JDBC/JPA/MongoDB if supported by your project's version.
4. The backend persists publications durably and participates in a compatible transaction if atomicity with business data is required.
5. Auto-configuration dependencies, transaction managers, and serialization have been verified in practice.
6. Policies exist for observability, querying incomplete publications, and resubmission when needed.

### 4.1. Which Listeners Are Typically Tracked?

`@ApplicationModuleListener` is a common choice in Spring Modulith. It combines post-commit, asynchronous, and separate-transaction listener semantics. Corresponding `@TransactionalEventListener` handlers can also fall within publication management scope depending on integration/version.

By contrast, an ordinary synchronous `@EventListener` **does not automatically become a durable publication** simply because the app includes Spring Modulith dependencies.

| Handler Style | Likely Needs Registry Tracking? | What to Check |
| --- | --- | --- |
| Synchronous `@EventListener` for light logic | Not a default registry target | Exceptions, latency, active transaction |
| `@TransactionalEventListener(AFTER_COMMIT)` | Can fall within management scope | Registry backend, transaction, completion |
| `@ApplicationModuleListener` | Typically the primary use case | Async executor, separate TX, retries, and idempotency |
| Externalization adapter | Can be tracked as a message-sending target | Broker send semantics, externalizer config |
| Consumer in an external microservice | Outside producer's internal registry | Consumer-side ACK/offsets and separate state |

If a listener executes in the application context yet the registry consistently returns zero records, **check wiring and support scope** before declaring a zero backlog means the system is healthy.

### 4.2. Source Transaction Matters Greatly

A common pattern:

~~~java
@Transactional
public void confirm(UUID orderId) {
    Order order = orders.findById(orderId).orElseThrow();
    order.requireCanConfirm();
    order.confirm();
    publisher.publishEvent(new OrderConfirmed(
        UUID.randomUUID(), orderId, clock.instant()
    ));
}
~~~

`Order`, `orders`, and `clock` are illustrative application components. When the method is invoked through a Spring transaction proxy, the source transaction can write both business changes and publications under a matching backend setup.

**Trap:** `@Transactional` may not apply if an internal method on the same bean is called via `this.confirm(...)` under default AOP proxying. If an event is emitted outside a transaction, transactional listeners may not run when `fallbackExecution` is off.

### 4.3. Do Not Enable Fallback to "Patch" a Missing Transaction

`@TransactionalEventListener` offers `fallbackExecution = true` to run when no transaction exists. However, doing so provides **no source commit to bind to**. If the system requires events to reflect only durably saved state, fix the entry point/transaction instead of recklessly enabling fallback.

## 5. Practical Example: Three Independently Tracked Targets

Suppose a modular monolith has these application modules:

~~~text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderConfirmed.java
│   └── internal
│       └── OrderManagement.java
├── notifications
│   └── internal
│       └── ConfirmationNotificationListener.java
├── reporting
│   └── internal
│       └── SalesProjectionListener.java
└── loyalty
    └── internal
        └── LoyaltyPointsListener.java
~~~

### 5.1. Event Contract Lives in the Owning Module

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

Allow other modules to depend on the contract via a named interface:

~~~java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

The event carries `eventId` to aid correlation and idempotency, though the registry **is not required** to use that field as its internal key. Receiving modules do not import entities or repositories from `orders.internal`.

### 5.2. Notifications Listener

~~~java
package com.example.shop.notifications.internal;

import com.example.shop.orders.events.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ConfirmationNotificationListener {
    private final ConfirmationSender sender;

    ConfirmationNotificationListener(ConfirmationSender sender) {
        this.sender = sender;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        sender.sendOnce(event.eventId(), event.orderId());
    }
}
~~~

`ConfirmationSender` is implemented by `notifications`; the `sendOnce(...)` method here expresses the **desired idempotent contract**, not a Spring-generated method. If the email provider lacks idempotency support, the module must design appropriate delivery/reconciliation state.

### 5.3. Reporting Listener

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
        projections.applyIdempotently(
            event.eventId(), event.orderId()
        );
    }
}
~~~

`SalesProjectionService` updates data owned by the reporting module; it must have transactions and idempotency fit for event reprocessing. `@ApplicationModuleListener` already provides listener transaction semantics in Spring Modulith; do not blindly add a nested new transaction without understanding the active configuration.

### 5.4. Loyalty Listener

~~~java
package com.example.shop.loyalty.internal;

import com.example.shop.orders.events.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class LoyaltyPointsListener {
    private final LoyaltyService loyalty;

    LoyaltyPointsListener(LoyaltyService loyalty) {
        this.loyalty = loyalty;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        loyalty.awardOnce(
            event.eventId(), event.orderId()
        );
    }
}
~~~

A single emission of `OrderConfirmed E-100` creates **three processing obligations** across three targets if all three listeners are registry-managed and registered at publish time.

### 5.5. What Happens When Reporting Fails?

~~~text
Event: OrderConfirmed E-100

notifications target
   -> listener sendOnce succeeds
   -> publication can be marked completed

reporting target
   -> database access fails
   -> listener throws exception
   -> publication incomplete; needs investigation/recovery

loyalty target
   -> awardOnce succeeds
   -> publication can be marked completed
~~~

A reporting failure **must not** force `orders` to roll back already-committed data, since post-commit listeners run in separate transactions. Yet if reporting is missing vital business data, the system must expose the incomplete status rather than silently accepting lost reports.

## 6. Reading Status per Listener: Three Operational Queries

In operations, you typically need to answer three groups of questions:

**By event:** For E-100, which targets hold processing obligations? Among them, which targets completed and which remain unfinished?

**By listener:** Over the past 30 minutes, how many uncompleted publications does `SalesProjectionListener` have? How old is the oldest publication? Is a backlog piling up?

**By module:** Is the `reporting` module falling behind `orders`, or are only a few events failing due to unusual data?

### 6.1. Expectation Comparison Table

| Event | Target | Expectation | Observed at Time T | Action |
| --- | --- | --- | --- | --- |
| E-100 | notifications | Send notification | Completed | Do not retry this target |
| E-100 | reporting | Update report | Not completed | Inspect DB error, check idempotency |
| E-100 | loyalty | Award points | Completed | Do not retry this target |
| E-101 | notifications | Send notification | Not completed | Check queue/worker/provider |
| E-101 | reporting | Update report | Completed | No further action needed |

The table is an **illustrative operational view**, not a claim that Spring Modulith ships a built-in dashboard or API returning these exact column names.

### 6.2. What Is Needed for Queries to Be Meaningful?

Identify:

1. Which records the registry backend is storing.
2. How to access incomplete publications and completion data using a **verified** API/schema for your version.
3. How target listeners are represented in queried data.
4. Whether completed publications are retained or purged under a retention policy.
5. How to distinguish **unprocessed** from **unregistered**.
6. Whether records carry enough data to link back to the business event (or need additional correlation).

Never build a production layer depending on table/column names guessed from another tutorial. JDBC, JPA, MongoDB, and different Spring Modulith releases can vary in structure, APIs, and retention policies.

### 6.3. An Application Observation Layer Is a Good Choice

To keep dashboards independent of infrastructure details, define an **application-owned interface**:

~~~java
package com.example.shop.operations;

import java.time.Instant;
import java.util.List;

public interface PublicationMonitoring {

    List<IncompletePublicationView> findIncompleteFor(
        String target, Instant createdBefore
    );

    record IncompletePublicationView(
        String publicationKey,
        String eventType,
        String target,
        Instant registeredAt
    ) {}
}
~~~

This is an **application-built illustrative API**, not an official Spring Modulith interface. A real adapter must map from publication data supported by the API/backend; `publicationKey` is a display/lookup key defined by the adapter, not an assertion that the registry uses strings.

Benefits of the adapter:

- Keeps dashboards/alerting decoupled from persistence details.
- Simplifies testing the "publication → target" mapping.
- Makes swapping registry backends controllable.
- Can filter out sensitive data before exposing to operations.
- Can standardize metric formats across deployment versions.

## 7. Completing One Listener Does Not Mean the Whole Event Completed

Suppose at time T:

~~~text
E-100:
  notifications: completed
  reporting: incomplete
  loyalty: completed
~~~

Accurate conclusion: **two of the three tracked targets completed; reporting has not completed**.

Do not say:

- "Event E-100 finished processing" if you mean **every module processed it**.
- "Loyalty will retry" because reporting failed; the two publications are independent.
- "No more monitoring needed" because the email was sent.
- "The order must roll back" merely because post-commit reporting failed.

### 7.1. Aggregating Status Only Makes Sense When You Know the Expected Targets

Suppose the service emits E-200 when only two listeners exist; the next day a third listener is deployed. The registry **does not automatically** create historical publications for the new listener.

Hence computing "100% of listeners processed" requires clarifying the listener set:

- Which listeners were registered when E-200 was emitted?
- Were any listeners intentionally unsubscribed in that release?
- Is a backfill needed for the newly added listener?

A dashboard that takes **today's listener list** and applies it to all historical events will either raise false alarms or miss genuine backfill needs.

### 7.2. Adding a New Listener Does Not Automatically Replay History

If `fraud-detection` is added later and needs to process 1 million historical orders, build a **formal backfill workflow**:

1. Define the source data scope and valid business states.
2. Decide whether to read from the source database, an event store, or a supported source of truth.
3. Build a replay pipeline with idempotency keys and load limits.
4. Separate backfill state from live-emitted publications if the two workflows have different semantics.
5. Check reconciliation and old event schema cases.

Never treat the registry as an **event-sourcing store** keeping full business history for every new consumer to replay from the beginning.

## 8. Marking Completed: Each Listener's Success Criteria

Normally, the framework can mark a publication completed when a managed listener **returns normally** under integration semantics. However, "listener succeeded" must correspond to **the responsibility the listener accepted**.

### 8.1. Returning Normally Before Actually Finishing

Anti-pattern:

~~~java
@ApplicationModuleListener
void on(OrderConfirmed event) {
    try {
        projections.applyIdempotently(
            event.eventId(), event.orderId()
        );
    } catch (RuntimeException error) {
        log.error("Reporting failed", error);
        // Swallowing error: framework may treat listener as successful.
    }
}
~~~

If reporting needs retries yet the method returns normally, the publication can suffer **false completion** even though no projection exists.

Proper approach when errors need recovery:

~~~java
@ApplicationModuleListener
void on(OrderConfirmed event) {
    try {
        projections.applyIdempotently(
            event.eventId(), event.orderId()
        );
    } catch (RuntimeException error) {
        log.error(
            "Failed reporting eventId={}",
            event.eventId(),
            error
        );
        throw error;
    }
}
~~~

If a permanent failure cannot be retried, establish an **error-handling policy with states, evidence, and ownership**, instead of catching exceptions just to make metrics look pretty.

### 8.2. Nested Async Can Also Cause False Completion

~~~java
@ApplicationModuleListener
void on(OrderConfirmed event) {
    CompletableFuture.runAsync(() ->
        notifications.sendOnce(
            event.eventId(), event.orderId()
        )
    );
    // Method already returned while background task has not finished.
}
~~~

If completion is decided when the listener method returns, the publication can complete **before the sending task actually finishes**. When work must be offloaded, write a job into a durable queue/store with its own lifecycle and treat only **the committed enqueue responsibility** as listener completion, or execute the task directly inside the listener run.

### 8.3. Completed Does Not Equal End-to-End Exactly-Once

A listener might:

1. Send an email successfully.
2. Crash before the registry records completion.
3. The registry sees the publication incomplete and resubmits it.
4. The listener resends the email if idempotency is missing.

The registry does not automatically guarantee **exactly-once side effects** across other databases or external systems. Publication tracking and duplicate handling must be designed **together**.

## 9. Tracking Errors Per Target Instead of Retrying the Whole Event

In example E-100:

~~~text
completed:   notifications, loyalty
incomplete:  reporting
~~~

The sensible recovery action is **putting reporting's publication back into a reprocessable state** per application version policy and API, rather than emitting an entirely new `OrderConfirmed`.

### 9.1. Why Not Arbitrarily Emit a New Event?

If you emit a new `OrderConfirmed E-101` just so reporting processes it:

- Notifications may send another email.
- Loyalty may award points a second time.
- The registry may register fresh publications for all three targets.
- The new `eventId` prevents some deduplication mechanisms from recognizing the old work.

**Resubmitting a publication** means attempting to reprocess the unfinished obligation of an **existing** event. **Emitting a new business event** is only valid when a new business fact occurs.

### 9.2. Checks Before Resubmitting

- Does the target still exist and subscribe to the same event type?
- Was the listener renamed or moved to another package since initial emission?
- Can the old payload still deserialize?
- Has the root cause of the failure been resolved?
- Did the listener already write partial/full side effects before failing?
- Are idempotency keys or safe rebuild mechanisms in place?
- Does the number of publications to reprocess exceed backend capacity?
- Are backoff, batching, rate limits, or concurrency controls needed?

Never invoke "resubmit all" while the target database is down or a contract bug remains unfixed; that only generates extra load and logs.

### 9.3. Retries and Retry Policies Are Not One Single Feature

An event can be retried at multiple layers:

| Layer | Example | What Must Be Controlled |
| --- | --- | --- |
| Retrying calls inside a listener | HTTP retry, JDBC retry | Timeouts, backoff, duplicate side effects |
| Publication resubmission | Registry redelivers event to incomplete target | Target identity, attempt cap, idempotency |
| Broker / external consumer retry | Kafka consumer reprocess, DLQ | Offsets, partitions, ordering |
| Business workflow retry | Process manager retries a step | Workflow state, timeouts, compensation |

Never assume the registry automatically retries infinitely just because it stores publications. Check the API, trigger conditions, and recovery configuration of **your actual version**.

## 10. Listener Identity Can Change During Refactoring

This is a major issue in **per-listener** tracking. An incomplete publication must map back to the exact **target** on resubmission.

If version A has listener:

~~~java
package com.example.shop.reporting.internal;

@Component
class SalesProjectionListener {
    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        // ...
    }
}
~~~

And version B changes it to:

~~~java
package com.example.shop.analytics.internal;

@Component
class RevenueAnalysisListener {
    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        // ...
    }
}
~~~

Business-wise it may still be "update report," yet the framework may **recognize a different target** depending on how your version builds identifiers. An old publication pointing to the previous listener might not resubmit as intended after a rename/move.

### 10.1. What to Check Before Renaming a Listener?

1. Are there incomplete publications for the old listener?
2. Which elements does the registry use to identify a listener (bean, method, class, signature, target ID)?
3. Does your version's API provide an identifier mapping/migration mechanism?
4. Can the old payload still deserialize into the current type?
5. Can you deploy a transition phase to drain old backlog before deleting the old listener?
6. If the listener's meaning changed, should you create a new target instead of forcing the old target to run new logic?

**Do not assume** renaming a class always breaks recovery, nor assume it is always safe. This behavior must be **tested against your exact version and backend**.

### 10.2. Avoid Changing Both Target and Event Schema Without a Plan

A single release that moves `orders.events.OrderConfirmed` to a new package, alters the record payload, and renames the listener can introduce multiple reasons old publications fail to process. Split or stage changes:

- Preserve deserialization of old events during the transition window.
- Keep or migrate listener identity per actual support.
- Drain/reconcile pending publications before deleting legacy code.
- Keep integration tests containing publications created under the prior version.

The publication registry is not an automatic contract-migration tool during application refactoring.

## 11. Tracked Target Sets and Module Boundaries

A listener in `reporting` should receive events through the `orders::events` contract rather than accessing `orders`'s internal implementation.

~~~java
// reporting/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.example.shop.reporting;
~~~

In this example, the `OrderConfirmed` contract sits inside the `orders::events` named interface. Verify dependencies with:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {
    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules
            .of(ShopApplication.class)
            .verify();
    }
}
~~~

This test verifies **module structure**; it does not prove publications are written or listeners completed. To ensure the registry tracks each listener, you need **integration tests** with proper publication infrastructure.

### 11.1. One Target Must Not Write Another Target's Data

If `reporting` needs data from `orders`, it can use a meaningful event payload or an appropriate public API. Never bypass boundaries by importing `orders.internal.OrderRepository` as a shortcut. When each listener owns its own module's data, publications also reflect **an independent responsibility** and are easier to reconcile.

### 11.2. Two Listeners in the Same Module Are Still Two Obligations

Inside `reporting`, you may have:

- `SalesProjectionListener` building total sales.
- `DailyReportListener` aggregating daily dashboards.

If both are registry-managed, one event can produce **two publications** for the reporting module. Do not roll up "reporting completed" just because one listener ran. Module-level status is an **aggregation over targets**, not a default unit of completion.

## 12. Tracking Publications Over Time and Backlogs

A useful dashboard must observe **unfinished work** rather than only counting emitted events. Suggested metrics:

| Metric | Meaning | Alerting Hint |
| --- | --- | --- |
| Incomplete publications per target | Which listener is building a backlog? | Rising continuously across intervals |
| Age of oldest incomplete publication | How long has the oldest unfinished obligation waited? | Exceeds allowed business delay |
| Time from registration to completed | End-to-end duration of the listener task | Spiking p95/p99 |
| Listener errors by target and cause | Which backend is failing repeatedly? | Consecutive failures or single recurring cause |
| Resubmission count | Is there a recovery storm? | Sudden spike after deploy/restart |
| Skipped duplicates count | Is the listener redelivered old events often? | Abnormal jump; investigate |
| Expected vs. actual publications | Missing registration due to wiring? | Event emitted without expected target publications |

These metric names are **design suggestions**, not a guarantee that Spring Modulith exports these exact metrics and dashboards automatically. Build instrumentation or observation adapters per your version/backend capabilities and Micrometer/Actuator/OpenTelemetry stack.

### 12.1. Alerting by Business SLA

For `notifications`, confirmation notices may be required within a tight latency budget.

For `reporting`, a few minutes of update delay may be acceptable if rebuildable.

For `loyalty`, misawarded or lost points impact financial value, requiring stricter reconciliation and alerting.

Do not apply one identical backlog threshold to every listener. Define **responsibility-driven policies**:

- Which data is critical?
- Maximum tolerable latency?
- Can it be rebuilt from source?
- What is the impact of duplicate processing?
- Who owns investigation when thresholds breach?

### 12.2. Cardinality Warning

Never put `eventId`, `orderId`, or `publicationId` as **metric labels** for every record. That can create an explosion of time series.

Usually prefer:

- Metric labels: module, target type, event type, outcome, error category.
- Structured logs/traces: event ID, publication key, correlation ID for investigation.
- Registry queries: query by specific publication ID/target for details.

Never emit raw payloads containing personal data into metrics or logs by default.

## 13. Distinguishing Incomplete, Processing, and Failed When Observing

When seeing an uncompleted publication, several scenarios are possible:

1. Not yet dispatched because workers are busy.
2. Dispatched and actively running, not yet finished.
3. Listener threw an exception.
4. Process crashed mid-execution.
5. Listener succeeded in business logic yet registry failed to record completion.
6. Old event cannot deserialize.
7. Target identifier no longer matches a listener after deploy.

The registry does not necessarily expose a distinct status separating every single possibility. Combine:

- Incomplete data from the registry.
- Listener structured logs.
- Business outcomes in the receiving module's database.
- Attempt/resubmission counts tracked by the system if needed.
- Health of executors, databases, external providers, and serialization.

### 13.1. Practical Diagnostic Table

| Symptom | Likely Cause | What to Verify |
| --- | --- | --- |
| Incomplete rising uniformly across all targets | Shared backend/event executor issue | Transactions, executor, registry persistence |
| Only reporting incomplete | Reporting DB error or mapping bug | Reporting logs, schema, permissions |
| One very old publication | Unreadable event, renamed target, or permanent data error | Old payload, target ID, version |
| Incomplete disappeared yet target data missing | Listener swallowed exception or completed early | Return/async semantics, data commit |
| Many duplicate emails after retry | Side effect succeeded before completion | Idempotency keys and reconciliation |
| Zero publications from the start | Registry/handler unregistered or wrong query | Wiring, transactions, target discovery |

A dashboard showing only "0 incomplete" can mask a bug where **no publications are created at all**. Pair it with a controlled integration check emitting a managed probe event (in an appropriate environment) and observing the expected target count.

### 13.2. Log Correlation per Target

**Application-defined** structured log example:

~~~json
{
  "eventType": "OrderConfirmed",
  "eventId": "7b80a06e-c1d9-48e7-a403-86bb8a3d0c3d",
  "target": "reporting.SalesProjectionListener",
  "publicationStatus": "incomplete",
  "attempt": 2,
  "failureCategory": "database_unavailable",
  "elapsedMillis": 18000
}
~~~

Do not assume these field names, status values, or attempt counters are built-in Spring Modulith schemas. This is an example of **adding observability** during implementation.

## 14. Per-Listener Transactions, Concurrency, and Idempotency

Per-listener tracking reveals who needs reprocessing, yet cannot eliminate the fact that a listener may **execute multiple times**.

### 14.1. Crash Window Between Side Effect and Completed

~~~mermaid
sequenceDiagram
    participant Registry as Registry
    participant Report as ReportingListener
    participant DB as Reporting DB

    Registry-->>Report: Deliver E-100
    Report->>DB: BEGIN local transaction
    Report->>DB: Upsert projection + eventId
    Report->>DB: COMMIT
    Note over Report,Registry: Process dies before mark completed
    Registry->>Registry: E-100 -> reporting still incomplete
    Registry-->>Report: Resubmit E-100
    Report->>DB: Recognize eventId already processed
    DB-->>Report: Do not mutate data again
    Report-->>Registry: Return success
    Registry->>Registry: Completed for reporting publication
~~~

**This is why completion and idempotency are inseparable.** To resubmit safely, design duplicate handling from day one.

### 14.2. Deduplication via a Unique-Constrained Key

Example table in the `loyalty` module:

~~~sql
CREATE TABLE loyalty_processed_events (
    event_id VARCHAR(36) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
~~~

Pseudocode inside a local transaction:

~~~text
on OrderConfirmed(event):
    BEGIN loyalty transaction
        INSERT event.eventId into loyalty_processed_events (unique)
        if already exists:
            skip duplicate points update
        if newly inserted:
            award points for orderId exactly once
    COMMIT
    return success
~~~

Recording `eventId` and updating points must share the proper transaction so you never end up with a "processed" mark while points were not awarded. Checking `exists(eventId)` first and then adding points without unique constraints/locking can fail when two workers process concurrently.

If a listener handles **two independent purposes** inside one method, determine whether they commit atomically. If not, split responsibilities/transactions or maintain a detailed state machine so completion never hides an unfinished task.

### 14.3. The Registry Does Not Guarantee FIFO per Aggregate

Suppose `OrderConfirmed(E-100)` for order O-17 fails, and then `OrderCancelled(E-101)` is processed. When E-100 is resubmitted, reporting may receive **the older event after the newer event**.

If a consumer maintains latest state, use `aggregateVersion`, sequence numbers, compare-and-set, or a state machine to prevent state regression. Never assume timestamp or publication ID order guarantees strict processing order.

### 14.4. Multiple Instances Recovering Concurrently

When running multiple replicas, never spin up an independent scheduler loop on every node assuming each publication will only be claimed once. Actual claiming/resubmission/concurrency guarantees depend on your registry backend version, API, and configuration.

Idempotent design remains a necessary defense even when the framework/DB attempts to prevent concurrent execution.

## 15. Sending Events to a Broker: Per-Target Tracking Does Not Equal Downstream Tracking

An application may externalize `OrderConfirmed` over Kafka/AMQP for external services to receive. Here, the **externalization adapter** is one kind of producer-side target obligation.

~~~text
orders DB transaction COMMITTED
    |
    v
Spring Modulith publication for externalizer
    |
    v
Externalizer sends message to broker
    |
    +-- Producer-side publication completed
            |
            v
       Broker queue/topic
            |
            v
       External consumer processes
            |
            v
       Consumer ACK / offset / DB transaction
~~~

The externalizer's completed publication may only prove the adapter executed the send step **per transport/configuration semantics**, not that the external consumer created business data.

| Milestone | Where Tracked | Meaning |
| --- | --- | --- |
| Event registered for externalizer | Spring Modulith producer registry | Producer holds obligation to deliver event |
| Externalizer completed | Producer registry | Send stage finished per adapter contract |
| Broker accepted | Broker/producer client | Message acknowledged by broker per policy |
| Consumer offset committed | Broker/consumer-group infrastructure | Consumer message-reading progress |
| Consumer business committed | External database/service | Target business outcome durably saved |

Thus "per-listener tracking" must still **distinguish internal listeners from externalizers**; a Spring Modulith per-target view only reflects the scope controlled by the registry.

## 16. Testing the Registry per Listener

Publication registry tests must go beyond checking that a listener method was called. A valid test must create a **real committing source transaction**, run listeners in a Spring context, and read publication records back from the version-matched backend.

### 16.1. Core Test Matrix

| Scenario | What Must Be Proven |
| --- | --- |
| Event emitted in committing transaction | Publications appear for managed targets |
| Source transaction rolls back | No committed publications remain for rolled-back facts if backend shares transaction as designed |
| Both targets succeed | Both marked completed per backend semantics |
| Target A succeeds, B fails | A completed, B uncompleted |
| Target B recovered | Only unfinished work redelivered; A not needlessly rerun |
| B fails after writing database | Retry produces no duplicate data |
| Listener swallows exception | Test catches false completion or missing side effects |
| Listener C added after publish time | Historical publications do not magically appear for C |
| Listener renamed/moved | Old publications can be handled per migration plan |
| Serialized event schema changed | Old publications still deserialize or have migrations |
| Application restarts | Incomplete publications remain observable per backend |
| Multiple events sharing `orderId` | Each event/publication reconciled independently |

### 16.2. Do Not Rely on Default `@Transactional` Test Rollback

A Spring test annotated with `@Transactional` typically rolls back on completion. When that happens, `@TransactionalEventListener(AFTER_COMMIT)` or `@ApplicationModuleListener` **is not triggered** for events inside that test transaction.

You can use `TransactionTemplate`:

~~~java
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.transaction.support.TransactionTemplate;

class PublicationScenario {
    private final TransactionTemplate tx;
    private final ApplicationEventPublisher publisher;

    PublicationScenario(TransactionTemplate tx,
                        ApplicationEventPublisher publisher) {
        this.tx = tx;
        this.publisher = publisher;
    }

    void publishAndCommit(OrderConfirmed event) {
        tx.executeWithoutResult(status ->
            publisher.publishEvent(event)
        );
    }

    void publishAndRollback(OrderConfirmed event) {
        tx.executeWithoutResult(status -> {
            publisher.publishEvent(event);
            status.setRollbackOnly();
        });
    }
}
~~~

This is an **illustrative test helper**, not a Spring Modulith API. `TransactionTemplate` requires a configured transaction manager. For full business testing, rather than publishing bare events, invoke the real use case updating the order in the same transaction and verify source database state.

### 16.3. Testing One Failing Listener and One Succeeding Listener

Design two controllable test handlers:

~~~text
Test arrangement:
    Listener A: always succeeds, persists verifiable side effect
    Listener B: throws RuntimeException on first run
    Registry: real persistence backend

Act:
    commit event E

Assert:
    A committed its side effect
    B has no completed side effect yet
    Publication A completed (or equivalent evidence per retention)
    Publication B incomplete

Recover:
    B no longer throws
    resubmit B per version API/policy

Assert:
    B committed its side effect
    B completed
    A was not rerun unnecessarily
~~~

Never merely mock `ApplicationEventPublisher`, because mocking publish prevents Spring from executing real listener dispatch or the registry lifecycle.

### 16.4. A Per-Target Test Abstraction

You can build an application **test-facing adapter**:

~~~java
interface PublicationAssertionsPort {
    boolean hasRegisteredTarget(
        String eventCorrelationKey, String target
    );

    boolean hasIncompleteTarget(
        String eventCorrelationKey, String target
    );

    boolean hasEvidenceOfCompletion(
        String eventCorrelationKey, String target
    );
}
~~~

This **is not an official interface** of Spring Modulith. The real implementation must use project-verified public APIs/backends and ensure `eventCorrelationKey` maps to the inspected publication. If the backend does not retain completed records, `hasEvidenceOfCompletion` must be defined via evidence the system actually supports, rather than assuming "not incomplete = completed."

Tests should assert **by specific target**, not only by total publication count:

~~~java
// Pseudocode: publicationAssertions is an application test adapter.
await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
    assertThat(publicationAssertions.hasIncompleteTarget(
        "E-100", "reporting"
    )).isTrue();
    assertThat(reportingDatabase.hasProcessed("E-100")).isFalse();
});
~~~

This illustrates the idea, not a standalone runnable test. If `E-100` is a UUID in the event, the adapter must map it to the matching representation. For async listeners, polling must use a timeout; never rely on `Thread.sleep(500)` as an exact assertion condition.

### 16.5. Verifying Committed Data

A listener may be invoked successfully by the framework while its database-update transaction fails to commit as expected, especially when writing data inside `AFTER_COMMIT` without opening a new transaction.

When testing:

- Read the receiving module's database **after the listener transaction finishes**.
- Avoid asserting inside a long-lived test transaction holding a stale snapshot.
- With `@TransactionalEventListener(AFTER_COMMIT)` DB writes, check whether the writer bean uses `@Transactional(propagation = REQUIRES_NEW)`.
- With `@ApplicationModuleListener`, understand the annotation-provided transaction and verify real outcomes.
- Never treat Mockito `verify(repository).save(...)` as proof the database committed.

### 16.6. Testing That No Publication Is Created on Rollback

Test:

1. Create a valid order in the test database.
2. Open the source transaction and emit `OrderConfirmed`.
3. Mark rollback-only or throw an error so the transaction rolls back.
4. Confirm the order is not in `CONFIRMED` state.
5. Confirm post-commit listeners created no side effects.
6. Where registry and business logic share an appropriate transaction, confirm no **committed** publication remains for the rolled-back fact.

Never conclude the registry works solely from seeing zero incomplete entries: perhaps the event was never emitted or no listener was registered. Test commit and rollback paths side by side.

## 17. Practice Exercise: Investigating a Failed Publication

### 17.1. Context

The application has three modules receiving `OrderConfirmed`:

~~~text
orders
  -> notifications: ConfirmationNotificationListener
  -> reporting: SalesProjectionListener
  -> loyalty: LoyaltyPointsListener
~~~

For event E-501, the source DB committed. The dashboard reports:

| Target | Observed Status | Business Data |
| --- | --- | --- |
| notifications | Completed | Email accepted by provider |
| reporting | Incomplete, age 2 hours | Projection missing |
| loyalty | Completed | Reward points awarded |

After a deployment, `SalesProjectionListener` was renamed to `RevenueProjectionListener`. The operations team wants to emit a new `OrderConfirmed` to "re-trigger all listeners."

### 17.2. Learner Tasks

1. Explain why notifications/loyalty completing does not prove reporting completed.
2. Explain why you **must not emit a new event** just to fix reporting.
3. Inspect the target identifier bound to the old publication before and after the refactor.
4. Check whether E-501's payload can still deserialize.
5. Determine whether reporting executed partial side effects before failing.
6. Design an idempotency key for reporting.
7. Propose how to resubmit the exact publication using your project's API/version.
8. Design an alert when reporting remains incomplete past SLA.
9. Write an integration test proving the other targets are not unintentionally rerun.
10. Formulate a plan for handling historical events if a new target is added.

### 17.3. Recommended Remediation Flow

~~~mermaid
flowchart TD
    A[Detect incomplete for reporting] --> B[Identify old publication and target]
    B --> C{Target still decodes/routes accurately?}
    C -->|No| D[Migration plan or keep compatible handler]
    C -->|Yes| E[Check DB error and prior side effects]
    D --> E
    E --> F{Idempotency in place?}
    F -->|No| G[Add deduplication / reconciliation workflow]
    F -->|Yes| H[Resubmit publication to exact target]
    G --> H
    H --> I{Listener succeeds?}
    I -->|No| J[Keep alerting and investigate]
    I -->|Yes| K[Verify projection and completion]
~~~

This is a **directional** operational flow; exact migration/resubmission mechanisms depend on Spring Modulith version and backend. Never manually edit IDs or delete incomplete rows just to make a dashboard look clean.

### 17.4. Acceptance Criteria

- [ ] Event E-501 remains the original event being reprocessed.
- [ ] Notifications and loyalty perform no duplicate side effects.
- [ ] Reporting updates data accurately once despite retries.
- [ ] Reporting's publication transitions to completed per registry semantics.
- [ ] Listener target still resolves cleanly after refactor/migration.
- [ ] Logs capture event ID, target, failure cause, and recovery outcome.
- [ ] Incomplete-age alerts trigger at appropriate thresholds.
- [ ] No dependency introduced from reporting to `orders.internal`.

## 18. Operational and Design Checklist for Per-Listener Tracking

- [ ] Distinguished event ID, aggregate ID, publication ID, and listener target identifier.
- [ ] Able to identify **which targets** completed and which have not.
- [ ] Registry backend actually configured and tested with the proper transaction manager.
- [ ] Not treating plain synchronous `@EventListener` as a durable publication by default.
- [ ] Not treating "0 incomplete" as sufficient proof without knowing registered targets.
- [ ] Listeners do not swallow exceptions for retryable work.
- [ ] Listeners do not return before committed work completes or is durably enqueued.
- [ ] Transactions writing receiving-module data verified to commit.
- [ ] Side effects have idempotency or reconciliation policies on repeated runs.
- [ ] Recovery resubmits **exact publication/target**, without arbitrarily emitting new events.
- [ ] Retry limits, backoff, and permanent-error handling defined.
- [ ] Target identifier compatibility checked when renaming/moving listeners.
- [ ] Serializer/event schema checked when old publications remain.
- [ ] Separate backfill plan exists when adding listeners needing historical data.
- [ ] Backlog and incomplete-age metrics broken down per target, not just total event count.
- [ ] Correlation logs sufficient for debugging without dumping sensitive payloads arbitrarily.
- [ ] Externalizer completion distinguished from broker ACKs and external consumer completion.
- [ ] Integration tests cover commit, rollback, multiple targets, failures, resubmission, duplicates, and restarts.
- [ ] Module boundaries and data ownership verified for every listener.

## 19. Self-Check Questions

1. Why can emitting an event once create three publications?
2. What is the difference between an application's `eventId` and a publication's identifier?
3. What does "notification listener completed" tell you about the reporting listener?
4. Why can you not compute an "entire event completion rate" without knowing the expected target set?
5. Why is querying "no incomplete left" not enough proof that the registry works?
6. If a listener catches an exception and returns normally, how can completion go wrong?
7. Why can `CompletableFuture.runAsync(...)` inside a listener cause false completion?
8. Why should you resubmit an old publication instead of emitting a new event with a new `eventId`?
9. When a listener changes class/package, what risk exists for incomplete publications?
10. When adding a new listener, does the registry automatically guarantee replaying all historical events?
11. Does a per-target registry automatically preserve per-aggregate event ordering?
12. Why can a local database transaction and an email provider not easily promise end-to-end exactly-once?
13. How can a listener have already completed its side effect while still appearing incomplete in the registry?
14. Once an externalizer is completed, why might a Kafka consumer still not have processed the message?
15. Which tests reveal the difference between "listener unregistered" and "listener completed"?
16. When should a target name be a metric label and when should IDs live in structured logs?
17. What must be done if an incomplete publication lingers past SLA?
18. Why must the reporting module not use `orders`'s internal repository to handle events?

## 20. Reference Documentation and Conclusion

When implementing with an **actual Spring Modulith version**, consult the documentation and public APIs of your pinned dependency version:

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): publication registry, transactional listeners, and resubmission.
- [Spring Modulith — Application Module Testing](https://docs.spring.io/spring-modulith/reference/testing.html): module-scoped testing, published events, and module boundaries.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): when `@TransactionalEventListener` runs across transaction phases.
- [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html): source transactions, new transactions, and isolation between tasks.

Publication query method names, target identifiers, database schemas, retention mechanisms, and recovery configurations can vary across versions/backends. Before writing real resubmission commands, query adapters, or migrations, **verify the official API of your project's dependencies** and run integration tests rather than extrapolating from pseudocode.

**Remember:** The Event Publication Registry is valuable because it lets you observe **the individual processing responsibility of each listener/target**. One event may have succeeded in `notifications`, still need recovery in `reporting`, and require no rerun in `loyalty`. For reliable tracking, combine transaction-aligned publication registration, stable target identifiers or safe migrations, honest listener outcome reporting, idempotency on retries, per-target queries/metrics, and failure-window testing. **Never equate an emitted event, a registered publication, a single completed listener, and a globally consistent system.**
