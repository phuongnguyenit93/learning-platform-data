# Distinguishing Non-Replicated Classic Queues from Quorum Queues and Streams

## Lesson Objectives

After this lesson, you will be able to:

1. Explain why **three RabbitMQ nodes in the same cluster** does not mean every queue has three copies of each message.
2. Distinguish **non-replicated classic queues**, **majority-consensus quorum queues**, and **append-only log streams** across storage, reading, acknowledgement, and recovery models.
3. Calculate how many active replicas a quorum queue/stream needs to continue serving during node loss or network partitions.
4. Select the right queue type for background tasks, critical transactions, event replay, fan-out, RPC replies, or temporary queues.
5. Declare all three resource types using RabbitMQ Java Client or Spring AMQP and understand why `x-queue-type` on a populated queue cannot be changed via policy.
6. Test broker restarts, leader loss, majority loss, publisher confirms, consumer ACKs, and stream replay in a three-node lab cluster.
7. Identify remaining risks: duplicate delivery, DLX not being guaranteed by default, stream retention, connecting to replicas, disk failures, and migration strategies.

This lesson belongs to the **Clustering and Availability** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. The module builds asynchronous messaging systems using exchanges, queues, bindings, and routing via Java/Spring AMQP; while practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations. When moving from a single RabbitMQ node to a cluster, **queue type** largely determines message durability and continued availability when nodes fail.

> **Version context:** This document compares RabbitMQ **4.x** as of November 2026. **Classic queue mirroring was removed in RabbitMQ 4.0.** Older 3.x releases supported mirrored classic queues, but new systems should never be designed around that legacy mechanism. Features specific to RabbitMQ 4.3/4.4 are marked with their version.

## 1. Clustering Does Not Mean Messages Are Replicated

A RabbitMQ cluster lets multiple nodes provide a shared messaging environment: vhost, exchange, queue, and binding metadata are shared via clustering, and a client can connect to one node to interact with a queue residing on another node.

However, **shared metadata does not mean each queue's data is replicated**. Copy count depends on queue type and member placement.

Suppose a cluster has three nodes A, B, C; exchange `orders.events.x` receives message `OrderCreated`.

~~~mermaid
flowchart TB
    P["Producer"] --> A["RabbitMQ node A"]
    A --- B["RabbitMQ node B"]
    B --- C["RabbitMQ node C"]
    C --- A
    A --> X{"orders.events.x"}
    X --> CQ[("orders.classic.q<br/>data only on node A")]
    X --> QQ[("orders.quorum.q<br/>replicas A + B + C")]
    X --> SQ[("orders.stream<br/>log replicas A + B + C")]
~~~

The diagram illustrates **one possible leader/replica placement**, not a guarantee that every resource puts its leader on A or that every three-node cluster always picks three replicas. Always **verify actual membership** after declaration.

When node A fails:

- **Classic queue storing data on A:** the queue may become **unavailable** even while nodes B/C stay up. If A's disk data remains intact and node A returns, the queue may recover. If A's storage is permanently lost, messages stored only on A are at risk of loss.
- **Quorum queue with members A, B, C:** if B and C stay online and reachable, **2/3** is a majority; RabbitMQ can elect a new leader and resume operations after failover time.
- **Stream with replicas A, B, C:** if majority and replica conditions hold, the stream continues reading/writing via a new leader; records **are not deleted simply because one consumer read them**.

**Conclusion:** the cluster is infrastructure, whereas **replication + quorum + client recovery** produce the desired data availability.

## 2. Quick Decision Comparison Table

| Criterion | **Non-replicated** classic queue | Quorum queue | Stream |
| --- | --- | --- | --- |
| Model | FIFO queue for general workloads | **Replicated queue** with leader and followers via Raft | **Replicated append-only log** |
| Data replica count | **One** node owns queue data | Multiple members, default max 3 depending on cluster | Multiple replicas, tuned via stream replication configuration |
| Loss of data/leader node | Classic queue has no follower to take over | Can elect a new leader while majority remains | Can elect a new leader while majority remains |
| Consumption style | **Destructive consumption:** ACK completes and removes message from queue | **Destructive consumption:** ACK completes and removes from logical queue | **Non-destructive:** offset-based reads; ACK does not delete log |
| One event, multiple independent consumers | Typically needs **multiple queues** and bindings | Typically needs **multiple queues** and bindings | Multiple groups/consumers read **the same stream** |
| Replay already-ACKed messages | No native replay after removal | No native replay after removal | **Yes**, while retained within retention window |
| Durable / transient | Can be durable or transient | **Always durable**; non-exclusive | **Always durable**; non-exclusive |
| Message TTL | Supported | Supported | Does not use queue-style message TTL; uses **retention** |
| DLX / poison handling | DLX; no quorum-style broker poison limit | DLX, delivery limit, optional **at-least-once dead-lettering** | No traditional DLX; requires error stream/application handling |
| Priority | Classic priority queue via `x-max-priority` | Supports priority; 4.3+ offers **32 levels (0–31)** | No message priority |
| Server-named/exclusive temporary queues | **Suitable** | Unsuitable / exclusive unsupported | Unsuitable / exclusive unsupported |
| Very large backlogs, fan-out, analytics/replay | Suboptimal for large backlogs | Suited for critical work queues; huge backlogs can hurt | Better suited for **large logs and replay** |
| Cost | Low replication overhead | Replication/consensus and disk I/O | Replication + storing events until retention cleans up |
| Suggested use cases | RPC replies, ephemeral work, regenerable data | Orders, payments, work requiring HA and ACK | Event sourcing, audit/replay, multi-system readers |

**There is no "absolute best queue type."** Classic minimizes overhead for regenerable data; quorum prioritizes **work-queue** safety; streams prioritize **logs and replayability**. One system can use all three in the same vhost.

## 3. Classic Queue: Durable, Not Automatically Replicated

### 3.1. Message Lifecycle

With a durable classic queue:

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant X as Exchange
    participant Q as Classic queue on node A
    participant C as Consumer
    P->>X: basic.publish (persistent)
    X->>Q: Route to queue
    Q-->>P: publisher confirm (if enabled)
    Q->>C: Deliver
    C->>C: Process business logic
    C-->>Q: basic.ack
    Note over Q: Message removed from logical queue
~~~

A **durable queue** preserves queue declarations across controlled restarts, and **persistent messages** let the broker store data durably per classic-queue mechanics when paired with publisher confirms. Yet **durability is not replication**: data may still live on only the owning node's disk.

For classic queues in RabbitMQ 4.x:

- No mirrored queue replicas exist.
- Multiple publishers/consumers can connect via other nodes; RabbitMQ routes operations internally to the owning node. A client connecting to B **does not turn B into a replica of the queue on A**.
- Owning node stops → the queue cannot serve normally until that node returns or separate data recovery occurs.
- Loss of owning node's storage → messages are not protected by a quorum copy in the cluster.
- Still supports TTL, queue length, priorities, exclusive/auto-delete queues, and DLX for many use cases.

### 3.2. When Is Classic Appropriate?

Examples:

- RPC reply queues, broker-named exclusive queues, short-lived resources.
- Pipelines where messages can be **recreated from source systems** and node-loss risk is accepted.
- Cases prioritizing simplicity, low resource footprint, and client independence over HA.
- Auxiliary queues holding no unique business events, with clear rebuild steps.

**Never choose classic merely because "the cluster already has three nodes."** If a payment event exists in only one copy and cannot be reconstructed, non-replicated classic is a risk requiring explicit approval.

### 3.3. Classic Version 2 Is Not Replication Version 2

RabbitMQ currently uses classic queue storage implementation **version 2**. This is an **on-disk storage layout change**, not "two replicas." Classic queue storage v1 was removed in RabbitMQ 4.0; upgrading storage version does not give a queue followers.

## 4. Quorum Queue: Work Queue with Replicated Data

Quorum queues rely on **Raft consensus**. Each queue has a **leader** and **follower members** across different RabbitMQ nodes. Client publishes to the queue go through the leader; state changes are replicated and committed by a majority.

### 4.1. How Many Members Are Enough?

With `N` queue members, quorum requires:

\[
\operatorname{majority}(N) = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

| Total members of **one queue** | Majority | Max lost members while keeping majority |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

This is **the queue/stream member count**, not necessarily the total RabbitMQ cluster node count. A five-node cluster holding a quorum queue with **only three members** tolerates **one** member failure for that queue, not two.

RabbitMQ defaults to **at most three members** for new quorum queues depending on cluster size and available nodes at declaration time. You can tune `x-quorum-initial-group-size`; three is the common minimum meaningful size to tolerate one node failure.

~~~mermaid
flowchart TB
    PUB["Publisher"] --> LEAD["Leader A<br/>quorum.orders.q"]
    LEAD --> FB["Follower B"]
    LEAD --> FC["Follower C"]
    FB --> M["Majority: 2/3"]
    FC --> M
    M --> ACK["Publisher confirm ACK"]
    LEAD -. "A lost" .-> FAIL["Leader election between B, C"]
    FAIL --> NEW["New leader + continue serving"]
~~~

**Important:** majority does not hide all failures completely. Leader election, client reconnects, retries, and network partitions can create a **brief interruption**. Losing **2/3** members strips quorum and the queue **cannot continue normal processing**, rather than trying to write with a single member.

### 4.2. Publisher Confirms and Committed Data

A quorum queue sends publisher confirms after a message is safely accepted/written by **majority members** per the queue's guarantees. This is stronger than a single-copy classic queue, with caveats:

- Producers **must enable publisher confirms** and track ACKs/NACKs/timeouts. Missing a confirm **does not prove** the broker didn't receive the message.
- The queue must genuinely have member replication; a **single-member** quorum queue on one node **has no node fault tolerance**.
- The broker can still refuse/stall when majority is lost; never read "quorum = always available."
- Once consumers receive a message, use **manual acknowledgement or Spring `AUTO`** so completion is marked only after business commit.
- If an ACK is lost, delivery may repeat; enforce **idempotency by event ID**.

### 4.3. Notable Capabilities

- **Poison message handling:** tracks failed deliveries; since RabbitMQ 4.0, default delivery limit is **20**. Exceeding the limit drops or dead-letters messages if DLX is configured.
- **RabbitMQ 4.3 changed delivery-failure counting:** `basic.reject` (and connection loss) counts as a failure; `basic.nack` signals returning a delivery and **no longer automatically increments delivery-count** the old way. Systems relying on quorum delivery limits to break retries must test behavior on their running version.
- **DLX:** supports reject/expired/delivery-limit and optional at-least-once dead-lettering when configured via appropriate policy/config. **Default remains at-most-once** for the DLX hop.
- **Quorum strict priority:** since RabbitMQ 4.3, offers **32 levels (0–31)**; unlike classic queues which set `x-max-priority` at declaration.
- **No exclusive or classic-style server-named temporary queues**; quorum queues are intended as long-lived resources needing HA.

### 4.4. Configure a DLX Early for Poison Messages

Instead of assuming quorum automatically "holds failed messages forever," design:

~~~text
orders.quorum.q -- reject / expired / delivery_limit --> orders.dlx
orders.dlx ---------------------------------------------> orders.parking.q
                                                      (monitor + replay)
~~~

**Do not confuse two guarantees:**

- Messages **publisher-confirmed** on the quorum queue enjoy majority replication guarantees.
- Moving a message **to a DLQ** is **a separate broker publish step**. For stronger safety, enable the `at-least-once` strategy (quorum source), `overflow=reject-publish`, and an appropriate DLX/target; duplicates can arise at the destination, so consumers must still be idempotent.

## 5. Stream: Replicated Append-Only Log, Offset-Based Reading

A RabbitMQ stream **is not "a faster quorum queue."** It is an on-disk append-only log, replicated and featuring **non-destructive read semantics**.

### 5.1. Fundamental Difference Upon ACK

With classic/quorum queues:

~~~text
Message M1 -> Consumer A -> ACK -> M1 ends its lifecycle in the queue.
Consumer B on the same queue cannot rewind to re-read ACKed M1.
~~~

With streams:

~~~text
offset 0: M1
offset 1: M2
offset 2: M3
offset 3: M4

Consumer A reads offsets 0..3 -> processes successfully
Consumer B starts from offset 0 -> still reads M1..M4
Consumer A restarts from saved offset -> can resume or replay
~~~

Records persist until **retention** evicts old segments; reading or ACKing by consumers **does not delete records**. Ideal for auditing, event sourcing, temporal analytics, multi-processor fan-out, and replay requirements.

~~~mermaid
flowchart LR
    P["Producer"] --> S[("RabbitMQ Stream<br/>0, 1, 2, 3, 4, ...")]
    S -->|"offset 0..N"| A["Consumer Group A<br/>Indexing"]
    S -->|"offset 0..N"| B["Consumer Group B<br/>Analytics"]
    S -->|"offset N-2..N"| C["Consumer Group C<br/>Replay"]
    R["Retention max-age/max-length-bytes"] -->|Evicts old segments| S
~~~

### 5.2. Streams Do Not Use Traditional Queue TTL and DLX

| Characteristic | Stream |
| --- | --- |
| Classic-style queue/message TTL | **No**, uses retention via `max-age` or `max-length-bytes` |
| Quorum-style DLX and poison-message delivery limit | **No** queue-style semantics |
| ACK from an AMQP 0-9-1 consumer | Required to manage **flow credit**, **does not delete records** |
| Reading from start or chosen offset | Via `x-stream-offset` or Stream Protocol offset APIs |
| Exclusive, auto-delete, non-durable | Unsuitable / unsupported |
| Queue-style message priority and consumer priority | Unsupported |
| Disk | Stores log; retention cleans by **segments**, not per ACKed record |

**Retention does not guarantee infinite storage.** With `x-max-age=7D` or `x-max-length-bytes`, older records are gradually removed by segment. A consumer offline too long may lose the ability to replay old offsets after retention deletes data.

### 5.3. AMQP 0-9-1 and RabbitMQ Stream Protocol

Streams can be declared as queues with `x-queue-type=stream` via RabbitMQ Java Client AMQP 0-9-1, bound to exchanges, and consumed via `basic.consume` with consumer argument `x-stream-offset`.

However, **RabbitMQ Stream Protocol** and the Java Stream Client are recommended when full stream capabilities are needed (high throughput, offset tracking, deduplication, topology-aware connections, super streams). The stream protocol uses its **own endpoint/plugin**, rather than appearing automatically simply because an app already connects to AMQP 0-9-1 on port 5672.

If using AMQP 0-9-1:

- Set **per-consumer `basicQos` prefetch** and manual ACK to manage credit.
- Set consumer argument `x-stream-offset` to `first`, `next`, an offset number, or an appropriate timestamp.
- Start a new consumer with `first` to **replay**, knowing previous consumer ACKs **did not delete** prior records.
- Do not use global QoS for AMQP 0-9-1 stream consumers.
- When reading a stream, connect to a **node hosting a stream replica** (via proper topology/routing); the native Stream Client handles topology discovery automatically for choosing appropriate nodes.

### 5.4. Stream Data Safety Differs from Quorum

Both streams and quorum queues use majority replication. However, streams optimize throughput/log appending: publisher confirms fire once data is **replicated to a quorum**, yet streams **do not force fsync to physical storage before confirming** the way quorum queues do. Under simultaneous disk/power failures, data-safety guarantees differ. For transactional events where confirmed durability is paramount, consider quorum queues before choosing streams.

**Replication also does not replace backups.** Misconfigured retention, stream deletion, losing an entire majority, or a same-region disaster can still lose data. Maintain snapshots/backups and recovery plans aligned with RPO/RTO.

## 6. Node Counts, Leaders, and Majorities: Concrete Scenarios

Suppose cluster A/B/C runs normally. Quorum queue `orders.q` and stream `orders.s` are verified to have **three replicas, placed one replica per node**.

| Scenario | Classic queue only on A | Quorum 3 members A/B/C | Stream 3 replicas A/B/C |
| --- | --- | --- | --- |
| All three nodes normal | Operational | Operational | Operational |
| Lose B, A stays online | Classic on A still serves | 2/3 left → has majority | 2/3 left → has majority |
| Lose A, B/C stay online | Classic on A **unavailable** | B/C elect leader, brief pause then serves | B/C elect leader, brief pause then serves |
| Lose A and B, only C left | Classic on A unavailable | **No majority** | **No majority** |
| Partition A \| B+C | Classic on A depends on partition/cluster metadata; no compensating follower | B+C has majority; A cannot commit independently | B+C has majority; A cannot commit independently |
| A permanently loses disk | Classic messages only on A at risk | Data likely intact on B/C if quorum-confirmed | Log likely intact on B/C if quorum-confirmed, subject to fsync difference |

**Hidden conditions to check:** metadata store state, actual replica count, network/TLS config, app permissions, server/client versions, partition policies, and client reconnect capability. **Queue member** majority does not guarantee the application keeps working if clients know only a dead hostname.

### 6.1. Majority Is Not Based on Currently Visible Nodes

With **3 configured members**, if A goes down and B/C stay online, majority remains **2**—not "2 are online so 1 suffices." When B also goes down, C cannot grant itself majority by shrinking the denominator.

Similarly, a **two-node** cluster with a two-member quorum queue needs majority **2**; losing one node loses quorum. This is why three or five members generally make more sense than two or four.

### 6.2. Leader Election Is Not Duplicate Protection

After a new leader is elected:

- Producers may **not know** whether the last publish committed if the confirm was lost. Retrying publishes can create duplicate events.
- Consumers may have committed to the DB while the ACK never reached the broker. The broker redelivers even though the queue replicated safely.
- When a stream consumer replays from an earlier offset, duplicate delivery is **normal behavior** of replay.

Therefore use stable event IDs, idempotent consumers, outbox/transactional boundaries, and state/offset checkpoints; **never claim exactly-once solely because of quorum**.

## 7. Declaring All Three Types with RabbitMQ Java Client

The examples below use AMQP 0-9-1 against a **pre-built three-node cluster**, vhost `ha-lab`, and an account with configure/write/read permissions. They do not create the cluster or vhost. Use fresh queue names in the lab to avoid property conflicts.

### 7.1. A Class Declaring and Publishing Three Messages

Create `QueueTypesLab.java` (Java 17+ and dependency `com.rabbitmq:amqp-client`):

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

public class QueueTypesLab {
    static final String EXCHANGE = "lab.ha.events.x";
    static final String CLASSIC = "lab.ha.classic.q";
    static final String QUORUM = "lab.ha.quorum.q";
    static final String STREAM = "lab.ha.stream";

    static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment: " + key);
        }
        return value;
    }

    public static ConnectionFactory connectionFactory() {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(
            System.getenv().getOrDefault("RMQ_HOST", "localhost"));
        factory.setPort(Integer.parseInt(
            System.getenv().getOrDefault("RMQ_PORT", "5672")));
        factory.setVirtualHost(
            System.getenv().getOrDefault("RMQ_VHOST", "ha-lab"));
        factory.setUsername(required("RMQ_USER"));
        factory.setPassword(required("RMQ_PASSWORD"));
        return factory;
    }

    public static void main(String[] args) throws Exception {
        try (Connection connection = connectionFactory()
                .newConnection("queue-types-lab");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);

            channel.queueDeclare(
                CLASSIC, true, false, false,
                Map.of("x-queue-type", "classic"));

            channel.queueDeclare(
                QUORUM, true, false, false,
                Map.of(
                    "x-queue-type", "quorum",
                    "x-quorum-initial-group-size", 3));

            Map<String, Object> streamArgs = new LinkedHashMap<>();
            streamArgs.put("x-queue-type", "stream");
            streamArgs.put("x-initial-cluster-size", 3);
            streamArgs.put("x-max-age", "1D");
            streamArgs.put("x-max-length-bytes", 268_435_456L);
            channel.queueDeclare(
                STREAM, true, false, false, streamArgs);

            channel.queueBind(CLASSIC, EXCHANGE, "classic");
            channel.queueBind(QUORUM, EXCHANGE, "quorum");
            channel.queueBind(STREAM, EXCHANGE, "stream");

            channel.confirmSelect();
            AtomicReference<String> returned =
                new AtomicReference<>();
            channel.addReturnListener(result ->
                returned.set(result.getRoutingKey()));

            for (String key : new String[]{
                    "classic", "quorum", "stream"}) {
                returned.set(null);
                byte[] body = ("event-" + key)
                    .getBytes(StandardCharsets.UTF_8);
                channel.basicPublish(
                    EXCHANGE, key, true,
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    body);
                channel.waitForConfirmsOrDie(10_000);
                if (returned.get() != null) {
                    throw new IllegalStateException(
                        "Unroutable publish: " + returned.get());
                }
                System.out.println("Confirmed: " + key);
            }
        }
    }
}
~~~

**Points to read carefully:**

- `x-queue-type` is set **at declaration time**, not via an arbitrary policy changing an existing queue's type.
- `durable=true` is valid for all three; `exclusive=false`/`autoDelete=false` applies to quorum/stream.
- `x-quorum-initial-group-size=3` and `x-initial-cluster-size=3` in this example **assume the cluster already has three ready nodes**. On a single broker node, creating a quorum/stream **does not verify HA**.
- `x-max-age` and `x-max-length-bytes` are **stream retention**. ACKed messages in queues are usually removed; stream messages remain until retention evicts them.
- `waitForConfirmsOrDie` waits for the broker to confirm each publish. Enable `mandatory=true` and a return listener so an **unroutable yet ACKed** publish is not mistaken for successful delivery.
- Production requires reconnect hosts, TLS, secret managers, timeouts, backpressure, outbox, and asynchronous confirmation tracking; this example is intentionally minimal to illustrate queue types.

### 7.2. Receiving and ACKing Classic/Quorum

Both queues share the same ACK meaning: the message is completed and will not replay automatically after ACK.

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;

public class WorkQueueReader {
    public static void main(String[] args) throws Exception {
        try (Connection connection = QueueTypesLab
                 .connectionFactory().newConnection();
             Channel channel = connection.createChannel()) {

            for (String queue : new String[]{
                    QueueTypesLab.CLASSIC, QueueTypesLab.QUORUM}) {
                GetResponse delivery = channel.basicGet(queue, false);
                if (delivery == null) {
                    System.out.println(queue + ": empty");
                    continue;
                }

                String message = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);
                System.out.println(queue + ": " + message);

                // In real apps: commit the business transaction before ACK.
                channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);
            }
        }
    }
}
~~~

This program **reads a single message** after publishing, not a continuous production consumer. Running it again immediately usually sees empty queues because the messages were ACKed. If the connection drops before ACK, messages may become **unacknowledged → redelivery**, causing duplicate business processing. Use `@RabbitListener`/`basicConsume` for real workers.

### 7.3. Stream Consumer Reading the Same Data Twice

Example using `x-stream-offset=first` to prove **reading does not delete the log**, using `basicQos` and manual ack as required by AMQP 0-9-1 streams.

Create `StreamReplayLab.java`:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class StreamReplayLab {
    private static void replay(String readerName) throws Exception {
        try (Connection connection = QueueTypesLab
                 .connectionFactory().newConnection(readerName);
             Channel channel = connection.createChannel()) {

            channel.basicQos(20); // Per-consumer credit/prefetch.
            CountDownLatch seen = new CountDownLatch(1);

            channel.basicConsume(
                QueueTypesLab.STREAM,
                false,
                Map.of("x-stream-offset", "first"),
                (consumerTag, delivery) -> {
                    System.out.println(readerName + " => "
                        + new String(delivery.getBody(),
                                     StandardCharsets.UTF_8));
                    // ACK manages credit; DOES NOT delete the record from the log.
                    channel.basicAck(
                        delivery.getEnvelope().getDeliveryTag(), false);
                    seen.countDown();
                },
                consumerTag -> {});

            if (!seen.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    readerName + ": no stream record received");
            }
        }
    }

    public static void main(String[] args) throws Exception {
        replay("stream-reader-A");
        replay("stream-reader-B");
    }
}
~~~

**Expected result on a fresh lab vhost:** both readers A and B print `event-stream`, because both subscribe from `first`. Consumer A reading first does not leave consumer B with "no messages."

**Connection note:** for streams, AMQP 0-9-1 consumption must route through a node **storing a replica of the stream**. In a three-node cluster where the stream has three replicas, any node works; in a larger cluster where the stream has fewer replicas, choose a node based on stream status. The native RabbitMQ Stream Client handles topology discovery better for larger workloads.

### 7.4. How Does Spring AMQP Use Them?

Classic/quorum queues use `RabbitTemplate` and `@RabbitListener` with equivalent work-queue semantics. Spring Boot config example:

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderQueueConfiguration {
    @Bean
    Queue classicReplyQueue() {
        return QueueBuilder.durable("orders.reply.classic.q")
            .withArgument("x-queue-type", "classic")
            .build();
    }

    @Bean
    Queue importantOrdersQueue() {
        return QueueBuilder.durable("orders.important.quorum.q")
            .withArgument("x-queue-type", "quorum")
            .withArgument("x-quorum-initial-group-size", 3)
            .build();
    }
}
~~~

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderWorker {
    @RabbitListener(queues = "orders.important.quorum.q")
    public void handle(String payload) {
        // Validate, commit idempotent, then return to Spring AUTO ACK.
        System.out.println("Process critical order: " + payload);
    }
}
~~~

Spring `AcknowledgeMode.AUTO` is a container ACK after the listener succeeds, **not** AMQP autoAck on delivery. When using streams from Spring, consult **Spring AMQP RabbitMQ Stream integration** / `RabbitStreamTemplate` and stream listener containers; do not attach a stream to traditional `@RabbitListener` expecting native Stream Client replay and offset tracking.

Spring Boot 3.x/4.0–4.1 uses `spring-boot-starter-amqp` for RabbitMQ AMQP 0-9-1; from Boot 4.2 use `spring-boot-starter-rabbitmq`. Broker version and Spring AMQP version are two independent axes.

## 8. Broker Replicas Do Not Solve Every Reliability Problem

### 8.1. Publisher Confirms, Mandatory Returns, and Consumer ACKs

| Signal | Who sends it? | What does it prove? | What does it **NOT** prove? |
| --- | --- | --- | --- |
| Publisher confirm ACK | Broker → producer | Publish accepted by broker per target queue/stream semantics | Consumer completed business transaction |
| Mandatory RETURN | Broker → producer | Message could not route to any queue per mandatory semantics | Publisher necessarily gets NACK; can receive **RETURN + ACK** |
| Consumer ACK | Consumer → broker | Delivery handled per consumer's decision | DB never duplicates, all external steps committed atomically |
| Stream offset checkpoint | Consumer or Stream Client → broker/storage | Position where reader wants to resume | Record wasn't evicted or remains replayable |

**Lost confirm scenario:** the broker may have successfully accepted the event while the publisher dies before reading the ACK. Producer retries the same event → duplicate. Use a stable `eventId`, publisher outbox, and consumer idempotency.

**Lost consumer ACK scenario:** DB write succeeded, connection severed before ACK. Broker redelivers → check `eventId` to avoid duplicate writes.

**Stream replay scenario:** consumer intentionally replays from an older offset. This is valid behavior, not a replication bug; processors with side effects must be idempotent.

### 8.2. Quorum DLX Requires Choosing a Strategy

For a source quorum queue, illustrative policy configuration (use only on a lab vhost where DLX/bindings already exist):

~~~bash
rabbitmqctl set_policy -p ha-lab \
  orders-quorum-dlx '^orders\.important\.quorum\.q$' \
  '{"dead-letter-exchange":"orders.dlx","dead-letter-strategy":"at-least-once","overflow":"reject-publish"}' \
  --priority 10 --apply-to quorum_queues
~~~

Key conditions:

1. `dead-letter-strategy=at-least-once` must be supported and properly enabled.
2. `overflow=reject-publish`; with `drop-head`, dead-lettering can degrade to at-most-once.
3. DLX, target queue, and binding must be ready; the broker may retry until the target confirms.
4. Monitor messages pending dead-lettering, backlogs, and queue limits; an unavailable target can fill up the source queue.
5. **At-least-once can produce duplicates in the DLQ**; there is no exactly-once between source and target queues.

Classic queues **do not support** this at-least-once dead-lettering mechanism; streams also do not support traditional DLX. A separate error stream must be actively published and confirmed by the application, preserving event IDs for deduplication.

### 8.3. Availability and Latency Are Different Goals

- Quorum/stream requires network round-trips across replicas; more members can increase overhead and change latency.
- Streams optimize throughput/large backlogs yet consume heavy disk due to retention; monitor disk I/O and page cache.
- Classic saves replication cost at the price of owning-node or storage loss risk.
- Both quorum and streams can block on low disk space, memory, disk alarms, or missing majority; replication **does not eliminate** physical limits.

**Evaluate with SLOs and real benchmarks**: message size, backlog, queue/stream counts, publish rate, consumer rate, disk latency, network RTT, replica count, and failure injection. Never rely on sweeping claims like "quorum is always slower than classic" or "streams are always fastest" across every workload.

## 9. Testing Failover Properly: Needs a Three-Node Cluster

A single-node RabbitMQContainer, even with a queue declared `x-queue-type=quorum`, **proves nothing** about node fault tolerance. A failover lab needs:

1. **Three real RabbitMQ nodes in the same cluster**, with working network and Erlang cookie.
2. Vhost `ha-lab`, test user/password, and pre-granted policies/permissions.
3. Quorum queue/stream with **all three members** distributed across A/B/C and synchronized.
4. Java Client aware of multiple endpoints or using a health-checked load balancer; never pointing only at the single hostname being shut down.
5. Producer with confirms enabled; consumer with manual ACK/Spring AUTO and stable event IDs.
6. An **isolated environment authorized for node shutdowns**, never a production cluster.

### 9.1. Inspecting Topology Before Breaking a Node

Run these checks on a lab node with the RabbitMQ CLI:

~~~bash
# Check cluster membership and node status:
rabbitmq-diagnostics cluster_status

# List queues per vhost and type:
rabbitmqctl list_queues -p ha-lab name type messages_ready consumers

# Leader and followers status of a quorum queue:
rabbitmq-queues quorum_status -p ha-lab lab.ha.quorum.q

# Leader and replicas status of a stream:
rabbitmq-streams stream_status -p ha-lab lab.ha.stream

# Warn if current node is quorum-critical:
rabbitmq-diagnostics check_if_node_is_quorum_critical
~~~

**Note:** node names take the form `rabbit@host`, not merely the OS hostname; read leaders/replicas from actual output. If the quorum queue has only **one** member, **stop before testing failover** and fix topology/membership.

### 9.2. Test Losing Just One Node

Suggested sequence:

1. Run `QueueTypesLab` and await publisher confirms; record event IDs, queue statuses, and leaders of all three resources.
2. Intentionally stop the node owning the classic queue, ideally also the quorum or stream leader in the lab.
3. Observe the classic queue has no follower and becomes unavailable; do not delete the queue to "fix" it.
4. Verify the quorum queue retains **2/3** members, elects a new leader, and continues publish/consume.
5. Verify the stream retains majority and readers resume/replay by offset on a replica-hosting node.
6. Restart the stopped node, wait for members to catch up, and verify no confirmed message IDs were lost per applicable guarantees.
7. Measure RTO from failure until the service receives new confirms/deliveries; log publisher timeouts, reconnects, and redeliveries.

Never treat "saw one message after restart" as sufficient proof of HA: reconcile **all confirmed event IDs**, inspect duplicates, checkpoints, majority loss, and error sources.

### 9.3. Testing Majority Loss

In a three-node cluster with three-replica quorum/streams, losing two members simultaneously leaves **1/3**. Operations requiring consensus are expected to **fail to commit normally**. This protects consistency, **not a bug requiring forcing RabbitMQ to accept writes at all costs**.

When restoring nodes, recovery may need operational procedures depending on failure mode and broker version. Never run `forget_cluster_node` or force-delete queues/streams in production to "recreate majority" before understanding data and membership.

### 9.4. Test Matrix

| Case | Test setup | What to measure/observe | What NOT to falsely conclude |
| --- | --- | --- | --- |
| F01 | Durable classic on A, lose A | Queue unavailable; recovers when A returns with intact disk | "3-node cluster creates classic replicas automatically" |
| F02 | 3-member quorum, lose one member | Leader election, producer reconnect, still receives confirms | "Zero downtime in every scenario" |
| F03 | 3-member quorum, lose two | No majority; publish/consume disrupted | "One remaining node should keep accepting writes" |
| F04 | 3-replica stream, lose leader | New leader, reader resumes by offset, retained log intact | "ACK deletes records" |
| F05 | Stream reader restarts from `first` | Re-reads same events while retention holds | "That's a broker duplicate bug" |
| F06 | Quorum source DLX at-least-once, target down | Unconfirmed DLX messages retained per strategy; backlog may grow | "DLX is always lossless by default" |
| F07 | Publisher confirm lost | Retries can produce duplicate events | "No ACK means publish never happened" |
| F08 | DB commit succeeds, consumer ACK lost | Redelivery; idempotency protects business effect | "Quorum guarantees exactly-once" |
| F09 | 3-node cluster, single-member quorum queue | No HA despite queue being quorum | "Quorum type spawns 3 replicas after adding nodes" |
| F10 | Stream retention expires before replay | Old offsets no longer hold desired data | "Streams store forever" |

### 9.5. Do Not Simulate a Cluster with Three Independent Containers

Three RabbitMQ Docker containers **are not automatically a cluster**. They must share an Erlang cookie, version-appropriate node discovery/joining, Erlang distribution settings, and stable names. In Kubernetes, use proper peer discovery/Operator mechanics. After joining, **inspect `cluster_status`** and **each queue's** membership; only then begin fault injection.

## 10. Safe Topology Changes and Migration

### 10.1. Never Change `x-queue-type` on an Existing Queue

If `orders.work.q` was declared classic, redeclaring the same name with `x-queue-type=quorum` normally triggers **`PRECONDITION_FAILED`** (barring explicitly configured broker equivalence exceptions). RabbitMQ does not convert classic storage/data into quorum replication via `queueDeclare` or `set_policy`.

**Don't:**

~~~java
// Wrong if orders.work.q already exists as type classic:
channel.queueDeclare(
    "orders.work.q", true, false, false,
    Map.of("x-queue-type", "quorum"));
~~~

### 10.2. Classic → Quorum Migration Procedure

1. **Survey:** catalog backlogs, producers/consumers, routing keys, DLX, TTL, priorities, and ownership of the old queue.
2. **Create new queue** `orders.work.quorum.q` as quorum with proper group size and tested DLX/limits.
3. **Bind:** bind the new queue to the right exchange/routing keys; design a dual-route phase or single cutover, accounting for duplicates when both queues receive messages.
4. **Drain:** let old consumers drain backlog while transitioning producers/consumers without dropping events. If needed, use Shovel/republish paths with publisher confirms and controlled source ACKs.
5. **Idempotency:** keep event IDs across the migration; avoid duplicate business effects when messages appear in both old and new queues.
6. **Canary:** measure confirm latency, quorum member health, consumer ACK, requeue, DLX, and backlog.
7. **Cutover:** switch all consumers and verify no producers still publish to the old path.
8. **Rollback:** plan based on data contracts; **never delete** an old queue still holding unprocessed messages merely because the new app started.

### 10.3. Queue → Stream Migration Is Not Just Changing Type

Streams use **retention + offsets**, do not remove messages on ACK, lack traditional DLX, and cannot be exclusive. Moving from a work queue to a stream requires **redesigning reading and checkpointing**:

- What offset does each group read from, and where is progress stored?
- What happens to unprocessed records when retention expires?
- How are poison events routed to a parking/error stream?
- How do new consumers avoid unintentionally reprocessing the entire log?
- Are super streams/partitioning needed to scale throughput and preserve per-key ordering?

**Never blindly migrate** from a transactional quorum queue to a stream just for replicas; decide whether the workload needs a destructive work queue or an append-only log.

## 11. Membership, Leader Placement, and Capacity Planning

### 11.1. Adding a New Node Does Not Automatically Add Replicas to All Queues

Growing a three-node cluster by adding node D **does not automatically turn** existing quorum queues/streams into four-member groups. Replica membership is configured per resource; depending on RabbitMQ version and policy, operators must balance manually or enable reconciliation.

Example admin commands:

~~~bash
# Check first; run only on backed-up labs:
rabbitmq-queues quorum_status -p ha-lab lab.ha.quorum.q
rabbitmq-streams stream_status -p ha-lab lab.ha.stream

# Add a quorum queue member to a new node (syntax illustration only):
# rabbitmq-queues add_member -p ha-lab lab.ha.quorum.q rabbit@nodeD

# Add a stream replica to a new node once approved:
# rabbitmq-streams add_replica -p ha-lab lab.ha.stream rabbit@nodeD
~~~

**Do not add a fourth member just to "increase HA"**: even member counts add overhead without increasing tolerated failures compared to three; plan placement (3/5) considering disk and network.

### 11.2. Leader Placement and Network Locality

- Too many leaders concentrated on one node can create CPU/disk hotspots.
- For quorum/stream, the leader handles publishes and replication; followers need sufficient disk/network capacity to catch up.
- Quorum queue clients can connect to any node and RabbitMQ routes to the leader; stream readers must reach a node hosting an appropriate replica.
- Nodes outside a queue/stream's replica set **hold no message copies** of that resource.
- Nodes within a cluster need sufficiently low network latency, especially for consensus; high-latency cross-region replication typically fits **Federation/Shovel** or independent multi-cluster architectures better.

RabbitMQ 4.4 provides availability-zone placement options for quorum queues, yet **clusters do not automatically spread across zones by default**. Always inspect actual member lists and failure domains; three replicas in one availability zone do not survive losing that zone.

### 11.3. Sizing by Workload

| Metric | Classic | Quorum | Stream |
| --- | --- | --- | --- |
| Disk per message | Single copy on owning node | Multiple replicas and log metadata | Replicated log until retention cleans up |
| CPU/network | Low replication overhead | Consensus, replication, ACK tracking | Replication, batch/chunk I/O |
| Long backlogs | Not optimal | Large backlogs can hurt latency/retention/cost | Designed for large logs and independent reads |
| Very high queue count | Reasonable fit | Each queue has Raft members, consuming resources | Fewer streams + super streams can reduce queue churn |
| Scaling consumers | Competing consumers share work | Competing consumers share work | Multiple readers/consumer groups via offsets |
| Data-loss tolerance | Lower upon owning disk loss | Strong when majority + confirms remain | Replicated log, fsync differences vs. quorum |

Never pick solely from public "messages/second" benchmarks. Benchmark with your actual message sizes, confirm modes, delivery modes, replica counts, storage, node CPUs, network RTT, and consumer counts.

## 12. Commonly Misdiagnosed Failures

| Symptom | Cause to investigate | Remediation |
| --- | --- | --- |
| Three-node cluster, yet classic queue lost when node A dies | 4.x classic queues **do not replicate** | Pick quorum/stream when data safety matters; never confuse cluster metadata with data |
| Single-node quorum queue accepted writes before failure, no HA | `x-queue-type=quorum` does not imply 3 members | Check `quorum_status`; declare on properly sized cluster / adjust membership |
| Quorum leader crash causes brief pause | Leader election and client reconnect required | Multi-endpoint, recovery strategy, monitor RTO |
| Two of three replicas lost, cannot publish | Lost majority | Restore quorum; never force single-member writes |
| Stream consumer A ACKs, yet consumer B still gets the event | **Non-destructive** reads | Expected semantics; manage offsets/retention |
| Stream reader receives nothing on subscribe | Unset `x-stream-offset` defaults to `next` | Set `first`/appropriate offset; verify replica-hosting node |
| Stream "loses messages" on late replay | Retention deleted old segments | Increase retention, monitor consumer lag, back up if needed |
| App uses `basicGet` on a stream like a work queue | Wrong consumption pattern | Use `basicConsume` + offsets and credit; prefer Stream Client |
| Failed stream messages never reach DLX | Streams lack queue-style DLX | Build explicit error stream/parking flow in application |
| Quorum poison message not dead-lettered after many `basic.nack`s | RabbitMQ 4.3+ changed delivery-count semantics | Classify failures, use `basic.reject` when appropriate, configure DLX/limit |
| Quorum DLX loses messages despite replication | Default DLX is **at-most-once** | Configure at-least-once strategy and verify caveats |
| `RabbitTemplate` publish ACKed, consumer sees nothing | Exchange unroutable, wrong binding/vhost; confirm ≠ consumer ACK | Enable mandatory returns + confirms, inspect topology |
| Redeclaring classic as quorum raises `PRECONDITION_FAILED` | Queue type cannot change in place | Create new queue and perform controlled migration |
| Stream fails to read behind load balancer | Client hits node without replica | Check `stream_status` and use topology-aware routing |
| Connection lost after DB commit produces duplicates | Consumer ACK lost | Idempotent business handler keyed by event ID |
| Added new node without seeing extra replicas | Membership doesn't auto-expand as assumed | Check grow/add_member or stream add_replica |

## 13. Hands-On Labs

### Lab A — Identifying Queue Types

1. Start a genuine **three-node RabbitMQ lab cluster**, create vhost `ha-lab` and a test account.
2. Run `QueueTypesLab` and inspect `rabbitmqctl list_queues -p ha-lab name type`.
3. Use `rabbitmq-queues quorum_status` and `rabbitmq-streams stream_status` to read member placements.
4. Sketch the three actual replication diagrams, marking **leaders**, followers, and the classic queue's owning node.
5. Explain why `durable=true` on classic **does not put messages onto all three disks**.

**Pass:** accurately identify each queue's actual replica count without confusing it with cluster node count.

### Lab B — ACK and Replay

1. Run `WorkQueueReader`, verifying classic/quorum queues have zero ready messages after ACK when no other publisher runs.
2. Run `StreamReplayLab` twice; both reader A and B can re-read from `first` while stream retention retains records.
3. Test a stream consumer starting at `next`, then publish **one new record**; explain why it did not replay records from before subscription.
4. Document which offset checkpoints would be persisted in production.

**Pass:** articulate that "ACK deletes a message from a logical work queue" while "AMQP stream ACK manages credit without deleting the log."

### Lab C — Tolerating Single-Node Failure

1. With all members healthy and publisher confirms received, record event IDs.
2. Choose a node owning the classic queue and a replicated resource leader, and stop it **in the lab**.
3. Measure the contrast between the unavailable classic queue and the quorum/stream retaining majority.
4. Bring the node back, verify follower catch-up and client recovery.
5. Inspect duplicate publishes/redeliveries and leader failover duration.

**Pass:** prove with real status/confirms/deliveries, not merely pinging two running nodes.

### Lab D — Losing Majority and Migration Plan

1. Stop two of three lab nodes; observe operations needing consensus cannot succeed.
2. Restore majority without using metadata-destructive commands or deleting queues to "fix" errors.
3. Design migrating `orders.work.classic.q` to `orders.work.quorum.q` without modifying type in place.
4. Propose dual-route/drain/republish, publisher confirms, idempotency, and rollback steps.
5. If a workload needs replay, explain why creating a **new stream** is required rather than changing type.

**Pass:** choose the right resource types, recognize majority constraints, and produce a verifiable lossless migration plan.

### Self-Assessment Questions

1. Why does a three-node RabbitMQ cluster not guarantee its classic queues have three copies?
2. For a five-member quorum queue in a seven-node cluster, how many members can fail at most while preserving majority?
3. Can a quorum queue message that received a publisher confirm be assumed processed by a consumer?
4. How does ACK in a RabbitMQ stream differ from ACK in a quorum queue?
5. If a stream consumer is offline longer than retention, what happens when it tries replaying an old offset?
6. Can a single-member quorum queue on a single-node broker tolerate a node failure?
7. Does default quorum dead-lettering guarantee at-least-once? What configuration is required?
8. Why can't an existing classic queue be redeclared as quorum or stream?
9. How does RabbitMQ 4.3's `basic.nack` change affect quorum delivery limits?
10. When is using a stream better than creating multiple quorum queues for independent consumers?

## 14. References

- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): classic v2, non-replicated storage, persistence, TTL, and features.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft, majority, membership, publisher confirms, delivery limits, quorum DLX, and version-specific behavior.
- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): append-only logs, offset replay, retention, stream replicas, AMQP 0-9-1 consumption, and Stream Protocol.
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): cluster metadata vs. queue data, client endpoints, leader placement, node counts, and replica topology.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): majority, partition behavior, quorum status, and cluster recovery.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue declarations, type equivalence, internal routing, and data in a cluster.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): meaning and boundaries of publisher confirms, consumer ACKs, and mandatory returns.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): routing, `x-death`, and dead-letter guarantees.
- [RabbitMQ — Classic Queue Mirroring (3.13, Deprecated)](https://www.rabbitmq.com/docs/3.13/ha): background on the legacy mechanism removed in 4.0, no longer an HA design path.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): node/connection failures, publisher recovery, and duplicate deliveries.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): declaring queues/exchanges, publish confirms, consumer ACKs, and recovery.
- [Spring AMQP — RabbitMQ Stream Support](https://docs.spring.io/spring-amqp/reference/stream.html): `RabbitStreamTemplate` and stream listener integration with Spring.

> **Remember:** **Classic queue = one data copy, no automatic HA in a cluster**; **quorum queue = replicated work queue, needs majority to commit**; **stream = replicated append-only log, offset-readable and replayable until retention evicts**. Choose based on business requirements, then prove with publisher confirms, ACKs, replica status, and node-loss tests on a **real cluster**, never merely by the `x-queue-type` name.
