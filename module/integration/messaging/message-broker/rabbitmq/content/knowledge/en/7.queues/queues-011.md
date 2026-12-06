# Choosing Queue Type and Attributes Based on Data Lifetime in RabbitMQ

## 1. Data Lifetime Is an Architectural Decision

In an asynchronous RabbitMQ messaging system, not every message needs to be kept the same way:

- **Promotional notifications:** after 5 minutes they may lose value; sending too late causes confusion.
- **Payment confirmation commands:** must be processed reliably and survive node failures, yet require explicit handling if past their business deadline.
- **Temporary RPC responses:** only meaningful while the caller still awaits the result; the queue can be freed when the call ends.
- **Audit events:** multiple systems must be able to replay history over a defined retention window, e.g., 7 days.

Choosing queue types and attributes—**TTL, expiration, retention, max length, overflow, dead-lettering, durability**—according to data lifecycle prevents two extremes: losing required work or keeping useless data forever.

This lesson belongs to the **Queues** chapter of the RabbitMQ module aimed at building exchange, queue, binding, routing, Java/Spring AMQP systems, and reliable processing using publisher confirms, consumer acknowledgements, retries/dead-lettering, quorum queues, backpressure, security, and cluster operations.

### Learning Outcomes

1. Distinguish **message TTL**, **queue expiration**, and **stream retention**.
2. Choose classic queue, quorum queue, or stream based on processing, replay, durability, and fault-tolerance requirements.
3. Understand the effects of `x-message-ttl`, per-message `expiration`, `x-expires`, `auto-delete`, `x-max-length`, `overflow`, and dead-lettering.
4. Configure and verify these options via RabbitMQ Java Client, Spring AMQP, policies, and Management UI.
5. Design bounded data lifecycles without equating TTL with retry delays, acknowledgements, or exactly-once guarantees.

## 2. Three Independent "Clocks"

| Question | RabbitMQ Mechanism | Applies To | What Expiration Means |
|---|---|---|---|
| How long is a **message in a queue** valid? | Message TTL: `x-message-ttl`, per-message `expiration`, policy `message-ttl` | Regular queues, depending on type and feature support | Message can be dropped or dead-lettered per configuration |
| How long should an **unused queue** stay alive? | Queue expiration: `x-expires`, policy `expires` | Queues supporting expiration, typically temporary queues | **The queue resource is deleted**, taking remaining messages with it |
| How long can an **event history** be replayed? | Stream retention: `x-max-age`, `x-max-length-bytes` | RabbitMQ streams | Old segments/records are removed per retention; reading does not delete records |

**These are not three names for the same kind of TTL.** For example:

- A durable queue with a 60-second TTL **does not delete itself** after 60 seconds; only expired messages are handled per policy.
- A queue with `x-expires=600000` can be deleted after an **unused** period, even while messages inside remain unprocessed.
- A stream retaining 7 days of data **does not** wait for consumer acks to delete individual records; data is removed by retention, typically at segment level.

```mermaid
flowchart TB
    P["Publisher"] --> X{"Exchange + routing key"}
    X --> C[("Classic / quorum queue")]
    X --> S[("Stream")]
    C --> T{"Message still valid<br/>and not evicted?"}
    T -->|Yes| W["Consumer receives and acks"]
    T -->|TTL expired| DLX{"Dead-letter exchange<br/>if configured"}
    T -->|Dropped| DROP["Message leaves queue"]
    DLX --> DLQ[("Target DLQ if routable")]
    S --> R["Readers: read by offset"]
    S --> RET["Retention: age/size<br/>removes old records/segments"]
```

Mechanisms can coexist. A durable queue can simultaneously configure message TTL, a length limit, a DLX, and consumer manual ack. When multiple conditions apply, **whichever condition removes the message from the queue first decides the outcome**, rather than the broker waiting for all conditions together.

## 3. Choose the Storage Model Before Choosing TTL Numbers

### 3.1. Classic Queue: Work Consumed and Finished

Classic queues fit **work queues**: a message is delivered to one consumer, and upon successful processing the consumer acks so the broker can remove the message. Supports traditional queue mechanisms like TTL, dead-lettering, auto-delete, exclusive queues, and classic-specific features such as priority.

A **durable classic queue** preserves the queue definition across restarts. Recovering critical messages across restarts also requires `deliveryMode=2` (persistent), publisher confirms, storage, and proper handling policies. Modern classic queues must not be confused with legacy classic mirrored queues; if the hosting node fails, the queue can become unavailable.

**Choose classic** when tasks are simple, classic HA limits are acceptable, or you need connection/consumer-scoped temporary queues. For workloads where losing messages has severe consequences, never pick classic solely for ease of creation.

### 3.2. Quorum Queue: Critical Work Requiring Replication

Quorum queues preserve **deliver, process, and ack** queue semantics while replicating queue data/state via Raft consensus. In a 3-replica group, majority is 2. While two members remain healthy and communicating, the group continues; if only one remains, quorum is lost for consensus operations.

Quorum queues are durable by design; setting message `deliveryMode` to 1 does not make them RAM-only. They are not meant for temporary exclusive/auto-delete queues like classic. TTL, dead-lettering, and load limits must still be configured per RabbitMQ version support. Delivery limits and poison-message handling must be carefully checked when designing retries.

**Choose quorum** when work data is critical, must tolerate node failures, and sufficient nodes/replicas exist. Quorum queues do not let late consumers reread already-acked messages like an event log; if history replay is needed, look at streams.

### 3.3. Stream: Data Retained by Policy for Replay

A RabbitMQ stream is an **append-only** log with offsets. A reader finishing a record **does not delete that record**. Independent readers can pick starting positions and reread records while they remain within retention.

Streams fit audits, analytics, multiple reader groups sharing history, event replay, or high event throughput. Age/size retention manages disk space; it **does not mean** "delete message when consumer finishes." RabbitMQ Stream Protocol and dedicated clients can be used to leverage these features.

### 3.4. Decision Table

| Requirement | Sensible Starting Point | Decision Factors |
|---|---|---|
| Notification job skippable once stale | Classic queue with TTL/DLX, or quorum if HA needed | Can you tolerate node loss? Discard on expiry or investigate? |
| Critical payment command needing node fault tolerance | Quorum queue | Enough replicas/quorum, confirms, acks, and idempotency? |
| Temporary RPC reply not needed after call ends | Temporary classic queue, exclusive/auto-delete or expiration as appropriate | Lifecycle tied to connection or unused timeout? |
| Audit events replayable for 7 days | Stream with suitable retention | Enough disk/replicas, offset storage, and compliance policies? |
| Tasks needing urgency priority | Classic queue if priority is required | Queue feature behavior and impact on processing order? |
| One message processed independently by multiple services | Multiple queues bound to an exchange, or stream with multiple readers | Process once per queue or replay full history? |

**Queue type is not a basic property of a message.** You cannot turn `classic` into `quorum` or `stream` by setting a JSON field or `MessageProperties`. Resource type is determined when **declaring topology** and requires a migration when changing existing resources.

## 4. Message TTL: Lifetime of Messages in a Queue

### 4.1. Queue-Level `x-message-ttl`

Declaration:

```text
queue name:       lab.notifications.q
queue type:       classic
durable:          true
arguments:
  x-message-ttl: 300000
```

`x-message-ttl=300000` equals **300,000 milliseconds = 5 minutes**. It limits how long a message may remain **in the queue** before expiring. If broker policies or per-message expirations exist, effective limits are governed by the applicable bounds; do not assume TTL guarantees a message stays for a full 5 minutes if a shorter bound applies.

Message TTL starts relative to when the message **enters the queue**, not when a user placed an order or when the publisher called a client method if delayed in transit. If business logic has an absolute deadline like `paymentExpiresAt`, still carry the deadline in the business payload and **validate it in the consumer**.

A message already delivered to a consumer and actively processing **is not automatically interrupted** when TTL elapses. TTL does not replace task timeouts, distributed locks, or external API deadlines.

### 4.2. Per-Message `expiration`

Publishers can pass per-message TTL using basic property `expiration`, as a **string representing milliseconds**, e.g., `"15000"`:

```java
AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
    .expiration("15000")      // 15 seconds, not integer 15000
    .deliveryMode(2)
    .messageId("evt-notify-1")
    .build();
```

If a queue has `x-message-ttl=60000` and a message has `expiration="15000"`, the message is not retained past the **shorter** effective limit. Mixing different per-message expirations can leave expired messages **not immediately removed** in certain cases, especially if they are not at the head of the queue; never treat TTL as a millisecond-accurate timer.

| Queue-Level TTL | Per-Message Expiration | Expected Effective Limit |
|---|---|---|
| 60 seconds | Not set | About 60 seconds in queue |
| Not set | 15 seconds | About 15 seconds in queue |
| 60 seconds | 15 seconds | About 15 seconds |
| 60 seconds | 120 seconds | About 60 seconds |

These values are **validity time bounds**, not exact job schedules. The broker may only sweep expired messages at intervals aligned with the queue's implementation.

### 4.3. Where Do Expired Messages Go?

Once a message's TTL expires, it is **no longer an ordinary message deliverable to consumers from the source queue**. If the queue has a dead-letter exchange and matching route, the broker can forward it elsewhere; without a valid dead-letter path, the message can be discarded.

```mermaid
flowchart LR
    P["Publisher"] --> X{"lab.notifications.x"}
    X --> N[("lab.notifications.q<br/>message TTL = 60s")]
    N -->|"Processed before expiry"| W["Consumer → ack"]
    N -->|"TTL expired"| D{"lab.lifecycle.dlx"}
    D -->|"binding expired.notification"| F[("lab.notifications.expired.q")]
```

**Dead-lettering does not guarantee permanent retention**: a DLQ itself can have TTL, max length, policies, or be deleted by admins. Without a DLX and valid binding, never assume expired messages are safely archived elsewhere.

### 4.4. TTL Can Be Configured via Policy

Instead of hardcoding `x-message-ttl` in queue declarations, RabbitMQ supports **policies** with key `message-ttl` on eligible queues. Policies allow operators to tune limits without editing declarations across apps, subject to precedence rules across client arguments, user policies, and operator policies.

Illustrative **policy content example** (not arguments passed directly to `queueDeclare`):

```json
{
  "message-ttl": 300000
}
```

Do not confuse **`x-message-ttl` in queue arguments** with **`message-ttl` in policies**. In production designs, prefer policies when managing TTL per environment; yet never assume policies can mutate immutable queue types/arguments without migration.

## 5. Queue Expiration: Lifetime of the Queue Resource Itself

### 5.1. `x-expires` Is for Unused Queues

`x-expires` limits how long a queue may remain **unused** before the broker deletes **the queue**. The value is in milliseconds; e.g., `x-expires=600000` is roughly 10 minutes.

Understand "unused" accurately: having active consumers, redeclaring the queue, or usage actions per broker rules can reset the unused timer. Still holding messages **is not** proof the queue will not expire. This mechanism is for **temporary resources**, not long-SLA business storage.

```text
Queue:               lab.rpc.reply.temp.q
durable:             false
autoDelete:          false
arguments:
  x-expires:         600000    # ~10 minutes unused
```

When a queue expires, the broker deletes the queue **and any messages still inside it**. Never put `x-expires` on a critical order queue just trying to clear old messages; if your goal is message TTL, use `x-message-ttl`/policy.

### 5.2. `auto-delete` and `exclusive` Are Not `x-expires`

| Setting | Event Removing Queue | Typical Use Case |
|---|---|---|
| `x-expires` | Queue unused for configured period | Temporary reply queues that might be abandoned |
| `autoDelete=true` | Queue had consumers and the last consumer stops, per auto-delete semantics | Temporary subscriptions not needed after listening ends |
| `exclusive=true` | Queue belongs to one connection and deletes when that connection closes/drops | Reply queues or per-session private queues |
| `durable=true` | **Not** an auto-delete mechanism; keeps definition across restarts | Long-lived work queues |

`auto-delete` and `exclusive` are often paired for temporary queues, yet do not mistakenly think `auto-delete` deletes a queue that never had consumers: auto-delete triggers only after **having had consumers and the last leaving**. `exclusive` binds queue lifetime to one connection, making it unsuitable when multiple services must access the queue.

### 5.3. Reply Queue Lifecycle in RPC

```mermaid
sequenceDiagram
    participant A as RPC Client
    participant B as RabbitMQ
    participant S as RPC Server
    A->>B: Open connection, create temp reply queue
    A->>B: Publish request, replyTo + correlationId
    B->>S: Deliver request
    S->>B: Publish response to replyTo
    B->>A: Deliver response
    A->>A: Match correlationId, complete request
    A->>B: Close connection/consumer
    Note over B: Exclusive/auto-delete reply queue can be deleted
```

In RPC, a **client-side timeout** is still required to avoid waiting forever. Deleting the reply queue **does not cancel the backend transaction** and does not prove the request never ran; late replies may find no target queue left.

## 6. Capacity Limits: `x-max-length`, `x-max-length-bytes`, `overflow`

TTL bounds **time**, yet a massive publish burst can still fill a queue before messages age out. Consider **message count limits, byte limits, and publish rate control**.

### 6.1. `x-max-length` and `x-max-length-bytes` on Queues

```text
x-max-length:        1000        # Ready message count limit
x-max-length-bytes:  50000000    # Ready payload byte limit per queue semantics
```

For queues, these limits focus on waiting **Ready** messages; delivered **Unacked** messages must not be assumed to count identically toward max length. Total broker footprint also includes memory, metadata, unacked deliveries, and overhead.

### 6.2. Overflow Policy Dictates Full-Queue Behavior

| `overflow` | General Behavior | Operational Consequence |
|---|---|---|
| `drop-head` | Evicts older messages at the head of the queue to make room for new ones | Unsuitable if every old message is a mandatory transaction |
| `reject-publish` | Rejects new messages once limit is reached per queue semantics | Publishers must handle negative confirms/errors rather than assuming delivery |

Available options and exact behavior depend on queue type and broker version. With publisher confirms, overflow rejections must be handled as publish errors with bounded retry/backoff and throttling; **never assume every retry will succeed** while the queue stays full.

`max-length` is a **safety valve**, not a complete traffic shaper: hitting the cap drops messages or rejects publishes. Pair it with capping unconfirmed publishes, consumer concurrency/prefetch, controlled autoscaling, downstream capacity planning, and alerting.

### 6.3. TTL + Overflow + DLX Require One Coherent Policy

Example notification system setup:

```text
Queue:                lab.notifications.q
Message TTL:          5 minutes
Max length:           1,000 Ready messages
Overflow:             reject-publish
Dead-letter exchange: lab.lifecycle.dlx
```

When a message's TTL expires, it can be dead-lettered. When the queue hits capacity with `reject-publish`, **the publisher must handle rejected publishes**, without assuming a DLX automatically captures unaccepted new messages. Choose the right cause and path for each event: **expired**, **rejected**, **overflow**, and **consumer failure** are not interchangeable.

For quorum queues needing **at-least-once dead-lettering**, specific configs/dependencies apply (such as dead-letter strategy and matching overflow); verify support on your RabbitMQ version before deploying. Setting `x-dead-letter-exchange` alone does not promise durable dead-lettering across every failure.

## 7. Stream Retention: Bounding History Instead of Deleting on Ack

Streams do not behave like traditional queues. Consumers read records at offsets and may update checkpoints; **records are not removed just because a consumer read them**.

Two common parameters:

| Stream Argument | Example | Meaning |
|---|---|---|
| `x-max-age` | `"7D"` | Age-based data retention limit |
| `x-max-length-bytes` | `1000000000` | Size-based stream storage retention limit |

In streams, the broker typically organizes data into **segments**. Thus age/size retention is enforced by removing eligible segments rather than deleting individual records at the exact second they age out. Observed storage and age can differ slightly from configured values due to segment size and cleanup intervals.

```mermaid
flowchart LR
    P["Producer"] --> S[("Stream<br/>offset 0 ... N")]
    S --> A["Analytics reader<br/>own offset"]
    S --> U["Audit reader<br/>own offset"]
    S --> RE["Replay reader<br/>from old offset"]
    S --> RET["Age/size retention<br/>cleans old segments"]
```

Suppose data is kept roughly 7 days:

- Analytics reads yesterday's records; audit can read those same records while they remain in the stream.
- Today a new consumer can start from an old offset while data exists.
- A consumer offline too long may **no longer find the oldest records** after retention cleans them up.
- If regulations require 7-year evidence retention, 7-day retention on a RabbitMQ stream **does not satisfy** that requirement; design compliant archiving/backups at the appropriate layer.

### 7.1. Estimating Stream Storage

A **rough** formula for logical data:

```text
bytes_logic = events_per_second * avg_bytes_per_event * retention_seconds
```

Example: 200 events/sec, 2 KiB average per event, kept 24 hours:

```text
200 * 2048 * 86400 = 35,389,440,000 bytes (~33 GiB logical data)
```

With 3 replicas, physical disk to allocate can be several times higher, plus metadata, indexes, segments, overhead, and safety headroom. Never treat one stream's `x-max-length-bytes` as an exact millisecond-level cluster-wide hard disk cap.

### 7.2. Do Not Use Queue TTL to Simulate Stream Replay

A classic/quorum queue with `x-message-ttl=7 days` is **not** a 7-day stream: consumer acks delete messages before expiry so nobody else can reread them. When replay is required, select a log/stream upfront, or store events in a database/object store.

## 8. Distinguishing TTL from Business Deadlines and Retry Delays

### 8.1. TTL Is Not an Absolute Business Deadline

A `CapturePayment` command valid only before 12:00 must not rely **solely** on a 5-minute queue TTL. Messages can stall before entering the queue, consumers can run slow after delivery, or business clocks may require checking order state.

A good payload includes fields like:

```json
{
  "eventId": "evt-pay-210",
  "command": "CapturePayment",
  "orderId": "ORD-210",
  "expiresAt": "2026-11-28T05:00:00Z"
}
```

Consumers must check `expiresAt`, order state, and idempotency before calling payment gateways; queue TTL helps **shed stale queued work**, without replacing business validation.

### 8.2. TTL + DLX Is Not a Precision Timer

A common retry technique uses a **retry queue with TTL** whose DLX points back to the processing exchange/queue. However:

- Queue TTL provides **approximate delay**, not exact firing timestamps.
- Varying per-message expirations in the same queue can suffer **head-of-line** effects: expired messages may not dead-letter right away until reaching cleanup position.
- Unbounded retry loops risk hot-loop load or masking business bugs.
- You still need attempt caps, backoff, transient vs. permanent classification, a final DLQ, and retry count observability.

When strict timing SLAs or advanced scheduling are needed, evaluate dedicated scheduler mechanisms rather than treating message TTL as an exact scheduler.

## 9. RabbitMQ Java Client: Declaring Different Lifecycles

Examples below use RabbitMQ Java Client (`com.rabbitmq:amqp-client`), Java 17+, and a lab broker with Management UI. The account in `RABBITMQ_URI` needs topology declaration permissions on the target vhost. Queues use distinct names to avoid conflicting with existing definitions.

### 9.1. Durable Classic Queue with TTL and DLX

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public class DeclareMessageLifecycles {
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
                "lab.lifecycle.x", BuiltinExchangeType.DIRECT, true
            );
            channel.exchangeDeclare(
                "lab.lifecycle.dlx", BuiltinExchangeType.DIRECT, true
            );

            channel.queueDeclare(
                "lab.notifications.expired.q",
                true, false, false,
                Map.of("x-queue-type", "classic")
            );
            channel.queueBind(
                "lab.notifications.expired.q",
                "lab.lifecycle.dlx",
                "expired.notification"
            );

            channel.queueDeclare(
                "lab.notifications.q",
                true, false, false,
                Map.of(
                    "x-queue-type", "classic",
                    "x-message-ttl", 60_000,
                    "x-dead-letter-exchange", "lab.lifecycle.dlx",
                    "x-dead-letter-routing-key", "expired.notification",
                    "x-max-length", 1_000,
                    "x-overflow", "reject-publish"
                )
            );
            channel.queueBind(
                "lab.notifications.q",
                "lab.lifecycle.x",
                "notification.created"
            );

            // Temporary reply queue: x-expires applies to the RESOURCE
            // when unused for the configured duration.
            channel.queueDeclare(
                "lab.rpc.reply.temp.q",
                false, false, false,
                Map.of("x-expires", 600_000)
            );

            // Stream: age/size retention,
            // does not delete records on consumer acknowledgement.
            channel.queueDeclare(
                "lab.audit.events.stream",
                true, false, false,
                Map.of(
                    "x-queue-type", "stream",
                    "x-max-age", "7D",
                    "x-max-length-bytes", 1_000_000_000L
                )
            );
            channel.queueBind(
                "lab.audit.events.stream",
                "lab.lifecycle.x",
                "audit.recorded"
            );

            System.out.println("Declared lifecycle lab topology");
        }
    }
}
```

**Explanation:**

- `lab.notifications.q` is a durable classic queue with a 60-second message TTL; if messages expire and the DLX routes cleanly, they land in `lab.notifications.expired.q`.
- `lab.notifications.expired.q` is a separate target queue; the example **omits TTL on the DLQ** for easy inspection in the lab. Real environments need DLQ retention and cleanup policies.
- `x-max-length=1000` paired with `reject-publish` requires publishers to handle full queues rather than auto-forwarding new messages to the DLQ.
- `lab.rpc.reply.temp.q` is non-durable with `x-expires=600000`. It can be deleted when unused long enough, **even with messages inside**; never use it as a durable payment queue.
- `lab.audit.events.stream` retains records by policy; one reader finishing **does not make records disappear**.

Note: `x-queue-type` may interact with vhost defaults/policies; examples assume the broker permits the chosen types. Streams require a supporting RabbitMQ version and environment. Redeclaring an existing resource with inequivalent types/arguments causes `PRECONDITION_FAILED`; never delete real data as a "quick fix."

### 9.2. Sending One Message with Per-Message TTL and Waiting for Confirm

This snippet runs inside a connected `Channel` once the topology above exists:

```java
import com.rabbitmq.client.AMQP;
import java.nio.charset.StandardCharsets;

channel.confirmSelect();
AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
    .messageId("evt-notification-201")
    .contentType("application/json")
    .deliveryMode(2)
    .expiration("15000") // 15 seconds; shorter than queue's 60s TTL
    .build();

byte[] body = """
    {"eventId":"evt-notification-201","type":"NotificationCreated"}
    """.getBytes(StandardCharsets.UTF_8);

channel.basicPublish(
    "lab.lifecycle.x",
    "notification.created",
    true,  // mandatory
    properties,
    body
);
channel.waitForConfirmsOrDie(5_000);
```

Publisher confirms signify the broker took responsibility for the publish under confirm semantics; it **does not** prove the message will still sit in the queue after 15 seconds, be processed by a consumer, or even reached a queue unless `basic.return` is monitored. When `mandatory=true`, register a return listener to catch unroutable messages; with async multi-message flows, correlate callbacks per publish.

If no consumer runs, the message can expire and move to the DLQ before you check the main queue's Ready count. With short expirations, check **both the main queue and the DLQ**.

### 9.3. Quorum Queue for Critical Processing Commands

```java
channel.queueDeclare(
    "lab.payments.quorum.q",
    true, false, false,
    Map.of(
        "x-queue-type", "quorum",
        "x-message-ttl", 600_000
    )
);
channel.queueBind(
    "lab.payments.quorum.q", "lab.lifecycle.x", "payment.capture"
);
```

This illustrates a **quorum command queue with TTL**. Raft durable storage does not mean an expired payment command should vanish **without a trace**. Business logic may need a DLX, expiration alerts, consumer deadline checks, or reconciliation with payment providers.

If the broker has only one node, a quorum queue **does not gain node fault tolerance**. Design replica counts, quorum health, recovery, publisher confirms, and manual consumer acks together.

## 10. Spring AMQP: `QueueBuilder`, `RabbitTemplate`, and Expiration

### 10.1. Configuring Topology via `Declarables`

Spring AMQP declares queues with equivalent queue arguments. Example using `QueueBuilder` and `Declarables`:

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LifecycleTopologyConfig {

    @Bean
    public Declarables lifecycleTopology() {
        DirectExchange events = new DirectExchange(
            "lab.lifecycle.x", true, false
        );
        DirectExchange deadLetters = new DirectExchange(
            "lab.lifecycle.dlx", true, false
        );

        Queue notifications = QueueBuilder
            .durable("lab.notifications.q")
            .withArgument("x-queue-type", "classic")
            .withArgument("x-message-ttl", 60_000)
            .withArgument("x-dead-letter-exchange", "lab.lifecycle.dlx")
            .withArgument("x-dead-letter-routing-key", "expired.notification")
            .withArgument("x-max-length", 1_000)
            .withArgument("x-overflow", "reject-publish")
            .build();

        Queue expired = QueueBuilder
            .durable("lab.notifications.expired.q")
            .withArgument("x-queue-type", "classic")
            .build();

        Queue auditStream = QueueBuilder
            .durable("lab.audit.events.stream")
            .withArgument("x-queue-type", "stream")
            .withArgument("x-max-age", "7D")
            .withArgument("x-max-length-bytes", 1_000_000_000L)
            .build();

        return new Declarables(
            events, deadLetters, notifications, expired, auditStream,
            BindingBuilder.bind(notifications).to(events)
                .with("notification.created"),
            BindingBuilder.bind(expired).to(deadLetters)
                .with("expired.notification"),
            BindingBuilder.bind(auditStream).to(events)
                .with("audit.recorded")
        );
    }
}
```

In Spring Boot, auto-declaring beans needs `RabbitAdmin`/a properly configured connection factory. If the cluster uses policies for TTL, avoid having both apps and policies fight over the same attribute without clear precedence. Code `x-arguments` **cannot be modified freely on an existing queue** if the broker sees them as inequivalent.

### 10.2. Sending Messages with Individual Expiration

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class NotificationPublisher {
    private final RabbitTemplate rabbitTemplate;

    public NotificationPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void send(String json, String eventId) {
        rabbitTemplate.convertAndSend(
            "lab.lifecycle.x", "notification.created", json,
            message -> {
                var props = message.getMessageProperties();
                props.setMessageId(eventId);
                props.setContentType("application/json");
                props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                props.setExpiration("15000"); // milliseconds as text
                return message;
            }
        );
    }
}
```

In Spring AMQP, `MessageProperties.setExpiration` takes a **String**, not a `Duration`. `RabbitTemplate` does not need to know the target queue—only the exchange and routing key. To know whether a message reached the broker or failed routing, enable publisher confirms/returns and process callbacks; never treat `convertAndSend` returning as business completion.

Spring Boot configuration example enabling callbacks:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
```

These flags do not install confirm/return callbacks by themselves, nor do they enable `mandatory` everywhere. Applications must actively correlate results with `eventId`/correlation data for reliable retries.

### 10.3. Consumers Must Enforce Business Deadlines

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class NotificationConsumer {
    @RabbitListener(queues = "lab.notifications.q")
    public void handle(String json) {
        // 1. Parse/validate JSON, schema, and eventId.
        // 2. Check business deadline before calling external APIs.
        // 3. Perform idempotent side effects, commit if needed.
        // 4. Return normally so container acks per configuration.
        System.out.println("Received notification: " + json);
    }
}
```

In standard `AcknowledgeMode.AUTO`, the Spring listener container acks after the method completes successfully per framework rules; **this differs from AMQP `autoAck=true`**. The snippet illustrates where to enforce deadlines, not a full production notification service. Processing errors need clear retry/DLQ rules to prevent tight requeue loops.

## 11. Practice in the RabbitMQ Management UI

**Safety scope:** operate strictly on an isolated lab broker/vhost; never delete queues, restart brokers, or set short TTLs on production queues. Management UI usually runs at `http://localhost:15672` when the management plugin is enabled. The user needs appropriate `configure`, `write`, `read` permissions.

### Exercise A — TTL Removes Messages Only, Not the Queue

1. Under **Exchanges**, create `lab.lifecycle.x` of type **direct**, durable.
2. Create `lab.lifecycle.dlx` of type **direct**, durable.
3. Under **Queues and Streams / Queues**, create `lab.notifications.q`: classic, durable, `x-message-ttl=15000` (15 seconds), `x-dead-letter-exchange=lab.lifecycle.dlx`, `x-dead-letter-routing-key=expired.notification`.
4. Create `lab.notifications.expired.q`: durable. On `lab.lifecycle.dlx`, bind this queue with key `expired.notification`.
5. Bind `lab.notifications.q` to `lab.lifecycle.x` with key `notification.created`.
6. **With no consumer running**, publish a message to `lab.lifecycle.x`, routing key `notification.created`, JSON payload with a unique `eventId`.
7. Right after publish, check `Ready` on the main queue; once the TTL elapses and broker cleanup runs, check both the main queue and DLQ.

Sample payload:

```json
{
  "eventId": "evt-lab-ttl-01",
  "eventType": "NotificationCreated",
  "notificationId": "NTF-101"
}
```

Result to explain: the message can move from the main queue to the DLQ upon TTL expiration, **yet `lab.notifications.q` still exists**. The exact millisecond `Ready` changes is not guaranteed; with per-message expiration and queue ordering, cleanup can lag.

If the message is missing from the DLQ, check vhost, exchange, `expired.notification` binding, policy/TTL, whether any consumer acked it earlier, and whether UI Get messages consumed it.

### Exercise B — Queue Expiration vs. Message Expiration

1. Create a separate queue `lab.expiring.reply.q`, non-durable, non-exclusive, `auto-delete=false`, with `x-expires=30000`.
2. Start no consumers, do not call `basic.get`, and do not redeclare the queue during the test window.
3. Watch the queue in Management UI. After an unused interval satisfying broker checks, the queue **may be deleted**.
4. Compare with `lab.notifications.q` from Exercise A: the main queue was not deleted just because its messages expired.

**Note:** keeping UI pages open, polling/inspecting details, or redeclaring/touching the queue can affect this test in some cases. If the queue does not vanish at 30 seconds sharp on the wall clock, verify "unused" criteria and sweep intervals before concluding `x-expires` failed.

### Exercise C — Stream Retention vs. Queue TTL

1. Create an isolated lab stream, e.g., `lab.audit.retention.stream`, with `x-max-age="1H"` and a byte cap fitting lab disk.
2. Publish a few `AuditEvent` records via an appropriate exchange/binding or stream client.
3. Read from the first offset with a stream consumer. Then open a second reader from the start and compare received records.
4. Confirm **reading does not delete records**. Old data cleanup ties to retention/segments, not acks.
5. Avoid testing with a few-second retention expecting instant deletion: streams normally clean up at segment granularity under specific rules.

If your lab environment lacks stream type or stream client support, perform Exercises A/B and analyze C conceptually; never force production brokers to upgrade or change queue types for an experiment.

### Exercise D — Max Length Limits

Create a **dedicated test queue** with `x-max-length=3` and an appropriate overflow policy. Publish 5 messages sequentially with distinct `eventId` values and no consumers. Observe:

- With `drop-head`, older messages can be evicted to make room for newer ones.
- With `reject-publish`, new publishes can be rejected when full; use Java publisher confirms/callbacks to observe results.
- If a DLX is configured, inspect the exact dead-letter reason rather than assuming every message missing from the main queue landed in the DLQ.

Never use real transactional messages in tests because both overflow and Get/Purge operations intentionally remove data.

## 12. Monitoring, Diagnostics, and Operations

### 12.1. Quick Checklist per Resource Type

| Resource | Metrics / Config to Watch | Questions to Answer |
|---|---|---|
| Classic queue | Queue type, durable, `Ready`, `Unacked`, TTL, DLX, max length, overflow | Are messages consumed, expired, dropped, or unrouted? |
| Quorum queue | Leader, replica/quorum health, confirms, delivery-limit, DLX, `Ready`/`Unacked` | Does queue hold majority; are there poison messages and retry loops? |
| Stream | Disk usage, segments/retention, earliest/latest offsets, consumer lag, replica health | Are consumers keeping up before history ages out? |
| Publisher | Confirm ack/nack, returns, timeouts, pending confirms, retries | Did the broker accept the message or is outcome unknown? |
| Consumer | Ack/nack/redelivery rates, prefetch, error handling, latency | Do tasks complete before business deadlines? |

### 12.2. Symptoms and Root-Cause Lookup

| Symptom | Possible Cause | How to Check / Fix |
|---|---|---|
| Queue stays yet messages vanish | Message TTL, consumer acked, queue limit overflow, purge, nack without requeue | Check TTL, DLX, consumer/ack rates, policies, and operation history |
| Queue vanishes before message TTL expires | `x-expires`, `auto-delete`, `exclusive`, manual delete | Check **queue lifecycle** attributes and connections/consumers |
| Newly published message goes straight to DLQ | Very short/0 TTL, nack/reject, queue policy, or app logic | Inspect dead-letter reason/headers if present, effective TTL, and routing |
| Message expired yet not seen in DLQ | Missing DLX/binding, broker hasn't swept expired message, DLQ unavailable | Verify routing and cleanup conditions |
| Read stream records remain present | Normal stream behavior | Manage retention/offsets instead of expecting acks to delete records |
| Stream reader missing old data | Retention removed segments/offsets | Check earliest available offset and consumer lag; consider raising retention |
| Publish rejected when queue is full | `reject-publish` or broker limits/state | Handle negative confirms / bounded retries; throttle publishing |
| RAM/disk grows despite short message TTL | Heavy backlog, Unacked messages, cleanup/segments pending, replicas, or DLQ buildup | Monitor all queues, DLQs, streams, disk/memory alarms |
| `PRECONDITION_FAILED` after editing TTL/type | New client arguments/type mismatch existing resource | Use policies where valid or run planned migration |

### 12.3. Special Care When Changing Policies

In production, operations teams can set policies governing TTL, queue length, DLX, or retention. **Before changing them**, always:

1. Identify queue pattern, vhost, and currently active policies.
2. Compare client `x-arguments` against user/operator policies and effective precedence rules.
3. Assess current backlog and whether a shorter TTL will immediately expire existing data.
4. Check DLX/DLQ capacity, alerts, and consumer capacity.
5. Roll out with observability, realistic rollback, and coordination with business owners.

Never suddenly cut a long TTL down to a few seconds on a payment queue holding a real backlog. Altering data-age policies can be a **data-deletion decision**, not just a technical tweak.

## 13. Designing for SLAs and Data Lifecycles

### 13.1. Business Decision Matrix

| Data | When Does It Lose Value? | Recommended Resource Type | Attributes / Mechanisms to Check |
|---|---|---|---|
| OTP / notification verification codes | When code expires per business rules | Classic/quorum per HA level | Short queue TTL, consumer deadline check, DLX if audit needed |
| Order-status notification emails | Useful for hours, stale afterward | Classic or quorum | SLA-based TTL, DLQ, max length, publisher confirms |
| Payment commands | When order state forbids processing, yet traceability required | Quorum queue | Confirms, post-commit ack, business deadline, idempotency, audited expiry handling |
| RPC replies | When caller stops waiting or connection closes | Temporary classic queue | Exclusive/auto-delete or `x-expires`, correlation ID |
| Audit event log | Retained and replayable for fixed period | Stream | Age/size retention, offset tracking, replicas, archival storage if required |
| Retry tasks | After backoff, up to N attempts | Retry/DLX queue or proper scheduler | Bounded TTL, delivery count, final DLQ, loop prevention |

### 13.2. Sizing Based on Real Data Volume

For queues, if publish rate exceeds successful processing rate, backlog grows roughly as:

```text
backlog_growth_messages_per_sec
    ~= publish_messages_per_sec - processed_messages_per_sec
```

For example, publishing 100 msg/s while consumers handle 80 msg/s grows backlog by ~20 msg/s. Over 10 minutes, ~12,000 messages accumulate (ignoring TTL, queue limits, or bursts). If the queue caps length at 1,000, know clearly whether policy **rejects publishes or drops head**, rather than expecting the broker to hold everything.

For streams, storage scales with event rate, record size, retention, and replica count. Budget for burst peaks, disk alarms, network I/O, and metadata/segment overhead.

### 13.3. Reliability Does Not Come from One TTL Flag

```mermaid
flowchart LR
    DB[("Application DB")] --> O["Outbox publisher"]
    O -->|"persistent publish<br/>+ confirm"| Q[("Suitable queue<br/>+ TTL / limits")]
    Q -->|"delivery"| C["Consumer"]
    C -->|"validate deadline<br/>+ idempotent commit"| B[("Business DB")]
    C -.->|"ack after commit"| Q
    Q -->|"expired / rejected<br/>if configured"| D[("DLQ")]
```

To avoid losing critical work on timeouts/network outages:

- Publishers track unconfirmed messages and retry per policy; keep `eventId` stable to tolerate duplicates.
- Consumers ack after business completion with dedup/inbox as needed; never ack before commit.
- Bound retries; DLQs must have destinations, monitoring, access controls, and retention policies.
- Quorum queues require real replicas/quorum, not a single-node broker running type `quorum`.
- Set TTL based on business validity; set stream retention based on replay/access requirements, not merely to save disk.

### 13.4. Security and Blast-Radius Limits

TTL/retention is not a security mechanism or proof that sensitive data was erased from all copies/backups. Never treat message expiration as proof data vanished from logs, backups, or downstream systems. Apply proper data-protection policies.

Scope RabbitMQ permissions per vhost using `configure`, `write`, `read`; enforce TLS, keep secrets out of URIs/logs, and separate publisher/consumer accounts where needed. In clusters, verify nodes, quorum, stream replicas, and memory/disk alarms before raising retention or backlog caps.

## 14. Self-Assessment Questions

**Scenario A.** A durable queue has `x-message-ttl=60000`. A publisher sends a message and nobody consumes it. After 60 seconds, is the queue deleted automatically?

**Answer:** No. TTL applies to **messages in the queue**, not the queue definition. The queue remains even after all messages expire.

**Scenario B.** A reply queue has `x-expires=30000`. After an unused period, the queue is deleted despite still holding messages. Is this a bug?

**Answer:** Not necessarily. `x-expires` limits the lifetime of an **unused queue resource**, which can remove unprocessed messages too.

**Scenario C.** A stream consumer read record offset 500. Can the audit team reread that record tomorrow?

**Answer:** Yes, **if the record remains within retention** and client/offset policies allow rereading. A previous reader reading it does not remove the record.

**Scenario D.** A queue is capped at 1,000 messages using `reject-publish`. The publisher keeps sending when full; do rejected new messages automatically move to the DLQ?

**Answer:** No. Publishers must handle rejected publishes / negative confirms. DLX handles eligible dead-letter events rather than automatically capturing unaccepted publishes.

**Scenario E.** A payment operation expires at 12:00. Is a 5-minute queue TTL enough to stop processing after 12:00?

**Answer:** Insufficient. TTL measures time inside the queue; consumers must still validate the business deadline, payment status, and idempotency at processing time.

**Scenario F.** Can you switch `payments.q` from `classic` to `quorum` simply by editing `x-queue-type` and redeploying?

**Answer:** No, and it normally fails. Queue type is a topology property requiring a planned migration to a new resource, updating publishers/consumers/bindings, and reconciling data.

### End-of-Lesson Checklist

- [ ] Identified how long messages remain valid **by business rules**, beyond broker TTL.
- [ ] Selected classic, quorum, or stream based on single-consumption, HA, or replay needs.
- [ ] Distinguished `x-message-ttl` from `x-expires`, and both from stream retention.
- [ ] Understood overflow behavior at capacity and how publishers handle rejections.
- [ ] Designed dead-letter topology and DLQ retention if preserving failure evidence.
- [ ] Configured publisher confirms, consumer acks/idempotency, and proper timeout/retry handling.
- [ ] Measured backlog, disk usage, consumer lag, and configured TLS/vhost permissions.
- [ ] Avoided altering queue types or TTLs affecting live data without a rollout plan.

**Takeaway:** **Choose the queue type first, then set lifetimes.** Classic and quorum queues serve consume-and-ack work; streams serve offset-replayable event history with retention. `x-message-ttl` limits message age **inside a queue**; `x-expires` limits **unused queue** lifetime; stream retention limits **historical data** by age/size. Combine publisher confirms, consumer acknowledgements, DLX, load limits, and monitoring so data lifecycles meet SLAs without unintended data loss.
