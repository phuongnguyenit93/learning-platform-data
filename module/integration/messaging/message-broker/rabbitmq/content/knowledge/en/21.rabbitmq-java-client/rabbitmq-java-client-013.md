# Closing Resources, Handling Exceptions, and Shutting Down Applications in the Right Order in the RabbitMQ Java Client

## 1. Objectives and Real-World Context

In the **RabbitMQ Java Client** chapter of the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module, we have used Java or Spring AMQP to connect to RabbitMQ, route through exchanges/bindings/queues, publish with publisher confirms, and receive messages via consumer acknowledgements. When an application runs long-term, the next critical question is: **how do you stop the application without dropping in-flight messages or closing resources that are still in use?**

After this lesson, you will be able to:

- Identify ownership relationships among `ConnectionFactory`, `Connection`, `Channel`, consumers, callbacks, and worker pools.
- Distinguish normal shutdown, network loss, protocol errors, business processing errors, and process termination signals.
- Explain why you must **stop accepting new work → finish in-flight work → settle acks/nacks and publisher confirms → close channels → close connection**.
- Use `basicCancel(consumerTag)`, `addShutdownListener(...)`, `try-with-resources`, and JVM shutdown hooks for their intended purposes.
- Implement a Java consumer with **time-bounded graceful shutdown**, while understanding limitations with long-running handlers, asynchronous callbacks, or disconnects.
- Organize cleanup in Spring AMQP, where connection/channel lifecycles are usually managed by the container.
- Test SIGTERM, timeouts, disconnects, unacknowledged messages, unconfirmed publishes, and duplicate-processing prevention.

**Scenario:** Service `order-worker` consumes payment events from `orders.work`. During a new deployment, the orchestrator (Docker/Kubernetes/systemd) asks the old process to stop. If the application closes the connection before finishing work, unacknowledged messages may be redelivered; if it acks before DB commit, business work can be lost. We must coordinate both **resource lifecycle** and **single-message lifecycle**.

> **API scope:** The main examples use `com.rabbitmq:amqp-client` and the **AMQP 0-9-1** protocol. The RabbitMQ **Stream Java Client** uses `Environment`/`Producer`/`Consumer` with separate offset tracking and does not use `Channel.basicAck`. Those are two different connection models.

## 2. Relationships Among Resources

```text
JVM: order-worker
│
├── ConnectionFactory  (configuration; can create multiple connections)
│
└── Connection         (long-lived AMQP/TCP connection)
    │
    ├── Consume channel
    │   └── Consumer + DeliverCallback
    │       └── Business processing / DB
    │
    ├── Publish channel
    │   └── Outstanding publisher confirms
    │
    └── Dispatcher / internal Java Client threads
       
    Application worker pool ──> running tasks
```

| Resource | How Is It Created? | Expected Lifecycle | On Shutdown |
| --- | --- | --- | --- |
| `ConnectionFactory` | `new ConnectionFactory()` | Configured before opening connections | Has no `close()` like a connection |
| `Connection` | `factory.newConnection(...)` | Long-lived; shared across multiple channels when appropriate | `connection.close()` after channels have no remaining work |
| `Channel` | `connection.createChannel()` | Long-lived; typically per producer or consumer | `channel.close()` once related work is complete |
| Consumer subscription | `channel.basicConsume(...)` | Receives messages throughout service lifetime | `channel.basicCancel(consumerTag)` to unsubscribe |
| In-flight delivery | Delivered by broker, unacknowledged | Until processing finishes and ack/nack/reject is sent | Does not disappear automatically when `basicCancel` is called |
| In-flight publish | Published, no confirm yet | Until confirmed or persisted for safe retry | Wait for confirms with timeout before closing publish channel |
| Worker pool | `Executors.newFixedThreadPool(...)` | Bounded background execution | Stop accepting new tasks, await completion, then close/force-stop on timeout |

RabbitMQ connections and channels are designed to be **reused**, because opening a new TCP connection or channel per message is costly and complicates error handling. Closing a `Connection` also closes its dependent channels, yet proactively settling work and closing channels first makes cleanup easier to observe and control.

### 2.1. Closing Order Has Dependencies

```mermaid
flowchart TD
    A["Receive stop request: SIGTERM / stop"] --> B["Mark stopping, stop new requests and new publishes"]
    B --> C["basicCancel: stop consumer from receiving new deliveries"]
    C --> D["Wait for in-flight callbacks / workers"]
    D --> E{"Graceful deadline expired?"}
    E -- "No" --> F["DB commit succeeded -> basicAck; error -> nack/reject per policy"]
    F --> G["Wait for outstanding publisher confirms"]
    E -- "Yes" --> H["Log unfinished work; close channel so broker handles unacked"]
    G --> I["Close channels"]
    H --> I
    I --> J["Close connection"]
    J --> K["Release DB/worker pools and exit process"]
```

This is the **target flow**, not a guarantee that every command completes. Network outages can occur at any step. Therefore, the system must tolerate **redelivery and idempotency**.

## 3. Why Not Close the Connection Immediately on SIGTERM?

With manual ack (`autoAck=false`), the broker keeps unacknowledged deliveries in the **unacknowledged** state. If the channel or connection closes before acking finishes, RabbitMQ can requeue unacknowledged deliveries for other consumers or subsequent runs.

Example:

```text
10:00:00.000  Consumer receives event e-91 (deliveryTag=37)
10:00:00.050  DB starts writing payment state
10:00:00.060  SIGTERM arrives
10:00:00.070  Code calls connection.close() immediately
10:00:00.500  DB commit finishes, but channel is already closed
10:00:00.600  Event e-91 may be redelivered
```

Redelivery **is not necessarily a bug**: the broker is protecting unacknowledged messages. However, if DB processing is not idempotent, the event may be applied twice. Reversing the order and acking **before** DB commit introduces another risk: the message may be considered finished even if the DB never saved it.

Two independent requirements must both be met:

1. **Ordered shutdown** to minimize unfinished work during rollouts.
2. **Idempotency** so outcomes stay correct if a failure occurs between DB commit and RabbitMQ receiving the ack.

### 3.1. `basicCancel` Only Unsubscribes; It Does Not Clear In-Progress Messages

```java
String consumerTag = channel.basicConsume(
    "orders.work",
    false, // manual ack
    deliverCallback,
    cancelCallback
);

// When starting shutdown:
channel.basicCancel(consumerTag);
```

`basicCancel` instructs the broker to stop sending **new deliveries** to that consumer. Deliveries already in flight—already sent by the broker or queued in callbacks/dispatcher—**must still be processed**. Cancelling does not automatically ack, nack, drop, or requeue them. If you want the broker to reclaim unacknowledged items, the application must process them per policy or close the channel.

Because queued callbacks may exist, observing zero running tasks **right when calling cancel** does not prove all prior callbacks have already been dispatched. With `DefaultConsumer`, you can wait for `handleCancelOk` and then await in-flight work. Maintain a separate work counter if callbacks offload tasks to a thread pool.

### 3.2. Close Channels Before the Connection

After stopping new work and settling in-flight deliveries:

```java
channel.close();
connection.close();
```

This is the standard order in the RabbitMQ Java Client. Closing a connection causes the library to close associated channels, so manually closing every channel is not strictly required to free the socket. However, closing channels **after draining** makes cleanup errors clear and observable.

**Never** open a new connection/channel just to send an ack for an old delivery: `deliveryTag` belongs to **the channel that received the delivery** and cannot be acked on another channel.

## 4. Handling Exceptions by Error Type

Shutting down an application and recovering a connection are two separate paths. The reaction depends on the **error type**:

| Error / Situation | Signal | How to Handle |
| --- | --- | --- |
| Invalid payload | Permanent validation failure | `basicReject(tag, false)` or `basicNack(tag, false, false)` with DLX/DLQ configured |
| Transient DB/API failure | Timeout, downstream unavailable | Bounded retry with backoff; ack only after success |
| Channel protocol error | `PRECONDITION_FAILED`, `unknown delivery tag`, mismatched queue declaration | Fix configuration/code; channel closes, do not expect auto-recovery |
| Network/heartbeat loss | Connection shutdown signal, I/O exception | Automatic connection recovery if enabled; handle redelivery |
| Initial connection failure | `newConnection()` throws exception | Bounded startup retry at application layer; auto recovery does not run on initial connect |
| SIGTERM / deploy | Intentional stop request | Stop receiving, drain, close in order; do not restart consumers during shutdown |
| `basicAck` fails on disconnect | Uncertain whether broker received ack | Do not blindly re-ack/nack old tag; rely on redelivery + idempotency |
| Slow worker | In-flight count does not drop before deadline | Log/emit metric, close channel when shutdown budget expires; prepare for redelivery |

Separate **business exceptions** from **ack command exceptions**. An error-prone pattern:

```java
// DO NOT DO THIS: catching basicAck errors and then trying basicNack with the same tag.
try {
    saveToDatabase(message);
    channel.basicAck(deliveryTag, false);
} catch (Exception e) {
    channel.basicNack(deliveryTag, false, true);
}
```

If the DB already committed and `basicAck` encountered an I/O error, calling nack afterward is pointless or further confuses delivery state. Catch only business exceptions to decide ack/nack, then issue **one terminal decision** per delivery; failures while sending that decision must be logged and handled according to connection/channel state.

### 4.1. `ShutdownListener` and `ShutdownSignalException`

```java
connection.addShutdownListener(cause -> {
    System.err.printf(
        "Connection closed: appInitiated=%s hardError=%s reason=%s%n",
        cause.isInitiatedByApplication(),
        cause.isHardError(),
        cause.getReason()
    );
});

channel.addShutdownListener(cause -> {
    System.err.printf(
        "Channel closed: appInitiated=%s reason=%s%n",
        cause.isInitiatedByApplication(),
        cause.getReason()
    );
});
```

`ShutdownSignalException` provides:

- `isInitiatedByApplication()`: whether the application requested the shutdown.
- `isHardError()`: connection-level error (**hard**) vs. channel-level error (**soft**).
- `getReason()`: AMQP close frame reason if available, such as `AMQP.Channel.Close`; may be absent on network errors.
- `getCause()`: underlying exception if shutdown stemmed from a library/I/O failure.

**Listeners are for logging/updating status**, not for running heavy cleanup or unbounded blocking operations on callback threads. Once a channel closes due to a protocol exception, `isOpen()` returns false; calling `basicAck` again will not repair it.

### 4.2. `isOpen()` Does Not Eliminate Race Conditions

```java
if (channel.isOpen()) {
    channel.basicAck(tag, false); // channel may close right after the check
}
```

`isOpen()` is a point-in-time observation and **does not guarantee the channel stays open** for the next call. You must still handle exceptions and design the application to tolerate redelivered messages. This is especially critical when another thread is performing shutdown.

### 4.3. Automatic Recovery: When It Runs and When It Does Not

The RabbitMQ Java Client supports **automatic connection recovery** for network/heartbeat failures (enabled by default since Java client 4.0). It can reconnect, reopen channels, and restore configured consumers/topology.

However, it has limits:

- Application-initiated **`connection.close()`** does not trigger automatic recovery. That is the desired behavior for real shutdowns.
- **Channel-level errors** from protocol violations usually do not trigger automatic connection recovery. Fix the underlying bug and manage channels/consumers.
- **Failed initial connections** are not retried by automatic recovery; the application must retry startup if needed.
- The Java client handles delivery-tag translation after recovery and drops acks with stale tags; that **does not prove the message was acked**. Applications must still handle redelivery.
- When using topology recovery, avoid redeclaring/re-registering duplicate consumers alongside client-managed recovery.
- During graceful stop, **never rely on auto recovery** to reopen resources you intentionally closed.

## 5. Complete Java Example: Consumer with Graceful Shutdown

This example uses **Java 11+**, dependency `com.rabbitmq:amqp-client`, RabbitMQ running at `localhost:5672`, and **an existing durable queue `orders.work`**. DB processing is a stub for learners to replace with a real transaction.

The design is deliberately simple: **one channel, one consumer, and a synchronous callback**. That makes waiting for `handleCancelOk` and then waiting for the callback counter to hit 0 straightforward. For handlers offloading tasks to an executor, the counter must include tasks outside the callback.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DefaultConsumer;
import com.rabbitmq.client.Envelope;
import com.rabbitmq.client.ShutdownSignalException;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public final class GracefulOrderConsumer {

    private static final String QUEUE = "orders.work";

    private final Connection connection;
    private final Channel channel;
    private final CountDownLatch cancelObserved = new CountDownLatch(1);
    private final AtomicBoolean stopping = new AtomicBoolean(false);
    private final AtomicInteger inFlight = new AtomicInteger(0);
    private final Object drainMonitor = new Object();

    private String consumerTag;

    private GracefulOrderConsumer(Connection connection, Channel channel) {
        this.connection = connection;
        this.channel = channel;
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setAutomaticRecoveryEnabled(true);
        factory.setChannelRpcTimeout(5_000); // Bound RPC duration

        Connection connection = factory.newConnection("order-worker");
        Channel channel = null;

        try {
            channel = connection.createChannel();
            GracefulOrderConsumer app =
                    new GracefulOrderConsumer(connection, channel);
            app.start();

            Runtime.getRuntime().addShutdownHook(new Thread(
                    () -> app.stopGracefully(Duration.ofSeconds(20)),
                    "rabbitmq-graceful-stop"));

            // Long-running server: keep main thread alive; shutdown hook runs on JVM stop.
            new CountDownLatch(1).await();
        } catch (Exception startupError) {
            // If initialization fails, clean up already opened resources.
            closeQuietly(channel, "channel");
            closeQuietly(connection, "connection");
            throw startupError;
        }
    }

    private void start() throws IOException {
        channel.queueDeclarePassive(QUEUE); // Require queue to exist beforehand
        channel.basicQos(10);                 // Bounded prefetch

        channel.addShutdownListener(reason -> {
            if (!reason.isInitiatedByApplication()) {
                System.err.println("Consumer channel stopped: " + reason);
            }
        });

        DefaultConsumer handler = new DefaultConsumer(channel) {
            @Override
            public void handleDelivery(String tag, Envelope envelope,
                    AMQP.BasicProperties properties, byte[] body)
                    throws IOException {

                inFlight.incrementAndGet();
                long deliveryTag = envelope.getDeliveryTag();

                try {
                    // Catch only business errors; ack/nack errors propagate out.
                    try {
                        processAndCommit(body);
                    } catch (InvalidMessageException invalid) {
                        // Production: ensure DLX/DLQ is configured beforehand.
                        channel.basicReject(deliveryTag, false);
                        return;
                    } catch (RuntimeException transientFailure) {
                        // Demo: requeue; production requires backoff retries and limits.
                        channel.basicNack(deliveryTag, false, true);
                        return;
                    }

                    // DB commit succeeded -> ack ON THE EXACT receiving channel.
                    channel.basicAck(deliveryTag, false);
                    System.out.println("ACK tag=" + deliveryTag);

                } finally {
                    if (inFlight.decrementAndGet() == 0) {
                        synchronized (drainMonitor) {
                            drainMonitor.notifyAll();
                        }
                    }
                }
            }

            @Override
            public void handleCancelOk(String tag) {
                // Broker accepted request to stop consumer.
                cancelObserved.countDown();
            }

            @Override
            public void handleCancel(String tag) throws IOException {
                System.err.println("Consumer cancelled by broker: " + tag);
                cancelObserved.countDown();
            }

            @Override
            public void handleShutdownSignal(
                    String tag, ShutdownSignalException cause) {
                System.err.println("Consumer shutdown: " + cause);
                cancelObserved.countDown();
            }
        };

        consumerTag = channel.basicConsume(QUEUE, false, handler);
        System.out.println("Consumer started: " + consumerTag);
    }

    private static void processAndCommit(byte[] body) {
        String event = new String(body, StandardCharsets.UTF_8);
        if (event.isBlank()) {
            throw new InvalidMessageException("Empty event");
        }

        // DEMO: replace with an idempotent DB transaction by eventId.
        // This method must return only after commit succeeds.
        System.out.println("Processed: " + event);
    }

    private void stopGracefully(Duration budget) {
        if (!stopping.compareAndSet(false, true)) {
            return; // Execute shutdown only once
        }

        long deadline = System.nanoTime() + budget.toNanos();
        boolean cancelled = false;

        try {
            // 1. Block new deliveries while allowing in-flight callbacks to finish.
            if (consumerTag != null && channel.isOpen()) {
                channel.basicCancel(consumerTag);

                // With a single synchronous consumer on one channel, cancel callback
                // prevents observing inFlight=0 before an already-dispatched callback runs.
                cancelled = cancelObserved.await(
                        remainingNanos(deadline), TimeUnit.NANOSECONDS);

                if (!cancelled) {
                    System.err.println("Timed out waiting for cancel-ok");
                }
            }

            // 2. Wait for running callbacks within remaining budget.
            synchronized (drainMonitor) {
                while (inFlight.get() > 0) {
                    long left = remainingNanos(deadline);
                    if (left == 0) {
                        break;
                    }
                    TimeUnit.NANOSECONDS.timedWait(drainMonitor, left);
                }
            }

            if (!cancelled) {
                System.err.println(
                        "Cancel not confirmed; cannot guarantee drain");
            } else if (inFlight.get() > 0) {
                System.err.println(
                        "Drain timed out; unfinished messages may redeliver");
            } else {
                System.out.println("Consumer drained");
            }

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            System.err.println("Graceful stop interrupted");
        } catch (IOException | RuntimeException failure) {
            System.err.println("Unable to cancel consumer: " + failure);
        } finally {
            // 3. Even if cancel/drain fails, release resources.
            // Channel.close lets the broker handle unacknowledged deliveries.
            closeQuietly(channel, "channel");
            closeQuietly(connection, "connection");
        }
    }

    private static long remainingNanos(long deadline) {
        return Math.max(0L, deadline - System.nanoTime());
    }

    private static void closeQuietly(AutoCloseable resource, String name) {
        if (resource == null) {
            return;
        }
        try {
            resource.close();
        } catch (Exception closeError) {
            System.err.println(
                    "Failed to close " + name + ": " + closeError);
        }
    }

    private static final class InvalidMessageException
            extends RuntimeException {
        InvalidMessageException(String message) { super(message); }
    }
}
```

### 5.1. Why Does the Example Not Close the Connection Inside the Callback?

`handleDelivery(...)` runs when the client dispatches a message. If the callback calls `connection.close()`, it can terminate every channel sharing that connection (including publishers and other consumers), preventing remaining callbacks from finishing. Connection lifecycle should be decided by the **application lifecycle manager**.

In the example, a shutdown hook on a separate thread requests stopping the consumer, waits for active work, and then closes resources. `handleDelivery` handles only the current message.

### 5.2. Why Wait for `handleCancelOk`?

Suppose right when `basicCancel` is sent, `inFlight` is 0 yet the client already received a delivery whose callback has not yet started. Checking `inFlight==0` immediately could close the channel too early. With **a single synchronous consumer on one channel** where callbacks are dispatched in order by the Java Client, the cancel confirmation callback is a useful synchronization point to wait for earlier deliveries to pass through the dispatcher.

The assumptions in this example are:

- Only one consumer uses this channel.
- `handleDelivery` completes work directly in the callback without offloading to another thread and returning early.
- `cancelObserved` must complete or time out before concluding drain.
- During network failures, the cancel callback may never arrive; after timeout, close the channel and rely on redelivery.

If processing asynchronously or sharing a channel across multiple consumers, design quiescence/counting covering **all** dispatched work and callback ordering rather than copying this example's counter verbatim.

### 5.3. Why Is a Time Limit Needed?

A task may hang on a DB or external API. Kubernetes typically sends SIGTERM, waits a **grace period**, and then sends SIGKILL. Waiting indefinitely can cause the process to be killed before cleanup runs.

Operational pattern:

- Set `drainTimeout` smaller than the **actual shutdown budget**, reserving the final slice for closing channels/connections and flushing logs.
- Set explicit timeouts on DB, HTTP clients, RPC, and publisher confirms, because an external drain timeout **does not automatically cancel** an infinitely blocking call.
- When exceeding the budget, log incomplete work and close the channel so the broker can redeliver unacked messages; tolerate duplicates with idempotent processing.
- Avoid calling `System.exit()` directly inside a shutdown hook or killing processing threads mid-transaction unless unfinished data effects have been accounted for.

> **Limitations of the example:** `closeQuietly()` does not make close commands with unbounded waits time-bounded; in production, configure appropriate timeouts and control the duration of every step. The sample uses a synchronous callback to illustrate principles, not a complete lifecycle management framework.

## 6. For Producers: Wait for Publisher Confirms Before Closing Channels

A producer may have called `basicPublish` while the message is still in transit to the broker or awaiting publisher confirm. Closing the channel/connection immediately leaves the send outcome **ambiguous** and can lose publishes that never reached the broker.

For a **short-lived publish job**, `try-with-resources` cleans up in reverse declaration order (channel first, then connection):

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public class PublishAndClose {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection conn = factory.newConnection("batch-publisher");
             Channel pub = conn.createChannel()) {

            pub.confirmSelect(); // enable publisher confirms

            byte[] body = "OrderPaid:O-101"
                    .getBytes(StandardCharsets.UTF_8);

            pub.basicPublish("", "orders.work", null, body);

            // Time-bounded, and exits cleanly only when publishes are confirmed.
            pub.waitForConfirmsOrDie(5_000);

        } // pub.close() first, conn.close() second
    }
}
```

**Notes:**

- `waitForConfirmsOrDie(5_000)` confirms only broker receipt under publisher confirm semantics; it does **not** mean a consumer finished business processing.
- On timeout, network loss, or confirm failure, publish state may be **uncertain**; never assume the message was definitely not written. Use safe/idempotent retries and an outbox when business requirements demand it.
- When running both consumer and producer in one process, stop **sources generating new publishes**, wait for in-flight publishes to confirm, and then close the publisher channel.
- Do not share a single `Channel` across multiple publisher threads carelessly; avoid frame/confirm interleaving errors by using per-thread channels or proper synchronization.
- For long-running applications, wrap the **entire component lifespan** with `try-with-resources` (or lifecycle hooks), not each individual message.

### 6.1. Stopping an Application with Both Producer and Consumer

Suppose a consumer reads `payments.in` and publishes results to `orders.out`. Shutdown must respect dependencies:

1. Stop accepting new HTTP requests or tasks that trigger further publishes.
2. Stop the consumer from receiving new deliveries while letting in-flight deliveries finish.
3. For in-flight messages, publish outputs, await publisher confirms if required by the business flow, and then ack the input once safety conditions are met.
4. Wait for all remaining in-flight publishes or persist them to a durable outbox.
5. Close consumer channels and publisher channels, then close the connection.
6. Close non-RabbitMQ resources once no tasks use them anymore.

Waiting for publisher confirms does not automatically create an atomic distributed transaction spanning input ack, output publish, and DB commit. **Outbox/inbox or idempotency** is still required to recover cleanly after crashes.

## 7. Worker Pools and Asynchronous Callbacks: What Must Be Drained?

With synchronous callbacks, the Java Client dispatches a message to `handleDelivery` and the callback completes all work before returning. With an `ExecutorService`, callbacks often only **submit** work and return immediately:

```java
// WRONG with manual ack: acking before background task commits.
DeliverCallback callback = (tag, delivery) -> {
    executor.submit(() -> saveToDatabase(delivery.getBody()));
    channel.basicAck(delivery.getEnvelope().getDeliveryTag(), false);
};
```

Here, an `inFlight` counter tracking only callback execution **is not enough**. You must count **submitted-but-unfinished tasks**, never ack before a task succeeds, and never close the channel while tasks still need to ack.

### 7.1. Draining Principles with an Executor

```text
Stop receiving new deliveries
     |
Await cancel-ok and already-queued callbacks
     |
Stop submitting new tasks (after old callbacks finish handing off)
     |
executor.shutdown()   // accept no new tasks, let running tasks proceed
     |
awaitTermination(timeout)
     |     \
     |      \-- timeout --> log unfinished tasks, close channel
     |
Reconcile list of succeeded/failed tasks
     |
Send corresponding terminal ack/nack on the EXACT receiving channel
     |
Close channel -> connection
```

A practical mechanism maintains a **per-channel ack result queue** so completed workers notify a coordinator thread that issues `basicAck(tag, false)`, `basicNack`, or `basicReject`. Never batch-ack with `multiple=true` if workers can finish out of order; that could acknowledge messages not yet processed.

`ExecutorService.shutdown()` is not equivalent to closing a channel. `shutdownNow()` may not interrupt blocking DB calls and does not settle delivery tags. On timeout, closing the channel lets RabbitMQ reclaim unacknowledged deliveries. Prevent duplicates via business keys such as `eventId`.

### 7.2. Notes on Threads and Channels

- Java Client consumer callbacks typically run on a **dispatcher thread** different from the channel-creating thread. Calling `basicAck` on the consumer's channel inside the callback is appropriate.
- Never open a **new channel just to ack** from a worker: delivery tags are valid only on the receiving channel.
- If a worker on another thread must ack, retain the exact channel, use `multiple=false`, and synchronize/coordinate concurrency and channel close points; avoid sharing a channel for unsynchronized publishes.
- Never run blocking RPC operations inside lifecycle listeners if doing so could stall the dispatcher or deadlock.

## 8. Spring AMQP: Let the Container Manage the Lifecycle

In Spring AMQP, `SimpleRabbitListenerContainerFactory`, `SimpleMessageListenerContainer`, or `DirectMessageListenerContainer` typically handles consumer registration, connection/channel management, and consumer cancellation on shutdown. In Spring Boot, bean, listener container, and application context lifecycles are coordinated by the framework.

Example:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PaymentListener {

    @RabbitListener(queues = "payments.in", containerFactory = "manualFactory")
    public void onMessage(
            org.springframework.amqp.core.Message message,
            com.rabbitmq.client.Channel channel) throws java.io.IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            updateDatabaseIdempotently(message.getBody());
        } catch (RuntimeException businessFailure) {
            channel.basicNack(tag, false, true); // production: bounded retry
            return;
        }

        channel.basicAck(tag, false);
    }

    private void updateDatabaseIdempotently(byte[] body) {
        // Write to DB with deduplication; return only after transaction commits.
    }
}
```

`manualFactory` in the example refers to a **factory configured by the application with `AcknowledgeMode.MANUAL`**. Pass only the framework-provided `Channel` into ack calls inside the listener; never call `connection.close()` or `channel.close()` inside a listener to "clean up".

When shutting down Spring Boot, consider:

- Configuring application graceful shutdown and listener container wait timeouts.
- Bounding DB/API execution time so running listeners have a chance to finish.
- Monitoring unacknowledged messages and callback errors.
- Letting the container **stop/destroy** per its configured lifecycle instead of manually calling `basicCancel`/`close` and having the container duplicate cleanup.
- If the service also publishes, coordinate publisher/connection factory shutdown timing with consumer draining.

**Note:** Specific properties, callbacks, and listener container coordination details depend on the Spring AMQP/Spring Boot version. Consult documentation for your exact version before changing production settings.

## 9. Shutdown Hooks, Container Runtimes, and Deployment Budgets

### 9.1. What Should a JVM Shutdown Hook Do?

```java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    // 1. Stop accepting requests that create new work.
    // 2. Stop consumers and wait for running tasks with a time limit.
    // 3. Complete pending acks/nacks and publisher confirms.
    // 4. Close channels, connection, then related resources.
}, "app-shutdown-hook"));
```

Hooks run on normal JVM shutdown, such as when the process receives SIGTERM (under typical JVM settings). Do **not** rely on hooks if the process receives `SIGKILL`, the JVM crashes fatally, or power is lost. Avoid unbounded waits inside hooks; orchestrators can forcibly terminate the process.

Do not register multiple independent hooks closing the same connection without coordination: the JVM makes no guarantee on shutdown hook execution order. Delegate RabbitMQ shutdown to **a single coordinator** with an idempotent guard such as `AtomicBoolean stopping`.

### 9.2. Kubernetes/Docker Need Real Drain Time

Suppose the configuration is:

```yaml
# Deployment example; tune to actual processing durations.
spec:
  terminationGracePeriodSeconds: 40
```

An illustrative budget:

| Step | Budget |
| --- | ---: |
| Stop accepting new requests / update readiness | 3 seconds |
| Cancel consumer and drain in-flight | 25 seconds |
| Await remaining publisher confirms | 5 seconds |
| Close channel, connection, flush logs | 5 seconds |
| Safety buffer | 2 seconds |

These numbers are **examples**, not RabbitMQ/Kubernetes defaults. In reality, measure p99 message latency, downstream timeouts, and the window between SIGTERM and SIGKILL.

An often-overlooked point: readiness/liveness probes, HTTP servers, and RabbitMQ consumers can have separate lifecycles. Flipping readiness to "not ready" reduces incoming HTTP work, yet **does not** automatically cancel AMQP subscriptions; you still need `basicCancel`/container stop.

## 10. Testing Shutdown and Failure Scenarios

| Scenario | How to Simulate | Expected Observation |
| --- | --- | --- |
| Stop while idle | No messages processing, send SIGTERM | Consumer cancelled, channel and connection closed, process exits |
| Stop while one message is processing | DB takes a few seconds, then SIGTERM | Callback completes, valid ack sent, then close |
| Drain timeout exceeded | DB hangs beyond budget | Timeout logged, channel closed; unacked message may redeliver |
| Network drops between DB commit and ack | Cut connection after commit | Message may redeliver; `eventId` prevents duplicate update |
| Channel protocol error | Ack wrong channel or double ack in isolated test | Channel shuts down with reason; automatic recovery does not fix the bug |
| Startup connection failure | Broker port closed when app starts | `newConnection()` fails; app retries startup per policy |
| Unconfirmed producer | Publish then cut network before confirm | Publish outcome uncertain; outbox/retry safely handles it |
| Multiple async workers | One slow task, one fast task | Do not ack slow task before completion; drain tracks all tasks |
| Cancel with unacked still open | `basicCancel`, inspect RabbitMQ UI | Unacked still exists; cancel does not automatically requeue |
| Forced termination | SIGKILL while DB is processing | Hook does not run; broker reclaims unacked after detecting disconnect |

### 10.1. Metrics to Monitor

- **`messages_unacknowledged`** per queue: unfinished deliveries.
- **Ready** and consumer counts: whether consumers remain subscribed and whether backlog accumulates.
- **Drain duration** and tasks still in-flight at timeout.
- **Outstanding publisher confirms** and failed/unknown publish counts.
- **Connection/channel closures** categorized as application-initiated vs. abnormal.
- **Retries/redeliveries, DLQ size, DB latency**, duplicate event counts, and shutdown deadline breaches.

Log correlation ID/`eventId` alongside connection name, consumer tag, and delivery tag; **never store delivery tags as durable business IDs**, because tags are scoped to a channel and delivery attempt.

### 10.2. Sample Safe Shutdown Logs

```text
2026-11-28T13:50:00+07:00 INFO  shutdown requested reason=SIGTERM
2026-11-28T13:50:00+07:00 INFO  consumer cancelling tag=orders-consumer-1
2026-11-28T13:50:01+07:00 INFO  cancel-ok received inFlight=2
2026-11-28T13:50:03+07:00 INFO  committed eventId=e-91
2026-11-28T13:50:03+07:00 INFO  ack sent eventId=e-91 deliveryTag=37
2026-11-28T13:50:04+07:00 INFO  drain completed inFlight=0
2026-11-28T13:50:04+07:00 INFO  channel closed
2026-11-28T13:50:04+07:00 INFO  connection closed
```

`ack sent` records **sending the ack command** on the client side; AMQP 0-9-1 provides no separate success callback per consumer ack. If the network drops immediately after this log line, the broker may not have received the ack. Idempotency is still required.

## 11. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Closing `connection` directly inside `handleDelivery` | Affects other channels; unacked may redeliver | Perform cleanup in a lifecycle coordinator |
| Calling `basicCancel` and assuming the queue is clear | In-flight messages still exist | Wait for cancel-ok, drain, and settle acks/nacks |
| Acking before DB commit | Can lose processing if DB fails | Ack after commit; use idempotent DB writes |
| Counting only callbacks when using an executor | Background tasks continue even when counter hits 0 | Track all queued/running tasks until completion |
| Relying solely on `channel.isOpen()` | Channel can close right after check | Catch exceptions and handle redelivery |
| Uncontrolled channel sharing across publisher threads | Risk of concurrent protocol operation errors | Separate channel per publisher worker or synchronize |
| Closing channel before awaiting publisher confirms | Lose visibility into publish outcomes | Wait for confirms while channel stays open |
| Calling `basicAck(tag, true)` from multiple workers | Accidentally acks unfinished deliveries | Use `multiple=false` or track contiguous completed ranges |
| Retrying infinitely with `basicNack(..., true)` | Requeue loop wastes CPU/network | Delayed/bounded retries and DLQ |
| Expecting automatic recovery to fix all error types | Startup/channel errors do not auto-recover | Classify errors and build dedicated handling |
| Calling `System.exit` before cleanup hooks finish | Shutdown steps may be cut short | Single coordinator, explicit shutdown budget |
| Parallel hooks closing the same connection | Races and hard-to-diagnose error logs | Centralize shutdown with an idempotent guard |

## 12. Self-Check Questions

1. **A consumer received 10 deliveries and then called `basicCancel`. Do the 10 deliveries automatically return to the queue?** No. They remain in-flight and require ack/nack/reject; closing the channel lets the broker reclaim unacked ones.
2. **Why wait for publisher confirms before closing a publish channel?** Because `basicPublish` does not mean the broker confirmed receipt; closing early leaves publish status indeterminate.
3. **In `try (Connection conn=...; Channel ch=...)`, which closes first?** `ch` first, then `conn`, in reverse declaration order.
4. **What does `ShutdownSignalException.isHardError()` distinguish?** Connection-level errors vs. channel-level errors.
5. **Does `isOpen() == true` guarantee the next `basicAck` succeeds?** No; the channel can close between the two operations.
6. **If the initial connection fails, does automatic recovery run?** No; the application handles startup retries itself.
7. **On `SIGKILL`, is the shutdown hook guaranteed to run?** No.
8. **A callback submits a task and returns; can you use active callback count == 0 as the close condition?** No; you must also account for queued/running background tasks.
9. **DB committed yet ack was lost over the network; what happens next?** The message may redeliver; check `eventId`, skip duplicate mutation, and ack the new delivery.
10. **Should a Spring AMQP listener manually close the passed-in `Channel`?** No; let the listener container manage resource lifecycles and only acknowledge messages on the right channel per ack mode.

## 13. Key Takeaways for Production

- **Stop creating new work, cancel subscriptions, drain in-flight items, resolve ack/nack and publisher confirms, and only then close channels and connections.**
- `basicCancel` **does not** automatically ack, nack, or requeue in-flight deliveries.
- Bound drain steps and DB/API calls with timeouts; when budgets expire, prepare for **redelivery**.
- Clearly separate **business errors, channel/protocol errors, network/connection errors, and intentional stop requests**.
- Use shutdown listeners to identify causes, automatic recovery for eligible network failures, and **idempotency** to tolerate uncertain ack states.
- With Spring AMQP, let the container manage connection/channel lifecycles; coordinate shutdown budgets across listeners and publishers.
- When deploying on containers/orchestrators, test both **graceful SIGTERM** and **forced termination**.

## References

- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): connection/channel lifespan, `basicCancel`, shutdown protocol, recovery, and exception handlers.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): cancelling consumers, in-flight deliveries, requeue, and acknowledgement timeouts.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual ack, redelivery, publisher confirms, and transaction boundaries.
- [RabbitMQ — Consumer Cancel Notification](https://www.rabbitmq.com/docs/consumer-cancel): broker-initiated cancellation, callbacks, and cancel races.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channel lifecycle, protocol exceptions, and resources.
