# Points Where Events Can Be Lost in the Spring Modulith Publication Lifecycle

## 1. The problem: business operation succeeded, yet side effects never happened

In a **SPRING_MODULITH_APPLICATION_EVENTS** application, the `orders` module may emit `OrderPlaced` so `notifications` sends an email, `inventory` updates a read model, or `reporting` records revenue. Application events decouple the publisher from each listener's implementation, yet **module decoupling does not equal guaranteed event delivery**.

A hard-to-detect bug occurs when **the order committed successfully in the database, yet a listener never processed the event**. Over HTTP, the customer saw "Order placed successfully"; in operations, the email or report is missing data. This must be analyzed across the **event publication lifecycle**, especially when using after-commit listeners, asynchronous execution, the Event Publication Registry, and retries.

First, distinguish four phenomena:

| Phenomenon | Interpretation | Is this truly a lost event? |
| --- | --- | --- |
| **No valid event** | Order-creation transaction rolled back so the business action never happened | No. Skipping the event is the right behavior |
| **Lost event** | Business action committed, yet no record or recovery path exists for consumers to receive an expected event | Yes, if unrecoverable |
| **Backlogged event** | Publication persisted, yet listener has not succeeded and awaits retry | Not yet. Recoverable with proper policy and infrastructure |
| **Duplicate processing** | Listener already performed side effects, yet the event is redelivered | Not lost; causes a different bug without idempotency |

The goal is not merely "calling `publishEvent()` without throwing," but ensuring every **committed business fact** is processed by required consumers per agreed policies while detecting and recovering incomplete publications.

## 2. Observing the entire publication lifecycle

A typical lifecycle when the publisher uses a transaction and listeners run after commit:

```mermaid
sequenceDiagram
    participant HTTP as Client
    participant O as orders service
    participant DB as Business DB
    participant P as Event Publisher
    participant REG as Publication Registry
    participant L as Listener
    HTTP->>O: Place order
    O->>DB: Begin transaction, save order
    O->>P: publishEvent(OrderPlaced)
    P->>REG: Register publication (if properly configured)
    O->>DB: COMMIT business changes and publication
    P-->>L: Dispatch after commit
    L->>L: Run secondary business logic
    L-->>REG: Mark completed on success
    O-->>HTTP: Order result
    Note over P,L: Callback timing and HTTP response can interleave
```

The diagram depicts **causal relationships**; do not assume all asynchronous listener callbacks run before the HTTP response returns. The Event Publication Registry participates only if the application integrated it, configured a publication storage backend, and uses supported listener types. Specific steps like retries, error handling, or broker dispatch depend on the actual stack.

Let's label milestones to pinpoint risk windows:

| Milestone | Activity | What prevents loss? |
| --- | --- | --- |
| T0 | Business request begins | Define when a business fact becomes eligible for publication |
| T1 | Data changes inside transaction | Reliable business transaction |
| T2 | Call `publishEvent` | Do not miss event emission on any code branch |
| T3 | Register publication, if present | Accurate persistence store and transaction participation |
| T4 | Database commit | Business state and recoverable traces stay consistent |
| T5 | Dispatch after-commit listeners | Active listener and executor; recovery path exists |
| T6 | Listener runs secondary logic | Exception handling, retries, idempotency |
| T7 | Record listener completion | Never mark success before side effect succeeds |
| T8 | Observe/trace | Detect overdue or stuck publications |

Not every system shares the exact same eight milestones. With a synchronous `@EventListener`, a listener can execute right at T2 before the transaction finishes. With integration events, steps after T5 include serialization, broker send, acknowledgment, and external consumers.

## 3. Loss point #1: forgetting or bypassing the emission step

Suppose a service has two order-creation branches. The main branch emits `OrderPlaced`, while an import-job branch creating orders skips emitting it. Both commit orders, yet consumers see only part of reality.

```java
@Transactional
public UUID placeOrder(PlaceOrderCommand command) {
    Order order = repository.create(command);
    // If another order-creation path bypasses this method,
    // it may write to DB without emitting OrderPlaced.
    events.publishEvent(new OrderPlaced(UUID.randomUUID(), order.id()));
    return order.id();
}
```

This is a **business-level loss**: the publisher never created the required event. Neither the registry, broker, nor retries can deduce an event that was never emitted.

Common causes:

- Data updates occur across multiple entry points, yet only one emits the event.
- Direct database writes or batch jobs bypass the application service responsible for emitting events.
- An `if` condition filters events by stale state or misses a case.
- An exception is caught and ignored before calling the publisher while the transaction still commits.
- A bulk SQL update runs without passing through domain-event emission logic.

**Mitigation:** establish a single owner for business state transitions and event emission rules; test all entry points against the same contract. In systems with multiple write paths that cannot be unified immediately, use reconciliation checks comparing source data against projections/event logs with clear reconciliation criteria.

## 4. Loss point #2: committing first and publishing afterward

This is the **most dangerous gap** in naive implementations:

```java
// Flawed reliability example when business rules forbid losing events.
public UUID createOrder(PlaceOrderCommand command) {
    UUID orderId = transactionalOrderWriter.saveAndCommit(command);
    events.publishEvent(new OrderPlaced(UUID.randomUUID(), orderId));
    return orderId;
}
```

Suppose `saveAndCommit(...)` finishes its own transaction. If the application crashes **after commit yet before `publishEvent`**, the order exists in the database with no publication left to reprocess. The event is permanently lost unless an external reconstruction/reconciliation mechanism exists.

```mermaid
sequenceDiagram
    participant O as Service
    participant DB as Database
    participant P as Publisher
    O->>DB: Save order
    DB-->>O: COMMIT succeeds
    Note over O,P: Application crashes here
    O--xP: Never publishes OrderPlaced
    Note over DB,P: Order exists in DB, consumer receives no event
```

**Moving `publishEvent(...)` inside the publisher's transaction** is necessary to bind emission to business state, yet **still insufficient** without durable publication persistence. After commit, the process can still die before after-commit listeners execute.

If outbound delivery to external systems must be guaranteed, one architectural pattern writes a **transactional outbox** in the same transaction as business data, then uses a relay to send messages. When using Spring Modulith's Event Publication Registry, verify that publication registration genuinely persists within the business transaction per the chosen backend.

## 5. Loss point #3: publishing inside a transaction without durable tracking

A common pattern:

```java
@Service
class OrderService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderService(OrderRepository orders, ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public UUID place(PlaceOrderCommand command) {
        var order = orders.create(command);
        events.publishEvent(new OrderPlaced(UUID.randomUUID(), order.id()));
        return order.id();
    }
}
```

`OrderRepository` and `PlaceOrderCommand` are illustrative types in the `orders` module. The key point is that the publisher emits the event **while the transaction is open**.

If the consumer is:

```java
@Component
class OrderNotificationListener {
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        notifications.send(event.orderId());
    }
}
```

Spring invokes that listener only when the transaction commits successfully, per `AFTER_COMMIT` semantics. However, **the after-commit annotation itself does not persist the event to the database**. If the process stops right after T4 without a durable publication record, the in-memory callback has no source to reprocess after restart.

Distinguish three options:

| Event reception style | Advantage | Gap |
| --- | --- | --- |
| Default `@EventListener` | Simple to use; typically runs synchronously in caller | Runs before commit; non-DB side effects cannot roll back |
| `@TransactionalEventListener(AFTER_COMMIT)` | Runs only when publisher commits | Without a durable registry, after-commit callbacks can still vanish on crash |
| Transactional listener **paired with configured Event Publication Registry** | Tracks incomplete publications for recovery | Requires durable backend, transaction binding, retry strategy, observability, and idempotency |

With `@TransactionalEventListener`, if an event is published **outside a transaction**, the listener is skipped by default (unless `fallbackExecution = true`). If a publisher expects the listener to run yet has no active transaction, missing the event is a design bug to detect—not an outage solvable by retries.

## 6. How does the Event Publication Registry close loss gaps?

Spring Modulith provides the **Event Publication Registry** to record publications for matching transactional listeners and identify which publications have not finished processing. Once a suitable storage implementation is added and publication records participate in **the same business transaction**, business data and event traces commit or roll back together.

```mermaid
flowchart TD
    A["Publisher opens transaction"] --> B["Persist business state"]
    B --> C["publishEvent"]
    C --> D["Registry writes publications for matching listeners"]
    D --> E{"COMMIT succeeds?"}
    E -->|"No"| F["Roll back both changes and publications"]
    E -->|"Yes"| G["Incomplete publications persisted"]
    G --> H{"Listener succeeds?"}
    H -->|"Yes"| I["Mark publication completed"]
    H -->|"No/crash"| J["Remains incomplete; needs recovery"]
    J --> K["Retry/resubmit per configured mechanism"]
    K --> H
```

The states in the diagram are a **conceptual model**, not claiming exact enum or table names across all Spring Modulith versions. APIs, table names, storage formats, resubmission methods, and recovery triggers depend on the configured version and libraries.

To rely on the registry to close the T4–T5 gap, verify:

1. **A matching storage module exists** and the database actually stores publications. Adding `@ApplicationModuleListener` alone does not prove durable persistence is active.
2. **Publications are written inside the business transaction** on your current backend and configuration. Accidentally splitting across uncoordinated datasources or transactions can commit business state without saving publications.
3. **Listeners belong to supported types.** A plain `@EventListener` is not automatically tracked by the registry like a transactional listener.
4. **A recovery mechanism is enabled:** such as scheduled resubmission, startup recovery, or version-appropriate operational triggers. Never assume failing listeners retry forever automatically.
5. **Backlog detection exists** via incomplete publication counts, oldest event age, error rates, and retry counts.
6. **Payloads remain deserializable** under the upgraded application's serializer and mappings.

The registry tracks **publication delivery to listeners**; it is not an event-sourcing store retaining full immutable history for arbitrary replay to future listeners. If no matching listener was registered at publish time, do not expect the registry to retroactively generate publications for a listener added later.

## 7. Loss point #4: listener unregistered or never triggered

An event can be published while no listener actually receives it:

- Listener bean is not scanned by Spring due to package/bean configuration.
- Method signature or event type does not match the published type.
- `@TransactionalEventListener` is skipped because the publisher lacked a transaction.
- Listener `condition` filter unexpectedly excludes the event.
- Listener is excluded from the deployment/module or gated by a feature flag.
- Event contract changed package/class, yet the consumer was not updated.

In these cases, **publication may create no pending retry record at all for the missing listener**. The registry does not replace wiring tests, module boundary verification, or publisher–consumer contract checks.

Maintain integration tests for the real flow: create an order, commit, and verify the listener is invoked with the matching event. If a listener is deployed **after** events already occurred, you need a separate backfill process; the event registry is not an automatic full-history replay tool.

## 8. Loss point #5: listener fails while the system thinks it succeeded

Suppose a listener calls an email service. The code below risks creating **false success**:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        emailGateway.send(event.orderId());
    } catch (Exception ex) {
        log.warn("Could not send confirmation", ex);
        // Swallows error and exits normally.
    }
}
```

If tracking treats **returning normally** as completion, the publication can be marked handled even though no email was sent. The event disappears from recovery queues; **the side effect is lost in business terms**.

When work is incomplete and retries are desired, let failures surface in a way listeners and the registry recognize:

```java
@Component
class ConfirmationListener {
    private final EmailGateway emailGateway;

    ConfirmationListener(EmailGateway emailGateway) {
        this.emailGateway = emailGateway;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // If sending fails, throw so the publication is not marked succeeded.
        emailGateway.sendIdempotently(event.eventId(), event.orderId());
    }
}
```

`EmailGateway` and `sendIdempotently(...)` are illustrative abstractions, not built-in framework APIs. Error classification must also be designed: transient errors can retry with backoff, whereas invalid data errors need explicit error states, alerts, and business handling. **Never hot-retry infinitely**, saturating threads and executors.

Another subtle bug is catching exceptions inside business code and returning a default "OK" value. Because the listener sees no failure, publication metrics report false success. Test failure paths, not just happy paths.

## 9. Not lost, yet prone to duplication: side effect finishes before completion marking

Consider this sequence:

1. `OrderPlaced(eventId=e1)` is persisted in the registry.
2. Listener sends the email successfully.
3. JVM crashes **before the publication is marked completed**.
4. Upon application recovery, publication `e1` is redelivered.
5. Listener may send the email a second time.

```mermaid
sequenceDiagram
    participant R as Publication Registry
    participant L as Email Listener
    participant G as Email Gateway
    R->>L: Deliver OrderPlaced(e1)
    L->>G: send(e1)
    G-->>L: Accepted for delivery
    Note over L,R: Crash before marking completed
    R-->>L: Redeliver OrderPlaced(e1)
    L->>G: May call send(e1) again
```

This case shows why **recovering lost events and preventing duplicates must go hand in hand**. The registry keeps publications from being forgotten, yet cannot wrap both a database and an external email/HTTP API in a single atomic transaction.

Key principles:

- Keep `eventId` constant across every retry of **the same event**.
- For database operations, use a unique key on `(consumer, eventId)` or an appropriate business key, persisting the marker and business update within **the same consumer transaction**.
- For HTTP/payment/email, pass a receiver-supported idempotency key, or design a consumer outbox and reconcile when responses are ambiguous.
- Do not use `orderId` alone as a deduplication key if one order emits multiple distinct events with different meanings.
- If a consumer updates snapshots, enforce versions or read fresh state so replayed old events do not overwrite newer data.

In practice, the standard target is **at-least-once delivery paired with idempotent processing** when components are properly configured, rather than claiming "end-to-end exactly once" for all side effects.

## 10. Loss point #6: backlogged publications never recovered

A publication persisted in an incomplete state **is not lost yet**. However, if nobody monitors it and no resubmission mechanism exists, the business capability can remain missing indefinitely.

Common causes:

- Listener failed once, and nothing ever re-invoked it.
- Resubmission is not enabled, the scheduler stopped, or it only runs on another instance.
- Publication is "stuck" because stored event data fails deserialization.
- Messages retry repeatedly, yet the listener always fails on invalid data.
- Thread pools saturate or downstream services keep timing out, growing backlog.
- Renaming beans/listeners or changing event types leaves old publications unable to map to a target listener.
- Operators manually delete backlogged rows or a retention job purges records too early.

Here, **stuck** differs from **lost**; however, **deleting unresolved publications** turns a backlog into genuine loss.

An operational procedure should define:

| Signal | Operational question | Appropriate action |
| --- | --- | --- |
| Incomplete publication count rising | Is a listener or dependency failing? | Investigate root cause and per-consumer backlog |
| Oldest publication age rising | Which events are breaching processing SLAs? | Prioritize recovery and raise alerts |
| Retries repeatedly failing with same error | Transient outage or unprocessable data? | Apply backoff, attempt caps, fix schema/data |
| Deserialization errors after deploy | Are legacy payloads still compatible? | Apply suitable adapter/upcaster/migration |
| Expected listener shows no publication | Was listener registered and tracked at publish time? | Check config and contract; backfill if needed |

Never assume the registry provides every metric or standard query name out of the box across all versions. Build observability around your actual API/storage tables and protect sensitive data in logs.

## 11. Loss point #7: schemas or payloads rendering old publications unreadable

When persisting events for recovery, events do not live only in RAM; the system may need to **deserialize** payloads after an application upgrade.

Example:

```java
// Version A emitted and persisted the publication:
public record OrderPlaced(UUID eventId, UUID orderId) {}

// Version B renamed the package and fields:
public record PurchaseConfirmed(UUID eventId, UUID purchaseId) {}
```

If old records reference the previous type name or structure, Version B may no longer read that publication. As a result, the event exists in storage yet **cannot be reprocessed**.

Risky changes include renaming packages/classes, renaming fields, adding required constructor parameters, changing monetary types, changing timestamp formats, swapping serializers, or removing old listeners. **Schema versioning** works only with a matching compatibility or migration strategy.

When upgrading:

1. Check whether incomplete publications exist.
2. Test **reading records from the previous version** with the real serializer, classpath, and storage.
3. Keep compatibility adapters or run controlled migrations if needed.
4. Remove support for reading old events only once remaining old publications have been processed or migrated.

**Never delete undeserializable records just to zero out the backlog.** Doing so hides business data loss.

## 12. Loss point #8: externalization and brokers add more failure windows

When internal events must reach a CRM or shipping partner, the system must cross process boundaries over a transport. Spring Modulith provides **Event Externalization** mechanisms for supported stacks, yet **application events inside one JVM do not automatically travel to other instances or external systems**.

An integration pipeline can involve these steps:

```text
Order commits
  → Durable publication/outbox exists?
  → Adapter filters and maps integration payload
  → Serialize into message
  → Send to broker
  → Broker accepts and durably persists?
  → Consumer receives, processes, commits data
  → Consumer ACK/offset commit succeeds?
```

Each arrow introduces a distinct failure window:

| Failure window | What can happen | Prevention |
| --- | --- | --- |
| DB commit → creating external message | App crashes before sending | Durable outbox/registry written in matching transaction |
| Integration event serialization | Invalid schema, bad fields | Validation and payload compatibility tests |
| Broker send | Timeout, network drop, broker rejection | Retries with backoff and explicit send status |
| Broker accepted, publisher missed ACK | Uncertain whether broker got it; resend may duplicate | Stable event/message ID and idempotent consumer |
| Broker → consumer | Consumer offline, short retention, misconfigured topic/queue | Check routing, retention, consumer groups, ACLs |
| Consumer processed → ACK | Crash before ACK triggers redelivery | Consumer persists data and processing state safely |
| Infrastructure purges failed messages | Dead-letter/retention purges too early | Retention policy, alerts, replay/reconciliation capability |

With a **transactional outbox**, the application records outbound intent inside the **same database transaction** as business changes, and a relay forwards messages to the broker. This closes the commit-before-send gap, though the relay can still send duplicates if it crashes after the broker accepts and before marking the outbox row sent.

**Event Publication Registry and transactional outbox are not synonyms.** The registry tracks delivery to supported transactional listeners; an outbox is an architectural pattern recording external outbound intent inside the business transaction. Spring Modulith externalization configs can combine delivery and persistence mechanics depending on module/transport; verify specifics before promising guarantees.

## 13. Patterns to reduce event loss based on requirements

Not every application needs the same level of guarantees. Classify the impact if a listener fails to run:

| Requirement tier | Example | Mechanisms to consider |
| --- | --- | --- |
| Best effort | Refreshing a self-healing cache | Simple events; missed updates tolerated and refreshed via TTL |
| Critical within same app | Updating reports, sending order alerts | Transactional listeners, durable registry, recovery, idempotency |
| Critical across systems | Sending messages to CRM or fulfillment system | Durable outbox/registry + broker/transport + consumer dedup |
| Immediate business invariant | Rejecting orders if stock cannot be reserved | Synchronous API/transaction or stateful workflow, not delayed events alone |

**Never label a flow "guaranteed delivery" merely because it uses `@ApplicationModuleListener`.** The annotation expresses after-commit, asynchronous, isolated-transaction execution; reliability still depends on publication storage, resubmission, payload compatibility, and consumer deduplication.

A clear design explicitly states:

- Which business fact emits the event and which module owns it.
- **Which transaction** publishes the event and when listeners receive work.
- Whether a publication registry/outbox exists and which durable backend backs it.
- What triggers retries, retry conditions, and caps for unrecoverable failures.
- Whether consumers handle duplicates, delays, and out-of-order delivery.
- What degree of **eventual consistency** is acceptable and how divergence is detected.

## 14. Testing points where events can be lost

A test that only asserts `publishEvent(...)` was called proves neither after-commit execution nor publication survival across restarts. Test meaningful **failure windows**:

| Test | Expected outcome |
| --- | --- |
| Order transaction rolls back after publish | Business data and publications in the same transaction do not commit; after-commit listeners do not run |
| Business commits, yet listener fails | Order remains; incomplete publication is detectable when registry is properly configured |
| Crash immediately after commit, before dispatch | Recoverable record exists after restart if publication storage is genuinely atomic |
| Crash after side effect, before marking completed | Recovery may redeliver; consumer does not duplicate side effects |
| Event emitted outside transaction | Transactional listeners behave as designed rather than silently losing work |
| Listener unconfigured or mismatched event type | Test detects missing wiring; clarifies backfill or registration fix |
| Same event retried multiple times | Business state stays accurate; backlog/errors reported while incomplete |
| New version deployed while old publications remain | Legacy payloads deserialize and process, or a migration path handles them |
| Broker accepted, yet ACK was lost | System tolerates resend; consumer is idempotent |
| Retention/cleanup | Incomplete publications are never purged before handling deadlines |

Use Spring Modulith integration tests paired with a real or production-equivalent database to verify transactions and the registry. For crash injection, control the fault point and verify recovery in **a fresh process**; re-invoking a listener inside the same test process cannot substitute for proving durability across restarts.

In test environments, you can simulate email gateway timeouts, broker disconnects, or legacy-version payloads needing deserialization. Never run crash tests or data deletion against production; practice in isolated environments with test data.

## 15. Observability and triage workflow when suspecting a lost event

When receiving a report like "order was created, yet no email arrived," investigate in sequence:

1. **Check originating business state:** did the order commit or roll back? Which order, request, and timestamp?
2. **Check emission contract:** did the write path call the publisher; were event type and `eventId` logged?
3. **Check registration:** did the listener exist and remain supported/registered when the event fired?
4. **Check publication storage:** does an incomplete record exist? Distinguish "never registered" from "already processed" using corroborating evidence.
5. **Check listener:** swallowed errors, timeouts, exceptions, backoff, executor saturation, or downstream outages?
6. **Check externalization if used:** was the message serialized/routed/sent and ACKed by the broker; did the consumer receive and ACK it?
7. **Check final business trace:** were email/CRM/projections updated, duplicated, or applied out of order?
8. **Controlled recovery:** verify idempotency, backfill/retry using version-appropriate tooling, and reconcile final state.

Operational signals to track include **incomplete publication counts**, max publication age, commit-to-completion latency, listener error rates, retry counts, per-consumer backlogs, and undeserializable record counts. Exact metrics and tables vary by system; avoid writing email addresses, access tokens, and unnecessary personal data into logs.

Reliability also hinges on **the ability to detect true loss**. Without sufficient records of business commits or publications, you cannot distinguish "processed and log-purged" from "never emitted." For critical workflows, design tracing and reconciliation around stable business IDs and event IDs.

## 16. Publication lifecycle audit checklist

1. **Emission points:** do all business write paths that must announce an event pass through proper emission logic?
2. **Transactions:** are events published inside the right transaction, with no commit-before-publish gap lacking persistence?
3. **After commit:** do consumers avoid external non-DB side effects prior to commit when business rules require commit first?
4. **Publication Registry:** is there durable storage, shared transaction participation, tracked listeners, and tested recovery?
5. **Listeners:** are exceptions preserved rather than swallowed into false completions?
6. **Idempotency:** does reprocessing the same `eventId` avoid duplicate emails or double-counted updates?
7. **Compatibility:** can legacy events still be read after package, payload, or serializer changes?
8. **Recoverability:** can incomplete publications be queried, retried/resubmitted, and resolved?
9. **External integration:** are durable handoffs, broker configs, ACKs, and duplicate handling aligned with SLAs?
10. **Observability:** do dashboards/alerts and reconciliation procedures exist by business ID and event ID?
11. **Testing:** are rollback, window-specific crashes, and restarts backed by integration test evidence?

**Key takeaway:** In Spring Modulith, events can be missed when **never emitted**, lost in the gap of **commit before publish**, dropped when **after-commit callbacks lack durable persistence**, masked as success when **listeners swallow errors**, or rendered unrecoverable by **retries, serializers, retention, and integration infrastructure**. The Event Publication Registry helps manage incomplete publications when configured properly, yet you still need clear event contracts, idempotent listeners, reprocessing mechanisms, crash testing, and end-to-end lifecycle observability.
