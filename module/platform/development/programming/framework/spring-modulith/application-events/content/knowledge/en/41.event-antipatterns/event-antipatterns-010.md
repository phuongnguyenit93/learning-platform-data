# Broker Overuse

## A broker is not the default choice for every communication

Message brokers like Kafka or RabbitMQ solve important problems: asynchronous inter-process communication, load buffering, message distribution, decoupling producer and consumer lifecycles, policy-based message retention, retries, and fan-out. Yet a broker also introduces another distributed system into the architecture: networking, authentication, topology, schemas, cluster operations, observability, duplicate handling, ordering, replay, and incident recovery.

Broker overuse occurs when an application routes messages through distributed infrastructure even when the problem does not need those properties, or uses a broker to replace a more suitable mechanism such as a module API call, an internal application event, a database transaction, or an explicit workflow.

In Spring Modulith, modules commonly run inside a single application. If Orders needs to invoke an Inventory capability in the same process, sending a message through Kafka solely for two modules to talk turns an internal call into a distributed flow. An internal application event or module API can solve the problem with fewer failure points and simpler testing.

The design principle is to choose the communication mechanism based on actual boundaries and requirements. Use a broker when crossing process or organizational boundaries, or when you need durable asynchronous delivery, load buffering, or independent fan-out. Do not introduce a broker merely because the system follows an event-driven architecture.

~~~mermaid
flowchart TD
    A[Need to communicate] --> B{Same application process?}
    B -->|Yes| C{Need a response now?}
    C -->|Yes| D[Call the module public API]
    C -->|No| E[Publish an internal application event]
    B -->|No| F{Need durable asynchronous delivery or buffering?}
    F -->|No| G[Consider HTTP or another direct integration]
    F -->|Yes| H[Use a broker with explicit contract and operations]
~~~

## Recognizing signs of broker overuse

Several common signs:

- Every call between two modules must go through a broker, even when they live in the same `ApplicationContext`.
- A consumer sends a message and waits for a response just to mimic a synchronous function call.
- Every method or minor change spawns its own topic/queue with no distinct routing or lifecycle requirements.
- The broker is used as the primary database where the application queries the current state of an entity.
- Producers publish entire entities or object graphs so consumers can pick out data themselves.
- The design assumes messages are delivered exactly once and omits idempotency.
- The application relies on global ordering across partitions, queues, or consumers.
- Unbounded retries send poison messages cycling back into the queue endlessly.
- A database change and a broker publish happen independently without dual-write protection.
- The team has to operate multiple brokers or clusters just to serve simple internal flows.
- Nobody owns schemas, retention, ACLs, DLQs, replay, or incident procedures.

A single sign alone does not prove the architecture is wrong. For example, the same application might legitimately need a broker to send events to an independent payment system. Evaluate the goal, boundaries, load, and recovery requirements of each flow.

## Using a broker for in-process internal communication

This is a frequent mistake in modular monoliths. Orders, Inventory, Billing, and Shipping are distinct modules running inside the same Spring Modulith application. They can communicate through public APIs or application events without pushing messages over the network.

For example, Orders confirms an order and publishes `OrderConfirmed`:

~~~java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    Instant occurredAt
) {}

@Service
@RequiredArgsConstructor
class OrderConfirmationService {

    private final ApplicationEventPublisher events;

    @Transactional
    public void confirm(UUID orderId) {
        // Validate and update order state.
        events.publishEvent(new OrderConfirmed(
            UUID.randomUUID(),
            orderId,
            Instant.now()
        ));
    }
}
~~~

An internal listener can handle the event across the module boundary:

~~~java
@Component
class OrderSummaryListener {

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        // Update the read model owned by the listener's module.
    }
}
~~~

This example illustrates structuring internal events. Inject a `Clock` instead of calling `Instant.now()` directly if deterministic time testing is needed. Listener and transaction configuration must follow your project's Spring Modulith version.

Internal application events fit well when modules run in the same process and need reduced direct coupling. The publishing module does not need to know which specific listeners will react. Spring Modulith can verify module boundaries and track publications for managed listeners.

If a module needs an immediate result to continue a business decision, a public API is usually clearer than an asynchronous event. Do not turn a synchronous query or command into a message and wait for a reply unless genuine distributed requirements exist.

## Distinguishing module APIs, application events, and brokers

These three mechanisms play different roles:

| Mechanism | When to use | Characteristics |
|---|---|---|
| Module public API | Module invokes a capability or needs an immediate result | In-process call, easy-to-follow control flow |
| Internal application event | One module announces an event for in-app listeners to react independently | Reduces direct dependencies, does not necessarily traverse the network |
| Message broker | Producer and consumer live in separate processes/systems, or buffering/durable async delivery is required | Carries networking, topology, delivery semantics, and dedicated operational cost |

Do not use events to hide a synchronous dependency. If Orders cannot confirm an order unless Inventory has reserved stock, a module API call or a stateful workflow expresses that dependency better than emitting an event and assuming Inventory finished.

Conversely, if Notification merely needs to react after an order is confirmed, an internal event fits well. If Notification runs as an independent service or needs a broker to hold messages during service downtime, externalizing through a broker may be worthwhile.

## Anti-pattern: turning the broker into RPC

An RPC-over-broker flow typically looks like:

1. Service A sends a command message to a queue.
2. Service B receives the command and processes it.
3. Service B sends a response to a reply queue.
4. Service A waits on the matching correlation ID.
5. Timeouts trigger retries or resending the command.

This creates multiple problems when the goal is simply calling an API:

- The caller still blocks waiting for a result while having to manage timeouts, correlation, and reply queues.
- Hard to determine whether the request was processed or the reply was lost.
- Retries can execute the command multiple times.
- Tracing and exception propagation are more complex than direct calls.
- The broker becomes a hard dependency for operations requiring immediate responses.

Use request/reply over a broker only when there is a clear reason, such as traversing asynchronous networks, clients unable to hold direct connections, or standardized messaging protocols. Otherwise, use HTTP/gRPC between processes or module APIs within the same application.

If the business workflow is genuinely asynchronous, model explicit states such as `ACCEPTED`, `PROCESSING`, `COMPLETED`, and `FAILED`. Return an operation ID to the caller instead of pretending it is a synchronous call.

## Anti-pattern: publishing events for every tiny operation

Not every internal change needs to become a public event. Overly granular events expose implementation structure and couple consumers to internal steps.

For instance, a service publishes `UserNameTrimmed`, `AddressFieldNormalized`, and `TemporaryFlagRemoved` as standalone events solely because they are steps inside a method. Consumers do not need to know those technical steps; they do not represent stable business events.

Publish business-meaningful events such as `CustomerRegistered` or `OrderConfirmed` when business state has changed and consumers have a reason to react.

Event contracts should describe what happened, not individual lines of code or implementation steps. If consumers need a capability, expose an API. If they need business outcomes, emit domain/application events at the right moment.

## Anti-pattern: a topic and queue for every module or tiny event

Creating a dedicated topic or queue for every event type causes topology bloat. Every destination needs ACLs, retention, monitoring, alerts, capacity planning, naming, cleanup, and an owner. Lots of small destinations also complicate schema management, consumer groups, and replays.

There is no single rule that every event type must have its own topic or that every event must share one topic. Design destinations around:

- Retention and replay needs.
- Number of consumers and subscription patterns.
- Security boundaries and access permissions.
- Throughput, partitioning, and ordering.
- Lifecycle and ownership.
- Retry, DLQ, and data classification policies.

Kafka typically uses topics for retained, partitioned record streams; consumer groups create independent subscriptions. RabbitMQ typically routes via exchanges to queues using bindings; queues represent places where messages wait for a group of consumers. Do not force both models into the same topology pattern.

Grouping multiple events onto one destination can make sense if they share security, retention, throughput, and ownership. Split destinations when load isolation, access control, or lifecycles diverge. Avoid both extremes: one destination for everything and one destination per tiny detail.

## Anti-pattern: using the broker as a database or source of truth

A broker exists to deliver messages under its semantics. It does not replace a business database or an API for querying current state.

Kafka can retain logs for long periods and support replay within retention, yet compaction, retention policies, partitioning, and consumer offsets serve specific purposes. RabbitMQ queues primarily hold messages awaiting processing and typically remove them after acknowledgement. Do not design an application assuming every message will always be queryable like a business record.

Do not use a queue to answer "what state is this order in right now?" or "what is the current balance?". Query the data-owning module or an appropriate read model.

If long-term event history, auditing, or event sourcing is required, design an event store with proper schemas, transactions, retention, queries, and governance. Do not treat broker retention as an infinite historical storage guarantee.

## Anti-pattern: sending full entities or object graphs

Putting entire JPA entities, aggregates, or related data graphs into messages increases coupling and payload size. Consumers can start depending on internal fields outside any stable contract. Large payloads also inflate serialization, network traffic, broker storage, retry costs, and data exposure risks.

Events should contain a snapshot or the minimal data needed for the event's meaning and identified consumers. You can send an aggregate ID and essential attributes, though if consumers must call back to the producer for data, evaluate consistency and availability.

Do not send an object graph containing lazy proxies, cyclic references, or unnecessary sensitive data. Use dedicated event DTOs, versioned schemas, and explicit field definitions.

If a large payload is genuinely needed, consider storing the blob in object storage and passing a reference with clear access controls, checksum, content type, and retention. Ensure consumers can retrieve the blob within the processing window and keep access restricted.

## Anti-pattern: assuming exactly-once and skipping idempotency

Brokers can offer various delivery semantics, yet end-to-end exactly-once across a broker, database, and external APIs is demanding to achieve. A consumer may commit to the database successfully and then lose its acknowledgement; the broker will redeliver the message. A producer may send successfully without receiving confirmation; retries can introduce duplicates.

Therefore, consumers need idempotency:

- Stable event IDs across retries and replays.
- Unique constraints keyed by consumer and event ID.
- Recording processed events in the same transaction as database side effects.
- Business keys preventing duplicate entity creation.
- Idempotency keys for external APIs.
- An outbox for subsequent events to publish.

Do not rely on redelivered flags, offsets, or broker message IDs as business identifiers when contracts need a single event ID spanning multiple publishes and transports.

A message delivered once at one broker layer does not mean the overall business effect happens once. Design consumers to be duplicate-safe.

## Anti-pattern: relying on global ordering

Many systems need per-aggregate event ordering, yet brokers typically guarantee ordering only within narrow scopes.

Kafka guarantees record order within a single partition; there is no global order across partitions. A RabbitMQ queue can deliver messages to multiple consumers and finish out of enqueue order during parallel processing or redeliveries.

If every consumer had to see a single global order, the design could bottleneck on one partition or a single consumer.

Instead:
- Determine whether ordering is needed per aggregate, per tenant, or system-wide.
- Use aggregate ID as the Kafka key when events for the same aggregate must land on one partition.
- Use aggregate version/sequence to detect stale events or gaps.
- Serialize processing by key when business rules demand it.
- Do not rely on timestamps alone to infer causal order.

When events are independent, allow parallel processing and avoid imposing artificial ordering.

## Anti-pattern: infinite retries and no quarantine

Retries cannot fix malformed payloads, unsupported schemas, authorization failures, or changed business invariants. Infinite retries tie up workers, flood logs/alerts, grow queues, and delay valid messages.

Classify errors:

| Error type | Appropriate handling |
|---|---|
| Transient network/database errors | Retry with backoff, jitter, and limits |
| Downstream rate limits | Honor retry-after and throttle |
| Incompatible schema | Quarantine, upgrade consumer, or upcast |
| Invalid payload | Reject/DLQ and investigate producer |
| Authorization failure | Reject and audit |
| Business rule no longer valid | Reconcile or run a correction workflow |

DLQs need an owner, alerts, retention, and a redrive procedure. Redrives must preserve event IDs, maintain idempotency, and check business state. Do not blindly replay an entire DLQ after deploying a fix if it holds multiple unrelated error categories.

## Anti-pattern: unprotected dual-writes to database and broker

A common pattern:

~~~java
@Transactional
public void confirmOrder(UUID orderId) {
    orderRepository.markConfirmed(orderId);
    rabbitTemplate.convertAndSend(
        "orders.exchange",
        "order.confirmed",
        new OrderConfirmed(orderId)
    );
}
~~~

The database and broker do not automatically participate in the same local transaction. If the database commits while publishing fails, consumers never receive the event. If the broker receives the message while the database rolls back or acknowledgement is ambiguous, consumers can process an event that does not match committed state.

Do not solve this merely by putting both calls inside one `@Transactional` method. A database transaction manager does not guarantee atomicity with a broker unless a true distributed transaction is configured with its accompanying trade-offs.

When event loss is unacceptable, consider a transactional outbox: persist business changes and an outbox record in the same database transaction; a relay publishes records after commit and updates status based on send results. Consumers still need idempotency because the relay may resend.

In Spring Modulith, the Event Publication Registry tracks publications for managed listeners. Persistence and externalization mechanisms must be configured according to requirements; do not assume the registry automatically replaces every outbox or guarantees end-to-end exactly-once.

## Anti-pattern: using a broker to bypass module design

If module A is not permitted to access module B's repository, putting a broker between them does not automatically fix the bad dependency. It merely shifts the dependency into schemas, topics, routing, credentials, and consumer lifecycles.

In a modular monolith, publish a public API or application event at the module boundary. Use Spring Modulith's architectural verification tools to catch invalid dependencies.

If two modules must share data, establish which module owns the data and define the access contract. Do not let both write to the same database table and use events to notify afterward. If a module needs a snapshot, publish an event with clearly published data or expose a controlled read API.

A broker is no substitute for designing bounded contexts, ownership, or transaction boundaries.

## Anti-pattern: hype-driven technology selection

Kafka and RabbitMQ have different operational models. Choose technology based on requirements:

| Need | Consideration |
|---|---|
| Retained record log, offset-based replay, multiple consumer groups | Kafka or an equivalent log platform |
| Work queues, exchange/binding routing, acknowledgements, and DLQs | RabbitMQ or an equivalent queue broker |
| Internal communication within the same `ApplicationContext` | Spring application events |
| Synchronous capability calls between modules | Module public API |
| Calling independent services needing an immediate response | HTTP/gRPC |
| Storing business state and querying current data | Database/read model |
| Streaming database changes to external systems | CDC or outbox depending on requirements |

Do not pick Kafka just to dispatch a small task to a worker when queue semantics are simpler. Do not pick RabbitMQ as a long-term event log when replay/retention/partition semantics better suit a log platform.

Also avoid running multiple brokers simultaneously unless the benefits outweigh the cost of expertise, security, monitoring, backups, upgrades, and incident response.

## When is a broker truly worth using?

A broker is usually worthwhile when one or more of the following are genuine requirements:

- Producers and consumers run in separate processes or organizations.
- Consumers may go offline temporarily while messages must be retained.
- Producers must proceed without waiting for consumers to finish.
- One event must be distributed to multiple independent consumers.
- Load buffering is required to decouple producer and consumer rates.
- Policy-governed retention/replay is needed for recovery or rebuilds.
- The system needs to scale consumers independently.
- A governed integration protocol with schemas, ACLs, and observability is required.

Even when a broker is needed, externalize only events with clear integration purposes. Not every internal application event needs to pass through a broker.

## Decision matrix for choosing communication mechanisms

Use these questions to guide decisions:

| Question | If yes | Appropriate direction |
|---|---|---|
| Does the caller need an immediate result to continue? | Yes | Public API or HTTP/gRPC |
| Are both components in the same `ApplicationContext`? | Yes | Public API or internal application event |
| Can the consumer be offline yet still needs missed messages? | Yes | Broker with durability and retry policies |
| Do multiple independent systems need the same event? | Yes | Broker with separate subscriptions/queues |
| Is long-term business history needed for querying and replay? | Yes | Purpose-built event store/archive |
| Simply forwarding DB changes downstream? | Yes | Outbox or CDC matching semantics |
| Just a simple background task within one application? | Yes | Internal executor/job queue if sufficient |

Do not treat the table as an absolute law. Factor in security, latency, throughput, availability, ordering, consistency, and organizational operational capacity.

## Designing broker boundaries when justified

Once you decide to use a broker, define contracts and ownership explicitly:

- Producers own event types and schemas.
- Consumers own processing logic and idempotency.
- Destinations have owners, retention, and security policies.
- Event IDs remain stable across retries and replays.
- Schemas have versioning and compatibility policies.
- Retries have bounds, backoff, and quarantine.
- Ordering is defined by partition/key or queue semantics.
- Consumers enforce capacity, backpressure, and graceful shutdown.
- Dashboards track backlogs, lag, publish failures, and processing failures.
- Runbooks cover replay, DLQ redrive, and incident response.

Do not let broker topology become an undocumented hidden API. Topics, exchanges, queues, routing keys, consumer groups, headers, and schemas are all part of the integration contract.

## Selective broker integration with Spring Modulith

Spring Modulith helps organize modules and application events inside an application. You can use internal events to decouple producers from listeners, then externalize only selected events to external systems.

A sensible flow:

~~~mermaid
flowchart TD
    A[Orders module] --> B[Publish internal application event]
    B --> C[Internal module listeners]
    B --> D[Selected externalization adapter]
    D --> E[Transactional publication/outbox mechanism]
    E --> F[Broker]
    F --> G[External consumer]
~~~

Key points to keep in mind:

- Use public APIs when synchronous results are required.
- Use internal application events when other modules react to occurred changes.
- Apply externalization only to events with consumers outside the application.
- The Event Publication Registry tracks publications per listener; it is not a general-purpose event store.
- Outbox/relays and broker delivery require idempotency, retries, and observability.
- Do not let external consumers depend on internal classes of the producer module; publish stable wire contracts.

If the application does not yet need process separation, keep events internal. When a consumer needs independent scaling or deployment, externalize that specific event and re-verify transactions, schemas, security, and operational readiness.

## Roadmap for removing unnecessary brokers

If a system already routes through a broker between in-process modules, do not tear it out before understanding consumers and side effects.

A controlled migration roadmap:

1. Inventory producers, consumers, destinations, routing, and side effects of the flow.
2. Identify which consumers run inside the same application and which are external.
3. Classify flows into synchronous responses, internal events, or durable broker delivery.
4. Expose the corresponding module API or internal application event.
5. Migrate one consumer at a time, preserving equivalent behavior.
6. Compare results between the old and new paths in testing/canary environments.
7. Stop publishing to the broker after confirming no dependent consumers remain.
8. Wait out backlogs and retention/replay windows while finishing consumer migration.
9. Revoke ACLs, remove unused destinations, and update runbooks.
10. Monitor latency, errors, and side effects after removing the broker.

If both paths must run in parallel during transition, avoid letting both produce side effects. Use non-writing shadow processing or shared idempotency/business keys to guard against duplicates.

Do not delete topics/queues before verifying zero active consumers, zero pending messages, and no remaining audit requirements.

## Testing to uncover broker overuse and risks

Tests must do more than verify a message can be sent. They should prove the chosen mechanism meets requirements without introducing unintended coupling.

| Check | Question to answer |
|---|---|
| Module test | Can modules work through public APIs without needing a broker? |
| Application event test | Do internal listeners receive the right events and process post-commit? |
| Architecture test | Do inter-module dependencies respect boundaries? |
| Contract test | Do producers and consumers agree on schemas/versions? |
| Broker integration test | Do routing, acknowledgements, retries, and DLQs behave properly? |
| Failure test | Does a broker outage break flows that do not need a broker? |
| Duplicate test | Are consumers idempotent under redelivery/replay? |
| Load test | Can the broker and consumers sustain target throughput/backpressure? |
| Security test | Do producers/consumers access only granted destinations? |
| Recovery test | Can replays and reconciliation run without duplicating side effects? |

If an internal unit test has to spin up Kafka just to invoke a service, that is a sign to revisit test boundaries and dependency injection. Conversely, if the test targets externalization, a real broker or equivalent container is warranted.

## Operational metrics to monitor

Even when a broker is used in the right places, cost and reliability must be managed:

- Publish latency and publish failure rate.
- Consumer lag or queue depth.
- Message age and oldest pending age.
- Retry counts, redeliveries, and DLQ volume.
- Skipped duplicates and idempotency conflicts.
- Serialization/schema errors.
- Broker availability, disk, memory, network, and replication health.
- Consumer throughput, processing latency, and downstream errors.
- Number of destinations, consumer groups, and policies lacking an owner.

Do not use event IDs or aggregate IDs as metric labels due to high cardinality. Keep them in structured logs and traces to investigate specific events.

If a broker serves only simple internal communication while noticeably raising operational cost, latency, and error counts, re-evaluate architectural benefits against module APIs or internal application events.

## Checklist before introducing a broker to a new flow

1. Do the producer and consumer truly run in independent processes or operational domains?
2. Is there a clear requirement for asynchrony, buffering, durability, fan-out, or replay?
3. Why are a module API or internal application event insufficient?
4. Who owns the event contract, schema, and destination?
5. Are consumers idempotent and duplicate-tolerant?
6. At what scope is ordering required?
7. Are retry, DLQ, retention, and replay policies defined?
8. Are dual-writes protected by an outbox or equivalent mechanism?
9. Have security, ACLs, secrets, and sensitive data been designed?
10. Are monitoring, alerts, runbooks, and operational capacity ready?
11. Is the broker cost proportional to the flow's benefits?
12. Is there a way to test and rehearse broker outages and recovery?

Broker overuse turns a simple call into a distributed workflow with extra failure points, states, and operational overhead. In Spring Modulith, start with module public APIs and internal application events; externalize through a broker only when process boundaries, durable delivery, buffering, fan-out, or replay are needed. When each flow has clear goals, contracts, ownership, and operational policies, a broker becomes purposeful supporting infrastructure instead of unnecessary complexity.

## References

- Spring Modulith Reference — Application Events: https://docs.spring.io/spring-modulith/reference/events.html
- Spring Modulith Reference — Application Module Structure: https://docs.spring.io/spring-modulith/reference/fundamentals.html
- Apache Kafka Documentation — Design and Concepts: https://kafka.apache.org/documentation/
- RabbitMQ Documentation — AMQP Concepts: https://www.rabbitmq.com/tutorials/amqp-concepts
- Enterprise Integration Patterns — Messaging Patterns: https://www.enterpriseintegrationpatterns.com/
