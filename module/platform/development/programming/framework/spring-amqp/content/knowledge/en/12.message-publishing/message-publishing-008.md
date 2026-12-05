# Publish Failures Before Connecting, on Closed Channels, or When Broker Rejects

## 1. Why is a publish call alone not enough to prove successful delivery?

With **Spring AMQP** and RabbitMQ, an application typically calls `RabbitTemplate.convertAndSend(...)` to emit a message, RabbitMQ uses an **exchange**, **routing key**, and **bindings** to route it to a **queue**, and `@RabbitListener` processes it asynchronously.

However, "calling send without throwing an exception" **does not mean** "the message reached the right queue" or "the consumer finished processing." A publish command can fail at multiple stages:

1. **Before a usable connection exists:** unable to establish a TCP/AMQP connection or borrow a connection/channel.
2. **When a channel closes or becomes invalid:** the broker closes the channel due to a protocol error, missing exchange, insufficient permissions, or the connection drops mid-send.
3. **When the broker rejects the publish:** RabbitMQ sends a **publisher confirm NACK** for a publish; this is neither a converter error nor a consumer ACK.
4. **When the broker accepts the publish but cannot route it:** the message has no destination queue; with `mandatory=true`, RabbitMQ sends **`basic.return`**. The publisher confirm may still be an **ACK**.
5. **When the send may have succeeded but the connection drops before the confirm arrives:** the application enters an **uncertain state** (*unknown outcome*). Blind retries can create duplicate messages.

The goal of this lesson in the **Message Publishing** chapter is to accurately distinguish these scenarios, choose the right observability signals, and build a reliable publishing flow using **`RabbitTemplate`**, publisher confirms/returns, controlled retries, transactional outbox, and idempotent consumers.

The examples use **RabbitMQ AMQP 0-9-1** and standard Spring AMQP APIs: `RabbitTemplate`, `CachingConnectionFactory`, `RabbitAdmin`, and `@RabbitListener`. Do not assume these confirmation APIs apply identically to AMQP 1.0 clients.

## 2. Publishing flow and potential failure points

~~~mermaid
flowchart TD
    A["App creates event with eventId"]
    B{"Can acquire connection/channel?"}
    C["RabbitTemplate publishes to exchange"]
    D{"Broker accepts publish?"}
    E{"Exchange routes to queue?"}
    F["Message enters queue"]
    G["Consumer receives and processes"]
    H["Consumer ACK"]
    L1["Connection/channel checkout error"]
    L2["Channel/connection closed"]
    L3["Publisher confirm NACK"]
    L4["Unroutable: basic.return if mandatory"]
    U["No confirm received:<br/>outcome unknown"]
    A --> B
    B -- "No" --> L1
    B -- "Yes" --> C
    C -. "Connection/channel lost" .-> L2
    C --> D
    D -- "NACK" --> L3
    D -- "Unknown due to lost confirm" --> U
    D -- "ACK" --> E
    E -- "Has destination queue" --> F --> G --> H
    E -- "None" --> L4
~~~

The diagram shows **logical decision points**, not a strict ordering guarantee for every individual AMQP frame. In AMQP 0-9-1, network publishing and receiving confirms/returns can happen **asynchronously**. Notably, an unroutable publish may emit **`basic.return` before the confirm ACK**; a channel error can also be detected after `convertAndSend` has already returned.

### Signals that must not be equated

| Signal | Emitted by | What it tells you | What it does NOT guarantee |
| --- | --- | --- | --- |
| **Exception calling `convertAndSend`** | Spring/Java client | Sending or acquiring a connection/channel failed on the client side or while handling an error response. | Does not always prove the broker never received the message if failure happened after bytes may have been written. |
| **Publisher confirm ACK/NACK** | RabbitMQ → publisher | Broker accepted or rejected the publish per publisher confirms semantics. | That a consumer finished business logic; ACK also does not prove a destination queue existed unless routing is checked. |
| **Returned message (`basic.return`)** | RabbitMQ → publisher | When published with `mandatory=true`, the broker could not route the message under matching conditions. | A broker NACK; a return can still be accompanied by a publisher confirm ACK. |
| **Consumer ACK/NACK** | Listener/container → RabbitMQ | Confirms or rejects **one delivery** on the consumer side. | The producer's publisher confirm state. |

## 3. Failures before an active connection exists

### 3.1. Common causes

`RabbitTemplate` normally acquires a connection/channel from `CachingConnectionFactory` when sending. If no connection resource can be obtained, publishing can fail synchronously.

| Situation | Typical symptom | What to check |
| --- | --- | --- |
| RabbitMQ not running or wrong hostname/port | `AmqpConnectException`, socket/connection refused | Whether broker is running, DNS, port, firewall, security group. |
| Authentication/vhost failure | AuthN/AuthZ error opening connection; broker may close connection | Username/password, vhost, permissions, RabbitMQ logs. |
| Invalid TLS/certificate | TLS handshake, trust store, or hostname validation failure | Scheme/port, certificate, CA, trust store, and hostname. |
| Broker or network hop unresponsive | Connection timeout, heartbeat/IO errors | Network latency, configured timeouts, broker load. |
| Channel pool bounded and exhausted | `AmqpTimeoutException` checking out a channel | `channelCacheSize` combined with `channelCheckoutTimeout`, active channel count. |

If a connection was **genuinely never established**, the message could not have been published over that connection. Still, do not lump every `AmqpException` into "definitely not sent": if the error happened **during or after writing to the socket**, the broker may have already received the data.

### 3.2. Example connection timeout configuration

With **Spring Boot 3.x** and RabbitMQ AMQP 0-9-1:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
}
~~~

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
    connection-timeout: 5s
    requested-heartbeat: 20s
~~~

`connection-timeout` bounds how long establishing a connection may wait; `requested-heartbeat` detects dead connections and is **not a timeout for waiting on publisher confirms**. Tune these values for your network, broker, and system requirements rather than copying them blindly to production.

By default RabbitMQ normally restricts `guest` to loopback connections. In production, use dedicated accounts/vhosts/permissions, TLS, and a proper secret store.

### 3.3. By default, RabbitTemplate is not an offline queue

When RabbitMQ is unavailable, calling `RabbitTemplate.convertAndSend` **does not buffer messages locally in a durable queue** to "send later when the network returns." Spring can re-establish connections on subsequent operations, but unsent events must be **persisted and rescheduled** by the application if none may be dropped.

Options:

- For transient operations, retry connecting with **backoff, bounded attempts**, and appropriate timeouts.
- For critical business events that must not be lost, write the event to a database/outbox first; a worker attempts publishing repeatedly and marks it complete only upon strong broker confirmation.
- When send status is **uncertain**, keep the same `eventId` across retries and rely on idempotent consumers.

## 4. Channel closed during publish: causes and consequences

One TCP connection can multiplex multiple **AMQP channels**. RabbitMQ can **close a single channel** on certain protocol control errors without tearing down the whole connection; losing the connection, however, affects every channel on it.

### 4.1. Declaration/routing errors that can close a channel

| Error | Example | Typical response |
| --- | --- | --- |
| Publishing to a non-existent exchange | `convertAndSend("missing.exchange", "order.created", payload)` | `404 NOT_FOUND`, broker closes the channel. |
| Insufficient permissions on exchange | Account can log into vhost but lacks publish permission on exchange | `403 ACCESS_REFUSED` or corresponding permission error; may close channel. |
| Redeclaring queue/exchange incompatibly | Existing queue is `durable=true` while code declares same name with `durable=false` | `406 PRECONDITION_FAILED`, declaring channel is closed. |
| Using an already invalidated channel | Connection dropped or channel previously closed by broker | Client detects shutdown/IO exception; Spring may open a new channel on the next operation. |
| Exceeding broker-negotiated channel limit | Opening too many channels on one connection | Channel/connection open error or resource management failure depending on timing. |

**Key distinction:** Publishing to an **existing exchange with no matching queue binding** usually **does not close the channel**. That is an **unroutable message**, handled via `mandatory`/`basic.return`. Publishing to a **non-existent exchange** is a **`NOT_FOUND`** error that typically closes the channel.

### 4.2. Why can the exception surface on a later call?

`basic.publish` writes a frame over the network. The broker can respond with a channel-close frame *after* Java has already flushed its write buffer. Therefore:

~~~java
// Error example: exchange does not exist in the current vhost.
rabbitTemplate.convertAndSend(
        "exchange.does.not.exist",
        "order.created",
        "ORD-1001"
);
~~~

Never assume the statement above **always throws an exception on that exact line**. Depending on timing and configuration, the channel closure may appear in a shutdown listener/log, show up in a publisher confirm, or impact a subsequent operation.

For reliable signaling, enable **publisher confirms** and attach **`CorrelationData`** per send. You must still account for the **`UNKNOWN`** state if the connection dies before the confirm arrives.

### 4.3. Channel cache cannot rescue a failed publish

`CachingConnectionFactory` reuses healthy channels; a channel physically closed by an error will not be reused as healthy. Spring can acquire or open another channel for the next operation, which **does not prove the failed operation's message was saved by the broker**.

A retry strategy of "grab a new channel and publish again" must reuse **the same event ID** and recognize it is retrying an event with an unknown outcome. Do not mint a brand-new business message on every retry of the same event.

## 5. Broker NACK differs from returned messages

### 5.1. Publisher confirms: ACK and NACK

RabbitMQ AMQP 0-9-1 provides publisher confirms so the broker reports publish outcomes. In Spring Boot, enable:

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
~~~

With `correlated`, the application can match confirms with the send call's `CorrelationData`. Two primary outcomes:

- **ACK:** The broker processed the publish according to target exchange/queue semantics. For persistent messages to durable queues, the broker provides persistence guarantees per queue type and policy.
- **NACK:** The broker could not process the publish successfully; this is an **uncommon** event, not the standard signal for a wrong routing key. Record any reason/cause and inspect broker health.

**A publisher NACK is not consumer `basic.nack` used to reject a delivery.** The two confirm two different stages.

### 5.2. Unroutable messages: usually a return, not a NACK

Suppose exchange `orders.events` exists but has no binding matching routing key `unknown.key`. If the producer publishes:

~~~java
rabbitTemplate.convertAndSend(
        "orders.events",
        "unknown.key",
        "ORD-1001"
);
~~~

The result depends on `mandatory`:

| Publish setting | Exchange exists | Matching queue exists | Outcome |
| --- | --- | --- | --- |
| `mandatory=false` | Yes | No | Message is normally dropped if no alternate exchange handles it; publisher may still receive **confirm ACK**. |
| `mandatory=true` | Yes | No | Broker sends **`basic.return`** (typically `312 NO_ROUTE`), and publisher confirm may still be **ACK**. |
| `mandatory=true` | Yes | Yes | Message is routed; no `basic.return` for missing queue. |
| Any `mandatory` | **No** | N/A | Broker normally closes the channel with `404 NOT_FOUND`; this is **not** a normal `basic.return`. |

If the exchange has an **alternate exchange**, the broker can route the message via that fallback path; inspect the entire topology rather than concluding "no return means it entered the main queue." `mandatory` and publisher confirms are **separate** observation mechanisms.

### 5.3. Return and confirm ACK can appear together

~~~mermaid
sequenceDiagram
    autonumber
    participant P as RabbitTemplate publisher
    participant B as RabbitMQ exchange
    participant Q as Intended queue
    P->>B: basic.publish mandatory=true<br/>routingKey=missing.key
    Note over B,Q: No matching binding
    B-->>P: basic.return 312 NO_ROUTE
    B-->>P: publisher confirm ACK
    Note over P: Broker processed publish but<br/>did not route to requested queue
~~~

In Spring AMQP versions supporting correlated confirms, the returned message for the same send is processed before the corresponding confirm future completes, letting you inspect both **confirm** and **return**. When logging, include the **same event ID** so callbacks from different publishes are never confused.

## 6. Setting up the Spring AMQP lab environment

### 6.1. Durable topology for the example

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersMessagingTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.created.q";
    public static final String ROUTING_KEY = "order.created";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding ordersBinding(Queue ordersQueue, DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }
}
~~~

A properly configured `RabbitAdmin` can declare the exchange, queue, and binding from Spring beans once connected. After initial connection failures, verify the **topology was actually created** before assuming publishes have a destination. Declaring a durable queue only preserves the definition across broker restarts while data remains intact; it does not replace quorum queue replication guarantees.

### 6.2. Configuring publisher confirms and returns

Combined into an `application.yml`:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
    connection-timeout: 5s
    requested-heartbeat: 20s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

All three properties belong together when detecting routing failures on the producer:

1. `publisher-confirm-type: correlated`: receives ACK/NACK outcomes linked to `CorrelationData`.
2. `publisher-returns: true`: enables returned message handling in `RabbitTemplate`.
3. `template.mandatory: true`: instructs the broker to return messages with no destination queue via `basic.return`.

This is **producer configuration**, not consumer ACK configuration. If using a different Spring Boot version, verify property names for your exact release and avoid mixing AMQP 0-9-1 and AMQP 1.0 starters.

## 7. Example classifying the outcome of a publish

### 7.1. Attaching an event ID and awaiting the confirm future

The Java example below targets Spring AMQP 3.x / Spring Boot 3.x (equivalent confirmation APIs exist in other supported Spring AMQP versions). The idea is a logical event with an immutable `eventId` across retries.

~~~java
import java.util.concurrent.CompletableFuture;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ReliableOrderPublisher {

    private final RabbitTemplate template;

    public enum State {
        CONFIRMED_NOT_RETURNED,
        UNROUTABLE,
        NACKED,
        UNKNOWN
    }

    public record PublishOutcome(
            String eventId, State state, String detail) {}

    public ReliableOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public CompletableFuture<PublishOutcome> publish(
            String orderId, String eventId) {

        CorrelationData data = new CorrelationData(eventId);

        try {
            template.convertAndSend(
                    OrdersMessagingTopology.EXCHANGE,
                    OrdersMessagingTopology.ROUTING_KEY,
                    orderId,
                    message -> {
                        var props = message.getMessageProperties();
                        props.setMessageId(eventId);
                        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                        return message;
                    },
                    data
            );
        } catch (AmqpException sendError) {
            // Conservative: a synchronous error does not always prove the broker did not receive it.
            return CompletableFuture.completedFuture(
                    new PublishOutcome(
                            eventId, State.UNKNOWN, sendError.toString()));
        }

        return data.getFuture().handle((confirm, error) -> {
            if (error != null || confirm == null) {
                return new PublishOutcome(
                        eventId, State.UNKNOWN,
                        error == null ? "No confirm" : error.toString());
            }

            if (!confirm.isAck()) {
                return new PublishOutcome(
                        eventId, State.NACKED, confirm.getReason());
            }

            if (data.getReturned() != null) {
                return new PublishOutcome(
                        eventId, State.UNROUTABLE,
                        data.getReturned().getReplyText());
            }

            return new PublishOutcome(
                    eventId, State.CONFIRMED_NOT_RETURNED,
                    "Broker confirmed; no basic.return received");
        });
    }
}
~~~

This code demonstrates **classifying publish signals**, without implementing a scheduler, database outbox, or timeout for a stalled future. In production, enforce a **confirmation deadline** per application policy: if no confirm arrives before the deadline, transition the event to a reconciliation state (*UNKNOWN*) and reprocess safely. Never block an HTTP request thread indefinitely.

**Why name it `CONFIRMED_NOT_RETURNED` instead of `DELIVERED`?** A broker ACK plus no return still does not prove `@RabbitListener` finished, nor does it necessarily prove a specific queue received it if alternate topologies or special settings exist. It only reflects what is observable at the **publish stage**.

### 7.2. Using the result on the caller side

~~~java
// Inside a service/controller that injects ReliableOrderPublisher publisher:
publisher.publish("ORD-1001", "evt-1001")
        .whenComplete((outcome, failure) -> {
            if (failure != null) {
                // Record UNKNOWN and reconcile; do not silently drop the event.
                return;
            }

            switch (outcome.state()) {
                case CONFIRMED_NOT_RETURNED ->
                        System.out.println("Publish confirmed: " + outcome.eventId());
                case UNROUTABLE ->
                        System.err.println("Check routing: " + outcome.detail());
                case NACKED ->
                        System.err.println("Broker NACK: " + outcome.detail());
                case UNKNOWN ->
                        System.err.println("Need reconcile: " + outcome.detail());
            }
        });
~~~

`CompletableFuture` completion runs asynchronously; do not blindly execute database transactions inside a callback on an arbitrary thread without explicit transaction/executor design. A durable pattern is usually an **outbox record + publisher worker** managing send state and retries.

### 7.3. Do you still need ReturnsCallback and ConfirmCallback?

Spring `RabbitTemplate` also supports:

~~~java
template.setReturnsCallback(returned -> {
    System.err.printf(
            "RETURN exchange=%s routingKey=%s reply=%d %s%n",
            returned.getExchange(), returned.getRoutingKey(),
            returned.getReplyCode(), returned.getReplyText());
});

template.setConfirmCallback((correlation, ack, cause) -> {
    System.out.printf(
            "CONFIRM id=%s ack=%s cause=%s%n",
            correlation == null ? null : correlation.getId(),
            ack, cause);
});
~~~

These are illustrative calls **inside a method that already has `RabbitTemplate template`**, not a standalone Java class. With publisher returns and mandatory enabled, `ReturnsCallback` logs unroutable cases; `ConfirmCallback` supports ACK/NACK monitoring.

**Do not attach scattered callbacks from multiple services** onto the same `RabbitTemplate`: each setter overwrites whatever callback another module registered. Register callbacks centrally, or use `CorrelationData`/futures per publish when tying outcomes to individual events.

## 8. Failure when connection drops right during publish: UNKNOWN state

This is the most critical reliability scenario. Suppose the producer calls publish, writes bytes to the socket, and the connection drops:

~~~text
Producer                   Network                  RabbitMQ
   |-- basic.publish --------X------------------------>|
   |                                                  |
   |  Broker may have received the message, or not.   |
   |<-- publisher confirm never arrives ----------------|
   |
   +-- retry?
~~~

The producer **has no proof of the final outcome** if no confirm arrives. At least two possibilities exist:

- The message never reached the broker: without a retry, **the event is lost**.
- The message reached the queue and was processed, but the confirm was lost: on retry, **two copies may exist**.

Therefore:

> In a reliable publishing model, **retrying with the same event ID + idempotent consumers** matters far more than hoping "a network error means the message was definitely not sent."

### Retry decision table

| What is known | Status to record | Sensible action |
| --- | --- | --- |
| No connection succeeded; publish definitely could not occur | `NOT_SENT` | Wait for broker recovery, retry with backoff. |
| Socket/channel error during publish; unknown if broker received it | `UNKNOWN` | Reconcile and retry with the same event ID; prepare for duplicates. |
| Broker confirmed ACK, no return | `CONFIRMED_NOT_RETURNED` | Mark publish stage complete per contract; do not infer business success. |
| Broker confirmed NACK | `NACKED` | Record reason, inspect broker, retry per policy. |
| `basic.return` because unroutable | `UNROUTABLE` | Fix exchange/binding/routing key/vhost; do not hot-retry while topology is broken. |
| Timed out waiting for confirm past application deadline | `UNKNOWN` | Reconcile, resend under control, and watch for duplicates. |

Do not automatically classify every `AmqpException` as `NOT_SENT`. Only use that status when you can prove the failure occurred **before any publish could have happened**.

## 9. Retry, backoff, and transactional outbox

### 9.1. Technical retry vs business retry

Technical retry handles transient issues like RabbitMQ restarting, DNS lag, or connection drops. Business retry handles an event whose send state never finished and might already have been received by the broker on a prior attempt.

| Failure | Retry immediately? | Mitigation |
| --- | --- | --- |
| Broker not running | Can retry after **backoff**, bounded attempts per call. | Health checks, jitter/backoff, job queue or outbox. |
| Wrong authentication/permissions | Do not retry continuously before fixing config. | Verify credentials, vhost, publish permissions. |
| Exchange does not exist | Do not hot-retry. | Declare topology or fix exchange name. |
| Unroutable due to wrong key | Do not immediately retry as-is. | Verify bindings, keys, and alternate exchange. |
| Transient publisher NACK | Possibly, after analyzing cause. | Inspect broker, reuse the same event ID. |
| Missing confirm | **Outcome unknown**; retry risks duplicates. | Outbox + idempotency + limits/backoff. |

Spring AMQP lets you configure a retry template for **synchronous** send errors on `RabbitTemplate`, yet that retry **does not automatically handle** publisher confirm NACKs or asynchronous returns as a complete workflow. Do not enable retry and assume you have achieved exactly-once publishing.

### 9.2. Transactional outbox for critical events

A suitable pattern when an application both updates a database and emits events:

~~~mermaid
flowchart LR
    HTTP["Order created"]
    TX["DB transaction<br/>orders + outbox_events"]
    WORKER["Publisher worker"]
    MQ["RabbitMQ exchange/queue"]
    CONF["Confirm + return outcome"]
    CON["Idempotent @RabbitListener"]
    HTTP --> TX --> WORKER --> MQ --> CON
    MQ --> CONF --> WORKER
~~~

Workflow:

1. Within **one database transaction**, write the order and an outbox row holding a unique `eventId`, `payload`, `exchange`, and `routingKey`.
2. A worker reads unsent rows and uses **the same `eventId`** as `messageId` and `CorrelationData` on each resend attempt.
3. Upon receiving a confirm ACK and no return per routing contract, the worker marks the record successfully published, recording timestamps and attempt count.
4. On NACK/return or timeout, the record remains eligible for fixing/republishing. On `UNKNOWN`, never assume the message never entered the broker.
5. Consumers use `eventId` as the deduplication key, recording completion in the same transaction as the business side effect where feasible.

Do not treat an outbox as a "distributed transaction" across the DB and RabbitMQ. It turns event emission into a **retryable job**, while idempotency handles duplicate publishes or deliveries.

### 9.3. Dead-letter is not the default destination for publisher errors

A **dead-letter exchange (DLX)** handles messages **already inside a queue** that are rejected, expire via TTL, exceed length limits, or meet other broker conditions. When a producer cannot connect or the exchange does not exist, **there is no message in that queue for a DLX to route**.

Therefore distinguish:

- **Publish failure:** stored/tracked at the **producer/outbox**, monitored via confirms/returns.
- **Consumer processing failure:** handled via listener error handlers, retries, reject/NACK, and DLX/DLQ.

If a message is returned because it is unroutable, the producer can save it to a business error store or republish after fixing topology; that is **application logic**, not the broker dead-lettering a message that never entered a queue.

## 10. Checking the consumer to avoid misinterpreting publish results

A minimal listener:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersListener {

    @RabbitListener(queues = OrdersMessagingTopology.QUEUE)
    public void onOrderCreated(String orderId) {
        System.out.println("Processing " + orderId);
        // Production: process idempotently by messageId/eventId
        // and commit data before the method completes.
    }
}
~~~

Spring's standard listener container behavior with `acknowledge-mode=AUTO` is **container ACK after the method returns normally**, not AMQP `autoAck=true` prior to processing. If the consumer throws an exception, reject/requeue/dead-letter behavior depends on retry/error handlers and queue configuration.

### Four distinct events

| Event | What can it prove? |
| --- | --- |
| `convertAndSend` throws no exception | The synchronous send step encountered no error at that moment. |
| Publisher confirm ACK | The broker confirmed the publish stage. |
| Queue shows ready/unacknowledged message | The message was routed to the queue and is waiting or in flight per observed state. |
| Listener commits DB and ACKs | One processing run completed per workflow; still prepare for duplicates/redeliveries. |

A publisher confirm ACK is not proof that the listener wrote to the DB. Conversely, if the listener loses its ACK after committing to the DB, the message can be redelivered even though the publisher received its confirm long ago.

## 11. Layered observability and diagnostics

To distinguish failure modes, logs and metrics must trace one **logical event** from producer through RabbitMQ to consumer:

| Telemetry data | How to use it |
| --- | --- |
| `eventId/messageId` | Trace one event across multiple publish attempts, retries, and consumer deliveries. |
| `correlationId` | Correlate messages belonging to the same workflow/request. |
| `exchange, routingKey, vhost` | Verify publish target against actual broker topology. |
| `publishAttempt` and timestamp | Know how many attempts occurred and whether backoff ran. |
| `connection/channel shutdown reason` | Spot `NOT_FOUND`, `ACCESS_REFUSED`, `PRECONDITION_FAILED`, and I/O errors. |
| `publisher confirm ACK/NACK` and reason | Know whether the broker confirmed or rejected the publish. |
| `return replyCode, replyText, routingKey` | Identify unroutable messages, e.g., `312 NO_ROUTE`. |
| `queue ready/unacknowledged/consumer count` | Distinguish unrouted messages, missing consumers, and slow listeners. |
| `outbox status` | Know which events are PENDING, UNKNOWN, CONFIRMED, or need topology fixes. |
| `DLQ length, redelivery count` | Investigate consumption failures **after** the publish stage. |

### Quick diagnostic table

| Symptom | First suspect | Check next |
| --- | --- | --- |
| `AmqpConnectException` immediately on send | Broker/network/config unavailable | Host, port, credentials, TLS, broker health. |
| `AmqpTimeoutException` borrowing a channel | Channel limit / checkout timeout | `channelCacheSize`, `channelCheckoutTimeout`, active consumers/channels. |
| Channel shutdown log `404 NOT_FOUND` | Missing exchange | Exchange name, vhost, whether `RabbitAdmin` declared it. |
| Log `403 ACCESS_REFUSED` | Insufficient permissions | RabbitMQ user permissions per exchange/vhost. |
| `406 PRECONDITION_FAILED` | Incompatible queue/exchange declaration | Compare durable, auto-delete, queue type, and arguments. |
| Publisher confirm **ACK**, callback gets **NO_ROUTE** | No matching binding/queue | Routing key, exchange, vhost, alternate exchange. |
| Publisher confirm **NACK** | Broker failed to process publish | RabbitMQ logs, queue/node health, storage/resource alarms. |
| No confirm before deadline | Network/connection drop or delayed/lost response | Check connection, broker, mark UNKNOWN. |
| Confirm ACK, queue ready grows | Broker has message but consumer is not processing | Consumer count, prefetch, slow processing, listener logs. |
| Message appears twice in listener | Producer retry or redelivery after lost ACK | Verify event ID and idempotency. |

**Do not equate memory/disk alarms with publisher NACKs.** RabbitMQ resource alarms and connection blocking can slow down or block publishers; not every broker pressure event automatically emits a NACK. Monitor real signals and enforce application timeouts.

## 12. Practicing the three separate failure groups

Use a RabbitMQ instance and Spring Boot app **in a test environment**, never production queues or users. Set up the topology and publisher with `CorrelationData` as in Sections 6–7.

| Step | Action | Outcome to verify |
| --- | --- | --- |
| 1 | Start RabbitMQ and app; send `ORD-1001` with valid exchange/key. | Confirm ACK, no return; listener receives/ACKs if running. |
| 2 | Stop RabbitMQ **before** calling publish for `evt-no-connection`. | Synchronous connection error or timeout; message cannot be sent without an established connection. |
| 3 | Restart broker; verify app recovers connection and topology is declared properly. | New sends work; the earlier failed event is **not automatically replayed by `RabbitTemplate`** without retry/outbox. |
| 4 | Publish to exchange `exchange.does.not.exist`. | Observe `404 NOT_FOUND`/channel shutdown; do not confuse with unroutable `basic.return`. |
| 5 | Use an existing exchange with a routing key that has no binding, with `mandatory=true`. | Return callback/data fires, e.g., `312 NO_ROUTE`; confirm **may still ACK**. |
| 6 | Disable mandatory and retry with an unbound key. | No return may appear; confirm ACK does not prove the message entered a queue. |
| 7 | Stop the consumer while keeping the queue; send with a valid key. | Confirm ACK, no return; message sits in **ready**, unlike a routing error. |
| 8 | Simulate connection loss **mid-flight** during multiple publishes (test only). | Some events enter `UNKNOWN`; confirm/return logs and reconciliation are needed. |
| 9 | Resend the same `eventId` twice to a consumer checking unique event IDs. | Side effect executes only once even if two messages are delivered. |
| 10 | Simulate a consumer exception with DLX/DLQ. | This is a **consumer-side processing failure**, completely distinct from producer connection failures. |

A publisher NACK is **not easy to reproduce safely and deterministically**. Do not corrupt storage, break a production cluster, or sabotage a broker just to "see a NACK." When a real NACK cannot be triggered, **unit test** the NACK outcome branch by stubbing the outcome in application logic; broker integration tests focus on verifying ACK, return, and shutdown.

### Recording template

~~~text
Event ID:
Publish attempt:
Exchange / routing key / vhost:
Connection available before send?:
Synchronous exception:
Channel shutdown reply code / reason:
Publisher confirm: ACK / NACK / NONE
Basic.return reply code / reply text:
RabbitMQ queue ready/unacknowledged:
Listener processed / ACK?:
Producer classification: NOT_SENT / UNKNOWN / NACKED / UNROUTABLE / CONFIRMED
Action: RETRY / REPAIR TOPOLOGY / RECONCILE / DONE
~~~

## 13. Self-check

**Question 1.** RabbitMQ is stopped and `RabbitTemplate.convertAndSend` throws a connection error. Can this be considered a failure of the `@RabbitListener` consumer?

**Answer:** No. The producer never had a connection to publish; the consumer could never receive a delivery from that call.

**Question 2.** The broker closes the channel with `404 NOT_FOUND` when publishing to `missing.exchange`. Should you expect `basic.return 312 NO_ROUTE` as with a wrong routing key?

**Answer:** No. A missing exchange is a channel/`NOT_FOUND` error; an unroutable return occurs when publishing to a valid exchange with no matching queue under `mandatory` conditions.

**Question 3.** The publisher receives a confirm ACK, yet `ReturnsCallback` reports `NO_ROUTE`. Did the message enter the work queue?

**Answer:** No. The broker handled the publish but could not route it to any destination queue; an ACK does not contradict a return.

**Question 4.** When connection drops right after writing publish bytes, the producer gets no confirm. Can you assume the message never reached the broker?

**Answer:** No. The outcome is unknown. Retry with the same event ID and rely on an idempotent consumer to stay safe against duplicates.

**Question 5.** You enabled `template.mandatory=true` without enabling/registering publisher returns. Is the application guaranteed to detect every unroutable message?

**Answer:** No. You must handle the return path via configuration and callbacks/correlation, alongside confirms. Without observing returns, the application can still mistake a confirm ACK for successful routing.

**Question 6.** Will a dead-letter queue automatically collect messages a producer failed to send because the broker was unreachable?

**Answer:** No. DLX applies to messages already in a queue that meet dead-lettering conditions; publisher failures must be managed at the producer/outbox.

**Question 7.** If a consumer commits to the DB and then loses its ACK, does the earlier publisher confirm prevent the message from being redelivered?

**Answer:** No. The two ACKs belong to different stages. The consumer needs duplicate protection by event ID within an appropriate DB transaction.

## 14. References

- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/publisher-confirms-returns.html): configuring `RabbitTemplate`, `CorrelationData`, confirms, and returned messages.
- [Spring AMQP — Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): `convertAndSend` overloads, publishers, and exchange/routing keys.
- [Spring AMQP — Connections](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, channel cache, closed channels, and connection recovery.
- [Spring AMQP — RabbitTemplate Javadoc](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/core/RabbitTemplate.html): publish APIs, callbacks, and confirms.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): ACK/NACK semantics for publishers and consumers.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publishing mechanics, mandatory, and broker resource alarms.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): message routing paths, bindings, and alternate exchanges.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): connection failures, confirms, redeliveries, and failure boundaries.

**Key takeaway:** **Connection failure**, **closed channel**, **broker NACK**, and **unroutable return** are **distinct** publish failure modes requiring distinct observation and handling. `RabbitTemplate.convertAndSend(...)` not throwing an exception is only a synchronous signal; combine **publisher confirms + mandatory returns**, track **UNKNOWN** on lost confirms, persist events with an **outbox**, retry with a **stable event ID**, and build an **idempotent `@RabbitListener`**. Together, those steps connect routing, delivery confirmation, retries, dead-lettering, transactions, and observability into a reliable asynchronous processing pipeline.
