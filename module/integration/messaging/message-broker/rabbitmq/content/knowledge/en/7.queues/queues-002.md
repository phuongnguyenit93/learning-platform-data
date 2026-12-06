# Classic Queues, Quorum Queues, and Streams: Different Storage Models in RabbitMQ

## 1. Why Does RabbitMQ Have Multiple Storage Models?

RabbitMQ is commonly known for the flow **publisher → exchange → binding → queue → consumer**. However, not all data shares the same usage pattern. An email-sending task needs to be processed once and finished; a critical payment event needs to tolerate node failures; while an analytics event stream may need to **replay history multiple times**.

Three common resource types address different needs:

- **Classic queue:** traditional queue for work delivered and acknowledged upon completion; stored primarily on a single node, supporting many classic queue features.
- **Quorum queue:** queue whose data is replicated and coordinated via **Raft** consensus, suited for critical work that must survive node failures in a cluster.
- **Stream:** an **append-only** event log stored by offset, allowing multiple consumer groups to reread the same data without deleting messages after reading.

The key distinction is not the exchange type, but the **storage model and how messages are consumed**. The same direct/topic exchange can route to appropriate target resources, yet storage, acknowledgement, replay, and retention depend on the queue/stream type created.

### Learning Objectives

After this lesson, you will know how to:

1. Distinguish the semantics of classic queues, quorum queues, and streams.
2. Predict what happens after consume/ack, broker restarts, and losing a node.
3. Understand that **durable/persistent**, **quorum/majority**, and **offset/retention** are not synonymous.
4. Declare each resource type using the Java AMQP Client or Spring AMQP.
5. Choose the right model for work queues, business events, and event logs, along with load limits, retries, dead-lettering, security, and monitoring.

## 2. Quick Comparison Before Diving Deeper

| Criterion | Classic Queue | Quorum Queue | Stream |
|---|---|---|---|
| Nature | Task queue; messages are removed from the queue upon completion | Task queue with replication/consensus | Append-only log, read by position/offset |
| Typically chosen when | Simple tasks, compatibility with many queue features | Critical business tasks/events needing node failure tolerance | High event volume, multiple reader groups, replay required |
| Storage | An active queue copy on one node; can store on disk | Log/state replicated across members via Raft | Append-only data segments; can be replicated across nodes |
| Completion | Consumer acks; broker removes message from queue | Consumer acks; queue state maintained under quorum mechanics | Reading **does not delete** records; consumption is offset-based |
| Reread processed data | No, unless stored elsewhere | No, unless stored elsewhere | Yes, while records remain within retention |
| When one node fails | A queue hosted on the failed node can become unavailable | Can continue if quorum remains sufficient and a leader can be elected | Read/write availability depends on leader/replica state and replication config |
| Durability | Durable queue + persistent message + confirm as required | Queue is always durable-oriented and confirmed under quorum | Log durably stored per stream mechanics and retention policies |
| Notable features | TTL, priority, DLX, exclusive/auto-delete when appropriate | Raft replication, poison-message handling/delivery-limit, DLX | Offsets, replay, independent readers, age/size retention |
| Costs to factor | Disk/RAM/CPU on the node hosting the queue | Disk, network, and consensus across multiple replicas | Disk per retention, replicas, throughput, and number of readers |

This is a directional table, **not** a performance guarantee. Exact capabilities also depend on the RabbitMQ version, policies, and protocol/SDK used. For example, a quorum queue is not simply a classic queue with a few extra copies; nor is a stream a traditional queue with a longer TTL.

## 3. Shared Concepts to Distinguish

### 3.1. Exchanges Still Handle Routing

```mermaid
flowchart LR
    P["Publisher"] --> X{"Exchange<br/>direct / topic / fanout"}
    X -->|"Binding A"| C[("Classic queue<br/>jobs.classic.q")]
    X -->|"Binding B"| Q[("Quorum queue<br/>payments.quorum.q")]
    X -->|"Binding C"| S[("Stream<br/>events.stream")]
    C --> CW["Worker: consume + ack"]
    Q --> QW["Worker: consume + ack"]
    S --> SW["Readers: offsets + replay"]
```

A publisher sends a message to an exchange with a **routing key**; the exchange matches **bindings** to choose targets. The target resource type does not alter the exact-match rule of a direct exchange or the wildcards of a topic exchange. However, **once a message enters the target**, the semantics of the queue or stream govern how it is stored and read.

### 3.2. Three Different Meanings of "Durable / Reliable"

**Durable topology** means resource definitions persist across restarts per RabbitMQ rules. **Message persistence** is a property related to storing messages, such as `deliveryMode=2` with a durable classic queue. **High availability** is the ability to continue serving when a node fails, requiring replication/quorum and suitable infrastructure.

A durable classic queue with persistent messages can recover across restarts if its storage data remains intact, but it **cannot automatically keep serving if the machine hosting the queue is lost completely**. Quorum queues and streams can replicate data; however, no model guarantees absolute safety against losing an entire replica set or data loss caused by operational mistakes.

### 3.3. Consumer Ack vs. Offset

- **Queue:** a consumer receives a delivery, processes it, and sends `basic.ack` (or equivalent framework ack). The broker can delete the message from the queue after ack. Unacked messages can be redelivered.
- **Stream:** a reader tracks the **offset** of records in the log. Finishing a read does not delete the record; another group or the same group can reread it if it has not passed retention. How offsets are managed/committed depends on the API and application.

**Publisher confirm** is the point where the broker acknowledges responsibility for receiving a publish; it does not replace consumer ack or stream offsets. Regardless of type, messages can be duplicated when a publisher loses network before receiving a confirm; the system needs event identifiers and idempotent processing.

## 4. Classic Queue: The Traditional Work Queue

### 4.1. How Storage and Consumption Work

Classic queues fit the model of **one task delivered to one worker at a time**. When multiple workers consume the same classic queue, they compete to receive messages. After a worker succeeds and acks, the message no longer remains in the queue as a historical record to reread.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant X as Exchange
    participant Q as Classic queue
    participant W as Worker
    P->>X: publish(job)
    X->>Q: route
    Q->>W: deliver(job, deliveryTag)
    W->>W: process job
    W-->>Q: basic.ack(deliveryTag)
    Note over Q: Message removed from queue
```

Classic queues use RabbitMQ's queue storage structures on the node hosting the queue. The broker can use both RAM and disk to optimize operations; do not infer from RAM metrics alone whether messages are durably stored.

### 4.2. Durability and Fault-Tolerance Limits

A typical setup for critical classic queues includes:

```text
Exchange:    jobs.events       durable=true
Queue:       jobs.classic.q    durable=true, x-queue-type=classic
Message:     deliveryMode=2    (persistent)
Publisher:   confirm mode      (handle ack/nack/timeout)
Consumer:    manual ack after processing
```

**Durable queue** preserves the queue definition; **persistent message** supports content recovery across restarts; **publisher confirms** indicate the broker has accepted the message under confirm semantics. No single factor guarantees end-to-end exactly-once delivery.

In modern RabbitMQ releases, **classic queues no longer use the old classic mirrored queues model**; do not rely on legacy guides about "mirroring classic queues using `ha-mode` policies" to design modern HA. If you need replicated queue data that tolerates node failures, evaluate quorum queues.

### 4.3. When to Choose Classic?

Classic is reasonable when:

- Jobs are simple, recreatable if needed, or the classic queue's HA limits are acceptable.
- The application requires classic features such as **message priority**, **exclusive queues**, or **auto-delete** in an appropriate context.
- Workloads are small or have compatibility requirements that quorum queues/streams do not yet cover.
- You want to quickly test exchanges, bindings, consumers, acks, TTL, and dead-letter mechanics.

Classic should not be chosen solely because it feels "lighter" while ignoring recovery requirements when the hosting node fails. Benchmark using your actual message sizes, confirmation modes, consumer counts, and backlog depths.

## 5. Quorum Queue: Raft-Based Replication and Availability

### 5.1. Leader, Followers, and Majority Mechanics

A quorum queue is designed as a replica group operating under the **Raft** algorithm. One replica acts as the **leader** handling logical queue operations, while the remaining replicas follow and store data via consensus. To remain operational, a **majority of members must be able to coordinate** (quorum).

```mermaid
flowchart TB
    P["Publisher"] --> L["Node A<br/>Quorum leader"]
    L <-->|"Raft replication"| F1["Node B<br/>Follower"]
    L <-->|"Raft replication"| F2["Node C<br/>Follower"]
    L --> ACK["Publisher confirm<br/>once write conditions met"]
    L --> C["Consumer delivery"]
```

Example with a 3-replica group:

\[
\text{majority}(3)=\lfloor 3/2 \rfloor + 1 = 2.
\]

If one node in a three-replica group fails, **two members** remain healthy and able to communicate, so quorum can continue (after leader election if needed). If only **one** member remains, the queue lacks quorum to continue consensus-requiring operations. **One living RabbitMQ node does not imply the quorum queue is available.**

Do not confuse a list of broker addresses passed to the Java Client with quorum queue membership: multiple addresses only help **open a TCP connection** to a surviving node; they do not determine how many replicas a queue has.

### 5.2. Durability and Usage Characteristics

Quorum queues are designed for **durable, replicated storage**. Do not declare a quorum queue as transient or exclusive like a temporary classic queue. For quorum queues, the broker stores messages under the queue type's durable mechanics; **setting `deliveryMode=1` does not turn a quorum queue into a RAM-only queue**. Publisher confirmations should be used to know when the broker has accepted responsibility under quorum semantics.

Consumers still use **deliver → process → acknowledgement**, and messages are removed from the pending work set upon ack. Quorum queues **do not become replayable event logs** merely because they have multiple replicas.

Characteristics to consider:

- Writing and replicating across network/disk generally incurs higher overhead than a single-copy queue, in exchange for node fault tolerance when sufficient replicas exist.
- The health of the **leader, followers, quorum**, and inter-node communication matters; losing the leader triggers leader election and a brief interruption.
- Quorum queues have built-in handling for repeated failed deliveries and **delivery limit / poison-message** handling; default policies and details vary across RabbitMQ versions (for example, the 4.x generation has a default delivery-limit on quorum queues). Check your actual version's configuration, DLX, and dead-letter path.
- Some classic features like message priority and exclusive/auto-delete queues do not have equivalents on quorum queues. Do not assume identical feature sets across types.

### 5.3. When to Choose Quorum?

Suitable for queues handling payments, order recording, critical business orchestration, or jobs that must not be lost due to a single node failure, **provided the infrastructure has enough nodes and proper replica placement**. A quorum queue created on a **single-node broker** can still run quorum mechanics with one replica, but it **has no node fault tolerance** like a 3-replica group.

Do not pick quorum solely based on an "HA" label. Define failure tolerance targets, replica costs, throughput/latency goals, disk capacity, quorum-loss behavior, and how the application retries idempotently when publishes/acks are interrupted.

## 6. Stream: Append-Only Log and Offset-Based Replay

### 6.1. How Message Storage Differs from Queues

A RabbitMQ stream is an **offset-ordered log** where new records are **appended** to the end. Readers can start from a specific offset, from the beginning, from the end, or from positions supported by the API. **Reading a record does not delete that record from the stream.**

```mermaid
flowchart LR
    P["Event publishers"] --> S[("Stream: orders.events.stream<br/>offset 0,1,2,...N")]
    S --> A["Analytics reader<br/>reads own offset"]
    S --> U["Audit reader<br/>reads own offset"]
    S --> R["Replay reader<br/>rereads from old offset"]
```

Example stream `orders.events.stream` containing records:

```text
Offset 101: OrderCreated(ORD-1)
Offset 102: OrderPaid(ORD-1)
Offset 103: OrderCreated(ORD-2)
Offset 104: OrderCancelled(ORD-2)
```

Analytics might be reading at offset 104; audit might only be at 102. A new team rebuilding a report can start from offset 101 **if that data is still retained**. The publisher does not need to resend every message while the log still exists.

### 6.2. Retention vs. Acknowledgement

Classic/quorum queues typically free messages after ack. Streams keep records according to a **retention policy**, such as age (`x-max-age`) or size (`x-max-length-bytes`) where supported. Therefore:

- A consumer finishing all records in a stream **does not empty the log**.
- Multiple consumers/reader groups can read the same records without competing under traditional queue semantics.
- A consumer offline longer than retention may **no longer be able to reread the oldest records**; its saved offset might point to data deleted by retention.
- Stream storage grows with **write rate × retention duration** (plus replication factor/overhead), and does not immediately shrink just because consumers process quickly.

RabbitMQ streams are typically divided into **segments** for sequential writes and policy-based cleanup. Time/size retention should not be interpreted as classic queue message TTL or DLX: their goals and behaviors differ.

### 6.3. Ways to Access Streams

RabbitMQ allows interacting with streams via **AMQP 0-9-1** with certain limitations; applications aiming to leverage streams well should consider the **RabbitMQ Stream Protocol** and dedicated clients (typically on port `5552` when enabled/configured) or frameworks supporting streams.

Native stream clients generally provide explicit producer/consumer APIs, offset tracking, and replay handling. Streams can support scaling patterns such as **super streams / partitioning** when using suitable protocols/mechanisms, though they do not automatically guarantee global ordering across partitions.

**Do not treat `basic.ack` as a way to delete records from a stream.** When consuming streams via AMQP 0-9-1, consumption differs from normal queues and has specific ack/offset requirements; consult version-specific docs/APIs. Design offset storage, reading progress, and idempotency per application policy.

### 6.4. When to Choose Stream?

Streams fit event-log-level event sourcing, replayable audit trails, stream analytics, multi-reader integration, and historical processing. They **do not automatically replace a source-of-truth database** or guarantee infinite retention: retention, backups, permissions, and recovery procedures must still be designed.

If a workload simply needs "a job processed once and gone," using a stream adds unnecessary offset and lifecycle complexity. If multiple readers must replay events, plain classic/quorum queues do not provide equivalent replay semantics.

## 7. Comparing a Message's Lifecycle Across the Three Models

Consider the same `OrderCreated(eventId=evt-1001)` event sent into three independent targets.

### 7.1. After the Publisher Sends

1. **Classic:** the broker holds the message in the classic queue, possibly persisting it if the queue is durable and the message requests persistence.
2. **Quorum:** the message is recorded under Raft/replica queue semantics; publisher confirm signals the broker accepted it under that mechanism.
3. **Stream:** a new record is appended to the end of the log and assigned an offset; consumers can use offsets to track progress.

### 7.2. After the Consumer Processes

| State | Classic | Quorum | Stream |
|---|---|---|---|
| Newly received, unprocessed | Message awaiting delivery / unacked | Message awaiting delivery / unacked | Record ready for readers by offset |
| Consumer succeeds | Sends acknowledgement | Sends acknowledgement | Reader advances offset and may checkpoint |
| Upon completion | Message is removed from queue | Message is removed from queue work set | Record remains until removed by retention |
| Another consumer arrives late | Cannot read already-acked message | Cannot read already-acked message | Can read old records if within retention |
| Consumer crashes mid-processing | Unacked delivery can be redelivered | Unacked delivery can be redelivered; subject to delivery limit | Reader typically rereads from chosen/checkpointed position |
| Want to delete historical data | Acked messages are gone; unprocessed queue can be purged | Similar, though quorum operations apply | Adjust retention / delete stream with care |

**Do not confuse "read" with "deleted".** In queues, ack affects message lifecycle. In streams, records are retained by policy, allowing the same event to serve multiple analytics or replay use cases.

### 7.3. Regarding Message Ordering

A queue can deliver messages in enqueue order under simple conditions, but **multiple consumers, requeues, priorities, retries, and failures** can make business processing order differ from publish order. Quorum queues also do not turn parallel processing into strictly ordered business execution.

Streams preserve order **by offset within each stream/partition**. When using multiple partitions/super streams, do not assume total order across all partitions. If ordering by `orderId` is needed, design partitioning keys, consumer assignment, and keyed sequential processing appropriately.

## 8. Java AMQP Client: Declaring Classic, Quorum, and Stream

RabbitMQ Java Client lets you declare queues with `queueDeclare` and pass `x-queue-type` in queue arguments. Each queue should have its **own name**, because **you cannot convert an existing queue from classic to quorum/stream simply by redeclaring it with the same name**.

### 8.1. Creating the Three Resources in a Lab

The example below uses Java 17+, RabbitMQ Java Client (AMQP 0-9-1), and the `RABBITMQ_URI` environment variable. The broker/vhost must grant declaration permissions and support the respective queue types. The stream protocol plugin is not strictly required for this AMQP declaration snippet; to consume streams with a native client, the environment needs the dedicated stream protocol listener enabled and open.

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public class DeclareStorageModels {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_URI");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                "lab.storage.x", BuiltinExchangeType.DIRECT, true
            );

            channel.queueDeclare(
                "lab.jobs.classic.q",
                true, false, false,
                Map.of("x-queue-type", "classic")
            );
            channel.queueDeclare(
                "lab.jobs.quorum.q",
                true, false, false,
                Map.of("x-queue-type", "quorum")
            );
            channel.queueDeclare(
                "lab.audit.events.stream",
                true, false, false,
                Map.of(
                    "x-queue-type", "stream",
                    "x-max-length-bytes", 100_000_000L,
                    "x-max-age", "1D"
                )
            );

            channel.queueBind(
                "lab.jobs.classic.q", "lab.storage.x", "jobs.classic"
            );
            channel.queueBind(
                "lab.jobs.quorum.q", "lab.storage.x", "jobs.quorum"
            );
            channel.queueBind(
                "lab.audit.events.stream", "lab.storage.x", "events.stream"
            );
            System.out.println("Declared all three resource types");
        }
    }
}
```

**Code explanation:**

- Each `queueDeclare` creates/verifies a resource with a different queue type in the **same vhost**.
- `durable=true` is appropriate for quorum queues and streams; they are not used like temporary exclusive/auto-delete classic queues.
- `x-max-length-bytes` and `x-max-age` are examples of **stream retention**, not `x-message-ttl`, nor a promise that every record stays for exactly 24 hours at every instant.
- Vhost, broker version, and policies can affect argument defaults/validity. Changing immutable arguments on an existing queue can cause `PRECONDITION_FAILED`.

On a single-node lab, all queue types can be declared to explore the API, but **you cannot evaluate quorum failover** without a cluster with enough nodes and replicas.

### 8.2. Publishing One Message to Each Target

The following snippet can be placed inside the `try` block with the created `Channel` after topology declaration:

```java
import com.rabbitmq.client.AMQP;
import java.nio.charset.StandardCharsets;

channel.confirmSelect();
AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
    .messageId("evt-1001")
    .contentType("application/json")
    .deliveryMode(2)
    .build();
byte[] payload = """
    {"eventId":"evt-1001","eventType":"OrderCreated",
     "orderId":"ORD-1001"}
    """.getBytes(StandardCharsets.UTF_8);

channel.basicPublish(
    "lab.storage.x", "jobs.classic", true, properties, payload
);
channel.basicPublish(
    "lab.storage.x", "jobs.quorum", true, properties, payload
);
channel.basicPublish(
    "lab.storage.x", "events.stream", true, properties, payload
);
channel.waitForConfirmsOrDie(10_000);
```

In the example, all three messages share the same body to **compare storage semantics**, though logically they are three separate publishes. To detect unroutable messages when `mandatory=true`, the application must add a `ReturnListener` and correlate returns with confirms/correlation; a successful confirm **does not prove** a destination queue existed if routing was wrong.

For classic queues, `deliveryMode(2)` supports persistent messages when the queue is durable; for quorum and streams, storage durability is determined by the resource type's own mechanics. Do not rely on setting `deliveryMode` to 1 to bypass durable storage on quorum/streams.

### 8.3. Classic/Quorum Consumer: Process Then Ack

```java
import java.nio.charset.StandardCharsets;

channel.basicQos(10);
channel.basicConsume(
    "lab.jobs.quorum.q",
    false, // manual acknowledgement
    (consumerTag, delivery) -> {
        long tag = delivery.getEnvelope().getDeliveryTag();
        try {
            String json = new String(
                delivery.getBody(), StandardCharsets.UTF_8
            );
            // DEMO: in production, validate, deduplicate,
            // and commit business work before acking.
            System.out.println("Processed: " + json);
            channel.basicAck(tag, false);
        } catch (Exception exception) {
            // Design proper DLX/DLQ and retries before using.
            channel.basicNack(tag, false, false);
        }
    },
    consumerTag -> { }
);
```

Change the queue name to `lab.jobs.classic.q` to test on the classic queue. The code assumes `channel` belongs to a long-lived open connection; **do not close the connection right after `basicConsume`** when expecting messages. Without a DLX, `basicNack(requeue=false)` can discard the message. For quorum queues, redelivery limits and DLX should also be configured/observed to avoid poison-message loops.

### 8.4. Stream Consumer via AMQP 0-9-1: Reading from an Offset

RabbitMQ supports stream operations over AMQP 0-9-1 within protocol limits. Example consumer choosing to read from the **start of the stream** using consumer argument `x-stream-offset`:

```java
import java.nio.charset.StandardCharsets;
import java.util.Map;

channel.basicConsume(
    "lab.audit.events.stream",
    true, // AMQP stream consume uses no-ack; does not delete records
    Map.of("x-stream-offset", "first"),
    (consumerTag, delivery) -> {
        Object offset = delivery.getProperties().getHeaders()
            .get("x-stream-offset");
        System.out.println(
            "offset=" + offset + ", body=" +
            new String(delivery.getBody(), StandardCharsets.UTF_8)
        );
    },
    consumerTag -> { }
);
```

This is a **separate illustration** for streams; do not run it concurrently with the queue consumer above on the same `Channel` without proper channel/thread management. To reread, you can start a new consumer at offset `first` or a specific supported offset, **as long as the records remain within retention**. Do not use `basicAck` to "delete" stream records; consumption and offset mechanics differ from traditional queues.

For real stream workloads, use the **RabbitMQ Stream Java Client** or supported stream integrations to manage offsets/checkpoints, stream protocol connections, batching, and throughput. The calls above illustrate AMQP semantics, not a high-throughput stream application pattern.

## 9. Spring AMQP: Expressing Queue Types as Beans

Spring AMQP provides `QueueBuilder` for queue topology. An example configuration showing the types:

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class StorageModelsConfig {
    @Bean
    public Declarables storageTopology() {
        DirectExchange exchange =
            new DirectExchange("lab.storage.x", true, false);
        Queue classic = QueueBuilder
            .durable("lab.jobs.classic.q")
            .withArgument("x-queue-type", "classic")
            .build();
        Queue quorum = QueueBuilder
            .durable("lab.jobs.quorum.q")
            .quorum()
            .build();
        Queue stream = QueueBuilder
            .durable("lab.audit.events.stream")
            .stream()
            .withArgument("x-max-age", "1D")
            .withArgument("x-max-length-bytes", 100_000_000L)
            .build();

        return new Declarables(
            exchange, classic, quorum, stream,
            BindingBuilder.bind(classic).to(exchange)
                .with("jobs.classic"),
            BindingBuilder.bind(quorum).to(exchange)
                .with("jobs.quorum"),
            BindingBuilder.bind(stream).to(exchange)
                .with("events.stream")
        );
    }
}
```

**Library version note:** `QueueBuilder.stream()` and stream components require a supporting Spring AMQP version. If your project does not yet support this helper method, declare `x-queue-type=stream` directly via arguments rather than assuming a newer API exists. Avoid mixing application topology management permissions with infrastructure tools if your organization prefers centralized management.

For classic/quorum, listeners can use `@RabbitListener(queues="lab.jobs.quorum.q")` and `RabbitTemplate` publishes to the bound routing key. **Spring AMQP stream integration** provides dedicated containers/templates for streams; do not assume traditional queue listeners with manual ack behave identically on streams. Pick the right container/consumer protocol for your goal and verify framework version support.

### Including Queue Type in Deployment Configuration

Do not change `x-queue-type` on a queue that already holds data without a migration plan. Storage type is a topology decision, not a message parameter you can swap in `RabbitTemplate.convertAndSend`.

If using Spring Boot, explicitly configure vhost, credentials, TLS, and publisher confirms; message converters/schemas serve an independent role. Spring AMQP `AcknowledgeMode.AUTO` means the container typically acks after the listener finishes successfully, **not** AMQP `autoAck=true` immediately upon delivery.

## 10. Hands-On Lab: Same Event, Three Different Outcomes

### 10.1. Preparing the Environment

Use a **dedicated lab RabbitMQ** instance with the Management UI and a vhost/account permitted to configure/publish/consume. For a local lab, the Management UI is usually at `http://localhost:15672` and the AMQP client uses port `5672`; stream-native protocol uses a dedicated listener/port when enabled.

Create the three differently named resources from Section 8. If the Management UI offers a **Type** dropdown, select `classic`, `quorum`, `stream` respectively; for the stream, set bounded retention. Some broker versions or policies may restrict these choices; if so, use the Java API or a supporting lab environment instead of forcing a type change on an existing queue.

**Never perform purge, delete, restart, or failover tests on a production broker or shared cluster.**

### 10.2. Experiment A — Classic Queue

1. Publish 3 messages with distinct `eventId` values using routing key `jobs.classic` to `lab.storage.x`.
2. Inspect `Ready` on `lab.jobs.classic.q`. With no consumer, expect it to increase by 3.
3. Run a manual-ack consumer or **Get messages** with an Ack mode in the lab UI.
4. Once all three messages are acked, `Ready` drops to 0 if no other messages arrived.
5. Start a new consumer: you cannot reread the three acked messages using normal subscription operations.

**Explanation:** processed data is no longer retained as a historical record in the queue, so replay requires another event store (stream, DB, object storage...).

### 10.3. Experiment B — Quorum Queue

1. Publish 3 messages with routing key `jobs.quorum`.
2. Have a manual-ack consumer process them and watch `Ready`/`Unacked` drop on completion; ultimately, acked messages cannot be replayed like in a stream either.
3. Observe **queue type = quorum**, the leader, and the replica/member list if your lab version's Management UI shows them.
4. If you have a **three-node lab cluster** with a queue actually replicated across three members, you can test disconnecting **one** node under an approved scenario and verify quorum remains. Note the leader election phase and continued publish/consume capability.
5. Do not conclude from a **single-node** experiment that a quorum queue already tolerates losing a node.

**Explanation:** quorum's strength is a **durable replicated work queue**, not keeping an acked event log for historical queries.

### 10.4. Experiment C — Stream and Replay

1. Publish 3 records with routing key `events.stream` to `lab.audit.events.stream`.
2. Open a stream consumer starting at offset `first` to read all three records; note `x-stream-offset` or client-provided offsets.
3. Close this consumer, then open a new consumer also starting at `first`.
4. As long as data remains within retention, the second consumer can **reread the same three records** even after the first consumer finished reading them.
5. Set a short retention in a **dedicated lab** and observe old records being removed per policy. Do not assume records are deleted merely because a consumer finished reading.

**Explanation:** streams serve multiple readers and replay; you must monitor retention/disk because records persist independently of reads.

### 10.5. Observation Log Table

| Check | Classic | Quorum | Stream |
|---|---|---|---|
| Publish to fresh resource, message present | Yes | Yes | Yes |
| After worker completes | Message acked and removed from queue | Message acked and removed from queue | Reader advances offset; record not deleted |
| Can a new reader reread processed records? | No | No | Yes, while within retention |
| Node fault tolerance on a 1-node broker | No | No | No |
| HA possible with sufficient replicas/nodes | Classic lacks legacy mirrored queues | Yes, based on majority | Yes, depending on replication and leader design |
| Storage footprint after reading finishes | Shrinks with message ack/cleanup | Shrinks with message ack/cleanup and internal log compaction | Log retained per retention policy |

## 11. Failure Scenarios to Design For Upfront

| Failure | Classic | Quorum | Stream |
|---|---|---|---|
| Broker restart with intact storage | Durable queue + persistent message can recover | Data recovers per quorum semantics and replica state | Records kept per stream storage and retention |
| Node hosting queue is lost | Queue may become unavailable | Can recover if quorum remains | Depends on leader/replicas and cluster state |
| Consumer succeeds but ack is lost | Can redeliver | Can redeliver and hits delivery limit | Reader can reread from prior checkpoint/offset |
| Publisher confirm is lost | Retry can produce duplicates | Retry can produce duplicates | Retry can produce duplicate records unless dedup is used properly |
| Consumer too slow | Ready/unacked grows | Ready/unacked grows; replication/limits affected | Lag grows; retention may age out old offsets before reading |
| Permanently failing message | Needs nack/DLX/DLQ and retry strategy | Needs DLX/delivery-limit and explicit retry | Needs record error handling, skip/side output/dead-letter at app or integration layer |
| Disk nearly full | Can trigger resource alarms | Replicas writing data face disk/network pressure | Segment retention and replicas consume space; requires alerting |

**Do not equate durability with duplicate-free delivery.** Even with replicated queues or persistent streams, lost confirms and lost acks/checkpoints can still leave the application uncertain of the outcome. `eventId`, unique constraints, transactional outbox/inbox, and safe replay/retry strategies remain essential techniques.

## 12. Sizing, Backpressure, and Security

### 12.1. Size by Workload Instead of a "Fast" Label

A rough estimate for stream logical storage can use:

\[
\text{logical bytes} \approx
\text{events/sec} \times \text{bytes/event} \times \text{retention seconds}.
\]

If a stream is replicated across multiple replicas, total physical disk usage can be several times higher, plus index, segment, and broker mechanism overhead. Only real measurement tells you what to provision.

For classic/quorum queues, backlog growth rate depends on:

\[
\Delta \text{backlog}
\approx \text{publish rate} - \text{successful processing rate}.
\]

When publishers outpace consumers long enough, queues accumulate messages, consume disk, and put pressure on memory/disk. Monitor `Ready`, `Unacked`, prefetch, consumer count, processing latency, publisher confirm latency, and queue limits.

### 12.2. Protective Mechanisms

- **Classic:** consider `x-message-ttl`, `x-max-length`, overflow policies, DLX, prefetch, and consumer concurrency.
- **Quorum:** also account for Raft replication cost, quorum health, delivery limit, dead-lettering, and limit configurations supported by your version.
- **Stream:** manage retention `x-max-age`/`x-max-length-bytes`, disk/segments, replica count, producer/consumer counts, lag, and replay frequency.

Do not force all resource types into one identical parameter set: queue per-message TTL, priority, ack, and dead-lettering are not equivalent to stream offsets/retention.

### 12.3. Security and Cluster Operations

Application accounts should only receive the necessary `configure`/`write`/`read` permissions on the right vhost; separate topology declaration permissions from publish/consume permissions if organizational workflow requires it. Use TLS for AMQP or Stream Protocol, manage passwords/certificates via secrets, and avoid logging sensitive business payloads.

In clusters, monitor **leader, replicas, quorum, disk free, memory alarms, connection churn**, and network partitions. Multiple RabbitMQ nodes do not mean every queue is automatically replicated; inspect the exact queue type and replica count of **each resource**.

## 13. Guide to Choosing and Migrating Models

### 13.1. Choosing by Business Requirement

```mermaid
flowchart TD
    A["Workload needs RabbitMQ"] --> R{"Must reread history<br/>after consumers finish?"}
    R -->|Yes| S["Consider Stream<br/>offset + retention + replay"]
    R -->|No| H{"Must tolerate single-node loss<br/>with sufficient replicas/quorum?"}
    H -->|Yes| Q["Consider Quorum queue<br/>durable + replicated work queue"]
    H -->|No| C["Consider Classic queue<br/>simple work queue / suitable features"]
    S --> O["Validate with benchmarks and failure tests"]
    Q --> O
    C --> O
```

Some examples:

| Workload | Initial Choice | Additional Considerations |
|---|---|---|
| Sending recreatable notification emails | Classic queue | Whether durable/persistent is needed, retry/DLQ, consumer concurrency |
| Processing critical payment commands | Quorum queue | 3+ nodes as appropriate, quorum availability, idempotency, confirms, outbox |
| Audit trail requiring replay | Stream | Retention, backup, access permissions, replay, and offset storage |
| Event analytics with multiple consumer groups | Stream | Stream protocol, partitioning, throughput, consumer lag |
| Temporary reply queue tied to a connection | Classic queue | Exclusive/auto-delete and lifecycle |
| Tasks truly needing message priority | Classic queue (if suitable) | Priority behavior, fairness, and queue type limits |

No single type is optimal for every system. In a real RabbitMQ module, **all three can coexist**: quorum for critical commands, classic for temporary tasks, and streams for event history.

### 13.2. Migration Is Not Changing One Argument

If queue `orders.jobs.q` already exists with type `classic`, changing `x-queue-type` to `quorum` in Java/Spring and redeclaring **does not automatically migrate messages**. Changing queue type can trigger `PRECONDITION_FAILED`; the transition must be designed as a migration process:

1. Inventory existing backlog, consumers, bindings, and cutover strategy.
2. Create a **new resource with a new name** and the desired queue type/retention/replication.
3. Deploy consumers compatible with the new storage model and payload/schema.
4. Shift publisher routing or add bindings as planned; if using dual-write/bridging, control duplicates and ordering.
5. Reconcile backlog, missing/duplicate messages, and error rates before retiring the old resource.
6. Delete the old queue/stream only after retention and recovery criteria are satisfied.

**Moving from a queue to a stream** also changes consumer semantics: from ack/remove-message to offset/replay and retention. Do not merely edit `x-queue-type` and leave all manual-ack logic unchanged.

## 14. Self-Assessment and Summary

### Review Questions

1. Why can a durable classic queue survive a restart yet still fail to survive total loss of the node hosting it?
2. With a 3-replica quorum queue, can it keep operating if 1 replica is lost? What if only 1 replica remains?
3. Does a stream consumer reading record offset 120 cause that record to disappear?
4. Why are two consumers reading one queue different from two consumer groups reading the same stream?
5. Does `deliveryMode=1` turn a quorum queue into RAM-only temporary storage?
6. To convert an existing queue from classic to quorum, can you just change the argument and redeploy?
7. Why are publisher confirms and idempotency still needed even when data is replicated?

**Short answers:**

1. Durability supports recovery when storage data remains intact; classic queues lack automatic quorum replication.
2. It can continue when 2/3 replicas are healthy and communicating; with only 1/3, majority is lost.
3. No. Records are kept until retention removes them, enabling replay.
4. Queues split deliveries and acks delete work; stream readers have independent offsets and reading does not delete records.
5. No. Quorum queues persist data according to the queue type's mechanics.
6. No. A controlled migration, new resource, and cutover plan are required.
7. Confirms/acks can be lost on disconnects; applications can retry and create duplicates, requiring `eventId` and idempotent handling.

**Conclusion:** **Classic queues** are traditional work queues; **quorum queues** retain queue semantics while adding replication/consensus to tolerate node failures while a majority remains; **streams** are append-only logs for multiple readers and offset-based replay with retention. The right choice starts with asking: *should an event be processed once and leave the queue, does the queue need HA, or must history remain readable for replay?* Only then tune durability/persistence, publisher confirms, consumer acknowledgements, retry/DLQ, backpressure, TLS, sizing, and cluster operations to fit.
