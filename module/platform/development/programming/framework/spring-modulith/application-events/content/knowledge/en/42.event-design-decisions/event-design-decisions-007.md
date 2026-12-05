# Choosing a Broker for Application Events

When Spring Modulith modules need to exchange messages asynchronously across application boundaries or with external systems, a broker can decouple producers from consumers, buffer messages during consumer downtime, and distribute events to multiple processing groups. However, Kafka, RabbitMQ, and managed messaging services solve different problems. Choosing a broker based solely on raw speed, popularity, or team familiarity can lead to overly complex topologies, high operational costs, or semantics misaligned with business needs.

With `SPRING_MODULITH_APPLICATION_EVENTS`, the broker decision should start from how modules communicate, requirements for retaining/replaying events, ordering, consumer count, latency, recoverability, and operational capability. Spring Modulith provides the application event model and externalization adapters such as AMQP/Kafka via corresponding dependencies; the broker is delivery infrastructure outside the application context. Not every application event needs externalization: internal listeners may suffice when publisher and consumers live in the same application and no distributed queue is needed.

## 1. Define the problem before choosing technology

A broker does not decide which events carry business meaning, which consumers are authorized to read them, or when a side effect counts as complete. Those decisions must come first.

Describe the flow you need to support with these questions:

- Are producer and consumer in the same application process or separate services?
- Can consumers go offline temporarily while the producer keeps emitting events?
- Must messages be retained long term so new consumers can catch up or rebuild read models?
- Does a single event need to be delivered as a copy to multiple independent consumer groups, or do multiple instances merely share work?
- Do you need global ordering, per-aggregate ordering, per-partition ordering, or no ordering?
- Is the load steady, bursty, large-batch, or composed of many small messages?
- Do consumers need flexible routing by event type, routing key, and headers, or simply reading a stream?
- Are retries, dead-lettering, delayed delivery, priority, or request/reply required?
- Who will operate the broker, monitor backlogs, upgrade, back up, and handle incidents?
- Are there requirements around data residency, encryption, tenant isolation, or managed services?

The output of this step should be a set of verifiable requirements—for example: "the billing consumer must receive every `OrderCompleted`, process within 30 seconds at p99, tolerate 20 minutes of downtime without losing messages, and preserve per-order ordering." Requirements like this let you compare brokers far more concretely than generic statements like "needs high throughput."

## 2. Do you actually need a broker?

If publisher and listeners live in the same Spring Modulith application, internal application events may meet the need. Modules emit events via `ApplicationEventPublisher`; listeners in the application context receive them per Spring/Spring Modulith configuration. This approach is simple, requires no extra broker operations, and fits when modules share a deployment lifecycle.

A broker becomes valuable when you need one or more of the following capabilities:

- Producer and consumers deploy, scale, or restart independently.
- Consumers can be offline while messages remain stored in the broker.
- Multiple applications need to receive events across network boundaries.
- Fan-out to independent queues/topics is required.
- Retention and replay following broker or event platform semantics are required.
- Pacing between producers and consumers via queues, partitions, or backpressure is needed.
- Integration with the organization's existing messaging ecosystem is required.

Do not externalize every internal event merely to be "ready to scale." A broker introduces network hops, serialization, schema evolution, credentials, ACLs, monitoring, and new failure modes. If the need is simply decoupling responsibilities between two modules inside one application, internal listeners are usually easier to operate.

## 3. Distinguish broker, exchange/topic, queue, and consumer group

These concepts vary across systems and must be clear before designing a topology:

| Concept | Role |
| --- | --- |
| Broker | Infrastructure that receives, stores, or routes messages and manages consumer connections |
| Topic/stream | Named message stream, typically read via offsets or subscriptions |
| Exchange | Publish entry point that routes messages according to exchange type, bindings, and routing keys in AMQP |
| Queue | Storage holding messages awaiting consumers; multiple consumers can compete on the same queue |
| Consumer group | Group of consumers sharing the work of reading a topic/partitions in Kafka |
| Subscription | Message-receiving relationship for a consumer or consumer group per platform semantics |
| Partition | Ordered segment within a Kafka topic, serving as the unit of parallel distribution within a consumer group |
| Offset/cursor | Read position within a partition or stream |
| Acknowledgement/commit | Signal confirming receipt/processing progress per broker semantics |

An event processed by multiple independent consumers needs an independent delivery path per group. In RabbitMQ, you typically create a separate queue per group and bind those queues to an exchange. In Kafka, you typically create a separate consumer group for each application needing to read the whole topic. When multiple instances of the same group need to share load, they share the respective queue or group.

Do not confuse "multiple consumers reading" with "every consumer receives a copy." Consumers in the same RabbitMQ queue or Kafka consumer group generally split messages/partitions among themselves. For fan-out, use independent queues or groups.

## 4. What problems do Kafka and RabbitMQ solve?

Kafka is an event streaming platform built around topics, partitions, and logs with retention. RabbitMQ is a message broker supporting AMQP, exchanges, bindings, and queues with rich routing styles. Both can deliver application events, yet their operational models and how consumers evolve differ.

| Criterion | Apache Kafka | RabbitMQ (AMQP 0-9-1) |
| --- | --- | --- |
| Primary model | Distributed commit log/event stream | Message broker with exchanges and queues |
| Routing | Topic, partition key, and consumer subscriptions | Exchange type, bindings, routing keys/headers |
| Message retention | Time/size-based retention; consumers read by offset | Queues hold messages until acked, TTL expires, or handled per policy |
| Replay | Re-read records still within retention via offset/group | New queues do not receive messages published before the queue/binding existed; replay needs a separate source or redesign |
| Ordering | Guaranteed within a single partition | Queues preserve enqueue order, though concurrency/requeue/acks can vary completion order |
| Fan-out | Separate consumer groups read the same topic | Multiple queues bound to the same exchange receive copies |
| Consumer scaling | Partitions bound parallelism within one group | Competing consumers on a queue; concurrency/prefetch govern distribution |
| Routing flexibility | Primarily topic/key plus consumer-side filtering | Direct, topic, fanout, headers exchanges and bindings |
| Request/reply and task queues | Possible to build, but requires extra design | Queue, routing, and reply patterns are more natural |
| Suited workloads | Event streams, multiple consumers, replay, analytics, and data pipelines | Task/message routing, command queues, work distribution, and AMQP integration |
| Operations | Manage clusters, partitions, replication, retention, consumer lag | Manage queues, exchanges, bindings, quorum/replication, memory/disk, and unacked messages |

This is a model-level comparison. Real-world performance, latency, and durability depend on cluster configuration, queue/replication types, batching, payloads, storage, networking, and how applications consume. Do not conclude one broker is always faster than the other without benchmarking comparable workloads.

## 5. When should you choose Kafka?

Kafka usually fits when events are treated as a re-readable data stream over a retention window, with multiple independent consumers and partition-based scaling.

Signs it fits:

- One event must be read independently by multiple applications, each tracking its own progress.
- New consumers need to replay records still within retention to build read models.
- Analytics pipelines, stream processing, or multi-system data integration exist.
- High throughput with workloads partitionable by key.
- Events must be retained as a log for a defined window.
- The team already has Kafka operational capability or uses managed Kafka.

For example, `orders.events` carries `OrderPlaced`, `OrderCompleted`, and `OrderCancelled`. Consumers `billing`, `analytics`, and `shipping` use distinct group IDs. Each group tracks independent offsets; a new consumer can start from a chosen offset while records remain in retention.

### Partition keys and ordering

If per-order ordering is needed, producers typically use `orderId` as the key so events for the same order land in the same partition. Kafka guarantees record ordering within a single partition, not global ordering across partitions.

Partition count caps read parallelism for a single consumer group. If a topic has 8 partitions, adding 20 consumer instances to the same group does not create 20 parallel partition readers. Some instances will sit idle with no partitions assigned once stabilized.

Choosing a key balances ordering against load distribution. Keys with too few distinct values create hot partitions; random keys spread load evenly but lose per-aggregate ordering. When changing partition counts, re-evaluate key distribution and ordering semantics between old and new data.

### Replay and retention

Kafka lets consumers re-read records still present in retention. `auto.offset.reset=earliest` applies only when a group has no valid committed offset; it does not restore expired records. If consumers need history beyond topic retention, use an event store, object storage, snapshots, or another data source.

Kafka fits replay well, yet does not automatically turn every topic into an immutable event store. Retention, compaction, deletion policies, and access controls govern what remains readable. Choose policies aligned with your goal: full replay, keeping the latest state per key, or time-bounded retention.

## 6. When should you choose RabbitMQ?

RabbitMQ usually fits when an application needs flexible message routing to queues, distributing work across workers, async task processing, or AMQP integration.

Signs it fits:

- Routing by routing keys, patterns, or headers is needed.
- An event must fan out to multiple independent queues.
- Workloads lean toward task/message delivery and per-message acknowledgement rather than long-term stream replay.
- Dedicated queues with per-workload retry, TTL, dead-letter, or priority policies are needed.
- Existing AMQP clients, a RabbitMQ cluster, or managed RabbitMQ are already in place.
- The team benefits from an exchange/queue model that expresses concrete routing flows clearly.

For example, a topic exchange `orders.events` receives routing key `order.completed`. Queue `billing.order-events` binds `order.completed`; queue `analytics.order-events` binds `order.#`; queue `shipping.order-completed` binds `order.completed`. Each queue has its own consumers and processing policies.

### Exchange types and routing

| Exchange type | Rule | Use case |
| --- | --- | --- |
| Direct | Routing key matches binding key exactly | Dispatching by specific event type or job type |
| Topic | Routing key matches patterns with `*` and `#` | Hierarchical routing such as `order.*` or `order.#` |
| Fanout | Sends to all bound queues, ignoring routing key | Broadcasting the same message to multiple consumer groups |
| Headers | Routes based on message headers and binding arguments | Conditional routing driven by metadata |

An exchange does not store messages. A new queue created after messages have already passed through an exchange will not receive those older messages. If a new consumer needs backfill, provide a separate replay source or different storage design.

### Acknowledgements, prefetch, and queues

RabbitMQ queues hold messages until handled per acknowledgement and policy. Acking too early risks losing redelivery if the database has not committed yet. Acking too late or hanging consumers increases unacked message counts.

Prefetch limits how many unacked messages are dispatched ahead to a consumer/channel. Prefetch set too high lets one consumer hoard messages and skews load balance; too low reduces throughput due to round-trip overhead. Measure against processing duration and payload size.

If messages must survive broker restarts, evaluate durable exchanges/queues, persistent messages, publisher confirms, and appropriate queue/replication types. A durable exchange preserves only exchange metadata; it does not store messages in place of a queue.

## 7. Other options: managed messaging and cloud services

Not every organization needs to self-host Kafka or RabbitMQ. Managed services reduce cluster management, patching, backups, and capacity operations, yet require evaluating lock-in, feature limits, throughput/storage pricing, and integration capabilities.

| Service category | Common strengths | What to verify |
| --- | --- | --- |
| Managed Kafka | Preserves topic/partition/consumer-group model while reducing cluster ops | Retention, partition quotas, replication, network costs, and compatibility |
| Managed RabbitMQ | Preserves AMQP exchange/queue and routing model | Plugins/queue types, connection limits, HA, policies, and throughput pricing |
| Cloud queue service | Managed queues with IAM and cloud service integration | FIFO/ordering scope, deduplication windows, visibility timeouts, DLQ, and quotas |
| Cloud pub/sub | Managed fan-out and subscriptions | Ordering keys, retention/replay, delivery guarantees, and subscription semantics |
| NATS/JetStream | Lightweight messaging, subject-based routing; JetStream adds persistence/streaming | Durability, replay, clustering, consumer model, and operational readiness |

Specific service names and semantics depend on the provider. Never pick based on "serverless" or "managed" labels without checking limits on retention, ordering, redelivery, quotas, deployment regions, and incident handling.

## 8. Decision table by business requirements

The following table helps narrow initial choices; it does not replace benchmarks or real infrastructure evaluations.

| Primary requirement | Initial choice direction | Reason |
| --- | --- | --- |
| Multiple independent consumers needing stream replay | Kafka or managed Kafka | Consumer groups maintain separate offsets and re-read records in retention |
| Multi-pattern and queue-based routing | RabbitMQ | Exchanges/bindings express routing directly |
| Workers processing tasks with per-message ack | RabbitMQ or cloud queue | Queues and acknowledgements are a natural fit |
| Multi-stage data/analytics pipelines | Kafka or streaming platform | Logs, partitions, retention, and stream processing ecosystem |
| Broadcast to multiple apps with independent pace | Separate Kafka groups or separate RabbitMQ queues | Each group/queue gets an independent copy |
| Consumers need new messages, no replay needed | RabbitMQ or cloud queue | Simple queue delivery may suffice |
| Per-aggregate ordering required | Kafka keyed by aggregate; or controlled queue/consumer serialization | Ordering is preserved within a specific scope |
| Per-task delayed delivery/TTL/priority | RabbitMQ or queue service with direct support | Queue policies can express these requirements |
| Team already operates a stable platform | Prefer the existing platform if it meets requirements | Reduces technology sprawl, cost, and fragmented operations |
| Events only travel between modules in one process | No broker needed yet | Internal application events are simpler |

## 9. Building a weighted decision matrix

When multiple choices are viable, score them against your organization's priorities. Weights must reflect real importance; scores are not universal benchmarks across all systems.

For example, a team needing long-term replay, many independent consumers, and high throughput might use these weights:

| Criterion | Example weight | Evaluation question |
| --- | ---: | --- |
| Replay/retention | 20% | Can new consumers re-read required history? |
| Ordering | 15% | Is ordering preserved within aggregate/partition scope? |
| Fan-out/consumer isolation | 15% | Does each consumer have independent progress and retries? |
| Throughput/latency | 15% | Does it meet load and SLOs with realistic payloads? |
| Routing | 10% | Can it express required routing rules? |
| Reliability/recovery | 10% | Are replication, acks/confirms, DLQs, and recovery workflows suitable? |
| Operations/skills | 10% | Can the team operate it and handle incidents? |
| Cost/compliance | 5% | Do pricing and data residency requirements align? |

You can score each broker from 1 to 5 per criterion, multiply by weights, and compare totals. However, a mandatory requirement cannot be compensated by high scores elsewhere. For example, if a broker fails a data residency requirement, eliminate it regardless of total score.

Before scoring, classify criteria into:

- **Must-have:** failing this disqualifies the option.
- **Should-have:** high value, though workarounds may exist.
- **Nice-to-have:** convenience or minor cost savings only.

## 10. Evaluating delivery semantics and reliability

A broker does not guarantee that the entire end-to-end workflow executes exactly once. Examine each stage separately:

- Does the publisher know whether the broker received the message?
- Is the message persisted durably before the broker acknowledges?
- When does the consumer ack or commit its offset?
- If the consumer commits its database and crashes before acking, can the message be redelivered?
- If the broker acks before the database commits, what happens when the consumer crashes?
- Can retries produce duplicate side effects?

Common mechanisms:

| Mechanism | Guarantee/scope |
| --- | --- |
| Publisher confirm (AMQP) | Confirms the broker handled the publish per confirm semantics; does not prove consumer processing |
| Mandatory/return (AMQP) | Detects messages that cannot route to any queue per configuration |
| Consumer acknowledgement (AMQP) | Consumer confirms message handling so the broker removes it from the queue per semantics |
| Kafka offset commit | Records consumer progress in a partition; not automatically atomic with external databases |
| Kafka producer idempotence | Reduces duplicates from producer retries within Kafka semantics; does not make arbitrary DB side effects exactly-once |
| Transactional outbox | Records business changes and publish intent in one DB transaction; relays can still send duplicates |
| Inbox/idempotency | Prevents consumers from applying the same event or business operation multiple times |

With Spring Modulith, the Event Publication Registry tracks publications to listeners and supports detecting/recovering incomplete publications per configuration. It helps manage event delivery without turning the database, broker, and external APIs into one distributed transaction. Choose a persistent registry when recovery across restarts is required and design listeners to be idempotent.

## 11. Transaction boundaries and externalization in Spring Modulith

Publishers should emit events in the business transaction so events reflect changes committed as designed. Transaction-bound listeners can run after commit; externalization adapters forward selected events to a broker per installed dependencies and configuration.

Example:

```java
@Externalized("orders.events::order.completed")
public record OrderCompleted(
        UUID eventId,
        UUID orderId,
        Instant completedAt,
        int schemaVersion
) {}
```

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
                UUID.randomUUID(),
                orderId,
                Instant.now(),
                1
        ));
    }
}
```

This example uses the annotation to illustrate an event marked for externalization; how targets, routing keys, or message keys are mapped depends on the adapter and Spring Modulith version. For AMQP, targets can specify exchange and routing key per adapter configuration; for Kafka, topic/key mapping follows the corresponding adapter. Do not apply a single target syntax across every broker without checking documentation for the exact version in use.

Commonly considered dependencies include the corresponding Spring Modulith externalization artifacts and the Spring AMQP/Kafka integration chosen by the project. Manage versions using a compatible Spring Boot/Spring Modulith BOM. Do not add multiple adapters simultaneously just because you can; each adapter brings its own configuration, schemas, monitoring, and semantics.

## 12. Brokers do not replace event contracts and schema versioning

Whether you choose Kafka or RabbitMQ, consumers still need to understand the payload. Brokers transport bytes/messages; they do not automatically guarantee compatible field meanings.

An integration event should have:

- A stable event type.
- An explicit schema version or schema identifier.
- An event ID for deduplication.
- Aggregate/business IDs and sequence numbers if ordering is needed.
- Timestamps with documented semantics.
- Correlation/causation metadata when tracing workflows.
- Required/optional field rules, nullability rules, and enum evolution rules.

With multiple independent producers/consumers, consider JSON Schema, Avro, Protobuf, or a schema registry. Verify backward/forward compatibility against consumer deployment patterns and source retention. A new consumer may read payloads that are months old; keep fixtures for every version still eligible for replay.

Do not directly serialize JPA entities or internal objects whose structure tracks persistence changes. Create integration DTOs representing the public contract. A broker does not eliminate coupling to internal classes if the payload still depends on implementation details.

## 13. Choosing a broker based on ordering requirements

Ordering is one of the criteria with the greatest impact on topology.

### Per-aggregate ordering

If only events for the same order must be processed in order, Kafka can use `orderId` as the partition key. With RabbitMQ, processing can be serialized per queue/key or partitioned via topology; multiple competing consumers on one queue can cause completion order to differ from enqueue order.

### Global ordering

Global ordering typically limits parallelism and throughput. If the business truly requires a single total order across all events, justify why and evaluate the cost. Often a per-aggregate sequence or a process manager suffices without global ordering across the entire system.

### Late or out-of-order events

Regardless of broker ordering guarantees, retries, replays, multiple sources, and parallel processing can still alter completion order. Consumers should use sequences/versions to detect stale events or gaps when required by business rules. Timestamps are not a reliable sequence.

## 14. Choosing a broker based on fan-out and isolation

If one event must be received by multiple independent consumers, ensure one consumer's progress and errors do not block another.

With Kafka, each application gets its own consumer group and reads the same topic at its own offset. With RabbitMQ, each consumer group gets its own queue bound to the exchange. Never let two independent systems share a single Kafka group or RabbitMQ queue if both need to receive every event.

Consider:

- Do consumers need to filter events by type?
- Do consumers have different throughput rates and SLOs?
- Do consumers have different retention/replay windows?
- Can one failing consumer's backlog impact other groups?
- Are per-team or per-tenant read permissions required?
- Must data be deleted or retained per subscription?

Independent fan-out typically increases storage because messages are held per subscription/queue or across lagging consumer offsets. Factor storage cost by consumer count and retention duration.

## 15. Choosing a broker based on retries and dead-lettering

Retry policies must classify transient errors, permanent errors, and unknown outcomes. Never retry every exception infinitely.

| Need | Kafka | RabbitMQ |
| --- | --- | --- |
| Short retries | Consumer retry/backoff or pause by design | Controlled requeue or retry queue |
| Delayed retries | Retry topic/destination or scheduler | TTL/delayed queue if supported by plugin/configuration |
| Poison event isolation | Dead-letter topic/DLT or quarantine topic | Dead-letter exchange/queue |
| Replay | Re-read offset/records within retention | Re-publish from DLQ or dedicated archive/replay source |
| Ordering during retries | Can affect partition ordering depending on strategy | Requeueing can alter observed ordering |

Retry mechanisms can amplify load and trigger retry storms. Use max attempt caps, exponential backoff, jitter, time bounds, and DLQs/quarantine. For events with external side effects, check state before retrying or use a stable idempotency key.

## 16. Security and data governance

A broker is an infrastructure boundary typically accessed by multiple services. Protect transit, storage, and read access:

- TLS for producer/consumer connections to the broker.
- Distinct authentication per service or workload identity.
- ACLs restricting publish/consume per topic, exchange, queue, and virtual host.
- Encryption at rest per broker/managed service capabilities.
- Secret rotation and never logging credentials in configs or logs.
- Data classification and data minimization in payloads.
- Retention aligned with purpose, privacy, and audit obligations.
- Access controls over dashboards, message browsers, DLQs, and backups.
- Avoid putting PII into routing keys, topic names, metric labels, or logs unnecessarily.

Tokens or customer references can still count as pseudonymous data if systems can link them back to individuals. Do not treat replacing an email with a UUID as complete anonymization. Consumers should receive only the fields needed for their purpose.

## 17. Operations and team capability

A technically strong broker that the team cannot safely operate remains a risky choice. Evaluate total cost of ownership:

- Cluster deployment, upgrades, patching, and capacity planning.
- Replication, failover, backups, and disaster recovery.
- Monitoring for broker, queues/topics, partitions, and consumers.
- Alerts for backlog, oldest message age, lag, unacked counts, DLQs, and incomplete publications.
- On-call rotation, runbooks, replay procedures, and poison-event handling.
- Schema management, ACLs, credentials, and data retention.
- Compute, storage, network, cross-zone/region transfer, and managed service costs.
- Developer tooling, local development, and integration testing capabilities.

Managed services reduce part of infrastructure operations, yet do not eliminate responsibility for consumer design, schemas, retries, idempotency, and alerts. Teams must still understand service semantics and quota limits.

If your organization already operates Kafka smoothly for analytics and stream processing, using Kafka for event integration can reduce technology sprawl. If an existing AMQP platform already handles routing, task queues, and on-call smoothly, RabbitMQ may be the simpler choice. Do not run two brokers for the same class of workload without a clear reason.

## 18. Local development and testing

Brokers must be tested at the level corresponding to the semantics your application relies on.

| Level | Objective | Tools/approach |
| --- | --- | --- |
| Unit tests | Publisher/consumer logic, mapping, and idempotency | Mock/fake dependencies, no broker needed |
| Spring integration tests | Application event dispatch and internal listeners | `@ApplicationModuleTest`, `Scenario`, or suitable test context |
| Adapter integration tests | Serialization, destination mapping, retry/ack | Testcontainers or a test broker environment |
| Contract tests | Schemas and compatibility between producer/consumer | Schema fixtures, registry compatibility checks |
| Load tests | Throughput, latency, backlog drain, and resource limits | Representative workloads and production-like environments |
| Failure tests | Broker outages, redelivery, rebalances, DLQs, and recovery | Controlled fault injection |

Unit tests cannot prove exchange routing or Kafka partitioning. Conversely, you do not need to spin up a broker for every logic test. Separating tests by goal keeps suites fast while reserving real infrastructure for verifying real semantics.

## 19. Integrating a broker with the Event Publication Registry

The Spring Modulith Event Publication Registry tracks publications to configured listeners and can help recover incomplete publications. When externalizing events, understand exactly how the adapter interacts with both the registry and the broker in the version you use.

Principles to uphold:

- Use a persistent registry if publication state must survive restarts.
- Do not mark a publication complete merely because the publisher called `publishEvent()`.
- Monitor serialization, connection, authorization, and routing errors separately.
- Verify behavior when the broker receives a message but the acknowledgement/confirm is lost.
- Design consumers to be idempotent because retries/resubmissions can redeliver.
- Use the registry's public API to inspect/resubmit incomplete publications.
- Do not treat the registry as a historical store for new consumers to replay all completed events.

The registry and the broker track two distinct states: publication to a listener may complete while downstream consumers have not finished processing, depending on where the adapter confirms delivery. Catalogs and monitoring should state explicitly which state is measured so "publication complete" is not mistaken for "all downstream business work complete."

## 20. Reference architectures for the two options

### Option A: Kafka for event streams

```mermaid
flowchart LR
    O[Spring Modulith orders] -->|externalize| K[(Kafka topic: orders.events)]
    K --> B[Billing group]
    K --> A[Analytics group]
    K --> S[Shipping group]
```

Each consumer group maintains its own offsets and progress. `orderId` can serve as the key to preserve event ordering within a partition. Retention must cover consumer offline windows and replay requirements.

### Option B: RabbitMQ for routing/queues

```mermaid
flowchart LR
    O[Spring Modulith orders] -->|publish| X{orders.events topic exchange}
    X -->|order.completed| QB[Billing queue]
    X -->|order.#| QA[Analytics queue]
    X -->|order.completed| QS[Shipping queue]
    QB --> B[Billing consumers]
    QA --> A[Analytics consumers]
    QS --> S[Shipping consumers]
```

Each group has its own queue, retries, and DLQ. Durable queues/persistent messages and publisher confirms must be configured as required; new queues do not retroactively receive messages published before the binding existed.

## 21. Anti-patterns when choosing a broker

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Choosing a broker purely from throughput benchmarks | Ignores routing, replay, operations, and real workloads | Evaluate against requirements and benchmark end-to-end |
| Using a broker for every application event | Adds needless complexity and failure modes | Keep events in-process when sufficient |
| Using Kafka as a simple task queue with no replay need | Unnecessary partition, offset, and consumer-group management | Consider RabbitMQ or a cloud queue |
| Using RabbitMQ as long-term event history | Queues do not automatically replay history for new subscriptions | Use an event store/streaming platform or a backfill source |
| Sharing a consumer group across apps needing copies | Apps split records among themselves | Dedicated group per independent consumer |
| Sharing a queue across consumers needing broadcast | Consumers compete for messages | Dedicated queues and bindings |
| Claiming end-to-end exactly-once | Database/provider side effects can still repeat | Inbox, idempotency keys, and clear transaction boundaries |
| Failing to define ordering scope | Scaling consumers breaks business sequences | Define keys/partitions/queues and explicit sequences |
| Infinite retries or immediate requeue | Retry storms and poison messages stall progress | Backoff, retry caps, DLQs/quarantine |
| Adding partitions/consumers without a capacity plan | Higher cost without higher throughput, or overloaded downstream | Measure bottlenecks and bound resources |
| Unmanaged schemas | New consumers fail to read older payloads | Version schemas and run contract tests |
| Treating the Event Publication Registry as an event store | New consumers lack required history for backfill | Choose a dedicated replay source |
| Running multiple brokers without boundaries | Fragmented operations, monitoring, and incidents | Standardize platforms unless clearly justified |

## 22. Decision and rollout process

When selecting a broker for an application event flow, follow these steps in order:

1. Identify publisher, consumers, deployment boundaries, and business objectives.
2. Decide whether internal application events suffice or externalization is needed.
3. Define retention, replay, fan-out, routing, ordering, latency, and throughput requirements.
4. Separate must-have requirements from preferences; eliminate options that violate constraints.
5. Compare Kafka, RabbitMQ, or managed messaging based on actual topology and semantics.
6. Assess team operational readiness, cost, security, data residency, and tooling.
7. Design event contracts, schema versions, event IDs, partition/routing keys, and idempotency.
8. Select the corresponding Spring Modulith adapter and manage dependencies with a compatible BOM.
9. Test transactions, externalization, serialization, redelivery, retries, DLQs, and broker recovery.
10. Load-test with realistic payloads, validating SLOs and downstream limits before production.
11. Prepare dashboards, alerts, runbooks, retention policies, and broker upgrade procedures.
12. Document the decision in an ADR and event catalog for consistent module/consumer adoption.

## 23. Documenting the broker decision with an ADR

A broker decision has long-term effects on event contracts, operations, and how consumers scale. Record it in an Architecture Decision Record (ADR) rather than leaving it in a chat thread.

An ADR should cover:

- **Context:** business flow, producer/consumers, and established requirements.
- **Decision drivers:** replay, ordering, fan-out, latency, throughput, routing, security, and operational capability.
- **Options considered:** internal application events, Kafka, RabbitMQ, and managed alternatives.
- **Decision:** chosen option and scope of applicability.
- **Consequences:** constraints, costs, operational impact, and accepted trade-offs.
- **Reliability model:** acknowledgements, retries, idempotency, DLQs, and recovery.
- **Migration/exit plan:** how to switch brokers or adapters if requirements change.

Do not mandate a single broker across an entire module if only one flow has special requirements. Different bounded contexts can make distinct choices, provided unnecessary fragmentation is avoided and ownership is clear.

Choosing a broker is a decision about how the system stores, routes, and delivers events under real load and failure conditions. When business requirements are translated into concrete criteria, Kafka/RabbitMQ semantics are properly understood, consumers implement idempotency and appropriate ordering, and operations are planned from the start, Spring Modulith can externalize application events while preserving module boundaries and business reliability.
