# Managed Message Queues and Choosing Queue vs Topic Models on Alibaba Cloud

> **Chapter:** Messaging and Event Processing
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Context:** Integrating Alibaba Cloud services into applications from accounts, RAM, VPC, ECS, OSS, and databases to containers/serverless/events, while practicing secure, scalable, observable, and cost-controlled infrastructure design.

An online learning platform deploys **Spring Boot on ECS/ACK**, uses **ApsaraDB RDS** to record course enrollments, **OSS** to store videos, and **Simple Message Queue/ApsaraMQ** to dispatch jobs or events. When a student completes payment, the system needs to:

- Send confirmation emails/notifications **without extending HTTP latency**.
- Grant course access and update progress.
- Generate revenue reports and update search indexes.
- Handle spikes of tens of thousands of events within minutes across downstreams with different speeds.
- Retry safely and investigate when a worker or downstream fails.

A **queue** is useful when each task should be executed by **one worker in a pool**. A **topic** is useful when one event must be **received as separate copies by multiple independent systems**. However, the terms "queue/topic" are not strictly synonymous across SMQ (MNS), RocketMQ, Kafka, RabbitMQ, and EventBridge. You must understand the **storage topology, consumer groups, subscriptions, acknowledgements, retries, retention, ordering, and replay** of the specific service.

**Reference date: 29/11/2026.** Alibaba Cloud uses the name **Simple Message Queue (SMQ, formerly Message Service/MNS)** in current documentation and console. The **ApsaraMQ** family includes RocketMQ, Kafka, and RabbitMQ; **EventBridge** is an event routing bus/rules/targets service, not merely a queue. Examples in this lesson use **hypothetical numbers/SLOs for learning**; before creating instances, verify Region, edition, pricing, quotas, and policies on a real account.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish **commands/work items** from **domain events**, and competing-consumer queues from topic fan-out.
2. Distinguish **SMQ Queue**, **SMQ Topic + subscription**, **RocketMQ Topic + MessageQueue + ConsumerGroup**, **Kafka Topic + Partition + Group**, **RabbitMQ Exchange + Queue**, and **EventBridge event bus**.
3. Choose managed services by **throughput, latency, ordering scope, fan-out, replay, retry/DLQ, protocol, operations, and TCO**.
4. Explain **at-most-once**, **at-least-once**, scoped "exactly-once", idempotent consumers, and ack failure windows.
5. Understand **visibility timeout/receipt handles** in SMQ, ack/nack/prefetch in RabbitMQ, **offsets** in Kafka, and consumer groups/retries in RocketMQ.
6. Determine when **FIFO/message group/partition keys** are required, and when multiple consumer groups must receive independent copies.
7. Use **transactional outbox** to coordinate RDS writes and message publishing, avoiding dual-write loss.
8. Design an event envelope with `eventId`, `eventType`, `schemaVersion`, `occurredAt`, `aggregateId`, and `traceId`.
9. Integrate Spring Boot workers with **idempotency, bounded retries, DLQs, and poison-message handling**.
10. Design private connectivity, RAM/ACL/SASL/TLS, least privilege, tracing, lag/backlog alerts, and costs.
11. Practice SMQ Queue, SMQ Topic → two queues, and a consumer workflow via mock lab/console.
12. Build a decision matrix for webhook fan-out, transactional events, clickstreams, and background jobs.

## 2. From asynchronous processing to loose coupling

### 2.1. Direct synchronous calls

For example, `POST /enrollments` executes:

```text
Client -> Enrollment API -> RDS COMMIT
                         -> Email Service HTTP
                         -> Search Index HTTP
                         -> Analytics HTTP
                         -> Response
```

If email times out after 5 seconds, the enrollment HTTP call also stalls even though RDS already committed. If Search Index goes down, the service has to decide whether to roll back the transaction, return an error, or ignore it. Every added downstream introduces deployment/availability coupling and extends the latency chain.

### 2.2. Asynchronous via broker

```mermaid
flowchart LR
    User["Student"] --> API["Enrollment API\nSpring Boot / ACK"]
    API --> DB[("RDS transaction\nsource of truth")]
    API --> OUTBOX[("Outbox in RDS\nsame transaction")]
    OUTBOX --> PUB["Outbox relay\nidempotent publishing"]
    PUB --> BROKER["Managed message queue/topic"]
    BROKER --> MAIL["Notification workers"]
    BROKER --> ACCESS["Access-grant workers"]
    BROKER --> REPORT["Analytics workers"]
    MAIL --> OSS["Email / SMS provider"]
```

With asynchronous processing, the HTTP request can finish right after the RDS and outbox commit, while side effects run later. **This does not automatically guarantee exactly-once delivery or strict ordering.** Queues can redeliver duplicates; publishers and consumers need failure policies and backpressure.

### 2.3. Commands differ from events

| Kind | Naming convention | Meaning | Desired handlers |
|---|---|---|---|
| **Command/task** | `GenerateCertificate`, `SendWelcomeEmail` | Requests a specific action to be performed | One worker in the group owning that job |
| **Domain event** | `EnrollmentCompleted`, `PaymentCaptured` | A fact that already occurred; multiple downstreams can react | Each independent business system receives a required copy |
| **Integration event** | `lms.enrollment.completed.v1` | Domain event published via a cross-service contract | Authorized subscribers |
| **Operational event** | `ObjectCreated`, `InstanceStateChanged` | Infrastructure/OSS/cloud service state change | EventBridge rules and corresponding targets |
| **Change data capture** | `row.updated`, `binlog change` | Database/log mutation | Sync/index/analytics pipelines; needs schema/ordering |

An `EnrollmentCompleted` event should not mean "run the exact SendEmail API" when multiple reactions exist. A `SendWelcomeEmail` command should not be broadcast to every service and cause emails to be sent multiple times.

## 3. Queue model: one task, competing workers

### 3.1. Competing consumers pattern

```mermaid
flowchart LR
    P["Producer\nCertificate API"] --> Q[("Queue: generate-certificate")]
    Q --> W1["Worker A"]
    Q --> W2["Worker B"]
    Q --> W3["Worker C"]
    W1 --> O[("OSS certificate")]
    W2 --> O
    W3 --> O
```

Workers pull jobs from the same queue. **Single delivery** goes to one worker at a time under the appropriate model; if a worker fails or does not ACK on time, the message can be **redelivered** to another worker.

- **Pros:** buffers spikes, distributes load, scales worker count, decouples request rate from processing rate.
- **Risks:** duplicate processing, poison messages, backlog buildup, retention expiry, too many workers overloading DB/OSS.
- **Common mistake:** attaching three workers to the same queue and expecting **all three to receive every message**. That is **load balancing**, not fan-out across three functions.

### 3.2. Queues are not globally FIFO by default

Queues typically store items in an internal order, but parallel processing, retries, or redelivery can make **side-effect order** differ from send order. Only require FIFO when the business demands it, such as sequential state updates for the same `enrollmentId`. Each service has its own guarantee **scope**.

### 3.3. When to choose a queue

- Independent thumbnail rendering/video transcoding, sending emails, exporting reports, generating PDF certificates.
- Webhook dispatch to a specific target with retries.
- Worker farm running tasks with deadlines, retries, and DLQs.
- Batch ingestion jobs keyed by job ID with queue-depth/worker autoscaling.

Do not put entire video files into messages; store them in OSS and carry only the **object key/metadata and version** after verifying permissions.

## 4. Topic model: one event, multiple independent subscriptions

### 4.1. Fan-out

```mermaid
flowchart LR
    P["Enrollment service"] --> T[("Topic: enrollment.completed")]
    T --> S1["Subscription: notification"]
    T --> S2["Subscription: access"]
    T --> S3["Subscription: analytics"]
    S1 --> Q1[("Queue: notify")]
    S2 --> Q2[("Queue: grant-access")]
    S3 --> Q3[("Queue: analytics")]
    Q1 --> C1["Notification workers"]
    Q2 --> C2["Access workers"]
    Q3 --> C3["Analytics workers"]
```

A message sent to a topic can be delivered as **multiple copies**, each subscription having independent backlog and retries. If notification fails, access granting and analytics do not necessarily block.

**Do not assume a "topic" is always one physical queue where multiple subscribers contend for messages.** In SMQ Topic, push subscriptions deliver a copy to separate queues; in Kafka/RocketMQ, consumer groups subscribe to the same topic and each group tracks its own offset/progress.

### 4.2. Event fan-out is not broadcast to every Pod

In RocketMQ/Kafka, **three groups** (`notification`, `grant-access`, `analytics`) can each receive the full stream per subscription. However, three Pods **within the same group** share partitions/queues to scale capacity: each message is **not** automatically processed by all three Pods.

In RabbitMQ, create **three queues** bound to the same exchange; each queue can have multiple competing consumers. If you create only one queue and attach three consumer applications with different purposes, one of the three receives each message, not all three.

### 4.3. Replay capabilities are not uniform

- **Kafka:** logs keep messages within retention; groups have committed offsets; you can reset/replay within retention and policy.
- **RocketMQ:** message queues and consumer progress/offsets support historical rewind within retention/API/version limits; verify replay procedures.
- **SMQ queue:** receive then delete via receipt handle; do not treat queues as infinite replayable event archives.
- **SMQ topic:** pushes to subscription endpoints; delivered copies are not a permanent event lake.
- **RabbitMQ queue:** once ACKed, the broker can remove the message; no default replay after ACK. If replay/audit is needed, store a separate event log or design an archive.
- **EventBridge:** event bus routing/rules do not replace historical event stores; route to MQ/OSS/logs if long-term replay is needed.

## 5. Alibaba Cloud messaging services map (2026)

| Service | Primary resources | Protocol/tooling | Typical model |
|---|---|---|---|
| **Simple Message Queue (SMQ, formerly MNS)** | **Queue** or **Topic + subscription** | SMQ REST API/SDK/console | Lightweight work queue, fan-out to queues/HTTP/SMS |
| **ApsaraMQ for RocketMQ** | **Topic** containing MessageQueues; **ConsumerGroup** | RocketMQ 5.x gRPC/SDK, legacy 3.x/4.x as supported | Business events, per-group FIFO, delay, transactional |
| **ApsaraMQ for Kafka** | **Topic → partitions**, consumer groups/offsets | Kafka clients, SASL/TLS per instance | Event streaming, CDC, logs, replay/multi-consumer pipelines |
| **ApsaraMQ for RabbitMQ** | **Exchange → binding → queue** | AMQP 0-9-1, Spring AMQP | Work queues + flexible routing (direct/topic/fanout/headers) |
| **EventBridge** | Event bus, rule, event target, event stream | EventBridge APIs/cloud service integrations | SaaS/cloud events, filtering, routing to services/MQ |
| **SLS/Kafka streams** | Logstore/topic/partitions by product | Log/stream APIs | Telemetry/log analytics; does not replace business queues directly |

**Confusing names:** SMQ is **not** RabbitMQ even though both have queues; RabbitMQ's "Topic" is a **topic exchange with wildcard bindings**, not a Kafka log topic. EventBridge **event bus** focuses on routing and does not provide Kafka-style exactly-once/replay by default.

### 5.1. Choosing by source and receiver

- **Need one task processed by one worker without complex streaming/replay?** Start by evaluating **SMQ Queue**.
- **One event needs to reach multiple systems via queues/HTTP?** **SMQ Topic + one subscription per system**; consider EventBridge when sources/targets are Alibaba Cloud services.
- **Multiple microservices, business events needing per-aggregate FIFO/transactions/delay?** **RocketMQ**, choosing the right topic type and groups.
- **Logs/CDC/event streaming with multiple consumer groups re-reading history?** **ApsaraMQ for Kafka**.
- **Already using Spring AMQP/RabbitMQ and needing routing-key patterns + bindings?** **ApsaraMQ for RabbitMQ**.
- **OSS/RDS/Function Compute/SaaS events needing rule transformation/routing?** **EventBridge** to MQ/Function Compute/HTTP targets.
- **Do not need async?** Simple synchronous HTTP may suffice; avoid adding brokers, DLQs, and operational overhead without clear benefit.

## 6. Simple Message Queue (SMQ): Queue model

SMQ (formerly MNS) provides a **Queue Model** for work items. Producers send messages; consumers call `ReceiveMessage` or batch-receive, execute the task, and call `DeleteMessage` **only after successful processing**.

### 6.1. Visibility timeout and receipt handles

```mermaid
sequenceDiagram
    participant P as Producer
    participant Q as SMQ Queue
    participant W as Worker
    participant D as RDS / OSS
    P->>Q: SendMessage(taskId)
    W->>Q: ReceiveMessage(long polling)
    Q-->>W: body + ReceiptHandle
    Note over Q: Message invisible during VisibilityTimeout
    W->>D: Execute idempotent task
    D-->>W: COMMIT/Success
    W->>Q: DeleteMessage(ReceiptHandle)
    Note over Q: Do not delete before business effect succeeds
```

- **Visibility timeout:** after Receive, the message becomes inactive/hidden from other consumers. If not deleted before timeout expires, it becomes active again and can be **redelivered**.
- **ReceiptHandle:** a token tied to a single receive attempt; used for `DeleteMessage`/`ChangeMessageVisibility`, **not `MessageId`**.
- **ChangeMessageVisibility:** if a task runs longer than the deadline, extend per SMQ API rules and receive a **new receipt handle**. Never reuse the old handle after extending.
- **Long polling:** consumers wait for a configurable duration for messages, avoiding tight empty-poll loops.
- **At-least-once:** consumers must be idempotent; visibility is a coordination lease, not a guarantee of exactly-once execution.

Per Alibaba Cloud limits updated **05/2026**, SMQ Queue has a max message size of **64 KiB**, max batch of **16**, max long polling of **30 s**, and configurable retention up to **7 days**. These are **point-in-time limits**; verify current console quotas per Region and SKU. If messages are larger, store payloads in OSS with checksum/expiry/access policy and carry only a pointer in the queue.

### 6.2. Queue dead-letter policy

You can configure a **DLQ** and **maximum receive count** for an SMQ queue. Messages failing receive/processing beyond the limit move to the DLQ per policy for triage/replay. **Never set the source queue as its own DLQ**, and per docs total retention **does not reset** upon moving to the DLQ. Before reprocessing, check source data and fix the bug rather than pushing poison messages into an endless loop.

### 6.3. When does SMQ Queue make sense?

- Email senders, certificate exports, resizing images from OSS.
- No need for multi-week Kafka log replay or custom AMQP exchanges.
- Want a simple managed service with fast integration into ECS/ACK/Function Compute.
- Can handle duplicates via idempotency and monitor queue depth/oldest message age.

**Less ideal** if you need multi-week stream replay, high-throughput partitioned ordering per aggregate, or consumer groups managing their own offsets. Consider Kafka/RocketMQ in those cases.

## 7. Simple Message Queue (SMQ): Topic and subscriptions

SMQ Topic provides **publish/subscribe fan-out**. A producer publishes an event, and the topic pushes copies to each **active subscription** matching the tag/filter.

### 7.1. Queue subscriptions and HTTP subscriptions

Example:

- Topic `lms-enrollment-events`.
- Subscription A: `q-lms-email` — email-sending workers.
- Subscription B: `q-lms-search` — index-updating workers.
- Subscription C: an HTTP endpoint on an admin system, protected by authentication and network controls.

In SMQ docs, topics can push to **Queue, HTTP, SMS, Direct Mail, and Mobile Push** where supported; the Create Subscription UI updated **08/2026** lists Queue and HTTP push types in console scenarios. Do not assume every endpoint type appears in every Region or current UI.

**Practical recommendation:** for workloads needing independent buffering, retries, and scaling, use **topic → separate queues** rather than pushing directly over HTTP to outage-sensitive endpoints. When HTTP subscribers fail, understand separate push retry/backoff/DLQ and quotas; do not assume HTTP subscribers share SMQ Queue visibility behavior.

### 7.2. Retention and filter tags

Per SMQ docs (**05/2026**):

- Topic message size max 64 KiB, up to 100 subscriptions/topic.
- Topic retention max **1 day** per documented limits; queues have retention up to 7 days.
- Each topic message supports **one filtering tag** up to 16 characters in the published model.
- Copies delivered into queues follow **the queue's retention**, not just the topic's.

For longer audit/event history retention, copy events to OSS/Kafka/analytical stores per lifecycle rather than relying on topic retention for historical data.

### 7.3. Benefits of topic → queue

- Producers do not need to know how many downstream systems exist.
- Each downstream gets its own copy and processes it with multiple competing workers.
- Retries, backlogs, DLQs, and scaling are isolated.
- New subscribers can be added following schema contracts and authorization; **new subscribers do not automatically receive all historical events prior to subscribing**.

## 8. ApsaraMQ for RocketMQ: Topic, MessageQueue, ConsumerGroup

### 8.1. A topic contains MessageQueues

RocketMQ 5.x defines a **Topic** as a logical resource holding one or more **MessageQueues**—units that store messages in append-only log/offset order. A Topic categorizes a business event family; MessageQueues hold data and scale throughput concurrently.

```mermaid
flowchart LR
    P["Producer\nEnrollment service"] --> T[("RocketMQ Topic\nlms.enrollment")]
    T --> Q1["MessageQueue 0"]
    T --> Q2["MessageQueue 1"]
    T --> Q3["MessageQueue 2"]
    Q1 --> G1["Group: notification"]
    Q2 --> G1
    Q3 --> G1
    Q1 --> G2["Group: analytics"]
    Q2 --> G2
    Q3 --> G2
    G1 --> W["2–N notification workers"]
    G2 --> A["Analytics consumers"]
```

- **Within one consumer group**: consumers with the same purpose share the workload; the group manages subscriptions, delivery order, and retries.
- **Across different groups**: notification and analytics each receive events per their own subscriptions.
- **A topic does not mean one consumer processes all messages in send order**; parallel queues/consumers introduce concurrency.
- On RocketMQ 5.x, a group has **ordered** or **concurrent delivery** configured on the group resource, per 03/2026 docs.

### 8.2. RocketMQ 5.x Topics have exactly one message type

Per official docs updated **09/2026**, a 5.x Topic has only **one** message type:

| Type | Meaning | Example |
|---|---|---|
| `NORMAL` | Standard messages, no special ordering required | EnrollmentCompleted event |
| `FIFO` | Ordered messages per `MessageGroup` | CourseProgressUpdated by enrollmentId |
| `DELAY` | Scheduled/delayed messages by delivery timestamp | Payment reminder after 30 minutes |
| `TRANSACTION` | Transactional half-message + commit/rollback/check | Coordinating local DB transaction with broker |
| `LITE` | Lightweight topic model in supported Regions/Editions | Lightweight topic use case |

**Never send FIFO messages to a NORMAL topic or mix transaction/delay/FIFO in one topic.** RocketMQ 5.x checks message types and can reject with `MessageTypeMismatch`. RocketMQ 3.x/4.x has compatibility differences; always verify broker version, 5.x gRPC SDK vs legacy client, and product capabilities.

### 8.3. Ordered messages by MessageGroup

With FIFO, set `MessageGroup=enrollmentId` to ensure ordered processing **within the same group**. To achieve end-to-end production order, send related events through **one producer sequentially** rather than having multiple producers emit concurrently for the same key and expecting the broker to infer business order.

**There is no total order across MessageGroups.** Using a single system-wide MessageGroup serializes all events, hurts throughput, and increases head-of-line blocking; choose granularity by **business aggregate**.

### 8.4. Transactional messages and limits

RocketMQ supports a temporarily hidden **half-message**, letting the producer run a local transaction and then commit/rollback; when status is unknown, the broker calls the transaction checker. This links message emission with DB transactions when implemented with the right SDK/version. However:

- The transaction checker must query **real business state in the database**, not in-memory state of a single process.
- Consumers can still retry/redeliver; a transactional producer **does not eliminate the need for an idempotent consumer**.
- Transactional types require matching topics/groups; never mix with NORMAL.
- If the app wants to avoid transactional protocol coupling, **transactional outbox** is a popular broker-independent alternative.
- Do not treat transactional messages as distributed SQL transactions across multiple databases or as a replacement for Saga business compensation.

### 8.5. Retry and DLQ

RocketMQ consumers retry per group policy; after exceeding limits, messages can enter a **DLQ/dead-letter topic** or be discarded depending on 5.x configuration. Do not assume all 5.x retry behavior matches 4.x. Check `max retries`, intervals, and dead-letter targets on the **consumer group**; enable alerts and triage runbooks.

Avoid pushing DLQ messages straight back into the original topic uncontrollably: poison messages can trigger a retry avalanche and unrecoverable consumer lag. With ordered messages, one retrying message can block subsequent messages in the same group, causing head-of-line blocking.

Sources: [RocketMQ 5.x Topics](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/topic), [MessageQueues](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/message-queues), [ConsumerGroups](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-groups), [Ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1).
## 9. ApsaraMQ for Kafka: topic, partition, offset, replay

### 9.1. A Kafka topic is a partitioned log, not a delete-on-ack work queue

Producers send records to a **topic** composed of multiple **partitions**. Each partition stores records with monotonically increasing **offsets**. A **consumer group** identified by `group.id` is the unit of work distribution and checkpointing:

```mermaid
flowchart LR
    P["Producer\nKafka key=enrollmentId"] --> T[("Kafka Topic: enrollment-events")]
    T --> K0["Partition 0\noffsets 0..n"]
    T --> K1["Partition 1\noffsets 0..m"]
    T --> K2["Partition 2\noffsets 0..k"]
    K0 --> GA["Group A: analytics\nA1, A2, A3"]
    K1 --> GA
    K2 --> GA
    K0 --> GB["Group B: search-index\nB1, B2"]
    K1 --> GB
    K2 --> GB
```

- **Within each group:** one partition is assigned to **one consumer** at a time; one consumer can handle multiple partitions.
- If a group has **5 consumers but only 3 partitions**, at least 2 consumers sit idle with no partition assignments for that topic.
- **Across groups:** `analytics` and `search-index` maintain independent offsets/progress and can both read the stream.
- Kafka messages are **not deleted just because a group commits its offset**; topic retention policy determines how long data remains for replay.
- The broker does not guarantee user application side effects run only once. Auto-commit or processing order bugs can cause duplicates or missed processing.

### 9.2. Partition keys and ordering

The same `enrollmentId` typically hashes to the same partition so events for that enrollment follow append order within that partition. However:

1. Producers must emit events in **valid business order**; two concurrent service producers do not automatically form a total order.
2. Consumers must not process asynchronously and commit offsets past unfinished messages in the same partition.
3. Changing the **partition count** can alter key mapping; if strict ordering across reconfiguration is needed, plan a suitable migration/contract.
4. There is no total order across partitions.

Kafka excels for **CDC, analytics, activity logs, and stream processors** with multiple groups and replay within sufficient retention. Do not assume it is the cheapest option for 10 tasks/day.

### 9.3. Offset commit and redelivery

Suppose a group reads offset 41:

```text
P0: offset 40 -> process OK -> commit next offset 41
P0: offset 41 -> side effect COMMIT to RDS
Process crashes before committing next offset 42
Restart: consumer re-reads offset 41
=> side effect risks duplication if consumer is not idempotent
```

If offsets are committed **before** persisting side effects, a crash can cause business effects **to be skipped**. With Spring Kafka, auto/manual ACK modes and retry/error-handler/DLT must be designed for your version—do not assume defaults suffice.

### 9.4. Choosing partition count based on workload

Consider peak throughput, key skew, consumer count, broker capacity, concurrency, and metadata overhead. Alibaba Cloud Kafka 2026 gives partition multiple suggestions by serverless/non-serverless instance (3 or 12 in tuning guide contexts). **These are distribution-optimization guidelines for those SKUs, not universal Kafka laws**; review console recommendations before creating topics.

Sources: [Kafka consumer practices (03/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/use-cases/best-practices-for-consumers), [Partition sizing (10/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/use-cases/how-to-set-the-number-of-topic-partitions-for-a), [Manage offsets](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/how-can-i-manage-consumer-offsets-in-the-console).

## 10. ApsaraMQ for RabbitMQ: Exchange → binding → queue

RabbitMQ uses **AMQP**. Producers **publish to an exchange**, which uses routing keys/bindings to select target queues; consumers read from queues.

```mermaid
flowchart LR
    P["Producer: enrollment events"] --> E{"Exchange: lms.events\nType=topic"}
    E -->|"enrollment.completed"| Q1[("Queue: notification")]
    E -->|"enrollment.*"| Q2[("Queue: search-index")]
    E -->|"payment.*"| Q3[("Queue: billing-audit")]
    Q1 --> W1["Notification workers"]
    Q2 --> W2["Search workers"]
    Q3 --> W3["Billing workers"]
```

### 10.1. Exchange types

| Type | Routing | When to use |
|---|---|---|
| **direct** | Routing key matches binding key exactly | `email.send` to a dedicated work queue |
| **topic** | Wildcard patterns: `*` one token, `#` multiple tokens | `enrollment.*`, `payment.#`, filtered fan-out |
| **fanout** | Ignores routing key, sends to every bound queue | Broadcast cache invalidation/integration events |
| **headers** | Based on headers/binding arguments | Routing by multi-field metadata |
| **x-delayed-message** | Delays then routes per declared type | Delayed notifications/retries, per edition support |
| **x-consistent-hash** | Hashes routing key/header and distributes by weight | Stable key-based routing across multiple queues |

**"Topic exchange" is not a Kafka topic**: messages do not sit on an offset log where groups manage independent offsets. The exchange decides which queues get copies; once ACKed, the queue can remove the message.

### 10.2. Multiple consumers on one queue are still competing consumers

- 3 consumer instances subscribed to **the same queue** → load-share messages.
- 3 **different queues** bound to the same exchange → each queue can receive its own copy.
- One consumer crashes before ACK → message can be redelivered, so make side effects idempotent.
- Use `basicQos/prefetch` to limit unacked in-flight messages per consumer and avoid local pileups.
- Call `basicAck` only after business transaction commit; use `basicNack`/`basicReject` per failure policy without endlessly requeuing poison messages.
- Enable publisher confirms so producers know when the broker accepted a publish under appropriate semantics; still handle dedup/retries on unknown publish outcomes.

### 10.3. Dead-letter exchange (DLX)

RabbitMQ uses **DLX → DLQ**, not RocketMQ consumer-group DLQs. Messages NACKed/rejected without requeue, expired by TTL, or hitting delivery limits per queue/policy can be routed to a DLX.

Per ApsaraMQ for RabbitMQ docs (**09/2026**), a DLX can be a direct/fanout/topic/headers exchange; the dead-letter routing key determines the destination queue, keeping the original key unless overridden. You must configure **valid bindings**, otherwise messages may not land in the desired DLQ.

### 10.4. TTL and delayed messages

RabbitMQ offers multiple delay mechanisms such as `x-delayed-message`, native delayed features, or DLX+TTL. With queue-level/message-level TTL, **head-of-line blocking** can prevent a message due sooner from expiring behind an unexpired message, depending on setup. Do not build production timers using naive queue TTL without addressing this issue.

Sources: [RabbitMQ Exchanges](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/exchange-definition), [Dead-letter exchanges (09/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/dead-letter-exchange), [Delayed messages](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/delayed-messages).

## 11. EventBridge: routing cloud/SaaS events, not replacing every broker

**EventBridge** is an event-driven integration service with **event buses**, **rules/filters**, **transformations**, **targets**, and **event streams**. It ingests events from Alibaba Cloud/applications/SaaS per source support, matches rules, and dispatches to Function Compute, MNS/SMQ, RocketMQ, RabbitMQ, and other targets.

```mermaid
flowchart LR
    SRC["OSS ObjectCreated\nor business event"] --> BUS[("EventBridge Event Bus")]
    BUS --> R{"Rule: source/type/filter"}
    R --> FC["Function Compute\nGenerate thumbnail"]
    R --> SMQ[("SMQ Queue\nAsync downstream")]
    R --> MQ[("RocketMQ Topic\nBusiness event")]
```

**Example:** When OSS creates a video object, EventBridge filters events strictly from valid buckets/prefixes and pushes them to a thumbnail-worker queue. Producers do not need to call MQ APIs manually inside infrastructure services when EventBridge supports the source/target.

### 11.1. Event bus vs MQ queue/topic

| Aspect | EventBridge | Queue/stream broker |
|---|---|---|
| Goal | Filtering rules, routing, transforms, and source/target integration | Buffering, worker consumption, engine-specific ordering/replay |
| Configuration unit | Bus, rule, target, stream task | Queue, topic, partition, consumer group, subscription |
| Fan-out | One rule to multiple targets, multiple rules | Topic subscriptions or multiple groups/queues |
| Backpressure | Target retry/fault-tolerance policy | Backlog, consumer lag, ack/visibility/retention |
| Replay | Do not assume event bus is a long-term archive | Kafka/RocketMQ per retention; SMQ/RabbitMQ differ |
| Usage | Cloud events, SaaS integration, routing | Processing pipelines, queue workers, event logs |

### 11.2. Retry and DLQ by component

EventBridge **Event Streams** support retries, fault tolerance, and task DLQs; **03/2026** docs list 3-attempt backoff or exponential decay up to 176 attempts/1 day, and **DLQ may be disabled by default**. **Do not apply these defaults universally to every EventBridge rule/target and Region**; check the chosen policy.

If fault tolerance is allowed and DLQ is disabled, an undeliverable event may be discarded per policy after retries. Critical systems should set appropriate retry/DLQ targets, failure alerts, and replay paths.

### 11.3. Quotas

EventBridge quotas for buses/rules/targets/event sizes/throughput depend on Region and may be updated. **03/2026** docs cite 1 default bus/Region, 50 custom buses, 50 rules/bus, 5 targets/rule, and max 256 KiB event messages. Do not design 500 targets on a single rule only to hit limits at deployment; fan out via MQ when needed.

Sources: [EventBridge targets](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-target-overview), [Retry and DLQ](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter), [Limits](https://www.alibabacloud.com/help/en/eventbridge/product-overview/limits).

## 12. Matrix for choosing queue or topic by goal

| Condition | Queue/competing group | Topic/fan-out groups | Why |
|---|---|---|---|
| A PDF certificate needs to be generated once per job | **Queue** | Multi-subscriber unnecessary | Splits work across worker pool, idempotent job ID |
| `PaymentCaptured` event for email, access, and analytics | One queue **per target** | **Topic** → 3 subscriptions/groups | Each downstream needs its own copy |
| 10,000 course videos need transcoding | **SMQ Queue** or RabbitMQ work queue | Only if adding multiple processor types | Buffers and autoscales workers |
| Kafka clickstream for BI/anti-fraud/ML | Separate group per downstream | **Kafka Topic + partitions + groups** | Independent replay/stream processing |
| Events require ordering by `enrollmentId` | Ordered queue/partition/message group | Possible on topic with ordering scope | Key/consumer concurrency must be managed |
| OSS event triggers thumbnail job | Queue target behind EventBridge | EventBridge rule route/fan-out | Leverages native cloud event source |
| App only needs simple notifications | SMQ Queue | SMQ Topic if multiple destinations | Favors low operational overhead |
| Spring AMQP migration and wildcard routing | RabbitMQ queues | RabbitMQ topic exchange + bindings | Preserves protocol and routing semantics |
| RDS transaction must emit business event | Outbox relay or RocketMQ transaction type | Business topic after commit | Avoids dual-write loss |
| Replay 7-day events to a new group | Do not assume SMQ/RabbitMQ supports this | **Kafka/RocketMQ** within supported retention | Log/offset retention instead of delete-on-ack |
| Each downstream retries independently | Separate queues | Topic per group/queue | Isolates failures and DLQs |
| Need immediate exact response from another service | HTTP sync or workflow orchestration | MQ only if eventual result is acceptable | Avoid "fire-and-forget" for synchronous transactional decisions |

**A topic does not solve "an email should be sent once" if the consumer experiences redelivery.** Fan-out decides **who gets a copy**, whereas idempotency prevents **duplicate side effects**.

## 13. Four practical architectures with Spring Boot + Alibaba Cloud

### 13.1. Command queue: certificate generation

`POST /certificates` writes `job_id` to RDS, emits an outbox event/command, and queues it for workers to generate PDFs and upload to OSS. **Idempotency key** = `job_id`; if a valid object version/checksum already exists, the worker skips duplicate generation.

- API returns `202 Accepted` + `jobId` once the job is durably persisted.
- Queue depth/oldest age drives autoscaling without exceeding RDS/OSS quotas.
- Invalid-input tasks go to DLQ; transient timeouts get bounded retries.
- Object `oss://bucket/tenant/job-id.pdf` is output data only; **never put binary files in queue bodies**.

### 13.2. Domain event topic: enrollment completed

RDS COMMITs enrollment + outbox; the relay publishes `EnrollmentCompleted`:

- Consumer group/subscription **notification** → email queue.
- Group/subscription **access-grant** → permission-granting transaction.
- Group/subscription **analytics** → appends curated facts/streams.
- Analytics failures must not delay access grants; each group/queue has its own deadline and DLQ.

### 13.3. Kafka clickstream + Hologres/AnalyticDB

Browser/web events → API Gateway/Kafka producer → Kafka topic partitions keyed by sessionId/user pseudonym → Flink stream processors → Hologres/AnalyticDB/DataWorks/OSS. Analytics consumer group offsets remain independent of the anomaly-detection group. Data retention and replay must cover backfill time if a Flink job fails.

### 13.4. EventBridge for OSS infrastructure

OSS `ObjectCreated` event → EventBridge rule filters bucket/prefix → SMQ Queue → image/video metadata worker. The worker reads **the exact object key/version**, validates source/bucket, handles duplicate object events, and avoids recursive event loops by not writing outputs into the same triggering prefix.

## 14. Delivery semantics: at-most-once, at-least-once, exactly-once

### 14.1. At-most-once

A message is processed **0 or 1 times**; it can be lost on failure. For example, committing Kafka offsets before business commit and crashing between offset commit and DB update. Unsuitable for critical payments or access grants.

### 14.2. At-least-once

The broker may deliver a message **one or more times** until ACK/offset/visibility completes or retention/retry limits expire. Common pattern:

```text
Receive → Write business DB → COMMIT → ACK/delete/commit offset
                 |
                 +--- crash before ACK
                         ↓
                    Redelivery event
                    => requires idempotent consumer
```

SMQ Queue advertises at-least-once within retention/attempt limits. RocketMQ/Kafka/RabbitMQ have delivery/retry behavior based on consumer/ACK modes. **Never mistake at-least-once for a guarantee against data loss even after retries, DLQ, or retention expire.**

### 14.3. Exactly-once must state its **scope**

Kafka transactional producers and stream processing can achieve exactly-once semantics within **the applicable Kafka transaction/offset/state scope**. RocketMQ transactional messages coordinate half-messages with local transactions. Neither **automatically** ensures external side effects (SMTP emails, third-party payment APIs, other DBs) execute strictly once.

An "exactly-once" business operation usually requires:

- Idempotency key/unique constraint in the **destination database**.
- Recording/deduplicating status in the same transaction as the business write.
- External provider idempotency keys (when supported).
- Retries and reconciliation when ACK/response outcomes are unknown.
- State machines and compensation (Saga) rather than trusting the broker to eliminate duplicates.

## 15. Ordering, throughput, and parallelism

### 15.1. Business ordering by aggregate

Suppose an enrollment emits `CREATED → PAID → CANCELLED`. If CANCELLED is processed before PAID, downstream could grant access after cancellation.

| Broker | Actual ordering scope | Design |
|---|---|---|
| SMQ Queue | Not global FIFO end-to-end under parallelism/retries by default | State machine version check; choose FIFO product if mandatory |
| RocketMQ 5.x | FIFO per **MessageGroup**, with FIFO topic + ordered consumer group | `MessageGroup=enrollmentId` and serial production |
| Kafka | Order by **partition offsets**; same key routes to one partition | `key=enrollmentId`, sequential processing per partition |
| RabbitMQ | Queue preserves delivery order, though multiple consumers/requeue can reorder processing | Single consumer/queue or key-based partitioning, version checks |
| EventBridge | Rule routing/order does not replace broker ordering | Route to ordered MQ if business requires |

### 15.2. Protecting with entity versions

The event envelope carries an `aggregateVersion` incremented on every state change. Consumers can:

1. If `event.version <= lastAppliedVersion`, treat as duplicate/late event and skip.
2. If `event.version == lastAppliedVersion+1`, apply and update the version transactionally.
3. If `event.version > lastAppliedVersion+1`, **do not apply immediately** if sequential consistency is needed; buffer/retry/repair per policy.
4. Do not derive versions from clock timestamps across producers with clock skew.

Broker-side ordering and version-aware consumers are **complementary layers**, not replacements for one another.

### 15.3. Adding partitions/queues does not scale throughput infinitely

- Useful Kafka consumer count within a group is usually bounded by partition count.
- RocketMQ parallelism follows queues/message groups; one hot FIFO group remains sequential.
- RabbitMQ prefetch/consumers must balance against downstream database connection pools.
- SMQ scales via queue depth and worker concurrency, though adding workers can trigger RDS/OSS throttling.
- Every new worker adds CPU, network, connections, and processing costs; measure the bottleneck.

## 16. Retry, backoff, DLQ, and poison messages

### 16.1. Error classification

| Error | Example | Handling |
|---|---|---|
| **Transient** | HTTP 503, RDS failover, network reset | Bounded retry, backoff + jitter |
| **Rate limiting** | OSS/SMTP 429/throttled | Respect Retry-After/limits, reduce concurrency |
| **Permanent validation** | Unsupported schema version, invalid file key | Do not retry endlessly; DLQ/triage |
| **Authorization** | Missing RAM permission, Redis/OSS 403 | Stop and alert, fix permissions, do not spam retries |
| **Business conflict** | Payment cancelled, duplicate enrollment | Idempotent skip/reject per state machine |
| **Unknown outcome** | Timeout on ACK after DB COMMIT, external API response timeout | Query/check idempotency state and reconcile |

### 16.2. Backoff + jitter

```text
attempt = 0..N
delay = min(maxDelay, baseDelay * 2^attempt) + Uniform(0, jitter)

Illustrative example:
baseDelay=1s, maxDelay=60s, jitter=[0..500ms], maxAttempts=5
```

This is an example **application-side** algorithm. Do not document these numbers as ApsaraMQ defaults; products have specific retry policies they may manage themselves. **Avoid double-retries** (SDK retry × application retry × EventBridge retry) that multiply downstream call attempts.

### 16.3. Dead-letter is not a permanent trash bin

A good DLQ requires:

- Original metadata: `eventId`, topic/queue, `schemaVersion`, `deliveryAttempts`, `lastErrorClass`, `firstSeenAt`, `traceId`.
- Narrow access permissions; payloads may hold PII, so encryption and retention must match.
- Alerts on new DLQ counts and **age**; do not wait for retention expiration.
- Triage/reprocess runbook after fixing the root cause; replay with rate limiting and idempotency.
- A policy **forbidding endless automatic redrive back to the original topic**, avoiding poison loops.
- Archiving audit evidence to OSS/log stores if retention needs exceed broker retention.

### 16.4. Not every mode handles DLQ the same way

- SMQ Queue: DLQ via maximum-receives policy, target queue.
- SMQ Topic: subscription-level dead-letter queue when push fails per policy.
- RocketMQ 5.x: dead-letter messages can go to a configured topic, not necessarily a 4.x group queue.
- RabbitMQ: DLX + DLQ binding; queue policy/TTL/nack must match.
- Kafka: **usually requires designing a DLT/DLQ in the application/connector**; do not assume Kafka topics auto-create DLQs.
- EventBridge Event Streams: task retry/fault tolerance/DLQ per config; **DLQ may be disabled by default**.

## 17. Event envelope, schema, and message size

### 17.1. Compact JSON contract

```json
{
  "eventId": "evt-6e1f0a7d",
  "eventType": "lms.enrollment.completed",
  "schemaVersion": 1,
  "aggregateType": "Enrollment",
  "aggregateId": "enr-42001",
  "aggregateVersion": 7,
  "tenantId": "t-13",
  "occurredAt": "2026-11-29T04:30:00Z",
  "traceId": "trace-8a4c",
  "data": {
    "studentId": "stu-1001",
    "courseId": "course-42",
    "enrollmentStatus": "COMPLETED"
  }
}
```

**Never put database passwords, access tokens, raw card details, or full email bodies in messages.** Downstreams should receive only needed fields and fetch sensitive data from authoritative APIs with auth. `traceId` and `eventId` aid observability/dedup; `tenantId` must be validated against producer identity/trust policy.

### 17.2. Event key, type, and version

- `eventId`: event identifier for deduplication; unique across retries.
- `aggregateId`: ordering/partition key, e.g., `enrollmentId`.
- `aggregateVersion`: increments per state change to discard stale events.
- `schemaVersion`: contract version, preventing crashes on new fields.
- `occurredAt`: event time, distinct from `publishedAt`/`receivedAt` to measure pipeline lag.
- `traceId`: links HTTP request, outbox publish, message consume, and side effects.
- `data`: minimized payload; may contain an OSS object pointer if large.

### 17.3. Schema evolution

New consumers should accept **optional additive fields** within the same version when the contract permits. Breaking changes (renaming required fields, changing state meanings) should use a new version/topic or compatible migration during transition.

Never use Java native serialization or arbitrary class deserialization on untrusted broker input. Parse JSON/Avro/Protobuf with schema validation, depth/size limits, and explicit poison-version handling.

### 17.4. Message size limits vary

SMQ 2026 limits messages to 64 KiB; Kafka/RocketMQ/RabbitMQ/EventBridge have different limits by product/edition/instance and configurable maxes. For a 20 MiB payload, the common pattern is:

1. Put the object in a **private OSS bucket** with retention and version/checksum.
2. Publish a small message holding logical bucket name/objectKey/version/checksum/eventId.
3. Consumers use RAM role/STS/short-lived signed URLs with proper permissions.
4. Verify integrity and delete the object per lifecycle **only after confirming all downstreams have processed it**.

Do not send public bucket URLs holding sensitive data and assume that suffices for security.

## 18. Transactional outbox: avoid naive dual-writes to RDS and broker

### 18.1. Dual-write failure windows

```text
Wrong approach A:
UPDATE RDS; COMMIT
publish(event) -> network failure
=> RDS wrote data, downstream NEVER gets the event

Wrong approach B:
publish(event) -> success
UPDATE RDS -> rollback
=> downstream gets an event for a transaction that DOES NOT EXIST
```

Reordering the two calls does not eliminate failure windows. Transactional outbox solves this by **writing the business row + outbox row in the same RDS transaction**.

### 18.2. MySQL lab schema

```sql
-- MySQL 8 / InnoDB LAB example only.
CREATE TABLE enrollment (
    enrollment_id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    student_id VARCHAR(64) NOT NULL,
    course_id VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    version BIGINT NOT NULL
) ENGINE=InnoDB;

CREATE TABLE event_outbox (
    event_id VARCHAR(64) PRIMARY KEY,
    aggregate_id VARCHAR(64) NOT NULL,
    event_type VARCHAR(128) NOT NULL,
    payload_json JSON NOT NULL,
    published_at TIMESTAMP NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_unpublished (published_at, created_at)
) ENGINE=InnoDB;

START TRANSACTION;

INSERT INTO enrollment
    (enrollment_id, tenant_id, student_id, course_id, status, version)
VALUES
    ('enr-42001', 't-13', 'stu-1001', 'course-42', 'COMPLETED', 1);

INSERT INTO event_outbox
    (event_id, aggregate_id, event_type, payload_json)
VALUES
    ('evt-6e1f0a7d', 'enr-42001', 'lms.enrollment.completed',
     JSON_OBJECT('eventId', 'evt-6e1f0a7d',
                 'aggregateId', 'enr-42001',
                 'tenantId', 't-13', 'schemaVersion', 1));

COMMIT;
```

If either INSERT fails, the transaction rolls back both the business row and the outbox row. Do not publish to the broker inside the transaction assuming DB + broker share ACID atomicity; the relay runs **afterward**.

### 18.3. Outbox relay

```mermaid
sequenceDiagram
    participant API as Spring Boot API
    participant DB as RDS Transaction
    participant Relay as Outbox Relay
    participant MQ as Managed MQ
    participant C as Consumer
    API->>DB: BEGIN, business update + INSERT outbox
    DB-->>API: COMMIT
    API-->>API: Return accepted/success
    Relay->>DB: Fetch unpublished outbox rows
    Relay->>MQ: Publish(eventId, payload)
    MQ-->>Relay: Broker accepted
    Relay->>DB: Mark event published
    MQ->>C: Deliver
    C->>C: Idempotent business transaction
    C-->>MQ: ACK after COMMIT
```

A relay can crash **after the broker accepts but before marking published** → the event is published **again** when the relay restarts. Thus **outbox ensures no event is dropped** once the source transaction commits and relay/retries run, **not that the broker receives only one publish**.

- Relays need locking/leases or row claims when running multiple workers concurrently.
- Use a stable `eventId`; never generate a new ID when retrying the same outbox row.
- Per-aggregate ordering must be designed across multiple outbox rows/relay partitions; `created_at` alone does not ensure total order under concurrent transactions.
- Outbox requires retention, batch cleanup, oldest-unpublished-age metrics, retry policies, and archiving if needed.
- For high-throughput CDC, outbox can be streamed via compatible binlog/DTS/Debezium; check actual support in your Alibaba Cloud architecture.

### 18.4. RocketMQ transactional messages are a different option, not identical to outbox

If you use a RocketMQ Transaction topic, half-message/commit/rollback/checker coordinates local DB updates per SDK and product docs. Choose based on code complexity, recovery workflows, provider coupling, and team requirements. **Whichever you choose, downstream consumers must be idempotent and unknown outcomes must be monitored.**

## 19. Idempotent consumer: commit business once, ACK after

### 19.1. Deduplication table

```sql
-- MySQL InnoDB LAB, one row per consumer-purpose + event.
CREATE TABLE consumed_event (
    consumer_name VARCHAR(64) NOT NULL,
    event_id VARCHAR(64) NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;

CREATE TABLE course_access (
    tenant_id VARCHAR(64) NOT NULL,
    student_id VARCHAR(64) NOT NULL,
    course_id VARCHAR(64) NOT NULL,
    granted_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, student_id, course_id)
) ENGINE=InnoDB;
```

A `grant-access` consumer must:

```text
receive(event)
  parse/schema validation + authorization to trust producer
  BEGIN RDS TRANSACTION
    INSERT consumed_event(consumer_name='grant-access', event_id)
      -- unique violation: event already processed -> COMMIT/skip
    UPSERT course_access(tenant, student, course) idempotently
  COMMIT
  ACK / Delete / commit Kafka offset

on business transaction failure:
  ROLLBACK
  do NOT ACK
  apply bounded retry / DLQ policy
```

**Note:** This is an algorithm, not runnable SQL across all engines; upsert syntax differs between MySQL and PG. The `consumed_event` record and business update must share **the same database transaction**; storing dedup keys in Redis with a 30-second TTL allows side effects to repeat on redelivery 2 hours later.

### 19.2. Crash matrix

| Failure point | Consequence | Recovery |
|---|---|---|
| Before DB BEGIN | No side effect yet | Redeliver, process as new |
| After dedup insert, before business write, uncommitted | Transaction rolls back | Redeliver retries cleanly |
| After DB COMMIT, before ACK | DB already updated | Redeliver; unique key skips, ACK |
| ACK succeeds before DB COMMIT (wrong design) | Business effect can be lost | **Never design this way** |
| External email sent, before recording "sent" | Email may be resent | Email provider idempotency key or business reconciliation |
| DLQ receives poison message | Side effect incomplete | Bounded triage/replay after fixing root cause |

### 19.3. Idempotency is not "ignore all duplicates blindly"

An event updating a **state machine** must check `aggregateVersion` and business invariants. If a unique `eventId` is replayed with altered/spoofed payload data, do not trust arbitrary content. Enforce schema validation, producer trust, and consistency policies alongside unique constraints.

## 20. Backpressure, concurrency, and protecting downstreams

### 20.1. Asynchronous throughput still has limits

Suppose a producer emits 5,000 tasks/s for 10 minutes, and a worker pool processes 2,000 tasks/s:

```text
Accumulation rate = 5,000 - 2,000 = 3,000 messages/s
Backlog after 10 min = 3,000 * 600 = 1,800,000 messages

If after the spike the producer drops back to 1,000/s:
Drain capacity = 2,000 - 1,000 = 1,000/s
Drain time for 1.8M backlog ≈ 1,800 s = 30 minutes
```

This is a theoretical calculation **ignoring retries, worker heterogeneity, size/partition skew, throttling, or retention expiry**. It shows that queues **absorb spikes but do not eliminate total work**.

### 20.2. Size concurrent workers to the bottleneck

- Max concurrent worker tasks = `min(worker capacity, DB connections, OSS throughput, provider rate limits)`.
- RabbitMQ `prefetch` bounds unacked messages per consumer; overly high prefetch causes memory pressure and unfairness.
- Kafka partition count caps consumer parallelism within a group.
- RocketMQ FIFO message groups serialize hot keys; adding Pods does not help when only one group is hot.
- SMQ with multiple consumers must balance visibility timeout, retries, and max delivery count.
- Autoscaling by backlog/oldest-age/lag **needs cooldowns, max replicas, and downstream limits**—never scale unboundedly.

### 20.3. Protections when backlog grows

1. Throttle or pause non-critical producers using rate limiting.
2. Prioritize transaction-related events without reordering messages that require FIFO.
3. Add workers within the budgeted capacity of RDS/OSS/email providers.
4. Optimize batch processing/idempotency and connection pooling.
5. Pause poison tasks, route to DLQ with triage, and prevent endless retries from blocking the queue.
6. Check that retention still covers drain/backfill, alerting ahead of expiration.
7. Maintain an audit/operational event log to check for loss if retention is exceeded.

**A retry storm can be worse than the initial spike:** retrying every failed message 10 times turns 5,000/s into tens of thousands of downstream attempts/s. Measure both delivery attempts and unique event processing rates.
## 21. Security: RAM, VPC, broker ACLs, and event data

### 21.1. Four security layers

| Layer | Function | Common mistake |
|---|---|---|
| **RAM (cloud IAM)** | Who can create/modify/delete SMQ/ApsaraMQ/EventBridge, fetch metadata, manage policies | Granting apps `Aliyun*FullAccess` or root AccessKey |
| **Broker authentication/ACL** | Who can publish/subscribe topics/queues/groups, SASL/AMQP accounts, username/password | Assuming a RAM role automatically grants SQL/AMQP publish rights |
| **VPC/private endpoint/TLS** | Network path, source IP, encryption, and CA validation | Opening public endpoint/`0.0.0.0/0` to fix timeouts |
| **Business authorization** | Is the event from a trusted producer? What is the tenant/user allowed to do? | Consumer trusting `tenantId` inside JSON without verification |

- SMQ REST APIs use **RAM permissions** on queues/topics/subscriptions per service actions; use STS/temporary credentials when supported by the SDK, avoiding long-lived AccessKeys in Pods.
- ApsaraMQ Kafka provides SASL authentication/TLS per instance endpoint mode; RocketMQ 5.x configures identity/endpoints differently from 3.x/4.x—do not copy legacy credentials to new SDKs.
- RabbitMQ AMQP uses broker accounts/vhosts/permissions; RAM controls **cloud resources** and does not replace AMQP usernames/passwords by default.
- For ACK workloads, use RAM roles/RRSA/managed secrets appropriate for the product. Kubernetes RBAC does not automatically grant broker permissions.
- Cross-account subscriptions require explicit authorization and auditing, never account-wide exposure.

### 21.2. Network and transport

1. Prefer **private endpoints in the same Region/VPC** as ECS/ACK; verify vSwitch/CNI source IPs, routes, and security groups.
2. Across VPCs/accounts/Regions, use approved private connectivity/VPC peering/CEN architectures.
3. For TCP/AMQP/Kafka, enable TLS when supported by the endpoint/edition, **verifying hostnames/certificates**; never use `trust-all` in production.
4. Never log SASL passwords, broker tokens, STS credentials, or message bodies containing PII.
5. Set quotas per producer/group so one tenant emitting 100,000 messages/s cannot starve other systems.
6. Separate `dev/staging/prod` via instances/topics/queues; avoid sharing user credentials and DLQs without explicit policy.
7. Name topics/queues by function; never create a topic per `userID`, which hits quotas and raises management costs.

### 21.3. Message spoofing/replay threat model

An event can be replayed or forged if producer ACLs are too permissive:

- Consumers accept only allowlisted topics/queues and validate schema/type, tenant, and aggregate references.
- Deduplicate `eventId` with unique constraints and verify versions to prevent state downgrades.
- HTTP subscribers must validate signatures/source policies and prevent SSRF: accept requests only from approved EventBridge/SMQ sources.
- Encrypt sensitive data at rest/in transit with short appropriate retention; omit emails/secrets/card details from payloads.
- Protect OSS payload pointers: keep objects private and grant least-privilege consumer roles rather than indefinite signed URLs.

### 21.4. Avoiding event loops

If a consumer handles OSS `ObjectCreated` and writes thumbnails back into the same prefix an EventBridge rule watches, the output triggers another worker run. Use **prefix filters/separate input-output buckets**, idempotency markers, or output-path exclusions, and bound max attempts.

## 22. Integrating Spring Boot with ApsaraMQ for RabbitMQ — exchanges, queues, and bindings

Spring Boot + Spring AMQP is straightforward for demonstrating **topic exchange → multiple queues**. This is a **RabbitMQ** example, not runnable directly against SMQ/Kafka/RocketMQ. It requires a lab ApsaraMQ for RabbitMQ account, AMQP endpoint/private connectivity, client auth, and TLS per console.

### 22.1. Spring Boot 3.x configuration (illustrative)

```yaml
spring:
  rabbitmq:
    host: ${AMQP_VPC_HOST}
    port: ${AMQP_PORT:5671}
    username: ${AMQP_USERNAME}
    password: ${AMQP_PASSWORD}
    virtual-host: ${AMQP_VHOST:/}
    ssl:
      enabled: true
    publisher-confirm-type: correlated
    publisher-returns: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
```

- `${...}` values are Spring placeholders (written with `$` syntax in the file); pull credentials from a secret store, never commit literals.
- Port 5671 illustrates common AMQP over TLS, **not a guarantee every ApsaraMQ instance uses that port**; copy actual host/port from the console.
- When certificates/CAs are not trusted by default, configure truststore/hostname validation/SSL context explicitly; `ssl.enabled=true` alone does not satisfy all CA requirements.
- `publisher-confirm-type=correlated` only enables returning confirms; **the application must handle confirm/return callbacks and uncertain outcomes**, not rely on auto-config to guarantee safe publishing.
- `acknowledge-mode=manual` requires the consumer to ACK/NACK accurately; forgetting to ACK causes redelivery when channels/connections drop or policies apply.
- `prefetch=10` and concurrency settings here are **lab values**; tune based on CPU, downstream I/O, rate limits, and RabbitMQ instance capacity.

### 22.2. Declaring topology in Java

```java
@Configuration
public class LmsRabbitTopology {
    @Bean
    TopicExchange lmsEvents() {
        return new TopicExchange("lms.events", true, false);
    }

    @Bean
    Queue notificationQueue() {
        return QueueBuilder.durable("lms.notification").build();
    }

    @Bean
    Queue analyticsQueue() {
        return QueueBuilder.durable("lms.analytics").build();
    }

    @Bean
    Binding bindNotification(
            Queue notificationQueue, TopicExchange lmsEvents) {
        return BindingBuilder.bind(notificationQueue)
                .to(lmsEvents).with("enrollment.completed");
    }

    @Bean
    Binding bindAnalytics(
            Queue analyticsQueue, TopicExchange lmsEvents) {
        return BindingBuilder.bind(analyticsQueue)
                .to(lmsEvents).with("enrollment.*");
    }
}
```

**This syntax is a skeleton:** add imports, Spring AMQP dependency, and bean qualifiers if multiple Queue/Exchange beans exist; in production, declare topology via IaC/console with approvals and least privilege (runtime app users may lack permission to create queues/exchanges). Never let an app auto-declare a queue with arguments differing from an existing production definition, which triggers `PRECONDITION_FAILED`.

### 22.3. Producer behind an outbox relay

```java
// Relay publish method only; DO NOT call directly before DB COMMIT.
public void publishOutboxEvent(OutboxRow row) {
    String routingKey = "enrollment.completed";
    rabbitTemplate.convertAndSend(
            "lms.events",
            routingKey,
            row.payloadJson(),
            message -> {
                message.getMessageProperties()
                        .setMessageId(row.eventId());
                message.getMessageProperties()
                        .setContentType("application/json");
                return message;
            });
    // DO NOT mark outbox published here merely because convertAndSend returned.
    // Wait for publisher confirm + handle returned/unroutable messages,
    // then mark published in DB. Unknown outcome => retry with same eventId.
}
```

If the exchange has no matching binding, messages can be **unroutable**: publisher confirm indicates the broker accepted it, yet no queue received it, depending on `mandatory`/return callbacks. In production, enable returns and treat unroutable messages as failures; publish permission alone does not ensure delivery to the intended subscriber.

## 23. Spring Boot manual ACK and idempotent consumer

### 23.1. Rabbit listener skeleton

```java
@Component
public class NotificationListener {
    private final ObjectMapper mapper;
    private final NotificationHandler handler;

    // Constructor dependency injection omitted.
    @RabbitListener(queues = "lms.notification")
    public void handle(Message message, Channel channel)
            throws IOException {
        long deliveryTag = message.getMessageProperties().getDeliveryTag();
        try {
            EnrollmentCompleted event =
                    mapper.readValue(message.getBody(), EnrollmentCompleted.class);

            // Validate schema, producer trust, scope, dedupe + DB COMMIT.
            handler.processIdempotently(event);

            // ACK only after handler commits business state.
            channel.basicAck(deliveryTag, false);
        } catch (InvalidEventException invalid) {
            // Only when DLX/DLQ is configured on the queue.
            channel.basicReject(deliveryTag, false);
        } catch (Exception transientOrUnknown) {
            // Do not requeue infinitely here: use DLX or managed retry workflow.
            channel.basicNack(deliveryTag, false, false);
        }
    }
}
```

**This is a structural sample and will not compile standalone.** Add imports, dependency injection, `EnrollmentCompleted`, `NotificationHandler`, `InvalidEventException`, and concrete exception classification. `IOException` on basicAck/Reject/Nack must be handled alongside channel lifecycle. Without a DLX configured, NACK with `requeue=false` can drop the message per broker policy—never use it blindly on critical data.

**Business exceptions and transient errors differ:** invalid validation should go to DLQ/triage; DB timeouts should use bounded retry/backoff (e.g., delayed queues) before DLQ. Never immediately re-enqueue to the source queue continuously with `requeue=true`.

### 23.2. Idempotent handler illustration

```text
processIdempotently(event):
  assert schema and trusted producer/tenant
  BEGIN RDS TX
    if consumed_event(consumer='notification', eventId) exists:
       COMMIT -> return already processed
    record consumed_event row with unique(consumer, eventId)
    record notification_job(eventId, destination, state='PENDING')
  COMMIT
  external email sender processes job with provider idempotency (if available)
```

Separating **event consumption** from **external email sending** via a durable notification job improves correctness. If you send an email inside the RDS transaction and crash before COMMIT, the email goes out while the DB record is missing; SMTP cannot be rolled back.

### 23.3. If using Spring Kafka or RocketMQ

- **Spring Kafka:** define topic/consumer group `group.id`, separate offset commit from business commit, use manual `AckMode` when needed, configure DLT/error handler by version; same key maps to partition, retention/replay per policy.
- **RocketMQ 5.x:** use SDK/protocol compatible with 5.x brokers, create topics with matching `MessageType` and consumer groups with matching delivery order/retry; do not mix transaction/normal types improperly.
- **SMQ:** use the Alibaba Cloud SDK/API with appropriate RAM/STS, `ReceiveMessage`/`DeleteMessage` with receipt handle; never use `RabbitTemplate` for SMQ REST.
- **EventBridge:** publish events with source/type/id/subject per API/event format and manage event rules/targets; do not use a Kafka producer to publish directly to an EventBridge bus outside an official connector.

## 24. Lab A — SMQ Queue: work queue with retry and idempotency

**Goal:** create a queue for one worker pool, send messages, receive/ACK, and verify redelivery on failure. Redis/Kafka/RabbitMQ are not required for this lab.

### 24.1. Preparation

- Approved Alibaba Cloud lab account/Region, SMQ enabled, RAM user/role with least-privilege permissions to create/read/send/delete the target queue.
- Queue name `lms-certificate-lab`, DLQ `lms-certificate-dlq-lab` with retention/budget/owner.
- Lab ECS/ACK worker with connectivity to SMQ endpoint per docs and credentials provided via STS/secret provider.
- Message body contains only synthetic `jobId`, `tenantId`, and `ossObjectKey`; no credentials or PII.
- Monitor billing, cap message count, and plan resource cleanup.

### 24.2. Creating the queue in SMQ console

1. Go to **SMQ console → Queue Model → Queues → Create Queue** and pick the lab Region.
2. Create the dedicated DLQ `lms-certificate-dlq-lab` first (within quota, appropriate retention).
3. Create the primary queue `lms-certificate-lab`:
   - VisibilityTimeout = **30 seconds** (lab assumption only).
   - LongPollingPeriod = **10 seconds**.
   - Message retention sufficient for the lab, within service limits.
   - Enable dead-letter policy, select the DLQ and maximum receive count, e.g., **3** if supported by UI/quota.
4. Record queue URL/endpoint/Region without writing AccessKeys/secrets into shared notes.
5. Verify IAM grants `SendMessage`, `ReceiveMessage`, `DeleteMessage`, `ChangeMessageVisibility` per role; do not grant all actions to every worker.

### 24.3. Sending and receiving

Sample JSON message:

```json
{
  "jobId": "cert-lab-0001",
  "tenantId": "t-13",
  "courseId": "course-42",
  "outputObjectKey": "lab/t-13/cert-lab-0001.pdf",
  "schemaVersion": 1
}
```

Execute via **console or official SDK**:

1. Send the message to the primary queue; record `MessageId`.
2. Worker A calls `ReceiveMessage` with long polling; receives body + **ReceiptHandle**.
3. Worker validates schema, looks up job state, creates a **simulated** artifact, and writes `DONE` in lab RDS.
4. Only after DB COMMIT succeeds, call `DeleteMessage(ReceiptHandle)`.
5. Worker B polls the same queue concurrently; while the message is inactive, B will typically **not** receive it before visibility expires.
6. Send a new message, receive it, and **intentionally skip deletion**. Wait for VisibilityTimeout; receive again and observe redelivery.
7. If a job takes 45 seconds, call `ChangeMessageVisibility` before the deadline and use the **new receipt handle**, discarding the original handle.
8. Test an invalid message multiple times until it moves to DLQ per policy; do not replay endlessly.
9. Record queue depth, age, delivery count, process time, and duplicate detection results.

**Never use MessageId instead of ReceiptHandle to delete.** MessageId identifies the message, whereas ReceiptHandle is the token for a single receive.

### 24.4. Minimum verification checks

| Test | Expected |
|---|---|
| Send one job and Worker A processes it | RDS job DONE, message deleted |
| Two workers on same queue | One active delivery at a time per visibility |
| Worker crashes before DeleteMessage | Redelivery; idempotency avoids duplicate PDF |
| Visibility expires then delete with old handle | Rejected/invalid per API; use new handle |
| Invalid task exceeds max receive count | Moves to DLQ; alert/triage |
| Queue backlog grows 10× | Workers do not exceed RDS/OSS capacity; alert |
| Queue without permissions | AccessDenied; do not bypass with root credentials |

Documentation: [SMQ Get Started with Queue](https://www.alibabacloud.com/help/en/mns/getting-started/get-started-with-queues), [SMQ Queue](https://www.alibabacloud.com/help/en/mns/developer-reference/queue-queue), [Change visibility](https://www.alibabacloud.com/help/en/mns/developer-reference/changemessagevisibility).

## 25. Lab B — SMQ Topic → two queues: proving fan-out

**Goal:** send an event **once**, and both downstream queues receive **their own copy**.

### 25.1. Lab topology

```text
Topic: lms-enrollment-lab
  Subscription: notif-sub
     endpoint = Queue(lms-notif-lab)
  Subscription: analytics-sub
     endpoint = Queue(lms-analytics-lab)

Producer publishes EnrollmentCompleted once
  => notif queue receives one copy
  => analytics queue receives one copy
```

### 25.2. Steps

1. Create two **SMQ queues** `lms-notif-lab` and `lms-analytics-lab` (and separate DLQs if desired).
2. Create SMQ topic `lms-enrollment-lab` in the same Region.
3. Go to **Topic Model → Topics → View Subscriptions → Create Subscription** and select push type **Queue** for each queue.
4. Create subscriptions `notif-sub` and `analytics-sub` pointing to the exact receive endpoints; verify access/bindings/permissions.
5. Publish JSON `EnrollmentCompleted` with a fixed `eventId` and synthetic `tenantId`.
6. Receive messages from **both queues** via SDK/console. If SMQ's subscription envelope format differs from the raw body, parse per the `SIMPLIFIED/JSON/XML` format chosen in the UI.
7. Delete the message from the notif queue after processing while keeping the analytics message undeleted; prove independent progress.
8. Let the analytics consumer fail/expire visibility; the notif queue is not rolled back.
9. Create a third subscriber **after publishing**, observing that new subscribers do not automatically receive past events.
10. Clean up the topic, subscriptions, queues, and DLQs after the lab per permissions.

### 25.3. Common pitfalls

- Creating **one queue** with two consumers from different services and calling it "fan-out." That is only load balancing.
- Forgetting queue subscription endpoints: publishing succeeds, yet downstreams receive nothing.
- Confusing 1-day topic retention with up to 7-day queue retention.
- A subscriber returning 500 and exceeding retries without a DLQ; events may be lost per policy.
- Sharing a single database account/secret across all subscribers.

Documentation: [SMQ topic overview](https://www.alibabacloud.com/help/en/mns/developer-reference/topic-topic), [SMQ topic getting started](https://www.alibabacloud.com/help/en/mns/getting-started/get-started-with-topics), [SMQ subscriptions](https://www.alibabacloud.com/help/en/mns/create-a-subscription).

## 26. Lab C — RocketMQ 5.x topics and consumer groups

**Goal:** distinguish independent consumer groups from competing consumers **within the same group**, then evaluate MessageGroup ordering if provisioned in the lab.

### 26.1. Preparation

- Approved ApsaraMQ for RocketMQ **5.x** instance; gRPC/SDK/endpoint, auth credentials, and VPC per docs.
- One `NORMAL` topic `lms-enrollment-lab`.
- Two groups: `lms-notification` and `lms-analytics`; 1–2 consumers per group.
- Producer emits small JSON events, all carrying `eventId`/`aggregateId`.

### 26.2. Execution

1. Create a NORMAL topic and two consumer groups with concurrent delivery.
2. Start two consumers in the notification group and one consumer in the analytics group.
3. Producer sends 20 events with distinct `eventId`s.
4. Verify the notification group receives 20 events in total split across the two instances (not 20 each).
5. Verify the analytics group independently receives all 20 events per its own progress.
6. Cause one notification consumer to fail processing an event; observe retry counts, group lag, and dead-letter policy.
7. Inspect message traces and correlate `eventId`/topic/group; never rely on arbitrary `sleep` to verify correctness.
8. For FIFO testing, create a **separate FIFO topic** and **ordered group**; set `MessageGroup=enrollmentId` and publish sequential state changes for the same enrollment from one producer.
9. Send events across two MessageGroups and observe parallelism; verify ordering within the same group while observing head-of-line blocking when one event retries.
10. Do not send FIFO messages to a NORMAL topic because 5.x rejects type mismatches; tear down resources after the lab.

Documentation: [RocketMQ 5.x topics](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/topic), [Consumer groups](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-groups), [Ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1).

## 27. Lab D — RabbitMQ routing with Spring AMQP

**Goal:** demonstrate topic exchange + two queues + routing keys, publisher confirms, ACK, and DLX.

### 27.1. Topology

1. Create exchange `lms.events` of type **topic**.
2. Create queues `lms.notification`, `lms.analytics`, and an appropriate DLQ.
3. Bind `notification` queue with `enrollment.completed`.
4. Bind `analytics` queue with `enrollment.*`.
5. Run the Spring AMQP topology from Section 22 **in the lab only**, avoiding auto-declaration on pre-provisioned production.
6. Publish an event with routing key `enrollment.completed`; **both queues** must receive a copy.
7. Publish `payment.captured`; neither binding matches → verify producer return/unroutable logic rather than treating it as successful delivery to a business target.
8. Worker ACKs after DB transaction; test NACK/reject → DLX (if configured) and watch queue depth.
9. Compare `prefetch` 1 vs 10 with slow-processing messages, checking fairness and unacked counts.
10. Test a duplicate `eventId` with unique dedup in lab RDS; side effect applies only once.

### 27.2. Distinguishing from Kafka/RocketMQ

A RabbitMQ exchange does not maintain a long-term log for new groups to replay after ACK. If multi-day audit/replay is needed, persist events to OSS/Kafka/database event archives. Never equate RabbitMQ routing pattern `enrollment.*` with Kafka partition filtering; they are different mechanisms.

## 28. Lab E — Kafka partitions and offsets (design or lab environment)

If provisioned a lab ApsaraMQ for Kafka instance:

1. Create topic `lms-clickstream-lab` with partition count matching quota/SKU/throughput; e.g., 3 partitions **for lab only**.
2. Producer sends 30 events keyed by 3 session IDs (with distinct eventIds).
3. Create consumer group `analytics-lab` with 2 consumers; inspect partition assignments and offsets.
4. Create another group `fraud-lab` and verify both groups read data independently.
5. Start a fourth consumer in `analytics-lab` when only 3 partitions exist; observe one consumer sitting without an assignment.
6. Have a consumer process a business side effect and simulate a crash before offset commit; restart and verify idempotency.
7. Reset offsets **only on the lab topic/group**, re-consume within retention; never reset production offsets in a way that triggers duplicate side effects.
8. Verify partition keys preserve order for the same key, without total order across session IDs.
9. Record input TPS, consumer lag, time-to-drain, storage/retention cost, and group rebalance times.
10. Clean up lab topics/groups/instances as permitted.

If budget is unavailable, run a **partition assignment/offset table simulation on paper**; do not fabricate benchmark results and do not provision a real Kafka cluster unnecessarily.

## 29. Metrics and alerts for messaging systems

### 29.1. Core indicators

| Metric | Meaning | Trigger/diagnosis |
|---|---|---|
| Producer send TPS/errors | Publish traffic/broker issues | Publish failures, throttling |
| Publish-to-available latency | Enqueue speed | Broker/network backpressure |
| Consumer delivered/acked TPS | Real processing throughput | Worker rate to downstream |
| **Backlog/queue depth** | Messages waiting to be processed | Under-provisioned workers or poison blocking |
| **Oldest unprocessed age** | Latency of oldest pending event | Approaching retention expiry/SLO breach |
| Kafka consumer lag/offset | Max offset − committed offset per partition | Slow/idle/rebalancing group |
| RocketMQ consumer group lag/retries | Progress per group | One failing downstream does not affect other groups |
| SMQ inactive/active messages | In-flight vs available, visibility | Worker crashes/timeouts |
| RabbitMQ ready/unacked counts | Queue state/prefetch | Stuck consumers, unacked buildup |
| Delivery attempts/redelivery rate | Processing duplicates/retries | Downstream errors, idempotency failures |
| Dead-letter arrival rate/age | Poison messages | Contract/security/business issue |
| Outbox oldest unpublished age | DB committed but not yet published | Relay outage/unknown broker outcomes |
| End-to-end event age | Source commit → downstream persisted | Business freshness SLA |
| Processor p95/p99 and errors | Worker performance | Timeouts/slow external APIs |
| Downstream DB/OSS connections | Off-broker bottleneck | Scaling workers can break the DB |
| Messages bytes/sec | Bandwidth/storage/network | TCO and quotas |
| RAM/ACL denied events | Unauthorized access | Security misconfig/attack |
| Cost per processed event | Operational efficiency | Billing/retention/replicas |

### 29.2. End-to-end tracing

Propagate `traceId` from the HTTP request, outbox row, publish, receive, and DB mutation through to notification jobs. Never treat a broker's `messageId` as the business idempotency ID; on publish retries, the broker may issue a new `messageId` for **the same `eventId`**. Distinguish:

- `eventId`: stable logical event ID.
- `brokerMessageId`: broker identifier for a single physical publication.
- `traceId`: correlation ID for a request journey.
- `deliveryAttempt`: consumer attempt counter.
- `aggregateId`: ordering/version key.

Never create Prometheus metric labels for every `eventId`/`userId` to avoid high cardinality. Use sampling in SLS/traces and aggregate group/topic labels.

### 29.3. Alerting by backlog age

Backlog = 200,000 messages might be normal if workers handle 100,000/s, yet critical if workers handle only 100/s. **Oldest age and drain ETA** are usually more informative than backlog count alone.

```text
estimated_drain_seconds =
    backlog / max(epsilon, consume_rate - new_produce_rate)

If consume_rate <= new_produce_rate:
    backlog tends to keep growing; no finite ETA.
```

Configure alerts by **business deadline**: enrollment email ≤2 minutes, access grant ≤30 seconds, analytics ≤5 minutes (**hypothetical** numbers). Even on the same topic, each group has a different SLA.

## 30. Cost: a cheap queue does not guarantee a cheap system

### 30.1. TCO components

```text
Monthly Messaging TCO =
    Broker instance/edition capacity or per-request charges
  + storage/retention/replicas
  + message size and ingress/egress/traffic
  + partition/topic/queue and subscription overhead
  + cross-region/cross-VPC network fees
  + ECS/ACK/Function Compute worker CPU/memory
  + RDS/OSS/notification downstream processing
  + DTS/Flink/EventBridge integration and transformations
  + observability/SLS/CloudMonitor/trace retention
  + DR/replay/DLQ storage and incident operations
```

- **SMQ**: queue/topic operations, delivered copies, requests/traffic, and retention per current billing model. Fan-out from 1 event to 5 subscriptions increases total deliveries.
- **RocketMQ**: instance/specification, TPS/messages, message type, storage/retention, and traces per service/edition; FIFO/transaction overhead does not always equal NORMAL.
- **Kafka**: instance capacity, partition count, disk/retention, ingress/egress, traffic, replicas, and client connections.
- **RabbitMQ**: instance/broker resources, queues, exchange routing, connections/channels, and message retention.
- **EventBridge**: event operations/rules/routing/stream tasks, deliveries, and downstream services.
- **Workers**: queues smooth HTTP peaks without reducing the actual number of business actions required. Retries can sharply inflate costs during dependency outages.

### 30.2. Delivery count example

One `EnrollmentCompleted` event:

- 1 producer publish to topic.
- 3 subscriptions: notification, access, analytics.
- Each subscription processes one copy ⇒ at least **3 deliveries** to 3 targets.
- Notification fails twice and succeeds on the third attempt ⇒ at least **5 total processing attempts**, excluding producer retries and other broker billing.

**Never multiply 1 million events × publish unit price while ignoring subscription count, redeliveries, downstream APIs, and message size.**

### 30.3. Illustrative cost table, not an actual quote

| Line item | Option A — Queue (hypothetical USD/month) | Option B — Event topic (hypothetical USD/month) |
|---|---:|---:|
| Broker/operations | 80 | 150 |
| Storage/retention | 20 | 35 |
| Worker capacity | 100 | 180 |
| Network and monitoring | 30 | 45 |
| DLQ/replay/ops | 20 | 40 |
| **Total** | **250** | **450** |

Figures are **hypothetical arithmetic examples**, not 2026 Alibaba Cloud prices. If Option B decouples three independent systems and isolates failures, \$450 may be justified; if only a single task exists, SMQ Queue may be simpler. Pull actual pricing by **Region/Edition/SKU and usage**, testing normal load, 5× spikes, and outage drain/replay.

### 30.4. Overlooked costs

- SMS/email provider fees on duplicate notifications.
- RDS write load/idempotency inserts, outbox retention/cleanup/CDC.
- Fan-out × subscribers, retries × attempts, manual DLQ remediation.
- SSL handshakes/connection churn from many Pods.
- Cross-region replication, backups, and operator labor.
- Multi-day Kafka log retention with high-throughput payloads.
- ApsaraMQ trace/CloudMonitor/SLS log retention and BI dashboards.
- Uncleaned lab instances left running after learning.

## 31. Messaging incident runbook: protect data before scaling workers

### 31.1. When producers fail to publish

1. Identify which events already **COMMITted in RDS**; check outbox pending age and error codes.
2. Check endpoint/VPC/ACL/TLS, instance health, quota/topic message type, and payload size.
3. Do not generate a new `eventId` on retries: use the **same logical eventId** with bounded exponential backoff.
4. If the broker returns a timeout with unknown outcome, check tracing/maybe-delivered; **retry safely with an idempotent consumer**.
5. Cap producer TPS to avoid retry storms; alert if oldest unpublished exceeds SLO.
6. Never delete aged outbox rows without a recovery decision.
7. Once the broker recovers, replay the outbox **with rate limiting** and check duplicate/failed counts.

### 31.2. When consumer backlog grows

1. Inspect backlog/oldest age **by queue/topic/group/partition**, not just an instance-wide metric.
2. Check worker readiness, concurrency, CPU, memory, GC, client connection pools, and downstream timeouts.
3. Check poison messages/retry loops, DLQ growth, and stale consumer group offsets.
4. Check partition skew/hot MessageGroup keys, RabbitMQ unacked/prefetch, and SMQ invisibility.
5. When adding workers, enforce max replicas and verify RDS/OSS/SMS provider headroom.
6. Throttle non-critical producers or postpone batch jobs while still within retention.
7. Prioritize business-critical queues without breaking per-aggregate ordering.
8. Compute drain ETA; alert before oldest messages expire past retention.
9. Validate schema/business correctness after replay, not merely backlog clearance.
10. Record the incident timeline from source commit → delivered → ack/failed.

### 31.3. When DLQ grows rapidly

- Block automatic redrive from DLQ back to the original topic if a loop exists.
- Classify into **invalid schema, security deny, transient downstream, or business conflict**.
- Inspect `eventId`, `schemaVersion`, `aggregateId`, consumer group, retry count, and redacted payload.
- Preserve evidence before retention expires and restrict read access to sensitive messages.
- Fix producer/consumer code or permissions in lab/staging and validate with a canary.
- Replay with rate limits and idempotency; **do not** arbitrarily edit signed/audited event payloads.
- After replay, reconcile business state and archive DLQ evidence per retention policy.

### 31.4. When message loss is suspected

**Never conclude the broker lost data just because a consumer does not see a message.** Check in order:

1. Did the RDS business COMMIT produce an outbox row?
2. Did the outbox relay publish and receive a broker confirm?
3. Was the message routed to the right topic/exchange/binding/subscription?
4. Which consumer group/queue are you inspecting? Was group ID, tenant, or Region mixed up?
5. Did filter tags/routing keys drop the event?
6. Is the message still within retention, or already DLQed, discarded, or ACKed?
7. With Kafka, did committed offsets or consumer assignments skip the record?
8. With SMQ, is the message inactive due to an unexpired visibility timeout?
9. With RabbitMQ, was there a publisher confirm while a return/unroutable callback was ignored?
10. With RocketMQ 5.x, are topic `MessageType`, traces, and retry policy compatible?
11. With EventBridge, are rule/target/filter/transform and task DLQ configured?
12. If delivered, did downstream idempotent state or DB errors get logged completely?

## 32. Troubleshooting by symptom

| Symptom | Possible cause | Resolution |
|---|---|---|
| SMQ Queue receives no tasks | Wrong Region/queue endpoint, IAM/allowlist | Check queue, endpoint, RAM, and payload |
| SMQ ReceiveMessage returns empty despite non-zero depth | Messages inactive/invisible, long polling/filter | Check in-flight, timeouts, and queue metrics |
| SMQ DeleteMessage fails | Stale/expired ReceiptHandle | Re-receive and use current handle |
| SMQ message reappears | Worker crash/visibility expiry | Idempotency, adjust visibility, extend via proper API |
| SMQ Topic published yet one queue lacks events | Subscription/binding/format/filter | Verify active subscription and target queue |
| Fan-out reaches only one downstream | Services share the same queue | Use topic → multiple subscriptions/queues |
| RocketMQ FIFO publish rejected | NORMAL topic type or wrong group mode | Dedicated FIFO topic, ordered group |
| RocketMQ same MessageGroup out of order | Concurrent/multiple producer senders | Serialize production + versioning |
| RocketMQ normal and transaction messages mixed | 5.x single message type constraint | Split topics by type |
| RocketMQ one group lags while another is healthy | That group's consumers failing/retrying/DLQing | Diagnose that specific group |
| Kafka group has 6 consumers, only 3 active | Topic has 3 partitions | Align consumer count with partition count |
| Kafka re-consumes processed message | Offset committed after business commit | Dedupe `eventId`; normal in at-least-once |
| Kafka skips message after crash | Offset committed early before side effect | Fix ACK/commit policy, replay within retention |
| Kafka same key lands on different partition after resize | Partition count/mapping changed | Ordering migration/version safeguards |
| RabbitMQ publisher confirm OK, queue empty | Missing routing binding/mandatory returns | Check exchange, routing key, return callbacks |
| RabbitMQ `PRECONDITION_FAILED` on startup | Queue/exchange auto-declared with mismatched args | IaC/console reconciliation; do not blindly alter prod |
| RabbitMQ queue ready low, unacked growing | High prefetch/hung consumers | Tune prefetch, timeouts, safe restart |
| RabbitMQ continuously requeues poison message | Infinite `basicNack(requeue=true)` | DLX/delayed retry/triage |
| RabbitMQ DLX missing messages | Wrong DLX binding/routing key, unset policy | Check queue arguments/target binding |
| EventBridge rule does not trigger | Source/type/filter mismatch or unsupported service event | Rule debugging, sample event/schema |
| EventBridge target fails with no DLQ | DLQ disabled/skip policy | Enable proper retry/DLQ per component |
| Outbox pending grows after RDS commit | Relay down/broker publish errors | Relay health, publish confirms, retries |
| Email sent twice | Consumer redelivery, provider call unknown outcome | Idempotent job/provider key/reconciliation |
| Business state out of order | No version/order key, concurrent consumers | Partition/MessageGroup per aggregate + version |
| Scaling workers fails to drain backlog | Downstream bottleneck/hot partition | RDS/OSS quotas, skew, retry load |
| Message size exceeds SMQ limit | Large payload/binary embedded in JSON | Use OSS pointer and checksum |
| SSL handshake/AMQP auth fails | Wrong CA/hostname/credentials/endpoint | TLS verification, broker account/ACL |
| AccessDenied despite Kubernetes Role | RAM/broker identity differs from K8s RBAC | Grant product-appropriate permissions |
| Sudden cost spike | Retries × fan-out, retention, workers, logging | Cost breakdown, retry budgets, DLQ |
| Dashboard stale despite empty queue | Downstream write failed/BI cache | End-to-end `data_as_of`, reconciliation |

## 33. 48-scenario test matrix

| Test | Scenario | Expected outcome |
|---|---|---|
| T1 | One certificate job sent to SMQ Queue | One active worker processes per visibility |
| T2 | Two workers on one queue | Competing consumers; not both processing every message |
| T3 | Worker crashes before ACK/delete | Redelivery, idempotent handling |
| T4 | Use MessageId to delete SMQ message | Wrong API; must use ReceiptHandle |
| T5 | Visibility timeout shorter than processing | Concurrent duplicate delivery can occur |
| T6 | ChangeMessageVisibility | New handle issued; old handle invalidated |
| T7 | SMQ long polling | Reduces empty polls compared to busy loops |
| T8 | SMQ message larger than 64 KiB | Do not use for large binary payloads |
| T9 | SMQ Queue exceeds retention | Risk of event loss; alert ahead of expiry |
| T10 | SMQ Topic with two queue subscriptions | Each queue receives its own copy |
| T11 | New subscription created after event | Does not receive full history by default |
| T12 | One subscriber fails, other stays healthy | Backlog/retries isolated per subscription |
| T13 | Wrong SMQ Topic filter tag | Message not routed to that subscription |
| T14 | One queue shared by notification and analytics consumers | No fan-out; redesign |
| T15 | RocketMQ NORMAL topic, sending FIFO | 5.x broker rejects message type mismatch |
| T16 | RocketMQ NORMAL topic + two groups | Both groups receive stream independently |
| T17 | RocketMQ one group with three consumers | Load-shared, no triple side effects |
| T18 | RocketMQ FIFO same MessageGroup, serial producer | Processed in order within group |
| T19 | RocketMQ FIFO two MessageGroups | No total ordering across groups |
| T20 | RocketMQ FIFO hot key retry | Head-of-line blocking within that group |
| T21 | RocketMQ transaction local DB rollback | Half-message not exposed for consumption |
| T22 | RocketMQ transaction status UNKNOWN | Checker queries source DB, no in-memory guessing |
| T23 | Kafka 3-partition topic / 5-consumer group | Only 3 consumers get useful assignments |
| T24 | Kafka topic with two consumer groups | Both groups track offsets independently |
| T25 | Kafka same-key events serial production | Partition ordering preserved by key |
| T26 | Kafka commit offset before DB commit | Risk of losing side effects |
| T27 | Kafka DB COMMIT before offset commit then crash | Replay occurs; requires idempotency |
| T28 | Kafka offset reset within lab retention | Replays cleanly; outside retention no record exists |
| T29 | RabbitMQ topic exchange + two bound queues | Both queues receive copies per bindings |
| T30 | RabbitMQ direct exchange exact routing | Only matching-key bound queue receives |
| T31 | RabbitMQ fanout exchange | Every bound queue receives a copy |
| T32 | RabbitMQ publisher confirms yet unroutable | Requires return callback/binding validation |
| T33 | RabbitMQ auto-declares queue with different args | Precondition failure; fix topology |
| T34 | RabbitMQ ACK before business commit | Design flaw; processing may be lost |
| T35 | RabbitMQ continuous NACK requeue | Retry storm; needs backoff/DLX |
| T36 | RabbitMQ misconfigured DLX binding | Fails to store in DLQ as expected |
| T37 | EventBridge rule does not match source | Does not deliver to target |
| T38 | EventBridge Stream fault tolerance allowed without DLQ | Events can be discarded after retries |
| T39 | Source RDS COMMIT but publish fails (dual-write) | Outbox keeps pending row for retry |
| T40 | Relay publish accepted, crashes before mark published | Duplicate publish; consumer deduplicates |
| T41 | Consumer DB COMMIT, crashes before ACK | Redelivery; unique `consumed_event` blocks repeat |
| T42 | Consumer external email succeeds, DB not marked sent | Provider idempotency/reconciliation |
| T43 | Duplicate eventId with different payload | Validate integrity/version; do not trust blindly |
| T44 | Consumer group backlog rises while broker is healthy | Investigate downstream bottleneck/poison/skew |
| T45 | Workers scale endlessly when RDS at max connections | Design flaw; bulkhead/max replicas |
| T46 | Event JSON contains access token/PII | Fails security/data minimization |
| T47 | Public broker endpoint/allow-all for debugging | Fails security; enforce VPC/TLS/ACL |
| T48 | Non-idempotent DLQ replay | Can multiply business effects; must dedupe |

**Failure tests (skipping ACK, duplicate injection, offset resets, failovers, DLQ, security) must only run in authorized lab environments with rollback; never inject faults or replay unconditionally in production.**

## 34. Case study: event system for student payment

**Hypothetical context:** an education platform has 700,000 students, enrollment/payment transactions in RDS MySQL, 20 Spring Boot Pods on ACK, and certificate files in OSS. A successful payment must send an email, grant course access, emit analytics events, and dispatch a partner webhook (a few minutes' delay is acceptable). Peak is 4,000 events/second during flash sales; access grants and emails must never duplicate, and downstream groups have different SLAs.

### 34.1. Four options

| Option | Design | Best when | Drawbacks |
|---|---|---|---|
| **A. Single SMQ Queue** | One queue, workers execute all side effects | Single workflow with complete worker orchestration | Couples side effects, no independent fan-out |
| **B. SMQ Topic + 4 queues** | Separate topic subscriptions for email/access/analytics/webhook | Decoupled microservices, moderate load, simple REST SDK | Lacks Kafka-style historical replay, quotas/retention |
| **C. RocketMQ Topic + groups** | Groups for notification/access/analytics/webhook | Multi-group business events needing FIFO/transactions/delay | Topic message type/group setup, operations, and cost |
| **D. Kafka Topic + groups** | Partitioned event log, multiple groups, replay | Clickstream/CDC/analytics/event history | Partition/offset/consumer tuning, heavier for small queue needs |

The initial recommendation is **not always one service**. If you only need one PDF job/day, SMQ Queue suffices. For transactional events across microservices, RocketMQ or SMQ Topic → queues makes the shortlist; if analytics/ML needs streaming/historical replay, Kafka merits a PoC. For OSS/SaaS events, EventBridge can route to the broker.

### 34.2. Candidate design: Outbox + topic/fan-out

```mermaid
flowchart LR
    API["Payment API"] --> RDS[("RDS COMMIT\npayment/enrollment")]
    API --> OB[("Outbox same TX")]
    OB --> RELAY["Outbox relay"]
    RELAY --> TOPIC[("Managed Topic\nSMQ/RocketMQ/Kafka")]
    TOPIC --> G1["Notification subscription/group"]
    TOPIC --> G2["Access-grant subscription/group"]
    TOPIC --> G3["Analytics subscription/group"]
    TOPIC --> G4["Partner webhook subscription/group"]
    G1 --> N[("Notification jobs\nemail provider key")]
    G2 --> A[("Access RDS\nunique(tenant,student,course)")]
    G3 --> DW[("AnalyticDB/Hologres")]
    G4 --> W["Webhook dispatcher\nretry/DLQ"]
```

### 34.3. Design checklist for submission

1. Distinguish `PaymentCaptured` as an **event** and `SendReceiptEmail` as a **command**.
2. Choose primary broker/model, explaining groups/subscriptions and fan-out mechanics.
3. Define event envelope with `eventId`, `tenantId`, `aggregateId`, `schemaVersion`, `traceId`.
4. Design producer RDS transaction + outbox, relay publish confirms, and retries using the same `eventId`.
5. Design idempotent access grant with SQL unique key; prevent duplicate grants.
6. Design external email idempotency (provider key or durable notification job).
7. Define ordering scope by `enrollmentId` and handle version gaps.
8. Specify transient retries vs poison schema handling, per-subscriber DLQs, and retention.
9. Set SLOs: access grant ≤30 s, notification ≤2 min, analytics ≤5 min (**hypothetical**).
10. Plan handling a 1-million-message backlog and capping consumer capacity to RDS limits.
11. Design private VPC, RAM/ACL/TLS, secrets, auditing, and tenant scoping.
12. Cap message body sizes, passing large data via private OSS pointers.
13. Select metrics and alerts: outbox lag, group lag, DLQ age, p99 processing, unique event rate.
14. Estimate TCO by `events × subscribers × retries` plus workers/DB/OSS/logs.
15. Document canary/rollback procedures without dropping committed events or arbitrarily resetting production offsets.

### 34.4. Architecture Decision Record template

```text
Decision ID / review date:
Producer and source of truth (RDS):
Event types and business contracts:
Event ID and aggregate ordering key:
Command queues vs domain event topics:
Broker: SMQ / RocketMQ / Kafka / RabbitMQ / EventBridge
Instance/Edition/Region/Network:
Topic/queue/group/subscription topology:
Average/peak msg TPS, size and fanout:
Payload max, OSS pointer/retention:
Delivery guarantees and retry limit:
ACK/visibility/offset/consumer logic:
Outbox and publisher-confirm design:
Idempotency database schema + external effects:
Retry/DLQ routing and retention:
Consumer count/prefetch/partitions/message groups:
Backlog/oldest age alert thresholds:
Security: RAM, ACL, VPC/TLS, STS, PII:
Recovery, replay, reconciliation and RTO:
Cost at normal load, peak x5 and outage recovery:
POC results / owner / follow-up:
```

## 35. Self-check questions

1. **Where do queues and topics differ most?** Queues typically distribute work across competing workers; topics fan out via independent subscriptions/groups.
2. **Do two consumers on the same SMQ Queue both process every message?** No.
3. **Can one SMQ Topic fan out to two queues?** Yes, via two subscriptions.
4. **What was SMQ formerly named?** Message Service (MNS), now Simple Message Queue.
5. **What is ReceiptHandle used for?** Deleting or extending visibility of a single receive attempt, not `MessageId`.
6. **Does VisibilityTimeout expiring mean a message was processed?** No; it can be redelivered.
7. **How long can an SMQ Queue retain messages per 2026 limits?** Up to 7 days per docs; check Region/current limits.
8. **What is SMQ Topic retention per 2026 limits?** Up to 1 day per docs; subscribed queues have their own retention.
9. **What does a RocketMQ topic contain?** One or more MessageQueues for storage/routing.
10. **Do three consumer groups subscribed to the same RocketMQ topic receive independent streams?** Yes, per subscriptions.
11. **Do three Pods in the same RocketMQ group all process the same message?** No; they share load.
12. **Can a FIFO message be sent to a RocketMQ 5.x NORMAL topic?** No, each topic has a single type.
13. **At what scope does RocketMQ FIFO order messages?** Per `MessageGroup` under proper production/order conditions.
14. **What does a RocketMQ TRANSACTION half-message do?** Temporarily hides the message pending commit/rollback per local transaction.
15. **What happens with a 6-member Kafka consumer group on a 3-partition topic?** Some members sit idle.
16. **What is the risk of committing a Kafka offset before writing to the DB?** Losing side effects on crash.
17. **Does a Kafka ACK immediately remove the message from the topic?** No, retention governs cleanup.
18. **Does a RabbitMQ producer publish directly to a queue?** Usually it publishes to an exchange, which routes to queues.
19. **Is a RabbitMQ topic exchange the same as a Kafka topic?** No; one does wildcard routing, the other is a partitioned log.
20. **What does a RabbitMQ fanout exchange do?** Copies the message to every matching bound queue.
21. **Is one RabbitMQ queue with multiple consumers fan-out?** No, competing consumers.
22. **Does a publisher confirm guarantee at least one queue received the message?** No if unroutable messages/returns are ignored.
23. **What is a DLX for?** Routing rejected/expired/dead-lettered messages to a triage queue.
24. **Can EventBridge replace a Kafka replay archive?** Not by default.
25. **What is an appropriate setup for EventBridge with an OSS ObjectCreated source?** Rule → SMQ/Function Compute target.
26. **Can at-least-once produce duplicates?** Yes; idempotent consumers are mandatory.
27. **Does broker exactly-once ensure an email is sent strictly once?** No if the external effect sits outside the transaction scope.
28. **Why is transactional outbox needed?** To avoid losing events from dual-write RDS COMMIT / publish failures.
29. **Can an outbox relay publish duplicates?** Yes, on crash after confirm before marking published.
30. **When should a message be ACKed/deleted?** Only after the side effect is durably committed.
31. **Does an SMQ DLQ reset retention from scratch?** Per queue DLQ docs, retention does not reset upon transfer.
32. **Does Kafka auto-create a DLT for every topic?** No; it is designed via application/connector.
33. **Does adding workers always clear a backlog?** No if the bottleneck is RDS/OSS/hot partitions.
34. **Should MessageGroup be per user or global?** Per aggregate needing order, avoiding global serialization.
35. **Can messages carry passwords/AccessKeys?** No; enforce data minimization/secrets and IAM.
36. **Does RAM FullAccess replace broker ACL/SASL and business authorization?** No.
37. **Is unbounded DLQ replay safe?** No; it can cause poison loops and duplicates.
38. **Should two subscriptions sharing an eventId share one `consumed_event` row?** Use `(consumer_name, event_id)` because each service needs its own side effect.
39. **Can Kafka read infinite history?** No; it is bounded by retention and disk/billing.
40. **What should drive queue/topic selection?** Receiver contracts, ordering, reliability, replay, throughput, security, and TCO.

## 36. Official reference documentation (verified as of 29/11/2026)

These resources help verify **2026 product names, service capabilities/limits**, and APIs. Before running on a real account, verify **Region, instance version, SDK/gRPC/AMQP/Kafka protocol, quotas, and billing**:

1. [SMQ Queue overview (06/2026)](https://www.alibabacloud.com/help/en/mns/developer-reference/queue-queue): At-least-once, visibility, long polling, and retention.
2. [SMQ Topic overview](https://www.alibabacloud.com/help/en/mns/developer-reference/topic-topic): publish-subscribe, filtering, Queue/HTTP/SMS endpoints.
3. [SMQ limits (05/2026)](https://www.alibabacloud.com/help/en/mns/product-overview/limits): 64 KiB, queue/topic retention, batch, subscriptions.
4. [SMQ Queue getting started](https://www.alibabacloud.com/help/en/mns/getting-started/get-started-with-queues): creating queues and send/receive.
5. [SMQ Topic getting started](https://www.alibabacloud.com/help/en/mns/getting-started/get-started-with-topics): creating topics and queue subscriptions.
6. [SMQ Create Subscription (08/2026)](https://www.alibabacloud.com/help/en/mns/create-a-subscription): queue/HTTP push, tags/retries.
7. [SMQ ChangeMessageVisibility](https://www.alibabacloud.com/help/en/mns/developer-reference/changemessagevisibility): extending timeout and new receipt handles.
8. [SMQ dead-letter queue (06/2026)](https://www.alibabacloud.com/help/en/mns/developer-reference/dead-letter-queue): maximum receive count and retention.
9. [SMQ subscription DLQ](https://www.alibabacloud.com/help/en/mns/developer-reference/dead-letter-queue-1): per-subscription dead-lettering.
10. [RocketMQ 5.x Topics (09/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/topic): topic types NORMAL/FIFO/DELAY/TRANSACTION/LITE.
11. [RocketMQ 5.x MessageQueues](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/message-queues): topic queues/offsets.
12. [RocketMQ 5.x ConsumerGroups](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-groups): subscriptions/order/retry.
13. [RocketMQ 5.x Ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1): MessageGroup and ordering conditions.
14. [RocketMQ 5.x Transaction messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/transactional-messages): half-message and checker.
15. [RocketMQ 5.x dead-letter messages (06/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages): DLQ processing.
16. [Kafka Consumer Best Practices (03/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/use-cases/best-practices-for-consumers): consumer groups, assignment, lag.
17. [Kafka topic partitions (10/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/use-cases/how-to-set-the-number-of-topic-partitions-for-a): partition capacity and SKU recommendations.
18. [Kafka Manage offsets](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/how-can-i-manage-consumer-offsets-in-the-console): committed offsets/reset.
19. [Kafka Service architecture](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/service-architecture): publish-subscribe.
20. [RabbitMQ Exchange semantics (03/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/exchange-definition): direct/topic/fanout/headers/delayed/hash.
21. [RabbitMQ manage exchanges](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/user-guide/manage-exchanges): bindings/routing.
22. [RabbitMQ dead-letter exchanges (09/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/dead-letter-exchange): DLX/DLQ.
23. [RabbitMQ delayed messages](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/delayed-messages): delay patterns/head-of-line risk.
24. [RabbitMQ FAQ (10/2026)](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/support/rabbitmq-faq): prefetch, ack, retention.
25. [EventBridge targets](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-target-overview): event routing targets.
26. [EventBridge retry/DLQ](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter): stream retry/fault tolerance policy.
27. [EventBridge limits (03/2026)](https://www.alibabacloud.com/help/en/eventbridge/product-overview/limits): buses/rules/targets/event size.
28. [Spring AMQP reference](https://docs.spring.io/spring-amqp/reference/): RabbitTemplate, listener ACK, publisher confirms.
29. [Spring for Apache Kafka](https://docs.spring.io/spring-kafka/reference/): consumer groups, listener ack/retry/DLT.
30. [Alibaba Cloud Pricing](https://www.alibabacloud.com/pricing): retrieve pricing by Region/SKU/instance before deciding.

**Conclusion:** Choose a **queue** when multiple workers compete to process one type of task; choose a **topic** when events must reach **multiple independent consumer groups/subscriptions**. On Alibaba Cloud, **SMQ Queue/Topic** is the simple managed choice; **RocketMQ** fits business events/FIFO/delay/transaction types; **Kafka** suits partitioned streams with offsets/replay; **RabbitMQ** fits AMQP exchange routing; and **EventBridge** fits cloud event integration and routing. Whichever technology you pick, sound design also requires **outbox, idempotent consumers, ACK after COMMIT, retry/DLQ, security, observability, and TCO**—not just a successful publish call.
