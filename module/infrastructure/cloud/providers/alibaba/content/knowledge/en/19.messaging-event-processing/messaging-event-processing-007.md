# Processing Order and Ordering Guarantee Scopes on Alibaba Cloud

In an e-commerce application, a single order may emit **`ORDER_CREATED` → `PAYMENT_CONFIRMED` → `SHIPPED` → `DELIVERED`**. If the system receives **`SHIPPED`** before **`PAYMENT_CONFIRMED`**, order status, emails, and inventory can become corrupted. Simply introducing a message broker does not automatically establish a global total order matching when events occurred. Distributed brokers are engineered for **high throughput, redundancy, and fault recovery**; ordering holds strictly within the **scope and preconditions** documented by each service.

This lesson belongs to the **Messaging and Event Processing** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The context covers Spring Boot deployments on ECS, ACK, and Function Compute using **ApsaraMQ for RocketMQ, ApsaraMQ for Kafka, Simple Message Queue (formerly MNS), ApsaraMQ for RabbitMQ, and EventBridge**, connected to RDS/PolarDB, OSS, and analytics platforms. The goal is designing **sufficient ordering correctness for business invariants without needlessly sacrificing scalability, observability, security, or cost**.

> **Scope as of 2026-11:** documentation clearly differentiates **RocketMQ 5.x vs. 4.x**, **Alibaba Cloud Kafka Cloud Storage vs. Local Storage**, **region-restricted SMQ FIFO**, **RabbitMQ Single Active Consumer**, and **EventBridge Event Bus vs. Event Stream**. Availability, editions, APIs/SDKs, regions, message types, limits, and pricing vary over time. All topic names, queues, order IDs, load figures, and credentials in examples are **illustrative**; work only against approved lab resources.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **business causal order, producer publish order, broker storage order, delivery order, processing order, and side-effect commit order**.
2. Explain why **topic-wide FIFO** differs from **FIFO by `MessageGroup`, Kafka partition, or SMQ `MessageGroupId`**, and why EventBridge fan-out provides no global total order.
3. Identify the exact requirements for **RocketMQ 5.x FIFO**: FIFO topic, stable message group, single/serialized producer, ordered consumer group, and serial processing/ACK.
4. Distinguish **RocketMQ 4.x sharding keys** from **5.x `MessageGroupHash`**; understand upgrade risks and retry interactions.
5. Design **Kafka producer keys/partitions** and choose **Local Storage Partitionally Ordered Messages** when strict broker-failure ordering is truly required on Alibaba Cloud Kafka.
6. Recognize **SMQ FIFO queues/topics**, supported region constraints, and visibility timeouts; know RabbitMQ requires **Single Active Consumer** for ordered delivery.
7. Build **event sequences/versions, transactional outboxes, idempotent consumers, state machines, and optimistic concurrency** to safeguard business correctness across duplicates, retries, replays, and out-of-order arrivals.
8. Plan for **poison messages, head-of-line blocking, DLQs, backlogs, hot keys, partition scaling**, and recovery workflows.
9. Test invariants via **fault injection**, and measure p95/p99 latency, per-group lag, replay correctness, dropped/skipped events, and TCO.

## 2. Which Order Is Actually Guaranteed?

An event traverses multiple stages:

~~~text
Business transaction commit
  → Producer builds event
  → Producer sends request to broker
  → Broker receives and persists message
  → Broker delivers to consumer
  → Handler begins processing
  → Side effect commits in DB / external service
  → Consumer ACK / offset commit
~~~

**Ordering at one stage never automatically implies ordering at every downstream stage.**

| Ordering layer | Example | Why can it diverge from adjacent layers? |
|---|---|---|
| **Business/causal order** | An order must be created before shipping | Wall-clock event times across hosts suffer from clock skew |
| **Source DB commit order** | RDS commits TX A before TX B | Two service instances may poll outbox/CDC out of lockstep |
| **Producer send order** | Producer emits E1 then E2 serially | Concurrent threads or multiple producers can race |
| **Broker append/store order** | Broker stores E2 in partition ahead of E1 | Network delays, producer retries, routing, broker failover |
| **Delivery order** | Consumer polls E1 before E2 | Batching, rebalances, retries, competing consumers |
| **Processing start order** | Handler starts E1 before E2 | Async worker pools interleave execution |
| **Side-effect commit order** | SQL `UPDATE` E2 commits before E1 | E1 calls a slow API or hits row lock/retry |
| **ACK/offset order** | E2 ACKs before E1 | Auto-commit or parallel executors corrupt crash/replay recovery |

### 2.1. A Frequent Implementation Mistake

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant MQ as Message Broker
    participant C as Consumer
    participant DB as Order DB
    P->>MQ: E1 PAYMENT_CONFIRMED
    P->>MQ: E2 SHIPPED
    MQ->>C: Deliver E1
    MQ->>C: Deliver E2
    C-->>DB: Async task E1 (slow)
    C->>DB: Async task E2 (fast)
    DB-->>C: E2 committed first
    DB-->>C: E1 committed later
~~~

The broker **delivered in order**, yet the application **processed and committed out of order**. Hence, "ordered delivery" is only one prerequisite for **end-to-end ordered effects**.

### 2.2. Three Distinct Guarantees

- **FIFO:** messages inside a defined scope are served in broker/producer order.
- **At-least-once delivery:** a message can be redelivered after faults, running **more than once**.
- **Exactly-once business effect:** a business state change effectively applies once, combining **idempotency, transactions, unique keys, or version guards**—never implied by FIFO alone.

A broker can guarantee **FIFO per group while still delivering duplicates**: e.g., `version=2` arrives strictly after `version=1` yet is redelivered when an ACK drops; consumers must still detect that `version=2` already applied.

## 3. Ordering Scopes: Global, Partition, Group, or Entity?

Always define ordering alongside its **scope** and **failure assumptions**.

| Scope | Meaning | Best suited for | Drawbacks |
|---|---|---|---|
| **Global total order** | Every message on a stream obeys one sequence | Dedicated matching engines, strict audit sequencers | Demands centralized serialization / throughput bottleneck |
| **Topic/queue-wide FIFO** | Delivery matches storage order of one queue | RabbitMQ Single Active Consumer within scale bounds | Low consumer concurrency |
| **Partition order** | Records within one partition follow append order | Kafka key → partition | No cross-partition order |
| **`MessageGroup` / `MessageGroupId`** | Serial per group; distinct groups run in parallel | RocketMQ 5.x, SMQ FIFO | Hot group stalled by any bad message |
| **Business entity version** | Monotonically increasing version per order/account | Order status, CDC projections | Requires source version generation and verification |
| **Causal partial order** | Only specific dependencies must precede transitions | Cross-topic microservices events | Requires correlation, dependencies, and state machines |
| **Unordered** | Independent events | Emails and metrics without sequence invariants | Maximizes throughput and elasticity |

**Do not enforce ordering between unrelated orders A and B.** Grouping by **`orderId`** keeps order A strictly sequential while letting order B process in parallel.

### 3.1. Alibaba Cloud Product Matrix

| Product / mode | Documented scope | Special preconditions | What NOT to expect |
|---|---|---|---|
| **RocketMQ 5.x FIFO** | **`MessageGroup`** | FIFO topic + serial producer sends + ordered consumer group | Topic-wide total order across all messages |
| **RocketMQ 4.x ordered** | Sharding key / queue | Same sharding key routes to same queue + ordered listener | Identical API/`MessageGroupHash` semantics to 5.x |
| **ApsaraMQ for Kafka Normal** | Keyed partition, normally append order | Cloud Storage; failovers may cause minor reordering | Strict order across all broker failures |
| **Kafka Partitionally Ordered** | **Partition**, including broker failures | Local Storage (Professional Edition); ordering vs. availability trade-off | Cross-partition total order |
| **SMQ FIFO** | **`MessageGroupId`** | FIFO queue/topic + FIFO DLQ; region availability restricted | FIFO behavior on Standard Queues/Topics |
| **ApsaraMQ RabbitMQ ordered** | Single **queue** via one active consumer | `x-single-active-consumer=true`, supported edition | Parallel async handlers committing in order |
| **EventBridge Event Bus** | Routing/fan-out without total order guarantees | Rules + targets + independent retries | Consistent order across multiple targets |
| **EventBridge Event Stream** | High-throughput 1:1 ordered-data pipeline | Verify source/target and connector semantics | Identical guarantees across arbitrary sources/sinks |

For **SMQ FIFO**, September 2026 docs list **China (Hangzhou), China (Shanghai), and China (Shenzhen)** as supported regions; other regions require feature enablement requests. **Never assume SMQ FIFO is available in Singapore by default.** For Singapore labs, choose a product and edition actually supported there. [SMQ Ordered Message](https://www.alibabacloud.com/help/en/mns/developer-reference/sequential-message).

## 4. Choosing Ordering Keys from Business Invariants

An **ordering key** determines which entities serialize together. Picking poorly causes overly coarse locking, hot partitions, or broken order when one entity splits across groups.

| Domain | Good key | Poor key | Why |
|---|---|---|---|
| Order lifecycle | **`orderId`** | Constant `'all-orders'` | Transitions of a single order must serialize |
| Wallet / account balance | **`accountId`** or ledger key | `transactionId` | Concurrent balance updates on one account must serialize |
| IoT device telemetry | **`deviceId`** | `eventType` | Events from one device should not split across telemetry types |
| User profile CDC | **`userId`** | Single global region | Updates for one user require version ordering |
| Per-product inventory | **`skuId`** | Entire `storeId` | Protects hot SKUs without locking the whole store |
| Independent notifications | **No ordering key needed** | Single global lock | Never pay for FIFO without an invariant |

**Never substitute `userId` for `orderId` out of convenience:** one user can own hundreds of independent orders, causing one slow order to stall all others.

### 4.1. Granularity Analysis

~~~text
order-1001:
  E1 CREATED
  E2 PAID
  E3 SHIPPED
  E4 DELIVERED

order-1002:
  E1 CREATED
  E2 CANCELLED

Desired:
  order-1001: E1 → E2 → E3 → E4
  order-1002: E1 → E2
  No requirement that order-1001 E2 precede order-1002 E1.
~~~

**Aggregate throughput scales** with many independent groups, yet **any single group stays strictly sequential**. Group/partition cardinality and key skew govern throughput far more than consumer Pod count alone.

### 4.2. Ordering Keys Differ from Event IDs and Trace IDs

- **`MessageGroup` / `MessageGroupId` / partition key:** binds routing and ordering scope.
- **Event ID:** identifies one logical business event for deduplication/idempotency.
- **Broker message ID:** broker-assigned storage identifier useful for tracing, **not a reliable business idempotency key** across producer retries or republishes.
- **Correlation / trace ID:** links distributed requests across services; implies no ordering.
- **Entity version / sequence:** monotonic business counter catching gaps, duplicates, and out-of-order arrivals.

Never pass a **random per-message UUID** as the ordering key if events for the same order must stay grouped.

## 5. Establish Ordering at the Source, Not Just the Broker

RocketMQ 5.x documentation stipulates three production-order requirements: **same `MessageGroup`, single producer, serial sending**. If two producers across two AZs emit events for the same `orderId`, network jitter can deliver the second event before the first—and the broker has no way to tell which belonged earlier.

~~~mermaid
sequenceDiagram
  participant A as Producer A
  participant B as Producer B
  participant MQ as FIFO Broker
  A->>A: Commit CREATED version=1
  B->>B: Commit PAID version=2
  B->>MQ: Send PAID v2 (arrives first)
  A->>MQ: Send CREATED v1 (arrives later)
  Note over MQ: Even group=order-1001 cannot reconstruct causal order
~~~

**Solution:** anchor ordering at an **authoritative source**—DB transaction/version, transactional outbox, CDC commit position, single leader/writer, or sequencer. Consumers must validate **`expectedVersion`** rather than blindly trusting timestamps or broker arrival order.

### 5.1. Suggested Event Envelope

~~~json
{
  "eventId": "evt-1001-v3",
  "aggregateType": "Order",
  "aggregateId": "order-1001",
  "aggregateVersion": 3,
  "eventType": "ORDER_SHIPPED",
  "occurredAt": "2026-11-29T05:30:00Z",
  "schemaVersion": 1,
  "traceId": "trace-demo-001",
  "payload": {
    "shippingRef": "demo-shipment",
    "region": "ap-southeast-1"
  }
}
~~~

Allocate **`aggregateVersion` atomically alongside the canonical DB state transition**, rather than computing `System.currentTimeMillis()` independently on stateless replicas.

### 5.2. Version vs. Time

| Field | Use | Risk |
|---|---|---|
| **`event-time`** | BI, time windows, business timestamps | Clock skew and late arrivals |
| **`ingest-time`** | Broker latency and monitoring | Network delay and retries |
| **`broker offset`** | Position in one queue/partition | Not comparable across two partitions |
| **`aggregateVersion`** | Exact state sequence of one entity | Must be minted in a transactional source |
| **`global sequence`** | System-wide total order when truly mandatory | Sequencer bottleneck, SPOF, throughput/cost |

Without a business sequence, never treat **event timestamps** as equivalent to total ordering: concurrent events collide on timestamps, clocks drift, and backfills arrive out of order.

## 6. ApsaraMQ for RocketMQ 5.x: FIFO by `MessageGroup`

**ApsaraMQ for RocketMQ 5.x** fits **orders, wallets, CDC projections, and workflows** needing strict per-entity sequence alongside cross-entity parallelism via **FIFO topics + `MessageGroup`**.

### 6.1. Two Mandatory Halves

**Production order:**

1. Topic must have **`MessageType=FIFO`**.
2. Every event for the same order sets the **same `MessageGroup`**, e.g., `order-1001` (do not misuse a trace key as substitute).
3. Events in one group must publish from a **single logical producer sending sequentially**. Multi-threaded or multi-instance parallel sends make arrival order nondeterministic.

**Consumption order:**

1. The **consumer group** must be configured for **ordered delivery** in the RocketMQ 5.x Console.
2. The handler receives `E1`, **processes and commits DB effects synchronously**, and returns `SUCCESS`/ACK before handling `E2` for that group.
3. Never hand `E1` and `E2` off to an executor pool and ACK early before DB commits succeed.
4. With **`SimpleConsumer`**, preserve order within batches, **ACK one message at a time**, and avoid pulling ahead for the same group while a prior event remains unfinished.

These two halves are independent: **a FIFO topic never turns a concurrent consumer group into an ordered one**, and a serial consumer cannot fix out-of-order producer publishing. [RocketMQ 5.x ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1).

### 6.2. `MessageGroupHash`

RocketMQ 5.x uses **`MessageGroupHash`** (documented as using **SipHash**) to hash messages sharing a `MessageGroup` onto the same queue. Multiple distinct groups can share one physical queue while still executing independently per group under supported SDK conditions.

~~~mermaid
flowchart LR
  A["order-1001 v1,v2,v3"] --> H["MessageGroupHash"]
  B["order-1002 v1,v2"] --> H
  C["order-1003 v1,v2,v3"] --> H
  H --> Q1["Queue 1: groups 1001,1003"]
  H --> Q2["Queue 2: group 1002"]
  Q1 --> G1["Serial effects order-1001"]
  Q1 --> G3["Serial effects order-1003"]
  Q2 --> G2["Serial effects order-1002"]
~~~

**There is NOT one physical queue per `MessageGroup`.** Many groups hash into shared queues, bounded by queue count, key distribution, SDK version, and throughput. A **hot group** cannot scale throughput endlessly by merely adding consumer Pods.

### 6.3. Illustrative RocketMQ 5.x Java Producer

Uses a compatible **RocketMQ 5.x gRPC SDK**, assuming a pre-created **FIFO topic** and VPC access from **ECS/ACK**. Build dependencies, live endpoints, and credentials are omitted.

~~~java
import java.nio.charset.StandardCharsets;
import org.apache.rocketmq.client.apis.ClientConfiguration;
import org.apache.rocketmq.client.apis.ClientServiceProvider;
import org.apache.rocketmq.client.apis.message.Message;
import org.apache.rocketmq.client.apis.producer.Producer;
import org.apache.rocketmq.client.apis.producer.SendReceipt;

public final class FifoOrderProducerDemo {
    public static void main(String[] args) throws Exception {
        // Fetch actual endpoint from RocketMQ 5.x Console; never hard-code secrets.
        String endpoint = "<ROCKETMQ_VPC_ENDPOINT>";
        String topic = "orders-events-fifo-lab";
        String orderId = "order-1001";

        ClientServiceProvider provider =
            ClientServiceProvider.loadService();
        ClientConfiguration config = ClientConfiguration.newBuilder()
            .setEndpoints(endpoint)
            .build();
        Producer producer = provider.newProducerBuilder()
            .setTopics(topic)
            .setClientConfiguration(config)
            .build();

        // Single producer/thread sending synchronously in business order.
        for (int version = 1; version <= 3; version++) {
            String eventId = orderId + "-v" + version;
            String body = "{\"eventId\":\"" + eventId
                + "\",\"aggregateId\":\"" + orderId
                + "\",\"aggregateVersion\":" + version + "}";
            Message message = provider.newMessageBuilder()
                .setTopic(topic)
                .setKeys(eventId)
                .setTag("ORDER_STATE")
                .setMessageGroup(orderId)
                .setBody(body.getBytes(StandardCharsets.UTF_8))
                .build();

            SendReceipt receipt = producer.send(message);
            System.out.println("Published " + eventId
                + ", brokerId=" + receipt.getMessageId());
        }
        producer.close();
    }
}
~~~

**Practical note:** for public endpoints or editions enforcing authentication, wire **`CredentialProvider`** per product docs without storing real secrets in source control. This demo uses **synchronous sends** to illustrate order—not peak throughput for millions of orders. Production code pulls ordered events from an **outbox/CDC stream** rather than minting versions via loops across stateless replicas.

### 6.4. Illustrative RocketMQ 5.x `PushConsumer`

~~~java
import java.util.Collections;
import org.apache.rocketmq.client.apis.*;
import org.apache.rocketmq.client.apis.consumer.*;

public final class FifoOrderConsumerDemo {
    public static void main(String[] args) throws Exception {
        String endpoint = "<ROCKETMQ_VPC_ENDPOINT>";
        String topic = "orders-events-fifo-lab";
        String group = "orders-projection-ordered-lab";

        ClientServiceProvider provider =
            ClientServiceProvider.loadService();
        ClientConfiguration config = ClientConfiguration.newBuilder()
            .setEndpoints(endpoint)
            .build();
        FilterExpression filter =
            new FilterExpression("*", FilterExpressionType.TAG);

        PushConsumer consumer = provider.newPushConsumerBuilder()
            .setClientConfiguration(config)
            .setConsumerGroup(group)
            .setSubscriptionExpressions(Collections.singletonMap(topic, filter))
            .setMessageListener(message -> {
                try {
                    // 1. Transaction + idempotency + version guard.
                    // 2. Commit DB transaction BEFORE returning SUCCESS.
                    // 3. Never dispatch async and ACK early.
                    applyIdempotentStateChange(message);
                    return ConsumeResult.SUCCESS;
                } catch (Exception e) {
                    // Broker/client retries per policy; never swallow errors.
                    return ConsumeResult.FAILURE;
                }
            })
            .build();

        // Keep consumer alive in lab; implement graceful shutdown on exit.
        new java.util.concurrent.CountDownLatch(1).await();
        // In real applications: close consumer cleanly inside a shutdown hook.
    }

    private static void applyIdempotentStateChange(
        org.apache.rocketmq.client.apis.message.MessageView message) {
        // Pseudocode requiring RDS transaction, unique eventId, and version check.
        // No live SQL connection included here.
    }
}
~~~

**This skeleton is illustrative, not production-complete.** Configure the ordered consumer group in the Console, wire SDK dependencies, permissions, logging, shutdown lifecycle, and a real RDS handler. On supported RocketMQ 5.x SDKs (Java **5.0.8+**, C++ **5.0.3+**), **`PushConsumer` can process distinct `MessageGroup`s concurrently on separate threads even within the same `MessageQueue`**—so an entire queue need not lock to one thread. [RocketMQ ordered messages – concurrency](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1).

### 6.5. Critical Technical Limits

- **`MessageGroup`** length is **1–64 bytes** per RocketMQ 5.x quotas; keep IDs stable and validate UTF-8 byte length rather than character count.
- Create topics with **`MessageType=FIFO`**; never publish FIFO messages into Normal/Delay/Transaction topics indiscriminately.
- FIFO guarantees **logical order within one group**, not across separate groups.
- **Same-group retries block later messages in that group** until the failing event succeeds or exhausts retries.
- Exhausting retries sends the message to **DLQ or discards/skips it** depending on policy; advancing to `v2` after `v1` skipped **does not make `v2` safe**.
- Strict ordering can raise latency and cost; RocketMQ 5.x ordered consumer groups can incur ordered-message billing per product docs.

## 7. RocketMQ 4.x and 5.x Do Not Share Identical APIs or Migration Routing

**RocketMQ 4.x** implements **partitionally ordered messages** using a **sharding key**. SDKs, providers, editions, and ordered callbacks differ from 5.x. Never paste `setMessageGroup` from RocketMQ 5.x into 4.x SDKs expecting compilation or identical hashing.

| Aspect | RocketMQ 4.x | RocketMQ 5.x |
|---|---|---|
| Routing key | **Sharding key** | **`MessageGroup`** |
| Scope | Queue/partition mapped by sharding key | Group-scoped FIFO; multiple groups share queues |
| SDK | ONS/TCP by version | RocketMQ 5.x gRPC client |
| Publish conditions | Same sharding key + serial sends | Same `MessageGroup` + single/serial producer |
| Consume conditions | Ordered listener + queue semantics | FIFO topic + ordered `ConsumerGroup` + serial effects |
| Concurrency | Tied to queue/consumer mode | Per-group parallelism in newer SDKs |
| Retry config | Ordered retries differ from Normal | 5.x retry policy / `MessageGroup` blocking |
| Upgrade | Must drain legacy messages | Uses `MessageGroupHash` and 5.x consumer modes |

2026 docs highlight that **`MessageGroupHash` is 5.x-only** (absent in 3.x/4.x). During 4.x → 5.x upgrades, changed queue mapping can reorder unconsumed legacy messages unless you **drain old topics/queues first before switching producers/consumers**. [RocketMQ producer load balancing](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/load-balancing-for-producers).

### 7.1. FIFO, Delayed, and Transactional Messages

**Never assume a single message combines FIFO ordering with scheduled/delayed or transactional semantics.** Message types map to distinct topic types/SDK capabilities; RocketMQ 4.x documentation notes ordered, scheduled, and transactional messages are **mutually exclusive**. Check the 5.x feature matrix carefully; to **schedule an order cancellation**, emit a separate delayed event and verify **`aggregateVersion`/state** upon arrival rather than expecting delayed messages inside a FIFO group stream.

### 7.2. Version-Specific Retry Settings

RocketMQ 4.x ordered messages use `suspendTimeMillis` intervals and much higher default retry caps than Normal messages. RocketMQ 5.x manages limits via group retry policies and quotas; never reuse **ONS 4.x flags** for 5.x gRPC. In ordered streams, **excessive retry caps stall a group for hours**, while **too few retries send vital events to DLQ early**, creating version gaps.

## 8. ApsaraMQ for Kafka: Partition-Scoped Ordering

Kafka persists records in **append-only logs** split into **partitions**. Every record carries a **`topic`, `partition`, and `offset`**. Offsets strictly increase within one partition; Partition 0 offsets and Partition 1 offsets **do not share a common timeline**.

~~~mermaid
flowchart LR
  P["Producer: key=orderId"] --> HASH["Key-based partitioner"]
  HASH --> P0["Partition 0: order-1001 v1,v2,v3"]
  HASH --> P1["Partition 1: order-1002 v1,v2"]
  HASH --> P2["Partition 2: order-1003 v1,v2"]
  P0 --> C0["Consumer: serial by offset 0..."]
  P1 --> C1["Consumer: serial by offset 0..."]
  P2 --> C2["Consumer: serial by offset 0..."]
~~~

**Inside one consumer group**, partitions are assigned exclusively to active group members so two consumers never read the same partition simultaneously under normal assignment. Still, **application code can break ordering** if records from one partition fan out into an unlocked async thread pool.

### 8.1. Stable Kafka Partition Keys

~~~text
topic = "orders-events"
record.key = "order-1001"
record.value = { eventId:"evt-1", aggregateVersion:1, ... }

record.key = "order-1001"
record.value = { eventId:"evt-2", aggregateVersion:2, ... }

record.key = "order-1002"
record.value = { eventId:"evt-3", aggregateVersion:1, ... }
~~~

- Identical keys **map to the same partition** under the current partitioner, provided **partition count and partitioner do not change**.
- **Keyless records** distribute via sticky/round-robin partitioners across client versions, breaking per-order grouping.
- A Kafka **record key controls partitioning**, not event uniqueness—track `eventId` separately.
- Multiple producers publishing with the same key **have no built-in causal ordering**, so source sequencing remains mandatory.

### 8.2. Key Specifics of ApsaraMQ for Kafka in 2026

Alibaba Cloud docs distinguish **two storage engines** and message types:

| Criterion | **Cloud Storage** | **Local Storage** |
|---|---|---|
| Associated message type | **Normal Message** | **Partitionally Ordered Message** |
| Same key | Stored in same partition, normally in send order | Stored in same partition, strictly in send order |
| Broker upgrade / failover | **Minor out-of-order deliveries possible** due to rerouting | Preserves strict **per-partition order**, though impacted partitions may pause writes until recovery |
| Edition | Standard and defaults | Available on **Professional Edition (non-serverless)** under doc conditions |
| Idempotence, transactions, compaction | Verify restrictions; not all Kafka features supported | Docs recommend Local Storage for these features |
| Trade-off | Strong availability, elasticity, and latency for general workloads | Strict partition ordering under failure at the cost of write availability |

This is a **managed Alibaba Cloud behavior**, contradicting generic claims that "Kafka always preserves strict partition FIFO across every failover." See [Kafka storage engine comparison](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/comparison-between-storage-engines) and [Create Kafka topics](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/getting-started/step-3-create-resources).

**When strict per-partition ordering across broker failures is non-negotiable**, PoC **Local Storage / Partitionally Ordered Messages** in a supported edition/region. Conversely, when high availability is paramount and consumers enforce version guards, **Cloud Storage / Normal Messages** offer greater elasticity and lower operational friction.

### 8.3. Lab Producer Configuration

Java Kafka producer:

~~~java
import java.util.Properties;
import java.util.concurrent.TimeUnit;
import org.apache.kafka.clients.producer.*;
import org.apache.kafka.common.serialization.StringSerializer;

public final class KafkaKeyedOrderProducer {
    public static void main(String[] args) throws Exception {
        Properties cfg = new Properties();
        cfg.put("bootstrap.servers", "<KAFKA_VPC_BOOTSTRAP>");
        cfg.put("key.serializer", StringSerializer.class.getName());
        cfg.put("value.serializer", StringSerializer.class.getName());
        cfg.put("acks", "all");
        cfg.put("retries", "3");
        cfg.put("max.in.flight.requests.per.connection", "1");
        // Idempotent producer: enable ONLY when topic storage/engine supports it;
        // verify Local Storage and Kafka client version first.
        // cfg.put("enable.idempotence", "true");

        String topic = "orders-events-lab";
        try (KafkaProducer<String, String> producer =
                 new KafkaProducer<>(cfg)) {
            for (int v = 1; v <= 3; v++) {
                String eventId = "order-1001-v" + v;
                String payload = "{\"eventId\":\"" + eventId
                    + "\",\"aggregateVersion\":" + v + "}";
                ProducerRecord<String, String> rec =
                    new ProducerRecord<>(topic, "order-1001", payload);
                RecordMetadata result = producer
                    .send(rec).get(10, TimeUnit.SECONDS);
                System.out.println(eventId + " p=" + result.partition()
                    + " offset=" + result.offset());
            }
        }
    }
}
~~~

**This prioritizes ordering clarity**, not benchmark throughput. Setting `max.in.flight=1` and synchronous `.send().get()` prevents in-flight retry inversion at the expense of latency. Modern Kafka clients paired with idempotent producers preserve ordering with higher pipelining **when the underlying storage engine supports it**; never paste generic Apache Kafka settings onto Cloud Storage blindly.

Monitor **ACK latency, retries, and `RecordMetadata` partition/offset** alongside entity version; a retried publish can still duplicate if an ACK dropped, so consumer idempotency stays essential.

### 8.4. Consumer: Commit Offsets Strictly After Side Effects

~~~text
poll records assigned partition 3:
  offset 41: order-1001 version=1
  offset 42: order-1001 version=2
  offset 43: order-1002 version=1

Safe consumer:
  process 41 → commit business state → mark/commit Kafka offset
  process 42 → commit business state → mark/commit Kafka offset
  process 43 → commit business state → mark/commit Kafka offset

Unsafe consumer:
  start worker threads 41,42,43 in parallel
  commit offset 44 immediately
  thread 42 commits while thread 41 is still running
~~~

Committed Kafka offsets mark **the next offset to read**, not the last business version committed. **Auto-commit** or premature commits prior to DB completion risk silent event loss on crash; committing offsets after DB transactions risks replays when offset commits fail. Hence **idempotent RDS transactions** remain mandatory for critical side effects.

### 8.5. Rebalances and Parallelism

- Having more consumer Pods than topic partitions leaves **excess Pods idle without partitions**.
- Scaling triggers rebalances that reassign **partition ownership**; apps must drain/cancel in-flight tasks cleanly and commit safe offsets.
- One consumer owning multiple partitions may process **distinct partitions concurrently**, while handling and committing records *within each partition* sequentially.
- Spring Kafka container concurrency increases partition-assigned consumers; if listeners offload into `CompletableFuture`s without per-key/partition affinity, **application code voids ordering**.
- A hot partition remains a single-lane bottleneck regardless of replica count.

### 8.6. Adding Partitions Shifts Key Routing

Per [Kafka why partitions cannot be reduced](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/why-cannot-i-reduce-partitions-for-a-topic) (2026-07), increasing partition count alters hash-based routing for keyed records. When `order-1001` moves from Partition 2 to Partition 7 mid-stream, consumers reading both partitions **lose a unified sequential log** during transition.

**Mitigation:** pre-size partitions for peak needs upfront, or migrate via **a new topic + drain/cutover/version fence** while isolating stable shard routing. Never resize partitions live on ordered payment/order topics without a cutover plan.

### 8.7. Kafka Log Compaction Does Not Retain Every Historical Transition

Topics configured with **`cleanup.policy=compact`** retain roughly the latest record per key subject to retention rules—suited for rebuilding current state, not full audit logs of every intermediate transition. If compliance needs complete history, use **`delete` retention sized appropriately, OSS archives, or an immutable event store**. Compaction never deduplicates business transactions.

## 9. Simple Message Queue (SMQ, Formerly MNS): FIFO via `MessageGroupId`

**Simple Message Queue Ordered Message** docs (2026-09-21) describe **FIFO Queues and FIFO Topics**, separate from **Standard Queues/Topics**. In FIFO mode, messages sharing a **`MessageGroupId`** process sequentially while distinct groups run concurrently.

### 9.1. FIFO Queue Flow

1. Verify supported regions. As of 09/2026, documentation lists **China (Hangzhou), China (Shanghai), and China (Shenzhen)**; deployments in **Singapore** must **verify in the Console or request enablement** rather than assuming availability.
2. Create a queue with **`Queue Type = FIFO Queue`**.
3. Producer calls `SendMessage` with `MessageGroupId` set to a stable key such as `order-1001`.
4. Consumer calls `ReceiveMessage`, executes logic, and commits the DB transaction.
5. Only after success does the consumer call `DeleteMessage` with the receipt handle, unlocking the next message in that group.
6. Failure to delete before **Visibility Timeout** makes the message visible again; consumers must remain idempotent.

~~~mermaid
sequenceDiagram
  participant P as Producer
  participant Q as SMQ FIFO Queue
  participant C as Consumer
  participant DB as RDS
  P->>Q: Send E1 group=order-1001
  P->>Q: Send E2 group=order-1001
  P->>Q: Send F1 group=order-1002
  Q->>C: Receive E1
  C->>DB: Apply E1 + dedup
  DB-->>C: Commit
  C->>Q: Delete E1 receipt
  Q->>C: E2 now eligible
  Note over Q,C: F1 can be handled independently
~~~

### 9.2. Specific Constraints

| Property | FIFO | Standard |
|---|---|---|
| Queue/Topic type | Explicitly declared FIFO | Normal |
| `MessageGroupId` | **Mandatory** | Does not enforce FIFO |
| Within a group | Only head un-deleted message is delivered | Can arrive out of order |
| Cross-group parallelism | Yes | Yes |
| Visibility timeout | `E1` retries; group stalls while `E1` inflight | Each message independent |
| DLQ | FIFO queues/topics require FIFO DLQs per docs | Normal links only to Normal DLQs |
| FIFO topic subscriptions | FIFO Topic → FIFO Queue | Normal Topic → Normal Queue |
| Region | Restricted per docs; must confirm | Broad availability |

**FIFO never equals exactly-once.** If the DB commits and the consumer crashes before `DeleteMessage`, `E1` redelivers; handlers must recognize prior completion. Separate older MNS guidance on **best-effort standard queue ordering** from newer **FIFO queue/topic** specs by checking resource type explicitly.

### 9.3. Visibility Timeout and Long Processing

If handler p99 latency is 20 s while `VisibilityTimeout` is 5 s, `E1` can redeliver concurrently while attempt 1 still runs. Size the timeout or extend visibility via supported APIs, keep DB transactions short, and enforce idempotency/fencing. Never lock groups for absurdly long timeouts, which stalls recovery when a worker crashes; measure **recovery latency**.

## 10. ApsaraMQ for RabbitMQ: Single Active Consumer

**RabbitMQ** follows AMQP queue/consumer semantics. Per March 2026 ApsaraMQ for RabbitMQ docs, ordered consumption relies on **Single Active Consumer** paired with **merge sorting** messages across distributed storage partitions.

### 10.1. Configuration Requirements

- Supported editions: **Enterprise, Platinum, or Serverless** per 2026 docs.
- On **queue declaration**, pass **`x-single-active-consumer = true`**.
- Only **one active consumer** processes the queue at any time; backup consumers stay standby for failover.
- To preserve **business commit order**, use **manual ACKs** with serial execution; **`prefetch=1`** provides a safe lab baseline when strict serial processing is needed.
- Route related events via consistent exchanges/routing keys into that queue; concurrent producers still require source versioning for causal order.

~~~java
// Illustrative AMQP declaration in RabbitMQ Java client.
// Run ONLY on supported editions in a lab account.
java.util.Map<String, Object> args = new java.util.HashMap<>();
args.put("x-single-active-consumer", true);

channel.queueDeclare(
    "orders-ordered-lab", true, false, false, args);
channel.basicQos(1); // Cap outstanding unacked messages.

// Business handler must COMMIT before calling basicAck.
// On failure: choose basicNack / requeue / DLX per policy.
~~~

**Never modify `x-single-active-consumer` via conflicting declarations on an existing queue.** Plan versioned queue migrations, verify downtime windows, and confirm queue type/edition support in the Console. [RabbitMQ Ordered Consumption](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/ordered-consumption).

### 10.2. Failover, `nack`, and Duplicates

When an active consumer disconnects, cached or unacknowledged messages may **requeue and redeliver**, meaning effects can still execute more than once. `basicNack(requeue=true)` or multiple consumers can alter effective order; test queue behavior, prefetch, and retries under failures in ordered mode. For **high-throughput per-order isolation**, one single-active queue becomes a bottleneck—shard queues intentionally or use RocketMQ/SMQ per-group FIFO instead.

### 10.3. Ordering and AMQP Exchanges

**Direct/topic/fanout** exchanges route messages to queues without promising **cross-queue total order**. Fanning an order event to separate inventory and email queues never synchronizes when those consumers commit; introduce Sagas or dependency events if emails must wait on inventory completion.

## 11. EventBridge: Event Routing Differs from a FIFO Broker

**Alibaba Cloud EventBridge** provides **Event Bus**, **Event Stream**, and **Event House**:

- **Event Bus:** filters, transforms, and fans out events to **multiple targets** with independent retry schedules and latencies.
- **Event Stream:** **1:1 high-throughput** pipeline documented for **ordered high-volume streams** (logs, CDC, monitoring), though end-to-end ordering still depends on source connectors, partitions, transforms, and sink semantics.
- **Event House:** stores and queries historical events; not a serial orchestrator for downstream service side effects.

**Never claim CloudEvents timestamps or EventBridge rules guarantee global FIFO.** Routing an event via Event Bus simultaneously to Function Compute, RocketMQ, and a webhook lets per-target retries commit downstream side effects out of lockstep. [EventBridge product overview](https://www.alibabacloud.com/help/en/eventbridge/product-overview/what-is-eventbridge).

### 11.1. Routing and Ordering Boundaries

~~~mermaid
flowchart TB
  ORD["Order service / outbox"] --> BUS["EventBridge Event Bus"]
  BUS --> FC["Function Compute: notification"]
  BUS --> MQ["RocketMQ FIFO: order projection"]
  BUS --> WEB["Webhook: partner"]
  MQ --> PRJ["RDS projection per orderId"]
  FC --> EMAIL["Email"]
  WEB --> ERP["External ERP"]
  LIMIT["No cross-target global order"] -.-> BUS
~~~

Even when `ORDER_CREATED` and `ORDER_CANCELLED` pass through the same Event Bus rule toward one Function Compute target, strict sequential delivery cannot simply be assumed. Enforce **version guards** on targets or route through a FIFO broker with stable keys when business logic demands serialization; always verify transform and retry behavior per target.

### 11.2. EventBridge to RocketMQ FIFO

Verify whether the **target connector** forwards **`MessageGroup`** from the event payload onto the RocketMQ message. Dropping that field—or hard-coding a constant like `"all"`—either breaks ordering scope or introduces a bottleneck. Never claim an EventBridge → RocketMQ architecture is FIFO without proving connector mapping.

Verification checklist:

1. Source events include **`aggregateId` + `version`**.
2. EventBridge routing/transforms **preserve those fields**.
3. Target connector/API sets **`MessageGroup=aggregateId`** where supported.
4. Consumer groups use ordered delivery plus DB version guards.
5. Retries and fan-out preserve metadata without side paths bypassing ordering.

When connectors lack group mapping, route through a least-privilege **Function Compute adapter** publishing FIFO messages—or publish directly from the outbox relay, enforcing per-key sequencing/dedupe across concurrent invocations.

## 12. Transactional Outbox: Preserving Order from DB Commit to Publish

A classic microservices bug:

~~~text
BEGIN
  UPDATE orders SET status='PAID' WHERE id=1001;
COMMIT;

publish RocketMQ(OrderPaid)  <-- network failure

Result:
  Database committed PAID
  Message absent from queue
  Inventory / shipping unaware payment completed
~~~

Publishing before DB commit creates the inverse bug: consumers receive events for rolled-back transactions. **Transactional outbox** fixes both by writing business state and event intent inside **one RDS transaction**.

### 12.1. Illustrative Outbox Schema

~~~sql
-- MySQL lab only; never apply to production tables without a migration plan.
CREATE TABLE orders_demo (
    order_id VARCHAR(64) PRIMARY KEY,
    state VARCHAR(32) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE order_outbox_demo (
    event_id VARCHAR(128) PRIMARY KEY,
    order_id VARCHAR(64) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(64) NOT NULL,
    payload_json JSON NOT NULL,
    created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    published_at TIMESTAMP(6) NULL,
    UNIQUE KEY uq_order_version (order_id, aggregate_version),
    KEY idx_pending (published_at, order_id, aggregate_version)
);
~~~

**`UNIQUE(order_id, aggregate_version)`** blocks two conflicting transitions claiming the same order version in the outbox. Real systems add schema evolution, retry metadata, retention, dead-letter policies, and monotonic version guarantees.

### 12.2. Atomic State Update + Event

~~~sql
-- MySQL transaction pseudocode: bind values via PreparedStatement.
START TRANSACTION;

-- Lock aggregate before allocating next version to serialize writes per order.
SELECT state, version
FROM orders_demo
WHERE order_id = 'order-1001'
FOR UPDATE;

-- Application validates legal transition and computes next_version = version + 1.
UPDATE orders_demo
SET state = 'PAID', version = version + 1
WHERE order_id = 'order-1001';

INSERT INTO order_outbox_demo (
  event_id, order_id, aggregate_version, event_type, payload_json
) VALUES (
  'evt-order-1001-v2', 'order-1001', 2,
  'PAYMENT_CONFIRMED',
  '{"orderId":"order-1001","version":2,"status":"PAID"}'
);

COMMIT;
~~~

Hard-coded `version=2` holds only when the prior locked version was `1`; always derive `next_version` dynamically from the locked row (or conditional optimistic updates) and bind that identical value into the event payload. Multi-aggregate transactions require explicit **sequence boundary** design.

### 12.3. Outbox Relays Can Still Publish Out of Order

An outbox alone does not enforce serial publishing if competing workers scan the table concurrently:

~~~text
Outbox rows:
  order-1001 v2, created_at=10:00:00.001
  order-1001 v3, created_at=10:00:00.005

Worker A claims v2, stalls for 2 seconds
Worker B claims v3, publishes immediately
Broker receives v3 before v2
~~~

Mitigations:

- Pin **one relay worker / ordering lane per key** using deterministic sharding on `orderId`.
- Publish **`version + 1` only after `version` receives a broker ACK**, persisting safe checkpoints/leases/fencing.
- If using `SELECT ... FOR UPDATE SKIP LOCKED`, never let Worker B skip `v2` and publish `v3` while claiming per-order FIFO—add a per-key fence.
- With **CDC** following binlog commit sequence, verify Debezium/DTS/Kafka Connect partition/sink settings so parallel publishers do not scramble downstream order.
- Always retain **consumer version guards** as the final safety line even behind a carefully designed relay.

### 12.4. Producer Retries Must Never Alter Event Identity

If the broker persisted an event whose ACK dropped, retrying must:

1. Keep the exact original **`eventId`**, **`aggregateVersion`**, and group key.
2. Never rebrand a retry of `v2` as "`PaymentConfirmed v3`".
3. Log separate delivery attempt IDs without altering the **business `eventId`**.
4. Stamp `published_at` only after broker confirmation; crashes before stamping trigger duplicates that consumers must deduplicate.
5. Alert on outbox pending age and retry counts whenever a key stalls.

**Outbox + broker receipts never create a distributed ACID transaction** across RDS and RocketMQ—so consumer idempotency remains non-negotiable.

## 13. Idempotent Consumers and RDS Version Guards

Even on FIFO topics, crashing between DB commit and broker ACK triggers redelivery. Defend inside **one RDS transaction** checking **`eventId`**, **`aggregateVersion`**, and state transitions together.

### 13.1. Order State Machine

~~~mermaid
stateDiagram-v2
  [*] --> CREATED
  CREATED --> PAID: payment confirmed
  CREATED --> CANCELLED: cancel before payment
  PAID --> SHIPPED: handoff courier
  PAID --> REFUNDED: refund/void by policy
  SHIPPED --> DELIVERED: proof of delivery
  SHIPPED --> RETURNED: return workflow
  DELIVERED --> RETURNED: after-sale return
~~~

Never permit arbitrary jumps like `CANCELLED → SHIPPED` unless explicitly defined by business policy. **Delivery order never replaces business state validation.**

### 13.2. Projection + Event Deduplication Tables

~~~sql
-- MySQL LAB; dedicated read model leaving canonical orders table untouched.
CREATE TABLE order_projection_demo (
  order_id VARCHAR(64) PRIMARY KEY,
  last_version BIGINT NOT NULL,
  state VARCHAR(32) NOT NULL
);

CREATE TABLE consumed_events_demo (
  consumer_name VARCHAR(64) NOT NULL,
  event_id VARCHAR(128) NOT NULL,
  order_id VARCHAR(64) NOT NULL,
  aggregate_version BIGINT NOT NULL,
  processed_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (consumer_name, event_id),
  UNIQUE KEY uq_consumer_order_version
    (consumer_name, order_id, aggregate_version)
);
~~~

**Two constraints guard two invariants:** one event cannot run twice, and two distinct events cannot claim the same order version. If the same version arrives with conflicting payload contents, **quarantine the conflict** instead of dropping it silently.

### 13.3. Handler Pseudocode

~~~text
handle(event):
  require(event.aggregateId == routingKey)
  require(validSchema(event) and authorizedSource(event))

  BEGIN TRANSACTION
    ensure projection row exists with last_version=0, state=INITIAL
    SELECT projection FOR UPDATE by aggregateId

    if (consumerName, eventId) already exists:
        COMMIT
        ACK  // redelivery exact event, no second effect
        return

    if event.version <= projection.last_version:
        if same version/event identity was already applied:
            COMMIT; ACK; return
        else:
            ROLLBACK; quarantine(conflicting_duplicate); return FAILURE

    if event.version > projection.last_version + 1:
        ROLLBACK
        report GAP expected=last_version+1 got=event.version
        RETRY/WAIT   // do not ACK and silently skip predecessor

    checkBusinessTransition(projection.state, event.type)
    UPDATE projection state and last_version = event.version
    INSERT consumed_events(consumerName, eventId, ...)
  COMMIT

  ACK  // only after successful durable DB commit
~~~

`ensure projection row exists` must run atomically (e.g., insert-if-absent via unique PK) ahead of `SELECT ... FOR UPDATE` to eliminate creation races between concurrent workers. Production code must account for engine isolation/locking, deadlock retries, and **outbound outboxes** for follow-up emails or partner APIs.

### 13.4. Conditional Update Guard Instead of Blindly Trusting Order

~~~sql
-- Single optimistic update statement for an existing projection row:
UPDATE order_projection_demo
SET state = 'PAID', last_version = 2
WHERE order_id = 'order-1001'
  AND last_version = 1
  AND state = 'CREATED';

-- Application checks affected_rows = 1 before ACKing.
-- If 0: re-read state/version to distinguish duplicate, gap, or illegal transition.
~~~

A single conditional `UPDATE` acts as defense in depth even behind ordered brokers. **Never skip checking `affected_rows`** and ACK anyway simply because "the broker guarantees FIFO."

### 13.5. Handling Version Gaps That Retries Cannot Heal

Suppose the consumer receives **`v3`** while the projection sits at **`v1`**, because **`v2`** failed retries and landed in the DLQ. Retrying `v3` forever jams the group, while ACKing `v3` skips `v2` and corrupts state. Resolution:

1. Block applying `v3` for that entity and raise a **gap incident**.
2. Locate `v2` in the outbox, broker trace, DLQ, or OSS archive.
3. Fix why `v2` failed and **replay `v2` under control** along the ordered path.
4. Once `projection=2`, process `v3` and reconcile state.
5. Only skip intentionally with business approval by emitting a **compensating/override event version**.

## 14. ACKs, Offsets, Visibility, and Crashes Across Brokers

| Broker / consumer | Completion signal | On crash after DB commit, before ACK | Avoid |
|---|---|---|---|
| RocketMQ 5.x `PushConsumer` | Listener returns **`ConsumeResult.SUCCESS`** | Redelivery/retry can occur | Returning `SUCCESS` before async futures commit |
| RocketMQ 5.x `SimpleConsumer` | **`consumer.ack(messageView)`** | Redelivers once invisible timeout lapses | Pulling next message for same group before ACKing |
| Kafka | Commit **offset** after record completes | Older offset replays record; needs idempotency | Auto-commit ahead of side effects or async workers |
| SMQ FIFO | **`DeleteMessage`** via receipt handle | Message turns visible again; stalls group until deleted | Deleting ahead of DB commit |
| RabbitMQ | **`basicAck`** after DB commit | Unacked message requeues | `autoAck=true` on critical transactions |
| EventBridge → Function Compute | Target invocation outcome | Event redelivers per retry policy | Assuming every invocation executes once |

### 14.1. Right vs. Wrong ACK Timing and Ordering

~~~text
Case A — Good:
  DB transaction commit for E1
  Broker ACK E1
  Handler E2 starts

Case B — Duplicate but safe:
  DB commit E1
  Crash before ACK
  E1 redelivery → consumed_events says already done
  ACK E1, then process E2

Case C — Data loss risk:
  ACK E1
  DB transaction rollback
  Broker advances to E2, E1 effect missing

Case D — Wrong business order:
  Dispatch E1/E2 to two threads
  DB commit E2 first
  ACK or offset progresses beyond E1
~~~

**At-least-once delivery is why durable idempotency is mandatory**, not a broker defect. When combining RDS writes with external payment calls, add **payment idempotency keys, outboxes/Sagas, and reconciliation**, since local DB transactions cannot cover remote HTTP APIs.

### 14.2. Never ACK an Entire Batch When One Item Fails

With Kafka, SMQ, or RocketMQ `SimpleConsumer` batches, if `E1` succeeds, `E2` fails, and `E3` runs concurrently, never ACK the entire batch blindly. Restrict committed offsets or deletes strictly to **completed records preserving ordering scope**. Neither lump unrelated `MessageGroup`s into a single lock nor split one group across uncoordinated workers lacking version fences.

## 15. Retries, DLQs, and Head-of-Line Blocking in Ordered Pipelines

In FIFO systems, a single bad message impacts both **correctness and availability**. **Head-of-line blocking (HOL)** stalls every subsequent message in that ordering scope behind one stuck message.

~~~mermaid
flowchart TD
  E1["order-1001 v1 — success"] --> E2["order-1001 v2 — DB timeout"]
  E2 --> RETRY{"Retry budget left?"}
  RETRY -->|Yes| WAIT["Backoff wait, retry v2"]
  WAIT --> E2
  RETRY -->|Exhausted| DLQ["DLQ or discard per policy"]
  DLQ --> GAP["Group unblocked; v3 arrives missing v2"]
  E1 --> OTHER["order-1002 v1/v2 proceed independently"]
~~~

### 15.1. Trade-Offs That Cannot Be Optimized Simultaneously

| Policy | Benefit | Trade-off |
|---|---|---|
| **Block group until `E2` succeeds** | Never runs `v3` ahead of missing `v2` | High HOL latency; group can stall long-term |
| **Bounded retries then DLQ/skip `E2`** | Unblocks group eventually | `v3` arrives with missing business predecessor |
| **ACK/skip "non-essential" events** | Reduces load | Needs strict invariant proof that skipping is harmless |
| **Quarantine entity, advance others** | Isolates fault while safeguarding state | Demands quarantine storage, replay pipeline, and alerts |

**Critical point:** moving a failing message to DLQ maintains the broker's **configured retry rules**, yet introduces a **version gap in business state**. Never blindly ACK `v3` simply to drive lag dashboards down to zero.

### 15.2. RocketMQ 5.x DLQ Retention

Per [Dead-letter messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages) (2026-06):

- Exceeding maximum retries turns a message into a **dead-letter**.
- **By default, dead-letter messages are NOT retained and may be discarded** unless retention is turned on.
- Enable **Retain Dead-letter Messages** and set a proper **DLQ topic** on the consumer group before production.
- DLQ entries get a **new broker Message ID**; use **business `eventId`/`version`** to correlate logical records.
- Never point a DLQ back at the **source topic** (prevents infinite loops), and never replay un-remediated DLQ messages directly into production.
- Alert on DLQ ingress, verify retention, and restrict access for incident operators.

An ordered group may **skip a message past max retries** to unblock downstream deliveries—acceptable for independent notifications, yet **unacceptable for ledger or state-machine steps** lacking compensation/recovery workflows.

### 15.3. How Kafka Retry Topics Break Ordering

~~~text
Source partition P0:
  offset 100: order-1001 v1
  offset 101: order-1001 v2 [fails]
  offset 102: order-1001 v3

Anti-pattern:
  send v2 to retry-topic with delay
  commit offset 102 on P0
  consume v3 and update state
  retry-topic later delivers v2

Result: Business effects v3 before v2.
~~~

**Three patterns:**

1. **Pause/block the partition** for strict ordering; retry `v2` in place before resuming. Trade-off: co-located keys on that partition pause too.
2. **Keep pipeline flowing behind per-entity version guards/quarantine**; hold `v3` from committing until `v2` resolves. Trade-off: requires quarantine buffers and gap repair.
3. **Route keys into ordered lanes** with isolated serialization and fencing, without arbitrarily splitting one key across lanes.

A Kafka **DLQ is an application/connector error pattern**; Kafka never preserves cross-topic ordering between **source topics** and **retry/DLQ topics**. Pick strategies based on business SLOs and blast radius.

### 15.4. RabbitMQ and SMQ Retries

- **SMQ FIFO:** an inflight `E1` blocks subsequent messages in that `MessageGroupId`; expiring **Visibility Timeout** makes `E1` redeliverable; call `DeleteMessage` only after DB commit.
- **RabbitMQ:** `basicNack` or consumer timeouts cause requeuing and redelivery that alter effective ordering, particularly with multiple consumers or high prefetch; strict queue ordering requires **Single Active Consumer + low prefetch + manual ACK** tested under failover.
- **EventBridge:** target retries belong to routing delivery, **independent** of downstream FIFO broker retries; trace clearly which hop blocks vs. fans out.

### 15.5. Error Classification Table

| Error | Retry? | Policy |
|---|---|---|
| Transient DB connection timeout | Yes, bounded | Exponential backoff + jitter; watch DB health/SLOs |
| Quota / throttling (429) | Yes, bounded | Honor retry-after headers and backpressure |
| Unparseable payload schema | Never infinitely | Quarantine/DLQ and patch producer/schema |
| Entity version gap | Wait for predecessor / replay | Raise gap incident; never ACK as applied |
| Unauthorized topic / DB access | Never rapidly loop | Pause and fix RAM/ACL/secrets via approval |
| Illegal business state transition | Never skip blindly for money | Audit, compensate, or manual review |
| Duplicate already-processed event | Skip side effects | ACK safely after durable dedupe check |
| Ambiguous external payment API | Never retry without idempotency | Query payment status / idempotency token |

## 16. Parallelism Limits: Throughput, Hot Groups, and Latency

FIFO inherently limits **parallelism inside a single ordering scope**. With `N` evenly distributed keys, groups process concurrently; with one hot key, throughput caps at **one event's round-trip service time**.

### 16.1. Capacity Math Example

Suppose each event needs **80 ms** for DB transaction + ACK:

~~~text
Approximate single-group serial ceiling:
  1 / 0.08 s ≈ 12.5 messages/second

If 1 order runs 4 sequential transitions:
  theoretical serial time ≈ 4 × 80 ms = 320 ms
  excluding queuing, retries, and network jitter.

With 500 independent active groups:
  theoretical aggregate ceiling ~500 × 12.5 = 6,250 messages/s
  practically bounded by broker queues, DB pools, CPU,
  RTT, skewed hot keys, MQ/TPS quotas, and rate limits.
~~~

**Never use back-of-the-envelope arithmetic as a product SLA guarantee.** It shows why scoping keys at the right entity level matters: putting the whole platform on one global group at 80 ms/event still runs at ~12.5 msg/s even with 100 Pods.

### 16.2. Hot Groups and Hot Partitions

A platform with **99,000 quiet orders** and one massive tenant/order emitting millions of updates triggers hot shards. Track:

- Group cardinality and per-group message/byte distributions.
- Top-N hot groups, p95/p99 handler latency, and retry counts.
- Kafka per-partition lag and app-level RocketMQ per-group indicators.
- Active concurrent group count, queue/partition counts, and consumer headroom.
- DB lock waits, IOPS, pool saturation, and downstream API throttling.

**Splitting one hot `orderId` across multiple groups breaks per-entity ordering.** Only subdivide when business invariants genuinely allow **independent sub-entities** or explicit version reconciliation.

### 16.3. Scaling Trade-Off Matrix

| Scaling lever | Effect | Condition |
|---|---|---|
| Add consumer replicas | Processes more groups/partitions concurrently | Capped by queue/partition and active-key count |
| Increase partitions/queues | Adds parallel capacity, yet shifts key hashing | Requires cutover and replay planning |
| Use finer-grained keys | Cuts HOL blocking across independent entities | Must preserve true invariants |
| Local batching / DB tuning | Shortens per-event latency | Never ACK pre-commit or mis-batch groups |
| Optimize ordered handler | Cuts SQL lock waits, IO, and RTT | Profile and benchmark |
| Drop FIFO where unnecessary | Boosts throughput and cuts cost | Confirm business truly needs no ordering |

### 16.4. When Is a Global Sequencer Needed?

Certain workloads—such as single-instrument matching engines or authoritative double-entry ledgers—genuinely require **global total order**. Implement a **single-writer log/sequencer** with durable fencing, leader election, and post-failover sequence recovery. Never equate "a RocketMQ topic with 10 queues = global FIFO" or "all producers share timestamps = total order." Financial correctness ultimately rests on a **transactional ledger or consensus log**, with MQ acting solely as transport.

## 17. Ordering Across Topics, Services, Regions, and Fan-Out

### 17.1. Two Topics Share No Common Offset Axis

~~~text
orders-events:
  order-1001 v1 CREATED
  order-1001 v3 SHIPPED

payments-events:
  order-1001 v2 PAYMENT_CONFIRMED

Consumers read two topics across separate groups/processes.
No global broker offset forces v2 ahead of v3.
~~~

When an invariant spans a **shared state machine**, either publish all transitions onto **one ordered aggregate stream**, or hold **per-aggregate version/dependency gates** in consumers until predecessors arrive. Matching record keys across separate topics never synchronizes consumption order automatically.

### 17.2. Fan-Out and Sagas

~~~mermaid
flowchart TB
  ORDER["OrderCreated v1"] --> BR["EventBridge / Event Bus"]
  BR --> INVENT["Inventory service"]
  BR --> PAYMENT["Payment service"]
  BR --> NOTI["Notification service"]
  INVENT --> RES["InventoryReserved event"]
  PAYMENT --> PAID["PaymentConfirmed event"]
  RES --> ORCH["Saga orchestrator / aggregate state machine"]
  PAID --> ORCH
  ORCH --> SHIP["Issue ShippingRequested after guards"]
~~~

**Never emit `ShippingRequested` simply because `PaymentConfirmed`'s timestamp preceded `InventoryReserved`.** The Saga orchestrator or DB aggregate must verify all prerequisites atomically before advancing state.

### 17.3. Cross-Region DR and Replication

- Cross-region failover can switch **producer leaders**, trigger duplicates/replays, or split order emitters; add fencing so **two active writers cannot issue colliding versions**.
- Dual active-active writes for the same `orderId` across regions do not yield total order without a shared consensus sequencer.
- Kafka partition offsets and `MessageGroup` ordering scopes **do not form a single unified offset across two clusters**.
- On failover, find the **last durable `aggregateVersion`**, replay missing events, and run business reconciliation.
- Active-passive DR runbooks must fence stale writers before safely shifting consumer groups and offsets.

### 17.4. Event-Time Windows Are Not Causal Order

Flink and Spark Structured Streaming provide **event-time windows and watermarks** to absorb late-arriving data, yet windowing aggregates by timestamp **never enforces sequential order transitions for an order state machine**. State machines require keyed state and version guards; minute-level view counts can use event-time windows and allowed lateness without strict FIFO brokers.

## 18. Observing Ordering: Metrics, Tracing, and Alerts

### 18.1. Minimal Telemetry Set

| Target | Metric | What to watch |
|---|---|---|
| **Consumer backlog** | RocketMQ `ready`/`inflight`/lag; Kafka partition lag | Is work queuing up? |
| **Latency** | Broker receive-to-ACK; event-to-business-commit | p95/p99 and queuing delay |
| **Group HOL** | Oldest unacked age per group (app metric if needed) | Is a single group stalled long-term? |
| **Ordering violation** | `out_of_order_applied_total` | **Must stay 0**; page immediately |
| **Version gap** | `event_version_gap_total`, `oldest_gap_age` | Missing predecessor versions? |
| **Duplicates** | `duplicate_event_total` | Spiking retries or redeliveries? |
| **Failures/retries** | `retry_attempts`, `handler_failure_total` | DB/SDK faults vs. bad schemas |
| **DLQ/discards** | `dlq_events_total`, `discarded_events_total` | Are business events dropping off the main path? |
| **Hot groups** | Top-group message rate, p99 service duration | Is one key dominating load? |
| **Consumer health** | Rebalance counts, ownership churn, OOMs, restarts | Rebalance storms or replay loops? |
| **Cost** | MQ requests/ordered messages, retries, storage | Are FIFO/scaling choices efficient? |

### 18.2. Published Alibaba Cloud Metrics

**RocketMQ 5.x** exposes dashboard metrics including **consumer lag, ready/inflight messages, consumer lag latency**, and `rocketmq_send_to_dlq_messages` depending on features/editions, plus traces capturing **Ordered delivery, `MessageGroup`, delivery/response times, and retry results** (`consumer lag = ready + inflight`). [RocketMQ dashboards](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/dashboards).

**ApsaraMQ for Kafka** calculates per-partition `latest offset - consumer offset` summed into accumulated messages. Aggregate topic lag hides **single-partition hotspots**. [Kafka message accumulation](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/message-stacking).

**RabbitMQ** tracks Ready/Unack, connections, ACK latency, DLQs, and active consumer status; **SMQ FIFO** tracks visible/inflight counts, visibility timeouts, receive/delete failures, and group retries, with metric names varying by edition. **Never fabricate metric names assuming they exist built-in in CloudMonitor**: business metrics like `event_version_gap_total` must be **instrumented inside your app**.

### 18.3. Structured Log Envelope for Tracing

~~~json
{
  "service": "orders-projection",
  "topic": "orders-events-fifo-lab",
  "consumerGroup": "orders-projection-ordered-lab",
  "aggregateId": "order-1001",
  "eventId": "evt-order-1001-v3",
  "aggregateVersion": 3,
  "lastAppliedVersionBefore": 2,
  "deliveryAttempt": 2,
  "result": "APPLIED",
  "dbCommitMs": 21,
  "ackAfterCommit": true,
  "traceId": "trace-demo-003"
}
~~~

Never log PII payloads, access tokens, or payment card fields for debugging convenience. Record sanitized **business IDs**, mask/hash where needed, and apply strict log retention and access controls. Even when using RocketMQ broker message IDs in traces, keep application `eventId`s to spot redeliveries/republishes.

### 18.4. Sample Alert Policy

~~~yaml
# Internal requirements spec, NOT an OpenAPI payload.
pipeline: orders-projection
ordering_scope: aggregateId
slo:
  out_of_order_business_commits: 0
  max_version_gap_age_seconds: 120
  max_p99_event_to_commit_ms: 5000
alerts:
  - event_version_gap_total_increasing
  - out_of_order_applied_total_positive
  - dlq_events_total_positive
  - consumer_lag_latency_above_slo
  - consumer_rebalances_spiking
  - hot_group_processing_age_above_slo
owner: order-platform
~~~

These thresholds are **illustrative**, not broker SLAs. A quiet group with a buggy no-op handler can display lag 0 while earlier events were discarded—always pair lag alerts with **source outbox counts, `lastAppliedVersion`, DLQs, and reconciliation**.

## 19. Security and Operations on ECS, ACK, and Function Compute

**Ordering does not replace security.** An attacker with publish access using the same group key can inject forged `ORDER_PAID` events or replay stale records right down a strictly ordered FIFO stream. Enforce **authentication, authorization, schema checks, and transition validation**.

### 19.1. Management Permissions vs. Data-Plane Access

| Service | Cloud management | Producer/consumer permissions | Avoid confusing |
|---|---|---|---|
| RocketMQ 5.x | RAM/operator creates topics, groups, instances | Instance auth/ACL mode per endpoint/edition + topic/group grants | `RAM FullAccess` does not create DB users or idempotency |
| ApsaraMQ for Kafka | RAM control plane, vSwitches/SGs | Kafka SASL/SSL auth (per edition/config) + topic/group ACLs | Record keys are not user credentials |
| SMQ FIFO | RAM/STS policies for Queue/Topic APIs | Scoped `SendMessage`/`ReceiveMessage`/`DeleteMessage` roles | `MessageGroupId` is not a security boundary |
| RabbitMQ | RAM instance management | AMQP user/vhost/permissions and TLS | Single Active Consumer does not authenticate publishers |
| EventBridge | RAM / event-bus policies | Source permissions and target execution roles | Event Bus filters do not sanitize sensitive payload fields |
| Function Compute | RAM function/execution role | Scoped MQ topic/queue and secret-store access | Never embed root AccessKeys in function env |

**Exact policy/API permission names** vary across services and editions. Never solve connection errors by granting `AdministratorAccess`; isolate **VPC/SG, endpoint, TLS, AuthN, AuthZ, and message type** systematically.

### 19.2. Network Architecture

~~~mermaid
flowchart TB
  CLIENT["Client HTTPS"] --> ALB["ALB / API Gateway"]
  ALB --> APP["Spring Boot orders-api"]
  subgraph VPC["Application VPC"]
    APP --> RDS["RDS canonical + Outbox"]
    APP --> MQ["RocketMQ 5.x VPC endpoint / Kafka private endpoint"]
    MQ --> ACK["ACK Consumers"]
    MQ --> FC["FC trigger/adapter if supported"]
    ACK --> PROJ["RDS projection"]
  end
  APP --> SEC["Secrets Manager / KMS via approved role"]
  MQ --> AUDIT["CloudMonitor / message trace / application metrics"]
~~~

Guidelines:

1. Prefer **VPC/private endpoints** with SGs/whitelists opened strictly to authorized producer/consumer CIDRs and ports.
2. Never enable **public endpoints or `0.0.0.0/0` whitelists** to bypass timeouts.
3. Enforce **TLS** where supported by service/edition, keeping certificate verification active.
4. Separate producer and consumer credentials: producers only publish allowed topics; consumers only subscribe to authorized groups/topics.
5. Create a **dedicated consumer group per logical subscriber/projection** needing independent progress; never let inventory and notifications share one group if both need all events.
6. Give consumer RDS accounts **least privilege** for state updates rather than DBA rights.
7. Restrict **DLQ access** because dead letters may retain sensitive data; limit replay rights to audited incident operators.

### 19.3. How Security Intersects Ordering

- If a compromised **source emits forged `aggregateVersion`s**, FIFO brokers happily deliver forged events in order—validate publisher identity, schemas, transitions, and authoritative sequence sources.
- Reading a **multi-tenant topic** without enforcing tenant authorization risks cross-tenant leaks regardless of `GroupId`.
- Mutable DLQs without change control allow tampered replays to corrupt projections; enforce approvals and immutable audits.
- Logging **PII/secrets** into traces expands exposure; log `eventId`, group, version, and redacted metadata.
- Review data-residency and encryption rules for **cross-region replication**, remembering mirror topics never preserve cross-region causal order automatically.

### 19.4. Spring Boot and ACK Configuration

**Producer:**

- Build envelopes containing **`aggregateId`, `eventId`, `aggregateVersion`, `schemaVersion`, `traceId`**.
- Publish via a **transactional outbox relay** preserving per-key order.
- Inject endpoints and credentials at runtime from secret stores, never in `application.yml` or Dockerfiles.
- Monitor send retries and ACK latency; never fire-and-forget critical transactions.

**Consumer:**

- Verify the consumer group is **ordered** and matches topic type.
- Run **serial per-group/partition handlers** (or key-fenced executors); never ACK ahead of DB commit.
- Enforce DB idempotency, version guards, bounded TX timeouts, and right-sized connection pools per replica.
- On Pod shutdown, stop polling, drain in-flight items, ACK/commit finished work, and close cleanly to avoid crash-induced retry storms.
- Tune readiness/liveness probes carefully so temporary MQ outages affect readiness without triggering crash-loop Pod restarts.

**Function Compute / EventBridge adapters:** sudden concurrency spikes mean multiple invocations for one `aggregateId` cannot act as a single serial producer; use **keyed leases/sequencers or version guards** or publish through an ordered broker and test source ordering.

## 20. Ordering Costs and Availability Trade-Offs

### 20.1. Primary Cost Drivers

| Solution | Cost / trade-off factor | Easily overlooked |
|---|---|---|
| RocketMQ 5.x FIFO | Ordered-message billing, instance/topic/throughput/storage by edition | Group retries, DLQ storage, trace costs |
| RocketMQ ordered consumer group | Ordered delivery may trigger ordered-message pricing | Do not enable ordered mode for unordered notifications |
| Kafka Cloud Storage | Storage/requests/instance/partitions by edition | Reconciliation/version guards for failover reordering |
| Kafka Local Storage / Professional | Distinct edition/capacity pricing; strict order trades off write availability | Affected partition pauses writes on broker loss |
| SMQ FIFO | Requests and storage by queue/topic type and region | Limited region support, retries, visibility, DLQs |
| RabbitMQ Single Active Consumer | Subscription/edition and instance charges | Single-consumer queue bottleneck + standby consumers |
| EventBridge Event Bus/Stream | Event API/routing/transforms/targets/delivery attempts | Fan-out multiplier and target invocation charges |
| RDS outbox / projection | Write IOPS, indexes, row locks, dedupe table growth | Pruning/archival of `processed_events` |
| Monitoring / DR | SLS, traces, CloudMonitor, OSS archives, backups | Incident replay compute and reconciliation runs |

**No single architecture is universally cheapest.** Weigh throughput, business correctness, p99 SLOs, HA, retention, message size, and region pricing. Consult [RocketMQ ordered messages billing note](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1) and live product pricing at deployment time.

### 20.2. Illustrative TCO Formula

~~~text
Monthly event processing TCO ≈
    MQ instance/capacity charges
  + billed messages / requests / ordered-delivery surcharge (if any)
  + retry / DLQ / storage retention
  + network egress / cross-region
  + consumer ECS/ACK/FC CPU and memory
  + RDS outbox + dedup + projection writes
  + traces / log storage / monitoring
  + operational recovery and replay cost

Cost per 1M business-verified events =
    Total monthly TCO
  / Number of events whose business invariant verification PASS
    × 1,000,000
~~~

If 1 million **broker deliveries** include 10% retry duplicates and 2% unresolved DLQs, actual **business-verified events** fall short of 1 million. Never optimize cost per API call while ignoring pipeline correctness.

### 20.3. Availability vs. Strict Order

On Alibaba Cloud Kafka, **Local Storage Partitionally Ordered Messages** preserve partition order across broker faults by **pausing writes on impacted partitions**. **Cloud Storage / Normal** favors continuous availability while permitting minor failover reordering. Choose based on business impact: projections equipped with version guards may prefer availability, whereas strict sequential transaction logs may prefer pausing writes until recovery.

**Dropping ordering to boost availability** is safe only when consumers already enforce **version guards or compensation**.

## 21. Ordering Troubleshooting Runbook

| Symptom | Possible cause | First checks |
|---|---|---|
| RocketMQ FIFO send rejected | Topic is not FIFO or missing `MessageGroup` | `MessageType`, SDK code, topic Console |
| RocketMQ consumer gets `v2` before `v1` | Multiple producers/threads sharing one group | Outbox relay ownership, serial send + ACKs |
| RocketMQ group stuck | Poison event retrying or handler DB deadlock | Client logs, message trace, retry policy |
| `v3` processes right after `v2` enters DLQ | Retries exhausted unblocking the group | Version gap alert, DLQ retention, reconciliation |
| RocketMQ 5.x group runs concurrently unexpectedly | Group created in Concurrent mode | Delivery mode in Console |
| RocketMQ 4.x → 5.x reordering | Upgraded before draining old messages | Migration state, queues, `MessageGroupHash` |
| Same Kafka `orderId` hits 2 partitions | Partition count changed or key/partitioner drifted | Partition metadata, key strings, routing version |
| Kafka Normal reorders after failover | Cloud Storage failover semantics | Switch to Local Storage or add version guard |
| Kafka lag=0 yet DB state wrong | Async handlers or premature offset commit | Thread pools and offset commit placement |
| Kafka lag grows on a single partition | Hot key, slow DB locks, or rebalances | Per-partition lag, top keys, consumer logs |
| SMQ FIFO throws `FifoMissingMessageGroupId` | Missing `MessageGroupId` in request | Producer SDK request, FIFO queue/topic type |
| SMQ FIFO missing in Singapore | Feature unsupported in region | Region docs and Alibaba Cloud support |
| SMQ `E1` redelivers unexpectedly | Visibility timeout expired or `DeleteMessage` failed | Handler latency, receipt handle, dedupe |
| RabbitMQ queue shows multiple active consumers | Missing `x-single-active-consumer` | Queue arguments, edition, queue recreation |
| RabbitMQ SAC still scrambles DB state | High prefetch, async handlers, or early ACK | Manual ACK, `prefetch=1`, serial handler |
| EventBridge fan-out commits out of order | Independent target retries and latency | Per-target traces, version/dependency gates |
| Business totals corrupt after retries | Non-idempotent DB writes | Unique `eventId`, version guard, transactions |
| Replayed older event overwrites newer state | Timestamp overwrite lacking version check | Conditional `UPDATE ... WHERE version = ...` |
| Sudden DLQ surge | Schema break, AuthN/AuthZ error, DB outage | DLQ retention, earliest failing event, alerts |

### 21.1. Systematic Investigation Flow

~~~text
1. Service name + region + instance/edition + message type + SDK version
          ↓
2. Identify ordering scope: group / partition / queue / unordered
          ↓
3. Inspect production:
   publisher count, outbox/versioning, keyed routing, send ACKs
          ↓
4. Inspect broker:
   FIFO topic, ordered group, storage engine, partitions,
   offsets/queue mapping, retries/DLQ
          ↓
5. Inspect consumer:
   concurrency, async execution, DB commit vs. ACK/offset order,
   visibility timeout, rebalances
          ↓
6. Inspect business state:
   lastAppliedVersion, duplicates/gaps/conflicts, state transitions
          ↓
7. Recovery:
   fix root cause, replay missing events, reconcile canonical data,
   run fault tests, review cost and security
~~~

### 21.2. Ordering-Loss Containment First

Whenever **`out_of_order_applied_total`** climbs:

1. **Pause consumer writes** in the affected scope or enter safe mode rather than compounding bad writes.
2. Capture **topic, partition/group, offsets/message IDs, `eventId`s, versions, consumer group, and broker incident timeline**.
3. Halt faulty producers/relays and fix routing or async handoffs.
4. Reconcile projections against the canonical DB via snapshots/checkpoints or ordered replay.
5. Resume full throughput only once key invariants pass and owners approve.

Never wipe queues or fast-forward Kafka offsets to **`latest`** to "clear lag"—that skips pending transitions and corrupts recovery.

## 22. Lab Exercises: Testing Ordering and Guarantee Scopes

**Overall goal:** prove exact **ordering boundaries** using positive and negative experiments rather than sending one sequence and proclaiming "topic-wide FIFO." Use synthetic payloads, a **lab account**, and approved budgets. Never induce broker outages, reset offsets, or delete queues on shared/production clusters.

### 22.1. Lab A — RocketMQ 5.x FIFO by `orderId`

**Setup:**

| Resource | Illustrative value | Control |
|---|---|---|
| Region | `ap-southeast-1` (if edition supports) | Verify in Console first |
| Instance | RocketMQ 5.x lab | Private/VPC endpoint |
| Topic | `orders-events-fifo-lab` | **`MessageType=FIFO`** |
| ConsumerGroup | `orders-projection-ordered-lab` | **Ordered delivery mode** |
| Source | Spring Boot/ECS lab producer | Serial sends per group |
| Destination | Lab RDS projection DB | `eventId` dedupe + version guard |
| Observability | Message trace, CloudMonitor | Lag/retries/DLQ |

**Steps:**

1. Provision the FIFO topic and ordered consumer group per Console/version docs; verify roles, endpoints, and TLS.
2. Use the Section 6 Java producer to emit `v1/v2/v3` for **`order-1001`** with `MessageGroup=order-1001`.
3. Interleave `v1/v2` events for **`order-1002`** using `MessageGroup=order-1002`.
4. In the consumer projection DB, log **`eventId`, `group`, `version`, broker ID, `startTime`, `dbCommitTime`, and `ackTime`**.
5. Run 2–4 consumer instances (within quota). Confirm **`appliedVersion` stays strictly monotonic per order** while **distinct orders interleave**.
6. Inject a 2–3 s delay on `order-1001` `v2`; measure `v3` stalling while `order-1002` keeps flowing.
7. Inject a controlled failure on `v2` (throw/return `FAILURE`) and watch retries; keep within lab retry/DLQ limits.
8. Enable **Retain Dead-letter Messages**, push a poison `v2` past the lab's short retry limit, verify `v2` lands in the DLQ, and verify version gap guards prevent `v3` from corrupting the projection.
9. Resend `v1` with its original `eventId` to confirm DB deduplication prevents duplicate side effects.
10. Clean up lab groups, topics, RDS tables, and DLQs per policy without touching external data.

**Expected results:**

~~~text
order-1001 applied versions: [1, 2, 3]
order-1002 applied versions: [1, 2]

Cross-order processing:
  B1 may commit between A1 and A2 — expected and valid.

While A2 fails:
  A3 must NOT commit before A2 is repaired/replayed.
  B2 may continue without waiting for A2.

Duplicate A1:
  One durable business effect; duplicate event acknowledged safely.
~~~

### 22.2. Lab B — Kafka Partition Ordering

1. Where budget and edition permit, provision an **ApsaraMQ for Kafka Professional Local Storage** topic using **Partitionally Ordered Messages**, optionally contrasting with a **Cloud Storage Normal** topic in an isolated lab.
2. Create 4 partitions (a small observable count); **never resize partitions after stateful events begin**.
3. Publish key `order-1001` (`v1..v3`) and `order-1002` (`v1..v2`), logging **partition/offset from `RecordMetadata`**.
4. Run a 2-consumer group and observe partition assignments and offsets.
5. Scale up to 6 consumers; confirm **throughput stops scaling beyond 4 consumers because only 4 partitions exist**.
6. Simulate slow `E1` and fast `E2` inside an async executor pool to demonstrate how unfenced async commits **scramble DB effects** even when offsets poll in order.
7. Switch consumers to per-partition sequential execution, commit offsets **after DB transactions**, and enable version guards.
8. Simulate a crash **after DB commit before offset commit**, restart, and confirm duplicate `E1` skips cleanly.
9. Design a partition expansion plan via **new topic + drain/cutover** rather than in-place resizing on ordered streams.

**Never force broker failovers on shared/production managed instances** to test Cloud vs. Local Storage. Rely on official documentation plus dedicated chaos environments—or design version guards that tolerate Cloud Storage reordering.

### 22.3. Lab C — SMQ FIFO vs. RabbitMQ SAC

**SMQ FIFO:**

- In **China (Hangzhou/Shanghai/Shenzhen)** or a support-enabled FIFO region, create a FIFO Queue/Topic and send with `MessageGroupId`.
- If testing in **Singapore** without Console FIFO support, **never create a Standard Queue with `MessageGroupId` and pretend it is FIFO**.
- Publish `A1/A2` and `B1/B2`; receive `A1` without deleting yet and verify `A2` blocks while `B` proceeds.
- Let `VisibilityTimeout` lapse on synthetic data; observe `A1` redelivering and confirm dedupe/version guard holds.
- Confirm FIFO topics only subscribe FIFO queues and link compatible FIFO DLQs.

**RabbitMQ SAC:**

- On a supported edition, declare a new queue with **`x-single-active-consumer=true`**.
- Open 3 consumer connections; verify only **one stays active** while 2 sit standby.
- Enable **manual ACK + `prefetch=1`**; record delivery vs. DB commit order.
- Disconnect the active consumer in the lab to observe failover and redelivery, including an event committed before crash without ACK.
- Recognize that a single SAC queue does not parallelize across keys while only one active consumer drains it.

### 22.4. Lab D — Version Guard Against Out-of-Order Arrivals

Runnable entirely at the application layer without provisioning cloud brokers. Input:

~~~json
[
  {"eventId":"e1","orderId":"order-1001","version":1,"type":"CREATED"},
  {"eventId":"e3","orderId":"order-1001","version":3,"type":"SHIPPED"},
  {"eventId":"e2","orderId":"order-1001","version":2,"type":"PAID"},
  {"eventId":"e2","orderId":"order-1001","version":2,"type":"PAID"},
  {"eventId":"e4","orderId":"order-1001","version":4,"type":"DELIVERED"}
]
~~~

**Verification matrix:**

| Input | Prior projection | Correct outcome |
|---|---|---|
| `e1` v1 | Version 0 | `CREATED`, version 1 |
| `e3` v3 | Version 1 | Gap expected v2; uncommitted |
| `e2` v2 | Version 1 | `PAID`, version 2 |
| `e2` v2 duplicate | Version 2 | No extra side effect |
| Replay `e3` v3 | Version 2 | `SHIPPED`, version 3 |
| `e4` v4 | Version 3 | `DELIVERED`, version 4 |
| `e2` v2 with altered payload | Version 4 | Quarantine/conflict; never overwrite |

Stress-test with **10 concurrent threads replaying duplicates** and verify DB unique constraints + optimistic guards protect state. Never rely solely on an in-memory map inside one Pod, which vanishes on restarts and fails across Pods.

### 22.5. Lab Evidence Matrix

| Evidence | Why needed? |
|---|---|
| Console topic `MessageType` and group delivery mode | Confirms topology without misconfiguration |
| `MessageGroup`/key and broker partition/offset | Proves ordering scope |
| Producer timestamps and receipts | Exposes concurrent producers or retries |
| RDS `consumed_events` and `lastAppliedVersion` | Proves business commit order |
| Message traces / lag / retries / DLQs | Proves fault recovery |
| Negative test: independent group interleaving works | Prevents global-order misconceptions |
| Duplicate / crash / poison tests | Proves idempotency and gap handling |
| Cost / TPS / latency metrics | Quantifies FIFO trade-offs |

**Lab PASS criteria:** final business state remains consistent after failures—not merely a log printout that appears sorted.

## 23. Design Scenarios and Suggested Solutions

### A. Order Events Emitted by Three Microservices

Order service emits `CREATED`, Payment service emits `PAID`, and Shipping service emits `SHIPPED`, all sharing RocketMQ `MessageGroup=order-1001` from three different ECS instances.

1. Does the broker know `PAID` belongs before `SHIPPED`?
2. How is RocketMQ 5.x's **single/serial producer** requirement affected?
3. How should the Order aggregate state + outbox be designed?
4. Do you need one global `"orders"` group to preserve business order?
5. If `PAID` stalls, what should consumers do with `SHIPPED`?

**Guidance:** sharing `MessageGroup` only orders by broker arrival; enforce source sequencing, aggregate versions, or state machines. Never collapse independent orders into one global group.

### B. Kafka Topic Scaling from 8 to 24 Partitions

A CDC stream keys by `customerId`, and ops plans to add partitions to shrink lag.

1. Why can old and new records for the same `customerId` land in different partitions?
2. Does adding more consumers solve a hot partition?
3. How do you roll out a new topic/versioned partition routing without losing per-customer order?
4. Why do Cloud Storage Normal topics differ from Local Storage Partitionally Ordered topics during broker failures?
5. Which DB version guards are required?

**Guidance:** partition expansion alters key-to-partition hashing; use new topics with drain/cutover, canonical versions, and partition-aware consumers. Local Storage strict order trades write availability on failed partitions.

### C. A Payment Message Enters the DLQ

RocketMQ FIFO group `order-123` gets `v1` `CREATED`, `v2` `PAID` fails on DB permissions, and `v3` `SHIPPED` waits. After max retries, `v2` moves to DLQ and the broker delivers `v3`.

1. Why is business state broken even though the broker unblocked the group?
2. If dead-letter retention was OFF, what happens to `v2`?
3. Should you ACK `v3` and fix things manually later?
4. How should recovery, replay, and repair proceed?
5. Which alerts must fire?

**Guidance:** enable DLQ retention upfront; version gaps block `v3` commits until `v2` is fixed, replayed, and reconciled against DB state. Alert on DLQ ingress, gap age, and invariant checks.

### D. Running RabbitMQ with 10 Consumers Requiring Total FIFO

A queue has 10 competing consumers at `prefetch=50`, with each message making variable-latency API calls.

1. Why doesn't publish order guarantee commit order?
2. What changes with Single Active Consumer?
3. Why is `prefetch=1` + manual ACK a safe lab baseline?
4. If the active consumer dies, where can duplicates appear?
5. What are the throughput and HA trade-offs?

**Guidance:** use a Single Active Consumer queue with ordered storage/delivery and serial business handlers; failover requeues still demand idempotency, and queue throughput has an upper ceiling.

### E. EventBridge Fans Out One Event to Three Targets

EventBridge routes `OrderCreated` to Function Compute, RocketMQ, and an ERP webhook, followed by `OrderCancelled` across the same rules. The webhook is slow while FC is fast.

1. Can you guarantee identical commit order across all three targets?
2. Should timestamps act as a global sequence?
3. If the ERP must see `CREATED` before `CANCELLED`, what design is needed?
4. When connecting EventBridge → RocketMQ FIFO, which field mapping must be verified?
5. Can EventBridge fan-out retries introduce duplicates?

**Guidance:** Event Bus performs routing, not total-order sequencing; enforce per-target `aggregateVersion`/idempotency or a FIFO adapter preserving group mapping after verifying connector support.

### F. SMQ FIFO in Singapore

An architect plans to deploy an SMQ FIFO Queue in Singapore because SMQ exposes the Queue Model there.

1. Per 09/2026 docs, which regions list FIFO support?
2. Can a Standard Queue guarantee the same order instead?
3. Which Alibaba Cloud alternatives can you PoC in Singapore?
4. If requesting FIFO enablement in another region, what APIs/quotas/DLQ rules must be checked?
5. Does per-order `MessageGroupId` provide global total order?

**Guidance:** confirm region availability first; Standard Queues are not FIFO. PoC RocketMQ 5.x FIFO or Kafka Professional Local Storage (if offered); per-order groups do not create cross-order global order.

### G. Digital Wallet Balance Updates

`DEPOSIT`/`WITHDRAW` events publish to RocketMQ FIFO group `accountId`, and consumers update balances.

1. Can FIFO alone prevent double withdrawals?
2. What is needed if a consumer crashes after RDS commit before ACK?
3. When a transfer touches two accounts, does per-account ordering make transfers atomic?
4. What constraints and TX boundaries does a ledger require?
5. Why are idempotency/payment references and reconciliation mandatory?

**Guidance:** FIFO serializes per-account traffic nicely, but monetary correctness demands an **ACID ledger, unique transaction IDs, atomic debit/credit or compensated Sagas**, balance invariants, and replay-safe handlers.

## 24. Common Ordering Misconceptions

| Misconception | Accurate reality |
|---|---|
| "MQ always guarantees topic-wide FIFO." | Must verify scope per queue/partition/group and message type |
| "Same `MessageGroup` alone works from any producer." | RocketMQ 5.x requires **single/serial sends** to preserve publish order |
| "In-order broker delivery guarantees in-order RDS commits." | Async handlers, locks, and retries still reorder side effects |
| "FIFO means exactly-once." | Redeliveries and duplicates still occur; durable dedupe is required |
| "`eventId` and `MessageGroup` are the same." | `eventId` identifies an event; `MessageGroup` scopes ordering |
| "`System.currentTimeMillis()` makes an adequate sequence." | Clock skew, ties, retries, and backfills break timestamps |
| "One constant group across the topic is safest." | Creates unnecessary bottlenecks and head-of-line blocking |
| "RocketMQ 4.x sharding key behaves identically to 5.x `MessageGroupHash`." | APIs, routing, and upgrade behavior differ |
| "RocketMQ FIFO retries preserve invariants without gaps." | Retry exhaustion skips/DLQs items, creating version gaps |
| "DLQs keep messages automatically forever." | RocketMQ 5.x dead-letter retention is **OFF by default** per docs |
| "Every Kafka edition keeps strict order on broker failover." | Alibaba Cloud separates Normal/Cloud Storage from Partitionally Ordered/Local Storage |
| "Adding Kafka partitions adds capacity without affecting order." | Shifts key hashing and splits an entity across partitions |
| "Kafka offsets are a global sequence." | Offsets only carry meaning inside one topic-partition |
| "Use Kafka auto-commit ahead of DB to keep lag low." | Crashing after commit before DB write loses business effects |
| "Adding `MessageGroupId` turns an SMQ Standard Queue into FIFO." | Must provision a **FIFO Queue/Topic**, subject to region/type limits |
| "SMQ FIFO works in Singapore because Standard SMQ exists there." | Check FIFO region matrix separately; 09/2026 docs list China regions |
| "Competing RabbitMQ consumers preserve strict commit order." | Requires Single Active Consumer plus serial handlers/ACKs |
| "EventBridge Bus fan-out orders deliveries across targets." | Each target retries and processes independently |
| "An ordered Event Stream guarantees ordered downstream sinks." | Must verify source partitions, connectors, and sink semantics |
| "An outbox guarantees FIFO even with parallel worker polling." | Relays need per-key serialization/fencing |
| "ACKing right after launching a `Future` means ACK after completion." | Futures may fail or commit late; wait for durable commit |
| "Moving a poison event to DLQ fixes the pipeline." | Group resumes, yet projections may miss a version |
| "Consumer lag=0 proves data correctness." | Skipped, discarded, and gapped versions can coexist with lag=0 |
| "FIFO is always the safest and cheapest option." | Adds latency, HOL, availability, and billing trade-offs |

## 25. Pre-Production Ordering Design Checklist

**Business and source ordering**

- [ ] Documented which **business invariants** strictly require order rather than forcing FIFO everywhere.
- [ ] Defined scope explicitly: **global, topic/queue, partition, group, or `aggregateId`**.
- [ ] Ordering keys remain stable across retries, deployments, schemas, and consumers.
- [ ] Every logical event carries a unique **`eventId`**, source `aggregateVersion`, and `traceId`.
- [ ] Business versions are allocated **atomically** in a canonical transaction or fenced sequencer.
- [ ] Accounted for **multiple producers**, concurrent sends, CDC/outbox relays, and DB commit ordering.
- [ ] Outbox relay enforces **per-key serialization** without `SKIP LOCKED` bugs pushing `v3` ahead of `v2`.
- [ ] Defined **backfill/replay** workflows preserving original `eventId`s and `aggregateVersion`s.

**Broker and delivery semantics**

- [ ] RocketMQ 5.x uses **`MessageType=FIFO`**, **ordered** consumer groups, and serial sends per `MessageGroup`.
- [ ] RocketMQ 4.x setups use sharding keys/ordered listeners and plan draining for 5.x migrations.
- [ ] Accounted for **`MessageGroupHash` vs. physical queue** mapping and hot-group limits.
- [ ] Kafka keys, partitioners, pre-sized partition counts, consumer counts, and offset commits align.
- [ ] For strict broker-failure ordering on Alibaba Cloud Kafka, confirmed **Local Storage / Professional / Partitionally Ordered** and write-pause trade-offs.
- [ ] Kafka Cloud Storage Normal topics include consumer version guards for failover reordering.
- [ ] SMQ FIFO setups verified **region support, FIFO Queue/Topic type, `MessageGroupId`, and FIFO DLQs**.
- [ ] RabbitMQ setups confirmed **Single Active Consumer** edition support, queue declarations, and manual ACKs.
- [ ] EventBridge fan-out never promises cross-target order; verified connector `MessageGroup` mapping where targeting FIFO brokers.
- [ ] Delayed/scheduled/transactional types follow exact version compatibility matrices.

**Consumer correctness**

- [ ] Handlers process **serially per group/partition** without uncoordinated async handoffs ahead of ACK.
- [ ] ACKs, deletes, and offset commits happen strictly **after DB transaction commits**.
- [ ] Durable unique constraints enforce uniqueness on **`eventId`** and **`(aggregateId, aggregateVersion)`**.
- [ ] Version guards classify duplicates, stale updates, version gaps, and payload conflicts.
- [ ] Business state machines reject **illegal transitions** even under valid FIFO delivery.
- [ ] Crash between DB commit and ACK tested with zero duplicate side effects.
- [ ] Retries are bounded with jitter/backoff so RDS avoids cascading overloads.
- [ ] **Retain DLQ** enabled where required, with owner, retention, and replay approvals.
- [ ] Poison-message/HOL runbooks exist; money/order flows never silently ACK past errors.
- [ ] Rebalances and Pod shutdowns drain/fence in-flight tasks before releasing partitions or committing offsets.

**Availability, performance, and cost**

- [ ] Measured throughput and latency under **hot groups/partitions**, not merely aggregate QPS.
- [ ] Capacity planned across MQ queues/partitions, consumer replicas, and RDS connection pools.
- [ ] Partition/shard expansions follow a **cutover plan** protecting per-key sequence.
- [ ] Monitoring/alerts cover **`event_version_gap`, `out_of_order_applied`, duplicates, retries/DLQs, lag latency, and group HOL**.
- [ ] Logs/traces carry `eventId`, group, version, partition/offset, commit/ACK status while redacting PII/secrets.
- [ ] Lab-tested failovers, duplicates, replays, broker outages, consumer crashes, and scaling/rebalances.
- [ ] Confirmed **private VPC, TLS/auth, RAM/ACLs, and consumer DB least privilege**.
- [ ] Backup, restore, and reconciliation established for canonical DBs and read projections.
- [ ] Estimated costs across ordered messages, retries, DLQs, Kafka storage editions, consumer compute, and RDS outboxes.
- [ ] Assigned incident owners, business-correctness SLOs, and release/rollback plans.

## 26. Official Alibaba Cloud Documentation

All links below were cross-checked against public Alibaba Cloud documentation through **2026-11**. Always verify **region, instance edition, message type, storage engine, SDK version, ACLs, and pricing** inside your live account before implementation.

### RocketMQ 5.x FIFO and Retries

- [RocketMQ 5.x — Ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/ordered-messages-1) — production/consumption order, `MessageGroup`, FIFO topics, Push/SimpleConsumer, and retry blocking.
- [RocketMQ 5.x — Producer load balancing](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/load-balancing-for-producers) — `MessageGroupHash`, hash routing, hot groups, and 4.x→5.x migration.
- [RocketMQ 5.x — Message types](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/messages) — FIFO/Normal/Delay/Transaction types and attributes.
- [RocketMQ 5.x — Message queues](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/message-queues) — queue logs, offsets, and storage ordering.
- [RocketMQ 5.x — Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries) — Push/SimpleConsumer retry state machines.
- [RocketMQ 5.x — Dead-letter messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/dead-letter-messages) — default dead-letter retention, DLQ policies, and replays.
- [RocketMQ 5.x — Usage limits](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/usage-limits) — `MessageGroup` length, message bounds, and retry quotas.
- [RocketMQ 5.x — Dashboards](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/dashboards) — lag, inflight/ready, retries, and DLQ metrics.
- [RocketMQ 5.x — Message traces](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/message-traces) — `MessageGroup`, ordered delivery, attempts, and results.
- [RocketMQ 4.x — Ordered messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-4-x-series/developer-reference/ordered-messages) — sharding keys, partition scopes, legacy SDKs.
- [RocketMQ 4.x — Retry](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-4-x-series/developer-reference/message-retry) — ordered vs. normal retry configs.

### Kafka Partition Order and Managed Storage Semantics

- [Kafka — Terms](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/terms) — partition offsets, consumer groups, Normal vs. Partitionally Ordered Messages.
- [Kafka — Create topics and groups](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/getting-started/step-3-create-resources) — Cloud/Local Storage and message types.
- [Kafka — Compare storage engines](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/product-overview/comparison-between-storage-engines) — failover ordering and Local Professional capabilities.
- [Kafka — Producer best practices](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/use-cases/best-practices-for-producers) — keyed routing, ACK/retries, partitions/batching.
- [Kafka — Why partitions cannot be reduced](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/why-cannot-i-reduce-partitions-for-a-topic) — partition expansion and key mapping.
- [Kafka — Message accumulation](https://www.alibabacloud.com/help/en/apsaramq-for-kafka/cloud-message-queue-for-kafka/support/message-stacking) — per-partition/consumer lag.

### SMQ FIFO, RabbitMQ, and EventBridge

- [Simple Message Queue — Ordered messages](https://www.alibabacloud.com/help/en/mns/developer-reference/sequential-message) — FIFO Queues/Topics, `MessageGroupId`, group locking, visibility, region limits.
- [Simple Message Queue — FIFO support FAQ](https://www.alibabacloud.com/help/en/mns/support/does-mns-support-the-fifo-method-across-queues) — ordered vs. Standard queues.
- [Simple Message Queue — Best-effort standard queue ordering](https://www.alibabacloud.com/help/en/mns/fifo-queue) — why Standard queues are not strict FIFO.
- [RabbitMQ — Ordered consumption](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/developer-reference/ordered-consumption) — Single Active Consumer / merge sort and edition support.
- [RabbitMQ — Reject and requeue](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/support/how-do-i-reject-and-requeue-a-message-for-a-consumer) — `basicReject`/`basicNack`, DLX, and retries.
- [RabbitMQ — Message duplication](https://www.alibabacloud.com/help/en/apsaramq-for-rabbitmq/support/possible-causes-and-solutions-for-message-duplication) — redeliveries, timeouts/ACK failures, and idempotency.
- [EventBridge — What is EventBridge](https://www.alibabacloud.com/help/en/eventbridge/product-overview/what-is-eventbridge) — Event Bus, Event Stream, Event House, routing/fan-out.
- [EventBridge — Event targets overview](https://www.alibabacloud.com/help/en/eventbridge/user-guide/event-target-overview) — Function Compute, RocketMQ, RabbitMQ, and SMQ.
