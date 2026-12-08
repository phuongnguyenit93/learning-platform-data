# Choosing Apache RocketMQ, Apache Kafka, and RabbitMQ on Alibaba Cloud

## 1. The problem: three queueing systems, but not the same model

An e-commerce platform written in **Spring Boot** on ECS/ACK stores orders in **ApsaraDB RDS for MySQL**, images in OSS, and cache in Tair. When a user places an order, the application must handle three requirements:

1. A newly paid order must emit an **email sending command** and a **task to expire the inventory hold after a delay**.
2. The `CREATED → PAID → SHIPPED` state transitions of **the same order** must be processed in order; shipping must never happen before payment.
3. All order/clickstream events must be retained for multiple days so **multiple independent groups** can read them, rebuild analytics tables, and replay when fixing bugs.

You could put all three onto the same broker and implement a lot of custom logic; however, on **Alibaba Cloud**, the three products **ApsaraMQ for RocketMQ**, **ApsaraMQ for Kafka**, and **ApsaraMQ for RabbitMQ** have different models, capabilities, and trade-offs. Choosing the wrong one can couple your code to a broker that cannot meet replay requirements, causes you to lose control over retries, or incurs high costs as traffic grows.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate Alibaba Cloud applications from accounts, RAM/VPC, ECS, OSS, and RDS to containers/serverless and event integration, while practicing security, scaling, monitoring, and cost control. This lesson belongs to the **Messaging and Event Processing** chapter and focuses on **choosing Apache RocketMQ, Apache Kafka, and RabbitMQ on Alibaba Cloud** based on business semantics rather than relying solely on familiar technology names.

### Learning objectives

After this lesson, learners can:

- Distinguish **task message queues**, **distributed event logs**, and **exchange/queue routing**.
- Describe resources and message paths in managed RocketMQ, Kafka, and RabbitMQ.
- Compare **delivery, acknowledgement, consumer groups, retry/dead-letter, ordering, retention/replay, delayed messages, and transactional messages**.
- Select services by workload: checkout/order state, email jobs, event streaming, ETL/CDC, analytics, batch, and fan-out.
- Recognize differences between **RocketMQ 5.x vs 4.x**, **Kafka serverless/reserved**, and **managed vs self-hosted RabbitMQ**.
- Design Spring Boot producers/consumers with **idempotency, transactional outbox, schema versioning, backpressure**, and safe retry policies.
- Plan capacity, SLOs, alerting, security/RAM/VPC/TLS, and cost estimation on Alibaba Cloud.
- Practice sending, receiving, deduplication, fault simulation, and observing backlog before selecting a production broker.

> **Technical scope:** This lesson cross-references Alibaba Cloud documentation from **2026**, focusing on **ApsaraMQ for RocketMQ 5.x**, **ApsaraMQ for Kafka**, and **ApsaraMQ for RabbitMQ AMQP 0-9-1**. Versions, regions, editions (Serverless/Subscription/Professional/Platinum), protocols, quotas, pricing, and ordering/retention characteristics must be verified on **actual instances and documentation links**. Do not apply RocketMQ 4.x APIs or self-managed RabbitMQ behaviors to managed services without checking compatibility limits.

## 2. Distinguish three communication patterns before choosing a broker

| Communication pattern | Example | What matters most | Usually suitable products |
|---|---|---|---|
**Task/job queue** | Send email after checkout, resize image | Each job is processed once successfully by a worker; retry/DLQ | RabbitMQ, RocketMQ |
**Business event pub/sub** | `OrderPaid` for inventory, loyalty, notification | Multiple independent subscribers; groups have separate progress | RocketMQ, Kafka, RabbitMQ fan-out |
**Durable event log** | Clickstream, order CDC, audit analytics | Retention-based storage, offsets, and per-group replay | Kafka |
**Delayed/scheduled action** | Expire unpaid order after 30 minutes | Broker manages when the message becomes ready for processing | RocketMQ delay, RabbitMQ delay by edition |
**Ordered workflow** | Process multiple changes of a single order | Ordering **within the same business key** | RocketMQ FIFO/message group, Kafka key/partition |
**Complex routing** | By region, event type, priority, header | Exchange types, bindings/routing key | RabbitMQ |
**DB + message consistency** | Commit order then emit event | Avoid lost messages and duplicate side effects | Outbox + any broker; RocketMQ transactional message under suitable conditions |

**The key question is not "which broker is fastest?"** Instead, it is: how long do events need to be stored and re-read, how many consumer groups are there, within **which entity** is ordering required, how should retry failures behave, and at what point is a business transaction confirmed successful?

### 2.1. Messages, events, and commands have different meanings

- **Command** `SendInvoiceEmail`: requests a component to perform work; may fail/retry; usually handled by one worker within one group.
- **Event** `OrderPaid`: a fact that has occurred; multiple consumers can react independently.
- **Event log record** `OrderStatusChanged`: in addition to online processing, retained for replay, reprocessing, and bootstrapping new consumers.

An email-sending command should not be executed **three times** just because there are three consumer instances. Conversely, an `OrderPaid` event is processed by **three consumer groups** (loyalty, warehouse, finance) **logically once per group**, while each group must still implement idempotency against potential duplicate deliveries.

## 3. Reference architecture on Alibaba Cloud

```mermaid
flowchart TB
    C["Client/API"]
    APP["Spring Boot Checkout Service<br/>ACK/ECS"]
    RDS["RDS MySQL<br/>orders + outbox"]
    PUB["Outbox relay/producer"]
    RMQ["ApsaraMQ for RocketMQ<br/>order workflows + delay"]
    KFK["ApsaraMQ for Kafka<br/>durable event stream"]
    RB["ApsaraMQ for RabbitMQ<br/>task routing"]
    INV["Inventory/fulfillment"]
    BI["Flink/DataWorks/analytics"]
    MAIL["Email/image workers"]
    OBS["ARMS + CloudMonitor + SLS"]
    C --> APP --> RDS
    RDS --> PUB
    PUB --> RMQ --> INV
    PUB --> KFK --> BI
    PUB --> RB --> MAIL
    RMQ -. "metrics / traces" .-> OBS
    KFK -.-> OBS
    RB -.-> OBS
    APP -.-> OBS
```

The diagram includes **all three brokers for comparison**; it is **not recommended** that a system deploy all three products simultaneously by default. In practice, choose **one primary broker per domain/workload**; only add a second broker when there is a clear requirement, such as Kafka for analytics logs and RocketMQ for workflows.

### 3.1. Synchronous and asynchronous boundary

An API returning `200 OrderCreated` should not depend on the email worker successfully sending an email within the same HTTP request. A better structure:

1. Within a single **RDS transaction**, write `orders` and `outbox_events`.
2. Commit the transaction; the API can return the order result.
3. The relay publishes the event to the broker; retry on failure.
4. The consumer processes the business side effect and ACKs/commits progress **after safe completion**.

Outbox resolves the **dual-write gap** between the DB and the broker. It **does not guarantee exactly-once processing by itself**: the relay can publish duplicates after a timeout, and the consumer needs deduplication by business event ID.

## 4. What are the three products on Alibaba Cloud?

### 4.1. ApsaraMQ for RocketMQ

RocketMQ is oriented toward **business messages** with topics, consumer groups, and managed message types such as **Normal, FIFO, Delay, and Transaction** in RocketMQ **5.x**. Producers send messages to a topic; consumers within the same group share work, while different groups can receive events independently. The product provides managed instances, gRPC/5.x SDKs, retry policies, dead-letter configuration, and metrics.

**Specifically:** In RocketMQ 5.x, **each topic has only one message type**. For example, you cannot send a transactional message to a topic created as Normal; a 5.x broker can reject it due to type mismatch. This differs from 4.x documentation and significantly impacts naming and topic design.

### 4.2. ApsaraMQ for Kafka

Kafka is a **distributed append-only log** (with topic retention/cleanup policies), consisting of **topics, partitions, offsets, and consumer groups**. A consumer group stores processing progress per partition; different groups read independently and can reset/replay within the retained data and offset range. It suits **event streaming, data pipelines, CDC, Flink/Spark, analytics**, and throughput/retention workloads.

**Specifically:** Kafka does not "delete a message immediately once a group ACKs". Messages remain according to **retention/compaction/storage policy**; a slow group does not unilaterally dictate a topic's retention period. However, retention is **not infinite storage or a backup**.

### 4.3. ApsaraMQ for RabbitMQ

Managed RabbitMQ on Alibaba Cloud implements the **AMQP 0-9-1** model: producers publish to an **exchange**, which uses **routing keys/bindings** to route to one or more **queues**, and consumers receive from queues and ACK/NACK. The product supports exchange types such as direct, topic, fanout, headers, and edition-specific extensions, dead-letter exchanges (DLX), delayed messages, vhosts, ACLs, and monitoring.

**Specifically:** Managed RabbitMQ architecture **does not necessarily match every feature of OSS RabbitMQ classic/quorum queues**. Alibaba Cloud manages HA infrastructure itself and has specific retry/retention/message limits; check the managed guide instead of copying all self-hosted RabbitMQ cluster documentation.

## 5. Quick decision matrix: differences in one table

| Criterion | **RocketMQ 5.x** | **Kafka** | **RabbitMQ** |
|---|---|---|---|
Model | Topic → consumer groups; message types | Topic → partitions → offset-based groups | Exchange → binding → queue → consumer |
Strengths | Business workflows, per-group FIFO, delay, transactions | Long-retention log, replay, streaming/CDC | Flexible routing, task queues, manual ACK/NACK |
Primary routing | Topic, tag/filter by capability | Topic + partition key | direct/topic/fanout/headers exchanges |
Ordering | FIFO **within message group** | Ordering **per partition**, note storage mode/failover | Per queue/consumer mode; concurrency can alter processing order |
Independent replay | Progress/reset mechanisms per SDK/feature, retention-bound | **Strong**: seek/reset offsets within retention | Not a distributed log by default; no copy retained after ACK for replay |
Delay/scheduling | **Native type** in 5.x | Not a core Kafka primitive | Built-in/enhanced delayed exchange by managed edition |
Transaction message | Transaction type, producer state check | Kafka producer transactions when version/ACL supported | Publisher confirms + transactional channels have different semantics; usually use outbox |
Failure handling | Retry policies + optional dead-letter retention | Consumer retry/DLQ **designed via app/separate topic** | NACK/requeue, retry, dead-letter exchange |
Multiple consumers | Multiple groups, filtering | Consumer groups and partitions | Multiple queues via exchange bindings |
Elastic scaling | By message TPS, quotas, client count | By partition throughput/consumer parallelism | By queues/channels/connections/message throughput |
Protocol/SDK | RocketMQ 5.x gRPC SDK | Kafka protocol/standard clients | AMQP 0-9-1/Spring AMQP |
Notable workloads | Orders, fulfillment, delayed checkout, workflows | Analytics, data lake, clickstream, CDC fan-out | Email, webhooks, notifications, per-team routing |
Primary cost drivers | TPS, instances, topics/groups/storage/network by series | Throughput spec, disk, partitions, network by edition | Serverless requests/TPS or subscription capacity |

**Do not absolutize:** Kafka can still handle task processing, RocketMQ still supports multi-group and analytics events, and RabbitMQ can still fan out. Choose based on **the hardest semantic guarantee required**, volume, and operations team—not merely "which service can theoretically do it."

## 6. Resource model: similar concepts, not interchangeable

```mermaid
flowchart LR
    subgraph R["RocketMQ 5.x"]
      RT["Topic: order-paid-normal"]
      RG1["Consumer Group: inventory"]
      RG2["Consumer Group: loyalty"]
      RT --> RG1
      RT --> RG2
    end
    subgraph K["Kafka"]
      KT["Topic: order-events"]
      KP0["Partition 0"]
      KP1["Partition 1"]
      KG1["Group: analytics"]
      KG2["Group: fraud"]
      KT --> KP0 --> KG1
      KT --> KP1 --> KG1
      KP0 --> KG2
      KP1 --> KG2
    end
    subgraph Q["RabbitMQ"]
      EX["Exchange: order.events"]
      Q1["Queue: email"]
      Q2["Queue: analytics-relay"]
      EX -->|"binding email.*"| Q1
      EX -->|"binding order.*"| Q2
    end
```

| Term | RocketMQ | Kafka | RabbitMQ |
|---|---|---|---|
Distribution source | Topic | Topic + partition | Exchange |
Internal storage/read unit | Broker-managed message queues | Partition log | Queue |
Work-sharing unit | Consumer group | Consumer group | Competing consumers on the same queue |
Deliver same message to multiple domains | Multiple consumer groups | Multiple consumer groups | Exchange bindings to multiple queues |
Progress tracking | Consumer group/receipt per SDK | Partition offsets | Per-delivery ACK/NACK |
Destination selection | Topic/filters/message group | Topic/key/partition | Exchange type + routing key/bindings |

**Do not confuse a consumer group with a queue.** In Kafka, adding a new group lets it read an existing retained log without the producer resending. In RabbitMQ, adding an independent subscriber usually requires **a separate queue bound in advance**, and messages published before the binding was created may already be lost from that subscription path.

## 7. Delivery guarantees: "no loss" differs from "no duplicates"

### 7.1. Cases where the producer does not know if the message was stored

```mermaid
sequenceDiagram
    autonumber
    participant P as Producer
    participant B as Broker
    participant C as Consumer
    P->>B: Publish msg event_id=E1001
    B->>B: Persist/accept message
    B--xP: ACK response lost due to network timeout
    P->>B: Retry with same business event_id
    B-->>P: Publish ACK
    B->>C: Deliver E1001
    B->>C: Deliver E1001 (possible duplicate)
    Note over C: Must deduplicate/be idempotent by event_id
```

A timeout **does not prove** the broker did not store the message. A producer retry can create a duplicate record. Even if an SDK supports an idempotent producer, business side effects on RDS or HTTP APIs still require **their own idempotency key and transaction boundary**.

### 7.2. At-most-once, at-least-once, exactly-once

| Guarantee | Behavior | Risk |
|---|---|---|
**At-most-once** | Consumer ACKs/commits progress before processing | May **lose** work if crashing after ACK |
**At-least-once** | Process first, then ACK/commit; retry on failure | May process **duplicates** |
**Exactly-once within broker/stream** | Some producer/transaction/stream ops reduce duplicates within supported scope | Does not automatically make email/payment/DB updates outside scope exactly-once |
**Effectively-once business processing** | At-least-once + idempotent consumer + DB unique key/transaction | Requires thorough design and testing |

### 7.3. Committing after side effects is still not enough without idempotency

For example, a consumer updates RDS successfully, then the process crashes **before the Kafka/RocketMQ/RabbitMQ ACK**; the broker redelivers. If the consumer performs an `INSERT` or sends the email again, the system produces a duplicate. Solution: store the processed `event_id` in the same transaction as the business mutation; or have the downstream system support an idempotency token.

### 7.4. "Once per group" is logical, not physically once

For RocketMQ/Kafka, each group maintains separate progress. A message usually needs to be **processed once per group from a business goal perspective**, but lost ACKs, rebalances, retries, and failovers can cause duplicate deliveries within the same group. Do not write an application SLA promising "never duplicates" just because a managed broker has multi-replica HA.

## 8. Ordering: by business key, not global order

### 8.1. Example requiring ordering

```text
order_id=1001:
  E1: CREATED
  E2: PAID
  E3: SHIPPED

order_id=1002:
  F1: CREATED
  F2: CANCELLED

Requirement:
  E1 → E2 → E3 for the same order_id=1001.
  Strict ordering between E2 and F1 is not required.
```

**Global total order** across millions of orders is usually an unnecessary constraint that limits throughput. Design a stable `business key`.

### 8.2. RocketMQ FIFO message group

RocketMQ 5.x uses **message groups** (and FIFO-type topics) to process messages with the same group in send order; set `messageGroup=orderId` to group transitions of one order. If you send all orders with **the same group** such as `"all-orders"`, you can bottleneck parallelism/throughput across the entire system.

Do not just attach a message group and ignore producer order: if two HTTP requests/threads **publish out of source order**, the broker cannot infer the true business sequence. The consumer should check `order_version`/expected state to avoid processing invalid state transitions.

### 8.3. Kafka key and partition

In Kafka, records with the same key are typically routed by the partitioner to **the same partition**, where messages have log offset order. To preserve order per entity, the producer uses `key=orderId` and the consumer does not process messages from the same partition **unboundedly asynchronously**.

**Alibaba Cloud differs by storage engine:** ApsaraMQ for Kafka documentation distinguishes **Normal Message/Cloud Storage** and **Partitionally Ordered Message/Local Storage** in supported editions. Normal mode may **not guarantee strict ordering during broker upgrades/failover**, whereas local/partitionally ordered prioritizes ordering at the trade-off of partition availability. Therefore, never claim every managed Kafka topic preserves strict order across failover without checking storage mode and version.

### 8.4. RabbitMQ queues and multiple consumers

RabbitMQ enqueues messages in routing order, but **processing completion order** can invert when:

- Multiple consumers read from one queue at different processing speeds.
- Failed messages are NACKed/requeued and redelivered later.
- Consumers have `prefetch > 1`, process concurrently, or redeliver after timeout.

If strict per-order ordering is required, consider **single active consumer** supported by managed RabbitMQ, shard queues by key, or use RocketMQ FIFO. A single consumer can limit throughput; measure the trade-off.

### 8.5. Changing partition/queue count affects ordering

Kafka **does not support reducing partition count** on an existing topic; increasing partitions can change `key → partition` mapping for new messages, risking out-of-order processing across old/new partitions during transition. Plan partition counts upfront, or use a migration/repartition strategy with drain/sequence barriers before scaling.

## 9. Retry, dead-letter, and handling poison messages

One failing message should not stall an entire consumer group indefinitely. Classify failures:

- **Transient failure:** database timeout, HTTP 503, connection drop; retry with backoff, jitter, and a cap.
- **Permanent failure:** invalid schema, resource not found per contract, unrecoverable permission error; send to **dead-letter/quarantine** and investigate.
- **Business-rejectable failure:** e.g., expired coupon; persist the business outcome, do not retry endlessly.
- **Unknown outcome:** side-effect request timed out but may have committed; check idempotency before retrying.

### 9.1. RocketMQ 5.x retry and dead-letter

RocketMQ 5.x has a **consumer retry policy** attached to the group; in managed docs, once max retries are exceeded, the message enters dead-letter status. **A critical detail of 5.x: dead-letter messages may not be retained by default** unless **dead-letter retention is enabled** and a dead-letter topic is selected in console/group policy. If disabled, messages may be discarded after exhausting retries with nothing left for operators to reprocess.

```mermaid
flowchart LR
    READY["Ready message"]
    IN["Consumer processing"]
    OK["ACK / Commit"]
    RET["Retry after delay"]
    DL{"Retry limit reached?"}
    TOPIC["Dead-letter topic if retention enabled"]
    LOST["Discard if retention disabled"]
    READY --> IN
    IN -- "Success" --> OK
    IN -- "Failure" --> DL
    DL -- "Not yet" --> RET --> READY
    DL -- "Yes + enabled" --> TOPIC
    DL -- "Yes + disabled" --> LOST
```

In 5.x, the dead-letter topic must be created with a **supported message type** (normal or FIFO), and the original topic must not be used as the destination (creating a loop). A message moved to a dead-letter topic is **a new message with a new broker message ID**, so deduplicate by **business event ID in payload/properties** rather than relying solely on the broker ID.

**4.x differences:** RocketMQ 4.x TCP retries have a different default retry schedule and DLQ mechanism, including differences between clustering and broadcasting. Do not copy `MaxReconsumeTimes=16` or `Action.ReconsumeLater` from 4.x directly into 5.x code without checking the SDK.

### 9.2. Kafka retry and DLQ are designed by application topology

Kafka stores logs and offset progress, but **lacks a built-in "consumer throws exception → broker auto-routes to DLQ" mechanism equivalent to RabbitMQ/RocketMQ defaults**. With Spring Kafka you can use `DefaultErrorHandler`, `DeadLetterPublishingRecoverer`, or a dedicated retry topic; with Kafka Streams/Flink, use the engine's checkpoint and retry/error policies.

Pattern:

```text
Topic: orders.events
  -> Consumer handles E123
  -> Transient error: bounded retry/backoff
  -> Permanent error:
       Publish to orders.events.dlq
       (include original topic, partition, offset, error class)
       Confirm DLQ publish
       Then commit original offset

Operational process:
  Inspect / correct / reprocess with idempotency + audit trail.
```

**If you commit the original offset before the DLQ publish is confirmed**, a network error can leave the message **unprocessed by the consumer** and **without a DLQ copy**. Use an appropriate transaction/recovery strategy or outbox depending on Kafka producer/consumer/driver and external side effects.

### 9.3. RabbitMQ NACK/requeue and DLX

RabbitMQ provides `basicAck`, `basicNack`, and `basicReject`; if rejected/NACKed with `requeue=false` and the queue has a DLX, the message can be routed to the dead-letter exchange/queue. Managed ApsaraMQ for RabbitMQ also supports **auto retry on consumption timeout**, with a documented default retry count of **16**, configurable per queue/instance.

```mermaid
flowchart LR
    P["Producer"]
    X["Exchange"]
    Q["Task queue"]
    C["Consumer"]
    D["Dead-letter exchange"]
    L["DLQ"]
    P --> X --> Q --> C
    C -- "ACK" --> DONE["Done"]
    C -- "NACK/retry" --> Q
    Q -- "TTL/Reject/Retry exhausted" --> D --> L
```

Documentation dated **30/09/2026** notes that **dead-letter exchange** can be triggered by `NACK/Reject requeue=false`, retry exhaustion, or queue message TTL expiration. Both the DLX and target queue must be **properly declared and bound**; without a DLX configured, messages may be dropped after exhausting retries.

**Note:** The "Retry policy" of RabbitMQ's **Message Integration** feature is a different product/layer from **retry policies for AMQP queue consumers**. Do not treat Message Integration's 3 retries / 10–20s backoff as the default for all RabbitMQ consumers.

### 9.4. Why continuous NACK/requeue is dangerous

If a consumer catches an exception and immediately calls `NACK(requeue=true)` on a poison message, the broker can trigger a **retry storm** with high CPU/network/QPS, starving other messages and inflating logs. You must:

1. Distinguish recoverable from non-recoverable errors.
2. Set max attempts and backoff.
3. Use a retry queue or dead-letter policy appropriate to the broker/edition.
4. Configure DLQ alerts, ownership, retention, and reprocessing procedures.
5. When reprocessing, preserve event ID, trace ID, and attempt history; avoid dead-letter loops.

### 9.5. Dead-letter does not fix data by itself

A DLQ is a place to **preserve evidence for triage**, not a "permanent error bin." Record the failure reason, attempts, code version, payload/schema version, and next action. For payment events, operators must never click "Replay all" without verifying consumer idempotency; replaying can trigger duplicate side effects.

## 10. Retention, replay, and consumption progress

| Concept | RocketMQ | Kafka | RabbitMQ |
|---|---|---|---|
Consumer progress | Consumer group state/receipts per SDK | **Committed offset per topic-partition-group** | Message ACK/NACK per delivery |
Does message remain after ACK? | Depends on retention/topic/state and reset capability | **May remain** per log retention/cleanup | Typically removed from queue after ACK |
Re-reading history | Limited by version/retention/reset feature | **Core use case**: seek/reset offsets while data retained | Usually requires archive/audit/producer republish |
New consumer | Subscription start per SDK/group mode | `auto.offset.reset` if no committed offset exists | Queue must exist/be bound before publish to receive copies |
DLQ | 5.x requires enabling retention/policy | App-specific retry topic/DLQ | DLX → DLQ with bindings and TTL/retry |
Primary goal | Business message processing | Replayable event history | Work queue orchestration/routing |

### 10.1. Kafka offset is not a business message ID

A Kafka record is identified at the log layer by **topic + partition + offset**. An offset **only has meaning within its partition** and is not an order ID. A consumer group commits offsets as its resume position; you cannot infer that offset 100 in partition A "occurred before" offset 99 in partition B.

### 10.2. Kafka retention differs from consumer offset retention

On **ApsaraMQ for Kafka Serverless** (per documentation dated 21/09/2026):

- Default message retention is **7 days**, configurable from **24 hours–365 days**.
- Default consumer offset retention is **7 days**, configurable from **24 hours–30 days**.

For some **reserved/VPC editions**, documentation describes a default message retention of **72 hours**, range **24–480 hours**, while offset retention may be 7 days. **These are two different product/instance groups**, not a contradiction: check the page for your exact edition, and do not assume `7 days` is the default for every Kafka instance on Alibaba Cloud.

If a consumer group stops long enough that its **offset expires**, restart behavior depends on `auto.offset.reset` and server-side offsets; if it defaults to `latest`, the consumer may **skip retained history**. If message retention is shorter than the outage duration, old records may already have been deleted by the broker even if offsets still exist.

### 10.3. Kafka disk pressure can shorten retention

ApsaraMQ for Kafka reserved edition docs note that when disk usage reaches a threshold (for example, **85%** depending on documented mode), the broker may delete **the earliest messages ahead of schedule** to protect the service. Therefore, `retention=72h` is not an unconditional guarantee that **every message stays for 72 hours even when disks fill up**. Monitor disk capacity, topic rate, replication factor, lag, and time-to-retention-loss.

### 10.4. Resetting offsets alters processed data, not just a metric

```text
Topic orders.events, partition 0:
  earliest retained offset:  500
  committed group offset:    900
  latest offset:           1.000

Lag ≈ 1.000 - 900 = 100 records.

Reset consumer group to offset 500:
  Can replay roughly 500 records.

Reset to latest 1.000:
  Skips unprocessed records 900..999.
```

Never use "reset to latest" just to clear red alerts on a dashboard if messages involve payments, ledgers, or inventory. Only do so when **the business owner accepts losing that work**, with a backup or compensation plan and an audit record.

### 10.5. RabbitMQ is not a long-term event store

Once a RabbitMQ queue ACKs a message, it is no longer in the queue for a new consumer to replay history like Kafka. To support compliance/replay:

- Send a copy to a **Kafka topic/OSS audit log** via a verified pipeline.
- Or store events in an **RDS outbox/event store**.
- Or create a dedicated consumer/archive queue **before** producers publish.

Do not leave an email queue backlogged for 30 days and treat it as a long-term audit system. Managed RabbitMQ has TTL/retention and limits by edition; check the product specs.

## 11. Delayed messages, TTL, and scheduling

### 11.1. Common scenarios

- Cancel an order if unpaid after 30 minutes.
- Send a reminder after two hours.
- Retry a webhook with 1-, 5-, and 30-minute backoff.
- Deliver scheduled notifications with correct time zone semantics.

### 11.2. RocketMQ 5.x delayed topics

RocketMQ 5.x has a dedicated **Delay** topic type; the producer sets a **delivery timestamp/delay** via supported SDK APIs. The message remains invisible to consumers until the scheduled delivery time. Requirements: **matching message type**, size, max delay horizon, and instance version. Do not send Delay messages into a Normal topic expecting the broker to accept them.

**Scheduling delay** is not a "millisecond-exact" contract: when brokers or consumers are overloaded or downstream fails, executing the business action can be delayed. For order expiry, the consumer must re-check **current RDS status/version** before canceling, to avoid canceling an order that was just paid during a race window.

### 11.3. RabbitMQ delayed exchange and TTL+DLX

Managed Alibaba Cloud RabbitMQ supports **`x-delayed-message` exchange** and delayed delivery based on supported instance features. Product benefits documentation describes delayed messages with second-level precision and maximum delay spans by edition (for example, up to **one day** in 2026 docs), though actual limits must be verified.

A common alternative is queue TTL + dead-letter exchange routing to a working queue upon expiration; this introduces differences in **head-of-line blocking**, TTL semantics, and DLQs. Do not assume the managed broker supports every plugin/extension of self-hosted RabbitMQ.

### 11.4. Kafka is not a native scheduler

Core Apache Kafka has no primitive to "hold a record for 30 minutes before letting a consumer read it" like delayed messages. You can build this with **stream processing timers, Flink, an external scheduler, or delay-logic retry topics**, but you must manage scheduling, checkpoints, and system time. If your workload is dominated by delayed business jobs, RocketMQ/RabbitMQ generally requires less code.

### 11.5. TTL does not equal an execution deadline

RabbitMQ **Message TTL** means the message expires **in the queue**; it may be dead-lettered or discarded, not necessarily "processed at TTL time." With RocketMQ Delay, the time a message becomes eligible for delivery also differs from when the business action finishes. Embed a **business deadline** inside the payload so the consumer can decide whether it is still valid.

## 12. Transactional messaging and the dual-write problem

### 12.1. The gap when writing to RDS and publishing independently

```mermaid
sequenceDiagram
    autonumber
    participant API as Spring Boot
    participant DB as RDS MySQL
    participant MQ as Message broker
    API->>DB: BEGIN, INSERT order, COMMIT
    DB-->>API: COMMIT OK
    API->>MQ: Publish OrderCreated
    MQ--xAPI: Network timeout
    Note over API,MQ: RDS committed, but the message may never reach the consumer
```

When the DB commits but publishing fails, the order exists yet fulfillment never receives the event. If you publish before the DB commits and the DB rolls back, an event may be emitted for an order **that does not exist**.

### 12.2. Transactional outbox is the portable choice

```mermaid
flowchart TB
    API["OrderService"]
    TX["RDS transaction"]
    ORDER["orders row"]
    OUT["outbox_events row"]
    RELAY["Outbox relay / CDC"]
    MQ["RocketMQ / Kafka / RabbitMQ"]
    CON["Consumer"]
    EFFECT["Idempotent business effect"]
    API --> TX --> ORDER
    TX --> OUT --> RELAY --> MQ --> CON --> EFFECT
```

In a single transaction, write **the order and the outbox event**; after commit, the relay publishes. The relay marks it sent only when the broker returns success. If the broker received it but the response was lost, the relay will resend a duplicate; the consumer needs idempotency. Outbox guarantees **not losing the intent to emit an event due to an app crash**, while requiring management of backlog, retention, retries, and per-aggregate ordering.

### 12.3. RocketMQ transactional message is a distinct capability

RocketMQ 5.x supports **Transaction messages** via a half-message flow, local transaction execution, commit/rollback decision, and transaction status check. This coordinates **message visibility** with local transaction status when the SDK and implementation are used properly.

However:

- It is **not a global XA/2PC transaction** across RDS, the broker, email services, and every party.
- The producer must implement an idempotent **local transaction and transaction checker**.
- When the broker queries status after a network timeout, the checker must determine the outcome from a **reliable data source**.
- Consumers can still receive duplicates and must process idempotently.
- The RocketMQ 5.x topic must have type **Transaction**.

For systems with multiple brokers or an existing RDS outbox, **outbox** is usually easier to keep portable; transactional messages are helpful when suited to the SDK/domain and the engineering team is ready to test all failure paths.

### 12.4. Kafka transactions do not cover an HTTP payment gateway

Kafka idempotent producers and transaction APIs can help **consume Kafka → produce Kafka** pipelines achieve exactly-once processing **within configured transaction and isolation scope**, but updating RDS or sending emails outside Kafka is **not included by default** in that transaction. Use RDS transactional outbox, inbox/dedup, sagas, or business compensation for multi-resource systems.

### 12.5. RabbitMQ publisher confirms and AMQP transactions

Publisher confirms verify that the broker accepted/persisted a publish per protocol semantics. AMQP transactions do not turn an RDS local transaction and a queue publish into a single atomic transaction. For RDS → RabbitMQ, **outbox** remains the safe pattern for workflows that cannot drop events.

## 13. Idempotent consumer, retries, and business state

### 13.1. Use a business event ID instead of a broker ID

Define an envelope:

```json
{
  "event_id": "evt-order-1001-v3",
  "event_type": "OrderStatusChanged",
  "schema_version": 2,
  "aggregate_type": "Order",
  "aggregate_id": "1001",
  "aggregate_version": 3,
  "occurred_at": "2026-11-29T04:00:00Z",
  "trace_id": "trace-synthetic-001",
  "data": {
    "status": "PAID",
    "amount_minor_units": 199900
  }
}
```

`event_id` is generated by the business producer/outbox and survives retries, DLQ forwarding, and broker migrations. Broker IDs, partition offsets, and receipt handles are transport metadata and **should not be used as system-wide uniqueness keys**.

### 13.2. Inbox/dedup in RDS

```sql
-- In the Inventory consumer's TEST DB; do not run on production.
CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(160) NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;
```

Idempotent processing flow:

1. Start a transaction in the consumer's DB.
2. Insert `(consumer_name, event_id)` into the inbox with a unique constraint.
3. On duplicate key, verify per protocol that this event was already processed successfully and do not repeat the side effect.
4. Update the inventory/order projection in **the same transaction**.
5. Commit the transaction, then ACK the message or commit the Kafka offset.

If the consumer sends emails via an external API outside the transaction, **an inbox table alone does not guarantee no duplicate emails**: crashing after the email succeeds but before the DB commit still causes a duplicate on retry. Use an idempotency token supported by the email/payment provider, or store a pending effect and implement reconciliation.

### 13.3. Check aggregate version for ordered workflows

```text
Stored order projection version = 2.
Incoming event version = 3:
  Apply if transition is valid -> version=3.

Incoming event version = 2:
  Duplicate or stale -> skip, ACK with audit.

Incoming event version = 5:
  Missing 3/4, out-of-order -> retry with limits / quarantine.
```

Do not rely solely on FIFO message groups or partition keys to guarantee valid business state. Events may be published out of order by producers, replayed, or migrated from an old broker; consumer-side version/invariant checks provide an additional layer of protection.

### 13.4. Poison message policy

```text
Transient network failure:
  Retry 3..5 times with bounded backoff.

Permanent parse/schema failure:
  DLQ/quarantine immediately with event_id, schema version.

Business precondition not met:
  Decide skip, compensating event, or manual investigation.

Repeated unknown outcome:
  Check transaction/business idempotency status before retry.
```

Retry counts are illustrative, not managed service defaults. If consumer workers perform excessive retries, an already failing downstream service can suffer **retry amplification**, prolonging the outage.

## 14. Throughput, partitions, groups, and capacity planning

### 14.1. Four quantities to calculate

| Quantity | Meaning | Common mistake |
|---|---|---|
**Messages/s** | Messages published/consumed per second | Counting only publishes and ignoring consumer fan-out |
**Bytes/s** | Total payload, headers, compression/network | A 1 KiB and a 1 MiB message have the same count TPS |
**Consumer processing time** | CPU/IO/downstream latency per message | A fast broker does not make RDS or HTTP APIs faster |
**Backlog + retention** | Queued messages and retention period | Setting retention shorter than outage/consumer catch-up time |

For example, an application producing **5,000 events/s**, average payload **2 KiB**, with **3 consumer groups**:

```text
Published event rate           = 5.000 msg/s
Average payload                = 2 KiB
Raw producer throughput        = 5.000 × 2 KiB
                               ≈ 9,77 MiB/s

Three independent groups:
  Logical receive attempts     ≈ 15.000 msg/s
  Raw receive throughput       ≈ 29,30 MiB/s

Before protocol overhead, compression, retries, replication,
storage indexes and internal system messages.
```

**Do not assume billing = 5,000 TPS**: RocketMQ specifications factor in send + receive and multipliers for message size/type; Kafka billing looks at throughput/disk/partitions; RabbitMQ Serverless bills according to the purchased instance's billing method.

### 14.2. RocketMQ capacity and TPS

Non-serverless RocketMQ 5.x has a **message TPS specification** and can enable **elastic TPS** on eligible editions; when exceeding thresholds without elastic headroom, requests can be **throttled**. Alibaba documentation notes **the server returns failures for requests exceeding quotas** rather than queueing them in the broker.

Therefore, producers must **retry with backoff**, bound internal queues, monitor publish failures, and retain events in an RDS outbox until accepted by the broker. Do not treat "managed auto-scaling" as meaning every burst is accepted without quotas.

RocketMQ 5.x topic/group/client quotas and TPS tiers are calculated by series/edition; default message size limits:

- Normal/FIFO message: **4 MB** per 5.x message documentation.
- Transactional/Delay message: **64 KB** default per 5.x documentation.

These are **product/version documentation benchmarks**; verify actual instance limits. Do not stuff a 10 MB image or entire order history JSON into one message; store content in OSS and send **a pointer plus checksum/version**.

### 14.3. Kafka partition budget

Kafka scales consumer parallelism within a group by **partition count**: with **8 partitions**, in principle at most about **8 consumers** in the same group have independent partition work at a time (excluding internal multi-threading). Spinning up 40 consumer instances **does not** turn an 8-partition topic into 40 parallel partitions.

```text
Topic: order.events (8 partitions)
Consumer Group analytics:
  4 consumers -> each consumer may get 2 partitions.
  8 consumers -> each consumer may get 1 partition.
  12 consumers -> 4 consumer instances may sit idle.

Actual assignment/rebalance depends on group protocol and partitions.
```

**More partitions are not always better**: many partitions increase metadata, connections, replication, rebalances, costs, and ordering complexity. Pay-as-you-go Alibaba Cloud Kafka has **partition quotas/costs** alongside disk and throughput; estimate beforehand.

### 14.4. RabbitMQ queues/channels and prefetch

RabbitMQ handles concurrency via **queues, channels, consumers, and prefetch**; one queue can serve multiple consumers (competing consumers), while exchange bindings fan out by business domain.

If a consumer calls a 200 ms API sequentially per message:

```text
Theoretical single-consumer throughput:
  1 / 0,2 s = 5 messages/s.

To reach 500 messages/s:
  Approximately 100 worker slots are needed if each slot processes sequentially.

However, downstream APIs, connection limits, CPU, and retries
can make actual throughput significantly lower.
```

Too high a `prefetch` holds many **unacknowledged** messages on one worker, increasing memory usage and prolonging redelivery if the worker dies. For heavy tasks, start with a small prefetch (e.g., 1–10 based on load testing) and tune; do not assume `prefetch=1000` is always better.

### 14.5. Backlog drain time

```text
Example:
  Inbound:  8.000 msg/s
  Consumers: 10.000 msg/s
  Backlog: 7.200.000 messages

Net drain = 10.000 - 8.000 = 2.000 msg/s.
Expected drain ≈ 7.200.000 / 2.000
               = 3.600 seconds = 1 hour.
```

This is a **simple approximation**; message sizes, hot partitions, delays, failure retries, and downstream load can change throughput. If consumer capacity is **≤ inbound**, the backlog will not shrink even if all workers show "Healthy."

## 15. Data streaming and reprocessing: Kafka's real advantage

### 15.1. One log, multiple pipelines

```mermaid
flowchart TB
    API["Spring Boot / CDC source"]
    K["Kafka Topic: orders.events<br/>partitioned log + retention"]
    F["Flink / fraud rules"]
    LAKE["OSS / data lake ETL"]
    M["Materialized read model"]
    REP["New consumer group replay past offsets"]
    API --> K
    K --> F
    K --> LAKE
    K --> M
    K --> REP
```

All groups can consume the same records at their own pace. When the Finance team fixes a refund calculation bug, they can create a group or replay **within retention** to rebuild the Gold table without requiring the producer to resend.

### 15.2. Kafka retention is not an infinite archive

For example, with **5,000 msg/s × 2 KiB/message × 72 hours**, raw payload only:

```text
5.000 × 2.048 bytes × 72 × 3.600 seconds
= 2.654.208.000.000 bytes
≈ 2,41 TiB of logical data

Excluding replication, log indexes, partitions, protocol overhead,
and consumer re-fetch/network.
```

If the broker keeps **3 replicas**, required storage before compression/overhead can be significantly larger than logical data depending on architecture. And with 5 consumer groups, **network/read load** increases; adding groups is not free.

### 15.3. Kafka log compaction differs from delete retention

Kafka can support **log compaction** by key on eligible topics/storage modes, keeping the latest value per key during compaction rather than retaining every event by time retention. This is useful for a **latest-state changelog**, but **unsuitable if a full audit of every state transition is required**.

Alibaba Cloud docs distinguish **Delete** and **Compact** cleanup policies under **Local Storage/Professional Edition** and supported resources. Do not choose compact and claim "every historical event can still be replayed"; compaction can remove older records for the same key.

### 15.4. Consumer offsets and correctness

Spring Kafka can run auto-commit or manual ACK. For critical consumers:

1. Poll records from assigned partitions.
2. Execute the business transaction + idempotency.
3. Commit offsets only once the corresponding records are safely processed.
4. During rebalances, ensure in-flight work/commit logic does not break ordering or double-write.

If an app processes records in parallel and commits **the highest offset** before lower offsets finish, a crash will **skip** unfinished work. That is an application bug, not a Kafka broker bug.

### 15.5. Do not use RabbitMQ task queues as an event log in place of Kafka without an archive

If the primary requirement is **"a week later, spin up a new consumer group to re-read all events,"** Kafka is a better fit. RabbitMQ can do real-time fan-out, but ACKed queue copies are deleted, so replay requires designing an **audit sink/archival queue/OSS/RDS event store**.

## 16. Exchange routing and task queues: RabbitMQ's strength

### 16.1. Four fundamental exchanges

| Exchange | Matching | Example |
|---|---|---|
`direct` | Routing key **exact match** to binding | `mail.high` to priority queue |
`topic` | Wildcard segments `*`/`#` | `order.*`, `order.#` |
`fanout` | Broadcast to all bound queues | Refresh caches across services |
`headers` | Header-value predicates | Route by language/tenant/class |

Managed RabbitMQ also supports `x-delayed-message` and `x-consistent-hash` exchanges per documentation/edition. Verify availability and library compatibility before deploying.

### 16.2. Fan-out from one event to multiple queues

```mermaid
flowchart LR
    P["Producer publishes order.paid"]
    EX["Topic Exchange: commerce.events"]
    E["Queue: email.q<br/>binding order.paid"]
    L["Queue: loyalty.q<br/>binding order.*"]
    F["Queue: fulfillment.q<br/>binding order.paid"]
    P --> EX
    EX --> E
    EX --> L
    EX --> F
```

Three consumers on **the same queue** do not receive three independent event copies; they **compete for work from that queue**. To ensure three business services all receive events, use **three queues** with corresponding bindings. Each queue has its own backlog, TTL, ACK, DLX, and consumer capacity.

### 16.3. Publisher confirms and mandatory returns

Producers need **publisher confirms** enabled to know whether the broker accepted a message. However, if an exchange has no matching binding, publishing to the exchange can succeed with no queue receiving the message. With AMQP you can use **mandatory publishing/returns** to detect unroutable messages depending on library/config.

In Spring AMQP, use `RabbitTemplate` with **publisher-confirm-type=correlated** and **publisher-returns=true**, along with callbacks to handle failures; never treat a normal return from `convertAndSend` as proof the message reached the right queue and finished processing.

### 16.4. Queue durability ≠ message persistence ≠ business idempotency

- A `durable` queue/exchange means the resource survives broker restarts per semantics.
- Persistent delivery mode requests the broker to persist messages under product conditions.
- Publisher confirm verifies the publish at the broker/protocol boundary.
- Consumer ACK indicates processing was marked successful.
- **None of these automatically guarantee exactly-once business side effects**.

### 16.5. Vhost is a logical boundary, not account isolation

ApsaraMQ RabbitMQ uses **vhosts** to namespace exchanges, queues, and bindings. Separate vhosts can isolate ACLs and resource names, yet still share managed instance resources and cost limits; production and dev with differing sensitivity should consider **separate instances**.

## 17. RocketMQ message types and topic design

### 17.1. Normal

Suitable for notification events, async tasks, and standard fan-out without FIFO/delay/transaction semantics.

### 17.2. FIFO

When order state transitions must follow order, create a **FIFO** topic and set **message group = orderId**. All events for the same order ID must be sent in the right business sequence, and consumers must not process the same message group concurrently in a way that breaks order.

### 17.3. Delay

Create a **Delay** topic for reminders or timeouts; pass the delivery timestamp via SDK. Do not confuse the delay message type with TTL expiry or retry backoff.

### 17.4. Transaction

Create a **Transaction** topic when using a producer local transaction checker and 5.x transaction message capabilities. This is a separate contract; never mix it with Normal/Delay/FIFO in the same topic.

### 17.5. Topic naming convention example

```text
commerce-order-events-normal-v1
commerce-order-state-fifo-v1
commerce-order-expiry-delay-v1
commerce-order-tx-transaction-v1

Consumer groups:
  fulfillment-service-v1
  billing-reconciler-v1
  notification-service-v1
```

Names should convey **domain + event/message purpose + type + version**. Respect managed RocketMQ naming constraints and per-instance quotas. RocketMQ 5.x **does not auto-create topics**, including DLQ topics; provision via IaC/console/API and verify permissions before deployment.

### 17.6. Subscriber filters/tags

RocketMQ supports tag/SQL expression filtering depending on capabilities, but you must govern **subscription consistency** among consumers in the same group; if consumers in the same group subscribe to different tags arbitrarily, messages may be lost or distributed unevenly. Kafka filters at the consumer/stream job; RabbitMQ filters via exchange bindings before the queue.

## 18. Security and access control on Alibaba Cloud

### 18.1. Three-layer model

| Layer | Controls | Warning |
|---|---|---|
Cloud control plane | RAM roles/policies to create/edit instances, topics, groups, queues | Cloud admin does not replace application auth |
Messaging data plane | SDK authentication/ACL, producer/consumer permissions | Permission to publish topic A does not grant consume on topic B |
Network/transit | VPC/private endpoints, security groups/allowlists, TLS/SASL per edition | A private VPC does not automatically encrypt every connection |

**Do not mix RAM console/API permissions with client credentials.** RocketMQ 5.x, Kafka, and RabbitMQ have distinct SDK/protocol mechanisms for publish/subscribe permissions; configure according to each product's docs. Never hardcode long-lived AccessKeys in `application.yml`.

### 18.2. RocketMQ

The RocketMQ 5.x gRPC SDK is recommended by Alibaba for 5.x, using instance endpoints and session/auth. RAM policy/STS credential modes depend on SDK, roles, and feature support; prefer RAM roles/temporary credentials on ECS/ACK when supported by the service identity. Grant only needed topic publish and group consume permissions; never use cloud account owner access keys.

### 18.3. Kafka

Kafka clients use bootstrap servers and protocols such as **PLAINTEXT, SASL_PLAINTEXT, SSL, SASL_SSL** depending on endpoint/ACL/TLS support. Do not set `security.protocol=SASL_SSL` if the instance has not enabled SASL/TLS; likewise, never downgrade TLS to PLAINTEXT to work around auth errors over the public Internet.

ApsaraMQ for Kafka docs note that **ACLs may depend on Professional/Serverless editions**, and some VPC transmission encryption is only available with ACL enabled. Obtain network config, Kafka version, and SASL mechanism/JAAS from the instance Console.

### 18.4. RabbitMQ

Managed RabbitMQ supports **AMQP 0-9-1** with username/password issued via Console or RAM-role SDK mechanisms depending on identity. Vhost namespaces, exchange/queue permissions, and client auth differ from Kafka SASL. TLS and whitelists/PrivateLink depend on instance edition; do not assume all AMQP clients use TLS without enabling the SSL port and certificate validation.

### 18.5. Secrets and auditing

- Store client credentials in **KMS Secrets Manager** or an approved secret store.
- Use VPC/private endpoints whenever possible; restrict public access.
- Rotate secrets/certificates per process and test client reconnect and graceful shutdown.
- Do not log payloads containing PII, JWTs, raw AccessKeys, or payment data in broker console test logs.
- Enable ActionTrail/cloud logs for control-plane changes and monitor auth failures.
- Isolate dev/test/prod **by instance or principal**; never let test workers subscribe to production financial topics.
- For data residency, pick regions/zones and DR/cross-region replication per compliance; broker HA alone does not guarantee recovery if an entire region fails.

## 19. Message schema, versioning, and data governance

### 19.1. Minimum metadata per event

| Field | Purpose |
|---|---|
`event_id` | Deduplication across brokers/retries |
`event_type` | Consumer dispatch and contract |
`schema_version` | Compatible payload deserialization |
`aggregate_id` | FIFO group/Kafka key/routing |
`aggregate_version` | Monotonic business order and stale-event detection |
`occurred_at` | Business event time |
`trace_id / correlation_id` | Distributed tracing |
`source_service` | Ownership/audit |
`data` | Minimal business payload |

### 19.2. Schema changes are more than renaming JSON fields

For example, adding a nullable `currency` field may be backward-compatible; changing `amount_minor_units` from integer to string or from gross to net is a breaking change even with the same field name. Establish a policy:

- Producers do not remove old fields before consumers are ready.
- Consumers accept new optional fields and handle unknown fields per contract.
- Keep `schema-version` in message payload/headers and documentation.
- Test old/new versions across deployments.
- Data in Kafka retention **still uses old schemas** even after new app versions deploy.
- DLQ replays days later may contain schemas from previous releases.

### 19.3. Do not send large or sensitive data directly

For product images, PDF invoices, or large log dumps:

```json
{
  "event_id": "evt-image-1001",
  "object_uri": "oss://shop-lab-bucket/uploads/order-1001.png",
  "checksum_sha256": "synthetic-hash",
  "schema_version": 1
}
```

Consumers use the OSS SDK/STS role with required permissions and verify the checksum/content type; the payload need not carry binary files. Never put permanent public signed URLs or passwords into events; OSS permissions and message retention are two separate security boundaries.

## 20. Integrating Spring Boot with Kafka, RabbitMQ, and RocketMQ

The examples below target **Spring Boot 3.x** with Java 17+, using a **test** instance and endpoints provided by the Alibaba Cloud Console. These are code-structure guides, not three complete deployable applications. To run them, add instance-specific authentication/TLS settings, serialization/schemas, health checks, retries, transactions, logging, dependency versions, and bean wiring.

### 20.1. Spring Kafka: dependency

```xml
<!-- Minimal POM; versions managed by Spring Boot dependency management. -->
<dependency>
    <groupId>org.springframework.kafka</groupId>
    <artifactId>spring-kafka</artifactId>
</dependency>
```

Spring Kafka uses the standard Kafka client; you do not need to rewrite the whole app with a proprietary SDK just because the broker runs on Alibaba Cloud.

### 20.2. Spring Kafka: broker connection configuration

```yaml
# application.yml — sample for a TEST instance; security parameters are illustrative.
spring:
  kafka:
    bootstrap-servers: ${KAFKA_BOOTSTRAP_SERVERS}
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
      acks: all
      properties:
        enable.idempotence: true
    consumer:
      group-id: order-analytics-test
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      enable-auto-commit: false
      auto-offset-reset: earliest
    listener:
      ack-mode: manual_immediate
```

**TLS/SASL is not configured above**; add `security.protocol`, SASL mechanism, and JAAS/truststore matching your exact endpoint/edition, pulling secrets from a secret manager. `auto-offset-reset=earliest` **only applies when a group has no committed offset or an invalid offset**, and does not automatically rewind an active group.

### 20.3. Spring Kafka: producer and consumer with manual ACK

```java
// Spring Kafka API SAMPLE; requires project-specific imports and beans/configs.
@Service
public class OrderEventPublisher {
    private final KafkaTemplate<String, String> kafkaTemplate;

    public OrderEventPublisher(KafkaTemplate<String, String> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(String orderId, String eventJson) {
        // Async send: caller must handle actual future success/failure.
        kafkaTemplate.send("orders.events", orderId, eventJson)
            .whenComplete((result, ex) -> {
                if (ex != null) {
                    // Do not mark outbox SENT; retry with backoff.
                    log.error("Kafka publish failed", ex);
                } else {
                    // Mark outbox SENT only per transaction/repository policy.
                    log.info("Kafka record acknowledged");
                }
            });
    }
}
```

Consumer example:

```java
// Illustrates processing/ACK only; must define OrderEvent, handler, and errors.
@Component
public class OrderAnalyticsConsumer {
    private final OrderEventService service;

    public OrderAnalyticsConsumer(OrderEventService service) {
        this.service = service;
    }

    @KafkaListener(topics = "orders.events", groupId = "order-analytics-test")
    public void onEvent(
            ConsumerRecord<String, String> record,
            Acknowledgment acknowledgment) {
        // Business transaction + dedup by event_id inside this method.
        service.processIdempotently(record.value());
        acknowledgment.acknowledge();
    }
}
```

**Do not call `acknowledge()` in `finally` if processing failed.** On errors, let a configured Spring Kafka error handler perform bounded retry/DLT; tune `DefaultErrorHandler`/`DeadLetterPublishingRecoverer` to avoid infinite retries on poison events and commit offsets only when safe. When processing records concurrently, protect offset order.

### 20.4. Spring AMQP: dependency

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

### 20.5. Spring AMQP: connection and consumer

```yaml
spring:
  rabbitmq:
    host: ${AMQP_VPC_HOST}
    port: 5672
    username: ${AMQP_USERNAME}
    password: ${AMQP_PASSWORD}
    virtual-host: commerce-lab
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 5
        concurrency: 2
        max-concurrency: 8
    publisher-confirm-type: correlated
    publisher-returns: true
```

The snippet above illustrates the **non-TLS default port** without SSL settings. **Do not use as-is over the Internet.** For instances requiring TLS, enable `spring.rabbitmq.ssl.enabled=true` with the proper TLS port and truststore/certificate validation from the console—do not just pick a random port.

```java
// Spring AMQP SAMPLE: manual ack after business transaction.
@Component
public class MailQueueWorker {
    private final MailJobService service;

    public MailQueueWorker(MailJobService service) {
        this.service = service;
    }

    @RabbitListener(queues = "mail.jobs")
    public void consume(
            String body,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag)
            throws IOException {
        try {
            service.processIdempotently(body);
            channel.basicAck(deliveryTag, false);
        } catch (PermanentMessageException ex) {
            // Only if DLX is properly bound; do not create an infinite loop.
            channel.basicNack(deliveryTag, false, false);
        } catch (TransientMessageException ex) {
            // In production, let a delayed retry policy handle this;
            // continuous requeue=true can trigger a retry storm.
            channel.basicNack(deliveryTag, false, false);
        }
    }
}
```

The code above **routes transient failures to DLX too** to prevent immediate requeue storms; a production system typically uses a **delayed retry queue** or **managed queue retry policy** to retry transient errors rather than dead-lettering immediately. Ensure exception classes, DLX bindings, retry routes, callbacks, and channel handling are implemented and tested. If DLX is not configured, `requeue=false` can discard messages.

### 20.6. Spring AMQP producer with routing key

```java
// RabbitTemplate bean configured with publisher confirms and returns.
@Service
public class MailJobPublisher {
    private final RabbitTemplate rabbitTemplate;

    public MailJobPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String jsonPayload) {
        rabbitTemplate.convertAndSend(
            "commerce.events",
            "mail.send",
            jsonPayload);
        // Do not treat normal return as delivery success:
        // handle confirm/return callbacks and outbox status.
    }
}
```

**Exchange + queue + binding must exist in the right vhost.** They can be declared via Console or Spring AMQP beans/IaC per environment; on managed Alibaba Cloud, check resource declaration restrictions and RAM/AMQP permissions before letting the app auto-declare.

### 20.7. RocketMQ 5.x gRPC SDK: what needs configuration

RocketMQ 5.x prefers the **RocketMQ 5.x gRPC Java SDK** recommended by Alibaba Cloud; do not use 4.x `DefaultMQProducer` examples against 5.x topics without verifying protocol/compatibility.

```java
// PSEUDOCODE illustrating 5.x API; jar version/imports/credential
// provider must come from the instance's RocketMQ SDK reference.
ClientServiceProvider provider = ClientServiceProvider.loadService();

ClientConfiguration clientConfig = ClientConfiguration.newBuilder()
    .setEndpoints("<ROCKETMQ_5X_ENDPOINT>")
    .setCredentialProvider(credentialProviderForThisInstance)
    .build();

Producer producer = provider.newProducerBuilder()
    .setClientConfiguration(clientConfig)
    .setTopics("commerce-order-events-normal-v1")
    .build();

Message message = provider.newMessageBuilder()
    .setTopic("commerce-order-events-normal-v1")
    .setKeys("evt-order-1001-v3")
    .setBody(eventJson.getBytes(StandardCharsets.UTF_8))
    .build();

SendReceipt receipt = producer.send(message);
producer.close();
```

In a Spring Boot app, **the Producer should be a shared bean closed on shutdown**, not created/closed per HTTP request like this condensed snippet. To send FIFO, set a `message group` and use a FIFO topic; to send Delay, set a delivery timestamp and use a Delay topic; to use Transactions, implement a transaction checker and use a Transaction topic. Method names and credential APIs can vary by SDK version, so do not treat this pseudocode as runnable without adding dependencies and config.

### 20.8. RocketMQ 5.x consumer: ACK only after safe processing

```java
// PSEUDOCODE outlining 5.x callback/consume result handling.
MessageListener listener = view -> {
    try {
        orderService.processIdempotently(
            StandardCharsets.UTF_8.decode(view.getBody()).toString());
        return ConsumeResult.SUCCESS;
    } catch (Exception ex) {
        // Broker retry policy handles retries; after max retries moves to DLQ
        // only when dead-letter retention is configured.
        return ConsumeResult.FAILURE;
    }
};
```

In a real implementation, verify `MessageView.getBody`, buffer/charset, SDK listener API, consumer group, subscription expressions/filters, queue/FIFO handling, concurrency, and recovery. **Never return ACK SUCCESS if the RDS write rolled back or a downstream side effect is still uncertain.**

### 20.9. Spring Cloud Alibaba RocketMQ and 4.x APIs

Some tutorials use the Spring Cloud Alibaba RocketMQ starter with `RocketMQTemplate` and `@RocketMQMessageListener`, but **4.x vs 5.x** compatibility and dependencies can differ substantially. Before choosing:

1. Check whether the instance is RocketMQ 5.x or 4.x.
2. Check SDK/protocol (5.x gRPC vs legacy TCP).
3. Check starter/client dependency version compatibility with the broker.
4. Check actual FIFO/Delay/Transaction message APIs.
5. Run integration tests against an Alibaba Cloud **test instance**, not just a mocked Producer.

Do not "just import RocketMQTemplate" and claim full 5.x feature support.

## 21. Service selection table by concrete scenario

| Requirement | Preferred choice | Why | When to choose differently |
|---|---|---|---|
Send email, webhooks, resize images | **RabbitMQ** | Task queues, routing keys, manual ACK, DLX | RocketMQ if already standardized and strong delay is needed |
Checkout needing delayed timeout and per-order FIFO | **RocketMQ 5.x** | Delay/FIFO message types | RabbitMQ with tested queue/delay/ordering design |
Create 10 consumer groups reading 7-day history | **Kafka** | Offset/replay within retention | RocketMQ if only online fan-out with small retention scope |
Clickstream 100,000 events/s, Flink analytics | **Kafka** | Partitioned log + streaming ecosystem | RocketMQ with matching Flink connector and no long-term replay |
Fan-out by exact headers/routes | **RabbitMQ** | Flexible exchange bindings | RocketMQ tags/filters if rules are simple |
MySQL CDC → data lake/analytics | **Kafka** or DTS/Flink by pipeline | Event log, replay, connectors | If managed one-way DTS sync directly meets needs |
Order state workflow needing FIFO and managed retries | **RocketMQ** | Message group/FIFO, consumer retries | Kafka ordered partitions when replay/log is strongly required |
Multi-tenant per-tenant queue routing | **RabbitMQ** | Exchanges/queues/vhosts | Many queues require strict quota/cost governance |
Transactional message producer with checker | **RocketMQ 5.x** | Native transaction message | Outbox with Kafka/RabbitMQ or any broker |
Re-read 30 days of events to fix reports | **Kafka** with retention/storage sizing | Core log replay | OSS/RDS event store if retention is too long/costly |
Short-term business event fan-out | **RocketMQ or RabbitMQ** | Depends on routing/order/delay | Kafka when independent log replay is required |
System-wide strict global ordering | **No broker is a "free" solution** | Throughput/availability trade-off | Single-writer + total order sequencer if mandatory |

### 21.1. 7-question decision process

1. Is the message a **command** or an **event**? If a command needs varied routing, RabbitMQ is worth considering.
2. Do you need **historical replay and multiple consumer groups** over many days? If yes, prefer Kafka.
3. Do you need **native FIFO/delay/transactional message types**? If yes, consider RocketMQ 5.x.
4. How **strict is the ordering scope**: per order/customer, per partition, or system-wide? Verify failover behavior.
5. When a consumer fails 20 times, **where does the message go**? In RocketMQ 5.x enable DLQ retention; in RabbitMQ configure DLX; in Kafka build a DLT handler.
6. What is the load SLO in **send TPS + receive TPS + bytes/s + consumer backlog**? Check edition quotas and billing.
7. What SDK, monitoring, and security tooling does the team already run? Avoid adding another broker just to save 10 lines of code.

### 21.2. Architecture Decision Record (ADR) template

```text
Title: Broker for order fulfillment notifications
Business owner: Commerce / Fulfillment
Candidates: RocketMQ 5.x, Kafka, RabbitMQ
Must-have:
  - Per-order state ordering
  - Delay cancel-unpaid-order up to 30 min
  - Bounded retry + observable DLQ
  - p99 processing latency < 5 sec for normal events
Nice-to-have:
  - Replay 7 days of full event history
  - Open-source client portability
Decision:
  - Candidate & edition:
  - Trade-offs:
  - Failure modes:
  - Security controls:
  - Capacity/cost:
  - Migration & rollback:
  - Validation evidence:
```

Architects should record the **version/edition/region and benchmark evidence**; an ADR with just one line saying "chose Kafka for high throughput" is insufficient.

## 22. High availability, disaster recovery, and failure semantics

### 22.1. A managed broker does not equal end-to-end availability

Alibaba Cloud offers managed messaging services with multiple replicas and multi-zone/HA features by edition. Yet an instance meeting a high SLA still does not guarantee business execution always succeeds:

```mermaid
flowchart LR
    API["API Producer"]
    DNS["Endpoint / routing"]
    BROKER["Managed ApsaraMQ instance"]
    CON["ACK Consumer"]
    DB["RDS / downstream API"]
    API --> DNS --> BROKER --> CON --> DB
```

Every edge can fail: network partitions, DNS resolution failures, expired tokens, producer timeouts, consumer crashes, overloaded DBs. SLOs should measure **"event emitted to business effect completed,"** not just broker `PublishSuccess`.

### 22.2. Failure scenarios

| Event | What happens | Defense |
|---|---|---|
Broker unavailable for 20 seconds | Producer publish fails/times out | RDS outbox, retry/backoff, no duplicates |
Network loss after broker ACK | Producer does not know publish outcome | Retry with stable business event ID |
Consumer crashes after RDS commit before ACK | Message redelivered | Inbox/unique constraint/idempotent apply |
Consumer slows down for several minutes | Backlog/lag grows | Scale by partitions/queue throughput and downstream quotas |
Downstream RDS outage | Retry storm/poison pileup | Circuit breaker, DLQ, controlled pause/resume |
One availability zone fails | Broker may fail over/degrade partially | Verify edition/multi-zone, reconnect/rebalance |
Entire region outage | Endpoint lost | Cross-region backup/replication plan, RPO/RTO, manual/automated failover |
Credential rotation/revocation | Client auth errors | Secret rotation rollout + readiness checks |
Breaking schema change | Old events fail to parse | Backward-compatible consumers/DLQ replay |
Message retention expired | Consumer can no longer replay | OSS archive/rebuild + lag alerts |

### 22.3. Cross-region failover is not automatic for every product

For RocketMQ/Kafka/RabbitMQ, cross-region sync/migration and DR capabilities vary by edition. If **RPO=0** or zero duplicate processing across regions is required, verify **data replication semantics, offset/message-group preservation, client switchover, and conflicting writers**. Never claim "multi-zone broker survives an entire region outage."

### 22.4. When switching instances, business event ID is the foundation

If producers republish un-ACKed events to a standby instance, those events may already have been processed on the primary instance before the outage. Use an **unchanged event ID** so consumers on the new instance do not create duplicate side effects. Check **group/offset/subscription transfer, DLQ, and pending delayed messages**; do not just update DNS.

### 22.5. Graceful shutdown for Spring Boot workers

When an ACK Pod receives SIGTERM:

1. Stop accepting new messages/HTTP traffic per framework lifecycle.
2. Wait for in-flight business operations to complete within a bounded grace period.
3. ACK/commit offsets for safely processed records.
4. Do not prematurely ACK unfinished work; accept redelivery and rely on idempotency.
5. Close client connections cleanly and observe rebalances and retries.

With Kafka, consumer group rebalances during Pod scaling can temporarily reduce throughput. With RabbitMQ, unacked deliveries on a closed connection can be redelivered. With RocketMQ 5.x, inflight messages follow their own retry/visibility semantics. Test failure injection **in a test environment**.

## 23. Monitoring and alerting: which metric for which broker?

### 23.1. SLOs must include both broker and business metrics

| SLI | Question | Example reference target |
|---|---|---|
Publish success rate | How many events were acknowledged by the broker? | E.g. ≥99.9% by criticality |
Publish latency p95/p99 | How long does the producer wait on the broker? | Per API SLO |
Consumer processing success | Messages passing business handler successfully? | Per domain |
End-to-end event age | Source commit → business action done | 5 seconds for notifications |
Backlog/time-to-drain | Is backlog growing faster than processing? | Must not exceed retention/deadline |
Retry/DLQ rate | Repeated errors or poison events? | DLQ must alert by severity |
Message schema errors | Did a new producer version break the contract? | Never silently discard |
Auth/network errors | TLS/STS/ACL/route failures? | Alert early |
Cost per processed event | Broker + compute + downstream cost | Within budget |

Numeric targets are **practice assumptions**, not Alibaba Cloud SLAs. For inventory/payment workflows, looking only at broker p99 without measuring errors/idempotency is incomplete.

### 23.2. RocketMQ metrics

RocketMQ 5.x dashboard documentation lists:

- Topic message sending TPS/success/latency.
- Consumer group **queueing latency** and **consumer lag latency**, both measuring time from ready/oldest pending message per definition.
- **Dead-letter messages/min**, e.g., `rocketmq_send_to_dlq_messages`.
- Message storage size, instance API requests/replies, and quotas/throttling.
- Online consumer clients, pending/inflight counts, and retry rates by edition.

**Do not confuse "queueing latency" with total business processing latency**; a consumer might receive messages quickly yet spend 30 seconds calling downstream RDS. Also, a DLQ count of 0 **does not prove no messages were dropped** if RocketMQ 5.x dead-letter retention is disabled; check the retry exhaustion policy.

### 23.3. Kafka metrics

ApsaraMQ for Kafka CloudMonitor supports:

- `message_accumulation` by consumer group and topic/partition.
- `instance_disk_capacity`, with early warnings before reaching thresholds that affect retention.
- Instance input/output B/s, network, partition usage, throttling.
- Consumer connection state, rebalance rate, committed offsets, lag.

CloudMonitor docs dated 21/09/2026 note that metrics are based on **committed offsets** and may lag by ~1 minute; if consumers **fail to commit** or commit incorrectly, dashboard lag can **differ substantially from what the app actually processed**. Combine app-level `lastProcessedEventTime`/`processed_event_count` with Kafka group committed offsets to detect discrepancies.

### 23.4. RabbitMQ metrics

Per RabbitMQ Queue/Monitoring docs, watch:

- Ready messages, unacked messages, queue total length.
- Publish/deliver/ACK/NACK/reject rates.
- Consumer count, channel/connection count, connection churn.
- Message retry attempts, dead-letter exchanges/queues.
- Queue backlog age, consumer processing latency, and routing failures.
- Quota/TPS throttling, EIP/VPC networking, and auth errors.

A queue showing `ready=0` but `unacked=100000` **does not mean all jobs are done**; workers may have prefetched many messages and hung. Distinguish messages **not yet delivered** from **delivered but unACKed**.

### 23.5. Sample alert rules

```text
High severity:
  Payment/order consumer DLQ > 0,
  event end-to-end lag > business SLO,
  consumer cannot commit DB transaction,
  unexpected broker auth revocation,
  Kafka retention at risk / disk critical.

Medium severity:
  Backlog increasing for > 10 minutes,
  RocketMQ throttled send attempts > baseline,
  RabbitMQ unacked messages rising,
  Consumer rebalance/reconnect rate spike,
  Kafka partition utilization > planned capacity.

Cost/operation:
  Instance deployed but unused for > owner review window,
  Message retention and storage exceed forecast.
```

**Thresholds like 10 minutes are examples**; tune to your system. A marketing email queue might tolerate a 2-hour delay; an inventory update queue cannot.

## 24. Cost: compare by actual volume, not single-instance price

### 24.1. Bill components by service

| Product | Billing models in 2026 docs | Line items to calculate |
|---|---|---|
**RocketMQ 5.x** | Non-Serverless subscription/pay-as-you-go; Serverless shared/dedicated pay-as-you-go | Messaging TPS, instance compute, storage, topics/groups, network, elastic TPS by series |
**Kafka** | Reserved/pay-as-you-go and Serverless by edition | Traffic/throughput spec, disk, partition count, network/EIP |
**RabbitMQ** | Subscription Enterprise/Platinum; Serverless pay-by-request or provisioned+elastic | Messaging requests/TPS, provisioned capacity, connections, queues, network/edition |

RabbitMQ docs (02/06/2026) and Kafka docs (09/07/2026) describe multiple billing forms; **do not apply one price table across all editions**. RocketMQ (28/08/2026) separates **Serverless** and **non-Serverless**, with different TPS/request billing.

### 24.2. Fan-out multiplies the bill

Suppose **10,000 messages/s** with **5 independent consumer groups**:

```text
Producer sends:    10.000 messages/s
Logical receives:  50.000 messages/s (if all groups receive all messages)
Total send + receive attempts:
                   60.000 requests/s before retries
```

With RocketMQ, TPS calculation applies multipliers for **message size/advanced type** and series; with Kafka, fan-out increases read throughput/network/consumer compute, without necessarily billing per receive operation; with RabbitMQ, multiple queues/ACKs tie into request metering. **Do not apply one generic ×6 formula and call it the bill for all three**.

### 24.3. Kafka storage + retention impact

Keeping 7-day retention instead of 1-day nearly increases required log capacity by 7× at steady traffic, **before compression/replicas/compaction**. If a new consumer only ever needs 3 hours of replay yet you retain 90 days, paying for storage may not add business value. If compliance requires 1-year retention, archiving audit copies to OSS/warehouse can make more sense than keeping hot Kafka logs for 1 year, depending on replay needs.

### 24.4. RocketMQ elastic TPS and capacity

Some RocketMQ instance tiers allow **elastic TPS**; documentation notes overage above base TPS can be billed at **the highest excess TPS in an hourly billing cycle**. Even a very short burst can affect that hour's cost. For flash-sale workloads:

- Measure peak TPS instead of just average.
- Account for publish + consume traffic and type multipliers.
- Buffer producer retries when throttled.
- If base TPS is exceeded regularly, consider upgrading instance spec/tier rather than paying continuous elastic surcharges.

### 24.5. RabbitMQ request billing cannot be estimated from business order count alone

One order may emit 1 business event, yet RabbitMQ routes it to 3 queues and each queue incurs ACK/NACK/retry operations. A retry storm multiplies operations and downstream compute. Measure **per-exchange/queue operations** per edition and how the product converts them to request units, rather than just counting `OrderCreated`.

### 24.6. Cost of ownership

```text
Messaging TCO =
  Broker instance / TPS / partition / request charges
  + Storage retention and replication
  + Network/public endpoint/EIP where applicable
  + App producers/consumers CPU/RAM/pod autoscaling
  + RDS/OSS/third-party side effects
  + Monitoring, SLS/ARMS logs, traces, DLQ archives
  + Migration, DR testing and on-call operations.
```

A broker with a lower monthly fee that forces your team to build custom replay/DLQ/transaction orchestration can have a **higher TCO** than a better-fitting managed solution. Conversely, running all three products just for "best of breed" significantly increases security and operational complexity.

## 25. Production rollout and controlled change process

### 25.1. Resource preflight

1. Choose **region/edition/instance type** meeting SLA, retention, network, and quota requirements.
2. Document **topic/exchange/queue/consumer group taxonomy** and owners.
3. Establish producer/consumer identities and **least-privilege permissions**.
4. Configure TLS/SASL/AMQP credentials, KMS secrets, and VPC/SG/PrivateLink where applicable.
5. Define message schema, max size, event IDs, producer retries, and idempotency.
6. Define retry/DLQ/dead-letter retention and reprocessing owners.
7. Configure metrics/alerts **before** opening consumer traffic.
8. Forecast QPS/TPS, bytes/s, partitions/queues, retention, fan-out, and billing.
9. Use IaC/ROS/Terraform where supported by resource providers to prevent staging/prod drift.
10. Plan resource cleanup, credential rotation, and incident runbooks.

### 25.2. Canary producer/consumer

```mermaid
flowchart TD
    A["Provision test broker + ACL"]
    B["Publish synthetic events"]
    C["Start test consumer group/queue"]
    D["Validate ACK/idempotency/order"]
    E["Inject timeout/retry/DLQ scenario"]
    F{"SLOs and recovery met?"}
    G["Canary 1-5% business events"]
    R["Rollback / fix configuration"]
    H["Expand traffic + monitor"]
    A --> B --> C --> D --> E --> F
    F -- "Pass" --> G --> H
    F -- "No" --> R --> D
```

**Use synthetic or approved data only**; never run fault injection against production/payment queues. Producers should have an outbox so **canary failures do not lose business events**.

### 25.3. Do not create a DLQ for the first time after an incident

When poison messages arrive, teams need DLQs and alerts **already in place**. With RocketMQ 5.x, create the DLQ topic and enable retention **before traffic**. With RabbitMQ, declare the dead-letter exchange + queue + binding and policy. With Kafka, create retry/DLT topics, error handlers, and permissions upfront.

### 25.4. Schema releases and consumer deployments

A **consumer-first** rollout usually lowers risk:

1. Consumers support both old and new schemas.
2. Deploy updated consumers and monitor metrics.
3. Producer starts emitting the new versioned schema.
4. Watch poison/DLQ and errors across all consumer groups.
5. Deprecate old fields/schemas only after sufficient retention + lag windows pass.

For Kafka, new consumers must still parse **old records in retention**; for RocketMQ/RabbitMQ, DLQs may hold events with older schemas than the current deployment.

### 25.5. Managed resource lifecycle

After tests/PoCs, do not merely stop consumers and leave brokers running:

- Pay-as-you-go Kafka instances can **continue accruing charges while they exist**, even with zero topic traffic.
- Non-serverless RocketMQ instance compute and managed RabbitMQ subscriptions bill by runtime/purchased tier.
- Delete resources strictly within test scope after confirming no unprocessed messages remain.
- Revoke clients/RAM grants, update audits, and clean up logs/secrets per retention.

## 26. Incident runbook: broker is healthy, but business messages are not completing

### 26.1. Isolation order

```mermaid
flowchart TD
    A["Business event not completing"]
    B{"Producer received broker ACK?"}
    C["Check producer timeout, auth, TLS, quota, outbox"]
    D{"Message routed to right topic/queue/group?"}
    E["Check topic message type / Kafka partition / Rabbit binding"]
    F{"Consumer receiving?"}
    G["Check group offsets, connections, queue ready/unacked"]
    H{"Business handler succeeding?"}
    I["Check RDS/API latency, poison, retry/DLQ"]
    J["Check ACK/offset commit + idempotency state"]
    A --> B
    B -- "No/unknown" --> C
    B -- "Yes" --> D
    D -- "No" --> E
    D -- "Yes" --> F
    F -- "No" --> G
    F -- "Yes" --> H
    H -- "No" --> I
    H -- "Yes" --> J
```

### 26.2. Symptom table by broker

| Symptom | Likely cause | Investigation and resolution |
|---|---|---|
RocketMQ send returns type mismatch | Normal topic but producer sent FIFO/Delay/Transaction | Create/switch to matching topic type, 5.x SDK |
RocketMQ publish throttled | TPS exceeded quota, elastic disabled/low capacity | Producer backoff, outbox, sizing, quotas |
RocketMQ retries exhausted and message vanishes | Dead-letter retention **not enabled** | Enable retention, create DLQ topic, alert pre-production |
RocketMQ FIFO group stalled | Poison message or all keys in one group | Fix handler, proper business key, DLQ, capacity |
RocketMQ subscribers missing tags | Inconsistent subscription expressions within group | Check consumer filters/group identity |
Kafka topic has data but group skips history | New group using `auto.offset.reset=latest` | Controlled reset policy, replay if within retention |
Kafka backlog growing | Slow consumer, too few partitions, rebalances, overloaded downstream DB | Offsets, CPU, partition count, app p99 |
Kafka lag metric differs from reality | Consumer not committing offsets properly or metric delay | App-level processed count + committed offsets |
Kafka records disappear early | Retention expiry/disk pressure | Disk alerts, retention/archival architecture |
Kafka ordering changes around failover | Storage/message mode or repartitioning | Check local/partitionally ordered mode and keys |
RabbitMQ publish ACKed yet consumer receives nothing | Exchange missing binding, wrong routing key/vhost | Publisher returns/mandatory, bindings |
RabbitMQ `Ready=0, Unacked high` | Prefetch holding many messages, hung worker | Connection/channel/prefetch/handler timings |
RabbitMQ queue continuously NACKing | Poison message requeue loop | Bounded retries + DLX instead of immediate requeue |
RabbitMQ messages missing from DLQ | Missing DLX binding/requeue=true or TTL not expired | Queue DLX config, routing, retry policy |
RabbitMQ `AccessDenied` | Invalid ACL/RAM/vhost/AMQP user | Identity mapping and scoped privileges |
All three: duplicate business side effects | Crash after DB commit before ACK | Inbox/dedup/event ID, idempotent downstream |
All three: event lost after RDS commit | App publish failed without outbox | Transactional outbox, relay retries |
All three: lag spikes after flash sale | Consumer bottleneck/downstream TPS | Scale within quotas, rate limit, failure isolation |
All three: timeouts after credential rotation | Clients holding old keys/certs | Secret rollout, TLS verification, reconnect |
All three: unexpected charges | Long retention, queue backlog, idle instances | Inventory, billing, and cleanup plan |

### 26.3. Runbook for duplicate payments/emails

1. **Do not delete the entire topic/queue** to stop duplicates; data and progress are needed for investigation.
2. Collect the `business event_id` and `aggregate_id/version` of suspected duplicate messages.
3. Inspect the consumer `processed_events`/inbox DB and downstream effect IDs.
4. Check producer retries, Kafka rebalances, RocketMQ retry/DLQ replays, RabbitMQ lost ACKs, or manual redrives.
5. Determine how many times real side effects executed and whether a provider idempotency key was used.
6. If a financial transaction was duplicated, perform an approved **business compensation**; never delete DB rows to hide the error.
7. Fix the handler: unique constraints, ACK/commit timing, outbox relay, and retry policy.
8. Use synthetic tests to reproduce `commit success → ACK timeout` in test before release.

### 26.4. Runbook for sudden Kafka consumer lag spikes

1. Identify **topic/partition/group**, lag count, and elapsed time since last committed offset.
2. Check consumer CPU, GC, poll loop, max processing time, and stuck HTTP/RDS calls.
3. Check partition skew: one hot partition can create backlog while others sit empty.
4. Distinguish **broker throttling** from **consumer saturation**.
5. If partitions=8 and consumers=32, scaling to 64 Pods will not distribute more partitions.
6. Optimize batching, database writes, bounded concurrency, or expand partitions with an ordering migration plan.
7. Avoid resetting offsets to latest unless the business explicitly approves dropping messages.
8. After catch-up, verify **data correctness** and replay group offsets rather than merely seeing lag hit 0.

### 26.5. Runbook for growing RabbitMQ queue backlog

1. Read `Ready/Unacked/Consumers`, distinguishing un-delivered from in-flight messages.
2. Check `prefetch` and `channel/connection`; avoid stuffing thousands of consumers onto one shared connection improperly.
3. Measure processing p95, downstream latency, and exception/retry rates.
4. Check exchange bindings/routing for misrouted queues or abnormal fan-out.
5. Apply bounded retries; if poisoned, route safely to DLX and triage.
6. Scale consumers/queues appropriately and check per-instance throughput and billing quotas.
7. If in a requeue storm, throttle producers/consumers in a controlled manner; do not purge a queue holding critical work.

### 26.6. Runbook for RocketMQ 5.x dead-letter

1. Open the Console and verify the group has **dead-letter retention enabled**.
2. Inspect `rocketmq_send_to_dlq_messages` and DLQ topic metrics.
3. Verify the dead-letter topic has the right type and sufficient retention period.
4. Retrieve business event ID/payload schema, original error, retry count, and consumer revision.
5. Fix the parser/business bug or infrastructure condition before replaying.
6. Use a dedicated, **idempotent**, rate-limited, audited redrive consumer.
7. Never route DLQ back into the original topic in an infinite loop.

### 26.7. Broker configuration changes can cause disruptions

Kafka docs dated 21/09/2026 warn that **modifying message configurations** on certain editions can trigger a **rolling restart**, causing brief disconnects. When increasing retention or max message size:

- Assess impact and schedule a maintenance window.
- Verify client auto-reconnect/backoff.
- Check partitions/lag before and after.
- Do not perform broker config changes, producer schema changes, and consumer deployments simultaneously without orchestration.

Changing RocketMQ/RabbitMQ instance specs/editions also carries specific impacts; read the change-impact docs for your exact instance before acting.

## 27. Hands-on lab: choose brokers for three workloads and verify failure modes

### 27.1. Context and requirements

The team is building the **Commerce Lab** application using Spring Boot on test ECS or ACK, with an **RDS MySQL lab** containing order and outbox tables. Three use cases:

- **Workload A — Email job:** an email-sending command with multiple workers; retry failures, route poison messages to DLQ.
- **Workload B — Order workflow:** each order follows `CREATED → PAID → SHIPPED`, requiring per-order ordering and delayed expiry for unpaid orders.
- **Workload C — Analytics event log:** events must be read by **2 independent consumer groups**; a third group is created later to replay retained history.

Learners are **not required to provision all three managed instances** if cost/quota is prohibitive. You may deploy one service in a test account while modeling/comparing the other two against docs and the test matrix. If sandbox capacity allows, run all three tracks independently with synthetic data.

### 27.2. Prerequisites before creating resources

| Resource | Requirement | Constraint |
|---|---|---|
Test Alibaba Cloud account | RAM role with permission to create resources in lab region | Do not use root account |
Test RDS MySQL | Orders + outbox and unique event_id | Must not contain real customer data |
Test RocketMQ 5.x | Normal/FIFO/Delay topics, groups, and DLQ topic | Approved billing/TPS/quotas |
Test Kafka | Topic with 4 partitions, 3-day retention per supported edition | Disk/partition limits |
Test RabbitMQ | Vhost, topic exchange, work queue + DLX | Retry/DLX/TTL configured |
Test Spring Boot | Producer + consumers; metrics/structured logs | No secrets in Git |
CloudMonitor/ARMS/SLS | Publish/consume/lag/DLQ/traces | Do not log PII/credentials |
Cost budget | Budget alerts + cleanup checklist | Delete test resources within scope |

Do not intentionally set failing timeouts or purge shared-instance queues. **All parameter/ACL changes apply only to lab resources owned by the learner.**

### 27.3. Test dataset

```json
[
  {
    "event_id": "lab-order-1001-v1",
    "event_type": "OrderStatusChanged",
    "aggregate_id": "1001",
    "aggregate_version": 1,
    "data": {"status": "CREATED"}
  },
  {
    "event_id": "lab-order-1001-v2",
    "event_type": "OrderStatusChanged",
    "aggregate_id": "1001",
    "aggregate_version": 2,
    "data": {"status": "PAID"}
  },
  {
    "event_id": "lab-order-1001-v3",
    "event_type": "OrderStatusChanged",
    "aggregate_id": "1001",
    "aggregate_version": 3,
    "data": {"status": "SHIPPED"}
  },
  {
    "event_id": "lab-order-1002-v1",
    "event_type": "OrderStatusChanged",
    "aggregate_id": "1002",
    "aggregate_version": 1,
    "data": {"status": "CREATED"}
  }
]
```

When adding email/notify jobs, use `event_id=lab-mail-...` with synthetic payloads; never send to real email addresses or live payment systems.

### 27.4. Track A — RabbitMQ work queue and dead-letter

1. Create an ApsaraMQ for RabbitMQ **test instance**, vhost `commerce-lab`.
2. Create topic exchange `commerce.events`, queue `mail.jobs`, binding key `mail.send`.
3. Create DLX `commerce.dlx`, queue `mail.jobs.dlq`, and the proper routing key binding.
4. Configure **dead-letter policy** and retry limit/consumer timeout per instance capability.
5. Publish a test `SendMail`; verify one worker ACKs properly.
6. Run 2 workers on the same queue; send 10 jobs and verify **no mail job is processed concurrently twice** on the happy path.
7. Send a message with payload `schema_version=999` so the consumer classifies a permanent failure; verify DLQ receives the event per retry policy.
8. Measure `Ready`, `Unacked`, publish/deliver/ACK/NACK, and DLQ metrics.
9. Test an unbound routing key: verify mandatory return/publisher callbacks detect the unroutable message.
10. Reprocess the DLQ after fixing the payload/parser using a **separate consumer**, preserving event ID and audit trail.

**Expected:** business work executes efficiently, retries are bounded, and DLX preserves evidence. Never run valuable poison-message tests before a DLX exists.

### 27.5. Track B — RocketMQ FIFO/Delay and DLQ

1. Create a **test RocketMQ 5.x instance**.
2. Create Normal, FIFO, and Delay topics with matching message types; do not mix types.
3. Create separate consumer groups; enable **dead-letter retention** and a test DLQ topic.
4. Publish `lab-order-1001-v1/v2/v3` with **message group=1001** to FIFO; use separate groups for other orders.
5. Consumer processes and logs versions; verify version increments 1 → 2 → 3.
6. Publish a delayed expiry for `order_id=1002` with a short delay per lab limits; consumer queries test RDS to verify the order is still CREATED before marking it expired.
7. Send a malformed-schema message; consumer returns failure, observe retries and DLQ arrival.
8. Try sending a **Delay message to a Normal topic** in sandbox and record the type-mismatch error; do not expect the broker to auto-convert.
9. Measure send/consume TPS, queueing lag, DLQ metrics, and throttling.
10. Compare 5.x code/protocol against 4.x tutorials and note differences.

**Expected:** FIFO holds **per message group**, delay only makes messages eligible after the scheduled time, and DLQ retains per policy. Do not judge exact scheduling by assuming "strict millisecond accuracy."

### 27.6. Track C — Kafka partitions, offsets, and replay

1. Create a **test ApsaraMQ for Kafka instance** with the appropriate edition/region and a 4-partition topic `orders.events`.
2. Producer uses key `aggregate_id/orderId` and sends 4 test records.
3. Create group `analytics-lab` and read/commit offsets properly.
4. Create independent group `fraud-lab` and read the same records without losing data for `analytics-lab`.
5. Create group `replay-lab` **after the records are published**; set `auto.offset.reset=earliest` since the group has no offset yet; verify records remain within retention.
6. Stop the consumer after processing the RDS side effect but **before committing the offset**; restart to prove redelivery occurs and the inbox unique constraint blocks duplicate business effects.
7. Inspect `message_accumulation`, partition offsets, and processing p95 metrics.
8. Scale consumers from 2 to 6 Pods for 4 partitions and explain why 2 Pods sit idle.
9. Simulate a poison record; use a retry/error handler or dedicated DLT topic—do not expect automatic broker DLQ.
10. Plan partition count expansion or keep 4 partitions if ordering is needed; do not arbitrarily alter partition count during a strict-order test.

**Expected:** three groups maintain independent progress, replay works within retention, and business consumers stay idempotent across crash/restart.

### 27.7. Three-broker test matrix template

| Test | RocketMQ | Kafka | RabbitMQ |
|---|---|---|---|
Happy path publish/receive | Normal/FIFO send success | Topic read by group | Exchange → queue → ACK |
Multiple subscribers | Multiple groups | Independent groups | Multiple bound queues |
Ordered business key | FIFO/message group | Key/partition + storage mode | Single-active/queue design |
Delayed business action | Delay topic | External scheduler/stream timer | Delayed exchange/TTL route |
Transient failure | Group retry | App retry/error handler | NACK/retry/DLX |
Permanent schema failure | DLQ retention **enabled** | Custom DLT | DLX configured |
Duplicate after crash | Idempotency via event ID | Offset commit + inbox | ACK + inbox |
Historical replay | Within product retention/reset support | Offset reset within retention | Requires archive/re-publish |
Consumer lag | Queueing/lag latency | Offset accumulation | Ready+Unacked counts |
Security negative case | Unauthorized topic/group denied | SASL/ACL/transport denied | Vhost/queue/exchange permission denied |
Cost/capacity | Send+receive TPS and size multiplier | Traffic+disk+partitions | Requests/TPS/channels/queues |

### 27.8. Negative permission tests

Run in **sandbox** with separate principals:

- RocketMQ producer role allowed only on Normal topic; attempt to send to FIFO topic → denied.
- Kafka consumer ACL allowed only on `orders.events`; attempt to read an unlisted topic → fails per security protocol.
- RabbitMQ AMQP user allowed only to publish to `commerce.events` in `commerce-lab`; attempt unauthorized queue/vhost → AccessDenied.
- Do not "fix" tests by granting `*:*` or disabling TLS.

### 27.9. Lab submission evidence table

| Item | Evidence |
|---|---|
Selected use case | ADR with must-have/optional criteria |
Product/edition/region | Verified instance type and quotas |
Topic/queue schema | Naming, message type, partitions, bindings |
Reliability | Producer ACK, outbox events, inbox dedup |
Ordering | Per-order version trace |
Retry/DLQ | Poison test and alert |
Replay | Consumer group/offset/retention (Kafka) |
Security | Positive/negative permission tests, TLS |
Throughput | Producer TPS/bytes/s, consumer TPS |
Lag | Appropriate RocketMQ/RabbitMQ/Kafka metrics |
Costs | TPS/partition/storage/traffic budget |
Rollback/cleanup | Lab resources released, secrets revoked |

### 27.10. Lab grading criteria

The lab passes when the learner can explain **why a consumer/ACK group is not equivalent to a queue**, demonstrate **duplicate delivery scenarios and idempotency controls**, prove **DLQ works before production**, measure **backlog vs throughput**, and justify broker selection with **metric evidence and trade-offs**—not merely screenshots of creating a topic.

## 28. Common misconceptions

| Misconception | Correct understanding |
|---|---|
"Kafka, RocketMQ, and RabbitMQ are all queues so swapping client names is enough." | They have different topic/offset/exchange/ACK and retry models; migration requires semantic mapping. |
"One consumer instance receiving a message means all subscribers received it." | Different groups/queues track independent progress; one instance does not represent full fan-out. |
"Adding more consumers to one RabbitMQ queue gives each consumer its own copy." | Consumers **compete** for tasks on the same queue; broadcast needs **multiple queues**. |
"Kafka deletes a message once a group commits its offset." | Log retention/cleanup is independent of group offsets. |
"7-day Kafka retention is the default across all editions." | Serverless and reserved/older editions have different defaults and ranges. |
"Kafka keeps history forever regardless of disk fullness." | Retention is finite; disk pressure can trigger early deletion depending on mode. |
"A new Kafka consumer always receives previously published events." | Depends on retention and `auto.offset.reset` when no group offset exists. |
"Resetting Kafka offsets to latest only clears alerts without losing work." | It can **skip unprocessed records**. |
"A Kafka offset is a topic-wide business event ID." | Offsets are scoped to a topic-partition, not an order identifier. |
"Kafka has an automatic DLQ whenever a listener throws." | DLT/retry must be designed in the consumer framework/topics. |
"Kafka always guarantees strict FIFO across all failovers on Alibaba Cloud." | Storage/message modes affect strict ordering; check Cloud vs Local Storage. |
"The same key always lands on the same partition forever even after adding partitions." | Key-to-partition mapping can change when partition count increases. |
"Scaling consumers from 8 to 40 on an 8-partition topic runs 5× faster." | Within a group, partition count bounds assignment concurrency. |
"A RocketMQ 5.x Normal topic accepts Transaction/Delay/FIFO messages." | 5.x brokers enforce **type matching** and can reject mismatches. |
"RocketMQ 5.x auto-creates topics like some open-source setups." | Managed 5.x does not support automatic topic creation. |
"RocketMQ having a DLQ state guarantees messages are retained." | 5.x dead-letter retention is **disabled by default**; it must be configured. |
"RocketMQ broker message ID is sufficient for dedup across DLQ." | Moving to DLQ assigns a new message ID; preserve business `event_id`. |
"RocketMQ FIFO fixes events published out of business order." | It only preserves send order within a message group; application state versioning is still needed. |
"RocketMQ transactional message is a global XA across DB, broker, and email." | It coordinates message visibility with a local transaction/checker; external side effects are not automatically atomic. |
"A RabbitMQ durable queue gives all messages exactly-once." | Durability, persistence, ACK, and consumer idempotency are separate layers. |
"Successful publish to a RabbitMQ exchange proves a queue received the message." | The exchange may have no matching binding; publisher returns/mandatory catches unroutable publishes. |
"RabbitMQ ACK keeps messages in the queue for historical replay." | ACK usually deletes the message from the queue; a separate audit archive is needed. |
"RabbitMQ `NACK requeue=true` forever is the best retry." | Can cause retry storms, message starvation, and CPU/quota pressure. |
"RabbitMQ TTL is a timer to execute a business task on schedule." | TTL is queue expiration leading to DLX/discard, distinct from scheduled delivery. |
"Managed RabbitMQ matches every self-hosted plugin/quorum queue." | Alibaba managed uses distributed HA and has distinct compatibility/limits. |
"Once a message is ACKed/offset-committed, the side effect is definitely exactly-once." | Crashes/retries can cause duplicates; use inbox/idempotency. |
"A producer timeout means the broker did not receive the message." | The broker may have persisted it while the ACK was lost; retries can create duplicates. |
"Kafka idempotent producer alone prevents duplicate emails." | Kafka transaction scope does not cover email providers or RDS by default. |
"Outbox guarantees the consumer receives a message only once." | Relay retries can publish duplicates; consumers must be idempotent. |
"Putting all orders into one FIFO group is safe and scales linearly." | A single group can become a severe bottleneck. |
"A queue always completes processing in arrival order." | Multiple consumers, prefetch, and redelivery can invert completion order. |
"Enabling DLQ ends incident responsibility." | Retention, alerts, ownership, triage, replay, and auditing are still required. |
"Larger message sizes are always more efficient due to fewer requests." | Exceeding limits spikes latency/memory/retry costs; use OSS pointers instead. |
"A VPC endpoint encrypts every byte on the wire by default." | Verify TLS/SASL/SSL per edition and endpoint. |
"A Cloud RAM user with List Topics gives the app consume permission." | Control-plane RAM and data-plane ACL/protocol are separate layers. |
"Using all 3 brokers is always optimal for microservices." | Increases TCO, skill burden, access policies, monitoring, and DR complexity. |
"Managed broker HA means 100% end-to-end business workflow SLA." | Producers, consumers, RDS, and external APIs still have failure paths. |
"Backlog count hitting 0 means KPIs are updated." | Early offset ACK, DLQ discard, or failed consumer side effects may have occurred. |
"Kafka CloudMonitor lag always reflects exact processed messages." | Metrics use committed offsets with lag and must be cross-checked with app metrics. |
"Stopping consumers stops pay-as-you-go Kafka billing." | Provisioned resources still incur charges while the instance exists. |
"Increasing RocketMQ elastic TPS cannot cause cost spikes." | Billing can use hourly peak excess TPS. |
"Schema rollouts only require deploying producers before consumers." | Old consumers may fail to parse new payloads; use consumer-first rollouts and compatibility tests. |
"Replaying DLQ or Kafka offsets cannot have financial impact." | Replays can re-trigger side effects if idempotency is missing. |

## 29. Review questions

1. Distinguish commands, business events, and durable event logs in an e-commerce platform.
2. How do ApsaraMQ for RocketMQ, Kafka, and RabbitMQ differ in resource models and consumer semantics?
3. Why are email workers often a better fit for RabbitMQ or RocketMQ than Kafka when long historical replay is not required?
4. When is Kafka a strong candidate for clickstream/CDC and Flink workloads?
5. Why does RocketMQ 5.x require message types to match topic types, and what happens on mismatch?
6. List the four message types in RocketMQ 5.x and give a business example for each.
7. How is RocketMQ FIFO ordering defined per message group?
8. Why can using a single `all-orders` group create a bottleneck?
9. How are Kafka keys used to select partitions, and within what scope is ordering guaranteed?
10. Why can increasing Kafka partition count alter key ordering during migration?
11. How do Alibaba Cloud Kafka Normal Message/Cloud Storage and Partitionally Ordered Message/Local Storage differ in failover guarantees?
12. How do RabbitMQ direct, topic, fanout, and headers exchanges route messages?
13. Why is one exchange broadcasting to 3 queues different from 3 consumers on 1 queue?
14. What isolation does a RabbitMQ vhost provide, and what are its limits?
15. When does `publisher confirm` fail to prove a queue received a message?
16. Why can a producer timeout lead to duplicates upon retry?
17. Distinguish at-most-once, at-least-once, broker exactly-once, and effectively-once business processing.
18. If a consumer commits to RDS and crashes before ACK, how do you prevent duplicate side effects?
19. Why should you use a business `event_id` instead of a broker message ID for deduplication?
20. Describe a transactional outbox from an RDS order to a chosen broker.
21. How do RocketMQ transactional messages differ from an RDS transactional outbox?
22. Does a Kafka producer transaction cover an external payment API? Why or why not?
23. What three problems do RabbitMQ durable queues, persistent delivery, and ACK each solve?
24. Compare RocketMQ 5.x DLQ retention with Kafka DLT and RabbitMQ DLX.
25. What happens if a RocketMQ 5.x group does not have dead-letter retention enabled when a message exhausts retries?
26. When RabbitMQ repeatedly NACKs/requeues a poison message, which metrics spike?
27. Why does Kafka lack a default automatic DLQ for consumer exceptions?
28. How does Kafka message retention differ from consumer offset retention?
29. Why might a new Kafka consumer group using `auto.offset.reset=latest` miss older events?
30. If Kafka disk pressure crosses the product threshold, what happens to the retention guarantee?
31. Why does resetting a Kafka group offset to latest require business approval?
32. Compare RocketMQ delayed messages, RabbitMQ delayed exchanges, and self-built timer engines on Kafka.
33. Does RabbitMQ TTL guarantee an exact on-time callback?
34. Why must an order-expiry consumer re-read RDS status before canceling?
35. Given 5,000 events/s × 2 KiB × 3 groups, calculate raw ingress/egress under the simplified model.
36. If a Kafka topic has 8 partitions and a group has 12 consumers, how many consumers may remain unassigned?
37. Estimate backlog drain time when inflow is 8,000 msg/s, consumer throughput is 10,000 msg/s, and backlog is 7.2 million.
38. How does RocketMQ TPS sizing account for publish and consume groups differently from Kafka?
39. What causes RabbitMQ `Ready` and `Unacked` counts to rise differently?
40. How do you choose prefetch for an email worker making 200 ms HTTP requests?
41. What criteria determine whether Kafka retention should be 3 days or 30 days?
42. When a 1-year audit is required, why might an OSS archive be preferable to hot Kafka logs?
43. Which message types do RocketMQ 5.x 4 MB and 64 KB defaults apply to?
44. When should you pass an OSS object URI instead of a binary payload through a broker?
45. What ACL/TLS checks are needed when switching Spring Kafka from a VPC endpoint to a public one?
46. How do Cloud RAM permissions differ from AMQP credentials, Kafka SASL, and RocketMQ client auth?
47. Why can Kafka consumer lag metrics be inaccurate when offsets are committed improperly?
48. How does RocketMQ queueing latency differ from end-to-end business latency?
49. When a RabbitMQ queue stops draining, in what order should you check routing, prefetch, consumers, and downstream DB?
50. Why are DLQ alerts and runbooks needed **before** an incident occurs?
51. Describe a process for handling schema-version mismatches in long-retention messages.
52. When an ACK worker Pod is killed mid-flight, how do you safely test idempotency in a lab?
53. How can cross-region broker failover cause duplicates, data loss, or offset resets?
54. In the cost model, why can one business event generate multiple billable sends/receives?
55. When can Serverless save money over subscription, and when is reserved capacity needed?
56. Write an ADR choosing a broker for an order workflow needing FIFO, 30-minute delay, and 7-day report replay.
57. If a team uses RocketMQ for business events but needs Kafka replay analytics, what bridge/outbox considerations apply?
58. Propose positive/negative permission tests for an order topic containing PII.
59. What can happen when using Kafka manual offset commit if you ACK before the RDS transaction?
60. Outline a go/no-go plan for deploying a message pipeline based on SLOs, retry/DLQ, idempotency, capacity, budget, and DR.

## 30. Official reference documentation

The sources below are referenced from the **Alibaba Cloud Documentation Center** and official SDK/Apache/Spring documentation, prioritizing pages updated in **2026**. Links may change by edition; always check the exact **RocketMQ 5.x vs 4.x, Kafka Serverless vs reserved, RabbitMQ AMQP 0-9-1 managed**, and region before use.

### ApsaraMQ for RocketMQ (5.x)

- [RocketMQ 5.x — Concepts of topics and message types](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/topic)
- [RocketMQ 5.x — Message types and limits](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/messages)
- [RocketMQ 5.x — Create/manage topics](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/manage-topics)
- [RocketMQ 5.x — Dead-letter messages and retention policies](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages)
- [RocketMQ 5.x — Dashboard metrics](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/dashboards)
- [RocketMQ 5.x — SLA and reliability best practices](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/use-cases/best-practices-for-cloud-message-queue-rocketmq-5-x-based-on-sla)
- [RocketMQ 4.x — Consumption retry reference (compare versions)](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-4-x-series/developer-reference/message-retry)
- [RocketMQ 5.x — Instance specifications](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/instance-specifications)
- [RocketMQ 5.x — Serverless instance overview](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/rocketmq-5-x-serverless-instance-overview)
- [RocketMQ 5.x — Billing overview](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/overview-2)
- [RocketMQ 5.x — Elastic TPS fees](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/elastic-tps-fee)
- [Apache RocketMQ — Official documentation](https://rocketmq.apache.org/docs/)

### ApsaraMQ for Kafka

- [Kafka — Product benefits, compatibility and use cases](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/benefits)
- [Kafka — Glossary and message ordering semantics](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/terms)
- [Kafka — Create topics and consumer groups](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/getting-started/step-3-create-resources)
- [Kafka — Serverless instance configuration and retention](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/instance-specification-configuration-and-management)
- [Kafka — Modify message configurations (reserved editions)](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/modify-message-configurations)
- [Kafka — Producer best practices](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/use-cases/best-practices-for-producers)
- [Kafka — Consumer lag and message accumulation](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/message-stacking)
- [Kafka — CloudMonitor metrics/alerting](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/user-guide/monitoring-and-alerting)
- [Kafka — Why partitions cannot be reduced](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/why-cannot-i-reduce-partitions-for-a-topic)
- [Kafka — Authentication, offsets and client FAQs](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/other-questions)
- [Kafka — Pay-as-you-go billing](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/pay-as-you-go-billing-rules)
- [Kafka — Billing FAQ](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/billing-faq)
- [Apache Kafka — Official documentation](https://kafka.apache.org/documentation/)

### ApsaraMQ for RabbitMQ

- [RabbitMQ — What is ApsaraMQ for RabbitMQ?](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/product-overview/what-is-apsaramq-for-rabbitmq)
- [RabbitMQ — Core concepts and terms](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/product-overview/terms)
- [RabbitMQ — Create instance, vhost, exchanges, queues and bindings](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/getting-started/create-resources)
- [RabbitMQ — Exchange types and routing](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/exchange-definition)
- [RabbitMQ — Dead-letter exchanges](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/dead-letter-exchange)
- [RabbitMQ — Manage queues and retry/dead-letter policy](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/user-guide/manage-queues)
- [RabbitMQ — Comparison with open-source RabbitMQ](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/product-overview/comparison-between-apsaramq-for-rabbitmq-and-open-source-rabbitmq)
- [RabbitMQ — Managed service benefits and delay semantics](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/product-overview/benefits)
- [RabbitMQ — Supported SDKs and AMQP 0-9-1](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/supported-sdks)
- [RabbitMQ — FAQ](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/support/rabbitmq-faq)
- [RabbitMQ — Billing overview](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/product-overview/billing-overview)
- [RabbitMQ — Serverless billing methods](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/product-overview/serverless-postpaid-instance-billing-description)
- [RabbitMQ — AMQP errors and permissions](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/error-codes-returned-when-amqp-methods-are-called)
- [RabbitMQ — Official documentation](https://www.rabbitmq.com/docs)

### Spring Boot and event design

- [Spring Kafka — Reference documentation](https://docs.spring.io/spring-kafka/reference/)
- [Spring AMQP — Reference documentation](https://docs.spring.io/spring-amqp/reference/)
- [Spring Boot — Messaging and AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Apache Flink — Official documentation](https://nightlies.apache.org/flink/flink-docs-stable/)

**Reference date:** **November 2026**. Selected documentation milestones: RocketMQ 5.x DLQ and topic management in **2026**, RocketMQ billing **28/08/2026**; Kafka Serverless retention **21/09/2026**, Kafka CloudMonitor **21/09/2026**, Kafka pay-as-you-go billing **09/07/2026**; RabbitMQ DLX **30/09/2026**, RabbitMQ core concepts **11/03/2026**, RabbitMQ billing **02/06/2026**. Limits cited in this lesson reflect **their corresponding pages/editions** and do not replace each instance's specification table in the Console.

**Conclusion:** **RocketMQ** is often convenient for **business workflows needing per-group FIFO, delay, or transaction messages**; **Kafka** stands out for **partitioned event logs, multiple consumer groups, and replay within retention**; **RabbitMQ** fits **task queues and routing via exchanges/bindings/ACK/DLX**. No product automatically guarantees exactly-once business effects. Reliable design requires **transactional outbox, business event IDs, consumer idempotency, schema contracts, owned retry/DLQ handling, capacity/lag monitoring, IAM/TLS, and appropriate cost sizing**. Choose a broker based on **the hardest semantics of your workload and failure-path test evidence**, rather than advertised throughput numbers alone.
