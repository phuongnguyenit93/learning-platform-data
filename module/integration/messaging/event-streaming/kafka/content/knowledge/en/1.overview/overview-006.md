# When to Use Kafka and When to Choose Another Solution

Apache Kafka is an event streaming platform suited for when a system needs to record durable event streams, handle high data volumes, allow multiple applications to consume independently, and support re-reading data over a period of time. However, Kafka is not the default choice for every communication between services. An HTTP API, a work queue, a database with an outbox, a managed pub/sub service, or a scheduling system can solve simpler problems with lower operational cost.

In the KAFKA module, you will learn how to build event streaming with Apache Kafka, understand topics, partitions, offsets, producers, consumer groups, replication, and KRaft; implement event streams using Java/Spring Kafka; handle retries, ordering, and transactions; integrate Kafka Connect/Streams; and monitor, optimize, and recover clusters. Before learning how to operate those components, you need to know when a Kafka architecture truly fits and when another solution should be chosen.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish event streaming from request-response, message queues, and simple pub/sub.
- Identify signs that Kafka brings clear value.
- Compare Kafka with HTTP/gRPC, RabbitMQ, managed queue/pub-sub services, Redis Streams, NATS, and CDC.
- Choose a solution based on data durability, replayability, fan-out, ordering, latency, throughput, and operational cost.
- Analyze a business scenario and propose an appropriate architecture.
- Recognize cases of overusing Kafka or using Kafka with the wrong model.

## 2. Start from the Communication Problem

Before selecting technology, answer the question: what do the components in the system need to exchange?

There are three common communication patterns:

1. **Request-response:** one component calls another and needs the result to proceed. For example, an ordering API calls a tax calculation service and needs the tax amount immediately within the same request.
2. **Work queue:** one component hands a job to a worker for processing. Each job typically needs to be received and acknowledged as complete by one worker. For example, generating thumbnail images or sending an email.
3. **Event streaming:** one component publishes an event that has occurred; one or more other components independently decide to read, process, and potentially replay the event. For example, Order Service publishes OrderCreated so inventory, billing, analytics, and notifications can all use it.

Patterns can be combined within one system. An API can respond to a user over HTTP, write an event to an outbox within the same database transaction, and then a process emits the event to Kafka. You do not need to force all communication onto a single technology.

### 2.1. Kafka Provides an Event Log Model

Kafka stores records by topic and partition. Producers append records sequentially to a partition's log; each record has an offset. Consumers read records by offset and manage their read position through committed offsets.

Several characteristics differentiate Kafka from traditional queues:

- Records are retained according to retention or log compaction policies, not deleted merely because one consumer has read or acknowledged processing.
- Multiple consumer groups can read the same topic independently. Each group has its own offsets.
- A consumer group divides partitions among consumers within the group for parallel processing. Within a group, a partition is assigned to at most one consumer at a time.
- Ordering is guaranteed within each partition. If ordering per entity is needed, producers typically use a stable key so that entity's events go into the same partition.
- Consumers can re-read data still within the retention period by changing offsets or creating a new group.

For example, the orders topic contains order events. Order Service writes OrderCreated. Inventory Service, Billing Service, and Analytics Service are three distinct consumer groups. Each group can read the same event stream at its own pace; Billing Service reading a record does not make the record disappear before Analytics Service reads it.

~~~mermaid
flowchart LR
    P["Order Service<br/>Producer"] --> T[("Topic: orders")]
    T --> I["Inventory group"]
    T --> B["Billing group"]
    T --> A["Analytics group"]
    I --> IDB[("Inventory DB")]
    B --> BDB[("Billing DB")]
    A --> WH[("Analytics warehouse")]
~~~

Kafka fits this model because events can be shared across multiple systems, each system maintains its own processing pace, and data can be re-read during the retention window.

### 2.2. Work Queues Have a Different Lifecycle

In a traditional work queue, a message is typically delivered to one worker; after the worker acknowledges it, the message is removed from the queue. If the worker fails before acknowledging, the message can be redelivered. Brokers often provide features such as routing keys, priorities, delayed delivery, dead-letter queues, and per-message acknowledgement.

Kafka can be used to distribute work, but the processing mechanism differs. Consumers read by partition offset; committing an offset typically confirms progress over a slice of the log rather than deleting individual records. Retries and error handling must be designed alongside partition ordering, offset commits, retry topics, or corresponding mechanisms. Thus, if the core requirement is dispatching individual jobs, per-message acknowledgement, flexible routing, and per-job delay, a dedicated queue system may fit better.

## 3. When Is Kafka a Good Choice?

Kafka is usually worth considering when several of the following conditions appear together.

### 3.1. Continuous Event Streams and Significant Throughput

The system generates many events over extended periods, such as clickstreams, telemetry, transactions, device state, application logs, or business events. Kafka writes data to partition logs and scales processing capacity by increasing partitions, brokers, and parallel consumers.

There is no fixed records-per-second threshold for deciding to use Kafka. An application with a few hundred events per second may still need Kafka if replay and multiple consumers are critical. Conversely, millions of records per day do not automatically justify Kafka if there is only one simple task and no need to retain history.

Evaluate average and peak throughput, record size, partition count, retention duration, consumer group count, data growth rate, and target system capacity. Throughput should not be the sole criterion.

### 3.2. Multiple Systems Need to Use the Same Event

A single event can serve multiple purposes. For example, OrderCreated can be used by:

- Inventory Service to reserve stock.
- Payment Service to initiate payment.
- Notification Service to send notifications.
- Analytics Service to update reports.
- Fraud Detection to assess risk.

Consumer groups can be developed and deployed independently. The producer does not need to know who all the current consumers are. When a new consumer group is added, that group can read retained data in the topic according to its offset policy.

This is a major value of event streaming in a multi-service architecture: producers publish business events, while consuming systems remain decoupled in deployment schedule and processing speed.

### 3.3. Need to Re-read Data for Recovery or Building New Features

Replay is useful when:

- A consumer failed for several hours and needs to catch up.
- A new service needs to build state from past events.
- Processing logic was fixed and needs to be re-run over historical data.
- An analytics pipeline needs to regenerate data for a time range.
- A consumer group lost local state and needs to recover from the event stream.

Replay capability depends on retention, offsets, schemas, and the application's ability to handle repeated processing safely. Kafka does not retain data indefinitely by default. If records have expired past retention or been removed by compaction, consumers cannot replay the lost portion from that topic.

Also distinguish an event log from a business record-keeping archive. If legal or business rules require long-term retention, exact lookup, or tamper resistance, design dedicated archiving, backup, access control, and storage policies. Do not assume a Kafka topic is a compliant archive for every requirement.

### 3.4. Need to Decouple Producer from Consumer Processing Time

Producers can write events even when a consumer is temporarily paused, as long as the cluster can still accept writes per configuration. Consumers can process later at their own speed. This makes services less dependent on each other's instantaneous availability.

However, Kafka does not make downstream failures disappear on their own. If a consumer remains slower than the event emission rate for a long time, consumer lag and backlogged data will grow. You need alerts, sufficient processing capacity, and a plan for when backlogged data exceeds time or storage limits.

### 3.5. Need Ordering Per Entity

Kafka guarantees record ordering within a single partition. If all events for the same order are written to the same partition, consumers can observe them in the order written to that partition.

Example:

~~~text
key = orderId

OrderCreated(order-123)
PaymentAuthorized(order-123)
OrderPacked(order-123)
OrderShipped(order-123)
~~~

When records with the same key map consistently to one partition, their order is preserved in that partition. This is helpful for the state of an order, account, device, or any entity with a lifecycle.

Kafka does not provide global ordering across partitions. If a business requirement demands that all events across all customers follow a single global order, a single partition can create a bottleneck in throughput and parallelism. Define the exact scope of ordering required before designing keys and partitions.

### 3.6. Need Stream Processing and Ecosystem Integration

Kafka has an ecosystem suited for data streams: Kafka Connect supports source/sink connectors; Kafka Streams supports stream processing, joining, aggregation, and state management; Java/Spring Kafka applications can integrate directly with producers, consumers, and transactions.

When you need to move data from a database to multiple systems, CDC can stream database changes into Kafka. When you need to aggregate events over time windows or join multiple streams, Kafka Streams can reduce the need to build a stream processing engine from scratch.

This ecosystem is valuable when the organization genuinely needs long-lived data pipelines. If you only need a single API call or a small job, adding Kafka Connect, Streams, and schema infrastructure may introduce unnecessary overhead.

## 4. When Should You Choose Another Solution?

### 4.1. Need an Immediate Result Within the Same Request: HTTP or gRPC

If a service needs an answer to decide the response returned to the user, request-response is usually the most direct choice.

For example: Checkout Service needs to verify a shipping address or calculate shipping fees before returning the total amount. Calling HTTP/gRPC yields the result immediately, with straightforward timeouts, deadlines, and error handling.

Kafka is not a natural fit for synchronous request-response because producers write records and consumers process asynchronously. You can build request-reply over Kafka using correlation IDs, reply topics, and timeouts, but that pattern adds complexity and does not replace the benefits of a synchronous API when the caller truly needs an immediate answer.

Both models can be combined: a synchronous API handles the step requiring fast feedback, then emits an event for other services to process in the background.

### 4.2. Need a Task Queue with Per-Message Acknowledgement: RabbitMQ or a Queue Service

RabbitMQ or a managed queue service is usually a better fit when each message represents a job that one worker must pick up and acknowledge upon completion.

Examples: sending emails, generating thumbnails, processing PDF invoices, dispatching webhooks, or running a delayed task. Commonly important features include:

- Per-message acknowledgement.
- Routing by exchange, binding, or routing key.
- Priority or delayed delivery.
- Dead-letter exchange/queue.
- Limiting in-flight messages and coordinating workers.

Kafka can implement similar workflows, but requires designing retry topics, dead-letter topics, offset commits, and partition ordering. If the system primarily needs a work queue with rich dispatch rules, RabbitMQ or a queue service usually expresses the intent more cleanly.

### 4.3. Want a Managed Queue Without Operating a Cluster: Cloud Queue Services

If the organization runs in the cloud and wants to minimize broker administration, you can choose services such as Amazon SQS, Google Cloud Tasks, or Azure Service Bus depending on platform and requirements.

These services typically provide queues, retries, visibility timeouts, dead-letter queues, access permissions, and provider-managed scaling. They suit asynchronous tasks, application integration, and workloads that do not require a shared event log for long-term replay.

If fan-out is needed, you can combine a notification/pub-sub service with separate queues per subscriber. Evaluate message size limits, retention, ordering, throughput, per-request pricing, and vendor lock-in.

### 4.4. Need Lightweight Streams or Simple Real-Time Messaging: Redis Streams or NATS

Redis Streams can fit moderate-scale data streams when the system already uses Redis and wants to leverage consumer groups, stream entry IDs, and pending entry mechanisms. However, understand Redis persistence, replication, memory, retention, and operational limits in your specific deployment.

NATS fits lightweight, low-latency messaging and flexible pub/sub patterns. NATS JetStream adds persistence and message storage/replay capabilities. This can be a good choice for systems needing lightweight messaging or service connectivity, depending on replay, retention, ordering, and scale requirements.

Do not choose based solely on latency benchmarks. Compare how each system handles slow consumers, disconnections, replay, replication, acknowledgements, authorization, and incident operations.

### 4.5. Need to Store Current State: A Database

If the primary question is "what is the current status of this order?" or "what is the current account balance?", a database is usually the appropriate query source. Kafka stores event streams and can help update read models, yet it does not directly replace conditional queries, transactions, and database constraints.

A common architecture is:

- The database stores business state and enforces transactional constraints.
- An outbox records events to emit within the same transaction as business changes.
- CDC or an outbox relay transfers events to Kafka.
- Consumers update read models, caches, or downstream systems.

Do not use Kafka as the sole replacement for a relational database if the application requires multi-record transactions, ad-hoc queries, joins, constraints, and conditional state updates.

### 4.6. Need to Turn Database Changes into Events: CDC

If the requirement is turning insert/update/delete changes from a database into an event stream, CDC tools like Debezium may fit. CDC reads the database transaction log and emits changes to Kafka or another target.

CDC is useful when syncing data, building search indexes, updating caches, feeding data lakes, or integrating legacy systems. It avoids continuous table polling and can preserve change order per source mechanism.

However, CDC does not automatically replace business events. A row update may only show which columns changed; it does not necessarily convey business meaning such as OrderApproved or PaymentSettled. If consumers need business semantics, design explicit domain events or build an appropriate transformation layer. Also understand initial snapshots, schema evolution, deletes/tombstones, and reprocessing behavior.

### 4.7. Only Need Periodic Execution: Scheduler or Batch

If data only needs processing hourly, nightly, or on a fixed schedule, cron, a scheduler, a workflow engine, or a batch job can be simpler than Kafka.

For example, a daily revenue report running at 02:00 can read from a database or data warehouse. There is no need to push every small change into Kafka if there is no need for streaming or near-real-time latency.

If a periodic task needs to react to new events as soon as they appear, Kafka can trigger the pipeline while a scheduler handles scheduled aggregations. Choose based on real-time requirements and actual complexity.

## 5. Quick Comparison Table

The table below is a high-level pattern selection guide. Specific capabilities depend on the chosen version, service, and configuration.

| Primary Need | Typically Suitable Option | Why |
|---|---|---|
| Need an immediate answer | HTTP/REST or gRPC | Clear request-response, timeouts, and direct feedback |
| Dispatching jobs to workers, per-message ACK | RabbitMQ, SQS, Azure Service Bus | Queue semantics, acknowledgement, and retries fit well |
| Durable event log, multiple consumer groups, replay | Kafka | Independent consumers, separate offsets, and retention |
| Lightweight pub/sub, low latency | NATS or pub/sub service | Lightweight messaging, fewer operational components in some cases |
| Small streams in an existing Redis setup | Redis Streams | Leverages Redis infrastructure and consumer groups |
| Emitting changes from a database | CDC such as Debezium | Reads transaction logs and pushes changes into pipelines |
| Storing state, queries, and business transactions | Database | Appropriate constraints, queries, and transactions |
| Scheduled processing | Scheduler or batch | Simpler when continuous streaming is unnecessary |

No technology wins on every criterion. A suitable choice solves the most important requirements with acceptable complexity.

## 6. Requirement-Based Decision Matrix

Evaluate the following criteria for each system:

| Criterion | Question to Answer | Impact on Choice |
|---|---|---|
| Replay | Do events need to be re-read after a consumer has already processed them? | A strong replay requirement is a major reason to choose Kafka or a similar event log |
| Fan-out | Do multiple systems consume the same event at their own pace? | Kafka and pub/sub fit when multiple subscribers operate independently |
| Acknowledgement | Is per-message acknowledgement or per-partition progress commit needed? | Traditional queues are usually more natural for per-job acknowledgement |
| Ordering | Must order be guaranteed globally, by key, or not at all? | Kafka guarantees order within a partition; keys and partitions must be designed |
| Latency | Is synchronous feedback required within milliseconds or seconds? | HTTP/gRPC fits better when callers must wait for a result |
| Throughput | What are the average load, peak load, and payload size? | Use measured numbers to design partitions, brokers, and compare cost |
| Retention | How long must data be kept and who has permission to replay? | Kafka requires retention, storage, archiving, and access control policies |
| Routing | Are complex routing rules, priorities, or per-message delays needed? | RabbitMQ or a queue service may fit better |
| Operations | Can the team operate, monitor, and recover the platform? | Managed services reduce operational burden; self-managed Kafka requires cluster expertise |
| Consistency | How must database changes and events stay consistent? | Consider outbox/CDC and idempotency instead of merely emitting events after commit |

A practical way to decide is to rank the top three most important requirements, then identify mandatory constraints. For instance, if replay and multiple consumer groups are mandatory, Kafka has an advantage. If per-job acknowledgement and delayed delivery are mandatory, prioritize a dedicated queue. If a result is required before returning an HTTP response, keep request-response for that step.

## 7. Technology Selection Decision Tree

~~~mermaid
flowchart TD
    A["Start: identify communication pattern"] --> B{"Does caller need an immediate result?"}
    B -->|Yes| C["HTTP / REST / gRPC"]
    B -->|No| D{"Is each message a job<br/>needing individual ack, routing, or delay?"}
    D -->|Yes| E["RabbitMQ / SQS / Service Bus"]
    D -->|No| F{"Do multiple independent consumers<br/>need to replay the data stream?"}
    F -->|Yes| G["Evaluate Kafka or similar event log"]
    F -->|No| H{"Only lightweight pub/sub<br/>or low-latency messaging needed?"}
    H -->|Yes| I["NATS / pub-sub service / Redis Streams"]
    H -->|No| J{"Is the source database changes?"}
    J -->|Yes| K["CDC / Outbox, optionally pushing to Kafka"]
    J -->|No| L{"Only scheduled processing?"}
    L -->|Yes| M["Scheduler / Batch"]
    L -->|No| N["Evaluate database or simpler integration model"]
~~~

A decision tree narrows down options; it does not replace validating through load testing, failure testing, and operational cost evaluation.

## 8. Real-World Scenarios

### 8.1. E-Commerce Platform Emitting Order Events

**Context:** A new order needs to update inventory, payments, notifications, and analytics.

**Choice:** Kafka fits if consumers need independent progress, can be deployed separately, and need to replay events for recovery or building new pipelines.

**Suggested design:**

- Order Service writes the order and an outbox record within the same database transaction.
- Outbox relay or CDC emits OrderCreated to the orders topic.
- Inventory, Payment, Notification, and Analytics each use their own consumer group.
- Records use orderId as the key if event order per order must be preserved.
- Consumers process idempotently to tolerate record redelivery.

**Key note:** Kafka does not automatically make a database transaction and sending a message into a single transaction. Outbox/CDC avoids the case where the database commits successfully but the producer fails to emit the event. Consumers still need safe duplicate handling.

### 8.2. Generating Thumbnails After a User Uploads an Image

**Context:** An API receives an image, and a worker must generate multiple thumbnail sizes. Jobs can be retried and sent to a dead-letter queue if they fail.

**Choice:** SQS, RabbitMQ, or a queue service usually fits better if each image is an independent job needing per-message acknowledgement, retries, and delays. The payload should carry an object key or reference URL; you do not necessarily pass image bytes through the message.

**When Kafka might fit:** If the ImageUploaded event must simultaneously feed multiple pipelines—such as moderation, analytics, indexing, and image processing—and the organization wants to retain the event stream for replay. In that case, events can go to Kafka while a dedicated queue distributes thumbnail jobs if task semantics require it.

### 8.3. A Service Needs Current Inventory Status to Return an API Response

**Context:** Checkout Service needs to know current stock before accepting an order.

**Choice:** HTTP/gRPC to Inventory Service or reading an appropriate read model. The caller needs an immediate response to decide whether to proceed with checkout.

Kafka can help keep an inventory read model updated from events, yet callers should not send a request and wait for a consumer to read Kafka and reply when a synchronous API solves it directly.

### 8.4. Collecting Telemetry from Thousands of Devices

**Context:** Devices periodically send temperature, status, and metrics. Multiple systems consume the data for alerting, storage, analytics, and anomaly detection.

**Choice:** Kafka is worth considering when the stream is continuous, high-throughput, requires multiple consumers, and needs replay. Design keys by deviceId or device group, partition count, retention, compression, and downstream capacity.

If the system is small, needs lightweight low-latency messaging, or the team does not want to run an event log cluster, NATS or a managed IoT/pub-sub service may be more sensible.

### 8.5. Syncing Data from a Legacy System

**Context:** A legacy system stores customers in a relational database. Search Service and Data Warehouse need changes in near real time.

**Choice:** CDC can read the transaction log, push changes into Kafka, and distribute them to consumers. If you only need to sync a small table on a schedule, batch jobs or database replication may be simpler.

**Key note:** You must handle initial snapshots, schema changes, deletes, update ordering, and consumers receiving duplicate records. A row change is not automatically equivalent to a domain event with clear semantics.

### 8.6. Sending Scheduled or Delayed Emails

**Context:** Users should receive an email 24 hours later if payment has not been completed.

**Choice:** A scheduler, workflow engine, or queue supporting delayed delivery usually fits better. The task needs a scheduled execution time, cancellation or rescheduling, and condition checks before executing.

Kafka can emit a PaymentReminderScheduled event to multiple systems, but precise scheduling and managing waiting states usually require a dedicated scheduler/workflow component.

## 9. Costs and Responsibilities When Choosing Kafka

Kafka offers powerful capabilities, but those capabilities come with design and operational responsibilities. Before choosing it, account for both infrastructure and organizational costs.

### 9.1. Infrastructure Costs

Estimate:

- Log storage based on write throughput, record size, and retention period.
- Number of data copies per replication factor.
- CPU, RAM, disk throughput, and network bandwidth.
- Number of partitions and client connections.
- Replication bandwidth across brokers and fault zones.
- Long-term storage or archiving costs if data must be kept beyond online retention.

For example, if a topic receives 20 MB/s and retains data for 24 hours, raw data size before replication is roughly 1,728 GB per day. With a replication factor of 3, total raw replica size is roughly 5,184 GB per day, excluding overhead, indexes, operational headroom, and growth. This is only a rough estimate; use actual sizes, compression, retention, and usable capacity for planning.

### 9.2. Operational Costs

A self-managed Kafka cluster requires capability in:

- Installing, configuring, and upgrading brokers/controllers.
- Designing KRaft quorums, broker placement, listeners, and security.
- Monitoring ISR, under-replicated partitions, offline partitions, and consumer lag.
- Managing topics, partitions, retention, replication, and reassignments.
- Handling disk full, broker failure, controller quorum failure, and network partitions.
- Controlling ACLs, TLS, authentication, schemas, and replay permissions.
- Testing backups, restores, disaster recovery, and incident playbooks.

Managed Kafka services can reduce part of the infrastructure administration, yet you still must manage topics, schemas, consumers, permissions, costs, capacity, and data quality.

### 9.3. Development and Data Evolution Costs

Event streaming reduces direct coupling between producers and consumers, yet event contracts become long-lived interfaces. You must define:

- Event names and business semantics.
- Keys, partitioning, and ordering rules.
- Schemas, versioning, and backward/forward compatibility.
- Required fields, timestamps, correlation IDs, and trace context.
- Retention, replay, and access control policies.
- Duplicate handling, poison messages, retries, and dead-letter policies.
- How an event is evolved or deprecated.

Without schema governance and topic ownership, a Kafka platform can become a place where services emit inconsistent data that is hard to understand and hard to change.

## 10. Misconceptions That Lead to Poor Choices

### "Kafka is fast, so every message must go through Kafka"

Performance is only part of the problem. If an API needs an immediate answer, HTTP/gRPC may be clearer and simpler. If a job needs per-message acknowledgement and delayed delivery, a dedicated queue may fit better.

### "Kafka is a queue and records disappear once a consumer finishes processing"

Kafka retains records per retention or compaction policies. Consumers commit offsets to save reading progress; this operation does not delete records from the topic. Other consumer groups can still read the same data.

### "You can add consumers to speed up any topic"

The number of consumers working in parallel within one group is capped by the number of assigned partitions. If a topic has three partitions and a group has ten consumers, at most three consumers hold partitions simultaneously under that assignment. Increasing partitions can increase parallelism, yet it impacts ordering, key distribution, metadata, and operational cost.

### "Kafka guarantees ordering for all events"

Kafka only guarantees ordering within a single partition. To preserve order per entity, choose keys and design partitioning. Do not claim global ordering when data spans multiple partitions.

### "Kafka guarantees exactly-once for all business logic"

Kafka supports idempotent producers and transactions to provide specific guarantees in Kafka-to-Kafka flows. When consumers call external APIs or update databases, you must design idempotency, transaction boundaries, outbox/inbox, or appropriate coordination mechanisms. You cannot assume all external side effects execute exactly once solely via Kafka configuration.

### "With Kafka, you don't need a database"

Kafka is an event log and streaming platform. Databases are still needed for business state, constraints, transactions, and queries. Some architectures build state stores from event logs, but that is a specific design choice—not a reason to eliminate databases by default.

### "Using Kafka means you don't need consumer error handling"

Consumers can still fail due to malformed data, incompatible schemas, downstream outages, timeouts, or business errors. You need bounded retries, dead-letter handling, lag observability, and poison-record handling. Unbounded retries can stall an entire partition or create retry loops.

## 11. Solution Selection Process for a Java/Spring Project

When designing a new integration flow, follow this process.

**Step 1: Describe the event or task.** State clearly what happened, who emits it, who needs to process it, and whether a result must be returned immediately. Distinguish events (something that happened) from commands (a request for action).

**Step 2: Define the data lifecycle.** How long must data persist? Is replay needed? Who is allowed to replay? Is archiving or policy-based deletion required? Can a message be consumed by multiple groups or just one worker?

**Step 3: Specify ordering and acknowledgement requirements.** Is ordering needed per orderId, accountId, or globally? Do you need per-job ACK, per-partition commit, or no acknowledgement? What happens if a consumer finishes processing but fails before committing?

**Step 4: Estimate load and latency.** Measure average and peak throughput, payload sizes, consumer counts, data growth rate, and target response time. Use real data or representative benchmarks.

**Step 5: Assess operational capability.** Who owns monitoring, upgrades, security, backups, recovery, and on-call response? Without cluster operations capability, consider managed Kafka or a simpler service.

**Step 6: Compare at least two alternatives.** For example, Kafka vs. RabbitMQ; Kafka vs. SQS; Kafka vs. HTTP + outbox; or Kafka vs. CDC. Document which requirements each option satisfies, what must be custom-built, and operational costs.

**Step 7: Validate with a prototype.** Test peak load, slow consumers, restarts, duplicates, retries, schema changes, disconnections, and recovery. Do not only measure throughput when every component is healthy.

**Step 8: Document the architecture decision.** Record rationale, assumptions, limits, measurement criteria, and review triggers. When load, consumer counts, or business requirements shift, the decision may need re-evaluation.

## 12. Selection Example in a Spring Application

Suppose an order management system needs three communication flows:

| Flow | Need | Recommended Design |
|---|---|---|
| Checkout checks with Inventory whether stock is available | Needs result before returning API response | HTTP/gRPC |
| OrderCreated used by inventory, billing, and analytics | Multiple independent consumers, needs replay | Kafka |
| Generate PDF invoice and retry on failure | Single job, individual ack, dead-letter | RabbitMQ or queue service |

A real system can use all three. That does not make the architecture inconsistent; each technology serves a different communication pattern.

If Kafka is chosen for OrderCreated, the Spring application can configure the producer/consumer following these principles:

~~~yaml
spring:
  kafka:
    bootstrap-servers:
      - kafka-1.example.internal:9092
      - kafka-2.example.internal:9092
    producer:
      acks: all
      properties:
        enable.idempotence: true
    consumer:
      group-id: inventory-service
      enable-auto-commit: false
      properties:
        isolation.level: read_committed
~~~

This is an illustrative snippet, not a complete production configuration. You must add authentication, TLS, timeouts, retries, serializers/deserializers, error handlers, transactions if used, and settings matching your Spring Kafka/Kafka client version. On the topic/broker side, configure replication, min.insync.replicas, retention, ACLs, and monitoring.

In the consumer, design idempotent business operations. For example, when processing OrderCreated, Inventory Service can store processed eventId or orderId values within a database transaction. If a record is re-read after a restart or rebalance, the application checks the processing marker to avoid reserving inventory twice. The concrete implementation must ensure recording the marker and updating inventory reside in the same database transaction.

## 13. Pre-Decision Checklist for Using Kafka

Kafka can be considered a strong candidate when most of the answers below are "Yes":

- Multiple applications need to consume the same event stream at their own pace.
- Data must be retained for a period and re-read for recovery or building new consumers.
- Data flows continuously with significant throughput or scaling needs.
- Clear partition keys and ordering scopes can be defined.
- Asynchronous processing fits the business domain.
- The team can operate Kafka or has a suitable managed service.
- Plans exist for schemas, idempotency, retries, dead-letter handling, security, and observability.
- Infrastructure and operational costs align with the value of replay, fan-out, and streaming.

Consider another solution if the core requirement is synchronous feedback, a work queue with per-message acknowledgement/routing/delay, simple scheduled jobs, or simply storing/querying current state. When both sets of requirements exist, combining technologies along business boundaries is often the sensible choice.

## 14. Self-Check

**Question 1.** What factor gives Kafka a standout advantage when multiple services need the same event?

**Answer:** Multiple consumer groups can read the same topic with independent offsets and progress. Records are kept per retention/compaction, so one consumer does not delete data for another.

**Question 2.** Why is Kafka usually not the first choice for an API requiring an immediate response?

**Answer:** Kafka is designed for asynchronous event stream writing and reading. Request-response HTTP/gRPC directly expresses a caller sending a request and waiting for a result, with clear timeouts and responses.

**Question 3.** A system needs to dispatch individual jobs to workers, acknowledge each separately, retry, and support delayed delivery. Which type of solution should be evaluated first?

**Answer:** RabbitMQ or a queue service like SQS/Azure Service Bus. They usually provide queue semantics and work distribution features that fit better.

**Question 4.** Within what scope does Kafka guarantee ordering?

**Answer:** Within a single partition. To preserve order per entity such as orderId, the producer must choose an appropriate key and partitioning so related events go into the same partition.

**Question 5.** Does a consumer committing an offset delete the record from the topic?

**Answer:** No. Committing an offset saves the consumer group's reading progress. Records are kept or removed according to the topic's retention and compaction policies.

**Question 6.** If a database and Kafka must reflect the same business change, why consider an outbox or CDC?

**Answer:** Writing to a database and sending to Kafka in two independent operations creates a gap: the database commits while publish fails, or publish succeeds while the database transaction rolls back. Outbox/CDC transfers changes more reliably; consumers still require idempotency.

**Question 7.** Does Kafka replace a business database?

**Answer:** Not by default. Kafka stores event streams; the database handles state, constraints, transactions, and queries. They typically complement each other.

---

The decision to use Kafka should begin with requirements for event streams, replay, fan-out, ordering, and operational capacity. When those requirements matter, Kafka can serve as a shared backbone for many pipelines. When the problem only requires a synchronous call, a job with per-message acknowledgement, or a scheduled batch run, a specialized solution is usually simpler and easier to operate.
