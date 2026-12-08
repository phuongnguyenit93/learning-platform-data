# Producer Acknowledgement and Message Durability on Alibaba Cloud

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud: from accounts/RAM, VPC, ECS, OSS, databases, containers, and serverless to messaging, event processing, security, observability, and cost management. This lesson in the **Messaging and Event Processing** chapter focuses on **producer acknowledgement (ACK)** and **message durability** — how to determine when a messaging system has accepted an event, how durable the data remains after failures, and what an application must do when it **receives no clear response**.

Context: a **Spring Boot application on ECS/ACK** records a learner's course payment in **ApsaraDB RDS MySQL**, then emits a `PaymentSucceeded` event to **ApsaraMQ for Kafka** or **ApsaraMQ for RocketMQ** to send confirmation emails, grant course access, and update reports. If the API returns "Payment succeeded" while the event is lost, the learner may be charged without receiving course access. Conversely, if the event is emitted twice after a timeout and retry, downstream services may grant access or send duplicate emails.

**Core principle:** a producer ACK is **proof at a single technical boundary**, **not proof** that consumers succeeded, that data is stored forever, that every replica or Region has received it, or that business processing achieved exactly-once semantics. Real durability requires examining **broker persistence and replication mechanics, replica quorum conditions, network/leader failures, retention, timeouts/retries, atomicity with RDS, and idempotency/reconciliation**.

> **Scope:** This lesson uses **ApsaraMQ for Kafka** and **ApsaraMQ for RocketMQ 5.x** as primary examples, plus a comparison with **Simple Message Queue (SMQ, formerly MNS)**. Parameter names, ACK modes, and capabilities depend on **storage/topic type, instance edition, SDK/server version, Region, and protocol**. Content reflects Alibaba Cloud documentation through **2026-11-29**; always verify against the Console and current product docs at deployment time.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **producer send, broker ACK, replication ACK, consumer ACK/offset commit, and business commit**.
2. Map event state milestones from request submission to broker storage, consumption, and side effects.
3. Explain why **timeout ≠ send failed** and why retries can introduce duplicates.
4. Compare **Kafka `acks=0`, `acks=1`, `acks=all/-1`**, **leader/ISR**, `min.insync.replicas`, and replication factor from a durability perspective.
5. Know the differences between **ApsaraMQ for Kafka cloud storage and local storage**; avoid assuming `enable.idempotence=true` works on every topic.
6. Configure a **Kafka Java producer** to await ACKs via `Future<RecordMetadata>` or callbacks and handle errors using stable business keys.
7. Distinguish **RocketMQ 5.x synchronous, asynchronous, and one-way sends**, `SendReceipt`, retries, and unknown outcomes.
8. Understand retention, cross-AZ replication, cross-Region DR, and why ACKs do not turn a broker into an infinite backup.
9. Implement a **transactional outbox** linking RDS commits with pending events alongside **idempotent consumers** protecting side effects.
10. Design timeouts, retry budgets, backoff/jitter, buffering, graceful shutdown, and circuit breakers without dropping events.
11. Observe **send success/failed/unknown rates, latency, retries, in-flight requests, broker throttling, replica health, and consumer lag**.
12. Practice sending messages with Kafka/RocketMQ SDKs, simulate lost ACKs, and plan durability verification in a lab environment.
13. Distinguish "ACK received" from **business-completion SLOs** and follow runbooks when messages risk loss or duplication.
14. Propose distinct configurations and acceptance evidence for telemetry, notifications, and payment/enrollment events.

## 2. Producer ACK Differs from Consumer ACK and Transaction Commit

### 2.1. Five Milestones That Must Never Be Collapsed into One

| Milestone | Responding party | What it confirms | What it **does not** prove |
| --- | --- | --- | --- |
| **A. Accepted locally** | Producer SDK enqueues into local buffer on `send()` | Request accepted inside the client process | That the broker received or stored it |
| **B. Producer ACK** | Broker returns response / `SendReceipt` / Kafka metadata | Broker accepted the send under product/`acks` policy | That consumers read it or business logic succeeded |
| **C. Replica/storage condition** | Broker/ISR/distributed storage | Replicas met the specific durability criteria | Cross-Region DR or infinite retention |
| **D. Consumer ACK/offset commit** | Consumer reports completion or commits progress | Broker knows consumption progress per API | That RDS/OSS/email side effects succeeded if ACKed prematurely |
| **E. Business commit** | DB and business systems | Order/enrollment/payment committed | That downstream events exist without an outbox or transaction protocol |

**Bad example:** in Spring Boot, calling `kafkaProducer.send(record); return 200;`. `send()` **typically returns immediately** with a `Future`; the HTTP response can finish while the record still sits in the application buffer unacknowledged by the broker.

**Another bad example:** a consumer reads an event, sends an ACK or commits the offset **before** writing learner enrollment to RDS. If the JVM crashes after ACK but before the SQL commit, the broker may not redeliver the event, losing the side effect.

### 2.2. Producer ACK Is Not the HTTP Status of Your API

An API may return:

- **`201 Created`** after the RDS order commits — means the order is saved, not that the event reached the broker.
- **`202 Accepted`** after the order + outbox event commit atomically in RDS — promises **asynchronous event processing**, not downstream completion.
- **`200 OK`** after downstream consumer business side effects occur — valid only when the API genuinely waits for and verifies that state.
- **`5xx`** on publish timeout — **does not prove the broker failed to write**; immediate client retries may duplicate events.

Define a clear **contract** stating what the API guarantees upon response, what executes eventually, and where callers inspect final status.

### 2.3. Reference Message Lifecycle

~~~mermaid
sequenceDiagram
  autonumber
  participant C as Client / API
  participant P as Producer SDK
  participant B as Broker leader / storage
  participant R as Replica / durable layer
  participant U as Consumer
  participant DB as RDS / business side effect
  C->>P: Produce event with stable business ID
  P->>P: Enqueue / batch / serialize
  P->>B: Send record / message
  B->>R: Replicate/persist per product settings
  R-->>B: Replication/storage condition met
  B-->>P: Producer ACK / SendReceipt
  P-->>C: Send confirmed at broker boundary
  B->>U: Deliver / fetch message
  U->>DB: Idempotent business transaction
  DB-->>U: Commit success
  U-->>B: Consumer ACK / offset progress
~~~

**Note:** this diagram shows logical relationships, not a claim that every product shares identical two-step sync replication or network callbacks. With Kafka `acks=0/1`, the broker may not wait for followers; with RocketMQ cloud-native storage, ACK semantics follow the managed service/edition mechanism.

## 3. Durability Thinking: At Which Layer Is Data Protected?

### 3.1. Risk and Protection Layers

| Layer | When data loss can occur | Mitigation |
| --- | --- | --- |
| **Client memory** | JVM crashes after enqueuing record before sending | Wait for ACK/callback, graceful flush; critical events need a durable outbox |
| **Network/response** | Broker wrote record, ACK packet dropped | Unknown outcome + business dedupe, controlled retries |
| **Broker leader** | Leader fails before followers replicate the record | `acks=all`/ISR and proper replica/HA policy |
| **Storage** | Exists only in page cache/log not yet meeting persistence guarantees; disk/node failure | Understand fsync/replicas/cloud disks; never equate ACK with sync-to-disk on every platform |
| **Availability Zone** | AZ outage occurs while replicas are unavailable in another AZ | Verify multi-AZ **data** replication mode, not just service routing |
| **Region** | Full Region loss, cross-region async replication lag | DR replication + reconciliation; no automatic zero-RPO |
| **Retention** | Old messages purged due to policy or storage pressure | Size retention for backlog/RTO; keep archive/replay sources |
| **Application** | DB commits without publishing event, or consumer double-processes | Transactional outbox + idempotent consumer + reconciliation |

### 3.2. Durability ≠ Availability ≠ Exactly-Once

- **Durability:** records survive failures within the stated storage/replication/retention fault model.
- **Availability:** producers and consumers can keep connecting and processing despite node or AZ failures.
- **At-most-once:** messages may be lost, usually avoiding duplicates by not retrying or by committing early.
- **At-least-once:** avoids loss under covered failures, but **can duplicate** on retries or lost ACKs.
- **Exactly-once:** valid within a **bounded scope** (for instance, Kafka transactions across compatible topics), never automatically covering external side effects in RDS, email, or payment APIs atomically.

No single `ACK` or `exactly-once` checkbox in a UI substitutes for specifying **end-to-end scope and fault assumptions**.

### 3.3. Scenario: ACK Lost After Broker Already Persisted the Message

~~~mermaid
sequenceDiagram
  participant P as Producer
  participant B as Broker
  participant C as Consumer
  P->>B: Send event E(key=order-42/paid)
  B->>B: Persist/replicate E
  B--xP: ACK lost due to network drop
  Note over P: Timeout: outcome is unknown
  P->>B: Retry E with same business key
  B->>B: May append E a second time
  B->>C: Deliver original E
  B->>C: Deliver retried E
  Note over C: Dedupe by business key inside DB transaction
~~~

**Never handle a timeout by "generating a new event ID and retrying indefinitely."** That turns one business event into distinct events. Keep a **stable `event_id`/business key**, inspect outcomes via product query/trace tools where available, and enforce idempotency on receivers.

### 3.4. Missing ACK Has Two Opposite Causes

~~~text
Case A — Message never reached broker
  Producer -> network error -> broker receives nothing
  Timeout observed by client
  Retry is needed to avoid loss.

Case B — Broker stored message, response lost
  Producer -> broker persists message -> ACK dropped
  Timeout observed by client
  Blind retry may generate duplicate.

Client sees same timeout in both cases.
=> Outcome is UNKNOWN, not FAILED_WITH_CERTAINTY.
~~~

The correct pattern for business-critical events is **bounded retries, durable persistence of publish intent, and idempotent consumers**—do not pretend to distinguish two network cases that look identical to the client.

## 4. ApsaraMQ for Kafka: `acks=0`, `acks=1`, and `acks=all`

### 4.1. Producer Acknowledgement Comparison

Per **ApsaraMQ for Kafka Client parameter configuration** and **Best practices for producers** updated March 2026:

| `acks` | When client treats send as succeeded | Message-loss exposure | Suitable for |
| --- | --- | --- | --- |
| **`0`** | Does not wait for broker response; record may still sit in local socket buffer | **High**: client never knows if broker received it | Non-critical telemetry where loss is acceptable |
| **`1`** | Leader appended to its log without waiting for all ISR followers | Leader crash before replication can drop acknowledged records | Throughput-focused workloads accepting partial RPO loss |
| **`all` / `-1`** | Broker waits for **all in-sync replicas (ISR)** to satisfy write conditions | More durable within the ISR fault model; still depends on actual ISR size/quorum, storage, and config | Business events requiring high durability |

Alibaba Cloud Kafka docs mention `acks=1` for throughput-oriented workloads. **That is a performance trade-off**, not the default recommendation for money or orders. For payments and enrollments, prefer **`acks=all` where the storage engine supports those semantics**, combined with an outbox and end-to-end durability controls.

**`acks=all` does not mean "wait for every replica ever configured"**: it waits for replicas **currently in the ISR**, subject to server-enforced minimum ISR size. If ISR shrinks to 1 replica and the minimum allows it, an `all` ACK may still represent only one live copy.

### 4.2. Replication Factor, ISR, and `min.insync.replicas`

In **Apache Kafka using native ISR**:

- **Replication factor (RF)**: target number of replicas per partition (e.g., RF=3).
- **Leader**: the replica accepting writes and replicating to followers.
- **ISR**: replicas caught up with the leader within broker thresholds.
- **`acks=all`**: waits for active ISR members to acknowledge.
- **`min.insync.replicas`**: minimum ISR count required to accept writes under `acks=all`; falling below it yields errors such as `NotEnoughReplicasException` or `NotEnoughReplicasAfterAppendException`.

With RF=3, `min.insync.replicas=2`, and `acks=all`: if only one ISR remains, the broker **rejects writes** rather than violating the durability target. In exchange, **write availability drops** during replica shortages.

**Important for managed services:** `min.insync.replicas` is a standard Kafka concept; actual configurability may be **managed or constrained by Alibaba Cloud based on engine, topic, or instance edition**. Never assume every user can alter broker parameters freely; verify supported topic/storage settings in the Console or API.

### 4.3. Kafka Native-ISR Fault Matrix Example

| Scenario | `acks=1` | `acks=all` with suitable min ISR |
| --- | --- | --- |
| Leader appends and ACKs, follower lags; leader fails | Acknowledged message may be lost | ACK does not complete unless ISR condition holds |
| Leader and follower are in sync, then leader fails | Survives if follower already has the record | Record preserved within ISR |
| ISR drops below min ISR | Leader may still accept writes per policy | Broker rejects write; producer errors/retries |
| Network partition causes producer timeout | Unknown whether broker persisted | Still unknown outcome; retries may duplicate |
| Consumer commits offset before DB commit | Business side effect can be lost | **Not solved by `acks=all`** |
| Message expires past retention before consumption | Replay ability may be lost | **Not solved by `acks=all`** |

### 4.4. ACK and Disk Flush (`fsync`) Are Not Identical

In Apache Kafka, an ACK normally reflects **appending to the broker log and ISR replication**, not guaranteed synchronous `fsync` of every byte to physical disk before replying. Kafka and managed storage rely on multiple replicas, storage subsystems, and recovery protocols; **never infer an immutable disk backup from an ACK alone**.

In Alibaba Cloud, topics may use **cloud storage or local storage**, which have distinct persistence and replication architectures. Do not use local-storage ISR mechanics to explain **every storage detail of cloud storage**; always consult the exact product/storage engine guide.

## 5. ApsaraMQ for Kafka: Cloud Storage vs. Local Storage Differ Fundamentally

### 5.1. Check This Before Configuring Producers

Per Alibaba Cloud's **Comparison between storage engines** and FAQ documentation:

| Attribute | Cloud storage | Local storage |
| --- | --- | --- |
| Foundation | Distributed algorithm on Alibaba cloud disks | Native Kafka ISR replication |
| Availability/edition | Default or sole option on several editions, suited for general workloads | Available on supported edition/topic combinations, commonly non-serverless Professional Edition |
| Data copies | Product distributed storage replica model | Kafka partition replicas, ISR |
| `enable.idempotence` | **Unsupported** per 2026 Alibaba Cloud docs | **Supported**; requires ACL grant when ACLs are active |
| Kafka transactions/compaction | Unsupported per comparison guide | Supported under applicable conditions |
| Message ordering | Has failover caveats per documentation | Native Kafka/ISR partition-order semantics |
| Engine selection | Not selectable on all SKUs | Verify in Console during topic creation |

**Critical pitfall:** Kafka Java clients **3.0+** enable `enable.idempotence=true` by default; on an ApsaraMQ **cloud storage** topic, producers can hit `CORRUPT_MESSAGE` or `Cluster authorization failed`. Per Alibaba Cloud's June 2026 guidance, set `enable.idempotence=false` for cloud storage. With **local storage** and ACLs enabled, producers require `IDEMPOTENT_WRITE` on the cluster.

Therefore, **never copy** `acks=all, enable.idempotence=true` blindly from a self-managed Kafka blog onto every ApsaraMQ for Kafka instance. Rely on **business keys, outbox tables, and consumer deduplication** regardless of whether producer idempotence is enabled.

### 5.2. `acks=all` Does Not Prevent Duplicates on Cloud Storage

Even though cloud storage maintains multiple durable copies, Kafka clients **do not get broker-side idempotent producer deduplication** there per product docs. Retrying after a dropped ACK can still write duplicates. Even on local storage with idempotent producers enabled, broker sequence numbers only deduplicate **within a single producer session and partition scope**; they **never** replace RDS idempotency keys or create end-to-end exactly-once execution.

### 5.3. What to Confirm in the Console Before Running a Lab

1. Instance edition/type and Kafka protocol/server version.
2. **Topic storage engine = Cloud Storage vs. Local Storage** (if configurable).
3. Replication/partition topology and control over `min.insync.replicas`.
4. Network: VPC endpoint/bootstrap servers, SASL/TLS/ACL settings, and Region.
5. Topic retention, partition limits/quotas, and max message bytes.
6. SDK version and default `acks`, `enable.idempotence`, retries, and delivery timeouts.
7. Billing across traffic, partitions, storage, replication, and CloudMonitor/logs.

## 6. Kafka Java Producer: Await ACKs Properly Without Premature Success

### 6.1. `send()` Alone Does Not Wait for Broker ACK

~~~java
// Illustrative Kafka Producer API: this line does NOT prove broker ACK.
Future<RecordMetadata> future =
    producer.send(new ProducerRecord<>(topic, businessKey, payloadJson));

// Only awaiting the result within a timeout reveals whether the broker ACKed per config.
RecordMetadata metadata = future.get(15, TimeUnit.SECONDS);
~~~

Kafka's `producer.send()` puts the record into a **local memory buffer** and returns a `Future`. In async mode, the **completion callback** is where success or failure is observed; never log "publish succeeded" right after calling `send()`. For synchronous API handlers, avoid stalling request threads during temporary broker outages — a **transactional outbox** is usually better for business-critical events.

### 6.2. Kafka Producer Configuration on a Local-Storage Topic

Use this sample only when **the ApsaraMQ for Kafka topic actually supports local storage + idempotence**. Never hard-code SASL passwords or bootstrap URLs; load environment variables via a secret manager. This example uses the Java Kafka client (not the RocketMQ Java SDK).

~~~java
import java.time.Duration;
import java.util.Properties;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.apache.kafka.common.serialization.StringSerializer;

public class KafkaAckLab {
    public static void main(String[] args) throws Exception {
        String bootstrap = System.getenv("KAFKA_BOOTSTRAP_SERVERS");
        String topic = System.getenv("KAFKA_TOPIC");
        if (bootstrap == null || topic == null) {
            throw new IllegalStateException("Missing lab Kafka environment settings");
        }

        Properties p = new Properties();
        p.put("bootstrap.servers", bootstrap);
        p.put("key.serializer", StringSerializer.class.getName());
        p.put("value.serializer", StringSerializer.class.getName());

        // ONLY FOR LOCAL-STORAGE TOPICS WITH SUPPORTED IDEMPOTENCE / ACLS.
        p.put("acks", "all");
        p.put("enable.idempotence", "true");
        p.put("retries", "10");
        p.put("max.in.flight.requests.per.connection", "5");

        // Lab example timeouts; tune to SLA + broker RTT.
        p.put("request.timeout.ms", "30000");
        p.put("delivery.timeout.ms", "120000");
        p.put("retry.backoff.ms", "1000");
        p.put("linger.ms", "5");
        p.put("batch.size", "16384");

        // ADD security.protocol, SASL mechanism/JAAS, and SSL truststore matching
        // your ApsaraMQ endpoint and secret injection in the lab environment.
        // Never skip TLS verification or commit passwords to the repository.

        String eventId = "order-lab-1001/payment-succeeded/v1";
        String json = "{\"event_id\":\"" + eventId +
                      "\",\"order_id\":\"order-lab-1001\",\"status\":\"PAID\"}";

        try (KafkaProducer<String, String> producer = new KafkaProducer<>(p)) {
            ProducerRecord<String, String> record =
                new ProducerRecord<>(topic, "order-lab-1001", json);
            record.headers().add("event-id",
                eventId.getBytes(java.nio.charset.StandardCharsets.UTF_8));

            try {
                RecordMetadata m = producer.send(record)
                    .get(15, TimeUnit.SECONDS);
                System.out.printf("ACK: topic=%s partition=%d offset=%d%n",
                    m.topic(), m.partition(), m.offset());
            } catch (TimeoutException e) {
                // UNKNOWN: broker may have persisted; do not generate a new event_id.
                System.err.println("UNKNOWN delivery outcome: " + eventId);
                throw e;
            } catch (ExecutionException e) {
                // Inspect cause to classify retryable vs. permanent failures.
                System.err.println("Send failed/uncertain: " + eventId +
                    ", cause=" + e.getCause().getClass().getSimpleName());
                throw e;
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                // Keep outbox event pending if present; NEVER declare it lost.
                throw e;
            }
        }
    }
}
~~~

**Warning:** this sample demonstrates ACK handling and error classification, **not a complete production program**. Production code needs compatible client versions, `SASL_SSL`/ACL/TLS settings, connection health monitoring, quota handling, and secret retrieval. Specifically, a `future.get(15s)` timeout **does not cancel an in-flight send**: the producer may complete the write after the caller gives up; coordinate via `delivery.timeout.ms`, retry budgets, and a persisted outbox.

### 6.3. When Topics Use Cloud Storage

Swap in the compatible settings:

~~~java
// When an ApsaraMQ for Kafka topic uses CLOUD STORAGE:
p.put("acks", "all");
p.put("enable.idempotence", "false"); // Required per product support
p.put("retries", "10");
// Stable event ID + outbox + idempotent consumer remain mandatory.
~~~

**Never confuse disabling idempotence with "turning off ACKs."** `acks=all` still requires broker confirmation under supported managed storage semantics; disabling producer idempotence only removes broker-side sequence deduplication, making application-level deduplication essential. Kafka's transactional API (`initTransactions`/`commitTransaction`) is also **unavailable** on cloud storage per the comparison guide; verify the product matrix first.

### 6.4. Async Callbacks and Producer Lifecycle

~~~java
// Assumes producer and record are initialized as shown above.
producer.send(record, (metadata, exception) -> {
    if (exception == null) {
        // Broker ACK per acks config, NOT consumer completion.
        markSendAckedInMetrics(eventId, metadata.topic(), metadata.partition());
    } else {
        // Keep event pending for background dispatcher retry/alerting.
        markSendUnknownOrFailed(eventId, exception);
    }
});
~~~

`markSendAckedInMetrics` and `markSendUnknownOrFailed` are **business placeholders**, not Kafka SDK methods; implement an **idempotent** outbox state machine. Callbacks run on the client I/O thread: **never block for seconds or run heavy SQL directly inside them**, and never mark an outbox record `DONE` unless that state transition is durably persisted.

If the service shuts down before callbacks execute, buffered records can be lost; call `flush()`/`close(Duration)` during graceful shutdown, stop admitting new work, and rely on the outbox to re-drive unconfirmed sends. **`flush` does not make data durable if the broker fails to respond or `acks` is weak.**

### 6.5. What Metadata Means

Kafka `RecordMetadata` returns `topic, partition, offset` once the broker completes the configured write:

- **Offset** confirms a log position allocated/acknowledged on that partition; it does not replace payload integrity checks.
- Under `acks=0`, the offset may be undefined (`-1` per client behavior) since the broker never confirms writes.
- A new offset **does not mean all consumers have committed up to that offset**.
- Partition counts and keys affect ordering; unsuitable retry settings or partition expansion can reorder events for the same entity.

Never rely solely on Kafka offsets or RocketMQ MessageIds as your **only business deduplication key**. Use a stable application-generated `event_id` preserved across retries.

## 7. Kafka Retries, Idempotence, Ordering, and Transaction Scope

### 7.1. Retries Are Necessary, Not Sufficient

Key Kafka producer parameters to check:

| Parameter | Role | Configuration risk |
| --- | --- | --- |
| `retries` | Retries transient failures | Cannot fix permanent auth/schema errors; excessive counts mask incidents |
| `retry.backoff.ms` | Wait interval between retries | Tiny backoff fuels retry storms |
| `request.timeout.ms` | Per-request broker timeout | Too low causes false timeouts when replicas/queues are busy |
| `delivery.timeout.ms` | Total send budget across queuing, batching, retries | Exhaustion yields an error/unknown outcome needing an outbox |
| `max.block.ms` | Wait cap for metadata/buffer in `send()` | Full buffer stalls API threads |
| `buffer.memory` | Memory for unsent buffered records | RAM pressure; crash drops buffer |
| `linger.ms`, `batch.size` | Batching throughput vs. latency trade-off | Over-batching inflates tail latency |
| `max.in.flight.requests.per.connection` | Unacknowledged in-flight requests per connection | With retries and no idempotence, can reorder records |
| `enable.idempotence` | Prevents some retry duplicates when supported | **Unsupported on ApsaraMQ cloud-storage topics** |
| `compression.type` | Shrinks wire and storage bytes | Encode/decode CPU overhead, compatibility |
| `acks` | Broker acknowledgment level | `0` or `1` may violate durability SLOs |

**With `acks=0`**, the producer never sees broker-side failures; retries cannot compensate for missing ACKs. **With `acks=all`**, retries remain essential across timeouts, leader elections, and throttling. End-to-end reliability still demands **persisted intent + broker ACK + idempotent consumers**.

### 7.2. What Scope Does a Kafka Idempotent Producer Protect?

On **native Kafka / supported ApsaraMQ local-storage topics**, an idempotent producer uses producer IDs and sequence numbers to suppress **duplicates caused by client retries** within the same partition and producer session. However:

- It does not deduplicate a business event resent by a **new instance** with a different business key.
- It does not stop two microservices from emitting the same business event.
- It does not wrap **RDS, OSS, email, or payment gateways** into an atomic transaction.
- It does not prove consumers run exactly once; consumer rebalances or commit failures still cause redeliveries.
- On **cloud storage** topics, do not assume this capability exists at all.

If you need Kafka transactions to consume from one topic and write atomically to another within Kafka's protocol, verify **local storage engine, edition, broker/client versions, ACLs, and `read_committed` isolation**. Even with valid Kafka transactions, **RDS transactions do not join atomically** without explicit design.

### 7.3. Retries Can Reorder Events Without Idempotence

~~~text
Producer sends E1 and E2 on same partition.
  E1 fails temporarily.
  E2 succeeds.
  Producer retries E1.
Broker order can become E2, E1.

Mitigation:
  - local storage with supported idempotent producer, correct limits;
  - stable key -> same partition for one order;
  - bounded in-flight requests when ordering matters;
  - consumer uses business revision/sequence and rejects stale transitions.
~~~

**Sharing a Kafka record key alone does not prove strict global ordering** across producer retries, partition resizes, or multiple uncoordinated producers. For order state changes, store `order_version` in RDS and events, and enforce a version guard in consumers.

### 7.4. Min ISR: Durability vs. Write Availability Trade-Off Example

Suppose a native Kafka topic has **RF=3** and the admin can set **`min.insync.replicas=2`**:

| Active ISR | Producer `acks=all` | Expected outcome |
| --- | --- | --- |
| 3 replicas | Waits for ISR replicas | Write succeeds once replicated |
| 2 replicas | Waits for both ISRs | Write succeeds with reduced redundancy |
| 1 replica | Below min ISR | Write rejected; producer retries/throttles/alerts |
| 0 available leaders | Cannot route | No broker ACK |

This is an **example of native ISR behavior**, not a default guarantee across every Alibaba Cloud SKU. When a managed service rejects writes due to insufficient ISRs, **that is data protection working as intended**—never drop min ISR to 1 merely to turn a dashboard green without an approved RPO decision.

### 7.5. Never Mask Failures with Fake Success

If the API commits an RDS order and the Kafka send fails:

- **Without an outbox**, the app cannot roll back the committed RDS transaction using a Kafka exception. The event risks being lost.
- When the outbox row is inserted **in the same transaction as the order**, DB commit guarantees **the publish intent survived**; a separate dispatcher retries with backoff, DLQ, and reconciliation.
- The API can return `202 Accepted` and expose a status endpoint.
- Never re-charge an external payment provider because of a publish timeout; **dedupe by order/payment ID**.
- During extended broker outages, outbox backlog grows: build metrics, alerts, and capacity plans rather than dropping pending rows.

## 8. ApsaraMQ for RocketMQ 5.x: Synchronous, Asynchronous, and One-Way

### 8.1. RocketMQ "ACK" Is Not Kafka `acks`

The RocketMQ 5.x Java SDK exposes producer APIs and **`SendReceipt`**. Do not look for Kafka parameters like `acks=0/1/all` in a RocketMQ 5 client; distinguish **send modes** alongside the **instance edition's persistence/replication design**.

| RocketMQ send mode | What the producer observes | Trade-off | When to use |
| --- | --- | --- | --- |
| **Synchronous** | Blocks until result or exception; yields `SendReceipt` on success | Calling thread blocks during broker slowdowns/retries | Critical events requiring confirmation before proceeding |
| **Asynchronous** | Receives result/failure in a future/callback | Non-blocking for caller, but requires managing futures and lifecycle | High throughput and outbox-backed event pipelines |
| **One-way** (where SDK/version supports it) | Does not await broker response | Cannot verify broker acceptance; loss risk | Loss-tolerant logs and telemetry |

**RocketMQ 4.x** docs describe `send`, `send with callback`, and `sendOneway`. **RocketMQ 5.x uses different APIs**; do not paste 4.x code unchanged into 5.x. For 5.x, check **Normal Messages/SDK** for `send()` and `sendAsync()` on your Java client version. For **ordered, delayed, and transactional** messages, verify the topic type and respective semantics.

### 8.2. RocketMQ 5.x Java Normal Message Send and `SendReceipt` Example

~~~java
import java.nio.charset.StandardCharsets;

import org.apache.rocketmq.client.apis.ClientConfiguration;
import org.apache.rocketmq.client.apis.ClientException;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.message.Message;
import org.apache.rocketmq.client.apis.producer.Producer;
import org.apache.rocketmq.client.apis.producer.SendReceipt;

public class RocketMq5AckLab {
    public static void main(String[] args) throws Exception {
        String endpoint = System.getenv("ROCKETMQ_ENDPOINT");
        String topic = System.getenv("ROCKETMQ_NORMAL_TOPIC");
        if (endpoint == null || topic == null) {
            throw new IllegalStateException("Missing RocketMQ lab environment");
        }

        ClientServiceProvider provider = ClientServiceProvider.loadService();
        ClientConfiguration configuration = ClientConfiguration.newBuilder()
            .setEndpoints(endpoint)
            // Add a credential provider when required by your access method.
            // Never hard-code passwords/AccessKeys; VPC auth varies by instance.
            .build();

        Producer producer = provider.newProducerBuilder()
            .setClientConfiguration(configuration)
            .setTopics(topic)
            .build();

        String businessKey = "order-lab-1001/payment-succeeded/v1";
        Message message = provider.newMessageBuilder()
            .setTopic(topic)
            .setKeys(businessKey)
            .setTag("payment")
            .setBody(("{\"event_id\":\"" + businessKey + "\"}")
                .getBytes(StandardCharsets.UTF_8))
            .build();

        try {
            SendReceipt receipt = producer.send(message);
            // Broker accepted per RocketMQ 5.x send contract.
            System.out.println("ACK messageId=" + receipt.getMessageId());
        } catch (ClientException e) {
            // Failure/timeout may be UNKNOWN. Keep businessKey stable
            // and keep outbox pending for reconciliation/retry without duplicate side effects.
            System.err.println("Send failed or uncertain: " + businessKey);
            throw e;
        } finally {
            producer.close(); // Close per active SDK lifecycle.
        }
    }
}
~~~

**This is a lab illustration.** You need the matching `rocketmq-client-java` version, instance endpoint, a `MessageType=Normal` topic, RocketMQ 5.x data-plane credentials, and proper network/TLS configuration. `SendReceipt` carries a `MessageId` for tracing, **not** proof that consumers updated RDS or that every Region received the event. In ApsaraMQ RocketMQ 5.x, **4.x HTTP SDKs are not 1:1 compatible with 5.x**; pick the right SDK generation.

### 8.3. Async Results Still Must Be Tracked

~~~java
// Illustrative snippet assuming producer and message from the RocketMQ 5.x sample.
producer.sendAsync(message).whenComplete((receipt, error) -> {
    if (error == null) {
        // Broker ACK returned via future; NOT business completion.
        recordSendConfirmation(businessKey, receipt.getMessageId());
    } else {
        // Depending on error, outcome may be UNKNOWN after timeout/network loss.
        markPendingForReconciliation(businessKey, error);
    }
});
~~~

`recordSendConfirmation` and `markPendingForReconciliation` are **business placeholders**. If the publisher dies before the callback executes, send intent must survive via a **transactional outbox** or durable job store. Ensure the producer is not closed while futures remain pending unless the outbox publisher owns shutdown recovery.

### 8.4. RocketMQ Send Retries and Flow Control

According to **RocketMQ 5.x Sending retry and throttling** (2026-03):

- The SDK performs built-in retries for send failures, **throwing an exception synchronously** after retries are exhausted or **failing the async future/callback**.
- Retries can trigger on network exceptions, timeouts, broker restarts, or throttling.
- For throttling, the SDK uses exponential backoff + jitter; **never wrap the SDK in an unbounded `while(true)` retry loop**.
- **Timeout outcomes remain uncertain**: if the broker persisted the message and the response dropped, retrying can duplicate it.
- Coordinate the retry budget across per-request timeouts and max retries; synchronous sends can block business threads for a long time.
- **Transactional messages** in 5.x follow a distinct retry policy; documentation notes the SDK only performs transparent retries and **does not retry on network exceptions/timeouts** the way normal messages do. Never assume identical retry behavior.

Planning example (illustrative numbers, not universal SDK defaults):

\[
T_{\text{sync retry budget}}\approx N_{\text{attempts}}\times T_{\text{request}}+
\sum T_{\text{backoff}}.
\]

With 5 attempts at 3 seconds per request timeout plus backoff, total delay can reach ~15 seconds or more; an API with a 200 ms p95 budget **cannot wait synchronously indefinitely**. Use an outbox/background publisher or return an eventual-processing status.

### 8.5. RocketMQ Producer ACK vs. Consumer ACK

The RocketMQ 5.x normal message lifecycle runs: **Initialized → Ready → Inflight → Acked → Deleted**. Here, "Acked" refers to **consumer acknowledgment**, not producer ACK:

- **Producer `SendReceipt`**: broker accepts the send under its product contract.
- **Ready**: message becomes visible to consumers.
- **Inflight**: consumer is processing; timeouts or failures trigger redelivery.
- **Consumer ACK**: consumer reports processing finished; broker records progress, yet **the message is not immediately deleted**.
- **Retention cleanup**: deletion happens according to retention duration, not immediately upon consumer ACK.

With RocketMQ 5.x **SimpleConsumer**, call `ack(message)` **only after the business transaction commits**. If the ACK drops after DB commit, redelivery occurs, so consumers must be idempotent.

## 9. RocketMQ 5.x: Durability, Retention, Multi-Zone, and DR

### 9.1. Broker Persistence Is Not Infinite Storage

RocketMQ 5.x **Messages** (2026-10) describes messages persisted by default to broker storage with immutable message content. **Message storage and cleanup** states:

- Messages are retained **for the configured retention period**; whether **consumed or unconsumed**, they may be deleted upon expiration.
- Because ApsaraMQ for RocketMQ uses cloud-native storage, 5.x documentation commits to honoring the configured retention window rather than dropping data early due to full local disks as in some open-source setups.
- Default/maximum retention depends on **instance edition/SKU**, with some 5.x specs specifying **3 days default, up to 30 days max**; never extrapolate one SKU's policy to all editions.
- Retention starts from the broker storage timestamp (details differ for scheduled and transactional messages); never estimate expiry from a client laptop clock.
- If consumer backlog outlasts the retention window, events may **no longer exist to replay** even though the producer received ACKs.

**Size retention from worst-case outage + incident repair + backlog drain + audit/replay budget**, not merely the 3-day default.

### 9.2. Multi-AZ Service HA Differs from Multi-AZ Data Replication

Per **RocketMQ 5.x Instance disaster recovery / Instance specifications** (2026):

- Most instances beyond legacy single-node setups provide **multi-AZ service availability** by default.
- **Multi-AZ data durability/replication mode** depends on edition/series: Standard and Professional may use **asynchronous cross-AZ replication**, while certain **Dedicated Serverless/Platinum** series support **synchronous cross-AZ** per the product matrix.
- Endpoint failover to a healthy AZ **does not automatically mean every last acknowledged message reached that AZ** under asynchronous replication.
- Message storage often uses a **three-replica data model** depending on SKU, but distinguish **3 replicas in the storage layer** from **zero-RPO across a full AZ or Region failure**.
- If business requires RPO=0 for a single-AZ failure, verify the edition and cross-AZ **synchronous** replication contract rather than merely checking "HA."

### 9.3. Cross-Region DR Is Not Included in Producer `SendReceipt`

RocketMQ 5.x **Global Message Replication / Global Replicator** synchronizes messages and consumer progress across instances within supported scope, typically **asynchronously**:

~~~mermaid
flowchart LR
  P["Producer in Region A"] --> A["RocketMQ instance A"]
  A -->|"SendReceipt: ACK A"| CLIENT["Producer sees success"]
  A -.->|"Global Replicator async"| B["RocketMQ instance B"]
  B --> CB["Standby consumers Region B"]
  F["Region A outage before sync"] -.->|"RPO gap possible"| B
  AUDIT["Reconciliation/outbox ledger"] --> B
~~~

**ACK A is not ACK B.** If Region A fails before an event replicates, Region B can miss recent events. After failover:

1. Identify the sync checkpoint and messages missing in B.
2. Replay from a durable source of truth (outbox/RDS ledger) when feasible.
3. Deduplicate messages repeated by retries or failover.
4. Sync consumer progress while noting that progress checkpoints may lag.
5. Verify side effects before reopening production user traffic.
6. Establish a failback procedure and validate data integrity after recovery.

**Never promise zero data loss cross-Region** merely because Global Replicator is enabled. RPO and RTO must be drilled and measured against business reality.

### 9.4. RocketMQ Transactional Messages and Outbox Are Two Different Patterns

RocketMQ 5.x **transactional messages** send a **half message** (stored but not yet visible), execute the local transaction, and commit or roll back the message state. A transaction checker inspects **business keys/DB state** when callbacks are uncertain. This supports eventual consistency, **not an automatic XA transaction spanning arbitrary external side effects**.

- The topic must be `MessageType=Transaction`; normal topics reject transactional sends.
- Producers need a transaction checker and idempotent design.
- Half-message ACK **only confirms broker receipt of the half message**, not that the event is visible for consumption.
- Transaction checkers must query **real transaction state** in RDS rather than trusting local memory.
- RocketMQ defines transaction timeouts, check intervals, and rollback thresholds; consult your exact version/edition docs.

A **transactional outbox** works across both Kafka and RocketMQ whenever the app already uses RDS transactions. RocketMQ transactional messages are an alternative if the team owns the checker lifecycle; avoid combining both needlessly.

### 9.5. SMQ/MNS Compared to Kafka and RocketMQ

**Simple Message Queue (SMQ, formerly MNS)** sends messages via the `SendMessage` queue API:

- Successful calls return `MessageId`, `MessageBodyMD5`, and `ReceiptHandle` for delayed messages per response docs.
- `MessageBody` requires Base64 encoding in the raw REST API; SDKs may abstract serialization.
- `MessageId` confirms SMQ accepted the request; **Kafka `acks=0/1/all` parameters do not exist**.
- `MessageBodyMD5` checks API-level content integrity, **not tampering protection across the entire business lifecycle**.
- Consumers use receive, visibility timeout, and delete semantics; producer success never implies consumer business completion.
- Network drops and timeouts still leave unknown outcomes requiring stable event IDs, deduplication, and retries.

SMQ suits simple task queues, RocketMQ fits rich message types and group messaging, and Kafka fits append-log partitioned streaming. **Choose based on workload and SLOs** instead of mapping Kafka `acks` semantics onto all three.

## 10. RDS Transactional Outbox: Closing the Gap Between Commit and Publish

### 10.1. The Dual-Write Problem

An application needs two actions:

1. `COMMIT order/payments` to RDS.
2. `SEND PaymentSucceeded` to Kafka/RocketMQ.

Calling both inside one Java service method **does not put them into one ACID transaction**. Every naive ordering has failure windows:

| Order | Failure window | Consequence |
| --- | --- | --- |
| **DB commit → send** | JVM crashes right after DB commit | Order exists, event is never sent |
| **Send → DB commit** | DB commit fails | Downstream acts on an order that never existed |
| **Send async → HTTP 200** | Process crashes while record is buffered | Caller thinks workflow started, broker never received it |
| **Send sync then commit** | Broker ACKs, DB rolls back | Consumers process a nonexistent payment |
| **DB commit + event intent in one TX** | Only post-commit send errors remain | Outbox keeps intent `PENDING` for retries; may duplicate, never loses intent |

A **transactional outbox** uses **one RDS database transaction** to insert both the **business row and the pending event row**. Afterward, an independent dispatcher publishes the event and marks it sent upon broker ACK; crashes or restarts never erase the intent.

### 10.2. Outbox Flow

~~~mermaid
sequenceDiagram
  participant C as Learner API
  participant B as Spring Boot business service
  participant R as RDS MySQL
  participant P as Outbox dispatcher
  participant MQ as Kafka / RocketMQ
  participant U as Idempotent consumer
  C->>B: POST payment/order
  B->>R: BEGIN transaction
  B->>R: INSERT/UPDATE order + INSERT outbox event
  B->>R: COMMIT both atomically
  R-->>B: Commit OK
  B-->>C: 202 Accepted / business status
  P->>R: Claim pending events (bounded batch)
  P->>MQ: Send with stable event_id/business key
  MQ-->>P: Producer ACK
  P->>R: Mark event published
  Note over P,R: Crash before mark => retry may duplicate
  MQ->>U: Deliver (possibly more than once)
  U->>R: INSERT processed_event + business effect in one TX
  R-->>U: Commit OK
  U-->>MQ: Consumer ACK / commit offset
~~~

### 10.3. MySQL 8.0 Reference Outbox Schema

~~~sql
-- Use ONLY in an approved lab RDS instance.
CREATE TABLE orders (
  order_id VARCHAR(64) NOT NULL PRIMARY KEY,
  learner_id VARCHAR(64) NOT NULL,
  course_id VARCHAR(64) NOT NULL,
  payment_status VARCHAR(16) NOT NULL,
  version_no BIGINT NOT NULL DEFAULT 1,
  updated_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB;

CREATE TABLE event_outbox (
  event_id VARCHAR(100) NOT NULL PRIMARY KEY,
  aggregate_type VARCHAR(40) NOT NULL,
  aggregate_id VARCHAR(64) NOT NULL,
  event_type VARCHAR(80) NOT NULL,
  event_version INT NOT NULL,
  payload_json JSON NOT NULL,
  state VARCHAR(16) NOT NULL DEFAULT 'PENDING',
  attempt_count INT NOT NULL DEFAULT 0,
  last_error_code VARCHAR(80) NULL,
  next_attempt_at TIMESTAMP(6) NULL,
  claimed_until TIMESTAMP(6) NULL,
  created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  published_at TIMESTAMP(6) NULL,
  INDEX idx_outbox_dispatch (state, next_attempt_at, created_at)
) ENGINE=InnoDB;
~~~

**Generate `event_id` deterministically** when the business transaction creates the event; API retries with a business idempotency key must **avoid creating duplicate orders, payments, or events** for the same intent. `state` and `attempt_count` aid operations and should be constrained/validated. `claimed_until` suggests a lease so another worker can recover if a dispatcher dies, rather than being a full locking protocol on its own.

### 10.4. Inserting Business Row and Event in One Transaction

~~~sql
-- Single transaction on the SAME MySQL instance and schema.
START TRANSACTION;

INSERT INTO orders (
  order_id, learner_id, course_id, payment_status, version_no
) VALUES (
  'order-lab-1001', 'learner-lab-7', 'course-java', 'PAID', 1
);

INSERT INTO event_outbox (
  event_id, aggregate_type, aggregate_id, event_type,
  event_version, payload_json, state
) VALUES (
  'order-lab-1001/payment-succeeded/v1',
  'Order', 'order-lab-1001', 'PaymentSucceeded', 1,
  JSON_OBJECT(
    'event_id', 'order-lab-1001/payment-succeeded/v1',
    'order_id', 'order-lab-1001',
    'course_id', 'course-java',
    'order_version', 1
  ),
  'PENDING'
);

COMMIT;
~~~

If the transaction rolls back, **both INSERTs roll back**. If it commits, the publish intent survives in RDS even while the messaging layer is temporarily unreachable. Event payloads should represent **committed facts** rather than unverified state or unnecessary PII.

### 10.5. Dispatcher State Machine

~~~mermaid
flowchart TD
  P["PENDING: outbox committed"] --> CLAIM["Claim with lease/worker ID"]
  CLAIM --> SEND["SENDING to broker"]
  SEND --> R{"Producer result"}
  R -->|"ACK"| M["Mark SENT / published_at"]
  R -->|"Timeout or network unknown"| RET["Keep retryable + bounded backoff"]
  R -->|"Permanent config/schema/auth failure"| DLQ["Alert, quarantine, manual repair"]
  RET --> CLAIM
  M --> DONE["Retain audit then prune/archive by policy"]
  DLQ --> FIX["Fix root cause, operator-approved replay"]
  FIX --> CLAIM
~~~

This **state machine is a conceptual model**, not a full implementation. Production code must enforce:

- Workers claim rows **atomically** (DB row locks/leases/CAS) so concurrent dispatchers do not flood duplicates.
- In MySQL 8, use `SELECT ... FOR UPDATE SKIP LOCKED` in a brief transaction to stamp a lease; never hold a DB transaction open across network sends.
- **Never mark `SENT` before receiving the broker ACK.**
- If the broker ACKs and the dispatcher crashes before `UPDATE outbox SET state='SENT'`, the row will resend: consumers must be idempotent.
- If `UPDATE state='SENT'` fails, **do not delete the row** and never claim exactly-once delivery.
- Never silently delete critical pending events after `N` retries; move them to a **quarantine/error state + operator alert**.
- Run **checkpoints/reconciliation** against orders/transactions to catch outbox rows stuck unpublished too long.
- Avoid storing unbounded PII payloads in the outbox; store minimal IDs/metadata and enforce post-send retention cleanup.

### 10.6. Outbox Is Not a Permanent Message Queue Replacement

An outbox is a **durable buffer and business-intent log**, not an unbounded queue:

- Prune `SENT` events once audit retention and compliance policies allow.
- Index by `(state, next_attempt_at, created_at)` to avoid full table scans every second.
- Monitor pending count, oldest age, send lag, retry attempts, and permanent failures.
- Scale dispatchers carefully without triggering **retry storms during MQ outages**.
- Preserve ordering/versioning when strict per-aggregate order matters.
- On RDS failover, dispatchers reconnect and resume leases while preserving original `event_id`s.

## 11. Consumer Idempotency: Preventing Duplicate Side Effects

### 11.1. Strong Producer ACKs Can Still Cause Downstream Duplicates

Under at-least-once delivery, a consumer can:

1. Read `PaymentSucceeded(order-1001)`.
2. Commit the `enrollment` grant to RDS.
3. Crash before sending the consumer ACK or committing the offset.
4. Receive a redelivered copy of the same event from the broker.
5. Without key checks, a naive `INSERT enrollment` creates **duplicate enrollments** or triggers a second email.

**Strong producer `acks=all`/`SendReceipt` does not fix consumer-side failure windows.**

### 11.2. Inbox / Processed-Events Table

~~~sql
-- In the downstream consumer's database, not necessarily the producer's DB.
CREATE TABLE processed_events (
  consumer_name VARCHAR(64) NOT NULL,
  event_id VARCHAR(100) NOT NULL,
  processed_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;

CREATE TABLE learner_enrollments (
  learner_id VARCHAR(64) NOT NULL,
  course_id VARCHAR(64) NOT NULL,
  source_order_id VARCHAR(64) NOT NULL,
  granted_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (learner_id, course_id),
  UNIQUE KEY uq_enrollment_source_order (source_order_id)
) ENGINE=InnoDB;
~~~

Keys must remain stable **across business retries**, independent of Kafka offsets or RocketMQ `MessageId`s, because retries or application republishes assign new broker positions/IDs to the same business event.

### 11.3. An Idempotent Consumer Transaction

~~~sql
-- Worker extracts validated event_id and payload from broker message.
START TRANSACTION;

-- Insert marker; duplicate yields affected rows = 0 in MySQL.
INSERT IGNORE INTO processed_events (consumer_name, event_id)
VALUES ('grant-course-consumer', 'order-lab-1001/payment-succeeded/v1');

-- APPLICATION MUST CHECK affectedRows:
-- If = 0: event already processed; COMMIT and ACK.
-- If = 1: proceed with grant below; on error, ROLLBACK marker as well.

INSERT INTO learner_enrollments (
  learner_id, course_id, source_order_id
) VALUES ('learner-lab-7', 'course-java', 'order-lab-1001');

COMMIT;
-- Send consumer ACK / commit offset ONLY after COMMIT succeeds.
~~~

**Execution warning:** the SQL above requires **application branching** on `affectedRows`. **Never run all statements unconditionally regardless of `affectedRows`**, as duplicate events could fail unique constraints on `learner_enrollments`. If business rules allow subsequent grants or revocations, add state/version guards instead of dropping all events referencing an earlier order ID.

Wrapping both inside one transaction keeps the **marker and DB effect** atomic: if SQL fails, roll back and **withhold consumer ACK** so the broker retries. External email, OSS, or payment APIs cannot join the RDS transaction; handle them via **downstream outbox** or provider idempotency keys.

### 11.4. Reference Spring Boot Handler Structure

~~~java
// PSEUDOCODE: Repository and Event are application abstractions.
// @Transactional works only via Spring proxy and matching DB datasource.
@Service
public class GrantCourseHandler {
    private final ProcessedEventRepository processed;
    private final EnrollmentRepository enrollments;

    public GrantCourseHandler(
        ProcessedEventRepository processed,
        EnrollmentRepository enrollments
    ) {
        this.processed = processed;
        this.enrollments = enrollments;
    }

    @Transactional
    public void apply(PaymentSucceeded event) {
        // SQL INSERT IGNORE; returns 1 if absent, 0 if already present.
        int inserted = processed.insertIfAbsent(
            "grant-course-consumer", event.eventId()
        );

        if (inserted == 0) {
            return; // Idempotent duplicate; no new side effect.
        }

        enrollments.grantOnce(
            event.learnerId(), event.courseId(), event.orderId()
        );
        // TX commits upon successful completion of @Transactional method.
    }
}

// Kafka/RocketMQ consumer adapter must invoke:
// handler.apply(event) and ONLY THEN commit offset / ack message.
// If apply throws an exception: DO NOT ACK, allowing retry/DLQ per policy.
~~~

`ProcessedEventRepository`, `PaymentSucceeded`, and `EnrollmentRepository` do not ship with the SDK; this skeleton demonstrates transaction boundaries. **Never swallow all exceptions and ACK anyway**; only ACK when a duplicate carries identical semantics or the business transaction actually committed.

### 11.5. Business Exactly-Once Is Built from Invariants

"Never enroll a learner twice" can be enforced using **unique(`learner_id`, `course_id`)**, a processed-events primary key, and a transaction—even when the broker delivers the message 2–3 times. This does **not** mean Kafka or RocketMQ delivered the message exactly once physically; it creates **effectively-once business effects** scoped to the unique invariant.

Anchors vary by side effect:

| Side effect | Idempotency anchor |
| --- | --- |
| Create enrollment | Unique `learner_id+course_id` or business enrollment ID |
| Charge payment | Provider idempotency key `payment_attempt_id`, ledger uniqueness |
| Send email | Notification outbox ID and channel/campaign deduplication |
| Upload OSS object | Stable object key + preconditions/version/ETag checks |
| Increment counters | Event ID ledger or state-transition version guard |
| Update order status | `order_id+version`, accepting only newer versions |
| Issue invoice | Unique `order_id+invoice_type`, audit/fiscal rules |

Never rely solely on a short cache lock like `SETNX key TTL 5 minutes` when deduplication spans months: duplicates arriving after TTL expiry will re-execute. Prefer DB unique constraints or durable dedupe ledgers for critical data.

## 12. Failure Matrix: What Can Happen After Each ACK?

### 12.1. Producer-Side Scenarios

| Failure window | Producer observes | Broker reality | Mitigation |
| --- | --- | --- | --- |
| Crash before `send` | No ACK | Not sent | Outbox stays pending; dispatcher restarts |
| Crash after enqueue before network send | No ACK | Possibly unreceived | Retry from outbox with same event ID |
| Network drop before broker receives | Timeout/exception | No record | Retry with backoff |
| Network drop after broker persists | Timeout/exception | **Record exists** | Unknown; retry may duplicate, consumer dedupes |
| `acks=1` ACK, leader dies before replication | Client sees success | Record may be lost | Choose stronger durability policy if business requires |
| `acks=all` ACK, broker failover | Success per ISR/storage policy | Fault-model dependent; typically survives replica loss | Monitor replica health, min ISR, DR |
| ISR below minimum requirement | Error/retry | Rejected by policy | Alert/retry; never drop min ISR blindly |
| Queue quota/throttling | Retryable error or timeout | Possibly unstored | Bounded retries, scaling/quotas, outbox |
| Invalid auth/topic | Permanent failure | Message rejected | Stop retry loop, fix config/permissions |
| Broker ACK then dispatcher crashes before outbox `SENT` | In-memory callback ACK lost | Record already exists | Resend same `event_id`; consumer dedupes |
| App returns success before async callback | HTTP 200 | Broker state unknown | Fix API contract, use outbox / `202` |
| Region lost prior to DR replication | Source Region ACKed | Target Region may lack record | DR reconciliation and replay |
| Message expires past retention before consumption | Earlier producer ACK | Event purged | Size retention, monitor backlog, replay source |

### 12.2. Consumer-Side Scenarios

| Failure window | Consumer ACK | Business effect | Outcome / mitigation |
| --- | --- | --- | --- |
| Crash before processing | Not ACKed | Not applied | Broker redelivers |
| DB commits, consumer ACK lost | Broker unaware | Applied | Redelivery; requires processed-event dedupe |
| ACK/offset commit **before** DB commit | ACKed | Not applied | Side effect can be lost; **never do this** |
| Handler throws exception | Not ACKed | Rolled back | Bounded retries / DLQ |
| External email sent before DB marker commits | Not ACKed | Email sent | Risk of duplicate email; outbound idempotency |
| Duplicate event arrives 1 hour later | ACKed previously | Already handled | Durable business key rejects repeat |
| Message exceeds retry limit | DLQ / expired per product | Not applied | Alert + manual replay after root-cause fix |
| Consumer falls behind past retention | Never read in time | Not applied | Bad retention/RTO sizing; rebuild from authoritative source |

### 12.3. Why "Rising Broker Message Count" Is Not End-to-End Proof

Increasing Kafka topic message counts or partition offsets confirms **the broker received traffic**, not that:

- The right event ID matching the transaction was created.
- Every message received a producer ACK.
- No duplicates or reorderings occurred.
- Consumers processed events, committed DB records, and completed side effects.
- Events reached the DR Region ahead of a disaster.
- Events will remain within retention until slow consumers catch up.

RocketMQ message traces (`Sent`/`Failed` + `MessageId`) are valuable for investigating individual sends, but **business completion** still requires transaction records, consumer ledgers, and reconciliation.

## 13. Designing Reliability by Event Criticality

| Event class | Criticality | Recommended configuration and strategy |
| --- | --- | --- |
| High-frequency clickstream/metrics | Tolerates partial loss | Kafka `acks=0/1` or one-way sends if loss is approved; measure loss rate |
| Marketing email | Retryable; duplicate emails unwanted | Broker ACK, stable event ID, notification outbox, campaign dedupe |
| Video transcoding task | Long-running task; retryable | Broker ACK, visibility/consumer ACK after saving output, idempotent object key |
| Course enrollment | Must match paid orders | RDS outbox + strong ACK + unique enrollment key |
| `PaymentSucceeded` | Must neither fabricate nor lose send intent | Authoritative payment ledger, RDS outbox, stable ID, idempotent consumer, reconciliation |
| Inventory/seat reservation | Contention and ordering sensitive | Aggregate version, partition/message group by key, stale-event guard |
| Critical audit evidence | Needs retention independent of MQ | Immutable RDS/OSS archive for compliance retention; MQ is transport only |
| Cross-Region active/standby | Regional failure RPO/RTO | Global Replicator where supported + outbox/reconciliation; never promise async zero-RPO |

**Architecture priority:** for payments and enrollments, do not stop at debating `acks=all` vs. `SendReceipt`. Prove **atomic DB + outbox transactions, idempotent retries, appropriate storage/quorum, post-commit consumer ACKs, and post-incident replayability**.

### 13.1. RPO/RTO vs. Published Durability

- **RPO**: maximum acceptable business data loss during a fault scenario.
- **RTO**: maximum time allowed to restore processing capability.
- **Messaging instance availability SLA** is not your business RPO/RTO.
- **Storage durability SLA** applies within product/edition bounds and never substitutes for network checks or RDS/outbox design.
- **Retention duration** bounds replayability from the broker, not source business RPO.

If RPO=0 across a **single-AZ failure** is required, verify synchronous cross-AZ data replication in your RocketMQ edition/SKU or Kafka storage configuration rather than merely choosing "HA." Surviving a **full Region loss** demands an explicit DR design and reconciliation.

### 13.2. Define End-to-End SLOs, Not Merely Broker Latency

Hypothetical targets for a learning platform:

| SLO / KPI | Illustrative lab target | Where to measure |
| --- | --- | --- |
| Producer ACK rate | 99.9% successful sends in healthy windows | Client metrics + broker logs |
| Producer ACK p95 | Under 100 ms under representative load | SDK timers |
| Unknown send outcomes | Below 0.1% alert threshold | Timeouts / network exceptions |
| Outbox oldest pending age | Under 30 s normally | SQL / CloudMonitor / SLS |
| Consumer end-to-end lag | Under 10 s | Event `created_at` vs. effect `commit_at` |
| Unprocessed critical events | 0 older than 5 minutes | Outbox + processed-event reconciliation |
| Duplicate business effects | **0** | Unique constraints + audit |
| Unresolved critical consumer DLQ | 0 | MQ metrics + runbook |
| Cross-Region lag | Within documented RPO | Replicator / checkpoint metrics |
| Retention headroom | Larger than worst-case outage + catch-up | Topic/instance config + backlog |

**All figures above (100 ms / 30 s / 10 s / 0.1%) are illustrative study targets**, not official Alibaba Cloud SLAs. Real SLOs must match workload and business risk (payments differ from clickstreams). Measuring and resolving **unknown outcomes** matters more than displaying a vanity send-success chart.

## 14. Observing Producer ACKs and Durable Persistence on Alibaba Cloud

### 14.1. Metrics Across Layers

| Layer | Metrics | What to diagnose |
| --- | --- | --- |
| **Producer SDK** | `send_total`, `send_ack_success_total`, `send_error_total`, `send_timeout_total` | Share of sends with confirmed outcomes |
| **Producer latency** | enqueue/buffer wait, request latency, ACK p50/p95/p99 | Broker/network slowness or excessive batching wait |
| **Retries** | retry rate, backoff duration, exhausted retries | Broker throttling or network instability |
| **Producer buffer** | available buffer bytes, blocked send calls, in-flight count | Risk of stalled API threads or OOM |
| **Kafka topic** | message count/partition offsets, inbound/outbound bytes, ISR/under-replicated partitions where supported | Broker ingest and HA/replication health |
| **RocketMQ instance** | send TPS, failed sends, throttling, queue backlog, message traces | Ingest/delivery and quota headroom |
| **Outbox** | pending count, oldest age, attempts histogram, stuck claimed rows | Publish intents stalled awaiting ACK |
| **Consumer** | lag, retry/DLQ counts, commit failures | Whether consumers stay safely ahead of retention |
| **Business** | ungranted paid orders, duplicate enrollments, payment reconciliation | Whether end-to-end work actually finished |
| **Cross-Region DR** | replication lag, checkpoints, failed sync tasks | Whether standby keeps pace |
| **Security** | auth failures, ACL changes, anomalous network traffic | Denied publishes or unauthorized access |
| **Cost** | messages/TPS, throughput, partitions, storage, DR traffic, logs | Cost impact of durability choices |

**Rule:** increment `producer_success_total` **only inside the successful callback / `Future.get` / `SendReceipt` path**, never right after calling `send()`. Under `acks=0`, track "locally queued" separately from "broker acknowledged," since no real ACK exists.

### 14.2. Propagate One Stable Event ID Through Logs and Traces

Include consistent structured fields:

~~~json
{
  "event_id": "order-lab-1001/payment-succeeded/v1",
  "aggregate_id": "order-lab-1001",
  "event_type": "PaymentSucceeded",
  "event_version": 1,
  "trace_id": "trace-lab-8e1",
  "producer_attempt": 2,
  "broker_product": "ApsaraMQ-for-Kafka",
  "broker_message_id_or_offset": "recorded-on-ack-only",
  "send_outcome": "ACKED",
  "business_state": "PENDING_CONSUMER"
}
~~~

**Never log raw payment details, bearer tokens, SASL passwords, AccessKeys, or full PII.** In Kafka, `topic/partition/offset` marks broker position; in RocketMQ, `MessageId` is the trace identifier. **The application-generated `event_id` remains the business deduplication anchor.**

### 14.3. CloudMonitor, SLS, and Message Traces

- **ApsaraMQ for Kafka Console → topic/partition status / CloudMonitor** shows message counts and traffic; pair with client callbacks and consumer lag for diagnostics.
- **ApsaraMQ for RocketMQ → Message Trace** records producer send timestamps, broker arrival, `Sent`/`Failed` results, MessageId/keys, and consumer attempts subject to feature and billing settings.
- **CloudMonitor alarms** monitor TPS, errors, backlog, and instance limits; check Region/edition metric availability rather than assuming every metric auto-alerts.
- **Simple Log Service (SLS)** or APM stitches traces across API → RDS/outbox → MQ → consumer → RDS effects; apply log retention, data masking, and watch ingest/search/storage costs.
- **ActionTrail/RAM/ACL audits** track control-plane modifications to topics, permissions, and instances/endpoints; audit data-plane authentication and network rules separately.

### 14.4. What Message Traces Reveal — and What They Do Not

In RocketMQ, after a producer timeout, you can look up the `business message key` in the Console:

1. Filter by instance, topic, and an adequately wide time window.
2. Locate MessageIds matching the business key.
3. Inspect send outcome and arrival timestamp to see if the broker received the message.
4. Check consumer trace status and delivery outcomes (if available).
5. Cross-check RDS `processed_events` and the business ledger before triggering any replay.
6. Record the final verdict (`ACKED`/`UNKNOWN`/`RECONCILED`) per **business event**, not per network attempt.

Message traces are not a permanent ledger; retention, edition support, and sampling impose bounds. **Absence of a trace never proves "the broker did not receive it"** if telemetry lags or has already expired.

## 15. Performance and Cost Trade-Offs of Durability

### 15.1. Latency vs. Throughput Trade-Offs

~~~mermaid
flowchart LR
  IN["1000 events/s"] --> CHOOSE{"ACK + durability policy"}
  CHOOSE -->|"No broker ACK"| FAST["Low wait; loss risk"]
  CHOOSE -->|"Leader ACK"| MID["Lower latency; leader failure window"]
  CHOOSE -->|"Replicated ACK"| SAFE["Higher confidence; more coordination"]
  FAST --> TOTAL["E2E delivery contract"]
  MID --> TOTAL
  SAFE --> TOTAL
  TOTAL --> AP["Outbox + idempotent consumer + recovery plan"]
~~~

With Kafka `acks=all` on native ISR, p95 rises when followers lag or leaders elect; `acks=1` finishes faster with a wider data-loss window. With RocketMQ editions using **synchronous cross-AZ replication**, latency and cost differ from async mode. Optimize against **end-to-end event lag**, not merely producer `send` latency.

Tuning levers:

- **Batching:** raising `batch.size` and `linger.ms` lowers per-event network/CPU cost at the expense of queuing wait under low traffic.
- **Compression:** cuts network and storage bytes while adding encode/decode CPU cost and compatibility constraints.
- **Producer concurrency:** share thread-safe producer instances; avoid creating a new producer per event.
- **Retry policy:** use delay, jitter, and bounded retry budgets so broker incidents do not double load via retry storms.
- **Partition/queue count:** size high enough for parallelism without inflating overhead, cost, or fragmentation of ordering.
- **Quota/throttling:** when throttled on TPS/bandwidth, adjust capacity or circuit-break producers rather than spinning retries forever.

### 15.2. Overall Cost Model

\[
C_{\text{monthly}}\approx
C_{\text{MQ instance}}+
C_{\text{network/throughput}}+
C_{\text{storage/retention/replicas}}+
C_{\text{outbox RDS}}+
C_{\text{DR replication}}+
C_{\text{monitoring/logs}}+
C_{\text{operations}}.
\]

This is a **planning model**, not an official SKU billing formula. Every product, edition, and Region bills differently (resource reservations, message TPS, throughput, storage, traffic, etc.); review **Pricing/Billing** at purchase time.

Illustrative load at **500 events/sec**, **2 KiB** average payload:

\[
500\times 2\ \mathrm{KiB/s}=1000\ \mathrm{KiB/s}\approx 0.977\ \mathrm{MiB/s}
\]

Daily logical payload over 24 hours:

\[
1000\ \mathrm{KiB/s}\times 86400 / (1024^2)
\approx 82.4\ \mathrm{GiB/day}.
\]

**This is not exact billable storage**: it excludes serialization headers, compression, broker indexes, replication copies, compaction/cleanup overhead, read egress, message types, and SKU rules. Retaining 3 days with 1 vs. 3 copies changes billing according to Alibaba Cloud's storage implementation and SKU pricing. **Never blindly multiply unit cost by 3 when the SKU already bundles replicas.**

### 15.3. Retention and Backlog Lessons

Suppose consumers go offline for 5 days while topic retention is 3 days: **having received producer ACKs earlier does not let consumers read expired messages**. Raising `acks=all` never solves retention expiry under backlog. Instead:

1. Set retention greater than **worst-case outage + recovery/drain time**.
2. Alert on backlog by **oldest unconsumed message age**, not message count alone.
3. During extended outages, scale consumer capacity safely without bypassing idempotency.
4. Preserve authoritative outbox/OSS archives when replay beyond MQ retention may be needed.
5. Size outbox/audit retention for reconciliation and DR.
6. Model storage/replication costs before lengthening retention windows.

### 15.4. When Strong ACKs Are Unnecessary

For **sampled telemetry** where a 0.1% loss rate is approved by the product owner, `acks=0` or one-way mode (where supported) lowers latency and cost. Still measure **actual loss rates** and never mix telemetry with accounting-critical events. For course enrollments and payments, event loss has direct customer impact, so **prioritize broker ACKs and durable source-of-truth intent**.

## 16. Lab A — Kafka Producer ACK and Unknown Outcomes

### 16.1. Prerequisites

- A **dedicated lab ApsaraMQ for Kafka instance/topic** authorized for traffic tests.
- Confirm the topic storage engine: **cloud** vs. **local**. Enable producer idempotence only on supported local storage.
- A lab ECS/ACK host inside the **matching VPC** with `SASL_SSL`/ACL/TLS per endpoint/edition; never hard-code secrets.
- A compatible Kafka Java client (e.g., Kafka 3.x matching server support), JDK, and topic publish permission.
- A lab consumer printing **event_id + key + partition + offset** for verification.
- Cap budgets and quotas; avoid high load or production fault injection.

Configuration values are **placeholders**; verify against the **Client parameter configuration** doc for your exact version. Never run against live billing topics.

### 16.2. Step 1 — Create Event and Producer

Adapt `KafkaAckLab` from Section 6.2. Supply `KAFKA_BOOTSTRAP_SERVERS`, `KAFKA_TOPIC`, and authentication settings for the lab. On cloud storage, set `enable.idempotence=false` per Section 6.3.

Record a comparison table:

| Run | `acks` | `idempotence` | Measured result |
| --- | --- | --- | --- |
| A | 0 | false | Callback/Future **is not a broker ACK** |
| B | 1 | false or per support | Leader ACK; measured latency |
| C | all | false on cloud, true on local if supported | ACK per product storage/ISR; measured latency |

**Measure** ACK latency histograms across 100–1,000 small messages at an authorized rate; never fabricate preconceived numbers such as "all is exactly 2x slower." Network noise, batching, and topologies vary. Instantiate a fresh producer when switching `acks`; **never extrapolate across mismatched workloads**.

### 16.3. Step 2 — Record Broker Metadata

For `acks=1/all` successes:

~~~text
event_id: order-lab-1001/payment-succeeded/v1
topic: <actual lab topic>
partition: <actual value from RecordMetadata>
offset: <actual value from RecordMetadata>
ack_latency_ms: <measured p50/p95>
producer_config: acks=<...>, idempotence=<...>, storage=<...>
~~~

**Do not hard-code expected partitions or offsets**: they depend on key hashing, partition count, and prior topic data.

### 16.4. Step 3 — Simulate Unknown ACK Without Breaking the Broker

Instead of taking down a broker, use an in-app **test-double / mock publisher** to exercise both cases:

~~~text
Test case A: broker mock "not stored" then throws TimeoutException
  Outbox state: PENDING -> retry
  Downstream eventually sees exactly one business effect.

Test case B: broker mock "stored event" then drops ACK and throws timeout
  Outbox state: PENDING -> retry
  Broker/mock sees duplicate event attempts
  Consumer processed_event table accepts one business effect.

Assertions:
  business event_id identical across attempts;
  no success recorded on timeout alone;
  outbox not silently deleted on exhausted retries;
  processed-event marker + side effect commit atomically.
~~~

**The lab objective is verifying application recovery semantics, not forcing physical broker data loss.** If your team has an approved staging chaos environment, you may test network timeouts or leader failovers on lab resources, while recognizing a single chaos run is not guaranteed to trigger data loss.

### 16.5. Step 4 — Inspect Consumer Offsets and Retention

- Create an isolated **lab** consumer group starting at an agreed offset policy.
- Inspect partition traffic and consumer lag in Console/CloudMonitor; never infer business DB commits from topic counts.
- Log consumed event IDs to check duplicates and per-key ordering.
- Test the consumer deduplication handler with synthetic duplicates against the lab DB before testing real redelivery.
- Verify topic retention covers incident backfill without altering shared topics.

### 16.6. Step 5 — Cleanup and Cost Review

Close producers/consumers cleanly, delete **only approved lab resources**, and never delete shared topics or reset production consumer offsets. Check active paid Kafka instances, partitions/storage, CloudMonitor/SLS usage, and network resources for lingering charges. Save non-sensitive event IDs and metrics as evidence.

## 17. Lab B — RocketMQ 5.x `SendReceipt` and Retries

### 17.1. Prerequisites

- A lab ApsaraMQ for RocketMQ **5.x** instance, a **`MessageType=Normal`** topic, and valid endpoint/VPC access.
- Supported `rocketmq-client-java` gRPC SDK, JDK, and producer publish permissions.
- RocketMQ Console access to view **message traces** without embedding admin credentials in code.
- A lab consumer or trace view to verify broker acceptance independently of **consumer ACK**.
- Do not send Transaction/Ordered/Scheduled messages to a Normal topic.

### 17.2. Step 1 — Synchronous Send and `SendReceipt` Logging

Run `RocketMq5AckLab` from Section 8.2, emitting `event_id=order-lab-1001/payment-succeeded/v1` and printing the `MessageId` from `SendReceipt`. **Expected semantics:** synchronous `send()` returns only once the SDK receives the broker response; **never infer consumer completion**.

| Field | Source |
| --- | --- |
| Topic and instance ID | RocketMQ Console |
| Business event key | `setKeys` in code |
| `MessageId` | `SendReceipt.getMessageId()` |
| Producer send timestamp | App logs / trace |
| Broker arrival timestamp | Message trace (if enabled) |
| Send result | `Sent`/`Failed` in trace/SDK |
| Consumer processing | Consumer logs + business DB |
| Retry count | SDK metrics/traces where supported |

### 17.3. Step 2 — Async ACK and Process Shutdown

- Publish a message with `sendAsync`, awaiting the future/callback in the lab to inspect success/failure.
- Register a **shutdown hook** so the producer does not close while sends remain pending.
- Run a **mock timeout** experiment like Lab A: callback times out even though the mock broker persisted the message.
- Never allocate a new producer inside a retry loop; reuse the client as recommended.
- Normal messages already use transparent SDK retries; do not stack unbounded application retry loops on top.

### 17.4. Step 3 — Compare Producer and Consumer Acknowledgements

A RocketMQ `SimpleConsumer` workflow looks like:

~~~text
receive(message)
BEGIN DB transaction
  insert processed_event(event_id) if absent
  perform business side effect idempotently
COMMIT
ack(message)

If DB fails: ROLLBACK and DO NOT ack(message)
If ack fails after DB commit: message can redeliver -> dedupe.
~~~

Use `AckMessage`/`ack` appropriately for **5.x `SimpleConsumer`**; `PushConsumer` returns processing results via callback, which has **different ACK semantics**. Never call consumer ACK inside a producer callback, and never mark end-to-end completion upon `SendReceipt`.

### 17.5. Step 4 — Inspect Retention, Multi-Zone, and DR by Edition

- Open **Instance specifications** to check default/max retention, replica count, and **cross-AZ replication mode (sync/async)**.
- Review trace/metrics and confirm a source-instance producer ACK is not a cross-Region ACK.
- If a Global Replicator lab is available, inspect replication lag and test duplicate/reconciliation handling without disrupting production AZs or Regions.
- Include product edition, Region, and instance type in your report rather than generalizing one durability profile across every RocketMQ SKU.

### 17.6. Step 5 — Cleanup

Delete **only approved lab topics/groups/instances**; check lingering DR replication tasks, trace billing, and CloudMonitor/SLS charges. Never treat lab measurements as proof of production SLA or zero-RPO guarantees. Archive non-sensitive run IDs and evidence.

## 18. Troubleshooting Missing ACKs or Missing Messages

| Symptom | Possible cause | Safe diagnostic step |
| --- | --- | --- |
| `send()` returned a `Future`, message absent on broker | Unflushed buffer, process crash, auth/network issue | Await callback/`Future`, check outbox and client logs |
| Kafka `acks=0` "succeeds" with invalid offset | No broker ACK requested | Change policy if business requires confirmation |
| `acks=1` loses record on leader failure | Unreplicated before failure | Switch to `acks=all` with appropriate ISR/replica policy |
| Kafka `acks=all` times out | ISR/replica lag, leader election, network | Inspect ISR/under-replicated partitions and timeouts |
| `NotEnoughReplicas` | Active ISR below `min.insync.replicas` | Check replica health; do not lower min ISR recklessly |
| `NotEnoughReplicasAfterAppend` | Appended but insufficient replica responses | Outcome requires reconciliation; retry idempotently |
| `TimeoutException` yet consumer sees the message | Lost ACK packet or delayed callback | Deduplicate via `event_id`; do not declare definitive send failure |
| Kafka `CORRUPT_MESSAGE` on cloud storage | Unsupported idempotence enabled | Set `enable.idempotence=false` per topic engine |
| Kafka `Cluster authorization failed` with idempotence | Missing `IDEMPOTENT_WRITE` or cloud storage mismatch | Check local ACL grants or cloud-storage compatibility |
| `SaslAuthenticationException` | Wrong credentials/ACL/TLS/endpoint | Verify VPC, `SASL_SSL`, and secret rotation state |
| Kafka producer blocks inside `send()` | `buffer.memory` full or metadata unavailable | Check `max.block.ms`, in-flight count, throughput/throttling |
| Duplicate Kafka messages after retries | Lost ACK; idempotence disabled or out of scope | Enforce stable business key / outbox / inbox |
| Same order key processed out of order | Multiple producers, retries, partition changes | Add `order_version` guard, partition/SDK ordering config |
| RocketMQ `ClientException` on send | Wrong topic type, ACL, quota, timeout, endpoint | Check 5.x topic type + SDK and send traces |
| Transactional send to Normal RocketMQ topic | MessageType mismatch | Create proper `MessageType`; never mutate production topics casually |
| RocketMQ sync send slows API | SDK retries and broker throttling | Adjust timeout/retry budget; move to async outbox |
| RocketMQ async request misses callback | Process exited early or future dropped | Track futures and hook graceful shutdown |
| RocketMQ trace says `Sent` but enrollment missing | Consumer lag, DB error, or idempotent skip | Inspect consumer lag, retries, DLQ, and business ledger |
| Consumer ACKed, DB transaction failed | Premature consumer ACK | Move DB commit ahead of consumer ACK |
| Consumer DB committed, ACK failed | Lost consumer ACK | Rely on idempotent handler across broker redelivery |
| Events deleted while consumer offline | Retention expired | Increase retention; replay from outbox/archive |
| Source Region ACKed, DR lacks message | Cross-Region async replication lag | Check Global Replicator checkpoints and reconcile |
| Multi-AZ HA active yet AZ data loss occurred | Edition uses async cross-AZ data mode | Check SKU; use sync mode if RPO requires it |
| ACK succeeded yet DB order missing | Sent before DB commit / broken dual-write | Adopt transactional outbox or transaction checker |
| Outbox stuck `PENDING` | Dispatcher failed, stuck lease, auth error | Check claim lease expiry, retries/DLQ, alerts |
| Outbox deleted after exhausted retries | Flawed durability logic | Stop deleting failed critical events; quarantine instead |
| Dedupe marker saved without enrollment | Committed in separate transactions | Combine marker and side effect into one DB transaction |
| Duplicate notification emails sent | External API lacks idempotency | Use outbound notification outbox + provider idempotency |
| Bill spikes after enabling DR/retention | Added replicas, storage, traffic, traces | Audit Cost Center, budget, and RPO trade-offs |

### 18.1. 12-Step Runbook When Send Timeout Rates Spike

1. **Scope** product, Region, instance, topic, Kafka storage engine or RocketMQ version/edition, and start timestamp.
2. Quantify **business impact**: payments/enrollments vs. telemetry; pending count and oldest age.
3. Separate **queued, ACKed, timed-out, and permanent failures** via client metrics; never purge unknown-outcome events.
4. Check VPC/DNS/bootstrap endpoints, SGs/allowlists, SASL/ACL/TLS, and recent secret rotations.
5. Check broker health, quotas/throttling, Kafka ISR/replicas, or RocketMQ instance ceilings.
6. Compare network RTT, request timeouts, delivery timeouts, retries, and backoffs.
7. Verify topic storage engine: on Kafka cloud storage, confirm idempotence is not accidentally enabled.
8. Cross-check **message traces / partition status** by stable event ID — missing trace does not prove unreceived.
9. Freeze risky overrides; **never** lower min ISR or drop to `acks=0` just to force payment traffic through.
10. Use the outbox dispatcher to replay pending events with bounded backoff and consumer idempotency.
11. Audit `processed_events`/business ledgers, DLQs, retention margins, and cross-Region lag.
12. Confirm end-to-end SLO recovery and document postmortem findings, reconciled counts, duplicate side effects (must be 0), cost impact, and corrective actions.

### 18.2. Actions Never to Take

- Never assume a returned `Future` equals a broker ACK.
- Never equate a producer ACK with a consumer business commit.
- Never catch `TimeoutException` and mint a new `event_id` to retry payments.
- Never leave Kafka `enable.idempotence=true` enabled on unsupported ApsaraMQ cloud-storage topics.
- Never switch payment/enrollment events to `acks=0` solely for throughput.
- Never lower `min.insync.replicas` or replica counts to "fix" timeouts without an approved RPO review.
- Never ACK a consumer message before the DB transaction commits.
- Never run infinite retry loops or log raw PII payloads.
- Never purge pending/failed critical outbox rows or unhandled DLQ messages.
- Never mistake retention or multi-AZ service HA for backups or cross-region zero-RPO.

## 19. End-to-End Case Study: `PaymentSucceeded` and Lost-ACK Risk

### 19.1. Scenario

An online learning platform running **Spring Boot on ACK** with 8 API replicas stores `orders`/`payments` in **RDS MySQL** and emits `PaymentSucceeded` to **ApsaraMQ for Kafka** for an enrollment consumer and an email consumer. Peak launch traffic reaches **1,200 messages/second** at **2 KiB** average payload. The backend currently runs:

~~~java
// BROKEN CODE for critical business events — DO NOT deploy to production.
orderRepository.save(order);  // Separate transaction that commits independently.
kafkaProducer.send(new ProducerRecord<>(topic, orderId, payload));
return ResponseEntity.ok("Payment succeeded");
~~~

Observed symptoms:

- During a broker leader election, the API returned HTTP 200, yet some learners never got course access.
- Producers occasionally hit `TimeoutException`, and the team retried by generating a **new event UUID**.
- The consumer sent emails before writing `processed_events`, causing **duplicate emails**.
- The Kafka topic uses **cloud storage**, yet Kafka 3.x clients defaulted to `enable.idempotence=true` and threw `CORRUPT_MESSAGE`.
- Cross-Region DR is enabled, and the team assumed source producer ACKs meant **Region B already had copies**, without monitoring replication lag.

### 19.2. Design Tasks

1. Explain why `send()` above lacks a broker ACK and why HTTP 200 misleads callers about completion.
2. Compare `acks=0/1/all` across three criticality tiers: telemetry, marketing email, and payment.
3. Verify Kafka's **storage engine**; explain why cloud storage requires disabling producer idempotence per 2026 Alibaba Cloud docs.
4. If native Kafka idempotent producers or transactions are needed, identify the required storage engine, edition, ACLs, and limits.
5. Explain RF=3, ISR=2, `min.insync.replicas=2`, and why writes reject when ISR drops to 1.
6. Contrast a **lost ACK** with a **message that never reached the broker** when both trigger client timeouts.
7. Design a **stable event ID** derived from the order/payment attempt and preserve it across retries.
8. Write the `event_outbox` schema and commit orders + outbox atomically in RDS.
9. Design dispatcher lease claims, publishing, ACK confirmation, retries, and error quarantine.
10. Design the consumer inbox/processed table and unique enrollment constraint, committing ACKs **after** the DB transaction.
11. Explain why external email delivery also needs a notification outbox / idempotency key.
12. Contrast broker consumer offsets with RDS business completion state.
13. Plan a **lost-ACK test** simulating "broker persisted, response dropped" and verify only 1 business effect.
14. Size retention so a 4-day consumer outage remains replayable, and evaluate cost.
15. Design Region B DR failover accounting for replication lag, outbox reconciliation, and no async zero-RPO promise.
16. Propose dashboard metrics for producer ACK p95, retries, oldest outbox age, consumer lag, unresolved critical events, and duplicate effects.
17. Define staging-only fault-injection acceptance tests without touching production brokers.
18. Explain how to fix `CORRUPT_MESSAGE` after a client upgrade without disabling TLS or downgrading ACKs.
19. Evaluate whether switching to RocketMQ 5.x helps, contrasting `SendReceipt` with Kafka `acks`.
20. Build a cost model spanning MQ instance/throughput/storage/replicas, RDS outbox, DR sync, logs, and runbooks.

### 19.3. Decision Matrix

| Criterion | Solution to prove | Evidence |
| --- | --- | --- |
| Producer ACK | `acks=all` matching storage engine for high-durability events | Callbacks/`RecordMetadata` and broker metrics |
| Persistence | Broker storage replication/ISR matches fault model | Topology, instance edition, replica health |
| Event intent | RDS order and outbox commit in one transaction | SQL integration test including rollback |
| Unknown outcome | Timeouts never assumed definitively failed | Lost-ACK test and pending outbox inspection |
| Retry | Stable event ID preserved; backoff/jitter/timeout budget | Retry metrics and consistent event IDs |
| Deduplication | Consumer DB transaction + unique business key | 2 deliveries → 1 business effect |
| Ordering | Order version + partition/message group key | Test confirming stale updates do not overwrite newer state |
| Retention | Exceeds outage + catch-up + safety margin | Backlog oldest age and configured retention |
| DR | Replication checkpoint + replay/reconciliation | Regional failover drill, measured RPO |
| Security | VPC, ACL/SASL/TLS, secrets, RAM least privilege | Config and audit review |
| Operations | Error alerts, DLQ/outbox age alerts, runbook | On-call drill |
| Cost | Bills and capacity plan across traffic/replicas/retention | Cost Center estimates for matching load |

### 19.4. Expected Solution Summary

**The fix is never simply "turn on `acks=all`."** It requires:

- Step 1: RDS **commits order + outbox event** in one atomic transaction.
- Step 2: Outbox dispatcher publishes the **same business event ID** to a compatible Kafka topic, awaits **broker ACK**, and only then marks the row `SENT`.
- Step 3: If the broker ACK is lost, retries safely resend; **consumer deduplication** prevents duplicate side effects.
- Step 4: The consumer records the processed marker and grants access inside **one DB transaction**, sending consumer ACK/offset commit **after** commit.
- Step 5: Emails dispatch via an outbound notification outbox + provider idempotency where supported.
- Step 6: Reconcile RDS payments against enrollments continuously, monitor pending/DLQ counts, and reconcile after DR Regional failovers.
- Step 7: Rely on **replay/compensation** from the authoritative DB rather than assuming infinite broker retention.

If RocketMQ 5.x is added or chosen: use `SendReceipt`, message keys/traces, SDK retries, and appropriate instance HA/data replication; **never search for Kafka `acks=all` in RocketMQ**. If using RocketMQ transactional messages, carefully implement half-message states, transaction checkers, and timeouts—remembering they still do not replace idempotent consumers or business reconciliation.

## 20. Self-Check Questions and Completion Criteria

### 20.1. Questions

1. Does `producer.send()` returning a `Future` prove the broker received the event?
2. What distinct facts do producer ACK and consumer ACK confirm?
3. Can you conclude "the event was not saved" when a producer hits `TimeoutException`?
4. Why can retrying after a lost ACK introduce duplicates?
5. How do `acks=0`, `acks=1`, and `acks=all` differ?
6. Does "all replicas" in `acks=all` mean every replica configured initially?
7. With RF=3 and ISR=1, does `acks=all` guarantee 3 copies exist?
8. What availability trade-off does `min.insync.replicas=2` introduce when ISR drops?
9. Does `enable.idempotence=true` work on ApsaraMQ Kafka cloud-storage topics per 2026 docs?
10. What ACL permission does Kafka local-storage idempotence require when ACLs are enabled?
11. Does Kafka producer idempotence make an RDS transaction atomic with a Kafka send?
12. Are native Kafka transactions supported on all Alibaba Cloud storage engines?
13. Does a `Future.get(timeout)` timeout necessarily cancel the underlying network send?
14. Why must async callbacks be monitored and handled with graceful shutdown?
15. What does RocketMQ 5.x `SendReceipt` indicate?
16. Why can't RocketMQ 4.x `sendOneway` code be pasted straight into 5.x?
17. Is RocketMQ 5.x message retention independent of consumer ACKs?
18. Does multi-AZ service HA guarantee synchronous cross-AZ data replication?
19. Does a producer ACK in Region A prove Global Replicator already wrote to Region B?
20. Does a transactional half-message ACK allow consumers to read the event immediately?
21. Why can DB-commit followed by `send` without an outbox lose events?
22. What happens if the outbox dispatcher crashes after broker ACK but before marking `SENT`?
23. How does a consumer handling duplicates guarantee course enrollment happens only once?
24. Why must the `processed_events` marker commit in the same transaction as the business side effect?
25. For an external email API, can an RDS rollback undo an already-sent email?
26. If consumers are offline longer than retention, does an earlier producer ACK preserve replay?
27. Does SMQ `SendMessage` returning `MessageId` imply a consumer business commit succeeded?
28. Which metric detects payment events stuck in the outbox?
29. Why doesn't "100% send success rate" prove "100% business completion"?
30. What is the latency/throughput trade-off when increasing `linger.ms`?
31. What should you inspect if `CORRUPT_MESSAGE` occurs on ApsaraMQ Kafka after a client upgrade?
32. What business sign-off is required before choosing `acks=1` to reduce latency?
33. How do message durability, retention period, and DR RPO differ?
34. Should producers retry permanent errors like `TopicNotFound` or `AccessDenied`?
35. In a lost-ACK lab test, should you verify "only one broker message" or "only one business side effect"?
36. When a consumer offset committed yet the RDS side effect is missing, where is the design bug?

### 20.2. Short Answer Key

| Question | Core focus |
| --- | --- |
| 1–4 | `send()` is not an ACK; timeouts leave unknown outcomes; retries duplicate |
| 5–8 | ACK levels, ISR, min ISR, and write availability trade-offs |
| 9–12 | ApsaraMQ cloud storage lacks idempotent producer; local storage/ACL/transaction scopes |
| 13–14 | Timeout does not reliably cancel send; async callbacks and graceful shutdown |
| 15–20 | RocketMQ 5 `SendReceipt`, modes, retention, multi-AZ, half-messages, and async cross-region DR |
| 21–25 | Transactional outbox, duplicate replay, inbox DB transaction, and external side effects |
| 26–29 | Retention is bounded; broker ACKs differ from business completion |
| 30–33 | Batch latency, storage compatibility, business RPO, retention/DR |
| 34–36 | Permanent vs. transient errors; effectively-once business effects; consumer ACK only after DB commit |

### 20.3. Practical Acceptance Criteria

| Criterion | Evidence |
| --- | --- |
| Semantics | Clear distinction across enqueue / broker ACK / consumer ACK / business commit |
| Kafka policy | Compares `acks=0/1/all` and flags cloud vs. local storage constraints |
| Client code | Uses callbacks/`Future.get`, proper exception handling, and secret injection |
| RocketMQ 5 | Correct `SendReceipt`, Normal topic type, and 5.x SDK |
| Failure testing | Mocked lost ACK with retries keeping the same business event ID |
| Durable intent | Order + outbox committed in the same RDS transaction |
| Idempotency | Marker + side effect committed in one DB transaction |
| Ordering | Per-aggregate sequence/revision guard |
| Disaster recovery | No promise of zero-RPO over async cross-region replication |
| Retention | Backlog/replay recovery plan covering consumer outages |
| Monitoring | ACK latency, timeouts, outbox pending/age, DLQ, consumer lag |
| Security | Private VPC, ACL/SASL/TLS, proper secret handling |
| Cost | Estimates for MQ, storage/retention/DR, logs, RDS outbox |
| Safety | No fault injection or resource deletion in production |

## 21. Summary and Official Documentation

### 21.1. Principles to Remember

**Producer ACK is one link in the end-to-end durability chain.** On Alibaba Cloud:

1. In Kafka, `acks=0` skips broker waits, `acks=1` waits for the leader, and `acks=all` enforces stronger ISR/storage conditions—requiring attention to replica health and min ISR.
2. **Kafka cloud-storage topics do not support producer idempotence** per Alibaba Cloud docs; configure Kafka 3.x clients appropriately and deduplicate at the business layer.
3. In RocketMQ 5.x, `SendReceipt` on a normal message confirms broker acceptance under its send contract; **it never confirms consumer completion** or cross-Region async replication.
4. **Timeouts never prove definitive failure.** Brokers may persist messages whose ACKs were dropped; preserve a stable event ID across retries.
5. A **transactional outbox** binds publish intent to RDS commits, while **idempotent consumer transactions** shield side effects from duplicates.
6. Design **retention, multi-AZ data replication, DR lag, and RPO/RTO** explicitly; no ACK turns a broker into loss-proof infinite storage.
7. Monitor **send ACKs/unknowns, outbox backlog, consumer progress, DLQs, replication lag, security, and costs**.
8. **Strongest proof** comes from staging integration tests, safe fault injection, and business-ledger reconciliation — never a single "sent successfully" counter.

### 21.2. Alibaba Cloud Documentation — ApsaraMQ for Kafka

- [ApsaraMQ for Kafka — Configure client parameters (2026-03-11)](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/rules-for-configuring-client-parameters)
- [ApsaraMQ for Kafka — Best practices for producers (2026-03-11)](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/use-cases/best-practices-for-producers)
- [ApsaraMQ for Kafka — Confirm sends through callbacks and CloudMonitor (2026)](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/how-can-i-determine-whether-a-message-is-sent-on-the-client)
- [ApsaraMQ for Kafka — Comparison between storage engines](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/comparison-between-storage-engines)
- [ApsaraMQ for Kafka — Kafka cloud storage idempotence unsupported / authorization error (2026-06-21)](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/cluster-authorization-failed)
- [ApsaraMQ for Kafka — FAQ and producer acks](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/other-questions)
- [ApsaraMQ for Kafka — Storage engine terms](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/terms)
- [ApsaraMQ for Kafka — Resolve Kafka client connection/authentication errors](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/what-do-i-do-if-an-error-is-reported-when-i-use-the-apsaramq-for-kafka-client)

### 21.3. Alibaba Cloud Documentation — ApsaraMQ for RocketMQ 5.x

- [RocketMQ 5.x — Normal message lifecycle and Java SDK sample](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/normal-messages)
- [RocketMQ 5.x — Message sending retries and throttling (2026-03-11)](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sending-retry-and-throttling)
- [RocketMQ 5.x — Message definition, persistence and usage (2026-10-08)](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/messages)
- [RocketMQ 5.x — Message storage and cleanup](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/message-storage-and-cleanup)
- [RocketMQ 5.x — Instance specifications and cross-AZ data replication](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/instance-specifications)
- [RocketMQ 5.x — Instance multi-AZ and cross-region disaster recovery](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/security-and-compliance/instance-disaster-recovery)
- [RocketMQ 5.x — Best practices based on SLA (2026-09-16)](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/use-cases/best-practices-for-cloud-message-queue-rocketmq-5-x-based-on-sla)
- [RocketMQ 5.x — Transactional messages and half-message commit](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/transactional-messages)
- [RocketMQ 5.x — Consumer types and ACK semantics](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-types)
- [RocketMQ 5.x — Global Message Replication / Replicator](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/instructions-for-use)
- [RocketMQ 5.x — Message trace parameters and costs](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/message-traces)
- [RocketMQ 4.x — Three normal sending modes (for version comparison)](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-4-x-series/developer-reference/three-modes-used-to-send-normal-messages)

### 21.4. SMQ and Apache Kafka Additional References

- [Simple Message Queue (formerly MNS) — SendMessage API](https://www.alibabacloud.com/help/en/mns/developer-reference/sendmessage)
- [Apache Kafka — Producer Configs (acks, retries, idempotence, timeouts)](https://kafka.apache.org/documentation/#producerconfigs)
- [Apache Kafka — Delivery semantics](https://kafka.apache.org/documentation/#semantics)
