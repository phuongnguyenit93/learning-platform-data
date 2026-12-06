# Preserving Per-Key Business Order via Queue Partitioning

In a RabbitMQ-based system, growing message volume typically drives a need for more consumers. However, not every message can be processed in arbitrary order. For example, a single order `order-125` has events:

```text
V1: OrderCreated
V2: PaymentAuthorized
V3: OrderPacked
V4: OrderShipped
```

If `OrderShipped` is processed before `PaymentAuthorized`, the system may record invalid states, send incorrect notifications, or trigger complex compensating transactions. On the other hand, there is no need to force **every customer's orders** onto a single worker: events for `order-125` and `order-900` can run concurrently if they share no business constraints.

A standard solution is **queue partitioning by business key** (*key-based partitioning* or *sharding*): messages sharing a key such as `orderId`, `accountId`, `tenantId`, or `aggregateId` are routed to the **same partition queue** via a deterministic routing function. Each partition is processed sequentially per contract, while distinct partitions operate concurrently.

This lesson belongs to the **Ordering and Priorities** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, aimed at building asynchronous messaging systems using exchanges, queues, bindings, routing, and Java/Spring AMQP, alongside publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations. The lesson focuses on **preserving order per *business key***, rather than maintaining a global total order across all system events.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **publish order**, **queue enqueue order**, **delivery order**, **processing start order**, and **business commit order**.
2. Choose the right serialization key: `orderId`, `accountId`, `aggregateId`, or another relational key.
3. Use a **direct exchange**, bindings, and a stable hash function to route identical keys to the same queue.
4. Run **one sequential consumer per partition**, or use Single Active Consumer (SAC) with standbys for failure takeover.
5. Preserve order on the producer side using **aggregate version/sequence** and transactional outbox, not hashing alone.
6. Handle **publisher retries, lost ACKs, redeliveries, retry queues, DLX, and poison messages** without silently breaking the ordering contract.
7. Write RabbitMQ Java Client and Spring AMQP examples, while applying database version checks to prevent backward updates.
8. Size partition counts, detect hot keys, plan scaling/migrations, and monitor end-to-end ordering.

## 2. First, Define Precisely What "Preserving Order" Means

Six events may belong to independent orders:

```text
Order A:  A1 -> A2 -> A3
Order B:  B1 -> B2 -> B3
```

The business may only require:

\[
\operatorname{commit}(A_1) \prec \operatorname{commit}(A_2) \prec \operatorname{commit}(A_3)
\]

and

\[
\operatorname{commit}(B_1) \prec \operatorname{commit}(B_2) \prec \operatorname{commit}(B_3)
\]

while **not requiring A1 to commit before B1**. In that case, *per-key ordering* fits well. Conversely, if every event across the entire system required absolute total order, splitting across multiple queues and consumers would **not** provide that guarantee automatically.

### Ordering Layers Are Not Identical

| Layer | What Does "In Order" Mean? | Risk of Reordering |
| --- | --- | --- |
| **Business creation** | Changes to the same aggregate have strictly ascending `version` | Competing transactions without locks/versions |
| **Outbox dispatch** | Event V1 is sent/confirmed appropriately before V2 | Parallel outbox workers; delayed V1 retries |
| **Exchange routing** | V1, V2 of the same key reach the same partition queue | Wrong hash/key normalization; changing partition count |
| **Queue order** | Queue maintains enqueue/delivery order per its semantics | Multiple publishers, priorities, requeues, replays, failover |
| **Consumer execution** | Callbacks for the same partition do not run concurrently | Multiple competing consumers, large prefetch, thread pools |
| **Business commit** | DB applies only the valid next version | V2 commits before V1; ACK before commit; duplicate redelivery |

**Most important point:** routing to the right queue **does not by itself guarantee in-order commits**. A stronger contract requires **an ordered emission source + sequential processing + version checks in the system of record**.

## 3. Why Can "Multiple Consumers on One Queue" Invert Order?

Suppose one queue receives M1 (version 1) then M2 (version 2). With two competing consumers:

```mermaid
sequenceDiagram
    participant Q as orders.queue
    participant C1 as Consumer A
    participant C2 as Consumer B
    participant DB as Order DB
    Q->>C1: deliver M1, version=1
    Q->>C2: deliver M2, version=2
    C2->>DB: Fast commit V2
    DB-->>C2: COMMIT OK
    C2-->>Q: basic.ack M2
    C1->>DB: Slow commit V1
    DB-->>C1: COMMIT after V2
    C1-->>Q: basic.ack M1
```

RabbitMQ can deliver messages in queue order, yet two consumers processing **concurrently** cause **completion order** to diverge from delivery order. Large prefetch or callbacks offloading work to thread pools can invert order even when the broker has only one registered consumer.

### Does One Queue, One Consumer Solve Everything?

**Not completely.** One sequential consumer with `prefetch=1` reduces receiver-side reordering, yet:

- V2 may have **entered the queue before V1** due to different publishers, competing outbox dispatchers, or network/retry races.
- V1 may be dead-lettered while V2 continues processing.
- V1 committed and lost its ACK; V1 redelivers, so the consumer must detect duplicates.
- Priority queues can prioritize higher-priority messages over strict FIFO.
- A process losing its connection can **continue a DB side effect** even after the broker elects a new consumer.

Thus a sequential consumer is **one layer of defense**, not complete proof of business ordering correctness.

## 4. Partitioning Architecture by `aggregateId`

Suppose there are **8 partition queues**:

```mermaid
flowchart LR
    P["Order event publisher"] --> H["Stable hash(orderId) mod 8"]
    H --> E["orders.by-key / direct exchange"]
    E -->|"orders.p00"| Q0[("orders.partition.00")]
    E -->|"orders.p01"| Q1[("orders.partition.01")]
    E -->|"orders.p02"| Q2[("orders.partition.02")]
    E -->|"..."| QX[("orders.partition.03..07")]
    Q0 --> C0["Worker / partition 00"]
    Q1 --> C1["Worker / partition 01"]
    Q2 --> C2["Worker / partition 02"]
    QX --> CX["Other partition workers"]
```

Publishers do not route directly to queues via a queue API; they use an **exchange and routing key**. On a direct exchange, each routing key such as `orders.p03` binds to **one specific partition queue**. The app computes the routing key from `orderId`.

Mapping examples:

| Business Key | Illustrative Shard Result | Queue | Requirement |
| --- | --- | --- | --- |
| `order-125` | 3 | `orders.partition.03` | V1, V2, V3 of `order-125` all arrive here |
| `order-900` | 5 | `orders.partition.05` | Can process concurrently with `order-125` |
| `order-126` | 3 | `orders.partition.03` | Shares worker with `order-125`, no dependency between them |
| `order-901` | 0 | `orders.partition.00` | Independent of other queues |

Shard numbers in the table are **illustrative only**, not actual hash outputs. At runtime, partition numbers come from the **chosen hash function**.

### Three Minimum Conditions

1. **Same key must yield the same routing key** throughout the active topology epoch.
2. **One partition must not process multiple business deliveries concurrently** if relying on sequentiality to preserve order.
3. **DB version/sequence must be verified**, because pre-queue retries and concurrency can still cause reordering.

When a partition hosts multiple keys, a slow job for `order-A` delays messages for `order-B` in the same partition. This is **head-of-line blocking**; partition count and load balancing must be chosen deliberately.

## 5. Choosing the Right Business Key Matters More Than the Hash Function

Examples:

| Business Rule | Suitable Key | Error-Prone Key |
| --- | --- | --- |
| All state changes for **one order** in sequence | `orderId` | Fresh `eventId` per event |
| Balance of one **account** updated sequentially | `accountId` | `transactionId` |
| Processing per **customer** by profile version | `customerId` | Timestamp or random UUID |
| Preserving event order for **one device** | `deviceId` | `messageId` |
| A saga requiring sequential steps per instance | `sagaId` | Event type |

**Common mistake:** hashing by `eventId` instead of `orderId`. Because each event of the same order has a distinct event ID, they scatter into **different queues**, defeating partitioning.

### Normalizing Keys Before Hashing

A hash function is stable only when input bytes are stable. Clarify the contract:

- Are `"ORDER-125"` and `"order-125"` the same key?
- Should leading/trailing whitespace be trimmed?
- Is Unicode normalization applied to user-provided keys?
- Can the same `orderId` collide across two tenants? If so, use a composite key `tenantId + separator + orderId` with unambiguous encoding.
- Are the hash function, partition count, and key encoding versioned?

Prefer immutable system-generated internal IDs; avoid emails or customer names as routing keys. Never put sensitive data into routing keys/logs merely to control ordering.

## 6. Routing Functions Must Be Deterministic and Versioned

A straightforward approach:

\[
\operatorname{partition}(k) =
\operatorname{floorMod}(\operatorname{stableHash}(k), N)
\]

where `N` is the active partition count. **Do not use `String.hashCode()` if you need a language-independent hash contract** without specifying exact rules/encoding: Java's `hashCode` is deterministic per string spec, yet Go/Python/JavaScript services do not share that formula by default.

### Java: SHA-256, First 32 Bits, and `floorMod`

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Locale;

public final class OrderPartitionRouter {
    private final int partitionCount;

    public OrderPartitionRouter(int partitionCount) {
        if (partitionCount <= 0) {
            throw new IllegalArgumentException("partitionCount must be > 0");
        }
        this.partitionCount = partitionCount;
    }

    public int partitionOf(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        try {
            // Contract: UTF-8, raw canonical order ID,
            // SHA-256, first 4 bytes, signed big-endian int, floorMod.
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(orderId.getBytes(StandardCharsets.UTF_8));
            int hash = ByteBuffer.wrap(digest).getInt();
            return Math.floorMod(hash, partitionCount);
        } catch (NoSuchAlgorithmException impossibleOnStandardJdk) {
            throw new IllegalStateException("SHA-256 unavailable",
                    impossibleOnStandardJdk);
        }
    }

    public String routingKey(String orderId) {
        return String.format(
                Locale.ROOT, "orders.p%02d", partitionOf(orderId));
    }

    public String queueName(int partition) {
        if (partition < 0 || partition >= partitionCount) {
            throw new IllegalArgumentException("invalid partition");
        }
        return String.format(
                Locale.ROOT, "orders.partition.%02d", partition);
    }
}
```

This example targets **Java 11+** due to `String.isBlank()`. It establishes a **stable routing contract for the same string and `N`**, though hashing does not guarantee perfectly uniform distribution across every key set. In polyglot environments, write test vectors (key → partition) and verify identical results in every service.

**Note:** changing `N=8` to `N=16` moves many keys across shards because `hash mod N` changes. This is an **ordering-impacting topology change**, never just a config tweak to rolling-restart across publishers.

## 7. Declaring the Direct Exchange and Partition Queues

This Java Client example creates **8 durable queues** bound to a direct exchange. They can be **quorum queues** when replication is required and the RabbitMQ release supports the configuration. Here **Single Active Consumer (SAC)** is used so each partition can have multiple registered consumers while only one active consumer receives new deliveries.

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.util.HashMap;
import java.util.Map;

public final class OrderPartitionTopology {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        final int partitions = 8;
        OrderPartitionRouter router = new OrderPartitionRouter(partitions);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                    "orders.by-key", BuiltinExchangeType.DIRECT,
                    true);

            for (int p = 0; p < partitions; p++) {
                String queue = router.queueName(p);
                String routingKey = String.format(
                        java.util.Locale.ROOT, "orders.p%02d", p);

                Map<String, Object> arguments = new HashMap<>();
                arguments.put("x-queue-type", "quorum");
                arguments.put("x-single-active-consumer", true);

                channel.queueDeclare(
                        queue, true, false, false, arguments);
                channel.queueBind(queue, "orders.by-key", routingKey);
            }
        }
    }
}
```

**Deployment prerequisites:**

- Run topology setup **in a dedicated lab vhost** or via topology governance workflows. Sample queue names might already exist with different arguments; incompatible redeclaration returns `406 PRECONDITION_FAILED`.
- `x-queue-type=quorum` does not convert an existing classic queue with data into quorum; a migration plan is required.
- Quorum queues require a cluster with appropriate members/placement for node fault tolerance. A single-node lab is not proof of HA.
- `x-single-active-consumer=true` is declared **on the queue**, not toggled via policy on an old queue.
- Each `routingKey` must lead to **exactly one partition queue as designed**. Accidentally binding two queues to the same key duplicates events across two lanes.

### Why Choose a Direct Exchange?

Direct exchanges route by **exact routing key match**, making partition counts easy to audit and avoiding accidental wildcard matches. Topic exchanges can also work with explicit bindings, yet for fixed sharding, a direct exchange keeps the contract clearer.

RabbitMQ offers other broker-side hash routing plugins/exchanges, but you must verify **plugin installation, queue type/version support, distribution algorithm, and migration contracts**. Never let a plugin change silently move keys across queues mid-stream.

## 8. Java Client Publisher: Route by Key, Not by Event ID

An event should carry both **`eventId`** for deduplication and **`aggregateVersion`** for ordering:

```json
{
  "eventId": "evt-o125-v3",
  "aggregateType": "Order",
  "aggregateId": "order-125",
  "aggregateVersion": 3,
  "type": "OrderPacked",
  "schemaVersion": 1
}
```

**`aggregateVersion` must be allocated atomically per business aggregate rules**, such as optimistic locking with row version inside the same DB transaction. Never use client wall-clock time or millisecond timestamps as absolute order across multiple writers; clocks skew, events share timestamps, and transactions commit in an order different from object creation.

Example publish with publisher confirms:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;

public final class PartitionedOrderPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        OrderPartitionRouter router = new OrderPartitionRouter(8);
        String eventId = "evt-o125-v3";
        String orderId = "order-125";
        String routingKey = router.routingKey(orderId);
        String json = "{\"eventId\":\"" + eventId
                + "\",\"aggregateId\":\"" + orderId
                + "\",\"aggregateVersion\":3,\"type\":\"OrderPacked\"}";

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            // orders.by-key and all partition bindings are already provisioned.
            channel.confirmSelect();

            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                    .messageId(eventId)
                    .contentType("application/json")
                    .contentEncoding("UTF-8")
                    .deliveryMode(2)
                    .build();

            channel.basicPublish(
                    "orders.by-key",
                    routingKey,
                    true, // mandatory: detect unroutable
                    props,
                    json.getBytes(StandardCharsets.UTF_8));

            // Single-attempt demo; production needs return callback + outbox.
            channel.waitForConfirmsOrDie(5_000L);
            System.out.println("confirmed attempt, route key=" + routingKey);
        }
    }
}
```

This snippet intentionally **does not declare queues**; run `OrderPartitionTopology` first. `mandatory=true` without a return listener means **a publisher confirm ACK does not by itself prove the message routed to the right queue**. Production code must handle `basic.return` or correlated returns, persist attempts/outbox state, and distinguish `ACK, NACK, RETURNED, UNKNOWN`.

### Publisher Confirms Do Not Guarantee Business Order

Suppose the same `orderId` has V1 then V2, yet two publisher threads use two channels:

```text
Publisher A holds V1, slow network / unconfirmed.
Publisher B publishes V2 immediately; broker routes to partition queue.
Moments later Publisher A retries V1.

The queue may observe order: V2, V1.
The hash by orderId was right, yet queue entry order broke.
```

Hence **queue partitioning alone is not enough**; the next section addresses publish ordering.

## 9. Producers Must Serialize Events for the Same Aggregate

Start at the **event-creating transaction**. An Order aggregate should increment version atomically:

```text
Transaction T1:
  Read Order(version=0)
  Apply OrderCreated
  Persist Order(version=1)
  Insert outbox(orderId=125, version=1, eventId=evt-1)
  COMMIT

Transaction T2:
  Read Order(version=1)
  Apply PaymentAuthorized
  Persist Order(version=2)
  Insert outbox(orderId=125, version=2, eventId=evt-2)
  COMMIT
```

If two business transactions contend, the DB must use optimistic version checks, pessimistic locking, or equivalent serialization. **Version and outbox event must commit in the same transaction**, otherwise DB state could be V2 while the outbox holds only V1.

### `ORDER BY aggregateVersion` Alone Is Insufficient with Multiple Dispatchers

A query like `SELECT ... ORDER BY aggregate_version` sorts rows within a batch, yet if **two outbox workers claim the same partition/key independently**, worker B can publish V2 before worker A finishes publishing V1. `FOR UPDATE SKIP LOCKED` also fails to guarantee per-aggregate order when workers run concurrently and contend on locks.

Options:

| Producer Coordination Approach | Expected Guarantee | Trade-Off |
| --- | --- | --- |
| One dispatcher **per partition**, reading and sending sequentially | Easy to enforce entry order per partition | Head-of-line blocking across keys on the same shard |
| Per-aggregate sequencer/lease | At most one in-flight event per `aggregateId` | Complex lock/lease management and recovery |
| Transactional outbox + ordered log/CDC with key partition | Can preserve order along a properly configured stream | Requires understanding each tool's ordering and failover |
| Uncoordinated publishers merely hashing to the same queue | **Insufficient** if V1 before V2 must hold | Order can invert during retries/connection races |

A pragmatic rule for strict per-key order:

> For the same `aggregateId`, **do not send version k+1 until version k has valid publish evidence** (broker confirm ACK and routing verified), or enforce a **consumer sequence gate** preventing version k+1 from applying until k is resolved.

Events for **different** aggregates can be sent concurrently. If using one dispatcher per partition, keep batch/window sizes bounded and preserve commit order for events sharing a key.

### Why Must Publish `UNKNOWN` Cases Be Handled?

The publisher sends V1; the broker receives and stores it, yet the confirm drops on the network. If the dispatcher waits forever for the confirm, V2 stalls; if it sends V2 and arbitrarily retries V1 later, order can invert or duplicate. The right approach marks V1 as **UNKNOWN**, keeps it in the outbox, retries with **an unchanged `eventId`**, and relies on an idempotent/version-aware consumer.

A producer cannot use publisher confirms to prove the **consumer applied a version**. Whenever the contract requires sequential business effects, a **consumer sequence/version gate** must guard the final boundary.

## 10. Consumer: One Active and Sequential Processing per Partition

For each `orders.partition.NN`, ensure **only one business processing stream is allowed to apply new messages at a time**. Two patterns exist:

1. **One consumer registered per partition:** simple, though instance crashes require reliable restart/reconnect.
2. **Multiple registered consumers with Single Active Consumer:** RabbitMQ picks one active; others stay standby and take over if the active becomes unavailable. **SAC is a queue property**, declared via `x-single-active-consumer=true`.

```mermaid
flowchart TD
    E["orders.by-key / direct exchange"] --> Q3[("orders.partition.03 / SAC")]
    Q3 -->|"New deliveries"| A["Worker A / ACTIVE"]
    Q3 -.->|"Standby"| B["Worker B / WAITING"]
    Q3 -.->|"Standby"| C["Worker C / WAITING"]
    A --> DB[("Projection DB / version gate")]
    B -.->|"When A unavailable"| DB
    C -.->|"When promoted active"| DB
```

SAC restricts **which consumer receives new deliveries from a queue**; it is not a distributed lock across all side effects. If Worker A loses its AMQP connection while an old thread is still mid-DB transaction, the broker can promote B; **two processes can briefly run business code simultaneously**. Transaction version checks/fencing are required so only one valid outcome commits.

### Prefetch and Concurrency

| Configuration | Actual Effect | Sufficient for Strict Ordering? |
| --- | --- | --- |
| One consumer, `prefetch=1`, synchronous processing | One unacked delivery on consumer; sequential flow easy to reason about | Still **requires** ordered emission / version gate |
| One consumer, `prefetch=20`, synchronous processing | Multiple deliveries buffered in client | Workable, yet increases stuck-delivery and redelivery impact |
| One consumer, `prefetch=20`, callback submits to thread pool | Multiple jobs run concurrently | **Insufficient** because commit order can invert |
| Multiple competing consumers on the same queue | Broker distributes deliveries across instances | **Insufficient** even if each has `prefetch=1` |
| SAC, `prefetch=1`, single execution thread | One active receives new deliveries; standbys wait | Needs version gate for retries/producer races |
| SAC + multiple async tasks on active consumer | One active yet concurrent side effects | **Insufficient** without ordered executor/version gate |

**Consumer prefetch is not a publisher confirm window.** `basic.qos(1)` bounds unacked deliveries on the receiving side; publisher confirms manage delivery responsibility on the sending side.

### A Note on Ordering and ACK

If V1 finishes processing yet the connection drops before ACK, RabbitMQ can redeliver V1 before subsequent messages are processed. To make redelivery **produce no duplicate side effect**, consumers must store `eventId` alongside `lastAppliedVersion` in the DB, then ACK the duplicate delivery after confirming the business effect already committed.

If V2 arrives before V1, the consumer **must not silently ACK V2 as processed**. It must persist the gap state and recover V1 or apply a controlled skip policy.

## 11. Database Sequence Gate: The Final Line of Defense

Suppose each order has a projection in Billing:

```sql
CREATE TABLE order_projection (
    order_id             VARCHAR(100) PRIMARY KEY,
    last_applied_version BIGINT NOT NULL,
    status               VARCHAR(40) NOT NULL,
    updated_at           TIMESTAMP NOT NULL
);

CREATE TABLE processed_order_events (
    subscriber_name VARCHAR(100) NOT NULL,
    event_id        VARCHAR(100) NOT NULL,
    order_id        VARCHAR(100) NOT NULL,
    event_version   BIGINT NOT NULL,
    payload_hash    VARCHAR(128) NOT NULL,
    processed_at    TIMESTAMP NOT NULL,
    PRIMARY KEY (subscriber_name, event_id),
    UNIQUE (subscriber_name, order_id, event_version)
);
```

These illustrative constraints assume a contract where **each order/version has exactly one state-changing event at the subscriber**. If the business model emits multiple valid events sharing a version, use another `per-aggregate event sequence` or adapt the unique key accordingly. Do not copy this schema blindly across domains without defining version semantics.

### Processing Algorithm in **One Transaction**

```text
onEvent(eventId, orderId, incomingVersion, body):
    BEGIN DB TRANSACTION

    LOCK projection row for orderId
    read lastAppliedVersion

    if processed_order_events contains same eventId:
        verify payload/type/version compatibility
        COMMIT without repeating side effect
        return DUPLICATE_ALREADY_APPLIED

    if incomingVersion == lastAppliedVersion + 1:
        apply valid state transition
        update lastAppliedVersion = incomingVersion
        insert processed_order_events(eventId, orderId, version, hash)
        COMMIT
        return APPLIED

    if incomingVersion <= lastAppliedVersion:
        ROLLBACK
        raise CONFLICT_OR_UNKNOWN_OLD_EVENT
        // Do not blindly ACK an unknown event carrying an old version.

    if incomingVersion > lastAppliedVersion + 1:
        ROLLBACK
        raise VERSION_GAP(expected=lastAppliedVersion+1)
        // Do not apply V3 while V2 is still missing.

Consumer ACKs only after APPLIED or verified DUPLICATE_ALREADY_APPLIED.
```

**Row version locking/compare-and-set must be atomic.** Two workers reading `lastVersion=1` must never both succeed in updating to V2. DB transactions, unique constraints, and optimistic/pessimistic concurrency control must enforce this.

### Why Not Ignore All Events with Older Versions?

If an event arrives with `incomingVersion=2` when the DB is already at V5, there are two possibilities:

- It is a **redelivery** of the already-processed V2 event with a matching `eventId`/valid payload → safe to ACK.
- It is a **different, never-processed event** carrying version 2 due to a producer bug or bad replay → never silently discard it by claiming "older version gets ignored."

Cross-check **`eventId` + version + processed state**. If deduplication history was purged due to retention, use snapshot/reconciliation policies and clear evidence before treating a message as duplicate.

### State Updates Are Not Arbitrary Assignments

An order has valid transitions:

```text
CREATED -> PAID -> PACKED -> SHIPPED
                     |
                     -> CANCELLED (if contract allows)
```

Checking that version increases by one **does not replace** the business state machine. For instance, V3 having type `OrderCancelled` after the order already shipped may still be invalid despite contiguous versions. Sequence gates and domain validation must work together.

## 12. Java Client: Consumer Reading One Partition and ACKing After Commit

The example below illustrates a consumer for `orders.partition.03` only. In production, each partition queue has its worker, and the same program can take the partition name from deployment config. `OrderProjectionService` must implement the transaction/version gate from Section 11.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.util.concurrent.CountDownLatch;

public final class OrderedPartitionWorker {
    public record OrderEvent(
            String eventId,
            String aggregateId,
            long aggregateVersion,
            String type) {}

    public static void main(String[] args) throws Exception {
        String partitionQueue = args.length == 0
                ? "orders.partition.03" : args[0];
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        ObjectMapper mapper = new ObjectMapper();
        OrderProjectionService service = new OrderProjectionService();

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.basicQos(1);

            DeliverCallback callback = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                try {
                    OrderEvent event = mapper.readValue(
                            delivery.getBody(), OrderEvent.class);
                    // Synchronous: return only after transaction commits;
                    // APPLIED or verified duplicate => safe to ACK.
                    service.applyIfNextVersion(event);
                    channel.basicAck(tag, false);
                } catch (Exception failure) {
                    // Strict order: never ACK and skip a failing version,
                    // never continuously NACK-requeue creating a hot loop.
                    System.err.println(
                            "Partition requires intervention: " +
                            partitionQueue + " / " +
                            failure.getClass().getSimpleName());

                    // Demo: abort channel so unacked delivery can
                    // redeliver after recovery. Do not ACK old tag.
                    channel.abort();
                }
            };

            channel.basicConsume(
                    partitionQueue, false, callback,
                    tag -> System.out.println("Cancelled: " + tag));

            System.out.println("Listening partition " + partitionQueue);
            new CountDownLatch(1).await();
        }
    }
}
```

This is a **structural example** requiring Jackson and an application-implemented `OrderProjectionService` (including DB transactions and version/conflict exceptions). The code uses Java 17+ for `record`. Calling `channel.abort()` simulates **fail-fast on one consumer/channel**, not a complete production policy: if a standby SAC consumer takes over immediately and hits the same gap, churn can result. Production needs a **control plane that pauses the entire partition**, alerts, and reconciles the missing version before letting another consumer proceed.

**Key takeaway:** upon receiving V3 while DB is at V1, never write V3 and ACK "success." Stop processing the partition, trace V2 in producer outbox/retry/DLQ or source data, verify the emission path, and execute a controlled replay/skip decision. Every subsequent redelivery must pass version validation.

### Graceful Shutdown and Consumer Failover

During deployment, stop accepting new deliveries, let in-flight transactions finish within a reasonable shutdown grace period, ACK after commit, and close the channel. On process crash or sudden TCP loss, the broker detects connection drop via TCP/heartbeat and requeues unacked deliveries per queue semantics. **Never promise instant failover or exactly-once.**

With quorum queues, losing majority quorum means standby consumers cannot resolve queue unavailability either. SAC selects the active consumer; quorum replication protects queue data availability. Both goals must be designed and monitored separately.

## 13. Spring AMQP: One Sequential Listener per Partition

Spring AMQP can use `QueueBuilder` to declare durable SAC queues:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PartitionThreeTopology {
    @Bean
    DirectExchange ordersByKeyExchange() {
        return new DirectExchange("orders.by-key", true, false);
    }

    @Bean
    Queue ordersPartitionThree() {
        return QueueBuilder.durable("orders.partition.03")
                .quorum()
                .withArgument("x-single-active-consumer", true)
                .build();
    }

    @Bean
    Binding partitionThreeBinding(
            DirectExchange ordersByKeyExchange, Queue ordersPartitionThree) {
        return BindingBuilder.bind(ordersPartitionThree)
                .to(ordersByKeyExchange)
                .with("orders.p03");
    }
}
```

This example declares **one partition** for readability. For 8 partitions, topology management must create all 8 matching queues/bindings **from one consistent config**, preventing services from declaring mismatched queue types or arguments. `RabbitAdmin` can auto-provision beans when configured, yet redeclaring an existing queue incompatibly closes the channel with `406 PRECONDITION_FAILED`.

### Synchronous Spring Listener

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 1
```

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public final class PartitionThreeListener {
    private final OrderProjectionService service;

    public PartitionThreeListener(OrderProjectionService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = "orders.partition.03",
            concurrency = "1",
            ackMode = "AUTO")
    public void handle(OrderEvent event) {
        // Do not fire-and-forget to a thread pool.
        // Service transaction commits before method returns.
        service.applyIfNextVersion(event);
    }
}
```

`OrderEvent` and `OrderProjectionService` are business types/classes to be defined in your project, paired with an appropriate JSON/schema message converter. **Spring acknowledge mode AUTO** normally causes the container to send ACK after the listener returns cleanly; it is **completely different from AMQP `autoAck=true`** (no-ack), which considers delivery settled immediately upon broker send.

**Pitfall to avoid:** if the listener throws `VersionGapException` and the default error handler continuously requeues, a hot retry loop occurs; if `defaultRequeueRejected=false` sends it to DLQ and lets V4 proceed, order breaks. For strict order, your error strategy must **pause the partition + alert + reconcile**, not use a generic retry setting and assume order was preserved.

### Do Multiple Spring Pods Keep One Active Consumer?

If three pods run `@RabbitListener(queues="orders.partition.03")` on a queue **without SAC**, three competing consumers share the queue concurrently. With **SAC**, only one active consumer receives new deliveries from that queue (others stay standby), yet error handling, channel restarts, and DB version gates remain essential.

Raising `concurrency` on a SAC queue **does not add active consumers** as in competing-consumer mode. To increase throughput while preserving per-key ordering, **increase partition count** via a proper migration plan, or optimize processing latency and key balance—not by raising concurrency on one queue.

## 14. RabbitMQ FIFO Properties and Real-World Exceptions

RabbitMQ normally enqueues/delivers messages in deterministic order within a queue when standard conditions hold. However, a solution guaranteeing **business ordering** must keep these cases distinct:

| Case | Effect on Observed Order |
| --- | --- |
| One publisher, one channel, sequential publish | Easy to preserve publish order along that path |
| Two publishers/channels emitting for the same aggregate | Broker may receive V2 before V1 without coordination |
| Multiple consumers on the same queue | Deliveries can be processed/ACKed out of order |
| Consumer prefetch > 1 with async processing | Can commit V2 before V1 |
| Message priority | Higher-priority messages can jump ahead of waiting ones, not pure FIFO |
| NACK/requeue/connection close | Messages may redeliver and observed position/order changes |
| Retry via separate TTL/DLX queue | Events return after later versions were already delivered |
| Publisher retry on UNKNOWN | Same event may appear multiple times or an older version arrives late |
| Quorum leader failover | Interrupts delivery/confirms and triggers replay; not exactly-once business commit |
| Queue purge/delete/TTL/overflow | A version can vanish, creating a permanent gap without a replay source |

**Do not use message priority to order by version.** The `priority` header/property expresses queue dispatch preference, not `aggregateVersion`. A V5 with higher priority than V4 **cannot be treated as valid business order** simply because the broker delivered it earlier.

### If a Retry Queue Must Be Used

A common topology is:

```mermaid
flowchart LR
    E["orders.by-key"] --> Q[("orders.partition.03")]
    Q -->|"V2 fails"| R[("Retry / delayed queue")]
    R -->|"Returns after 30s"| Q
    Q -->|"While V2 waits"| NEXT["V3, V4 can still arrive"]
```

If the consumer ACKs/NACKs V2 out of the main queue and proceeds to V3, strict ordering is already compromised. **A delay queue does not hold a "reserved slot" in the original queue for V2.**

Handling approaches depending on contract:

- **Strict:** stop the partition until V2 is processed or marked skipped by a durable decision; do not apply V3.
- **Version gate:** allow V3 to be delivered yet refuse to commit while the DB lacks V2, moving V3 to a non-hot-loop hold/reconcile path.
- **Relaxed:** if events are commutative or support safe snapshot/version merging, allow out-of-order processing under proven rules; do not call this strict FIFO.

If V2 lands in a DLQ due to malformed schema, **never treat "V2 was DLQed" as equivalent to V2 applying successfully**. You need a workflow to replay, repair data, or approve an audited skip with corresponding version state updates.

## 15. State Machine Model and Safe Gap Handling

Typical states for an aggregate subscription:

```mermaid
stateDiagram-v2
    [*] --> READY
    READY --> APPLIED: Receive expectedVersion
    APPLIED --> READY: COMMIT + ACK
    READY --> DUPLICATE: eventId already processed
    DUPLICATE --> READY: ACK without side effect
    READY --> BLOCKED: Receive version > expected
    READY --> BLOCKED: Invalid data / version conflict
    BLOCKED --> RECONCILE: Check outbox / DLQ / source
    RECONCILE --> READY: Controlled replay/correction
    RECONCILE --> BLOCKED: Not yet recovered
```

Database **invariant**:

```text
For each (subscriber, aggregateId):
    lastAppliedVersion advances only on valid versions.
    No two distinct commits share the same eventId.
    Version k+1 never applies while mandatory version k is missing,
    unless the contract specifies explicit skip/merge rules.
```

You usually do not need to hold an infinite distributed lock per aggregate. DB row versions, unique event keys, and transactions already provide strong protection when side effects live in the same DB. If side effects hit external HTTP/payment services, you need an idempotency key or fencing token honored by the target contract; **RabbitMQ SAC does not stop in-flight requests from an old process**.

## 16. Choosing Partition Count and Load Balancing

Partition count sets the **maximum queue-level parallelism** under one active worker per partition. With 8 partitions and sequential workers, architecturally at most **8 consumer threads can apply business events concurrently**—never 8 threads for **one order**.

An initial estimate:

\[
N_{\text{needed}} \gtrsim
\left\lceil \frac{\lambda_{\text{input}}\times T_{\text{avg processing}}}
{\rho_{\text{target}}} \right\rceil
\]

where:

- `\lambda_{\text{input}}`: events/second.
- `T_{\text{avg processing}}`: seconds/event when processed sequentially on a partition.
- `\rho_{\text{target}}`: target utilization of one worker, e.g. `0.70` to leave headroom for load spikes.
- `N`: number of partitions/active workers to consider.

Example workload: **160 events/s**, average **20 ms = 0.020 s** per event, target utilization `0.70`:

\[
\frac{160\times 0.020}{0.70}
\approx 4.57
\]

You can start testing with **8 partitions**, then benchmark p95/p99 latency, inter-partition skew, queue depth, and DB bottlenecks. The formula only estimates average throughput; it **ignores key distribution skew, message sizes, retries, quorum replication, or hot keys**.

### One Busy Partition Does Not Change Average System Input

If 80% of messages belong to a single `accountId` routed sequentially to one partition, scaling from 8 to 64 partitions **will not split that account's traffic across 64 threads**. It still must process sequentially per contract.

| Phenomenon | Impact | Mitigation |
| --- | --- | --- |
| **Hot key**: one account emits excessive events | One partition/aggregate becomes a bottleneck | Optimize business logic, safe batching, change key granularity if contract permits |
| **Hash skew**: several busy keys land in one partition | Some queues build high backlog while others stay empty | Increase partitions with migration, measure real distribution |
| **Head-of-line blocking** | One slow message blocks the partition, delaying unrelated keys | Downstream timeouts, smaller steps, separate workload classes |
| **Slow quorum replication** | Publisher confirm and consume latencies rise | Measure disk/network/leader, inspect cluster sizing |
| **DB hot row** | All messages for same key contend on DB lock | Optimize transactions, shift to aggregation/snapshot model if suitable |
| **Poison message** | Subsequent events for same key halt; strict queue may stall whole shard | Per-key quarantine/reconciliation, clear pause/resume plan |

### Considerations on Queue Count

Never create one queue **per order** in systems with millions of orders: queue, binding, consumer, metadata, and operational costs explode. **Hashing into a finite set of queues** is usually sensible. The trade-off is multiple keys sharing a worker and head-of-line risk.

If workloads are truly independent per account/order, partition count can be a multiple of running workers for even assignment. However, **more queues are not always better**: quorum replication, binding counts, channel/consumer management, and monitoring all consume resources.

## 17. Scaling from 8 to 16 Partitions: Changing Hashing Is a Migration

Suppose:

```text
Before migration:
  partition = hash(orderId) mod 8

After migration:
  partition = hash(orderId) mod 16
```

Many orders will route to different queues. While old and new publisher versions coexist during a rolling deployment, this can occur:

```text
Old publisher: Order-125 V10 -> orders.partition.03
New publisher: Order-125 V11 -> orders.partition.11

Two queues have separate active consumers.
If V11 commits before V10 => per-orderId order breaks.
```

**Never just edit `PARTITION_COUNT=16` and rolling-restart all pods.** An order-preserving migration requires a controlled handoff boundary.

### Acceptable Short-Pause Migration Plan

1. **Provision new topology** `orders.v2.by-key` and `orders.v2.partition.00..15` without touching queues holding messages; verify bindings, permissions, queue types, and resource capacity.
2. **Freeze or pause new ordered publishing** (events continue committing to the outbox) and record the transition watermark/epoch.
3. **Wait for v1 to drain** published events to a consistent point, including in-flight confirms, consumer ACKs/business commits, retries/DLQs, and any gap events needing reconciliation. `Ready=0` **is not enough** if Unacked deliveries or outbox UNKNOWN entries remain.
4. **Reconcile final versions** of active aggregates against the source of truth; clear outstanding gaps/quarantines.
5. **Atomically switch dispatch config** to `routingVersion=2` with the new partition count and hash contract; publishers must never emit the same aggregate on v1 and v2 simultaneously.
6. **Resume dispatching** from the outbox at the recorded checkpoint. V2 consumers continue from `lastAppliedVersion` stored in the DB.
7. **Monitor post-cutover metrics**: gaps, late duplicates, queue backlogs, outbox lag, and any stale software still connected.

This causes a brief pause on the emission path yet is easy to verify. It requires no deletion of old queue data and no intentional message loss.

### Zero-Downtime Migration: Requires an Ownership/Fencing Protocol

For systems that cannot pause, plan per-key migration using a mapping/`routingVersion` table and **leases/epochs**:

```text
aggregate_partition_ownership:
  aggregateId
  routingVersion
  targetPartition
  epoch
  lastDispatchedVersion
  lastCommittedVersion
  migrationState
```

Only a dispatcher holding a **valid epoch** may emit events for an aggregate; consumers validate version/epoch upon applying; per-aggregate cutover occurs only after locking or fencing the old path. **This is a distributed coordination problem**, requiring dedicated design and testing rather than being solved by direct exchanges or SAC alone.

### Does Consistent Hashing Eliminate Rebalancing Issues?

Consistent hashing / rendezvous hashing **reduces the fraction of keys moving shards** when changing the partition set compared to `hash mod N`, yet does not make migration "invisible." Any moved key still risks having messages in **both old and new queues** unless draining/fencing is performed. You must also keep the algorithm, exact partition set, weights, and version identical across all publishers.

## 18. Reliable Delivery Path to Prevent Gaps from Lost Events

If event V2 is lost before entering the queue, a consumer receiving V3 detects a gap and halts. Reduce that likelihood across every hop:

| Boundary | Mechanism | What Remains Unguaranteed |
| --- | --- | --- |
| Order DB → outbox | **Transactional outbox** committed with DB state | Does not mean the event reached RabbitMQ immediately |
| Outbox → exchange | **Publisher confirms**, UNKNOWN state, and retries | Confirm ACK does not equal consumer commit |
| Exchange → partition queue | Direct bindings, `mandatory=true`, and return callback | Mandatory proves at least one target queue matched, not necessarily the right one if topology is wrong |
| Queue storage | Durable queues/persistent messages; quorum for replication | Cannot save data purged, expired, or falsely ACKed |
| Queue → consumer | Manual/container-managed ACK, bounded prefetch, SAC for failover | Redeliveries can still happen |
| Consumer → DB | Transactional version gate, unique processed-event key | Does not automatically protect external API side effects |
| Permanent failures | DLQ/quarantine + pause/reconcile | DLQ does not mean the version was applied |

**Publisher confirmations are not a concurrency-ordering tool across multiple publishers.** They show the broker acknowledged the publish attempt. If an outbox dispatcher has multiple outstanding events for the same aggregate, code must still control emit order and consumers must enforce version guards.

### Example: Publish V2 with `UNKNOWN` Confirm

```mermaid
sequenceDiagram
    participant O as Outbox
    participant P as Publisher
    participant Q as Partition queue
    participant C as Ordered consumer
    participant DB as Projection DB
    O->>P: Event V2, eventId=evt-v2
    P->>Q: basic.publish(V2)
    Q--xP: Confirm lost due to connection error
    Note over P: UNKNOWN does not mean unsent
    P->>Q: Retry V2 with same eventId
    Q->>C: Deliver V2 (first attempt)
    C->>DB: COMMIT version 2 + processed(evt-v2)
    C-->>Q: basic.ack
    Q->>C: Deliver V2 (retry attempt)
    C->>DB: Sees evt-v2 already processed
    C-->>Q: basic.ack without new side effect
```

When a version is republished, duplicate messages can appear before or after later versions in the queue. **Ensuring the application does not apply it twice** is the job of consumer idempotency/version gates.

## 19. Long-Running Tasks and Risk of Blocking the Entire Partition

If a consumer runs a 30-minute video render on `orders.partition.03`, all messages for other orders sharing that partition must wait. If acknowledgement timeout is active for that queue type/version, a delivery unacked for too long can even be reclaimed; another worker picks it up while the old worker has not stopped its side effects.

Raising prefetch from 1 to 100 is not always the answer, as it can invert commit order. Consider:

- **Decouple job-initiation commands from background tasks**: persist the job to a durable job store and ACK after commit, letting separate workers run with checkpoints/leases/fencing.
- **Smaller steps**: each event describes a short, transactional step with a clear state transition, ACKing once persisted.
- **Choose a narrower serialization key if business logic permits**: e.g., per `documentId` rather than whole `tenantId`, after auditing cross-entity dependencies.
- **Explicit downstream timeouts**: prevent an unbounded HTTP call from stalling the entire partition.
- **Separate queues for heavy workloads**: do not mix multi-hour batch jobs with low-latency status updates unless they truly share an ordering domain.

If one aggregate strictly requires total ordering and one step takes hours, no RabbitMQ trick allows arbitrary parallelism while keeping commit order without business-layer coordination.

## 20. Ordering Observability: Look Beyond Queue Depth

Essential metrics and evidence:

| Metric/Signal | Meaning | When Abnormal |
| --- | --- | --- |
| `partition_queue_ready{partition}` | Backlog awaiting delivery | Slow consumer throughput or hot shard |
| `partition_queue_unacked{partition}` | Deliveries awaiting ACK | Prefetch/slow worker; stuck ACKs |
| `partition_active_consumer{partition}` | Whether partition has an active SAC consumer | Standby/failover error, queue unavailable |
| `aggregate_version_gap_total` | Count of received versions > expected | Producer disorder, lost event, bad replay |
| `aggregate_version_conflict_total` | Event/version mismatches history | Invalid duplicate or producer bug |
| `aggregate_duplicate_delivery_total` | Already-processed event ID redelivered | Lost ACK, publisher retry, failover |
| `aggregate_out_of_order_commit_total` | Commits violating version rule | **Must be 0** if strict contract and gate work |
| `partition_processing_seconds` p95/p99 | Shard message processing duration | DB/API bottleneck, head-of-line blocking |
| `partition_oldest_message_age` | Age of oldest backlog in shard | A partition blocked for a long time |
| `producer_outbox_oldest_age` | Source events not yet emitted/confirmed | Ordering dispatcher stuck or broker failure |
| `partition_mapping_version` | Active routing version on publishers | Config drift during rolling migration |
| `retry_or_dlq_pending_by_partition` | Failed events awaiting recovery | V2 gap blocking V3/V4 progress |

These metric names are **application suggestions**, not all natively exposed by RabbitMQ. RabbitMQ Management/Prometheus provides queue depth, publish/consume rates, consumer/connection state, and broker resources; **commit order per `aggregateId` must be measured via business state**.

### Two Sample SLIs

**In-order processing rate at the system of record:**

\[
\operatorname{orderingCompliance}
= 1 - \frac{\#\text{invalid version commits}}
{\#\text{all business commits for ordered aggregates}}
\]

Under a strict contract, `invalid version commits` must be 0 within the guarded transaction scope. If the system lacks audit logs or version checks, reporting 0 merely from **lack of measurement** is not proof of success.

**Open gap age:**

```text
order-125: lastAppliedVersion=7
receivedVersion=9
expectedVersion=8
gapDetectedAt=10:00:00Z
currentTime=10:05:00Z
gapAge=5 minutes
```

Gap age detects **a blocked partition** even while the broker looks healthy and other queues maintain normal throughput.

### Do Not Use `aggregateId` as a Metric Label

With millions of `orderId`s, never attach each ID as a Prometheus/metric backend label; cardinality explodes and sensitive data may leak. Record `eventId`/`aggregateId` in access-controlled logs/traces/reconciliation tables, and keep metric labels low-cardinality: `partition`, `service`, `eventType`, `result`, `routingVersion`.

## 21. Runbook: Receiving V5 While the Database Is Still at V3

Suppose the listener on `orders.partition.03` reads `order-125 V5` while the DB holds V3:

1. **Pause applying** V5 for the aggregate/partition per strict policy; do not ACK V5 as a business success.
2. **Gather DB evidence**: `lastAppliedVersion`, processed-event IDs, and transaction/version logs.
3. **Locate V4 at the producer**: Did the Order DB commit V4? Is there an outbox row for V4? What is its confirm/return/UNKNOWN status?
4. **Check routing**: hash function, key normalization, routing version, exchange, bindings, vhost. V4 might have routed to another queue due to config drift.
5. **Check queues and retries**: `messages_ready`, `messages_unacknowledged`, consumer status, DLQ/retry queues, and TTL/delivery limits. V4 may be waiting or dead-lettered.
6. **Check producer ordering**: did multiple outbox dispatchers/channels emit V5 before V4? Was V4 retried after V5?
7. **Assess blast radius**: does the queue use SAC? Is another consumer still taking V6/V7 and widening the gap?
8. **Recover V4 cleanly** from the authoritative source with matching event ID and version, after confirming idempotency and replay order.
9. **Verify DB reaches V4 then V5**, not merely that queue Ready dropped. If V4 cannot be recovered, execute an audited skip/correction decision under clear business rules.
10. **Resume the partition**, monitoring gap age, duplicate attempts, backlog drain, and customer outcomes.

### Broker Inspection Commands

```bash
# Vhost / is an example only; replace with your real vhost.
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_bindings -p / source_name destination_name destination_kind routing_key

# Inspect the 8 queues and their consumers, ready, and unacked counts.
rabbitmqctl list_queues -p / name type arguments consumers messages_ready messages_unacknowledged

# Inspect consumer registrations, connections, and cluster status.
rabbitmqctl list_consumers -p /
rabbitmqctl list_connections name state channels
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Column names and CLI syntax vary by RabbitMQ release; consult the running version's help docs. Never `purge` or delete queues holding production backlog just to "resolve" a gap.

## 22. Architecture Selection Table by Requirement

| Requirement | Approach | Notes |
| --- | --- | --- |
| Independent jobs, high throughput | Standard competing consumers | No commit order commitment |
| Ordering per `orderId` | Stable hash → partition queues → 1 active/partition → DB version gate | Each order hits only one shard at a time |
| 1 active consumer + standby | SAC queue | Needs idempotency on failover |
| Node-fault-tolerant queues | Quorum queues where appropriate | Does not replace version gates; availability depends on majority |
| Both audit and billing need all events | Two **queue groups** bound to exchange, each sharded independently | Each subscriber keeps its own ordering/dedup |
| One ultra-hot account | Optimize aggregate processing or adjust domain partitioning contract | Cannot break the invariant and still claim strict order |
| Retry V2 without letting V3 overtake | Pause/gap reconciliation or workflow sequencing | DLX/delay does not hold queue slots |
| Scale 8 → 16 partitions | Versioned routing + drain/fence + reconciliation | Live-changing `N` directly can invert order |
| Multi-hour tasks with fast status updates | Durable job handoff + ordered state machine | Never hold one delivery unacked indefinitely |
| System-wide absolute total order | Re-evaluate global transaction/log sequencing | Multiple independent queues do not create global order |

## 23. Practice Labs

### Lab A — Comparing Competing Consumers vs. Single Active

1. In a lab vhost, create queue `ordering.lab` and publish events V1..V20 for the same key.
2. Run two independent consumers with different processing latencies.
3. Record **delivery** order and **DB commit** order, not just console print order.
4. Enable single-active mode (creating a new SAC queue if needed), `prefetch=1`, and synchronous handling.
5. Compare outcomes; explain why even SAC still needs a version gate after retries/failover.

### Lab B — Testing the Hash Function

1. Implement `OrderPartitionRouter` with `partitionCount=8`.
2. Generate at least 1,000 synthetic order IDs.
3. Run the same test vectors repeatedly and across multiple services/languages if available.
4. Prove the **same key always yields the same queue**; test case sensitivity, UTF-8, whitespace, and tenant keys.
5. Measure key distribution across the 8 partitions; never assume uniform distribution for skewed workloads.

### Lab C — Two Publisher Channels Emitting V2 Before V1

1. Insert V1 and V2 for an order into the outbox with distinct event IDs and versions.
2. Run two publisher workers; intentionally delay V1 in the lab so V2 publishes first.
3. Verify both events route into the **same partition queue**.
4. Observe the consumer sequence gate **refusing to commit V2 before V1**.
5. Add a per-key dispatcher so V1 processes cleanly before V2.

### Lab D — Lost ACK and Redelivered Event

1. Consumer receives V3 and commits to DB along with the processed-event marker.
2. Sever the channel/connection **before the broker receives the ACK** in the test environment.
3. Let another consumer or standby SAC receive the redelivery.
4. Verify no duplicate effect occurs and `lastAppliedVersion` stays accurate.
5. Document that duplicate delivery does not equal duplicate business effect.

### Lab E — Retrying V2 While V3 Waits

1. Generate V1, V2, V3; force V2 to fail transiently.
2. Route V2 to a delayed retry queue while V3 can still reach the consumer.
3. Verify the version gate **refuses to apply V3** while V2 is uncommitted.
4. Implement pause/reconciliation, recover V2, and then apply V3.
5. Contrast with ACKing V2 and letting V3 apply unchecked; document the risk.

### Lab F — Quorum + SAC Failover

1. Create a fresh SAC-enabled partition quorum queue on a suitable lab cluster.
2. Register two consumers on the same partition, verifying only one is active.
3. Publish events for two order IDs; observe concurrency across different partitions.
4. Stop the active connection while holding an unacked delivery; verify redelivery and version gate.
5. Test queue availability during a single-node failure within permitted lab scope; never induce production failover.

### Lab G — Hot Keys and Head-of-Line Blocking

1. Generate 1,000 events for one `orderId` and 1,000 events spread across many orders.
2. Intentionally slow down processing for the hot key.
3. Measure p95/p99 latency, per-partition backlog, and completion times of unrelated keys sharing that shard.
4. Increase partitions in a test environment **with a fresh topology**; compare outcomes without breaking per-key order.

### Lab H — Routing Version Migration

1. Use `N=4` to write 100 events across multiple aggregates.
2. Design version 2 with `N=8` and distinct exchange/queue names.
3. Pause the outbox dispatcher, drain and reconcile v1, then cut over to v2.
4. Publish more events for the same aggregate IDs, confirming `lastAppliedVersion` has no inversions or gaps.
5. Simulate an **incorrect** rolling migration in the lab to demonstrate the risk of one key entering both queues.

### Lab I — Mandatory Returns and Routing Drift

1. Omit one binding in the lab topology.
2. Publish with `mandatory=true` and publisher confirms.
3. Observe `basic.return` alongside confirm ACK behavior.
4. Restore the binding and retry with the **same event ID**, without creating a new unrecognized event.
5. Verify the consumer version gate restores order.

### Lab J — Snapshot/Correction on Permanently Missing Events

1. Simulate missing V4 after the producer outbox retention for V4 expired.
2. Verify whether the system of record can supply a reliable snapshot/version.
3. Design an **explicitly contracted correction/snapshot event** rather than fabricating fake V4 evidence.
4. Advance `lastAppliedVersion` only after a verified, audited transaction.
5. Mark subsequent events eligible to proceed; log full skip justification and impact.

## 24. Self-Test Questions

1. How does "correct order" inside RabbitMQ differ from "correct commit order"?
2. Why can competing consumers on one queue commit V2 before V1 even if M1 delivered before M2?
3. Does one consumer with `prefetch=10` dispatching to a thread pool guarantee commit order?
4. If all events for one order must run sequentially, should you hash `orderId` or `eventId`?
5. Does a direct exchange with the same routing key guarantee V1 is published before V2?
6. Why is key normalization and a cross-language stable hash definition necessary?
7. What happens if `hash(key) mod 8` changes to `hash(key) mod 16` while old and new publishers both run?
8. Why is `x-single-active-consumer` a queue property rather than a business distributed lock?
9. When an active consumer loses its connection after DB commit but before ACK, can the message redeliver?
10. What should a sequence gate do upon receiving V5 while `lastAppliedVersion` is still 3?
11. Should an old-version event be blindly ACKed without verifying its `eventId` was processed?
12. Why must the processed-event marker commit in the same transaction as the business update?
13. How do optimistic locking and unique constraints stop two workers from both committing version 2?
14. If V2 goes to a TTL retry queue, can V3 overtake it?
15. Does message priority represent aggregate version?
16. Does a publisher confirm ACK prove the consumer committed in order?
17. How do multiple orders sharing a shard cause head-of-line blocking?
18. Does adding partitions always fix a hot key generating 80% of traffic?
19. How does losing quorum majority differ from a SAC active consumer leaving a queue?
20. When migrating partition count, what states besides `messages_ready` must be drained/reconciled?
21. Why must `eventId` stay unchanged when a publisher retries an `UNKNOWN` attempt?
22. When an external API cannot join a DB transaction, what prevents duplicate side effects after failover?
23. Which metrics prove **business commits** did not invert order, rather than just queue depth?
24. When is out-of-order processing acceptable via merge/commutative operations?

## 25. References

- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue ordering, queue lifecycle, and routing/delivery characteristics.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, Single Active Consumer, failover, and active selection limits.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, manual ACK, redelivery, and publisher confirms.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): direct/topic/fanout exchanges, bindings, and routing.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication/consensus, single-active consumers, delivery/retries, and guarantee boundaries.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter routing and retry risks.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network failures, publisher/consumer recovery, and at-least-once semantics.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channels, threading, automatic recovery, and consumer code.
- [Spring AMQP — Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): `@RabbitListener`, containers, concurrency, and acknowledgements.

## 26. Key Takeaways

**Preserving per-key business order via queue partitioning means events sharing an `aggregateId` travel through a single sequential lane, while distinct aggregates process concurrently across different partitions.** The first step is routing via **stable `hash(key)` → direct exchange → partition queue**, followed by **one active consumer + synchronous processing + small prefetch** per partition.

However, **hashing properly is only a necessary condition**. Producers must persist and emit events per aggregate in valid `version` order, while consumers must **verify version and `eventId` inside the same transaction as the business effect**. Publisher confirms, quorum queues, SAC, and consumer ACKs improve reliability at distinct layers yet **do not automatically yield exactly-once or strict commit order** across retries, redeliveries, and failovers.

When V3 arrives before V2, never silently process or ACK and ignore it: you need **sequence gates, pause/reconciliation, and reliable replay sources**. When changing partition counts, treat it as a **migration with drain/epoch/fencing**, not changing a constant. Combined with metrics on version gaps, duplicate effects, per-shard lag, and hot keys, this forms the foundation for a RabbitMQ system that scales throughput while safeguarding the order of critical business state transitions.
