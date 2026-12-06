# Handling Connection Close, Channel Close, and Consumer Cancellation Notifications

> **Chapter:** Connections and Channels  
> **Topic:** Handling connection close, channel close, and consumer cancellation notifications  
> **Module Scope:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — building asynchronous messaging systems with RabbitMQ, connecting via Java/Spring AMQP, exchange–queue–binding routing, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, and system operations.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **connection shutdown**, **channel shutdown**, and **consumer cancellation** in AMQP 0-9-1/RabbitMQ; understand the impact scope and consequences of each event.
2. Register callbacks in the right places with the RabbitMQ Java Client: `ShutdownListener`, `Consumer.handleCancel(...)`, `Consumer.handleCancelOk(...)`, and `Consumer.handleShutdownSignal(...)`.
3. Inspect `ShutdownSignalException` to distinguish intentional closes, protocol errors, and connection failures; avoid mistaking a broker-canceled consumer for a full connection failure.
4. Build controlled recovery flows: create a new channel when a channel closes due to an error; let the library recover connections on network failures; reinitialize consumers when queues are restored and subscriptions were actually canceled.
5. Observe signals in the Management UI, logs, and CLI; assess risks of unacked messages, unresolved publisher confirms, and duplicate business operations.
6. Recognize how Spring AMQP manages lifecycle through connection factories, listener containers, and related events.

## 1. Why Handle These Notifications?

An asynchronous messaging system does not only need publishers to send and consumers to receive messages at startup. In practice, the broker can drop a connection due to network loss, an administrator can close a connection, a channel can close due to an invalid AMQP operation, or a consumer can be canceled by the broker when its queue is deleted.

If an application merely logs the error and continues using the stale object:

- Publishers may fail on subsequent `basicPublish` calls; unconfirmed publishes remain in an **unknown** outcome state.
- Consumers may silently stop receiving messages while the application remains running.
- Messages already delivered but unacked may be returned to the queue and **redelivered**.
- An unbounded reconnect/re-subscribe loop can cause overload, spawn thousands of channels, or flood logs.
- Rushing to ACK or replaying uncontrollably can cause message loss or duplicate business execution.

You must identify **the exact entity that closed or was canceled**, **who initiated it**, **the reason**, and **which client/framework layer owns recovery** before taking action.

## 2. Connection, Channel, and Consumer: Three Incident Scopes

```mermaid
flowchart TB
    A["Java Application"] --> C["Connection: one TCP/TLS connection"]
    C --> CH1["Channel #1\nPublisher"]
    C --> CH2["Channel #2\nConsumer A"]
    C --> CH3["Channel #3\nConsumer B"]
    CH1 --> X["Exchange"]
    CH2 --> Q1[("Queue A")]
    CH3 --> Q2[("Queue B")]
    N1["Connection closed"] -.->|"Affects every channel on the connection"| C
    N2["Channel #2 closed"] -.->|"Only channel #2 and its consumers"| CH2
    N3["Consumer A canceled"] -.->|"Subscription stops; channel may remain open"| Q1
```

| Event | Scope | Java-Side Signal | Typical Outcome |
|---|---|---|---|
| **Connection closed** | Connection and **all channels** on it | `Connection.addShutdownListener`; associated channels/consumers also receive shutdown | Transport lost; unacked deliveries may requeue; connection must be re-established/recovered. |
| **Single channel closed** | Channel and consumers on **that channel** | `Channel.addShutdownListener`; `Consumer.handleShutdownSignal` | Connection remains alive; other channels can keep working; closed channel cannot be reused. |
| **Consumer canceled by server** | One subscription, usually tied to a queue | `Consumer.handleCancel` | **Channel may remain open**; canceled consumer no longer automatically receives messages. |
| **Application requests consumer cancel** | Subscription identified by consumer tag | `basicCancel(consumerTag)` → `Consumer.handleCancelOk` | Intentional cancellation; do not automatically re-subscribe during a normal stop. |

**Distinction:** in documentation and logs, "shutdown" generally refers to connection/channel closure; "cancel" refers to **canceling a consumer subscription**. Both events may occur close together but are not synonymous. A closed connection triggers multiple channel shutdowns; a failed channel triggers consumer shutdowns; the broker canceling a single consumer **does not necessarily** close the channel.

### 2.1 Who Can Initiate It?

- **Application:** calls `connection.close()`, `channel.close()`, or `basicCancel(consumerTag)` during service shutdown, reconfiguration, or maintenance.
- **Broker:** sends `connection.close`/`channel.close` with a matching reply code upon detecting an error, limit breach, or administrative action.
- **Network/process:** TCP reset, firewall/proxy drops, missed heartbeats, node crashes, or restarts cause connection loss without completing the normal AMQP close sequence.
- **Broker consumer cancellation:** for example, when a queue is deleted while a consumer is subscribed; RabbitMQ can send a `basic.cancel` notification to clients that negotiated the `consumer_cancel_notify` capability.

Not every shutdown is an error requiring recovery. An intentional close during application shutdown is a normal flow.

## 3. Callback Map in the RabbitMQ Java Client

| Need | API / Callback | When Is It Triggered? | Primary Action |
|---|---|---|---|
| Know when connection closes | `connection.addShutdownListener(listener)` | Connection closed intentionally, by broker, or via transport loss | Log reason and update connectivity state; let recovery layer handle if applicable. |
| Know when channel closes | `channel.addShutdownListener(listener)` | Channel closed by application, protocol error, or connection closure | Determine whether it is a channel-only error; stop using that channel. |
| Know when consumer is canceled by broker | `Consumer.handleCancel(tag)` | Broker sends `basic.cancel` for the subscription | Log consumer tag/queue; schedule re-subscribe evaluation if not an intentional stop. |
| Know when client cancel request finishes | `Consumer.handleCancelOk(tag)` | Broker confirms client-sent `basic.cancel` | Finalize canceled subscription; release state. |
| Know when consumer stops due to channel/connection shutdown | `Consumer.handleShutdownSignal(tag, cause)` | Associated channel/connection closes | Do not treat as a routine broker cancel; inspect root shutdown cause. |
| Know when connection starts and completes auto-recovery | `RecoveryListener` on `Recoverable` | Automatic recovery enabled and a recoverable connection error occurs | Record state and wait for topology/consumer recovery; avoid creating duplicate subscriptions. |

The RabbitMQ Java Client provides `DefaultConsumer` to subclass and override the consumer methods above. If you use the `basicConsume` overload taking `DeliverCallback` and `CancelCallback`, you receive delivery and broker cancel callbacks, yet you should **still register shutdown listeners** on the connection/channel to observe closure causes as well.

### 3.1 What Information Does `ShutdownSignalException` Contain?

```java
connection.addShutdownListener(signal -> {
    System.out.println("Connection shutdown: " + signal);
    System.out.println("hard error: " + signal.isHardError());
    System.out.println("initiated by application: " + signal.isInitiatedByApplication());
    System.out.println("reason: " + signal.getReason());
});

channel.addShutdownListener(signal -> {
    System.out.println("Channel shutdown: " + signal);
    System.out.println("hard error: " + signal.isHardError());
    System.out.println("initiated by application: " + signal.isInitiatedByApplication());
    System.out.println("reason: " + signal.getReason());
});
```

| Property | Interpretation |
|---|---|
| `isHardError()` | Error/closure is at **connection** level (`true`) or **channel** level (`false`). *Hard* denotes **scope**, not business severity. |
| `isInitiatedByApplication()` | Indicates closure initiated by the application/client, distinguishing it from broker-initiated closure or connection loss. |
| `getReason()` | Protocol-level AMQP close method if present, such as `AMQP.Channel.Close` or `AMQP.Connection.Close`; some sudden network failures may **have no** broker close method. |
| `getCause()` / `toString()` | Underlying exception/descriptive string for investigation, such as I/O errors or related causes. |

If `getReason()` is `AMQP.Channel.Close` or `AMQP.Connection.Close`, you can read `replyCode` and `replyText`:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.ShutdownSignalException;

static void describeShutdown(ShutdownSignalException s) {
    System.out.println("hard=" + s.isHardError()
            + ", byApplication=" + s.isInitiatedByApplication());

    Object reason = s.getReason();
    if (reason instanceof AMQP.Channel.Close close) {
        System.out.println("channel reply=" + close.getReplyCode()
                + " / " + close.getReplyText());
    } else if (reason instanceof AMQP.Connection.Close close) {
        System.out.println("connection reply=" + close.getReplyCode()
                + " / " + close.getReplyText());
    } else {
        System.out.println("reason=" + reason);
    }
}
```

**Do not rely solely on the exception class.** `ShutdownSignalException` appears across many different situations; combine scope, initiator, reply code, and event context.

### 3.2 Common Reply Codes

| Reply Code | Common Name | Suggested Context | How to Handle |
|---|---|---|---|
| `404` | `NOT_FOUND` | `queue.declare-passive` on a missing queue, consuming a missing queue, or accessing a missing resource. | Fix topology/queue name; create a **new channel** to replace the closed one. |
| `403` | `ACCESS_REFUSED` | User lacks required permissions on exchange/queue/vhost. | Fix permissions/configuration before retrying; do not loop continuously. |
| `405` | `RESOURCE_LOCKED` | Exclusive resource currently belongs to another connection. | Check queue ownership and exclusive contract; do not try to steal it via tight reconnects. |
| `406` | `PRECONDITION_FAILED` | Redeclaring a queue/exchange with different properties; ACKing an invalid delivery tag or protocol precondition error. | Fix configuration and logic; replace channel after error. |
| `320` | `CONNECTION_FORCED` | Broker/admin forced connection closure. | Determine operational reason and apply appropriate reconnect policy. |
| `541` | `INTERNAL_ERROR` | Broker reported an internal error. | Check node logs, alarms, and recovery ability; log event for investigation. |

These reply codes are **common examples**, not an exclusive mapping between errors and close layers. Base exact diagnosis on `ShutdownSignalException` details, broker logs, and actual operations. On sudden network drops, you may not receive a standard `replyText` from the broker.

## 4. Three Distinct Event Flows

### 4.1 Channel Closed Due to Protocol Error

Example where the application passively declares a nonexistent queue:

```mermaid
sequenceDiagram
    participant A as Java app
    participant CH as Channel
    participant B as RabbitMQ
    A->>CH: queueDeclarePassive("missing.q")
    CH->>B: queue.declare(passive=true)
    B-->>CH: channel.close(404 NOT_FOUND)
    CH-->>A: ShutdownListener / ShutdownSignalException
    Note over A,B: Connection stays open, old channel closed
    A->>A: Fix cause + create new channel when needed
```

A failed channel does not revive while the connection stays open. Any further call on the closed channel may throw `AlreadyClosedException`. Never catch the exception and retry the same call on **the same old channel**.

### 4.2 Connection Closed or Network Lost

```mermaid
sequenceDiagram
    participant A as Java app
    participant C as AMQP Connection
    participant B as RabbitMQ
    A->>C: channel + active consumers
    Note over C,B: Network loss / node restart / broker closes connection
    C-->>A: Connection shutdown callback
    C-->>A: Channel / consumer shutdown callbacks
    Note over A: Unacked deliveries may be requeued
    opt Automatic recovery enabled and recovery conditions met
        A->>B: Reconnect after retry interval
        B-->>A: RecoveryListener callbacks
        Note over A,B: Recover channels/topology/consumers per config
    end
```

A connection shutdown and its related channel shutdowns can emit **multiple logs for one root failure**. Monitoring systems should distinguish the root connection event from cascading channel effects.

### 4.3 Broker Cancels Consumer, Channel Remains Open

```mermaid
sequenceDiagram
    participant A as Java Consumer
    participant B as RabbitMQ
    participant Q as Queue
    A->>B: basic.consume(queue)
    B-->>A: basic.consume-ok(consumerTag)
    Note over B,Q: Queue deleted / broker cancels subscription
    B-->>A: basic.cancel(consumerTag)
    A->>A: Consumer.handleCancel(tag)
    Note over A,B: Channel may remain open; no connection shutdown
    A->>A: Mark consumer INACTIVE
    A->>A: Wait for valid topology then re-subscribe if needed
```

To receive cancellation notices from the broker, the client must negotiate **consumer cancellation notifications** with RabbitMQ (`consumer_cancel_notify`). The RabbitMQ Java Client supports this feature. If the application **itself** calls `basicCancel(tag)`, the normal confirmation goes through `handleCancelOk`, not `handleCancel`.

## 5. Complete Java Example: Observing All Three Notification Groups

The example below uses the **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`), Java 17+, a dedicated lab queue, and one connection/channel. Use a 5.x dependency verified compatible with your RabbitMQ environment. This standalone code lets you observe callbacks; in production systems, integrate lifecycle handling with centralized monitoring, logging, and retry components.

**Preparation:** RabbitMQ running at `127.0.0.1:5672` (or override via environment variables), with a user having configure/read/write permissions on vhost `/`. Ensure queue `lab.lifecycle.events.q` does not contain data you need to keep.

### 5.1 Source Code `LifecycleDemo.java`

```java
import com.rabbitmq.client.AMQP;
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
import java.util.UUID;

public class LifecycleDemo {
    private static final String QUEUE = "lab.lifecycle.events.q";

    static String env(String key, String fallback) {
        String value = System.getenv(key);
        return (value == null || value.isBlank()) ? fallback : value;
    }

    static void report(String source, ShutdownSignalException signal) {
        System.out.printf("[%s] hard=%s, byApp=%s%n",
                source,
                signal.isHardError(),
                signal.isInitiatedByApplication());

        Object reason = signal.getReason();
        if (reason instanceof AMQP.Channel.Close close) {
            System.out.printf("  Channel.Close code=%d text=%s%n",
                    close.getReplyCode(), close.getReplyText());
        } else if (reason instanceof AMQP.Connection.Close close) {
            System.out.printf("  Connection.Close code=%d text=%s%n",
                    close.getReplyCode(), close.getReplyText());
        } else {
            System.out.println("  Reason: " + reason);
        }
    }

    public static void main(String[] args) throws Exception {
        String mode = args.length == 0 ? "watch" : args[0];
        if (!mode.equals("watch")
                && !mode.equals("cancel")
                && !mode.equals("channel-close")
                && !mode.equals("connection-close")
                && !mode.equals("channel-error")) {
            System.out.println(
                    "Usage: java LifecycleDemo " +
                    "[watch|cancel|channel-close|connection-close|channel-error]");
            return;
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        factory.setUsername(env("RABBITMQ_USER", "guest"));
        factory.setPassword(env("RABBITMQ_PASS", "guest"));

        // Explicitly enabled so learners can observe recovery's role.
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5000);
        factory.setRequestedHeartbeat(30);

        try (Connection connection = factory.newConnection("lifecycle-lab");
             Channel channel = connection.createChannel()) {

            connection.addShutdownListener(
                    signal -> report("CONNECTION SHUTDOWN", signal));
            channel.addShutdownListener(
                    signal -> report("CHANNEL SHUTDOWN", signal));

            if (connection instanceof Recoverable recoverable) {
                recoverable.addRecoveryListener(new RecoveryListener() {
                    @Override
                    public void handleRecoveryStarted(Recoverable ignored) {
                        System.out.println("[RECOVERY STARTED]");
                    }

                    @Override
                    public void handleRecovery(Recoverable ignored) {
                        System.out.println("[RECOVERY COMPLETED]");
                    }
                });
            }

            // Lab-only queue; must exist when subscribing.
            channel.queueDeclare(QUEUE, true, false, false, null);

            DefaultConsumer consumer = new DefaultConsumer(channel) {
                @Override
                public void handleDelivery(String consumerTag,
                                           Envelope envelope,
                                           AMQP.BasicProperties properties,
                                           byte[] body) throws IOException {
                    String text = new String(body, StandardCharsets.UTF_8);
                    System.out.println("[DELIVERY] " + text);

                    // Simplified business logic: printing counts as done.
                    // In real apps, ACK after the transaction succeeds.
                    getChannel().basicAck(envelope.getDeliveryTag(), false);
                }

                @Override
                public void handleCancel(String consumerTag) throws IOException {
                    // Broker-sent cancel; channel is not necessarily closed.
                    System.out.println("[SERVER CANCEL] tag=" + consumerTag);
                    System.out.println("  Consumer no longer subscribed.");
                }

                @Override
                public void handleCancelOk(String consumerTag) {
                    // Broker response to client's basicCancel request.
                    System.out.println("[CLIENT CANCEL OK] tag=" + consumerTag);
                }

                @Override
                public void handleShutdownSignal(
                        String consumerTag, ShutdownSignalException signal) {
                    report("CONSUMER SHUTDOWN tag=" + consumerTag, signal);
                }
            };

            String tag = channel.basicConsume(QUEUE, false, consumer);
            System.out.println("Listening to " + QUEUE + ", tag=" + tag);
            System.out.println("Mode: " + mode);

            switch (mode) {
                case "cancel" -> {
                    channel.basicCancel(tag);
                    System.out.println("Requested client-side cancellation.");
                }
                case "channel-close" -> {
                    channel.close();   // Intentional close.
                    System.out.println("Channel closed by application.");
                }
                case "connection-close" -> {
                    connection.close(); // Intentional close.
                    System.out.println("Connection closed by application.");
                }
                case "channel-error" -> {
                    String missing = "lab.missing." + UUID.randomUUID();
                    try {
                        channel.queueDeclarePassive(missing);
                    } catch (IOException expected) {
                        System.out.println(
                                "Expected failure: queue does not exist.");
                    }
                    System.out.println(
                            "Observe channel shutdown; connection can remain open.");
                }
                case "watch" -> System.out.println(
                        "Watch events; remove the lab queue from another terminal " +
                        "to demonstrate broker cancellation.");
                default -> throw new IllegalStateException("Unsupported mode");
            }

            System.out.println("Press Enter to stop this demo...");
            System.in.read();
        }
    }
}
```

**Key points in the code:**

- `connection.addShutdownListener` and `channel.addShutdownListener` observe **two distinct objects**. A single connection drop can trigger both listeners.
- `handleCancel` is a notification from the broker. The handler merely notes the consumer is no longer registered; real applications should update state, report health, and schedule topology fixes/re-subscription.
- `handleCancelOk` confirms a client-sent `basicCancel`. Never automatically revive a consumer the application intentionally canceled.
- `handleShutdownSignal` receives the reason a consumer stopped due to channel/connection shutdown. Avoid confusing it with an isolated broker cancel.
- `RecoveryListener` observes the automatic connection recovery cycle. Do not blindly spin up a second publisher/consumer when **topology recovery** is already enabled.
- `queueDeclarePassive(missing)` **intentionally** triggers `404 NOT_FOUND` and closes the channel for observation; run only in a test environment. The channel cannot be reused after the error.
- In `channel-close` or `connection-close` modes, application-initiated closure is **normal behavior**; automatic connection recovery is not meant to undo intentional closes.

**Concurrency note:** A Java AMQP `Channel` must not be used arbitrarily from multiple threads at once. This lab runs close/cancel operations while the queue is empty; if messages are in flight, coordinate shutdown with worker threads and avoid concurrent ACKs or publishes on the same unsynchronized channel. Callback handlers should finish quickly without blocking on long I/O or sleeping directly.

### 5.2 Which Scenarios to Run in Order?

Use the `com.rabbitmq:amqp-client` dependency in an existing Maven/Gradle project, or prepare a small Java project with Maven. For example, if configuring `exec-maven-plugin` and placing the class in package `demo`, adjust the package declaration accordingly and run modes via `-Dexec.args`; you can also compile/run with your preferred build tool.

| Mode | Command / Condition | Signals to Observe |
|---|---|---|
| `watch` | Start up; queue exists, consumer listening | No unexpected shutdown/cancel. |
| `cancel` | Client calls `channel.basicCancel(tag)` | `[CLIENT CANCEL OK]`; connection/channel remain open until demo exits. |
| `channel-close` | Client calls `channel.close()` | `[CHANNEL SHUTDOWN]` and consumer shutdown; `byApp=true` for intentional close. |
| `connection-close` | Client calls `connection.close()` | Connection shutdown; child channels also close. |
| `channel-error` | Passive declare of random nonexistent queue | `404` error, channel shutdown; not necessarily a connection shutdown. |
| `watch` + delete lab queue | Delete `lab.lifecycle.events.q` from another terminal/Management UI | `[SERVER CANCEL]`; channel shutdown may not occur. |

To run `watch` mode with the dedicated lab queue and send messages while the consumer is active, publish via Management UI to the **default exchange** with routing key `lab.lifecycle.events.q`. Once processed, the consumer sends `basicAck`.

### 5.3 Simulating Broker Cancel Safely

Operate strictly on the **lab-dedicated queue**; never delete production queues.

1. Run the program in `watch` mode and keep the terminal open.
2. Open RabbitMQ Management UI → **Queues and Streams** → `lab.lifecycle.events.q` and confirm it is the test queue with no data worth keeping.
3. Delete the test queue from the UI, or via CLI on the node:

   ```bash
   rabbitmqctl delete_queue -p / lab.lifecycle.events.q
   ```

   If RabbitMQ runs in Docker:

   ```bash
   docker exec rabbitmq-lab rabbitmqctl delete_queue -p / lab.lifecycle.events.q
   ```

4. Observe the consumer's `[SERVER CANCEL]` callback. Connection and channel may still stay open; do not expect `[CONNECTION SHUTDOWN]`.
5. Press Enter to close the demo, then run `watch` again if you want `queueDeclare` to recreate the queue.

`delete_queue` **deletes the queue and any messages still inside it**. Always verify queue name, vhost, and contents beforehand. This is an artificial exercise to study callbacks, not an operational fix when a consumer stops receiving messages.

### 5.4 Triggering a Channel Error Without Closing the Connection

Run `channel-error` mode. Calling `queueDeclarePassive` on a random nonexistent queue causes the broker to return `channel.close` with `404 NOT_FOUND`. You will see:

```text
[CHANNEL SHUTDOWN] hard=false, byApp=false
  Channel.Close code=404 text=NOT_FOUND ...
[CONSUMER SHUTDOWN tag=...] ...
Expected failure: queue does not exist.
Observe channel shutdown; connection can remain open.
```

This is an **illustrative example**; callback order and log lines may vary slightly depending on client, library, and thread scheduling. Most importantly: **the connection can stay alive while the channel closed**. To continue sending/receiving on this connection, the application must create another channel and re-establish needed subscriptions after fixing the cause.

## 6. Recovery Strategies by Event Type

Use the following decision tree before initiating a reconnect or re-subscribe:

```mermaid
flowchart TD
    A["Receive lifecycle event"] --> B{"Did the connection actually close?"}
    B -->|"Yes"| C{"Initiated intentionally by the application?"}
    C -->|"Yes"| D["Close resources, log at info level\nDo not reconnect"]
    C -->|"No"| E["Mark degraded\nUse automatic recovery or reconnect with backoff"]
    E --> F["Verify recovery completed\nCheck channels, consumers, and topology"]
    B -->|"No"| G{"Did the channel close?"}
    G -->|"Yes"| H["Inspect reply code, fix root cause\nCreate new channel + re-register if needed"]
    G -->|"No"| I{"Was consumer canceled by broker?"}
    I -->|"Yes"| J["Mark subscription canceled\nCheck queue/topology and re-subscribe policy"]
    I -->|"No"| K["Likely successful client basicCancel\nor other event: do not assume error"]
```

### 6.1 When the Connection Drops

Sensible steps:

1. Log **one root event** for the connection (node/host/vhost, connection name, reason, and timestamp), avoiding noisy duplicate logs from every child channel.
2. Update publisher/consumer health state appropriately instead of reporting the app as healthy.
3. If using RabbitMQ Java Client with **automatic recovery**, let the library re-establish connection, channels, topology, and consumers per config. Watch `RecoveryListener` for start and completion.
4. Do not run a second parallel reconnect loop on the same auto-recovered objects/consumers. If managing connections manually, disable auto-recovery at that layer so there is one clear lifecycle owner.
5. After recovery, verify exchanges/queues/bindings actually exist and consumers are active. Never treat a recovery-complete callback as proof that every queue/quorum/downstream endpoint is ready to serve.
6. Use **rate-limited retries with backoff and jitter**; distinguish transient network drops from permission/vhost or topology misconfigurations.

**Automatic recovery scope:** this mechanism is typically triggered by recoverable connection failures; it **does not** fix a channel-level protocol exception like `406 PRECONDITION_FAILED` or an independent broker-initiated consumer cancellation while the connection remains healthy. Nor does it reopen a connection intentionally closed by the application.

### 6.2 When a Channel Closes Due to a Protocol Error

- Identify `replyCode` and the latest operation. A `404` for a missing queue requires different handling from a `406` caused by mismatched queue attributes or an invalid ACK.
- Do not reuse the closed channel. After fixing the error, create a **new channel** from the live connection or let the connection factory/framework manage it.
- If the previous channel held consumers, restore subscriptions appropriately; if it was a publisher channel, treat unconfirmed publishes as having **unknown outcome**.
- Avoid blaming the broker or restarting whole nodes when the cause is wrong topology or application code. Reconnecting does not substitute for fixing `queueDeclare` with wrong type, durable flag, or arguments.

Common mistake that repeats the failure:

```java
try {
    channel.queueDeclarePassive("missing.q");
} catch (Exception ignored) {
    // WRONG: the channel may already be closed by the broker.
}
channel.basicPublish("", "real.q", null, payload); // may throw AlreadyClosedException
```

Right approach: fix the root cause and **create another channel** if the connection is still open; rebuild the required topology/subscriptions.

### 6.3 When the Broker Cancels a Consumer

A `handleCancel` callback can arrive without any connection error. How to handle it:

1. Mark the consumer tag/queue **inactive**; update metrics tracking active subscriptions.
2. Check whether the queue still exists or was deleted, whether operational policy allows the app to recreate the queue, and whether maintenance/migration is underway.
3. If infrastructure owns the queue, **wait** for the system to recreate topology before subscribing. If the application owns the queue, redeclare it with consistent properties.
4. Re-subscribe on a valid channel (the old channel if still open, or a new channel if closed), saving the **new consumer tag** if the broker assigns a fresh one.
5. Bound delays and attempt counts; calling `basicConsume` repeatedly without tracking tags can spawn duplicate consumers reading the same queue.

**Avoid recreating queues during intentional changes:** if operations deleted a queue for migration or cutover, immediately recreating it can conflict with operational procedures. Re-subscribe policy should be decided by the team owning the topology.

### 6.4 When the Application Intentionally Cancels or Closes

During normal shutdown:

- Stop accepting new work per listener/container mechanics, waiting for in-flight messages to finish within a reasonable deadline.
- ACK messages that **succeeded**; for unfinished messages, follow business policy and avoid premature ACKing.
- Call `basicCancel` for consumers to stop; close channels, then close the connection after completion.
- Log "normal shutdown" rather than firing error alerts when `isInitiatedByApplication=true`.
- Never immediately restart a consumer right after receiving `handleCancelOk` when the application itself requested the stop.

## 7. Impact on Message Reliability

### 7.1 Unsent Consumer Acknowledgements

RabbitMQ keeps deliveries in the `Unacked` state under manual acknowledgement (`autoAck=false`). If a channel/connection closes before the broker receives an ACK, the broker can **requeue** and redeliver the message to another consumer or to the same app after recovery.

Scenario:

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Consumer
    participant DB as Database
    B->>C: deliver(eventId=evt-123)
    C->>DB: Commit business change
    DB-->>C: Commit OK
    Note over C,B: Connection drops before ACK reaches broker
    B->>B: Requeue unacked delivery
    B->>C: Redeliver(evt-123) after consumer recovers
    C->>DB: Check if eventId already processed
    DB-->>C: Already processed - skip side effects
    C-->>B: basic.ack
```

**Consequence:** this mechanism typically achieves **at-least-once delivery**, not guaranteed exactly-once business processing. To avoid charging twice or emailing twice, enforce **idempotency** via `eventId`/`messageId`, such as recording processed event IDs in the same database transaction as the business work.

Never ACK a newly received message before knowing business processing succeeded. If processing fails, use NACK/reject and a dedicated retry, DLX, and backoff design; never requeue immediately in an infinite loop.

### 7.2 Unresolved Publisher Confirms

When a publisher connection/channel closes while publishes remain **unconfirmed**, you cannot assume all of them failed or all of them reached the queue. The broker may have persisted the message while the confirm ACK never reached the publisher.

A reliable publishing flow typically includes:

- Tracking publish sequence numbers, confirm ACKs/NACKs, and pending unconfirmed messages scoped to the **sending channel**.
- On connection loss, treating unconfirmed publishes as **unknown state** and retrying in a controlled manner with a stable message/event identifier.
- When using `mandatory=true`, also watching `basic.return` for unroutable messages; a publisher confirm ACK does not guarantee a consumer received or processed it.
- Making consumers tolerant of duplicate messages; at database boundaries, a transactional outbox/inbox may be required depending on consistency needs.

Never force `Unacked` messages back to `Ready` via administrative intervention just to make a dashboard look clean without understanding the impact of closing consumers/channels.

### 7.3 Multiple Consumers on the Same Queue

If three competing consumers read from one queue and one consumer is canceled:

- The remaining two consumers can continue receiving messages.
- If the consumer stopped due to channel/connection closure, its unacked deliveries can be requeued for other consumers to process.
- If the broker canceled the subscription while the channel remained open, inspect the cause and delivery state before assuming requeue; do not assume every `handleCancel` recreates connections.
- RabbitMQ management may show consumer count drop while channel count has not yet dropped.

With **Single Active Consumer**, when the active consumer disappears, the broker can hand delivery over to a standby consumer. Understand this behavior for your specific queue type and configuration; it does not replace application-level callback handling.

## 8. Implementation with Spring AMQP

Spring AMQP typically manages `Connection`, `Channel`, and listener lifecycles via `CachingConnectionFactory`, `SimpleRabbitListenerContainerFactory`, or `DirectRabbitListenerContainerFactory`.

Business listener example:

```java
@Component
public class PaymentListener {

    @RabbitListener(queues = "payments.events.q")
    public void onMessage(String payload) {
        // Execute idempotent business logic.
        // Listener container manages invocation and ACK per acknowledge mode.
        System.out.println(payload);
    }
}
```

Differences when using Spring:

1. **Do not manually close** connections/channels managed by `CachingConnectionFactory` and containers from inside `@RabbitListener`.
2. Observe health, connection lifecycles, consumer failures, and **ApplicationEvents** emitted by containers (depending on Spring AMQP version and container type). You can use `ConnectionListener`/`ChannelListener` when detailed lifecycle visibility is required.
3. Listener containers typically have Spring's own consumer/connection restart and recovery policies. Avoid building another `basicConsume`/`newConnection` loop on the same resources when the framework already owns recovery.
4. When a queue is missing, check missing-queue configuration such as `missingQueuesFatal` and the listener container's retry/recovery interval. Only opt into auto-recovery when it aligns with topology ownership.
5. In Spring, ACKs **may** be handled automatically by the framework depending on acknowledge mode (`AUTO`, `MANUAL`, `NONE`). With `MANUAL`, the listener must ACK/NACK via the channel under proper rules; with `AUTO`, error callbacks can affect requeue/reject per container policy and error handlers.
6. Use Micrometer/Actuator and framework events/logs to monitor active consumers; do not assume every Spring event maps one-to-one to a native `ShutdownListener`.

**Conceptual example:** when a listener container emits a consumer-failure event because a queue went missing, record the queue, consumer, and cause, and let the **container** execute recovery per configuration. If operations intentionally deleted the queue for a migration, coordinate policies rather than having the app endlessly recreate it.

## 9. Observing on the Broker and Monitoring Systems

Key signals:

| Source | Observation | Helps Answer |
|---|---|---|
| Java logs from `ShutdownListener` | `hard`, `initiatedByApplication`, `replyCode`, `replyText` | Connection or channel? Config/protocol error or intentional stop? |
| Java logs from `handleCancel` | Queue, consumer tag, timestamp, recovery state | Which subscription did the broker cancel? |
| Java logs from `RecoveryListener` | Recovery started/completed | Has the connection gone through a recovery cycle? |
| Management UI → Connections | Connection count, duration, client, state | Did connections drop en masse or just one client? |
| Management UI → Channels | Channel count, consumer count, Unacked | Did a channel close or grow abnormally? |
| Management UI → Queues and Streams | Consumers, Ready, Unacked, redelivery | Does the queue still exist, and how did consumer count and backlog change? |
| Broker logs | Protocol close, auth/access, network/heartbeat, alarms | What reason did the broker report? |

Useful CLI commands from a **RabbitMQ node**:

```bash
# List consumers in vhost "/"
rabbitmqctl list_consumers -p /

# Consumer counts and message counts for queues
rabbitmqctl list_queues -p / name consumers messages_ready messages_unacknowledged

# Node status and listeners
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics -s listeners
```

With Docker, prepend `docker exec rabbitmq-lab` if that is your container name. If you lack node shell access, the Management HTTP API provides endpoints for connections, channels, and consumers, though you must use properly authorized accounts and avoid aggressive polling.

### Metrics to Instrument in the Application

- `rabbitmq_connection_recovery_attempts_total` and time from failure to recovery.
- Count of **active consumers** per queue/service and total broker cancellations.
- Channel shutdown counts by `replyCode`, separating intentional closes.
- Unconfirmed publish counts and confirm latency.
- Ready/Unacked backlog, redelivery rate, processing throughput, and retry/DLQ counts.
- Alert threshold when expected consumer count is 1 yet actual is 0 beyond an acceptable wait window.

**Log security:** log node name, vhost, channel/consumer tag, and reply code for investigation; avoid logging passwords, tokens, or full payloads containing sensitive data.

## 10. Common Mistakes

| Mistake | Consequence | Right Approach |
|---|---|---|
| Seeing a consumer not receive messages and immediately restarting the whole broker | Disrupts other services and hides topology errors. | Check consumer tag, queue, channel, connection, and callbacks first. |
| Inside `handleCancel`, immediately calling `basicConsume` in a tight loop | Tight loop while the queue does not exist; risks duplicate consumers. | Schedule recovery with backoff; inspect topology and state. |
| Catching `AlreadyClosedException` and retrying on the same channel | The channel is permanently closed for its lifecycle. | Fix the cause and create a new channel. |
| Using client auto-recovery while manually spawning new connections | Duplicate subscriptions, channel/connection leaks, ownership conflicts. | Let a single layer own recovery. |
| Treating `handleCancelOk` as a broker error | The application itself just canceled the consumer intentionally. | Distinguish client cancel from server cancel. |
| Treating `isHardError=true` as a more severe business error | Misclassification; loses root cause. | Read it as connection-level scope. |
| Treating connection recovery completion as end-to-end readiness | Topology/queue/quorum/consumers may still be unavailable. | Verify actual subscriptions and business readiness. |
| ACKing inside the callback before processing finishes | Risks losing work after an application crash. | ACK after business work succeeds; use idempotency for redeliveries. |
| Automatically re-publishing all messages on connection loss | Publishes that already reached the broker may be duplicated. | Track confirms and unknown states; use idempotency. |
| Logging every cascading channel shutdown from one connection loss as separate incidents | Log storms and duplicate alerts when hundreds of channels close together. | Group events by connection/recovery attempt with a correlation ID. |

## 11. Hands-On Event Handling Evaluation Lab

Run each scenario on a lab broker with a dedicated `lab.lifecycle.events.q` queue. Record callbacks and broker outcomes. Do not intentionally induce failures in shared environments.

| Experiment | Action | Expected Result | Conclusion to Explain |
|---|---|---|---|
| A. Normal stop | `channel-close` | Channel shutdown, initiated by client | No automatic channel recovery. |
| B. Close whole connection | `connection-close` | Connection shutdown and child channels terminate | Blast radius is wider than a single channel. |
| C. Protocol error | `channel-error` | `404 NOT_FOUND`, channel closes, connection stays alive | Must fix the cause and replace the channel, not merely reconnect. |
| D. Client cancel | `cancel` | `handleCancelOk` | Intentional stop; do not auto-resubscribe. |
| E. Broker cancel | `watch`, controlled deletion of lab queue | `handleCancel` | Channel may stay open; subscription is no longer valid. |
| F. Temporary network loss (optional) | Test in an isolated lab network | Shutdown + recovery callbacks when recovery conditions are met | Distinguish auto-recovery from manual setup and note Unacked messages. |

**Report template:**

```text
Execution date:
RabbitMQ node / vhost:
Connection name:
Queue name / consumer tag:
Scenario:
Callbacks received:
  Connection ShutdownListener: ...
  Channel ShutdownListener: ...
  Consumer handleCancel: ...
  Consumer handleCancelOk: ...
  Consumer handleShutdownSignal: ...
  RecoveryListener: ...
isHardError / isInitiatedByApplication:
AMQP reply code / reply text:
Queue consumers before/after:
Unacked/Ready before/after:
Recovery plan:
Verdict PASS / FAIL:
```

**Passing criteria:** correctly classify each experiment, explain impact scope, identify corresponding callbacks, and never propose an unbounded reconnect loop for every event. For Experiment F, run only in a controlled environment to avoid impacting other systems.

## 12. Self-Check Questions

1. A channel receives `406 PRECONDITION_FAILED` while the connection stays active: can that channel be reused? What must be fixed?
2. Why can losing a single connection cause dozens of consumers to emit shutdown callbacks simultaneously?
3. How do `handleCancel` and `handleCancelOk` differ regarding who initiated them?
4. The broker deletes a queue; the consumer receives `handleCancel` without a connection shutdown: is that contradictory?
5. Does `ShutdownSignalException.isHardError()` indicate higher severity or connection-vs-channel scope?
6. When the Java client enables automatic recovery, will it automatically fix a `queueDeclarePassive` returning `404` on an otherwise open connection?
7. Why should an application not immediately spawn additional consumers every time `RecoveryListener` reports completion without checking topology recovery?
8. A consumer commits data but loses the connection before ACK: what can happen? How should this be handled by design?
9. A publisher has not received a confirm before connection loss: is it guaranteed the message never reached the broker?
10. In Spring AMQP, which components typically manage listener restart and channel closing?
11. When consumer count drops to 0 while channel count does not drop, which event could explain it?
12. What minimum details should be logged to investigate a broker cancellation?

**Answer hints:** (1) No; fix the topology/condition causing `406` and create a new channel. (2) Dependent channels on the connection are all affected together. (3) `handleCancel` is usually broker-initiated; `handleCancelOk` confirms client `basicCancel`. (4) No; canceling an individual subscription does not necessarily close the channel. (5) Scope. (6) No; channel-level protocol errors are not fixed by connection auto-recovery. (7) May create duplicate subscriptions. (8) Redelivery and duplicate processing; idempotency. (9) No; status is unknown. (10) Connection factory/listener container. (11) Broker cancel or client subscription cancel. (12) Queue, vhost, consumer tag, connection/channel, timestamp, state, and related cause.

## 13. References

Foundational documentation for further study (check API version against your dependency):

- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — channels, consumers, shutdown listeners, and automatic recovery.
- [RabbitMQ Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — delivery acknowledgements and publish confirms.
- [RabbitMQ Consumers](https://www.rabbitmq.com/docs/consumers) — consumer cancellation, consumer lifecycle, exclusive/single active consumer.
- [RabbitMQ AMQP 0-9-1 Protocol Extensions](https://www.rabbitmq.com/docs/extensions) — consumer cancel notify and protocol extensions.
- [RabbitMQ Reliability Guide](https://www.rabbitmq.com/docs/reliability) — connections, failures, redelivery, and recovery.
- [RabbitMQ Monitoring](https://www.rabbitmq.com/docs/monitoring) — health, metrics, logs, and operational state.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — connection factory, listener containers, and recovery.

> **Connection to system architecture:** a connection, a channel, and a consumer are three entities with distinct lifecycles. Properly handling shutdown/cancellation notifications enables Java or Spring AMQP publishers/consumers to recover cleanly, preserve root error signals, and maintain the integrity of confirms, ACKs, retries, and dead-lettering in an asynchronous messaging system.
