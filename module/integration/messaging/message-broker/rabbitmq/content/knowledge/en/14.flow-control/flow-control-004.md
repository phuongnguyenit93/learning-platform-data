# Prefetch vs. Processing Threads and Internal Queue Size

**Chapter:** Flow Control  
**Scope:** RabbitMQ AMQP 0.9.1, Java client, and Spring AMQP; connected to exchanges, queues, bindings, routing, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, security, and cluster operations.

An operations team notices `orders.work` has many waiting messages. They raise `prefetch` from 1 to 100 expecting the system to process orders 100 times faster. Actual result: **Unacked** messages jump sharply, yet the database update rate barely budges. Another team raises `ThreadPoolTaskExecutor.queueCapacity` to 10,000 expecting RabbitMQ to deliver faster; instead, the JVM buffers thousands of waiting tasks, tail latency spikes, and when a pod dies many messages must be reprocessed.

Both situations stem from conflating **three different mechanisms**:

1. **Prefetch:** limits deliveries already pushed by RabbitMQ that are **not yet acknowledged by the consumer**.
2. **Processing threads / concurrency:** how many business handler invocations **can actually run simultaneously**.
3. **Internal queue / local buffer:** where the client/framework/application holds **received tasks awaiting processing**, typically in RAM or an executor's work queue.

These three parameters are related but **not equivalent**, do not control each other by default, and none of them limit total messages stored in the RabbitMQ broker queue.

> **Quick rule of thumb:** `prefetch=20` does not create 20 threads. `threads=20` does not guarantee 20 messages are ready to process. `executor.queueCapacity=1000` does not make prefetch 1000. To regulate load properly, monitor **Ready, Unacked, active handlers, local queue depth, and downstream capacity** together.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish RabbitMQ **Ready**, **Unacked**, consumer prefetch, thread concurrency, and internal buffers.
2. Explain how `basicQos(n)` affects delivery and why `prefetch=0` means **unlimited**, not disallowing delivery.
3. Recognize that RabbitMQ normally applies prefetch **per consumer**, not necessarily sharing one budget across an entire channel.
4. Distinguish prefetch from `@RabbitListener` counts, `concurrentConsumers`, `consumersPerQueue`, thread pool size, and `queueCapacity`.
5. Describe how `SimpleMessageListenerContainer` (SMLC) and `DirectMessageListenerContainer` (DMLC) use threads and internal queues differently.
6. Estimate upper bounds for Unacked messages and RAM cost when increasing consumer count or prefetch.
7. Recognize the danger of **ACKing immediately upon submitting to an executor** rather than ACKing after business commit.
8. Write a Java AMQP 0.9.1 lab covering three `prefetch/concurrency` setups and inspect actual Ready/Unacked counts.
9. Configure Spring AMQP with manual or container-managed acknowledgement, bounded executors, and controlled retries.
10. Design backpressure from consumers back to publishers/outbox without turning queues or thread pools into unbounded buffers.

## 2. Map of Waiting Layers: Not Everything Is a "Queue"

A real-world application has several places where work can sit:

```mermaid
flowchart LR
    P["Publisher / Outbox relay"] --> X{"Exchange"}
    X --> R[("RabbitMQ queue<br/>Ready")]
    R --> U["Broker issues delivery<br/>Unacked"]
    U --> CD["Java client dispatch<br/>executor"]
    CD --> I["Spring SMLC internal<br/>handoff queue (if used)"]
    I --> A["Application handler<br/>actively running"]
    CD --> W["Optional design:<br/>executor work queue"]
    W --> A
    A --> DB[("Database / API")]

    A -.->|"ACK after commit"| U
```

This diagram shows **potential layers**, not that every app traverses all of them. In pure Java client code, a callback may run inline or hand off to an executor. In Spring DMLC, the listener runs directly on the Java client thread so **no SMLC-style handoff layer exists**.

| Location | Owner | Holds What? | Observable Signal |
|---|---|---|---|
| **Broker Ready** | RabbitMQ queue | Messages not yet delivered to consumers | `messages_ready` |
| **Broker Unacked** | RabbitMQ/channels | Delivered messages awaiting ACK/NACK/reject | `messages_unacknowledged` |
| **Java client dispatch** | Java client | Callbacks/deliveries queued or executing | Executor metrics, thread dumps, client diagnostics |
| **SMLC internal queue** | Spring SMLC | Handoff of deliveries from client thread to consumer thread | Thread state, listener latency, container metrics; not identical to broker Ready |
| **Application executor queue** | Application | `Runnable/Callable` tasks awaiting a worker | `executor.getQueue().size()`, rejected task count |
| **Business active** | Worker threads | Handlers using CPU/DB/API | Active count, latency, DB pool, thread metrics |
| **Outbox backlog** | Database / durable source | Events not yet published/confirmed | Outbox count, oldest age, relay throughput |

**An Unacked message may be executing or sitting in a local buffer.** Thus total Unacked and busy thread counts **are not equal**. Similarly, broker Ready counts do not tell you how many tasks sit in an executor queue.

### 2.1. Three Questions to Ask Separately

- **How many deliveries may the broker push ahead?** → `prefetch`.
- **How many handlers can the application complete concurrently?** → consumer/thread count and downstream capacity.
- **Where does a received delivery wait, how many at most, and what happens when full?** → client/framework buffering and bounded executors.

Changing one answer **does not automatically change** the other two.

## 3. Prefetch: Limits Unacknowledged Deliveries, Not Worker Count

RabbitMQ uses `basic.qos` to specify how many Unacked deliveries the broker may push ahead to a consumer using manual acknowledgement.

```java
Channel channel = connection.createChannel();

// Max 10 unacked deliveries per consumer.
channel.basicQos(10);

channel.basicConsume(
        "orders.work",
        false, // autoAck=false
        deliverCallback,
        cancelCallback);
```

Per [RabbitMQ Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch), RabbitMQ applies `basicQos(10)` **independently per consumer** registered after that setting, rather than always enforcing one shared 10-message limit across all consumers on the channel under a strict AMQP 0-9-1 reading.

### 3.1. Prefetch Is Delivery-Count "Credit"

Suppose a consumer has `prefetch=3`:

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant C as Consumer (prefetch=3)
    Q->>C: D1
    Q->>C: D2
    Q->>C: D3
    Note over Q,C: 3 Unacked deliveries; credit exhausted
    Q--xC: D4 not delivered yet
    C->>Q: basicAck(D1, multiple=false)
    Note over Q,C: 1 slot freed
    Q->>C: D4
```

Prefetch does not force the consumer to process D1, D2, and D3 **concurrently**. A callback can process sequentially while the remaining delivered messages sit Unacked.

### 3.2. `Prefetch=1`

Pros:

- Consumer cannot receive D2 until D1 is ACKed.
- Slow workers cannot hoard many waiting messages.
- Easy to reason about per-task/transaction execution.
- Fewer deliveries need redelivery if a worker dies.

Cons:

- With very fast handlers and noticeable network RTT, the broker must wait for each ACK before issuing the next delivery → may lower throughput.
- Cannot utilize parallel tasks **within the same consumer** when only one delivery is Unacked.

**`Prefetch=1` does not mean the whole application processes only one message at a time**, if there are multiple consumers/channels/pods.

### 3.3. `Prefetch=20`

Pros:

- Broker can send more messages while the consumer is busy.
- Reduces idle gaps between deliveries for fast handlers.
- Useful for batching or processing pipelines with sufficient concurrency.

Cons:

- A slow consumer can **hoard many Unacked messages**, starving idle sibling consumers.
- Received-but-unprocessed counts and memory requirements increase.
- On channel close, a larger batch of deliveries may redeliver.
- If local queues and downstream are already saturated, raising prefetch merely shifts backlog from broker Ready to client Unacked.

### 3.4. `Prefetch=0`

```java
channel.basicQos(0);
```

In RabbitMQ, **0 means no prefetch limit** for the consumer. It does **not** mean "deliver zero messages."

With slow consumers, lacking a limit causes many Unacked deliveries to accumulate; client buffers and memory can grow dangerously. Unless workload is throttled elsewhere and thoroughly measured, do not choose `0` thinking it means "lowest."

### 3.5. Prefetch Does Not Block Publishers

When consumers reach their Unacked limit, RabbitMQ **pauses delivering to those consumers**, while producers can continue publishing into the queue.

```text
Producer rate: 500 msg/s
Consumer ACK rate: 100 msg/s
Prefetch per consumer: 10

=> Broker Ready can still grow at ~400 msg/s.
=> Unacked stays around 10 while consumer is busy.
=> Prefetch DOES NOT limit publish rate or Ready count.
```

Limiting broker-side backlog requires queue length/bytes policies, producer-side rate limits, outbox relay backpressure, and capacity planning. Publisher connection blocking/flow control from memory/disk alarms is a **different** mechanism from consumer `basic.qos`.

## 4. Prefetch Scope: Consumer, Channel, and RabbitMQ Version

### 4.1. One Channel, Two Consumers

```java
Channel channel = connection.createChannel();
channel.basicQos(5, false);

channel.basicConsume("queue.A", false, consumerA);
channel.basicConsume("queue.B", false, consumerB);
```

In RabbitMQ, the two consumers typically receive **five separate Unacked slots each**. Total Unacked on the channel can reach ~10 if no other combined limit applies. Thus concluding "the channel set `basicQos(5)`, so the whole channel holds at most five deliveries" is **incorrect** under RabbitMQ's `global=false` behavior.

### 4.2. Global QoS and RabbitMQ 4.3+

In older versions, RabbitMQ also supported **global/per-channel** prefetch:

```java
// Historical example — DO NOT use as default design on RabbitMQ 4.3+.
channel.basicQos(15, true);
```

**Starting in RabbitMQ 4.3, global QoS prefetch is deprecated and disabled by default**. RabbitMQ 4.4 documentation emphasizes **per-consumer prefetch**. Quorum queues **do not support global QoS prefetch**; attempting it can cause a channel error.

Do not copy RabbitMQ 3.x `basicQos(n, true)` snippets into 4.3/4.4 systems without checking version, queue type, and feature flags. [Sources: Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch), [Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues).

### 4.3. One Consumer per Channel Is Easier to Operate

Typical layout:

```text
Connection 1
  Channel A → Consumer A → prefetch=5
  Channel B → Consumer B → prefetch=5
  Channel C → Consumer C → prefetch=5

Total per-consumer limit ≈ 15 Unacked.
```

This is a **credit upper bound**, not a guarantee that 15 messages are actively burning CPU. If each worker processes sequentially, only three handlers may actually execute concurrently.

### 4.4. Client Defaults Are Not Immutable Constants

If the app omits `basicQos`, the limit can depend on client/framework/broker config, such as broker `rabbit.default_consumer_prefetch`. Spring listener containers also have version-specific defaults. **Set the desired value explicitly**, document versions, and verify in the running environment.

### 4.5. Prefetch and Broker Auto-Ack

Prefetch limits **Unacked deliveries** while the broker awaits acknowledgement. With broker autoAck, deliveries are not held pending manual ACK this way; therefore prefetch is not an equivalent throttling control for autoAck models.

**Spring `acknowledge-mode: auto` differs from broker autoAck**: Spring AUTO has the container ACK **after the listener finishes successfully**, whereas broker-level autoAck corresponds to Spring `NONE`.

## 5. Consumers, Threads, and Executing Tasks Are Not One Value

### 5.1. A Consumer Is an AMQP Registration

`basicConsume` registers a consumer with the broker. A consumer is not a Java thread by protocol definition.

A Java client connection uses an **executor** to dispatch consumer callbacks. RabbitMQ Java client guarantees deliveries on the **same channel** are dispatched in order, while different channels can dispatch concurrently.

### 5.2. Threads Are Execution Resources

A business handler can:

- Run directly on the consumer callback thread.
- Be handed off by Spring SMLC to a consumer listener thread.
- Run on a RabbitMQ client thread in Spring DMLC.
- Be submitted by the app to another `ExecutorService` and ACKed upon task completion.
- Execute async I/O with futures/reactive pipelines without pinning one thread per request.

**Consumer count does not automatically equal application thread count**, especially in DMLC and custom executor setups.

### 5.3. One Consumer, `prefetch=10`, Synchronous Handler

```mermaid
flowchart LR
    Q[("Queue Ready")] --> C["Consumer C<br/>prefetch=10"]
    C --> BUF["Delivered / Unacked<br/>max 10"]
    BUF --> ONE["Single callback<br/>runs sequentially"]
    ONE --> DB[("Database")]
    ONE -.->|"ACK after commit"| C
```

If the callback processes one handler at a time, **max active business tasks is one**, regardless of whether prefetch is 10 or 100.

### 5.4. One Consumer, `prefetch=10`, Delegating to a Worker Pool

```mermaid
flowchart LR
    Q[("Broker Ready")] --> C["Consumer prefetch=10"]
    C --> E["Bounded executor queue"]
    E --> W1["Worker 1"]
    E --> W2["Worker 2"]
    W1 --> DB[("Business DB")]
    W2 --> DB
    W1 -.->|"ACK after commit"| C
    W2 -.->|"ACK after commit"| C
```

Here:

- **Prefetch=10:** up to ten deliveries awaiting broker ACK on the consumer.
- **Worker threads=2:** up to two tasks running business logic in the pool.
- **Executor queueCapacity=6:** up to six tasks **waiting in the application executor queue**, excluding the two running tasks.
- Additionally, deliveries may be in-flight over the network or not yet enqueued; you cannot simply add upper bounds to infer exact counts at every layer.

**Crucially:** if the app ACKs right after `executor.execute(...)`, the message **is no longer Unacked** even though the task just entered a RAM queue. Prefetch then **no longer limits internal backlog the way you expect**.

## 6. Three Independent Variables: P, C, and K

Notation:

- `P`: prefetch per consumer, when P>0.
- `C`: consumer count for the same workload/queue, counted across **all pods/JVMs**.
- `T`: business handlers able to run concurrently per worker pool/architecture.
- `K`: max **queued tasks** in the application executor queue, if present.
- `U`: broker Unacked within the observed scope.
- `A`: tasks actively executing.
- `W`: tasks received and waiting in client/framework/executor, excluding running tasks.

With manual acknowledgement and per-consumer limits:

\[
U \le C \times P \quad \text{when } P > 0
\]

This is a **theoretical slot upper bound** if consumers share P and no tighter limits apply; it is not a direct measurement of current `U`.

With a worker pool of capacity T:

\[
A \le T
\]

In a simple model where each task corresponds to one unacked delivery and no extra work exists:

\[
U \approx A + W + D
\]

Where D includes delivered messages still in network/client dispatch or in transition. This decomposition is an **approximate observational model**, not an exact accounting identity at every instant because broker and application snapshots are not atomic.

**K does not appear in `U≤C×P`**. K only caps tasks **allowed to wait inside that configured executor**.

### 6.1. Configuration Comparison Table

| C (consumers) | P (prefetch) | T (business threads) | K (queued tasks) | Unacked Upper Bound | Concurrent Execution Capacity |
|---:|---:|---:|---:|---:|---|
| 1 | 1 | 1 | 0 | 1 | Max 1 |
| 1 | 20 | 1 | 20 | 20 | Still only 1 |
| 4 | 1 | 4 | 0 | 4 | Max 4 |
| 4 | 10 | 4 | 100 | 40 | Max 4 |
| 4 | 10 | 2 | 6 | 40 | Max 2; waiting area needs control |
| 2 | 0 | 2 | 100 | **Not bounded by P** | Max 2 |
| 5 | 8 | 3 | 12 | 40 | Max 3 if pool is bottleneck |

The table is a **general model** assuming a shared worker pool of T threads and handlers ACKing after completion. If SMLC configures four consumers yet its TaskExecutor lacks enough threads to run four consumer invokers, the **truly active** consumer count must be measured.

### 6.2. Example Where "Increasing Prefetch" Does Not Increase Throughput

```text
C = 1 consumer
T = 1 business thread
DB processing time = 100 ms/message

Case A: P = 1
  1 handler × 10 msg/s ≈ 10 msg/s

Case B: P = 100
  Still 1 handler × 10 msg/s ≈ 10 msg/s
  Yet up to 100 Unacked instead of 1.
```

Raising P may trim small idle gaps from message-delivery latency, yielding minor gains. However, **it does not turn one processing thread into 100 threads**, nor exceed DB capacity.

### 6.3. Example Where "Increasing Threads" Also Does Not Increase Throughput

```text
C = 1
P = 1
T = 16

At most 1 outstanding delivery exists.
=> Even with 16 worker threads, 16 deliveries from
   this consumer cannot run in parallel.
```

To raise parallelism, you must raise prefetch or consumer count appropriately, **and** verify the handler can actually run concurrently; if business logic requires per-key ordering, adding concurrency can corrupt correctness.

## 7. Internal Queues Can Exist in Three Different Places

### 7.1. Java Client Callback-Dispatch Executor

Per [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide), consumer callbacks are dispatched via the Java client's `ExecutorService`. Callbacks on the same channel dispatch sequentially, while callbacks on distinct channels can run concurrently.

This is **not** the `orders.work` broker queue, nor necessarily the `ThreadPoolTaskExecutor` declared by your application.

### 7.2. Spring SMLC: Internal Handoff Queue

`SimpleMessageListenerContainer` (SMLC) has this structure:

```mermaid
flowchart LR
    RMQ[("RabbitMQ")]
    RMQ --> CLIENT["Java client callback thread"]
    CLIENT --> INTERNAL["SMLC internal handoff queue"]
    INTERNAL --> L["SMLC consumer listener thread"]
    L --> BUSINESS["handle(event)"]
    BUSINESS -.->|"AUTO ACK or MANUAL"| RMQ
```

Key characteristics:

- SMLC uses an **internal queue** to hand off messages from the Java client thread to a consumer thread.
- Each consumer invoker normally has its own worker thread.
- `concurrentConsumers` and `maxConcurrentConsumers` control how many consumer invokers can run.
- `taskExecutor` configured on SMLC runs those consumer invokers; **`TaskExecutor`'s `queueCapacity` is not the SMLC internal handoff queue size 1:1**.
- Increasing `TaskExecutor.queueCapacity` can queue up **long-lived consumer-invoker tasks** waiting for threads instead of starting them; it does not let more messages be pre-received.

This is a very common confusion caused by the property name `queueCapacity`.

### 7.3. Spring DMLC: Callbacks Run Directly on Client Threads

`DirectMessageListenerContainer` (DMLC):

```mermaid
flowchart LR
    RMQ[("RabbitMQ")] --> CLIENT["Java client dispatch thread"]
    CLIENT --> LISTENER["@RabbitListener directly"]
    LISTENER --> DB[("Database")]
    LISTENER -.->|"ACK after processing"| RMQ
```

DMLC **does not use an SMLC-style internal handoff queue**. Concurrency is controlled via `consumersPerQueue` and the Java client's dispatch executor, not SMLC's `concurrentConsumers/maxConcurrentConsumers`. In DMLC, the container's `taskExecutor` mainly handles monitoring tasks, while listeners execute on the RabbitMQ client thread pool.

If the Java client executor has too few threads, DMLC consumers may wait to be dispatched even if you raise `consumersPerQueue`. Read [Spring AMQP — Threading and Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/threading.html) and [Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html).

### 7.4. Application Executor Is a Fourth Queue You Create

Suppose a listener receives a message and calls:

```java
businessExecutor.execute(() -> processMessage(message));
```

If `businessExecutor` has queue capacity 1000, **at most 1000 tasks can wait** per that configuration (excluding running tasks), yet whether the broker sees them as Unacked depends on **when you ACK**.

The application must define a policy when the executor fills:

- **Never ACK before the task finishes and commits.**
- Pause taking new work, lower concurrency/prefetch, temporarily cancel consumers, or lean on durable sources.
- If returning deliveries to the broker, use nack/requeue with **backoff/circuit breakers**, avoiding hot loops.
- Never choose an unbounded work queue merely to avoid `RejectedExecutionException`.

## 8. Ready and Unacked States: Reading Metrics Correctly

RabbitMQ Management UI and CLI expose:

- `messages_ready`: messages awaiting delivery on the broker.
- `messages_unacknowledged`: deliveries sent but not yet ACKed/NACKed/rejected.
- `consumers`: consumer registration count.
- Delivery, redelivery, ACK rates: flow into and out of these states.

### 8.1. Example Comparing Two Setups on the Same Workload

Suppose 100 messages sit in a queue, with no consumer finished yet.

**Setup A: one consumer, prefetch=1**

```text
Ready    ≈ 99
Unacked  ≈ 1
Active business handlers = 1
```

**Setup B: one consumer, prefetch=20**

```text
Ready    ≈ 80
Unacked  ≈ 20
Active business handlers = 1
Internal/client waiting ≈ portion of Unacked
```

If throughput stays 10 msg/s, Setup B **does not process noticeably faster**; it merely moves where backlog sits from broker to client. Numbers represent an illustrative snapshot once deliveries hit the limit before any ACK, not a required state of every run.

### 8.2. Why Ready=0 Does Not Mean the System Is Done

With high prefetch and many consumers, the broker can push everything, driving Ready near 0 while **Unacked is huge** and handlers are running/waiting in memory.

```text
Ready = 0
Unacked = 5000
Active DB transactions = 20

=> Nowhere near completing 5000 business tasks.
=> Most work may simply be waiting.
```

Never report "queue drained" solely from Ready=0. Track **Ready + Unacked + business commit/ACK rates + outbox/retry/DLQ**.

### 8.3. Why High Unacked Does Not Prove Many Threads Are Running

Unacked is a **broker-side state**. Messages may be sitting in an SMLC internal queue, an application executor queue, or network/client dispatch. One JVM can show 200 Unacked while only two threads do real work.

## 9. Choosing Prefetch by Latency, Resources, and Throughput Targets

### 9.1. Little's Law Helps Estimate Concurrency

With steady throughput `λ` (messages/second) and average processing time `W` (seconds/message):

\[
L \approx \lambda W
\]

Where `L` is the average work **in the measured stage**. For example, sustaining 100 msg/s when each handler takes 0.2 s requires roughly **20 concurrent executing tasks** on average to maintain that throughput (assuming tasks can run in parallel).

This does not mean prefetch must be set to exactly 20. Prefetch must be enough **to keep workers fed**, without growing so large that local memory and redelivery exposure get out of hand.

### 9.2. Estimating the Credit Window

A quick sanity check:

\[
\text{Max Unacked} \approx C \times P
\]

With 12 consumers and `prefetch=50`:

```text
12 × 50 = 600 max Unacked deliveries per prefetch
```

If each payload averages 64 KiB, payloads alone for 600 messages equate to nearly **37.5 MiB**, **before** object overhead, metadata, JSON trees, decompression, and business task memory. Do not double-count the same delivery's payload across buffer layers; instead measure actual **JVM heap/RSS** under workload.

### 9.3. Prefetch for Fast vs. Slow Handlers

| Workload | Initial Experimental Guideline | Reason |
|---|---|---|
| CPU-heavy, fairly long tasks | Low prefetch, concurrency matched to cores | Avoid pre-holding too many messages |
| Fast HTTP I/O, short processing | Medium prefetch, measure RTT and throughput | Reduce idle gaps |
| Long DB transaction handlers | Low-to-medium prefetch, bound DB pool | Avoid excess Unacked and lock contention |
| Explicit batch processing | Prefetch sufficient for batch and ACK policy | Feed batches while balancing duplicate exposure |
| Events needing aggregate order | Low concurrency per shard/SAC | Prevent out-of-order side effects |
| Large message sizes | Lower prefetch, enforce byte/in-flight limits | Avoid RAM spikes |
| Quorum queues | Check QoS limits/behavior per version | Do not assume global prefetch works |

These values **are not rigid standards**. Benchmark against your SLOs, p95/p99 latency, and application memory profile.

## 10. Java Lab: Same Prefetch, Changing Consumer Count

A complete Java program verifying: **high prefetch does not spawn extra business threads**.

### 10.1. Lab Prerequisites

- JDK 17+, RabbitMQ AMQP 0.9.1, and compatible Java client.
- Lab broker at `localhost:5672` with no external queue consumers.
- A durable queue with a random suffix per run.
- Publisher sends **48 persistent messages**, awaits confirms, then registers consumers.
- Each consumer has **its own channel**, `autoAck=false`, and `basicQos(prefetch)`.
- Handler simulates 120 ms of work and ACKs upon completion.
- Prints **peak active handlers** and tasks completed per consumer; observe Ready/Unacked via UI/CLI.

If a separate broker is needed:

```bash
docker run -d --name rabbitmq-prefetch-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

Do not start the container if the ports are already occupied by an existing broker; adjust host ports and client config if needed. Example credentials are **strictly for local lab use**, never production.

Maven dependency:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
</dependency>
```

Version is a lab reference point; real projects should align with their managed dependency versions and security advisories.

### 10.2. Standalone Runnable Source Code

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicIntegerArray;

public final class PrefetchVsConcurrencyLab {
    private static final int COUNT = 48;
    private static final long PROCESS_MS = 120;

    public static void main(String[] args) throws Exception {
        int prefetch = args.length > 0
                ? Integer.parseInt(args[0]) : 1;
        int consumerCount = args.length > 1
                ? Integer.parseInt(args[1]) : 1;

        if (prefetch < 1 || prefetch > 100
                || consumerCount < 1 || consumerCount > 8) {
            throw new IllegalArgumentException(
                    "Lab requires prefetch=1..100, consumers=1..8");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("labuser");
        factory.setPassword("labpass");

        String queue = "lab.prefetch."
                + UUID.randomUUID().toString().substring(0, 8);

        AtomicInteger active = new AtomicInteger();
        AtomicInteger peakActive = new AtomicInteger();
        AtomicIntegerArray perConsumer =
                new AtomicIntegerArray(consumerCount);
        CountDownLatch completed = new CountDownLatch(COUNT);

        try (Connection connection =
                     factory.newConnection("prefetch-vs-concurrency");
             Channel admin = connection.createChannel();
             Channel publisher = connection.createChannel()) {

            admin.queueDeclare(queue, true, false, false, null);

            // Publish first with no consumers active.
            publisher.confirmSelect();
            for (int i = 1; i <= COUNT; i++) {
                String eventId = UUID.randomUUID().toString();

                AMQP.BasicProperties props =
                        new AMQP.BasicProperties.Builder()
                                .messageId(eventId)
                                .contentType("text/plain")
                                .contentEncoding("UTF-8")
                                .deliveryMode(2)
                                .build();

                publisher.basicPublish(
                        "",
                        queue,
                        props,
                        ("task-" + i)
                                .getBytes(StandardCharsets.UTF_8));
            }
            publisher.waitForConfirmsOrDie(10_000);

            System.out.println("Queue: " + queue);
            System.out.println("Prefetch per consumer: " + prefetch);
            System.out.println("Consumers: " + consumerCount);
            System.out.println(
                    "Ready before consumption: "
                    + admin.queueDeclarePassive(queue)
                            .getMessageCount());

            List<Channel> consumerChannels = new ArrayList<>();
            long startedAt = System.nanoTime();

            try {
                for (int i = 0; i < consumerCount; i++) {
                    final int index = i;

                    // Each consumer owns its own channel.
                    final Channel channel = connection.createChannel();
                    consumerChannels.add(channel);
                    channel.basicQos(prefetch);

                    DeliverCallback callback = (consumerTag, delivery) -> {
                        long tag = delivery.getEnvelope()
                                .getDeliveryTag();

                        int now = active.incrementAndGet();
                        peakActive.accumulateAndGet(now, Math::max);

                        try {
                            // Simulates sequential consumer handler.
                            Thread.sleep(PROCESS_MS);

                            // Production must commit DB + idempotency
                            // before sending ACK.
                            channel.basicAck(tag, false);
                            perConsumer.incrementAndGet(index);
                            completed.countDown();
                        } catch (InterruptedException interrupted) {
                            Thread.currentThread().interrupt();
                            // Lab: requeue if worker did not finish.
                            channel.basicNack(tag, false, true);
                        } finally {
                            active.decrementAndGet();
                        }
                    };

                    channel.basicConsume(
                            queue,
                            false, // Manual ACK, not auto-ack
                            callback,
                            consumerTag -> System.err.println(
                                    "Consumer canceled: "
                                            + consumerTag));
                }

                boolean done = completed.await(
                        30, TimeUnit.SECONDS);
                if (!done) {
                    throw new IllegalStateException(
                            "Timed out: completed="
                                    + (COUNT - completed.getCount()));
                }

                double seconds = (System.nanoTime()
                        - startedAt) / 1_000_000_000.0;

                int sum = 0;
                for (int i = 0; i < consumerCount; i++) {
                    int count = perConsumer.get(i);
                    sum += count;
                    System.out.printf(
                            "Consumer %d handled %d%n", i + 1, count);
                }

                if (sum != COUNT) {
                    throw new IllegalStateException(
                            "Total handled mismatch");
                }

                System.out.printf(
                        "DONE count=%d duration=%.3fs "
                        + "rate=%.1fmsg/s peakActive=%d%n",
                        sum,
                        seconds,
                        sum / seconds,
                        peakActive.get());

                // Do not use Ready=0 to prove all ACKs were
                // recorded by the broker: ACKs are asynchronous.
                // Observe Unacked / ACK rates in UI/CLI.
                System.out.println("Lab queue: " + queue);
            } finally {
                // Close only after callbacks complete in a
                // successful lab run. On timeout, unacked
                // deliveries may be requeued.
                for (Channel channel : consumerChannels) {
                    try {
                        if (channel.isOpen()) {
                            channel.close();
                        }
                    } catch (Exception ignored) {
                        // Lab cleanup only.
                    }
                }
            }
        }
    }
}
```

### 10.3. Running the Variants

In your IDE, set Java program arguments or invoke the built class appropriately for your project:

```bash
# A: One consumer, max one unacked delivery.
java PrefetchVsConcurrencyLab 1 1

# B: Same one consumer, allowing up to 20 Unacked.
java PrefetchVsConcurrencyLab 20 1

# C: Four consumers, prefetch=1 each.
java PrefetchVsConcurrencyLab 1 4

# D: Four consumers, prefetch=10 each.
java PrefetchVsConcurrencyLab 10 4
```

This assumes the class has been compiled with the Java client dependency; with Maven, an IDE, or a jar, provide the appropriate classpath. Each run creates a fresh queue and 48 messages so runs never interfere.

### 10.4. Qualitative Expectations

| Run | Prefetch | Consumers | Unacked Upper Bound | Expected Peak Active Handlers | Trend |
|---|---:|---:|---:|---:|---|
| A | 1 | 1 | 1 | ≤1 | Sequential, low Unacked |
| B | 20 | 1 | 20 | ≤1 | Still sequential; Unacked can be high |
| C | 1 | 4 | 4 | ≤4 | Four independent callbacks |
| D | 10 | 4 | 40 | ≤4 | Larger pipeline, yet no more than four callbacks |

**Do not enforce a rigid throughput ratio across A/B/C/D**: results depend on broker, scheduler, network, and timers. What you must verify is that **run B does not magically spin up twenty parallel handlers**.

### 10.5. Why Do Callbacks on One Channel Remain Sequential?

The Java client dispatches delivery callbacks **in order per channel**. Because each consumer callback executes `Thread.sleep(PROCESS_MS)` and ACKs before returning, one channel runs handlers sequentially. Prefetched deliveries can wait in client dispatch, yet do not turn into multiple Java handlers.

With four channels, their callbacks can execute concurrently; peak active typically rises if the Java client executor has enough threads and the machine has capacity.

### 10.6. Lab Limitations

- No real database; `Thread.sleep` only simulates processing.
- Do not use this code to claim exactly-once; ACKs can be lost on connection failure.
- One consumer per channel avoids multi-thread ACK hazards on the same channel.
- `perConsumer.incrementAndGet` only records that the client invoked ACK, not a business commit outside RabbitMQ.
- Each run's new durable queue is not auto-deleted on exit; clean up **only the lab queue name** after recording results.
- To observe Unacked in the UI, increase COUNT/PROCESS_MS **only on an isolated lab**, never congesting a shared broker.

## 11. Adding a Worker Pool and Local Queue Without Early ACKs

An application can receive via one consumer yet process in a separate pool. Here is a **configuration sketch**, not a standalone class:

```java
// 2 executing business threads; at most 6 tasks waiting in RAM.
ThreadPoolExecutor businessPool = new ThreadPoolExecutor(
        2, 2,
        0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<Runnable>(6),
        new ThreadPoolExecutor.AbortPolicy());

// When registering the consumer:
channel.basicQos(8);
channel.basicConsume(
        "orders.work", false, deliverCallback, cancelCallback);
```

**Theoretical capacity:** pool executes two and queues six → up to eight tasks handed to the pool. Prefetch of eight limits outstanding deliveries on the consumer. Actual tasks inside the pool may be fewer if messages are still in transit or dispatch.

### 11.1. Wrong ACK Pattern: ACKing Right After Enqueue

```java
DeliverCallback bad = (consumerTag, delivery) -> {
    businessPool.execute(() ->
            businessService.process(delivery.getBody()));

    channel.basicAck(
            delivery.getEnvelope().getDeliveryTag(),
            false); // WRONG: task only sits in a RAM queue!
};
```

If the JVM crashes after ACK but before a worker runs the task, the broker will **not requeue** that delivery. The prefetch slot was freed; the consumer can keep receiving at enqueue speed even if `businessPool` falls behind.

This accidentally degrades at-least-once processing into **best-effort/at-most-once business execution**.

### 11.2. Correct Logic Pattern: ACK After Business Commit

```java
DeliverCallback callback = (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();

    try {
        businessPool.execute(() -> {
            try {
                // Includes transaction and idempotency marker.
                businessService.processOnce(delivery.getBody());

                // ACK exact delivery tag, multiple=false.
                channel.basicAck(tag, false);
            } catch (Exception processingError) {
                // Sketch: route outcome to retry/DLQ coordinator;
                // never ACK an uncommitted message.
                recordFailureAndApplyPolicy(tag, processingError);
            }
        });
    } catch (RejectedExecutionException saturated) {
        // Do not drop delivery or ACK to hide overload.
        // Pause receiving/cancel consumer and handle
        // requeue per backoff policy, avoiding hot loops.
        handleSaturationAndStopConsumer(
                consumerTag, tag, saturated);
    }
};
```

This is **architectural illustrative code**, not a self-compiling program: `businessService`, `recordFailureAndApplyPolicy`, and `handleSaturationAndStopConsumer` must be implemented, including consumer close/cancellation, channel failure handling, and durable storage. With the Java client, ACKing from a different worker thread should use **`multiple=false`**; `multiple=true` can mis-ACK concurrent deliveries and cause channel errors.

When `basicAck` sends a frame yet the connection drops before the broker receives it, the outcome remains **UNKNOWN**; another consumer may redeliver it. Thus the business handler must be idempotent.

### 11.3. What If the Executor Queue Is Full?

`AbortPolicy` throws `RejectedExecutionException`. That is a **useful overload signal**, not a reason to ACK/drop messages.

Valid strategies include:

- Stop/cancel the consumer and let the broker keep messages in Ready or requeue Unacked per policy.
- Reduce upstream/producer concurrency and throttle outbox relays.
- Retry with delay/backoff instead of immediate `basicNack(requeue=true)` loops.
- Use a business-level semaphore/credit coordinator if tasks originate from multiple sources.
- Persist work to a **durable store** before ACKing if decoupling RabbitMQ lifecycles from long tasks.

**Never use `CallerRunsPolicy` without understanding its consequences**: when the pool is full, it forces the consumer dispatch callback thread to run the business task itself, delaying or blocking dispatch for other consumers and altering business concurrency. Moreover, when an executor is shut down, some rejection policies may not handle tasks as intended.

### 11.4. Prefetch Is One Bound, Not Every Queue

If an application receives deliveries and keeps them Unacked until business completion, finite prefetch indirectly bounds messages **currently owned by that consumer**. However, it does not bound:

- Tasks spawned by HTTP requests or other schedulers.
- Data prematurely ACKed and copied into an executor queue.
- Outbox backlog in the DB.
- Multiple distinct consumers/connections/pods.
- Huge intermediate objects from decompression/parsing.
- Additional retry tasks created by schedulers.

Therefore bounded executor queues, byte budgets, and explicit resource limits remain mandatory.

## 12. Spring AMQP: Configuring Each Layer Correctly

### 12.1. An SMLC Listener with Concurrency and Prefetch

Spring Boot example using SMLC:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Password via SPRING_RABBITMQ_PASSWORD
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 8
        acknowledge-mode: auto
```

Meaning:

- `concurrency: 2`: starts with two consumers.
- `max-concurrency: 4`: container can scale up to four consumers under sufficient activity **per SMLC scaling logic**, not always four.
- `prefetch: 8`: per-consumer prefetch under standard RabbitMQ semantics.
- `acknowledge-mode: auto`: Spring ACKs after listener success; **not broker autoAck=true**.
- With two active consumers, credit upper bound is ~**16 Unacked**; scaled to four, ~**32**.

**SMLC has an internal handoff queue** and one consumer thread/invoker per consumer. An application TaskExecutor fixed at two threads while the container wants four invokers is a **mismatch** to fix; raising TaskExecutor `queueCapacity` merely queues invoker tasks waiting for threads without producing four active business handlers.

### 12.2. Illustrative Listener

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersListener {
    private final OrderService service;

    public OrdersListener(OrderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.work")
    public void handle(String body) {
        // Simple method: Spring AUTO ACKs upon successful return.
        // Real systems must validate, commit DB, ensure idempotency,
        // and configure retry/DLQ before production.
        service.processOnce(body);
    }
}
```

`OrderService` is a project-defined business component. If a handler simply calls `future = executor.submit(...)` and **returns immediately**, the `AUTO` container can ACK before the future finishes. For asynchronous listener returns, use Spring-supported async return types and ACK configs for the active version so ACK waits for **actual task completion**, rather than firing-and-forgetting before ACKing.

### 12.3. DirectMessageListenerContainer Works Differently

When configuring Spring Boot with the direct listener container:

```yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        consumers-per-queue: 3
        prefetch: 8
        acknowledge-mode: auto
```

- `consumers-per-queue` determines consumer registrations per queue.
- Listeners execute on RabbitMQ client dispatch threads.
- SMLC's `concurrentConsumers` / `maxConcurrentConsumers` **do not govern DMLC**.
- Ensure the **RabbitMQ client executor** has enough threads, especially if multiple queues/listeners share `CachingConnectionFactory`.
- DMLC has no SMLC-style handoff queue; do not blame slow messages on a non-existent SMLC internal buffer.

### 12.4. `@RabbitListener(concurrency)` Varies by Container

```java
// For SMLC: creates 2 to 4 consumers via autoscaling logic.
@RabbitListener(queues = "orders.work", concurrency = "2-4")
public void handleOrder(String event) {
    // ...
}
```

For DMLC, the `concurrency` attribute is **a single integer** representing consumers per queue, not a `"2-4"` range as in SMLC. When configured on both annotation and factory, the annotation can override factory settings — verify at runtime to know actual consumer counts.

### 12.5. Spring TaskExecutor `queueCapacity` Is Not the SMLC Internal Message Queue

Consider a custom TaskExecutor:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Bean
ThreadPoolTaskExecutor listenerTaskExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(2);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(100);
    executor.setThreadNamePrefix("rabbit-listener-");
    executor.initialize();
    return executor;
}
```

**This is just an executor bean**, not yet wired to a container. If assigned as SMLC's `taskExecutor`, it executes **consumer invoker tasks**, not meaning RabbitMQ sends 100 extra messages or sets the internal SMLC queue size to 100. In Java/Spring `ThreadPoolTaskExecutor`, the pool expands threads up to max per queue scheduling rules; a large `queueCapacity` can queue tasks before the pool even grows from core to max.

To keep **four consumer invokers genuinely running**, normally provision enough threads for the target consumer count; never treat high `queueCapacity` as a substitute for thread availability.

### 12.6. If You Have a Separate Executor for **Business Jobs**

If the handler hands off to a `businessTaskExecutor`:

- `businessTaskExecutor.queueCapacity` represents how many enqueued business tasks can **wait** at that layer.
- Do not let the listener return success/ACK before those tasks **commit**.
- Implement async completion handling, thread safety, and controlled local saturation.
- Emit separate metrics for `businessTaskExecutor.activeCount` and `businessTaskExecutor.queue.size` instead of one generic `queue_size` metric.

### 12.7. `batchSize` and `messagesPerAck` Can Affect Effective Prefetch

Spring containers provide `batchSize` (SMLC) and `messagesPerAck` (DMLC) to reduce ACKs or process batches. Spring docs note that when certain batch/ACK settings exceed `prefetchCount`, the container may **raise effective prefetch** to satisfy the batch.

Thus if you configure `prefetch=5` alongside `batchSize=50`, never assume runtime caps Unacked at five. Check container type, version, and computed settings.

Source: [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html).

## 13. Multiple Pods: Multiply Numbers Across the Whole Fleet

Suppose a deployment runs four pods, each with an SMLC of four consumers and prefetch 25.

```text
Pods                  = 4
Consumers per pod     = 4
Total consumers       = 16
Prefetch per consumer = 25

Unacked upper bound ≈ 16 × 25 = 400
```

If Kubernetes HPA scales to 12 pods, the same config becomes **48 consumers × 25 = 1200 Unacked**.

This resource shift happens even without **touching `prefetch`** in `application.yml`. Connections/channels, database connections, and external API calls can scale up at the same time.

### 13.1. Consumer Scale-Out and the Database Pool

Suppose the DB allows at most 60 concurrent connections, each pod has a pool of 15, and HPA scales to 12 pods:

```text
Theoretical DB pool demand    = 12 × 15 = 180
Database max active connections = 60
```

Adding RabbitMQ consumers can drive **DB latency up**, raise Unacked, and increase timeout errors. Lower concurrency, add rate limiters, or scale downstream instead of scaling consumers further.

### 13.2. A Single Queue Does Not Scale Infinitely

A single queue has internal processing limits at its node/queue leader; adding consumers cannot surpass the limits of the queue, broker CPU, disk, replication, network, or downstream. At very high workloads, you may need to **shard across multiple queues by key**, accepting ordering/routing trade-offs.

### 13.3. Fairness and Prefetch

A slow worker with large prefetch can hoard Unacked deliveries while fast workers starve. Smaller prefetch helps distribute work **more fairly by ACK rate**, though without guaranteeing strict round-robin or exact percentage splits.

## 14. Processing Order and Wrong-ACK Risks in Worker Pools

### 14.1. High Prefetch Does Not Guarantee Completion Order

A consumer with prefetch=10 can receive D1..D10 in order. If the app dispatches them to an executor with multiple workers, D2 finishing before D1 is normal.

```text
Delivered order: D1, D2, D3
Business commit: D2, D3, D1
```

If business logic requires `OrderCreated` before `OrderCancelled` for the same `orderId`, apply version checks, partition by key, or process sequentially as appropriate.

### 14.2. Never Casually Use `ACK multiple=true` Under Parallelism

```java
// Task D3 finishes before D1, D2.
// WRONG if D1/D2 have not committed:
channel.basicAck(deliveryTagOfD3, true);
```

`multiple=true` ACKs **all Unacked deliveries ≤ tag** on the channel, potentially ACKing unprocessed D1/D2. Java client docs highlight this hazard when acknowledgement occurs off the callback thread.

**With a worker pool sharing a channel:** ACK each delivery individually via `basicAck(tag,false)`, prevent double ACKs, and coordinate channel lifecycle/recovery. A simpler way to limit risk is one consumer/channel executing business handlers sequentially.

### 14.3. Redelivery Makes Business Attempts Differ from Publish Count

When a worker crashes holding many Unacked deliveries, the broker can requeue and redeliver them. Setting huge prefetch means **more deliveries may be mid-flight** at crash time. Consumers need idempotency for the gap "DB committed, ACK not yet received by broker."

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant A as Worker A
    participant DB as Database
    participant B as Worker B
    Q->>A: Deliver event E-42
    A->>DB: Commit business effect E-42
    A--xQ: ACK lost due to crash
    Q->>B: Redeliver E-42
    B->>DB: Check idempotency key E-42
    DB-->>B: Already processed, skip duplicate side effect
    B->>Q: basicAck
```

## 15. Consumer Prefetch vs. Publisher Flow Control and Queue Length

These settings live at **different layers**:

| Mechanism | Location | What Is Limited? | Effect When Threshold Hit |
|---|---|---|---|
| Consumer prefetch (`basic.qos`) | Broker → consumer | Unacked deliveries | Pauses further delivery to that consumer |
| Consumer/concurrency count | Application/container | Consumer registrations/handlers | Increases/decreases parallel processing |
| Executor `queueCapacity` | Application RAM | `Runnable`s waiting in executor | Rejection or policy action when full |
| Queue `max-length` / `max-length-bytes` | Broker queue | Length/bytes per queue policy semantics | Drop-head or reject-publish |
| Publisher confirms window | Publisher | Unconfirmed publishes awaiting ACK/NACK | Publisher backpressure when window full |
| Broker resource alarm / connection blocking | Broker/node | Safe memory/disk | Publishers flow-controlled/blocked by RabbitMQ |
| Outbox relay batch/rate limit | Producer application/DB | Rate at which events are published | Keeps work durable in outbox instead of flooding |

### 15.1. Wrong Adjustment Example

```text
Symptom: broker Ready climbing rapidly.
Wrong action: raise prefetch 10 → 1000.
Result: more Unacked, yet DB remains saturated.

Better action:
  measure active handlers / latency / DB pool / ACK rate;
  optimize downstream or add bounded workers;
  set bounded prefetch and producer backpressure.
```

### 15.2. Quorum Queues and Prefetch

Quorum queues have specific QoS/prefetch caps and throttling behaviors. Use per-consumer prefetch, never global QoS; monitor leader health and replication if consumer delays coincide with publisher confirm latency. Quorum queues do not turn `prefetch` into a thread pool.

## 16. Observing via RabbitMQ Management, CLI, and Application Metrics

### 16.1. Broker Metrics

In the UI for `orders.work`:

- How is `Ready` rising/falling?
- Is `Unacked` hitting roughly `C×P`?
- What is `Consumers` across the entire fleet?
- Are delivery/ACK/redelivery rates fluctuating?
- Are queue type, overflow/TTL, DLX, and cluster health appropriate?
- Are any connections blocked or disk/memory alarms active?

Read-only CLI commands on the proper vhost:

```bash
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers

rabbitmqctl list_channels connection number \
  consumer_count messages_unacknowledged
```

In PowerShell, put each command on one line or use PowerShell line-continuation syntax; trailing backslashes are Bash style. Never run policy-modifying or purge commands merely to observe.

### 16.2. Application Metrics

| Suggested Metric | Meaning |
|---|---|
| `rabbit_consumer_configured_prefetch` | Configured value P |
| `rabbit_consumers_active` | Actual consumer registrations |
| `business_handlers_active` | Currently executing handlers |
| `business_processing_latency_seconds` | Processing latency p50/p95/p99 |
| `business_tasks_completed_total` | Successful business commits |
| `business_executor_queue_depth` | `Runnable`s waiting in executor |
| `business_executor_rejections_total` | Task rejections due to full queue |
| `consumer_ack_total` / `consumer_nack_total` | Completed or rejected deliveries |
| `consumer_redelivery_total` | Broker redeliveries |
| `outbox_pending_events` | Durable unpublished backlog |
| `db_pool_active` / `db_pool_pending` | Database contention |
| `consumer_oldest_unacked_age_seconds` | Longest-held delivery (if instrumented) |
| `jvm_heap_used_bytes` / `process_rss_bytes` | Actual memory footprint |
| `publisher_confirm_latency_seconds` | Is broker/publisher side slowing down? |

Metric names are **instrumentation suggestions**, not claims that a RabbitMQ exporter provides these exact names. Never use `eventId` as a Prometheus label due to high cardinality; use access-controlled logs/tracing instead.

### 16.3. Incident Analysis Example

```text
queue_ready                  = 0
queue_unacked                = 200
consumers                    = 4
prefetch                     = 50
business_handlers_active     = 4
business_executor_queue      = 180
db_pool_pending              = 25
ack_rate                     = 10 msg/s
publisher_rate               = 80 msg/s
```

This is an **illustrative snapshot**; numbers across components are not necessarily captured at the exact same instant.

Observations:

- `4×50=200` Unacked matches the credit ceiling.
- Only four handlers are actively running despite 200 outstanding deliveries.
- Executor queue of 180 tasks indicates work is piling up in RAM; more tasks may sit in other layers.
- DB pool pending points to a downstream bottleneck.
- Publisher outpaces ACKs, so broker Ready **may climb again** once Unacked remains pinned at 200.
- Raising prefetch to 500 risks more Unacked/memory without fixing DB contention.

## 17. Systematic Configuration and Throttling Strategy

### Step 1 — Measure Service Time and Bottlenecks

Collect p50/p95/p99 latency, CPU, database pool, remote API rate limits, payload size, queue Ready/Unacked, ACK rate, and resource alarms. Do not start by changing prefetch before locating the bottleneck.

### Step 2 — Define the Concurrency Budget

If the database supports at most 40 concurrent business transactions for this workload, do not configure 100 consumers across pods opening simultaneous transactions. Allocate the budget across pods and peer services.

### Step 3 — Pick P Large Enough to Feed C, Not Too Large

If business handlers are slow with no internal pool, small P (e.g., 1–10 to start) reduces Unacked and duplication exposure. If processing is fast or network RTT is high, benchmark larger P carefully. Never default to P=0.

### Step 4 — Bound Local Buffers

If adding an application executor, set finite `queueCapacity`, track active count and queue depth, and define a full-queue policy. For SMLC, understand that `taskExecutor` runs consumer invokers—do not confuse it with the internal handoff queue.

### Step 5 — Control the Publishing Source

If ACK rate lags behind arrival rate over sustained periods, slow the publisher/outbox relay, bound outstanding confirms, throttle new work generation, or scale downstream appropriately. Do not expect prefetch to stop publishers from sending.

### Step 6 — Audit ACKs, Retries, and Fault Tolerance

Ensure ACK after commit, manual ACK on the matching channel/tag, bounded retry/backoff, DLQ, and idempotency. If using batch ACKs or async work, verify max Unacked and duplicate exposure on worker crash.

### Step 7 — Change One Variable and Re-Measure

Never alter P, C, T, K, and HPA simultaneously. Run controlled experiments:

- Hold C, T, K fixed; vary P.
- Hold P, T, K fixed; vary C if architecture allows.
- Hold P, C, K fixed; vary T to observe downstream saturation.
- Hold P, C, T fixed; test K and overload behavior, measuring tail latency/memory.

### Step 8 — Document Trade-offs

Pick the setup meeting throughput/latency goals while keeping **Unacked, memory, DLQ/retries, and database pool** within budget. Do not copy idealized benchmark settings into production if traffic bursts and failure recovery differ.

## 18. Step-by-Step Hands-On Exercises

### Experiment A — Increase Prefetch, Hold Concurrency Constant

1. Run `PrefetchVsConcurrencyLab 1 1` on a new queue.
2. Run `PrefetchVsConcurrencyLab 20 1` on a new queue.
3. Record total duration, throughput, and peak active handlers.
4. Watch Ready/Unacked in the UI while processing runs.
5. Explain why prefetch=20 does not result in 20 running tasks.

**Expected:** peak active handlers remain ≤1 in both runs. Unacked can rise at P=20; throughput may shift slightly or moderately due to RTT/dispatch overhead, but does not automatically jump 20×.

### Experiment B — Increase Consumers, Hold Prefetch Constant

1. Run `1 1`.
2. Run `1 4`.
3. Measure peak active handlers, throughput, and per-consumer message counts.
4. Verify RabbitMQ Management UI shows four consumers while running.
5. Explain when a DB bottleneck prevents scaling C from helping.

### Experiment C — Large Prefetch and Multiple Consumers

1. Run `10 4`.
2. Observe Unacked approaching 40 at a point in time.
3. Compare against peak active handlers (at most four).
4. Pause one worker in an **isolated lab** and watch messages accumulate.
5. Discuss why a slow worker can pre-hold many deliveries.

### Experiment D — Executor `queueCapacity`

Design a simulated workload with two threads, queue capacity two tasks, and a fast ingress source:

1. Count active threads and queued tasks separately.
2. When the executor fills, capture `RejectedExecutionException`.
3. Verify the test never ACKs uncommitted messages.
4. Simulate graceful shutdown; decide which tasks finish and which messages redeliver.
5. Expand `queueCapacity` and observe tail latency/RAM.

**Never run infinite hot requeues or unbounded queues on a shared broker.**

### Experiment E — Spring SMLC vs. DMLC

1. Use the same queue/payload, same prefetch, and equivalent consumer count.
2. Configure SMLC; observe listener thread names and internal handoff behavior.
3. Configure DMLC separately; observe Java client callback threads.
4. Inspect thread dumps and executor metrics.
5. Conclude where `queueCapacity` holds **consumer invoker tasks** vs. **business tasks**.

### Experiment F — Early ACK and Lost Work

On a **lab-only** queue:

1. Consumer receives a message and ACKs **right after enqueuing** into an in-memory executor.
2. Kill the process **before the business task runs**.
3. Confirm the task can be lost even though broker Ready/Unacked dropped to 0.
4. Switch to ACKing after processing/commit.
5. Repeat and explain why manual ACK only helps when placed **at the right point**.

### Experiment G — Calculate Upper Bounds

Suppose:

```text
Pod count = 6
Current SMLC concurrency = 3
SMLC max-concurrency = 6
Prefetch per consumer = 12
Application work pool = 10 threads/pod
Local executor queueCapacity = 50 tasks/pod
```

Calculate:

- At current concurrency, fleet consumers = **18**.
- Current Unacked upper bound per prefetch = **216**.
- When each pod scales to six consumers: fleet = **36 consumers**, Unacked upper bound = **432**.
- Max combined business pool workers = **60 threads**, if not constrained by listener model and downstream.
- Total local queue capacity = **300 queued tasks**, which **does not** mean RabbitMQ grants 300 extra deliveries beyond the Unacked upper bound if ACK occurs only after business completion.

## 19. Frequently Asked Questions

### 19.1. Does Raising Prefetch Drain RabbitMQ Queue Ready Faster?

Possibly, because the broker shifts messages from Ready to Unacked faster. However, **Ready dropping does not prove business throughput increased**. Track ACK rate and business commit counts.

### 19.2. What If `prefetch=1` and I Have Ten Threads?

With **one consumer**, the broker issues only one Unacked delivery, leaving threads idle. With **ten consumers**, each at prefetch=1 can hold ten concurrent deliveries if framework/executor/downstream support it.

### 19.3. If `threads=1` and `prefetch=100`, Where Do Messages Sit?

One delivery is actively executing; others may already be delivered and waiting in Java client dispatch, SMLC internal handoff, or an application queue depending on architecture. The broker records them as **Unacked**, no longer Ready.

### 19.4. Does Increasing Executor `queueCapacity` from 100 to 10,000 Speed Up Processing?

Not automatically. It mainly increases how many tasks **can wait** without rejection. With worker threads and DB throughput unchanged, a longer queue increases latency and memory usage, worsening crash impact.

### 19.5. Are Spring SMLC's Internal Queue and Executor Queue the Same?

No. SMLC has an internal handoff queue for deliveries; `TaskExecutor` runs consumer invokers. Executor `queueCapacity` controls the **executor's task queue**, not "prefetch" or a direct cap on the handoff queue.

### 19.6. Does DMLC Need a `ThreadPoolTaskExecutor`?

It needs a Java client dispatch executor with enough threads to execute listener callbacks; the DMLC container's `taskExecutor` mainly handles monitoring tasks. You can configure the executor on `CachingConnectionFactory` to control the Java client dispatch pool.

### 19.7. What Is the Best Prefetch Value?

There is no universal number. Measure throughput, latency, CPU, DB/API saturation, RAM, duplicate/retry exposure, and queue fairness on real workloads. Start modestly, raise gradually if workers starve for deliveries; lower when Unacked swells and downstream chokes.

### 19.8. Does Prefetch 0 Mean the Broker Stops Consuming?

No. RabbitMQ treats `prefetch=0` as **unlimited**, subject to other broker/queue-type limits.

### 19.9. Does Prefetch Limit Message Bytes?

Prefetch counts **deliveries**, not bytes. 100 tiny messages and 100 5 MiB messages do not carry the same RAM cost. Add explicit byte budgets and resource limits.

### 19.10. Why Not ACK and Push to Redis / an Internal Task Queue?

That works if you deliberately **transfer durability responsibility** to another system and verify handoff reliability. ACK RabbitMQ only after the task is durably persisted at the alternative destination with retry mechanisms. ACKing and dropping into a RAM-only queue risks work loss on process death.

## 20. Safe Implementation Checklist

- [ ] Clearly distinguished prefetch, consumer count, business thread count, and executor queue capacity.
- [ ] `basicQos` called before `basicConsume` in Java examples as designed.
- [ ] Not using `prefetch=0` mistakenly thinking it means "0 messages."
- [ ] On RabbitMQ 4.3+, not relying on default global QoS prefetch; quorum queues use per-consumer prefetch.
- [ ] Verified actual consumer count across all pods and channels.
- [ ] `C×P` fits within Unacked and memory budgets, accounting for payload bytes.
- [ ] Thread pools suffice to run consumer invokers (SMLC) or Java client dispatch (DMLC).
- [ ] Distinguished Spring SMLC internal handoff queue from `TaskExecutor.queueCapacity`.
- [ ] Application executor queues are bounded with explicit full-queue handling.
- [ ] Never ACK when a task is merely enqueued in RAM.
- [ ] ACK after business commit, with idempotency guarding redeliveries.
- [ ] If ACKing from another worker thread, use `multiple=false` and manage channel lifecycles safely.
- [ ] No infinite hot requeues when executors saturate or backends are unavailable.
- [ ] Concurrency never exceeds DB/API downstream budgets.
- [ ] Monitoring Ready, Unacked, ACK rate, active handlers, local queue depth, thread rejections, and heap/RSS.
- [ ] Checked effective prefetch whenever Spring `batchSize`/`messagesPerAck` increases.
- [ ] Queue length policies, publisher confirm windows, and consumer prefetch managed **separately**.
- [ ] Planned pod scale-out without unintentionally multiplying consumers and DB connections.
- [ ] Tested graceful shutdown, channel close, and redelivery while Unacked remain.
- [ ] Never use production queues or shared brokers to test memory overload or premature ACKs.
- [ ] Logs avoid sensitive payloads; metrics avoid high-cardinality `eventId` labels.

## 21. Summary and References

**Six key points to remember:**

1. **Prefetch is pre-delivered Unacked count**, not thread count. `prefetch=20` can simply stack waiting messages at the client if the handler runs sequentially.
2. **Concurrency determines handler parallelism**, though still constrained by Java client/Spring dispatch, CPU, databases, and downstream APIs. Consumer count and thread count **are not always identical**.
3. **Internal queues come in multiple forms**: Java client dispatch queue, SMLC handoff queue, application executor queue, and outbox backlog. `queueCapacity` is neither prefetch nor broker Ready.
4. **Prefetch and consumer count multiply the Unacked upper bound**: `U≤C×P` when P>0 with uniform settings. This impacts memory, fairness, redelivery exposure, and shutdown.
5. **ACKing right after RAM enqueue is dangerous**: the broker considers the task done before the business worker executes it. ACK after commit with idempotency and bounded backpressure.
6. **Flow control is an end-to-end problem**: align producer/outbox, broker flow control, queue policies, prefetch, listener concurrency, local buffering, and downstream capacity.

Official documentation:

1. [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): `basic.qos`, per-consumer prefetch, `prefetch=0`, global QoS deprecation since 4.3.
2. [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): concurrency, consumer lifecycle, prefetch, and acknowledgement timeout.
3. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): Ready/Unacked, ACK/NACK, delivery tags, and prefetch interactions.
4. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): consumer dispatch executor, per-channel ordering, channel thread safety, and `multiple=false` ACK from workers.
5. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): QoS restrictions, durable queues, leader health, and retry/delivery limits.
6. [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): queue `max-length`, `overflow=reject-publish`, and publisher impact.
7. [RabbitMQ — Alarms and Network Flow Control](https://www.rabbitmq.com/docs/alarms): memory/disk alarms and publisher connection blocking.
8. [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): SMLC internal queue and DMLC direct callback model.
9. [Spring AMQP — Threading and Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/threading.html): listener `taskExecutor` vs. RabbitMQ Java client executor.
10. [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): `concurrentConsumers`, `maxConcurrentConsumers`, and `consumersPerQueue`.
11. [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): prefetch, batch size, `messagesPerAck`, and acknowledge modes.
12. [Spring AMQP — Async Listener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): ACKing after async completion and failure handling.

Accurately understanding that **prefetch bounds pre-delivered messages**, **threads bound parallel execution**, and **internal queues bound waiting application work** lets you tune RabbitMQ by metrics rather than guessing numbers. When all three layers are aligned alongside timely ACKs, retries, and idempotency, the system scales effectively without turning backlogs into message loss or out-of-memory failures.
