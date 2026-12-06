# How Automatic Connection and Topology Recovery Work

In an asynchronous messaging system, a TCP connection between a Java application and RabbitMQ can drop due to a broker restart, network outage, node failure, or heartbeat timeout. If the application had to manually reopen connections, redeclare exchanges, queues, and bindings, and re-register every consumer after each incident, the codebase would become complex and prone to duplicate recovery bugs.

The **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`, AMQP 0-9-1 protocol) provides two coordinated capabilities:

- **Automatic connection recovery**: detects eligible failures, reconnects, reopens channels, and restores channel configurations.
- **Automatic topology recovery**: once the connection is re-established, restores exchanges, queues, bindings, and consumers tracked by the client.

These two capabilities are especially useful in the RabbitMQ module when Java applications continuously send and receive messages using publisher confirms, consumer acknowledgements, retries, and dead-letter queues. However, **recovering a connection does not guarantee zero message loss or no duplicate processing**. This lesson clarifies the scope, mechanics, sample code, and operational limits.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between connection recovery, channel recovery, and topology recovery.
2. Describe the exact sequence of reconnecting and restoring channels, exchanges, queues, bindings, and consumers.
3. Configure `ConnectionFactory` with `setAutomaticRecoveryEnabled`, `setTopologyRecoveryEnabled`, and `setNetworkRecoveryInterval`.
4. Use `Recoverable` and `RecoveryListener` to observe recovery events.
5. Distinguish recoverable errors from initial connection failures, `channel.close()`, and protocol errors.
6. Design publisher confirms, manual ACK, idempotent consumers, and offset/state tracking appropriately when incidents occur.
7. Practice restarting RabbitMQ to observe automatic consumer re-registration and diagnose cases where recovery does not succeed.

## 2. Three Layers to Distinguish

In AMQP 0-9-1, a **connection** is typically a long-lived TCP connection; each connection holds **channels** for publishing, consuming, and declaring resources. **Topology** consists of broker entities that route messages.

| Capability | What Does It Recover? | Limitations |
|---|---|---|
| Connection recovery | Network/AMQP connection between client and RabbitMQ | Does not handle failures on the initial `newConnection()` call |
| Channel recovery | Reopens eligible channels; restores listeners, `basic.qos`, publisher confirm, and transaction mode | Previously closed channels or channels closed due to channel errors are not recovered |
| Topology recovery | Exchanges, queues, bindings, and consumers tracked on that connection | Relies on client-side cache; cannot infer changes made outside the connection |

```mermaid
flowchart TD
    A["Application is running"] --> B{"Sudden disconnect?"}
    B -->|No| A
    B -->|Yes| C["Detect I/O error, socket timeout, or missed heartbeat"]
    C --> D["Wait recovery interval"]
    D --> E{"Broker connection succeeded?"}
    E -->|No| D
    E -->|Yes| F["Restore channels, listeners, QoS, confirms, transactions"]
    F --> G["Declare exchanges, queues"]
    G --> H["Restore bindings"]
    H --> I["Re-register consumers"]
    I --> J["Application resumes operation"]
```

The diagram illustrates the typical flow. In practice, if any topology recovery step fails, inspect logs, the exception handler, and each consumer's state; TCP reconnection alone **is not enough** to conclude that all business operations are ready.

### Java Client Defaults

Since **RabbitMQ Java Client 4.0.0**, automatic connection recovery is **enabled by default**, and topology recovery is also enabled whenever automatic recovery is enabled. In the 5.x branch, setting them explicitly is still good practice so readers see the intent. When recovery fails because a node is not yet ready, the client retries by default every **5 seconds**, configurable in milliseconds.

These values belong to the **AMQP 0-9-1 Java Client** and should not be assumed to apply directly to the RabbitMQ Stream Java Client or Spring AMQP's own connection management.

## 3. When Is Automatic Recovery Triggered?

Connection recovery begins when an active connection encounters certain unexpected failures:

- An I/O exception in the connection's read/write loop.
- Socket read timeout.
- Missed heartbeats within the failure-detection interval.
- Other unexpected exceptions in the I/O loop.

After detecting the failure, the client waits a period and attempts to open a new connection. If unsuccessful, it continues retrying at the recovery interval. When given a list of addresses, the client can try available RabbitMQ endpoints in turn.

**Not every error recovers automatically:**

| Scenario | Automatic Recovery? | How to Handle |
|---|---|---|
| Network drops after `newConnection()` succeeded | Yes, for supported errors | Monitor recovery and application state |
| RabbitMQ restart drops an active connection | Usually yes, once client detects connection loss | Wait for broker return; verify topology/consumers |
| Initial `factory.newConnection()` throws `ConnectException` | **No** | Application must implement startup retries with backoff |
| Application explicitly calls `connection.close()` | **No** | This is an intentional shutdown |
| Application explicitly calls `channel.close()` | **No** for that channel | Create another channel if you want to continue using one |
| `PRECONDITION_FAILED` when queue exists with different arguments | **No** | Fix declaration/protocol mismatch; channel is closed |
| Consumer cancelled by broker because queue was deleted | Do not treat as a self-healing network error | Use `CancelCallback` and recover based on the root cause |

**Semantic error example:** If `queueDeclare` requests a queue with the same name as an existing queue but different type/durable/arguments, RabbitMQ returns a channel-level error. The TCP connection may remain healthy; connection recovery will not trigger to fix an invalid configuration.

## 4. Actual Sequence: Connection First, Topology Second

When automatic recovery is enabled, the RabbitMQ Java Client stores `Connection` and `Channel` as recoverable proxy objects. After a network outage, the application usually continues using **the same Java references** even though the underlying physical connection and channels were recreated behind the scenes.

Typical execution sequence:

1. **Reconnect:** re-establish TCP/AMQP with an available broker.
2. **Restore connection listeners:** connection-related listeners are reattached.
3. **Reopen channels:** reopen channels eligible for recovery.
4. **Restore channel listeners and settings:** such as `basic.qos`, publisher confirm mode (`confirmSelect`), and transaction mode if enabled.
5. **Re-declare exchanges:** recreate application-declared, tracked exchanges (does not redeclare built-in/predefined exchanges).
6. **Re-declare queues:** restore tracked queues.
7. **Recover bindings:** restore queue–exchange and exchange–exchange bindings.
8. **Recover consumers:** re-register tracked subscriptions to receive messages.

**Key point:** topology recovery relies on a **per-connection cache** of declarations and subscriptions observed on that connection. It does not automatically scan the entire vhost to recreate every resource.

Example:

```text
Connection A:
  channel A1: exchangeDeclare("orders.events")
  channel A1: queueDeclare("orders.created")
  channel A1: queueBind("orders.created", "orders.events", "created")
  channel A1: basicConsume("orders.created", ...)

When A loses network:
  A reconnects -> channel A1 reopens
  -> exchange/queue/binding are recovered
  -> consumer is recovered

Connection B:
  queueDelete("orders.created")

Changes made by B are not necessarily accurately observed
by A's recovery cache.
```

Topology might also be declared by another component such as Terraform or RabbitMQ definitions, while the application only consumes. In that case, the application must know what it owns and verify the existence of needed resources; **do not rely on the cache to recreate entities never declared on its own connection**.

### Why Should You Keep Topology-Declaring Channels Open?

According to the Java Client documentation, **closed channels** are not recovered. If an application opens a channel, declares queues/exchanges/bindings, and immediately closes it, you should not expect the client to use that closed channel to recover those declarations later. With automatic topology recovery, keep topology-declaring channels open for the lifetime of the application connection, or manage topology via a consistent external process.

Publishing and consuming do not have to share one channel. Usually it is better to separate producer and consumer channels, while avoiding closing the topology-managing channel before required subscriptions and configurations are tracked.

## 5. Java Client Configuration Example and Recovery Monitoring

The examples below use Java 17+ and RabbitMQ Java Client 5.x. To practice, add the Maven dependency:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.27.0</version>
</dependency>
```

When creating `ConnectionFactory`, configure recovery **before** calling `newConnection()`:

```java
ConnectionFactory factory = new ConnectionFactory();
factory.setHost("localhost");
factory.setPort(5672);
factory.setUsername("guest");
factory.setPassword("guest");

factory.setAutomaticRecoveryEnabled(true);
factory.setTopologyRecoveryEnabled(true);
factory.setNetworkRecoveryInterval(5_000); // milliseconds
factory.setRequestedHeartbeat(30);         // seconds
```

`setRequestedHeartbeat(30)` asks client and broker to negotiate a 30-second heartbeat; the actual value is the result negotiated at connection time. Heartbeats are one way to **detect** a broken connection, whereas `setNetworkRecoveryInterval(5_000)` is the wait interval between **recovery attempts**. These are two different settings.

### Consumer Program with Topology Recovery

Create `RecoveryConsumerDemo.java`. The program declares a direct exchange, work queue, and binding, then registers a consumer with manual ACK. It also attaches listeners to observe when the connection and channel recover.

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.CancelCallback;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.Recoverable;
import com.rabbitmq.client.RecoveryListener;

import java.nio.charset.StandardCharsets;

public class RecoveryConsumerDemo {
    private static final String EXCHANGE = "demo.recovery.events";
    private static final String QUEUE = "demo.recovery.orders";
    private static final String ROUTING_KEY = "orders.created";

    private static RecoveryListener logRecovery(String component) {
        return new RecoveryListener() {
            @Override
            public void handleRecoveryStarted(Recoverable recoverable) {
                System.err.println(component + ": recovery started");
            }

            @Override
            public void handleRecovery(Recoverable recoverable) {
                System.out.println(component + ": recovery completed");
            }
        };
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5_000);
        factory.setRequestedHeartbeat(30);

        try (Connection connection = factory.newConnection("recovery-consumer");
             Channel channel = connection.createChannel()) {

            ((Recoverable) connection)
                    .addRecoveryListener(logRecovery("connection"));
            ((Recoverable) channel)
                    .addRecoveryListener(logRecovery("channel"));

            connection.addShutdownListener(signal ->
                    System.err.println("connection shutdown: "
                            + signal.getMessage()));

            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);
            channel.basicQos(10);

            DeliverCallback onMessage = (consumerTag, delivery) -> {
                long tag = delivery.getEnvelope().getDeliveryTag();
                String body = new String(
                        delivery.getBody(), StandardCharsets.UTF_8);
                System.out.printf(
                        "consumer=%s tag=%d redelivered=%s message=%s%n",
                        consumerTag, tag,
                        delivery.getEnvelope().isRedeliver(), body);

                // In production: validate and persist business updates idempotently.
                // ACK after processing completes.
                channel.basicAck(tag, false);
            };

            CancelCallback onCancel = consumerTag ->
                    System.err.println(
                            "Broker cancelled consumer: " + consumerTag);

            String consumerTag = channel.basicConsume(
                    QUEUE, false, onMessage, onCancel);
            System.out.println("Subscribed: " + consumerTag);
            System.out.println("Restart RabbitMQ to observe recovery.");
            System.out.println("Press Enter to exit.");
            System.in.read();
        }
    }
}
```

**Meaning of the example:**

- `((Recoverable) connection).addRecoveryListener(...)` observes connection recovery; `Recoverable` is also available on channels in recovery mode.
- `RecoveryListener.handleRecoveryStarted(...)` signals start; `handleRecovery(...)` signals recovery completion for the corresponding object.
- `ShutdownListener` reveals connection-loss events, though the listener itself **does not reopen the connection**.
- `exchangeDeclare`, `queueDeclare`, `queueBind`, and `basicConsume` are all tracked so topology recovery can recreate them when needed.
- `basicQos(10)`, consumers, and confirm mode (when enabled on an appropriate channel) are restored by the library's recovery mechanism.
- The application does not need to call `basicConsume` again inside `handleRecovery(...)` when automatic topology recovery is enabled.

**Limitations:** The example uses `System.in.read()` to keep the program alive in an interactive terminal. In non-interactive environments (services, background containers), replace this with proper application lifecycle management. When a connection drops mid-flight, `basicAck` may fail; callback exceptions must be monitored and messages not confirmed as ACKed by the broker may be redelivered. Use idempotency in real processing.

## 6. Producer with Publisher Confirms: Recovery Does Not Protect Messages

To send test messages to the consumer above, use an independent producer program:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public class RecoveryPublishDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.confirmSelect();
            String body = "order-101-created";
            channel.basicPublish(
                    "demo.recovery.events",
                    "orders.created",
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    body.getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Broker confirmed: " + body);
        }
    }
}
```

Run the sender after the consumer has created the topology. This is a simple demo showing publisher confirms; production also needs handling for `mandatory return`/unroutable messages, broker NACKs, and unconfirmed messages during network outages.

When a connection drops, three cases arise:

| Publish Timing | Possible State | What the Application Must Do |
|---|---|---|
| Before client detects network loss | Publish command may have written to socket, yet broker may not have received it | Track publisher confirms; without a confirm, the outcome is **uncertain** |
| During recovery | Publish operations may throw exceptions | Keep messages in an application-managed queue/outbox and resend when ready |
| After recovery finishes | Can continue publishing on the recovered channel | Verify confirm mode remains active; continue tracking unconfirmed publishes |

**The Java Client does not maintain a reliable buffer to replay all failed publishes automatically.** If the broker received a message yet the confirm was lost, a retry can create a **duplicate message**. For critical data streams, combine:

1. **Publisher confirms** to know whether the broker acknowledged the publish.
2. **Consistent message ID / idempotency key** across retries.
3. **Outbox or durable send queue** on the application side if messages cannot be lost.
4. **Idempotent consumers** to handle safely when a message is sent or delivered multiple times.

Do not confuse publisher confirms (broker received publish) with consumer acknowledgements (consumer processed delivery).

## 7. Manual ACK and Delivery Tags After Reconnect

Suppose a consumer receives message M with `deliveryTag=42`, writes to the database, and loses network before the broker receives `basicAck(42, false)`. Once the connection recovers, the broker can **redeliver** M to a consumer because the broker never received completion acknowledgement.

```mermaid
sequenceDiagram
    participant C as Java Consumer
    participant B as RabbitMQ
    participant D as Database
    B->>C: Deliver M (tag 42)
    C->>D: Write order state
    D-->>C: Succeeded
    Note over C,B: Disconnect before ACK
    C--xB: basicAck(42) never reaches broker
    Note over C,B: Connection + topology recovery
    B->>C: Redeliver M (new tag)
    C->>D: Check idempotency key
    D-->>C: Already processed, skip side effect
    C->>B: basicAck(new tag)
```

**Delivery tags are scoped per channel**, and the broker resets the counter when a new channel opens after reconnect. The Java Client remaps delivery tags so values seen by the application continue increasing across recoveries. When the application calls `basicAck`, `basicNack`, or `basicReject`, the library translates the tag to the corresponding value on the new channel.

For **old delivery tags** from before recovery, the client avoids sending invalid ACKs to the broker. This protects the channel from protocol errors, but **does not** mean the old delivery was confirmed as processed. Designs must tolerate message redelivery.

Example business-layer deduplication pattern:

```text
BEGIN TRANSACTION
  IF event_id is not yet in processed_event table:
      UPDATE order_state for event_id
      INSERT event_id into processed_event (with UNIQUE constraint)
  ELSE:
      Skip repeating side effect
COMMIT
basicAck(deliveryTag, false)
```

If commit succeeds but ACK fails, redelivery sees the stored event ID and can ACK without executing the business logic a second time. Choosing database transactions, outboxes, and separating side effects depends on system requirements; recovery does not replace this design.

## 8. Initial Connection Failures Require Explicit Retries

Automatic recovery protects a connection **only after it has been created successfully**. If RabbitMQ is not running yet when the application starts and `newConnection()` fails, the Java Client **does not** run a background recovery loop for a connection that does not yet exist.

You can use a startup retry loop:

```java
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.io.IOException;
import java.util.concurrent.TimeoutException;

public class StartupConnectionRetry {
    private static Connection connectWithRetry(ConnectionFactory factory)
            throws IOException, TimeoutException, InterruptedException {
        for (int attempt = 1; attempt <= 8; attempt++) {
            try {
                return factory.newConnection("orders-service");
            } catch (IOException | TimeoutException error) {
                if (attempt == 8) {
                    throw error;
                }

                long backoffMs = Math.min(1_000L * attempt, 5_000L);
                System.err.printf(
                        "Connection attempt %d failed; retry in %d ms: %s%n",
                        attempt, backoffMs, error.getMessage());
                Thread.sleep(backoffMs);
            }
        }
        throw new IllegalStateException("Unreachable");
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);

        try (Connection connection = connectWithRetry(factory)) {
            System.out.println("First connection established");
            // Next, the application creates channels and consumers.
        }
    }
}
```

The retry loop above is capped at 8 attempts to avoid hanging startup indefinitely in the demo. In production, retry counts, backoff, jitter, and readiness/liveness behavior must fit the deployment platform. Avoid retrying authentication or permission errors forever without a mechanism to fix configuration.

**Clear boundary:** once `connectWithRetry()` returns a valid `Connection`, the Java Client's automatic recovery takes over for subsequent supported network interruptions.

## 9. Multiple RabbitMQ Nodes, Topology Cache, and Library Limits

### Using Multiple Endpoints

When running a RabbitMQ cluster, you can specify a list of brokers:

```java
import com.rabbitmq.client.Address;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

ConnectionFactory factory = new ConnectionFactory();
factory.setAutomaticRecoveryEnabled(true);
factory.setTopologyRecoveryEnabled(true);
factory.setNetworkRecoveryInterval(5_000);

Address[] nodes = {
        new Address("rmq-1.internal", 5672),
        new Address("rmq-2.internal", 5672),
        new Address("rmq-3.internal", 5672)
};
Connection connection = factory.newConnection(nodes);
```

Hostnames in the example are placeholders; replace them with real DNS names. The client can try multiple endpoints and switch nodes during recovery. However, **switching nodes does not guarantee a queue still holds data**: durability and availability depend on queue type, storage policy, and replication status (e.g., quorum queues). Separate connection failover from broker data durability.

### Cache Can Drift from Actual Topology

| Situation | Consequence |
|---|---|
| Another application deletes a queue on a different connection | The current connection's cache may be unaware of the deletion |
| A queue with `x-expires` expires when unused | Broker removes it, yet cache does not necessarily receive full notification |
| Exchange/queue is `auto-delete` or `exclusive` | Broker cleanup timing can race with recovery |
| Connection never declared the exchange/queue | Topology recovery on that connection does not necessarily know to recreate it |
| Application re-registers consumers while auto topology recovery runs | Can create duplicate registrations and consumer tag errors |
| Opening a channel solely to declare topology and explicitly closing it | Closed channels are not recovered; topology tied to that channel should not be assumed recoverable |

Especially for queues with dynamic lifecycles, carefully manage `queueDelete`, `exchangeDelete`, `queueUnbind`, and `exchangeUnbind` so the cache does not retain stale definitions. Changes performed on other connections may not appear in the current connection's cache.

### Avoid Recovering Consumers Twice

When topology recovery is enabled, the client **automatically re-registers** tracked consumers. Do not add code calling `basicConsume()` inside `RecoveryListener.handleRecovery(...)` without explicit reason and duplicate protection. Registering duplicate consumer tags on a connection can cause protocol errors, closing the connection and triggering a recovery loop.

If an application wants to **manage topology manually** with its own mechanism, it can configure:

```java
ConnectionFactory factory = new ConnectionFactory();
factory.setAutomaticRecoveryEnabled(true);
factory.setTopologyRecoveryEnabled(false);
```

In this mode, after connection and channels recover, **the application is responsible** for checking/restoring exchanges, queues, bindings, and consumers per its own plan. Only disable topology recovery once you have designed and thoroughly tested this manual flow.

### Spring AMQP and Listener Lifecycle

Spring AMQP/Spring Boot typically provides its own connection factory, listener containers, and consumer recovery mechanisms. When using `@RabbitListener`, follow Spring AMQP's lifecycle guidance; do not attach a separate Java Client recovery loop and manually re-invoke listeners. This lesson focuses on the **direct Java Client**, where you manage `ConnectionFactory`, `Connection`, and `Channel`.

## 10. Hands-On Lab: Restart Broker and Observe Recovery

This experiment uses a local RabbitMQ container in Docker; requires Java/Maven and container permissions.

**Step 1 — Start the broker** (omit `--rm` so you can stop and restart the same container):

```bash
docker run -d --name rabbitmq-recovery-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

**Step 2 — Run the Java consumer** `RecoveryConsumerDemo` from section 5. Observe the `Subscribed: ...` line. Open Management at `http://localhost:15672` to verify exchange `demo.recovery.events`, queue `demo.recovery.orders`, binding `orders.created`, and the registered consumer.

**Step 3 — Publish the first message** using `RecoveryPublishDemo` from section 6. The consumer prints the message and ACKs it; do not restart the Java application itself.

**Step 4 — Simulate broker interruption:**

```bash
docker stop rabbitmq-recovery-lab
```

Observe `ShutdownListener` and `RecoveryListener.handleRecoveryStarted` in the logs. Once the client detects the broken connection, it begins attempting to reconnect. Exact log timing depends on heartbeat, socket timeout, and network timing—not necessarily exactly 5 seconds from running stop.

**Step 5 — Restart the same container:**

```bash
docker start rabbitmq-recovery-lab
```

When the broker comes back online, the client reconnects and restores the channel and consumer. In Management, verify the consumer exists and the queue is declared properly; run `RecoveryPublishDemo` again to confirm the Java consumer still receives messages **without restarting the JVM**.

**Step 6 — Test a non-auto-recoverable error:** in an isolated test environment, redeclare an existing queue with incompatible attributes. Observe `PRECONDITION_FAILED` and the channel closing. This declaration error is completely different from TCP loss; automatic connection recovery does not fix it.

**Step 7 — Test duplicate processing:** create a handler that records message IDs in a database or test dataset. Slow down the handler before ACK, stop the broker mid-processing, then recover. Observe redelivery and verify the handler avoids repeating side effects. Use a test environment only; never touch live business queues.

> If another RabbitMQ container is already running on port 5672 or 15672, use that broker or adjust port mappings and client settings accordingly. Only perform node restarts on demo environments.

## 11. Observability and Operations

Automatic recovery is only useful when accompanied by indicators confirming the application is genuinely ready to process. Monitor:

- **Connection state:** open connections, disconnect and recovery timestamps, total recovery count, recovery duration.
- **Channel state:** channels closed due to protocol errors, restored prefetch/confirm modes, exception handlers.
- **Consumer state:** expected consumer count per queue, delivery/ACK rate, `Ready`, `Unacked`, redelivered message count.
- **Publisher state:** published messages, confirms/NACKs, unconfirmed count at disconnect, outbox backlog waiting to resend.
- **Broker state:** memory/disk alarms, blocked connections, quorum queue health, node up/down status, inter-node networking.
- **Business state:** duplicate processing rate, oldest message age, processing SLA, incomplete orders.

You can use `RecoveryListener` to emit metrics and lifecycle events. Avoid relying on a single `connection.isOpen()` check to determine readiness: an open connection does not guarantee consumers have re-registered successfully or required queues exist.

If customizing the exception handler via `ConnectionFactory#setExceptionHandler(...)`, ensure exceptions inside callbacks/recovery reach logs and metrics. An exception handler aids observability; by itself, it does not make business errors safe.

## 12. Common Errors and Causes

| Symptom | Possible Cause | Action |
|---|---|---|
| Starting app while broker is down causes immediate crash | Initial `newConnection()` failed; recovery has no object to recover yet | Implement bounded startup retries with backoff |
| Recovery enabled yet consumer stops receiving | Topology recovery disabled, consumer uncached, or topology recovery failed | Check `setTopologyRecoveryEnabled`, recovery logs, consumer count |
| Channel closes with `PRECONDITION_FAILED` and never recovers | Channel-level declaration/protocol error | Fix queue type, durable, arguments, vhost permissions; open a new channel |
| Logs repeatedly show connect then close | App manually re-subscribes duplicate consumers; incompatible token/permissions or topology | Remove manual subscribe from recovery listener; check consumer tags and broker logs |
| Producer loses messages during outage | Missing outbox/buffer and publisher confirms | Use publisher confirms + outbox + controlled retries |
| After restart, some messages processed twice | ACK did not reach broker; message redelivered | Design idempotent consumers and persist business state |
| Queue unexpectedly redeclared | Stale topology cache from TTL/auto-delete or actions on another connection | Manage lifecycle/delete calls, or manage topology explicitly |
| Connection returns yet queue data is gone | Connection recovered, but broker data/topology differs from before | Check durable queues, replicas, nodes, and vhosts |
| Recovery retries too aggressively | `setNetworkRecoveryInterval` too low or many instances reconnecting together | Use sensible interval/backoff; monitor reconnect storms |
| No recovery logs when app calls `connection.close()` | Intentional close does not trigger recovery | Expected behavior; open a new connection when needed |
| Topology-declaring channel was closed before incident | Closed channels are not recovered | Keep topology-managing channel open or centralize topology management |

## 13. Self-Check Questions

1. With `ConnectionFactory#setAutomaticRecoveryEnabled(true)` and `setTopologyRecoveryEnabled(true)`, what is the recovery order for connections, channels, exchanges, queues, bindings, and consumers?
2. Why are initial `newConnection()` failures not handled by automatic recovery?
3. What step does changing `setNetworkRecoveryInterval(5_000)` to `10_000` affect? Does it increase heartbeat accordingly?
4. Why might a consumer reprocess a message even though the connection recovered successfully?
5. Why should you avoid calling `basicConsume()` inside `handleRecovery()` when topology recovery is enabled?
6. Why does `PRECONDITION_FAILED` usually not trigger connection recovery?
7. With two separate connections, A declares a queue and B deletes it. Is A's topology cache guaranteed to know about the deletion?
8. If a producer writes successfully to the socket yet loses connection before publisher confirm, can the application be sure the broker received the message?

**Answer hints:** (1) reconnect → restore channels/settings → exchanges → queues → bindings → consumers; (2) no valid connection exists yet to recover; (3) changes reconnection attempt interval, does not directly alter heartbeat; (4) ACK never reached broker; (5) risks duplicate subscriptions and protocol errors; (6) it is a channel-level semantic error; (7) no; (8) cannot be sure without confirmation or an appropriate reconciliation mechanism.

## 14. Conclusion

Automatic recovery in the RabbitMQ Java Client restores network connections, channels, and—with topology recovery enabled—client-tracked declarations and consumers. It helps Java applications tolerate typical connection disruptions without manually rebuilding the entire lifecycle.

To operate reliably, remember four limitations: **initial connection failures require explicit retries; protocol-closed channels do not self-heal; producers can lose unconfirmed messages; consumers can receive unacknowledged messages again.** Combining topology recovery with publisher confirms, idempotency, resource lifecycle management, recovery monitoring, and broker-restart testing ensures a safe deployment.

## References

- [RabbitMQ — Java Client API Guide, Automatic Recovery From Network Failures](https://www.rabbitmq.com/client-libraries/java-api-guide#automatic-recovery-from-network-failures): recovery order, triggers, listeners, and limitations.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): connection failure scenarios, acknowledgements, and publisher confirms.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publish confirmation, failures, and producer design.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual ACK, redelivery, and publisher confirmation semantics.
- [RabbitMQ Java Client API — Recoverable](https://javadoc.io/doc/com.rabbitmq/amqp-client/5.27.0/com/rabbitmq/client/Recoverable.html): `addRecoveryListener` interface.
- [RabbitMQ Java Client API — RecoveryListener](https://javadoc.io/doc/com.rabbitmq/amqp-client/5.27.0/com/rabbitmq/client/RecoveryListener.html): `handleRecoveryStarted` and `handleRecovery`.
