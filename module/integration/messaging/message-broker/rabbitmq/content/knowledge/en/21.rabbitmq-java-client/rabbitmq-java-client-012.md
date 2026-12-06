# Consumer Recovery with Broker-Named Queues

## Lesson Objectives

After completing this lesson, you will be able to:

1. Declare a **server-named queue** in the RabbitMQ Java Client and distinguish **queue name**, **consumer tag**, and **routing key**.
2. Explain the lifecycle of `exclusive`, `auto-delete` queues when a connection drops and reconnects.
3. Understand the sequence **automatic connection recovery → topology recovery → consumer recovery** and how the Java Client handles the new queue name.
4. Write a Java consumer that recovers from network failures without duplicating queues/consumers inside callbacks.
5. Recognize the limits of automatic recovery, choose durable queues for business workflows that cannot lose messages, and test failover properly.

In the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module, exchanges, queues, bindings, routing, and consumer acknowledgements help build asynchronous messaging flows in Java/Spring AMQP. This lesson addresses a specific scenario in the **RabbitMQ Java Client**: a consumer subscribes to a **broker-generated queue name**, and then the connection drops. After recovery, the new queue may get a different name, yet the subscription must continue receiving messages via the corresponding binding.

## 1. What Is a Server-Named Queue?

Instead of asking RabbitMQ to declare a fixed name like `orders.audit.q`, the application passes an **empty string** when creating the queue. The broker generates a unique name (such as `amq.gen-...`) and returns it in `queue.declare-ok`:

~~~java
// Shorthand: RabbitMQ Java Client creates a non-durable, exclusive, auto-delete queue.
String queueName = channel.queueDeclare().getQueue();
System.out.println("Broker-generated name: " + queueName);
~~~

The equivalent explicit form:

~~~java
String queueName = channel.queueDeclare(
    "",     // ask broker to generate name
    false,  // durable
    true,   // exclusive
    true,   // autoDelete
    null    // arguments
).getQueue();
~~~

If you want the broker to generate a name while choosing different attributes, also pass `""` as the name argument and configure the remaining arguments. However, for a **temporary queue dedicated to one consumer instance**, non-durable, exclusive, and auto-delete is the typical configuration.

| Concept | Meaning | Example |
| --- | --- | --- |
| Queue name | Identifier of the message-holding resource; assigned by broker when declared empty | `amq.gen-X7...` |
| Exchange name | Identifier of the publish target performing routing, usually stable | `events.fanout` |
| Routing key | Key used by the exchange to decide routing into queues; can be `""` for fanout | `orders.created` |
| Consumer tag | Identifier of a subscription on a channel, used in `basicCancel`; **not** the queue name | `amq.ctag-...` |

Broker-named queues can be used to receive temporary updates for an application session, per-instance fanout subscriptions, or reply queues in RPC. Such names are typically **meaningful only within the lifetime of the current connection**; do not store them as static configuration for other applications.

### Temporary Queue Lifecycle

With `exclusive=true`, only the declaring connection can use that queue. When the connection closes or the broker determines the connection is lost, the queue is deleted. `autoDelete=true` also causes a queue that has had consumers to be deleted once the last consumer unsubscribes/disappears. **Auto-delete applies only after the queue has had at least one consumer**; a queue that has never had a consumer is not deleted simply for being unsubscribed.

An exclusive queue is a **classic queue** tied to the connection; do not use quorum or stream types for exclusive queues. For workloads requiring long-term message retention and sharing across multiple consumers, design a **named, durable, non-exclusive** queue of the appropriate type.

### Why Let the Broker Assign the Name?

Suppose an application defines a fixed-name exclusive queue `audit-instance-1`. After a network outage, the old broker connection might **not yet have finished deleting** the queue when the new connection redeclares the same name. The delete and declare operations race; the new connection may hit `RESOURCE_LOCKED`, or the queue may be deleted right after declaration.

With a server-named queue, each new connection receives a different name: `amq.gen-old` is cleaned up independently of `amq.gen-new`. This avoids **resource-name contention** when recovering temporary queues.

## 2. What Happens When a Consumer Disconnects?

Suppose a Java instance created queue `amq.gen-OLD`, bound it to exchange `events.fanout`, and registered a consumer:

~~~mermaid
sequenceDiagram
    participant App as Java Client
    participant Broker as RabbitMQ
    App->>Broker: queue.declare(name="")
    Broker-->>App: queue.declare-ok(name=amq.gen-OLD)
    App->>Broker: queue.bind(amq.gen-OLD, events.fanout)
    App->>Broker: basic.consume(amq.gen-OLD)
    Broker-->>App: Deliver events
    Note over App,Broker: TCP connection interrupted
    Broker-->>Broker: Delete old exclusive queue on connection loss
    App->>Broker: Reconnect, reopen channel
    App->>Broker: Topology recovery: queue.declare(name="")
    Broker-->>App: queue.declare-ok(name=amq.gen-NEW)
    App->>Broker: Auto-restore binding to amq.gen-NEW
    App->>Broker: Auto-restore consumer on amq.gen-NEW
    Broker-->>App: Deliver new events
~~~

Steps executed by the Java Client **when automatic recovery and topology recovery are enabled**:

1. Detect an I/O error, socket read timeout, or missed heartbeat on an **active connection**.
2. Wait the recovery interval (typically 5 seconds by default) and attempt to reconnect; continue retrying if the broker is not ready yet.
3. Restore channels and channel settings such as `basic.qos`, confirm mode, or transaction mode if enabled.
4. Restore topology in order: **exchanges → queues → bindings → consumers**.
5. For a queue originally declared with an empty name, the broker assigns a new name. The Java Client updates its **internal topology cache**, switches recorded bindings and consumers from the old name to the new name, and re-registers them.
6. The consumer resumes receiving messages routed to the new queue.

Key point: **the client can restore the subscription automatically without the application calling `queueDeclare`, `queueBind`, or `basicConsume` again** inside recovery callbacks. The Java Client maintains a per-connection cache tracking declarations made on that connection.

### What Is Recovered and What Is Not

| Component | After Reconnecting |
| --- | --- |
| TCP connection and channel | Java Client attempts to create replacement live connections and channels; application `Connection`/`Channel` objects are recovery-aware wrappers. |
| Declared exchanges | Redeclared from the client's topology cache, except built-in default exchanges. |
| Server-named queue | Recreated with a **new name** and recorded attributes. |
| Queue ↔ exchange bindings | Recreated pointing to the new queue name. |
| Registered consumer | Re-registered once the queue and bindings are ready. |
| Local Java variable `queueName` | **Does not change automatically**: the assigned `String` still holds the name from the initial declaration. |
| Messages sitting in the old exclusive queue | **Not transferred** to the new queue; unprocessed messages on the old queue can be lost when it is deleted. |
| In-flight consumer deliveries | May be interrupted, lose their ack before reaching the broker, or redeliver on recovery; business logic must handle this. |

**Do not confuse topology recovery with data recovery.** A temporary queue holds data for one session. When that session drops, creating a new queue automatically **does not guarantee** the application will read events published during the downtime.

## 3. Complete Java Example: Self-Recovering Consumer

### 3.1. Prerequisites

Requires RabbitMQ running AMQP 0-9-1 at `localhost:5672`, JDK 17+, and the Java Client library:

~~~xml
<!-- Example Maven dependency; verify version compatibility with broker/JDK. -->
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.28.0</version>
</dependency>
~~~

The example uses a stable fanout exchange `events.recovery.demo`. Publishers need to know only this exchange; each consumer instance receives its own broker-named queue. For easy inspection, use a lab vhost and an account with `configure`, `read`, and `write` permissions. The default `guest` account is suitable only for local practice connections.

### 3.2. Java Consumer

Create `ServerNamedQueueConsumer.java`:

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DefaultConsumer;
import com.rabbitmq.client.Envelope;
import com.rabbitmq.client.Recoverable;
import com.rabbitmq.client.RecoveryListener;
import com.rabbitmq.client.ShutdownSignalException;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

public class ServerNamedQueueConsumer {
    private static final String EXCHANGE = "events.recovery.demo";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        // These settings are also enabled by default in modern Java Clients.
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5_000);
        factory.setRequestedHeartbeat(15);

        // Keep connection and channel open for the consumer's lifetime.
        try (Connection connection =
                 factory.newConnection("server-named-queue-consumer");
             Channel channel = connection.createChannel()) {

            // Callback only logs status; does not manually redeclare topology.
            ((Recoverable) connection).addRecoveryListener(
                new RecoveryListener() {
                    @Override
                    public void handleRecoveryStarted(Recoverable recoverable) {
                        System.out.println("Starting connection recovery...");
                    }

                    @Override
                    public void handleRecovery(Recoverable recoverable) {
                        System.out.println(
                            "Connection recovered and topology recovery completed");
                    }
                }
            );

            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.FANOUT, true
            );

            // No-arg queueDeclare(): broker-generated name,
            // durable=false, exclusive=true, autoDelete=true.
            String firstQueueName = channel.queueDeclare().getQueue();
            channel.queueBind(firstQueueName, EXCHANGE, "");
            channel.basicQos(20);

            System.out.println(
                "Initial queue name = " + firstQueueName
            );

            AtomicReference<String> activeConsumerTag =
                new AtomicReference<>();

            DefaultConsumer consumer = new DefaultConsumer(channel) {
                @Override
                public void handleConsumeOk(String consumerTag) {
                    // May be invoked again when consumer is re-registered.
                    activeConsumerTag.set(consumerTag);
                    System.out.println(
                        "Consumer active: " + consumerTag
                    );
                }

                @Override
                public void handleDelivery(
                        String consumerTag,
                        Envelope envelope,
                        AMQP.BasicProperties properties,
                        byte[] body) throws IOException {

                    String event = new String(
                        body, StandardCharsets.UTF_8
                    );

                    // Demo: printing event represents business processing.
                    System.out.println("Received: " + event);
                    // Ack after processing succeeds.
                    getChannel().basicAck(
                        envelope.getDeliveryTag(), false
                    );
                }

                @Override
                public void handleCancel(String consumerTag) {
                    System.err.println(
                        "Broker cancelled consumer: " + consumerTag
                    );
                }

                @Override
                public void handleShutdownSignal(
                        String consumerTag, ShutdownSignalException signal) {
                    System.err.println(
                        "Consumer interrupted: " + signal.getMessage()
                    );
                }
            };

            channel.basicConsume(
                firstQueueName,
                false, // autoAck=false; manual acknowledgement
                consumer
            );

            System.out.println(
                "Consumer ready. Press ENTER to exit."
            );
            System.in.read();
        }
    }
}
~~~

**Points to note:**

- `channel.queueDeclare()` invokes the no-argument method so the broker assigns the name. Overloads with a fixed name cause recovery to keep reusing that fixed name and hit temporary-queue lifecycle races.
- `channel.queueBind(firstQueueName, EXCHANGE, "")` and `channel.basicConsume(firstQueueName, ...)` are recorded in the topology cache for recovery. During recovery, the Java Client automatically updates internal references to the new queue name.
- `firstQueueName` is a **snapshot at initial queue creation**; after recovery this value is not overwritten. Code uses it only during initial binding/consumer declaration—never later to call `queueDelete`/`queueBind` or pass to publishers.
- `handleRecoveryStarted` and `handleRecovery` only log. **Do not** call `queueDeclare`/`basicConsume` here; doing so can create multiple subscriptions, race conditions, or duplicate consumer tag errors.
- `handleConsumeOk` observes the **currently active consumer tag** across re-registrations. Consumer tags can also change after recovery, so never hardcode them into long-term configuration.
- `basicQos(20)` and manual ack limit in-flight messages. When connectivity drops between delivery and ack, redelivery can still occur or unprocessed messages can be lost when the old exclusive queue is deleted.
- When the user presses ENTER, `try-with-resources` closes channel/connection intentionally; **automatic recovery does not run** after this close.

### 3.3. Independent Publisher for Testing

Create `PublishRecoveryEvent.java` to send messages to the **stable exchange** without needing to know the temporary queue name:

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.time.Instant;

public class PublishRecoveryEvent {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            String exchange = "events.recovery.demo";
            channel.exchangeDeclare(
                exchange, BuiltinExchangeType.FANOUT, true
            );
            channel.confirmSelect();

            String event = "OrderCreated at " + Instant.now();
            channel.basicPublish(
                exchange, "",
                null,
                event.getBytes(StandardCharsets.UTF_8)
            );
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Published: " + event);
        }
    }
}
~~~

Start the consumer first, then run the publisher in another terminal. The consumer console will print `Received: OrderCreated at ...`.

This is a **temporary fanout** scenario. If you send messages when no consumer/queue is bound, the publisher may still receive a confirm, yet the event may **not be stored in any queue**. A publisher confirm verifies the broker processed the publish, not that a consumer will receive it. If missing events are unacceptable, use durable queues or another storage/replay mechanism.

## 4. Failure and Recovery Scenarios Over Time

~~~mermaid
flowchart TD
    A["Consumer opens connection"] --> B["Declare server-named queue<br/>amq.gen-OLD"]
    B --> C["Bind exchange and basicConsume"]
    C --> D{"Connection dropped?"}
    D -->|No| E["Continue receiving messages"]
    D -->|Yes| F["Broker cleans up old exclusive queue"]
    F --> G["Java Client auto-reconnects and restores channel"]
    G --> H["Re-declare queue with new name<br/>amq.gen-NEW"]
    H --> I["Update binding and consumer in topology cache"]
    I --> J["basicConsume restored"]
    J --> E
~~~

| Scenario | Expected Outcome |
| --- | --- |
| Temporary connection outage, broker stays up | Java Client retries, declares a new queue, restores bindings and consumers if topology cache is valid. |
| Broker restart causes exclusive queue to vanish | Client creates a new temporary queue; unprocessed messages from the old queue are not preserved. |
| Queue manually deleted while connection stays healthy | Broker may cancel the consumer; **does not by default** trigger automatic connection recovery. |
| Initial connection fails on first attempt | `factory.newConnection()` throws an exception; automatic recovery **does not replace** application startup retries. |
| Application calls `connection.close()`/`channel.close()` | Intentional close; no automatic recovery for closed connections. |
| Invalid queue/consumer operation makes broker close channel | Channel errors like `NOT_FOUND` or `PRECONDITION_FAILED` do not automatically trigger connection recovery. |
| TCP stays open yet packet routing drops briefly | Recovery begins only when the client **detects** I/O/heartbeat/timeout failure; a detection gap exists beforehand. |

### Errors Caused by Using the Old Queue Name

A common bug is saving the initial name and reusing it after the connection recovers:

~~~java
String initialName = channel.queueDeclare().getQueue();
channel.queueBind(initialName, "events.recovery.demo", "");
channel.basicConsume(initialName, false, consumer);

// After disconnect and recovery, the new queue may have a different name.
// DO NOT assume initialName still refers to the active queue:
// channel.queueDelete(initialName);
// channel.basicConsume(initialName, false, consumer);
~~~

Operating on `initialName` after that queue was deleted can throw `NOT_FOUND`; worse, adding another consumer inside a recovery callback can cause duplicate subscriptions or protocol exceptions.

**Proper design:** publishers send to a **stable exchange/routing key**; consumers let the Java Client manage the temporary queue name in the topology cache. If an application must expose a queue name as a **public address** (such as `replyTo` in RPC), it must have a strategy to refresh the address after recovery. Do not assume the Java variable `String initialName` updates itself to the new queue name.

### What If You Really Need to Know the Queue Name After Recovery?

The Java Client's public topology recovery API is designed to restore **registered subscriptions**, not to give applications a self-updating `String` variable. Some classes in `com.rabbitmq.client.impl.recovery` have listeners for renamed queues, but they are marked **non-public API** and are unsuitable as a stable foundation for business logic.

Better alternatives:

1. **Do not need the new name:** publish to a stable exchange and let the client recover bindings/consumers; this is the choice in the example above.
2. **Need a stable destination:** use a named durable (non-exclusive) queue for shared consumers or data retention guarantees.
3. **Need a temporary reply queue for RPC:** use `amq.rabbitmq.reply-to` (RabbitMQ Direct Reply-to) where appropriate, or implement a request/reply lifecycle that re-establishes and issues fresh `replyTo` values after reconnect instead of reusing old `replyTo` names.
4. **Need explicit control over temporary names:** redesign lifecycle under application-managed topology with clear recovery ownership, avoiding enabling automatic topology recovery simultaneously for the same resources.

## 5. Limits of Automatic Recovery

### 5.1. Automatic Recovery Does Not Fix Every Failure

Java Client 4.0+ enables automatic connection recovery by default along with topology recovery. Unexpected connection drops (I/O/heartbeat failures) trigger recovery attempts. However:

- **Does not** retry a failed initial connection creation. Startup retries/backoff are needed at service startup.
- **Does not** reopen application-closed channels, or channels closed by the broker due to AMQP semantic errors.
- **Does not** retain messages belonging to a deleted exclusive queue.
- **Does not** recreate resources validly deleted/cancelled by the application: the topology cache updates based on client actions; actions on other connections or queue TTLs can leave the cache out of sync with reality.
- **Does not** finish business tasks already running inside callbacks; idempotency and external state tracking are required where needed.

### 5.2. Recovery with Manual Acknowledgement

AMQP delivery tags are scoped to **one channel**. After reconnect, the broker assigns new delivery tags. The Java Client remaps/drops stale ACKs to reduce protocol errors from stale delivery tags, yet that **does not guarantee exactly-once**.

For example, a consumer saves data to a database but loses network before the broker receives `basicAck`. With a **durable queue**, the message can be redelivered, so the handler must be idempotent (e.g., unique constraint on `eventId`). With an **exclusive temporary queue**, the old queue is usually deleted on disconnect, so unacknowledged messages may be lost instead of redelivered on the new queue.

Never use a temporary queue as the durable store for events that must be processed. That is a **data-model choice**, not something solvable by increasing the network recovery interval.

### 5.3. Do Not Manually Recover a Second Time

Do not write code like this in `RecoveryListener` when topology recovery is enabled:

~~~java
@Override
public void handleRecovery(Recoverable source) {
    // WRONG for consumers managed by the Java Client:
    // channel.queueDeclare();
    // channel.queueBind(...);
    // channel.basicConsume(...);
}
~~~

These operations can race with the recovering topology cache, creating duplicate consumers/bindings or duplicate consumer tags. A recovery listener is suitable for logging, measuring downtime, and emitting status signals to monitoring; do not redeclare resources already managed by the Java Client.

Keep **topology-declaring channels** open throughout the application's lifecycle. If you declare queues/bindings on a channel and then close it to "clean up resources", the Java Client will be unable to recover topology associated with that closed channel on subsequent recoveries.

### 5.4. Controlling Retries, Timeouts, and Shutdown

- Configure `factory.setNetworkRecoveryInterval(5_000)` or a `RecoveryDelayHandler` when backoff is needed; do not set the interval too short, which puts pressure on a restarting broker.
- Monitor `RecoveryListener`, topology recovery errors, and `ExceptionHandler` rather than checking `connection.isOpen()` at a single instant.
- Set heartbeats appropriate for your network environment and timeouts; network failure detection has latency and is never instantaneous.
- When the service stops normally, close channels and connections so exclusive queues get cleaned up. Never keep retrying after an operator intentionally stops the application.
- With a cluster, supply multiple broker endpoints or an appropriate load balancer so connections can reconnect to healthy nodes.

## 6. Choosing the Right Queue Model

| Requirement | Recommended Queue | What Happens When Consumer Loses Connection? |
| --- | --- | --- |
| Each instance receives broadcasts **only while online** | Server-named, non-durable, exclusive, auto-delete | New queue created and re-subscribed; accepts missing events during downtime. |
| Order/payment processing requiring message retention | Named durable quorum queue (or suitable durable type) | Queue exists independently of any single consumer instance; unacked messages can redeliver. |
| Multiple competing workers sharing jobs | Named durable non-exclusive queue | Workers consume from one queue, sharing load by capacity. |
| Short-lived RPC replies tolerating at-most-once replies | Direct Reply-to or temporary reply queue with re-setup flow | In-flight requests may time out; requires correlation IDs and timeouts. |
| Need to replay full event history | RabbitMQ Stream with appropriate offset/retention | Consumers read by offset; different mechanism from temporary queues. |

**Do not confuse no-arg `queueDeclare()` with an API that creates durable queues.** That overload defaults to non-durable, exclusive, auto-delete. Even when the client automatically restores subscriptions, data passing through a temporary queue lacks the retention guarantees of quorum queues or streams.

## 7. Hands-On Lab: Simulating Connection Loss

Run on a local RabbitMQ instance or **test** cluster; never disrupt a production broker.

1. Run `ServerNamedQueueConsumer` and note the `Initial queue name`. Run `PublishRecoveryEvent` a few times; observe the `Received` callback.
2. In the RabbitMQ Management UI, filter queues named `amq.gen-...` and inspect `exclusive`, `auto-delete`, consumer count, and binding from `events.recovery.demo`.
3. Introduce a connection interruption in the lab (e.g., restart the test RabbitMQ broker or temporarily block TCP); **keep the Java consumer process running**. Wait for the broker/client to detect the disconnect and print messages from `RecoveryListener`.
4. Restore the broker/network. Verify the client reconnects and recreates topology; in Management UI, locate the **new queue**, not necessarily the old name. Verify the new consumer and exchange binding.
5. Run `PublishRecoveryEvent` again; confirm the same Java consumer process prints `Received` again without any application code re-calling `basicConsume`.
6. Send test events while the consumer is offline. After the consumer recovers, compare received events; explain why a temporary queue does not hold data from the downtime window.
7. Stop the consumer with ENTER. Confirm that instance's exclusive queue disappears and no automatic recovery runs.

You can inspect via RabbitMQ CLI in test environments:

~~~bash
# List queue names, consumer counts, and flags
rabbitmqctl list_queues -p / name consumers exclusive auto_delete
~~~

**Completion criteria:** You can explain why the new queue changes name, describe how the Java Client updates bindings/consumers in its cache, write a consumer that avoids duplicate registration during recovery, and choose a durable queue when business logic must process every message.

## 8. Troubleshooting Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| After restart, `queueName` in app logs still shows old name | App saved the `String` from initial declaration | Understand it is a fixed local variable; publish to stable exchanges and do not pass the old variable to queue calls. |
| Client reconnects yet consumer receives no messages | Topology recovery off, declaring channel closed, binding not restored | Check both recovery flags, channel lifecycle, callbacks/`ExceptionHandler`, and Management UI. |
| Consumer created twice or connection loops recovery | App calls `basicConsume` inside recovery listener, or duplicate consumer tag | Let Java Client restore consumers from cache; do not re-subscribe manually. |
| `RESOURCE_LOCKED` error | Fixed-name exclusive queue still held by previous connection | Switch to server-named queues for temporary subscriptions; wait for broker cleanup. |
| `NOT_FOUND` on queue | Using `amq.gen-OLD` after old queue was deleted, or queue deleted externally | Avoid caching queue names as durable IDs; monitor server cancellation and topology recovery. |
| Temporary queue lost messages during downtime | Old exclusive queue deleted with connection | Use a named durable queue or RabbitMQ Stream if retention/replay is needed. |
| Does not auto-reconnect when startup fails | Automatic recovery applies only after an initial connection succeeds | Add startup retry/backoff for `newConnection()`. |
| Connection closed and did not recover | App called `close()`, or channel closed due to AMQP error | Expected behavior; inspect error type and open a new channel if appropriate. |
| After recovery an event is still processed twice | Old ACK never reached broker on durable queue, or publisher retried | Implement idempotency by event ID; do not expect recovery to guarantee exactly-once. |

### Self-Check Questions

1. How does `channel.queueDeclare().getQueue()` differ from `channel.queueDeclare("jobs.q", true, false, false, null)`?
2. Why should exclusive queues use broker-generated names when an application may reconnect?
3. In what order does the Java Client restore components, and why must bindings be restored before consumers?
4. After recovery, can `String firstQueueName` still be used to call `queueDelete`?
5. If a consumer is processing `OrderPaid` and the network drops before ACK, what can happen with a durable queue versus an exclusive queue?
6. Why should you not call `basicConsume` again inside `handleRecovery`?
7. If a service must not miss any event during 10 minutes offline, is a server-named exclusive queue design appropriate?

## References

- [RabbitMQ Java Client API Guide – Using Exchanges and Queues](https://www.rabbitmq.com/client-libraries/java-api-guide#using-exchanges-and-queues): `queueDeclare().getQueue()`, default attributes, and `basicConsume`.
- [RabbitMQ Java Client API Guide – Automatic Recovery From Network Failures](https://www.rabbitmq.com/client-libraries/java-api-guide#automatic-recovery-from-network-failures): connection/topology recovery steps, limitations, and `RecoveryListener`.
- [RabbitMQ Queues – Server-named Queues](https://www.rabbitmq.com/docs/queues#server-named-queues): empty name requirement, temporary queue lifecycle, and routing via exchanges.
- [RabbitMQ Queues – Avoid Temporary Queues with Well-Known Names](https://www.rabbitmq.com/docs/queues#avoid-temporary-queues-with-well-known-names): race conditions of auto-delete queues with fixed names.
- [RabbitMQ Consumers – Connection Recovery](https://www.rabbitmq.com/docs/consumers#connection-recovery): recovering consumers after queues and bindings are ready.
- [RabbitMQ Tutorials – Work Queues (Java)](https://www.rabbitmq.com/tutorials/tutorial-two-java): manual acknowledgements, delivery tags, and durable queues in work queues.

> **Key takeaway:** With server-named exclusive queues, **do not keep the old queue name as a fixed address after reconnect**. RabbitMQ may assign a new name, while the Java Client automatically restores recorded bindings and consumers in its topology cache. This capability ensures **continuing to receive new events**, not preserving messages inside a lost temporary queue.
