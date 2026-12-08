# Designing Topics, Queues, Consumer Groups, and Subscriptions on Alibaba Cloud

## 1. The problem: one order, multiple services that must react differently

An Orders application built on Spring Boot, ECS/ACK, RDS/PolarDB, and OSS must perform steps that do not need to run synchronously inside the HTTP request: confirming payment, reserving stock, sending emails, updating loyalty points, syncing analytics data, and emitting shipping notifications. If the checkout API calls each service directly, a slow email service can inflate p95 latency, while a transient error in the reporting system could disrupt ordering.

**Message queues and event-driven messaging** decouple when a business event happens from when downstream processing runs. A producer sends a message/event to intermediate infrastructure; consumers receive and process it independently per contract. However, **topic, queue, consumer group, and subscription** are not four names for the same thing: choosing poorly can cause lost events for some consumers, duplicate processing, out-of-order updates, growing backlogs, or higher costs.

In the **Messaging and Event Processing** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, this lesson uses **ApsaraMQ for RocketMQ 5.x** as the main axis for learning consumer groups and subscriptions, then compares it with **Simple Message Queue (SMQ, formerly MNS)**, **ApsaraMQ for Kafka**, and **EventBridge**. Examples connect to RDS/PolarDB (transactions/outbox), ACK/ECI/Function Compute (consumers), OSS (large payloads), RAM/VPC, monitoring, and FinOps. Do not assume every feature of one product exists in the others.

### 1.1. Learning objectives

After this lesson, learners can:

1. Correctly explain the roles of **producer, topic, queue, partition, consumer, consumer group, subscription, message key, tag, and message group**.
2. Design **work queues** to scale workers and **pub/sub** to fan out to multiple independent business groups.
3. Choose among RocketMQ 5.x, SMQ/MNS, EventBridge, and Kafka by retention, ordering, replay, connectivity, operations, and cost.
4. Define **topic boundaries** based on bounded context, message type, throughput, retention, and ownership; avoid creating a topic per order.
5. Design stable **consumer groups**, avoiding sharing one group across email, inventory, and analytics.
6. Configure **TAG/SQL92** subscriptions and understand differences among broker-side filtering, EventBridge rule routing, and SMQ subscriptions.
7. Choose **concurrent vs FIFO ordering** per entity, handling hot message groups and scalability.
8. Design safe ACK/commit, retries, visibility timeouts, DLQs, idempotency, and transactional outboxes.
9. Measure backlog, consumer lag, oldest message age, throughput, end-to-end latency, and perform controlled redrives.
10. Build a lab with at least two independent consumer groups, verifying fan-out, scale-out, filter consistency, and fault injection.

**Core principle:** *A message can be delivered multiple times, arrive late, or be reprocessed after failure.* Business correctness comes from **contracts, consumer idempotency, transaction boundaries, and observability**, not from naming something `queue` or unqualified "exactly-once" claims.

## 2. Entity glossary: distinguish before designing

| Entity | Role | Orders example | Do not confuse with |
| --- | --- | --- | --- |
| **Producer** | Component creating and sending messages | `order-service` emits `OrderPaid` | Message storage |
| **Topic** | Publish category/address in the broker, with product-specific message type | `orders_domain_events_v1` | A DB table or a consumer |
| **Message** | An event/command plus metadata | `OrderPaid(orderId=1001)` | Automatic DB transaction |
| **Queue** | Storage/delivery unit or work queue | Internal queue of a RocketMQ topic; standalone SMQ queue | A consumer group |
| **Partition** | Log/ordering/concurrency shard in Kafka | Kafka partition keyed by `orderId` | A user-configured RocketMQ 5.x queue |
| **Consumer** | Process/thread/client receiving and processing | One `email-worker` Pod | Logical consumer group |
| **Consumer group** | Set of consumers sharing messages and progress state | `cg_email_notify_v1` with 3 Pods | Topic, tenant, or individual subscription |
| **Subscription** | Topic + filter/route for a group or endpoint | `cg_inventory` subscribes to `OrderPaid` | Producer publish |
| **Message key** | ID for lookup/dedup/partitioning depending on engine | `orderId=1001`, `eventId` | Broker-enforced unique key |
| **Message group / sharding key** | FIFO ordering unit per business entity | `orderId=1001` | Consumer group |
| **Retry/DLQ** | Path for failed messages | Retry email then move to DLQ | DB transaction rollback |
| **Offset/ack/receipt** | Protocol-level consumption progress | Kafka committed offset, RocketMQ ack, SMQ ReceiptHandle | Business message ID |

**`MessageGroup` in RocketMQ FIFO is not `ConsumerGroup`.** MessageGroup preserves order *within an event stream*; ConsumerGroup determines *which service receives messages and shares load*. Assigning one fixed MessageGroup to all orders inadvertently creates a sequential bottleneck.

### 2.1. Domain events differ from commands

An **event** describes something that already happened: `OrderPaid`, `ShipmentCreated`. One event can be consumed independently by multiple systems. A **command** requests an action: `GenerateInvoice`, `SendEmail`. Commands typically have a clear owner/target consumer so multiple groups do not execute unintended duplicate side effects.

For instance, `OrderPaid` can trigger inventory reservation, loyalty updates, analytics, and notifications; each domain has its own consumer group. Conversely, `ChargeCustomer` must never be broadcast to five consumers all calling the payment gateway.

## 3. Two primary models: competing consumers and publish/subscribe

### 3.1. Work queue: multiple workers share one set of tasks

```mermaid
flowchart LR
    API["Image API"] --> Q["SMQ queue: image_resize_jobs"]
    Q --> C1["Worker A"]
    Q --> C2["Worker B"]
    Q --> C3["Worker C"]
    C1 --> OSS["Output in OSS"]
    C2 --> OSS
    C3 --> OSS
```

In **SMQ/MNS**'s queue model, a message is received by one worker at a time and temporarily becomes **invisible** for the visibility timeout. Once finished, the worker must call **DeleteMessage with ReceiptHandle**; if it crashes or times out before deleting, the message can return to the queue for another worker. **At-least-once** still allows duplicate delivery, so workers must be idempotent.

Work queues suit image compression, PDF generation, batch jobs, or single-owner tasks. Adding workers increases capacity if the queue/broker, OSS, RDS, and downstreams can keep up; it does not guarantee every worker stays busy 100% of the time.

### 3.2. Publish/subscribe: each domain gets its own logical copy

```mermaid
flowchart LR
    P["Order Service"] --> T["RocketMQ topic: orders_domain_events_v1"]
    T --> G1["Group: cg_inventory_v1"]
    T --> G2["Group: cg_email_v1"]
    T --> G3["Group: cg_loyalty_v1"]
    G1 --> A["Inventory workers A/B"]
    G2 --> B["Email workers A/B/C"]
    G3 --> C["Loyalty worker"]
```

In **RocketMQ CLUSTERING**, consumers **within the same group** split subscribed messages; **different groups** track progress independently and each can receive the same event. Scaling email Pods from one to three in **the same group** does not send three emails; it shares the load. Creating **three separate email groups** would cause all three groups to send emails if running the same logic, producing duplicate business side effects.

### 3.3. Choosing by requirement

| Question | If yes | Design |
| --- | --- | --- |
| Does one job need only one processor at a time? | Yes | SMQ queue or a single RocketMQ consumer group |
| Must one event be processed independently by multiple systems? | Yes | Topic + one group per domain or multiple SMQ subscriptions |
| Need routing by source/type/subject patterns? | Yes | EventBridge event bus/rules/targets |
| Need long event log retention, offset replay, and Kafka ecosystem? | Yes | ApsaraMQ for Kafka sized by partitions/retention |
| Need ordering by order ID? | Yes | RocketMQ FIFO MessageGroup or SMQ FIFO MessageGroupId |
| Need one global order across all events? | Rare | Evaluate cost/throughput, serial bottleneck, and failure blocking |

**Never create a topic per user, order, or task** unless the product/feature explicitly offers a fitting lightweight model with managed quotas and cleanup. For high entity counts, use keys/message groups to partition streams inside a shared topic.

## 4. Alibaba Cloud has multiple topic and queue types, not one uniform API

| Service | Topic | Queue / parallelism unit | Group/subscription | Best for |
| --- | --- | --- | --- | --- |
| **ApsaraMQ for RocketMQ 5.x** | Top-level message category tied to message type | Service-managed internal queues in 5.x | Consumer group + topic/filter subscription | Microservice events, FIFO/order, delay, transactions |
| **Simple Message Queue (SMQ, formerly MNS)** | Topic model for fan-out | Queue model is a separate resource, pull+visibility | Topic subscriptions to Queue/HTTP endpoints | Simple work queues, service-to-service fan-out |
| **ApsaraMQ for Kafka** | Append log topic | **Partitions** sized/configured per edition | Consumer groups with per-partition offsets | Stream/log pipelines, replay, and Kafka clients |
| **EventBridge** | Event bus, does not use RocketMQ topic semantics | Routing via event rules/targets/event streams | Rule patterns + targets | SaaS/cloud events, integration, and event routing |

Several Alibaba Cloud names have appeared as **MNS**, **Simple Message Queue**, or **Lightweight Message Queue** in documentation/UI over time. Use exact product/Console names in runbooks and do not assume they share SDKs, visibility, or retry policies.

### 4.1. Why focus on RocketMQ 5.x?

RocketMQ 5.x clearly defines **Topic**, **MessageQueue**, **ConsumerGroup**, **Subscription**, **message type**, and retries. In Alibaba Cloud 5.x, topics are created via Console/API with **auto-create topic disabled**; meanwhile, **the queue count of a topic is allocated automatically by the service**, not manually configured/changed in the Console like some RocketMQ OSS/4.x examples. Do not copy 4.x docs and try to adjust queue counts on 5.x.

### 4.2. Implementations are not freely interchangeable

- **RocketMQ ConsumerGroup** has server-side consumption state, filters, and per-group retry policies; it is not equivalent to an **SMQ queue** name.
- **SMQ topic subscription** delivers to queue/HTTP endpoints; an SMQ queue supports competing consumers, yet **has no API equivalent to multiple RocketMQ consumer groups reading the same queue**.
- **Kafka ConsumerGroup** manages partition offsets; adding more consumers than partitions generally does not improve parallelism.
- **EventBridge rules** match event patterns and forward to targets; rules are not durable message topics for arbitrary consumer groups to replay from any offset.

## 5. Design topics from bounded contexts, not Java class names

A topic is a long-lived contract between producers and consumers. Creating a new topic for every DTO version in code explodes topic counts, costs, and coupling. Conversely, dumping every enterprise event into one topic with open access for every consumer hurts permissions, ownership, and observability.

### 5.1. Questions to answer before creating a topic

1. Which team is the **business owner**? Order, Payment, Inventory, or Shipping?
2. **Event or command**? Is fan-out needed, or does a single handler own execution?
3. **Message type**: normal, FIFO, delay, or transaction? In RocketMQ 5.x, **each topic supports only one message type**.
4. **Frequency and size**: peak TPS, message bytes, bursts, retention, and replay requirements?
5. **Entity ordering scope**: orderId, shipmentId, merchantId? Are there hot keys?
6. **Consumer audiences** and access policies: separate teams, tenant isolation, PII classification?
7. **Contract**: schema/event type/version, correlation ID, immutable event ID, and backward compatibility?
8. **Failure policy**: retry, poison messages, DLQ/quarantine, re-drive ownership?
9. **Lifecycle**: dev/staging/prod isolation, stale data, and topic/group deprecation?

### 5.2. Sample resource set for Orders

| Proposed resource | Message type / mode | Producer | Consumer group or subscription | Purpose |
| --- | --- | --- | --- | --- |
| `orders_events_normal_v1` | RocketMQ NORMAL | order-service | `cg_analytics_v1`, `cg_email_v1` | Independent notification events, high load |
| `orders_state_fifo_v1` | RocketMQ FIFO | order-service | `cg_order_projection_v1` ordered | Process state transitions by orderId |
| `orders_followup_delay_v1` | RocketMQ DELAY | order-service | `cg_timeout_checker_v1` | Check unpaid order expiry |
| `inventory_commands_v1` | RocketMQ NORMAL or FIFO per business | order-service | `cg_inventory_executor_v1` | Owner executing stock reservation |
| `image_jobs_v1` | SMQ standard queue | upload API | Competing image workers | Image resizing, single task |
| `catalog_updates_v1` | EventBridge bus/rule | OSS/source adapter | FC target, SMQ queue | Routing by event type/pattern |

Names are **examples**, not existing resources; verify naming rules, topic/group limits, and per-instance costs. If schema v2 only adds optional fields, you can usually keep the topic and evolve the contract without creating a new topic.

### 5.3. Naming and versioning conventions

```text
<domain>_<event-category>_<message-type>_v<major-version>

orders_events_normal_v1
orders_state_fifo_v1
inventory_commands_normal_v1
cg_email_notify_v1
cg_inventory_reserve_v1
```

Never include user emails, customer phone numbers, access tokens, or card numbers in topic/group names or message keys. Generally avoid putting tenant IDs into **per-tenant topic names** unless isolation requirements and quotas/costs justify it; enforce tenant checks via app auth and message attributes rather than string prefixes alone.

### 5.4. Topic granularity: too broad vs too narrow

| Design | Consequence | Improvement |
| --- | --- | --- |
| One company-wide `all_events` topic | Hard to manage ACLs, quotas, filtering, schema ownership | Split by bounded context, sensitivity, and message type |
| One topic per `orderId` | Topic explosion, excessive ops/cost | One domain topic, set `MessageGroup=orderId` for FIFO |
| One topic mixing NORMAL and FIFO | RocketMQ 5.x message type mismatch | Split topics by message type |
| One topic for email success/failure/marketing sharing one group | Hard to isolate privacy/rate limits/SLAs | Separate business groups, filters, or topics for security boundaries |
| Renaming topics every sprint | Breaks rolling deploys, disconnects lag/offsets | Version schemas and plan deprecations |

## 6. Queues and partitions: what really determines parallelism?

### 6.1. RocketMQ queues inside a topic

A **RocketMQ topic** stores messages across one or more internal **MessageQueues**. Queues are the unit of storage and distribution, yet **Alibaba Cloud RocketMQ 5.x allocates queue count automatically**; Console/API 5.x does not expose manual queue counts. OSS or 4.x guides showing `readQueueNums/writeQueueNums` do not carry over directly to managed 5.x.

With **FIFO**, producers attach a **MessageGroup** to preserve ordering within the same aggregate; distinct groups can run concurrently. The 5.x gRPC SDK (certain Java/C++ versions) optimizes processing multiple MessageGroups within one MessageQueue, so do not assume the naive formula `max consumers = queue count` for every mode/SDK.

### 6.2. Kafka partitions

A **Kafka topic** has a partition count configured within quotas/edition. Each partition is an ordered offset log; a consumer group distributes partitions across its members, so if a group has **4 partitions and 10 consumers**, several consumers stay idle for that topic at steady state. Distribution depends on assignment strategy, multi-topic subscriptions, and sticky rebalances.

```text
Kafka topic: orders-events, 4 partitions
Consumer group cg-analytics, 3 consumers:
  Consumer A -> partition 0, 1
  Consumer B -> partition 2
  Consumer C -> partition 3

Consumer group cg-email, 2 consumers:
  Consumer D -> partition 0, 2
  Consumer E -> partition 1, 3
```

Both groups keep **separate offsets** without blocking each other; within one group, each partition has one owner consumer at a time. Kafka ordering holds **within a partition**, not across the whole topic. Set producer record key `orderId` so events for the same order share a partition via the partitioner, and assess impact before expanding partition count (key mapping can change).

### 6.3. SMQ queues

An **SMQ queue** is an independent resource for competing workers using `ReceiveMessage`, visibility timeout, and `DeleteMessage`. It is not a Kafka partition log with offsets for multiple consumer groups to replay from the same queue. For fan-out, use an **SMQ topic + multiple subscriptions to separate queues**, each with its own worker pool.

### 6.4. Scaling within real bottlenecks

```text
Processing capacity ≈ min(
  producer/broker quota,
  broker queue or partition parallelism,
  active consumer concurrency,
  downstream RDS/OSS/API capacity,
  ordering/group constraints
)
```

This is a mental model, not a precise benchmark formula. Adding 20 Pods does nothing if all work queues behind one FIFO MessageGroup or the destination RDS only handles 100 transactions/s. **Hot entity keys** require dedicated strategies, not just more consumer replicas.

## 7. Designing consumer groups: independent progress per business domain

In **ApsaraMQ for RocketMQ 5.x**, a **ConsumerGroup** is a logical resource grouping consumers that share subscription behavior and retry/delivery settings; a group is not a single process. The group stores consumption progress per subscription, allowing other groups to process independently and restarted consumers to resume per broker policy.

### 7.1. Right and wrong ways to scale consumers

```text
Topic: orders_events_normal_v1

Group cg_email_v1:
  Pod email-1
  Pod email-2
  Pod email-3
  -> shares email work; does NOT send 3 emails per event

Group cg_analytics_v1:
  Pod analytics-1
  -> receives its own event stream, separate from cg_email progress
```

**Anti-pattern:** `email-service` and `analytics-service` both configured with `cg_orders_v1`. Joining the same group makes the broker treat them as **interchangeable** workers. An event might go to analytics without reaching email, or vice versa. To ensure each service processes events, **create distinct groups**.

### 7.2. Group design rules

| Criterion | Recommendation | Why |
| --- | --- | --- |
| Functional boundary | `cg_email_notify_v1`, `cg_inventory_projection_v1` | Each domain has independent backlog, retry, SLA |
| One deployment, multiple replicas | Same Group ID and identical subscriptions | Scales out with right semantics |
| Dev/staging/prod | Separate groups per environment/instance | Avoid sharing progress or test data |
| Rolling deploy across versions | Keep subscription logic compatible | Prevent two versions subscribing to different filters |
| Failure policy | Separate groups for differing retry/ordering needs | Avoid forcing email retry rules onto stock |
| Security boundary | Separate resource policies/credentials when needed | A Group ID alone does not isolate tenant data |

A Group ID is an **operational contract**: changing a Group ID creates new progress and affects where the new group starts consuming. Never rename a group ID just to tidy a variable name in code.

### 7.3. Group-bound settings in RocketMQ 5.x

RocketMQ 5.x docs specify that **delivery order** (Concurrent or Ordered), **consumption retry policy** (max count, backoff/interval), and **consumption pattern** are managed at the group level in the new model. Some settings **cannot be modified after group creation**, such as delivery order; changing semantics may require creating a new group and planning progress/rollout.

**SDK compatibility:** if using legacy 3.x/4.x Remoting clients against a 5.x broker, retry/order settings may still come from the **client side** rather than server-side group settings. Check the protocol + SDK matrix before assuming Console policies are active.

### 7.4. CLUSTERING and LITE_SELECTIVE

Standard **CLUSTERING** mode requires **every consumer in the same group to subscribe to the exact same set of topics and filter expressions**. A group can subscribe to multiple topics, provided all members stay consistent.

RocketMQ 5.x also introduces **Lite topic / LITE_SELECTIVE** for lightweight topic models: members in the same group can subscribe to different Lite topics under its rules and require **ordered delivery**. This is a **scoped exception**, not a license to run inconsistent subscriptions on normal CLUSTERING groups.

## 8. Subscriptions: which topic, which filter, who receives?

A **Subscription** binds a consumer group to a topic plus a filter so the broker decides which messages go to that group; in RocketMQ, subscription state also ties into tracking group consumption progress. **Do not treat subscriptions as security boundaries**: broker-side filtering does not replace authorization and data access checks.

### 8.1. TAG filtering: simple and low-cost

Producers attach a TAG such as `ORDER_PAID`, `ORDER_CANCELLED`, `ORDER_CREATED`; consumer groups subscribe to a specific tag or multiple tags using supported syntax. Tags are evaluated on the broker to reduce traffic sent to consumers that do not need other message types.

```text
Topic orders_events_normal_v1
  Event #1: Tag=ORDER_CREATED
  Event #2: Tag=ORDER_PAID
  Event #3: Tag=ORDER_CANCELLED

cg_email_v1 -> TAG ORDER_PAID
cg_refund_audit_v1 -> TAG ORDER_CANCELLED
cg_analytics_v1 -> TAG * (reads all valid business events)
```

**Do not use TAG as the sole source of business truth.** Payloads also need `eventType` and `schemaVersion` so consumers can validate and interpret contracts; tags can be misconfigured or producers can publish to the wrong topic.

### 8.2. SQL92 filtering: combining multiple attributes

RocketMQ 5.x supports **SQL92 filtering** over **user-defined message properties**, subject to SDK and instance support:

```sql
-- Illustrative filter expression, NOT a SELECT query run on RDS:
eventType = 'OrderPaid' AND region = 'vn-south'
```

Producers must set those message properties explicitly (matching string/numeric types and casing) before publishing. If `region` lives inside the JSON body but is **not attached as a property**, the broker cannot parse the JSON body to apply such filters. Verify `AND/OR/IN/IS NULL` syntax, restrictions, and performance on your version before deploying.

### 8.3. Dangerous subscription inconsistency bug

```text
WRONG: same cg_email_v1
  Pod email-A -> orders_events_normal_v1, TAG=ORDER_PAID
  Pod email-B -> orders_events_normal_v1, TAG=ORDER_CREATED

RIGHT: same cg_email_v1
  Pod email-A -> orders_events_normal_v1, TAG=ORDER_PAID
  Pod email-B -> orders_events_normal_v1, TAG=ORDER_PAID

If 2 different filters are needed:
  cg_email_paid_v1 and cg_email_created_v1
```

According to Alibaba Cloud documentation, mismatched subscriptions within **the same CLUSTERING group** can cause abnormal consumption and dropped messages. During rolling deployments, old and new versions must keep **the exact same topic list and filter expressions** or use a separate migration group. Check **Group details → Subscriptions → View Distribution** when suspecting a mismatch.

### 8.4. Why isn't group A receiving `OrderPaid` even though the topic has messages?

Possible causes:

- The group is not subscribed to the topic, the tag filter has a case mismatch, or a property does not exist.
- A new group's initial progress/starting position may skip earlier events; it does not necessarily replay history from topic creation.
- The message expired past retention or is in a different Region/instance.
- The producer sent to the wrong message type/topic or ignored a send error.
- Consumers in the same group registered different filters, causing inconsistency.
- The group is throttled, consumers are offline, or retries/unacked deliveries stalled consumption.

Verify via **traces by MessageId/Keys**, producer send results, topic, group subscriptions, broker timestamps, and lag rather than seeing empty app logs and blaming the broker for dropping data.

## 9. How subscriptions in SMQ/MNS and EventBridge differ from RocketMQ

### 9.1. SMQ topic subscriptions: fan-out to queues or HTTP

SMQ's **Topic Model** publishes one message and creates **separate subscriptions** to queues or HTTP(S) endpoints, with **filtering tags** and push retry policies:

```mermaid
flowchart TD
    P["Orders producer"] --> T["SMQ topic: orders-business-events"]
    T --> S1["Subscription: inventory-queue"]
    T --> S2["Subscription: email-queue"]
    T --> S3["Subscription: audit-http"]
    S1 --> Q1["SMQ queue: inventory-jobs"]
    S2 --> Q2["SMQ queue: email-jobs"]
    S3 --> HTTP["Signed HTTP push endpoint"]
    Q1 --> C1["Inventory workers"]
    Q2 --> C2["Email workers"]
```

Each target queue has its own **visibility timeout/retention** and competing workers. If pushing to the queue succeeds and the queue consumer fails later, that failure belongs to **queue receive/processing**, no longer topic subscription push.

**SMQ subscription filter tags** are simpler in scope than RocketMQ SQL92 and EventBridge event patterns. HTTP subscriptions require **verifying push request signatures**, HTTPS protection, timeouts, retries, and avoiding wide-open public endpoints. Never trust an HTTP payload just because "it came from the cloud."

### 9.2. EventBridge: event bus + rules + targets

EventBridge uses **event buses**, **event rules**, and **targets**. Each rule matches an **event pattern** (source, type, subject, content fields by supported mode) and forwards events to configured targets such as Function Compute, message queues, or HTTP. 2026 docs specify each rule supports up to **5 targets** in the same Region in described modes; use multiple rules for more complex topologies.

```json
{
  "source": "orders.application",
  "type": "OrderPaid",
  "subject": "orders/1001",
  "id": "evt-order-1001-paid-v2",
  "time": "2026-11-29T05:00:00Z",
  "data": {
    "orderId": "1001",
    "currency": "VND"
  }
}
```

This is an **illustrative CloudEvents-style event envelope**, not a literal EventBridge rule/payload config to copy verbatim. **EventBridge event filtering** differs from RocketMQ TAG/SQL92; when migrating products, redesign rules and verify the fields used in patterns.

### 9.3. Choosing fan-out via broker or event bus?

| Requirement | RocketMQ topic + groups | SMQ topic + queues | EventBridge |
| --- | --- | --- | --- |
| Multiple microservices consuming independently | Suitable | Suitable | Suitable for routing |
| Consumer group offset/backlog | Yes, RocketMQ-managed | Each queue holds own visible/invisible messages | Depends on target; no Kafka-style group offsets |
| Ordered stream per aggregate | FIFO MessageGroup | FIFO topic/queue MessageGroupId | Check target/route; no strict order by default |
| Broker TAG/SQL92 | Yes, by group/mode | Basic tag | Event pattern |
| Direct HTTP destination | Usually via app adapter/bridge | HTTP push subscription | Rule targets |
| Target failures and retries | Group retry/DLQ | Subscription push retry + queue retry | Rule/stream retry and DLQ by mode |
| Replaying old data | By retention, subscription progress | Undeleted queue messages; separate topic retention | Depends on event retention/archive/target; not a Kafka log |

## 10. Event contract: message key, headers, schema version, and PII

Treat a message as an **asynchronous API**. It must clearly carry **who produced it**, **what happened**, **business ID**, **schema version**, **correlation ID**, and **event time**, instead of just sending the string `"PAID"`.

### 10.1. Recommended envelope

```json
{
  "eventId": "evt-order-1001-paid-v1",
  "eventType": "OrderPaid",
  "schemaVersion": 1,
  "occurredAt": "2026-11-29T04:30:00Z",
  "producer": "orders-service",
  "correlationId": "corr-checkout-1001",
  "aggregateType": "Order",
  "aggregateId": "1001",
  "aggregateVersion": 7,
  "tenantId": "tenant-demo",
  "data": {
    "orderId": "1001",
    "currency": "VND",
    "paidAmount": "150000.00"
  }
}
```

This is an **application JSON envelope**, not a mandatory format of RocketMQ/SMQ/Kafka. `eventId` should be unique and **stable across producer retries**, `aggregateVersion` detects out-of-order arrivals, and `correlationId` links traces across services. Do not put emails, phone numbers, card data, or AccessKeys in payloads; events may appear in broker traces, DLQs, and audits.

### 10.2. Message key, TAG, properties, and MessageGroup are distinct fields

| Field | Purpose | Sample value |
| --- | --- | --- |
| Broker message key / `Keys` | Locate messages and join logs; does not replace DB unique constraint | `evt-order-1001-paid-v1` |
| TAG | Classification for broker-side filtering | `ORDER_PAID` |
| User properties | SQL92 filter / routing attributes if supported | `region=vn-south`, `schemaVersion=1` |
| `MessageGroup` (FIFO) | Preserves order within an aggregate | `order:1001` |
| Application `eventId` | Idempotency key | `evt-order-1001-paid-v1` |
| `correlationId` | End-to-end trace analysis | `corr-checkout-1001` |

A broker `MessageId` can change on each producer send retry, so **never rely solely on the broker's MessageId as your business idempotency key** if the same event can be republished.

### 10.3. Schema compatibility

- Adding an **optional field** with a sensible default typically preserves backward compatibility; older consumers ignore unknown fields.
- Changing `paidAmount` from decimal string to float or changing gross → net semantics is a **breaking change** even if JSON still parses.
- Renaming `OrderPaid` to `PaymentCaptured` requires mapping/versioning/deprecation and coordinated consumer rollouts.
- Standardize on `UTC` event times and convert time zones only for local reporting.
- Strip unnecessary PII/tokens; prefer IDs or scoped OSS object URIs for large payloads.

## 11. FIFO ordering and choosing an appropriate MessageGroup

**Topic-wide** ordering and **per-order** ordering are very different requirements. In RocketMQ 5.x FIFO, producers send to a **FIFO** topic with a `MessageGroup`, and the consumer group is configured for **Ordered Delivery**. Messages **within the same MessageGroup** are processed in order, while different groups can run in parallel.

```text
MessageGroup "order:1001": Created -> Paid -> Shipped
MessageGroup "order:1002": Created -> Cancelled

Required:
  Created(1001) before Paid(1001) before Shipped(1001)
Not required:
  all events(1001) must finish before any event(1002)
```

### 11.1. RocketMQ 5.x message type must match topic type

| Topic type | When to use | Notes |
| --- | --- | --- |
| **NORMAL** | Events/commands without strict ordering requirements | Prioritizes throughput, concurrent consumption |
| **FIFO** | State transitions per aggregate key | Producer must set message group; group ordered delivery |
| **DELAY** | Timeout checks, scheduled actions | Not a sub-millisecond timer or long-term scheduler |
| **TRANSACTION** | Coordinating local DB transactions and message publication via RocketMQ protocol | Must implement local transaction status checker; not automatic distributed 2PC SQL |
| **LITE** | Lightweight topic model per supported version | Differs from standard CLUSTERING subscriptions, has distinct limits |

**Never send FIFO or DELAY messages into a NORMAL topic** expecting special features to work. Alibaba Cloud docs stress that each topic supports only one message type; mismatches can cause errors or lost semantics during broker node changes/migrations.

### 11.2. Hot MessageGroups create head-of-line blocking

If every inventory update uses `MessageGroup=inventory`, all SKUs queue behind a single serial stream. If one message fails and retries for minutes, all subsequent messages in that group wait behind the ordering guarantee.

Use `MessageGroup=orderId` for order state machines, `shipmentId` for shipping transitions, or `skuId` for SKU inventory streams **when per-SKU ordering is mandatory**. If one flash-sale SKU gets extremely hot, redesign the business flow (queue serialization, allocated stock buckets, idempotency) rather than arbitrarily splitting the key and breaking order.

### 11.3. Producer send order and true state

Within a group, FIFO preserves the **order in which the broker receives messages for that group**; it cannot correct concurrent producers sending `OrderCancelled` and `OrderPaid` out of business order. Producers/outboxes need **`aggregateVersion`** or an authoritative sequencer, and consumers must enforce `CREATED → PAID → SHIPPED` transitions.

Never rely solely on broker FIFO to enforce business invariants like "do not ship after cancellation." The RDS/PolarDB state machine must still reject illegal transitions.

### 11.4. SMQ FIFO also uses MessageGroupId but follows a different protocol

SMQ offers **FIFO queues/topics** in supported versions and Regions. Producers pass `MessageGroupId`; once a message in a group is received and not yet confirmed/deleted, subsequent messages in that group wait, while different groups run concurrently. Do not confuse **SMQ `MessageGroupId`** with **RocketMQ `MessageGroup`** or reuse SDK parameters verbatim.

## 12. Publisher reliability: never drop events after a transaction

### 12.1. Dual-write problem

Consider a payment API:

```text
1. UPDATE orders SET status='PAID' in RDS.
2. COMMIT succeeds.
3. Producer sends OrderPaid to RocketMQ.
```

If the service crashes between steps 2 and 3, the DB records `PAID` yet no event ever exists. Reversing the order (sending before DB commit) risks notifying email/loyalty about an order that later rolls back. **Broker send success and database commit belong to two separate transactional systems** and cannot be unified with a `try/catch`.

### 12.2. Transactional outbox: the standard choice for RDS/PolarDB

```mermaid
flowchart LR
    API["Checkout API"] --> TX["Single RDS transaction"]
    TX --> ORD["orders: status=PAID"]
    TX --> OUT["outbox: OrderPaid event"]
    OUT --> PUB["Outbox dispatcher + retry"]
    PUB --> RMQ["RocketMQ topic"]
    RMQ --> CG["Consumer groups"]
    CG --> INBOX["Consumer inbox/dedup ledger"]
```

Within **one RDS transaction**, the app updates the order status and inserts an `outbox_events` row. Post-commit, a dispatcher reads the outbox, publishes to the broker, records the send result, and retries on failure. This guarantees every committed business transaction has a **durable event record** to emit; however, the dispatcher may publish duplicates if it crashes after the broker ACK and before marking the outbox row `SENT`. Therefore consumers **still require idempotency**.

```sql
-- Sample MySQL; run only in an authorized lab.
CREATE TABLE outbox_events (
  event_id VARCHAR(80) PRIMARY KEY,
  aggregate_id VARCHAR(80) NOT NULL,
  event_type VARCHAR(50) NOT NULL,
  schema_version INT NOT NULL,
  payload_json JSON NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
  created_at DATETIME(6) NOT NULL,
  sent_at DATETIME(6) NULL,
  KEY idx_status_created (status, created_at)
) ENGINE=InnoDB;

START TRANSACTION;
UPDATE orders
SET status='PAID'
WHERE order_id=1001 AND status='CREATED';

-- Only if affected_rows=1 and payment source is confirmed.
INSERT INTO outbox_events
 (event_id,aggregate_id,event_type,schema_version,payload_json,created_at)
VALUES
 ('evt-1001-paid-v1','1001','OrderPaid',1,
  JSON_OBJECT('orderId','1001','status','PAID'),NOW(6));
COMMIT;
```

**Warning:** this snippet does not check `ROW_COUNT` inside the SQL block or handle request-level idempotency keys. In real code, insert an outbox event only when the business transition is valid, using a stable unique `event_id`. If the INSERT fails, the transaction must roll back rather than committing the order update alone.

### 12.3. Outbox workers, concurrency, and ownership

```text
DB txn commits order+outbox
 -> dispatcher claims pending rows with lease/row lock
 -> publishes event with stable eventId to broker
 -> receives send ACK
 -> marks outbox SENT using conditional owner/version
 -> timeout/unknown outcome: retry same eventId, do not create new event
```

With multiple dispatchers, use **atomic claims / leases / fencing** to prevent contention. You can use batched polling or an approved CDC/outbox connector; never use a plain `SELECT status='PENDING'` with multiple workers updating without locks. Clean up/retain outbox rows only after publishing and per redrive/audit policy.

### 12.4. RocketMQ transactional messages: how they differ from outbox

RocketMQ 5.x supports **TRANSACTION topics** with half-messages, local transaction execution, and protocol-level transaction status checks. This coordinates local transaction state with committing/rolling back message visibility, yet **still requires implementing a transaction checker, handling unknown outcomes, idempotency, and monitoring**.

| Approach | Strengths | Requirements |
| --- | --- | --- |
| Transactional outbox in DB | Event record lives in the same DB transaction; easy to audit/rebuild | Dispatcher/CDC, cleanup, duplicate-safe consumers |
| RocketMQ transactional message | Broker protocol checks local transaction status | TRANSACTION topic, matching SDK, transaction checker, failover/unknown testing |
| Send message after DB commit without outbox | Simple, but has a crash loss window | Avoid for critical events |
| Send message before DB commit | Can emit events for rolled-back transactions | Never use for critical OrderPaid/InventoryReserved |

Never claim "end-to-end exactly-once" from either approach if downstreams call payment gateways or send emails without their own idempotency.

## 13. Consumers: how receiving, processing, ACK, and retries work

### 13.1. RocketMQ PushConsumer vs SimpleConsumer

| Type | How it receives | Success confirmation | Notes |
| --- | --- | --- | --- |
| **PushConsumer** (gRPC SDK) | SDK manages delivery and invokes message listener | Listener returns success per SDK semantics | Group retry policy, concurrency, exception handling |
| **SimpleConsumer** | Application actively polls/receives messages | Explicit ACK via SDK after processing | **Invisible duration** and extending invisibility when needed |
| **SMQ queue consumer** | `ReceiveMessage`/long polling | `DeleteMessage(ReceiptHandle)` | Visibility timeout; receipt handle changes on redelivery |
| **Kafka consumer** | Polls partitions | Commits offset per policy | Commit after processing, rebalances, partition ownership |

In RocketMQ 5.x gRPC, retry behaviors/counters depend on the group and consumer type; **never apply PushConsumer defaults blindly to SimpleConsumer**. Legacy Remoting SDKs may obey client-side settings, so always document protocol and version in runbooks.

### 13.2. SMQ visibility timeout is a temporary lease, not single execution

```mermaid
sequenceDiagram
    participant P as Producer
    participant Q as SMQ Queue
    participant C as Consumer A
    participant B as Consumer B
    P->>Q: SendMessage
    C->>Q: ReceiveMessage
    Q-->>C: Body + ReceiptHandle, temporarily invisible
    Note over C: Business processing
    alt Successful before visibility expiry
        C->>Q: DeleteMessage with ReceiptHandle
    else Consumer crashes or timeout
        Note over Q: Visibility expires, message returns active
        B->>Q: ReceiveMessage
        Q-->>B: Redelivery + new receipt context
    end
```

Per 2026 SMQ docs, queue visibility timeout ranges roughly **1–43,200 seconds** (up to 12 hours), commonly defaulting to **30 seconds**; long polling maxes at **30 seconds**. Set visibility larger than p99 processing time with margin, and call **ChangeMessageVisibility** when jobs run longer than expected. Avoid setting a 12-hour timeout indiscriminately, as a crashed worker stalls recovery for hours; balance retry/recovery SLA.

**ReceiptHandle is not MessageId.** After every receive/redelivery, delete using the current ReceiptHandle; never store an old handle in the DB assuming it remains valid forever.

### 13.3. Commit/ACK rule

```text
on message:
  validate event/schema/identity
  claim idempotency key
  execute business transaction or reconcile existing effect
  persist success and result
  THEN ACK message
```

**ACK before business commit:** worker crashes after ACK → broker treats event as done, but side effect is missing. **Business commit before ACK:** crash in between → broker redelivers; dedup/inbox skips or returns prior result. The second approach is safer when designed idempotently.

### 13.4. Retryable vs permanent errors

| Type | Examples | Strategy |
| --- | --- | --- |
| **Transient** | RDS deadlock, OSS 503, temporary downstream 429 | Bounded retries, backoff+jitter |
| **Permanent input** | Missing `orderId`, unsupported schema version | Quarantine/DLQ, notify owner; avoid retry storm |
| **Business conflict** | Order already CANCELLED, cannot mark SHIPPED | Record business rejection and audit; do not retry fruitlessly |
| **Unknown outcome** | Timeout after calling payment/email | Query by idempotency key, reconcile before retrying |
| **Systemic outage** | Entire DB down, entire service throttled | Pause/slow polling, circuit breaker, protect source |

**Retry is not a rate limiter.** Under downstream overload, returning failures to immediately retry millions of messages creates a retry storm. Proactively reduce concurrency/intake, apply backpressure, and tune delays per broker semantics.

## 14. Retries, dead-letter topics, and controlling poison messages

### 14.1. RocketMQ 5.x group retry policy

In RocketMQ 5.x, gRPC consumer groups typically have **Maximum Retry Count** (documented default **16**), retry interval/backoff, and an option to **Retain Dead-letter Messages**. Per mid-2026 docs, DLQ retention **may be disabled by default**, meaning messages exceeding retries risk being discarded unless configured properly.

For consumer groups:

1. Classify transient/permanent/ambiguous errors; define max attempts and total retry span.
2. Enable **retain dead-letter** per policy before Production.
3. **Create the dead-letter topic explicitly** per managed RocketMQ 5.x requirements—do not assume auto-creation. Choose a permitted topic type (NORMAL or FIFO per docs).
4. Assign an owner/read permissions on the DLQ and alert on DLQ inflow.
5. Run redrive/replay via a **controlled workflow**, avoiding infinite topic → DLQ → topic loops.

**Never set the original topic as its own dead-letter topic.** RocketMQ docs note such overlap may be rejected or cause messages to be discarded to prevent retry loops.

### 14.2. EventBridge retry/DLQ is not RocketMQ group retry

EventBridge **event streams** support delivery retries to targets via **Backoff** or **Exponential Decay** with fault-tolerance policies. Per 03/2026 docs, Backoff defaults up to **3 retries** 10–20 seconds apart; Exponential Decay can extend up to **176 retries over 1 day**. Once exhausted, policies can route to DLQ, block the stream, or discard.

This is **EventBridge's retry for delivering events to targets**. If the target is a RocketMQ/SMQ queue and an application fails processing later, that is the **downstream consumer's retry**, not EventBridge retrying the business operation.

### 14.3. SMQ queue DLQ and subscription delivery retry

SMQ queues have dead-letter policies based on queue type, receive count, and retention; queue consumers delete messages after succeeding. SMQ topic subscriptions to HTTP/queues have **their own push delivery retry policies**. A single message can experience:

```text
SMQ Topic published
  -> Subscription push to SMQ Queue [delivery retry if push fails]
  -> Queue receives message
  -> Worker ReceiveMessage/visibility [processing retry if consumer fails]
  -> DeleteMessage OR queue DLQ policy
```

Do not merge `subscription push retry` and `queue consumer redelivery` into one counter. When debugging, determine **which stage** failed.

### 14.4. Poison-message runbook

1. Capture `eventId`, topic, group, tag, `schemaVersion`, `firstFailureAt`, and retry count.
2. Determine whether failure stems from message data, consumer code, credentials, or downstream.
3. For permanent errors, **stop endless retries**; route to DLQ/quarantine with a sanitized error code.
4. If the message caused partial side effects, reconcile the business ledger before redriving.
5. Fix schema/code/permissions in Staging; canary 1–5 messages first.
6. Redrive with rate limits and owner approval; preserve the original `eventId` to dedupe the same business effect.
7. Audit the original record, operator decision, outcome, and attempts; never delete from DLQ before verifying.

## 15. Idempotent consumers: one business result despite duplicate broker deliveries

### 15.1. Why idempotency is mandatory

A consumer processes `OrderPaid`, awards loyalty points successfully, and times out before ACK. The broker redelivers and the consumer runs again. If each run simply adds 100 points, the user gets **200 points** for one payment.

**Broker-assigned MessageIds are insufficient** to deduplicate a logical business event that a producer may republish. Use a **fixed `eventId`**, or a business key `(aggregateId, aggregateVersion, effectType)` with clear semantics.

### 15.2. Durable inbox pattern

```sql
-- Illustrative MySQL schema; run on lab DB only.
CREATE TABLE processed_events (
  consumer_name VARCHAR(80) NOT NULL,
  event_id VARCHAR(80) NOT NULL,
  payload_hash CHAR(64) NOT NULL,
  processed_at DATETIME(6) NOT NULL,
  result_code VARCHAR(32) NOT NULL,
  PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;
```

Within one RDS transaction:

```text
BEGIN
  INSERT INTO processed_events(consumer_name, event_id, payload_hash,...)
    with UNIQUE composite PK
  Apply business side effect (e.g., add points) in SAME DB transaction
COMMIT
ACK broker

On duplicate PK:
  Verify payload hash / saved status,
  Do not apply points again,
  ACK the already-applied event
```

**Never run an unlocked `SELECT EXISTS` followed by `INSERT`**: two consumer threads can both see zero rows and both award points. Use a unique constraint + atomic transaction or conditional writes. For **off-DB** side effects like payment APIs/emails, use downstream idempotency keys, transactional outbox/compensation, or reconciliation; a local DB transaction does not cover external services.

### 15.3. Idempotency differs from ordering

Idempotency prevents **processing the same event twice**. Ordering ensures **`OrderPaid` happens before `ShipmentCreated`**. Both are required; a properly deduplicating consumer could still apply `Shipped` before `Paid` if events arrive out of order. Use `aggregateVersion`, state machines, and reconciliation to reject stale events or pause on gaps.

### 15.4. Inbox retention / TTL

`processed_events` retention must exceed **max broker retention + retry window + manual DLQ redrive window** per policy. Deleting inbox rows after 1 day while replaying a DLQ 2 weeks later allows the same event to trigger duplicate side effects. Keep inbox retention long enough for audit/financial obligations while protecting PII and storage costs; digests/tombstones can outlive raw payloads.

## 16. Replay, retention, and offsets: not every broker behaves like Kafka

### 16.1. Kafka consumer offsets

In Kafka, each consumer group has **committed offsets per partition**. On restart, it resumes from its offset; if a new group has no offset, its start position depends on `auto.offset.reset` (`earliest`/`latest`) and instance/console policy. 2026 ApsaraMQ for Kafka docs note cases defaulting to **latest**: creating a group after publishing does not mean it will automatically read prior messages.

**Commit offsets after successful processing** to avoid losing business effects; committing beforehand risks skipping messages if a worker crashes. Protect in-flight processing, partition ownership, and state transfers during rebalances. Production offset resets require approval because they **re-read duplicates or skip an entire span of history**.

### 16.2. RocketMQ subscription progress

RocketMQ groups maintain per-subscription consumption progress on the broker with query/management tools. **Do not assume a new group always starts from the earliest retained event**; verify group/client/config semantics upon creation, online status, and message traces. For message queries/resends/progress resets, check instance/Region/SDK limits and group-wide impact.

### 16.3. SMQ queues lack Kafka-style offset replay

SMQ queues hold messages until deleted or retention/DLQ policies expire. After `DeleteMessage`, there is no "reset consumer offset to re-receive" like Kafka. For long-term redrive, persist a **business event ledger/OSS audit/outbox** to re-emit events when needed.

Per **SMQ limits** (05/2026), queue-model retention maxes at **7 days**, topic-model **1 day** in described configurations, and max message size is typically **64 KB**. Do not rely on these numbers for every FIFO/edition type without checking current console limits. For larger data, use the **claim-check pattern**: messages carry an OSS object pointer, checksum, key ID, and TTL/reference policy.

### 16.4. Retention differs from recovery

```text
Broker retention = how long messages remain in the broker.
DLQ retention = how long failed messages remain for triage.
Inbox/outbox retention = how long dedup/replay metadata is kept.
OSS audit/event store = separate durable source for forensics/rebuild (if designed).
```

If multi-month historical replay is required, do not force a short-lived queue to act as a data lake. Store valid event journals in OSS/MaxCompute or Kafka logs under approved retention and PII controls.

## 17. Integrating with Spring Boot, ACK, and Function Compute

### 17.1. Orders reference architecture

```mermaid
flowchart TB
    USER["Client / API Gateway / ALB"] --> ORD["Orders Service on ACK"]
    ORD --> DB[("RDS/PolarDB: orders + outbox")]
    DB --> DISP["Outbox Dispatcher Deployment"]
    DISP --> BROKER["ApsaraMQ RocketMQ 5.x"]
    BROKER --> GINV["cg_inventory_v1"]
    BROKER --> GMAIL["cg_email_v1"]
    BROKER --> GANA["cg_analytics_v1"]
    GINV --> INV["Inventory worker -> DB"]
    GMAIL --> MAIL["Notification worker -> provider"]
    GANA --> ANALYTIC["Analytics consumer -> OSS/MaxCompute"]
    BROKER --> DLQ["Dead-letter topic + triage"]
```

This is **fan-out via multiple consumer groups**, not three workers sharing one group. In the final design, you might use one NORMAL topic for independent events, a separate FIFO topic for strict per-order projections, and a dedicated command topic for inventory. Avoid locking the entire company into a single topic.

### 17.2. Illustrative RocketMQ 5.x Java gRPC SDK producer

The example below uses the **RocketMQ 5.x Java gRPC client** shape and requires the matching dependency/version, endpoint, and credentials for your actual instance. This is an **intentionally condensed sample**, not a replacement for production Spring Boot modules, tracing, batching, or outbox dispatchers:

```java
import org.apache.rocketmq.client.apis.ClientConfiguration;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.producer.Producer;
import org.apache.rocketmq.client.apis.producer.SendReceipt;
import org.apache.rocketmq.client.apis.message.Message;
import java.nio.charset.StandardCharsets;

public final class OrderEventPublisher {
    public static void main(String[] args) throws Exception {
        String endpoint = System.getenv("ROCKETMQ_ENDPOINT");
        String topic = System.getenv("ROCKETMQ_TOPIC"); // NORMAL topic
        ClientServiceProvider provider = ClientServiceProvider.load();
        ClientConfiguration config = ClientConfiguration.newBuilder()
                .setEndpoints(endpoint)
                // Attach credentials provider if required by this instance/network.
                .build();

        // Reuse producer across requests; initialize on application startup.
        try (Producer producer = provider.newProducerBuilder()
                .setClientConfiguration(config)
                .setTopics(topic)
                .build()) {
            String eventId = "evt-order-1001-paid-v1"; // durable outbox event ID
            String payload = "{\"eventId\":\"evt-order-1001-paid-v1\","
                    + "\"eventType\":\"OrderPaid\",\"orderId\":\"1001\"}";
            Message msg = provider.newMessageBuilder()
                    .setTopic(topic)
                    .setKeys(eventId)
                    .setTag("ORDER_PAID")
                    .addProperty("region", "vn-south")
                    .setBody(payload.getBytes(StandardCharsets.UTF_8))
                    .build();
            SendReceipt receipt = producer.send(msg);
            System.out.println("Accepted message ID: " + receipt.getMessageId());
        }
    }
}
```

**Safety/runnability notes:**

- Create this NORMAL topic in Console/API beforehand; **managed RocketMQ 5.x does not support automatic topic creation**.
- Use the exact `rocketmq-client-java` version and required credentials/TLS/VPC; never hardcode secrets.
- In Production, the producer is a **singleton/lifecycle-managed bean** and a publisher reads outbox events from the DB. Never instantiate a new producer per HTTP request.
- `SendReceipt` proves the broker accepted the message, **not** that all three consumer groups finished processing it.
- Log the message ID and event ID; never log full payment/PII bodies.
- For FIFO, use a separate FIFO topic and call `setMessageGroup("order:1001")` per SDK support; never send ordered messages to a NORMAL topic.

### 17.3. Consumer side: pseudocode with durable inbox

```java
// Pseudocode: RocketMQ PushConsumer adapter -> business handler.
ConsumeResult onMessage(MessageView message) {
    Envelope event = parseValidate(message.getBody());

    // One DB transaction (unique constraint on consumerName,eventId):
    Result result = inbox.executeOnce("cg_email_v1", event.eventId(), () -> {
        // Normalize input, create notification request by business key.
        // External email provider also needs idempotency/reconciliation policy.
        return notificationService.enqueueOnce(event.eventId(), event.data());
    });

    if (result.isCommittedOrAlreadyProcessed()) {
        return ConsumeResult.SUCCESS; // ACK via SDK listener semantics
    }
    if (result.isTransientFailure()) {
        return ConsumeResult.FAILURE; // retry per group policy
    }
    // Permanent input error: quarantine + audit before ACK/handling policy.
    return handlePermanentFailure(event, result);
}
```

This **will not compile standalone**: `Envelope`, `inbox`, and `notificationService` are application-defined types. In the real SDK, register topic filters and listeners per 5.x API, pre-create the group in Console, manage lifecycle/close, and observe listener errors.

### 17.4. Spring Boot configuration skeleton

```yaml
# application.yaml - sample application config, NOT an Alibaba API YAML.
app:
  messaging:
    provider: rocketmq-5x
    endpoint: ${ROCKETMQ_VPC_ENDPOINT}
    topic: orders_events_normal_v1
    consumer-group: cg_email_notify_v1
    subscription-tag: ORDER_PAID
    max-inflight: 32
    max-processing-duration: 20s
    retryable-errors:
      - TEMPORARY_DB_UNAVAILABLE
      - EXTERNAL_503
    dead-letter-policy: retain-and-triage
```

`max-inflight` and `dead-letter-policy` in this example are **application-defined settings**; they do not automatically configure RocketMQ broker parameters. Group retries, delivery order, and DLQ retention must be configured in the Alibaba Console/OpenAPI per mode/SDK. On ACK, CPU HPA is only one signal; scaling on consumer lag/oldest age requires an approved metrics adapter.

### 17.5. Should Function Compute and ECI act as consumers?

Function Compute fits asynchronous processing invoked via a supported event rule/trigger. ECI or ACK fits long-running consumers needing continuous polling, batching, connection reuse, and steady concurrency. **Do not let every FC invocation spin up an infinite consumer loop** under invocation time limits; use official connectors/triggers or dedicated consumer services on ACK/ECS.

## 18. Security and least privilege: topics are resources, not automatic tenant boundaries

### 18.1. Network and endpoints

```text
VPC orders-prod
  -> ACK/ECS producer and consumer Pods
  -> ApsaraMQ RocketMQ private endpoint (Region matched)
  -> RDS/PolarDB private database endpoint

Only approved ingress:
  API Gateway/ALB -> Orders API
  Not: browser/client -> raw broker credentials
```

Prefer **VPC/internal endpoints** from ECS/ACK when supported. Public endpoints or cross-Region access require business justification, authentication/TLS, and egress/bandwidth checks. In direct SMQ HTTP push, the endpoint is **HTTP(S) publicly addressable** per product requirements; never accept Internet pushes without signature verification and WAF/rate limiting.

### 18.2. Separating permissions by principal

| Principal | Required permissions | Do not grant |
| --- | --- | --- |
| Orders producer | Publish to `orders_events_normal_v1` | Create/Delete all topics or consume PII topics |
| Email consumer | Subscribe/consume group `cg_email` + relevant topic | Publish fake `OrderPaid` or read private inventory topics |
| Inventory consumer | Consume inventory commands and DB transaction role | Full RDS admin rights |
| Analytics consumer | Consume normalized events with minimal PII | Raw payment credentials and unrestricted OSS buckets |
| Operator | View message traces/lag/DLQ, approved redrives | Arbitrary unaudited deletion/overwriting of production topics |
| Platform admin | Topic/group lifecycle, VPC/RAM/quotas | Using admin rights to run business workers |

**RAM/API control plane** governs who creates/edits instances, topics, and groups; **broker-level access/authentication** governs who publishes/subscribes depending on product/instance. A Group ID named `secure_payment` **does not** stop other producers from reading/publishing. Enforce proper permission policies, security roles, and subscription filters.

### 18.3. Caution when changing groups/subscriptions

- Changing a TAG filter on one Pod without updating peer Pods in the same group can drop events via inconsistent consumption.
- Adding a new consumer with a different group name requires checking its **starting progress** to avoid missing prior events.
- Do not let operators arbitrarily modify max retry count or delivery order without a change record; ordered delivery may be immutable on the group.
- If event payloads contain PII, broker traces, DLQs, logs, and backups may also store PII—apply separate retention and read controls.

### 18.4. Secrets and auditing

Store credentials in Alibaba Cloud Secrets Manager/RAM Roles or encrypted Kubernetes Secrets with RBAC (matching the actual authentication mechanism). Rotate periodically and test error-free client reconnection. Audit topic/group creation, permission updates, DLQ policies, offset resets, retry rules, endpoint edits, and cleanup.

## 19. Observing message flows: producer accepted ≠ business completed

### 19.1. Timestamp chain to track

```text
businessCommittedAt
 -> outboxCreatedAt
 -> messagePublishedAt
 -> brokerAcceptedAt
 -> consumerReceivedAt
 -> businessEffectCommittedAt
 -> messageAckedAt
```

Accordingly:

```text
publish_delay = brokerAcceptedAt - businessCommittedAt
delivery_lag = consumerReceivedAt - brokerAcceptedAt
processing_latency = businessEffectCommittedAt - consumerReceivedAt
end_to_end_latency = businessEffectCommittedAt - businessCommittedAt
```

These are **application-observed timestamps**; ensure synchronized clocks, UTC, and trace sampling. In distributed systems, using only a broker timestamp to infer end-to-end SLA fails if the outbox dispatcher stalled for 10 minutes.

### 19.2. RocketMQ 5.x metrics

| Metric | Layer | Action when abnormal |
| --- | --- | --- |
| `SendMessageCountPerTopic` | Producer/topic | Compare against source event rate; any publish drops? |
| `ThrottledSendRequestsPerTopic` | Broker/quota | Inspect instance capacity, request bursts, message size |
| `ReceiveMessageCountPerGidTopic` | Consumer group/topic | Is group online/subscribed and processing evenly? |
| `ThrottledReceiveRequestsPerGidTopic` | Broker/quota | Backpressure, instance tier/spec, consumer polling |
| `ConsumerLagPerGidTopic` | Group/topic | Growing backlog, offline/slow consumers? |
| `ConsumerLagLatencyPerGidTopic` | Group/topic | **Backlog age** growing; risk of exceeding retention |
| `SendDLQMessageCountPerGid` | Retry/DLQ | Poison messages or downstream errors |
| Message trace status | Per-message | Send, delivery, retry, timeout, dead-letter path |
| Business effect count | Application DB | Count of orders/events processed accurately and uniquely |

Alibaba Cloud provides CloudMonitor/ARMS dashboards/alerts by instance, topic, group, and message traces per configuration. In RocketMQ 5.x, TPS/bandwidth figures may be **normalized to 4 KB NORMAL messages** with size/type multipliers; never convert raw message count directly into billable operations.

### 19.3. Count lag vs time lag

```text
Kafka-style pending count ≈ log end offset - committed group offset
RocketMQ group backlog: use product-provided metrics per topic/group
SMQ queue depth: available/invisible/delayed message counts per queue metrics

Oldest message age = now - timestamp of oldest unprocessed message
```

`pending=100` is minor if each message takes 1 ms, yet severe if each takes 30 minutes. Alert on **count + oldest age + processing errors + business freshness**. With FIFO, **one poison message** can block trailing messages in the same MessageGroup even while total backlog looks small.

### 19.4. Distributed tracing and correlation

In logs/traces, record `eventId`, business `aggregateId` (privacy-sanitized), topic, group, `messageKey`, broker `MessageId`, attempt, partition/group if present, `correlationId`, and downstream operation outcome. Never log full bodies of sensitive events. Example:

```json
{
  "service": "email-worker",
  "eventId": "evt-order-1001-paid-v1",
  "topic": "orders_events_normal_v1",
  "group": "cg_email_notify_v1",
  "messageId": "broker-msg-id-example",
  "attempt": 2,
  "latencyMs": 142,
  "businessStatus": "ALREADY_PROCESSED",
  "errorCode": null
}
```

**`ALREADY_PROCESSED` is not an error** when a retry duplicates an already-completed event; ACK and increment a duplicate-suppressed metric. By contrast, a `payload_hash` conflict on the same `eventId` is a critical contract violation—never silently ACK and ignore it.

## 20. Capacity planning and FinOps: every group consumes resources

### 20.1. Traffic multiplies by group count and message size

A topic ingests **10,000 messages/minute**, each **2 KiB**. Three independent groups each subscribe to the full stream. Logically:

```text
Publish logical message count:       10,000 / minute
Expected delivered group messages:   30,000 / minute
Data payload delivered (rough):      30,000 × 2 KiB ≈ 58.6 MiB / minute
```

This computes raw payload volume, **not the bill**; broker protocol, compression, retries, message types, fan-out implementation, discounts, and service tiers all affect metering. If one group uses a filter matching only 5% of messages, that group receives fewer deliveries while the topic still stores/publishes all incoming messages per product semantics.

### 20.2. Cost categories to watch

| Category | Driven by | Controls |
| --- | --- | --- |
| RocketMQ instance/spec | Broker capacity, send/receive quotas, instance hours | Size for peak TPS, p99 latency, and retry headroom |
| RocketMQ topics/groups | Resource usage/fees by edition and billing model | Avoid topic/group explosion; clean up unused resources |
| Message size/type | Payload, NORMAL/FIFO/DELAY/TRANSACTION factors | Keep payloads small; never embed full files in messages |
| Retry/DLQ | Multiple attempts, long retention, redrives | Cap retries, assign DLQ owners, clean up per retention |
| SMQ | API requests, stored messages, deliveries/long polling | Batching, long polling, appropriate TTL and visibility |
| Kafka | Partitions, broker throughput, storage/retention, egress | Avoid excess partitions; right-size retention |
| EventBridge | Matched/delivered events, rules/targets, DLQ | Filter early; avoid loops and redundant targets |
| ECS/ACK/FC/ECI | Worker CPU, memory, invocations/duration, network | Autoscale on backlog *with upper bounds* |
| RDS/OSS/downstream | Transactions, reads/writes, storage, data transfer | Idempotency and batching; cap connection pools |
| Observability | Logs/traces/CloudMonitor/SLS/ARMS | Sampling/redaction/retention; never log full payloads |

Do not assume a single USD unit price across all Regions/editions. Check the **Alibaba Cloud Pricing Calculator** and actual instance billing rules, including **message size and message type** normalization, subscription/queue push requests, network/egress, and downstream fees.

### 20.3. Backlog drain estimate

If producers generate 5,000 messages/s and a consumer group handles 4,000/s, backlog grows by **1,000/s**. After 10 minutes, backlog is roughly **600,000 messages**. When scaled so the group handles 8,000/s while producers remain at 5,000/s:

```text
Net catch-up rate = 8,000 - 5,000 = 3,000 messages/s
Estimated drain = 600,000 / 3,000 = 200 s
```

This is an illustrative estimate valid only under steady throughput without retries or poison head-of-line blocking. If RDS writes slow down, adding consumer Pods can bottleneck the target DB and **slow the actual drain**. Set max concurrency, HPA bounds, and guardrailed autoscaling instead of scaling unboundedly.

### 20.4. Claim-check pattern for large payloads

```text
Producer uploads large document to private OSS bucket
  -> computes checksum/version/expiry
  -> publishes message {objectKey, versionId, checksum, eventId}
  -> worker validates access, fetches object, processes and commits
  -> OSS object retained for retry/DLQ/re-drive window
```

Never push multi-MB videos/PDFs/images into an SMQ 64-KB payload. Use OSS pointers while ensuring the object stays retained across the retry/redrive window, avoiding expired signed URLs, blocking cross-tenant path traversal, and granting least-privilege OSS permissions.

## 21. Troubleshooting: group receives nothing, backlog grows, or duplicates occur

### 21.1. General diagnostic tree

```mermaid
flowchart TD
    FAIL["Consumer reports missing messages or slow processing"] --> SEND{"Producer send accepted?"}
    SEND -->|No| PROD["Check endpoint/auth/topic type/quota/error"]
    SEND -->|Yes| SUB{"Topic + group subscription correct?"}
    SUB -->|No| FIXSUB["Check TAG, SQL92, group mismatch, version"]
    SUB -->|Yes| ON{"Consumer online and connected?"}
    ON -->|No| CON["VPC, credentials, SDK, health/restart"]
    ON -->|Yes| LAG{"Lag/backlog growing?"}
    LAG -->|Yes| PERF["Group capacity, FIFO hot group, DB/OSS bottleneck"]
    LAG -->|No| TRACE["Message trace, starting offset, retention, ack"]
    PERF --> RETRY{"Retry/DLQ increasing?"}
    RETRY -->|Yes| POISON["Classify poison, fix, controlled re-drive"]
    RETRY -->|No| SCALE["Tune concurrency/quotas, test"]
```

### 21.2. Incident and remediation table

| Symptom | Possible cause | Check/remediation |
| --- | --- | --- |
| Producer `TopicNotFound` | Topic not pre-created on 5.x or wrong instance | Create topic in target Region/instance; do not rely on auto-create |
| Producer FIFO send fails | NORMAL topic type, missing MessageGroup | Create FIFO topic and set message group |
| Email receives only partial events | Email and analytics share one consumer group | Dedicated group per business owner |
| Pods in same group receive uneven/missing events | Different TAG/topic lists across Pods | Compare `Group details → Subscriptions` per client |
| No messages despite data in topic | New/offline group, filter mismatch, retention/offset | Query trace, group progress, tag/property casing |
| `CROSSSLOT` | Redis issue, not RocketMQ | Check the right product; avoid mixing incident categories |
| Lag grows despite Running consumers | Slow handler, retries, downstream DB/OSS throttling | Measure processing latency, inflight, target IO |
| FIFO group stuck | One failing/retrying message blocks the group | Find poison message, inspect DLQ, fix data/code |
| One event sent yet two emails delivered | Producer retry or ambiguous ACK, missing inbox/provider key | Dedupe `eventId` + downstream idempotency |
| Many messages entering DLQ | Permanent schema errors or outage exceeding max retries | Quarantine, fix, canary redrive |
| No messages in DLQ after exhausting retries | DLQ retention toggle disabled/missing topic | Check group policy and dead-letter topic |
| SMQ queue job executes twice | Visibility timeout expired before DeleteMessage | Increase/extend timeout appropriately, idempotency |
| SMQ queue job vanishes after days | Message retention/TTL expired, DLQ policy | Durable journal/outbox and oldest-age alerts |
| SMQ HTTP push fails | Endpoint not publicly reachable, signature/TLS/timeout | Fix endpoint and auth; check push retries |
| Kafka group misses older events | New group `latest` offset or expired retention | Review offset/reset policy, backup, and business approval |
| Bill spikes after adding groups | Each group receives logical copies, retries, and size factors | Audit billable deliveries/size and remove unnecessary groups |

### 21.3. Runbook for growing backlogs

1. Record **Region, instance ID, topic, group ID, event type, start time, consumer versions/SDK protocol**.
2. Collect publish rate, consume success rate, pending count/age, retries, DLQ, client concurrency, and downstream DB latencies.
3. If **producer rate > consumer rate**, identify the true limit: broker quota, group ordering/hot MessageGroup, app CPU, or RDS connections.
4. If source/broker are healthy yet consumers fail on schema errors, **do not add replicas to hammer millions of failing messages**. Freeze/throttle intake, quarantine/DLQ, then fix.
5. If downstream returns 429/503, enforce rate limits and backoff or temporarily pause consumers; watch the retention window to avoid data loss.
6. Test fixes in Staging/canary with approved messages and verify business idempotency before redrive.
7. After scaling/fixing, measure net drain rate, oldest message age, latency, DLQ ingress, and business outcomes.
8. Log event IDs, query/trace IDs, versions, actions taken, remaining errors, and corrective actions.

### 21.4. When should you not replay?

If a business effect already succeeded while the broker ACK was lost, **never replay a charge/payment command as new**. If an event is stale and the aggregate already holds a higher version, the consumer should safely reject/skip or reconcile against the authoritative source. If a DLQ holds PII payloads past deletion policy, handle per privacy policy rather than resurrecting deleted data.

## 22. Hands-on lab: topics, consumer groups, subscriptions, FIFO, and DLQ

### 22.1. Environment setup

Provision in a **lab or sandbox account** with approved budget, quotas, and permissions:

```text
Region:                        Lab-assigned Region
RocketMQ instance:             5.x, gRPC SDK supported
Topic NORMAL:                  orders_events_normal_lab
Topic FIFO:                    orders_state_fifo_lab
Consumer groups:
  cg_email_lab                 concurrent
  cg_analytics_lab             concurrent
  cg_order_projection_lab      ordered
Dead-letter topic:             orders_dlq_lab (NORMAL/FIFO per supported policy)
Producer:                      Java CLI/Spring Boot test app
Consumers:                     2 email Pods, 1 analytics Pod, 1 projection Pod
Database:                      Lab RDS/PolarDB or clearly scoped in-memory mock
Alternative lab:               SMQ topic + 2 subscriptions to 2 queues
```

Do not use real Production names/accounts/Regions without approval. Check **topic message type**, quotas, networking, and fees before enabling. If lacking permissions, produce the design + simulation/expected results; **never report hypothetical steps as actually executed**.

### 22.2. Part A — Create a RocketMQ NORMAL topic and groups

1. Open **ApsaraMQ for RocketMQ Console → Instances** and select the lab RocketMQ 5.x instance.
2. Go to **Topics → Create Topic**, create `orders_events_normal_lab` as **NORMAL**, documenting owner and schema.
3. Go to **Groups → Create Group**, create `cg_email_lab` (Concurrent) and `cg_analytics_lab` (Concurrent), configuring retry policies and DLQ retention per options/billing.
4. Configure **subscriptions**: email = tag `ORDER_PAID`, analytics = `*` or matching filter.
5. Start **two email consumers in the same group** and one analytics consumer in the other group. Ensure both email Pods use **the exact same topic/filter**.
6. Publish three events: `OrderCreated(1001)`, `OrderPaid(1001)`, `OrderPaid(1002)`. Use unique `eventId`s and PII-free payloads.
7. **Expected:** email group processes the two `OrderPaid` events (split across the two Pods, not doubled), while analytics group processes all three. Record broker message IDs and application event IDs.

### 22.3. Part B — Test adding replicas and a third group

1. Scale email Pods from 2 to 4; publish 100 events at a low rate limit.
2. Measure total deliveries for the **group**, not summing per-Pod expectations into fan-out.
3. Create a new group `cg_loyalty_lab` subscribed to `ORDER_PAID`; evaluate **starting progress** and expect only new events per confirmed configuration.
4. Document why you must not create `cg_email2_lab` and `cg_email3_lab` to "scale email": they become **independent streams**, sending duplicate emails if executing the same side effect.

### 22.4. Part C — Test subscription consistency

In a **recoverable lab environment**, change only one email consumer's filter to `ORDER_CREATED` while the other keeps `ORDER_PAID`. Inspect **group subscription details** and observe message consumption anomalies. **Stop the experiment immediately** after gathering evidence and restore matching filters on both.

If your environment prohibits testing configurations that risk dropping messages, document the **anti-pattern and expected diagnostic** via `View Distribution` without causing real event loss.

### 22.5. Part D — FIFO by orderId

1. Create `orders_state_fifo_lab` of type FIFO and group `cg_order_projection_lab` set to **Ordered Delivery** in the console.
2. Publish `Created(1001) → Paid(1001) → Shipped(1001)` sequentially with `MessageGroup=order:1001`.
3. Concurrently publish `Created(1002) → Cancelled(1002)` with `MessageGroup=order:1002`.
4. Observe ordering **within each group** without enforcing global order across both orders.
5. Inject a transient error in order 1001's projection (lab only); inspect retries/head-of-line blocking and verify whether order 1002 still progresses per SDK/instance capabilities.
6. Restore healthy handling; check aggregate versions/states in the projection table.

**Expected:** per-OrderID ordering holds under the proper mode/SDK, while different orders can interleave. Prove this with timestamps/`aggregateVersion`, not merely one lucky console log run.

### 22.6. Part E — Retry/DLQ and idempotency

1. Enable **Retain Dead-letter Messages** on a lab group and create a dead-letter topic of matching type/policy.
2. Publish an `OrderPaid` event with an unsupported `schemaVersion` so the consumer returns a matching failure (or quarantines per experiment policy).
3. Reduce retry count in the lab **if permitted** to save time/cost, verifying the message moves to DLQ upon exhaustion.
4. Fix consumer/schema validation and **canary-redrive one message** with owner approval.
5. Simulate a crash **after database commit but before broker ACK** in a controlled test; confirm inbox `(consumerName, eventId)` preserves a single business effect despite broker redelivery.
6. Inspect Group DLQ metrics, message traces, and audit records. Never automatically redrive the entire DLQ.

### 22.7. Part F — SMQ topic fan-out and competing consumers

If SMQ is provisioned:

1. Create two **SMQ standard queues** `email_jobs_lab` and `analytics_jobs_lab`.
2. Create an **SMQ topic** `orders_topic_lab`; create two **queue subscriptions**, each targeting a separate queue.
3. Publish one event with a valid filtering tag and verify it appears in both queues per subscription policy.
4. Run two workers on the **email queue**; one worker calls `ReceiveMessage` and uses **ReceiptHandle** to call `DeleteMessage` after business success.
5. In the lab, receive a message and omit deletion until visibility timeout expires; prove it can be redelivered.
6. Enable idempotent processing by `eventId` so emails are not sent twice.
7. Explain why **SMQ topic subscription push** and **queue worker receive/delete** are two separate stages; never merge their retry metrics.

### 22.8. Part G — EventBridge rule (optional)

Create a lab event bus/rule matching `source=orders.application`, `type=OrderPaid`, targeting a supported queue/Function Compute. Define the event schema and retry/DLQ policy, send an event with a unique ID, and verify the target achieves one business effect (duplicate deliveries must still be handled by the consumer).

Never create a cyclic `EventBridge → queue → EventBridge` rule without a termination condition; loops generate unbounded costs and backlogs.

### 22.9. Acceptance matrix

| Code | Scenario | Pass criteria |
| --- | --- | --- |
| T01 | Topic NORMAL | Topic has right type/Region, producer gets send ACK |
| T02 | Same-group scale-out | Two email Pods share load, no duplicate events |
| T03 | Cross-group fan-out | Email and analytics independently receive matching events |
| T04 | TAG filtering | Email gets `ORDER_PAID` only; analytics gets subscribed scope |
| T05 | Subscription consistency | Same group keeps identical topic/filters; knows how to diagnose mismatch |
| T06 | New group | Understands starting progress and retention; does not promise full history replay |
| T07 | FIFO setup | FIFO topic, ordered group, producer sets MessageGroup |
| T08 | Per-order ordering | `AggregateVersion` increases properly within each order |
| T09 | Parallel groups | Order 1002 is not forced to wait on all of 1001 |
| T10 | Retry | Transient errors retry with limits/backoff |
| T11 | DLQ | Poison event is retained in dead-letter topic when policy enabled |
| T12 | Idempotency | Duplicate delivery creates no extra business side effects |
| T13 | Outbox | RDS commit and event record share one transaction |
| T14 | Message trace | Traceable by eventId/MessageId/topic/group/attempt |
| T15 | Lag monitoring | Captures group backlog count/age and processing latency |
| T16 | SMQ queue | Receive/visibility/DeleteMessage uses valid ReceiptHandle |
| T17 | SMQ pub/sub | Two queue subscriptions receive independent logical copies |
| T18 | SMQ redelivery | No delete → message returns; consumer deduplicates |
| T19 | Security | Private connectivity, roles/secrets, no PII in logs |
| T20 | FinOps | Estimates deliveries by group count and retries/size |
| T21 | Cleanup | Deletes resources per approval; no lingering billable queues/jobs |

### 22.10. Report to submit

```text
Alibaba Cloud Region / instance / edition / SDK protocol:
Topics and message types:
ConsumerGroup list, delivery order and retry/DLQ policy:
Topic -> group -> filters -> deployed workers map:
Event schema, eventId and MessageGroup design:
Producer send count/ACK IDs:
Per-group received/processed/duplicate-suppressed counts:
FIFO per-order transition log with aggregateVersion:
Retry count / DLQ messages / manual re-drive results:
SMQ visibility/ReceiptHandle test (if applicable):
Consumer lag count/age, p95 latency and downstream capacity:
Security check, rough cost categories and cleanup status:
Unresolved risks / next actions:
```

**Expected** results in the guide must never be presented as actually executed test outputs. If the lab uses billable RDS/OSS/FC, delete resources cleanly once confirmed free of dependent business data or retention needs.

## 23. Anti-patterns, design decisions, and Production checklist

### 23.1. Common anti-patterns

| Anti-pattern | Why it fails | Alternative |
| --- | --- | --- |
| Email, inventory, and analytics share **the same consumer group** | Services split messages instead of fanning out | One dedicated group per business owner |
| Each email Pod creates a new consumer group | Every group processes every event, sending duplicate emails | Replicas share one group plus dedup/inbox |
| Same group, Pods use different TAGs | Subscription inconsistency, dropped messages | Identical topics/filters on all members |
| One topic per order/user | Resource explosion, quotas, and cost | Domain topic + per-aggregate MessageGroup/key |
| RocketMQ 5.x NORMAL topic receives FIFO messages | Type mismatch, loses ordering semantics | Dedicated FIFO topic and ordered group |
| Trying to configure queue count like RocketMQ OSS/4.x | Managed 5.x manages queue count automatically | Scale consumers/downstreams and tune MessageGroup granularity |
| `MessageGroup=all-orders` | Entire stream serialized; one poison message stalls all | `MessageGroup=orderId` where appropriate |
| Treating ordering as exactly-once | FIFO still has retries/duplicates | Idempotent consumer + `aggregateVersion` |
| Producer sends before/after DB commit without outbox | Crashes emit phantom events or drop real ones | Transactional outbox or proper RocketMQ transaction protocol |
| ACK broker before business commit | Crash drops side effect | Commit/reconcile then ACK |
| Retrying `INCR`, payment, email unconditionally after timeout | Ambiguous outcome causes double effects | Business idempotency + provider idempotency |
| Relying on broker MessageId to dedup business events | Producer retries can generate a different MessageId | Stable `eventId` in payload/metadata |
| Forgetting to enable DLQ/retain policy | Poison messages discarded after max retries | Group DLQ topic + alert + triage owner |
| Sending DLQ straight back to original topic without rate limits | Retry loop inflates fees and backlog | Manual/canary redrive with approval |
| Treating `ConsumerLag=0` as business success | Messages may be mis-ACKed or downstream failed | Business outcomes and completeness reconciliation |
| Setting SMQ visibility timeout below p99 processing time | Message redelivers while worker is still running | Tune/extend timeout and enforce idempotency |
| Using SMQ queue as a long-term Kafka log | Deletion/retention prevents offset-based replay | Durable journal/outbox/OSS for history |
| Sending multi-MB payloads into queues | Exceeds limits, increases transfer costs | OSS claim-check pointer + version/checksum |
| One event with PII readable by every group | Data leakage via fan-out | Topic/security partitioning, masked payloads, ACLs |
| Scaling consumer Pods infinitely when RDS is overloaded | Exhausts DB connections, crashes source | Backpressure, bounded concurrency, rate limiting |
| Changing group ID mid-rolling-deploy | Uncontrolled starting progress and duplicate/missed work | Plan group migration and verify offsets/subscriptions |

### 23.2. Quick decision tree

```mermaid
flowchart TD
    START["An asynchronous task or event"] --> FAN{"Must multiple domains receive it independently?"}
    FAN -->|No| WORK{"Single processor, simple?"}
    WORK -->|Yes| SMQ["SMQ Queue / one RocketMQ group"]
    WORK -->|No| RMQ["RocketMQ topic + domain group"]
    FAN -->|Yes| EVENT{"Primarily cloud/SaaS event-pattern routing?"}
    EVENT -->|Yes| EB["EventBridge bus + rules + targets"]
    EVENT -->|No| REPLAY{"Need Kafka ecosystem / long log replay?"}
    REPLAY -->|Yes| KF["ApsaraMQ for Kafka"]
    REPLAY -->|No| PUB["RocketMQ groups / SMQ topic subscriptions"]
    PUB --> ORD{"Need per-entity ordering?"}
    ORD -->|Yes| FIFO["FIFO topic + suitable MessageGroup"]
    ORD -->|No| NORMAL["NORMAL topic + concurrent group"]
```

This decision tree is only a **directional guide**; it does not replace evaluating Region support, quotas, security/data residency, SDK compatibility, costs, or SLOs. Choices can be combined: EventBridge routing to RocketMQ/SMQ, with consumers obeying broker semantics; each stage maintains its own retries, DLQ, and observability.

### 23.3. Pre-Production checklist

- [ ] Clearly distinguish **work queue** vs **pub/sub** and how many business groups need each event.
- [ ] Architecture maps producer → topic/queue → group/subscription → handler → DB/OSS.
- [ ] Selected RocketMQ 5.x, SMQ, EventBridge, or Kafka deliberately without mixing SDKs/semantics.
- [ ] Every topic has an owner, message type, retention, schema contract, quota, versioning, and lifecycle.
- [ ] No topic per order/user; no mixing NORMAL/FIFO/DELAY/TRANSACTION on one topic.
- [ ] Each business domain has its own group; replicas of the **same** domain share a group.
- [ ] All members of a RocketMQ CLUSTERING group register **the exact same topics/filters**.
- [ ] Tested TAG/SQL92 filtering, properties, casing, and rolling schema deployments.
- [ ] If FIFO, topic and group are ordered properly, with stable, non-hot MessageGroup granularity.
- [ ] Payloads include business `eventId`, `schemaVersion`, `aggregateVersion`, `occurredAt`, and `correlationId`.
- [ ] Dual-writes prevented via transactional outbox or compatible RocketMQ transactional protocol.
- [ ] Consumer ACKs **after** commit/reconcile and uses a durable inbox/unique constraint.
- [ ] External side effects (payment/email/stock) have idempotency and ambiguous-outcome handling.
- [ ] Max retry counts/backoffs/deadlines measured; poison messages have DLQ/quarantine.
- [ ] RocketMQ 5.x DLQ topic created appropriately with **Retain Dead-letter Messages** enabled if needed.
- [ ] SMQ visibility timeout/long polling sized to processing; deletion uses `ReceiptHandle`.
- [ ] Kafka offset resets/commits/partition sizing reviewed if using Kafka.
- [ ] EventBridge rule retries/DLQ distinguished from downstream queue/target consumer retries.
- [ ] Runbook covers controlled replay, retention, and cleanup of inbox/outbox/DLQ.
- [ ] Private VPC connectivity, IAM/broker ACLs, TLS/credentials, least privilege, and secret rotation complete.
- [ ] Event payloads omit unnecessary PII/tokens; logs/traces include auditing and masking.
- [ ] Producer/consumer metrics, consumer lag **count + age**, retries/DLQ, and end-to-end business SLAs configured.
- [ ] Bounded consumer concurrency/HPA scaling; downstream DB/OSS limits protected.
- [ ] Load-tested skewed MessageGroups, broker throttling, consumer crashes, and DLQ redrive in Staging.
- [ ] Estimated costs for broker, group count, message-size factors, retries, network, downstreams, and observability.
- [ ] Ownership assigned for topic/group deprecation and cleanup; never delete resources while consumers still depend on them.

## 24. Official Alibaba Cloud reference documentation

The pages below belong to official documentation reflecting product rules published in **2026**. Always verify **Region, instance edition, RocketMQ broker/SDK protocol, account/quotas, and Console version** before applying to Production:

### 24.1. ApsaraMQ for RocketMQ 5.x

- [Topics — definitions and message types](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/topic) — Topic/MessageQueue, NORMAL/FIFO/DELAY/TRANSACTION/LITE.
- [Manage topics](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/manage-topics) — creating topics, enforcing message types; 5.x does not allow manual queue count config via Console/API (07/2026).
- [Consumer groups](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-groups) — CLUSTERING, group delivery order, retries, and consistency (03/2026).
- [Subscriptions](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/subscriptions) — group → topic/filter, multiple topics/groups, LITE_SELECTIVE.
- [Message filtering](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/message-filtering) — TAG and SQL92, filter mismatches.
- [Consumers](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumers) — PushConsumer/SimpleConsumer, SDK compatibility.
- [Ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1) — FIFO topics, MessageGroup, and group delivery (03/2026).
- [Normal messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/normal-messages) — decoupled delivery with concurrent consumption.
- [Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries) — group retry policy, Push/Simple differences.
- [Dead-letter messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages) — retention toggle and DLQ topics (06/2026).
- [Diagnose inconsistent subscriptions](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/troubleshooting-of-inconsistent-subscription-relationships-in-rocketmq) — View Distribution and client filters.
- [CloudMonitor metrics and alerts](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/monitoring-and-alerting) — producer/consumer lag, throttling, and DLQ (03/2026).
- [RocketMQ dashboards](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/dashboards) — normalized message size/type metrics.
- [Message traces](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/message-traces) — trace by message ID, group, retry, and DLQ (06/2026).

### 24.2. Simple Message Queue (SMQ, formerly MNS)

- [SMQ queue model](https://www.alibabacloud.com/help/en/mns/developer-reference/queue-queue) — queues, long polling, at-least-once, and visibility (06/2026).
- [SMQ queue getting started](https://www.alibabacloud.com/help/en/mns/getting-started/get-started-with-queues) — create/send/receive/delete.
- [SMQ topic getting started](https://www.alibabacloud.com/help/en/mns/getting-started/get-started-with-topics) — topic fan-out and queue subscriptions (06/2026).
- [SMQ subscriptions](https://www.alibabacloud.com/help/en/mns/create-a-subscription) — queue/HTTP push, tag filters, retries (08/2026).
- [SMQ queue visibility](https://www.alibabacloud.com/help/en/mns/developer-reference/visible-messages) — visible/invisible lifecycle and timeouts (03/2026).
- [ChangeMessageVisibility](https://www.alibabacloud.com/help/en/mns/developer-reference/changemessagevisibility) — extending/adjusting receive lease (03/2026).
- [SMQ FIFO ordering](https://www.alibabacloud.com/help/en/mns/developer-reference/sequential-message) — FIFO queue/topic and MessageGroupId.
- [SMQ product limits](https://www.alibabacloud.com/help/en/mns/product-overview/limits) — queue/topic retention, 64-KB payload, and quotas (05/2026).
- [SMQ HTTP push](https://www.alibabacloud.com/help/en/mns/user-guide/push-messages-to-an-http-server) — endpoint signature verification and delivery retries.

### 24.3. EventBridge and Kafka

- [EventBridge event rules](https://www.alibabacloud.com/help/en/eventbridge/user-guide/manage-event-rules) — event patterns, targets, and routing (03/2026).
- [EventBridge retry/DLQ](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter) — backoff, fault tolerance, and event stream DLQ (03/2026).
- [ApsaraMQ for Kafka terms](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/terms) — partitions, consumer offsets, and accumulated messages.
- [ApsaraMQ for Kafka FAQs](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/other-questions) — new group starting offsets and `latest` behavior (09/2026).
- [ApsaraMQ for Kafka topic/group/partition quotas](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/topic-group-and-partition-quotas-of-an-instance-purchased-by-topic) — edition-tied quotas and historical pricing model (03/2026).

**Conclusion:** Good messaging design starts from *who needs to receive an event, whether ordering is required, how a message can be replayed, and where business effects are confirmed*. Topics organize data streams; queues/partitions organize storage and parallelism; consumer groups isolate progress per domain; subscriptions define receiving scope. Only by combining **event contracts, transactional outbox, idempotent consumers, retry/DLQ, lag observability, and security** do you build a reliable system on Alibaba Cloud.
