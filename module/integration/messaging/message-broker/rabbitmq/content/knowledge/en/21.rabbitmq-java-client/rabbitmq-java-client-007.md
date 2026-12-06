# Managing Executors and Avoiding Unsafe Channel Sharing

## 1. Objectives and Real-World Context

In asynchronous messaging systems using RabbitMQ, a Java application often has multiple threads sending events, multiple consumers processing work, and one or more `ExecutorService` instances managing concurrent tasks. Misunderstanding the usage scope of `Channel` can cause applications to send corrupted messages, lose connections, or encounter hard-to-reproduce bugs under higher load.

This lesson belongs to the **RabbitMQ Java Client** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. The knowledge here supports hands-on lessons on exchanges, queues, bindings, routing, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, security, load limits, and cluster operations. Examples focus on the **plain Java Client** (`com.rabbitmq:amqp-client`, AMQP 0-9-1 protocol); Spring AMQP provides its own channel caching and management mechanisms.

After this lesson, you will be able to:

1. Distinguish between **client I/O threads**, the **executor running consumer callbacks**, and **executors running business logic**.
2. Explain why multiple threads should not concurrently publish on a single `Channel`.
3. Design a long-lived `Connection` paired with independent `Channel` instances for publishers and consumers.
4. Configure bounded executors, shut them down in the right order, and tune `prefetch` to limit backlog.
5. Identify risks when offloading consumer processing to worker threads and then calling `basicAck`/`basicNack`.

## 2. Distinguishing Connection, Channel, and Executor

`ConnectionFactory` holds connection settings; `Connection` is an AMQP/TCP connection to the broker; `Channel` is a logical channel for declaring resources, publishing, consuming, or acknowledging. One `Connection` can open multiple `Channel` instances.

Within a Java process, the following thread groups can coexist:

| Execution Group | Responsibility | Who Manages It? |
| --- | --- | --- |
| RabbitMQ Java Client I/O Thread | Reads/writes AMQP data over the socket and coordinates connection events. | Managed by the Java Client; never run long blocking business logic at this layer. |
| Consumer Callback Dispatch Executor | Executes callbacks registered via `basicConsume`, such as `DeliverCallback`. | Created by the Java Client by default, or supplied by the application. |
| Business Processing Executor | Processes orders, calls APIs, writes to databases, computes, or publishes work from workers. | Created, bounded, and shut down by the application itself. |

```mermaid
flowchart TB
    A[Java Application] --> E[Application Executor]
    E --> W1[Worker 1]
    E --> W2[Worker 2]
    W1 --> C1[Channel 1]
    W2 --> C2[Channel 2]
    C1 --> CONN[Shared Connection]
    C2 --> CONN
    CONN <--> BROKER[(RabbitMQ broker)]
    BROKER --> IO[Java Client I/O Thread]
    IO --> CB[Callback Dispatch Executor]
    CB --> K[Consumer Callback]
```

The diagram illustrates thread **roles**, not the literal path of each network frame. The Java Client coordinates receiving data and dispatching callbacks. **Sharing a `Connection` is a common pattern; sharing a `Channel` for concurrent publishing from multiple threads is a hazard to avoid.**

## 3. Why Is Sharing a Channel Across Publisher Threads Dangerous?

A channel holds protocol state: publisher confirm sequence numbers, consumer tags, delivery tags, transactions, and publish frame streams. A single `basicPublish` can consist of multiple AMQP frames (method, header, body). If two threads call `basicPublish` on the same channel without proper synchronization, frames can interleave and cause frame/protocol errors or unpredictable results.

### Code Pattern to Avoid

```java
// Illustrating a design flaw: two threads sharing one channel to publish.
Channel sharedChannel = connection.createChannel();

ExecutorService workers = Executors.newFixedThreadPool(2);
workers.submit(() -> {
    // Thread A uses sharedChannel.
    publishOrder(sharedChannel, "order-A");
});
workers.submit(() -> {
    // Thread B also uses sharedChannel concurrently.
    publishOrder(sharedChannel, "order-B");
});
```

Here `publishOrder(...)` merely symbolizes a publish operation. This snippet **demonstrates an anti-pattern**, not a complete runnable program. Failures may not appear under low traffic yet occur when two workers publish nearly simultaneously.

Possible impacts:

- Protocol errors causing RabbitMQ to close the connection or channel; other publishers sharing that connection are affected too.
- Publisher confirm outcomes become hard to correlate with business operations if sequence number management lacks synchronization.
- Intermittent failures depending on runtime timing and load, escaping sequential testing.

**Practical rule:** each publisher thread owns a dedicated `Channel` during its working lifetime; threads may share a `Connection` when scale and isolation requirements allow. Never create a new `Connection` per message.

> `Channel` is not considered a general-purpose thread-safe object. Although publishing alone can be guarded with `synchronized` or equivalent locks, doing so reduces parallelism and easily misses other operations sharing the same channel state. With multiple publisher threads, giving each worker an independent channel is simpler.

## 4. Safe Publisher: One Channel per Worker

The example uses Java 17+, a compatible `com.rabbitmq:amqp-client` 5.x library, a running broker, and an account with declare/publish permissions on the vhost. Maven dependency:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.22.0</version>
</dependency>
```

Version `5.22.0` is for illustration only and does not imply the latest version. Choose a version according to your project's dependency policy.

Save the file `src/main/java/example/ChannelPerWorkerDemo.java`:

```java
package example;

import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class ChannelPerWorkerDemo {
    private static final String QUEUE = "demo.java.executor.jobs";
    private static final int WORKERS = 4;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(envOrDefault("RABBITMQ_HOST", "localhost"));
        factory.setPort(Integer.parseInt(envOrDefault("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(envOrDefault("RABBITMQ_VHOST", "/"));
        factory.setUsername(requiredEnv("RABBITMQ_USERNAME"));
        factory.setPassword(requiredEnv("RABBITMQ_PASSWORD"));
        factory.setRequestedHeartbeat(30);
        factory.setAutomaticRecoveryEnabled(true);

        ExecutorService publisherPool = Executors.newFixedThreadPool(WORKERS);

        try (Connection connection = factory.newConnection("publisher-workers-demo")) {
            // Declare the queue once using a setup channel.
            try (Channel setupChannel = connection.createChannel()) {
                setupChannel.queueDeclare(QUEUE, true, false, false, null);
            }

            List<Future<?>> futures = new ArrayList<>();

            for (int workerId = 0; workerId < WORKERS; workerId++) {
                final int id = workerId;
                futures.add(publisherPool.submit(() -> {
                    // Each task keeps its own channel throughout the publish loop.
                    try (Channel channel = connection.createChannel()) {
                        channel.confirmSelect();

                        for (int index = 0; index < 10; index++) {
                            String message = "worker=" + id + ", message=" + index;
                            channel.basicPublish(
                                    "", QUEUE,
                                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                                    message.getBytes(StandardCharsets.UTF_8)
                            );
                        }

                        // Wait for broker confirmation of the batch published on this channel.
                        channel.waitForConfirmsOrDie(10_000);
                        System.out.println("Worker " + id + ": 10 publishes confirmed");
                    } catch (Exception e) {
                        throw new IllegalStateException("Publisher worker " + id + " failed", e);
                    }
                }));
            }

            // Close connection only after all workers finish.
            for (Future<?> future : futures) {
                future.get(); // Propagate worker exceptions back to main.
            }
        } finally {
            publisherPool.shutdown();
            if (!publisherPool.awaitTermination(15, TimeUnit.SECONDS)) {
                publisherPool.shutdownNow();
            }
        }
    }

    private static String envOrDefault(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing environment variable: " + key);
        }
        return value;
    }
}
```

Set `RABBITMQ_HOST`, `RABBITMQ_PORT`, `RABBITMQ_VHOST`, `RABBITMQ_USERNAME`, and `RABBITMQ_PASSWORD` in your IDE run configuration or execution environment. Passwords must come from secrets/environment variables and never be committed to a repository. For a local broker, typical values are `localhost`, `5672`, and `/`; the account must have appropriate permissions.

### Why Is This Example Safer?

- `publisherPool` has **4 worker threads**; each task calls `connection.createChannel()` for itself. No `Channel` is shared across tasks.
- All publishers can share the `Connection`, reducing overhead compared to creating a new TCP/AMQP connection per message.
- The queue is declared before publishing. Using the default exchange (`""`) and the queue name as routing key routes messages to the declared queue.
- `confirmSelect()` with `waitForConfirmsOrDie(...)` confirms the publish batch on **the worker's own channel**. Confirms detect publishes unconfirmed by the broker; confirms do not replace error handling and business deduplication.
- `Future.get()` waits for tasks to finish and surfaces worker errors. `shutdown()`/`awaitTermination()` releases the thread pool.

**Limitations of the example:** Each task publishes only 10 messages and closes its channel. For continuously running publishers, assign a longer-lived channel per worker or use a pool/channel manager with borrow-return semantics ensuring **a channel is never used concurrently**. This example focuses on channel ownership and does not fully implement interrupt handling on shutdown, publish failure retries, or resending unconfirmed messages. If one `Future` fails and causes the main thread to exit early, production applications must cancel/await remaining workers before closing the connection.

## 5. Consumer Callback Executor vs. Business Executor

The RabbitMQ Java Client dispatches consumer callbacks on an executor separate from the socket-reading thread. This allows callbacks to issue appropriate AMQP commands, yet a **slow callback** still delays subsequent deliveries on that channel. Depending on the workload, increase the number of consumers/channels or offload heavy business logic to a dedicated worker pool.

### Configuring a Shared Callback Executor

```java
ExecutorService callbackExecutor = Executors.newFixedThreadPool(8);

ConnectionFactory factory = new ConnectionFactory();
factory.setHost("rabbitmq.internal");
factory.setUsername(System.getenv("RABBITMQ_USERNAME"));
factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));
factory.setSharedExecutor(callbackExecutor);

try (Connection connection = factory.newConnection("consumer-service")) {
    // Register consumers on channels and keep the service running.
    // Consumer setup is shown below.
} finally {
    // An application-supplied executor must be shut down by the application after connections stop.
    callbackExecutor.shutdown();
}
```

`setSharedExecutor(...)` instructs the client to use the provided executor for dispatching callbacks. When multiple connections share this executor, **do not shut down the pool while another connection still needs callbacks**. In practice, also await task termination and handle interrupts according to your service's shutdown policy. This executor is for callbacks, **not** a way to make a single `Channel` safe for concurrent use by multiple publisher threads.

A callback pool that is too small can make consumers wait on one another; one that is too large increases thread count, memory usage, and pressure on downstream services. Avoid using the same pool for both callback dispatch and long-blocking business tasks (database, HTTP, heavy CPU): long tasks can starve threads and delay deliveries/acks.

## 6. Consumer: One Channel per Consumer Worker

When multiple consumers need parallel processing, an easy-to-control model is opening **one separate channel per consumer**, sharing a connection when appropriate. The snippet below illustrates registering consumers once an active `Connection` exists:

```java
List<Channel> consumerChannels = new ArrayList<>();

for (int workerId = 0; workerId < 4; workerId++) {
    Channel channel = connection.createChannel();
    consumerChannels.add(channel);

    // Limit unacknowledged messages delivered to the consumer.
    channel.basicQos(10);

    channel.basicConsume("demo.java.executor.jobs", false,
        (consumerTag, delivery) -> {
            long deliveryTag = delivery.getEnvelope().getDeliveryTag();
            try {
                processBusinessMessage(delivery.getBody());
                channel.basicAck(deliveryTag, false);
            } catch (Exception businessError) {
                // Example: route to DLX if the queue has a DLX configured.
                // Never infinitely requeue messages that always fail.
                channel.basicNack(deliveryTag, false, false);
            }
        },
        consumerTag -> System.out.println("Consumer cancelled: " + consumerTag)
    );
}

// On service shutdown: stop receiving, wait for active callbacks, then close channels.
// processBusinessMessage(...) is implemented by the application.
```

Callbacks on the **same channel** are normally dispatched sequentially by the client; callbacks on **different channels** can run concurrently depending on the executor. `basicQos(10)` limits unacknowledged deliveries per RabbitMQ's prefetch scope, preventing the application from buffering excessive unprocessed messages. Using multiple consumers with suitable prefetch is usually more effective than sharing a channel across threads.

**Important lifecycle note:** The `Channel` instances in this example must stay open for the entire consumer lifetime. Avoid closing the channel right after `basicConsume()` as you might with `try-with-resources` in a short-lived publisher task. During shutdown, stop accepting new work, wait for in-flight handlers, and then close channels and connections; closing too early causes unacknowledged messages to return for redelivery once the broker detects channel closure.

## 7. Offloading Consumer Work to a Worker Pool: Common Pitfalls

Suppose a callback receives a delivery and immediately submits work to an `ExecutorService`:

```java
// Illustrating the offload concept: missing error handling and lifecycle management.
deliverCallback = (consumerTag, delivery) -> {
    businessPool.submit(() -> processBusinessMessage(delivery.getBody()));
    channel.basicAck(delivery.getEnvelope().getDeliveryTag(), false);
};
```

This pattern is **business-incorrect**: the broker is told the message succeeded **the moment the job enters the executor**, even though the task may sit in the pool's queue, get rejected, or fail during execution. For reliable processing, ack **only after processing succeeds**.

When designing offloading, you must solve all of the following together:

1. **Ack after processing:** call `basicAck(deliveryTag, false)` only when processing completes. On failure, decide `basicNack`/`basicReject` with `requeue` according to your retry, dead-letter, and idempotency policies.
2. **Do not use `multiple=true` carelessly:** concurrent jobs may finish out of delivery order. `basicAck(tag, true)` can acknowledge lower-tag deliveries that are **still unfinished**, or cause duplicate acks when another worker acks separately.
3. **Manage channel access:** acking from another thread differs from concurrent publishing, yet you must still control lifecycle, concurrent method calls, delivery tags, and channel recovery after disconnects. To preserve clear single ownership, return worker outcomes to a dedicated ack coordinator for that channel.
4. **Bound backlogs:** a fixed thread pool with an unbounded work queue can still exhaust memory. Combine `basicQos(prefetch)` with a bounded queue and explicit handling for `RejectedExecutionException` rather than ignoring submission failures.
5. **Shutdown and recovery:** on stop/reconnect, avoid acking on closed channels; unacknowledged messages may be redelivered. Handlers must be idempotent even when a consumer finished work but lost connection before the ack reached the broker.

If workload allows, processing and acking directly in the callback of each dedicated channel keeps concurrency state much simpler. When processing is long or higher throughput is required, offload only after clearly designing acking, queue bounds, and shutdown.

## 8. Choosing Pool Sizes, Prefetch, and Load Limits

| Component | Starting Guideline | Monitor and Tune |
| --- | --- | --- |
| Publisher worker pool | Fixed worker count, each worker/channel independently owned. | Publish rate, confirm latency, task queue depth, channel count. |
| Consumer callback executor | Enough threads for active consumers; avoid long-blocking callbacks. | Callback latency, busy threads, dispatch wait time. |
| Business worker pool | Sized according to CPU/I/O and downstream system capacity. | CPU, database/API latency, queue depth, task rejections. |
| `basicQos(prefetch)` | Start small (e.g., 5–20 messages/consumer), then load-test. | Unacked count, throughput, processing duration, balance across consumers. |
| Connection/channel count | Reuse connections; allocate channels per worker/consumer. | Channel/connection count, memory, network, reconnect overhead. |

Numbers are **starting points for measurement**, not optimal settings for every system. For example, 4 consumers with prefetch 10 can receive up to about 40 unacknowledged deliveries under RabbitMQ's per-consumer prefetch settings. Increasing prefetch does not create more CPU; if consumers process slowly without enough threads, unacked messages only pile up without improving throughput.

### Business Pool with a Bounded Queue

```java
ThreadPoolExecutor businessPool = new ThreadPoolExecutor(
    4, 4,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(100),
    new ThreadPoolExecutor.AbortPolicy()
);
```

To use the snippet above, import `java.util.concurrent.ThreadPoolExecutor`, `ArrayBlockingQueue`, and `TimeUnit`. `AbortPolicy` throws `RejectedExecutionException` when the pool is full or shutting down; the delivery-receiving layer must catch this and never ack it as successful. Choosing `CallerRunsPolicy` makes the callback thread execute the task directly when the pool is full; that creates backpressure but can also block the callback for a long time. Which queue and rejection policy to use depends on your service's latency and recovery requirements.

## 9. Troubleshooting and Operational Checks

| Symptom | What to Investigate | How to Fix |
| --- | --- | --- |
| Connection/channel closes when multiple publishers run | Multiple threads publishing on one channel, protocol error, or uncaught exception. | Give each worker its own channel; check stack traces and RabbitMQ logs. |
| Message acked yet job failed | Acked immediately after `submit()` to pool. | Ack after business logic succeeds, with failure paths and deduplication. |
| High unacked count, low processing rate | Prefetch too high, callback blocking, pool starved, or slow backend. | Lower prefetch, bound backlog, identify bottlenecks, and load-test. |
| Many threads yet throughput does not improve | Thread context switching, contention, channel sharing, saturated downstream services. | Profile each layer; increase channels/consumers sensibly instead of just adding threads. |
| Deadlock or hung shutdown | Callbacks/workers waiting on each other, closing executor before stopping consumers, unbounded blocking tasks. | Define clear shutdown ordering, wait timeouts, and interrupt handling. |
| Message reprocessed after reconnect | Broker redelivered unacked messages; previous ack was not confirmed. | Idempotency by message/business key; do not assume exactly-once just from automatic recovery. |

Log useful diagnostics: connection name, channel/consumer ID, routing key, message ID, processing duration, pending task count, and publish/ack errors. Avoid logging credentials or sensitive payloads. On the broker, monitor connection/channel counts, `ready` and `unacked` message counts, consumer utilization/capacity, resource alarms, and publish/deliver/ack rates.

## 10. Exercises and Self-Assessment

**Exercise 1 — Verifying Channel Ownership:** Run `ChannelPerWorkerDemo` with 4 workers, each sending 10 messages. Verify the queue receives all messages when the broker is healthy, inspect publisher confirms, and increase worker count in small increments. Never run infinite send loops against a shared broker.

**Exercise 2 — Concurrent Processing:** Create 4 consumers on separate channels with `basicQos(5)` and manual ack. Add a simulated processing delay per message; measure throughput, `unacked`, and the effect of changing prefetch from 5 to 10.

**Exercise 3 — Failure Simulation:** Make a message fail processing; demonstrate why acking immediately after `submit()` is wrong. Replace it with acking after success and handle `nack` via a retry or dead-letter policy, ensuring no infinite requeue loop occurs.

**Self-Check Questions:**

1. Why is sharing a `Connection` across threads acceptable, whereas sharing a `Channel` for concurrent publishing is dangerous?
2. Does `factory.setSharedExecutor(...)` make `Channel` thread-safe? What work does that executor serve?
3. With 8 consumers each having prefetch 10, what can happen if the database becomes very slow?
4. Why is `basicAck(deliveryTag, true)` risky when multiple workers finish deliveries out of order?
5. If an app calls `basicAck` and the connection immediately drops, why is idempotent message processing still required?

**Completion criteria:** You can explain the three types of executors, design a publisher with one channel per worker, observe errors with `Future`, separate callback/business executors when needed, perform manual ack at the right time, and plan load limits and shutdown ordering. These principles form the foundation for safer publisher confirms, consumer acknowledgements, retries, and quorum queues with the RabbitMQ Java Client.
