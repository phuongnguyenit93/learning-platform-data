# Broker-Initiated Consumer Cancellation and Re-Subscribing

In RabbitMQ, a consumer is normally registered with `basic.consume` and continues receiving deliveries until the application cancels it, the channel/connection closes, or the broker terminates the registration. A common operational trap is when the **TCP connection remains open yet the consumer is no longer registered**: the queue was deleted, part of the broker became unavailable, or RabbitMQ sent a cancellation signal. If an application monitors only `connection.isOpen()`, it can assume it is still consuming while messages pile up elsewhere or have no queue left to land in.

This lesson belongs to the **Message Consuming** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Its goal is understanding **broker-initiated consumer cancellation** in AMQP 0-9-1, detecting the signal in the RabbitMQ Java client and Spring AMQP, distinguishing cancellation from channel/connection failures, and re-subscribing safely. Related topics include exchanges, queues, bindings, routing, acknowledgements, retry/dead-lettering, quorum queues, load limits, and cluster operations.

> **Core rule:** when the broker cancels a consumer, **the old registration is over**. Never assume the consumer will self-heal just because the connection stays open; equally, never spin up new consumers continuously while ignoring why the broker cancelled. Recovery depends on **whether the queue still exists**, **permissions**, **cluster state**, and **who owns the topology**.

## 1. Three Layers to Distinguish: Connection, Channel, and Consumer

The RabbitMQ Java client uses a **connection** to maintain the AMQP/TCP link, **channels** to multiplex streams over that connection, and **consumers** as subscriptions receiving deliveries from queues over a channel.

```mermaid
flowchart LR
    APP[Java / Spring Application] --> TCP["AMQP connection<br/>TCP + heartbeat"]
    TCP --> CH1["Channel 1<br/>consumer A"]
    TCP --> CH2["Channel 2<br/>consumer B"]
    CH1 -->|basic.consume| Q1["Queue orders.jobs"]
    CH2 -->|basic.consume| Q2["Queue invoices.jobs"]
    Q1 -->|basic.deliver| CH1
    Q2 -->|basic.deliver| CH2
```

A **consumer tag** identifies a consumer registration within a channel. Consumer tags are **not** durable business identifiers or message IDs. Upon re-subscribing, the new tag can differ; if assigning tags manually, manage collisions and lifecycle carefully.

| Object / State | When an issue occurs | Typical outcome |
| --- | --- | --- |
| Consumer cancelled, channel stays open | Broker sends `basic.cancel` when client supports notifications; or app calls `basic.cancel` | That consumer tag stops receiving new deliveries |
| Channel closed by protocol error | Broker sends channel-level exception, e.g., `404 NOT_FOUND` when consuming a missing queue | All consumers on that channel terminate; old channel cannot be reused |
| Connection closed | Network loss, heartbeat timeout, broker/node stop, or auth/TLS failure | All channels and consumers on that connection stop; requires connection recovery |
| Consumer still registered yet no deliveries arrive | Queue empty, prefetch/in-flight saturated, another consumer taking work, downstream blocked | Do not automatically assume the consumer was cancelled |
| Queue disappeared | Manually deleted, topology change, or temporary queue lifecycle | Verify whether the app is authorized to recreate the queue/binding |

**Never use `connection.isOpen()` or `channel.isOpen()` as the sole signal that a consumer is active.** Combine consumer registration state, cancellation events, and the consumer count reported by RabbitMQ for the queue.

## 2. What Is Broker-Initiated Consumer Cancellation?

AMQP 0-9-1 defines **`basic.cancel`** to terminate a consumer registration. Normally, the **client sends `basic.cancel`** to stop receiving messages and the broker replies **`basic.cancel-ok`**. RabbitMQ also supports the **consumer cancellation notifications** extension: the broker can **proactively send `basic.cancel`** to a consumer without waiting for the client.

Client and broker negotiate support for this notification via the **`consumer_cancel_notify`** capability when establishing the connection. Modern RabbitMQ Java clients support it, passing the cancelled consumer tag to a callback. If a client lacks or disables this capability, do not expect accurate cancel events; rely on queue/connection checks and recovery mechanisms as well.

### Broker-Initiated Cancel Flow

```mermaid
sequenceDiagram
    participant C as Java consumer
    participant MQ as RabbitMQ
    participant Q as Queue
    C->>MQ: basic.consume(queue, autoAck=false)
    MQ-->>C: basic.consume-ok(consumerTag)
    MQ-->>C: basic.deliver(message A)
    C->>MQ: basic.ack(A) on successful processing
    Note over MQ,Q: Queue deleted or consumer cancelled by broker
    MQ-->>C: basic.cancel(consumerTag)
    Note over C: CancelCallback / handleCancel invoked
    Note over C: No new deliveries via this registration
    C->>C: Record cancellation, inspect cause
    C->>MQ: basic.consume again once queue is ready
    MQ-->>C: basic.consume-ok(newConsumerTag)
```

This diagram illustrates the case where the **channel/connection stays alive** after cancellation. If the channel or connection itself closes, the client may receive only a **shutdown notification**, not a separate `basic.cancel`. Never design a system that requires both events in a rigid order.

### Who Initiated It?

| Situation | Common signal / behavior | Broker-initiated cancel? |
| --- | --- | --- |
| App calls `channel.basicCancel(tag)` | Client sends `basic.cancel`, broker returns `basic.cancel-ok` | **No**; client-initiated |
| RabbitMQ deletes a queue that has active consumers | Broker can send `basic.cancel` to connected consumers | **Yes**, when notification is supported |
| Queue becomes unavailable and broker proactively cancels registration | May receive `basic.cancel`, depending on queue/version/failure | **Possible** |
| Channel closes due to `404`, `403`, `406` | Shutdown signal; channel unusable | **Do not treat merely as a cancel** |
| TCP/heartbeat lost | Connection shutdown, recovery if enabled | **Not guaranteed to fire cancel callback** |
| Consumer stopped by Spring lifecycle | Container unsubscribes/closes channel cleanly | Usually **client-initiated**, not a broker error |

RabbitMQ can emit consumer cancellation notifications when, for instance, a **queue is deleted** or certain **transitions/failovers invalidate a registration**. However, not every queue leader loss or quorum member change manifests identically as `basic.cancel`; test recovery and queue-type behavior in your exact release.

## 3. Distinguishing `CancelCallback`, `ShutdownListener`, and Handler Exceptions

With the RabbitMQ Java client, three event groups need distinct strategies:

1. **Cancel callback (`CancelCallback`, `Consumer.handleCancel`)**: consumer registration cancelled by the broker; connection may still be alive. Re-subscribing is a separate step.
2. **Shutdown signal (`ShutdownListener`, `Consumer.handleShutdownSignal`)**: channel/connection terminated; recover at transport/channel level and inspect reply code/cause.
3. **Errors inside delivery callback**: consumer may still be registered; if message is unacked, handle retry/nack and business errors per policy. Never spawn a new consumer every time a handler throws an exception.

### Example: Basic Cancel Callback

```java
import com.rabbitmq.client.CancelCallback;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;

Channel channel = connection.createChannel();
channel.basicQos(20);

DeliverCallback onDelivery = (consumerTag, delivery) -> {
    long deliveryTag = delivery.getEnvelope().getDeliveryTag();
    // Call idempotent handler and ACK after business work completes.
    processIdempotently(delivery.getBody());
    channel.basicAck(deliveryTag, false);
};

CancelCallback onCancel = consumerTag -> {
    // This callback reports the old registration was cancelled by the broker.
    // DO NOT block and DO NOT run an infinite basicConsume loop here.
    System.err.println("Broker cancelled consumer: " + consumerTag);
    recoveryCoordinator.requestResubscribe(consumerTag);
};

String tag = channel.basicConsume(
        "orders.jobs", false, onDelivery, onCancel);
System.out.println("Subscribed consumer: " + tag);
```

This is an **integration snippet**, not a standalone program: `connection`, `processIdempotently(...)`, and `recoveryCoordinator` are supplied by the application. Its goal is showing **where the signal arrives** and the **rule of offloading recovery out of the callback**.

Never run slow business work, long sleeps/backoffs, DB waits, or synchronous AMQP retry loops directly inside `CancelCallback`. Callbacks run on client dispatch mechanisms; blocking them stalls other events. A separate supervisor/executor should check the queue, wait with backoff, and re-subscribe.

### `handleCancel` and `handleCancelOk` Are Different

If subclassing `DefaultConsumer` in the RabbitMQ Java client, you can override `handleCancel(String consumerTag)` and `handleCancelOk(String consumerTag)` per library version:

- **`handleCancel`**: consumer cancelled **proactively by the broker**.
- **`handleCancelOk`**: acknowledgement of a **client-initiated `basic.cancel`**.

When the application intentionally stops, it must never react by immediately re-subscribing on cancellation: that creates a **stop → re-consume** loop that prevents deployments from draining.

## 4. What Happens to In-Flight Messages When the Broker Cancels?

Consumer cancellation **does not mean all deliveries are confirmed complete**. Received-but-unacked deliveries must be evaluated against channel state, queue state, and failure type.

| State at cancellation time | Safe reasoning |
| --- | --- |
| Delivery already ACKed and broker received ACK | Delivery handling confirmed per consumer acknowledgement semantics |
| Business work done yet ACK not sent/received | **Redelivery** possible if queue and channel remain; idempotency required |
| Delivery still unacked when queue is deleted | Queue may no longer exist to requeue; **no guarantee message is saved** |
| Delivery still running and channel stays open | Check whether valid ACK/NACK is still possible; do not assume all tags instantly invalidate |
| Channel/connection closed | Cannot ACK on old channel; unfinished deliveries can redeliver if queue survives and rules permit |
| New consumer subscribes to a recreated queue of the same name | That is a brand-new registration; **does not restore** messages deleted with the old queue |

`deliveryTag` is bound to the **channel where the delivery was received**; tags cannot be used to ACK on a new channel after reconnect. RabbitMQ can close a channel with a protocol error on invalid tags. On redelivery, use **business identifiers** such as `eventId` and `orderId` with transactions/idempotency at the target store—never assume `redelivered` alone guarantees uniqueness.

### Publisher Confirms Differ from Consumer ACK

- **Publisher confirm** confirms the broker handled the publish per confirm guarantees; it does not prove a consumer is still registered or finished.
- **Consumer ACK** confirms a delivery from a queue on its receiving channel.
- **Broker-initiated `basic.cancel`** ends a *delivery subscription*; it is not a publisher confirm NACK and does not move messages to a DLQ.

If an application receives `basic.cancel` yet keeps reporting consumer count as 1, health checks produce false positives. If the system uses durable/quorum queues to hold work while consumers are offline, queue backlogs can grow while the app has zero active consumers.

## 5. Before Re-Subscribing, Diagnose Queue and Topology Ownership

Not every cancellation calls for immediately repeating `basicConsume(queue)`:

| Cause | Observable symptom | Response |
| --- | --- | --- |
| Queue deleted by deploy/script/operator | Queue missing from vhost; Management/API shows deletion | Verify **who owns the queue**; re-declare only if authorized and using standard definition |
| `autoDelete` / `exclusive` queue expired with lifecycle | Last consumer/connection left, queue auto-deleted | For temporary subscriptions, create **new queue + bindings + consumer** per session lifecycle |
| Queue/leader temporarily unavailable | Cluster/queue status degraded, failover/partition | Backoff, wait for queue availability; do not spawn infinite consumers |
| Wrong vhost/queue name | Client connects to wrong vhost or renamed queue | Fix configuration; do not infinitely retry wrong name |
| Missing permissions | `ACCESS_REFUSED`/authz errors | Fix read/configure permissions; tight retries won't help |
| Queue not yet provisioned by owner | Consumer booted before bootstrap | Wait for readiness/topology; use ordered deployment if needed |
| Connection/channel closed | Shutdown/recovery events | Recover connection/channel first; never call `basicConsume` on closed channel |
| Multiple instances fighting over `exclusive` resource | `RESOURCE_LOCKED` | Enforce single connection owner; avoid competing on exclusive queues |

### Do Not Silently Alter Shared Topology

If `orders.jobs` is created by an infrastructure service or provisioning job, the consumer should **check existence** and alert the owner when the queue disappears. Calling `queueDeclare` yourself with wrong `durable`, `autoDelete`, `arguments`, or queue type can create a **contract-violating queue**; if the queue already exists with incompatible attributes, the broker usually returns **`406 PRECONDITION_FAILED`** and closes the channel.

Conversely, if a consumer truly owns a **per-session temporary queue** (such as a fanout subscription), proper recovery is **create new uniquely named queue → declare binding → basicConsume**. Messages published during the gap between sessions may have had no target queue and will not automatically replay.

### Passive Checks Can Close the Channel

```java
// Call only on a dedicated probe channel.
try (Channel probe = connection.createChannel()) {
    probe.queueDeclarePassive("orders.jobs");
    System.out.println("Queue existed at check time");
} catch (java.io.IOException exception) {
    // 404 NOT_FOUND can close the probe channel; other errors need separate handling.
    // Do not treat every IOException as a missing queue.
}
```

Because `queueDeclarePassive` can return **`404 NOT_FOUND` and close the probe channel**, always use a **fresh channel** for subsequent operations. When a broker just deleted a queue, a passive check is a point-in-time snapshot: the queue can change immediately afterward (*time-of-check/time-of-use*). Supervisors must tolerate races and classify reply codes rather than treating a passive check as an absolute guarantee.

## 6. Re-Subscription Algorithm: Controlled, Without Duplicate Consumers

When the broker sends `basic.cancel`, the application should run **re-subscription** as a stateful coordinated process rather than looping `basicConsume()` inside the callback.

```mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> SUBSCRIBED: basic.consume-ok
    STARTING --> WAITING: Queue not ready / transient error
    SUBSCRIBED --> CANCELLED: Broker basic.cancel
    SUBSCRIBED --> TRANSPORT_DOWN: Channel or connection closed
    CANCELLED --> WAITING: Check topology and backoff
    WAITING --> STARTING: Retry due, connection available
    WAITING --> PAUSED: Permission / incompatible definition error
    PAUSED --> WAITING: Operator/config fixed and retry allowed
    TRANSPORT_DOWN --> WAITING: Connection recovery finished
    SUBSCRIBED --> STOPPING: App intentionally stopping
    WAITING --> STOPPING: App intentionally stopping
    PAUSED --> STOPPING: App intentionally stopping
    STOPPING --> STOPPED: Drain / cancel / close
```

### Critical Guardrails

1. **A single supervisor owns one desired registration** (or a well-defined number of registrations): prevent cancel callbacks, health checks, and connection recovery from concurrently creating duplicate consumers without a lock/generation guard.
2. **Never re-subscribe while `STOPPING`:** intentional deployment stops must never spawn new consumers.
3. **Every failed attempt uses backoff + jitter:** e.g., growing from 1 second to 30 seconds, aligned with SLOs and alerting when recovery drags on. Set deadlines or clear alerts on permanent failures.
4. **Classify errors:** an unprovisioned queue may recover; `403 ACCESS_REFUSED` or `406 PRECONDITION_FAILED` usually requires fixing config/permissions; transport failures must recover the connection first.
5. **Recreate topology only if you own it:** for shared queues, consumers must never silently create queues with altered policies. For owned temporary queues, recreate **exchange/queue/binding** when authorized.
6. **Track consumer tags and channels by generation:** late callbacks from an old registration must never cancel or overwrite a newer registration.
7. **Handle in-flight deliveries:** do not blindly close the old channel if unacked work needs graceful draining. When forced to close, tolerate redelivery via idempotency.
8. **Monitor backlog and consumption health:** `SUBSCRIBED` only means the consumer registered; verify it can actually receive and ACK when data exists.

### Recovery Timeline

```mermaid
sequenceDiagram
    participant MQ as RabbitMQ
    participant CB as CancelCallback
    participant R as Recovery supervisor
    participant OPS as Topology owner / SRE
    MQ-->>CB: basic.cancel(tag=consumer-A)
    CB->>R: enqueue Cancelled(generation=A)
    Note over CB: Callback returns quickly
    R->>R: Check not STOPPING, no duplicate retry
    R->>MQ: basic.consume(queue)
    MQ-->>R: 404 NOT_FOUND, new channel closes
    R->>OPS: Alert: queue missing, owner must verify
    R->>R: Backoff + jitter
    Note over MQ: Queue re-provisioned with standard config
    R->>MQ: basic.consume(queue) on fresh channel
    MQ-->>R: basic.consume-ok(tag=consumer-B)
    R->>R: Mark SUBSCRIBED, measure recovery duration
```

This sequence shows **cancellation events do not explain their own root cause**. The cancel callback provides the consumer tag, yet finding the root cause requires checking broker logs, queue state, infrastructure deployments, and cluster events. Never blame every `basic.cancel` on a network blip.

## 7. Java Client Example: Backoff Re-Subscription Supervisor

The following example uses the **RabbitMQ Java client** and Java 17+ for a **queue provisioned by a topology owner**. It illustrates broker cancellation while the **connection remains open**; network recovery is addressed separately in the next section.

Key design points: `CancelCallback` only **signals** a `ScheduledExecutorService` managing registration; `generation` prevents stale callbacks from affecting newer consumers; every `basicConsume` uses a **fresh channel**, never reusing a channel closed by a `404`.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.CancelCallback;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.Delivery;
import com.rabbitmq.client.ShutdownSignalException;
import java.io.IOException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class CancelAwareConsumer implements AutoCloseable {
    @FunctionalInterface
    public interface Handler {
        void process(byte[] message) throws Exception;
    }

    private final Connection connection;
    private final String queueName;
    private final Handler handler;
    private final ScheduledExecutorService control =
            Executors.newSingleThreadScheduledExecutor();
    private final AtomicBoolean stopping = new AtomicBoolean();

    // Access these fields only from the "control" thread.
    private Channel channel;
    private String consumerTag;
    private long generation;
    private int failures;
    private boolean retryScheduled;

    public CancelAwareConsumer(
            Connection connection, String queueName, Handler handler) {
        this.connection = connection;
        this.queueName = queueName;
        this.handler = handler;
    }

    public void start() {
        control.execute(this::subscribe);
    }

    private void subscribe() {
        if (stopping.get()) return;
        long thisGeneration = ++generation;
        Channel candidate = null;
        try {
            if (!connection.isOpen()) {
                scheduleRetry();
                return;
            }

            candidate = connection.createChannel();
            candidate.basicQos(20);
            Channel deliveriesChannel = candidate;

            DeliverCallback onDelivery = (tag, delivery) ->
                    processDelivery(deliveriesChannel, delivery);

            CancelCallback onCancel = tag -> {
                // Never sleep, declare queues, or call basicConsume inside callback.
                try {
                    control.execute(() -> {
                        if (stopping.get() || thisGeneration != generation) {
                            return; // late event from an older generation
                        }
                        System.err.println("Consumer cancelled: " + tag);
                        closeQuietly(channel);
                        channel = null;
                        consumerTag = null;
                        scheduleRetry();
                    });
                } catch (RejectedExecutionException ignored) {
                    // Supervisor is stopping: do not create new subscriptions.
                }
            };

            String newTag = candidate.basicConsume(
                    queueName, false, onDelivery, onCancel);
            channel = candidate;
            consumerTag = newTag;
            failures = 0;
            System.out.println("Subscribed " + queueName + " tag=" + newTag);
        } catch (IOException | ShutdownSignalException failure) {
            closeQuietly(candidate);
            channel = null;
            consumerTag = null;
            System.err.println("Subscription failed: " + failure);
            if (isPermanentConfigurationError(failure)) {
                System.err.println("PAUSED: fix auth/topology, alert operator");
                return; // DO NOT retry indefinitely on permanent errors
            }
            scheduleRetry();
        }
    }

    private void processDelivery(Channel source, Delivery delivery)
            throws IOException {
        long deliveryTag = delivery.getEnvelope().getDeliveryTag();
        try {
            handler.process(delivery.getBody()); // business logic must be idempotent
        } catch (Exception problem) {
            System.err.println("Handler failed: " + problem);
            // Use requeue=false only if queue has a DLX/error-handling policy.
            if (source.isOpen()) source.basicNack(deliveryTag, false, false);
            return;
        }
        // ACK outside business catch: if ACK fails, outcome may be
        // uncertain; never blindly NACK the same tag afterward.
        source.basicAck(deliveryTag, false);
    }

    private void scheduleRetry() {
        if (stopping.get() || retryScheduled) return;
        retryScheduled = true;
        failures = Math.min(failures + 1, 8);
        long backoffMs = Math.min(30_000L, 1_000L << (failures - 1));
        long jitterMs = ThreadLocalRandom.current().nextLong(500);
        control.schedule(() -> {
            retryScheduled = false;
            subscribe();
        }, backoffMs + jitterMs, TimeUnit.MILLISECONDS);
    }

    private static boolean isPermanentConfigurationError(Throwable error) {
        for (Throwable e = error; e != null; e = e.getCause()) {
            if (e instanceof ShutdownSignalException sig
                    && sig.getReason() instanceof AMQP.Channel.Close close) {
                // 403 = ACCESS_REFUSED, 406 = PRECONDITION_FAILED.
                return close.getReplyCode() == 403
                        || close.getReplyCode() == 406;
            }
        }
        return false;
    }

    private static void closeQuietly(Channel ch) {
        if (ch == null) return;
        try {
            if (ch.isOpen()) ch.close();
        } catch (Exception ignored) {
            // Log/metric in production; do not block recovery path.
        }
    }

    @Override
    public void close() {
        if (!stopping.compareAndSet(false, true)) return;
        CompletableFuture<Void> closed = new CompletableFuture<>();
        try {
            control.execute(() -> {
                try {
                    if (channel != null && channel.isOpen()) {
                        channel.basicCancel(consumerTag);
                    }
                } catch (Exception ignored) {
                    // Channel may have just been closed by broker.
                } finally {
                    closeQuietly(channel);
                    channel = null;
                    consumerTag = null;
                    closed.complete(null);
                }
            });
            closed.get(5, TimeUnit.SECONDS);
        } catch (Exception stopFailure) {
            System.err.println("Consumer close exceeded deadline: "
                    + stopFailure);
        } finally {
            control.shutdownNow();
            // Connection belongs to application owner, closed separately.
        }
    }
}
```

Usage:

```java
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

ConnectionFactory factory = new ConnectionFactory();
factory.setHost("rabbitmq.internal");
factory.setUsername(System.getenv("RABBITMQ_USER"));
factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

Connection conn = factory.newConnection("orders-worker/consumer");
CancelAwareConsumer consumer = new CancelAwareConsumer(
        conn,
        "orders.jobs",
        body -> {
            // Replace with idempotent, transactional business service.
            System.out.println("Processing bytes=" + body.length);
        });
consumer.start();

// During application-coordinated shutdown:
consumer.close();
conn.close();
```

### Limitations of the Java Example

The code focuses on **cancellation signaling and controlled retries**, and is **not yet** a complete production consumer:

- It **does not auto-create queues/bindings** on `404`: the topology owner must provision the queue; if missing for too long, alert and stop retrying per SLO policy. `404` can be transient or permanent depending on deployment workflows.
- `processDelivery` illustrates **inline execution inside the callback**. For heavy work, use a bounded executor, control in-flight work, and close/open channels cleanly; never share channels arbitrarily across threads.
- Closing the old channel after cancellation can cut off deliveries still in flight. **Production must drain outstanding handlers** where feasible, or guarantee idempotency when redelivered; if the queue was deleted, messages may no longer exist to redeliver.
- `basicNack(..., requeue=false)` should be used only when a **DLX/error path is configured**. Otherwise messages may be dropped. Classify transient vs. permanent errors and use bounded retries rather than rejecting every error identically.
- `close()` assumes it is called from an **external lifecycle thread**, not from inside the `control` executor itself; real apps need deadlines and monitoring of active handlers.
- This snippet does not perform transport connection recovery after network outages or coordinate with **automatic recovery**. Add transport recovery or let a framework handle it; never run two competing re-registration loops.
- `Handler` must preserve **consistent business state**: e.g., check `eventId` via unique constraints before writing side effects; printing logs is not enough for exactly-once.

## 8. Does Java Client Automatic Recovery Replace Broker Cancel Callbacks?

The RabbitMQ Java client offers **automatic connection recovery** and **topology recovery** depending on configuration and version. On an **accidental connection drop**, the client can reconnect, recreate channels, queues/bindings, and restore tracked consumer registrations.

However, **broker-initiated `basic.cancel` on an open connection** is a different case: no transport failure occurs to trigger connection recovery. A cancelled consumer still needs the **application or framework** to decide whether and how to re-subscribe.

| Event | Can automatic connection recovery handle it? | What else is needed? |
| --- | --- | --- |
| TCP/heartbeat lost, connection closes | Possibly, if enabled and client conditions allow | Monitor recovery lifecycle, topology, and actual consumers |
| Broker sends `basic.cancel`, connection stays open | Do not rely on connection recovery triggering | Supervisor handles cancel and re-subscribes appropriately |
| Broker deletes a declared queue at runtime | Topology recovery **is not a continuous controller** recreating all deleted resources | Verify owner and provision queue/bindings |
| Passive declare/consume of missing queue closes channel | Old channel cannot be reused | Open a fresh channel once queue is ready |
| Spring AMQP listener container manages consumers | Framework has its own restart/recovery lifecycle | Rely on the framework; do not add competing Java client loops |

### Watch Out for Duplicate Consumer Registrations After Reconnect

If an application simultaneously:

1. Enables Java client automatic topology recovery;
2. Runs its own `basicConsume` loop inside `ShutdownListener`;
3. Runs a health checker that registers another consumer whenever deliveries look low;

it risks **multiple registrations consuming from one queue**, or hard-to-track callbacks and consumer tags. With *competing consumers*, this raises concurrency unexpectedly and skews load distribution.

Choose **one recovery owner** per layer: the client/framework recovers connections per config, one coordinator handles broker cancellations if needed, and the topology owner manages queues/bindings. Use generation IDs, `SUBSCRIBED/RECOVERING/STOPPING` states, retry limits, and **actual consumer count** metrics rather than ad-hoc re-creation.

## 9. Spring AMQP: Let the Listener Container Coordinate Recovery

In Spring Boot/Spring AMQP, `@RabbitListener` consumers are managed by a **listener container**, such as `SimpleMessageListenerContainer` or `DirectMessageListenerContainer`. The container opens channels, subscribes, manages concurrency, and handles many cancellation/restart scenarios.

Therefore, **never** grab the container's channel and inject a manual `basicConsume` loop inside a `CancelCallback` or `@Scheduled` bean. Doing so causes duplicate registrations, breaks consumer tracking, and corrupts Spring's lifecycle.

### 9.1. A Normal Listener

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderJobListener {
    private final OrderJobService service;

    public OrderJobListener(OrderJobService service) {
        this.service = service;
    }

    @RabbitListener(
            id = "ordersJobListener",
            queues = "orders.jobs",
            containerFactory = "rabbitListenerContainerFactory")
    public void handle(OrderJob event) {
        // Service needs proper idempotency and business transactions.
        service.processOnce(event.eventId(), event);
    }
}
```

`OrderJob` and `OrderJobService` are **application-defined business types**; the snippet focuses on listener lifecycle. Real apps must add JSON converters, credentials, vhost, TLS, and topology.

Under Spring AMQP's `AcknowledgeMode.AUTO`, the container usually sends consumer ACK **after the listener returns normally**. This is **not** AMQP `autoAck=true`: while the callback is still executing, RabbitMQ has not yet received confirmation.

### 9.2. Container Configuration: Waiting for Queues When Permitted

Illustrative configuration:

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderListenerConfiguration {

    @Bean
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(20);
        factory.setMissingQueuesFatal(false);
        return factory;
    }
}
```

This is an example for **`SimpleRabbitListenerContainerFactory`**, not a blanket default for every system. `missingQueuesFatal=false` lets the container **avoid treating missing queues at startup as a fatal application error**, useful when queues are provisioned asynchronously. Depending on Spring AMQP version and container config, re-declaration and consumer restart cycles have specific retry/logging behavior.

**Do not use `missingQueuesFatal=false` to mask a permanent configuration bug.** If a queue is accidentally deleted, the app keeps running without receiving messages; add metrics/alerts and verify topology ownership. When business rules require the queue to pre-exist, **fail-fast** is also valid in tightly orchestrated deployments.

### 9.3. `RabbitAdmin` and Self-Declaration Permissions

Spring AMQP offers `RabbitAdmin`/`AmqpAdmin` to declare exchanges, queues, and bindings. When the application owns its topology, you can define beans:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OwnedOrderTopology {
    @Bean
    DirectExchange jobsExchange() {
        return new DirectExchange("orders.commands", true, false);
    }

    @Bean
    Queue jobsQueue() {
        return new Queue("orders.jobs", true, false, false);
    }

    @Bean
    Binding jobsBinding(Queue jobsQueue, DirectExchange jobsExchange) {
        return BindingBuilder.bind(jobsQueue)
                .to(jobsExchange)
                .with("order.process");
    }
}
```

When `RabbitAdmin` auto-declares per config, topology can be **recreated during certain restart/reconnect flows**. Yet the mere existence of beans does not prove RabbitMQ created the queue. Check **which admin** uses **which ConnectionFactory/vhost**, `configure` permissions, broker health, and re-declare errors.

If another team/infra owns the queue, having clients auto-redeclare a queue with **different attributes** can break contracts or trigger `PRECONDITION_FAILED`. Avoid granting overly broad `configure` rights just to cover missing definitions.

### 9.4. Inspecting Containers via `RabbitListenerEndpointRegistry`

You can look up a listener's container by its declared ID:

```java
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;

MessageListenerContainer container =
        registry.getListenerContainer("ordersJobListener");

if (container == null) {
    throw new IllegalStateException("Listener id not registered");
}

boolean running = container.isRunning();
System.out.println("Container running=" + running);
```

`registry` is the `RabbitListenerEndpointRegistry` bean injected into management/health components. **`isRunning()` reflects container lifecycle state, not proof that the expected active consumers exist on the broker**. To confirm actual consumption, combine Management UI/API consumer counts, Spring container events, and business progress.

To stop/start listeners explicitly, use registry/container lifecycle **intentionally**, rather than calling `start()` in a loop on every cancel event. Especially during shutdown, all recovery logic must respect **STOPPING** state and avoid re-subscribing.

### 9.5. Useful Spring AMQP Events

Spring AMQP publishes listener container **application events**, such as consumer failed/restarted/terminated and channel/concurrency events depending on version. SREs can hook listeners onto these events to emit metrics and alerts. Event names and payloads vary across Spring AMQP versions, so check your project's exact documentation rather than hardcoding nonexistent APIs.

Common situations an app observes:

- Container tries to start a consumer before the queue exists.
- Consumer was cancelled by the broker.
- Consumer channel closed due to protocol, permissions, or acknowledgement timeout.
- Connection recovered and container re-registered consumers.

Never lump all of these into one `connection_error` metric. Separate **consumer cancel**, **consumer startup failure**, **connection down**, and **handler processing failure**.

## 10. Re-Subscribing Temporary, Durable, and Quorum Queues

Recovery rules depend on queue type and lifecycle ownership:

| Queue type | Lifecycle characteristics | Recovery after consumer cancel |
| --- | --- | --- |
| **Classic durable** managed by owner | Queue retains backlog while consumers are offline | Wait for queue/topology readiness, register new consumer; never delete backlog to fix errors |
| **Classic non-durable/auto-delete** | Can be deleted when last consumer leaves after having had a consumer | Recreate queue/binding if session-owned; accept message loss during gap |
| **Exclusive queue** | Bound to declaring connection; deleted when that connection ends | On new connection, declare fresh temporary queue (usually server-named) and re-bind |
| **Quorum queue** | Durable, replicated, leader/members; does not use classic temporary exclusive/auto-delete | Check quorum availability, leader/followers, and consumer registrations; never assume every failover emits `basic.cancel` |
| **Single active consumer** on supported queues | Only one consumer active, others wait | Check active status and failover; do not spawn extra consumers just because a standby receives nothing |

### Temporary Queues: Server-Named and Re-Binding

For per-connection temporary subscriptions, let the broker generate the queue name and read it from the declare result:

```java
String queue = channel.queueDeclare(
        "",       // broker-generated name
        false,    // durable
        true,     // exclusive
        true,     // autoDelete
        null
).getQueue();

channel.queueBind(queue, "events.broadcast", "");
channel.basicConsume(queue, false, deliverCallback, cancelCallback);
```

This assumes `events.broadcast` already exists with the right type. Once the **connection that declared an exclusive queue closes**, do not try re-subscribing to the **old queue name** on a new connection. **Declare a new queue**, re-bind, and store the new consumer tag. Messages published while no bound queue existed may not be delivered to the absent subscriber.

### Quorum Queues: Consumer Cancel Does Not Mean Recreating the Queue

For quorum queues, when the cluster loses leader/quorum or is recovering, consumption and ACKs can stall. Never call `queueDelete`/re-declare to "fix" an inactive consumer: deleting durable queues loses data and disrupts replication. Inspect **quorum status, unavailable nodes, connectivity, and consumer cancel/shutdown logs**, and let recovery proceed properly.

When multiple consumer replicas subscribe to a quorum queue, they normally act as **competing consumers** (unless single active consumer is configured). Any unacked delivery can redeliver to another consumer on failure; configure idempotency and appropriate prefetch rather than assuming "adding consumers" fixes lost quorum.

## 11. ACK, Retry, and Dead-Lettering When Subscriptions Are Interrupted

Acknowledgement policies govern how deliveries that reached the consumer before cancellation are handled.

### 11.1. Manual ACK in the Java Client

With `autoAck=false`:

1. Consumer receives delivery and holds `deliveryTag` paired with its **source channel**.
2. Runs business transaction or idempotency check.
3. Calls `basicAck(deliveryTag, false)` only upon contract-compliant success.
4. On errors, applies **bounded retry**, **dead-lettering**, or permanent-failure handling; never requeue infinitely in a hot loop.
5. If the channel already closed before ACK, never ACK on another channel with the old tag. If the queue survives, the broker can redeliver; the new consumer handles it idempotently.

```mermaid
flowchart TD
    D[Delivery on channel C1] --> P{Business processing?}
    P -->|Success| A[basic.ack on C1]
    P -->|Transient error| R[Bounded retry, backoff]
    P -->|Unprocessable error| L[Reject/Nack without requeue per DLX policy]
    D --> X{Broker cancel / channel close?}
    X -->|C1 still open| K[Resolve outcome and valid ACK/NACK]
    X -->|C1 closed| U[Never ACK on new channel]
    U --> I[Handle redelivery and idempotency]
```

**`basic.cancel` is not `basic.nack`.** Broker cancel only ends the subscription; delivery outcomes and DLX/retries depend on queue/channel state and the ACKs/NACKs/rejects/TTLs or policies that actually occurred.

### 11.2. Avoid Hot Retry Loops

Dangerous pattern:

```text
Consumer cancelled
    -> immediate basic.consume again
    -> queue missing, 404, channel closes
    -> open new channel immediately
    -> loops thousands of times per minute
```

This loop causes connection/channel churn, log noise, and extra load on a broker that may already be degraded. Apply **exponential backoff, jitter, attempt limits, or alerts**, continuing only when recovery conditions hold.

Likewise, if a message always fails the handler, immediate `basicNack(requeue=true)` loops endlessly. Keep **consumer-registration retries** separate from **message-processing retries/dead-lettering**.

### 11.3. Prevent Duplicate Processing Across Re-Subscriptions

Suppose a handler writes `PAID` for an order, then loses connection before ACK. A new consumer may receive a redelivery of that same event:

```text
Attempt 1: eventId=evt-42 -> DB update succeeds -> channel lost before ACK
Attempt 2: eventId=evt-42 -> redelivery -> check eventId already processed -> skip repeat
```

A clean design inserts the processed `eventId` in the **same database transaction** as business changes using a unique constraint or status record. For external APIs (sending emails, charging cards), use destination idempotency keys or dedicated orchestration/reconciliation—never use RabbitMQ delivery tags as idempotency keys.

## 12. Diagnostic Runbook When a Consumer Suddenly Stops Receiving

When a service reports it stopped receiving messages, do not keep restarting pods before determining whether the **consumer was cancelled**, the **queue is empty**, the **channel closed**, the **connection dropped**, or **downstream is slow**.

### Step 1 — Gather Symptoms and Scope

Collect:

- Timestamp of the last received `basic.deliver` and successful ACK.
- Service/pod/instance name, vhost, queue, consumer tag, and client-provided connection name.
- Any `CancelCallback`, `handleCancel`, `ShutdownSignalException`, `ConsumerCancelledException`, or Spring listener container logs.
- Most recent `basic.consume-ok` and expected consumer count.
- `messages_ready`, `messages_unacknowledged`, `deliver`/`ack` rates, and state of related queues.
- Recent deploys, permission edits, queue declaration/policy changes, and cluster events.

**A queue with `ready=0` does not prove consumers are still active**; publishers might have stopped sending or bindings might be missing. Conversely, rising `ready` with `consumers=0` usually shows no consumer is reading that queue, though the root cause must be confirmed via logs and config.

### Step 2 — Check RabbitMQ Management UI

In **RabbitMQ Management**, pick the right vhost and check **Queues and Streams**:

1. Does the queue exist, and do type/arguments match the contract?
2. How many consumers exist, and what are their tags, ack modes, prefetches, and active states?
3. Are ready/unacked counts rising, or is the queue unavailable?
4. Do the service's connections/channels exist and look healthy?
5. Across the cluster, are nodes/members/leaders healthy and free of memory/disk alarms?

If the app claims `SUBSCRIBED` while Management reports **`consumers=0`**, re-verify internal state and recovery logic. Under **single active consumer**, a standby consumer receiving zero deliveries **does not automatically mean cancellation**; check active status, registrations, and queue state.

### Step 3 — Check via CLI

Illustrative read-only commands with admin permissions:

```bash
# Consumers actually registered with RabbitMQ in the vhost.
rabbitmqctl list_consumers -p /orders

# Queue backlog and consumer count.
rabbitmqctl list_queues -p /orders \
  name consumers messages_ready messages_unacknowledged

# Connection and channel state per RabbitMQ version.
rabbitmqctl list_connections name user vhost state
rabbitmqctl list_channels connection name number consumer_count

# Broker health and resource alarms.
rabbitmq-diagnostics status
rabbitmq-diagnostics alarms
```

Backslashes `\` continue lines in POSIX shells; in PowerShell, keep each command on **one line**. Exact CLI column names and options can vary by RabbitMQ version; check `rabbitmqctl help` on your running broker.

**Caution:** CLI consumer count alone does not tell **why** an earlier consumer vanished. Correlate timelines with broker logs, Kubernetes events, and application logs. In clusters, inspect all relevant nodes rather than trusting just the node a single client hit.

### Step 4 — Management HTTP API

When the Management Plugin is enabled and the account has proper permissions:

```http
GET /api/queues/%2Forders/orders.jobs
GET /api/consumers/%2Forders
GET /api/connections
```

`%2Forders` is the URL-encoded vhost `/orders`. Production automation must enforce auth, TLS, secret masking, and URL encoding. These endpoints expose consumer, queue, channel, and connection metadata; avoid brittle dependencies on fields unsupported by your running release.

### Step 5 — Classify and Respond

| Signal | Preliminary conclusion | Priority action |
| --- | --- | --- |
| `CancelCallback` received tag; connection/channel still open | Broker cancelled registration | Supervisor checks queue and retries subscribing with backoff |
| Queue missing; passive/consume throws `404` | Missing topology | Engage topology owner; use a fresh channel after error |
| `403 ACCESS_REFUSED` or auth failure | Missing permissions / credentials | Fix permissions; never hot-retry |
| `406 PRECONDITION_FAILED` on re-declare | Queue declared with mismatched attributes | Compare contracts; never delete queue to hide mismatch |
| `405 RESOURCE_LOCKED` | Exclusive queue held by another connection | Wait for owner release or fix temporary-queue usage |
| Connection closed, heartbeat timeout | Transport down | Coordinate connection recovery before re-subscribing consumer |
| Consumer still registered yet unacked growing | Slow downstream, prefetch, or stuck handler | Check DB/API dependencies, timeouts, concurrency, and ACK |
| Broker/cluster lost leader or quorum | Queue not ready | Restore cluster; never delete quorum queues |
| `consumers>0`, `ready>0`, yet nothing processed | Possible prefetch saturation, SAC, flow control, or hung handler | Inspect consumer activity, channels, and prefetch |

### Step 6 — Verify Recovery

After subscribing succeeds:

1. Log the **new consumer tag**, queue/vhost, channel, and generation.
2. Cross-check expected consumer count against Management/CLI.
3. Confirm **messages are actually delivered and ACKed**, not just `basic.consume-ok`.
4. Watch backlog/message age decrease and verify retries/DLQ do not spike abnormally.
5. Check whether duplicate registrations exist because both framework and custom supervisor recovered simultaneously.
6. If the queue was previously deleted, **reconcile affected messages** from the business source of truth/outbox; recreating the queue does not restore deleted messages.

## 13. Metrics and Health Checks for Consumer Cancellation

Monitoring must separate **registration status** from **business processing capability**:

| Metric / State | Explanation | Suggested alert |
| --- | --- | --- |
| `consumer_cancel_total{queue}` | Broker-initiated cancellations observed by app | Any unexpected spike on critical queues |
| `consumer_resubscribe_attempt_total` | Number of re-subscribe attempts | Rapid sustained growth without success |
| `consumer_resubscribe_success_total` | `basic.consume-ok` count after recovery | Stays flat while attempts climb |
| `consumer_recovery_duration_seconds` | Elapsed time from cancel to active registration | Exceeds SLO or rising p95/p99 |
| `consumer_registered` | Registration status per supervisor/framework | Zero while queue is expected online |
| `consumer_expected_count` vs `actual_count` | Drift in actual concurrency | Above or below target after stabilization window |
| `rabbitmq_queue_messages_ready` | Undelivered backlog | Rises on lost consumers or insufficient throughput |
| `rabbitmq_queue_messages_unacked` | Unacked deliveries | Rises on slow handlers or excessive prefetch |
| `consumer_ack_rate` and error count | Completion rate and handler errors | Drops sharply after cancel/recovery |
| `queue_missing`, `queue_unavailable` | Topology/cluster readiness | Separates broker outages from app bugs |

Never measure time since last received message and infer the consumer was cancelled: a queue can **legitimately sit empty** for hours. Rely on registration status, queue presence, application heartbeats, and real event checks. For queues with steady traffic, you can add throughput and message-age alerts.

### Meaningful Health Checks

- **Liveness:** is the process running and is the supervisor still able to process events? Never keep restarting containers simply because a queue is temporarily failing over.
- **Readiness:** is the app able to fulfill its role? For a dedicated consume-only worker, a prolonged missing queue should fail readiness and raise alerts. For multi-function apps, reflect degraded status appropriately.
- **Business readiness:** is work completing within SLOs? A consumer may be `SUBSCRIBED` yet failing every handler and never ACKing.

If automation restarts pods on readiness failures during a broker quorum outage, guard against creating a **restart storm**. Enforce retry/backoff bounds, cluster awareness, and manual intervention paths for prolonged outages.

### Useful Logs Without Leaking Sensitive Data

```text
WARN consumer-cancel queue=orders.jobs vhost=/orders
     consumerTag=ctag-82 generation=7 connection=orders-worker-03
INFO consumer-retry-scheduled queue=orders.jobs attempt=1 delayMs=1180
WARN consumer-subscribe-failed queue=orders.jobs replyCode=404
     cause=queue-not-found attempt=2
INFO consumer-resubscribed queue=orders.jobs
     oldGeneration=7 newGeneration=10 consumerTag=ctag-96
INFO consumer-recovery-ok queue=orders.jobs durationMs=12600
```

These values are **illustrative**. Never hardcode `cause=queue-not-found` solely from the cancel callback; cause labels must come from **classified evidence**, such as a `404` exception or topology check. Never log message bodies, passwords, tokens, or PII in cancellation logs.

## 14. Load Limits, Security, and Self-Healing Risks

A seemingly harmless recovery mechanism can cause heavy load if hundreds of pods retry simultaneously. When a queue is deleted, pods repeatedly opening channels, hitting `404`, logging errors, and retrying right away hammer RabbitMQ nodes that may already be stressed.

### Preventing High-Load Loops

- **Exponential backoff + jitter** so pods do not retry in lockstep.
- **Rate and attempt limits**; transition to `DEGRADED/PAUSED` and alert after prolonged failure.
- **Never open a new TCP connection per attempt** when the existing connection is healthy; open new channels when needed while bounding channel churn.
- **Never spawn unbounded consumers** to "catch up" on unprocessed messages; consumer counts must match concurrency and downstream limits.
- **ACK only after business success**; keep prefetch sensible to avoid holding lots of unacked deliveries during recovery.
- **Never delete/purge queues** to bypass `406` errors or missing leaders; that destroys data.

### Least-Privilege Permissions

Consumers need **read** permission on their queues, connection/vhost rights, and **configure** permission only if they genuinely own topology creation. Separate topology-provisioning accounts from message-processing accounts where appropriate. Use TLS, secret managers, and environment-isolated vhosts; never treat queue names or consumer tags as security credentials.

### Clusters and Single Active Consumer

For quorum queues, check **leader and member** health; losing quorum prevents normal operation. With **single active consumer**, standby consumers legitimately receive zero deliveries without being cancelled. Therefore separate these metrics:

1. **Registered consumer count**: consumers known to the broker.
2. **Active consumer**: consumer currently permitted to receive per queue mode (if applicable).
3. **Processing concurrency**: handlers actively executing business work.

Never spin up extra consumers just because a standby reports zero deliveries. Conversely, when the broker actually sends `basic.cancel`, know which consumer tag was cancelled and whether expected registrations need recovery.

## 15. Hands-On Labs on a Test Broker

**Goal:** observe the real differences between *broker-initiated cancellation*, *client-initiated cancellation*, channel shutdown, and reconnect; build a loop-free re-subscription mechanism.

Prepare a **dev/test** RabbitMQ instance or isolated vhost, Management UI, properly scoped user, Java client/Spring AMQP, and a test queue with no real business messages. **Never delete production queues or force quorum loss on a live cluster.**

### Exercise 1 — Broker Deletes a Queue with an Active Consumer

1. Declare test queue `lab.consume.cancel`, e.g., a durable classic queue allowed to be deleted in the lab.
2. Start a consumer with `basicConsume(..., CancelCallback)` keeping connection and channel open.
3. Verify the consumer tag and `consumers=1` in the Management UI.
4. From **another admin/test channel**, delete **that exact test queue** while the consumer is subscribed.
5. Observe the broker `basic.cancel` callback (when `consumer_cancel_notify` is negotiated).
6. Verify the **connection can stay open** even though the old consumer tag no longer receives deliveries and the queue is gone.
7. Let the supervisor attempt to re-subscribe; record the `404`, closed probe channel, and backoff timing.
8. Re-provision the queue with its **exact original attributes/bindings** in the lab; confirm the supervisor re-subscribes cleanly and receives new messages.

**Pass criteria:** do not treat consumer cancellation as a TCP error; do not loop `basicConsume` infinitely; do not report `SUBSCRIBED` before receiving `consume-ok`.

### Exercise 2 — Client-Initiated Consumer Cancellation

1. Create a test queue, register a consumer, and save `consumerTag`.
2. Call `channel.basicCancel(consumerTag)` from the application.
3. Distinguish client sending `basic.cancel` / receiving `basic.cancel-ok` from broker-initiated cancellation.
4. Set state to `STOPPING` before cancelling.
5. Verify the supervisor **does not re-subscribe** while the application is stopping.

**Pass criteria:** shutdown causes no stop → re-subscribe → stop cycle and leaves no orphaned consumer.

### Exercise 3 — Connection Loss and Automatic Recovery

1. Enable/verify Java client automatic recovery in the lab.
2. Simulate a controlled disconnect from the test broker.
3. Log connection shutdown/recovery callbacks, without assuming `CancelCallback` always fires.
4. Observe consumer tags, channels, and consumer counts after connection recovery.
5. Disable any duplicate custom recovery loop if overlapping with the framework; confirm no unintended duplicate registrations appear.

**Pass criteria:** never confuse **connection recovery** with **broker cancellation**, and never ACK with old delivery tags after reconnect.

### Exercise 4 — Exclusive or Auto-Delete Queues

1. Declare a **server-named exclusive, auto-delete queue** on a test connection.
2. Bind it to a test fanout exchange and subscribe a consumer.
3. Close the owning connection; confirm the queue is deleted per exclusive lifecycle.
4. Open a new connection, declare a **new queue and new binding**, then consume; do not expect the old queue name to remain valid.
5. Publish before and after creating the new binding; observe messages with no target queue behave per exchange policy.

**Pass criteria:** understand that **re-subscribing a consumer does not recover backlog lost when a queue was deleted**.

### Exercise 5 — Permission and Incompatible Topology Errors

1. In the lab vhost, try consuming with a user **lacking read permission**.
2. Observe the corresponding error/exception and channel closure.
3. Try re-declaring an existing queue with different attributes; observe `PRECONDITION_FAILED` where applicable.
4. Confirm the supervisor transitions to `PAUSED` or alerts for config fixes instead of hot-retrying.
5. Restore permissions or matching config in the lab, then permit controlled re-subscription.

**Pass criteria:** never lump `403`/`406` errors into "broker is just slow, keep retrying".

### Exercise 6 — Delivery Processed Yet Unacked

1. Start a manual-ACK consumer and publish a message with a fixed `eventId`.
2. Have the handler write business effects to a test database, then intentionally drop the channel before ACK.
3. Register a new consumer; observe redelivery if the queue still exists and conditions permit.
4. Apply unique constraints/idempotency so side effects do not run twice.
5. Contrast with **actual queue deletion**: old messages do not return merely by re-declaring the same queue name.

**Pass criteria:** understand the relationship between consumer cancel, channel shutdown, ACK, and idempotency.

### Exercise 7 — Spring AMQP Self-Recovery

1. Create a Spring Boot test app with `@RabbitListener(id="ordersJobListener", queues="lab.spring.jobs")`.
2. Monitor `RabbitListenerEndpointRegistry`, listener container logs, and RabbitMQ Management.
3. Delete the test queue from the test broker and watch how the container handles the missing queue.
4. Re-provision the queue/binding; verify the container re-registers and receives messages per your Spring AMQP version.
5. Test `missingQueuesFatal` per requirements; never manually call `basicConsume` outside the container.

**Pass criteria:** the framework is the **sole owner of consumer lifecycle**; alerts fire when a container is `running` yet the queue actually lacks active consumers.

## 16. Typical Incident Scenario: Order Worker Suddenly Stops Consuming

A system uses `orders.commands` (direct exchange) routing `order.process` to durable queue `orders.jobs`. Three `orders-worker` replicas each register one manual-ACK consumer with prefetch 20.

### Timeline

```text
09:00  All 3 workers receiving and ACKing messages.
09:05  Deploy script accidentally deletes orders.jobs.
09:05  RabbitMQ sends broker-initiated basic.cancel to supporting connections.
09:05  TCP connections remain open; all three callbacks only log "cancelled".
09:07  Publishers keep sending to the exchange with no destination queue.
09:10  System reports no workers processing while all 3 pods stay "Running".
09:12  Topology owner restores queue + binding with standard configuration.
09:13  Recovery supervisor re-subscribes; consumer count returns to 3.
```

### Why Could Services Report Healthy Falsely?

If health checks inspect only HTTP `/health` and `connection.isOpen()`, all three pods look healthy. That is **liveness**, not proof that the queue exists or consumers remain subscribed. When the queue was deleted, messages stored inside it may have been lost, and messages published afterward may have gone unrouted depending on publisher `mandatory`/alternate-exchange settings.

### Right Way to Respond

1. Confirm the **queue is missing**, trace deletion logs/events, and freeze unplanned topology changes.
2. Inspect publisher **mandatory returns**, alternate exchanges, confirms, and outbox records to estimate affected events.
3. Topology owner recreates the queue and binding with **matching type/durability/arguments** rather than altering the contract.
4. Workers re-subscribe with backoff, returning consumer count to **3**—not 6 or 9 from competing callbacks.
5. Smoke-test a fresh message with `eventId` and end-to-end ACK.
6. Reconcile lost/unrouted jobs from the **database/outbox/source of truth**; never assume `queueDeclare` brings back old messages.
7. Tighten queue deletion permissions, add missing-queue alerts, CI topology checks, and deployment runbooks.

**Takeaway:** consumer re-subscription restores only **ability to receive messages from recovery onward**. Preventing lost business work requires publisher confirms/returns, outboxes, proper queue durability, acknowledgements, and reconciliation.

## 17. Mistakes to Avoid

| Mistake | Harm | Right practice |
| --- | --- | --- |
| Assuming open connection means consumer is active | Consumer may have been cancelled by broker | Track registrations, cancel callbacks, and broker consumer count |
| Calling `basicConsume` in an endless loop inside `CancelCallback` | Blocks callbacks, channel churn, extra broker load | Offload recovery to a supervisor with backoff |
| Reusing a channel closed by `404` | Repeated errors, cannot re-subscribe | Create a **fresh channel** per attempt |
| Treating every cancellation as a network outage | Misdiagnoses deleted queues or unavailable leaders | Classify cancel, shutdown, and processing errors |
| Silently re-declaring shared queues | Wrong topology, `406` conflicts, violates ownership | Only the owner re-declares matching the contract |
| Retrying `403`/`406` every millisecond | Never fixes permissions or config; floods logs | Transition to PAUSED/alert and fix root cause |
| Spring listener container and custom loop both recovering | Duplicate consumers, breaks concurrency control | Single lifecycle owner per consumer |
| Re-subscribing to old exclusive queue name | New connection lacks ownership or queue vanished | Declare fresh temporary queue and re-bind when needed |
| Assuming cancel automatically NACKs all in-flight work | Wrong message and business state | Track ACKs, channels, and redelivery risk |
| ACKing old `deliveryTag` on a new channel | Protocol error, closes the new channel | ACK only on the channel that received the delivery |
| Assuming a recreated queue keeps old messages | Messages lost with deleted queue | Outbox/reconciliation; never "recover" by deleting |
| Checking only listener `isRunning()` | Container may run without registered broker consumers | Combine queue presence, actual consumer count, and ACK rate |
| Setting unbounded prefetch after recovery | Memory/unacked bloat, downstream overload | Keep concurrency and prefetch aligned with capacity |
| Repeatedly killing/restarting pods during broker outages | Restart storms and harder diagnostics | Backoff, alerting, and stabilize broker/cluster first |

## 18. Review Questions and Design Exercises

1. When RabbitMQ sends **broker-initiated `basic.cancel`**, must the connection close? Why is `connection.isOpen()` insufficient?
2. Distinguish **`handleCancel`**, **`handleCancelOk`**, and **`handleShutdownSignal`** in the RabbitMQ Java client.
3. When consuming a missing queue triggers `404`, can you continue calling `basicConsume` on the same channel? Why or why not?
4. An app enables Java client automatic recovery while also running a custom consumer re-subscribe loop. What is the risk?
5. If a per-session exclusive queue is deleted when its connection dies, should you recreate the **old name** or a new queue? What other topology pieces must be restored?
6. Two unacked deliveries lose their channel after the handler committed to the database. How do you prevent duplicate business updates upon redelivery?
7. A Spring `@RabbitListener` container reports `isRunning()`, yet RabbitMQ Management shows `consumers=0`. List at least three causes to check.
8. A quorum queue loses quorum and the app stops receiving messages. Why is deleting and recreating the queue the wrong fix? What should you inspect first?
9. If a queue is deleted and recreated with the same name, do previously stored messages come back? What reconciliation strategy fits?
10. Design an alert for **consumer recovery time** exceeding 30 seconds without false-firing when a queue legitimately has zero traffic.

**Hints:** (1) no, registration is separate from connection; (2) broker cancel / client cancel-ok / shutdown; (3) no, channel closed; (4) duplicate registrations/races; (5) new queue + bindings; (6) event ID and idempotent transactions; (7) missing queue, permissions, failed startup/recovery, wrong vhost; (8) must restore leader/members/quorum; (9) no, use outbox/source of truth; (10) measure cancel timestamp → consume-ok and actual consumer count, not idle gaps between messages.

## 19. Pre-Production Checklist for Re-Subscription Logic

| Question | Expectation |
| --- | --- |
| Does the client receive/observe broker-initiated cancellations? | `CancelCallback` or equivalent listener where supported |
| Are broker cancel, client cancel, and channel/connection shutdown separated? | Distinct states and logs |
| Does every consumer have one clear lifecycle owner? | Yes; no competing custom loop and framework recovery |
| Are `STOPPING` state and stale generation callbacks guarded? | Yes; no re-subscribing during shutdown |
| Are backoff/jitter and alerts in place for prolonged retries? | Yes; no reconnect/channel storms |
| Are `404`, `403`, `405`, `406`, and connection drops classified? | Appropriate recovery or pause policy |
| Is queue/binding recreation ownership clearly defined? | Yes; based on ownership and least privilege |
| Do temporary, exclusive, and durable/quorum queues have separate workflows? | Yes; not one generic redeclare |
| Are in-flight deliveries and idempotency handled? | Yes; never ACK wrong channel/delivery tag |
| Are actual consumer count, ACK rate, and backlog monitored? | Yes; not solely process health |
| Tested broker cancel, lost connection, and consumer stop? | Yes, on a test vhost/broker |
| Is there a message reconciliation plan if a queue was ever deleted? | Outbox / source of truth / alert routing |

## 20. Summary

**Broker-initiated consumer cancellation** occurs when RabbitMQ ends a consumption registration and sends `basic.cancel` to clients supporting **`consumer_cancel_notify`**. It differs from **client-initiated `basic.cancel`**, **channel exceptions**, and **connection failures**. A connection can stay open after a consumer is cancelled; therefore health checks must monitor **consumer registrations** and actual queue state.

Safe re-subscription requires a **single supervisor/container** owning each registration, backoff/jitter, error classification, stopping-state guards, and topology recreation only by its owner. In the Java client, use `CancelCallback`/`handleCancel` to signal a coordinator; in Spring AMQP, let listener containers manage lifecycle. When a queue is deleted, **re-subscribing does not recover lost messages**; combine publisher confirms/returns, consumer acknowledgements, idempotency, retries/dead-lettering, and business reconciliation to run asynchronous systems reliably.

### References

- [RabbitMQ – Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, consumer tags, acknowledgements, and consumption traits.
- [RabbitMQ – Consumer Cancellation Notifications](https://www.rabbitmq.com/docs/consumer-cancel): broker-initiated consumer cancellation notification extension.
- [RabbitMQ – Queues](https://www.rabbitmq.com/docs/queues): queue properties, exclusive/auto-delete, and queue lifecycle.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): meaning of ACK and confirm at both ends.
- [RabbitMQ – Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): callbacks, channel/connection recovery, and consumer registration.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): leader, quorum availability, and queue constraints.
- [Spring AMQP – Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers, recovery, and Spring message consumption.
