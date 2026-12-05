# Choosing Queues, Streams, or Another Broker Based on Problem Characteristics

In asynchronous systems, choosing a **queue**, a **stream**, or another **message broker** directly shapes how applications dispatch work, retain history, scale consumers, handle errors, and recover data. A tool boasting high throughput is not necessarily right if business logic only needs to assign one job to one worker. Conversely, a queue working smoothly today may fall short next month if the system needs to **replay** millions of events to rebuild analytics.

This lesson belongs to the **Integration Patterns** chapter of the **SPRING_AMQP** module, where applications integrate RabbitMQ with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings, applying routing, publisher confirms, ACK/NACK, retries, dead-lettering, transactions, and observability to build reliable asynchronous processing. The goal is not to crown a "best" broker, but to establish a **verifiable decision process** grounded in workload traits, reliability guarantees, operational capacity, and switching costs.

> **Starting rule:** If messages are mainly *commands requiring one worker to execute*, evaluate a queue first. If messages are *facts that must be retained and re-read*, evaluate a stream/log. Switch to a different broker only when technical or organizational needs outgrow the current option and benefits justify the switching cost.

## 1. Distinguishing Commands, Events, Jobs, and Event Logs

Before asking "RabbitMQ or Kafka?", ask **what the message represents** and **who owns the processing outcome**.

| Concept | Example | Meaning | Usually suitable design |
|---|---|---|---|
| **Command** | `SendInvoiceEmail` | Request for a recipient to perform an action | Work queue, request/reply, or RPC depending on SLA |
| **Job** | `ResizeImage(imageId)` | Task any worker can execute | Queue + competing consumers + ACK/retry |
| **Domain event** | `OrderPaid(eventId, orderId)` | A business fact that occurred; multiple parties may care | Exchange fan-out to multiple queues **or** stream if replay is needed |
| **Event log** | Partitioned sequence of `OrderPaid` events | Ordered record sequence to retain and re-read | Stream / distributed log |
| **State snapshot** | Aggregated balance at version 250 | Point-in-time state enabling fast recovery | Database / object storage, optionally paired with an event log |

For example, `SendInvoiceEmail` is a command: once the email is sent, the message can leave the queue. By contrast, `OrderPaid` is a fact: a new analytics service next quarter might need to read every historical event to build reports under a new formula. Message names alone do not create semantics—document the business contract explicitly.

### 1.1. Work Queue: Competing to Finish

~~~mermaid
flowchart LR
    P["Order API"] --> EX["billing.commands.x"]
    EX -->|"invoice.create"| Q["billing.jobs.q"]
    Q --> C1["Worker A"]
    Q --> C2["Worker B"]
    C1 --> DB["Invoice database"]
    C2 --> DB
    C1 -.-> ACK["ACK after commit"]
    C2 -.-> ACK
~~~

Two workers consume the same queue to **split messages**. Once a consumer ACKs and the broker records it, the delivery is considered finished; the message no longer stays in the queue for a future consumer to replay from the start. If a worker dies while unacked, RabbitMQ can redeliver it. **At-least-once** requires idempotent consumers whenever business effects must not repeat.

### 1.2. Stream: Multiple Readers Tracking Their Own Progress

~~~mermaid
flowchart LR
    P["Orders service"] --> ST["orders.events.stream<br/>offset 100, 101, 102..."]
    ST --> A["Search projection<br/>checkpoint 102"]
    ST --> B["Analytics<br/>checkpoint 98"]
    ST --> C["Audit / replay<br/>start from offset 30"]
~~~

A stream is an **append-only log** where records stay until retention deletes them per policy. Consumers read at their own **offset**; A processing a record does not delete it for B. Streams support replay as long as records are still retained; **retention does not wait for slow consumers**. If a consumer stays offline too long, its checkpointed offset may expire, requiring snapshots, archives, or a separate recovery policy.

### 1.3. Fanning Out to Multiple Queues Does Not Automatically Mean You Need a Stream

A RabbitMQ exchange can fan out one event to **multiple queues**, each with its own consumer group and independent ACK:

~~~text
orders.events.x
   |-- notification.orders.q
   |-- inventory.orders.q
   +-- billing.orders.q
~~~

This solves **multiple live services receiving the same event**. Only when you need to **re-read already-ACKed history**, support many long-lived independent readers, or maintain an append-only log does a stream add major value. One application can combine both without conflict.

## 2. Eight Decision Criteria Before Picking a Technology

| Criterion | Questions to answer | Impact on choice |
|---|---|---|
| **Message intent** | One worker completes a task, or many readers retain history? | Queue vs. stream/event log |
| **Replay and retention** | Must it be re-read after ACK? For how long? Is losing old history acceptable? | Stream/log or dedicated archive |
| **Routing** | Need direct/topic/fanout/headers, request/reply, or key routing? | RabbitMQ exchanges excel at AMQP routing |
| **Ordering** | Per queue, per `orderId`, or global? | Partitions/shards, versioning, single consumer |
| **Reliability** | At-most-once, at-least-once, tolerance for duplicates and loss? | Confirms/ACKs/idempotency/outbox; broker capabilities |
| **Load and latency** | Messages/s, bytes/s, p99 payload size, bursts, consumer lag, SLOs? | Queue/stream/partition counts, benchmarks |
| **Operations and compliance** | Who runs the broker, backups, DR, ACLs, encryption, audits, retention? | Managed service, self-hosted, or hybrid |
| **Existing integration** | Already running `RabbitTemplate`, Spring Kafka, or cloud SDKs? | Migration cost, lock-in, team skill set |

**Never decide from messages/second alone.** The same 50,000 messages/second could be 50,000 email-send commands (a queue with many workers) or 50,000 clickstream events needing 30-day replay (a stream). Picking the right semantics usually matters more than headline throughput numbers.

### 2.1. Clarifying SLOs and What Must Never Happen

A concise design-session checklist:

- Can messages **duplicate** at the broker while **never charging twice**?
- If the broker goes down for 10 minutes, can producers buffer events in an **outbox** to send later?
- If a consumer goes offline for 5 days, must it still read every record from where it stopped?
- Is ordering required **per aggregate ID**, or merely "eventual state convergence"?
- Must any components span multiple clouds/regions or obey data-residency limits?
- After how long must PII-bearing events be purged? Who is authorized to replay?

Answering these usually narrows the field long before running benchmarks.

## 3. How Do RabbitMQ Classic Queues, Quorum Queues, and Streams Differ?

RabbitMQ does not have just one queue type. For Spring AMQP integrations, three options are commonly compared:

| Feature | Classic queue | Quorum queue | RabbitMQ stream |
|---|---|---|---|
| Nature | AMQP work-dispatch queue | Consensus-replicated queue | Append-only log with offsets |
| After successful ACK | Message leaves queue | Message leaves queue | Record remains until retention prunes it |
| Replay already processed | No | No | Yes, while data is retained |
| Work sharing | Competing consumers | Competing consumers | Independent readers track offsets; load sharing requires group/partition design |
| Fault tolerance | Depends on durability and node/architecture | Replication/quorum per config | Replication and retention per topology/config |
| Retry / dead-letter | ACK/NACK/requeue/DLX | ACK/NACK/requeue/DLX, quorum-specific policies | Readers manage offsets/retries/quarantine; queue ACK patterns don't map verbatim |
| Ordering | Conditional delivery order; processing order not guaranteed | Same as queue model | Log order per stream/partition; processing still needs control |
| Spring API | `RabbitTemplate`, `@RabbitListener` | `RabbitTemplate`, `@RabbitListener` | AMQP 0-9-1 can route to stream queues; stream-native via `spring-rabbit-stream` |
| Best fit | Everyday jobs, moderate complexity | Critical jobs needing replication and durability | Event logs, replay, multiple readers, offset processing |

**A quorum queue is still a queue**, not a stream: replication protects queue availability and durability, yet does not turn ACKed messages into replayable history. Streams have their own offsets and retention, yet standard AMQP 0-9-1 listeners do not automatically unlock every stream-native capability.

### 3.1. Classic vs. Quorum Once You Pick a Queue?

- For workloads with moderate fault-tolerance needs and matching operational setup, classic queues can be simpler, fast enough, and lighter on resources.
- For critical workloads needing multi-node queue replication, quorum queues deserve evaluation. Understand **quorum availability**, replication overhead, leaders, storage, and cluster prerequisites—do not just flip a flag blindly.
- A **durable** queue and **persistent** messages are still not enough if the app skips publisher confirms or mishandles consumer ACKs. Durability, confirms, ACKs, and business transactions solve separate pieces.
- When choosing queue types, benchmark your actual workload: message sizes, consumer counts, retry patterns, and latency. Never treat classic and quorum as identical in characteristics or cost.

### 3.2. When Are RabbitMQ Streams the Natural Choice?

Strong indicators:

1. Events like `OrderPaid`/`InventoryAdjusted` carry long-term value read by multiple independent services.
2. You need to **rebuild projections** after calculation bugs or backfill new consumers.
3. Large sequential append/read workloads with bounded, planned retention.
4. Willingness to manage **offsets/checkpoints**, consumer lag, retention, and schema evolution.
5. The team prefers staying within the RabbitMQ ecosystem rather than operating a second broker.

If the workload is a one-shot command with simple DLQ/retry needs, streams usually add unnecessary overhead. If retention spans far longer than broker disk capacity, use a dedicated **archive/object store or event store** instead of expecting infinite streams.

## 4. When Should You Consider a Broker Other Than RabbitMQ?

Switching brokers changes the **message delivery contract**, not just `application.yml`. Each technology brings distinct terms and guarantees. The table below is a **selection guide**, not a feature-parity guarantee across all versions, service tiers, and regions.

| Technology | Primary model | Strengths to verify | Common trade-offs | When to shortlist |
|---|---|---|---|---|
| **Apache Kafka** | Distributed partitioned log; topics, offsets, consumer groups | Retention/replay, event streaming ecosystem, large log processing, data integration | Operating partitions/replication, broker storage, schema/governance; per-partition ordering | Large-scale data/event pipelines and multi-app historical replay |
| **Apache Pulsar** | Topics/subscriptions, separated serving and storage layers | Flexible subscription models, retention, geo-replication, multi-tenancy | Multi-component operational footprint; must benchmark latency and cost | Multi-tenant setups needing flexible subscriptions and geo-replication |
| **NATS + JetStream** | NATS pub/sub paired with durable streams/consumers | Lightweight transport, pub/sub/request-reply models, JetStream persistence/replay/ACK | Must understand retention policies and consumer semantics; different limits vs. Kafka/RabbitMQ | Low-latency messaging, lightweight footprint, controlled persistence |
| **AWS SQS** | Managed queue (Standard or FIFO) | Minimal broker operations; tight AWS ecosystem integration | Different API/semantics vs. AMQP, visibility timeouts, queue-type ordering/dedup limits, cloud lock-in | Work queues on AWS prioritizing managed ops |
| **Google Cloud Pub/Sub** | Managed topics/subscriptions | Fan-out subscriptions, managed scaling, configurable replay/retention and ordering keys | Distinct quotas, regions, retention, and delivery model; cloud lock-in | Pub/sub and event ingestion on Google Cloud |
| **Azure Service Bus** | Managed queues/topics/subscriptions | Enterprise messaging, sessions, DLQs, scheduling, scoped transactions | Tier/quota/feature differences, Azure lock-in | Command and integration workflows in Azure |
| **Redis Streams** | Redis log with IDs and consumer groups | Easy adoption if already running Redis, stream-ID reads, pending/claim | Must engineer memory/storage/retention and Redis HA; not Kafka semantics | Compact workloads, bounded retention, well-managed Redis infra |
| **Database outbox + job table** | SQL tables and pollers | Shares transactions with business data; zero extra broker initially | Polling/locking, contention, scale ceiling, DIY worker/backoff logic | Low volume or simple atomic DB state + job intent |

Other options like RabbitMQ AMQP 1.0, Redpanda, managed Kafka, cloud event buses, or specialized brokers may also fit. **Never include a product solely out of familiarity**; keep candidates that meet real data, security, SLA, cost, and operational criteria.

### 4.1. Kafka: Chosen for Partitioned Logs and Ecosystem, Not Throughput Alone

Apache Kafka stores records in **topic partitions**. Within a partition, records carry offsets; consumer groups manage assignments and offsets so apps can replay and process partition subsets. This fits event logs, CDC pipelines, data platforms, and independent downstream consumers.

**Things you must design explicitly:**

- **Ordering:** guaranteed only **within a single partition**, never globally across partitions. To order by `orderId`, use consistent partition keys and event versions.
- **Consumer groups:** within one group, each partition is normally assigned to one consumer at a time. Scaling consumers **beyond partition count** adds no extra parallelism.
- **Offset commits:** committing offsets before DB commit risks lost effects; committing DB before offset risks reprocessing. Use idempotency or matching consistency patterns.
- **Retention and compaction:** time/size retention vs. key compaction serve different goals; a compacted topic is **not a complete history of every version**.
- **Transactions / exactly-once:** Kafka transactions and EOS operate within **supported Kafka boundaries**. They **do not automatically make external PostgreSQL writes or HTTP calls happen once**.

Its Spring counterpart is **Spring for Apache Kafka** (`KafkaTemplate`, `@KafkaListener`), not `RabbitTemplate`. Sharing the Spring ecosystem does not mean ACK, DLQ, serialization, or transaction configs carry over verbatim from Spring AMQP.

### 4.2. Pulsar: Worth Evaluating for Subscriptions and Multi-Tenancy

Apache Pulsar offers topics, varied subscription modes, retention, backlogs, and configurable replication. Pulsar is worth evaluating when multi-tenancy, geo-replication, or diverse subscription patterns matter.

Having features on paper does not prove efficiency: benchmark storage costs, latency, and throughput; evaluate running separate broker/storage layers, partitioning, ACLs, consumer progress, upgrades, and backups. Never choose it merely for the slogan "queues and streams in one."

### 4.3. NATS JetStream: Core Pub/Sub vs. Persistent Streams

NATS Core delivers fast messaging with semantics distinct from durable logs. **JetStream** adds streams, persistent storage, publish acknowledgements, and durable/pull consumers. JetStream supports multiple **retention policies** (limits, interest, or work-queue); the chosen policy governs whether records remain after ACK.

Hence neither "NATS never persists messages" nor "JetStream always replays everything after ACK" is accurate. Under the right policy and bounds it can serve work queues or event replay, provided you verify persistence, ACK timeouts, redelivery limits, consumer lifecycles, and cluster topology.

### 4.4. Managed Cloud Services: Less Ops, New Semantics to Learn

**Amazon SQS** offers Standard and FIFO queues. Standard provides at-least-once delivery without strict ordering; FIFO adds **message group IDs** and bounded deduplication/ordering. Consumers receive a message and delete it upon completion; **visibility timeout** is not an AMQP `basicAck`. If visibility expires mid-processing, the message reappears—requiring idempotency.

**Google Cloud Pub/Sub** uses topics and subscriptions with configurable ordering/replay depending on subscription type. Setting an *ordering key* does not yield global ordering; replay depends on retention and service limits. Even when exactly-once delivery is enabled, it carries **explicit scope and conditions** and never wraps external DB writes into an atomic transaction.

**Azure Service Bus** supports queues, topics/subscriptions, dead-letter subqueues, and **sessions** for grouped ordering. Locks, settlement, and duplicate detection apply within fixed windows and never replace business transaction controls.

All managed services require accounting for **service limits, regional availability, IAM/auth, encryption, network egress, quotas, request/throughput/storage pricing, and outage recovery**. Estimate costs from real payloads and regions rather than generic textbook numbers.

### 4.5. Redis Streams and SQL Queues: Pragmatic When Infrastructure Already Exists

Redis Streams provide stream IDs, `XREADGROUP`, `XACK`, and pending entries for consumer groups. They handle many small-to-medium flows well, provided you engineer durability (AOF/RDB, HA/replication), trimming/retention, pending-entry reclaiming, and failover safety. Already running Redis as a cache **does not automatically qualify** Redis Streams as a strict-durability event store.

At moderate throughput, a **database-backed job table** can be economical and simple: a `jobs` table, SQL transactions, and workers polling via `FOR UPDATE SKIP LOCKED` or claim leases. It minimizes moving parts at the cost of putting load on the database and writing retry/lease/dead-job/cleanup logic yourself. Not ideal for high-volume event streaming.

## 5. Problem-to-Solution Matrix

| Problem | Good starting candidates | Why | Verify before finalizing |
|---|---|---|---|
| Dispatch PDF generation job to one worker | RabbitMQ classic/quorum queue, SQS, Service Bus queue | Competing consumers, retries, and DLQ | Durability, cost, runtime vs. visibility/ACK |
| Send email after payment | Queue + outbox/idempotency | Action command, no delivery-history replay needed | Prevent duplicate emails, bound retries |
| Deliver `OrderPaid` to billing, inventory, notification | RabbitMQ exchange + 3 queues | Independent fan-out and ACKs | Any long-term replay requirement? |
| Rebuild search index from `OrderPaid` history | RabbitMQ Streams, Kafka, or Pulsar | Retains records, offsets, and replay | Retention, disk, consumer lag, schema evolution |
| High-rate clickstream events/sec | Kafka/managed log, RabbitMQ Streams, Pub/Sub | Sequential append/read, multiple readers | Real throughput, bytes/s, cost, partitioning |
| Short-lived real-time telemetry | NATS Core, RabbitMQ, or suitable managed pub/sub | Prioritizes latency, routing, and simplicity | Tolerable loss if subscribers go offline? |
| Fraud analytics needing 60-day reprocessing | Kafka/stream with matching retention, or archive + replay | Independent reads, model retraining | Retention capacity, PII, backfill duration |
| Single job taking 20 minutes | Queue/managed queue with matching timeout/lease | Preserves job ownership, retries on worker crash | Visibility/consumer timeouts and idempotency |
| Integrating legacy AMQP 1.0 system | Generic AMQP 1.0 client / compatible broker | Protocol-level interoperability | Addressing, settlement, auth, broker quirks |
| Millions of tenants, multi-region replication | Evaluate Pulsar, Kafka, and managed services | Multi-tenancy, geo-replication, and ops dominate | Cross-region latency, failover, governance, cost |
| Very low-volume triggers needing SQL atomicity | Outbox + SQL worker; add queue later if needed | Same DB transaction, minimal infra | Poll latency, lock contention |
| Multi-year immutable history | Object storage / event archive + index, optionally paired with broker | Broker retention is not a compliance archive | Legal holds, deletion, backups, replay access |

**This is a shortlist, not a mandate.** A cloud-managed queue may beat self-hosted RabbitMQ for the same job if a team wants zero cluster ops; conversely, an organization already running RabbitMQ smoothly can stick with queues without adding another system.

## 6. Practical Decision Tree

~~~mermaid
flowchart TD
    A["Start: define message intent and SLOs"] --> B{"Need to retain and replay<br/>events after processing?"}
    B -->|No| C{"One job executed by<br/>one worker?"}
    C -->|Yes| D["Queue: RabbitMQ / managed queue"]
    C -->|No| E{"Multiple subscribers<br/>receive the same event?"}
    E -->|Yes| F["Exchange + multiple queues<br/>or managed pub/sub"]
    E -->|No| G["Re-evaluate: is a broker needed?"]
    B -->|Yes| H{"Volume, ecosystem,<br/>and reader count?"}
    H -->|"Fits RabbitMQ infra"| I["RabbitMQ Streams"]
    H -->|"Data platform / large logs"| J["Kafka / Pulsar / managed log"]
    H -->|"Smaller workload or existing infra"| K["JetStream / Redis Streams<br/>or benchmarked alternative"]
    D --> L["Verify correctness, cost, and operations"]
    F --> L
    G --> L
    I --> L
    J --> L
    K --> L
~~~

**How to use this tree:** its branches are **architectural hypotheses**, not rigid exclusives. A stream can act as a job queue, managed pub/sub can retain history, and a RabbitMQ exchange can fan out. Finalize only after verifying routing, retention, failure modes, security, benchmarks, and operational readiness.

### 6.1. Weighted Scoring

When two or three candidates remain, use a weighted scorecard. Suppose a team must retain events for 30 days:

| Criterion | Sample weight | 1–5 scoring basis |
|---|---:|---|
| Full 30-day replay and backfill | 25% | Verified retention, offsets, and recovery behavior |
| Throughput + p99 latency meeting SLO | 20% | Benchmarked on real workload, not marketing claims |
| 12-month total cost | 15% | Compute, disk, replication, request/egress, ops labor |
| Fault tolerance / DR | 15% | Failover, backup/restore, RPO/RTO, regional scope |
| Integration with existing stack | 10% | Code/schema changes, team skills, observability |
| Security / compliance | 10% | IAM/vhost/ACLs, TLS, auditing, PII retention, residency |
| Future flexibility | 5% | Additional consumers, ecosystem, portability |

Compute **total score = Σ (weight × criterion score)** alongside hard disqualifiers: if a candidate **fails a mandatory data requirement** (for instance, unacceptable event loss), disqualify it regardless of a high weighted score. Product, security, ops, and engineering should agree on weights per use case.

**Never treat illustrative weights as real measurements.** Products evolve limits, pricing, and regional behavior; record exact test configs and data sources alongside every score.

## 7. What Never Changes Regardless of Broker Choice?

### 7.1. Delivery Guarantees Do Not Equal Business Guarantees

| Concept | Guarantee level | Failure case to plan for |
|---|---|---|
| **At-most-once** | May lose messages; no active redelivery | Broker/consumer fails after delivery is treated as settled |
| **At-least-once** | May redeliver; aims to avoid lost deliveries under config | Consumer commits DB before ACK/checkpoint is saved |
| **Broker-level dedup / exactly-once feature** | Deduplication/transactions within a **bounded scope** | Does not cover external HTTP APIs or SQL outside that scope |
| **Exactly-once business effect** | A business mutation applies only once | Requires idempotency, DB transactions, stable keys, and/or workflows |

Example: a payment service receives `ChargePayment(paymentId=p100)`, commits the DB, and drops its connection before consumer ACK. The broker redelivers the message. "Broker guarantees at-least-once" helps **avoid dropping deliveries**, yet the listener must never charge twice.

**Safe design:**

- Producer generates a **stable `eventId` or `commandId`**, kept constant across retries of the same operation.
- Consumer records the processed marker and business mutation inside **the same transaction** when sharing a database.
- For external APIs (email/payment), pass an **idempotency key** or design a dedicated outbox/state machine; local SQL transactions cannot roll back HTTP calls.
- ACK or checkpoint only after business effects are persisted per contract.
- Bound retries with backoff; isolate permanent failures so they never stall the entire pipeline.

### 7.2. Transactional Outbox Is a Broker-Agnostic Pattern

~~~mermaid
sequenceDiagram
    participant API as Order API
    participant DB as Orders DB
    participant REL as Outbox relay
    participant MQ as Broker / Stream
    participant CON as Consumer
    API->>DB: COMMIT order + outbox_event(PENDING)
    REL->>DB: Claim unsent event
    DB-->>REL: eventId, payload
    REL->>MQ: Publish eventId=e42
    MQ-->>REL: Publish result / confirm
    REL->>DB: Mark SENT on positive confirm
    MQ->>CON: Deliver e42
    CON->>CON: Idempotency / business processing
    CON-->>MQ: ACK / checkpoint after commit
~~~

If the relay publishes and crashes before updating `SENT`, the event is sent again. **An outbox typically produces at-least-once publication**, not system-wide exactly-once—which is why consumers still need deduplication. Conversely, marking `SENT` before broker confirmation risks losing events if the broker never stored them.

PostgreSQL outbox example:

~~~sql
CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX outbox_ready_idx
    ON outbox_event (status, next_attempt_at, created_at);

CREATE TABLE processed_event (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Production relays need **claims/leases**, retry backoff, dead-worker recovery, and race-free updates across instances. Consumers must rely on unique constraints for idempotency; a two-step `SELECT EXISTS` followed by an insert without locking/transactions is vulnerable to races.

### 7.3. Ordering Only Has Meaning Within an Explicit Scope

Suppose we have:

~~~text
OrderCreated(orderId=7, version=1)
OrderPaid(orderId=7, version=2)
OrderShipped(orderId=7, version=3)
~~~

No broker automatically guarantees all three finish in order at the consumer. Reordering causes include:

- Multiple producers, channels, or partitions emitting concurrently.
- Consumer concurrency > 1 with varying HTTP/DB execution times.
- Version 2 hitting retry/DLQ while version 3 processes ahead.
- Changing partition counts or routing strategies during scaling.

When per-`orderId` ordering matters, combine a **consistent partition/shard key**, event versions, and consumer version checks before commit. Kafka/stream offsets within one partition or a single active consumer on a queue only govern **delivery/read order in that scope**—they never fix events emitted with wrong versions.

### 7.4. Retries and DLQs Are Application Contracts, Not Feature Checkboxes

| Work queue | Stream / log |
|---|---|
| Listener fails → NACK/reject/requeue per policy | Record fails → decide whether to advance checkpoint |
| Can use DLX, TTL retry queues, parking queues | Can pause partition, retry in reader, write quarantine, or publish to retry topic/queue |
| Too many requeues create hot loops | A poison record can stall offsets and push lag past retention |
| Once ACKed, message leaves queue | Checkpointing never deletes records; retention cleans up |

Every viable workflow must specify **which errors retry, max attempts, backoff, when to quarantine, who recovers, and how to observe**. Never copy RabbitMQ's `basicNack` assumptions straight into Kafka, SQS, or Pub/Sub.

## 8. Architectural Patterns Used Alone or Combined

### 8.1. Work Queue + DLQ for Bounded Tasks

~~~mermaid
flowchart LR
    API["Order API"] --> OB["Outbox / durable intent"]
    OB --> P["RabbitTemplate"]
    P --> EX["billing.commands.x"]
    EX --> Q["billing.jobs.q"]
    Q --> W["Billing workers"]
    W -->|"ACK after commit"| DB["Billing DB"]
    W -->|"Permanent error / retries exhausted"| DL["billing.parking.q"]
~~~

**Use when:** workers split tasks, messages need no post-ACK replay, and retries + parking lots matter. Pick classic or quorum queues based on durability/quorum/SLO requirements.

**Primary risks:** duplicate command publishes, worker crashes after commit, unbounded poison-message requeues. Pair with an outbox when intent cannot be lost and idempotent consumers.

### 8.2. Event Log + Replayable Projections

~~~mermaid
flowchart LR
    ORD["Orders DB + outbox"] --> REL["Relay"]
    REL --> LOG["Event stream / topic"]
    LOG --> SEARCH["Search projection"]
    LOG --> ANALYTICS["Analytics"]
    LOG --> AUDIT["Audit consumer"]
    SEARCH --> CP["Checkpoint / offset"]
    ANALYTICS --> CP
    AUDIT --> CP
    LOG --> ARC["Archive / snapshot if long retention needed"]
~~~

**Use when:** multiple independent readers consume the same events and need logic rebuilds or backfills. If retention is shorter than possible consumer downtime, add archives/snapshots. Any consumer able to rewind time must stay **compatible with older schemas** and avoid re-triggering non-repeatable external effects (such as resending customer emails during analytics replays).

### 8.3. Combining an Event Stream with a Task Queue

~~~mermaid
flowchart LR
    OS["Orders service"] --> EVT["orders.events.stream"]
    EVT --> PROJ["Search/analytics: replay"]
    EVT --> ADAPT["Event-to-command adapter"]
    ADAPT --> EX["notifications.commands.x"]
    EX --> JOB["email.jobs.q"]
    JOB --> EMAIL["Email workers: ACK/retry/DLQ"]
~~~

**Use when:** you want retained event history alongside job-queue semantics for one-time actions. The event-to-command adapter must also be **idempotent**: if replaying `OrderPaid(e42)` generates fresh distinct commands, downstream workers could send duplicate emails.

### 8.4. Request/Reply and User-Facing Synchronicity

Not every call belongs on a broker. When a user clicks "Check current price" expecting an answer in a few hundred milliseconds, HTTP/gRPC is often simpler than broker request/reply. RabbitMQ RPC/request–reply works when services already communicate via messaging contracts, yet still demands timeouts, correlation IDs, reply routing, cancellation, and awareness that **work may complete even after the caller times out**.

Never push every operation onto a queue assuming synchronous UX still holds. Pick the **communication pattern** first, then pick the transport.

## 9. Spring AMQP Example: Choosing a RabbitMQ Work Queue

Here **one task executes on one consumer** with retry/parking and no post-ACK replay. In Spring AMQP, declare a direct exchange, durable queue, and dead-letter topology:

~~~java
import org.springframework.amqp.core.*;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingQueueTopology {
    public static final String COMMAND_EXCHANGE = "billing.commands.x";
    public static final String JOB_QUEUE = "billing.jobs.q";
    public static final String JOB_KEY = "invoice.create";
    public static final String DLX = "billing.parking.x";
    public static final String PARKING_QUEUE = "billing.parking.q";
    public static final String PARKING_KEY = "invoice.failed";

    @Bean
    DirectExchange billingCommands() {
        return new DirectExchange(COMMAND_EXCHANGE, true, false);
    }

    @Bean
    DirectExchange billingParkingExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue billingJobs() {
        return QueueBuilder.durable(JOB_QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(PARKING_KEY)
                .build();
    }

    @Bean
    Queue billingParkingQueue() {
        return QueueBuilder.durable(PARKING_QUEUE).build();
    }

    @Bean
    Binding billingJobBinding(
            @Qualifier("billingJobs") Queue queue,
            @Qualifier("billingCommands") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(JOB_KEY);
    }

    @Bean
    Binding billingParkingBinding(
            @Qualifier("billingParkingQueue") Queue queue,
            @Qualifier("billingParkingExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(PARKING_KEY);
    }
}
~~~

A producer publishing a **stable command ID**:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public void publishInvoiceCommand(
        RabbitTemplate template, UUID commandId, String json) throws Exception {
    MessageProperties props = new MessageProperties();
    props.setMessageId(commandId.toString());
    props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
    props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

    Message message =
            new Message(json.getBytes(StandardCharsets.UTF_8), props);
    CorrelationData attempt =
            new CorrelationData(UUID.randomUUID().toString());

    template.send(
            BillingQueueTopology.COMMAND_EXCHANGE,
            BillingQueueTopology.JOB_KEY,
            message,
            attempt);

    CorrelationData.Confirm confirm =
            attempt.getFuture().get(10, TimeUnit.SECONDS);
    if (!confirm.isAck() || attempt.getReturned() != null) {
        throw new IllegalStateException("Publish not confirmed/routed");
    }
}
~~~

Required configuration for correlated confirms and mandatory returns:

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 8
        prefetch: 16
        default-requeue-rejected: false
~~~

This is a **testing baseline**, not a universal optimum. `default-requeue-rejected: false` routes unhandled errors to reject/dead-letter rather than hot requeuing. The sample topology sends failures straight to the **parking queue** with no automatic delayed retry. When transient retries are needed, add bounded retries and backoff instead of dumping every brief network blip into permanent parking.

Consumer processes synchronously so the container AUTO-ACKs **after the method returns normally**:

~~~java
import java.util.UUID;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class BillingConsumer {
    private final InvoiceService invoiceService;

    BillingConsumer(InvoiceService invoiceService) {
        this.invoiceService = invoiceService;
    }

    @RabbitListener(queues = BillingQueueTopology.JOB_QUEUE)
    public void handle(Message message) {
        String id = message.getMessageProperties().getMessageId();
        UUID commandId = UUID.fromString(id);
        invoiceService.applyOnce(commandId, message.getBody());
        // Returns after DB commit; container ACKs afterward.
    }
}
~~~

`InvoiceService` is a hypothetical business component; `applyOnce` must be implemented with transactions and a unique business key/inbox. If `messageId` is missing or malformed, the listener throws and the message routes to parking per our illustrative policy. Never swallow exceptions and return "success" when the DB write never happened.

**Key takeaway:** the example shows the broker receiving, routing, and delivering messages to the listener, yet **a publisher confirm never confirms the consumer created the invoice**. Track business completion via DB status, reply events, or an explicit workflow.

## 10. Spring AMQP Example: Choosing a RabbitMQ Stream

When the requirement is **retaining events for multiple applications to replay**, declare a **stream queue** in RabbitMQ:

~~~java
import org.springframework.amqp.core.*;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersStreamTopology {
    @Bean
    DirectExchange ordersEventsExchange() {
        return new DirectExchange("orders.events.x", true, false);
    }

    @Bean
    Queue ordersEventsStream() {
        return QueueBuilder.durable("orders.events.stream")
                .withArgument("x-queue-type", "stream")
                .withArgument("x-max-age", "7D")
                .build();
    }

    @Bean
    Binding ordersEventsBinding(
            @Qualifier("ordersEventsStream") Queue stream,
            @Qualifier("ordersEventsExchange") DirectExchange exchange) {
        return BindingBuilder.bind(stream)
                .to(exchange)
                .with("orders.paid");
    }
}
~~~

An AMQP 0-9-1 `RabbitTemplate` can still **publish via an exchange into a stream queue** given matching broker, topology, and client setup:

~~~java
rabbitTemplate.convertAndSend(
        "orders.events.x",
        "orders.paid",
        paidEventJson);
~~~

However:

- `x-queue-type = stream` fixes the queue type at creation time; **you cannot turn an existing classic queue into a stream by redeclaring the same name**.
- `x-max-age = 7D` is an illustrative retention limit; actual retention also depends on segment limits and broker version.
- `RabbitTemplate` above still speaks **AMQP 0-9-1**, not the stream-native protocol.
- To leverage full offset/replay and the Stream Protocol, evaluate **`spring-rabbit-stream`**, `RabbitStreamTemplate`, `StreamListenerContainer`, and the RabbitMQ Java Stream client for your library version.
- Stream consumers must manage **starting offset, checkpoints, replay, lag, and idempotency**. Do not change the queue type alone and assume a plain `@RabbitListener` magically gains those semantics.

### 10.1. Illustrating Correct Offset Handling Order

~~~text
onStreamRecord(eventId, offset, payload):
    beginDatabaseTransaction()
    inserted = inbox.insertIfAbsent("orders-projection", eventId)
    if inserted:
        updateProjection(payload)
    commitDatabaseTransaction()

    storeCheckpoint(offset) // After commit, never before.
~~~

This is **pseudocode**, not a specific Java library API. Crashing between DB commit and checkpoint causes the consumer to re-read the record; the inbox blocks duplicate effects. Advancing the checkpoint past a failing record without a durable quarantine plan risks dropping business updates on restart.

## 11. Leaving RabbitMQ Means Adapting Semantics, Not Just Libraries

When moving to Kafka, SQS, or Pub/Sub, **you cannot swap dependencies** while keeping every `RabbitTemplate` assumption intact:

| Application layer | RabbitMQ AMQP 0-9-1 | What changes on another platform |
|---|---|---|
| Producer API | `RabbitTemplate.convertAndSend` | Kafka producer / `KafkaTemplate`, cloud SDK, or adapter |
| Consumer API | `@RabbitListener` | Kafka / managed subscription listener and native settlement |
| Addressing | Exchange + routing key + queue/binding | Topic/partition, queue URL, subscription resource, subject |
| Publish result | Publisher confirm + returns | Broker-specific publish ack, error, and callback |
| Consume success | `basicAck` / AUTO ack | Offset commit, delete message, ack ID, or settlement |
| Retry | NACK/requeue, DLX/TTL | Retry topic, visibility timeout, redrive policy, or consumer retry |
| Ordering | Single consumer / suitable shard | Partition key, message group ID, sessions, or ordering key |
| Observability | Ready/unacked, confirms, redeliveries | Lag, offsets, pending/visibility, subscription backlog |
| Security | RabbitMQ user/vhost/permissions, TLS | ACL/SASL, IAM, workload identity, private endpoints |

An **application interface** like `EventPublisher.publish(event)` isolates transport code, yet never makes brokers semantically identical. Express the **business contract** in the interface: event ID, ordering key, async outcomes, retryability, and routing errors. Platform-specific features like replay, subscription seeks, or dead-lettering often need dedicated APIs rather than forcing everything through an overly thin abstraction.

### 11.1. Prerequisites Before Switching Brokers

1. Inventory every feature currently relied upon: exchange/topic routing, header mapping, persistent delivery, publisher confirms, RPC, TTL, delayed retries, DLQs, transaction synchronization, batch listeners.
2. List every task/event needing per-key ordering and map it to the new broker's equivalent model.
3. Write integration tests for **business outcomes**, not just asserting `publish()` throws no exceptions.
4. Plan data/backfill: where old events live, whether replay is needed, and what offset marks cutover.
5. Plan cross-broker deduplication: the same `eventId` may arrive from both old and new paths.
6. Stand up ops and security: IAM/secrets/TLS, quotas, metrics, alerts, backups, and incident playbooks.

## 12. Migrating from a Queue to a Stream or Another Broker

Swapping messaging systems under live production traffic is a **data and semantics migration**, not just deploying a new client library. A common migration layout:

~~~mermaid
flowchart TD
    PROD["Producer / business transaction"] --> OB["Canonical outbox"]
    OB --> ROUTE["Relay / migration adapter"]
    ROUTE --> OLD["Old queue / broker"]
    ROUTE --> NEW["New stream / broker"]
    OLD --> OC["Old consumer"]
    NEW --> NC["New consumer"]
    OC --> BIZ["Business DB / side effect"]
    NC --> BIZ
    BIZ --> DEDUP["Idempotency by eventId"]
~~~

This diagram shows parallel capability; **never let two consumers mutate production data concurrently without proven deduplication and clear ownership milestones**.

### 12.1. Never Dual-Write Blindly from the Request Thread

Risky code pattern:

~~~java
oldRabbitTemplate.convertAndSend(...);
newKafkaTemplate.send(...);
orderRepository.save(...);
~~~

These three operations **do not share an atomic distributed transaction**. If the old broker publish succeeds and the new broker fails, the two systems diverge. If the DB rolls back after a broker already received an event, consumers observe an event whose source state never committed.

A far more reliable path is one **canonical outbox** committed alongside business data; the relay tracks send/ack state **independently per destination**. During migration, explicitly designate which destination drives real business effects and which serves only shadow reads.

### 12.2. Recommended Migration Steps

1. **Freeze the event contract**: `eventId`, `aggregateId`, version, schema, timestamp, ordering key, content type, and privacy tier.
2. **Inventory all topology**: exchanges/queues/bindings, retry/DLX, consumer counts, ACLs, publisher confirms, TTL, payload sizes, and admin tools.
3. **Provision the target broker/stream** with its own network/TLS/ACLs, retention, partitions/replication, and monitoring; keep the old source intact.
4. **Build adapters/relays** from the canonical source. When backfilling, use snapshots or event archives with explicit watermarks to avoid gaps or uncontrolled overlaps.
5. **Shadow-consume** the target into an isolated DB or projection; **never trigger real external side effects** until verified.
6. **Compare outputs**: unique `eventId` counts, missing/duplicate rates, p95/p99 latency, per-aggregate order, and schema compatibility.
7. **Canary ownership**: shift a controlled subset of tenants/keys to the target consumer, guaranteeing each business effect has one owner or idempotency protection.
8. **Cut over at a clear watermark**: record timestamps, sequences/watermarks, and backlog states on both sides; keep rollback viable while still supported.
9. **Monitor post-cutover**: consumer lag, retries/DLQs, outbox pending, duplicate detections, and business outcomes.
10. **Decommission**: retire the old broker only after retention/buffers drain, audits clear, and data transfer is verified.

If the new stream only ingests messages **from cutover onward**, it does not automatically inherit already-ACKed history from the old queue. **Gone data cannot be backfilled** unless your app retains an event store, outbox archive, DB change history, or another valid reconstruction source.

### 12.3. Preserving Order During Migration

Suppose `OrderPaid(v2)` went out on the old queue, yet `OrderShipped(v3)` reaches the new stream first. The new consumer might apply v3 before v2 arrives. Migration checkpoints must be governed **by aggregate key and version**, not wall-clock alignment between two brokers.

Mitigations:

- **Migrate shard by shard / key by key** after draining older events for that shard, if workload permits.
- Include event versions so consumers only apply the next expected version, buffering/retrying/quarantining gaps within bounds.
- For archive backfills, use explicit watermarks or committed offsets—never infer cross-broker order from publish timestamps.
- If changing partition counts, re-check key routing before and after cutover because hash mappings shift.

### 12.4. Rollback Must Account for Already-Processed Target Messages

Rolling back **is not just pointing endpoints back to old RabbitMQ**. If the new broker/consumer already applied business effects, switching back to the old source can reprocess events.

A safe rollback needs answers to: which `eventId`s already committed on the target, is old data still retained, what offsets/watermarks exist, can old consumers handle remaining events without duplicating effects, and are there new schemas old consumers cannot parse?

Once rollback ceases to be safe, you may need to **roll forward**, run targeted repair, or restore from snapshots per playbook. Never assume Kafka, Pulsar, or SQS downgrades or replays identically to a RabbitMQ queue.

## 13. Benchmarking to Compare Candidates

A fair benchmark holds **semantics** and **workload** constant. Comparing throughput between one broker running durable replication + confirms and another running non-durable + fire-and-forget is meaningless.

### 13.1. Fixing the Workload Parameters

| Variable | Must record |
|---|---|
| Payload | Mean/p95/p99 size, JSON/Avro/Protobuf, header count, compression |
| Producer | Instance count, batch size, max in-flight, confirm/ack policy, network |
| Consumer | Group/reader count, concurrency, simulated vs. real DB work, max in-flight |
| Durability | Persistence/replication settings, acks, disk flush, failure assumptions |
| Routing | Fan-out factor, key distribution, number of queues/topics/partitions |
| Retention | Duration/size limits, compaction, behavior under slow consumers |
| Faults | Broker restarts, network drops, consumer crashes, poison messages |
| Environment | CPU/RAM, disk type, region, TLS, broker version, client version |

### 13.2. Measuring What Users Actually Feel

- **End-to-end latency:** from business commit of send intent until downstream commits its effect and ACKs/checkpoints.
- **Publish latency:** from publish attempt start until broker settlement per policy, including timeouts/in-flight.
- **Consumer lag:** backlog count and age of waiting messages, not raw counts alone.
- **Business throughput:** unique `eventId`s successfully applied per second, not raw delivery callbacks.
- **Duplicate/lost-event checks:** duplicates safely suppressed, missing events, pending outbox counts.
- **Recovery:** time to recover after broker/client restarts, time to drain backlog, and data missed if lag exceeds retention.
- **Cost:** compute, disk, egress, requests, licenses, support, engineering/on-call effort, and disaster recovery.

### 13.3. Recommended Benchmark Experiments

| Test | Queue candidate | Stream / log candidate | Conclusion to extract |
|---|---|---|---|
| Steady-state publish + consume | RabbitMQ queue → worker ACK | Record append → reader checkpoint | Committed throughput and p99 latency |
| 5-service fan-out | Exchange → 5 queues | 5 reader groups/subscriptions | Cost and independent lag |
| Consumer offline 24 hours | Queue backlog/TTL and disk | Offset lag vs. retention | Whether catch-up succeeds without loss |
| 7-day replay | ACKed data gone from queue | Seek offset within retention | Meets rebuild requirement or not |
| Poison event | NACK/retry/DLQ | Pause/retry/quarantine/checkpoint | Blocks whole pipeline or breaks order? |
| Lost publisher confirm | Retry same ID; duplicates possible | Retry same ID; duplicates possible | Downstream idempotency holds |
| Single broker node failure | Quorum/HA per topology | Replication/quorum per platform | RTO, durability, and cost |
| Short 10× traffic burst | Channels/prefetch/consumer scaling | Partitions/producer batching/reader lag | How backpressure behaves |
| One-year backfill | Needs archive/event store | Retention vs. archive adequacy | Avoid mistaking streams for infinite storage |

**Select technology only after measuring your own workload**, or at minimum a representative proof of concept. Without measurements, label any choice an **unverified hypothesis**—never assert "Kafka is always faster than RabbitMQ" or vice versa.

## 14. Operational Cost, Security, and Data Governance

A broker choice must weigh factors invisible in the client API:

### 14.1. Total Cost of Ownership (TCO)

~~~text
TCO ≈ Compute
    + Disk / replication / retention
    + Network egress / requests
    + Backup / DR and standby environments
    + Security / compliance / audit
    + On-call, upgrades, and incident response
    + Migration, training, and long-term operations
~~~

A managed service may charge higher direct usage fees than a tiny self-hosted cluster while drastically cutting backup, patching, cluster ops, and on-call burden. Conversely, at high throughput and multi-day retention, network egress or replicated storage can dominate spend. **Never compare per-message fees in isolation against full cluster TCO.**

### 14.2. Data Access and Replay Risks

Replay introduces extra risks:

- Any user or service authorized to read a stream can access **historical data**, not just live events.
- Long retention can conflict with PII deletion mandates or storage limits.
- A new consumer replaying history must never accidentally resend emails or re-charge cards if its contract only permits projections.
- Enforce TLS, ACL/IAM, secret rotation, network isolation for Management/APIs, and auditing on sensitive reads.

For managed brokers, verify **data residency**, encryption/KMS, audit logs, IAM scoping, and private networking. For self-hosted RabbitMQ/Kafka/Pulsar, verify backup/restore and DR **by testing them**, not merely drawing diagrams.

### 14.3. Team Skills and Operational Debt

A team already equipped with RabbitMQ, runbooks, Prometheus dashboards, alerts, and specialists holds a strong **operational advantage** over adding Kafka or Pulsar for one new workload. Conversely, if the org already runs a managed Kafka data platform with a schema registry, CDC, and governance, standing up RabbitMQ Streams for the same role carries integration overhead too.

Pick **the fewest platforms needed to satisfy required contracts**; avoid "every microservice picks its own broker" without strong justification and dedicated operational capacity.

## 15. Three Sample Selection Scenarios

### 15.1. Invoice Generation Service: Choose a Work Queue

**Context:** an API creates an order in PostgreSQL and must generate an invoice without blocking the HTTP response. Four workers run; each job takes 0.2–2 seconds; transient errors should retry, malformed payloads must be quarantined. No need to replay completed jobs.

**First candidate:** PostgreSQL transactional outbox → RabbitMQ direct exchange → durable work queue → competing `@RabbitListener` workers, ACK after DB commit, bounded retries, and a parking queue.

**Queue type decision:** if strict node-failure resilience is required and cluster ops support it, evaluate **quorum queues** alongside durability and publisher confirms; under lighter HA constraints, classic queues still warrant assessment against RabbitMQ docs and organizational policy.

**Do not choose a stream just because** analytics might want it someday: invoice history belongs in a database or archive; if domain-event replay for projections is needed later, add a dedicated event stream then.

### 15.2. Rebuilding Order Reporting Tables: Choose a Stream / Log

**Context:** one search service and two analytics pipelines all read `OrderPaid`. When bugs surface, teams must fix code and replay at least 14 days of history—even for already-processed events.

**First candidate:** RabbitMQ Streams if RabbitMQ ops are already mature and retention/capacity/stream-native APIs fit; or Kafka/managed event log if a suitable data platform already exists.

**Mandatory requirements:** versioned event schemas, stable `eventId`, ordering key by `orderId`, offset/checkpoint after DB commit, inbox deduplication, retention headroom for downtime + reprocessing, and snapshots/archives when history exceeds retention.

**Common failure point:** a consumer lags 16 days while retention is 14 days, making full replay impossible. Alert on **consumer lag relative to retained history**, not raw message counts alone.

### 15.3. Cross-Cloud Integration Platform: Evaluate Managed Services

**Context:** multiple teams deploy on cloud infrastructure aiming to shrink broker on-call overhead, needing IAM/private networking, regional availability, and clear quotas.

**Candidates to POC:** managed queues/pub-sub such as SQS, Pub/Sub, Service Bus, or managed Kafka matching the cloud provider and event traits; never force a RabbitMQ topology if a cloud-native service fits better.

**Deciding questions:** cross-region latency, request/egress pricing, data residency, locks/visibility timeouts, retry/redrive mechanics, per-key/session ordering, replay/retention, IAM permissions, Java SDK maturity, and exit strategy.

**Sample takeaway:** if an app only dispatches one-off jobs inside AWS, SQS can cut ops burden. If the same org needs replay and high-volume event processing across groups, evaluate a managed log. No generic answer holds without real SLAs and benchmarks.

## 16. Misconceptions to Avoid

| Misconception | Accurate understanding |
|---|---|
| "Kafka is always better than RabbitMQ due to higher throughput." | Benchmark durability, routing, partitioning, real workloads, and TCO. |
| "RabbitMQ only does queues, not streams." | RabbitMQ supports stream queues, the Stream Protocol, and super streams. |
| "Quorum queues are replicated event logs, so they support replay." | Quorum queues still delete ACKed messages—they do not retain ACKed history for replay. |
| "Multiple services consuming an event requires Kafka." | RabbitMQ exchanges + multiple queues fan out with independent ACKs. |
| "Streams handle all errors via queue-style ACK/NACK." | Stream-native consumers manage offsets/checkpoints, retry/quarantine, and retention separately. |
| "Adding more consumers always increases speed." | Queue/partition distribution and DB/API capacity often become the bottleneck. |
| "A partitioned log guarantees system-wide ordering." | Ordering holds per partition/key; concurrent processing can still reorder completion. |
| "Broker exactly-once means the DB can never be updated twice." | Broker transaction scope excludes external DBs/HTTP; idempotency is still required. |
| "Publisher confirm ACK proves the consumer processed the event." | Publish confirm and consumer ACK/checkpoint are two separate milestones. |
| "A durable queue can never lose a message." | Depends on persistent delivery, confirms, topology, replication, and failure windows. |
| "An outbox makes publishing exactly-once." | Outboxes persist intent durably; relays can still duplicate publishes on uncertain outcomes. |
| "Streams retain data until every consumer finishes reading." | Retention can expire records before slow readers catch up. |
| "SQS FIFO automatically guarantees all business effects run once." | FIFO ordering/dedup has scoped windows; application side effects still need guards. |
| "Managed brokers require zero operations." | Still need IAM, quotas, monitoring, cost controls, retries, incident response, and lifecycle management. |
| "Swapping `RabbitTemplate` for `KafkaTemplate` completes migration." | Must migrate routing/offsets/retries/ordering, historical data, and operations. |
| "Dual-writing to two brokers is always safe." | Two publishes and DB commits are not atomic; use a canonical outbox/relay and dedup. |
| "A system must use one single broker for every message." | Combining queues and streams works when goals are clear, while keeping complexity bounded. |

## 17. Checklist and Architecture Decision Record (ADR) Template

### 17.1. Mandatory Checklist

1. **Message contract:** command/job or domain event? Identifier keys, schema version, payload size, and ownership defined?
2. **Recipients:** one worker, one competing-consumer group, or multiple independent readers? Future readers expected?
3. **Replay:** must events be re-read after ACK, for how long, and from what source beyond retention?
4. **Durability:** publisher confirm/ack policies, replication/quorum, backups, and RPO/RTO verified?
5. **Ordering:** which aggregate needs ordering? Routing/partition keys and out-of-order version gaps handled?
6. **Idempotency:** stable `eventId`, inbox/unique keys, and non-DB external side effects designed?
7. **Failures:** bounded retries, backoff, poison messages, DLQ/quarantine, timeouts, and checkpoint recovery?
8. **Scaling:** producer count, partitions/queues, consumers, prefetch/in-flight, CPU/DB pools, and backlog sizing?
9. **Security:** TLS, IAM/vhost/ACLs, secrets, private networking, replay permissions, and PII controls?
10. **Operations:** clear ownership for upgrades, incidents, observability, retention, backup/restore, and DR?
11. **Cost:** compute/disk/egress/requests/support and engineering hours estimated at peak + retention?
12. **Migration:** if switching brokers, plans for backfill, shadow reads, canary, cutover/rollback, and cross-source dedup?
13. **POC:** benchmarked with realistic workloads, real DB writes, broker restarts, disconnects, and slow consumers?
14. **SLOs:** defined p95/p99 end-to-end latency, commit throughput, duplicate rates, recovery time, and lag thresholds?

### 17.2. ADR Template to Record the Decision

~~~markdown
# ADR: Choosing Messaging Technology for <flow-name>

## Context
- Message types, producer/consumer counts, throughput, payload sizes
- Routing, replay/retention, ordering, and failure assumptions

## Non-negotiable requirements
- RPO/RTO, delivery guarantees, sensitive data, regions, budget

## Candidates
- Option A: RabbitMQ queue (classic/quorum)
- Option B: RabbitMQ Streams
- Option C: Another broker or managed service

## Evidence
- POC setup, p95/p99 metrics, load, recovery, cost
- Compatibility with existing stack and migration effort

## Decision
- Selected option and rationale; accepted trade-offs

## Consequences
- Runbooks, monitoring, schemas, idempotency, DLQ/replay
- Implementation plan, rollback plan, review date
~~~

A strong ADR **never just names the winning broker**. It documents rejected options, assumptions that would force a revisit (e.g., replay window growing from 7 days to 1 year), and how to measure success post-launch.

### Official References for Version-Specific Verification

- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, `@RabbitListener`, confirms, listener containers, and Stream integration.
- [RabbitMQ Queues](https://www.rabbitmq.com/docs/queues), [Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues), [Streams](https://www.rabbitmq.com/docs/streams): queue types, replication, retention, and replay.
- [RabbitMQ Reliability Guide](https://www.rabbitmq.com/docs/reliability): publisher confirms, consumer ACKs, and failure modes.
- [Apache Kafka Documentation](https://kafka.apache.org/documentation/), [Spring for Apache Kafka](https://docs.spring.io/spring-kafka/reference/): topics/partitions, offsets, transactions, and Spring APIs.
- [Apache Pulsar Documentation](https://pulsar.apache.org/docs/): topics, subscriptions, retention, replication, and operations.
- [NATS JetStream](https://docs.nats.io/nats-concepts/jetstream): persistent streams, retention policies, and consumers.
- [Amazon SQS Developer Guide](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/welcome.html): Standard/FIFO, visibility timeouts, and redrive.
- [Google Cloud Pub/Sub](https://cloud.google.com/pubsub/docs/overview): topics/subscriptions, ordering, retention, and replay.
- [Azure Service Bus Messaging](https://learn.microsoft.com/azure/service-bus-messaging/service-bus-messaging-overview): queues, topics/subscriptions, sessions, and dead-lettering.
- [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/): stream IDs, consumer groups, and pending messages.

**Conclusion:** Choose a **queue** when the priority is *dispatching and completing tasks* via competing consumers and ACK/retry/DLQ; choose a **stream/log** when you need *event retention, replay, and multiple independent reader groups*; and evaluate **another broker or managed service** when scale, cloud ecosystem, multi-tenancy, security, or operational cost genuinely tilts the balance. In every case, design **event IDs, publisher outcomes, ACKs/checkpoints, idempotency, bounded retries, observability, and recovery** before tuning raw throughput. The best tool is the one that satisfies your business contract with **operable, verifiable complexity**—not the one with the longest feature checklist.
