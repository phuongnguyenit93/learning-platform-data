# Concept Map of Application Events in Spring Modulith

Application events are a mechanism for modules to exchange information about things that have happened without directly calling each other's implementations. The event-emitting module publishes a contract with business meaning; other modules register listeners and decide for themselves how to react. Spring Modulith adds mechanisms that help organize listeners along module boundaries, process within transactions, track publications, externalize events, and test communication flows.

In the `SPRING_MODULITH_APPLICATION_EVENTS` module, the concepts of publisher, listener, transaction phase, Event Publication Registry, retry, broker, serialization, projection, idempotency, security, observability, and testing connect together into a cohesive system. This lesson serves as a consolidated map: which part of the flow each concept addresses, how the concepts depend on one another, and when to use them.

## 1. Overall Map

An application event flow can be viewed across layers: business logic raises an event, the publisher publishes the contract, the dispatch mechanism delivers the event to listeners, listeners execute side effects, the registry/broker supports reliable delivery, and observability supports operations.

```mermaid
flowchart TD
    A[Business action] --> B[Business transaction]
    B --> C[Publisher]
    C --> D[Application event contract]
    D --> E[Spring application event dispatch]
    E --> F[Internal listener]
    E --> G[Event Publication Registry]
    E --> H[Externalization adapter]
    F --> I[Processing transaction / side effect]
    G --> J[Track incomplete publications]
    J --> K[Retry / resubmit]
    H --> L[Broker: Kafka / RabbitMQ]
    L --> M[Consumer service]
    M --> N[Inbox / idempotency]
    N --> O[Projection / read model / business logic]
    P[Metrics / logs / traces / alerts] -. observes .-> C
    P -. observes .-> F
    P -. observes .-> G
    P -. observes .-> L
    P -. observes .-> M
```

The diagram illustrates components that may appear in an architecture. Not every event goes through a broker or needs a projection. Internal listeners can process directly within the application; the registry is used depending on the listener type and configuration; externalization applies only to selected events.

## 2. Core Questions the Module Solves

| Question | Related Concept Group |
| --- | --- |
| Which module publishes what happened? | Domain event, integration event, publisher, event contract |
| Who receives it and performs the next action? | Listener, module boundary, consumer |
| How is an event processed only after the source data commits? | Transaction phase, `@TransactionalEventListener`, `@ApplicationModuleListener` |
| How do we know whether a listener finished processing or still has errors? | Event Publication Registry, publication state, metrics |
| How do we recover incomplete publications? | Retry, resubmit, idempotency, DLQ/quarantine |
| How do we deliver events to another service? | `@Externalized`, AMQP/Kafka adapter, broker topology |
| How do consumers read both old and new payloads? | Serialization, schema versioning, compatibility, upcaster |
| How do we build read models and avoid duplicate updates? | Projection, inbox, checkpoint, event sequence |
| How do we know when events are slow or stuck? | Metrics, logs, traces, alert, runbook |
| How do we prove the flow works correctly? | Unit/integration test, `@ApplicationModuleTest`, `Scenario`, event recording |
| How do we scale when load increases? | Concurrency, partition, prefetch, backpressure, autoscaling |
| How do we manage contracts over the long term? | Event catalog, ADR, lifecycle, ownership |

## 3. Events, Commands, and Module Boundaries

An event describes something that has already happened, for example `OrderPlaced`, `PaymentAuthorized`, or `InventoryReserved`. A command expresses a request to perform an action, for example `PlaceOrder` or `AuthorizePayment`. Distinguishing these two concepts prevents consumers from mistaking a request for a result guaranteed to have succeeded.

In Spring Modulith, the event-emitting module should publish something meaningful within the business domain that the module owns. Consumers react through listeners and update the data under their own responsibility. The publisher does not need to know the list of all consumers.

```mermaid
flowchart LR
    O[orders module] -->|OrderCompleted| E((Application event))
    E --> B[billing listener]
    E --> I[inventory listener]
    E --> A[analytics listener]
```

This relationship reduces compile-time dependencies between publisher and consumer. Consumers do not necessarily have to be direct dependencies of the event-emitting module. If a consumer needs additional data, it should use a public contract or an appropriate event payload rather than accessing the publisher's internal database.

### Domain Events and Integration Events

| Type | Scope | Characteristics |
| --- | --- | --- |
| Domain event | Inside a bounded context/module | Reflects a domain occurrence; can use Java types suited to the module's internals |
| Integration event | Across service or system boundaries | Serves as a public contract; requires a stable schema and compatibility policy |

A domain event can be externalized, but doing so turns the payload into an integration contract that must be managed more carefully. Do not directly serialize internal entities or persistence objects.

## 4. Publisher and Event Contract

The publisher creates an event when a business condition occurs and emits it using `ApplicationEventPublisher`.

```java
@Service
class OrderApplicationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderApplicationService(
            OrderRepository orders,
            ApplicationEventPublisher events
    ) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void complete(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.complete();

        events.publishEvent(new OrderCompleted(
                UUID.randomUUID(), orderId, Instant.now()
        ));
    }
}
```

Example event contract:

```java
public record OrderCompleted(
        UUID eventId,
        UUID orderId,
        Instant completedAt
) {}
```

A good contract needs clear semantics and sufficient fields for consumers to fulfill their responsibilities. Common fields include:

- `eventId`: identifies a specific event instance, used for tracing and deduplication.
- `aggregateId` or business ID: identifies the related business object.
- `occurredAt`: the timestamp when the business event occurred with documented semantics.
- `schemaVersion`: payload structure version.
- `correlationId`: links events within the same workflow.
- `causationId`: the event that directly caused the current event if causal tracing is needed.
- `sequence`/aggregate version: ordering within the scope of an aggregate if business logic requires it.

Not every event needs every metadata field. Only add fields when consumers or operations have a clear need. Avoid putting PII, access tokens, entity graphs, or unnecessary data into the payload.

## 5. Listeners and Event Handling

A listener is where a consumer reacts to an event. A listener should focus on receiving the contract and delegating responsibility to the service that owns the business logic.

```java
@Component
class InventoryOnOrderCompleted {

    private final InventoryService inventory;

    InventoryOnOrderCompleted(InventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        inventory.confirmOrder(event.orderId());
    }
}
```

Common listener types:

| Type | Characteristics | When to Use |
| --- | --- | --- |
| `@EventListener` | Standard Spring listener; can run synchronously upon dispatch | Simple handling within the application context |
| `@TransactionalEventListener` | Bound to a transaction phase such as `BEFORE_COMMIT`, `AFTER_COMMIT`, `AFTER_ROLLBACK`, or `AFTER_COMPLETION` | When behavior depends on the outcome of the source transaction |
| `@ApplicationModuleListener` | Spring Modulith convenience listener, combining transaction semantics and module handling per configuration | Module listeners that need post-commit handling and Modulith mechanics |

Listeners must preserve module boundaries: the consumer updates data owned by its own module. If a listener contains complex business logic, move that logic into an application/domain service for easier testing and reuse.

## 6. Transaction Phase and Processing Timing

A publisher can emit an event inside a business transaction. If a listener executes side effects only when the source changes have committed, use a transaction-bound listener at the appropriate phase, typically `AFTER_COMMIT`.

```mermaid
sequenceDiagram
    participant S as Order service
    participant DB as Database
    participant E as Application event
    participant L as Listener
    S->>DB: Update order
    S->>E: publish OrderCompleted
    S->>DB: Commit transaction
    DB-->>L: Transaction AFTER_COMMIT
    L->>L: Execute downstream processing
```

Key points to remember:

- `publishEvent()` does not by itself prove that the transaction has committed.
- An `AFTER_COMMIT` listener only runs when the source transaction commits successfully according to configuration.
- If the transaction rolls back, an `AFTER_COMMIT` listener does not execute side effects.
- After commit, the listener is no longer part of the source transaction; if it needs to write to the database, it needs its own processing transaction.
- An async listener may finish after the publisher returns.
- Without a suitable active transaction, behavior depends on `fallbackExecution` and the listener type; this must be configured intentionally.

The transaction phase answers "when is it processed." The Event Publication Registry answers "whether the publication to the listener has completed or not." The two concepts complement each other but do not replace each other.

## 7. Event Publication Registry and Publication Lifecycle

The Spring Modulith Event Publication Registry tracks publications to transactional listeners. When an event is emitted, the registry records the publications that need to be delivered; when a listener completes according to the managed semantics, the publication is marked completed. Failed or incomplete publications can be observed and recovered through the supported API.

An overview of the lifecycle:

```mermaid
stateDiagram-v2
    [*] --> Published
    Published --> Processing
    Processing --> Completed
    Processing --> Incomplete: listener fails
    Incomplete --> Processing: resubmit/retry
    Completed --> [*]
```

Important points:

- The registry tracks publications per listener; a single event with multiple listeners can have multiple separate publications.
- A persistent registry preserves state across restarts; an in-memory registry does not provide equivalent recovery capability.
- `IncompleteEventPublications` is the abstraction for working with incomplete publications and resubmitting them via the version's API.
- Use Spring Modulith's public API instead of modifying registry tables directly.
- The registry is not a general-purpose event store and does not by default keep a history of all completed events for new consumers to replay.
- A completed publication status does not necessarily mean every downstream system has completed business processing; you must understand the acknowledgment point of the adapter/listener.

## 8. Retry, Resubmit, and Idempotency

Retries recover from transient errors, but they can deliver an event multiple times. Consumers must be designed to handle duplicates safely.

Classify errors before retrying:

| Error Type | Example | Handling Strategy |
| --- | --- | --- |
| Transient | Short timeout, temporary connection drop, rate limit | Bounded retry with backoff and jitter |
| Permanent | Invalid payload schema, missing required field, invariant violation | Quarantine/DLQ and fix data or code |
| Unknown outcome | External API may have performed the side effect but response was lost | Reconciliation or retry with a stable idempotency key |

An inbox table can record processed events:

```sql
CREATE TABLE consumer_inbox (
    consumer_name VARCHAR(120) NOT NULL,
    event_id       VARCHAR(100) NOT NULL,
    processed_at   TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Within the same transaction, the consumer writes the inbox entry and updates the read model. A unique constraint prevents two instances from concurrently processing the same event. For side effects outside the database, an idempotency key at the provider or a reconciliation process is required; a database transaction cannot roll back a payment or email already recorded by an external system.

### Retry and DLQ

- Limit the number of attempts and total retry duration.
- Use exponential backoff and jitter to avoid retry storms.
- Do not infinitely requeue poison events.
- Isolate failed messages into a DLQ/quarantine with an owner and runbook.
- Only resubmit after understanding the root cause and confirming idempotency.
- Monitor retry rate, publication age, DLQ depth, and recovery outcomes.

## 9. Outbox and Consistency Between Database and Broker

A common risk is that updating the database succeeds while publishing a message to the broker fails, or the broker receives the message but the producer does not receive the acknowledgment. If two systems do not share a transaction, a single publish call cannot be assumed to produce an atomic commit across both.

The transactional outbox solves the recording of publish intent by writing the business change and the outbox record in the same database transaction. A relay then reads the outbox and sends the message to the broker.

```mermaid
flowchart TD
    A[Business transaction] --> B[Update domain tables]
    A --> C[Insert outbox record]
    B --> D[Commit in same transaction]
    C --> D
    D --> E[Outbox relay]
    E --> F[Broker]
    F --> G[Consumer]
```

The relay may send duplicates if the broker received the message but the acknowledgment was lost before the relay updated the status. Therefore, an outbox reduces the risk of losing publish intent but does not eliminate the need for idempotency on the consumer side.

Spring Modulith's Event Publication Registry and a transactional outbox differ in scope and implementation. Understand the persistence, transaction, and externalization mechanisms of the version/adapter you are using before deciding whether a separate outbox is needed. Do not deploy two overlapping mechanisms without a clear requirement.

## 10. Externalization and Broker

When consumers live outside the application context or distributed delivery is required, events can be externalized through an appropriate adapter. Spring Modulith supports an externalization model with `@Externalized` and corresponding integrations, such as AMQP or Kafka depending on the chosen dependencies.

```java
@Externalized("orders.events::order.completed")
public record OrderCompleted(
        UUID eventId,
        UUID orderId,
        Instant completedAt,
        int schemaVersion
) {}
```

The target and how it maps to an exchange/routing key or topic/key depend on the adapter and version. Do not assume the same target syntax applies identically to every broker.

### Kafka and RabbitMQ

| Criterion | Kafka | RabbitMQ |
| --- | --- | --- |
| Model | Log/stream organized by topic and partition | Exchange routing messages to queues |
| Routing | Topic, key, partition | Exchange type, binding, routing key/header |
| Replay | Re-read records still within retention by offset | A new queue does not automatically receive old messages; a separate replay source is needed |
| Ordering | Within a single partition | Queue has enqueue order; multiple consumers/requeues can change completion order |
| Fan-out | Separate consumer groups | Separate queues bound to the same exchange |
| Scaling | Partitions limit parallelism within a group | Competing consumers, prefetch, and queue capacity |
| Best suited for | Event streams, analytics, multiple consumers needing replay | Task queues, flexible routing, acknowledgments, and work distribution |

Choose a broker based on replay/retention, ordering, fan-out, routing, latency, throughput, retry, operational capability, and cost. If events only travel between modules within the same application, internal application events may be sufficient and simpler.

## 11. Serialization, Schema, and Versioning

When an event travels through a broker, its payload must be serialized. Consumers must understand the current payload schema as well as older versions that may still appear during replay.

An integration event should define:

- Event type and schema version.
- Required/optional fields and nullability rules.
- Data types, timestamp formats, currency, units, and enums.
- Business meaning of each field.
- Backward/forward/transitive compatibility rules.
- How to handle unknown fields, unknown enums, and missing required fields.

Decouple the event/schema version from the producer application version. A single producer release may emit multiple event types and different schema versions.

### Tolerant Reader and Upcaster

A consumer can ignore unknown optional fields if the contract allows it. Missing required fields, wrong data types, or changed field semantics must be detected. Do not assign arbitrary defaults to business data.

An upcaster/adapter can transform old payload versions into a canonical model so business logic does not have to handle multiple formats. An upcaster should be a deterministic step that makes no network calls and does not mutate the database. If an older version lacks information that cannot be inferred, the consumer must fetch it from another source or mark the data as incomplete.

A Schema Registry helps manage schemas and compatibility, but it does not automatically guarantee business semantics. Contract tests are still required to verify payload fixtures from all supported versions.

## 12. New Consumers, Backfill, and Replay

Adding a new listener does not by default cause that listener to receive every event emitted before it was registered. The Event Publication Registry tracks publications per registered listener; it is not a general-purpose historical store for new consumers.

Replay sources can include:

- Kafka records still within retention.
- An event store or stream archive.
- Snapshots/exports from the business database.
- An API from the data-owning module with a stable watermark.

A new RabbitMQ queue does not automatically receive messages published before the queue/binding existed. If a consumer needs history, a separate backfill source is required.

### Backfill Concurrent with Live Traffic

A process requires a clear watermark/cursor:

1. Select a watermark W from an offset, sequence, or stable cursor.
2. Start buffering/consuming the live stream from W or a position guaranteed to cover new events.
3. Replay historical data up to W.
4. Merge the replay with live traffic and deduplicate the overlap.
5. Verify the consumer has caught up and reconcile against the authoritative source.

Do not use arbitrary timestamps as sequences if events can arrive late or producer clocks can drift.

## 13. Projections and Read Models

A projection is data built from events to serve queries or a specific consumption purpose. For example, the analytics module receives `OrderCompleted` and updates total revenue; the shipping module receives the event and creates shipping state.

```mermaid
flowchart LR
    E[OrderCompleted] --> A[Analytics projection]
    E --> B[Billing projection]
    E --> C[Shipping state]
```

Read models are typically owned by the consumer. The publisher does not need to know how the projection is stored. When a projection can be rebuilt from event history, you must define the replay source, checkpoint, version, and data deletion policy.

Concerns that need to be managed:

- Does the projection tolerate eventual consistency?
- Can events be duplicated or arrive out of order?
- Does the projection need to be rebuilt from scratch or only updated incrementally?
- Is the checkpoint committed together with the projection?
- Does a new consumer have a complete backfill source?
- When the schema changes, does the projection need rebuilding/upcasting?

## 14. Sequence, Ordering, and Concurrency

Publish order does not always equal listener completion order. With asynchronous listeners, multiple events can be processed concurrently. You must identify the invariants that need to be preserved:

- Ordering per aggregate.
- Ordering within a partition/queue.
- Processing start order.
- Side-effect completion order.
- Causal relationship between an earlier event and a subsequent event.

If per-aggregate ordering is required, you can use the aggregate ID as the Kafka partition key, serialize processing by key, or check sequence/version in the consumer. Do not enforce global ordering when only per-aggregate ordering is needed.

When increasing concurrency, consider database connection pools, downstream rate limits, broker partitions, prefetch, and queue capacity. Adding more threads can overload the system further if the bottleneck lies in the database or an external API.

## 15. Security and Data Minimization

An event payload is a data channel that may be stored in the registry, broker, DLQ, logs, traces, backups, and administrative tools. The entire data lifecycle must be protected.

- Include only the fields consumers need in the payload.
- Classify data and mark PII/sensitive fields.
- Use pseudonymization/tokenization when appropriate; tokens can still constitute personal data if they are linkable.
- Mask data in logs; do not log full production payloads.
- Encrypt broker connections with TLS and protect stored data according to platform standards.
- Use separate identities/ACLs for publishers and consumers.
- Restrict read access to queues, topics, DLQs, message browsers, and backups.
- Set retention based on purpose and data requirements.
- Do not put PII, access tokens, or secrets into routing keys, metric labels, or trace baggage.

Security is a property of contracts and operations, not just broker configuration.

## 16. Observability: Metrics, Logs, Traces, and Alerts

To know whether events are being delivered reliably, you need visibility into both internal publications and consumers/brokers.

| Signal | Example | Question Answered |
| --- | --- | --- |
| Metrics | Incomplete count, oldest age, completion rate, failure rate | How many publications are pending and are they making progress? |
| Broker metrics | Queue depth, consumer lag, unacked, DLQ | Is the broker/consumer congested? |
| Logs | Event ID, listener, exception class, result | Why did a specific processing attempt fail? |
| Traces | Trace/correlation ID across publisher, broker, and consumer | Which hop is consuming time? |
| Alerts | Age exceeding SLO, no progress, rising DLQ | When does an operator need to intervene? |

Custom metrics can be exported via Micrometer. Metric names and export behavior depend on the application; do not assume all metrics are exported out of the box by Spring Modulith. Use labels with bounded value sets such as consumer, event type, destination, and result. Do not put event ID, order ID, email, or customer ID into labels because of high cardinality.

### Stuck Event Alerts

A good alert combines publication age, backlog, and progress. Having a large number of incomplete publications alone is not enough to conclude that events are stuck. Alerts should state the listener/consumer, event type, maximum age, pending count, duration without progress, business impact, and a link to the dashboard/runbook.

A runbook should inspect in order: scope/impact, registry, listener health, thread pool, database, broker, retry/DLQ, and external dependencies. Only resubmit after identifying the error and evaluating idempotency. Do not delete publications or mark them completed via SQL just to make the dashboard look clean.

## 17. Testing: Proving Each Layer of the Flow

No single test type proves all semantics. Choose the level based on what needs to be verified.

| Level | Tool/Approach | Goal |
| --- | --- | --- |
| Unit test | JUnit, Mockito | Listener logic, mapping, business branches, idempotency |
| Spring integration | Application context, `ApplicationEventPublisher` | Spring discovers and dispatches real listeners |
| Module test | `@ApplicationModuleTest` | Verify a module within architectural boundaries |
| Scenario test | `Scenario` | Publish an event and wait for resulting events based on conditions |
| Event recording | `@RecordApplicationEvents`, `ApplicationEvents` | Verify which events were published and their publish order |
| Transaction test | Real commit/rollback | Confirm `AFTER_COMMIT` and the listener's separate transaction |
| Registry test | Persistent registry, `IncompleteEventPublications` | Incomplete publications and resubmission |
| Broker integration | Testcontainers/broker test | Serialization, routing, partitions, ack, retry, and DLQ |
| Contract test | Schema fixtures/compatibility checks | Consumers can read old and new payloads |
| Load/failure test | Workload and fault injection | Capacity, redelivery, outages, and recovery |

### Bootstrap Dependencies in Module Tests

`@ApplicationModuleTest` provides bootstrap modes to select context scope:

| Mode | Scope |
| --- | --- |
| `STANDALONE` | Only the module under test |
| `DIRECT_DEPENDENCIES` | The module and its direct dependencies |
| `ALL_DEPENDENCIES` | The module along with direct/transitive dependencies |
| `ALL` | All application modules |

The mode determines which modules are bootstrapped; it does not automatically mock external systems. Choose the smallest mode sufficient to answer the test question. For publishers and listeners without direct dependencies, test each module separately and add broader workflow tests where needed.

### Scenario and Event Sequence

`Scenario` can publish an event and wait for resulting events. `@RecordApplicationEvents` helps observe the order in which events are published. Distinguish publish order from listener start/completion order, especially when processing asynchronously. Filter by aggregate/correlation ID; do not enforce global ordering across independent branches.

Async tests should wait for a meaningful condition with a finite timeout rather than using fixed `Thread.sleep()`. `AFTER_COMMIT` tests must commit a real transaction; test methods that automatically roll back may prevent listeners from running.

## 18. Scaling Consumers and Production Operations

Scaling consumers is a balance between incoming event rate, processing throughput, and dependency limits.

Metrics to monitor:

- Arrival rate and completion/ack rate.
- Backlog, oldest message age, and consumer lag.
- Processing duration p50/p95/p99.
- Executor active threads, queue size, and rejected tasks.
- Database connection acquisition, lock wait, and query latency.
- Retry rate, DLQ depth, and incomplete publications.
- CPU, memory, GC, network, and downstream latency.

The scaling model depends on the mechanism:

- Internal listeners: tune the process's executor/concurrency; adding replicas does not automatically distribute events already queued in a local executor.
- Kafka: add consumer instances within the group up to the partition count; the partition key affects ordering and load distribution.
- RabbitMQ: add competing consumers, tune prefetch and queue topology; multiple consumers can cause completion order to differ from enqueue order.

Backpressure requires bounded queues, concurrency caps, timeouts, rate limits, and clear overload policies. Do not use unbounded queues or add replicas indefinitely to mask bottlenecks. If the database or provider is overloaded, increasing concurrency can make matters worse.

Graceful shutdown needs to stop accepting new work, finish or return in-flight tasks, commit data before ack/offset according to design, and rely on idempotency on redelivery. Health checks must distinguish liveness, readiness, and consumer progress; a high backlog is not necessarily a reason to restart a process.

## 19. Event Catalog, Ownership, and Architectural Decisions

An event catalog is an inventory of published event contracts. A useful entry includes:

- Event name/type and business meaning.
- Owning module, owner team, and trigger.
- Schema version, required/optional fields, and schema reference.
- Publisher, transaction phase, and internal/external delivery.
- Consumers and intended usage.
- Ordering, delivery semantics, retry, and idempotency.
- Data classification, PII, retention, and authorization.
- Lifecycle: Proposed, Active, Deprecated, Retired.
- Dashboards, metrics, and runbooks.

A catalog differs from a schema registry, source code, the Event Publication Registry, and an event store. It describes contracts and lookup references; it does not store runtime state for individual publications and does not by default retain event history.

Major decisions such as broker selection, delivery semantics, retention, schema policy, and topology should be documented via ADRs. An ADR captures context, decision drivers, options, decision, consequences, and migration/exit plan. The catalog and ADRs should be updated alongside code/schema changes so they do not become stale documentation.

## 20. How the Concepts Connect Together

This table summarizes the dependency relationships between parts:

| Starting From | Think Next About | Why |
| --- | --- | --- |
| Designing an event contract | Schema versioning, ownership, security | Consumers need to understand the payload and usage permissions |
| Calling `publishEvent()` in a transaction | Transaction phase, registry, outbox/externalization | Ensures events reflect committed changes and can be recovered |
| Adding a listener | Idempotency, separate transaction, failure handling | A listener may re-run or fail after side effects |
| Externalizing an event | Broker, serialization, routing, ack/confirm | Network delivery has its own failure modes |
| Choosing Kafka/RabbitMQ | Ordering, fan-out, retention, scaling, operations | Topology determines replay capability and distribution |
| Adding a new consumer | Schema compatibility, backfill, watermark, dedup | The consumer may need history and encounter multiple schema versions |
| Building a projection | Checkpoint, sequence, rebuild, consistency | Read models must resist duplicates/gaps and be recoverable |
| Increasing concurrency | Backpressure, database capacity, retry, ordering | Scaling must not break invariants or overload dependencies |
| Needing alerts | Metrics, logs, traces, SLO, runbook | Operators must know where bottlenecks are and how to recover |
| Changing an event | Catalog, ADR, consumer inventory, deprecation | Contracts have many consumers and long lifecycles |

## 21. Design Flow from Requirements to Production

You can use the following sequence when designing a new event flow:

1. **Identify the business occurrence:** what happened, which module owns the truth, and how should consumers react?
2. **Design the contract:** event type, payload, IDs, schema version, correlation, and sequence if needed.
3. **Choose dispatch:** internal listener or externalized event; do not add a broker if not yet needed.
4. **Define transactions:** in which transaction is the event emitted, in which phase does the listener run, and does it need its own transaction?
5. **Choose reliability:** persistent publication tracking, outbox if needed, retry, idempotency, and DLQ.
6. **Choose the broker:** based on replay, routing, fan-out, ordering, throughput, retention, and operational capability.
7. **Design the consumer:** schema validation, updating owned data, inbox/checkpoint, and handling duplicates/gaps.
8. **Test:** unit, module, scenario, transaction, registry, broker, and contract tests commensurate with risk.
9. **Observe:** metrics, logs, traces, alerts, dashboards, and runbooks.
10. **Deploy:** schema-compatible rollout, capacity limits, graceful shutdown, and rollback plan.
11. **Manage lifecycle:** update the event catalog, ADRs, consumer inventory, and deprecation plan.

## 22. Review Checklist for an Application Event Flow

- [ ] The event expresses a business occurrence that has already happened, not a disguised command.
- [ ] The owning module and consumers are identified.
- [ ] The payload contains only necessary data and has a clear schema.
- [ ] Event ID, aggregate ID, and sequence/correlation are used for their intended purposes.
- [ ] The transaction phase matches the timing of side effects.
- [ ] The listener has an appropriate processing transaction and is idempotent.
- [ ] Publication tracking/recovery is configured according to requirements.
- [ ] Externalization/broker is used only when a distributed boundary is needed.
- [ ] Routing, fan-out, ordering, retention, and acknowledgment are defined.
- [ ] Retries are bounded with backoff and DLQ/quarantine.
- [ ] Consumers handle old/new schemas, duplicates, and late-arriving events.
- [ ] Projections have a checkpoint/rebuild strategy if needed.
- [ ] PII, ACLs, encryption, and retention are evaluated.
- [ ] Metrics, logs, traces, alerts, and runbooks are sufficient for operations.
- [ ] Tests prove dispatch, transactions, sequencing, failure, and recovery.
- [ ] The event catalog and ADRs are updated alongside changes.

## 23. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| `publishEvent()` means every consumer has finished processing | It only emits the event; listeners may be async or post-commit |
| The Event Publication Registry is an event store | The registry tracks publications; replay history requires a separate source |
| Publication `COMPLETED` means all downstream work is done | It only means the publication was confirmed completed at the managed boundary |
| Adding a new listener receives all past events | New listeners normally receive events after registration; backfill requires a historical source |
| Brokers guarantee end-to-end exactly-once across the whole workflow | Database/external API side effects can still repeat; consumers need idempotency |
| Kafka provides global ordering | Kafka preserves ordering within each partition |
| A new RabbitMQ queue receives old messages | New queues/bindings do not automatically replay previously published messages |
| Adding consumers always increases throughput | Partitions, databases, brokers, and downstream systems can be bottlenecks |
| Event recording proves listeners completed | It records which events were published; state/probes are needed to prove completion |
| Every event should be externalized | Internal events can suffice when modules share an application context |

## 24. Learning and Adoption Roadmap

You can approach the module in progressive layers:

1. Master events, commands, publishers, listeners, and module boundaries.
2. Practice synchronous listeners, `AFTER_COMMIT`, and `@ApplicationModuleListener`.
3. Understand the Event Publication Registry, incomplete states, and resubmission.
4. Design retries, idempotency, outboxes, and duplicate handling.
5. Externalize events, choose a broker, and configure serialization/schemas.
6. Build consumers, projections, backfill, and event sequencing.
7. Test listeners, module dependencies, `Scenario`, and broker integration.
8. Add security, metrics, alerts, runbooks, and capacity planning.
9. Manage the event catalog, schema lifecycle, and ADRs.
10. Combine the pieces into an observable and recoverable production workflow.

This concept map shows that application events are not just a publish call and a listener method. They are a communication contract between modules tied to transactions, persistence, delivery, schemas, consumer behavior, security, and operations. When each part is designed along the right boundaries and connected through tests, catalogs, and observability, Spring Modulith helps systems scale event-driven communication while maintaining consistency and control.
