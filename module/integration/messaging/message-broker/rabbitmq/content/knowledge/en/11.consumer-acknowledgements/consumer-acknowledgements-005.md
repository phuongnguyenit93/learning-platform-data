# The `multiple` Parameter and Cumulative Acknowledgement Risks in Parallel Processing

Suppose `Order Consumer` receives four deliveries on a single RabbitMQ channel: tag 1 takes 3 seconds to write to the database, while tags 2, 3, and 4 take only a few milliseconds. When the worker finishes processing tag 4, a developer calls `channel.basicAck(4, true)` to "quickly ack the whole batch." **The broker may treat tag 1 as processed as well**, even though tag 1's transaction has not finished yet. If tag 1's worker later fails, there is no longer an unacked delivery for RabbitMQ to redeliver automatically.

This lesson belongs to the **Consumer Acknowledgements** chapter of the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module. The direct topic is **the `multiple` parameter and cumulative acknowledgement risks in parallel processing** in AMQP 0-9-1. We will analyze the `basicAck`/`basicNack` mechanism, ack timing, `deliveryTag`, channels, prefetch, and worker pools, and then implement safe examples with **RabbitMQ Java Client** and **Spring AMQP**. This knowledge connects with publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Accurately explain `multiple=false` and `multiple=true` on `basicAck`.
2. Predict **which deliveries** will be acked when passing a delivery tag with `multiple=true`.
3. Identify **premature ack**, **double-ack**, and **`PRECONDITION_FAILED - unknown delivery tag`** errors in multithreaded systems.
4. Distinguish consumer tags, publisher confirm sequence numbers, and business event IDs.
5. Apply `basicAck(tag, false)` for tasks that complete out of order.
6. Know the prerequisites for an **ack coordinator** to use cumulative ACK safely.
7. Verify with labs and monitor `messages_unacknowledged`, redeliveries, and retry/DLQ.

## 2. Recap: What Does Consumer Ack Confirm?

In **manual acknowledgement** (`autoAck=false`), RabbitMQ delivers messages from a queue to a consumer and assigns a **`deliveryTag`** on the consuming channel. When the consumer sends a valid `basicAck` and the broker processes the command, the delivery is considered acknowledged. The broker no longer needs to keep that delivery waiting for an ack from the consumer, and does not check on its own whether the database or downstream system finished the work.

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ broker
    participant C as Consumer / Channel A
    participant DB as Database
    B->>C: basic.deliver(tag=1)
    B->>C: basic.deliver(tag=2)
    C->>DB: Process tag=1, tag=2
    DB-->>C: Business result
    C->>B: basic.ack(deliveryTag, multiple)
    Note over B: Processes ACK scoped to Channel A
~~~

**ACK is not publisher confirm.** Publisher confirm travels **broker → publisher** to report the publish result. Consumer ACK travels **consumer → broker** to finish a delivery. Neither mechanism guarantees on its own that business logic executes exactly once.

### AMQP Java Client Syntax

~~~java
channel.basicAck(long deliveryTag, boolean multiple);
channel.basicNack(long deliveryTag, boolean multiple, boolean requeue);
channel.basicReject(long deliveryTag, boolean requeue);
~~~

`basicReject` applies only to a single delivery; `basicNack` supports `multiple` while also requiring a `requeue` decision. Do not confuse **cumulative ACK** with **cumulative NACK**.

## 3. `multiple=false` and `multiple=true`: Exact Rules

On the **same consuming channel**:

- `basicAck(tag, false)`: acknowledges **one unacked delivery** whose `deliveryTag=tag`.
- `basicAck(tag, true)`: acknowledges **all still-unacked deliveries whose deliveryTag is less than or equal to `tag`** on that channel.

`multiple=true` means **cumulative acknowledgement**: one command can acknowledge a range of previously delivered tags **without checking** whether workers actually completed those tasks.

| Unacked deliveries on Channel A | Command | Deliveries acknowledged | Still unacked |
| --- | --- | --- | --- |
| 1, 2, 3, 4 | `basicAck(3, false)` | 3 | 1, 2, 4 |
| 1, 2, 3, 4 | `basicAck(3, true)` | **1, 2, 3** | 4 |
| 1, 2, 3, 4 | `basicAck(4, true)` | **1, 2, 3, 4** | None |
| 1, 2, 3, 4 | `basicAck(2, false)` then `basicAck(4, true)` | First: 2; second: **1, 3, 4** | None |

The rows simulate **independent scenarios**, each starting from the same unacked state 1–4. The last row illustrates that a cumulative ACK **does not need to re-ack tag 2 which was already acknowledged**, yet still acknowledges older outstanding tags like tag 1.

~~~mermaid
flowchart LR
    subgraph A["Channel A: before basicAck(3, true)"]
        T1["Tag 1<br/>UNACKED"]
        T2["Tag 2<br/>UNACKED"]
        T3["Tag 3<br/>UNACKED"]
        T4["Tag 4<br/>UNACKED"]
    end
    T1 -->|"≤ 3"| ACK["ACKed"]
    T2 -->|"≤ 3"| ACK
    T3 -->|"≤ 3"| ACK
    T4 -->|"> 3"| WAIT["Remains UNACKED"]
~~~

### What Does `multiple` Not Mean?

`multiple=true` **does not** mean "ack multiple pending messages in the same queue regardless of channel," nor does it mean "ack messages that workers have finished processing." RabbitMQ only sees the **channel's outstanding delivery tags**, not the transaction state inside the Java program.

Another consumer using **Channel B** might also hold `deliveryTag=1`; `basicAck(3,true)` on Channel A **has no effect** on deliveries on Channel B.

## 4. Delivery Tag Belongs to the Channel, Not the Business Message

A queue can be read by multiple consumers. RabbitMQ assigns tags per **channel delivering the messages**, and tags increment according to the delivery sequence on that channel. It is an identifier for acking/nacking **one delivery**, not a durable message ID.

~~~mermaid
flowchart LR
    Q[("payments.q")] -->|"deliveryTag=1"| A["Channel A / Worker A"]
    Q -->|"deliveryTag=1"| B["Channel B / Worker B"]
    A -.->|"basicAck(1,false)"| BR["RabbitMQ broker"]
    B -.->|"basicAck(1,false)"| BR
~~~

| Identifier | Scope | Used for what? |
| --- | --- | --- |
| **Consumer delivery tag** | One consuming channel | `basicAck`, `basicNack`, `basicReject` |
| **Publisher confirm sequence number** | One publishing channel when confirm mode is enabled | Matching broker ACK/NACK to a publish |
| **AMQP `messageId`** | Property supplied by publisher/application | Tracing messages if agreed by convention |
| **Business `eventId`** | Per event contract, can stay constant across retries | Idempotency and audit |
| **Consumer tag** | Consumer registration/subscription on channel | Identifying consumer, never used instead of delivery tag |

**Do not store delivery tags in the database to ack on a later restart.** When the old channel closes, unacked messages can be redelivered with **new tags belonging to the new channel**. A consumer may only ack tags actually received on its current channel.

### When Acking on the Wrong Channel or Re-Acking a Tag

RabbitMQ may return the protocol error **`PRECONDITION_FAILED - unknown delivery tag`**, close the affected channel, and cause the remaining unacked deliveries to be put back for redelivery. If using a worker pool, the impact is not isolated to one task and can trigger redelivery of many messages.

## 5. Risk #1: Out-of-Order Completion with Cumulative ACK

Suppose the broker delivers four messages in order tags 1 → 2 → 3 → 4 on Channel A. The consumer dispatches them to four parallel workers.

| Delivery tag | Task | Simulated duration | Completion order |
| --- | --- | --- | --- |
| 1 | Update payment in DB | 3,000 ms | **Last** |
| 2 | Write audit | 50 ms | First |
| 3 | Normalize data | 120 ms | Second |
| 4 | Create notification job | 150 ms | Third |

~~~mermaid
flowchart LR
    A["Channel A delivers tags 1, 2, 3, 4"] --> W1["Worker 1<br/>DB still processing"]
    A --> W2["Worker 2<br/>Finished"]
    A --> W3["Worker 3<br/>Finished"]
    A --> W4["Worker 4<br/>Finished"]
    W1 -.-> N["Tag 1 not yet eligible for ACK"]
    W2 --> C["Completion order: 2 → 3 → 4 → 1"]
    W3 --> C
    W4 --> C
~~~

When the worker handling tag 4 finishes, **tag 1 is still unfinished**. If the code calls:

~~~java
channel.basicAck(4, true); // DANGEROUS if tag 1 is still running.
~~~

RabbitMQ can consider **tags 1, 2, 3, and 4 all acked** on the channel, regardless of tag 1's worker not having committed to the database. If tag 1 fails afterward, the broker **has no reason to redeliver** an already acked delivery, resulting in lost work.

### Comparing the Two ACK Approaches

| Moment | Wrong: `multiple=true` on just-finished tag | Safe: `multiple=false` |
| --- | --- | --- |
| Tag 2 done, tag 1 still running | `basicAck(2,true)` can also ACK 1 | `basicAck(2,false)` ACKs only 2 |
| Tag 3 done | `basicAck(3,true)` keeps ACKing remaining lower tags | `basicAck(3,false)` ACKs only 3 |
| Tag 4 done | `basicAck(4,true)` does not prove prior tags committed | `basicAck(4,false)` ACKs only 4 |
| Tag 1 actually finishes | Message may already have been ACKed too early | `basicAck(1,false)` finally ACKs 1 |

**Conclusion:** With asynchronous processing that completes out of order, `basicAck(tag, false)` is usually the default whose correctness is easiest to prove.

## 6. Risk #2: Two Workers Sending Cumulative ACKs Cause Double-Ack

Even when all workers succeed, using `multiple=true` from multiple threads can create **overlapping ACKs**.

For example, a channel delivered tags 1–4:

~~~text
Worker A: finishes tag 4 -> basicAck(4, true)
Worker B: finishes tag 3 -> basicAck(3, true)

If broker receives basicAck(4, true) first:
  outstanding deliveries 1..4 are acknowledged.

Then basicAck(3, true) no longer has a valid delivery tag 3
to acknowledge; broker may close the channel with unknown delivery tag.
~~~

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant C as Worker B
    participant B as RabbitMQ
    A->>B: basicAck(4, multiple=true)
    Note over B: ACKs outstanding tags 1..4
    C->>B: basicAck(3, multiple=true)
    B-->>C: PRECONDITION_FAILED / channel closed
    Note over A,C: Other deliveries on channel may be affected
~~~

The risk is not just **wrong timing** but also **overlapping ACK ranges**. One thread seeing tag 4 finish does not know which tags another thread already ACKed/nacked beforehand.

### Even `multiple=false` Needs Discipline

`basicAck(tag,false)` prevents unintentionally acknowledging other tags, yet **does not permit double-acking the same tag**, acking on the wrong channel, or uncoordinated concurrent use of one Java Client `Channel`.

Therefore, two independent rules are needed:

1. **Scope rule:** only ACK completed deliveries; prefer `multiple=false`.
2. **Ownership rule:** only **one coordinating execution lane** may decide and issue ACK/NACK for each delivery/channel.

## 7. `multiple` on ACK and NACK: Same Scope, Different Purpose

`basicNack(tag, multiple, requeue)` also takes the `multiple` parameter, but instead of ACKing, it **rejects** one or more deliveries.

| Command | Scope | What broker can do after processing |
| --- | --- | --- |
| `basicAck(5,false)` | Exactly tag 5 | Finish delivery 5 |
| `basicAck(5,true)` | Outstanding tags ≤ 5 | Finish the whole range |
| `basicNack(5,false,true)` | Exactly tag 5 | Requeue 5 for redelivery |
| `basicNack(5,true,true)` | Outstanding tags ≤ 5 | Requeue all in range |
| `basicNack(5,false,false)` | Exactly tag 5 | Do not requeue; may dead-letter |
| `basicNack(5,true,false)` | Outstanding tags ≤ 5 | Do not requeue multiple deliveries; may dead-letter or drop |
| `basicReject(5,false)` | Exactly tag 5 | Reject without requeue; no `multiple` |

**Trap:** a worker failing on tag 5 that calls `basicNack(5,true,false)` can **dead-letter unfinished deliveries 1–4 as well**. The system then loses progress, triggers unnecessary retries/DLQ traffic, and complicates investigation.

### Do Not Equate Requeue with Delayed Retry

`basicNack(tag,false,true)` asks the broker to return the message to the queue. If the failure persists, the consumer can receive it again immediately, creating a **requeue loop**. For transient failures, use a bounded retry strategy with backoff and appropriate DLX/DLQ, rather than an infinite hot nack/requeue loop.

### Dead-Lettering Requires Dedicated Topology

`nack(requeue=false)` does not guarantee messages land in a DLQ. The source queue must have a DLX configuration (or appropriate mechanism) and that exchange must be routable to a destination queue; dead-letter path reliability depends on queue type and RabbitMQ configuration.

## 8. One Queue, Multiple Consumers vs One Channel, Multiple Workers

Distinguish two forms of concurrency:

~~~mermaid
flowchart TB
    Q[("payments.q")] --> A["Consumer A<br/>Channel A"]
    Q --> B["Consumer B<br/>Channel B"]
    A --> A1["A1: processes tag=1"]
    A --> A2["A2: processes tag=2"]
    B --> B1["B1: processes tag=1"]
    B --> B2["B2: processes tag=2"]
~~~

- **Multiple consumers on multiple channels:** each channel has its own tag space. `basicAck(2,true)` on Channel A does not ack Channel B's tags 1–2.
- **One consumer/channel dispatching to multiple workers:** workers process concurrently, yet delivery tags all belong to **Channel A**. Cumulative ACK can affect another worker's tasks.
- **Multiple consumers on one channel:** still share that channel's delivery tag space, making cumulative ACK even less safe without knowing the state of **every delivery** on that channel.

**Queue names and consumer tags do not define cumulative ACK scope.** The **consuming channel** itself is the boundary.

### Why Is `prefetch=1` Usually Easier to Reason About?

If a channel has a single consumer, does not offload work to background threads, and uses `prefetch=1`, there is normally only one unacked delivery during processing. The risk of accidental cumulative ack is smaller, yet using `multiple=true` is still unnecessary; **`false` is clearer**.

When increasing `prefetch`, outstanding deliveries can grow. In RabbitMQ, `basicQos(n)` in common usage is interpreted per consumer; pay attention to the `global` flag, broker version, and consumer type when designing limits. **Prefetch does not guarantee task completion order**.

## 9. When Can Cumulative ACK Be Reasonable?

`basicAck(tag,true)` is not inherently "wrong." It is useful when **the consumer knows for sure that every outstanding delivery with tag ≤ `tag` is eligible for ACK**.

Two patterns to consider:

1. **Sequential processing of a batch** on the same channel: only after every delivery in the range succeeds do you send a cumulative ACK.
2. **Ack coordinator using a contiguous watermark**: workers execute in parallel, while **a single coordinator** issues ACKs for the **contiguous succeeded prefix** starting from the lowest unacked tag.

### Sequential Batch Example

~~~text
Receive tags: 1, 2, 3, 4
Process successfully: 1, 2, 3, 4
Commit required business changes
basicAck(4, true)

Safe only when no delivery ≤ 4 remains unfinished
within that channel's scope.
~~~

When one message in the batch fails, you cannot cumulatively ACK up to a higher tag as if the entire batch succeeded. There must be a strategy for the failed item, rollback/coordination, and precise ACK/NACK issuance.

### Saving Frames Is Not Always Worth the Complexity

Batch ACKing can reduce AMQP frame count, yet the benefit depends on throughput, network, batching, queues, and libraries. For most business systems, **clarity and correctness of `basicAck(tag,false)`** outweigh saving a few frames; optimize only after real measurement.

## 10. Contiguous Watermark Algorithm: Conditions for Safe Cumulative ACK

Suppose a **fresh** channel has a tracker watching **every delivery from tag 1 onward**, with no ACK/NACK issued elsewhere, and **every delivery is only ACKed upon success**. Workers report results back to a single coordinator.

~~~text
Delivery tags:              1   2   3   4   5
Business completed:         x   ✓   ✓   x   ✓
Can cumulatively ACK to:    none yet (tag 1 unfinished)

After tag 1 finishes:
Business completed:         ✓   ✓   ✓   x   ✓
Can cumulatively ACK to:    3

After tag 4 finishes:
Business completed:         ✓   ✓   ✓   ✓   ✓
Can cumulatively ACK to:    5
~~~

The coordinating thread can maintain a `Set<Long>` of tags **that succeeded** but are not yet inside the contiguous ACK prefix:

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.util.HashSet;
import java.util.Set;

// Call from a single coordinating thread; assumes tracker starts
// before the first delivery on a NEW channel (tags starting from 1).
final class PrefixAckCoordinator {
    private final Channel channel;
    private final Set<Long> completed = new HashSet<>();
    private long acknowledgedThrough = 0;

    PrefixAckCoordinator(Channel channel) {
        this.channel = channel;
    }

    void onProcessedSuccessfully(long tag) throws IOException {
        if (tag <= acknowledgedThrough) {
            throw new IllegalStateException("Already acknowledged: " + tag);
        }
        completed.add(tag);

        long contiguous = acknowledgedThrough;
        while (completed.contains(contiguous + 1)) {
            contiguous++;
        }
        if (contiguous > acknowledgedThrough) {
            // Issue from one thread only; all tags in the prefix
            // must be confirmed as processed successfully.
            channel.basicAck(contiguous, true);
            for (long t = acknowledgedThrough + 1; t <= contiguous; t++) {
                completed.remove(t);
            }
            acknowledgedThrough = contiguous;
        }
    }
}
~~~

**This is an algorithmic model for learning, not a production ack-coordinator library**. It assumes:

- A new channel with tags incrementing sequentially from 1; the tracker misses no deliveries on the channel.
- No other worker calls `basicAck`/`basicNack` on the channel; the coordinator is the sole ACK decider.
- No NACK/requeue, retries, or earlier skipped/dropped deliveries in the range. If those exist, you must track **settled** tags with a more sophisticated model; do not reuse this code verbatim.
- If ACK fails or the connection closes, **never carry the old channel's coordinator state to a new channel**. The broker can redeliver; handle via eventId/idempotency and recreate the tracker for the new channel.
- Channel operations must obey RabbitMQ Java Client concurrency rules; the coordinator is the only thread issuing ACKs on that channel.
- The `completed` set can grow if a low tag gets "stuck" for a long time; timeout/backpressure and failure handling are needed, otherwise saving frames trades off into memory risk.

**The safe watermark is the watermark of completed business work, not the highest delivery tag recently seen.**

## 11. Default Choice: Individual ACK When Each Worker Finishes

With a worker pool completing out of order, the simpler approach is:

~~~java
// Worker finished tag 4 while tag 1 is still busy:
channel.basicAck(4, false); // Only tag 4 is acknowledged.

// Worker for tag 2 completed:
channel.basicAck(2, false); // Only tag 2.

// Worker for tag 1 finished and committed DB:
channel.basicAck(1, false); // Only tag 1.
~~~

The snippet illustrates **the order of ACK decisions**, not a recommendation for multiple workers to touch a shared `Channel` directly. In a real application, **funnel ACK/NACK requests through a coordinating lane** to avoid contention and guarantee **each delivery is settled only once**.

### Two Independent Conditions Must Hold

1. **Business work is complete:** the worker committed the transaction or persisted follow-up work per contract, or verified this is an already-processed duplicate.
2. **Safe ACK coordination:** uses the right consuming channel, tag is still outstanding, never ACKed/NACKed before, and affects no other deliveries.

Satisfying only the first condition while letting multiple threads call `multiple=true` remains risky. Satisfying only the second while acking before commit is also risky.

## 12. Java Client: Parallel Consumer with a Single ACK Lane

This example uses **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`) and Java 11+. The goal is to **allow workers to process out of order**, while all ACKs/NACKs pass through **a single-threaded `ExecutorService`** using **`multiple=false`**.

Assume RabbitMQ at `localhost:5672`, vhost `ack-lab` already created, and a user with declare/consume permissions. The lab declares a **durable queue** and **fanout DLX + DLQ** so invalid-data messages have an inspection destination.

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;

public final class SafeParallelAckConsumer {
    private static final String QUEUE = "lab.multiple.work.q";
    private static final String DLX = "lab.multiple.dlx";
    private static final String DLQ = "lab.multiple.dlq";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("ack-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(DLX, "fanout", true);
            channel.queueDeclare(DLQ, true, false, false, null);
            channel.queueBind(DLQ, DLX, "");
            channel.queueDeclare(
                QUEUE, true, false, false,
                Map.of("x-dead-letter-exchange", DLX));
            channel.basicQos(8);

            ExecutorService workers = Executors.newFixedThreadPool(4);
            ExecutorService ackLane = Executors.newSingleThreadExecutor();
            try {
                DeliverCallback callback = (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope().getDeliveryTag();
                    String payload = new String(
                        delivery.getBody(), StandardCharsets.UTF_8);

                    try {
                        workers.execute(() -> {
                            boolean success;
                            try {
                                processBusiness(payload);
                                success = true;
                            } catch (Exception businessError) {
                                System.err.println(
                                    "Processing failed for tag=" + tag
                                    + ": " + businessError);
                                success = false;
                            }

                            final boolean completed = success;
                            // Worker never touches channel directly.
                            ackLane.execute(() -> {
                                try {
                                    if (completed) {
                                        channel.basicAck(tag, false);
                                    } else {
                                        // Lab: errors go to DLX/DLQ;
                                        // production must classify retries.
                                        channel.basicNack(tag, false, false);
                                    }
                                } catch (IOException ackError) {
                                    System.err.println(
                                        "ACK/NACK uncertain: " + ackError);
                                }
                            });
                        });
                    } catch (RejectedExecutionException stopping) {
                        // Shutting down: do not ACK unprocessed delivery.
                        // Closing channel lets broker handle unacked.
                        System.err.println("Not accepted, tag=" + tag);
                    }
                };

                String consumerTag = channel.basicConsume(
                    QUEUE, false, callback, tag -> { });
                System.out.println("Press Enter to stop lab...");
                System.in.read();
                channel.basicCancel(consumerTag);
            } finally {
                workers.shutdown();
                workers.awaitTermination(30, TimeUnit.SECONDS);
                ackLane.shutdown();
                ackLane.awaitTermination(30, TimeUnit.SECONDS);
                // On exiting try, channel closes. Any remaining
                // unacked deliveries can be redelivered by broker.
            }
        }
    }

    private static void processBusiness(String payload)
            throws InterruptedException {
        if (payload.isBlank() || payload.startsWith("invalid")) {
            throw new IllegalArgumentException("Invalid payload");
        }
        // Simulate varying processing durations.
        Thread.sleep(payload.contains("slow") ? 1500 : 80);
        System.out.println("Business done: " + payload);
    }
}
~~~

### Safety Analysis

- `basicConsume(..., false, ...)` enables **manual ack**.
- Delivery callback offloads work to a **4-thread worker pool**. A tag 4 worker can finish before tag 1.
- Workers only submit **results** to `ackLane` (single-threaded), never calling `basicAck` directly from multiple workers.
- `ackLane` calls `basicAck(tag,false)` for successful deliveries and `basicNack(tag,false,false)` for failures in the lab. There is no cumulative ACK and no overlapping multi-ack.
- `basicQos(8)` limits deliveries awaiting ack under appropriate RabbitMQ mechanics without forcing workers to finish in tag order.
- The DLX configuration only illustrates preserving data errors. In production, do not send **all** transient failures straight to DLQ; classify, apply bounded retries, and use backoff.

**Example scope:** `processBusiness` only simulates work; there is no DB transaction/idempotency or post-crash ack-lane recovery. If the application stops too abruptly, pending workers or ACKs result in unacknowledged deliveries that may redeliver. For production deployment, handle `awaitTermination` results (timeouts, safe cancellation), closed-channel states, `ackLane.execute` errors, reconnects, and drain/shutdown procedures. Run on an isolated lab queue; **never delete a production queue** if declare hits `PRECONDITION_FAILED`.

## 13. Java Client: A Broken Example and Minimal Fix

### Unsafe — Using `multiple=true` Directly from a Worker

~~~java
// Inside worker pool; jobs complete out of order.
workers.submit(() -> {
    process(message); // Tag 4 can finish before tag 1.
    channel.basicAck(deliveryTag, true); // WRONG: also acks lower tags.
});
~~~

This is pseudocode illustrating an anti-pattern: checked exceptions and thread lifecycles are omitted. The flaw is **cumulative ACK on a shared channel**, not merely Java syntax.

### Safer — Reporting Completion Per Delivery

~~~java
// After the business transaction for this specific deliveryTag commits:
ackLane.execute(() -> {
    try {
        channel.basicAck(deliveryTag, false);
    } catch (IOException e) {
        // Log uncertain state; do not blindly retry ACK.
        System.err.println("Ack failed: " + e);
    }
});
~~~

**`multiple=false` prevents accidentally acking lower deliveries**, while still requiring `ackLane` to manage **once-per-tag settlement**, keep the channel alive, and ensure callbacks are not double-submitted. If `basicAck` hits a transport error, it is uncertain whether the broker processed it; redelivery must be resolved by **idempotency**.

## 14. Spring AMQP: Concurrency and ACK Modes

Spring AMQP provides `@RabbitListener`, `SimpleRabbitListenerContainerFactory`, and `DirectRabbitListenerContainerFactory` to manage consumers. Two common modes:

| Spring mode | Who sends ACK? | Relation to `multiple` |
| --- | --- | --- |
| **`AUTO`** | Listener container ACKs when method completes cleanly per policy | Framework may optimize ACKs/batching; app does not call `basicAck(tag,true)` itself |
| **`MANUAL`** | Application calls `basicAck`/`basicNack` | Application must choose right `multiple`, tag, and channel |
| **`NONE`** | RabbitMQ delivers in auto-ack mode | No manual ACK sent |

**Special note:** Spring `AUTO` is **not** equivalent to AMQP `autoAck=true`. In Spring, `AUTO` means **the container manages acknowledgement after the listener**; `NONE` is what corresponds to disabling protocol-level manual acknowledgement.

### 14.1. Safe AUTO Pattern for Sequential Work Per Delivery

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: ack-lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 4
        max-concurrency: 8
        prefetch: 5
~~~

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AutoAckListener {
    private final PaymentService paymentService;

    public AutoAckListener(PaymentService paymentService) {
        this.paymentService = paymentService;
    }

    @RabbitListener(queues = "lab.multiple.work.q")
    public void handle(String body) {
        // Service method must return after commit succeeds.
        paymentService.processIdempotently(body);
        // Do not call channel.basicAck: container manages ACK.
    }
}
~~~

`PaymentService` is an example business service (implementation omitted here): it requires proper transactions and idempotency. With Spring `AUTO`, if the listener **swallows an exception and returns normally**, the framework may ACK unfinished work. If the listener launches asynchronous work and **returns immediately**, you must understand asynchronous listener and ACK policies; otherwise, never treat a still-running background job as completed work.

With `concurrency: 4`, Spring can create multiple consumers on separate channels; delivery tags across those consumers **are not a global sequence**. Setting `prefetch` limits outstanding counts but does not prove business work finished.

### 14.2. MANUAL Pattern When the Application Needs Direct ACK Control

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 8
~~~

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualAckListener {
    private final PaymentService paymentService;

    public ManualAckListener(PaymentService paymentService) {
        this.paymentService = paymentService;
    }

    @RabbitListener(queues = "lab.multiple.work.q")
    public void handle(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String body = new String(
            message.getBody(), StandardCharsets.UTF_8);

        try {
            paymentService.processIdempotently(body);
        } catch (IllegalArgumentException invalidEvent) {
            // Assume this is a permanent data error:
            // queue must configure DLX/DLQ to retain for investigation.
            channel.basicNack(tag, false, false);
            return;
        }

        // Do not put basicAck inside business try/catch:
        // an ACK transport error does not mean the DB failed to commit.
        channel.basicAck(tag, false);
    }
}
~~~

This Spring pattern **processes synchronously inside the listener** and then ACKs a single delivery. If running a worker pool outside the listener, never concurrently invoke `basicAck(tag,true)` from threads or let the listener return without completion tracking; there must be a coordinator responsible through the end of the delivery lifecycle.

**Run only one of AUTO or MANUAL listeners on the same queue in the lab**; registering both creates competing consumers, making observations less straightforward.

### Framework Batching and "messages-per-ack"

Some listener containers offer ACK batching optimizations such as `batchSize` or `messagesPerAck` (exact names/behavior depend on container and Spring AMQP version). Those options are **container mechanics**, not a license for the application to invoke cumulative ACK from a worker pool.

When configuring batching, verify:

- Channel scope and how the framework collects deliveries.
- When transactions commit and when ACKs are sent.
- Behavior when a message mid-batch fails or the consumer shuts down.
- Potential duplicates after crashes, prefetch limits, and latency in freeing unacked slots.

Never assume "framework batching ACKs" automatically guarantees safe ACKing for asynchronous tasks detached from the callback.

## 15. Lab 1: Reproducing Premature ACK Caused by `multiple=true`

**Scope:** `ack-lab` vhost, isolated test queue, no other consumers. This lab **deliberately demonstrates a work-loss bug**; never run on a queue holding production data.

### 15.1. Preparing Four Messages

Declare queue `lab.multiple.risk.q` in a Java Client program and publish four persistent messages via the **default exchange**:

~~~java
String queue = "lab.multiple.risk.q";
channel.queueDeclare(queue, true, false, false, null);
channel.confirmSelect();

for (int i = 1; i <= 4; i++) {
    var props = new com.rabbitmq.client.AMQP.BasicProperties.Builder()
        .messageId("risk-" + i)
        .deliveryMode(2)
        .build();
    channel.basicPublish(
        "", queue, props,
        ("job-" + i).getBytes(java.nio.charset.StandardCharsets.UTF_8));
}
channel.waitForConfirmsOrDie(5_000);
~~~

Use a new channel **to receive** the four messages with `autoAck=false`. `basicGet` makes the lab clear, whereas production should use push consumers (`basicConsume`) instead of continuous polling:

~~~java
com.rabbitmq.client.Channel consumer = connection.createChannel();
var d1 = consumer.basicGet(queue, false);
var d2 = consumer.basicGet(queue, false);
var d3 = consumer.basicGet(queue, false);
var d4 = consumer.basicGet(queue, false);

if (d1 == null || d2 == null || d3 == null || d4 == null) {
    throw new IllegalStateException("Lab queue does not have 4 messages yet");
}

// Deliberate simulation: job-1 NOT processed yet, job-2/3/4 finished.
long tag4 = d4.getEnvelope().getDeliveryTag();
consumer.basicAck(tag4, true); // DELIBERATELY WRONG IN LAB.
~~~

### 15.2. Observing the Consequence

Once the broker processes `basicAck(tag4,true)`, **all four unacked deliveries up to tag4** on this channel are acknowledged. Closing the channel and opening a new consumer will **not bring job-1 back merely because the program skipped processing it**.

| Observed metric | Expected with no other consumers |
| --- | --- |
| `messages_unacknowledged` before ACK | Four unacked deliveries |
| After `basicAck(tag4,true)` | Deliveries 1–4 acknowledged |
| Was job-1 business-processed? | **No** in the simulated scenario |
| After closing channel | No unacked deliveries left from 1–4 to redeliver |

**Why is this a severe bug?** The broker has no knowledge that job-1 was still running. Cumulative ACK permitted the broker to drop its redelivery obligation, leading to **lost processing** unless the application has a separate recovery source.

## 16. Lab 2: `multiple=false` Preserves Unfinished Deliveries

Repeat with a **fresh test queue**, four new messages, and a fresh receiving channel:

~~~java
// Assume d1..d4 were retrieved via basicGet(..., false) as in lab 1.
consumer.basicAck(d2.getEnvelope().getDeliveryTag(), false);
consumer.basicAck(d3.getEnvelope().getDeliveryTag(), false);
consumer.basicAck(d4.getEnvelope().getDeliveryTag(), false);

// D1 is still unprocessed and unacked.
consumer.close();
~~~

When the broker detects the channel closed, the unacked delivery (job-1) can be requeued and received again on another channel with a **new delivery tag** and typically `redelivered=true`.

| Message | Processed? | ACKed? | Eligible for redelivery due to missing ack? |
| --- | --- | --- | --- |
| job-1 | No | No | **Yes** upon channel close |
| job-2 | Yes | Yes | Not due to missing ACK |
| job-3 | Yes | Yes | Not due to missing ACK |
| job-4 | Yes | Yes | Not due to missing ACK |

The table holds only when ACKs were processed by the broker and no other queue policies or consumers altered the scenario. Once a message has been acked, there is **no automatic recovery path** from the queue simply because you wish to re-run it.

## 17. Lab 3: Two Overlapping Cumulative ACKs

A separate protocol-error test (do not continue on the already-closed channel from lab 1):

~~~java
// New channel holding unacked deliveries tag=1..4.
consumer.basicAck(4, true);
consumer.basicAck(3, true); // DELIBERATELY SEND OVERLAPPING CUMULATIVE ACK.
~~~

When the broker processes the second ACK for a tag that is no longer outstanding, it can report **`PRECONDITION_FAILED - unknown delivery tag`** and close the channel. Use an isolated lab channel/vhost to avoid disrupting other deliveries.

In practice, the two commands can come from **two workers finishing close together**. Putting `synchronized` around a single `basicAck` call **is not enough** to know how far the ACK range has been confirmed; you must also ensure all **settle decisions** are singular and non-overlapping.

## 18. Crash After Commit Before ACK: `multiple=false` Is Not Yet Enough

Even after switching everything to `basicAck(tag,false)`, the system can still experience **redeliveries**:

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Consumer
    participant DB as Database
    B->>C: Deliver eventId=E1, tag=7
    C->>DB: COMMIT business logic E1
    DB-->>C: Succeeded
    Note over B,C: Connection drops before ACK reaches broker
    B->>C: Redeliver E1 on another channel, new tag
    C->>DB: Check if E1 was already processed
    DB-->>C: Already processed, skip side effect
    C->>B: ACK new delivery
~~~

**Manual ACK and `multiple=false` solve the risk of confirming the wrong delivery, not exactly-once guarantees.** To avoid business duplicates:

1. Publisher assigns a stable `eventId`, potentially using transactional outbox to store the event source.
2. Consumer uses a `processed_message(consumer_name, event_id)` table or business unique constraint.
3. Record processed marker and update business data **in the same transaction** if sharing the database.
4. Only ACK after commit or after verifying it is an already-completed duplicate.
5. If downstream is an external service, use an idempotency key/reconciliation or appropriate compensating workflow.

Example schema:

~~~sql
CREATE TABLE processed_message (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

`deliveryTag` **must not** be used as `eventId`: the tag belongs to the consuming channel and can change on redelivery.

## 19. Monitoring, Backpressure, and Operational Risks

`prefetch`, concurrency, batch size, and queue limits must align with the ACK strategy. If too many deliveries stay unacked, the broker may stop pushing more to the consumer when the prefetch limit is reached.

| Metric | Investigation hint |
| --- | --- |
| `messages_ready` increasing | Consumer under-provisioned or not receiving messages |
| `messages_unacknowledged` increasing | Slow processing, stuck ACKs, coordinator waiting on gap |
| Abnormally high ACK rate | Possibly ACKing more than finished work due to improper cumulative ACK; cross-check business logs |
| Redelivery rate increasing | Consumer/channel crashes, requeue loops, or ACKs failing to reach broker |
| Channel closures `unknown delivery tag` | Double-ack, wrong-channel ack, or overlapping ACK ranges |
| DLQ growing | NACK without requeue, TTL/limit, or frequent processing errors |
| Publisher confirm latency | How quickly broker accepts publishes; **not** confirmation of consumer processing |
| Disk/memory alarms, flow control | Broker under resource pressure; adjust load and storage |

**A watermark coordinator can raise `unacknowledged`** because one slow low-tag task blocks cumulative ACKs for completed higher-tag tasks. If you need to reduce unacked pressure safely, use individual `multiple=false` ACKs for out-of-order deliveries.

### Operating with Quorum Queues

Quorum queues provide replication and can enforce delivery-limit/poison-message handling depending on version and configuration. However, `basicAck(tag,true)` still has **the exact same channel-scoped semantics**. A quorum queue cannot guess which tag committed to the DB, nor rescue work ACKed too early.

When using dead-lettering with quorum queues, verify destination queue type, ensure dead-letter forwarding per config, retention, capacity, and recovery plans; **never take DLQ message count as proof that all errors were handled in business terms**.

## 20. Design Questions and Common Anti-Patterns

| Anti-pattern | Cause of risk | Remediation |
| --- | --- | --- |
| `basicAck(latestCompletedTag,true)` | ACKs lower tags still running | Individual ACK per tag, or contiguous coordinator |
| Workers directly calling `basicAck(tag,true)` | Races and overlapping ACK ranges | Single ACK owner/lane |
| Changing `true` to `false` yet ACKing the same tag twice | Double-ack closes channel | Settle-once state per tag |
| Using tag from old channel after reconnect | Tag is no longer valid | Use only tags from new deliveries |
| Spring `AUTO` while code manually calls `basicAck` | Framework may ACK again | Choose `MANUAL` or let container manage |
| Listener launches async task and returns right away | Framework ACK can happen before completion | Manage completion/async listener via proper API |
| `basicNack(tag,true,false)` when one job fails | NACKs other jobs too | `multiple=false` or clear range coordination |
| Infinite `nack(requeue=true)` | Hot loop, spikes broker and consumer load | Bounded retry, backoff, DLX/DLQ |
| ACK before DB commit | Work lost on DB failure | Commit business work before ACK |
| No idempotency | Redelivery after crash causes double side effects | `eventId` + unique key and transaction |
| Using `deliveryTag` as business ID | Unstable across channels/recovery | Contract-defined `messageId`/`eventId` |
| Setting huge prefetch to "go faster" without measuring | Unacked and memory climb, slow recovery | Benchmark throughput/latency and memory |

### Short Decision Rule

When **more than one delivery is outstanding on the same channel** and **completion order is uncertain**, choose **`basicAck(tag,false)` after processing finishes**; issue ACK/NACK from one coordinating owner. Use `multiple=true` only when you can prove **every outstanding delivery in the cumulative range has completed** and no other path contends for acknowledgement.

## 21. Pre-Production Review Checklist

- [ ] Authors understand `multiple=true` ACKs **all outstanding tags ≤ tag** on the **same channel**.
- [ ] Every delivery has a clear business completion condition; never ACK before commit.
- [ ] Do not use cumulative ACK based on the **highest recently completed tag** when processing out of order.
- [ ] A single owner controls ACK/NACK decisions per delivery/channel.
- [ ] No double-ack, no re-acking after NACK/reject or channel close.
- [ ] If cumulative ACK is truly needed, a tracker records a **contiguous completed prefix**, handling gaps/failures/shutdown and recovery.
- [ ] Spring `AUTO`/`MANUAL`/`NONE` chosen for true semantics; never mix manual ACK with container ACK.
- [ ] Never use `multiple=true` on NACK to accidentally requeue/dead-letter unrelated work.
- [ ] Stable `eventId`, idempotency, and handling for crashes after commit before ACK.
- [ ] Bounded retry/backoff, verified DLX/DLQ, no infinite hot requeues.
- [ ] Tests cover out-of-order completion, double-ack, channel loss, redelivery, shutdown, and unacked backlog.
- [ ] Monitor ready/unacked, ACK/NACK rates, redelivery, channel closures, DLQ, and alarms.
- [ ] Configure prefetch/concurrency from real workload measurements, not guesswork.
- [ ] Least-privilege vhost/user ACLs, TLS where needed, secrets outside source code, avoid logging sensitive payloads.
- [ ] Backup/recovery plan, appropriate classic/quorum queue and replication choice for fault-tolerance needs.

## 22. Self-Assessment Questions

1. When Channel A has unacked tags 1–5, which tags does `basicAck(4,true)` acknowledge?
2. After `basicAck(2,false)` and then `basicAck(4,true)`, which remaining outstanding tags are acknowledged?
3. Why should a worker finishing tag 8 **not** call `basicAck(8,true)` by default?
4. Two workers on the same channel call `basicAck(6,true)` and then `basicAck(5,true)`. What can happen?
5. Two consumers on separate channels both have tag 1. Does ACKing on channel A affect channel B?
6. How does `basicNack(5,true,false)` differ from `basicNack(5,false,false)`?
7. When tags 2, 3, 4 are done while tag 1 is still running, what is the maximum safe cumulative ACK watermark?
8. Why must an ack coordinator own **every** settlement decision within the tag range it cumulatively ACKs?
9. Does `prefetch=1` replace idempotency when a consumer crashes after DB commit before ACK?
10. In Spring AMQP, how does `AUTO` differ from `NONE`? Why does manual ACK from code in AUTO mode easily break?
11. Describe a lab using `basicGet(autoAck=false)` to prove `basicAck(4,true)` ACKed an unprocessed delivery tag 1.
12. Design a Java consumer processing four messages concurrently that only ACKs individually from one ACK lane, with a DLQ on data errors.

## 23. References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basicAck`, delivery tags, `multiple`, consumer/publisher acknowledgements.
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `basicNack`, `multiple`, and `requeue`.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, prefetch, acknowledgements, and timeouts.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): limiting outstanding messages and how RabbitMQ applies QoS.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): non-requeued reject/nack and DLX/DLQ flows.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limit and fault-tolerance conditions.
- [RabbitMQ Java Client — API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `Channel.basicAck`, `basicNack`, `basicConsume`.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): listener acknowledgement modes, concurrency, prefetch, and batching.

### Key Takeaway

**`basicAck(tag,true)` does not acknowledge "the tasks that have finished"; it acknowledges every still-outstanding delivery with tag less than or equal to `tag` on the same consuming channel.** During parallel processing with out-of-order completion, calling this can **prematurely ACK uncommitted work**, or when multiple workers cumulatively ACK, cause **double-ack, `unknown delivery tag`, and channel closure**. The easiest approach to safeguard is **`basicAck(tag,false)` only after business logic completes**, routing all ACK/NACK decisions through a single coordinating lane. If optimizing with cumulative ACK, issue only along a **contiguous prefix of succeeded tags**, holding exclusive ownership of the channel and managing failures/gaps. Whichever approach is chosen, consumers still need idempotency, retry/DLQ, unacked monitoring, appropriate queue selection, and load controls to survive crashes and redeliveries.
