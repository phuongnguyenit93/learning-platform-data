# Distinguishing Ready and Unacknowledged States in a Queue

> **Chapter:** Message Consuming  
> **Lesson:** Distinguishing Ready and Unacknowledged States in a Queue  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — building asynchronous messaging systems with RabbitMQ using exchanges, queues, bindings, routing, and publish/consume mechanisms in Java or Spring AMQP; practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the difference between **Ready** (messages waiting to be delivered) and **Unacked** (messages delivered to a consumer but not yet acknowledged) in a RabbitMQ queue.
2. Correctly read `messages_ready`, `messages_unacknowledged`, and `messages`, distinguishing current **backlog** from total messages ever processed historically.
3. Predict state transitions during `basic.get`/`basic.consume`, `basic.ack`, `basic.nack`/`basic.reject`, auto-ack, channel closure, or connection loss.
4. Explain how prefetch limits unacked deliveries and why rising `Unacked` can indicate slow, stuck, or overloaded consumers.
5. Distinguish consumer acknowledgements from producer publisher confirms, avoiding mistaking "message left Ready" for "business operation succeeded".
6. Practice with the RabbitMQ Java Client and cross-check Management UI, CLI, and HTTP API; connect these concepts to Spring AMQP listeners.
7. Design ACK, retry, dead-letter, idempotency, and observability policies matching reliability requirements.

**Target outcome:** starting from an empty queue, publish three messages; fetch one with manual ACK and hold it unacknowledged to observe **Ready = 2, Unacked = 1, Total = 3**; then test ACKing vs. closing the channel to observe the two different outcomes.

> **Lesson scope:** focuses on **message states during consumption**. All publish, ACK, or fault-injection exercises must be run only on a lab queue you control. Never purge, delete, or requeue messages on production queues to generate sample numbers.

## 2. Where Do Ready and Unacked Sit in the Message Lifecycle?

When a publisher sends a message to an exchange, RabbitMQ uses bindings to route it into one or more queues. For each routed queue, a message can either be waiting for delivery or already delivered to a consumer.

```mermaid
flowchart LR
    P["Publisher"] -->|"basic.publish"| X{"Exchange"}
    X -->|"Route via binding"| Q[("Queue")]
    Q --> R["Ready\nnot yet delivered to consumer"]
    R -->|"basic.consume / basic.get\nmanual ACK"| U["Unacked\ndelivered, awaiting ACK/NACK"]
    U -->|"basic.ack"| D["Complete\nleaves queue"]
    U -->|"basic.nack\nrequeue=true"| R
    U -->|"Channel/connection closed\nbefore ACK"| R
    U -->|"basic.reject/nack\nrequeue=false"| DLX["Removed from queue\nor dead-lettered if DLX exists"]
```

Three concepts must be kept distinct:

| Concept | UI / metric | Meaning |
|---|---|---|
| **Ready** | `Ready` / `messages_ready` | Messages **waiting and eligible to be delivered** to a consumer per queue state. |
| **Unacked** (unacknowledged) | `Unacked` / `messages_unacknowledged` | Messages **delivered by the broker** to a consumer using manual acknowledgement, for which the broker **has not yet received a final disposition**. |
| **Total** | `Total` / `messages` | Total messages remaining across both groups at a given observation point. |

When there are no concurrent mutations and values come from the same snapshot:

\[
\text{Total} = \text{Ready} + \text{Unacked}
\]

Example:

```text
Ready   = 7  (waiting for consumers to take)
Unacked = 3  (delivered, not yet ACKed)
Total   = 10 (still present in the queue)
```

**Do not misinterpret:** `Total=10` **does not** mean "10 messages have been sent in total since startup". It is the **current backlog**, which decreases when consumers ACK, messages hit TTL, messages are rejected without requeue, or messages are removed by policy/operations.

### 2.1 Ready Does Not Mean Data Lives Only in RAM

`Ready` is a **delivery state**, not an assertion about whether a message resides solely in RAM or on disk. How the broker stores messages depends on queue type (classic/quorum), durability, persistence, RabbitMQ version, memory/disk pressure, and storage mechanisms.

A Ready message can be persistent in a durable queue; an Unacked message continues to be tracked by the broker until acknowledged or the channel/connection changes. Do not use these two counts to infer power-loss durability directly.

### 2.2 Unacked Does Not Mean the Consumer Has Finished Processing

Suppose Billing receives `payment.completed` and begins recording invoice data:

```text
Message Ready
    ↓ delivered by broker
Message Unacked
    ↓ consumer validates JSON
    ↓ calls DB
    ↓ commits transaction
    ↓ consumer sends basic.ack
Message leaves queue
```

Throughout validation, DB calls, and preparing the ACK, the message typically remains **Unacked**. The broker does not know business logic succeeded merely because the message was delivered. Conversely, if an application ACKs before writing to the DB, the message can leave the queue **before the work actually finishes**, risking lost tasks.

## 3. State Transition Table by Operation

Assume a queue holds one message M with no other activity. Basic state transitions:

| Event | Ready | Unacked | Total | Key point |
|---|---:|---:|---:|---|
| Newly created empty queue | 0 | 0 | 0 | No backlog yet. |
| Publish M routed into queue | 1 | 0 | 1 | M is waiting for a consumer. |
| Consumer receives M with `autoAck=false` | 0 | 1 | 1 | M is delivered, still under consumer acknowledgement responsibility. |
| Consumer ACKs M | 0 | 0 | 0 | M leaves the queue after valid acknowledgement. |
| Instead of ACK, consumer NACKs M with `requeue=true` | 1 | 0 | 1 | M is eligible for delivery again; may go right to another consumer. |
| Consumer NACKs M with `requeue=false` | 0 | 0 | 0 | M leaves source queue; goes to DLX **if configured and routable**. |
| Connection holding Unacked M closes | Can return to 1 | Can return to 0 | 1 | Broker prepares unacked delivery for redelivery. |
| Consumer receives M with `autoAck=true` | 0 | 0 | 0 | Broker considers delivery complete upon dispatch, without waiting for business logic. |

**This table illustrates a single message in a queue with no concurrent traffic.** In real systems, dozens of publishers and consumers may run simultaneously; the UI also refreshes periodically, so do not expect to witness every step as a static snapshot.

### 3.1 Sequence A — Successful Manual ACK

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ queue
    participant C as Consumer
    participant DB as Database
    P->>B: Publish M
    Note over B: Ready=1, Unacked=0
    B->>C: basic.deliver M
    Note over B: Ready=0, Unacked=1
    C->>DB: Process and commit M
    DB-->>C: Success
    C-->>B: basic.ack(deliveryTag)
    Note over B: Ready=0, Unacked=0
```

### 3.2 Sequence B — Consumer Dies Before ACK

```mermaid
sequenceDiagram
    participant B as RabbitMQ queue
    participant A as Consumer A
    participant C as Consumer B
    B->>A: Deliver M (manual ack)
    Note over B: Ready=0, Unacked=1
    Note over A: Process crash / connection lost
    B->>B: Requeue unacked delivery
    Note over B: Ready may rise again
    B->>C: Redeliver M
    Note over B: Ready=0, Unacked=1
    C-->>B: basic.ack after processing
    Note over B: M leaves queue
```

A message can **reappear in Ready** after having been Unacked. This is normal recovery behavior and does not by itself prove the publisher sent the message twice.

### 3.3 Rapidly Dropping Ready Does Not Prove Messages Were Lost

If a publisher sends 100 messages and fast consumers process and ACK them immediately, Ready may hover near 0. Sampling only every few seconds, you may **never see** 100 messages in the queue even though all 100 arrived and were processed.

To verify actual flow, inspect **publish rate, deliver/get rate, acknowledgement rate, logs/transaction records, and DLQs** rather than relying on a single Ready snapshot.

## 4. Manual Acknowledgement: Who Is Responsible for Clearing Unacked?

With manual ACK (`autoAck=false`), RabbitMQ attaches a **delivery tag** to each delivery. After successfully processing business work, the consumer calls:

```java
long tag = delivery.getEnvelope().getDeliveryTag();
channel.basicAck(tag, false);
```

- `deliveryTag` identifies the delivery **within the receiving channel's scope**; it is not a business message ID.
- `multiple=false` ACKs only the delivery with the specified tag.
- `multiple=true` can ACK multiple unacked deliveries up to that tag; misusing it can ACK unprocessed messages.
- ACK must be sent **on the exact channel that received the delivery**. ACKing on the wrong channel, re-ACKing an already-ACKed tag, or using an invalid tag can trigger `PRECONDITION_FAILED` and cause the broker to close the channel.
- ACK is sent **after** business side effects complete per the system's safety rules.

### 4.1 `basic.reject` and `basic.nack`

```java
// Return delivery to queue for redelivery:
channel.basicNack(tag, false, true);

// Do not requeue delivery; if queue has DLX, may dead-letter:
channel.basicNack(tag, false, false);

// Reject a single message without requeue:
channel.basicReject(tag, false);
```

The second parameter of `basicNack(tag, multiple, requeue)` controls whether multiple deliveries are affected; the third parameter controls **whether to requeue**. `basicReject(tag, requeue)` applies to a single delivery and has no `multiple` parameter.

**Poison message warning:** if every error calls NACK with `requeue=true` and consumers keep picking it right back up, a schema-invalid message will spin continuously. Separate permanent from transient errors, and use bounded retries with backoff and a DLQ instead of infinite requeues.

### 4.2 ACK Does Not Affect Other Queues

A fanout/topic exchange can route **one copy into each matching queue**. Billing ACKing a delivery in `billing.q` **does not** remove the corresponding message in `audit.q`. Ready/Unacked/Total are **per-queue** metrics, not a "global broker-wide message state".

### 4.3 Consumer ACK vs. Publisher Confirm

| Mechanism | Communication direction | What it confirms | What it does NOT confirm |
|---|---|---|---|
| **Publisher confirm** | Broker → publisher | Broker processed/accepted responsibility for the publish per confirm semantics. | That a consumer received and committed business work. |
| **Consumer acknowledgement** | Consumer → broker | Consumer reports it finished processing the delivery on its side. | That the publisher no longer needs to retry, or that other subscribers finished. |
| **`basic.return`** | Broker → publisher | Message could not route to any queue when `mandatory=true`, subject to alternate exchange. | Does not say a consumer failed processing. |

If a publisher receives a confirm ACK, the queue may still show **Ready** because no consumer exists yet. If a consumer fetched it without ACKing yet, the queue may show **Unacked**. Inspect the right layer of the pipeline.

## 5. Auto-Ack: Why Can Messages Bypass Unacked?

In the Java Client:

```java
channel.basicConsume(
        "lab.ready-unacked.q",
        true, // autoAck=true
        deliverCallback,
        cancelCallback
);
```

When `autoAck=true` is enabled, the broker considers the delivery acknowledged as soon as it is sent to the client; the consumer does not call `basicAck`. Messages can leave the queue very quickly and **do not sit stably in Unacked**.

Advantage: less ACK handling code and potentially higher throughput for non-critical data. Risk: if the process receives a message and crashes before writing to the DB, the message has already left the queue and **will not be redelivered automatically** even though the business work never finished.

| Mode | When broker considers delivery finished | Suitable for |
|---|---|---|
| **Manual ACK** | When broker receives consumer ACK after processing | Payment/order/work queues that must avoid lost jobs, tolerating redelivery and duplicates. |
| **Auto ACK** | When broker dispatches delivery, without waiting for business completion | Best-effort flows that tolerate loss on client failure and understand reliability limits. |

**Never enable `autoAck` just to keep the Unacked metric at 0.** A cleaner-looking dashboard does not mean a safer system.

## 6. `basic.consume`, `basic.get`, and Prefetch

### 6.1 Push Consumer — `basic.consume`

This is the standard pattern for continuously processing apps: RabbitMQ pushes messages to registered consumers when messages are available and the consumer has capacity.

```java
channel.basicConsume(
        "lab.ready-unacked.q",
        false, // manual ack
        (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();

            // Validate, execute business logic, commit transaction...
            process(delivery.getBody());

            channel.basicAck(tag, false);
        },
        consumerTag -> System.out.println("Cancelled: " + consumerTag)
);
```

`process` represents application business logic not defined in the snippet. Real code must handle exceptions, retries, idempotency, and controlled shutdown. **Never ACK when business logic throws an exception** and treat the message as finished.

### 6.2 One-Shot Polling — `basic.get`

```java
GetResponse response = channel.basicGet(
        "lab.ready-unacked.q",
        false // manual ack
);
if (response != null) {
    long tag = response.getEnvelope().getDeliveryTag();
    // Until ACKed, the message moves to Unacked.
    channel.basicAck(tag, false);
}
```

`basic.get` lets you **fetch exactly one message** on demand, which is very convenient in a lab to hold a message in Unacked. However, you should not build a continuous `basic.get` polling loop for high-throughput systems. Usually `basic.consume` is preferred.

Notably, **prefetch does not apply to `basic.get` the way it applies to push consumers**; do not rely on `basicQos(1)` thinking `basic.get` polling can only have one Unacked delivery. In our lab, the application code itself calls `basicGet` only once, resulting in one in-flight delivery.

### 6.3 Prefetch and Unacked Count

When using `basic.consume` with manual ack, you can set QoS:

```java
channel.basicQos(1);
```

In RabbitMQ, `basicQos(1)` with default scope typically sets **a limit of one unacked delivery per applicable consumer** under RabbitMQ's prefetch semantics. While that consumer has not ACKed the delivery, the broker stops pushing additional deliveries to it until space opens up.

```text
Queue Ready=9, Unacked=1
Consumer A: prefetch=1, currently processing M1
Broker: waits for A to ACK before delivering more to A
```

| Prefetch | Observable behavior | Trade-off |
|---|---|---|
| `1` | Each consumer holds at most one Unacked delivery under normal conditions | Easier to keep local processing order, fewer in-flight messages, though throughput may suffer on slow tasks. |
| `10` | One consumer can hold up to ~10 Unacked deliveries | Leverages concurrency/batching, yet holds more messages Unacked. |
| `0` | Typically means no prefetch limit applied | Risk of many Unacked deliveries / memory pressure if consumer is slow. |

**RabbitMQ note:** prefetch semantics can differ from generic AMQP 0-9-1 descriptions; RabbitMQ applies `prefetchCount` independently per consumer under the common `global=false` setting. If channel-wide coordination is needed, read the QoS docs for your exact client/broker versions.

Do not expect `Unacked` to **always equal** `prefetchCount × consumer count`: that is only a **theoretical upper bound under matching conditions**, whereas the actual number depends on message volume, consumer speed, ACK latency, and QoS scope.

## 7. Multi-Consumer Scenarios and State Changes

### 7.1 Two Consumers on the Same Queue

```mermaid
flowchart TB
    Q[("jobs.q\nReady=8, Unacked=2")] -->|"Delivery 1"| A["Worker A\nUnacked=1"]
    Q -->|"Delivery 2"| B["Worker B\nUnacked=1"]
```

If A and B both read from `jobs.q` with `prefetch=1`, there can be 2 Unacked deliveries, one held by each consumer. **Each worker does not receive a private copy of every message.** Once A ACKs, the broker can deliver the next Ready message to A.

### 7.2 Slow Consumers

Suppose a queue has 1,000 messages, 5 consumers, and prefetch=10 per consumer:

- `Ready` can be around 950 and `Unacked` around 50 once consumers are saturated.
- If consumers take a long time, Unacked may remain near 50.
- As processing finishes and ACKs arrive, messages leave Unacked; the broker delivers new messages, keeping Unacked filled up again.
- `Ready` grows continuously if the publish rate exceeds total processing throughput, even while all consumers are busy.

This is a qualitative illustration; exact numbers depend on sampling moment, processing speed, policies, and broker capacity.

### 7.3 Consumer Disconnects Before ACK

When a channel/connection holding unacked deliveries closes, RabbitMQ can **requeue** those deliveries, returning messages to an eligible queue position for another consumer to receive. When another consumer is waiting, the message may be redelivered **almost instantaneously**, so quickly that the UI may not catch Ready rising.

The `delivery.getEnvelope().isRedeliver()` flag in the Java Client helps observe that a delivery was sent before, yet **does not** replace business tracking/idempotency. Duplicate messages can be published by producers without carrying the `redelivered` flag.

### 7.4 Acknowledgement Timeout

RabbitMQ enforces a **consumer delivery acknowledgement timeout** in supported versions/configurations. If a consumer holds a delivery too long without ACKing, the broker can close the channel with a protocol exception and return unacked deliveries for redelivery.

Therefore, prolonged high `Unacked` has real operational consequences, not just "workers are busy". Measure actual processing durations, configure appropriate prefetch and timeouts, and never raise timeouts indefinitely to mask stuck workers.

### 7.5 Changes Outside the Ready → Unacked → ACK Path

- **Message TTL:** Ready messages can expire and be dropped or dead-lettered; an Unacked message does not immediately revert to expired Ready status solely because TTL elapsed while unacked.
- **Queue max-length/overflow:** can drop Ready messages or reject publishes depending on policy.
- **Purge:** removes **Ready** messages, without directly reclaiming already-Unacked messages.
- **Queue delete:** deletes the queue resource and associated data/consumers; not an ACK operation.
- **Quorum queue delivery limit:** a message redelivered beyond the limit can be dropped or dead-lettered per queue/broker configuration.

Do not attribute every drop in `Total` to consumer ACKs; inspect TTL, DLX, queue policies, administrative actions, and logs.

## 8. Java Lab: Observing Ready → Unacked → ACK or Requeue

This lab uses the **RabbitMQ Java Client**, Java 17+, and Maven. To observe the Unacked state reliably, the program **fetches one message with `basicGet(..., false)` and waits for you to press Enter** before ACKing/NACKing. This lets you inspect the queue without needing a long-lived consumer subscription.

### 8.1 Environment Preparation

Assumptions:

- RabbitMQ is running with an AMQP listener at `127.0.0.1:5672` and the Management Plugin at `http://127.0.0.1:15672`.
- You have a lab vhost, e.g., `/`, and an account with appropriate configure/read/write permissions.
- Operate only on queue **`lab.ready-unacked.005.q`** dedicated to this lesson.
- No other process is reading the queue; no TTL/overflow policy automatically removes messages during the lab.
- Use **synthetic business messages**, with no PII or real payment data.

**Never pick a production queue for experiments.** If the lab queue already contains messages from an earlier lesson, do not purge/delete them to make numbers look clean; rename the test queue in code or intentionally drain the old lab data.

### 8.2 Project Structure

```text
rabbitmq-ready-unacked-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── QueueStateLab.java
```

**`pom.xml`**:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>rabbitmq-ready-unacked-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

This is an example configuration using RabbitMQ Java Client 5.x. Real projects should use centrally managed dependency versions and verify broker compatibility.

### 8.3 `QueueStateLab.java` Code

```java
package demo;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.Set;
import java.util.UUID;

public class QueueStateLab {

    // Fixed lab queue to avoid accidentally touching production queues.
    private static final String QUEUE = "lab.ready-unacked.005.q";

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static ConnectionFactory factory() {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(
                Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        factory.setUsername(env("RABBITMQ_USER", "guest"));
        factory.setPassword(env("RABBITMQ_PASS", "guest"));
        return factory;
    }

    private static void setup(Channel channel) throws Exception {
        // Durable, non-exclusive, non-auto-delete queue.
        channel.queueDeclare(QUEUE, true, false, false, null);
        System.out.println("Lab queue ready: " + QUEUE);
    }

    private static void send(Channel channel, int count)
            throws Exception {
        if (count < 1 || count > 20) {
            throw new IllegalArgumentException(
                    "Send between 1 and 20 lab messages");
        }

        setup(channel);
        channel.confirmSelect();

        for (int i = 1; i <= count; i++) {
            String eventId = UUID.randomUUID().toString();
            String body = """
                    {"eventId":"%s",
                     "eventType":"lab.job.created",
                     "sequence":%d}
                    """.formatted(eventId, i);

            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("UTF-8")
                            .deliveryMode(2)
                            .messageId(eventId)
                            .build();

            channel.basicPublish(
                    "", // default direct exchange
                    QUEUE, // routing key = queue name for default exchange
                    properties,
                    body.getBytes(StandardCharsets.UTF_8)
            );
        }

        channel.waitForConfirmsOrDie(5_000);
        System.out.println("Published " + count + " lab messages");
    }

    private static void inspect(Channel channel) throws Exception {
        // Passive declare reads existing metadata without creating the queue.
        AMQP.Queue.DeclareOk info =
                channel.queueDeclarePassive(QUEUE);

        System.out.println("Queue = " + info.getQueue());
        System.out.println(
                "Ready = " + info.getMessageCount());
        System.out.println(
                "Registered consumers = " + info.getConsumerCount());
        System.out.println(
                "To view Unacked and Total: use Management UI/CLI/API");
    }

    private static void hold(Channel channel, String mode)
            throws Exception {

        // AutoAck=false: delivery moves to Unacked.
        GetResponse response = channel.basicGet(QUEUE, false);

        if (response == null) {
            System.out.println("Queue has no Ready messages");
            return;
        }

        long tag = response.getEnvelope().getDeliveryTag();
        String body = new String(
                response.getBody(), StandardCharsets.UTF_8);

        System.out.println("Received: " + body);
        System.out.println("DeliveryTag = " + tag);
        System.out.println(
                "Redelivered = "
                        + response.getEnvelope().isRedeliver());
        System.out.println(
                "Message is now UNACKED until disposition/close");
        System.out.println(
                "Observe Ready/Unacked/Total, then press Enter...");
        System.in.read();

        switch (mode) {
            case "hold-ack" -> {
                channel.basicAck(tag, false);
                System.out.println("ACK sent");
            }
            case "hold-requeue" -> {
                channel.basicNack(tag, false, true);
                System.out.println("NACK requeue=true sent");
            }
            case "hold-close" ->
                    System.out.println(
                            "No ACK. Channel will close on return");
            default -> throw new IllegalArgumentException(mode);
        }
        // In hold-close: main's try-with-resources closes the channel.
        // Broker requeues the Unacked delivery.
    }

    private static void autoGet(Channel channel) throws Exception {
        // Illustrates best-effort mode only. Broker does not wait for ACK.
        GetResponse response = channel.basicGet(QUEUE, true);
        if (response == null) {
            System.out.println("No Ready message");
            return;
        }

        System.out.println("Auto-acked at delivery:");
        System.out.println(new String(
                response.getBody(), StandardCharsets.UTF_8));
        System.out.println(
                "No basicAck call; no stable Unacked state");
    }

    private static void usage() {
        System.out.println(
                "Usage: QueueStateLab setup|send [1..20]|inspect"
                + "|hold-ack|hold-requeue|hold-close|auto-get");
    }

    public static void main(String[] args) throws Exception {
        Set<String> modes = Set.of(
                "setup", "send", "inspect", "hold-ack",
                "hold-requeue", "hold-close", "auto-get");

        if (args.length < 1 || args.length > 2
                || !modes.contains(args[0])
                || (args.length == 2 && !args[0].equals("send"))) {
            usage();
            return;
        }

        try (Connection connection = factory().newConnection();
             Channel channel = connection.createChannel()) {

            switch (args[0]) {
                case "setup" -> setup(channel);
                case "send" -> {
                    int count = args.length == 2
                            ? Integer.parseInt(args[1]) : 3;
                    send(channel, count);
                }
                case "inspect" -> inspect(channel);
                case "hold-ack", "hold-requeue", "hold-close" ->
                        hold(channel, args[0]);
                case "auto-get" -> autoGet(channel);
                default -> throw new IllegalStateException(args[0]);
            }
        }
    }
}
```

### 8.4 Role of Each Mode

| Mode | What it does | Expected state impact |
|---|---|---|
| `setup` | Declares durable lab queue, no publish | Queue exists; does not clear old messages. |
| `send 3` | Publishes three persistent messages, waits for confirm | With no consumer: Ready increases by 3, Unacked unchanged. |
| `inspect` | Passive queue declare | Reads **Ready** and consumer count; does not provide Unacked. |
| `hold-ack` | `basicGet(autoAck=false)`, waits for Enter then ACKs | While waiting: Ready drops by 1, Unacked increases by 1; after ACK: Total drops by 1. |
| `hold-requeue` | Manual get then NACK `requeue=true` | While waiting: Unacked increases by 1; after NACK: message becomes eligible for delivery again. |
| `hold-close` | Manual get then closes channel without ACKing | Broker requeues the Unacked delivery when channel/connection closes. |
| `auto-get` | `basicGet(autoAck=true)` | Message leaves Ready/Total without waiting for business ACK. |

**Note:** `setup`/`send` do not delete an existing queue. If a queue with the same name exists with different attributes, a declaration can raise `406 PRECONDITION_FAILED` and close the channel. Never purge/delete a queue used by someone else; pick a different lab name and retry.

### 8.5 Account Configuration

By default the code connects to `127.0.0.1:5672`, vhost `/`, `guest/guest`; RabbitMQ typically permits `guest` only from loopback. For a dedicated broker, set environment variables instead of hardcoding credentials in source code.

**Bash:**

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

**PowerShell:**

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ password"
```

In real deployments, use per-service/vhost accounts, a secret manager, and TLS where appropriate; never leave passwords in command history or repositories.

### 8.6 Step 1 — Create the Queue and Send Three Messages

From the directory containing `pom.xml`:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.QueueStateLab -Dexec.args=setup
mvn -q compile exec:java -Dexec.mainClass=demo.QueueStateLab -Dexec.args="send 3"
mvn -q compile exec:java -Dexec.mainClass=demo.QueueStateLab -Dexec.args=inspect
```

PowerShell:

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.QueueStateLab" "-Dexec.args=setup"
mvn -q compile exec:java "-Dexec.mainClass=demo.QueueStateLab" "-Dexec.args=send 3"
mvn -q compile exec:java "-Dexec.mainClass=demo.QueueStateLab" "-Dexec.args=inspect"
```

If the queue started empty with no consumers, the outcome is:

```text
Ready   = 3
Unacked = 0
Total   = 3
```

`inspect` prints only Ready, not Unacked or Total; view the latter two in the Management UI, CLI, or HTTP API.

### 8.7 Step 2 — Hold One Message in Unacked

In terminal A:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.QueueStateLab -Dexec.args=hold-ack
```

**Do not press Enter yet.** The terminal prints the body and delivery tag of the fetched message. In terminal B or the Management UI, inspect the queue. Assuming no other consumer exists:

```text
Ready   = 2
Unacked = 1
Total   = 3
```

Explanation: the message was delivered, yet the broker still holds responsibility for this delivery because no ACK has arrived. `Total` does not drop when a message transitions from Ready to Unacked.

Return to terminal A and press Enter. The program calls `basicAck(tag, false)`:

```text
Ready   = 2
Unacked = 0
Total   = 2
```

If the UI has not updated yet, refresh after the program prints `ACK sent` and the channel/connection closes. Do not infer from a stale snapshot that ACK failed.

### 8.8 Step 3 — Reproduce Requeue and Redelivery

With two Ready messages remaining from the previous step, run `hold-close`:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.QueueStateLab -Dexec.args=hold-close
```

While the program waits for Enter:

```text
Ready   = 1
Unacked = 1
Total   = 2
```

Press Enter. The program **does not ACK** and closes the channel/connection. When the broker detects channel closure, the Unacked delivery is requeued; with no other consumers, expect:

```text
Ready   = 2
Unacked = 0
Total   = 2
```

To observe a requeued message, run `hold-ack` or `hold-requeue` again; under proper lab conditions, the delivery can print `Redelivered = true`. That is not guaranteed to be the exact next message in strict order for every queue type, due to ordering/requeue/priority mechanisms and timing.

### 8.9 Step 4 — Compare NACK and Auto-Ack

Run `hold-requeue` on the test queue while Ready messages remain:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.QueueStateLab -Dexec.args=hold-requeue
```

While waiting, one message is Unacked. After Enter, the code calls `basicNack(tag, false, true)`; the message returns to deliverable state, and `Total` does not decrease.

Run `auto-get` on a Ready message:

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.QueueStateLab -Dexec.args=auto-get
```

This message leaves the queue when delivered under auto-ack; **there is no wait for a business ACK**. Contrast this with `hold-ack`: manual ACK lets you retain responsibility for the message during processing.

### 8.10 Results to Record

| Step | Ready | Unacked | Total | Notes |
|---|---:|---:|---:|---|
| New lab queue, before publish | 0 | 0 | 0 | Empty. |
| After `send 3` | 3 | 0 | 3 | Three messages waiting. |
| `hold-ack` waiting for Enter | 2 | 1 | 3 | One delivery unacked. |
| After `hold-ack` | 2 | 0 | 2 | ACK removes one message. |
| `hold-close` waiting for Enter | 1 | 1 | 2 | One delivery unacked. |
| After `hold-close`, broker requeues | 2 | 0 | 2 | Message returns to Ready. |
| `hold-requeue` while waiting | 1 | 1 | 2 | Unacked increases. |
| After NACK requeue | 2 | 0 | 2 | Does not discard message. |
| After one `auto-get` | 1 | 0 | 1 | Does not wait for business ACK. |

This is an **acceptance table for one controlled run**. Running `send` multiple times accumulates messages. If the queue already has data, TTL, other publishers, or other consumers, counts will differ; **never delete data outside lab scope just to match the table**.

## 9. Checking Ready/Unacked via Management UI, CLI, and HTTP API

### 9.1 Management UI

Open the RabbitMQ Management UI, typically at `http://127.0.0.1:15672`. Select the right vhost, go to **Queues and Streams**, and open `lab.ready-unacked.005.q`.

Three key fields:

| Field | Meaning |
|---|---|
| **Ready** | Number of messages waiting for the broker to deliver to consumers. |
| **Unacked** | Number of messages delivered whose completion has not yet been confirmed to the broker. |
| **Total** | Total messages currently in the queue (Ready + Unacked in the snapshot). |

While `hold-ack` is waiting for Enter, expect the UI to display `Ready=2, Unacked=1`. After ACK, `Unacked` drops and `Total` drops. With `hold-close`, Unacked can move back to Ready when the connection closes.

**Note on statistics delay:** Management screens sample data periodically while state changes in flight. If numbers do not match immediately, re-check after the broker finishes processing ACK/connection close, and cross-check CLI/API and program logs.

Additional metrics to watch:

- `Consumers`: number of subscriptions using `basic.consume`/listener containers. **`basic.get` creates no long-lived consumer subscription**, so `Consumers=0` in the lab is normal even with `Unacked=1`.
- `Publish rate`: rate at which messages are published, not current Ready backlog.
- `Deliver / Get rate`: rate at which the broker delivers messages or clients fetch them.
- `Ack rate`: rate at which the broker receives consumer acknowledgements.
- `Redeliver rate`: indicator of messages being redelivered; can signal consumer crashes, ACK failures, or requeue loops.
- `Memory / Disk / Node alarms`: helps separate slow application processing from broker resource issues.

### 9.2 CLI on the RabbitMQ Node

On a host/node with RabbitMQ installed:

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers durable
```

If using a Docker container named `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers durable
```

Example while `hold-ack` holds one delivery:

```text
name                     messages_ready messages_unacknowledged messages consumers durable
lab.ready-unacked.005.q  2              1                       3        0         true
```

`consumers=0` **does not contradict** `Unacked=1` when the delivery was fetched with `basic.get`, because that is not a consumer subscription.

Do not use metrics from a **different vhost** to draw conclusions about your lab queue. The same queue name in vhost `/` and `/training` represents two independent resources.

### 9.3 Management HTTP API

Vhost `/` must be URL-encoded as `%2F`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.ready-unacked.005.q"
```

In the JSON response, look at:

```json
{
  "name": "lab.ready-unacked.005.q",
  "vhost": "/",
  "messages_ready": 2,
  "messages_unacknowledged": 1,
  "messages": 3,
  "consumers": 0
}
```

This is an **excerpt illustrating key fields**, not RabbitMQ's full response. Your results depend on actual state. HTTP `401/403` errors indicate credential/permission problems, not proof that the queue does not exist.

### 9.4 Why Does `queueDeclarePassive` Not Report Unacked?

In the RabbitMQ Java Client:

```java
AMQP.Queue.DeclareOk info =
        channel.queueDeclarePassive("lab.ready-unacked.005.q");

System.out.println(info.getMessageCount());
System.out.println(info.getConsumerCount());
```

`getMessageCount()` from `queue.declare-ok` reflects only **Ready** messages, not total Ready + Unacked. `getConsumerCount()` is the number of consumer subscriptions. To read Unacked/Total, use the Management UI, HTTP API, or `rabbitmqctl list_queues`.

**If the queue does not exist**, a passive declare can raise `404 NOT_FOUND` and close the checking channel. Do not call passive declare on a publisher channel with outstanding messages without being prepared to handle channel errors.

## 10. Spring AMQP: Same States, Framework-Managed ACK

In Spring Boot, `@RabbitListener` typically creates push consumers via a listener container. The broker uses the exact same Ready and Unacked states. Spring simply manages lifecycle, concurrency, conversion, and acknowledgement based on configuration.

### 10.1 AUTO Mode: Framework ACKs When Listener Completes

Example:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Service;

@Service
public class OrderListenerAuto {

    @RabbitListener(queues = "lab.ready-unacked.005.q")
    public void onMessage(String body) {
        // Work must genuinely finish or commit before returning.
        System.out.println("Received: " + body);
    }
}
```

With **`AcknowledgeMode.AUTO`** (a common mode), the container typically ACKs the delivery after the callback returns successfully. If the listener throws an exception, reject/requeue/retry behavior depends on the container, retry advice, and error handler.

**Spring AMQP `AUTO` is not the same as RabbitMQ Java Client `autoAck=true`.** Spring `AUTO` means **the container manages acknowledgement after the listener executes**, whereas Java Client `autoAck=true` tells the broker not to wait for application ACK. To understand whether data is safe, distinguish these very similar names carefully.

| Configuration | Who performs the ACK? | Does the broker see Unacked during processing? |
|---|---|---|
| RabbitMQ Java Client `basicConsume(autoAck=true)` | Broker treats delivery as acknowledged upon dispatch | No stable Unacked state for that delivery. |
| Spring listener `AcknowledgeMode.AUTO` | Spring container ACKs when listener succeeds | **Can show Unacked** while the listener is processing. |
| Spring listener `AcknowledgeMode.MANUAL` | Application sends `basicAck`/`basicNack` | Shows Unacked until application resolves the delivery. |
| Spring listener `AcknowledgeMode.NONE` | Effectively uses broker-level no-ack | Does not hold deliveries waiting for manual ACK. |

This is one of the **most important misconceptions** when viewing RabbitMQ dashboards alongside Spring AMQP.

### 10.2 Configuring MANUAL ACK and `prefetch=1`

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ManualAckListenerConfig {

    @Bean("manualAckContainerFactory")
    public SimpleRabbitListenerContainerFactory manualFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(1);
        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(1);
        return factory;
    }
}
```

Listener using that factory:

```java
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Service;

@Service
public class ManualAckLabListener {

    @RabbitListener(
            queues = "lab.ready-unacked.005.q",
            containerFactory = "manualAckContainerFactory")
    public void onMessage(Message message, Channel channel)
            throws Exception {

        long tag = message.getMessageProperties().getDeliveryTag();
        String body = new String(
                message.getBody(), StandardCharsets.UTF_8);

        // Demo: replace log printing with validation + business transaction.
        // Must complete business work before ACK.
        System.out.println("Processing: " + body);
        channel.basicAck(tag, false);
    }
}
```

**Demo limitations:** the snippet logs and ACKs for illustration. Production requires contract validation, idempotent processing, business commits, and exception classification. Under **MANUAL**, if code throws **before ACK/NACK**, the container does not automatically know to ACK on the application's behalf; the message can remain Unacked until error/lifecycle handling changes. Configure explicit error branches, retry/backoff, dead-lettering, and monitoring.

### 10.3 Why Does Unacked Rise When Concurrency/Prefetch Increase?

Suppose a container has 4 consumers, each with prefetch 20. The broker can dispatch many deliveries to keep workers busy, pushing `Unacked` up significantly even when zero errors occur.

There is no single universal "optimal Unacked value". You must balance:

- Processing latency and downstream DB/API speed.
- Total consumer count and actual prefetch.
- How many in-flight messages are needed to sustain throughput.
- ACK timing and consumer acknowledgement timeout.
- Ordering/competing-consumer requirements.
- Consumer memory/CPU and broker capacity.

Increasing concurrency when downstream cannot keep up may only raise Unacked, timeouts, and redeliveries without raising useful throughput.

## 11. Reliability: From Unacked to Idempotency and Dead-Lettering

### 11.1 ACK Alone Does Not Guarantee Exactly-Once Side Effects

Classic scenario:

1. Consumer receives M; broker puts M in Unacked.
2. Consumer writes to the database and commits successfully.
3. Consumer sends `basicAck`, but the network drops and the broker never receives it.
4. Channel/connection closes; RabbitMQ can requeue M.
5. Another consumer receives M again and **risks executing business logic twice**.

The solution is **consumer idempotency**:

```text
Receive eventId = "evt-123"
  → begin database transaction
  → insert eventId into processed_events (unique key)
  → if already exists: skip side effects, commit
  → if new: apply business updates, commit
  → after commit succeeds: basicAck(deliveryTag, false)
```

In this example, `eventId` is the business event ID, kept unchanged across retries/replays of the same event; `deliveryTag` is only a channel-local delivery identifier and **cannot replace `eventId`** as a durable deduplication key. One event may be handled by multiple queues/services, so deduplication is normally scoped per **consumer group/handler**.

### 11.2 Publishers Can Create Duplicates Without Redelivery

A publisher sends a message, the broker accepts it, then the publisher disconnects before receiving the confirm. The publisher retries the same event, and the queue receives **two copies**. This duplicate message need not carry `redelivered=true`.

Thus distinguish:

| Duplicate source | Broker signal | Protection |
|---|---|---|
| Consumer unacked then disconnected | May see `redelivered=true` on redelivery. | Idempotency via `eventId`, ACK after transaction. |
| Publisher retries on uncertain confirm | Can produce two independent publishes without redelivery flag. | Outbox, stable publish ID, idempotent consumer. |
| Application retries by publishing a new message | Appears as a new message in queue despite same business event. | Event ID conventions, retry metadata, and dedupe logic. |

**Never rely solely on the `redelivered` flag to decide whether to skip a message.** Always check durable business/processed-event state when reliability is required.

### 11.3 Transient vs. Permanent Errors

| Error type | Examples | Common policy |
|---|---|---|
| **Transient** | DB timeout, downstream API `503`, rate limit | Bounded retries with backoff/delay; avoid tight requeues. |
| **Permanent** | Schema-invalid JSON, unsupported event type, invalid ID | Reject/NACK `requeue=false`; route to DLQ/quarantine if configured. |
| **Duplicate already-processed event** | Event ID already present in processed table | Complete idempotently and ACK without repeating side effects. |
| **Consumer/process stopped** | Connection/channel closed before ACK | Broker makes Unacked deliveries eligible for redelivery; new consumer must tolerate duplicates. |

**DLX does not exist automatically.** `basicReject(tag, false)` or `basicNack(tag, false, false)` sends a message to a DLQ **only if the source queue has a dead-letter exchange and valid route configured**, and the forwarding actually succeeds. Without a DLX, the message can be dropped from the source queue without landing anywhere else.

### 11.4 Do Quorum Queues Differ on Ready/Unacked?

Both classic queues and quorum queues expose **Ready/Unacked/Total** to consumers in the processing flow. Quorum queues add replication/consensus and a delivery-limit mechanism to control messages redelivered too many times in supported versions/configs.

Quorum does not make consumer ACK atomic with a database transaction, nor does it replace idempotency. When Unacked deliveries are repeatedly requeued and hit the delivery limit, messages can be dropped or dead-lettered per policy. Always check the actual queue type and broker policies when investigating unexpected drops in `Total`.

## 12. Diagnosing the System Using Ready/Unacked Pairs

| Ready | Unacked | Symptom | Possible causes and checks |
|---|---|---|---|
| High and rising | Near 0 | Backlog not being picked up | No consumers, consumers unable to receive, `basic.consume` not registered, queue disconnected, or receive rate too low. Check `consumers`, connections/channels, bindings, and deliver rate. |
| High and rising | High or at in-flight cap | Queue backing up, consumers saturated | Publish rate exceeds ACK rate, prefetch/concurrency saturated, slow DB/API. Measure processing duration and downstream throughput. |
| Near 0 | Persistently high | Most messages delivered yet not ACKed | Stuck handlers, missed ACKs, excessive prefetch, hung transactions, slow processing, or consumer timeout. Check channels, logs, and Unacked age. |
| Low | Low | Queue appears idle | Either no traffic **or** very fast consumption. Compare publish/deliver/ack rates before concluding. |
| Fluctuating wildly | Fluctuating | Messages repeatedly picked up/requeued | Tight NACK requeues, consumer crashes/restarts, ACK timeouts, or bursty load. Check redelivery rate and errors. |
| Ready drops yet Total stays flat | Unacked rises equally | Messages merely changed state | Broker delivered to manual-ACK consumers still in processing. |
| Ready unchanged, Unacked drops | Total drops | Consumers ACKed or discarded in-flight messages | Check ACK/NACK, DLQ, and application logs. |
| Ready drops, Unacked is 0 | Total drops | Auto-ack delivery or TTL/limit/purge | Verify acknowledgement mode, event rates, and queue policies before assuming success. |

### 12.1 Investigation Steps When Unacked Spikes Abnormally

1. **Verify the metrics:** right vhost, right queue, same timestamp; check queue type and active consumers.
2. **Check consumer count and prefetch:** does Unacked match the allowed in-flight delivery count?
3. **Inspect processing duration:** thread dumps, DB pool, downstream latency, CPU/memory, handler exceptions.
4. **Check ACK placement:** does the app ACK only after commit? Any early returns skipping ACK/NACK? Any double-ACKs or wrong channels?
5. **Check closed connections:** `406` channel errors, heartbeat timeouts, consumer ack timeouts, deploys/restarts causing redelivery.
6. **Check retry/DLX/TTL:** are messages stuck in requeue/poison loops or dead-lettering? Are retry/DLQ queues growing?
7. **Fix the root cause and re-measure:** adjust concurrency/prefetch/throughput safely; never enable `autoAck` to hide Unacked.

### 12.2 Operational Decisions Not to Rush Into

- **Do not purge a queue** just because Unacked is high: purge mainly deletes **Ready**, not directly resolving Unacked.
- **Do not delete a queue** to clear stuck deliveries if messages still matter.
- **Do not kill production connections** just to lower Unacked on a dashboard; that can trigger mass requeues and a duplicate-processing spike.
- **Do not raise prefetch infinitely** when consumers are slow: it piles more messages into Unacked, increasing memory and recovery time.
- **Do not turn on autoAck** to change metrics if business logic needs processing guarantees.
- **Do not requeue unrecoverable errors forever**; design a DLQ and controlled replay workflow.

## 13. Common Java/Spring Bugs When Handling ACK

| Implementation mistake | Symptom | Fix |
|---|---|---|
| Calling `basicAck` with a delivery tag from another channel | `PRECONDITION_FAILED`, channel closes | ACK on the exact channel that received the delivery, using that delivery's tag. |
| ACKing an already-ACKed tag | Channel exception, unacked messages redeliver after channel closes | Track processing state, prevent double-ACKs. |
| Unintentionally using `multiple=true` | Unprocessed messages get batch-ACKed | For simple callbacks, use `multiple=false`. |
| Forgetting ACK on a success path | Prolonged Unacked, may hit consumer timeout | Ensure all successful processing paths ACK. |
| ACKing before DB commit | Total drops even though business work may fail | Commit first, ACK second, and handle duplicates. |
| NACK `requeue=true` for permanent JSON errors | Unacked/Ready oscillate, redeliveries spike | Classify errors; configure dead-letter/quarantine. |
| Confusing Spring `AUTO` with Java Client `autoAck=true` | Misinterpreting Unacked state in listeners | Review `AcknowledgeMode` and explain exact semantics. |
| Too many consumers/prefetch | Huge Unacked, rising memory, unbalanced load | Tune concurrency, prefetch, and downstream capacity. |
| Using `basic.get` in a continuous polling loop | High request cost, poor throughput, hard to observe | Use `basic.consume`/`@RabbitListener` for continuous workloads. |
| Treating `redelivered=true` as guaranteed business duplicate | May skip uncommitted work | Deduplicate by event ID/transaction, not solely the flag. |
| Treating `redelivered=false` as never-processed message | Publisher can create duplicate publishes | Still enforce idempotency. |

## 14. Applied Exercises and Acceptance Criteria

### Exercise A — Manual ACK

1. Create a new lab queue and confirm no active consumers exist.
2. Publish three messages with distinct `eventId`s.
3. Run `hold-ack`, do not press Enter yet; record Ready, Unacked, and Total.
4. Press Enter and observe Unacked/Total drop.
5. Explain why Ready decreased **before** the business work was marked complete.

**PASS:** before ACK, `Ready=2, Unacked=1, Total=3`, and after ACK, `Ready=2, Unacked=0, Total=2` in an isolated environment.

### Exercise B — Consumer Dies While Unacked

1. Publish a fresh message if needed.
2. Run `hold-close` and observe one Unacked message.
3. Press Enter to close the channel without ACKing.
4. Observe the message return to Ready as the broker handles shutdown.
5. Send the same `eventId` into a test business handler and explain how deduplication prevents duplicate side effects.

**PASS:** recognize redelivery as normal behavior rather than mistaking it for a newly published message.

### Exercise C — Auto-Ack and Risk of Lost Work

1. Run `auto-get` with a synthetic message.
2. Observe Ready decreasing with no stable Unacked state.
3. Assume the app crashes after receiving the payload but before writing to the DB: determine whether the broker still knows to redeliver it.

**PASS:** able to explain why `autoAck` is unsuitable for business jobs that cannot be lost.

### Exercise D — Prefetch and Multiple Consumers

1. Create a push consumer with `basicQos(1)` and manual ACK.
2. Publish multiple messages, keeping the callback from ACKing one delivery.
3. Observe the consumer's Unacked typically does not exceed one delivery unless another scoping mechanism is active.
4. Increase prefetch to 5 in a test environment while keeping processing slow, and compare Unacked counts.
5. Evaluate impacts on throughput, memory, ordering, and recovery time when the connection drops.

**PASS:** clearly distinguish **in-flight limit** from **Ready message count**, and do not claim prefetch increases the number of published messages.

### Practice Log Template

```text
Run date:
Broker/version:
Vhost:
Queue: lab.ready-unacked.005.q
Queue type:
Consumer mode: basic.get / basic.consume / Spring listener
Acknowledgement mode:
Prefetch:
Publish count:
Before receiving: Ready=..., Unacked=..., Total=...
While processing: Ready=..., Unacked=..., Total=...
After ACK/NACK/close: Ready=..., Unacked=..., Total=...
Redelivery observed?: ...
Publisher confirm:
Consumer deliveryTag:
Error/retry/DLQ (if any):
UI/CLI/HTTP API evidence:
Conclusion PASS/FAIL:
```

## 15. Self-Check Questions

1. Has a message in Ready state already been delivered to a consumer?
2. Does Unacked mean the consumer has already committed the business transaction?
3. With Ready=4 and Unacked=3, what is Total in the same snapshot?
4. When a message moves from Ready to Unacked, how does Total change?
5. When a consumer successfully executes `basicAck`, which states decrease?
6. Does `basicNack(tag, false, true)` permanently remove the message from the queue?
7. If a consumer loses its connection before ACK, what can happen?
8. Does `autoAck=true` in the Java Client create a stable Unacked state?
9. Is Spring `AcknowledgeMode.AUTO` identical to Java Client `autoAck=true`?
10. Why is `basicQos(1)` more meaningful in a push consumer than in a single `basic.get`?
11. Can you obtain Unacked from `queueDeclarePassive().getMessageCount()`?
12. Can `consumers=0` and `Unacked=1` happen at the same time?
13. Does a RabbitMQ publisher confirm ACK mean a consumer has ACKed?
14. Why is the `redelivered` flag not a reliable deduplication key?
15. If Ready is low and Unacked stays persistently high, which investigation steps take priority?
16. Why does purge not directly clear a stuck Unacked delivery?
17. What consequences can setting prefetch too high cause when a consumer crashes?
18. Can a message leave a queue due to TTL/overflow without a consumer ACK?

**Suggested answers:** (1) Not yet. (2) Cannot conclude that; the broker has not received acknowledgement. (3) 7. (4) Usually unchanged. (5) Unacked and Total. (6) No; the message is requeued and may be redelivered immediately. (7) Broker requeues/redelivers unacked deliveries. (8) No. (9) No, Spring AUTO typically ACKs after the listener succeeds. (10) Prefetch controls in-flight push deliveries; it does not limit poll count. (11) No, that is the Ready count. (12) Yes, when using `basic.get` with manual ACK. (13) No. (14) Duplicate publishes from producers need not have `redelivered`; a durable `eventId` is required. (15) Check prefetch, ACK handling, transactions/downstream, channel timeouts, and logs. (16) Purge removes Ready messages, not directly reclaiming already-delivered ones. (17) Many Unacked messages must be requeued, increasing redeliveries and slowing recovery. (18) Yes.

## 16. References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — manual ACK, auto ACK, nack, redelivery, and publisher confirms.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch) — `basic.qos` and unacked delivery limits.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues) — queue states/lifecycle and consumers.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers) — subscriptions, consumer lifecycle, and acknowledgement timeouts.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — `basic.get`, `basic.consume`, and acknowledgements in Java.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring) — Ready/Unacked/Total, queue rates, and resource alarms.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — rejected/expired messages and DLQ routing.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — replication, delivery limits, and poison messages.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — listener containers, `AcknowledgeMode`, prefetch, and error handling.

> **Takeaway:** **Ready** is the number of messages **waiting to be delivered**, **Unacked** is the number of messages **delivered but not yet acknowledged by a consumer**, and **Total** is the total backlog at observation time. Transitioning Ready → Unacked **does not** mean business logic succeeded; ACK concludes the delivery. When an error occurs before ACK, the message may be redelivered, so consumers need idempotency, proper retry/DLQ policies, and monitoring across all three metrics.
