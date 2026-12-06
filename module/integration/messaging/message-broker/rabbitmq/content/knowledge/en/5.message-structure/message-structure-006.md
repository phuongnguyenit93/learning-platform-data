# `deliveryMode` and Message Persistence Semantics in RabbitMQ

## 1. Context: Message Sent—What Happens If the Broker Restarts?

In an asynchronous messaging system using RabbitMQ, the order service emits an `OrderCreated` event through an exchange, the broker routes it into a queue, and a consumer later processes and acknowledges it. Suppose the consumer has not received it yet when RabbitMQ restarts: **will the message still be in the queue?**

The answer depends on multiple factors, including **per-message `deliveryMode`**, queue **`durable` property and queue type**, broker storage mechanisms, **publisher confirms**, expiration/queue-limit policies, and the type of failure that occurred.

`deliveryMode` is a **message basic property** in AMQP 0-9-1, supplied by the publisher when sending. It tells the broker whether a message belongs to **non-persistent** or **persistent** mode. It is a **per-message** attribute, not a flag that turns an exchange or queue into a durable resource.

Lesson objectives:

1. Distinguish `deliveryMode=1` and `deliveryMode=2`.
2. Understand the relationship between persistent messages, durable queues, durable exchanges, and bindings.
3. Recognize the guarantee boundaries of publisher confirms and consumer acknowledgements.
4. Understand differences between classic queues and quorum queues.
5. Configure delivery mode with RabbitMQ Java Client and Spring AMQP.
6. Practice verification, analyze message loss/duplication windows, and select suitable configurations.

## 2. Where Does `deliveryMode` Live in a Message?

### 2.1. What Makes Up a Publish Operation?

```mermaid
flowchart LR
    P["Publisher"]
    M["AMQP message<br/>Properties: deliveryMode=2,<br/>messageId, contentType<br/>Body: JSON bytes"]
    X{"Exchange<br/>orders.events"}
    Q[("Queue<br/>orders.created.q")]
    C["Consumer"]
    P -->|"basic.publish<br/>routing key=orders.created"| M
    M --> X
    X -->|"matching binding"| Q
    Q -->|"basic.deliver"| C
```

Information at publish time can be divided into:

| Part | Example | Role |
|---|---|---|
| **Exchange name** | `orders.events` | Specifies the existing exchange to which the publisher sends. |
| **Routing key** | `orders.created` | Matched against bindings by the exchange to select queues. |
| **Message body** | JSON containing `orderId`, `eventId` | Business payload; the broker does not interpret JSON automatically. |
| **Basic properties** | `deliveryMode`, `contentType`, `messageId`, `expiration` | **Per-message** metadata, including the persistence request. |
| **Queue declaration** | `durable=true`, `x-queue-type=classic` or `quorum` | Queue resource configuration, existing independently of messages. |

Example JSON body:

```json
{
  "eventId": "evt-9001",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "ORD-9001",
  "createdAt": "2026-11-28T03:00:00Z"
}
```

The `deliveryMode` value **does not live inside the JSON above**. You could add a JSON field named `deliveryMode`, but RabbitMQ treats it as opaque application data and will not use it to decide persistence. It must be passed via **AMQP `BasicProperties`** or the framework's equivalent API.

### 2.2. Two Key Values in AMQP 0-9-1

| `deliveryMode` | Common Name | Meaning to RabbitMQ |
|---|---|---|
| `1` | **Non-persistent / transient** | The message does not request persistent storage via delivery mode. On classic queues, do not rely on this message surviving a broker restart. |
| `2` | **Persistent** | Publisher requests the broker handle the message in persistent mode; in a **durable classic queue**, this is an essential condition for potential recovery after restart. |

In Java Client, you write it as:

```java
AMQP.BasicProperties persistentProperties =
    new AMQP.BasicProperties.Builder()
        .deliveryMode(2)
        .contentType("application/json")
        .messageId("evt-9001")
        .build();
```

When `deliveryMode` is unset, do not assume the message is persistent. In the AMQP 0-9-1 model, a message not marked persistent is typically treated as non-persistent. Some frameworks have **their own defaults** (for instance, Spring AMQP's `MessageProperties` typically defaults to persistent delivery mode); verify actual message properties rather than inferring from payload or queue name.

**Persistent does not mean the message is flushed to disk the instant `basic.publish` returns on the client.** Receiving and persisting/replicating the message occur asynchronously; the publisher needs a confirmation mechanism to know the broker accepted responsibility for the publish.

## 3. How Does a Durable Queue Differ from a Persistent Message?

### 3.1. `durable` Is a Topology Property

When declaring a queue:

```java
channel.queueDeclare(
    "orders.created.q",
    true,  // durable queue
    false, // exclusive
    false, // autoDelete
    null
);
```

`durable=true` indicates that the **queue definition** should survive a broker restart. Whether messages inside that queue are recovered also depends on `deliveryMode`, queue type, and whether the broker confirmed accepting the message.

Exchanges can also be declared `durable=true`. A durable exchange and durable bindings preserve **routing paths** across restarts; they **do not replace** message persistence. A message routed through a durable exchange into a non-durable queue still cannot rely on that queue to survive a restart.

### 3.2. Baseline Matrix for Classic Queues

Assuming the message has not been acked by a consumer, has not expired via TTL, has not been purged/dropped, and no out-of-scope storage failure occurred:

| Queue | Message | What to Expect After Broker Restart? |
|---|---|---|
| **Non-durable classic** | `deliveryMode=1` | Queue is not retained as a durable resource; message cannot be considered persistent. |
| **Non-durable classic** | `deliveryMode=2` | A persistent message alone **cannot save** a non-durable queue from disappearing on restart. |
| **Durable classic** | `deliveryMode=1` | Queue definition survives, yet transient messages **are not guaranteed to recover** across restarts. |
| **Durable classic** | `deliveryMode=2` | Required combination for RabbitMQ to recover messages from durable storage; requires publisher confirms and consideration of disk/node failures. |

This matrix describes **classic queues** and does not apply mechanically to quorum queues. Non-persistent messages may still be **temporarily paged to disk as an implementation detail** for memory management. Seeing data on disk **does not turn** a transient message into one guaranteed to recover across a restart.

### 3.3. Common Durable Setup

```text
Durable exchange:  orders.events      (direct/topic)
Durable queue:     orders.created.q
Binding:           orders.events -- orders.created --> orders.created.q
Message property:  deliveryMode = 2
Publisher:         publisher confirms enabled
Consumer:          manual ack after successful processing
```

This combination equips the **publisher → broker → queue → consumer** path with mechanisms to handle common failures. Still, it does not promise *exactly-once business execution*: publishers can retry and create duplicates; consumers can commit work while an ack gets lost, triggering redelivery.

## 4. Role of Publisher Confirms When Persistence Matters

### 4.1. What Does `basic.publish` Returning Not Tell You?

In RabbitMQ Java Client, a successful `channel.basicPublish(...)` call normally only indicates that the client wrote protocol frames onto the network connection; it does not mean the broker durably stored the message or routed it to the intended queue.

**Publisher confirms** are the mechanism where the broker replies with `basic.ack`/`basic.nack` on the **publishing channel** so the publisher knows the broker accepted responsibility per queue/exchange semantics. For durable classic queues with persistent messages, a successful confirm is emitted once relevant durability conditions are met. For quorum queues, confirm corresponds to quorum acceptance/replication. Confirms are independent of whether a consumer has finished processing.

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant B as RabbitMQ broker
    participant Q as Durable queue
    participant C as Consumer
    P->>B: basic.publish(deliveryMode=2)
    B->>Q: Route / persist message
    B-->>P: publisher basic.ack (confirm)
    Q-->>C: basic.deliver
    C->>C: Process and commit business work
    C-->>B: consumer basic.ack
```

Broker publisher confirms and message deliveries **can interleave**. The diagram emphasizes **two independent acknowledgements**:

- **Publisher confirm:** broker ↔ publisher, confirming responsibility for accepting the message.
- **Consumer acknowledgement:** consumer ↔ broker, confirming a delivery was processed so the broker can remove the message from the queue.

### 4.2. Confirms Do Not Replace Unroutable Detection

If a publisher sends to an existing exchange with a routing key matching no bindings, the broker may still **confirm `ack` despite zero target queues**. To detect this, use `mandatory=true` and handle **`basic.return`** or the framework's publisher-returns callback alongside confirms.

If the exchange does not exist, the broker may close the channel with a protocol error. That is distinct from an unroutable message; never rely solely on a confirm timeout to diagnose the cause.

### 4.3. Timeouts and Disconnects Create Ambiguous States

Suppose:

1. Publisher sends `evt-9001` with `deliveryMode=2`.
2. Broker persists/accepts the message sufficiently to confirm.
3. Network drops before the publisher reads the confirm.
4. Publisher hits a timeout and retries sending.

This can produce **two copies of the same event**. Persistence and publisher confirms help prevent message loss, yet **do not deliver exactly-once guarantees**. Publishers should keep `eventId` constant across retries, and consumers must enforce idempotency—e.g., recording `eventId` under a database unique constraint.

## 5. Java Client: Sending Persistent Messages and Waiting for Confirm

Example using RabbitMQ Java Client (`com.rabbitmq:amqp-client`, 5.x API) and Java supporting text blocks. Broker URI is configured via `RABBITMQ_URI`, with vhost/user authorized to declare exchanges, queues, bindings, and publish. Intended to illustrate the path; in real systems, topology is usually managed through explicit deployment workflows.

### 5.1. Complete Publisher

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;

public class PersistentOrderPublisher {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Thiếu RABBITMQ_URI");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            // Declare topology used in this example.
            channel.exchangeDeclare(
                "orders.events", BuiltinExchangeType.DIRECT, true
            );
            channel.queueDeclare(
                "orders.created.q", true, false, false, null
            );
            channel.queueBind(
                "orders.created.q", "orders.events", "orders.created"
            );

            channel.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener(returnedMessage -> {
                returned.set(true);
                System.err.println(
                    "Unroutable: " + returnedMessage.getReplyText()
                );
            });

            String json = """
                {"eventId":"evt-9001","eventType":"OrderCreated",
                 "schemaVersion":1,"orderId":"ORD-9001"}
                """;
            AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                    .deliveryMode(2)              // persistent
                    .contentType("application/json")
                    .messageId("evt-9001")
                    .build();

            channel.basicPublish(
                "orders.events",
                "orders.created",
                true, // mandatory: request basic.return if unroutable
                properties,
                json.getBytes(StandardCharsets.UTF_8)
            );
            channel.waitForConfirmsOrDie(5_000);
            if (returned.get()) {
                throw new IllegalStateException("Không có queue phù hợp");
            }
            System.out.println("Broker đã confirm evt-9001");
        }
    }
}
```

In this **single-message** example, `waitForConfirmsOrDie(5_000)` waits for confirm on the publish channel; the return callback captures unroutable messages. Per AMQP/RabbitMQ behavior, the return for an unroutable mandatory message arrives before its corresponding confirm. For asynchronous high-throughput publishers, correlate confirm sequence numbers and returns precisely; **a single shared `AtomicBoolean` is insufficient for matching individual outcomes**.

If `orders.created.q` already exists with different arguments, `queueDeclare` may fail with `PRECONDITION_FAILED` instead of altering the existing resource. The example uses a default **durable classic queue** under standard broker settings; do not reuse this code to convert an existing queue into a quorum queue.

### 5.2. Switching Modes to Compare

Change only the basic property builder line:

```java
.deliveryMode(1)  // non-persistent
```

Exchange, queue, and routing key remain unchanged. Messages publish and arrive normally at consumers while the broker stays up. The crucial difference emerges regarding **recovery guarantees across restarts or failures**; never conclude a message is persistent merely because "it appeared in the queue."

### 5.3. Sample Consumer: Ack After Processing

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

public class OrderConsumer {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(System.getenv("RABBITMQ_URI"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.basicQos(10);
            channel.basicConsume(
                "orders.created.q",
                false, // manual ack: do not auto-ack upon delivery
                (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope().getDeliveryTag();
                    try {
                        String body = new String(
                            delivery.getBody(), StandardCharsets.UTF_8
                        );
                        // DEMO: replace with validation, idempotency, and
                        // a successfully committed business transaction.
                        System.out.println("Đã xử lý: " + body);
                        channel.basicAck(tag, false);
                    } catch (Exception error) {
                        // Configure DLX if you want to retain failed messages.
                        channel.basicNack(tag, false, false);
                    }
                },
                consumerTag -> { }
            );
            new CountDownLatch(1).await(); // run until stopped
        }
    }
}
```

This only illustrates ack ordering. In real applications, **printing to the console is not a business transaction**. When modifying data, commit first and ack afterward. Without a DLX, `basicNack(..., requeue=false)` may drop the message; transient errors should have bounded retries with delay. Never use `deliveryTag` to detect duplicates: the tag is valid only on the channel that delivered that message.

## 6. Spring AMQP: `MessageDeliveryMode.PERSISTENT`

Spring AMQP provides the `MessageDeliveryMode` enum. When creating messages or publishing via `RabbitTemplate`, you can set it explicitly:

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String json, String eventId) {
        rabbitTemplate.convertAndSend(
            "orders.events",
            "orders.created",
            json,
            message -> {
                MessageProperties p = message.getMessageProperties();
                p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                p.setContentType(MessageProperties.CONTENT_TYPE_JSON);
                p.setMessageId(eventId);
                return message;
            }
        );
    }
}
```

In Spring AMQP, `MessageProperties` typically defaults to persistent delivery mode in common versions; setting it **explicitly** documents the reliability contract and avoids hidden assumptions about converters or other code. When publishing non-persistent messages for experiments, explicitly set `MessageDeliveryMode.NON_PERSISTENT`.

To enable publisher confirms and unroutable detection in a properly configured Spring Boot application:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
```

Then configure `RabbitTemplate` with `mandatory=true` and the required callbacks/correlation data. Those settings **do not automatically** handle timeouts, nacks, or returns; the application must decide retry logic and publish status tracking. When sending Java objects, configure a JSON message converter and agree on schemas rather than merely stamping `contentType=application/json` onto an unserialized body.

### Delivery Mode Is Not Ack Mode

| Setting | Set By | What Question Does It Answer? |
|---|---|---|
| `deliveryMode=PERSISTENT` | Publisher / message properties | Should the message be stored in persistent mode? |
| Publisher confirm | Publisher enabled on channel/connection factory | Did the broker accept responsibility for the publish? |
| Spring listener `AcknowledgeMode.AUTO` | Listener container | Should the container ack after the listener succeeds per framework rules? |
| `AcknowledgeMode.MANUAL` | Listener container | Does application code explicitly call `basicAck`/`basicNack`? |
| AMQP `autoAck=true` | Consumer `basic.consume` | Does the broker consider the message acked immediately upon delivery without waiting? |

Specifically, **`AcknowledgeMode.AUTO` in Spring AMQP is not equivalent to AMQP `autoAck=true`**: in AUTO mode, the listener container normally acknowledges after listener execution succeeds.

## 7. How Do Quorum Queues and Classic Queues Differ on Persistence?

### 7.1. Classic Queues

For **durable classic queues**, persistent delivery mode is an essential piece of message recovery. The broker optimizes data management between RAM and disk, so never judge persistence by watching RAM or disk I/O at a single instant.

Publisher confirms help an application distinguish publishes accepted under confirmation semantics from **indeterminate** outcomes. However, if a node or storage medium fails unrecoverably, a single copy on one node can still be lost. **Durability (recovering across restart)** and **high availability (continuing to operate when a node fails)** are distinct requirements.

### 7.2. Quorum Queues

A **quorum queue** is a replicated, consensus-based queue designed for workloads needing high reliability and availability across a cluster of nodes. Quorum queues are **durable queues** that persist messages using their own queue durability mechanism; they do not distinguish transient vs. persistent via `deliveryMode` the same way classic queues do.

In RabbitMQ, a message published with `deliveryMode=1` to a quorum queue is still handled using the quorum queue's persistent storage mechanism; do not expect switching delivery mode to 1 to turn a quorum queue into an in-memory-only queue for speed. When confirmed under quorum queue semantics, acceptance relates to replication/recording across a quorum majority of members.

Key points to remember:

- Select `quorum` via **queue type** configuration, such as `x-queue-type=quorum` at declaration time or via an appropriate default policy.
- **You cannot convert** an existing classic queue into a quorum queue by changing message `deliveryMode` or redeclaring with the same name and different arguments.
- If quorum cannot be formed, the queue may become unable to process operations requiring quorum, even if publishers remain connected to a surviving node.
- Safety also depends on replication factor, node placement, memory/disk capacity, publisher confirms, and operational practices; **quorum does not mean zero data loss under every catastrophe**.

### 7.3. Short Decision Table

| Scenario | Typically Appropriate Design |
|---|---|
| Ephemeral jobs, easily re-emitted, acceptable to lose on restart | Consider non-persistent on classic queues based on actual needs. |
| Critical business events using classic queues | Durable exchange/queue, `deliveryMode=2`, publisher confirms, manual ack, and idempotency. |
| Critical events needing node-fault tolerance on a quorum-capable cluster | Quorum queue with suitable topology/replica placement; handle publisher confirms, consumer acks, retries, and idempotency. |
| Very high throughput, low latency required | Benchmark with realistic message sizes, queue types, disks, consumer counts, confirm pipelines, and loss budgets; never just flip one flag. |

## 8. Cases Where Messages Are Still Lost or Processed Twice

A persistent message does not mean a message lives forever. RabbitMQ can remove messages per configured behavior, or applications can hit indeterminate windows.

| Scenario | What Can Happen | Mitigation |
|---|---|---|
| Publisher sets `deliveryMode=2` on non-durable queue | Queue disappears after restart. | Declare durable queues appropriately; review resource lifecycles. |
| Persistent message sent without waiting for confirm | Client assumes success when broker never recorded the message. | Enable publisher confirms and handle nacks/timeouts. |
| Publisher disconnects before reading confirm | Broker may have accepted it, so retries create duplicates. | Use stable `eventId` and idempotent consumers. |
| Exchange exists but no binding matches | Message never enters a business queue. | Use `mandatory=true` and handle `basic.return`; monitor unroutables. |
| Consumer uses `autoAck` and crashes early | Broker marks message done before business commit. | Manual acknowledgement after processing/commit. |
| Consumer commits DB, ack is lost | Broker may redeliver the same event. | Inbox/deduplication key with unique constraint. |
| Message TTL expires | Message may be dead-lettered or dropped per config. | Verify `expiration`, `x-message-ttl`, DLX, and business limits. |
| Queue exceeds length/byte limit | Broker applies overflow policy; messages may be dropped/dead-lettered or publishes rejected. | Manage `max-length`, `overflow`, backpressure, and alerts. |
| Message rejected/nacked without requeue | Routes to DLQ if configured, or is dropped. | Configure DLX/bindings properly; maintain retry/replay workflows. |
| Queue purged/deleted by an operator | Messages are gone even if marked persistent. | Enforce permissions, change control, and operational procedures. |
| Disk failure or loss of all required replicas | Persistence cannot restore data when no intact copy remains. | Quorum/replication, backups/DR, and fault-tolerance testing. |

### Three Responsibility Boundaries to Keep Distinct

```mermaid
flowchart LR
    DB[("Application DB")] -->|"Transactional outbox if needed"| O["Publisher"]
    O -->|"Persistent message<br/>+ confirm"| B[("RabbitMQ durable queue")]
    B -->|"Manual delivery"| C["Consumer"]
    C -->|"Transaction + idempotency"| D[("Business DB")]
    C -.->|"basic.ack after commit"| B
```

1. **Application → broker:** persistent messages plus durable queues and publisher confirms tell you the broker took responsibility for the publish, yet committing business state and publishing are two separate actions. When event emission must align with DB commits, use a **transactional outbox**.
2. **Broker → consumer:** the broker delivers the message, yet does not know business processing succeeded until it receives an ack. Consumers must tolerate redeliveries and ack at the proper boundary.
3. **Consumer → external DB/API:** RabbitMQ cannot span an atomic transaction across itself and a database or email API. Use an inbox/idempotency key or appropriate compensating designs for external side effects.

## 9. Lab Exercise: Comparing Non-Persistent and Persistent

### 9.1. Preparation

On a **dedicated RabbitMQ lab**, enable the Management UI and sign in with an account authorized to declare resources, publish, and read queues. Use the same vhost for all steps. Never test restarts or purges on a production broker, shared cluster, or queues holding real data.

Create topology via UI or Java Client:

```text
Exchange: lab.delivery.x       (direct, durable)
Queue:    lab.delivery.q       (classic, durable, auto-delete=false)
Binding:  routing key "delivery.test"
Consumer: not running during publish/restart phase
```

Ensure no other consumer reads `lab.delivery.q` and no TTL, queue length limit, or DLX alters the outcome. If the queue already exists, verify it is a **classic queue** and inspect its arguments first.

### 9.2. Trial A — Non-Persistent Message

In exchange `lab.delivery.x`, open **Publish message** and enter:

```text
Routing key:    delivery.test
Properties:     delivery_mode = 1 (non-persistent)
Payload:        {"eventId":"evt-mode-1","kind":"transient"}
```

UI labels may appear as `delivery_mode`, `delivery-mode`, or property inputs depending on version. Choose the message's actual basic property—do not put `deliveryMode` in JSON expecting the broker to read it.

Publish, open the queue page, and confirm the message appears as **Ready** while no consumer is running. This only proves the message sits in the queue **before restart**, not persistence.

### 9.3. Trial B — Persistent Message

Publish a second message with:

```text
Routing key:    delivery.test
Properties:     delivery_mode = 2 (persistent)
Payload:        {"eventId":"evt-mode-2","kind":"persistent"}
```

In programmatic clients, always wait for the corresponding publisher confirm before treating this message as recovery test data. When using the UI's Publish tool, do not equate the UI's confirmation popup with a full application publisher-confirm test.

### 9.4. Restart in the Lab Environment and Compare

1. Record both messages, queue type, and the **Ready** count prior to testing.
2. Stop the lab RabbitMQ cleanly, then start **the same instance with persistent storage preserved**. With Docker, distinguish `docker restart` from removing and recreating a container without keeping its volume/data.
3. Open the Management UI, verify `lab.delivery.q` still exists, and inspect waiting messages.
4. On a **durable classic queue**, only persistent messages safely acknowledged by the broker have a basis to recover; non-persistent messages have no recovery guarantee.
5. Record the observations. If results differ from expectations, check queue type, consumers, TTL, UI behavior, broker state, and persistence mechanics before drawing conclusions.

**Do not use this same test as proof when comparing classic and quorum queues.** Quorum queues handle durability differently from classic queues; create a separate quorum queue and inspect quorum/replication state before evaluating node-fault tolerance.

## 10. Operational Monitoring and Diagnostics

The Management UI and publisher/consumer telemetry help verify the relevant reliability layers.

| What to Observe | How to Inspect | Meaning |
|---|---|---|
| Queue durability/type | Queue details page | Is the queue durable? Classic or quorum? |
| Message properties | Management UI Get messages on lab queue or controlled logging | Was `delivery_mode=1/2` transmitted properly? |
| Publisher confirms | App callbacks/metrics | Did the broker confirm per queue semantics? |
| Returned/unroutable | `mandatory` + return callback/metric | Did the message reach an intended queue? |
| `messages_ready` | Queue metric | Messages waiting to be delivered. |
| `messages_unacknowledged` | Queue metric | Delivered but unacked; does not imply business completion. |
| `redelivered` and consumer failures | Consumer logs/metrics | Deliveries may be repeats; verify idempotency. |
| Disk/memory alarms, node health | Node/cluster metrics | Does the broker have resources to keep accepting and storing messages? |
| Quorum/leader/replica health | Quorum queue and cluster details | Does the queue have enough live members to accept writes? |

When using **Get messages** in the UI, read the ack/requeue options carefully. Fetching with ack can **consume and delete messages from the queue**; requeue mode can affect delivery order and the `redelivered` flag. Never verify persistence on production queues by manually popping messages without understanding the consequences.

Operational principles:

- Do not log payloads containing personal data or secrets merely to verify `deliveryMode`; log safe metadata like `eventId`, routing key, queue, and confirm status.
- Grant `configure`, `write`, and `read` permissions scoped by vhost and need; enable TLS for connections requiring transport protection.
- Track confirm latency, backlog, redelivery/DLQ rates, and disk usage. Persistent messages can raise I/O pressure; size capacity from workload measurements rather than assuming everything is free.
- In clusters, verify quorum/replication design and application reconnect strategies; the same message can still be re-sent or processed twice during recovery.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "`deliveryMode=2` makes the queue survive restarts." | Queue survival depends on **durable queue/topology**, not a message property. |
| "`durable=true` means every message in the queue is persistent." | On classic queues, messages can still carry `deliveryMode=1`; queue durability and message persistence are separate settings. |
| "Persistent means the message lives strictly on disk, never in RAM." | RabbitMQ manages messages across RAM and disk; **recovery guarantees** are what matter, not transient storage placement. |
| "Java `basicPublish` didn't throw, so the broker persisted it." | **Publisher confirms** and routing verification are still needed when required. |
| "Publisher confirm proves the consumer finished processing." | Confirms belong to publisher↔broker; consumer ack and business commit are separate steps. |
| "Persistent messages can never expire or be removed." | TTL, queue limits, DLX, ack, purge/delete, and storage failures can still remove them. |
| "A quorum queue gets faster if I publish `deliveryMode=1`." | Quorum queues persist messages via their own replication mechanism; non-persistent mode is not a shortcut to skip durable writes. |
| "RabbitMQ guarantees exactly-once via delivery mode." | Idempotency/outbox/inbox are required for correctness across retries, lost confirms, and redeliveries. |
| "Seeing the message in the queue means restart recovery works." | Only verify after a storage-preserving restart, on the same vhost/queue, ensuring no consumer popped it. |

### Pre-Production Checklist

- [ ] Identify which messages must survive broker restarts rather than choosing delivery mode by habit.
- [ ] For critical classic queues, combine durable topology, persistent messages, and publisher confirms.
- [ ] For quorum queues, understand quorum persistence and verify replication and fault-tolerance boundaries.
- [ ] Detect unroutable messages via `mandatory`/returns when business rules require it.
- [ ] Consumers ack after safe processing, with idempotency for redeliveries.
- [ ] Design bounded retries, DLX/DLQ, TTL, and queue limits purposefully.
- [ ] Monitor confirms, ready/unacked counts, disk/memory alarms, and cluster health.
- [ ] Keep credentials and sensitive data out of URIs, sample payloads, and logs.

**Key takeaway:** `deliveryMode=2` is a **per-message persistence request**, not an end-to-end guarantee that a message will never be lost or will execute exactly once. On classic queues, pair it with durable queues and publisher confirms; on quorum queues, understand their specific replication/confirm semantics. Building reliable RabbitMQ systems requires co-designing topology, publish path, consumer acknowledgements, idempotency, and failure recovery.
