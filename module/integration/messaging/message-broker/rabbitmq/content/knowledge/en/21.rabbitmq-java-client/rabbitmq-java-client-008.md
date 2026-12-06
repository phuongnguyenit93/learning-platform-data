# ShutdownListener, ReturnListener, and Client Lifecycle Monitoring

## Learning Objectives

In an asynchronous messaging system with RabbitMQ, Java producers and consumers need to know not only how to send and receive messages, but also **when a connection or channel stops working**, **why a message failed to reach a queue**, and **what happens after a connection is recovered**. This lesson uses the **RabbitMQ Java Client over AMQP 0-9-1** to explain two key callbacks:

- `ShutdownListener`: receives notification when a `Connection` or `Channel` closes, allowing you to record the reason and decide how to recover.
- `ReturnListener`: receives messages **returned as unroutable** when a publisher sends with `mandatory=true`.

After this lesson, you will be able to:

1. Distinguish connection and channel lifecycles, as well as closures initiated by the application, broker, network failures, or protocol errors.
2. Register `ShutdownListener`, inspect `ShutdownSignalException`, and write useful diagnostic logs.
3. Register `ReturnListener`, use `mandatory=true`, and handle `basic.return` for its intended purpose.
4. Distinguish between `basic.return`, publisher confirms `basic.ack/basic.nack`, consumer acknowledgements, and channel closure cases.
5. Monitor automatic recovery with `RecoveryListener` and build a strategy to resend uncertain messages without causing business errors.

> Scope: APIs `com.rabbitmq.client.Connection`, `Channel`, and listeners of the **RabbitMQ Java Client**. The RabbitMQ Stream Java Client has its own producer/consumer model and protocol; do not apply these AMQP 0-9-1 callbacks directly to native stream producers.

## 1. Why Must We Observe Client Lifecycle?

Suppose `checkout-service` publishes an `OrderCreated` event to the `orders.events` exchange with routing key `orders.created`. In practice, three very different scenarios can occur:

- **No queue receives the message** because the routing key matches no binding. Connection and channel remain healthy; this is a **routing** issue.
- **The channel is closed by the broker** because the application declared a queue with conflicting parameters or used a non-existent exchange. The connection may remain alive; this is typically a **protocol or application configuration** error.
- **The connection drops** due to network or broker disconnection. Channels depending on that connection are also affected; the client may start **automatic recovery**.

Do not handle all three scenarios with one generic retry loop. A connection drop may recover automatically, whereas a wrong routing key requires fixing topology or routing data; a channel closed due to `PRECONDITION_FAILED` requires fixing configuration rather than continuously resending.

### Objects and Signals

| Object / Callback | Where It Originates | What Question Does It Answer? |
| --- | --- | --- |
| `Connection` | AMQP/TCP connection to RabbitMQ | Does the application still have a communication link to the broker? |
| `Channel` | Logical AMQP session inside a connection | Are publish/consume operations usable on this session? |
| `ShutdownListener` | Can be registered on connection **and** channel | The resource just closed; who initiated the close and why? |
| `ReturnListener` | Registered on a publishing channel | Was a message sent with `mandatory` returned by the broker as unroutable? |
| Publisher confirms | Registered/awaited on a `confirmSelect()` channel | Did the broker issue an ACK/NACK for the publish? |
| `RecoveryListener` | Registered on a `Recoverable` object | When did automatic recovery start/finish? |
| Consumer acknowledgements | Consumer sends `basicAck`, `basicNack`, `basicReject` | How did the consumer handle the delivery? |

The three event groups—`ShutdownListener`, `ReturnListener`, and publisher confirms—all aid observability, yet they have **different semantics**. A publish confirmed with an ACK by the broker may still have been returned because no queue received it.

## 2. Connection and Channel Lifecycle

The RabbitMQ Java Client models the general connection/channel states:

```mermaid
flowchart LR
    A["OPEN<br/>Ready to process"] -->|"Application calls close()"| B["CLOSING<br/>Controlled shutdown"]
    B --> C["CLOSED<br/>Closed"]
    A -->|"Broker close, protocol error,<br/>network or I/O error"| C
    C -.->|"Eligible auto recovery:<br/>restores logical connection"| A
```

The dashed line illustrates **recovery for supported client objects**, not that every closed channel reopens automatically. The Java Client can retain connection/channel objects as proxies and restore the underlying physical connection; channels previously closed by protocol errors or explicit application close **are not automatically recovered**.

**Explicit close:** calling `channel.close()` or `connection.close()` during clean shutdown. `ShutdownListener` is still invoked; this is expected behavior. Closing a connection also stops its dependent channels.

**Broker-initiated close:** wrong arguments on queue declaration, accessing unauthorized resources, publishing to a non-existent exchange, or other AMQP errors. Depending on the error, the broker closes either the **channel** or the entire **connection**. Inspect the reason rather than only looking at a "connection closed" message.

**Network error or broker disconnect:** channels and connections lose communication. Java Client 5.x enables automatic connection recovery and topology recovery by default; the application must still handle uncertain publish outcomes during the outage.

**Checking `isOpen()`:** reflects state only at the exact instant of the call. Patterns like `if (channel.isOpen()) channel.basicPublish(...)` have a race condition because the channel can close right after the check. Perform the operation, handle exceptions, and monitor lifecycle events.

## 3. ShutdownListener: Knowing Which Resource Just Closed

Core API:

```java
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ShutdownListener;
import com.rabbitmq.client.ShutdownSignalException;

// connection and channel were created earlier.
ShutdownListener connectionListener = cause ->
    System.err.println("Connection closed: " + cause.getMessage());

ShutdownListener channelListener = cause ->
    System.err.println("Channel closed: " + cause.getMessage());

connection.addShutdownListener(connectionListener);
channel.addShutdownListener(channelListener);

// When no longer needed:
// connection.removeShutdownListener(connectionListener);
// channel.removeShutdownListener(channelListener);
```

`shutdownCompleted(ShutdownSignalException cause)` is the method of `ShutdownListener`. The callback fires when the resource transitions to the closed state. If you register a listener **after the object is already closed**, the callback may run immediately, so avoid logic assuming listeners only fire in the future.

### Interpreting ShutdownSignalException

`ShutdownSignalException` describes the characteristics of the closure:

| Method | Interpretation |
| --- | --- |
| `isInitiatedByApplication()` | `true` if the application initiated the shutdown; typically seen when calling `close()`. Distinguishes planned closes from failures. |
| `isHardError()` | `true`: close/error at the **connection** level; `false`: **channel** level. "Hard" here refers to AMQP scope classification, not absolute severity. |
| `getReason()` | AMQP method that caused closure, typically `AMQP.Channel.Close` or `AMQP.Connection.Close`; **may be `null`** on I/O/network errors. |
| `getCause()` | Underlying Java exception, useful when socket/I/O errors leave `getReason()` unset. |
| `getReference()` | Related connection/channel object; helps identify where the event originated. |
| `getMessage()` | Summary description for diagnostics; do not parse this string to drive business control flow. |

Example shared logging helper:

```java
import com.rabbitmq.client.ShutdownSignalException;

private static void logShutdown(
        String resourceName, ShutdownSignalException cause) {

    String initiator = cause.isInitiatedByApplication()
            ? "application"
            : "broker-or-network";

    String scope = cause.isHardError()
            ? "connection"
            : "channel";

    Object amqpReason = cause.getReason();
    Throwable underlyingCause = cause.getCause();

    System.err.printf(
            "Shutdown resource=%s scope=%s initiator=%s "
            + "amqpReason=%s underlyingCause=%s%n",
            resourceName,
            scope,
            initiator,
            amqpReason == null ? "none" : amqpReason,
            underlyingCause == null ? "none" : underlyingCause);
}
```

When analyzing failures, prioritize recording **client instance name**, connection name, channel number, timestamp, error type, and AMQP reply code and reply text if present. Avoid writing full payloads or credentials into logs. In multi-instance systems, attach correlation IDs to publishes for cross-referencing.

### How Do Channel Closure and Connection Closure Differ?

Suppose a channel calls `queueDeclare("orders.q", true, ...)` while `orders.q` already exists with `durable=false`. The broker may return `PRECONDITION_FAILED` and close that **channel**. The connection can remain open; the channel's `ShutdownListener` receives the signal and that channel can no longer be used to publish. The application must fix the topology definition or configuration deployment, then open a new channel if appropriate.

Conversely, if the broker shuts down or the socket breaks, the connection and all associated channels are affected. In this case, the application must monitor recovery and reconcile unconfirmed publishes. Simply catching every `ShutdownSignalException` and immediately calling `createChannel()` will not fix permission, topology, or network errors.

## 4. ReturnListener: Receiving Unroutable Messages

In AMQP 0-9-1, messages go through an exchange before reaching matching queues via bindings. When a publisher sets `mandatory=true` and the message cannot be routed to any queue, the broker returns the message using `basic.return` and the Java Client invokes the corresponding `ReturnListener`.

Example:

```text
Direct exchange: orders.events
Binding: orders.created -> orders.created.q

Publish(routingKey = "orders.created", mandatory = true)
  -> Routed to orders.created.q.

Publish(routingKey = "orders.cancelled", mandatory = true)
  -> No matching binding.
  -> Broker sends basic.return (e.g., 312 NO_ROUTE).
  -> ReturnListener is invoked.
```

**Conditions to remember:**

1. `ReturnListener` is registered **on the publishing channel**, not globally for the whole application.
2. If published with `mandatory=false` (including the `basicPublish(exchange, key, props, body)` overload), an unroutable message may be dropped by the broker **without firing `basic.return`**.
3. If the exchange has an **alternate exchange** and the message routes to a queue via that branch, it may not be returned.
4. `basic.return` differs from publishing to a **non-existent exchange**: publishing to a missing exchange typically triggers a protocol error and closes the channel.
5. `basic.return` does not report consumer exceptions, TTL expiration, dead-lettering, or business-level rejection from a queue. Those are tracked by other mechanisms.

### Registering a ReturnListener in Java

`ReturnListener` provides `handleReturn(replyCode, replyText, exchange, routingKey, properties, body)`:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.ReturnListener;

channel.addReturnListener(new ReturnListener() {
    @Override
    public void handleReturn(
            int replyCode,
            String replyText,
            String exchange,
            String routingKey,
            AMQP.BasicProperties properties,
            byte[] body) {

        String messageId = properties == null
                ? "unknown"
                : properties.getMessageId();

        System.err.printf(
                "Unroutable messageId=%s code=%d text=%s "
                + "exchange=%s routingKey=%s bytes=%d%n",
                messageId, replyCode, replyText,
                exchange, routingKey, body.length);
        // Production: forward failure event to an internal queue
        // or durable storage; avoid heavy processing inside the callback.
    }
});

// This overload enables mandatory:
channel.basicPublish("orders.events", "orders.cancelled",
        true, properties, payload);
```

Modern Java Client 5.x releases also offer `addReturnListener(ReturnCallback)` to accept a single-argument lambda wrapping return details. If using a lambda directly causes compiler overload ambiguity, specify the `ReturnCallback` type or use `ReturnListener` as shown.

### ReturnListener Does Not Replace Publisher Confirms

This is the most easily misunderstood point:

```mermaid
sequenceDiagram
    autonumber
    participant P as Java publisher
    participant E as Exchange
    P->>E: basic.publish(mandatory=true, unmatched key)
    E-->>P: basic.return (NO_ROUTE)
    Note over P: ReturnListener: routing failed
    E-->>P: basic.ack (publisher confirm)
    Note over P: Confirm ACK does not mean a queue received it
```

Per protocol, the broker sends `basic.return` **before** the corresponding publisher confirm ACK/NACK. A confirm ACK means the broker processed the publish according to confirm semantics, not that a queue received it. Therefore, a single publish can receive **return + confirm ACK** and still be a **failure under a business requirement that a target queue must exist**.

When publishing many messages concurrently, correlate `messageId`, business event IDs, returns, and publisher confirms into **application publish state**. Software must persist both routing and confirm outcomes to determine final success; a single log line in a callback is insufficient for high-reliability workflows.

## 5. Complete Example: Publisher with Lifecycle Monitoring Listeners

The example below uses RabbitMQ Java Client 5.x against a broker at `localhost:5672`. Default client credentials are suitable only for loopback demos if permitted by the broker; real deployments must load credentials, vhost, and TLS from secure configuration. Place this code in `ClientLifecycleDemo.java` in a project with `com.rabbitmq:amqp-client`.

The program declares the exchange/queue/binding, attaches both listeners, enables recovery and publisher confirms, publishes a UTF-8 JSON message, and keeps the process alive until Enter is pressed so you can observe close or recovery events. You can pass a routing key as a command-line argument:

- No argument: `orders.created`, which has a target queue.
- Pass `orders.missing`: intentionally creates an unroutable message to trigger `ReturnListener`.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.Recoverable;
import com.rabbitmq.client.RecoveryListener;
import com.rabbitmq.client.ReturnListener;
import com.rabbitmq.client.ShutdownSignalException;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

public final class ClientLifecycleDemo {
    private static final String EXCHANGE = "orders.events";
    private static final String QUEUE = "orders.created.q";
    private static final String ROUTING_KEY = "orders.created";

    public static void main(String[] args) throws Exception {
        String routingKey =
                args.length == 0 ? ROUTING_KEY : args[0];

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setRequestedHeartbeat(30);
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);

        try (Connection connection =
                     factory.newConnection("orders-lifecycle-demo");
             Channel channel = connection.createChannel()) {

            // 1. Monitor connection and channel closures.
            connection.addShutdownListener(
                    cause -> logShutdown("connection", cause));
            channel.addShutdownListener(
                    cause -> logShutdown("channel", cause));

            // 2. Monitor automatic recovery.
            if (connection instanceof Recoverable) {
                ((Recoverable) connection).addRecoveryListener(
                        new RecoveryListener() {
                            @Override
                            public void handleRecoveryStarted(
                                    Recoverable recoverable) {
                                System.err.println(
                                        "Connection recovery started");
                            }

                            @Override
                            public void handleRecovery(
                                    Recoverable recoverable) {
                                System.out.println(
                                        "Connection recovery completed");
                            }
                        });
            }

            // 3. Topology: direct exchange -> queue.
            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                    QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);

            // 4. Receive returned messages when mandatory=true.
            channel.addReturnListener(new ReturnListener() {
                @Override
                public void handleReturn(
                        int replyCode,
                        String replyText,
                        String returnedExchange,
                        String returnedRoutingKey,
                        AMQP.BasicProperties properties,
                        byte[] body) {

                    String id = properties == null
                            ? "unknown" : properties.getMessageId();

                    System.err.printf(
                            "RETURN id=%s code=%d text=%s "
                            + "exchange=%s key=%s bytes=%d%n",
                            id, replyCode, replyText,
                            returnedExchange, returnedRoutingKey,
                            body.length);
                }
            });

            // 5. Producer confirms.
            channel.confirmSelect();

            String eventId = UUID.randomUUID().toString();
            String json = "{\"eventType\":\"OrderCreated\","
                    + "\"description\":\"Đơn hàng đã tạo\","
                    + "\"eventId\":\"" + eventId + "\"}";

            byte[] body = json.getBytes(StandardCharsets.UTF_8);

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .deliveryMode(2)
                            .messageId(eventId)
                            .build();

            // 6. mandatory=true so the broker returns the message
            // when no queue receives it.
            channel.basicPublish(
                    EXCHANGE, routingKey, true, props, body);

            // 7. Wait for confirm; ACK does not imply routed.
            channel.waitForConfirmsOrDie(5_000);

            System.out.println("Publisher confirm completed. id="
                    + eventId + ", routingKey=" + routingKey);
            System.out.println(
                    "Press Enter to finish and close resources.");

            // Keep demo alive long enough to observe close / recovery.
            System.in.read();
        }
    }

    private static void logShutdown(
            String resource, ShutdownSignalException cause) {
        System.err.printf(
                "SHUTDOWN resource=%s appInitiated=%s "
                + "connectionLevel=%s reason=%s cause=%s%n",
                resource,
                cause.isInitiatedByApplication(),
                cause.isHardError(),
                cause.getReason(),
                cause.getCause());
    }
}
```

When passing `orders.missing`, expect **RETURN** to appear because the sample binding only declares `orders.created`. The program may still print `Publisher confirm completed`: that is the confirm outcome and **does not prove routing succeeded**. Because callbacks can run on different threads, the order of `println` lines does not necessarily reflect the exact order of AMQP frames; distinguish **protocol event order** from **console output order**.

The program exits when Enter is pressed; `try-with-resources` closes the channel and then the connection. Shutdown callbacks show `appInitiated=true` for intentional closes, which is expected. Note that if the channel/connection fails before reaching `System.in.read()`, the program may throw an exception and exit early; this is a diagnostic demo, not a service with an infinite processing loop.

## 6. Automatic Recovery: Monitoring and Understanding Limitations

Java Client 5.x enables **automatic connection recovery** and **topology recovery** by default. On unexpected connection failures such as socket errors, heartbeat timeouts, or I/O failures, the client can reconnect and restore managed channels, listeners, publisher-confirm mode, and client-tracked queues/exchanges/bindings/consumers. These events can be observed via `RecoveryListener`:

```java
import com.rabbitmq.client.Recoverable;
import com.rabbitmq.client.RecoveryListener;

if (connection instanceof Recoverable) {
    ((Recoverable) connection).addRecoveryListener(
        new RecoveryListener() {
            @Override
            public void handleRecoveryStarted(
                    Recoverable recoverable) {
                System.out.println("Recovery started");
            }

            @Override
            public void handleRecovery(
                    Recoverable recoverable) {
                System.out.println("Recovery finished");
            }
        });
}
```

**Recovery does not cover every failure:**

| Scenario | Appropriate Expectation |
| --- | --- |
| Connection succeeded, then network drops | Automatic recovery can trigger and attempt reconnection. |
| First call to `factory.newConnection()` fails | **No automatic recovery for initial connection creation**; the application needs bounded/backoff retries at bootstrap. |
| Application explicitly calls `connection.close()` | Does not trigger automatic recovery. |
| Channel closed by broker due to `PRECONDITION_FAILED` or missing resource | Does not automatically recover a channel closed for this reason; fix the cause, then create a new channel if appropriate. |
| Client is recovering while publisher calls `basicPublish` | May be rejected with an exception; the client **does not keep an internal buffer to replay automatically**. |
| Connection drops after `basicPublish` but before confirm | **Uncertain** whether the broker stored the message; the application must handle confirmation and safe retries. |

In production, pair publisher confirms with a **replayable message source** (an outbox or durable store). If confirm is missed due to network loss, preserve the event ID on retry so consumers can process idempotently. Never republish payloads directly inside `ShutdownListener` or `RecoveryListener`; forward signals as work for a publisher coordinator and publish only when operational conditions are healthy.

### Do Not Block I/O Threads in Callbacks

Callbacks may be invoked by the Java Client on communication or event-dispatch threads. Therefore:

- Log/record metrics concisely and thread-safely; never `sleep`, wait synchronously for confirms, or perform bulk retries inside listeners.
- When needing to persist a returned message, consider pushing needed data to a bounded internal queue or dedicated persistence; define clear behavior if the internal buffer fills up.
- Ensure callback logic does not break processing with unhandled exceptions; configure an `ExceptionHandler` when you need to observe exceptions thrown inside callbacks/consumers.
- Manage listeners attached to **the actual resources in use**; avoid registering duplicate callbacks if application logic recreates channels manually.

## 7. Designing Reliable Publish State Tracking

For publishers requiring reliability, track state by **business event ID** across two independent dimensions: whether the broker confirmed the publish, and whether it routed to a destination queue.

| Observed Event | What Can Be Concluded With Certainty | Reasonable Handling |
| --- | --- | --- |
| `basic.return` with `NO_ROUTE` | Message was returned because no destination queue matched under `mandatory`. | Check exchange/binding/routing key; retain message and report routing failure. |
| Publisher `basic.ack`, **no return** under full observation | Broker confirmed the publish; storage durability depends on target queue and message mode. | Mark publish successful only after evaluating both routing and confirm outcomes. |
| Publisher `basic.nack` | Broker could not take responsibility for the publish. | Retain event, retry with bounded backoff, preserve business ID. |
| Connection drop or timeout before confirm | Publish outcome is **indeterminate**; broker may have received/stored it. | Keep event unfinished; once healthy, safely retry with idempotency. |
| `ShutdownListener` reports channel closed due to config error | Channel is unusable; further sends on it will fail. | Diagnose, fix topology/permissions, create a new channel if appropriate. |
| `RecoveryListener` reports completion | Supported connections/channels have completed recovery. | Reopen publishing flow per application state and reconcile uncertain in-flight messages. |

**Caution when concluding "no return":** The absence of a return log is **not enough** to claim routing succeeded if the listener registered late, the process crashed, callbacks lagged, or tracking was incomplete. At high throughput, correlate returns with channel confirms and manage unsettled events systematically.

### Monitoring with Metrics and Logs

Useful operational metrics:

- Connection/channel shutdown counts by `initiator` and error type, along with `unexpected shutdown` rate.
- `basic.return` counts by exchange, routing key group, and reply code; avoid attaching event IDs directly as metric labels due to high cardinality.
- Recovery start/finish counts, recovery duration, and connection unavailability duration.
- Messages awaiting confirm, confirm latency, `nack`, retries, and unpublished outbox backlog.
- Returned messages without a fallback path, plus remaining store items awaiting replay.

RabbitMQ Management UI and Prometheus/Grafana help observe connections, channels, message rates, and broker statistics. However, only the **publisher application** has full context on event IDs, routing errors, retry decisions, and business state.

## 8. Hands-On Verification Exercises

Use a test broker, queue `orders.created.q`, and the `ClientLifecycleDemo` example in section 5. For each exercise, record logs, outcomes, and explanations:

**Exercise 1 — Intentional Close.** Run the program with the default routing key; after receiving the confirm, press Enter. Verify `ShutdownListener` runs on the channel/connection and `isInitiatedByApplication()` reflects application-initiated closure.

**Exercise 2 — Return Due to Wrong Routing Key.** Run the program with argument `orders.missing`. Observe `RETURN`, the reply code (typically `312 / NO_ROUTE`), and then the confirm. Explain why a confirm ACK can appear alongside a return.

**Exercise 3 — Disable Mandatory.** Change `true` in `basicPublish` to `false` in the lab environment and send the wrong routing key again. Explain why no return callback fires and the consequences of relying solely on confirms to detect routing failures.

**Exercise 4 — Channel Error.** In a test copy of the code, trigger an incompatible queue declaration against an existing queue or publish to a non-existent exchange. Observe channel shutdown and `getReason()`; use dedicated lab topology only to avoid affecting real data.

**Exercise 5 — Connection Loss and Recovery.** Keep the program running, temporarily interrupt the broker connection in the lab or restart the lab broker. Check shutdown/recovery callbacks and publishing behavior. Record any unconfirmed publishes if applicable.

**Exercise 6 — Safe Retry.** Build a small outbox (a database table or file in the lab) holding event IDs and payloads. Simulate a publish sent before confirm arrives. After recovery, replay the event with the **same business ID** and demonstrate that the consumer needs its own idempotency mechanism to avoid double-applying business updates.

### Sample Results Recording Table

| Experiment | `ReturnListener` Fired? | `ShutdownListener` Fired? | Publisher ACK? | Conclusion |
| --- | --- | --- | --- | --- |
| Valid key, no errors | Not expected | On app close | Yes, when confirms enabled | Broker confirmed message; check consumer to confirm business target. |
| Wrong key, `mandatory=true` | Yes, if no alternate route | On app close | Can ACK | Message returned as unroutable. |
| Wrong key, `mandatory=false` | No | On app close | Can ACK | No return notice; risk of silent routing loss. |
| Channel-level protocol error | Not necessarily | Yes, on channel | Not necessarily | Fix root cause of channel closure. |
| Disconnection | Not necessarily | May fire on connection/channel | May not be received | Publish outcome indeterminate; monitor recovery. |

> In lab environments, callbacks may not print in exact console line order across multiple threads. Use timestamps, connection/channel names, event IDs, and broker logs to correlate events. Never restart or destroy production resources for exercises.

## 9. Common Implementation Mistakes

**Using ReturnListener without enabling mandatory.** The listener registers fine, yet the broker will normally not return unroutable messages. Use `basicPublish(exchange, routingKey, true, props, body)` to detect such routing errors.

**Treating every shutdown callback as a critical failure.** Application `close()` also produces a shutdown signal. Always check `isInitiatedByApplication()` and the cause before alerting.

**Confusing confirm ACK with queue delivery.** With mandatory unroutable messages, the broker can return and then ACK. Checking only confirms leads to false success markers.

**Assuming auto recovery buffers and resends messages.** The client does not buffer publishes during outages; unconfirmed publishes must be protected by an application outbox, confirms, and idempotent retries.

**Trying to recover a protocol-closed channel as a network error.** A channel closed by `PRECONDITION_FAILED` will not be recovered automatically by the client. Fix the configuration mismatch first.

**Using `isOpen()` as the sole guard.** State can change right after the check; you must still handle exceptions and callback outcomes.

**Republishing inside callbacks.** Callbacks run in contexts needing fast return; network calls, heavy I/O, blocking locks, or republishing on the same channel easily cause stalls and race conditions.

**Registering listeners repeatedly on every recovery.** Since the client restores registered listeners automatically, manually re-registering them can produce duplicate logs/alerts. Manage listeners cleanly according to channel/connection lifecycles.

## 10. Self-Check Questions

1. What is the difference between a connection `ShutdownListener` and a channel `ShutdownListener`? When does only the channel close?
2. What do `isHardError()` and `isInitiatedByApplication()` indicate, respectively?
3. Why can `getReason()` be `null` when a connection drops?
4. Why can calling `channel.isOpen()` before `basicPublish(...)` still encounter errors?
5. When does RabbitMQ send `basic.return`? How does the `mandatory` flag affect it?
6. How can a message both be returned with `NO_ROUTE` and receive a publisher confirm ACK?
7. Does automatic recovery apply when the initial `newConnection()` fails or when a channel closes due to `PRECONDITION_FAILED`?
8. If a connection breaks between `basicPublish` and publisher confirm, why must the application retain the event ID and have an idempotent consumer?
9. What data should be included in logs/metrics without exposing payloads or causing high cardinality?

## References

- [RabbitMQ — Java Client API Guide: Handling Unroutable Messages, Shutdown Protocol, Automatic Recovery](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ Java Client Javadoc — Channel](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html)
- [RabbitMQ Java Client Javadoc — ShutdownSignalException](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/ShutdownSignalException.html)
- [RabbitMQ Java Client Javadoc — ReturnListener](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/ReturnListener.html)
