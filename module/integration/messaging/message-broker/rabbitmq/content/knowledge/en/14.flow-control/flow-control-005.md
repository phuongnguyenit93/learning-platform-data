# Load Limiting When Consumers Process Uneven Fast and Slow Tasks in RabbitMQ

## 1. Problem Statement and Learning Objectives

Suppose **Billing Service** reads events from queue `billing.jobs.q`. There are two kinds of work:

- **Fast tasks:** validate data and update one field, taking around 20–40 ms.
- **Slow tasks:** call an external invoicing system, taking 300 ms, 2 seconds, or longer when downstream is overloaded.

We register two consumers on the same queue. One consumer usually finishes quickly, while the other usually finishes slowly. If RabbitMQ pre-delivers too many messages to the slow consumer before it finishes, those messages stay **Unacked**, no longer Ready for the fast consumer to pick up. The team may witness a confusing scenario: *the fast consumer sits idle while remaining work stays stuck at the slow consumer*.

The fix is not simply "add more consumers." You must coordinate **prefetch, acknowledgements, concurrency, thread/DB/API limits, workload classification, and system observability** to achieve good throughput without hoarding messages inside clients.

This lesson belongs to the **Flow Control** chapter, module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: building asynchronous messaging with exchanges, queues, bindings, routing, Java or Spring AMQP; practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, security, and cluster operations.

### After This Lesson, You Will Be Able To

1. Explain how RabbitMQ distributes deliveries when **competing consumers** run at different speeds.
2. Distinguish **consumer count**, **prefetch**, **Unacked deliveries**, **actively executing business tasks**, and **consumer capacity**.
3. Choose low or high prefetch considering latency, throughput, fairness, payload size, and processing-time skew.
4. Understand why `prefetch=1` helps stop slow consumers from hoarding many messages, though it does not always yield maximum throughput.
5. Write a Java client using separate channels and manual ack to compare prefetch 1 vs. prefetch 20.
6. Bound parallel processing with a **bounded worker pool/semaphore**, avoiding unbounded queues in the JVM.
7. Configure Spring AMQP `SimpleMessageListenerContainer` (SMLC) or `DirectMessageListenerContainer` (DMLC) for uneven tasks.
8. Design queue splitting by task type, avoid head-of-line blocking, protect downstream, and handle retries/DLQs.
9. Build measurements based on `messages_ready`, `messages_unacknowledged`, consumer capacity, p95/p99 latency, executor queue depth, and ACK rate.
10. Test scaling consumers up/down, failover, timeouts, duplicate handling, and graceful shutdown.

> **Scope:** `basic.consume`, `basic.qos`, `basic.ack`, and `basic.nack` refer to **RabbitMQ AMQP 0-9-1**. Semantics for RabbitMQ Streams, AMQP 1.0, or other brokers may differ.

## 2. Concepts to Keep Separate

| Concept | Meaning | Do Not Confuse With |
| --- | --- | --- |
| **Queue Ready** | Messages in the queue ready to be delivered | Total unfinished business messages |
| **Unacked** | Delivered messages without a valid ACK yet | Messages actively burning CPU |
| **Consumer subscription** | A `basic.consume` registration with a consumer tag | A JVM/pod or a business thread |
| **Prefetch** | Max Unacked delivery window RabbitMQ grants a consumer | Business thread count or retry count |
| **Client dispatch thread** | Library thread invoking delivery callbacks | A dedicated thread per consumer by default |
| **Business worker** | Task handling database, HTTP, CPU, etc. | The delivery callback itself having to run inline |
| **ACK** | Consumer notifying the broker a delivery succeeded | Publisher confirm ACK |
| **Consumer capacity** | Indicator of how often the queue can immediately deliver to consumers | CPU metrics or business throughput |
| **Backpressure** | Mechanism limiting intake/push when downstream falls behind | Simply letting queue length grow infinitely |

A service can use **one connection and two channels**, two consumers with prefetch 20 each, yet only **two business threads** executing inline. Under sufficient backlog, the broker can deliver around **40 Unacked messages** across the two consumers; that does not mean 40 tasks are running.

### Ready and Unacked Explain the "Empty" Queue Illusion

Example:

```text
RabbitMQ queue billing.jobs.q

Ready         = 0
Unacked       = 40
Fast consumer = 20 delivered, can process quickly
Slow consumer = 20 delivered, processing sequentially very slowly

Management UI shows Ready=0.
Yet UNFINISHED work still exists in the Unacked state.
```

Once the fast consumer finishes its 20 deliveries and becomes idle, it cannot arbitrarily "steal back" the 20 deliveries already issued to the slow consumer. Those deliveries must be ACKed, NACKed/requeued, or reclaimed by the broker per rules when the channel/connection drops or other conditions occur.

## 3. Two Consumers, Two Speeds: How Does RabbitMQ Distribute?

### 3.1. Illustrative Scenario

A queue holds **40 Ready messages**, with fast consumer A and slow consumer B. Both use **manual acknowledgement** and process **synchronously inside the callback**.

| Worker | Illustrative Processing Time | Ideal Max Capacity (One Task at a Time) |
| --- | ---: | ---: |
| A — Fast | 20 ms/message | ~50 messages/second |
| B — Slow | 350 ms/message | ~2.86 messages/second |

Capacity numbers are simple calculations ignoring network/broker overhead, not real benchmark outputs.

### 3.2. `Prefetch = 20`: Work Can Be Skewed and Held

If both consumers receive ~20 messages upfront:

```mermaid
flowchart LR
    Q["billing.jobs.q<br/>40 initial Ready"] -->|"deliver 20"| A["Consumer A: fast<br/>20 initial Unacked"]
    Q -->|"deliver 20"| B["Consumer B: slow<br/>20 initial Unacked"]
    A -->|"Fast ACKs"| DONE1["Finishes its share"]
    B -->|"Slow per-message ACKs"| DONE2["Many deliveries held at B"]
```

A can finish its 20 messages rapidly, yet **the 20 messages delivered to B still belong to B until ACK/NACK or valid reclamation**. Once the queue has no Ready messages left, A has no new messages to pull despite spare capacity.

This is the phenomenon where **excessively large prefetch lets a slow consumer hold part of the backlog**, sometimes informally called *prefetch hoarding*. RabbitMQ is not intentionally favoring B; the broker normally sees only **credit/prefetch and delivery state**, unable to predict how many milliseconds a business task will take.

### 3.3. `Prefetch = 1`: Refill Upon Each ACK

```mermaid
sequenceDiagram
    participant Q as RabbitMQ Queue
    participant A as Consumer A (20 ms)
    participant B as Consumer B (350 ms)
    Q-->>A: Delivery A1 (prefetch=1)
    Q-->>B: Delivery B1 (prefetch=1)
    A->>Q: ACK A1
    Q-->>A: Delivery A2
    A->>Q: ACK A2
    Q-->>A: Delivery A3
    A->>Q: ACK A3
    Q-->>A: Delivery A4
    B->>Q: ACK B1
    Q-->>B: Delivery B2
```

With prefetch 1, **each consumer holds at most one unacked delivery** under normal throttling. A ACKs quickly and soon receives more; B processes slowly and receives nothing further while holding its one delivery.

Outcome: A gets the opportunity to process **far more messages** than B, rather than watching a batch sit stranded at B.

### 3.4. No Promise of Absolute Fairness

RabbitMQ typically distributes deliveries among eligible consumers in round-robin fashion, factoring in **prefetch credit, consumer priorities, subscription state, queue type, load, and contention**. However:

- `prefetch=1` does not guarantee every consumer receives an equal count; nor is equality desirable when capacities differ.
- It does not guarantee an exact 95:5 delivery split between A and B.
- It does not guarantee business completion order matches queue order.
- It does not speed up a message that must call an external API for 30 seconds.
- If A and B run in the same process sharing a saturated resource, adding consumers may not raise throughput.

**Accurate takeaway:** Low prefetch **reduces how many messages a slow consumer can hoard**, allowing the broker to adapt dynamically to speed differences after every ACK.

## 4. RabbitMQ's `basic.qos` / Prefetch Mechanism

### 4.1. Manual Ack Creates a Sliding Window

With the Java client:

```java
Channel channel = connection.createChannel();

channel.basicQos(1); // prefetchCount = 1
channel.basicConsume(
        "billing.jobs.q",
        false, // autoAck=false
        deliverCallback,
        cancelCallback);
```

RabbitMQ delivers to the consumer until its **unacked** count hits prefetch. Once full, the broker stops delivering more to that consumer until an ACK/NACK lowers the in-flight count.

Example:

```text
Prefetch = 3

Start:    Unacked = 0  → can deliver 3
Deliver1: Unacked = 1
Deliver2: Unacked = 2
Deliver3: Unacked = 3  → pause delivering more

ACK tag 1: Unacked = 2  → can deliver 1 more
Deliver4:  Unacked = 3
```

This throttles **held deliveries**, without automatically throttling CPU, database connections, thread pool submissions, or total publisher traffic.

### 4.2. RabbitMQ Normally Applies Prefetch **Per Consumer**

AMQP 0-9-1 describes QoS at channel/connection scope, yet RabbitMQ has a practical extension: with standard `basicQos(n)` (equivalent to `global=false`), **each new consumer on the channel gets its own window of n**.

Example:

```java
channel.basicQos(5); // per-consumer limit

channel.basicConsume("queue.one", false, callback1, cancel1);
channel.basicConsume("queue.two", false, callback2, cancel2);
```

These two subscriptions can hold ~**10 Unacked deliveries** combined, not 5 for the whole channel.

The `global=true` flag for a shared channel limit adds coordination overhead and **is deprecated and disabled by default starting in RabbitMQ 4.3**. Do not build JVM-wide concurrency caps on this feature; use **application semaphores, pools, or limits**.

### 4.3. Meaning of Values

| Prefetch | Typical Effect | Notes |
| ---: | --- | --- |
| `1` | Each consumer holds around one unacked delivery | Helpful for slow/uneven tasks; can limit throughput under high RTT |
| `2–8` | Light pipelining without hoarding many messages | Good test range for heavy tasks and large payloads |
| `10–50` | Deeper pipelining | Measure RAM, fairness, long tasks, and downstream |
| `100–300` | Can maximize throughput for short, uniform tasks | Not a safe default for every workload |
| `0` | **Unlimited** per AMQP QoS | Risk of huge Unacked; some queues enforce internal caps |

**Ranges in this table are exploratory guidelines, not mandatory settings.** For instance, quorum queues enforce an internal max prefetch of **2,000** per current RabbitMQ docs even if an app requests more. Setting huge prefetch does not scale throughput linearly and shifts risk onto the client.

### 4.4. `basic.get` Is Not Protected by Prefetch

Do not write:

```java
channel.basicQos(1);
GetResponse first = channel.basicGet(queue, false);
GetResponse second = channel.basicGet(queue, false);
```

and assume the second call is blocked because `first` is unacked. RabbitMQ **does not apply QoS prefetch to `basic.get`**, even when `autoAck=false`.

For continuous workers needing prefetch, use **long-lived `basic.consume`** or Spring `@RabbitListener`; if insisting on the pull API, the application must self-limit Unacked deliveries.

### 4.5. Changing Prefetch While In-Flight Deliveries Exist

`basicQos` can be adjusted in some setups while running, yet **credits and in-flight frames** create natural races. Immediately after lowering prefetch, a consumer may briefly hold more Unacked than the new value.

Hence **lowering prefetch does not cancel or auto-requeue already delivered messages**. For major structural changes, a controlled rolling restart/drain is much easier to verify.

## 5. Large vs. Small Prefetch: Multi-Axis Comparison

| Requirement | Low Prefetch | High Prefetch |
| --- | --- | --- |
| Ultra-fast tasks, high RTT | May starve for messages between ACKs | Can boost throughput |
| Slow tasks, wide processing skew | **Reduces deliveries hoarded by slow consumer** | Prone to hoarding; queue Ready drops yet work stalls |
| Very large messages | Caps body memory inside client | High heap/memory pressure |
| Balance across fast/slow instances | Usually better | Easy to skew pre-delivered batches |
| Strict ordering required | Helpful if consumer/business tasks are also bounded | Increases disorder when workers run concurrently |
| High network latency, tiny jobs | Can reduce throughput | Hides RTT via pipelining |
| One consumer hits a slow DB | Few pending on that consumer | Many Unacked cannot move immediately to other workers |
| Heavily loaded broker/cluster | Less client buffering, though more ACK/dispatch round-trips | Many Unacked, memory pressure, recovery bursts |
| Want next message quickly after ACK | Must wait for ACK to restore credit | Next message may already be prefetched |

**There is no "prefetch=1 for all production" rule.** It is often beneficial for uneven workloads, yet can hurt throughput for ultra-fast consumers over high-latency networks. Benchmark against real workloads.

### Quantitative Hoarding Example

```text
Queue holds 100 messages.
2 consumers: A fast, B slow.
Prefetch = 50.

Possible outcome:
  A delivered 50 → finishes in ~1 second
  B delivered 50 → takes many seconds to finish

Ready = 0 even while A sits idle.
B's 49 Unacked messages cannot automatically move to A.

If prefetch = 1:
  B holds at most ~1 message.
  A ACKs fast and keeps draining the Ready backlog.
```

This assumes delivery scheduling lets both consumers pull large batches. Actual splits vary by subscription timing, callback scheduling, and broker state; **watch per-consumer Unacked**, not an exact 50/50 split.

## 6. Separating Delivery Throttling from Business Concurrency Throttling

A setup might look like:

```text
RabbitMQ:
  consumers = 4
  prefetch per consumer = 20
  potential total Unacked ≈ 80

Application:
  business worker pool = 6 threads
  DB connection pool = 4 connections
  external API concurrency = 3
```

Actual concurrent business work may be capped at **3** by the external API, even though the broker delivered 80 messages and the business pool has 6 threads.

### 6.1. Chain of Queues

```mermaid
flowchart LR
    Q["RabbitMQ queue<br/>Ready"] --> P["Consumer deliveries<br/>Unacked / Prefetch"]
    P --> CQ["Client / executor queue<br/>Pending tasks"]
    CQ --> W["Business worker slots"]
    W --> DB["DB pool / HTTP API<br/>downstream capacity"]
```

If a consumer callback immediately submits to an **unbounded executor queue**, backlog simply moves from the **broker queue** into **JVM memory**. RabbitMQ may show Ready near 0 while Unacked is huge; the slow service is still not helped.

**Three separate limits to coordinate:**

1. **Consumer count:** how many subscriptions receive deliveries.
2. **Prefetch:** max unacked deliveries held per subscription.
3. **Business concurrency:** how many business tasks execute simultaneously (plus separate DB/HTTP caps).

### 6.2. Bounded Workload Pattern

If delegating callbacks to a worker pool:

```text
prefetch per consumer = 4
JVM-wide business executor slots = 8
bounded pending task capacity = 0..8
DB connections reserved for consumer = 6
HTTP downstream max concurrency = 4
```

Ensure **total delivered + queued messages** stays within design limits, especially when one JVM hosts multiple consumers. `Executors.newFixedThreadPool(8)` alone is unsafe because Java's fixed pool uses an **unbounded** internal queue.

Acquire a **semaphore before submitting**, or use `ThreadPoolExecutor` with a bounded queue, safe rejection policy, modest prefetch, and proper per-channel ACKs.

### 6.3. When Processing Threads Differ from Callback Threads

RabbitMQ Java client allows ACKing an individual delivery from another thread under proper usage, provided:

- ACK/NACK uses the **exact receiving channel** and **exact delivery tag**.
- When workers finish out of order, **never use `multiple=true`** as it may ACK unfinished messages.
- Avoid sharing one channel for **concurrent publishing** across threads.
- Manage channel lifetimes during long tasks, cancellation, shutdown, and reconnect.
- If the channel drops before ACK, deliveries may redeliver: business logic must be **idempotent**.

If async processing is unnecessary, **inline processing followed by ACK** inside the callback is simpler and less error-prone.

## 7. Sizing Needed Parallelism When Fast and Slow Tasks Mix

### 7.1. Little's Law as a Starting Estimate

If a service averages `λ` messages/second and each task occupies a worker for `W` seconds on average, required concurrent executing tasks are roughly:

\[
L \approx \lambda \times W
\]

Example:

```text
Target rate: 25 messages/second.
70% fast messages, 30 ms each.
30% slow messages, 600 ms each.

Average W
  = 0.70 × 0.030 + 0.30 × 0.600
  = 0.201 seconds/message

L ≈ 25 × 0.201 ≈ 5.025
```

You need **at least ~6 task slots** to have a chance at the target under ideal conditions, before accounting for headroom, p95/p99, and downstream limits.

### 7.2. Few Slow Tasks Can Dominate Worker Time

```text
25/s workload:
  fast: 17.5/s × 0.03s = 0.525 average slots
  slow:  7.5/s × 0.60s = 4.500 average slots
  total                = 5.025 slots

Only 30% slow messages consume
~4.5 / 5.025 ≈ 89.6% of total worker-time.
```

**Conclusion:** You cannot size prefetch and consumers purely by message counts per type; you must measure **processing time distributions** and downstream costs.

### 7.3. Approximate Formula for Inline Consumers

When each consumer handles **one task at a time**, ideal capacity of consumer `i` is roughly:

\[
\mu_i \lesssim \frac{1}{W_i}
\]

Actual total throughput cannot exceed:

\[
\lambda_{\text{processed}}
\lesssim \min\left(\lambda_{\text{incoming}}, \sum_i \mu_i, \mu_{\text{downstream}}\right)
\]

Where `µdownstream` is the effective cap of database/API/CPU/queue. This formula ignores overhead, head-of-line blocking, networking, task skew, replication, and errors, so it is **only a starting point for benchmarking**.

### 7.4. Do Not Mix Message Types with Different SLAs in One Pool

Suppose two classes exist:

- **Fast SLA:** finish within 100 ms.
- **Slow SLA:** third-party batch that may take 5 seconds.

Mixing both in the same queue and consumer pool delays fast jobs not only via total throughput, but because **a callback already executing a slow job cannot start the next fast job** if running sequentially.

A better architecture is usually **routing by workload class** before queues, with separate pools and limits.

## 8. Routing Fast and Slow Tasks Using Exchanges and Queues

### 8.1. When Is a Shared Queue Reasonable?

One queue with competing consumers makes sense when:

- Tasks are relatively uniform.
- All messages share similar SLAs, retries, and resource profiles.
- Consumers handle all event types without needing isolated limits.
- Volume is modest and timing skew can be mitigated with low prefetch.
- No per-type ordering isolation is needed.

### 8.2. When Should You Split Queues?

Consider splitting when:

- Slow jobs cause **head-of-line delay** for fast jobs.
- Fast and slow workloads need different retries/DLQs, concurrency, or timeouts.
- One group calls a rate-limited API while the other performs fast local work.
- You need to scale workers independently or shed load on one group without halting the other.
- Slow payloads are huge and need low prefetch / longer retention.

Example topology:

```mermaid
flowchart LR
    P["Order / Billing Publisher"] --> X["billing.jobs<br/>topic exchange"]
    X -->|"jobs.fast.*"| F["billing.jobs.fast.q<br/>prefetch 8, concurrency 6"]
    X -->|"jobs.slow.*"| S["billing.jobs.slow.q<br/>prefetch 1, concurrency 2"]
    F --> FW["Fast worker pool<br/>Local DB"]
    S --> SW["Slow worker pool<br/>External API limiter"]
    F --> FD["Fast DLQ<br/>on error"]
    S --> SD["Slow DLQ / retry tiers"]
```

Publisher selects routing keys:

```text
billing.jobs (topic exchange)

jobs.fast.validate    → billing.jobs.fast.q
jobs.fast.update      → billing.jobs.fast.q
jobs.slow.invoice-api → billing.jobs.slow.q
jobs.slow.reconcile   → billing.jobs.slow.q
```

**Note:** Bindings are **system contracts**; producers should not dynamically switch them per run by "guessing" which job is slow. Split by event type, tenant, workload class, or contract version. Separate queues also need owners, permissions, DLXs, and retention policies.

### 8.3. Splitting Queues Does Not Guarantee Perfect Distribution

Even within a fast queue, a message can suddenly stall on a DB lock, GC, or downstream glitch. **Prefetch, manual ACK, and bounded concurrency remain necessary.** Splitting queues creates **load-isolation zones**; it does not exempt infrastructure from CPU/network/disk limits and quorum replication.

### 8.4. Consumer Priorities Do Not Replace Workload Classification

RabbitMQ supports **consumer priorities**: higher-priority consumers usually receive messages first while they have capacity; lower-priority consumers only receive work when higher-priority ones are blocked (e.g., prefetch exhausted). This prioritizes a worker group, yet:

- Does not know which message is fast or slow.
- Does not provide weighted fairness by processing time.
- Can starve lower-priority consumers.
- Does not replace API concurrency limiters or SLA-based queue splitting.

If strict ordering via **Single Active Consumer (SAC)** is required, only one active subscription receives deliveries at a time—completely different from parallel competing consumers. Do not enable SAC and expect fast/slow consumers to run concurrently.

## 9. Java Lab: Comparing Fast/Slow Consumers with Prefetch 1 and 20

The following lab runs on local RabbitMQ using one connection and separate channels. It creates two temporary **server-named, exclusive, non-durable** queues, sends 40 messages into each sequentially, and subscribes:

- **Fast consumer:** simulates ~20 ms/message.
- **Slow consumer:** simulates ~350 ms/message.
- Both consumers use **manual ACK**.
- Scenario A sets **prefetch=1**.
- Scenario B sets **prefetch=20**.

**Qualitative expectation:** At prefetch 1, `fast` typically handles most of the backlog while `slow` is busy. At prefetch 20, if the broker grants `slow` a large early batch, `fast` may finish early and idle while `slow` grinds through its assigned batch.

### 9.1. Prerequisites

- RabbitMQ running at `localhost:5672` with a user authorized to declare queues in the lab vhost.
- Java 17+.
- Compatible Maven dependency `com.rabbitmq:amqp-client`.

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.25.0</version>
</dependency>
```

Version is an API-compatible example; use your project's approved version and check security advisories.

### 9.2. Complete Java Program

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class UnevenConsumersPrefetchLab {
    private static final int MESSAGES = 40;

    private static String subscribe(
            Channel channel,
            String queue,
            int prefetch,
            long processingMillis,
            String label,
            AtomicInteger completed,
            CountDownLatch acked) throws Exception {

        // Each consumer on its own channel.
        channel.basicQos(prefetch);

        DeliverCallback callback = (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();

            try {
                // Simulate a fixed-speed business task.
                Thread.sleep(processingMillis);

                // In practice, ACK after validate + DB commit.
                channel.basicAck(tag, false);
                completed.incrementAndGet();
                acked.countDown();

            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                // Lab example: return to queue if unacked.
                // Production needs bounded retries and backoff.
                channel.basicNack(tag, false, true);
            }
        };

        return channel.basicConsume(
                queue, false, callback,
                consumerTag ->
                        System.out.println(label + " cancelled"));
    }

    private static void runScenario(
            Connection connection, int prefetch) throws Exception {

        try (Channel publisher = connection.createChannel();
             Channel fast = connection.createChannel();
             Channel slow = connection.createChannel()) {

            // Temporary queue owned by this connection.
            String queue = publisher.queueDeclare(
                    "", false, true, false, null).getQueue();

            // Populate data BEFORE subscribing consumers
            // to reduce publish-timing noise.
            publisher.confirmSelect();

            for (int i = 0; i < MESSAGES; i++) {
                byte[] body = ("job-" + i)
                        .getBytes(StandardCharsets.UTF_8);

                // Default exchange routes by queue name.
                publisher.basicPublish(
                        "", queue, true, null, body);
            }

            publisher.waitForConfirmsOrDie(10_000);

            AtomicInteger fastDone = new AtomicInteger();
            AtomicInteger slowDone = new AtomicInteger();
            CountDownLatch acked = new CountDownLatch(MESSAGES);

            long start = System.nanoTime();

            // Subscribe fast then slow, each on its own channel.
            String fastTag = subscribe(
                    fast, queue, prefetch, 20,
                    "fast", fastDone, acked);

            String slowTag = subscribe(
                    slow, queue, prefetch, 350,
                    "slow", slowDone, acked);

            boolean completed = acked.await(60, TimeUnit.SECONDS);

            long elapsedMs =
                    TimeUnit.NANOSECONDS.toMillis(
                            System.nanoTime() - start);

            System.out.println(
                    "prefetch=" + prefetch
                    + " fast=" + fastDone.get()
                    + " slow=" + slowDone.get()
                    + " completed=" + completed
                    + " elapsedMs=" + elapsedMs);

            if (!completed) {
                // Never delete queues with critical messages.
                // This is a temporary lab queue; closing channel/connection
                // triggers lifecycle redelivery/cleanup.
                throw new IllegalStateException(
                        "Lab scenario timed out");
            }

            fast.basicCancel(fastTag);
            slow.basicCancel(slowTag);
        }
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        // guest/guest loopback if broker permits.
        // Production: vhost, TLS, credentials from secure config.

        try (Connection connection =
                     factory.newConnection("uneven-prefetch-lab")) {
            runScenario(connection, 1);
            runScenario(connection, 20);
        }
    }
}
```

### 9.3. Interpreting the Results

Do not expect every machine to print the exact same split. One **illustrative** output might look like:

```text
prefetch=1  fast=37 slow=3  completed=true elapsedMs=...
prefetch=20 fast=20 slow=20 completed=true elapsedMs=...
```

This is a **plausible illustrative output**, not an actual measurement nor a guarantee that RabbitMQ will split exactly 37/3 or 20/20. Depending on registration timing and speed, real counts will vary.

**What to observe:**

1. `fast + slow` equals 40 once all messages are ACKed.
2. Prefetch 1 tends to give `fast` more opportunities to grab work after each ACK.
3. Prefetch 20 can allow `slow` to hold many messages early, lengthening total completion time.
4. If the fast consumer runs out of work while `messages_unacknowledged` stays high on the slow consumer, that indicates hoarding.
5. Run multiple trials to establish actual distributions and latency.

**Why doesn't the lab use durable/quorum queues?** Because this lab measures distribution and prefetch, not replication. Temporary non-durable queues avoid touching real messages. Re-benchmark on your **production queue type** when choosing operational settings.

### 9.4. Do Not Turn `Sleep` Into Your Only Benchmark

`Thread.sleep` simulates wait duration, yet does not accurately model:

- Database connection pools.
- API rate limits, 429s, timeouts, and circuit breakers.
- CPU-bound costs and garbage collection.
- Network RTT to the broker.
- Quorum replication or disk alarms.
- Variance in message sizes, schemas, and redeliveries.

Once you understand the behavior in the lab, **measure on a representative test workload** rather than copying sleep-test numbers as SLAs.

## 10. Java Production Pattern: Separating Business Task Caps from Prefetch

Suppose an app processes slow HTTP API calls and wants **at most four active tasks**. One consumer can receive multiple deliveries, yet callbacks must not submit unboundedly to an executor.

### 10.1. Semaphore-Bounded Executor Pattern

```java
import com.rabbitmq.client.Channel;

import java.io.IOException;
import java.util.Objects;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

public final class BoundedConsumerPattern {
    @FunctionalInterface
    public interface JobProcessor {
        // Real implementation must validate, be idempotent, and commit DB.
        void processIdempotently(byte[] body) throws Exception;
    }

    private final JobProcessor processor;

    private final ExecutorService businessPool =
            Executors.newFixedThreadPool(4);

    private final Semaphore slots = new Semaphore(4);

    public BoundedConsumerPattern(JobProcessor processor) {
        // Require real business logic when creating consumer.
        this.processor = Objects.requireNonNull(processor);
    }

    public void register(Channel channel) throws IOException {
        channel.basicQos(4);

        channel.basicConsume(
                "billing.jobs.q",
                false,
                (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope().getDeliveryTag();

                    try {
                        // Block callback when business credit runs out.
                        slots.acquire();
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        channel.basicNack(tag, false, true);
                        return;
                    }

                    try {
                        businessPool.submit(() -> {
                            boolean success = false;

                            try {
                                // Return only after real DB commit.
                                processor.processIdempotently(
                                        delivery.getBody());
                                success = true;
                            } catch (Exception failure) {
                                logFailure(failure);
                            } finally {
                                try {
                                    if (success) {
                                        channel.basicAck(tag, false);
                                    } else {
                                        // Use only with DLX/DLQ
                                        // or intentional discard.
                                        channel.basicNack(
                                                tag, false, false);
                                    }
                                } catch (IOException ackFailure) {
                                    logFailure(ackFailure);
                                } finally {
                                    slots.release();
                                }
                            }
                        });
                    } catch (RejectedExecutionException stopping) {
                        slots.release();
                        channel.basicNack(tag, false, true);
                    }
                },
                consumerTag ->
                        System.out.println("Consumer cancelled: "
                                + consumerTag));
    }

    private void logFailure(Exception failure) {
        System.err.println(failure.getMessage());
    }
}
```

**This example is an algorithmic skeleton for throttling, not production-ready code.** Applications must provide a `JobProcessor` implementing real transactions/idempotency; never replace it with logging and ACKing. Production also needs graceful shutdown, worker cancellation, timeouts, retry/DLQ policies, circuit breakers, and metrics.

### 10.2. Details That Determine Correctness

- `basicQos(4)` bounds **broker-side Unacked per consumer**.
- `Semaphore(4)` bounds **tasks admitted to the executor**; callbacks block when permits run out.
- Never use an ungated `newFixedThreadPool(4)` because its backing queue is unbounded.
- `basicAck(tag, false)` ACKs a single delivery on the **receiving channel**.
- **Never use `multiple=true`** if tasks can finish out of order.
- If the channel drops before ACK, messages may redeliver. Consumers must be idempotent.
- Blocking a callback can stall dispatching on the same channel; with multiple consumers, use separate channels or an appropriate framework container.
- On application shutdown, **cancel consumers first, wait for active tasks to finish, then close channels/connection**. `basicCancel` does not auto-ACK/requeue already delivered messages.

### 10.3. An Anti-Pattern

```java
// DO NOT use as a backpressure solution.
ExecutorService pool = Executors.newFixedThreadPool(8);

channel.basicConsume(
        "billing.jobs.q", false,
        (tag, delivery) -> pool.submit(
                () -> expensiveWork(delivery.getBody())),
        tag -> {});
```

The snippet above **omits ACKs**, and `newFixedThreadPool` has an unbounded queue. With high prefetch or many consumers, payload/message state can linger in the JVM; on crash, huge waves of Unacked deliveries can redeliver. "8 threads" alone does not protect the system.

## 11. Spring AMQP: Configuring When Processing Times Vary

### 11.1. SimpleMessageListenerContainer (SMLC)

SMLC uses dedicated consumer threads and an internal queue between the client dispatcher and listeners. Example Spring Boot config:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 1
        acknowledge-mode: auto
        default-requeue-rejected: false
```

Meaning:

- `concurrency: 2`: starts two consumers for the listener.
- `max-concurrency: 4`: can scale up to four per SMLC's scaling algorithm under load.
- `prefetch: 1`: each consumer holds roughly at most one unacked delivery, limiting batch hoarding on slow consumers.
- `acknowledge-mode: auto` in **Spring container**: container ACKs on successful listener completion, **unlike AMQP autoAck=true**.
- `default-requeue-rejected: false`: on listener failure, container normally rejects without requeue; retaining failed messages requires a valid DLX/target queue.

**This is only a starting config for uneven workloads, not a universal optimum.** You can raise prefetch from 1 to 2, 4, 8 and measure throughput/latency while watching DB/APIs.

### 11.2. Synchronous Listener Before Returning

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingJobListener {

    private final BillingJobService service;

    public BillingJobListener(BillingJobService service) {
        this.service = service;
    }

    @RabbitListener(queues = "billing.jobs.q")
    public void onMessage(String rawJson) {
        // Service must validate and COMMIT transaction before returning.
        // On error, throw exception to the container.
        service.processIdempotently(rawJson);
    }
}
```

`BillingJobService` is an app-implemented business service with transactions and event-ID deduplication. Never call `runAsync` and return immediately under Spring `AUTO` unless the container is configured to await the async result: otherwise messages get ACKed before business tasks finish.

### 11.3. DirectMessageListenerContainer (DMLC)

DMLC invokes listeners on **RabbitMQ Java client dispatch threads**, without SMLC's dedicated consumer thread model. Concurrency is configured by **consumers per queue**:

```yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        consumers-per-queue: 2
        prefetch: 1
        acknowledge-mode: auto
```

If DMLC listens to **three queues** with `consumers-per-queue=2`, it can create **six consumer subscriptions**. This does not guarantee six dedicated OS threads.

SMLC supports `concurrency="2-4"` as min–max consumers, whereas DMLC takes `consumersPerQueue` as an integer; **do not copy `2-4` syntax to DMLC**.

### 11.4. Auto-Scaling Consumers Differs from Scaling Business Resources

If SMLC scales consumers from 2 to 4, concurrent DB calls **increase**. In a system with only three DB connections for Billing, adding consumers can **increase DB wait time** without raising throughput.

Operationally:

1. Size concurrency to downstream capacity.
2. Cap replicas across the entire deployment.
3. Monitor active tasks and DB pool wait time.
4. Do not drive autoscaling solely off queue depth while ignoring API rate limits.
5. If an external API caps at 10 calls/s, enforce a rate limiter or bulkhead **across all instances** where needed.

### 11.5. Framework Default Prefetch Can Be High

Spring AMQP has used a default prefetch of **250** across many releases since 2.0, tuned for high-throughput workloads. With large messages or uneven slow consumers, that default can be far too high.

**Do not rely on defaults**: set `prefetch` explicitly, inspect effective values via listener container and broker management—especially because `batchSize` or `messagesPerAck` can raise prefetch automatically to satisfy batch acking.

## 12. When to Add Consumers vs. When to Raise Prefetch?

A helpful mental model separates **starved consumers** from **slow consumers**.

| Observation | Hypothesis | Change to Test |
| --- | --- | --- |
| High Ready, low consumer capacity, spare CPU/DB | Not enough consumers/credit to pull work | Add consumers or raise prefetch while measuring |
| High Ready, CPU near 100% | CPU-bound bottleneck | Optimize code, scale CPU/instances, not just prefetch |
| High Ready, high DB wait | Database pool/locking bottleneck | Lower concurrency, optimize DB, add bulkheads |
| Low Ready, high Unacked, one slow worker | Prefetch hoarding messages, slow processing | Lower prefetch, inspect per-consumer distribution |
| Low Ready, low Unacked, low delivery rate | Few publishes or routing issue | Check publishing/routing, do not add consumers |
| Steady ACK rate, bad business p99 | Head-of-line or downstream tail latency | Split queues by workload, isolate slow tasks |
| Rising redelivery/requeue rate | Task failures/callback timeouts/shutdowns | Retry/DLX, idempotency, investigate root cause |
| Fast workers idle, slow workers high Unacked | Prefetch hoarding | Lower prefetch, increase workload isolation |
| Quorum queue leader CPU saturated | Queue processing/replication limit | Consider partitioned queues, infra, data model |

### 12.1. Consumer Capacity Is Not Throughput

RabbitMQ Management UI displays **consumer capacity** (formerly *consumer utilisation*) per queue. It measures the **fraction of time the queue can immediately deliver to consumers**.

Per RabbitMQ documentation:

- If below 100%, you may need more consumers, faster processing, or higher prefetch.
- If 100% when the queue has zero traffic with online consumers, it does not mean the system hit peak throughput.
- With zero consumers, it reads 0%.
- It is a **hint**, not an SLA, does not measure CPU directly, and cannot tell if your database is fast or slow.

Never autoscale on this single metric alone: combine `messages_ready`, `messages_unacknowledged`, ACK rate, p95/p99 business latency, and downstream saturation.

### 12.2. Low Prefetch Can Hurt Throughput When RTT Dominates

For tiny tasks, each ACK frees a slot, yet the next message must traverse the network. Prefetch 1 makes workers wait frequently on communication. When RTT is high and processing takes 1–2 ms, prefetch 10/50/100 can improve pipelining.

**The goal is not fairness at any cost.** The goal is **business throughput and p99 latency** within CPU, DB, API, memory, recovery, and critical-data budgets.

## 13. Slow Tasks May Require Separate Timeouts

### 13.1. Distinguish Business Timeouts from ACK Timeouts

If an HTTP call hangs over 15 minutes, distinguish:

- **HTTP timeout:** max wait on a downstream call.
- **Business processing timeout:** allowed duration for the entire task.
- **RabbitMQ consumer acknowledgement timeout:** how long a delivery may stay Unacked per queue type/version/config.
- **Publisher confirm timeout:** entirely separate, on the publishing side.

In RabbitMQ 4.3+, current documentation scopes **delivery acknowledgement timeout to quorum queues** (older versions had different scope). On timeout, AMQP 0-9-1 consumers may be **cancelled** if cancellation notification is supported, or the channel closed with `PRECONDITION_FAILED`; unacked messages return to the queue for redelivery.

**`prefetch=1` does not grant infinite processing time.** A very slow message can breach timeout, redeliver, and trigger duplicate execution while the old work is still running elsewhere.

### 13.2. Do Not Raise Timeouts Indefinitely Just to Hold a Multi-Hour Job

For 1–3 hour jobs, consider:

- Breaking jobs into smaller checkpointed steps.
- Persisting progress state in a database/workflow engine.
- Having the consumer ACK a job-initiation command once state is safely saved, executing the long job outside the delivery lifecycle.
- Enforcing idempotency by job/event ID.
- Using business-layer lease/heartbeat mechanisms instead of using ACK timeouts as business locks.

If long execution must stay inside the delivery, tune timeouts for your RabbitMQ version and test failover/recovery. Still, **large timeouts do not un-choke a saturated system**.

### 13.3. Quorum Queue Delivery Limit

Quorum queues can limit how many times a message is redelivered. If a consumer repeatedly calls `basicNack(requeue=true)`, hitting `delivery-limit` can dead-letter or discard the message depending on configuration.

Never set `requeue=true` on every error expecting RabbitMQ to add exponential backoff automatically. Build explicit retry policies, DLX/DLQ, and alerts.

## 14. Transient Errors: Avoiding Requeue Storms

If the Invoice API goes down for 2 minutes, every consumer receiving messages may fail. Behavior like:

```text
deliver → HTTP timeout → nack(requeue=true)
        → deliver → HTTP timeout → nack(requeue=true)
        → ...
```

causes a **requeue storm**, burning network/CPU and hammering an already unhealthy API.

### 14.1. Error Classification

| Error Type | Example | Handling Approach |
| --- | --- | --- |
| **Permanent** | Malformed JSON schema, unprocessable data | NACK `requeue=false` to DLX/DLQ if configured |
| **Brief transient** | Occasional request timeout | Bounded retry/backoff; requeue only if well-controlled |
| **Prolonged transient** | Database/API unreachable for minutes | Pause/cancel consumers, circuit breaker, delayed retries |
| **Resource saturation** | Exhausted DB pool, 429 rate limits | Lower concurrency, limiters, throttle rate, no hot requeue |
| **Unknown business outcome** | Sent payment request, lost response | Reconcile/idempotency key, avoid blind duplicate side effects |
| **Broker/channel failure** | Connection drops before ACK | Recovery, redelivery, business idempotency |

### 14.2. Retry Queues Need Valid Topology

One pattern:

```mermaid
flowchart LR
    Q["billing.jobs.q"] -->|"nack requeue=false"| DLX["Retry/DLX exchange"]
    DLX --> RET["billing.retry.30s.q<br/>TTL + DLX back"]
    RET --> MAIN["billing.jobs.q"]
    MAIN -->|"max attempts exceeded"| DEAD["billing.jobs.dlq"]
```

This is purely a **logical flow**: implement actual exchanges/bindings, dead-letter routing keys, TTLs, retry counts, and DLQs carefully. `basicNack(requeue=false)` only sends messages to a DLX **if configured on the queue**, and reaches the target queue only if the DLX routes properly. Otherwise messages can be discarded.

### 14.3. Unhealthy Consumers Should Slow Intake

If a downstream dependency is completely down, a consumer can **cancel its subscription gracefully**, reduce workers, or trip a circuit breaker rather than pulling endlessly. RabbitMQ docs advise consumers unable to process due to unavailable dependencies to stop consuming cleanly.

**Important:** `basicCancel` stops **new** deliveries, yet **does not auto-ACK, NACK, or requeue** previously delivered messages. Drain/handle Unacked messages, or close the channel if accepting broker requeue on disconnect while maintaining idempotency.

## 15. Processing Order and Fairness Are Separate Goals

A queue with two consumers may deliver messages in order, yet **completion order** depends on processing time.

Example:

```text
Queue holds:
  order-1001 event version 1
  order-1001 event version 2

Consumer B (slow): receives v1, takes 2 seconds.
Consumer A (fast): receives v2, takes 20 ms.

Version 2 can commit before version 1.
```

If business logic demands ordering per `orderId`, you can:

1. Use **one sequential consumer** with `prefetch=1`, accepting lower throughput.
2. Use **Single Active Consumer** so only one consumer receives deliveries at a time, while still avoiding async parallel handlers if completion order matters.
3. Partition queues by business key (e.g., stable hash of `orderId`) and serialize within each partition.
4. Use version/sequence numbers and conditional DB updates to detect stale events.
5. Combine idempotency and retries when requeuing alters order.

Even **one consumer + prefetch=1** does not guarantee distributed end-to-end exactly-once; multi-producer publishes, redeliveries, and external transactions can still alter observed outcomes.

## 16. Queue Types, Replication, and Resource Limits

### 16.1. Quorum Queues Improve Durability, Not Backlog

Quorum queues replicate messages across a majority. When consumers slow down:

- The queue still holds Ready and Unacked backlogs.
- The broker handles extra storage/replication log work.
- Publisher confirms and consumer acknowledgements remain essential.
- Losing leader or majority can affect latency/availability.
- Low prefetch curbs hoarding by slow consumers, yet does not speed up the DB.

Current RabbitMQ enforces a **prefetch cap on quorum queues** to prevent unbounded unacked deliveries from bloating Raft logs. Do not assume that cap applies identically to every queue type.

### 16.2. Adding Consumers Cannot Scale One Queue Infinitely

If the queue leader/broker core is the bottleneck, adding 100 consumers may just multiply connections/channels and overhead. RabbitMQ docs note a single queue is often bounded by one core/leader's capacity; higher parallelism may require **multiple queues/partitions**, or RabbitMQ Streams for suitable workloads.

**Do not shard blindly:** adding queues adds routing/ownership, retries, monitoring, and ordering trade-offs; choose partition keys and manage scaling intentionally.

### 16.3. Backlog Is a Buffer with Real Cost

To avoid message loss and prevent broker disk/memory exhaustion:

- Set **intentional** quotas/TTLs/max-length per SLA, never using them to silently drop critical events.
- Monitor disk/memory alarms and publisher flow control.
- Keep a publisher outbox to throttle emission when downstream lags.
- Cap total consumer count and in-flight work.
- Give DLQ/retry queues explicit capacity, retention, and owners.
- Never raise prefetch just to make `messages_ready` look prettier on dashboards; that only converts Ready into Unacked.

## 17. Observability: Never Conclude from One Metric

### 17.1. Minimum Dashboard

| Metric | Meaning | Watch For |
| --- | --- | --- |
| `messages_ready` | Undelivered messages | Rising when consumers lag |
| `messages_unacknowledged` | Delivered but unacked messages | High while Ready low → potential prefetch hoarding or slow tasks |
| Consumer count | Subscription count | Does not equal business thread count |
| **Consumer capacity** | Time fraction queue can deliver immediately | Hints at adding consumers/prefetch or speeding up handlers |
| Deliver rate | Broker delivery pace | Does not prove business commit |
| ACK rate | Consumer confirmation pace | May differ from producer rate |
| Redelivery/requeue rate | Rate messages are redelivered | High during errors, timeouts, requeue loops |
| DLX/DLQ rate | Failed messages leaving main queue | Needs owner and classification |
| Active worker count | Executing business tasks | Must be instrumented in app |
| Executor pending depth | Tasks queued inside JVM | High indicates missing internal backpressure |
| DB pool wait/p95 | Database wait time | Downstream bottleneck |
| HTTP timeout/rate limit | Dependency health | Needs limiter/breaker |
| End-to-end p95/p99 | Publish to business completion | True SLA target |
| Payload bytes / heap/GC | Memory cost | High prefetch + large payloads spike RAM |
| Channel errors/consumer cancels | Timeouts or `unknown delivery tag`? | Can cause unexpected redeliveries |

### 17.2. Basic RabbitMQ CLI Commands

On an admin node/container with proper permissions:

```bash
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers

rabbitmqctl list_consumers -p /

rabbitmqctl list_channels \
  connection number consumer_count messages_unacknowledged

rabbitmqctl list_connections name user vhost state channels
```

Depending on version, some CLI fields vary; run `rabbitmqctl help` to check your environment. In the Management UI, check **Queues and Streams**, consumers, Ready/Unacked, delivery/ack rates, and consumer capacity.

### 17.3. Measuring Per-Consumer Deliveries

Brokers can expose consumer tags/prefetch/Unacked depending on version/plugins, yet isolating a slow consumer is often easier with **application logs or metrics**:

```text
consumerTag=billing-fast-1
processedCount=905
activeTasks=1
inflightMessages=1
processingP95Ms=42

consumerTag=billing-slow-1
processedCount=93
activeTasks=1
inflightMessages=16
processingP95Ms=4200
```

These are **hypothetical illustrative numbers**, not raw metrics returned natively by RabbitMQ. Cross-check in-flight counts, ACK rates, and processing times to verify hoarding hypotheses.

## 18. Controlled Tuning Procedure

### Step 1 — Identify the Symptom

Record:

- Total Ready/Unacked.
- Current consumer count and prefetch.
- Processing latency p50/p95/p99 per message type.
- Incoming/outgoing throughput.
- DB/API pool capacity and saturation.
- Queue type (classic/quorum), message size, replica count.

Do not change multiple parameters at once before finding the bottleneck.

### Step 2 — Classify the Workload

If 10% of messages take 10 seconds while 90% take 10 ms, evaluate **whether a single shared queue fits**. Consider routing slow jobs to a dedicated queue with its own concurrency before trying to tune one shared prefetch.

### Step 3 — Lower Prefetch to Give Fast Workers Opportunities

In a test environment:

```text
Baseline: 4 consumers, prefetch=50
Test A:   4 consumers, prefetch=1
Test B:   4 consumers, prefetch=4
Test C:   4 consumers, prefetch=10
```

Hold publisher rate, payloads, DB capacity, and replicas fixed. Measure:

- p95/p99 completion latency (especially fast messages).
- ACK throughput.
- Ready/Unacked and per-consumer Unacked distribution.
- CPU/heap, client executor depth, DB/HTTP saturation.
- Redelivery/retry rates.

If prefetch 1 improves p99 yet throughput lags, nudge upward gradually and stop once SLAs are met.

### Step 4 — Tune Consumer Count and Business Worker Slots

If downstream has headroom, scale consumer count from 2 to 4, 6... within limits. If DB/API is saturated, **adding consumers increases queueing/timeouts**; optimize business logic or scale downstream first.

When using async executors, cap actual in-flight tasks. Never compare consumer count against CPU cores while ignoring I/O wait and connection pools.

### Step 5 — Failure Testing

On a lab cluster:

1. Kill one consumer holding Unacked deliveries.
2. Verify unacked messages redeliver.
3. Induce API errors to confirm no requeue storm occurs.
4. Inject API latency to check whether ACK timeouts trigger.
5. Verify DLX/DLQ routing, retry budget, and consumer idempotency.
6. For quorum queues, test leader/quorum behavior under failure per runbook.

### Step 6 — Roll Out Only with Thresholds and Rollback Plan

Document prefetch/concurrency settings, baseline metrics, rollback triggers (p99 spike, DB pool wait, DLQ surge, broker alarms), and perform rolling deploys to preserve consumption capacity.

## 19. Common Mistakes

| Mistake | Why Is It Wrong? | Remedy |
| --- | --- | --- |
| "Two consumers always each handle 50% of messages." | Speed, prefetch, and credit vary | Track ACK/in-flight; tune prefetch properly |
| "`Prefetch 100` makes consumers 100× faster." | Prefetch only pipelines deliveries, doesn't scale CPU/DB | Measure throughput, p99, and memory |
| "`Ready=0` means the system finished all work." | Messages can still sit Unacked | Check Ready + Unacked + business state |
| "Slow consumers automatically return messages to fast ones." | Delivered messages stay until ACK/NACK/reclaim | Lower prefetch, handle timeouts, isolate workloads |
| "`Prefetch=1` is always best." | Can hurt throughput on fast tasks/high RTT | Benchmark multiple small-to-medium values |
| "`Prefetch=0` means receive zero messages." | In AMQP, 0 means unlimited | Set a positive bound |
| "One channel with 20 consumers gives 20 threads." | Client dispatch and channel ordering differ | Size channels/dispatchers explicitly |
| "A fixed thread pool is enough backpressure." | `newFixedThreadPool` uses an unbounded queue | Use semaphores or bounded executors |
| "Spring `AUTO` is broker autoAck." | Spring AUTO ACKs after listener returns | Distinguish AUTO/NONE/MANUAL |
| "Raising SMLC maxConcurrency won't hit the DB." | Extra invocations can saturate the DB | Tune to downstream limits |
| "DMLC uses `concurrency='2-4'` like SMLC." | DMLC uses integer `consumersPerQueue` | Configure the right container type |
| "100% consumer capacity = peak throughput." | Idle queues with online consumers also show 100% | Use multiple metrics |
| "ACKing with `multiple=true` is always safe." | Out-of-order async workers cause early ACKs | Use `multiple=false` on the matching channel |
| "`requeue=true` waits 30 seconds automatically." | Requeue can redeliver immediately | Delayed retry topology/scheduler |
| "DLX always preserves messages." | Requires valid DLX, binding, target queue, and capacity | Test routes and monitor DLQs |
| "Quorum queues don't need manual ACK." | Replication does not confirm business logic | ACK after commit, process idempotently |
| "SAC still lets 10 consumers receive in parallel." | Only one active consumer gets deliveries | Choose SAC for order/failover |
| "Scale consumers infinitely to scale a queue." | Queue leader/core and downstream both have caps | Partition queues or use streams where suitable |

## 20. Self-Check Exercises and Answers

**Q1.** Queue has 100 messages. Consumer A takes 20 ms/message; B takes 500 ms/message. Both set `prefetch=50`. Why can A sit idle while many messages remain unfinished?

**Answer:** The broker may have delivered a large chunk of the backlog to B as Unacked. A cannot take messages that B has not ACKed/NACKed or had reclaimed.

**Q2.** Keeping the same workload, lower prefetch to 1. What can improve?

**Answer:** B holds at most one delivery while fast-ACKing A continuously grabs more work. Distribution aligns better with true capacity, though exact ratios aren't guaranteed.

**Q3.** Does `prefetch=1` guarantee highest throughput?

**Answer:** No. For very fast processing or high RTT, larger prefetch can mask latency and raise throughput.

**Q4.** A JVM has 4 consumers, prefetch 20 each. Are 80 business threads definitely running?

**Answer:** No. 80 is the potential Unacked delivery cap; actual business concurrency depends on callback model, executors, CPU, and downstream.

**Q5.** Spring SMLC `concurrency=2`, `maxConcurrency=4`, `prefetch=1`. How many consumers start initially and up to how many can scale?

**Answer:** Starts with 2, can scale up to 4 per SMLC autoscaling conditions. It does not always stay at 4.

**Q6.** Spring DMLC listens to 3 queues with `consumersPerQueue=2`. How many potential subscriptions?

**Answer:** 6 subscriptions. Do not assume six dedicated listener threads as in SMLC.

**Q7.** Called `basicQos(1)` yet worker calls `basicGet(queue,false)` repeatedly. Will the second get be blocked by prefetch?

**Answer:** No. RabbitMQ does not apply prefetch to `basic.get`.

**Q8.** Consumer capacity shows 100%, yet zero messages arrived for an hour. Does this prove consumers handle 100,000 messages/second?

**Answer:** No. An idle queue with online consumers can report 100%. Benchmark throughput/latency directly.

**Q9.** High in-flight, high Unacked, long executor queue. Will raising prefetch fix it?

**Answer:** Usually no. It worsens hoarding and heap pressure. Bound executors, lower prefetch, and scale downstream where appropriate.

**Q10.** Worker A finishes event version 2 before worker B finishes version 1. Is queue ordering broken?

**Answer:** No. Concurrent consumers can finish out of delivery order. If business ordering matters, serialize/partition by key or enforce version checks.

**Q11.** An HTTP API fails continuously while the consumer always calls `basicNack(requeue=true)`. Impact?

**Answer:** Can cause a requeue/redelivery loop, spiking broker and API load. Add circuit breakers, delayed retries, attempt limits, and DLQs.

**Q12.** Broker hits a disk alarm with backlog in a quorum queue. Should you raise prefetch to 2,000 to "drain" the queue?

**Answer:** Not by default. Prefetch only converts Ready into Unacked without speeding up work; fix bottlenecks, throttle ingress, and measure capacity.

**Q13.** With 25 messages/second—70% at 30 ms and 30% at 600 ms—what are average processing time and ideal slot count?

**Answer:** Average `W=0.201s`; `L≈25×0.201=5.025` slots, starting around 6 slots before headroom and downstream constraints.

**Q14.** Why do the 30% slow messages in Q13 dominate worker time?

**Answer:** Slow tasks require ~4.5 average slots compared to 0.525 for fast ones—roughly 89.6% of total worker time.

**Q15.** Once a consumer runs `basicCancel`, are prior unacked deliveries immediately requeued?

**Answer:** No. Cancelling stops new deliveries without auto-ACKing/requeuing in-flight ones. The app must drain/NACK or close the channel safely.

**Q16.** A quorum queue task exceeds the acknowledgement timeout. What can happen?

**Answer:** Depending on RabbitMQ version/config, the consumer may be cancelled or channel closed, and unacked messages redelivered. Set sensible timeouts, ensure idempotency, and avoid holding deliveries across very long workflows.

**Q17.** To shield a fast SLA from slow 30-second API calls, is lowering prefetch to 1 completely sufficient?

**Answer:** Not yet. A worker busy on a slow job still cannot run fast jobs in that callback; splitting queues/worker pools or partitioning by job class is often better.

**Q18.** Consumer loses connection after DB commit yet before ACK. Why is deduplication needed?

**Answer:** The broker can redeliver. A unique event ID within the same DB transaction prevents duplicate side effects.

**Q19.** Should you add consumer priorities to balance fast/slow loads instead of routing?

**Answer:** Do not treat priorities as the primary fix. They rank consumers rather than classifying messages and can starve lower-priority workers. Use separate queues/limits when SLAs differ.

**Q20.** You lower prefetch from 50 to 1, yet immediate Unacked reads 30. Is it necessarily a bug?

**Answer:** No. In-flight deliveries and QoS/delivery races can temporarily leave Unacked above the new threshold. Re-check after draining or controlled rollout.

## 21. Pre-Production Checklist

- **Measured p50/p95/p99 processing times per event type**, not just averages?
- **Distinguished Ready, Unacked, active workers, and client executor pending**?
- **Understood consumer vs. channel vs. thread vs. prefetch**, especially across replicas?
- **Chosen manual ACK** or proper Spring AUTO semantics, ACKing only after commit?
- **Stable event IDs and idempotency** guarding against redeliveries/duplicates?
- **Tested low prefetch** for slow/uneven workloads and measured throughput/latency?
- **Checked Spring default prefetch**, never relying blindly on 250?
- **Understood `prefetch=0` is unlimited**, not blocking deliveries?
- **Bounded executors/semaphores** if callbacks delegate business jobs?
- **Concurrency limits on DB and HTTP APIs**, fleet-wide if required?
- **Routing/queue splitting** when fast and slow tasks need distinct SLAs or policies?
- **Delayed retries, DLX/DLQ, retry budgets**, no infinite hot requeues?
- **Monitoring consumer capacity alongside Ready/Unacked**, never deciding from a single metric?
- **Tested consumer cancellation, reconnects, ACK timeouts, and quorum failovers**?
- **Evaluated ordering/SAC** where business keys require serialization?
- **SLOs, benchmarks, and rollback plans** ready for prefetch/concurrency changes?
- **Scoped vhost/queue permissions and secrets/TLS**, without over-privileging just to scale?
- **Verified queue types, broker disk/memory alarms, and capacity** on the live cluster?

## 22. Summary

**When consumers process uneven fast and slow tasks, prefetch and consumer count govern how much work each consumer holds before ACKing.** Overly high prefetch lets a slow consumer hoard messages while fast consumers sit idle. Low prefetch—especially **1**—helps the broker feed fast-ACKing consumers, though it does not guarantee optimal throughput under high RTT or tiny tasks.

Five practical rules:

1. **Use `basic.consume` with manual ACK**, set appropriate finite prefetch, and never rely on `basic.get` or broker autoAck for flow control.
2. **Prefetch limits Unacked, not business threads.** Add bounded executors, DB/API bulkheads, and rate limiters.
3. **Watch Ready + Unacked + consumer capacity + business p99**, never concluding from queue length or consumer count alone.
4. **Split queues/pools when fast and slow SLAs diverge widely**, preventing head-of-line blocking.
5. **ACK after commit, be idempotent, use delayed/bounded retries, DLQs, and graceful shutdown**, because uneven load frequently triggers timeouts, requeues, and duplicates.

In a reliable RabbitMQ system, flow control must align with exchange/queue/binding routing, publisher confirms, consumer acknowledgements, quorum queues, retries/dead-lettering, security, and cluster operations. **The goal is not keeping Ready permanently at 0, but completing business work reliably within acceptable throughput/latency without exhausting resources.**

### Official References

- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumers, Consumer Capacity and Acknowledgement Timeout](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Queues and Prefetch / Consumer Overload](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Java Client API Guide: Thread Safety and Consumer Dispatch](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring AMQP — Choosing a Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html)
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
