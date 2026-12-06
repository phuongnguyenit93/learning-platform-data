# Limiting Business Worker Threads vs. Consumer Count in RabbitMQ

## 1. Lesson Objectives

When building a **Billing Service** that consumes `order.created.v1` events from RabbitMQ, a common question arises: "If the application has 8 consumers, does it run 8 business processing threads?" Or: "If I increase the thread pool from 8 to 32, will RabbitMQ automatically dispatch 32 messages in parallel?"

**The answer cannot be inferred directly.** In an AMQP 0-9-1 system, **consumer**, **connection**, **channel**, **callback dispatch thread**, **business worker**, and **unacked delivery count** are distinct concepts. How they interact depends on the RabbitMQ Java client, the Spring AMQP listener container model, prefetch, and application architecture.

This lesson belongs to the **Message Consuming** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. We place concurrency tuning in the context of asynchronous flows using exchanges, queues, bindings, and routing, alongside publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

After this lesson, you will be able to:

1. Distinguish **registered consumers on the broker** from **actually executing business tasks**.
2. Understand how the Java client dispatches callbacks and how Spring `SimpleMessageListenerContainer` (SMLC) differs from `DirectMessageListenerContainer` (DMLC).
3. Estimate processing demand from throughput and processing time, then bound it by downstream resources.
4. Use `basic.qos`/prefetch to cap unacked deliveries **without mistaking it for thread count**.
5. Write a Java consumer using multiple channels and a bounded worker pool, ACKing/NACKing on the right channel.
6. Configure Spring `@RabbitListener`, concurrency, prefetch, and ack modes for each container type.
7. Preserve ordering, idempotency, retry/DLQ, backpressure, and resilience when scaling concurrency.
8. Size consumer count and business workers from measurements rather than raising them indefinitely.

**Running scenario:** Order Service publishes to `orders.events` with routing key `orders.created`. A binding routes events to `billing.order-created.q`. Billing runs multiple instances, each receiving messages from the broker, writing to a database, and calling a Payment/Invoice API.

> This lesson uses **AMQP 0-9-1**, the RabbitMQ Java client, and Spring AMQP. Concurrency mechanics in the Stream Protocol, AMQP 1.0, and other frameworks may differ.

## 2. Seven Concepts That Must Be Kept Separate

| Concept | Unit | Role | Equivalent to business thread count? |
| --- | --- | --- | --- |
| **Connection** | TCP/AMQP connection | Connects application to RabbitMQ; can hold many channels | **No** |
| **Channel** | AMQP channel on a connection | Logical stream to register consumers, publish, ack/nack | **No** |
| **Consumer** | Subscription created via `basic.consume` | Broker pushes deliveries to it; identified by `consumerTag` | **Not always** |
| **Client dispatch thread** | Client library thread/executor | Invokes callbacks when broker delivers messages | **Not always** |
| **Business worker** | Application thread/task | Validates, calls DB/API, creates invoices, executes side effects | **Not always equal to consumer count** |
| **Prefetch** | Per-consumer Unacked cap | Throttles deliveries broker may dispatch before ack | **Not a thread count** |
| **Replica / instance** | Process, JVM, container, pod | Runs one or more consumers/workers | **Not one consumer by default** |

A single application can use:

- **One connection**, four channels, and four consumers.
- A **dispatcher/executor** managed by the Java client to invoke callbacks.
- A **business pool** running at most two concurrent tasks.
- `prefetch=10` per consumer, allowing around **40 Unacked deliveries** across those four consumers even while the business pool runs only two tasks concurrently.

That last figure is only a **maximum prefetch capacity**, not a guarantee the broker always delivers 40. Actual counts depend on backlog, consumer state, resources, and system config.

### 2.1. The Word "Consumer" Has Two Meanings

At the AMQP protocol level, one `basic.consume` creates a **consumer subscription** with a `consumerTag`. In Spring code, developers also say "consumer" to mean a **listener method**, a **listener container**, or an entire **service instance**.

When discussing sizing, speak precisely:

- "There are 4 **AMQP consumer subscriptions** on the queue."
- "There are 2 **JVM instances**."
- "Each instance has 6 **business worker slots**."
- "Each consumer has `prefetch=8`."

Saying only "there are 8 consumer threads" without naming the library and container invites serious misunderstandings.

## 3. Diagram Separating Receiving Flow from Business Execution Flow

```mermaid
flowchart LR
    PUB["Order Service<br/>publisher"] --> EX["orders.events<br/>exchange"]
    EX --> Q["billing.order-created.q"]
    Q -->|"basic.deliver"| C1["Consumer A<br/>channel A"]
    Q -->|"basic.deliver"| C2["Consumer B<br/>channel B"]
    C1 --> D["Client dispatch<br/>callback execution"]
    C2 --> D
    D --> LIMIT{"Business concurrency<br/>limit"}
    LIMIT --> W1["Worker 1<br/>DB / API"]
    LIMIT --> W2["Worker 2<br/>DB / API"]
    W1 -->|"ack/nack right channel A/B"| Q
    W2 -->|"ack/nack right channel A/B"| Q
```

This diagram is a **high-level architecture**, not the exact threading and connection layout of every client. Key points:

1. The **broker** decides which consumer receives a delivery based on queue, consumer state, prefetch/credit, and policies.
2. The **client/framework** decides which thread executes the callback.
3. The **application** decides whether to execute directly inside the callback or offload to a separate business executor.
4. **Ack** binds to the delivery tag on the **receiving channel**, not to a thread name.
5. **Prefetch** caps unacked messages dispatched by the broker to a consumer; it does not create threads or manage DB connections.

### 3.1. One Consumer Can Spawn Multiple Business Tasks

If a callback receives a message and calls `executor.submit(...)` onto a 16-worker pool, **one consumer** can have multiple messages **processing concurrently** (if prefetch and receive capacity allow). Conversely, if the callback executes synchronously on one thread, one consumer usually runs **one business callback at a time** in common models.

**Never assume "one consumer always equals one thread"**: in the RabbitMQ Java client, callbacks dispatch through a connection-level thread pool; in Spring SMLC, dedicated consumer threads run listeners; in Spring DMLC, callbacks run on RabbitMQ client dispatch threads. Always verify against the actual implementation.

## 4. How Does the RabbitMQ Java Client Dispatch Callbacks?

The RabbitMQ Java client maintains an **executor** to dispatch consumer callbacks. Common model:

- One `Connection` can host multiple `Channel`s.
- Each `Channel` can register consumers via `basicConsume`.
- Deliveries on the **same channel** are passed to consumer handlers in the order the broker sent them on that channel.
- Deliveries across **different channels** can dispatch concurrently.
- The library uses an `ExecutorService` for dispatch, normally one per connection; you can supply a custom executor or shared executor when needed.

**Consequence:** Creating 20 consumers on 20 channels does not guarantee **20 callbacks running concurrently** if the dispatch executor lacks capacity. Similarly, giving the executor 20 threads does not automatically create 20 consumers.

### 4.1. Inline Callback Execution vs. Delegating Callback

Two common designs:

| Style | Path | Pros | Risks |
| --- | --- | --- | --- |
| **Inline** | Broker → client callback → business logic → ack | Simple; delivery tags and exceptions easy to follow | Long callbacks tie up dispatch threads; one consumer/channel stalls |
| **Delegate** | Broker → callback → bounded business executor → ack after task completes | Separates execution threads, easy to cap tasks | Requires bounded internal queue/backpressure, async ACK handling, and shutdown coordination |

The RabbitMQ Java client preserves **dispatch order within one channel**; this **does not guarantee business task completion order** if callbacks hand work off to a parallel pool.

### 4.2. Channels Are Not Arbitrary Multi-Thread Shared Resources

RabbitMQ recommends **avoiding uncoordinated sharing of a `Channel` across threads**, especially for concurrent publishing. If a separate executor performs ACKs:

- **Retain the exact channel that received the delivery** and its delivery tag.
- Call `basicAck(deliveryTag, false)` for **each single** delivery upon task success.
- Never use `multiple=true` when workers finish **out of order**, as that risks double-acking or acking tasks still running on another worker.
- Never let tasks from an old channel ACK onto a new channel after a reconnect.
- Coordinate channel/connection closure so running tasks finish or accept broker redelivery.

The simplest way to avoid bugs is **processing and acking directly inside one consumer's callback on its own channel**. Split out a separate executor only when genuinely needed and with explicit backpressure.

## 5. How Does Prefetch Differ from Business Thread Count?

With manual acknowledgement, `basic.qos(prefetchCount)` caps how many unacked deliveries the broker may push to a consumer. In RabbitMQ, the common mode is **per-consumer-subscription prefetch**, not an automatic JVM-wide limit.

```java
channel.basicQos(8); // Typical per-consumer prefetch.
channel.basicConsume(
        "billing.order-created.q",
        false, // manual ACK
        deliverCallback,
        cancelCallback);
```

If a queue has 6 consumers all with prefetch 8, Unacked messages can approach:

```text
6 consumers × 8 prefetch = 48 unacknowledged deliveries
```

**48 does not mean 48 business threads.** A worker pool with just 4 threads can receive 48 deliveries upfront while still executing only 4 actual tasks simultaneously. The remainder sit waiting in client or application executor queues depending on implementation.

### 5.1. Comparing Three Limits

| Limit | What does it control? | Where is it configured? |
| --- | --- | --- |
| **Consumer count** | Number of delivery subscriptions at the broker | Number of `basicConsume` calls; Spring concurrency / consumers-per-queue |
| **Prefetch** | Unacked messages granted **per consumer** | `basicQos`, Spring listener `prefetch` |
| **Business worker limit** | Business tasks executing concurrently | Executor pool, semaphore, synchronous listener concurrency, rate limiter |

There is no mandatory formula "consumer count = prefetch = business threads". All three must be tuned together for your workload.

### 5.2. What Does Excessively High Prefetch Do?

- Unacked payloads can consume significant client/broker memory.
- Messages handed to a slow consumer cannot be redistributed quickly to newer/faster consumers.
- One crashing instance can trigger a burst of mass Unacked redeliveries.
- Client buffer queueing time rises, creating **head-of-line delay**.
- For large messages, holding many bodies increases memory pressure.

Example:

```text
4 pods × 3 consumers/pod × prefetch 20
= up to ~240 unacked deliveries.

If average body is 256 KiB:
240 × 256 KiB = 60 MiB just for bodies,
excluding Java objects, headers, decoding, and broker overhead.
```

These figures are a **capacity calculation example**, not a universal recommended threshold. Actual memory usage can be considerably higher, and the broker does not necessarily hold every body in RAM.

### 5.3. Too Low a Prefetch Also Has a Cost

With fast processing and noticeable network latency, `prefetch=1` can starve consumers of work between ACKs. Many consumers with low prefetch can also increase round-trip overhead. Yet low prefetch is helpful when:

- Messages are large or expensive to process.
- You must cap Unacked count to protect memory.
- You want fairer distribution across consumers running at uneven speeds.
- You want tighter ordering on a queue with few consumers.

Start with a small measured number and scale up, rather than copying 250 or 1000 from another system without knowing message sizes and processing times.

### 5.4. `global` Prefetch and RabbitMQ Changes

RabbitMQ normally applies `basicQos(prefetch, false)` **per consumer**. Global mode (a shared channel-wide cap) adds overhead and **was deprecated and disabled by default in RabbitMQ 4.3**; use it only if your broker version/config permits and you understand its impact. Never rely on `global=true` as an application-wide concurrency limiter.

**Note:** Prefetch in `basic.consume` does not apply when fetching individual messages with `basic.get`. Applications using the pull API must cap Unacked messages themselves.

## 6. Sizing Formulas: Throughput, Processing Time, and Bottlenecks

You cannot pick thread counts solely from CPU cores. If consumers call databases or HTTP APIs, most time may be spent **waiting on I/O**. If consumers mainly encrypt, compress, or compute heavily, CPU is the primary bottleneck.

### 6.1. Initial Estimate Using Little's Law

Let:

- `λ`: required messages processed per second (messages/sec).
- `W`: average processing time per message (seconds).
- `L`: concurrent in-progress tasks needed to sustain target throughput.

Under relatively steady state:

```text
L ≈ λ × W
```

Illustrative example:

```text
Target rate     λ = 120 messages/sec
Processing time W = 0.1 seconds/message

L ≈ 120 × 0.1 = 12 concurrent tasks
```

This is only a **starting estimate**. If latency has a long tail, downstream fluctuates, or headroom is required, add margin after measuring p95/p99 and real throughput. Never treat this formula as an absolute SLA guarantee.

### 6.2. Blocked Downstream Despite Adding More Consumers

Suppose Billing needs 200 messages/sec and each message holds a DB connection for 100 ms on average. Demand is roughly **20 concurrent DB operations**. If the database allows only 8 connections for this workload, adding 32 consumers causes **32 threads to wait on an 8-connection pool**; throughput will not scale as hoped while lock contention, timeouts, and redeliveries rise.

In practice, effective concurrency is bounded by:

```text
Effective business concurrency ≤
    min(
        available business worker slots,
        available DB/API capacity,
        CPU / memory / connection limits,
        number of work items available,
        other throughput bottlenecks
    )
```

Consumer count sets the **delivery intake channels**, while worker slots and downstream capacity determine **how much business work actually finishes**.

### 6.3. Classifying CPU-Bound vs. I/O-Bound

| Workload | Common bottleneck | Starting direction |
| --- | --- | --- |
| Light parse/validate then DB write | DB connections/transactions, locking | Bound tasks to DB connection pool and DB throughput |
| External HTTP call 200–800 ms | Downstream rate limits, timeouts, thread waits | Bounded concurrency, timeouts, circuit breakers |
| Encryption/compression, heavy image work | CPU cores, heap/GC | Thread pool close to available cores; monitor CPU |
| Long batching per business key | Business locks and ordering rules | Partition/serialize by key; do not just add consumers |
| Large messages (MBs) | Network, heap, and queue pressure | Small prefetch, tight memory control |
| Many instances yet low queue volume | Insufficient message supply | Do not add idle consumers |

### 6.4. Avoid "Magic Numbers"

Base configuration decisions on:

1. Inbound throughput `λin` and acceptable SLA latency.
2. p50/p95/p99 processing time, DB/API latencies.
3. Replica count, channels, and consumers per replica.
4. Prefetch, Ready/Unacked message counts.
5. Heap/GC, CPU, memory/disk alarms on broker and clients.
6. Error, requeue, retry, DLQ rates, and actual end-to-end delay.
7. Downstream limits and allowed rates.

If `λin` consistently exceeds `λout`, queue backlog grows regardless of consumer settings. You must **throttle publishing, safely scale processing capacity, or optimize business logic**—not blindly spawn more consumers.

## 7. Java Example: Four Consumers on Four Channels, Inline Processing

The first example prioritizes simplicity: one JVM, one `Connection`, four `Channel`s, each with **one `basicConsume`**, executing inside the callback and ACKing on the receiving channel.

In real environments, `billing.order-created.q` must be pre-declared by Billing or infrastructure with matching exchange/binding topology. Do not re-declare queues when the runtime service holds only `read` permission.

### 7.1. Illustrative Java Code

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;

public class InlineBillingConsumers {
    private static final String QUEUE = "billing.order-created.q";
    private static final int CONSUMERS = 4;
    private static final int PREFETCH = 8;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        // Production: setVirtualHost, username, password/TLS from secure config.

        try (Connection connection = factory.newConnection("billing-inline")) {
            List<Channel> channels = new ArrayList<>();

            for (int i = 0; i < CONSUMERS; i++) {
                final Channel channel = connection.createChannel();
                channels.add(channel);

                channel.basicQos(PREFETCH);

                channel.basicConsume(
                        QUEUE,
                        false, // Manual acknowledgements
                        (consumerTag, delivery) -> {
                            long deliveryTag =
                                    delivery.getEnvelope().getDeliveryTag();

                            boolean processed = false;

                            try {
                                String body = new String(
                                        delivery.getBody(),
                                        StandardCharsets.UTF_8);

                                // Real app: validate, idempotency, and
                                // database commit before acking.
                                System.out.println(
                                        consumerTag + " processing " + body);

                                processed = true;
                            } catch (Exception businessError) {
                                System.err.println(
                                        "Business error: " + businessError);
                            }

                            if (processed) {
                                channel.basicAck(deliveryTag, false);
                            } else {
                                // Needs matching DLX; otherwise message may be lost.
                                channel.basicNack(deliveryTag, false, false);
                            }
                        },
                        consumerTag ->
                                System.out.println("Cancelled " + consumerTag)
                );
            }

            System.out.println("Registered " + channels.size() + " consumers");
            new CountDownLatch(1).await(); // Service stays running until stopped.
        }
    }
}
```

**Understand accurately what this code does:**

- Registers **4 consumer subscriptions**—it does not claim the JVM has exactly 4 threads.
- Each consumer uses its own channel with prefetch 8; up to ~**32 Unacked deliveries** can exist across the four consumers when backlog is present.
- Business code inside the callback is **synchronous**. On a single consumer/channel, a later callback does not overtake an earlier callback in dispatch order.
- Different channels can execute callbacks concurrently, though actual parallelism depends on the Java client dispatcher/executor and task duration.
- Does not use `basicAck(..., true)`; each delivery is ACKed individually.
- `System.out.println` is only a placeholder; **it is not a business commit**.
- `CountDownLatch` keeps the lab program running long-term. Production services need controlled lifecycle and shutdown, closing channels/connections after running tasks complete.

If four callbacks regularly block for seconds on HTTP/DB, **measure the Java client's callback dispatch capacity** and wait times. You may need a separate business worker pool, yet do not blindly assume `setSharedExecutor` must equal consumer count.

### 7.2. When Is the Inline Model a Good Choice?

- Business logic is fast and easily bounded by consumer count.
- You want straightforward ACKs: finish work, ack right on the channel inside the callback.
- You do not need concurrent processing **within a single consumer**.
- Downstream resources easily handle the total active consumer count.
- Complexity of an async executor brings no clear benefit.

To raise concurrency, increase consumers/channels **in a controlled way** or add replicas, keeping global consumer count across the cluster in view.

## 8. Java Example: One Consumer, Bounded Business Executor

Another strategy **decouples the message-receiving callback from business task execution**. Consider one consumer on a channel with prefetch 4 and a business pool limited to 4 concurrent tasks.

To prevent the business executor from accepting unbounded tasks, the example uses a `Semaphore` and **submits only after acquiring a permit**. Tasks admitted to the executor **cannot exceed four**, even though `Executors.newFixedThreadPool` has an unbounded internal queue. The callback waits when busy instead of queuing millions of tasks client-side.

### 8.1. Code Demonstrating Bounded Concurrency

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.RejectedExecutionException;

public class BoundedBusinessWorkers {
    private static final String QUEUE = "billing.order-created.q";
    private static final int MAX_BUSINESS_TASKS = 4;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        ExecutorService workers =
                Executors.newFixedThreadPool(MAX_BUSINESS_TASKS);

        Semaphore slots = new Semaphore(MAX_BUSINESS_TASKS);

        try (Connection connection = factory.newConnection("billing-bounded");
             Channel channel = connection.createChannel()) {

            // Cap Unacked deliveries broker-side:
            channel.basicQos(MAX_BUSINESS_TASKS);

            channel.basicConsume(
                    QUEUE,
                    false,
                    (consumerTag, delivery) -> {
                        long deliveryTag =
                                delivery.getEnvelope().getDeliveryTag();

                        try {
                            // Callback waits when business slots are exhausted.
                            slots.acquire();
                        } catch (InterruptedException interrupted) {
                            Thread.currentThread().interrupt();
                            channel.basicNack(deliveryTag, false, true);
                            return;
                        }

                        try {
                            workers.submit(() -> {
                                boolean success = false;

                                try {
                                    String body = new String(
                                            delivery.getBody(),
                                            StandardCharsets.UTF_8);

                                    // Replace with real business transaction:
                                    // validate + idempotency + DB commit.
                                    System.out.println("Process " + body);

                                    success = true;
                                } catch (Exception businessError) {
                                    System.err.println(
                                            "Process failed: " + businessError);
                                } finally {
                                    try {
                                        if (success) {
                                            channel.basicAck(deliveryTag, false);
                                        } else {
                                            // Avoid tight requeue loops;
                                            // assumes proper DLX exists.
                                            channel.basicNack(
                                                    deliveryTag, false, false);
                                        }
                                    } catch (Exception ackError) {
                                        // Channel may have closed during reconnect.
                                        // Broker handles redelivery.
                                        System.err.println(
                                                "ACK/NACK failed: " + ackError);
                                    } finally {
                                        slots.release();
                                    }
                                }
                            });
                        } catch (RejectedExecutionException shuttingDown) {
                            slots.release();
                            channel.basicNack(deliveryTag, false, true);
                        }
                    },
                    consumerTag ->
                            System.out.println("Cancelled " + consumerTag)
            );

            System.out.println("Business slots = " + MAX_BUSINESS_TASKS);
            new CountDownLatch(1).await(); // Long-running service example.
        } finally {
            workers.shutdown();
        }
    }
}
```

**This pattern teaches concurrency bounds; it is not a complete production consumer library.** Important responsibilities remain:

- `basicQos(4)` caps Unacked messages sent by the broker to **this consumer**; `Semaphore(4)` caps tasks admitted to the business executor. Both mechanisms complement each other.
- Calling `basicAck(tag, false)` from a worker thread outside the callback is supported by the Java client for **individual** acks; **never use `multiple=true`** when tasks complete concurrently. Avoid concurrently publishing on this same channel from multiple workers.
- When processing finishes out of order, ACKs also occur out of order; that is safe as long as each tag is ACKed once.
- If the channel/connection drops while a task runs, **ACK can fail** and the broker may redeliver the message. Event-ID idempotency is essential.
- In production shutdown, **stop registering/accepting new work, drain running tasks, handle timeouts**, then close channel and connection. Calling `shutdown()` after the connection closes is not full graceful shutdown.
- For long tasks, mind the consumer acknowledgement timeout; do not hold Unacked messages indefinitely.
- `basicNack(..., requeue=false)` requires a configured DLX if failed messages must not be discarded.

### 8.2. Why Not Create an Unbounded Internal Queue?

A common anti-pattern:

```java
// No cap on queued waiting tasks.
ExecutorService pool = Executors.newFixedThreadPool(8);

channel.basicConsume(
        "billing.order-created.q", false,
        (tag, delivery) -> pool.submit(() -> process(delivery)),
        tag -> {});
```

**The dangerous flaw here is not just missing ACKs** in the snippet. `newFixedThreadPool` uses an **unbounded internal queue**; paired with high prefetch or many consumers, messages sit inside client RAM, creating heap pressure and preventing redistribution to other instances.

A sound design uses **finite prefetch, bounded task admission, full-queue handling, right-channel ACKs, timeouts, and shutdown coordination**. A fixed thread count alone does not protect the system.

## 9. Spring AMQP: Consumer Count and Thread Count Depend on Container

Spring AMQP offers two main listener containers:

- **`SimpleMessageListenerContainer` (SMLC)**.
- **`DirectMessageListenerContainer` (DMLC)**.

Both consume messages via `basic.consume` in the RabbitMQ Java client, yet their dispatch paths and concurrency settings differ.

### 9.1. SMLC: Dedicated Consumer Threads

SMLC uses an internal client queue and a **dedicated thread per consumer** in the container to invoke listeners. It lets you configure:

- `concurrentConsumers`: initial/minimum consumer count.
- `maxConcurrentConsumers`: maximum consumers when auto-scaling under load.
- `concurrency="2-4"`: `@RabbitListener` shorthand for 2 to 4 consumers.
- `prefetchCount`: Unacked cap per consumer.
- `taskExecutor`: executor supplying container threads; must have enough capacity for the consumer count.

Spring Boot example:

```yaml
spring:
  rabbitmq:
    host: localhost
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 8
        acknowledge-mode: auto
```

Listener:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingEventListener {

    @RabbitListener(queues = "billing.order-created.q")
    public void handle(String json) {
        // Validate + idempotency + DB transaction.
        // Do not return normally before business work finishes.
        System.out.println("Billing event: " + json);
    }
}
```

With SMLC under this configuration:

- Starts around **2 consumers** for the listener, scaling up to **4** per the container's load-monitoring algorithm; it does not necessarily jump immediately just because a backlog appears.
- The listener runs **synchronously** on the SMLC consumer thread, so concurrent business invocations match active consumer count unless you delegate manually.
- `prefetch=8` lets each consumer hold multiple Unacked deliveries; **it does not give each consumer eight threads**.
- Spring container **`acknowledge-mode: auto`** normally means the container acks after the listener finishes successfully per config—**not AMQP `autoAck=true`**.

**Important:** If a listener calls `CompletableFuture.runAsync(...)` and returns right away, do not assume Spring knows when the real task finishes to ACK at the right moment. Use framework-supported async return types with matching ack contracts, or use manual ack / redesign—never fire-and-forget to avoid ACKing before commit.

### 9.2. DMLC: Consumers per Queue, Listener Runs on Client Thread

DMLC invokes the listener **directly on the RabbitMQ Java client's dispatch thread**, without SMLC's intermediate queue or dedicated consumer thread. Concurrency is normally controlled via:

- `consumersPerQueue`: consumer count **for each queue**.
- `prefetchCount`.
- Client/connection-factory executor; threads may be shared depending on configuration.

Spring Boot example:

```yaml
spring:
  rabbitmq:
    host: localhost
    listener:
      type: direct
      direct:
        consumers-per-queue: 2
        prefetch: 8
        acknowledge-mode: auto
```

With a listener subscribed to **three queues** and `consumers-per-queue: 2`, total subscriptions are **3 × 2 = 6** on that container. That **does not mean six dedicated OS listener threads**.

DMLC does not use `concurrentConsumers`/`maxConcurrentConsumers` like SMLC, nor does it have SMLC's automatic load-based scaling algorithm. Consumers per queue can be adjusted via appropriate APIs.

### 9.3. `@RabbitListener(concurrency=...)` Requires Knowing Which Container Runs

```java
// For SimpleMessageListenerContainer:
// Minimum 2 consumers, maximum 4.
@RabbitListener(
        queues = "billing.order-created.q",
        concurrency = "2-4")
public void handleSimple(String event) {
    processEvent(event);
}
```

```java
// For DirectMessageListenerContainer:
// A single integer sets consumersPerQueue.
// Do not use "2-4" syntax with DMLC.
@RabbitListener(
        queues = "billing.order-created.q",
        concurrency = "2")
public void handleDirect(String event) {
    processEvent(event);
}
```

**These are two mutually exclusive alternatives**—do not declare both listeners consuming the same queue in a real application unless intentionally creating two competing consumer groups.

### 9.4. SMLC vs. DMLC Comparison Table

| Feature | SMLC | DMLC |
| --- | --- | --- |
| Callback path | Java client → container internal queue → consumer thread | Java client → listener on dispatch thread |
| Thread per consumer | Dedicated consumer thread | Client threads may be shared |
| Main concurrency settings | `concurrentConsumers`, `maxConcurrentConsumers` | `consumersPerQueue` |
| `concurrency="2-4"` | Means min–max range | **Invalid** as min–max; expects an integer |
| Listening to multiple queues | Consumer threads serve configured queue set | Consumers counted **per queue** |
| Activity-based auto-scaling | Supports scaling consumers up/down | No equivalent SMLC scaling mechanism |
| Internal context switch | Extra hop through internal queue | Avoids that hop |
| Good fit for | General-purpose workers adapting to load | Dynamic queue add/remove, simpler dispatch model |

Container choice **does not eliminate** the need for business backpressure. DMLC can block dispatch threads during slow HTTP calls; SMLC can block dedicated consumer threads. Both must still be bounded by DB/API capacity.

## 10. Multi-Replica Deployments: Calculating Total Consumers Accurately

Suppose Kubernetes deploys:

```text
billing-service:
    replicas = 3
    SMLC consumer concurrency per replica = 4
    prefetch per consumer = 10
```

Without single-active limits and under normal operation:

```text
Total consumer subscriptions ≈ 3 × 4 = 12
Maximum Unacked deliveries can reach ≈ 12 × 10 = 120
```

If each replica also opens an **8-thread business executor**, the deployment has **24 business worker slots** total across three replicas, not 12. If listeners execute inline without delegation, concurrent business invocations **stay close to active consumer count**, not prefetch × consumers.

| Configuration | Total subscriptions | Business capacity |
| --- | --- | --- |
| 3 replicas × 4 SMLC consumers, inline | 12 | Up to ~12 concurrent listener invocations |
| 3 replicas × 4 consumers, 2-slot gated pool per instance | 12 | Max 6 business tasks per gate |
| 3 replicas × 1 consumer, 8-slot gated async pool per instance | 3 | Max 24 tasks, if prefetch/dispatcher supply enough |
| 3 replicas × 4 consumers, prefetch 20 | 12 | **Does not mean 240 threads**; 240 is approximate Unacked cap |

These are **illustrative configurations**, not guaranteed capacity formulas. On a shared queue, consumers compete for incoming messages; if backlog is low, workers will sit idle.

### Consumers Can Be Bounded by Broker and Queue Limits

- Brokers limit connections/channels, queue counts, and node resources; subscriptions and threads are not free.
- RabbitMQ has `consumer_max_per_channel` to cap consumers per channel, yet **that is not a cap on JVM business threads**.
- Quorum queues have a single leader and cluster distribution dynamics; adding many consumers to one queue does not multiply one leader's capacity or bypass storage/replication limits.
- If a queue enables **Single Active Consumer (SAC)**, only **one consumer is active** at a time while others wait for failover; starting 20 consumers does not yield 20 active delivery streams on that queue.

## 11. Ordering, SAC, and Concurrency by Business Key

Multiple consumers and threads can make **completion order** differ from publish/enqueue order.

Example:

```text
Queue: order-1001 version 1 → version 2

Consumer A receives v1, DB call takes 600 ms.
Consumer B receives v2, DB call takes 40 ms.

Consumer B can commit v2 before A commits v1.
```

If business logic needs strict ordering per `orderId`, raising consumer count can break that invariant. Options:

1. Use **one consumer processing sequentially** when throughput is low and simple global ordering is required.
2. Use **Single Active Consumer** on classic/quorum queues while still **avoiding uncontrolled parallel business tasks** in the app if completion order matters.
3. Partition by business key (e.g., shard queues) and serialize execution per partition; design routing and ownership carefully.
4. Put **version/sequence numbers** in payloads so consumers detect out-of-order arrivals and perform conditional DB updates.
5. Preserve idempotency and version checks on redelivery.

### 11.1. SAC vs. Exclusive Consumer

- **Exclusive consumer:** on classic queues, one consumer takes exclusive consumption rights; the app must ensure re-registration if it dies.
- **Single Active Consumer:** multiple consumers register, the broker picks one active and fails over to standbys if active drops; supported on classic/quorum queues per RabbitMQ features.

SAC does not mean "one thread system-wide" if the active listener spawns parallel tasks. It restricts **which consumer receives broker deliveries**, not business-process locking.

## 12. Safe ACK/NACK Under Higher Concurrency

### 12.1. Publisher Confirms and Consumer ACKs Are Different

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    participant C as Consumer / worker
    P->>R: basic.publish(event)
    R-->>P: Publisher confirm ACK
    R->>C: Deliver to consumer
    C->>C: Validate + idempotency + DB commit
    C->>R: Consumer basic.ack(deliveryTag)
```

Publisher confirm only concerns the broker receiving/recording the publish per confirm semantics; it never proves a consumer processed it.

Consumer ACK is valid **only after business work completes safely** per contract. Raising concurrency while acking early increases the risk of losing work when workers crash.

### 12.2. Ack on the Same Channel, Not Necessarily the Same OS Thread

In the Java client, delivery tags are **channel-scoped**. Async workers can send individual acks on the receiving channel per client guidance; **never use another channel**.

**Never use `basicAck(tag, true)` when workers finish out of order.** `multiple=true` acks all deliveries up to a tag on the channel, potentially acking tasks still running and triggering double-ack errors.

Example:

```text
Channel C receives delivery tags 10, 11, 12.
Worker for tag 12 finishes first.

basicAck(12, true)  → may ack 10, 11, and 12 even though 10/11 are unfinished.
basicAck(12, false) → acks only tag 12; much safer.
```

### 12.3. Failures Between Commit and ACK

```text
T1: Consumer processes eventId=evt-1001.
T2: DB commit succeeds.
T3: Connection drops before RabbitMQ receives ACK.
T4: Broker requeues unacked delivery.
T5: Another consumer receives evt-1001 again.
```

This is why **idempotent processing** is mandatory for critical side effects. A standard approach:

- Insert `eventId` into a `processed_events` table with a unique constraint inside the same DB transaction as business updates.
- If the event was already processed, skip repeating side effects and ack the new delivery with its new tag.
- Never store delivery tags as business IDs: tags belong to a channel and change across reconnects.

### 12.4. Retries and Dead-Lettering Under High Load

More threads also mean more simultaneous failures when downstream goes down. If every worker immediately calls `basicNack(requeue=true)`, the queue can spiral into a **requeue loop**.

Classify failures:

| Error | Suggested response |
| --- | --- |
| Invalid payload/schema | Reject without requeue; route to DLX/DLQ if designed |
| Transient downstream timeout | Retry with backoff and finite attempt limit |
| DB overloaded / connection pool exhausted | Lower concurrency, apply backpressure, possibly throttle publishers |
| Consumer shuts down mid-task | Bounded drain, redelivery, and idempotency |
| Message redelivered repeatedly | Check poison-message handling, quorum delivery limit, and DLQ |

`basicNack(tag, false, false)` routes to a DLX only if the queue is configured accordingly; without a DLX route, the message can be discarded. Never copy nack behavior to production without defining the intended outcome.

## 13. Where Does Backpressure Actually Live?

A system can have multiple chained queues:

```mermaid
flowchart LR
    Q["RabbitMQ queue<br/>messages_ready"] --> P["Consumer prefetch<br/>Unacked"]
    P --> E["Executor queue<br/>pending tasks"]
    E --> W["Business worker slots"]
    W --> DB["DB / HTTP service<br/>rate & connections"]
```

If there are only 4 business worker slots yet RabbitMQ pre-delivers 200 messages into an unbounded executor queue, the backlog simply moves from the **broker queue** into **JVM memory**. Throughput does not rise, while the broker sees lots of Unacked messages and the client suffers memory pressure.

For effective backpressure:

1. **Keep internal business queues bounded** (or omit an extra queue).
2. Set **prefetch aligned** with active task capacity and intended buffering.
3. Choose consumer counts so total load does not overwhelm DB/API capacity.
4. Under overload, **never ack early** and never tight-requeue continuously.
5. Use timeouts, circuit breakers, rate limiters, and backoff retries.
6. Monitor broker backlog, Unacked, task queue depth, active worker count, and downstream latency together.

### 13.1. A Useful Starting Rule

For inline listeners, try starting with:

```text
consumers per replica = min(allowed concurrent business tasks,
                            resource limit / replicas)

prefetch per consumer = small, finite (e.g., 4–16)
```

This is merely a **starting point to measure**, not a RabbitMQ rule. For huge messages or very slow tasks, lower prefetch. For tiny messages and ultra-fast tasks, raise it gradually.

When delegating to an async worker pool, size prefetch around **total worker capacity + bounded buffer**. Letting `consumers × prefetch` far exceed task capacity does not speed up execution.

## 14. Observing and Benchmarking the Right Metrics

To know whether raising concurrency actually helped, do not just count threads or consumers. Measure at least:

| Metric | Question it answers |
| --- | --- |
| `messages_ready` | Is the queue building undelivered backlog? |
| `messages_unacknowledged` | How many deliveries are held awaiting ack? |
| Consumer count | How many subscriptions does the broker see? |
| Consumer active flag | Under SAC, which consumer is actually active? |
| Delivery/ack rates | Did real throughput increase after tuning? |
| Redelivery/requeue rate | Did higher concurrency trigger more errors or retry loops? |
| Business active workers | How many business tasks are genuinely executing? |
| Executor queue depth | Is work piling up inside the JVM instead of the broker? |
| DB pool utilization/wait time | Has downstream become the bottleneck? |
| HTTP latency / timeouts | Are dependent services stalling? |
| CPU, heap, GC, threads | Did more threads create client pressure? |
| Broker memory/disk alarms | Are resource alarms throttling publishing/delivery? |
| p95/p99 end-to-end latency | Are events arriving late despite high ack rates? |

Example CLI commands with admin access:

```bash
# Ready, Unacked, and consumer stats for queues in vhost /.
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers

# Registered consumers list.
rabbitmqctl list_consumers -p /

# Active connections and channels.
rabbitmqctl list_connections name user vhost channels state
rabbitmqctl list_channels connection number consumer_count messages_unacknowledged
```

Supported field names can vary across RabbitMQ versions; consult `rabbitmqctl help`, the Management UI, or Prometheus metrics if adjustments are needed. Broker metrics will not show JVM business thread counts: **instrument the application** to expose active workers, executor queue depth, and processing durations.

### 14.1. Controlled Load-Testing Procedure

1. Set up a test queue of the right type (classic/quorum), realistic message sizes, and simulated faults.
2. Fix publish rate, event size, replica count, and downstream capacity.
3. Run a baseline, e.g., 1 replica, 2 consumers, prefetch 4.
4. Measure throughput, latency, Ready/Unacked, CPU/heap, worker slots, and DB waits.
5. Increase **one variable at a time**: consumer count, prefetch, or business pool.
6. Run long enough to observe backlog trends and GC, not just the first few seconds.
7. Inject faults: slow DB, lost connections, killing one replica, redeliveries.
8. Compare results; keep the smallest configuration meeting SLAs with headroom.

**Never run destructive load benchmarks on a production cluster.** When evaluating quorum queues, check replication, disk, and failover alongside broker node health.

## 15. Common Design Mistakes

| Situation | Why it is wrong | Right approach |
| --- | --- | --- |
| "8 consumers = 8 Java threads" | Java client/DMLC use dispatch executors; SMLC uses dedicated consumer threads | Check client/container type and inspect thread dumps |
| "Prefetch 50 = 50 business threads" | Prefetch caps unacked deliveries; it creates no threads | Bound worker pools explicitly |
| "More threads = higher throughput" | DB/API or CPU may already be saturated | Measure downstream, rate limits, and SLAs |
| 20 consumers on one channel with slow callbacks | Same-channel deliveries dispatch sequentially; slow callback stalls others | One consumer/channel when independent concurrency is needed |
| Sharing one channel for concurrent multi-thread publishing | Risk of frame interleaving and confirm errors | Dedicated/managed channel pool |
| `basicAck(tag, true)` from out-of-order async workers | Acks unfinished deliveries and causes double-ack errors | Use `multiple=false` on right channel/tag |
| `newFixedThreadPool` with unbounded internal queue | Work piles up in JVM, causing OOM/latency | Semaphore/bounded executor and finite prefetch |
| SMLC listener returns right after `runAsync` | Container may ack before async task commits | Synchronous handling or managed async API / manual ack |
| Using `concurrency="2-8"` on DMLC | DMLC takes an integer `consumersPerQueue` | Distinguish DMLC from SMLC |
| 10 pods × 8 consumers while DB handles only 16 concurrent ops | Total load overwhelms downstream | Global gate/rate limit and lower concurrency |
| Enabling SAC expecting 10 consumers to process in parallel | Only one active consumer gets deliveries | Choose SAC for ordering/failover, not parallel scaling |
| Infinite requeue when DB is down | Redelivery loop and amplified load | Backoff, bounded retries, DLQ, and circuit breakers |
| Missing idempotency | Crash between DB commit and ack repeats business work | Dedupe by event ID / unique constraint |
| Creating a separate queue per business thread | Unnecessary topology and overhead | Shared work queue with competing consumers |
| Monitoring only `consumers`, ignoring `Unacked`/worker depth | Misses backlog shifted into JVM RAM | Observe both broker and application metrics |

## 16. Practice Exercises with Answers

**Q1 — Prefetch and threads.** An app has 3 AMQP consumers, each with prefetch 10, and a business pool capped at 4 tasks. Will 30 business tasks run concurrently?

**A:** No. Up to roughly **30 Unacked deliveries** can be granted by the broker, yet the pool has only 4 worker slots if gated. Remaining deliveries sit waiting and add latency.

**Q2 — Multiple replicas.** Five Billing pods each run 2 consumers with prefetch 8. What are total subscriptions and potential Unacked deliveries?

**A:** **10 subscriptions** and up to roughly **80 Unacked deliveries** when backlog exists, all consumers are active, and no other limits apply. It does not mean 80 threads.

**Q3 — Spring container.** What does `@RabbitListener(concurrency="3-6")` mean on SMLC?

**A:** SMLC starts 3 consumers and can scale up to 6 per its configured scaling mechanism. Prefetch still caps unacked deliveries **per consumer**.

**Q4 — How does DMLC differ?** With DMLC listening to two queues and `consumersPerQueue=3`, how many subscriptions exist?

**A:** **6 subscriptions** on the container—3 per queue. Do not infer six dedicated listener threads; the client dispatch executor may share threads.

**Q5 — Downstream resources.** Workers have 20 consumers, yet the DB sustains only 6 concurrent queries/transactions. Will raising consumers to 40 shrink backlog?

**A:** No. It increases threads waiting on the DB, timeouts, and redeliveries. Tune to the DB pool/throughput, optimize queries, or scale the DB intentionally.

**Q6 — Out-of-order ACK.** A channel receives tags 5, 6, 7. Tag 7 finishes first. Should it call `basicAck(7, true)`?

**A:** No. That would also ack 5 and 6 before those tasks finished. Call `basicAck(7, false)` on that same channel.

**Q7 — Async issue.** An SMLC listener receives a message, calls `CompletableFuture.runAsync(...)`, and returns immediately while using `AcknowledgeMode.AUTO`. What is the risk?

**A:** The container considers the listener finished and acks before the async task commits. Use framework-supported async return mechanisms properly or manage manual ack with lifecycle/error handling—never fire-and-forget.

**Q8 — Single Active Consumer.** A SAC queue has 5 registered consumers. When the active consumer drops, what happens?

**A:** The broker promotes another consumer to active to resume deliveries; five consumers never receive in parallel. Unacked messages from the old connection may redeliver, requiring idempotency.

**Q9 — Queue filling Ready.** The broker reports rising `messages_ready`, while the app shows `activeWorkers=4/4` and high `dbWaitP95`. Should you add consumers first?

**A:** Usually no. The bottleneck is the business pool/DB. Measure and resolve upstream/downstream bottlenecks, slow intake, or scale DB capacity; adding consumers can worsen contention.

**Q10 — Multiple consumers on one channel.** The Java client has 4 consumers on one channel, and one callback takes 2 seconds. Can other callbacks be affected?

**A:** Yes. Delivery callbacks on the same channel dispatch in order; a slow callback can stall dispatch for other callbacks on that channel. Separate channels if independent concurrency is needed.

**Q11 — Many threads without task cap.** A consumer uses `Executors.newFixedThreadPool(8)`, submits infinitely, and sets huge prefetch. What are the risks?

**A:** The executor queue grows unbounded, messages linger in JVM memory, Unacked swells, risking OOM and massive redeliveries after crashes. Use bounded admission, finite prefetch, and monitoring.

**Q12 — Uncertain ACK.** DB commit succeeds, worker sends ACK, yet the network drops before the broker receives it. What should happen?

**A:** Expect redelivery and apply **idempotent processing** by event ID. Never reuse the old delivery tag on a new channel; process the new delivery with its new tag.

**Q13 — P99 latency.** Throughput rose after scaling from 2 to 10 consumers, yet p99 end-to-end latency spiked sharply. What could cause this?

**A:** Downstream contention, internal queueing, messages held Unacked too long, thread scheduling, GC, retries, or resource alarms. Inspect DB/API p95/p99, executor queue depth, and Unacked before scaling further.

**Q14 — QoS.** You call `basicQos(1)` and then run a `basicGet(queue, false)` loop repeatedly without acking. Will fetched messages stop at 1?

**A:** Not via prefetch. RabbitMQ does not apply prefetch to `basic.get`; the client must self-limit in-flight fetches. Prefetch governs consumer subscriptions.

## 17. Safe Consumer Concurrency Checklist

- **Explicitly defined** connections, channels, consumer subscriptions, client dispatch threads, and business worker slots?
- **Know the Spring container type**: SMLC vs. DMLC, and matching concurrency properties?
- **Summed total consumers across the whole deployment**, not just one pod?
- **Identified target throughput/SLA and bottleneck**: CPU, DB, HTTP, or broker?
- **Chosen finite prefetch** aligned with message size, processing time, and RAM limits?
- **Bounded executor/semaphore** in place if listeners delegate to async tasks?
- **Avoided sharing channels for concurrent publishing** and avoided `multiple=true` ACKs from async workers?
- **Valid manual ack or Spring AUTO**, ensuring business work completes before ACK?
- **Idempotency** and strategies for redelivery, bounded retries, and DLX/DLQ?
- **Business-key ordering** handled if required (SAC/serialization/versioning evaluated)?
- **Thread/connection pools sized realistically** to support the chosen consumer concurrency?
- **Monitoring Ready/Unacked, `activeWorkers`**, executor queue depth, DB wait, errors, and p99 latency?
- **Tested reconnect/shutdown** to verify behavior of running tasks and Unacked messages?
- **Reviewed security, vhosts, and permissions** without over-granting rights just to scale consumers?
- **Understood quorum queues/cluster/resource alarms**, never treating consumer count as a reliability guarantee?

## 18. Summary

**AMQP consumer count is not business thread count.** Consumers govern where RabbitMQ sends deliveries, the Java client/Spring AMQP governs how callbacks are dispatched, and the application governs business parallelism and downstream load limits.

Quick rules to remember:

1. **Distinguish consumers, callback threads, business workers, channels, and prefetch.**
2. **Estimate capacity from throughput × processing time**, bounded by DB/API/CPU—never blindly raise consumers.
3. **Prefetch caps Unacked messages rather than creating threads**; use a bounded executor if delegating tasks.
4. **SMLC and DMLC have different threading models**: SMLC uses dedicated consumer threads, while DMLC invokes listeners on Java client dispatch threads.
5. **Ack on the right channel/tag after commit; never use multiple ACK when workers finish out of order.**
6. **Ordering, idempotency, retry/DLQ, and graceful shutdown** are mandatory when scaling concurrency for critical workloads.

Consumer tuning is only one piece of a reliable RabbitMQ system. It must work alongside exchange–binding–queue topology, publisher confirms, consumer acknowledgements, quorum queues, backpressure, security, and cluster observability.

### References

- [RabbitMQ — Java Client API Guide: Consumer Dispatch, Thread Safety](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumers: Single Active Consumer, Priorities, Limits](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Channels and Resource Usage](https://www.rabbitmq.com/docs/channels)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring AMQP — Choosing a Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html)
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html)
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
