# RabbitTemplate.execute(), invoke(), and Channel-Sharing Scope

## 1. Scenario and Objectives

When writing **RabbitMQ applications with Spring AMQP**, we usually use `RabbitTemplate.convertAndSend(...)` to publish and `@RabbitListener` to consume. In most situations, that works well: `RabbitTemplate` borrows a channel from `ConnectionFactory`, runs the operation, and releases the resource via Spring's mechanism. However, when you need to send **multiple messages in sequence and wait for confirms for the entire group**, or run a **low-level AMQP operation** not exposed directly as a template method, you encounter two important APIs:

- `RabbitTemplate.execute(ChannelCallback<T>)`: grants a callback access to a `com.rabbitmq.client.Channel` object to call the RabbitMQ Java client API directly.
- `RabbitTemplate.invoke(OperationsCallback<T>)`: creates an **operation scope** in which multiple `RabbitOperations` calls run on **the same channel dedicated to that scope**.

Both APIs deal with channels, yet **their goals and guarantees differ**. If misunderstood, you might wait for publisher confirms on the wrong channel, ack a delivery on a different channel, hold a channel open too long, or assume a sequence of operations is atomically committed when it is not.

This lesson belongs to the **Connections and Channels** chapter of the **SPRING_AMQP** module. Examples use `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings, while connecting to message routing, delivery confirmations, retries, dead-lettering, transactions, and observability in reliable asynchronous systems.

After this lesson, you will be able to:

1. Explain how channels are used across independent `RabbitTemplate` calls.
2. Distinguish `execute()` taking a `ChannelCallback` from `invoke()` taking an `OperationsCallback`.
3. Write an example operating directly on a RabbitMQ Java client `Channel`.
4. Use `invoke()` to publish multiple messages and await publisher confirms on the same channel.
5. Identify the boundaries of **same channel**, **same thread**, **same connection**, and **same transaction**.
6. Avoid mistakenly using a publisher channel to ack deliveries belonging to a listener container.
7. Analyze and handle timeout errors, connection loss, channel caching, and indeterminate publish outcomes.

## 2. Review: Connections, Channels, and RabbitTemplate

In AMQP 0-9-1, a **connection** typically corresponds to a TCP connection to the RabbitMQ broker. Over that connection, the client can open multiple **channels**, which are numbered logical sessions used to send AMQP commands such as `basic.publish`, `basic.consume`, `basic.ack`, `queue.declare`, or `confirm.select`.

```mermaid
flowchart TB
    APP["Spring Boot service"] --> CF["CachingConnectionFactory"]
    CF --> CONN["AMQP connection / TCP socket"]
    CONN --> C1["Channel A<br/>RabbitTemplate publish"]
    CONN --> C2["Channel B<br/>Another RabbitTemplate publish"]
    CONN --> C3["Channel C<br/>@RabbitListener consumer"]
    C1 --> BR["RabbitMQ broker"]
    C2 --> BR
    C3 --> BR
```

With `CachingConnectionFactory` using `CacheMode.CHANNEL` (the common case), independent template calls typically borrow an available channel or open another, then return it to the cache upon completion. **Caching reuses resources, yet does not guarantee consecutive independent calls always get the exact same physical channel.**

For example:

```java
rabbitTemplate.convertAndSend("orders.events", "orders.created", "o-1");
rabbitTemplate.convertAndSend("orders.events", "orders.created", "o-2");
```

These two calls execute sequentially in Java, yet you should not assume they definitely share the same AMQP channel. Under concurrent load, transactions, separate publisher connections, or different cache settings, channel selection can differ.

**A single channel must not be used concurrently by arbitrary threads.** A RabbitMQ Java client `Channel` holds per-channel state such as delivery tags, publisher confirm sequences, and transaction state. Sharing one `Channel` across threads can interleave frames, scramble confirmation ordering, or cause protocol errors. Spring's abstractions manage channel lifecycle and usage far more safely than manually storing a raw `Channel` in a singleton.

## 3. The `execute(ChannelCallback<T>)` API: Low-Level Operations on One Channel

### 3.1. How It Works

`RabbitTemplate.execute(...)` accepts a callback with the conceptual signature:

```java
<T> T execute(ChannelCallback<T> action);
```

The callback receives a `com.rabbitmq.client.Channel` parameter and returns an arbitrary value. Spring prepares the channel to run the callback and manages releasing/reclaiming it afterward; if a transaction context is already bound, the channel can participate in that context.

```mermaid
sequenceDiagram
    participant A as Application
    participant T as RabbitTemplate
    participant F as ConnectionFactory
    participant B as RabbitMQ
    A->>T: execute(channel -> ...)
    T->>F: Acquire appropriate channel
    F-->>T: Channel
    T->>A: Run callback with Channel
    A->>B: queue.declare / basic.get / basic.ack...
    B-->>A: Response
    A-->>T: Return callback result
    T->>F: Release or return channel to cache
    T-->>A: Result
```

This is the right approach when you need **one or more raw AMQP commands on the channel supplied to the callback**. It does not automatically create a scope guaranteeing that `rabbitTemplate.convertAndSend(...)` calls made **outside** or **inside** the callback use that channel. To group multiple `RabbitOperations` calls, use `invoke()` in the next section.

### 3.2. Example: Reading Queued Message Count with `queueDeclarePassive`

```java
package example.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class QueueInspector {
    private final RabbitTemplate rabbitTemplate;

    public QueueInspector(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public int readyCount(String queueName) {
        return rabbitTemplate.execute(channel ->
                channel.queueDeclarePassive(queueName).getMessageCount());
    }
}
```

This is an AMQP-level RPC call on the channel supplied by `execute`: `queueDeclarePassive` checks whether a queue already exists and returns metadata—it is not a "declare to create" operation. If the queue does not exist, the broker can return `NOT_FOUND` and close **the channel that ran the command**. Hence, do not use it as a generic health check without handling exceptions and distinguishing a missing queue.

The `getMessageCount()` result is a snapshot at the moment the broker replied; it is not fixed because publishers/consumers may continue running. For long-term monitoring, prefer RabbitMQ Management metrics over continuous polling via passive declares.

### 3.3. Example: Pulling One Delivery and Acking on the Same Channel

```java
package example.messaging;

import com.rabbitmq.client.GetResponse;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OneShotQueueReader {
    private final RabbitTemplate rabbitTemplate;

    public OneShotQueueReader(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public boolean readAndAck(String queueName) {
        return rabbitTemplate.execute(channel -> {
            GetResponse delivery = channel.basicGet(queueName, false);
            if (delivery == null) {
                return false;
            }

            long deliveryTag = delivery.getEnvelope().getDeliveryTag();
            try {
                processMessage(delivery.getBody());
                channel.basicAck(deliveryTag, false);
                return true;
            } catch (RuntimeException ex) {
                // Processing failed: ask broker to requeue delivery.
                channel.basicNack(deliveryTag, false, true);
                throw ex;
            }
        });
    }

    private void processMessage(byte[] body) {
        // Replace with real processing logic, may throw an exception.
    }
}
```

This is a **manual operation** example, not the recommended way to build a long-lived consumer. If `processMessage` throws `RuntimeException`, the callback tells the broker to requeue via `basicNack` and rethrows to the caller. If the channel/connection drops before sending ack/nack, the broker can redeliver after detecting the closed connection. Real failure handling needs requeue/dead-letter policies, bounded retries, idempotency, and observability; for normal consumption, `@RabbitListener` is the natural choice.

**A delivery tag is only meaningful within the channel that received the delivery.** Never carry that tag to a new channel or run another `RabbitTemplate.execute` to ack it unless you guarantee the exact same receiving channel. Acking on the wrong channel or double-acking can close the channel with `PRECONDITION_FAILED`.

### 3.4. Things to Avoid with `execute()`

- **Do not manually close** the Spring-provided channel, e.g., `channel.close()`, because Spring is responsible for releasing and caching it; only do so if permitted by API/documentation and accepting the consequences.
- Do not store `Channel` in a static variable, singleton field, application cache, or return it out of the callback for later use.
- Do not spawn another thread to share this channel directly; the callback and channel lease belong to the current execution scope.
- Do not assume `execute()` automatically synchronizes a group of operations with a database, or automatically enables publisher confirms or transactions.
- Do not replace `RabbitTemplate` with raw `basicPublish` for normal sending paths when you need message converters, retry advice, callbacks, observability, and Spring-managed conventions.

## 4. The `invoke(OperationsCallback<T>)` API: Grouping Multiple Template Calls on One Channel

### 4.1. What Problem Does `invoke()` Solve?

Suppose an application needs to publish a batch of events and then check that the broker confirmed **all publishes in that batch on one channel**. Independent `convertAndSend` calls may use different channels. AMQP 0-9-1 publisher confirms are **channel-scoped**: sequence numbers and pending confirms belong to a specific channel.

`RabbitTemplate.invoke(...)` lets you run multiple `RabbitOperations` calls inside a callback on **a single dedicated channel for the scope of that call**. Inside this scope, calling `waitForConfirms(...)` or `waitForConfirmsOrDie(...)` becomes meaningful when publisher confirms are properly configured.

Conceptual signature:

```java
<T> T invoke(OperationsCallback<T> action);
```

Inside the callback, you work with `RabbitOperations`—the familiar template API—**not a raw `Channel`**.

```mermaid
sequenceDiagram
    participant A as Application thread
    participant T as RabbitTemplate
    participant F as ConnectionFactory
    participant B as RabbitMQ
    A->>T: invoke(ops -> ...)
    T->>F: Acquire dedicated channel for scope
    F-->>T: Channel S
    A->>T: ops.convertAndSend(message 1)
    T->>B: basic.publish on Channel S
    A->>T: ops.convertAndSend(message 2)
    T->>B: basic.publish on Channel S
    A->>T: ops.waitForConfirmsOrDie(timeout)
    B-->>T: publish confirms for Channel S
    T-->>A: Result / exception
    T->>F: Release Channel S
```

**Using the same channel does not make a group of publishes atomic.** Each publish can be handled differently by the broker; `waitForConfirmsOrDie` only awaits/verifies publisher confirms within that scope per the API. One message may route to a queue while another does not; consumers may also process the messages at different times.

### 4.2. Spring Boot Configuration for Scoped Publisher Confirms

Basic dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Example `application.yml`:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: ${RABBITMQ_VHOST:/}
    publisher-confirm-type: simple
    connection-timeout: 5s
    requested-heartbeat: 30s
    cache:
      channel:
        size: 25
```

`publisher-confirm-type: simple` is the straightforward setting for **synchronously awaiting confirms** within a scope. If you need asynchronous per-message confirm tracking via `CorrelationData`/callbacks, Spring AMQP also offers correlated mode; choose based on your requirements and verify your stack version.

Do not confuse `publisher-confirm-type: simple` with a listener's `acknowledge-mode`: the former confirms **broker receipt/handling of a publish**, whereas listener ACK confirms **delivery from broker to consumer**. Specific property values should be verified against your project's Spring Boot/Spring AMQP version.

### 4.3. Example: Publishing a Batch and Waiting for Confirms

```java
package example.messaging;

import java.util.List;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class BatchOrderPublisher {
    private static final String EXCHANGE = "orders.events";
    private static final String KEY = "orders.created";

    private final RabbitTemplate rabbitTemplate;

    public BatchOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishBatch(List<String> orderIds) {
        rabbitTemplate.invoke(ops -> {
            for (String orderId : orderIds) {
                ops.convertAndSend(EXCHANGE, KEY, orderId);
            }

            // Wait for confirms of publishes within this scope.
            ops.waitForConfirmsOrDie(10_000L);
            return null;
        });
    }
}
```

To run this example, the `orders.events` exchange must exist; if messages should reach a business queue, a binding matching routing key `orders.created` must also exist. `waitForConfirmsOrDie(10_000L)` takes a timeout in **milliseconds**. If the broker NACKs one or more publishes, or waiting times out, the API can throw an exception; the caller must handle indeterminate outcomes and decide on retries.

Key points:

- All `ops.convertAndSend(...)` and `ops.waitForConfirmsOrDie(...)` calls execute **synchronously in the same callback and on the same thread**.
- This scope is bound to one channel, so waiting for confirms checks publishes sent over that channel.
- The channel is managed by the framework after the callback finishes; do not hold the scope open long just waiting on external processing.
- This is **not** a transaction, does not guarantee every message reached the right queue, and does not guarantee consumers finished processing.
- If the publisher needs to know whether a message was returned as **unroutable**, configure `mandatory`/returns as well; publisher confirm ACK alone cannot distinguish which queue received a message.

### 4.4. Using `waitForConfirms(...)` to Handle the Result Yourself

Another variant returns a boolean to the caller:

```java
public boolean publishAndCheck(String orderId) {
    return rabbitTemplate.invoke(ops -> {
        ops.convertAndSend("orders.events", "orders.created", orderId);
        return ops.waitForConfirms(10_000L);
    });
}
```

Per API semantics, `waitForConfirms(...)` returns confirm status on the channel; certain errors, timeouts, or channel closures can still throw exceptions. Do not check `true` and log "payment succeeded": a confirm is a **publisher/broker** signal, not a consumer-side business outcome.

### 4.5. Can `invoke()` Call `receive()` or `execute()`?

`OperationsCallback` exposes the `RabbitOperations` API. Template operations invoked **synchronously inside the callback on the same thread** share the `invoke` call's scoped channel. That is why `invoke()` exists, especially when coordinating multiple operations on one channel.

Still, this is not a license to "borrow a channel and keep it forever". Keep callbacks short and focused, avoiding slow network calls, user input, `CompletableFuture`, or offloading work to a thread pool while still relying on the same channel.

If you only need raw `Channel` access for a low-level method, a single `execute(ChannelCallback)` call is usually clearer. If you need multiple `RabbitOperations` calls sharing one channel, `invoke(OperationsCallback)` expresses intent better.

## 5. Comparing `execute()` and `invoke()`

| Criterion | `execute(ChannelCallback<T>)` | `invoke(OperationsCallback<T>)` |
| --- | --- | --- |
| Object received by callback | `com.rabbitmq.client.Channel` | `org.springframework.amqp.rabbit.core.RabbitOperations` |
| API layer | Raw RabbitMQ Java client | Spring AMQP template |
| Goal | Run low-level AMQP commands on a granted channel | Run multiple template operations sharing one scoped channel |
| Channel guarantee | Calls made **directly on the Channel parameter** use the callback's channel | Template operations **inside the scope on the same thread** use the dedicated channel |
| Awaiting confirms for multiple `convertAndSend` calls | Does not group independent template calls; raw usage must manage confirm mode manually | Primary use case; `waitForConfirms(…)` and `waitForConfirmsOrDie(…)` |
| Channel lifecycle management | Spring manages callback and releases channel | Spring manages scoped channel and releases after callback |
| Receiving or ACKing deliveries | Can call `basicGet`/`basicAck` directly on the received channel | Not for ACKing deliveries from a `@RabbitListener`'s channel |
| Atomicity / transactions | Does not create a transaction automatically | Does not create a transaction automatically |
| Common pitfalls | Closing/retaining the channel, acking wrong tag, bypassing Spring abstractions | Assuming scope crosses threads, overly long callbacks, mistaking batch confirm for a transaction |

### 5.1. Three Scopes Commonly Confused

```mermaid
flowchart TD
    T["One thread calls invoke()"] --> S["One scoped Channel S"]
    S --> O1["template publish 1"]
    S --> O2["template publish 2"]
    S --> O3["waitForConfirms"]
    A["Another thread"] --> C["Another channel granted by factory"]
    L["@RabbitListener container"] --> LC["Separate consumer Channel"]
```

- **Same JVM** does not mean same channel.
- **Same TCP connection** does not mean same channel.
- **Same `RabbitTemplate` bean** does not mean same channel across all calls.
- **Same thread inside an `invoke()` scope** lets those related template operations share a channel per API guarantees.
- **Same channel** does not automatically mean same transaction or same business outcome.

### 5.2. Mistake with Asynchronous Tasks Inside the Scope

The following snippet is an **anti-pattern**:

```java
rabbitTemplate.invoke(ops -> {
    CompletableFuture.runAsync(() ->
            ops.convertAndSend("orders.events", "orders.created", "o-1"));
    return null; // Callback may finish before the send task.
});
```

Once the callback finishes, the scoped channel can be returned to the cache. The task running on another thread is not guaranteed to use the original scope's channel; it may even start after the callback returns. If you need to publish many events asynchronously, use an independent task orchestrator and apply confirms/retries per **each scope**.

Do not infer that passing the same `ops` variable across threads makes the channel scope "follow" the Java variable. Channel scope is bound to the **thread execution context of the call**.

## 6. Which Channel Does `@RabbitListener` Use? Why Not Ack via Another Template?

A listener container manages its connection, channel, consumer, and message callback method. The consumer channel has its own delivery tags. If the application uses manual acknowledgement mode, it must ack/nack **on the channel that received the delivery**.

Configuration example:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 20
```

Listener example:

```java
package example.messaging;

import java.io.IOException;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {

    @RabbitListener(queues = "billing.orders")
    public void onMessage(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();

        // Only ack once business work has completed successfully.
        process(message.getBody());
        channel.basicAck(tag, false);
    }

    private void process(byte[] body) {
        // Write idempotent logic to avoid duplicate effects on redelivery.
    }
}
```

On processing failures, the application must implement `basicNack`/`basicReject`, requeue or dead-letter, and exception handling policies (depending on ack mode, error handler, and retry configuration). This snippet illustrates only the **success path**, so it is not complete production error-handling code.

**Never** grab the listener's `deliveryTag` and do:

```java
// WRONG: No guarantee this is the channel that received the delivery.
rabbitTemplate.execute(channel -> {
    channel.basicAck(deliveryTagFromListener, false);
    return null;
});
```

This is a scope error: `RabbitTemplate` can pick a publisher channel or another cached channel, whereas the tag belongs to the listener's consumer channel. With Spring listener container's `AUTO` ack mode, application code normally does not call raw `basicAck`; the container handles it upon successful processing.

## 7. Publisher Confirms, Returns, and Transactions: Separate Guarantees

### 7.1. What Does a Channel's Confirm Tell You?

When a channel enables publisher confirm mode, the broker sends ACK/NACK for messages published on that channel. `invoke()` allows waiting for results of a series of publishes on the scoped channel. However:

- **Confirm ACK** does not mean a consumer processed the message or a downstream database transaction succeeded.
- **Confirm ACK** does not prove the routing key matched an intended queue. An unroutable message can still be ACKed by publisher confirm; use `mandatory` and publisher returns, or fallback/alternate exchanges depending on design.
- **NACK or timeout** can leave individual publish states uncertain; retrying the whole batch can create duplicates.
- **Multi-queue routing**: one message can be routed by the broker to multiple queues; retrying the publish does not replace idempotency at each consumer.

Returns can be enabled in applications that specifically need to detect unroutable messages:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

This is the **correlated callback/correlation-data confirm observation option**, an alternative to the `simple` configuration in section 4; do not set two `publisher-confirm-type` values at once. Use callbacks/correlation data matching your mode, and do not assume waiting on an `invoke` batch implies every message landed in its intended queue. If reporting status back to an HTTP request, weigh timeouts and the possibility of a publish succeeding after the request ended.

### 7.2. One Scope Is Not One Transaction

Comparison:

| Concept | Scope | Guarantee |
| --- | --- | --- |
| `invoke()` | Multiple template calls on **one channel** | Coordinates commands and awaits confirms; no automatic rollback for the publish group |
| Publisher confirms | Publishes on a confirm-mode channel | Broker confirms per protocol; does not mean business work finished |
| AMQP channel transaction | `tx.select`, `tx.commit`/`tx.rollback` on a transacted channel | Transaction over message operations within broker-supported scope, with its own caveats |
| Spring-managed transaction | Boundary managed by Spring transaction manager | Check resource synchronization; does not imply distributed ACID between DB and RabbitMQ |
| Consumer ACK | Delivery on consumer channel | Consumer accepts processing responsibility; does not prove DB/HTTP side effects are exactly-once |

Spring AMQP supports transactional channels in suitable contexts, such as `RabbitTemplate` with `channelTransacted` and a transaction manager. **Do not treat `invoke()` as a substitute for `tx.commit`**, and do not mix publisher confirms with AMQP transactions on the same channel if the client version/mechanism does not support it. For DB + event publishing problems, **transactional outbox** is often a practical strategy to bridge the gap between database commit and broker publish.

### 7.3. What Happens If the Connection Drops Inside the Scope?

Suppose inside `invoke()`:

1. Message M1 is sent and processed by the broker.
2. Message M2 is sent, but the connection breaks while waiting for confirmation.
3. `waitForConfirmsOrDie` fails or times out; the app did not receive complete confirms.
4. The connection factory can recover connections/channels for subsequent operations.

**Connection recovery does not automatically recover M1/M2 outcomes.** M1 may already be in the queue and M2 may or may not have arrived; the application must track message IDs, apply bounded retries, and process idempotently at consumers. Granting a new channel does not make old sequence numbers/confirms valid on the new channel.

## 8. Channel Cache Behavior and Concurrency

`CachingConnectionFactory` typically uses `CHANNEL` mode: reusing one main connection while caching channels. The `channelCacheSize` parameter is the number of idle channels kept in the cache; with `channelCheckoutTimeout = 0` (common default), it **does not hard-cap** concurrently open channels. If a positive timeout is set, cache size becomes the limit of allocated channels per connection and callers must wait for an available channel.

```yaml
spring:
  rabbitmq:
    cache:
      channel:
        size: 32
        checkout-timeout: 2s
```

This configuration is **a resource management option** to test under load, not a mandatory setting for `invoke()`. When many threads open `invoke` scopes or many listener consumers run, holding scopes too long keeps allocated channels busy; when channels are capped, other callers may wait or time out.

| Scenario | What to Understand |
| --- | --- |
| Two threads concurrently call `rabbitTemplate.invoke(...)` | Each scope needs its own appropriate channel; never force both to share one raw Channel |
| One thread makes two independent `convertAndSend` calls | Cache may reuse a channel, but same channel is not guaranteed |
| One `invoke` publishes 100 messages and waits 10s for confirms | One channel is held for the scope; heavy load can pressure cache/concurrency |
| Listener holds many unacked deliveries | Consumer channels and prefetch are managed by listener containers; do not fix by sharing a channel with publishers |
| Small `channelCacheSize` yet checkout timeout is 0 | Additional channels can open under high load; do not read cache size as a total concurrency cap |
| Timeout waiting for a channel | Inspect cache size, scope hold duration, threads, broker resources, and checkout config |

For an application with dozens of producer threads, measure **channel count, publish latency, confirm latency, and channel checkout timeouts** alongside broker utilization before unconditionally enlarging caches.

## 9. Typical Errors and How to Resolve Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `waitForConfirms` reports no scoped operation or cannot wait | Called outside `invoke`, or publisher confirms not enabled properly | Put publish and wait in the same `invoke` callback; check `publisher-confirm-type` |
| Many publish calls yet unclear which channel sent them | Independent `convertAndSend` calls; assuming cache preserves the exact channel | Use `invoke` when business logic genuinely requires the same channel |
| `PRECONDITION_FAILED - unknown delivery tag` | Acked on wrong channel, tag doesn't exist, or double ack | Ack/nack directly on the channel that received delivery; check manual ack and async processing |
| Channel closes itself after `queueDeclarePassive` | Queue doesn't exist or wrong vhost; broker returned protocol error | Check queue name, vhost, permissions, and shutdown logs; do not reuse closed channel |
| Confirm timeout under heavy broker load | Slow broker, unstable network, queue/cluster issue | Log correlation ID, timeout, broker status, and apply controlled retries |
| After reconnect, the same message is processed twice | Publish/ack before disconnect had an indeterminate outcome | Stable event IDs, idempotent consumers, outbox, and redelivery monitoring |
| Long `invoke` degrades throughput | Scope holds channel across external I/O or waits too long | Minimize work inside callback, tune batch/timeout, and inspect channel checkouts |
| Multiple threads fail using same `Channel` stored globally | Violated thread-safety and interleaved channel state | Remove app-level Channel cache; use Spring abstractions or one channel per valid scope |
| Publish confirm ACKed yet business queue lacks the message | Wrong routing key/binding, alternate exchange, or consumer processed quickly | Check exchange, binding, mandatory returns, queue rates, and message ID |
| Set `channelTransacted=true` expecting regular confirms | Transactions and publisher confirms have different semantics/compatibility | Pick one mechanism clearly; review template and broker transaction policies |

### 9.1. What to Log When Investigating

For the send path:

- Message ID / correlation ID, exchange, routing key, and event type.
- Scope start time, publish count in batch, confirm wait duration.
- Confirm ACK/NACK/timeout; returned message if mandatory/returns are enabled.
- Connection/channel recovery state and `ShutdownSignalException` details when diagnosing.

For the receive path:

- Queue, consumer identity, redelivery count, delivery tag used solely within the current channel.
- Processing duration, ACK/NACK/requeue, retries, and DLQ counts.
- Broker metrics: connections, channels, consumers, `messages_ready`, `messages_unacknowledged`.

Never log passwords, tokens, or sensitive full payloads; prefer technical metadata and business event IDs.

## 10. Hands-on Exercises: Verifying Channel Scope

Run local/test RabbitMQ with a Spring Boot app using the AMQP starter. Prepare `orders.events`, `billing.orders`, and binding key `orders.created`. Never test ack errors or kill brokers in production.

### Lab A — `execute()` Reading Queue State

1. Start the broker and app; publish a few events.
2. Call `QueueInspector.readyCount("billing.orders")` from section 3.
3. Compare the result with `messages_ready` in RabbitMQ Management UI.
4. Change `queueName` to a non-existent name (in the lab) to observe the `queueDeclarePassive` error and channel shutdown; verify the template can execute subsequent commands on a valid channel afterward.
5. Explain why the callback must never return the raw Channel to another component.

### Lab B — Comparing Two Independent Calls with One `invoke()`

1. Send two messages using two independent `convertAndSend` calls.
2. Write a batch of two messages inside a single `invoke`.
3. Enable `publisher-confirm-type: simple` and call `waitForConfirmsOrDie` inside the scope.
4. Inspect logs and confirm on the broker that both messages reached the queue; if a listener is active, queue depth may drop quickly.
5. Explain why "batch confirm succeeded" differs from "consumer finished processing".

### Lab C — Testing Connection Loss While Awaiting Confirms

1. In a test broker, publish a batch with a finite confirm timeout.
2. Stop the broker/network in a controlled manner while the batch is sending or waiting.
3. Log exceptions/timeouts and event ID statuses.
4. Restart the broker and check which messages are present or already processed by consumers.
5. Design retries without duplicate side effects, such as a consumer unique constraint on event ID.

### Lab D — Verifying Delivery Tag Scope

1. Use a `MANUAL` listener and receive a delivery tag from the listener's own `Channel`.
2. Ack successfully on that channel.
3. Explain on paper why you cannot take that tag over to a separate `RabbitTemplate.execute` call.
4. If you want to observe a bad-ack error in the lab, use a dedicated test queue/environment—never force errors on real business messages.

### Lab Summary Table

| Scenario | Same Channel Guaranteed? | What Is Verified? | What Is Not Guaranteed |
| --- | --- | --- | --- |
| `execute` with raw `queueDeclarePassive` | Inside the raw Channel callback | Queue existence and state snapshot | Outcomes of other publishes/consumes |
| Two independent `convertAndSend` calls | No | Two API calls ran per local outcome | Same-channel confirms |
| `invoke` + two publishes + `waitForConfirmsOrDie` | Yes, within same-thread scope | Publisher confirms for publishes on scoped channel | Consumer processing, atomic transaction |
| `@RabbitListener` `MANUAL` ACK | Listener channel receiving delivery | Delivery ACKed if broker received ack | DB result always exactly once |
| Reconnect between publish and confirm | Old channel invalidated | New connection can continue sending | Final outcome of pre-disconnect publish |

## 11. Choosing the Right API for the Problem

| Need | Suitable API / Approach |
| --- | --- |
| Send a normal event | `RabbitTemplate.convertAndSend` |
| Call low-level RabbitMQ Java client command on a granted channel | `RabbitTemplate.execute(ChannelCallback)` |
| Multiple template calls must share one channel in a synchronous block | `RabbitTemplate.invoke(OperationsCallback)` |
| Publish a batch and wait for confirms on the scoped channel | `invoke` + `waitForConfirms`/`waitForConfirmsOrDie` with matching confirm mode |
| Long-lived consumption, retries, prefetch, manual/auto ack | `@RabbitListener` and listener container |
| Detect unroutable messages | Mandatory publish + publisher returns; consider alternate exchange for fallback |
| Failed message handling, retries, and dead-lettering | Listener error handling, retry policies, DLX/DLQ |
| DB transaction and publish needing reliable recovery | Transactional outbox and idempotent consumers or explicitly designed resource coordination |
| Reduce channel/connection counts | Configure `CachingConnectionFactory` and listener concurrency from measured data |

## 12. Self-Assessment Questions

1. Why are two consecutive `rabbitTemplate.convertAndSend(...)` calls not guaranteed to use the same channel even with only one `RabbitTemplate` bean?
2. What object does `execute(ChannelCallback)` supply to the callback? When should you use it instead of a built-in template method?
3. How does `invoke(OperationsCallback)` differ from `execute` in callback API type and channel guarantee?
4. Why must `waitForConfirms` be called **inside the same `invoke` scope** as the publishes being confirmed?
5. Can you store the `Channel` from `execute` in a singleton service field and use it across threads? Why or why not?
6. A manual-ack listener receives delivery tag 17 on channel C. Can you call `basicAck(17)` on channel D obtained via `RabbitTemplate.execute`?
7. When `waitForConfirmsOrDie` times out due to connection loss, what possibilities exist for the published messages? What must the retry strategy include?
8. Why is `invoke` not a transaction and why does it not promise consumers finished processing, even when the whole batch receives publisher confirm ACK?
9. Is `channelCacheSize` always a hard limit on concurrent channels? What is the role of `channelCheckoutTimeout`?
10. What happens to channel scope if inside an `invoke` callback you use `CompletableFuture.runAsync(...)` to send a message and return immediately?

**Remember:** **`execute()`** grants a raw `Channel` for a low-level callback; **`invoke()`** provides a scope for multiple `RabbitOperations` calls to run on **the calling thread's same channel**. Same-channel scope helps coordinate publisher confirms, yet **is neither equivalent to a transaction nor an exactly-once guarantee**. Use `RabbitTemplate` and listener containers in their proper roles, ack deliveries on the receiving channel, keep scope hold times short, and combine confirms, returns, retries, dead-lettering, idempotency, and observability to build reliable RabbitMQ integrations.
