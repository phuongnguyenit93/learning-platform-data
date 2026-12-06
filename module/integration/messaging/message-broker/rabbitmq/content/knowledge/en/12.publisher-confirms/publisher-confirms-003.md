# Per-Message Confirm Waiting and Throughput Trade-offs

**Chapter:** Publisher Confirms  
**Scope:** RabbitMQ AMQP 0.9.1, per-message publisher confirms, Java client and Spring AMQP; connections to exchanges, queues, bindings, routing, durability, consumer acknowledgements, retries/dead-lettering, quorum queues, backpressure, and cluster operations.

A service receives an order creation request, saves the order successfully, and publishes an `OrderCreated` event to RabbitMQ. If the code simply calls `basicPublish(...)` and marks it "sent," the application does not yet know whether the broker actually **received, routed, and confirmed** the message. Over a network link with latency or when the broker must durably persist messages, publishing and confirmation do not occur at the same instant.

The simplest way to obtain confirmation is to **send one message and wait for its publisher confirm before sending the next message**. In the Java client, that typically looks like:

```java
channel.confirmSelect();

channel.basicPublish(exchange, routingKey, properties, body);
channel.waitForConfirmsOrDie(5_000);
```

This pattern is easy to understand and makes error handling straightforward in sequential flows. The trade-off is that **each confirm wait blocks the next publish**, reducing utilization of network, CPU, and RabbitMQ's durable write pipeline. That trade-off is the focus of this lesson.

> **Key takeaway right away:** `waitForConfirmsOrDie` is a **synchronous wait** on the client side, but RabbitMQ still **emits publisher confirms asynchronously** at the protocol level. Synchronous waiting does not turn a publisher confirm into a consumer ACK, does not guarantee business processing, and does not replace routing checks.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why `basicPublish` returning does not mean the broker confirmed the send.
2. Enable publisher confirms with `confirmSelect()` on **the right channel**.
3. Write Java code that sends **one message, waits for confirm, and only then sends the next message**.
4. Distinguish `waitForConfirmsOrDie(timeout)` from `waitForConfirms(timeout)` and handle ACK, NACK, timeout, and channel close.
5. Interpret the throughput formula when every publish waits for one confirm round-trip.
6. Calculate throughput examples from confirm latency and compare against batch/streaming asynchronous confirms.
7. Design a controlled measurement: two independent queues, durable messages/queues, publisher confirms, no consumers.
8. Use `RabbitTemplate.invoke(...)` with Spring AMQP or wait on `CorrelationData.getFuture()` per message.
9. Combine `mandatory=true` and `basic.return` so a confirm ACK is never mistaken for successful routing.
10. Decide when synchronous per-message confirms suffice and when batch/async, outbox, backpressure, and idempotency are needed.

## 2. Before Enabling Confirms: A Send Call Is Not a Send Outcome

AMQP 0.9.1 uses `basic.publish` to send a message to an exchange. The publisher chooses the exchange and routing key; the exchange finds destination queues based on bindings.

```mermaid
sequenceDiagram
    participant APP as Order API / Publisher
    participant NET as TCP / AMQP channel
    participant B as RabbitMQ
    participant Q as Durable queue

    APP->>NET: basic.publish(event E1)
    Note over APP: basicPublish call may return
    NET->>B: Send publish frames
    B->>Q: Route and accept message
    B-->>NET: basic.ack publisher confirm
    NET-->>APP: Wake up thread waiting for confirm
    Note over APP: Confirm outcome available now
```

Milestones to distinguish:

| Milestone | What Does It Mean? | What Cannot Be Inferred? |
|---|---|---|
| `basicPublish(...)` throws no immediate error | Client executed the send call | Broker persisted the message or a destination queue exists |
| Broker receives `basic.publish` | Broker sees the publish request | Durable write/replication is complete |
| Publisher confirm **ACK** | Broker processed publish per confirm semantics | Consumer processed it or message reached the right business queue |
| `basic.return` when `mandatory=true` | No destination queue after routing, including AE if present | Broker NACKed the publish |
| Consumer `basic.ack` | Consumer acknowledged its own delivery | Whether the publisher received a confirm |
| Business result event/API response | Application announces business outcome | Not an AMQP publisher confirm frame |

If a message is not routed to any queue and the publisher did not enable `mandatory`, RabbitMQ may drop the message and **still ACK the publisher confirm**. Therefore, "ACK" in this lesson strictly means **the broker confirmed the publish at the protocol level**, not "the entire order workflow has been processed."

## 3. Publisher Confirms Are Enabled Per Channel

In the RabbitMQ Java client:

```java
Connection connection = factory.newConnection();
Channel channel = connection.createChannel();

// Enable confirm mode for all subsequent publishes on this channel.
channel.confirmSelect();
```

`confirmSelect()` corresponds to the AMQP extension `confirm.select`. Afterward, RabbitMQ reports `basic.ack` or `basic.nack` for publishes on **that channel**.

**Key characteristics:**

- Publisher confirms are enabled **per channel**, not automatically applied to all channels of a connection.
- A channel put into confirm mode tracks publish sequences starting at 1; other channels have independent sequences.
- Channel transactions and confirm mode are mutually exclusive options; **never use both simultaneously on the same channel**.
- `confirmSelect()` is typically called **once when initializing the publisher channel**, not before every message.
- When a channel/connection closes, unconfirmed publishes may have **indeterminate outcomes**.

### 3.1. Positive and Negative Confirmation Flow

```mermaid
flowchart TB
    APP["Publisher"] --> CS["channel.confirmSelect()"]
    CS --> SEND["basicPublish(E1)"]
    SEND --> WAIT["waitForConfirmsOrDie(timeout)"]
    WAIT -->|"Broker ACK"| PASS["Send confirmed by broker"]
    WAIT -->|"Broker NACK"| FAIL["Not confirmed successfully"]
    WAIT -->|"Timeout / channel error"| UNKNOWN["Outcome uncertain"]
    PASS --> NEXT["Send E2"]
    FAIL --> POLICY["Keep event and apply retry/error policy"]
    UNKNOWN --> POLICY
```

For messages routed to durable queues, RabbitMQ confirms according to the rules of the queue type and delivery mode. For persistent messages to a durable classic queue, confirm ACK relates to durable persistence conditions; for a quorum queue, ACK relates to quorum acceptance/replication. However, brokers/queues may have other configuration limits; do not assume every ACK carries identical durability across all messages.

### 3.2. Publisher ACK Differs from Consumer ACK

The name `basic.ack` appears on both sides, but their scopes differ:

```text
Publisher channel:
  publish(seq=1) → broker basic.ack(tag=1)
  = broker confirms publish

Consumer channel:
  delivery(tag=37) → consumer basicAck(37, false)
  = consumer acknowledges receiving/processing delivery per contract
```

These two delivery tags have no direct relationship; specifically, **never use a publisher sequence to ACK a consumer delivery**.

## 4. Waiting One Message at a Time: The Sequential Algorithm

Suppose events `E1, E2, E3` must be published:

```java
channel.confirmSelect();

for (OrderEvent event : events) {
    byte[] body = serialize(event);
    channel.basicPublish(
            "orders.events",
            "order.created",
            properties(event),
            body);

    // Wait for confirms of all outstanding publishes.
    // In this sequential loop, there is only one new publish each time.
    channel.waitForConfirmsOrDie(5_000);
}
```

`OrderEvent`, `serialize`, and `properties` are illustrative application types/functions. A full example using the real Java client is in Section 9.

**Order:**

1. Create connection/channel and enable confirm mode.
2. Retrieve event content with an explicit `eventId`.
3. Call `basicPublish` once.
4. Wait on `waitForConfirmsOrDie` until the broker confirms or an error/timeout occurs.
5. Only if successful and compliant with routing policy, proceed to publish the next event.
6. If failed or indeterminate, apply recovery policy instead of assuming the message was not sent.

### 4.1. Why Is It Called Synchronous Waiting on an Asynchronous Protocol?

The broker does not perform a dedicated HTTP-style request/response for `basic.publish`. The publisher sends the message over AMQP, and the broker returns confirms **asynchronously**. The Java client receives the confirm frame and uses it to unblock the waiting thread.

```mermaid
sequenceDiagram
    participant P as Publisher thread
    participant B as RabbitMQ broker

    P->>B: publish E1
    Note over P: BLOCK: waitForConfirmsOrDie()
    B-->>P: confirm ACK E1
    Note over P: UNBLOCK
    P->>B: publish E2
    Note over P: BLOCK
    B-->>P: confirm ACK E2
    Note over P: UNBLOCK
    P->>B: publish E3
    Note over P: BLOCK
    B-->>P: confirm ACK E3
```

Bottleneck: **no E2 is in transit while the publisher thread waits for E1**, so the network link and broker cannot leverage publish pipelining from this worker.

## 5. Exact Meaning of `waitForConfirmsOrDie`

Common Java client API:

```java
channel.waitForConfirmsOrDie(5_000);
```

Meaning:

- Waits for the broker to **confirm all unconfirmed publishes on the channel** at the time of waiting.
- If all messages are confirmed successfully within the timeout, the method returns normally.
- If there is a **NACK** for one or more pending publishes, the method throws an exception.
- If waiting exceeds the timeout, the method throws an exception.
- If the channel/connection is closed or errors, the application must also handle the corresponding failure.

**Very important:** the method takes neither `eventId` nor `messageId`. It waits on outstanding publishes **on the channel**. In a sequential design, right before the wait there is only **one unconfirmed publish**, making it convenient to attribute the result to the message just sent.

### 5.1. How Does `waitForConfirms` Differ from `waitForConfirmsOrDie`?

Two common patterns:

```java
// Option 1: throws exception on NACK or timeout
channel.waitForConfirmsOrDie(5_000);

// Option 2: returns boolean so the app handles NACK;
// timeout still must be handled via exception.
boolean allAcked = channel.waitForConfirms(5_000);
if (!allAcked) {
    throw new IllegalStateException("A publish received NACK");
}
```

Both require handling **timeout, shutdown, and interrupted threads** according to your Java client API/version. Neither can pinpoint exactly which message in **a large batch** was NACKed if the application only waits on the entire batch without tracking sequences/callbacks.

### 5.2. Does Synchronous Waiting Always Mean Waiting for One Message?

No. `waitForConfirmsOrDie` can also wait for **an entire batch** published on the same channel; calling it after every single message is what produces the "**one-by-one**" strategy.

```text
Sequential:
  publish E1 → wait
  publish E2 → wait
  publish E3 → wait

Batch:
  publish E1, E2, E3 → wait once

Async:
  publish E1, E2, E3 → keep sending;
  receive ACK/NACK later via callbacks/futures
```

The confirm mechanism is identical; **how waiting points are organized** determines pipelining and throughput.

## 6. Throughput Trade-off: Waiting One Confirm Round-Trip Per Message

When a publisher waits per message, the worker's unconfirmed message count is usually **one**. The duration of each send/wait cycle includes:

- Creating/serializing body and properties.
- Enqueueing frames into client/channel and transmitting to the broker.
- Broker routing to destination queues.
- Broker satisfying confirmation conditions (e.g., persistent write/quorum).
- Returning the ACK/NACK frame to the client.
- Waking up the publisher thread.

Let `L` be the **average time from publish until confirm arrives** (in seconds), and `S` be preparation/send call overhead outside the wait if not already included in `L`.

An approximate estimate for a sequential publisher:

\[
T_{\text{per message}} \approx S + L
\]

\[
\text{Sequential throughput} \approx \frac{1}{S+L}
\]

If measured `L` already includes send/serialization, you can approximate with `1/L`. This is an **estimate for a single sequential sending thread**, not the throughput ceiling of an entire RabbitMQ cluster.

### 6.1. Table of Confirm Latency Impact

Assuming a single worker with exactly **one outstanding publish**, negligible other overhead, and steady latency:

| Average Confirm Latency | Approximate Max Worker Throughput |
|---:|---:|
| 1 ms | 1,000 msg/s |
| 2 ms | 500 msg/s |
| 5 ms | 200 msg/s |
| 10 ms | 100 msg/s |
| 20 ms | 50 msg/s |
| 50 ms | 20 msg/s |
| 100 ms | 10 msg/s |
| 200 ms | 5 msg/s |

These figures are calculated as `1 / time in seconds`. They are **not benchmarks** and do not replace measurements on specific hardware.

For example, if each confirm takes 20 ms on average, sequentially sending 500 messages takes at least roughly:

```text
500 × 20 ms = 10,000 ms = 10 seconds
Throughput roughly 50 messages/second
```

A CPU can generate messages much faster, yet still must **wait for the broker's reply** before sending the next one.

### 6.2. Why Looking Only at Network RTT Is Insufficient

Confirm latency is not just TCP ping or geographic delay:

- Persistent messages to a durable classic queue may wait for durable writes and batched disk syncs.
- Quorum queues involve replication and quorum acceptance requirements.
- Publishing to multiple queues may have to wait for **all relevant destination queues** to satisfy confirm conditions.
- Broker disk/memory alarms, network flow control, or overloaded queues can increase latency.
- Java serialization, TLS, logging, GC, and thread scheduling also add overhead.
- A producer far from the RabbitMQ node experiences higher transmission latency than one on the same network.

RabbitMQ can **batch multiple messages into a single durable write** to improve efficiency. A sequential publisher lowers the number of pending messages, thus underutilizing this batching mechanism compared to a pipelined publisher.

### 6.3. Do Not Confuse Throughput with Single-Message Latency

A sequentially sent message can achieve relatively low latency under uncontended conditions, yet **total time to send N messages** remains large because many waiting intervals accumulate.

What to optimize depends on the problem:

- Want **simplicity and easy tracing of an occasional important event** → sequential may suffice.
- Want **tens of thousands of events/s** → batch or streaming confirms are usually better suited.
- Want **low HTTP response latency plus durability** → write to an outbox and publish via a separate worker, without blocking requests for every confirm.

## 7. Formulas Comparing Sequential, Batch, and Async

Notation:

- `N`: number of messages to publish.
- `L`: typical confirm latency of one cycle on the channel.
- `B`: number of messages in a batch.
- `W`: maximum outstanding publish window for an async approach.

In a simplified model ignoring network/CPU/queue bottlenecks and assuming each cycle's latency is near `L`:

\[
t_{\text{sequential}} \approx N L
\]

\[
t_{\text{batch}} \approx
\left\lceil\frac{N}{B}\right\rceil L
+ \text{data send overhead}
\]

\[
\text{Throughput}_{\text{async, window-bound}}
\lesssim \frac{W}{L}
\]

These formulas provide **capacity intuition**, not exact fsync/quorum timings, confirm ordering, or empirical throughput. When batching, messages in a batch still must be processed by the broker; it does not mean a broker confirms 100 messages in the exact same time as one message on every system.

### 7.1. Theoretical Example: 1,000 Messages, L = 10 ms

| Strategy | Concurrent Waiting Publishes | Approximate Modeled Time |
|---|---:|---|
| Sequential per message | 1 | 1,000 × 10 ms = **10 s** |
| Batch size 20 | Up to 20 | 50 batches × 10 ms = **0.5 s + send overhead** |
| Batch size 100 | Up to 100 | 10 batches × 10 ms = **0.1 s + send overhead** |
| Async window 100 | Up to 100 | Pipelined; still bounded by broker throughput and backpressure |

Do not use this table to promise batching is "always 100x faster." On a disk-saturated broker or with large payloads, batch/async also hits resource limits.

### 7.2. Three Strategies as a Diagram

```mermaid
flowchart TB
    S["Sequential: publish E1"] --> S1["Wait ACK E1"]
    S1 --> S2["Publish E2"]
    S2 --> S3["Wait ACK E2"]

    B["Batch: publish E1..E100"] --> B1["Wait ACK entire batch"]
    B1 --> B2["Publish next batch"]

    A["Async: publish E1..En"] --> A1["Pending map + window"]
    A1 --> A2["ACK/NACK callbacks by sequence"]
    A2 --> A3["Release slot and continue publishing"]
```

### 7.3. Strategy Selection Rules

| Criterion | Sequential Per-Message | Batch | Async Streaming |
|---|---|---|---|
| Ease of understanding | **High** | Medium-high | Lower |
| Correlating one ACK to a message in code | Very easy with 1 outstanding | Hard when entire batch fails | Clear if using sequence/correlation |
| Publisher thread blocked | After each publish | After each batch | Not blocked per confirm |
| Pipelining capability | Very low | Within each batch | Good if window fits |
| Outstanding memory | Small | Per batch | Per max outstanding |
| Timeout handling | One message uncertain | Entire batch ambiguous | Pending messages need classification |
| Suitable for | Low traffic, admin commands, labs | Medium batch ETL | Production event streams, high throughput |

## 8. Cases Where Waiting Per Message Still Makes Sense

Not every system needs maximum throughput.

Suitable cases include:

- Admin tools publishing a few events when staff click a button.
- Migration scripts emitting a few dozen messages and wanting per-message result logs.
- Very low-rate periodic jobs wanting explicit failure at the send step.
- Hands-on labs demonstrating publisher confirms and measuring broker latency.
- Rare configuration or command emitters where simple error handling matters more than speed.

However, **a rare message does not mean an unimportant message**. If a message is emitted after a business transaction commits, still consider an outbox and a recovery strategy when confirms fail to arrive.

### 8.1. Signs Not to Use Per-Message Wait on Request Threads

- The API must respond under 100 ms while p99 confirm latency is often higher.
- Orders/events generate thousands of messages per second.
- The publisher is in a different network region from the broker with high RTT.
- The broker writes persistent messages or quorum queues with variable confirm latency.
- Many publishers wait simultaneously, exhausting the HTTP thread pool.
- Backpressure is needed without a durable store for unsent events.
- High throughput is desired without unbounded proliferation of channels/threads.

In those cases, an outbox worker combined with batch/streaming confirms helps decouple business SLAs from broker latency.

## 9. Java Lab: Comparing Per-Message Wait with Batch Wait

The lab goal is to **measure two ways of using the same publisher confirms mechanism**, not to test "how fast RabbitMQ can go."

Experiment:

1. Create **two separate queues** in a lab RabbitMQ environment, with run-specific suffixes.
2. Both queues are durable, messages are persistent, and there are no consumers.
3. For the `sequential` queue, publish each message and call `waitForConfirmsOrDie` immediately afterward.
4. For the `batch` queue, publish multiple messages and then wait for confirms once per batch.
5. Use `System.nanoTime` to measure the publish + wait loop duration and compute messages/second.
6. Check the Ready message count on each queue and verify there are no unintended `basic.return` signals.
7. Repeat to observe variance; do not draw absolute conclusions from a single run.

### 9.1. Lab Environment

Requires JDK 17+ and a running RabbitMQ AMQP 0.9.1 broker. If you do not have a separate broker, you can run a RabbitMQ container with the Management UI:

```bash
docker run -d --name rabbitmq-confirm-sequential-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

**Run only if the ports are free and this is an isolated lab environment.** If a broker already exists, reuse it or change host ports; do not delete brokers/volumes holding messages from other lessons. Sample credentials are only for a lab machine, never production.

Java client Maven dependency:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

This is a real release in the 5.x line on Maven Central used as a reproducible baseline here; in actual deployments, check supported releases and your project's dependency management.

### 9.2. Complete Program

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;

public final class PerMessageConfirmBenchmark {
    private static final int MESSAGE_COUNT = 200;
    private static final int BATCH_SIZE = 50;
    private static final long CONFIRM_TIMEOUT_MS = 10_000;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String runId = UUID.randomUUID()
                .toString().substring(0, 8);
        String sequentialQueue = "lab.confirm.seq." + runId;
        String batchQueue = "lab.confirm.batch." + runId;

        try (Connection connection =
                     factory.newConnection("per-message-confirm-lab");
             Channel admin = connection.createChannel();
             Channel sequential = connection.createChannel();
             Channel batched = connection.createChannel()) {

            // Same durability topology, separate queues for counting.
            admin.queueDeclare(
                    sequentialQueue, true, false, false, null);
            admin.queueDeclare(
                    batchQueue, true, false, false, null);

            // Default exchange auto-routes by queue name.
            // mandatory=true detects NO_ROUTE if misconfigured.
            AtomicInteger sequentialReturns = new AtomicInteger();
            AtomicInteger batchReturns = new AtomicInteger();

            sequential.addReturnListener(returned -> {
                sequentialReturns.incrementAndGet();
                System.err.println(
                        "RETURN sequential: "
                        + returned.getRoutingKey());
            });
            batched.addReturnListener(returned -> {
                batchReturns.incrementAndGet();
                System.err.println(
                        "RETURN batch: "
                        + returned.getRoutingKey());
            });

            // Confirm mode is set independently per publisher channel.
            sequential.confirmSelect();
            batched.confirmSelect();

            long sequentialNanos =
                    runSequential(sequential, sequentialQueue);
            long batchNanos =
                    runBatched(batched, batchQueue);

            // Check queue depth ONLY AFTER the timed region.
            int seqReady = admin
                    .queueDeclarePassive(sequentialQueue)
                    .getMessageCount();
            int batchReady = admin
                    .queueDeclarePassive(batchQueue)
                    .getMessageCount();

            if (sequentialReturns.get() != 0 ||
                    batchReturns.get() != 0) {
                throw new IllegalStateException(
                        "Messages were RETURNED: check routing");
            }
            if (seqReady != MESSAGE_COUNT ||
                    batchReady != MESSAGE_COUNT) {
                throw new IllegalStateException(
                        "Queue Ready count differs from expected publishes");
            }

            printResult("Sequential", MESSAGE_COUNT,
                    sequentialNanos);
            printResult("Batch", MESSAGE_COUNT, batchNanos);

            System.out.println(
                    "PASS: both queues have "
                    + MESSAGE_COUNT + " Ready messages");
            System.out.println(
                    "Lab queues: " + sequentialQueue
                    + " and " + batchQueue);
        }
    }

    private static long runSequential(
            Channel channel, String queue) throws Exception {
        long start = System.nanoTime();

        for (int i = 1; i <= MESSAGE_COUNT; i++) {
            send(channel, queue, i);

            // Wait IMMEDIATELY AFTER EACH MESSAGE.
            // The channel has at most one new unconfirmed
            // publish at this point.
            channel.waitForConfirmsOrDie(CONFIRM_TIMEOUT_MS);
        }

        return System.nanoTime() - start;
    }

    private static long runBatched(
            Channel channel, String queue) throws Exception {
        long start = System.nanoTime();
        int inBatch = 0;

        for (int i = 1; i <= MESSAGE_COUNT; i++) {
            send(channel, queue, i);
            inBatch++;

            if (inBatch == BATCH_SIZE) {
                // Wait for all outstanding publishes
                // of the batch on the same channel.
                channel.waitForConfirmsOrDie(
                        CONFIRM_TIMEOUT_MS);
                inBatch = 0;
            }
        }

        if (inBatch > 0) {
            // Do not omit the final partial batch if not divisible.
            channel.waitForConfirmsOrDie(
                    CONFIRM_TIMEOUT_MS);
        }

        return System.nanoTime() - start;
    }

    private static void send(
            Channel channel, String queue, int number)
            throws Exception {
        String eventId = UUID.randomUUID().toString();
        String body = "event-" + number;

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("text/plain")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2)
                        .build();

        channel.basicPublish(
                "",                          // default exchange
                queue,                       // routing key = queue name
                true,                        // mandatory
                properties,
                body.getBytes(StandardCharsets.UTF_8));
    }

    private static void printResult(
            String label, int count, long elapsedNanos) {
        double seconds = elapsedNanos / 1_000_000_000.0;
        double perSecond = count / seconds;

        System.out.printf(
                "%s: %d messages, %.3f s, %.1f msg/s%n",
                label, count, seconds, perSecond);
    }
}
```

### 9.3. Why Is the Example Structured This Way?

- **Two publisher channels** on one connection: each channel has its own confirm mode and outstanding state. Never use ACKs on the batch channel to confirm the sequential channel.
- **Separate queues:** prevents batch test data from mixing into the sequential queue when verifying Ready counts.
- **Identical durable/persistent configuration:** avoids unfair comparisons where one side uses transient messages and the other uses persistent ones.
- **No consumers:** Ready counts are not altered by consumer ACKs during measurement.
- **One return callback per channel:** if topology is wrong or a queue is deleted during the lab, `mandatory=true` signals no-route; the broker can still confirm ACK, so returns must be checked separately.
- **Start timing after setup:** avoids including queue declaration, channel opening, or TCP connection overhead in publish throughput.
- **Use `System.nanoTime()`:** suited for measuring elapsed time within the same process, unaffected by wall-clock shifts.
- **Assert Ready only after receiving confirms:** separates "broker confirmed" from "queue holds pending messages."
- **Do not force batch to be faster:** hardware, load, and environment are empirical variables.

**Intentional lab limitation:** one code path uses two distinct channels to reduce channel history effects, yet measurements still execute sequentially **back-to-back**, so results may reflect warm-up/cache/load drift. For a more rigorous comparison, alternate test order across runs, repeat multiple times, compute median/p95, and keep payload and queue type identical.

### 9.4. Example Output (Not an Actual Run)

```text
Sequential: 200 messages, 3.600 s, 55.6 msg/s
Batch: 200 messages, 0.180 s, 1111.1 msg/s
PASS: both queues have 200 Ready messages
Lab queues: lab.confirm.seq.1a2b3c4d and lab.confirm.batch.1a2b3c4d
```

These numbers **only illustrate output format**, not an executed benchmark and not a speed promise. On another broker, the gap could be smaller or larger. With steady 1 ms/message confirms or very low RTT, sequential may still satisfy the SLO of a low-message task.

### 9.5. Limitations When Reading Metrics

Do not draw cluster-wide capacity conclusions from a single `msg/s` figure when:

- RabbitMQ version, queue type, body size, hardware, and network are unrecorded.
- The broker is serving other workloads.
- One strategy uses persistent messages and the other uses transient.
- Connection/queue creation time is included in one run and excluded in the other.
- TTL/overflow, consumers, or queue policies differ.
- Only one run is measured without warm-up or variance analysis.
- `basic.return` occurred or messages were published to the wrong exchange, yet total calls were divided by time.

The goal of this lesson is to **clearly see the per-message wait cost**, not to find an absolute "RabbitMQ max N msg/s" number.

## 10. Classifying Success, Failure, and Indeterminate Outcomes

A program using per-message confirms must handle **at least three outcome groups**:

| Outcome | Signal | What the Application Knows | Appropriate Action |
|---|---|---|---|
| **CONFIRMED** | `waitForConfirmsOrDie` returns normally, routing policy satisfied | Broker confirmed publish | May mark published in outbox per contract |
| **NEGATIVE CONFIRM** | Broker NACK → exception | Broker did not confirm successfully | Retain event, retry with backoff or investigate |
| **UNKNOWN** | Timeout, disconnect, channel closed before confirm | Uncertain whether broker received/stored it | Retain durable source, recover, retry with idempotency |
| **UNROUTABLE** | `basic.return` when `mandatory=true` | No final destination queue | Investigate routing, do not treat ACK as reaching business queue |
| **TOPOLOGY/ACCESS ERROR** | Channel exception, e.g., exchange does not exist | Wrong resource/permission, channel closed | Fix topology/permissions; do not hot-retry endlessly |

### 10.1. Why Does Timeout Not Prove Message Loss?

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant Q as Queue
    P->>B: publish(eventId=E-100)
    B->>Q: Store E-100
    B--xP: Confirm ACK lost over network
    Note over P: waitForConfirmsOrDie timeout
    Note over P: E-100 may already be in queue
    P->>B: Retry E-100 (same eventId)
    B->>Q: May have a second copy of E-100
```

Because of this scenario, **never generate a new `eventId` when retrying the same logical event**; the consumer needs idempotency to recognize duplicates.

### 10.2. Sequence on Exception Inside a Sequential Loop

Business-level example:

```java
for (OutboxEvent event : unsentEvents) {
    try {
        channel.basicPublish(
                event.exchange(),
                event.routingKey(),
                event.properties(),
                event.body());

        channel.waitForConfirmsOrDie(5_000);
        outbox.markPublished(event.id());

    } catch (Exception confirmOrSendFailure) {
        // Simplified: status is unconfirmed,
        // do NOT assume the message never reached RabbitMQ.
        outbox.markUnknown(event.id());
        throw confirmOrSendFailure;
    }
}
```

`OutboxEvent`/`outbox` are illustrative application APIs. **In production**, cleanly separate NACK, timeout, returned message, and channel/connection errors; the example only illustrates the rule of not deleting source data before confirmation.

Notes:

- `waitForConfirmsOrDie` waits on **all** outstanding publishes on the channel, so this example is only safe to correlate per event if **no other thread publishes on the same channel**.
- If a return callback reports no-route, do not mark published in the sense of "reached the business queue" merely due to confirm ACK.
- If the outbox transaction updating `PUBLISHED` fails after a confirm ACK, the relay may republish; the consumer must remain idempotent.
- A channel that dies mid-send/wait must be recreated; never reuse a closed channel.

## 11. Mandatory Returns and Alternate Exchanges

There are two separate questions:

1. Did the broker **confirm processing the publish**? → publisher confirm.
2. Did the message **reach a destination queue after routing**? → `mandatory=true` and return callback, plus topology knowledge.

### 11.1. Confirm ACK Can Still Be NO_ROUTE

Suppose exchange `orders.events` exists, but no binding matches routing key `order.unknown`:

```java
channel.addReturnListener(returned -> {
    System.err.println(
            "RETURN: " + returned.getReplyText()
            + ", key=" + returned.getRoutingKey());
});

channel.confirmSelect();

channel.basicPublish(
        "orders.events",
        "order.unknown",
        true,   // mandatory
        properties,
        body);

channel.waitForConfirmsOrDie(5_000);
```

If the message is ultimately unrouted:

- The broker may send `basic.return` with reason `NO_ROUTE`.
- The broker **can still send a publisher confirm ACK**.
- Under AMQP ordering, `basic.return` is sent **before** the corresponding confirm.
- Therefore, code must handle **two separate signals**, never treating return as a publisher NACK.

### 11.2. What If an Alternate Exchange Exists?

When the primary exchange cannot route the message, an alternate exchange sends it to a parking queue; RabbitMQ considers it **routed** for the `mandatory` flag: the publisher receives no `basic.return`, even though the message is not in the expected business queue.

When you must verify the exact business destination, the application needs topology monitoring and business-contract checks; **no returned message ≠ business consumer processed it**.

### 11.3. Publishing to a Non-Existent Exchange

If the publisher uses a non-existent exchange name, the broker closes the channel with a protocol error (e.g., `404 NOT_FOUND`), not a normal `NO_ROUTE` handled by an AE.

Do not send further messages on the closed channel; fix the topology, open a new channel, and handle indeterminate status for any outstanding publishes.

## 12. Spring AMQP: Waiting Per Publish in RabbitTemplate

Spring AMQP supports publisher confirms via `RabbitTemplate`. Two approaches clarify the difference:

1. **SIMPLE + `RabbitTemplate.invoke(...)`:** holds a scoped channel and calls `waitForConfirmsOrDie` after each message.
2. **CORRELATED + `CorrelationData.getFuture()`:** sends with correlation, then **waits on each message's future** before sending the next.

Do not overlap both configuration styles on one template and assume they share identical semantics.

### 12.1. SIMPLE Confirms with Scoped Operations

Illustrative Spring Boot configuration:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Supply password via SPRING_RABBITMQ_PASSWORD
    publisher-confirm-type: simple
```

Spring `RabbitTemplate.invoke(...)` keeps operations within the scope on **one dedicated channel**. As a result, `waitForConfirmsOrDie` can be called on the exact channel used for the send.

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
public class SynchronousConfirmPublisher {
    private final RabbitTemplate template;

    public SynchronousConfirmPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public boolean publishOneByOne(List<String> bodies) {
        return template.invoke(operations -> {
            for (String body : bodies) {
                // Example assumes queue orders.work already exists.
                operations.convertAndSend("", "orders.work", body);

                // Block after EACH convertAndSend.
                operations.waitForConfirmsOrDie(10_000);
            }
            return true;
        });
    }
}
```

Important points:

- `publisher-confirm-type: simple` fits when you only need to wait for confirms without per-message correlation callbacks.
- `invoke` ensures operations run on a dedicated channel in **the same scope/thread**. Calling `waitForConfirmsOrDie` outside `invoke` does not behave as expected because `RabbitTemplate` uses a channel cache.
- If no-route handling is needed, enable returns and `mandatory`, register callbacks, or use correlated confirms to tie returned messages to the right event.
- For publishing to a specific queue, `convertAndSend("", "orders.work", ...)` uses the default exchange; if the queue does not exist, detect no-route.
- Calling this after **every message** carries the same throughput trade-off as the direct Java client.

### 12.2. CORRELATED Confirms and Waiting on Each Future

Another approach is enabling correlation to identify messages by `eventId`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Sample code:

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.util.UUID;
import java.util.concurrent.TimeUnit;

@Service
public class CorrelatedWaitPublisher {
    private final RabbitTemplate template;

    public CorrelatedWaitPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String payload) throws Exception {
        String eventId = UUID.randomUUID().toString();
        CorrelationData data = new CorrelationData(eventId);

        template.convertAndSend(
                "", "orders.work", payload,
                message -> {
                    message.getMessageProperties()
                            .setMessageId(eventId);
                    return message;
                },
                data);

        // Wait for this message's result before returning to caller.
        CorrelationData.Confirm confirm =
                data.getFuture().get(10, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                    "Publisher NACK: " + confirm.getReason());
        }
        if (data.getReturn() != null) {
            throw new IllegalStateException(
                    "Unroutable: "
                    + data.getReturn().getReplyText());
        }

        // Confirmed per broker and routing policy.
        // Does NOT mean the business consumer ACKed.
    }
}
```

**Warning for business events:** `UUID.randomUUID()` in the example creates an eventId for **a new event**. When republishing **the same logical event** after a timeout, reuse the `eventId` from the outbox—never generate a new ID.

Spring ensures the returned message is populated on `CorrelationData` before the correlated future completes with ACK when return callbacks are configured per the reference, allowing `getReturn()` checks after ACK. With an alternate exchange, the message may enter a parking queue without a return; topology still needs observation.

### 12.3. A Future Means Async, Yet Code Can Still Be Sequential

`getFuture()` is an asynchronous confirm-receiving API. However, if a caller runs:

```java
for (String payload : payloads) {
    publisher.publish(payload); // calls future.get(...) inside
}
```

the publisher **still waits per message** because `future.get` blocks before the loop advances to the next item. An async API signature **does not automatically give an application async throughput**; true streaming requires publishing many messages before waiting, keeping bounded outstanding state, and handling callbacks.

### 12.4. Consumer Acknowledge Mode Is Unrelated to Publisher Confirms

Settings like:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
```

govern the **consumer listener container** and do not replace `publisher-confirm-type`. Spring consumer `AUTO` typically ACKs after the handler finishes successfully; publisher ACK operates in the reverse direction from the broker to the publisher.

## 13. Implications for Thread Pools, HTTP APIs, and Outbox

### 13.1. Blocking Publisher in HTTP Requests

Suppose an API receives 100 requests/s, each emitting three events, with each confirm averaging 20 ms. If the code publishes each event sequentially on the HTTP thread, wait time alone per request is roughly:

```text
3 events × 20 ms/event = 60 ms waiting/request
```

This excludes DB, serialization, API networking, business logic, and p99 tail latency. When the broker slows down, many request threads can block concurrently, raising latency/API timeouts and triggering client retries.

With a 50-thread pool, the maximum concurrent blocking requests also depend on arrival rate and other costs. **Never assume simply adding more HTTP threads solves the problem**, as the broker and database still have limits.

### 13.2. Transactional Outbox Decouples HTTP Contracts from Publisher Confirms

```mermaid
flowchart LR
    API["HTTP Order API"] --> DB[("DB transaction:<br/>order + outbox event")]
    DB --> RESP["Return API response per contract"]
    DB --> RELAY["Outbox relay"]
    RELAY -->|"basicPublish"| B{"RabbitMQ"}
    B -->|"Publisher confirm"| STATE["Update outbox status"]
    B --> Q[("orders.work")]
    Q --> C["Idempotent consumer"]
```

Flow:

1. Write the order and outbox event in **the same DB transaction**.
2. After commit, the API returns according to contract (e.g., `202 Accepted` if processed asynchronously).
3. The relay reads the outbox and publishes with a stable `eventId`.
4. The relay waits for confirm; the record is marked `PUBLISHED` when both confirm and routing policy are satisfied.
5. On timeout/NACK, the relay retains the event and retries with backoff.
6. The consumer deduplicates by `eventId` because retries can produce multiple message copies.

**An outbox does not force a publisher to use async streaming immediately.** A small system can start with a relay sending sequentially per message, then optimize to batch/async when throughput demands it.

### 13.3. Idempotency and Ambiguity When Confirms Are Lost

If the broker receives a message and the ACK is lost, the relay assumes it is unconfirmed. To avoid losing the event, the relay retries. RabbitMQ does not deduplicate by `messageId` by default, so two copies of the same `eventId` may land in the queue.

A consumer can use a unique key:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

When receiving an event, the consumer records the marker and executes business side effects in a transaction. If the key already exists, it skips the side effect and ACKs. This achieves an **idempotent effect**, not a protocol-level "exactly-once" guarantee.

## 14. When to Switch from Sequential to Batch?

Signs:

- High `publisher_confirm_latency_seconds` causes threads to wait frequently.
- Low publisher throughput despite remaining queue/broker capacity.
- Outbox backlog grows because the relay cannot keep pace with arrival rate.
- Adding publisher threads spawns more connections/channels with poor efficiency.
- SLAs require thousands of messages/second with relatively uniform payloads.

### 14.1. Batch Confirm Pattern

```java
channel.confirmSelect();

final int batchSize = 100;
int unconfirmedInBatch = 0;

for (Event event : events) {
    channel.basicPublish(
            event.exchange(),
            event.routingKey(),
            event.properties(),
            event.body());

    unconfirmedInBatch++;

    if (unconfirmedInBatch == batchSize) {
        channel.waitForConfirmsOrDie(10_000);
        unconfirmedInBatch = 0;
    }
}

if (unconfirmedInBatch > 0) {
    channel.waitForConfirmsOrDie(10_000);
}
```

**Pros:** pipelines multiple messages before a wait barrier; often markedly improves throughput, especially over high-latency networks or when durable writes benefit from batching.

**Cons:** when the wait throws an exception for a batch, the application only knows **something failed within the outstanding group**, not which exact messages entered the queue. Therefore:

- Retain batch/ID details in the outbox.
- Do not mark the whole batch `PUBLISHED` on NACK/timeout.
- Retry unverified events per policy.
- Deduplicate at the consumer in case part of the batch was actually received by the broker.
- Handle returned messages via `mandatory` separately when routing is wrong.

### 14.2. How Should Batch Size Be Chosen?

Test levels like `1, 10, 50, 100, 500` in a lab and measure. There is no universal optimal batch size:

- Batch too small → frequent waits, low throughput.
- Batch too large → many events become uncertain simultaneously on timeout.
- Large payloads → memory/network can become the bottleneck.
- Slow broker/quorum → overly large batches can create in-flight bursts.
- Systems needing low per-event latency → large batches delay early items in the batch.

You can apply **count- or time-based batching**, e.g., flushing at 100 messages or 50 ms since the first event, rather than holding low-traffic events indefinitely.

## 15. When to Switch from Sequential to Asynchronous Confirms?

If you need high throughput and precise per-publish classification, use **streaming publisher confirms**:

1. Enable `confirmSelect()`.
2. Before each `basicPublish`, obtain `getNextPublishSeqNo()`.
3. Register `sequence → eventId` in a map **before publishing**.
4. Keep sending within a bounded **outstanding window**.
5. Process ACK/NACK confirm callbacks, accounting for `multiple`.
6. Handle timeouts, channel recovery, and mandatory returns.
7. Maintain durable storage/outbox and retry with idempotency.

```mermaid
flowchart LR
    SEND["Publisher worker"] -->|"Send E1,E2,E3..."| B{"RabbitMQ"}
    SEND --> MAP["Pending map<br/>seq → eventId"]
    B -->|"ACK/NACK callbacks"| MAP
    MAP --> DONE["Update outbox / metrics"]
    MAP --> SLOT["Release outstanding slots"]
    SLOT --> SEND
```

Streaming frees the publisher thread from calling `waitForConfirmsOrDie` per message, at the cost of higher correctness requirements:

- `multiple=true` callbacks must settle all outstanding seqs ≤ tag.
- `multiple=false` settles only one seq.
- The map is scoped to the **channel**; do not use system-wide seqs.
- Keep callbacks short; do not block I/O or perform complex publishes/RPCs on the callback thread.
- On channel loss, sequence numbers on the new channel must never merge with the old generation.
- Bound outstanding state by **count and bytes** to prevent unbounded memory growth.

### 15.1. Window and Throughput Model

If a producer keeps at most `W` unconfirmed messages with average latency `L`:

\[
\text{Window-bound throughput}
\lesssim \frac{W}{L}
\]

For example, with `L=20 ms`, `W=1` gives ~50 msg/s; `W=100` theoretically allows 5,000 msg/s **if broker, network, disk, and application keep up**.

Increasing `W` excessively raises memory/pending state, leaving too many events with ambiguous outcomes during network failures. Choose `W` based on `p95/p99` confirm latency, message size, throughput, memory, and SLOs.

### 15.2. Do Not Multiply Channels Indefinitely to "Outrun Waiting"

One workaround for sequential waits is running many publisher threads/channels in parallel. This **can increase aggregate throughput** over one thread, but incurs costs:

- More channels/connections and callback/worker threads.
- Extra broker workload and fair-scheduling overhead.
- Harder to preserve publish ordering across the source.
- If excessive concurrency overloads the broker, confirm latency rises and gains vanish.
- Each channel must still avoid **uncoordinated concurrent publishes from multiple threads**.

For high throughput, **batching and async streaming with a bounded window** are usually more effective than spawning endless blocking workers.

## 16. Methodical Performance Measurement

### 16.1. Publisher Metrics

| Metric | Purpose |
|---|---|
| `publisher_publish_attempts_total` | Publish call count, distinct from logical events |
| `publisher_confirms_acked_total` | Publishes ACKed by broker |
| `publisher_confirms_nacked_total` | Publishes NACKed |
| `publisher_returns_total` | Messages with no destination queue when mandatory |
| `publisher_confirm_latency_seconds` | Histogram p50/p95/p99 confirm wait time |
| `publisher_confirm_wait_timeout_total` | Waits exceeding deadline |
| `publisher_messages_per_second` | Actual throughput, noting the strategy used |
| `publisher_outstanding_count` | 1 when sequential, potentially larger for batch/async |
| `outbox_pending_count` | Events in durable storage not yet confirmed published |
| `publisher_channel_recovery_total` | Channel close/recreation frequency |
| `broker_blocked_connection_total` | Related broker flow control/alarm signals |

Do not attach individual `eventId` or `messageId` values as metric labels due to high cardinality; put them in logs/traces with proper access controls and retention.

### 16.2. RabbitMQ Metrics

Monitor simultaneously:

- Queue Ready and Unacked, message publish/deliver/ack rates.
- Publisher confirm rate and latency if exported.
- Free disk space, memory alarms, connection blocking/flow.
- Queue type (classic/quorum), durability, replica count/quorum health.
- Connection/channel count, network traffic, and broker CPU.
- DLQ/parking queue backlog when messages are returned or rejected by consumers.
- Topology bindings, vhost, and resource permissions.

If queue Ready grows while publisher confirm ACKs remain steady, the bottleneck may be **slow consumer processing**, not publishing. If confirms slow down and disk alarms appear, investigate the broker before adding more producers.

### 16.3. Fair Benchmark Checklist

An experiment should hold constant:

1. RabbitMQ/server version.
2. Queue type, durability, and replication factor.
3. Message delivery mode setting.
4. Payload size and properties.
5. Number of producer channels/threads.
6. Local/remote connection, TLS, and network latency.
7. Broker load before/during the test and whether consumers run.
8. Message count, warm-up, test order, and repetition count.
9. Timeout policy, mandatory returns, and NACK count.
10. Throughput calculation: **confirmed messages/s**, not just **calls to `basicPublish`/s**.

When NACKs/timeouts/returns occur, report error counts and timings separately; never divide total send attempts by elapsed time and label it "successful throughput."

### 16.4. Logging and Measurement Overhead Notes

Logging every message can skew benchmarks because console I/O and synchronized output consume significant time. In labs, log summaries only or sample sparingly. If per-message tracing is enabled, measure trace overhead too.

**Never benchmark by forcefully killing a production broker or filling real disks.** Fault experiments must run on an isolated lab with dedicated quotas.

## 17. Common Pitfalls When Waiting Per Message

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `waitForConfirmsOrDie` reports channel not in confirm mode | Forgot `confirmSelect()` on active channel | Enable confirms before publishing on **that channel** |
| Publisher reaches only tens of msg/s despite idle CPU | Every message waits for network/persistence latency | Measure confirm latency; use batch/async if needed |
| Publisher ACKed, yet business queue has no messages | No-route (`mandatory=false`), AE parking, consumer already ACKed, TTL/overflow | Enable returns/mandatory, inspect queues and topology |
| Publisher times out, yet queue contains message | ACK arrived late or was lost | Mark UNKNOWN, retry with idempotency |
| `basicPublish` throws no error, yet exchange name is wrong | Broker sends protocol error asynchronously and closes channel | Handle channel shutdown, fix exchange, reconcile outstanding |
| Batch wait throws exception, unclear which message failed | Shared wait across multiple messages | Use per-message confirm or async sequence map + outbox |
| Spring `waitForConfirmsOrDie` used outside `invoke` | `RabbitTemplate` caches channels, different scopes | Wrap in `template.invoke(...)` |
| Spring never resolves confirm future | `publisher-confirm-type: correlated` missing or wrong factory config | Verify connection factory and correlation |
| Code marks sent right after `basicPublish` | Confused send call with broker ACK | Mark after confirm and routing policy checks |
| Very low timeout followed by rapid retries | Timeouts cause frequent UNKNOWNs, increasing duplicates | Base deadline on p99, backoff, outbox |
| Adding many publisher threads slows broker further | Excessive concurrency, disk/quorum bottleneck | Use bounded concurrency/window, measure broker |
| Publisher confirm ACK interpreted as consumer completion | Confused confirmation scope | Track business results/consumer ACK per contract |
| Normal confirms, yet downstream backlog grows | Consumers cannot keep up | Monitor Ready, ACK rate, prefetch, DB/API latency |
| Per-message wait hangs during shutdown | No deadline or shutdown procedure | Use timeout, stop intake, keep outbox pending |

### 17.1. What Timeout Duration Should Be Chosen?

No single number fits all environments. The `5,000 ms` timeout in code is a **lab parameter**. Choose based on:

- p95/p99 confirm latency under high load.
- Network/cross-region latency.
- Queue type, durability, and quorum health.
- Disk pressure, broker alarms, and failover expectations.
- Outbox relay SLA and tolerable event backlog.

Too low a timeout turns valid but slow confirms into frequent UNKNOWN states. Too high a timeout blocks publishers longer and delays recovery.

### 17.2. Distinguishing Business Condition Failures

A confirmed publish can still cause schema or business-rule errors in the consumer. Handle these via consumer error handling, retry/DLX/DLQ, idempotency, and event/result contracts — **never handle consumer failures by having the publisher resend**.

### 17.3. Do Not Combine Transactional Channels with Confirm Mode

RabbitMQ AMQP 0.9.1 provides transactional channels with `tx.select`/`tx.commit`, which carry significant overhead. A channel in transaction mode cannot simultaneously be in confirm mode. When the goal is "broker received/stored publish," publisher confirms are usually the better fit; for DB + publish atomicity, transactional outbox solves atomicity between DB and broker at the architectural layer.

## 18. Exercises and Knowledge Checks

### Exercise A — Latency Prediction

A publisher sends 800 messages; each confirm takes 15 ms on average, ignoring preparation overhead.

1. Estimate the sequential throughput of one worker.
2. Estimate the total time to send 800 messages.
3. With batch size 20 and 20 ms per batch confirm wait, what is the approximate modeled time?
4. With five sequential publisher channels, why is 5x throughput not guaranteed?

**Check Answer:** ~`66.7 msg/s`; ~`12 seconds`; 40 batch waits × 20 ms = `0.8 seconds` **plus send and processing overhead**. Five channels can still be bottlenecked by broker, disk, network, and downstream.

### Exercise B — Distinguishing ACK and RETURN

A publisher sends `order.unknown` to `orders.events` with `mandatory=true`. The broker finds no destination queue and no valid AE.

1. Can the publisher receive `basic.return`?
2. Can the publisher still receive a confirm ACK?
3. If `waitForConfirmsOrDie` returns normally, should the event be marked as delivered to the business queue?
4. If a fanout AE is attached to a parking queue, how does `basic.return` behavior change?

**Hint:** it may RETURN then ACK; if the AE routes successfully, there is no RETURN, yet the message sits in the parking queue rather than the intended business queue.

### Exercise C — Explaining Timeouts

A send of `E-101` times out, yet the consumer later sees `E-101` in the queue.

1. Did the broker "duplicate" it due to routing?
2. Why did the publisher not know the outcome at timeout?
3. If the relay retries with the same `eventId`, what mechanism does the consumer need?
4. What state should the outbox record remain in until a retry decision is made?

### Exercise D — Fixing Broken Code

What is wrong with the following snippet?

```java
for (Event e : events) {
    channel.basicPublish(
            e.exchange(), e.routingKey(), e.properties(), e.body());
    outbox.markPublished(e.id());   // timing bug
}
channel.confirmSelect();            // enabled too late
channel.waitForConfirmsOrDie(5000);
```

**Answer:** enable confirms **before publishing**, and never mark the outbox published right after calling `basicPublish`. For a per-message strategy, wait after **each** publish before processing the outcome. If switching to batching, correlate batch outcomes and preserve source data on timeout/NACK.

### Exercise E — Benchmark

1. Run the Java lab with `MESSAGE_COUNT=200`, `BATCH_SIZE=50`.
2. Try increasing payload from `event-N` to 4 KiB and 64 KiB.
3. Run three trials per scenario; swap sequential/batch execution order between runs if you split the code.
4. Record elapsed time, throughput, confirm latency, and broker CPU/disk.
5. Draw conclusions about pipelining efficiency **on the measured environment**, without generalizing to a universal constant.

### Exercise F — Choosing a Solution

Choose between sequential, batch, and async streaming for three scenarios:

| Scenario | Suggested Direction |
|---|---|
| Admin script emitting 10 events/month | Simple sequential confirm |
| Outbox relay handling thousands of events/minute | Batch or async depending on confirm latency and correlation needs |
| Pipeline at tens of thousands of events/s with strict SLA | Streaming confirms + bounded window + idempotency |

Explain how you would also handle broker NACKs, timeouts, and RETURNed messages.

### Exercise G — Distinguishing Guarantees

Ask three questions about a confirm ACK:

1. Does it guarantee the publisher will not have to retry if the process crashes after ACK but before writing outbox state?
2. Does it guarantee the message reached a **specific queue** when an AE is present?
3. Does it guarantee the consumer committed its business transaction?

All three answers are **not automatically yes**. Each requirement needs additional design beyond publisher confirms.

## 19. Per-Message Confirms Implementation Checklist

- [ ] Publisher channel enables `confirmSelect` before the first publish.
- [ ] Each send carries a valid `eventId`/`messageId`, stable across retries.
- [ ] Code waits on `waitForConfirmsOrDie(timeout)` or equivalent future **after each publish** when choosing sequential.
- [ ] No other thread publishes on the same channel to break the single-outstanding assumption.
- [ ] NACK, timeout, channel close, and connection failure are handled explicitly.
- [ ] Timeouts are treated as **UNKNOWN**, never assuming the message was lost.
- [ ] An outbox/durable source exists when messages follow a business commit.
- [ ] Consumers implement idempotency to tolerate retries after lost confirms.
- [ ] When routing verification is required, `mandatory=true` and an appropriate return callback are enabled.
- [ ] Publisher ACK, `basic.return`, and consumer ACK are clearly separated.
- [ ] Actual p50/p95/p99 confirm latency and throughput have been measured.
- [ ] Rate limiting exists and unbounded growth of channels/threads is avoided.
- [ ] When throughput becomes insufficient, a plan exists to migrate to batch/async with a pending window.
- [ ] Java client `waitForConfirmsOrDie` is never called on a channel not in confirm mode.
- [ ] Spring `waitForConfirmsOrDie` runs inside `RabbitTemplate.invoke` or uses properly correlated futures.
- [ ] Queues/bindings, durability, queue type, and publish properties are verified.
- [ ] Benchmarks or intentional disconnects are never executed against a production broker.
- [ ] Metrics/logs exclude PII and high-cardinality `eventId` labels.
- [ ] On shutdown, outbox state for `UNKNOWN`/`PENDING` items is preserved.
- [ ] Runbooks exist for DLQ investigation, replay, consumer lag, and resource alarms.

## 20. Summary and References

**Five key conclusions:**

1. **Waiting for confirm after each message is the easiest way** to know whether the just-sent publish was confirmed by the broker. `waitForConfirmsOrDie` is a synchronous wait over asynchronous AMQP responses.
2. **Throughput is bounded by the send–wait cycle:** with one outstanding publish and confirm latency `L`, one worker's throughput is roughly `1/L` before other overheads.
3. **Waiting per message does not upgrade business correctness to exactly-once.** Timeouts remain ambiguous; ACK is not consumer ACK and does not prove arrival in the right business queue if unrouted/AE-routed.
4. **Batch and streaming confirms reduce repeated waits**, but introduce more complex pending event management and recovery. No single strategy is optimal for every workload.
5. **Outbox, idempotency, mandatory returns, and broker observability** fill the remaining guarantee gaps between DB, publisher, queue, and consumer.

Official and tool documentation for reference:

1. [RabbitMQ Tutorial #7 — Reliable Publishing with Publisher Confirms (Java)](https://www.rabbitmq.com/tutorials/tutorial-seven-java): three ways to handle confirms, per-message `waitForConfirmsOrDie`, batch, and async.
2. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK conditions, durable messages, ordering, returns, and publisher data safety.
3. [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publishing strategies, streaming confirms, mandatory returns, flow control, and exchange errors.
4. [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): reconnects, publish retries, and duplicate risk.
5. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum replication and performance/durability trade-offs.
6. [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): queue overflow and publisher NACK impact when full.
7. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channels, confirm mode, callbacks, thread safety, and recovery.
8. [RabbitMQ Java Client on Maven Central](https://central.sonatype.com/artifact/com.rabbitmq/amqp-client/5.36.0): illustrative dependency used in the lab.
9. [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): scoped `RabbitTemplate.invoke`, SIMPLE/CORRELATED confirms, returns, and `CorrelationData.getFuture()`.
10. [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): connection/channel caching and publisher channel lifecycle.

Understanding both **the reliability gained from per-message publisher confirm waits** and **the throughput trade-off** lets you choose the right approach for your actual workload: keep sequential for simple flows, switch to batch/streaming when scaling, and always preserve critical events whenever broker confirmation remains uncertain.
