# Choosing a Guarantee Level

Not every application event needs the same delivery guarantee. An event used to invalidate a cache can tolerate delayed processing or retries; an event tied to payments, inventory reservation, or auditing requires tighter control over durability, duplicates, and recoverability. Choosing an appropriate guarantee level helps avoid both extremes: building overly complex infrastructure for low-stakes events, or using best-effort mechanisms for business state changes that cannot be lost.

In Spring Modulith, you must evaluate the guarantee level across the entire path of the event: the source transaction, the Event Publication Registry, the executor/listener, the broker if externalized, the consumer, and the final side effects. One guaranteed step does not imply the entire end-to-end process shares the same guarantee.

## 1. What aspects make up a guarantee level?

When saying an event is delivered "reliably," you must specify what is guaranteed. At minimum, consider these dimensions:

| Aspect | Question to answer |
| --- | --- |
| Acceptance | At what point is the producer considered to have sent successfully? |
| Durability | Does the event survive restarts of the process, broker, or node? |
| Delivery cardinality | Can consumers receive zero, one, or multiple deliveries? |
| Processing | Does the system know the listener finished business work, or only that the message arrived? |
| Ordering | Is the event ordered globally, per partition, or per aggregate? |
| Recovery | When a listener/broker fails, who retries and from where? |
| Side effects | Can databases, external APIs, or other systems be affected twice? |
| Latency | Is synchronous, near-real-time, or batch-delayed processing acceptable? |

A delivery contract must describe both scope and limits. For example, "at-least-once" may hold for a broker delivering messages to a consumer, while not proving that databases and external APIs are affected only once.

## 2. Common delivery levels

### Best-effort

The producer emits the event without durable persistence or reliable retries. If the process stops, a listener fails, or the broker is unavailable, the event can be lost. This fits rebuildable data or events that do not affect core business state, such as certain telemetry or cache hints.

### At-most-once

The event is delivered no more than once within the chosen mechanism's scope. The system avoids retries or marks processing complete before executing side effects. In exchange, events can be lost if an error occurs between marking and processing. This level fits when duplicates are more harmful than omissions and data can be reconstructed.

### At-least-once

The system keeps retrying delivery until the consumer completes per defined criteria or transitions to a state requiring intervention. Events are unlikely to be lost, yet consumers may receive the same event multiple times. Therefore, idempotency and deduplication are mandatory design requirements.

### Effectively-once business effect

The system permits redelivery while ensuring the business side effect is applied only once in outcome. Usually achieved via stable event IDs, unique constraints/inboxes, transactions wrapping deduplication and data updates, or idempotency keys at target APIs.

### Exactly-once within a bounded scope

Some platforms support exactly-once semantics inside a specific technical boundary, such as Kafka transactions when reading from and writing back to Kafka. That does not automatically extend to external databases, emails, HTTP APIs, or payment systems. Explicitly state the boundary of any exactly-once promise.

| Level | Can lose events? | Can receive duplicates? | Typical requirements |
| --- | --- | --- | --- |
| Best-effort | Yes | Possible | No recovery required. |
| At-most-once | Yes | No within the chosen delivery mechanism | Loss tolerated; no retries. |
| At-least-once | No within committed retention/recovery bounds | Yes | Durable publication, retries, idempotent consumers. |
| Effectively-once | Duplicate deliveries possible | Yes | Deduplication and idempotent/transactional side effects. |
| Exactly-once | No within the guaranteed transaction scope | No within that scope | Transactional protocol and explicit boundaries. |

## 3. Do not confuse published with processed

Calling `ApplicationEventPublisher.publishEvent(...)` only indicates that the event was submitted to the in-process application event mechanism. It does not prove the listener ran, the listener's database committed, or an external broker received the event.

Milestones to distinguish:

1. **Publish requested:** code requested publishing the event.
2. **Source transaction committed:** business changes and corresponding publications committed.
3. **Listener started:** listener began execution.
4. **Listener completed:** listener finished successfully per framework semantics.
5. **External broker acknowledged:** broker confirmed receipt/persistence per producer and broker settings.
6. **Consumer processed:** consumer completed side effects and committed/acked progress via its mechanism.

Do not use a single `Event published` log to represent all of these milestones. Metric, log, and dashboard names must accurately reflect the state being measured.

## 4. Guarantee levels of internal application events

Spring application events can be processed synchronously or asynchronously depending on listeners and configuration. With synchronous listeners, the caller can receive exceptions immediately on the emitting thread; this creates tight coupling in execution timing and transactions. With asynchronous listeners, the caller does not wait for listeners to finish, and listener failures must be observed, persisted, and recovered via separate mechanisms.

`@TransactionalEventListener` binds a listener to a transaction phase, commonly `AFTER_COMMIT`. Without an active matching transaction, the listener is not invoked by default unless fallback execution is configured. This helps listeners react to committed changes, yet the annotation itself does not make every event durable.

`@ApplicationModuleListener` is Spring Modulith's convenience annotation for asynchronous, post-commit listeners running in their own transaction per framework semantics. It is the standard choice for cross-module reactions that should be isolated from the source transaction.

```java
@Component
class InventoryOnOrderPlaced {

    private final InventoryService inventory;

    InventoryOnOrderPlaced(InventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void reserve(OrderPlaced event) {
        inventory.reserveFor(event.orderId());
    }
}
```

Giving the listener its own transaction prevents processing errors from rolling back the already-committed source transaction. However, that does not automatically ensure the event survives a process crash if publication state lives only in memory or lacks an appropriate persistence adapter.

## 5. Role of the Event Publication Registry

The Event Publication Registry tracks publications to transactional listeners. For each tracked listener, the registry records the pending publication and its completion status. When a listener succeeds, the publication is marked complete per framework mechanics; when a listener fails, the publication can remain incomplete for investigation and resubmission.

To recover across restarts, configure a durable persistence implementation suitable for the application, such as relational/JDBC or another Spring Modulith-supported adapter. An in-memory registry alone does not provide durability across process restarts.

The registry provides the foundation for tracking and recovering publications, while the final guarantee still depends on:

- Whether the source transaction commits together with the publication record.
- Whether the registry repository stores data durably with proper backups.
- Whether listeners are dispatched and retried after restarts.
- Whether errors propagate so the framework detects them rather than being caught and swallowed.
- Whether consumers are idempotent when publications are redelivered.
- Whether operators monitor backlogs and handle overdue publications.

Do not treat the registry as a general-purpose event store or broker. The registry tracks event delivery to listeners; completed event history is retained long-term only if the application implements a separate archival strategy.

## 6. Source transactions and publication atomicity

A key requirement is preventing the database from recording a successful order while the required event vanishes before delivery. If the event is emitted within the source transaction and a persistent publication registry participates in that same transaction, business changes and publication state can commit atomically in the same database transaction.

```mermaid
flowchart TD
    A[Place order] --> B[Source database transaction]
    B --> C[Save order]
    B --> D[Register event publication]
    C --> E{Commit?}
    D --> E
    E -->|Rollback| F[No committed order or publication]
    E -->|Commit| G[Order and publication durable together]
    G --> H[Dispatch listener]
    H --> I[Listener transaction]
    I --> J[Mark publication complete]
```

This is the principle of transactional publication. Whether it is actually achieved depends on the transaction manager, registry adapter, and application configuration. If a publication is sent straight to a broker before the source transaction commits, the message can reach the broker while the database rolls back.

For external integrations, use an appropriate externalization/outbox mechanism and verify the adapter. Never assume a single event-publish call in code automatically creates an atomic transaction across database and broker.

## 7. Choose at-least-once when work must not be lost

At-least-once is usually the pragmatic choice for business events that must eventually be processed, such as updating projections, synchronizing state, or issuing idempotent downstream requests.

Implementing this level requires:

- Persisting publications/messages durably before confirming source completion.
- Marking completion only after the listener finishes required side effects.
- Leaving publications incomplete when listeners throw exceptions.
- Bounded retries with backoff.
- Recovery across restarts and procedures for poison events.
- Monitoring backlogs, publication age, and failure counts.
- Designing idempotent consumers to tolerate duplicates.

At-least-once is a conditional guarantee: data remains within retention, storage is intact within backup bounds, retry/recovery operates properly, and failures are not falsely marked successful. Document those conditions in the operational contract.

## 8. Why does at-least-once require idempotency?

Suppose a listener receives `OrderPlaced`, reserves stock, and commits its database. Immediately afterward, the process terminates before the publication is marked complete. When the system recovers, the registry may resubmit the publication. The listener receives the same event again.

If the listener creates a new reservation each time, stock gets reserved twice. The solution is using the event ID or a business key as an idempotency key and storing deduplication state in the same transaction as the side effect.

```sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Example processing flow:

```java
@Transactional
void handle(OrderPlaced event) {
    if (processedEvents.exists(CONSUMER_NAME, event.eventId())) {
        return;
    }

    inventory.reserveFor(event.orderId());
    processedEvents.insert(CONSUMER_NAME, event.eventId());
}
```

This snippet illustrates the idea only. In a real implementation, the check/insert operation must guard against race conditions via unique constraints and proper duplicate-key handling. Writing the inbox record and updating business data must belong to the same transaction so there is never a "processed" record without committed side effects.

## 9. Effectively-once with external systems

If a listener calls an HTTP API, the listener's database transaction cannot automatically roll back side effects that already happened at the external service. For example, a payment provider captured funds, yet the response timed out; the listener does not know whether the operation succeeded or failed.

Common safeguards include:

- Sending a stable idempotency key, typically derived from the event ID or payment operation ID.
- Persisting request state and provider responses for reconciliation.
- On timeouts with unknown outcomes, querying status by operation ID before retrying.
- Using inbox/outbox tables and reconciliation jobs to detect state drift.
- Designing compensation if allowed by business rules and an executed action must be undone.

Never generate a fresh idempotency key on every retry. If the provider supports idempotency, the same business operation must reuse the exact same key across attempts.

## 10. Exactly-once requires scoping

"Exactly-once" is often overclaimed. A broker may guarantee certain operations inside its internal transactions, yet cannot by itself guarantee that an email is sent only once or an external database updates only once unless those systems participate in the same transaction protocol.

For instance, Kafka transactions can deliver exactly-once semantics for a consume-transform-produce flow within Kafka when producer, consumer isolation, and offsets are configured properly. If that same handler also writes to PostgreSQL or calls a payment API, side effects outside Kafka still require idempotency, outbox/inbox, or another coordination protocol.

When someone asks for exactly-once, ask:

1. Exactly-once across which boundary: broker, database, listener, or the entire business flow?
2. Which systems participate in the same transaction?
3. What happens if the process crashes after the side effect but before acknowledgement?
4. Is there a durable idempotency key or deduplication mechanism?
5. Can inconsistent states be reconciled and repaired?

If you cannot point to the exact technical boundary, use a more accurate description such as "at-least-once delivery with idempotent processing."

## 11. Ordering is part of the guarantee

Delivery cardinality does not guarantee order. Two events for the same aggregate can run in parallel or reach consumers out of order without an appropriate ordering mechanism.

Common ordering levels:

| Level | Characteristics |
| --- | --- |
| No ordering guarantee | Consumers process in arrival and scheduling order. |
| Per partition/key | Broker preserves order within one partition; matching keys must route to the same partition. |
| Per aggregate version | Consumers inspect version/sequence and reject or defer stale events. |
| Global | Expensive and hard to scale; choose only when genuinely required by the business. |

In Kafka, order is guaranteed within a partition, not across an entire topic. If partition counts change or the partitioner changes, keys can hash differently. With asynchronous listeners inside one application, multiple threads can also alter completion order.

If order matters, include `aggregateId` and `aggregateVersion` in events, pick an appropriate partition key, and design consumers to detect gaps/duplicates. Do not assume timestamps suffice to reconstruct exact order.

## 12. Retries, backoff, and poison events

Retries improve completion odds yet can overload an already degraded dependency. A policy must specify:

- Which errors are retryable: timeouts, network errors, HTTP 429/5xx, or transient database failures.
- Which errors must not retry automatically: invalid payloads, unsupported schemas, permanent invariant violations.
- Max retry count, max duration, and backoff/jitter.
- Concurrency and retry rate limits.
- When to move to DLT/quarantine or escalate to an operator.
- Who owns resubmission and how recovery audits are recorded.

Do not retry a poison event infinitely. Preserve the original payload and metadata for investigation, fix the root cause, and then resubmit. With Spring Modulith, use the incomplete/failed publication recovery API provided by the running version; do not mutate registry tables directly.

## 13. Choose guarantee levels by business domain

Do not assign the same policy to every event. Classify by the impact if an event is lost, duplicated, or delayed.

| Scenario | Usually appropriate level | Rationale and conditions |
| --- | --- | --- |
| Cache invalidation | Best-effort or at-least-once | Caches are rebuildable; TTL/reload serves as recovery. |
| Search/read-model projection | At-least-once + idempotent | Rebuildable/replayable; must guard against duplicate application. |
| Notification/email | At-least-once with dedupe by notification ID | Can retry, yet must avoid unintended duplicate sends; providers rarely offer exactly-once. |
| Business audit | Durable append and reconciliation | Needs complete retention and access controls. |
| Inventory/stock reservation | At-least-once + transaction/idempotency + version | Duplicates or reordering can skew stock levels. |
| Payments | At-least-once + provider idempotency + reconciliation | Timeouts can happen after the provider already charged. |
| Telemetry/diagnostic hints | Best-effort or at-most-once | Dropping occasional samples is acceptable to reduce cost. |

These are starting points, not absolute rules. Regulatory mandates, business value, reconstructability, and SLAs may lead a system to choose a different level.

## 14. Costs and trade-offs of each level

Higher guarantee levels generally demand more machinery:

| Mechanism | Benefit | Cost/limitation |
| --- | --- | --- |
| Durable publication/outbox | Reduces event loss across process restarts. | Database storage, cleanup, and operations. |
| Retries | Self-heals transient errors. | Duplicates, increased load, and poison events. |
| Inbox/deduplication | Prevents duplicate side effects in controlled transactions. | State tables, unique indexes, and retention. |
| Ordering/versioning | Protects business sequence. | Reduces concurrency or requires gap handling. |
| Reconciliation | Detects state drift across systems. | Jobs, comparison queries, and remediation workflows. |
| Broker replication/acks | Increases message durability. | Latency, infrastructure cost, and operational complexity. |

Do not tune delivery guarantees merely by raising retry counts or replica counts. Pinpoint where data can be lost and where duplicates can arise before choosing mechanisms.

## 15. Broker configuration is part of the contract

When externalizing events, document producer, broker, and consumer settings that impact guarantee levels.

For Kafka, factors commonly reviewed include:

- Producer acknowledgements and idempotent producer configuration.
- Replication factor and `min.insync.replicas`.
- Topic retention and compaction policies.
- Consumer offset commits after side effects complete.
- Consumer groups and partition keys.
- Transactional producer/isolation level if using Kafka transactions.

For RabbitMQ, review:

- Durable exchanges/queues and appropriate queue types.
- Persistent message delivery mode.
- Publisher confirms to verify the broker accepted publishes per configuration semantics.
- Consumer acknowledgements only after successful processing.
- Quorum queues/replication when high durability is required.
- Dead-letter exchanges, retries, and TTLs.

Specific settings depend on the broker, client library, and topology. Flipping a single option in isolation is not enough to claim end-to-end at-least-once or exactly-once behavior.

## 16. Choosing guarantee levels with Spring Modulith

For internal events, start with `ApplicationEventPublisher` and appropriate listeners. When post-commit execution and publication tracking are needed, use `@ApplicationModuleListener` alongside an Event Publication Registry backed by a persistence adapter.

For events sent to external systems, Spring Modulith supports externalization via mechanisms such as `@Externalized` and configured adapters. Verify that publications are persisted durably, how adapters confirm delivery, how listener/consumer errors are retried, and how completed publications are cleaned up.

A design configuration should answer:

- Which events are internal events, and which are externalized?
- Which listeners are tracked by the registry?
- Which persistence adapter does the registry use?
- On process restart, how are incomplete publications detected and resubmitted?
- Which errors retry automatically, and which require an operator?
- Are consumers idempotent?
- Is event history stored separately if long-term replay is needed?

Do not treat `@ApplicationModuleListener` by itself as a durability promise across restarts. Durability depends on the registry implementation, transactions, and recovery procedures deployed.

## 17. Testing guarantee levels

Tests must simulate failures at boundaries where events could be lost or duplicated:

- **Source rollback:** when the source transaction rolls back, corresponding publications are not treated as committed.
- **Process interruption:** stop the application after source commit but before listener completion; verify publications remain recoverable.
- **Listener failure:** exceptions are not swallowed and publications are not falsely marked complete.
- **Duplicate delivery:** deliver the same event twice; business side effects do not double.
- **Crash window:** side effects committed yet publication acknowledgement incomplete; retries remain safe.
- **Broker unavailable:** producer receives no acknowledgement; verify retry/outbox behavior.
- **Consumer restart:** consumer resumes from the appropriate offset/checkpoint.
- **Ordering:** events for the same aggregate process according to committed versions/sequences.
- **Poison events:** malformed records move to quarantine/DLT and do not retry forever.
- **Reconciliation:** discrepancies between source and downstream can be detected and resolved.

Do not test only the happy path by publishing an event and asserting the listener was called. Verify persistence state, registry state, broker acknowledgements, and side effects matching the chosen guarantee level.

## 18. Observability and operations

Guarantee levels are only useful if operators can verify whether the system meets its contract. Key indicators:

- Pending publications and age of the oldest pending publication.
- Retry counts, resubmissions, and failure rates by listener/event type.
- Producer send failures and broker acknowledgement latency.
- Consumer lag, offset commit latency, and processing duration.
- Duplicate detection counts and idempotency conflicts.
- DLT/quarantine counts and age of the oldest record.
- Reconciliation mismatches.
- Unsent outbox records and age of the oldest record.

Logs/traces should include event ID, event type, aggregate ID, publication ID if applicable, listener/consumer ID, correlation ID, attempt number, and error category. Do not put event IDs or aggregate IDs into high-cardinality metric labels.

Base alerts on backlog age and error trends rather than a single freshly created publication. An event delayed beyond business SLA matters far more than a new publication waiting in an executor for a few milliseconds.

## 19. Decision process

When designing a new event, follow these steps:

1. Determine the impact if the event is lost, duplicated, or delayed.
2. Identify who needs confirmation: producer, broker, listener, or downstream systems.
3. Choose the appropriate delivery cardinality: best-effort, at-most-once, at-least-once, or a strictly bounded exactly-once scope.
4. Define required durability at source, registry, broker, and consumer.
5. Choose ordering scope: unordered, per-key/aggregate, or global.
6. Design idempotency and retries before enabling at-least-once.
7. Define retention, quarantine, recovery, and reconciliation.
8. Write tests for crash windows, duplicates, and dependency outages.
9. Set up corresponding metrics, alerts, and runbooks.
10. Document the guarantee contract alongside operational limits and assumptions.

## 20. Delivery contract template

A delivery decision can be captured in event documentation:

| Attribute | Example value to fill in |
| --- | --- |
| Event type | `orders.order-placed` |
| Producer owner | `orders` module |
| Consumers | `inventory`, `billing`, `notifications` |
| Source atomicity | Whether order and publication commit in the same transaction. |
| Durability | Registry/broker adapters and retention used. |
| Delivery guarantee | At-least-once within the stated publication/consumer scope. |
| Duplicate policy | Consumer dedupes by `eventId`. |
| Ordering | By `orderId` and `aggregateVersion`. |
| Retries | Backoff, caps, retryable errors. |
| Terminal failure | DLT/quarantine and owning resolver. |
| Recovery | Resubmit API/job, checkpoints, and reconciliation. |
| Observability | Metrics, logs, traces, and alerts. |

Do not write "exactly-once" unless you name the exact systems and transaction boundaries enforcing it. If the guarantee ends at broker acknowledgement, state that it ends at the broker; consumer processing and side effects carry their own contracts.

## 21. Common mistakes

- Assuming `publishEvent` means listeners have finished processing.
- Assuming `@TransactionalEventListener(AFTER_COMMIT)` durably persists events on its own.
- Using `@ApplicationModuleListener` without configuring persistence/recovery when restarts must be survived.
- Claiming at-least-once while consumers are not idempotent.
- Marking messages/offsets complete before required side effects commit.
- Claiming exactly-once across an entire flow even though external databases/APIs do not share the transaction.
- Retrying every exception infinitely and triggering retry storms.
- Failing to define ordering scope or partition keys.
- Monitoring only broker acks while ignoring consumer completion.
- Using the Event Publication Registry as an event store or command queue.
- Lacking reconciliation for external system side effects.

## Checklist for choosing a guarantee level

- [ ] Identified consequences if the event is lost, duplicated, or delayed.
- [ ] Distinguished publish, source commit, broker ack, and consumer processed.
- [ ] Selected best-effort, at-most-once, at-least-once, or bounded exactly-once.
- [ ] Configured durability at every required boundary.
- [ ] Coordinated source transaction and publication atomically when required.
- [ ] Equipped consumers with idempotency/deduplication for duplicate deliveries.
- [ ] Defined ordering scope and aggregate version/partition keys.
- [ ] Configured retries with backoff, caps, and error classification.
- [ ] Established DLT/quarantine, recovery, and reconciliation.
- [ ] Configured the Event Publication Registry with a suitable persistence adapter if restart recovery is needed.
- [ ] Configured broker acknowledgements, retention, replication, and consumer offsets per contract.
- [ ] Built tests covering rollbacks, crash windows, duplicates, restarts, and dependency outages.
- [ ] Established metrics, logs, alerts, and runbooks to verify guarantees in production.
- [ ] Documented the scope and limits of the delivery promise.

Choosing a guarantee level is a decision about business risk and technical boundaries. With Spring Modulith, align the source transaction, Event Publication Registry, listeners, broker, and consumers under a unified contract. At-least-once combined with idempotency is usually the practical choice for work that must not be lost; exactly-once should only be claimed within transaction boundaries that genuinely enforce it.
