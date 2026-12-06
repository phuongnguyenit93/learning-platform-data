# basic.qos and Scope Across Consumers and Channels

## Learning Objectives

After completing this lesson, you can:

- Explain why `basic.qos` is a mechanism to **throttle unacknowledged deliveries** from RabbitMQ to consumers, rather than a limit on queue length or publisher rate.
- Distinguish **connection**, **channel**, and **consumer subscription**, especially when **multiple consumers share a single channel**.
- Understand the difference between `prefetch_count` scope in the **AMQP 0-9-1 specification** and how RabbitMQ applies it **independently per consumer** when `global=false`.
- Recognize the meaning of `global=true` on older brokers where permitted, as well as the **RabbitMQ 4.3 change: global/per-channel QoS is deprecated and disabled by default**.
- Correctly use RabbitMQ Java Client `channel.basicQos(...)` overloads and configure prefetch in **Spring AMQP Simple/Direct listener containers**.
- Predict unacked delivery counts, explain ACK/NACK, prefetch of 0, default prefetch, differences between `basic.consume` and `basic.get`, and practical quorum queue limits.
- Verify behavior using Java/Spring examples, CLI, failure scenarios, exercises, and a load-tuning checklist.

## 1. Why Does the Scope of `basic.qos` Matter?

Suppose an image-processing service consumes messages from RabbitMQ. Two queues exist:

```text
lab.qos.resize
lab.qos.watermark
```

The application opens **one connection**, **one channel**, and then registers **two consumers** on that channel. The developer calls:

```java
channel.basicQos(5);
```

The crucial question: **is that at most five unacked deliveries across both consumers combined, or five deliveries per consumer?**

In RabbitMQ, with the default `global=false`, **each new consumer typically receives an independent window of five outstanding deliveries**, so the channel can hold roughly **ten unacked deliveries** if both consumers receive full work.

```mermaid
flowchart LR
    Q1[("Queue resize")] -->|"max 5 unacked"| C1["Consumer resize"]
    Q2[("Queue watermark")] -->|"max 5 unacked"| C2["Consumer watermark"]
    subgraph CH["Channel A: basic.qos(5), global=false"]
      C1
      C2
    end
    C1 --> W1["Process resize"]
    C2 --> W2["Process watermark"]
```

This is a key departure from the common interpretation of the **AMQP 0-9-1 specification**, where a prefetch limit could be understood as **shared across the channel**.

**Keep this in mind from the start:** in modern RabbitMQ, **design around per-consumer prefetch**. Do not assume two consumers on the same channel share a single `prefetch_count` budget.

## 2. Distinguishing Connection, Channel, Consumer, and Delivery

### 2.1. Connection

A `Connection` is the AMQP connection to the broker. A Java application can reuse one connection across multiple channels; you should not open a new TCP connection per message.

### 2.2. Channel

A `Channel` is a logical AMQP channel inside a connection. It has its own lifecycle, state, and **delivery tag** space for acknowledgements. One channel can be used to register one or more consumers.

### 2.3. Consumer Subscription

`basic.consume` registers a consumer on a queue; the broker replies with subscription info/`consumerTag` and can then push messages to that consumer. Two `basicConsume` calls on the same channel are **still two subscriptions**, not a single consumer.

### 2.4. Delivery

Each time a message is pushed by the broker to a consumer is a **delivery**. Under manual ACK mode, a delivery can be:

- Delivered but **not yet ACKed** (outstanding/unacked).
- ACKed when business work completes.
- NACKed/rejected with an appropriate requeue or dead-letter decision.
- Redelivered after a consumer/channel disconnects while still unacked.

```mermaid
flowchart TD
    CN["Connection 1"] --> CHA["Channel A"]
    CN --> CHB["Channel B"]
    CHA --> CA["Consumer A1 on queue X"]
    CHA --> CB["Consumer A2 on queue Y"]
    CHB --> CC["Consumer B1 on queue X"]
    CA --> D1["Delivery tags scoped to Channel A"]
    CB --> D2["Delivery tags scoped to Channel A"]
    CC --> D3["Delivery tags scoped to Channel B"]
```

**Notable relationship:** consumers A1 and A2 share the **same delivery-tag space on Channel A**, yet RabbitMQ can apply **per-consumer prefetch** to each consumer. Consumer B1 on Channel B has a separate delivery tag space.

| Concept | Scope | Can there be multiple per connection? | Relation to prefetch/ACK |
|---|---|:---:|---|
| Connection | TCP/AMQP connection | N/A | Encloses channels, heartbeats |
| Channel | Logical AMQP channel | Yes | QoS is configured via `basic.qos`; delivery tags belong to the channel |
| Consumer | A `basic.consume` registration | Yes | With `global=false`, RabbitMQ grants prefetch per consumer |
| Delivery | A delivered message | Yes | Use tag on the correct channel to ACK/NACK |

## 3. The `basic.qos` Protocol Command and Its Parameters

In AMQP 0-9-1, a `basic.qos` command contains these fields:

```text
basic.qos
  prefetch-size  : long
  prefetch-count : short
  global         : bit
```

For RabbitMQ, **`prefetch-count` is the field used to limit unacked deliveries**. The `prefetch-size` field is part of the protocol structure, but it should not be relied upon as a byte-consumption control in place of application memory limits.

### 3.1. In RabbitMQ Java Client

```java
channel.basicQos(10);             // Count=10, global=false.
channel.basicQos(10, false);      // Equivalent: count=10, global=false.
channel.basicQos(0, 10, false);   // prefetchSize=0, count=10, global=false.
```

These overloads clarify **prefetch count** in common usage. `prefetchSize=0` in the example does not mean each message must be 0 bytes.

| Java API | Count | Global | RabbitMQ Interpretation |
|---|---:|:---:|---|
| `basicQos(1)` | 1 | false | Up to one unacked delivery per configured consumer |
| `basicQos(10)` | 10 | false | Up to ten unacked deliveries per consumer |
| `basicQos(10,false)` | 10 | false | Same as the single-argument overload |
| `basicQos(0)` | 0 | false | No count limit via this prefetch mechanism |
| `basicQos(10,true)` | 10 | true | **Legacy global/per-channel QoS**: disabled by default on RabbitMQ 4.3+ |

**Important:** `basicQos(0)` does not mean *"the broker stops delivering messages."* It means **unlimited prefetch count**; limits from queue type, broker, or system resources may still apply.

### 3.2. Should It Be Called Before `basic.consume`?

For predictable results, **call `basicQos(...)` before registering the consumer**:

```java
try (Channel channel = connection.createChannel()) {
    channel.basicQos(8);

    channel.basicConsume(
            "lab.qos.resize",
            false, // manual ACK
            deliverCallback,
            cancelCallback);

    // Keep channel/connection open for the service lifecycle.
}
```

In RabbitMQ, a per-consumer limit is normally **applied to each new consumer** registered after setting `basic.qos`. Do not assume calling `basicQos` at runtime will **immediately recall deliveries already pushed by the broker**.

### 3.3. Why Is Manual ACK Directly Relevant?

`prefetch_count` counts **unacknowledged** deliveries. With AMQP `autoAck=true` (no-ack), the broker does not wait for ACKs per delivery, so this mechanism **does not protect the consumer from unbounded pushing in the same way**.

**Distinguishing Spring:** `acknowledge-mode: auto` is **container-managed ACK after listener success per policy**; it differs from AMQP `autoAck=true`. In Spring, `acknowledge-mode: none` is AMQP-level no-ack.

### 3.4. `prefetch-size` and Payload Limits

The specification defines `prefetch-size`, yet common RabbitMQ guidance focuses on **prefetch count**. To protect memory with large bodies:

1. Set a finite `prefetch-count`.
2. Enforce message size limits on **publishers/consumers** per contract.
3. Limit concurrent processing tasks and bytes held in internal queues.
4. For very large payloads, consider sending an **object storage reference** instead of embedding many megabytes directly in a message.

Do not use `prefetch-size` as an "exact byte-level rate limit" without verifying broker/client support.

## 4. AMQP 0-9-1 vs. How RabbitMQ Applies `global=false`

According to [RabbitMQ Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch), RabbitMQ deliberately adjusted QoS scope compared to AMQP 0-9-1 to reduce coordination overhead between queues and channels, especially when queues reside on different nodes.

| Model | `basic.qos` with `global=false` when multiple consumers share a channel |
|---|---|
| Original AMQP 0-9-1 interpretation | One prefetch count **shared across the channel** |
| RabbitMQ | Prefetch count is **applied separately to each new consumer on the channel** |

### 4.1. One Consumer on One Channel

```java
channel.basicQos(4);
channel.basicConsume("lab.qos.resize", false, callback, cancelCallback);
```

If the queue has plenty of work and the consumer is running:

```text
Channel A
  Consumer Resize: up to ~4 unacked deliveries
```

This case is straightforward: one consumer receives 4 messages, ACKs one, and the broker can send another to keep the window full.

### 4.2. Two Consumers on One Channel, One Queue Each

```java
channel.basicQos(4); // global=false
channel.basicConsume("lab.qos.resize", false, resizeCallback, cancelCallback);
channel.basicConsume("lab.qos.watermark", false, watermarkCallback, cancelCallback);
```

In RabbitMQ:

```text
Channel A, prefetch=4
  Consumer Resize   : up to 4 unacked
  Consumer Watermark: up to 4 unacked

Total unacked on Channel A: can reach up to ~8.
```

**A per-consumer window does not mean per-consumer ACK.** Since both callbacks share Channel A, calling `channel.basicAck(tag,true)` can acknowledge **all outstanding deliveries with tag ≤ tag on that channel**, regardless of which consumer received them.

### 4.3. Two Consumers on the Same Queue

```java
channel.basicQos(4);
channel.basicConsume("lab.qos.resize", false, callback1, cancel1);
channel.basicConsume("lab.qos.resize", false, callback2, cancel2);
```

These are **two competing consumers on the same queue**. They split deliveries rather than each receiving a copy of every message. Each consumer can hold up to 4 unacked under per-consumer configuration, so the total can reach around 8.

If both Billing and Notification must **receive every event**, you need separate queues/bindings per consumer group, not just two `basicConsume` calls on the same queue.

### 4.4. Two Independent Channels on the Same Connection

```java
try (Channel channelA = connection.createChannel();
     Channel channelB = connection.createChannel()) {
    channelA.basicQos(4);
    channelB.basicQos(2);
    channelA.basicConsume("lab.qos.resize", false, callbackA, cancelA);
    channelB.basicConsume("lab.qos.watermark", false, callbackB, cancelB);
}
```

In this setup:

- Channel A has one consumer, up to ~4 outstanding.
- Channel B has one consumer, up to ~2 outstanding.
- Total can reach ~6; **there is no default connection-wide prefetch count**.
- Delivery tags of A and B belong to **two independent spaces**; tag `1` on A and tag `1` on B **do not refer to the same delivery**.

**ACK on the right channel:** receive on A, ACK on A. Sending the ACK on B may cause `PRECONDITION_FAILED - unknown delivery tag` or worse, ACK the wrong delivery on B if that tag happens to be valid on B.

## 5. `global=true`: Legacy Per-Channel QoS and Changes in RabbitMQ 4.3

Some legacy code contains:

```java
channel.basicQos(15, true);
```

In RabbitMQ versions **that still support and have enabled this mechanism**, `global=true` sets a **total unacked limit for the channel** instead of granting separate budgets per consumer.

### 5.1. Semantics on Legacy/Configured Brokers

RabbitMQ documentation example:

```java
channel.basicQos(10, false); // Max 10 per consumer.
channel.basicQos(15, true);  // Max 15 for the whole channel.

channel.basicConsume("lab.qos.resize", false, callbackA, cancelA);
channel.basicConsume("lab.qos.watermark", false, callbackB, cancelB);
```

When both limits exist, RabbitMQ enforces **two independent conditions**:

```text
Consumer Resize    : unacked ≤ 10
Consumer Watermark : unacked ≤ 10
Channel A total    : unacked ≤ 15

Example:
  Resize holds 10 + Watermark holds 5  → valid.
  Resize holds 10 + Watermark holds 10 → exceeds channel limit.
```

The broker only sends more when **all applicable conditions still have credit**. A broader channel scope requires coordination between the channel and multiple queues, which can slow throughput.

### 5.2. Do Not Use `global=true` as a Default Today

**Since RabbitMQ 4.3, global/per-channel QoS is deprecated and disabled by default.** The example above is **only meaningful as a legacy illustration** when the broker is explicitly permitted to use the feature.

For new applications:

```java
// RECOMMENDED: per-consumer QoS
channel.basicQos(10, false);
```

Avoid:

```java
// NOT recommended for default RabbitMQ 4.3+.
channel.basicQos(10, true);
```

When upgrading from an older broker using `global=true`, audit Java Client/Spring factories configuring global QoS, switch to **per-consumer prefetch**, and re-measure consumer counts, peak unacked, throughput, and resource usage.

Do not assume legacy broker behavior continues identically after an upgrade. Check your version and [RabbitMQ Deprecated Features](https://www.rabbitmq.com/docs/deprecated-features) to plan your migration.

### 5.3. Why There Is No Simple Formula to Convert 15 Global to 15 Per-Consumer

If an old channel had two consumers and global prefetch 15, total outstanding deliveries were **capped near 15**. Switching to `basicQos(15,false)` per consumer could allow **up to ~30 total**:

| Design | Limit per consumer | Total channel limit | Possible total unacked ceiling |
|---|---:|---:|---:|
| Legacy `basicQos(15,true)` | Not set separately | 15 | 15 |
| New `basicQos(15,false)` + 2 consumers | 15 | No separate global limit | 30 |
| New `basicQos(7,false)` + 2 consumers | 7 | No separate global limit | 14 |

Setting prefetch to 7 is only a **rough total-cap approximation** and may throttle a fast consumer while the other sits idle. Choose per-consumer counts **based on actual processing capacity**, rather than just dividing the old limit and assuming equivalence.

## 6. When Is a QoS Value Applied, and When Is It Not?

### 6.1. Setting Before or After Consumer Registration

With `global=false`, RabbitMQ documentation states prefetch is **applied per new consumer** on the channel. The cleanest, most operational approach:

```java
Channel channel = connection.createChannel();
channel.basicQos(8);
String consumerTag = channel.basicConsume(
        "lab.qos.resize", false, onDelivery, onCancel);
```

When an application changes the value while a consumer already holds unacked deliveries:

- Deliveries already sent by the broker **do not vanish** just because prefetch was lowered.
- ACK/NACK and delivery are asynchronous, so **races** can occur: observed unacked may temporarily exceed the new value.
- Do not rely on calling `basicQos` once to immediately update all running consumers without knowing exact client/container semantics.
- For major configuration changes, perform a **controlled rollout**, cancel/re-create subscriptions or restart listener containers as appropriate, then measure consumer count and unacked.

**Example:** a consumer holds 15 unacked deliveries; you lower the target to 5. Changing the configuration does not mean the broker immediately recalls 10 in-flight messages. The application must process/ACK the received deliveries, or let channel/connection lifecycle handle requeuing on close per policy.

### 6.2. RabbitMQ Default Prefetch

RabbitMQ can apply a **default consumer prefetch** if the client does not specify one. This is a **broker configuration**, not a universal constant across all systems.

Example `advanced.config` from RabbitMQ docs:

```erlang
[
  {rabbit, [
    {default_consumer_prefetch, {false, 250}}
  ]}
].
```

In this example:

- `false` selects per-consumer scope.
- `250` is an example **default limit** when a consumer provides no prefetch of its own.
- You cannot conclude from this example that **every RabbitMQ broker defaults to 250**.
- Do not modify broker configuration in the hands-on lab; this explains behavior when clients omit QoS.

**Troubleshooting order when numbers differ from expectations:** check whether Java Client/Spring container called `basicQos`, whether the broker configures a default prefetch, whether quorum queue caps apply, and how many consumers actually exist.

### 6.3. Spring AMQP Defaults Are Another Source

According to Spring AMQP documentation, **modern listener containers have a default prefetch count of 250 since Spring AMQP 2.0**, unless overridden via properties/factory. This is a **framework default**, distinct from the **broker default configuration example** above.

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        prefetch: 16
```

Configuring `prefetch: 16` ensures the application **makes an explicit decision** instead of relying on defaults. In practice, check the listener container type and factory used by `@RabbitListener`: `SimpleMessageListenerContainer` and `DirectMessageListenerContainer` do not share all concurrency properties.

### 6.4. `basic.get` Is Not Governed by Prefetch Like `basic.consume`

`basic.get` is a polling/pull API fetching one message per call. RabbitMQ confirms that **QoS prefetch has no effect on messages fetched via `basic.get`**, even under manual acknowledgement.

```java
channel.basicQos(2);

GetResponse first = channel.basicGet("lab.qos.resize", false);
GetResponse second = channel.basicGet("lab.qos.resize", false);

// Do not assume basic.qos protects a continuous basic.get
// polling loop from accumulating many unacked deliveries.
```

This is one reason to use **`basic.consume`** for long-lived processing flows instead of rapid polling relying on prefetch to cap outstanding deliveries.

### 6.5. AMQP 0-9-1 Differs from RabbitMQ Stream Protocol

This lesson covers `basic.qos` in **AMQP 0-9-1**. RabbitMQ Streams and Super Streams using **RabbitMQ Stream Protocol** have their own concepts of offsets, credit/consumer flow, retention, and replay.

Do not treat `channel.basicQos(10)` as a universal configuration for stream clients, and do not extrapolate from `basic.get` to stream offsets. If your system uses AMQP 1.0 or Stream Protocol, consult the documentation for **that protocol/client**.

## 7. Relationship Between Prefetch, ACK, and Delivery Tags

Each consumer can have a limit on **unacked deliveries**, yet AMQP ACK commands are sent **on the channel that received the delivery**.

### 7.1. ACK the Right Tag on the Right Channel

```java
DeliverCallback onDelivery = (consumerTag, delivery) -> {
    long deliveryTag = delivery.getEnvelope().getDeliveryTag();

    // Confirm processing only after work is truly complete.
    processAndCommit(delivery);
    channel.basicAck(deliveryTag, false);
};
```

`processAndCommit` is an illustrative business function. In production, handle exceptions appropriately, roll back transactions on error, and have a retry/DLQ plan. Never swallow errors and ACK every delivery.

### 7.2. Why Can `multiple=true` Break Boundaries Between Consumers?

Suppose two consumers share Channel A:

```text
Channel A
  Resize consumer   : receives tag=21, takes 3 seconds to process
  Watermark consumer: receives tag=22, finishes in 100 ms

Watermark calls: basicAck(22, true)
```

If tag 21 is still outstanding on Channel A, the broker will ACK **both tag 21 and 22**, even though Resize has not committed. `multiple=true` only knows **channel and delivery tag**; it does not know which consumer or transaction finished.

**Normally safe pattern:**

```java
channel.basicAck(deliveryTag, false);
```

ACK each delivery when it finishes. If you want cumulative ACKs for optimization, you need a coordinator tracking a **contiguous prefix of completed deliveries** on the channel. Never send multiple ACKs from workers completing out of order.

### 7.3. Prefetch Does Not Identify Message IDs

| Value | Scope | Used For |
|---|---|---|
| Prefetch count | Consumer under RabbitMQ `global=false` | Allowed outstanding deliveries |
| Consumer tag | Consumer subscription | `basic.cancel`, consumer tracing |
| Delivery tag | Channel | `basicAck`, `basicNack` |
| Event ID / message ID | Application contract | Deduplication, correlation |
| Publish confirm sequence number | Publisher channel | Correlating publisher confirms |

Do not store `deliveryTag` in the database for deduplication: when a message redelivers on a new channel, the tag can change; independent channels can both issue tag 1. Use a **`eventId` or stable business key**.

### 7.4. How Does the Window Shift?

A consumer sets prefetch=3:

```text
T0: RabbitMQ delivers tags 5, 6, 7
    outstanding {5,6,7} → remaining credit = 0

T1: 6 completes, basicAck(6,false)
    outstanding {5,7} → credit can increase to 1

T2: RabbitMQ delivers tag 8
    outstanding {5,7,8} → credit = 0

T3: 5 is rejected without requeue
    outstanding {7,8} → slot freed

T4: RabbitMQ delivers tag 9 if queue still has ready messages
    outstanding {7,8,9}
```

Tags 5, 6, 7 **do not mean** permanent message IDs; they are only channel delivery tags at an illustrative point in time.

### 7.5. Prefetch and Consumer ACK Timeout

RabbitMQ provides a **delivery acknowledgement timeout** in supported versions/configurations. If a delivery remains unacked past the configured duration, the broker may close the channel; unacked deliveries can be redelivered.

High prefetch increases how many messages are affected if a consumer hangs; however, **small prefetch does not replace timeouts, retries, and idempotency**.

## 8. From Per-Consumer Window to Total System In-Flight

If `C` active consumer subscriptions each have prefetch count `P > 0` under per-consumer semantics, the theoretical limit on outstanding deliveries for the group is:

\[
U_{\mathrm{max}} \lesssim C \times P
\]

When consumers have different prefetches, sum individual limits:

\[
U_{\mathrm{max}} \lesssim \sum_{i=1}^{C} P_i
\]

These formulas assume **manual ACK throughout**, no extra broker cap, sufficient work for consumers, and ignore dynamic QoS change races.

| Design | Active Consumers | Prefetch | Approx. Max Outstanding |
|---|---:|---:|---:|
| One Resize consumer | 1 | 4 | 4 |
| Two consumers on Channel A | 2 | 4 each | 8 |
| Three consumers across two channels | 3 | 10 each | 30 |
| Four Spring listener consumers | 4 | 16 each | 64 |
| Two consumers with different limits | 2 | 5 and 20 | 25 |

**Do not confuse total unacked with active business threads.** If one consumer executes callbacks sequentially yet receives 20 messages, 19 messages may simply be waiting in buffers/client/container rather than executing.

### 8.1. `Prefetch=0` Does Not Mean Truly Infinite Memory

In AMQP 0-9-1, `prefetch_count=0` means **no count limit via this configuration**. However, RabbitMQ may enforce queue-type or resource limits.

For instance, RabbitMQ documentation states **quorum queues cap consumer prefetch at 2,000** to prevent excessive Raft log growth. Therefore:

```java
channel.basicQos(0); // 0 = no application-imposed count limit.
```

does not prove a **quorum queue will hand 100,000 unacked deliveries to one consumer**; a queue cap may still apply.

**Do not treat 2,000 as a "recommended value"**: it is a safety cap, not a performance target. For normal workloads, set a much smaller finite prefetch and measure latency/throughput.

### 8.2. Estimating from Processing Capacity

Suppose four workers process 80 jobs/second combined, with average delivery→ACK time of 0.25 seconds. By Little's Law, the average required in-flight deliveries is roughly:

\[
L \approx \lambda W = 80 \times 0.25 = 20
\]

The number 20 does not mean you must set prefetch=20 for **each** consumer. With four consumers, that is around five in-flight deliveries **per consumer if evenly balanced**, while still needing to measure latency variance, buffering, and per-worker parallelism.

### 8.3. Raising Prefetch Does Not Automatically Increase Concurrency

If a Java callback runs **sequentially** at 200 ms/job:

```text
1 sequential worker: ~5 jobs/second
prefetch=1 : may suffice if network latency is small
prefetch=10: may reduce communication gaps,
             but still only one worker actually executes.
```

Throughput also depends on DB pools, API rate limits, CPU, network, and payload size. **One consumer with prefetch=100 is not equivalent to 100 independent consumers.**

### 8.4. Fairness Among Competing Consumers

A slow consumer with prefetch=100 can hold many unacked deliveries. Another fast consumer **cannot take over** deliveries still in-flight on the slow consumer.

Lowering prefetch helps curb hoarding when jobs are uneven; raising prefetch moderately can improve throughput under high I/O or network latency. No single value fits every workload.

### 8.5. Difference with Global Prefetch on Legacy Brokers

If a legacy broker enforces global limit `G=15` alongside per-consumer `P=10` for two consumers, total max outstanding is bounded by:

\[
U_{\mathrm{max}}\le \min(2P,G)=\min(20,15)=15
\]

**This applies only when the broker still supports global QoS and the legacy feature is enabled**. On default RabbitMQ 4.3+, do not write system formulas relying on an inactive global limit.

## 9. Java Client Lab — Two Consumers on **One Channel**

This is the core exercise: not just setting `basicQos(2)`, but verifying **how it applies to two consumers**.

### 9.1. Environment Prerequisites

- Java 17+ and RabbitMQ Java Client dependency `com.rabbitmq:amqp-client`.
- RabbitMQ AMQP 0-9-1 at `localhost:5672`, vhost `rabbitmq_lab`.
- User `lab_student` granted required permissions for resource prefix `lab.qos.`.
- Password read from environment variable `RABBITMQ_PASSWORD`; never hardcode.
- Named direct exchange `lab.qos.commands`, two durable queues:
  - `lab.qos.resize` bound with key `image.resize`.
  - `lab.qos.watermark` bound with key `image.watermark`.

**Do not run against production queues**, and do not delete/purge queues holding important data. If the program ran previously, leftover messages may cause metrics to differ from examples.

### 9.2. Publisher Sending 12 Messages per Queue

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;

public class QosLabPublisher {
    private static final String EXCHANGE = "lab.qos.commands";

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);
        factory.setRequestedHeartbeat(20);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                    "lab.qos.resize", true, false, false, null);
            channel.queueDeclare(
                    "lab.qos.watermark", true, false, false, null);
            channel.queueBind(
                    "lab.qos.resize", EXCHANGE, "image.resize");
            channel.queueBind(
                    "lab.qos.watermark", EXCHANGE, "image.watermark");

            AtomicInteger returned = new AtomicInteger();
            channel.addReturnListener(
                    (code, text, exchange, key, props, body) -> {
                        returned.incrementAndGet();
                        System.err.println(
                                "Returned " + key + " reason=" + text);
                    });
            channel.confirmSelect();

            for (int i = 1; i <= 12; i++) {
                send(channel, "image.resize", "resize-" + i);
                send(channel, "image.watermark", "watermark-" + i);
            }
            channel.waitForConfirmsOrDie(10_000);

            if (returned.get() > 0) {
                throw new IllegalStateException(
                        "Unroutable messages: " + returned.get());
            }
            System.out.println("Broker confirmed 24 lab publishes");
        }
    }

    private static void send(
            Channel channel, String routingKey, String eventId)
            throws Exception {
        String json = """
                {"eventId":"%s","schemaVersion":1}
                """.formatted(eventId);
        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("application/json")
                        .contentEncoding("utf-8")
                        .deliveryMode(2)
                        .build();

        channel.basicPublish(
                EXCHANGE, routingKey, true, props,
                json.getBytes(StandardCharsets.UTF_8));
    }
}
```

The publisher verifies with the broker via **publisher confirms**, which differs from consumer ACK in the next section. A confirm ACK does **not** mean a consumer finished processing; because the publisher sets `mandatory=true`, the example also counts returned messages.

### 9.3. Consumer Registering **Twice** on One Channel

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class TwoConsumersOneChannelLab {
    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);
        factory.setRequestedHeartbeat(20);

        CountDownLatch done = new CountDownLatch(24);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // Per-consumer QoS, global=false by default.
            channel.basicQos(2);

            DeliverCallback resizeCallback =
                    (consumerTag, delivery) -> {
                        processAndAck(
                                "RESIZE", channel, delivery, done);
                    };

            DeliverCallback watermarkCallback =
                    (consumerTag, delivery) -> {
                        processAndAck(
                                "WATERMARK", channel, delivery, done);
                    };

            String resizeTag = channel.basicConsume(
                    "lab.qos.resize", false,
                    resizeCallback,
                    tag -> System.err.println(
                            "Resize consumer cancelled: " + tag));

            String watermarkTag = channel.basicConsume(
                    "lab.qos.watermark", false,
                    watermarkCallback,
                    tag -> System.err.println(
                            "Watermark consumer cancelled: " + tag));

            System.out.println(
                    "One channel, two consumers, prefetch=2 each");
            System.out.println(
                    "Consumer tags: " + resizeTag + ", " + watermarkTag);

            // Lab: each callback simulates 1.5s processing.
            // Program is not a perpetually running worker.
            boolean finished = done.await(90, TimeUnit.SECONDS);
            System.out.println("Finished all 24 tasks: " + finished);

            if (channel.isOpen()) {
                channel.basicCancel(resizeTag);
                channel.basicCancel(watermarkTag);
            }
        }
    }

    private static void processAndAck(
            String name,
            Channel channel,
            com.rabbitmq.client.Delivery delivery,
            CountDownLatch done) throws java.io.IOException {

        long tag = delivery.getEnvelope().getDeliveryTag();
        System.out.printf(
                "START %-10s tag=%d redeliver=%s%n",
                name, tag, delivery.getEnvelope().isRedeliver());

        try {
            Thread.sleep(1_500);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            // Do not ACK unfinished work.
            // Let lifecycle handling cover channel close.
            return;
        }

        // Both callbacks share the channel, yet each only
        // ACKs the current delivery. Do not use multiple=true.
        channel.basicAck(tag, false);
        done.countDown();
        System.out.printf("ACK   %-10s tag=%d%n", name, tag);
    }
}
```

**Key points to note:**

1. `channel.basicQos(2)` is called **once**, before both `basicConsume` calls.
2. The two consumer tags are two subscriptions, yet they **share a Channel**.
3. Each consumer can receive **up to two outstanding deliveries** from the broker, so total unacked on the channel can reach **around four**, not two.
4. Delivery tags of both consumers **belong to the same channel tag sequence**. For instance, Resize gets tag=1, Watermark gets tag=2, Resize gets tag=3…; exact ordering depends on the broker.
5. Both callbacks call `channel.basicAck(tag,false)`; `multiple=true` would be dangerous if one callback completed before another.
6. The code intentionally simulates work with `Thread.sleep` for observability; **it performs no real resize/watermark** and lacks an idempotent business transaction.

**Avoid a false inference:** Java Client has callback dispatch mechanics, and two callbacks on the same channel may run sequentially. The broker can still push multiple deliveries to the client in the **unacked** state; that **does not mean the Java tasks actually execute in parallel**. For parallelism, use multiple consumers/channels or a worker pool strategy with proper ACK coordination.

### 9.4. Observing with RabbitMQ CLI

While callbacks are sleeping, open another terminal (assuming the broker runs in container `rabbitmq-lab`):

```powershell
docker exec rabbitmq-lab rabbitmqctl list_consumers -p rabbitmq_lab
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_channels connection number consumer_count messages_unacknowledged prefetch_count
```

With two clean queues holding 12 messages each:

```text
                     Initial READY   Approx. max UNACKED
lab.qos.resize              12              2
lab.qos.watermark           12              2

Total unacked once broker fills windows: can reach up to 4.
```

**This is a prediction**, not an actual measurement from your broker. Callbacks ACK continuously, so a snapshot may show 1–4 unacked, or 0 once finished. If another application also reads the queues, numbers will differ further.

### 9.5. Experimenting with Changing Prefetch

Change **one line** before registering:

```java
channel.basicQos(1); // Each consumer has at most 1 unacked.
```

Then compare with:

```java
channel.basicQos(4); // Each consumer has at most 4 unacked.
```

Do not conclude throughput quadruples when changing from 1 to 4, because `Thread.sleep` callbacks may still be dispatched sequentially on the same channel. Compare **unacked count, ready backlog, total processing time, and latency**, not just messages received in one second.

### 9.6. Two-Channel Experiment

To observe ACK/channel boundaries:

```java
try (Channel resizeCh = connection.createChannel();
     Channel watermarkCh = connection.createChannel()) {

    resizeCh.basicQos(2);
    watermarkCh.basicQos(2);

    resizeCh.basicConsume(
            "lab.qos.resize", false,
            (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                // Process job...
                resizeCh.basicAck(tag, false);
            },
            consumerTag -> {});

    watermarkCh.basicConsume(
            "lab.qos.watermark", false,
            (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                // Process job...
                watermarkCh.basicAck(tag, false);
            },
            consumerTag -> {});

    // Keep connection/channels open during consumer lifecycle.
}
```

This is an **excerpt** reusing `connection` from the lab program, not a standalone main class. Across two channels, tag=1 can exist in both places, but **you must never ACK a Resize tag using watermarkCh**.

## 10. Comparing Java Client and Spring AMQP

Spring AMQP abstracts channel/consumer registration: `@RabbitListener` uses a listener container to create consumers and manage connections/channels. Therefore Spring users must understand **two layers**:

1. **Container concurrency** determines the number of consumer subscriptions.
2. **Prefetch count** determines max unacked per consumer under RabbitMQ `global=false`.

### 10.1. Spring Boot `application.yml` Example

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 8
        concurrency: 2
        max-concurrency: 4
```

**Meaning when using SimpleMessageListenerContainer:**

- Each consumer has an unacked window of ~8.
- Two running consumers can hold up to ~16 outstanding deliveries.
- Four running consumers can hold up to ~32 outstanding.
- `max-concurrency: 4` does not prove four consumers are always active; the container can scale up/down under load conditions.
- Container config uses `global=false` by default; if creating a custom factory, set `factory.setGlobalQos(false)` as shown below. Avoid enabling `global=true` on default RabbitMQ 4.3+.

### 10.2. Explicit Container Factory

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class PerConsumerQosConfig {
    @Bean
    SimpleRabbitListenerContainerFactory perConsumerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(8);
        factory.setGlobalQos(false);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        return factory;
    }
}
```

If using `@RabbitListener(containerFactory="perConsumerFactory")`, **this factory governs the listener's configuration**; do not assume editing `application.yml` for the default container automatically overrides custom factory beans.

### 10.3. Simple and Direct Listener Containers

| Spring AMQP Container | Typical Concurrency Config | Prefetch and ACK |
|---|---|---|
| `SimpleMessageListenerContainer` | `concurrentConsumers`/`maxConcurrentConsumers`; Boot `listener.simple.*` | `setPrefetchCount`, acknowledge mode |
| `DirectMessageListenerContainer` | `consumersPerQueue`; Boot `listener.direct.*` | Similar prefetch goal, but different concurrency semantics |

**Do not copy simple's `max-concurrency` property to a direct container and expect equivalent behavior.** Know which container factory is running and inspect actual subscriptions in the Management UI.

### 10.4. A Note on Batching and Prefetch in Spring

Spring AMQP offers `batchSize` and `messagesPerAck` options in certain listener containers. Per Spring documentation, `prefetchCount` may be increased automatically so it is no smaller than `batchSize` or `messagesPerAck`.

Thus, if you configure:

```text
prefetch = 5
batchSize = 20
```

then **do not firmly conclude the consumer holds at most 5 outstanding** if the container adjusts prefetch to satisfy the batch size. When batching is enabled, check the **effective prefetch value of the listener container**, not just one individual property.

### 10.5. Spring `AUTO` / `MANUAL` / `NONE`

| Spring Mode | Who ACKs? | Does prefetch establish a manual-like outstanding window? |
|---|---|---|
| `AUTO` | Spring container ACKs after method succeeds per policy | Usually yes |
| `MANUAL` | Listener/application explicitly calls ACK/NACK | Yes; must handle all branches correctly |
| `NONE` | AMQP no-ack, does not wait for listener processing | Not in the same way |

**Spring AUTO is not synonymous with AMQP autoAck=true.** If a listener uses `MANUAL` and ACKs itself, it must use the `Channel` and delivery tag supplied for that delivery.

### 10.6. Two `@RabbitListener`s Sharing One Factory

When writing:

```java
@RabbitListener(
    queues = "lab.qos.spring.resize",
    containerFactory = "perConsumerFactory")
public void resize(Message message, Channel channel) throws Exception {
    // ...
}

@RabbitListener(
    queues = "lab.qos.spring.watermark",
    containerFactory = "perConsumerFactory")
public void watermark(Message message, Channel channel) throws Exception {
    // ...
}
```

then **each listener endpoint** receives concurrency settings from the factory. For instance, `concurrentConsumers=2` can create **two consumers for the Resize queue and two consumers for the Watermark queue** (four subscriptions total). With `prefetch=8` per consumer, the two-queue group can hold up to ~**32 unacked**, not 16.

**Your formula must use the actual consumer count across all endpoints.** Do not assume `setConcurrentConsumers(2)` means only two consumers for the entire application, because a factory bean can be referenced by multiple listeners.

## 11. Spring AMQP — Idempotent Processing and Properly Scoped ACK Example

This example models a Spring Boot application with dependencies:

- `spring-boot-starter-amqp` for RabbitMQ, `spring-jdbc` for the database.
- PostgreSQL JDBC driver and appropriate datasource/transaction manager.
- Jackson for decoding JSON events.

To avoid declaration conflicts with the Java lab queues from Section 9, the Spring example uses **separate queue names**: `lab.qos.spring.resize` and `lab.qos.spring.watermark`.

### 11.1. Spring Lab Topology

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SpringQosTopology {
    @Bean
    Declarables qosDeclarations() {
        DirectExchange main = new DirectExchange(
                "lab.qos.spring.commands", true, false);
        DirectExchange dlx = new DirectExchange(
                "lab.qos.spring.dlx", true, false);

        Queue resize = QueueBuilder.durable("lab.qos.spring.resize")
                .deadLetterExchange("lab.qos.spring.dlx")
                .deadLetterRoutingKey("invalid")
                .build();
        Queue watermark = QueueBuilder.durable(
                "lab.qos.spring.watermark")
                .deadLetterExchange("lab.qos.spring.dlx")
                .deadLetterRoutingKey("invalid")
                .build();
        Queue parking = QueueBuilder.durable(
                "lab.qos.spring.parking").build();

        return new Declarables(
                main, dlx, resize, watermark, parking,
                BindingBuilder.bind(resize)
                        .to(main).with("image.resize"),
                BindingBuilder.bind(watermark)
                        .to(main).with("image.watermark"),
                BindingBuilder.bind(parking)
                        .to(dlx).with("invalid")
        );
    }
}
```

If a message receives `basicReject(tag,false)`, the queues in this example can route it to the parking queue via DLX. **In production**, DLX policies are typically more flexible than hardcoded optional arguments, though routing, permissions, and durability must still be ensured. If a resource with the same name already exists with different arguments, RabbitMQ may return `PRECONDITION_FAILED`.

### 11.2. Database Schema for Idempotency

```sql
CREATE TABLE processed_image_jobs (
    consumer_group VARCHAR(80) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    task_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id),
    UNIQUE (consumer_group, task_id)
);
```

This table represents a **simulated business side effect** without actually transforming images. When work involves files/object storage or external APIs, those systems do not automatically join a PostgreSQL transaction; you need idempotency keys or a transactional outbox.

### 11.3. Service Executing Inside a Transaction

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record ImageJob(String eventId, String taskId, int schemaVersion) {}

@Service
class ImageJobService {
    private final JdbcTemplate jdbc;

    ImageJobService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void process(String consumerGroup, ImageJob job) {
        jdbc.update(
                """
                INSERT INTO processed_image_jobs
                    (consumer_group, event_id, task_id)
                VALUES (?, ?, ?)
                ON CONFLICT (consumer_group, event_id) DO NOTHING
                """,
                consumerGroup, job.eventId(), job.taskId());

        // In production: save business result and processed marker
        // in the same DB transaction. If writing work fails,
        // the transaction must roll back the processed marker too.
    }
}
```

**Note:** in PostgreSQL, `ON CONFLICT (consumer_group,event_id) DO NOTHING` only skips an existing event, while `UNIQUE(consumer_group,task_id)` raises an error if a different event tries to reprocess the same task ID. This is intentional to surface business conflicts rather than silently accepting contradictory requests.

### 11.4. Two Listeners, Each with a Per-Consumer Window

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Component;

@Component
class ImageQosListeners {
    private final ObjectMapper mapper;
    private final ImageJobService service;

    ImageQosListeners(ObjectMapper mapper, ImageJobService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(
            queues = "lab.qos.spring.resize",
            containerFactory = "perConsumerFactory")
    public void resize(Message message, Channel channel) throws Exception {
        receive("resize", message, channel);
    }

    @RabbitListener(
            queues = "lab.qos.spring.watermark",
            containerFactory = "perConsumerFactory")
    public void watermark(Message message, Channel channel) throws Exception {
        receive("watermark", message, channel);
    }

    private void receive(String group, Message message, Channel channel)
            throws Exception {
        long tag = message.getMessageProperties().getDeliveryTag();
        ImageJob job;

        try {
            job = parseAndValidate(message);
        } catch (JsonProcessingException | IllegalArgumentException ex) {
            // Permanent payload error, no hot requeue.
            // Spring lab has a parking queue via DLX.
            channel.basicReject(tag, false);
            return;
        }

        try {
            service.process(group, job);
        } catch (DataAccessException ex) {
            // Lab: park for investigation, avoiding immediate requeue loop.
            // Production needs transient/permanent DB failure classification,
            // delayed retry, and attempt caps.
            channel.basicReject(tag, false);
            return;
        }

        // Service completed transaction or detected duplicate.
        // ACK only this delivery on the receiving channel; no multiple ACK.
        channel.basicAck(tag, false);
    }

    private ImageJob parseAndValidate(Message message)
            throws JsonProcessingException {
        var props = message.getMessageProperties();
        if (!"application/json".equals(props.getContentType())) {
            throw new IllegalArgumentException("Unsupported contentType");
        }
        byte[] body = message.getBody();
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new IllegalArgumentException("Invalid body size");
        }

        JsonNode json = mapper.readTree(body);
        if (json == null || !json.isObject()
                || !json.path("eventId").isTextual()
                || json.path("eventId").asText().isBlank()
                || !json.path("taskId").isTextual()
                || json.path("taskId").asText().isBlank()
                || !json.path("schemaVersion").isIntegralNumber()
                || !json.path("schemaVersion").canConvertToInt()
                || json.path("schemaVersion").intValue() != 1) {
            throw new IllegalArgumentException("Invalid job schema");
        }

        return new ImageJob(
                json.path("eventId").asText(),
                json.path("taskId").asText(),
                json.path("schemaVersion").intValue());
    }
}
```

**Code walkthrough:**

1. The two `@RabbitListener` methods create independent consumer groups per queue; sharing a factory does not make them share **one** window.
2. Each listener method receives that delivery's `Channel` and corresponding `deliveryTag`.
3. Validation or DB errors in the demo reject without requeuing and attempt to route to the declared parking/DLQ. Production needs **bounded retry/backoff**, transient error classification, and verified DLX routing.
4. `ImageJobService.process` executes inside a separate `@Service` bean with `@Transactional`; if the transaction fails, the method does not ACK prematurely.
5. Once the transaction succeeds, the listener calls `basicAck(tag,false)`; if the ACK is lost after commit, the message can redeliver, so the unique key table prevents duplicates.
6. **Do not wrap `basicAck` in a broad catch block that calls `basicReject`**, because the ACK may already have been received by the broker or the channel may have closed.

### 11.5. Verifying Actual Spring Consumer Counts

With two endpoints each having `concurrentConsumers=2`:

```text
Queue lab.qos.spring.resize
    consumers ≈ 2
    unacked cap ≈ 2 × 8 = 16

Queue lab.qos.spring.watermark
    consumers ≈ 2
    unacked cap ≈ 2 × 8 = 16

Total across both queues: ≈ 32 outstanding when busy.
```

If the container scales up to four consumers per endpoint:

```text
Queue Resize    : 4 × 8 = 32
Queue Watermark : 4 × 8 = 32
Approximate combined max: 64 outstanding
```

These values are **not guaranteed at every snapshot**: with continuous ACKs, outstanding stays below the ceiling. Likewise, do not take one channel's total `messages_unacknowledged` and deduce individual listener endpoint prefetches from it.

## 12. Debugging with Metrics Instead of Guessing QoS Scope

When consumers slow down or the broker stops pushing messages, determine whether the cause is **prefetch**, **business processing**, or **another flow-control layer**.

### 12.1. Metrics to Observe

| Metric | Scope | When Is It Useful? |
|---|---|---|
| `messages_ready` | Queue | Messages waiting to be delivered |
| `messages_unacknowledged` | Queue | Delivered messages awaiting ACK |
| `consumers` | Queue | Number of consumer subscriptions on the queue |
| Consumer prefetch count | Consumer subscription | Confirms effective limit, not just expected config |
| Channel `messages_unacknowledged` | Channel | Total status of deliveries on a channel |
| Deliver/ack rates | Queue/consumer (depends on instrumentation) | Measures real throughput, identifies stalled callbacks |
| Redelivery rate | Queue | Detects retry loops, worker crashes, or lost ACKs |
| DB pool wait/latency | Application | Checks why workers are not completing/ACKing |
| CPU/heap/GC | Application | Spots issues from excessive unacked/buffers |
| Broker memory/disk alarms | Broker/node | Identifies blocked publishing or resource pressure |

### 12.2. RabbitMQ CLI Commands for the Lab Vhost

If RabbitMQ runs inside container `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name consumers messages_ready messages_unacknowledged
docker exec rabbitmq-lab rabbitmqctl list_consumers -p rabbitmq_lab
docker exec rabbitmq-lab rabbitmqctl list_channels connection number consumer_count messages_unacknowledged prefetch_count
```

`list_consumers` / Management API can show per-subscription ACK/prefetch configuration depending on RabbitMQ version. `list_channels` is usually a channel-level aggregate; **do not use channel-level `prefetch_count` to conclude every consumer has the same limit or shares a window** when using per-consumer QoS.

When inspecting an application, verify:

1. Are you looking at the right virtual host?
2. Which queues have ready backlog and which have unacked?
3. How many consumers are actually registered on each queue?
4. Which channels/containers do those consumers belong to?
5. What prefetch does each consumer have, and are broker/framework defaults involved?
6. Are callbacks blocked waiting on DB/HTTP or forgetting to ACK?
7. Are there ACK timeouts, channel shutdowns, consumer cancellations, or protocol errors?

### 12.3. A Classic Mistake: Assuming Two Consumers Share Five Messages

Suppose:

```text
One channel, two consumers, each basic.qos(5)
Queue Resize    ready=95, unacked=5
Queue Watermark ready=95, unacked=5
Channel A       unacked=10
```

This can be **completely expected** under RabbitMQ `global=false`. You do not need to change the broker to "force the total down to 5." If the real requirement is **at most 5 concurrent DB transactions across the application**, use:

- Bounded application worker/pool concurrency;
- A shared semaphore/admission control if multiple consumers share a resource;
- Appropriately sized DB connection pools and rate limits;
- Tuned per-consumer prefetch.

**Do not use deprecated global QoS as a substitute for application concurrency design.**

### 12.4. Another Mistake: High Queue Ready While Unacked Equals Prefetch

```text
Queue Resize:
  ready       = 800
  unacked     = 8
  consumers   = 1
  prefetch    = 8
  ack rate    = 0
```

The consumer likely exhausted its credit because the DB is hung or the callback forgot to ACK. Raising prefetch to 100 will only place **more messages in-flight** without fixing the root cause. Check DB latency, thread dumps, transaction start times, timeouts, and ACK/NACK paths.

### 12.5. Resource Alarms Are Not Prefetch

Memory/disk alarms and **publisher flow control** operate on the broker/publisher side. If publishers are blocked because the broker is nearly out of disk, setting `basicQos(100)` on a consumer will not clear the alarm.

Backlog growth is governed by:

```text
Queue ingress rate - effective consumption rate = backlog growth rate
```

For example, if publishers enqueue 500 msg/s and consumers only process/ACK 300 msg/s, the backlog can grow at ~200 msg/s absent other limits. QoS throttles outstanding deliveries; end-to-end stability requires **throttling publishers, increasing processing capacity, or enforcing admission/capacity policies**.

## 13. Safe QoS Tuning Checklist

### 13.1. During Design

- Determine **ACK mode**: manual/AUTO or no-ack?
- Enumerate every consumer subscription by queue and channel, not merely process count.
- Choose `global=false` and an appropriate finite per-consumer prefetch value.
- Estimate `C×P` and cross-check memory/buffers/DB pool, **without treating it as execution concurrency**.
- Check queue type (classic/quorum), broker limits, and ordering requirements.
- If processing tasks by business key concurrently, define ordering/idempotency before scaling consumers.
- Design bounded retry/backoff, DLX/parking, and manual replay.

### 13.2. During Implementation

- Set `basicQos` before `basicConsume` or configure the corresponding Spring factory.
- Measure **actual consumer count** and applied prefetch per consumer.
- Do not casually share a `Channel` across multiple ACKing threads; do not use `multiple=true` when deliveries finish out of order.
- On channel/connection loss, handle redelivery via event ID; never re-ACK an old delivery tag on a new channel.
- Do not call `basicReject(...,false)` on critical message paths without a valid DLX/parking setup.
- Enforce message size, memory, and executor queue limits to prevent heap pressure under high prefetch.
- Never disrupt production flows by testing wrong-channel ACKs or killing brokers.

### 13.3. During RabbitMQ/Spring Upgrades

1. Audit Java Client code for any `basicQos(...,true)`.
2. Audit Spring factories for `setGlobalQos(true)` or container `globalQos=true`.
3. On RabbitMQ 4.3+, **plan to remove global QoS** rather than re-enabling a deprecated feature.
4. Check whether broker-side default consumer prefetch or Spring's default 250 applies.
5. Check whether Spring batching raises effective prefetch.
6. Check consumer counts per endpoint/queue; if multiple listeners share a factory, consumers multiply.
7. Test disconnects, redelivery, and shutdown with the new prefetch in an isolated lab.
8. Compare throughput, p95 latency, backlog, unacked, CPU/RAM, and DB pool after rollout.

### 13.4. Useful Logging

```json
{
  "service": "image-worker",
  "queue": "lab.qos.spring.resize",
  "consumerGroup": "resize",
  "eventId": "resize-12",
  "prefetch": 8,
  "consumerTag": "amq.ctag-example",
  "deliveryTag": 38,
  "processedMs": 211,
  "outcome": "ACK"
}
```

Do not use `deliveryTag` as a global key: different channels can issue the same delivery tag. For cross-broker tracing, record `eventId`/`messageId`/correlation IDs from the application contract and avoid logging full bodies with sensitive data.

## 14. Common Troubleshooting Table

| Symptom or Misinterpretation | Possible Cause | Resolution |
|---|---|---|
| Two consumers, prefetch=5, yet channel unacked=10 | RabbitMQ grants 5 **per consumer** | Not a bug; verify scope |
| Code `basicQos(10,true)` fails on newer RabbitMQ | Global QoS deprecated, disabled by default since 4.3 | Switch to per-consumer, re-test |
| Raised prefetch, throughput unchanged | Worker/DB/API is the bottleneck | Measure true concurrency, CPU/DB pool |
| Ready rises, unacked sits at prefetch | Consumer window full from slow processing/missing ACK | Fix transactions, ACKs, timeouts |
| Huge unacked when `basicQos` was not called | Broker/framework default or unlimited, many consumers | Set explicit per-consumer limits |
| `basicQos(0)` yet consumer doesn't receive infinitely | Queue cap/other credit, resource limits | Check queue type, broker, memory |
| `basic.get` keeps fetching despite "full QoS" | Prefetch does not limit pull API this way | Use push consumers or self-limit polling |
| Spring configured prefetch=8, UI shows 250 | Using another factory, YAML not applied, or default | Verify active container/factory |
| Effective Spring prefetch higher than YAML | `batchSize`/`messagesPerAck` or factory override | Check container attributes |
| Ack error `unknown delivery tag` | Wrong channel ACK, double ACK, non-outstanding tag | Keep ACKs on the matching channel and tag scope |
| Duplicates after worker restart | Unacked deliveries redelivered | Dedupe by event ID and transaction |
| Quorum queue won't accept 100,000 outstanding | Quorum prefetch cap 2,000 and other limits | Do not treat 0 as practically unbounded |
| Rejected messages missing from DLQ | Wrong DLX/binding/permissions or retention | Check topology/policies |
| Slow consumer hoards hundreds of jobs | Large prefetch, slow downstream IO | Lower prefetch, balance concurrency |
| Publisher blocked, raising prefetch doesn't help | Disk/memory alarm or flow control | Address broker resources/publish rate |

**Diagnostic rule:** establish the **actual scope** before changing numbers. Miscounting consumers, channels, or containers can accidentally double total unacked and trigger overload.

## 15. `basic.qos` Testing Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| T1 | One channel, one consumer, `basicQos(3)`, manual ACK | Up to ~3 unacked for that consumer |
| T2 | One channel, two consumers on two queues, `basicQos(3)` | Each consumer can hold up to 3; total near 6 |
| T3 | One channel, two consumers on **same queue**, `basicQos(3)` | Consumers compete for deliveries; total unacked can approach 6 |
| T4 | Two independent channels, one consumer each prefetch=3 | Total near 6; ACK on matching channel, tags not global |
| T5 | Two consumers on same channel, one calls `basicAck(tag,true)` before other commits | Risk of prematurely ACKing other delivery; avoid as shortcut |
| T6 | Per-consumer P=10, global G=15 **on legacy broker supporting it** | Combined total capped by G=15 and individual P=10 |
| T7 | RabbitMQ 4.3+ default, configured `global=true` | Do not rely on deprecated feature; switch to per-consumer QoS |
| T8 | `basicQos(0)` | No count limit, **not stop receiving** |
| T9 | Quorum queue, `basicQos(0)` | Queue-type cap still applies (docs state max 2,000) |
| T10 | `basicGet` polling in manual mode after `basicQos(2)` | QoS prefetch does not throttle pull API like push consumers |
| T11 | Consumer with P=2 holding two unacked deliveries | Broker stops pushing to consumer while credit exhausted |
| T12 | Consumer ACKs one delivery | Credit freed; broker can push next message |
| T13 | Consumer NACKs requeue=true on permanently invalid JSON | Risk of hot redelivery loop; classify errors and use DLQ |
| T14 | Consumer dies while unacked remain | Deliveries may requeue/redeliver; idempotency required |
| T15 | Consumer ACKs tag from another channel | May raise `unknown delivery tag` or ACK wrong valid message |
| T16 | Lowering prefetch while 12 deliveries are unacked | Do not assume old 12 are recalled immediately; races possible |
| T17 | Spring Simple factory concurrency=2, prefetch=8, one listener | Outstanding ceiling ~16 when two consumers active |
| T18 | Same factory used by two independent listeners | Each endpoint gets its own concurrency; total can reach ~32 |
| T19 | Spring `AUTO` listener succeeds | Container ACKs per policy, not AMQP no-ack |
| T20 | Spring `NONE` / AMQP autoAck=true | Prefetch does not create the same manual ACK outstanding window |
| T21 | Spring batch size larger than configured prefetch | Effective prefetch may increase via container; measure/check |
| T22 | Publisher ingests faster than consumer ACKs | Ready backlog grows; prefetch does not limit publisher |
| T23 | Broker memory/disk alarm | Handle flow control/publish source, not just prefetch |
| T24 | Adding new queue after publisher already emitted events | New queue doesn't auto-replay history; QoS doesn't govern retention |

**Only test wrong ACKs, crash/restart, or legacy configs in an isolated lab vhost and broker.** Never accidentally early-ACK financial messages, delete queues holding real data, or disrupt quorum on a production cluster.

## 16. Practice Exercises with Answers

### Exercise 1 — One Channel, Two Consumers

Given code:

```java
channel.basicQos(5);
channel.basicConsume("queueA", false, callbackA, cancelA);
channel.basicConsume("queueB", false, callbackB, cancelB);
```

**Question:** can RabbitMQ deliver 10 total outstanding deliveries on that channel?

**Answer:** Yes. With `global=false`, the limit of 5 applies separately to each consumer, so the total approaches 10 if enough messages exist and no other cap applies.

### Exercise 2 — Splitting Into Two Channels

Replace the code with:

```java
channelA.basicQos(3);
channelB.basicQos(7);
channelA.basicConsume("queueA", false, callbackA, cancelA);
channelB.basicConsume("queueB", false, callbackB, cancelB);
```

**Question:** theoretical total unacked and delivery tag scope?

**Answer:** Roughly 10 outstanding across the two consumers. Delivery tags are **per-channel scoped**, so tag=1 on A and B are not the same delivery.

### Exercise 3 — Calculating with Spring Listener Factories

A `SimpleRabbitListenerContainerFactory` has `setPrefetchCount(12)` and `setConcurrentConsumers(3)`. **Two** `@RabbitListener`s each read a queue using this factory.

**Question:** how many consumer subscriptions and roughly what unacked ceiling if both endpoints run all three consumers?

**Answer:** Six subscriptions, each with prefetch 12; total around **72 unacked**, not 36.

### Exercise 4 — Why Is `global=true` Unsuitable?

Legacy application calls:

```java
channel.basicQos(20, true);
```

**Question:** should this snippet be carried over verbatim to RabbitMQ 4.3+?

**Answer:** No. Global/per-channel QoS is deprecated and disabled by default since 4.3. Migrate to per-consumer limits and re-measure concurrency/total outstanding.

### Exercise 5 — Converting Global to Per-Consumer

An old system had two consumers sharing a channel global prefetch=12. To keep a **total ceiling around 12**, what is an initial arithmetic choice?

**Answer:** `P=6` per consumer yields a total near 12, though it is **not strictly equivalent** to global=12. If consumer A is idle and B is busy, B can still hold at most six outstanding instead of utilizing the full shared 12. Benchmark based on workload.

### Exercise 6 — Sliding Window

Consumer with P=3 holds tags `10,11,12`. After `basicAck(11,false)`, the broker delivers tag 13.

**Question:** outstanding set after both operations?

**Answer:** `{10,12,13}`, still three deliveries. ACKing tag 11 does not imply tags 10 and 12 finished.

### Exercise 7 — Wrong ACK on the Same Channel

Resize receives tag 21 and Watermark receives tag 22 on the **same** channel. Watermark finishes first and calls `basicAck(22,true)`.

**Question:** what is the risk?

**Answer:** Cumulative ACK may cover unfinished Resize tag 21 as well. Watermark must ACK using `basicAck(22,false)` or use a completion-order coordinator.

### Exercise 8 — Setting `prefetch=0`

A consumer uses a quorum queue with `channel.basicQos(0)`.

**Question:** can you conclude it will hold infinite unacked messages?

**Answer:** No. `0` removes the QoS count limit, yet quorum queues have a 2,000 cap per RabbitMQ docs plus other resource bounds. Even so, `0` is not a safe default.

### Exercise 9 — QoS with Polling

A developer calls `channel.basicQos(2)` and then executes `basicGet(queue,false)` 100 times without ACKing.

**Question:** can you rely on prefetch=2 to block polling on the third message?

**Answer:** No. QoS prefetch does not apply that way to `basic.get`; the application must self-limit polling/outstanding and handle ACKs, or switch to `basic.consume`.

### Exercise 10 — Goal of "At Most 8 API Calls"

An application has 4 consumers, each prefetch=20; all must call a downstream API that allows only **8 concurrent requests**.

**Question:** should you use global QoS to enforce 8 requests?

**Hint:** Do not rely on deprecated global QoS. Use an application **semaphore/worker concurrency cap** or suitable load-splitting design, choose an adequate prefetch, and measure actual request concurrency. Prefetch bounds outstanding deliveries, not directly HTTP call concurrency.

### Exercise 11 — Checking Defaults

A Spring listener omits `prefetch` config and the Management UI displays 250. A developer concludes "RabbitMQ always defaults to 250."

**Answer:** False conclusion. Modern Spring AMQP defaults to prefetch 250; RabbitMQ broker also has a configurable default consumer prefetch. Identify **which layer actually set QoS** before concluding.

### Exercise 12 — Choosing Metrics for Tuning

At `prefetch=100`, throughput does not improve over `prefetch=10`, yet worker memory grows and executor wait times lengthen.

**Answer:** Lower prefetch to an adequate level; inspect bottlenecks in concurrency/DB/API. Higher unacked does not equal processing progress.

## 17. Quick Review Questions

**Q1.** What does `basic.qos` limit?

**Answer:** The window of deliveries **delivered but not yet acknowledged** in AMQP 0-9-1, primarily via `prefetch_count`.

**Q2.** Does `basicQos(10)` in RabbitMQ mean a channel can hold at most 10 unacked total?

**Answer:** Not when there are multiple consumers and `global=false`; each consumer normally gets its own limit of 10.

**Q3.** Can multiple consumers be registered on one channel?

**Answer:** Yes. Each `basicConsume` creates a distinct subscription, though the channel shares a single delivery tag space.

**Q4.** Does per-consumer prefetch make multiple ACK per-consumer?

**Answer:** No. `basicAck(tag,true)` still acknowledges outstanding deliveries with tags up to that mark **across the channel**.

**Q5.** Does `basicQos(0)` mean stop receiving messages?

**Answer:** No, it means no count limit via prefetch QoS.

**Q6.** Is the default prefetch value always 250?

**Answer:** No. Distinguish RabbitMQ broker default configuration from Spring AMQP/client defaults and settings.

**Q7.** What did RabbitMQ 4.3 change regarding `global=true`?

**Answer:** Per-channel/global QoS is deprecated and disabled by default; per-consumer is recommended.

**Q8.** When two per-consumer limits and a legacy global limit coexist, how do they interact?

**Answer:** On brokers still supporting it, limits apply independently; credit must remain in both for the broker to deliver more.

**Q9.** Can you ACK channel A's delivery tag on channel B?

**Answer:** No. That risks a protocol error or ACKing the wrong delivery on B.

**Q10.** Does prefetch limit `basic.get` polling like `basic.consume`?

**Answer:** No. Prefetch does not throttle the pull API in the same way.

**Q11.** Does raising prefetch always increase throughput?

**Answer:** No. It depends on actual processing capacity, DB/API pools, CPU, network, batching, and consumer concurrency.

**Q12.** When a worker dies with many unacked deliveries, what can happen?

**Answer:** Unacked deliveries may requeue/redeliver; idempotency and recovery planning are required.

**Q13.** Is Spring `AUTO` the same as AMQP `autoAck=true`?

**Answer:** No. Spring AUTO normally ACKs after listener success; AMQP no-ack does not wait for callback outcome.

**Q14.** Does prefetch make a publisher automatically slow down when queue backlog grows?

**Answer:** No. Producer rate limiting/backpressure and monitoring broker alarms are required.

## 18. References

Mechanisms in this lesson depend on the **AMQP 0-9-1 protocol**, RabbitMQ version, Java Client, and Spring AMQP containers:

- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): AMQP vs RabbitMQ differences, `global`, multiple consumers on one channel, default consumer prefetch.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): unacked window, ACK/NACK semantics, `basic.get`, quorum prefetch cap, and throughput.
- [RabbitMQ — Deprecated Features](https://www.rabbitmq.com/docs/deprecated-features): status of global QoS in RabbitMQ 4.3+.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): subscriptions, redelivery, consumer acknowledgement timeout, and lifecycle.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicQos`, `basicConsume`, channels/connections, and callbacks.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): broker-side resource backpressure.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `prefetchCount`, `globalQos`, `batchSize`, and default prefetch 250.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): Simple and Direct listener containers.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): `@RabbitListener` and container auto-configuration.

## 19. Summary

**`basic.qos` controls the number of unacknowledged deliveries, yet "configured on a channel" does not mean "a limit shared across the channel."** In RabbitMQ, `global=false` normally applies `prefetch_count` **independently to each new consumer**, even when two consumers are registered on **the same channel**. Conversely, **delivery tags and multiple ACKs remain channel-scoped**.

`global=true` was formerly used for a total channel unacked limit, but it is **deprecated and disabled by default since RabbitMQ 4.3**; new systems should choose per-consumer QoS while bounding actual concurrency in the application. `basicQos(0)` does not mean stop delivering and does not guarantee truly infinite capacity; `basic.get` is also not governed by prefetch like `basic.consume`.

When deploying RabbitMQ with Java or Spring AMQP, set QoS before registering consumers, verify **actual consumer counts per queue**, pick prefetch based on CPU/DB/API and payloads, ACK the right delivery on the right channel, and monitor ready/unacked/ack rate/redelivery. End-to-end flow control requires combining **prefetch, idempotent processing, bounded retries, dead-lettering, publisher confirms, rate limiting, and resource alarms**, rather than expecting a single QoS parameter to solve every bottleneck.
