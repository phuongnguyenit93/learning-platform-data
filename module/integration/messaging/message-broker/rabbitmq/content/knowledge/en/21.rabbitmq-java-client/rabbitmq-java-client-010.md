# Initial Connection Failures and Channel Errors Do Not Recover the Same Way

A Java application sending payment events through RabbitMQ can encounter two outwardly similar errors: at startup, `ConnectionFactory.newConnection()` cannot connect to the broker; or after connecting, a `queueDeclare` command causes `Channel` to close. Simply enabling `setAutomaticRecoveryEnabled(true)` and waiting can leave the application stalled in both cases. **Automatic recovery does not handle every disconnection scenario and never automatically fixes invalid resource declarations.**

This lesson belongs to the **RabbitMQ Java Client** chapter, using the `com.rabbitmq:amqp-client` library for the **AMQP 0-9-1** protocol (`ConnectionFactory`, `Connection`, `Channel` APIs). Handling may differ when using Spring AMQP or the RabbitMQ Stream Java Client. The goal is to pinpoint **at which phase an error occurs, which object closes, and who is responsible for recovery**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish between **initial connection failure**, **network loss after operating**, **channel errors**, and **intentional closure**.
- Understand the scope of automatic connection recovery and topology recovery in the RabbitMQ Java Client.
- Write a bounded retry loop with backoff for `newConnection()` at service startup.
- Recognize channel-level errors `404 NOT_FOUND`, `406 PRECONDITION_FAILED`, `403 ACCESS_REFUSED`, and `405 RESOURCE_LOCKED`.
- Open a new channel after fixing the root cause of a protocol error rather than waiting for a closed channel to self-heal.
- Observe shutdown/recovery via listeners and protect messages with publisher confirms, manual acknowledgements, and idempotency.

## 2. Four Scenarios to Distinguish

| Scenario | Example | Failure Scope | Does Automatic Recovery Handle It? | What the Application Must Do |
| --- | --- | --- | --- | --- |
| **Initial connection fails** | Broker has not opened port `5672` yet; DNS error; timeout on `newConnection()` | No valid `Connection` exists yet | **No** | Retry `newConnection()` with backoff, limits, and config checks |
| **Network loss after connecting** | Broker restart; TCP drop; missed heartbeats | Connection and active channels on that connection | **Yes**, when enabled and the failure qualifies for recovery | Monitor outage duration, handle failed publishes and redelivered messages |
| **Protocol error on channel** | Consuming non-existent queue (`404`); declaring mismatched queue attributes (`406`) | Broker closes the **offending channel**; connection may stay alive | **No** | Fix the root cause and open a **new channel**, restoring consumers per app policy |
| **Application explicitly calls `close()`** | Normal service shutdown | Connection or channel closed intentionally | **No** | Recreate only if the application actually intends to continue running |

This is the decision boundary when building resilience: a system can only start reliably with **initial connection retries**; a long-running system needs **network recovery**; and API misuse or misconfiguration requires **fixing the business/deployment error** before proceeding.

```mermaid
flowchart TD
    START["Application starts"] --> CONNECT["factory.newConnection()"]
    CONNECT -->|"Fails"| INIT["No Connection yet<br/>App retries / inspects error"]
    CONNECT -->|"Succeeds"| LIVE["Active Connection<br/>Channels open"]
    LIVE -->|"TCP / heartbeat loss"| NET["Connection recovery<br/>Reconnect + recover channels/topology"]
    LIVE -->|"404 / 406 / 403 on channel"| CH["Channel closed<br/>Fix root cause + open new channel"]
    LIVE -->|"application.close()"| STOP["Intentional close<br/>No auto-recover"]
    NET -->|"Recovered successfully"| LIVE
    INIT -->|"Valid retry succeeds"| LIVE
```

## 3. Initial Connection Failure: Why Does Automatic Recovery Not Run?

When `factory.newConnection()` is called, the Java Client must open a socket, perform the AMQP handshake, authenticate the user, and access the vhost. **Only after the method returns a valid `Connection`** does the application hold an object that automatic recovery can manage.

For instance, RabbitMQ starts slightly slower than the application:

```text
09:00:00  payment-service starts
09:00:01  newConnection() -> ConnectException: Connection refused
09:00:03  RabbitMQ not ready yet
09:00:07  RabbitMQ opens port 5672
09:00:10  payment-service still has no Connection without retry
```

`factory.setAutomaticRecoveryEnabled(true)` **does not retry a failed `newConnection()` call**. Automatic recovery is triggered by failures on an **already established connection**; if the very first call fails, there is no live connection to recover.

### 3.1. Common Causes

| Symptom | Hypothesis to Check | How to React |
| --- | --- | --- |
| `ConnectException: Connection refused` | Broker not running, wrong host/port, port not open yet | Retry with backoff if transient; check endpoint |
| `UnknownHostException` | Incorrect DNS or service name | Check DNS/service discovery; retry only if DNS is still propagating |
| `SocketTimeoutException` on connect/handshake | Firewall, network path, overloaded broker | Bound wait time; observe network and broker health |
| TLS/SSL handshake error | Certificate, hostname verification, truststore, or protocol mismatch | Fix TLS config; infinite retries will not fix a bad certificate |
| `AuthenticationFailureException`, `ACCESS_REFUSED` opening vhost | Wrong username, password, or vhost permissions | Stop transient-style retries; fix credentials/secrets |
| Connected, yet failed to create channel/queue | No longer a `newConnection()` error; likely a channel/protocol error | Inspect channel error per later sections |

Do not treat every `IOException` as transient. Distinguishing **self-resolving transient errors** from **configuration errors needing intervention** prevents infinite loops, log floods, and delayed detection of deployment issues.

## 4. Writing Properly Scoped Initial Connection Retries

The following code shows a Java application actively retrying `newConnection()` several times. The example targets Java 11+ and the AMQP 0-9-1 Java Client; replace `RABBITMQ_URI` with the endpoint for your environment.

```java
import com.rabbitmq.client.AuthenticationFailureException;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.io.IOException;
import java.util.concurrent.TimeoutException;

public final class RabbitConnectionBootstrap {

    public static Connection connectWithRetry(
            ConnectionFactory factory, int maxAttempts)
            throws IOException, TimeoutException, InterruptedException {

        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be >= 1");
        }

        long delayMillis = 1_000L;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                return factory.newConnection("payment-service");
            } catch (AuthenticationFailureException auth) {
                // Explicit credentials/auth error: requires configuration fix.
                throw auth;
            } catch (IOException | TimeoutException failure) {
                System.err.printf("RabbitMQ initial connect attempt %d/%d failed: %s%n",
                        attempt, maxAttempts, failure.getClass().getSimpleName());

                if (attempt == maxAttempts) {
                    throw failure; // Let process / orchestrator decide next step.
                }

                Thread.sleep(delayMillis);
                delayMillis = Math.min(delayMillis * 2, 15_000L);
            }
        }

        throw new IllegalStateException("Unreachable: retry loop ended");
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv().getOrDefault(
                "RABBITMQ_URI", "amqp://guest:guest@localhost:5672/%2F");

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setConnectionTimeout(5_000);
        factory.setRequestedHeartbeat(30);

        // Explicitly set so learners see the 2 distinct mechanisms:
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5_000);

        try (Connection connection = connectWithRetry(factory, 6)) {
            System.out.println("Initial RabbitMQ connection established");
            // Demo ends here. In a real service, keep connection open
            // throughout the lifetime of producers/consumers.
        }
    }
}
```

**Key points in the code:**

1. The `for` loop attempts the **initial** connection; on failure, the application waits exponentially (1, 2, 4, 8, 15 seconds, up to 6 attempts in the example).
2. On catching `AuthenticationFailureException`, the program avoids blindly retrying clearly invalid credentials. Other configuration errors should also be classified in production.
3. `setNetworkRecoveryInterval(5_000)` controls **automatic reconnection interval after an active connection drops**; it does **not** replace the retry loop above.
4. Once retries are exhausted, the program propagates the error so the deployment platform records not-ready state or restarts per policy.
5. `Thread.sleep(...)` throws `InterruptedException`: never swallow process interrupts. When integrating with cancellation, propagate or restore interrupt status per application design.

URIs containing `guest:guest` are strictly for local test environments; by default `guest` is restricted to loopback access. In production, use dedicated accounts and managed secrets. Never log URIs containing passwords. When many replicas start simultaneously, add **jitter** to the backoff so all instances do not hammer the broker at the exact same moment.

> **Limitation:** This is an **initial retry** example, not a full health-check framework. In Kubernetes or service-discovery environments, readiness must reflect whether the application has established connectivity and is ready to process, with clear timeouts and shutdown handling.

## 5. Disconnect After Running: What Does the Java Client Recover?

Once the application is connected, network issues can arise from a RabbitMQ node restart, TCP drop, socket read timeout, or missed heartbeats. In modern Java Client versions (automatic recovery enabled by default since **4.0.0**), the client attempts to reconnect; if the node is still down, retries continue at the recovery interval (default **5 seconds**).

With automatic connection recovery and topology recovery enabled, the client typically acts in this order:

1. Reopen the TCP/AMQP connection.
2. Restore listeners and reopen **channels eligible for recovery**.
3. Restore channel settings such as `basic.qos`, publisher confirms, and transaction mode.
4. Restore topology recorded in the connection's cache: **exchanges → queues → bindings → consumers**.

```mermaid
sequenceDiagram
    participant App as Java application
    participant Client as RabbitMQ Java Client
    participant Broker as RabbitMQ broker
    App->>Client: newConnection() succeeds
    Client->>Broker: Open connection + channel, declare and consume
    Note over Client,Broker: Network drop / missed heartbeat
    Client-->>App: Shutdown listener (connection failure)
    Client->>Broker: Automatically retry reconnect at interval
    Broker-->>Client: Reconnection succeeded
    Client->>Broker: Reopen channels + restore QoS/confirms
    Client->>Broker: Redeclare exchanges, queues, bindings, consumers
    Client-->>App: Recovery listener: handleRecovery(...)
```

Important recovery conditions:

- **Previously closed channels** via `channel.close()` or protocol errors **are not automatically recovered**, even after the connection hits a network issue and reconnects.
- The topology cache is scoped to **that connection** and its recorded declarations; it does not guarantee restoring resources managed by other deployments or resolving configuration conflicts.
- While automatic topology recovery is enabled, the application **should not simultaneously recreate the same consumers** in a recovery listener, because duplicate consumer tags/declarations can trigger new errors.
- The client has no unbounded queue buffering messages a producer tries to publish while disconnected. Publishes during recovery can fail; in-flight messages have indeterminate status.
- Calling `connection.close()` from the application is an intentional stop and **does not trigger reconnect**.

**Failure detection trade-off:** Between the moment TCP actually breaks and the moment the client detects the failure lies a detection window. Therefore, `channel.isOpen()` at a given instant cannot prove the next publish will succeed.

## 6. Channel Errors: Why Does Automatic Recovery Not Run?

A connection is the AMQP link to the broker; each connection can host multiple channels. Certain protocol errors are scoped at the **channel level**: the broker closes the offending channel while the connection may continue operating with other channels.

Typical errors:

| AMQP Error Code | Common Issue | Java Example | Remediation Step |
| --- | --- | --- | --- |
| `404 NOT_FOUND` | Referencing a non-existent resource | `channel.queueDeclarePassive("missing.queue")` or consuming a missing queue | Check vhost/name; create resource through proper process if permitted |
| `406 PRECONDITION_FAILED` | Redeclaring with incompatible attributes; invalid ack delivery tag | Queue was `durable=true`, redeclared as `false` | Fix topology contract or ack logic; never delete queues recklessly |
| `403 ACCESS_REFUSED` | Unauthorized operation | User lacks permission on queue/exchange | Adjust permissions per policy; do not retry infinitely |
| `405 RESOURCE_LOCKED` | Accessing an exclusive queue owned by another connection | Two instances share the same exclusive queue name | Use server-generated names or redesign ownership |

Once the broker closes a channel, all subsequent operations on **that channel instance** are invalid. Automatic recovery does not reopen it because the error usually reflects an invalid request from the application. Merely reconnecting TCP will not fix a mismatched queue type or missing permissions.

Common consumer startup error example:

```java
// This queue name does not exist in the current vhost.
channel.basicConsume("orders.missing", false, consumer);
// Broker may return 404 NOT_FOUND and close the channel.
```

Another case is an attribute conflict:

```java
// On the broker, jobs.billing already exists with durable=true.
channel.queueDeclare("jobs.billing", false, false, false, null);
// Error 406 PRECONDITION_FAILED: attributes cannot be changed by redeclaring.
```

> **Watch out for error timing:** Several AMQP commands, especially publish, operate asynchronously. A failing command can return before the client receives `channel.close` from the broker. Monitor both exceptions **and** shutdown listeners; do not assume every error throws an exception immediately on the offending line.

### 6.1. Creating a New Channel After Fixing the Root Cause

Runnable example on a test RabbitMQ broker. It deliberately checks a non-existent queue, observes the channel failure, and opens another channel on **the same connection**.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.ShutdownSignalException;

import java.io.IOException;

public class ChannelFailureDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection()) {
            Channel broken = connection.createChannel();
            broken.addShutdownListener(cause -> {
                System.err.println("Channel closed, reason=" + cause.getReason());
            });

            try {
                // Pick a name guaranteed not to exist in the test vhost.
                broken.queueDeclarePassive("__lab_queue_does_not_exist__");
            } catch (IOException | ShutdownSignalException expected) {
                System.err.println("Passive declare failed: " + expected);
            }

            // Channel `broken` was closed by the broker due to 404; do not reuse.
            // Proceed only after confirming the prior error was a missing queue.
            try (Channel fresh = connection.createChannel()) {
                fresh.queueDeclare("lab.recovery.safe", true, false, false, null);
                System.out.println("New channel declared queue successfully");
            }
        }
    }
}
```

Here, recovery means **bringing the application back to a valid state** and then creating a new `Channel`. The example uses a dedicated lab queue and does not alter production data. When a real error stems from a wrong queue type, missing permission, or misconfigured consumer, **fix the root cause first**; opening a new channel only to repeat the same invalid operation simply loops errors indefinitely.

**Do not write a tight loop catching `404` and calling `createChannel()`.** Classify `404`: fail fast on wrong resource names, or handle deployment ordering dependencies via controlled startup workflows. For centrally managed resources, consumers often hold only passive-check permissions instead of creating queues themselves.

## 7. Observing Errors with Shutdown Listeners and Recovery Listeners

When an error occurs, a log showing only `AlreadyClosedException` is rarely enough to identify the original cause. The Java Client exposes `ShutdownSignalException` in shutdown listeners alongside recovery listeners.

```java
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Recoverable;
import com.rabbitmq.client.RecoveryListener;

// `connection` already succeeded via newConnection().
connection.addShutdownListener(cause -> {
    System.err.printf("CONNECTION closed: hard=%s, appInitiated=%s, reason=%s%n",
            cause.isHardError(),
            cause.isInitiatedByApplication(),
            cause.getReason());
});

Channel channel = connection.createChannel();
channel.addShutdownListener(cause -> {
    System.err.printf("CHANNEL closed: hard=%s, appInitiated=%s, reason=%s%n",
            cause.isHardError(),
            cause.isInitiatedByApplication(),
            cause.getReason());
});

if (connection instanceof Recoverable) {
    ((Recoverable) connection).addRecoveryListener(new RecoveryListener() {
        @Override
        public void handleRecoveryStarted(Recoverable recoverable) {
            System.out.println("Connection recovery started");
        }

        @Override
        public void handleRecovery(Recoverable recoverable) {
            System.out.println("Connection recovery completed");
        }
    });
}
```

| Field / API | Meaning | How to Use |
| --- | --- | --- |
| `cause.isHardError()` | `true` is connection-level error; `false` is channel-level error | Distinguish failure scope |
| `cause.isInitiatedByApplication()` | Whether the application initiated shutdown | Distinguish normal stop from unexpected errors |
| `cause.getReason()` | AMQP close method/code if present, e.g., `channel.close 404` | Log to isolate protocol errors |
| `channel.getCloseReason()` | Observed close reason | Aids post-shutdown diagnosis |
| `handleRecoveryStarted()` | Connection began automatic recovery cycle | Mark application temporarily degraded |
| `handleRecovery()` | Recovery completed | Record recovery, recheck business state |

**Note:** `isHardError()` distinguishes connection vs. channel in shutdown signals; it is not a complete classification of every network-layer exception. When `newConnection()` fails initially, **there is no connection to attach listeners to**; log inside the initial retry loop. When a channel closes abnormally, listeners receive events asynchronously; never use a single `isOpen()` check to decide the next operation because of race conditions.

For deeper monitoring, combine a custom `ExceptionHandler` with metrics for connection recoveries, channel shutdowns, and queue/consumer health. Never log passwords, full AMQP URIs containing secrets, or sensitive payloads.

## 8. Handling Messages While Recovery Is in Progress

Successful recovery of TCP/AMQP and topology **does not mean every message was processed exactly once**. Both sides must be handled separately.

### 8.1. Producer: No Automatic Publish Buffering

During a disconnect, a `basicPublish()` call may fail immediately or run before the client detects the broken TCP connection. Even if the call returns normally, bytes might sit in the socket buffer without reaching the broker. The Java Client **does not buffer lost publishes to resend automatically after recovery**.

For important data, a producer should:

1. Use **publisher confirms** to know when the broker accepted the message under target queue/exchange semantics.
2. Keep unconfirmed events in an outbox or suitable durable store.
3. Once errors clear and the connection is ready, resend events whose broker acceptance is uncertain.
4. Carry an `eventId`/idempotency key so consumers handle replayed messages safely.

If the broker accepted the message yet the confirm was lost before reaching the producer, retrying can create a **duplicate message**. That is why producer retries and consumer idempotency must go together. Publisher confirms also do not replace **routing** checks; unroutable messages can still be confirmed by the broker, so use `mandatory` + return handlers or an alternate exchange when required.

### 8.2. Consumer: Unacknowledged Messages Can Be Redelivered

When a connection drops, RabbitMQ can return unacknowledged messages to the queue for redelivery. After reconnect, the Java Client remaps delivery tags across recoveries to avoid sending acks with old-channel tags; acks using stale tags can be ignored.

For consumers, you should:

- Use **manual acknowledgement** after business logic completes, rather than `autoAck=true` for reliable work.
- Design idempotency by `eventId` or durable business key; never assume single delivery.
- Never persist a `deliveryTag` from an old connection/channel and expect it to remain valid after recovery.
- Handle retries, dead-lettering, and attempt limits if a message consistently fails; never let a poison message cause an infinite loop.

Calling `basicAck()` with a `deliveryTag` from an old delivery cannot confirm completion after a new connection is restored. The safe approach is accepting potential broker redelivery and detecting duplicates in the business layer.

## 9. Topology Recovery and Often-Overlooked Limits

Topology recovery restores exchanges, queues, bindings, and consumers that the client **recorded on the current connection**. It is not a configuration synchronization system across all applications.

For example, the application runs:

```java
Connection conn = factory.newConnection();
Channel ch = conn.createChannel();
ch.exchangeDeclare("orders.events", "topic", true);
ch.queueDeclare("billing.orders", true, false, false, null);
ch.queueBind("billing.orders", "orders.events", "orders.paid");
// If network drops while conn/ch are active, the client has data to recover.
```

The client records these declarations to replay them after a connection failure. However, keep in mind:

- If `ch` was already closed due to `406` before the network outage, **that channel is not recovered**; do not assume topology recovery fixes invalid declarations.
- If the application explicitly closes the channel used to declare a resource, do not assume the client will still automatically redeclare that resource after reconnect; manage declaring channel lifecycles properly.
- If a resource created by another application had its attributes modified, topology recovery may fail with new errors because the cached declaration is incompatible.
- With `exclusive` queues, `auto-delete` queues, and broker-generated names, carefully verify behavior when the old connection drops and recovery starts; server cleanup timing can cause race conditions.
- Do not manually re-register consumers in a way that competes with enabled topology recovery. If using **manual recovery**, configure clear ownership and dedicated policies for channels, topology, and consumers.

**Key distinction:** Topology recovery restores client-recorded structures **after a connection failure**. Resolving `PRECONDITION_FAILED` from mismatched queue schemas requires deliberate migration, not connection restarts.

## 10. Error-Handling Strategy for Long-Running Java Applications

A service can adopt the following structure per stage:

```mermaid
flowchart TD
    A["Service starts"] --> B["newConnection()"]
    B -->|"Fail, potentially transient"| C["Bounded retry + backoff + telemetry"]
    C -->|"Tries available"| B
    C -->|"Budget exhausted / config error"| F["Fail startup / not ready / alert"]
    B -->|"Connected"| D["Open channels; declare/check topology"]
    D -->|"404/406/403"| E["Inspect reason and fix contract / permissions"]
    E --> G["Create new channel after fix"]
    G --> D
    D -->|"Valid"| H["Start publisher/consumer"]
    H -->|"Network failure"| I["Auto recovery + readiness degraded"]
    I -->|"Recovered"| H
```

| Component | Recommended Behavior | Avoid |
| --- | --- | --- |
| Startup | Bounded `newConnection()` retries, timeouts, backoff, auth/config classification | Relying solely on `setAutomaticRecoveryEnabled(true)` |
| Long-lived connection | Automatic recovery and heartbeat/shutdown monitoring | Creating a connection per message |
| Channel | Retain channels matching task lifecycle; log shutdown reason | Reusing a broker-closed channel |
| Topology | Consistent declarations or centralized bootstrap; verify vhost/permissions | Deleting data-bearing queues just to bypass `406` |
| Publisher | Confirms + outbox/retry + idempotency key | Treating `basicPublish()` return as guaranteed delivery |
| Consumer | Manual ack + idempotent processing + controlled retry/DLX | Believing recovery guarantees exactly-once |
| Operations | Readiness, alerts, error metrics by phase and AMQP code | Counting every failure as "network unavailable" |

In production, size retry budgets to the application lifecycle and orchestrator restart policies. Avoid calling `Thread.sleep()` directly inside callback listeners if it blocks client callback or I/O threads; move long delays into a dedicated lifecycle component when needed.

## 11. Practice Lab: Simulating Three Failure Types

**Prerequisites:** Test RabbitMQ running at `localhost:5672`, Management plugin (optional), Java Client `amqp-client`, and a user authorized in a test vhost. Never intentionally create conflicts on production queues.

### Experiment A — Broker Not Started When Application Runs

1. Stop the test RabbitMQ broker; start `RabbitConnectionBootstrap` from section 4.
2. Observe `newConnection()` failing and the application-managed retry loop running.
3. Start RabbitMQ before the retry budget expires; verify the connection succeeds afterward.
4. Run again with `setAutomaticRecoveryEnabled(true)` but **without initial retry**: explain why the failed initial connect still never self-recovers.

**Expected conclusion:** Automatic recovery activates only after `newConnection()` succeeds at least once. Initial retries are the responsibility of the application/orchestrator.

### Experiment B — Disconnect While Consumer Is Running

1. Create a consumer keeping `Connection` and `Channel` open, with automatic recovery and topology recovery enabled plus shutdown/recovery listeners.
2. Send several messages with `eventId`; the consumer uses manual ack and an idempotent handler.
3. While the consumer is running, restart the test RabbitMQ broker or temporarily cut the network to simulate an outage.
4. Observe the reconnect cycle, when recovery listeners fire, consumer recovery, and redelivery of unacknowledged messages.
5. Attempt publishing during the outage: observe exceptions or unconfirmed outcomes; after recovery, use outbox/retry to verify data integrity.

**Expected conclusion:** Recovery restores eligible connections/channels/topology; producers and consumers still have to handle uncertain or redelivered messages.

### Experiment C — Channel Errors `404` and `406`

1. Run `ChannelFailureDemo`; confirm `queueDeclarePassive()` on a missing queue yields `404 NOT_FOUND`, closing the channel while keeping the connection usable.
2. On a **new channel**, declare a test queue `lab.queue.attr` with `durable=true`.
3. On **another channel**, attempt to redeclare `lab.queue.attr` with `durable=false`. Observe `406 PRECONDITION_FAILED`; do not retry on the closed channel.
4. Fix the attribute, create a **new channel**, and verify the declaration succeeds.
5. Wait several seconds with `setAutomaticRecoveryEnabled(true)` and confirm the library **does not automatically reopen channels closed by `404/406`**.

**Expected conclusion:** Fixing the root cause and opening a new channel is the application's responsibility; network retries do not fix AMQP semantic errors.

### Post-Lab Questions

1. Why does an initial `newConnection()` failure not trigger `RecoveryListener`?
2. When RabbitMQ restarts, when does topology recovery recreate consumers automatically and when does it not?
3. After `queueDeclarePassive()` returns `404`, can you continue using the closed `Channel`?
4. Why is changing `durable` from `false` to `true` via `queueDeclare` invalid?
5. If a publisher sent a message without receiving a confirm before disconnecting, what should it do after reconnect? Why must duplicates be tolerated?
6. How do `isHardError()`, `isInitiatedByApplication()`, and `getReason()` help classify errors?
7. A system has initial retries and automatic recovery, yet the consumer still fails with `ACCESS_REFUSED`. Where must the fix be made?

## 12. Quick Diagnostic Checklist During Incidents

| Check Step | Question | Action |
| --- | --- | --- |
| **1. Timing** | Has `newConnection()` succeeded at least once? | No: check initial retry; Yes: check network/shutdown |
| **2. Scope** | Did the `Connection` close or only a `Channel`? | Inspect shutdown listener and `ShutdownSignalException` |
| **3. Error code** | Is there `404`, `406`, `403`, `405`, or a specific reason? | Fix resource, attributes, or permissions; open new channel |
| **4. Recovery** | Are `handleRecoveryStarted`/`handleRecovery` logged? | Expect them only for network failures after connecting |
| **5. Topology** | Were exchange, queue, binding, and consumer actually restored? | Check Management UI/metrics; avoid duplicate consumer recreation |
| **6. Data** | Are there unconfirmed publishes or unacked deliveries? | Controlled retries, outbox, idempotency |
| **7. Readiness** | Is the service ready for traffic? | Mark not ready if a critical dependency remains broken |

## References

- [RabbitMQ — Java Client API Guide: Automatic Recovery From Network Failures](https://www.rabbitmq.com/client-libraries/java-api-guide#automatic-recovery-from-network-failures): recovery triggers, initial connection errors, channel recovery limits, topology recovery, and effects on publishing.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channel lifecycle and error codes `404`, `406`, `403`, `405`.
- [RabbitMQ Java Client — ShutdownSignalException Javadoc](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/ShutdownSignalException.html): `isHardError()`, `isInitiatedByApplication()`, `getReason()`.
- [RabbitMQ Java Client — Recoverable Javadoc](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Recoverable.html): listener notifying recovery start and completion.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): disconnections, publisher confirms, consumer acknowledgements, and delivery guarantee limits.

**Key takeaway:** `newConnection()` failing at startup needs **initial retries**. Established connections losing network fall under **automatic connection recovery**. Channels closed by `404/406/403` are protocol or configuration errors requiring **fixing the root cause and creating a new channel**. All three paths must be designed distinctly so a Java application with RabbitMQ recovers safely.
