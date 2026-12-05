# Fixed or Temporary Reply Queues in Request–Reply with Spring AMQP

## 1. Why Does Request–Reply Need a Reply Queue?

RabbitMQ delivers messages asynchronously: a producer sends a request to a queue, and a consumer receives and processes it at an appropriate time. However, some operations need to return a result to the sender—for example, looking up a product price before creating an order. The **Request–Reply** pattern (often called RPC over a message broker) allows an application to send a request and wait for the corresponding reply message.

In **Spring AMQP**, the component commonly used on the caller side is `RabbitTemplate` with `convertSendAndReceive(...)`; on the processing side, `@RabbitListener` can return a value. So the broker can route the response back to the right place, the request carries a **reply-to** address. To ensure a waiting call receives its exact reply when multiple requests are in flight concurrently, a **correlation** mechanism is required.

This lesson focuses on choosing and declaring a **fixed reply queue** versus a **temporary reply queue**, while clarifying **RabbitMQ Direct Reply-to**, which `RabbitTemplate` often uses by default.

### Exchange Flow

```mermaid
sequenceDiagram
    participant C as Caller Application / RabbitTemplate
    participant Q as pricing.rpc.requests
    participant S as @RabbitListener / Service
    participant R as reply-to Address
    C->>Q: Request: SKU-42 + reply-to + correlation
    Q->>S: Deliver request
    S->>S: Look up price / process business logic
    S->>R: Reply: PRICE:SKU-42:129000
    R-->>C: Match correlation and complete call
```

Three concepts to distinguish:

- **Request queue** is where the service receives work; for example, `pricing.rpc.requests`.
- **Reply destination** is where answers are received; it can be an actual queue or a special Direct Reply-to address.
- **Correlation** links each reply to a waiting request. Knowing the reply queue name alone is not enough when multiple concurrent requests share that queue.

**Important limitation:** `convertSendAndReceive(...)` blocks the caller's thread while waiting (until a reply arrives or the timeout expires). Even though the broker delivers messages asynchronously, the caller API behaves synchronously. If an immediate result is not needed, a one-way event-driven model is usually a better fit.

## 2. Three Reply Destination Options to Understand

| Mechanism | Actual Reply Destination | Lifecycle | Suitable When |
| --- | --- | --- | --- |
| **Fixed reply queue** | A queue with an explicit name, e.g., `pricing.rpc.replies.client-a`. | Exists per queue configuration; can be durable. | You need a stable queue name for operations, access control, or clear monitoring. |
| **Temporary reply queue** | An actual queue with a per-instance generated name, e.g., `spring.gen-...`. | Typically non-durable, exclusive, and auto-delete. | You need per-instance reply isolation and automatic cleanup when an instance leaves. |
| **Direct Reply-to** | RabbitMQ's special `amq.rabbitmq.reply-to` address; **not a regular queue**. | Tied to the requester/consumer; no traditional queue storing replies. | Short Request–Reply calls where you want to avoid the cost of creating and managing reply queues. |

With a **RabbitMQ broker supporting Direct Reply-to** and `RabbitTemplate` not configured with a fixed `replyAddress`, Spring AMQP typically selects **Direct Reply-to** automatically. Therefore, *not setting a reply queue* **does not mean** the application creates a new temporary queue on every call.

Environments that do not support Direct Reply-to can fall back to a temporary reply queue managed by the template. If you want to **explicitly manage** a temporary reply queue, you can declare an `AnonymousQueue` as shown in Section 5.

## 3. Shared Request Queue and Handler Service Example

To follow along, use Spring Boot with the `spring-boot-starter-amqp` dependency and a running RabbitMQ broker. This example uses the **default exchange** (empty name `""`), so a routing key equal to the queue name delivers requests directly to that queue. No extra business exchange or binding needs to be declared here.

Declaring the request queue:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PricingRpcQueueConfig {

    public static final String REQUEST_QUEUE = "pricing.rpc.requests";

    @Bean
    public Queue pricingRequests() {
        return QueueBuilder.durable(REQUEST_QUEUE).build();
    }
}
```

Handler side:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PricingRpcHandler {

    @RabbitListener(queues = PricingRpcQueueConfig.REQUEST_QUEUE)
    public String lookupPrice(String sku) {
        // Simulate price lookup; in production, validate input and data.
        return "PRICE:" + sku + ":129000";
    }
}
```

When the request carries `replyTo`, Spring AMQP can automatically send the return value of `@RabbitListener` to that reply destination. The handler code does not need to read `replyTo` manually and call `RabbitTemplate` to publish the reply. If you build a low-level consumer using the RabbitMQ Java client directly, you must publish to `replyTo` yourself and copy back the required correlation metadata.

The caller application uses a `RabbitTemplate` configured according to **one of the variants** in Sections 4, 5, or 6:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class PricingRpcClient {

    private final RabbitTemplate rpcTemplate;

    public PricingRpcClient(
            @Qualifier("pricingRpcTemplate") RabbitTemplate rpcTemplate) {
        this.rpcTemplate = rpcTemplate;
    }

    public String getPrice(String sku) {
        Object reply = rpcTemplate.convertSendAndReceive(
                "", // Default exchange
                PricingRpcQueueConfig.REQUEST_QUEUE,
                sku
        );

        if (reply == null) {
            throw new IllegalStateException(
                    "Timed out waiting for reply for SKU: " + sku);
        }
        if (!(reply instanceof String price)) {
            throw new IllegalStateException(
                    "Invalid reply type: " + reply.getClass());
        }
        return price;
    }
}
```

Here, the default message converter handles `String`. In real systems, you can use DTOs/JSON and configure a compatible `MessageConverter` on both sender and receiver. `null` is the standard result when a request exceeds `replyTimeout` without receiving a matching reply.

## 4. Option A — Fixed Reply Queue

### 4.1. Principle

The client declares a queue with a **stable** name and configures `RabbitTemplate` to send that name in the request's `replyTo` property. A **reply listener container** on the client side consumes the reply queue and hands received messages to **the exact waiting RabbitTemplate**, so the template can pair each reply with its call via correlation.

```mermaid
flowchart LR
    A["RabbitTemplate (Client A)"] -->|"request"| Q["pricing.rpc.requests"]
    Q --> S["PricingRpcHandler"]
    S -->|"reply-to"| R["Fixed queue<br/>pricing.rpc.replies.client-a"]
    R --> L["Reply listener container"]
    L --> A
```

When using a **fixed reply queue**, calling `setReplyAddress(...)` alone is **not enough**: you must have a dedicated listener receiving replies and forwarding them to `RabbitTemplate`. Without that listener, the request may be processed successfully while the caller still times out.

### 4.2. Spring AMQP Configuration

In the client application, declare:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class FixedReplyRpcConfig {

    public static final String REPLY_QUEUE =
            "pricing.rpc.replies.client-a";

    @Bean
    public Queue fixedReplyQueue() {
        return QueueBuilder.durable(REPLY_QUEUE).build();
    }

    @Bean("pricingRpcTemplate")
    public RabbitTemplate pricingRpcTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setReplyAddress(REPLY_QUEUE);
        template.setReplyTimeout(5_000); // milliseconds
        return template;
    }

    @Bean
    public SimpleMessageListenerContainer pricingReplyListener(
            ConnectionFactory connectionFactory,
            @Qualifier("pricingRpcTemplate") RabbitTemplate rpcTemplate) {

        SimpleMessageListenerContainer container =
                new SimpleMessageListenerContainer(connectionFactory);
        container.setQueueNames(REPLY_QUEUE);
        container.setMessageListener(rpcTemplate);
        return container;
    }
}
```

Key points to note:

1. `fixedReplyQueue()` creates a queue with a stable name. Choosing `durable` allows the queue name/definition to survive a broker restart; it does not mean an in-flight Java call survives a restart.
2. `setReplyAddress(REPLY_QUEUE)` specifies the destination for reply messages.
3. `setReplyTimeout(5_000)` caps each wait at 5 seconds in this example.
4. `SimpleMessageListenerContainer` listens on the **reply queue** and delivers replies to `RabbitTemplate` via `setMessageListener(rpcTemplate)`.
5. The **request-handling service's** `@RabbitListener` still listens on `pricing.rpc.requests`; the client-side reply listener is a completely separate component.

A `Queue` bean is typically declared automatically by `RabbitAdmin` when a Spring Boot application has proper AMQP configuration and broker connectivity. Ensure the reply queue exists and the reply listener is running before issuing RPC calls.

### 4.3. Watch Out for Multiple Client Instances

Suppose **Client A** and **Client B** both use a shared fixed reply queue `pricing.rpc.replies.shared`, and each instance runs its own reply listener:

```text
Service --reply for A--> pricing.rpc.replies.shared
                            |             |
                     consumer A      consumer B
```

RabbitMQ can deliver a reply intended for A to consumer B. B's template has no matching pending request, so it cannot complete A's call. **Correlation identifies which call a reply belongs to, but it does not turn a shared competing-consumers queue into a multicast channel**.

In multi-replica deployments, the simplest safe pattern with fixed reply queues is giving **each client instance its own reply queue name** and its own listener. You must design a naming scheme, cleanup for obsolete queues, permissions, and deterministic name re-initialization if using durable queues.

## 5. Option B — Temporary Reply Queue with AnonymousQueue

### 5.1. Characteristics

Spring AMQP's `AnonymousQueue` generates a collision-resistant name for a queue scoped to the **application instance lifecycle**. This queue is typically **non-durable**, **exclusive**, and **auto-delete**: it is not expected to be long-lived, and RabbitMQ cleans it up based on the corresponding connection/consumer lifecycle.

In this example, the queue is created **once per instance during bean initialization**, not once per request. Multiple concurrent RPCs from the same instance can share this temporary queue, and `RabbitTemplate` matches each reply by correlation.

### 5.2. Complete Configuration

Replace the **entire `FixedReplyRpcConfig` class** from Section 4 with the following configuration, keeping the request queue, handler, and client from Section 3 unchanged:

```java
import org.springframework.amqp.core.AnonymousQueue;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TemporaryReplyRpcConfig {

    @Bean
    public AnonymousQueue instanceReplyQueue() {
        return new AnonymousQueue();
    }

    @Bean("pricingRpcTemplate")
    public RabbitTemplate pricingRpcTemplate(
            ConnectionFactory connectionFactory,
            AnonymousQueue instanceReplyQueue) {

        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setReplyAddress(instanceReplyQueue.getName());
        template.setReplyTimeout(5_000);
        return template;
    }

    @Bean
    public SimpleMessageListenerContainer pricingReplyListener(
            ConnectionFactory connectionFactory,
            @Qualifier("pricingRpcTemplate") RabbitTemplate rpcTemplate,
            AnonymousQueue instanceReplyQueue) {

        SimpleMessageListenerContainer container =
                new SimpleMessageListenerContainer(connectionFactory);
        container.setQueues(instanceReplyQueue);
        container.setMessageListener(rpcTemplate);
        return container;
    }
}
```

`instanceReplyQueue` supplies the queue name to **both the template and the listener**, ensuring both agree on the same destination. The listener is still required because this is **an actual queue** configured as the template's `replyAddress`.

**Connection note:** an exclusive queue can only be accessed by a connection with matching ownership. In the configuration above, share the same `ConnectionFactory` for declaring and consuming the reply queue; do not move the reply listener to an incompatible connection factory. If the broker/connection drops, the client may lose the queue and must wait for re-declaration and consumer recovery before making further calls.

Do not use a temporary queue when replies must be retained for reading after the calling application shuts down. Even with a durable fixed queue, however, the application still needs separate request-state persistence if it wants to resume calls across restarts.

## 6. Option C — Using RabbitTemplate's Default Direct Reply-to

If the goal is simply standard short RPCs on RabbitMQ, you can **omit declaring a reply queue altogether**:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DirectReplyToRpcConfig {

    @Bean("pricingRpcTemplate")
    public RabbitTemplate pricingRpcTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setReplyTimeout(5_000);
        return template;
    }
}
```

When the broker supports **Direct Reply-to**, Spring AMQP typically uses it automatically for `sendAndReceive`/`convertSendAndReceive` if the template has no fixed reply address. RabbitMQ delivers replies directly to the requester via the special `amq.rabbitmq.reply-to` address without declaring a durable or auto-delete queue in the application queue list to hold those replies. Spring AMQP manages the appropriate listener internally; **you do not need to create a `SimpleMessageListenerContainer` for a reply queue** as in the previous two options.

Direct Reply-to reduces the overhead of declaring and cleaning up queues. In return, it provides **at-most-once** semantics for replies: an unavailable requester loses the response rather than retrieving it later from a persisted queue. This is usually an acceptable trade-off for synchronous request–reply with a timeout, though you should reconsider if replies are critical data that cannot be lost and must be retrieved later.

**Do not declare** `FixedReplyRpcConfig`, `TemporaryReplyRpcConfig`, and `DirectReplyToRpcConfig` simultaneously in the same demo application: all three define the `pricingRpcTemplate` bean name and are **mutually exclusive alternatives** for the same caller.

## 7. Correlation, Timeouts, and Actual Guarantees

### 7.1. How Does Correlation Work?

Two calls sharing the same reply queue can be answered out of send order:

```text
T0: Client sends request A -> correlation A
T1: Client sends request B -> correlation B
T2: Service returns reply B first -> completes call B
T3: Service returns reply A later  -> completes call A
```

`RabbitTemplate` manages correlation metadata for pending requests. With a `@RabbitListener` that returns a value, Spring AMQP handles constructing the reply and metadata so the template matches the right request. If you write low-level consumers/publishers yourself, you must preserve the correlation metadata; sending only the payload without the relevant properties will cause timeouts even when the reply reaches the queue.

Do not **arbitrarily reuse the same correlation ID** across multiple concurrent requests. When integrating with non-Spring AMQP systems, align on the reply-to/correlation contract on both sides and test concurrent requests with out-of-order replies.

### 7.2. Timing Out Does Not Mean the Request Was Cancelled

Suppose the client waits 5 seconds, while the server takes 8 seconds to compute the result:

- At second 5, `convertSendAndReceive(...)` may return `null` and the caller reports a timeout.
- The server **may still** finish the business work and send a late reply at second 8.
- The late reply may no longer have a pending request to correlate with; how it is handled depends on the reply mechanism and consumer state.

Therefore, **never blindly retry** a request with side effects such as debiting funds, confirming an order, or creating an order. When retrying, use an idempotency key/business request ID so the server recognizes an operation that has already run, or expose a status lookup API keyed by request ID.

### 7.3. A Durable Reply Queue Does Not Make RPC a Durable Transaction

A `durable` fixed reply queue preserves the **queue definition** across broker restarts. Whether messages themselves are persisted also depends on message delivery mode and broker/producer confirmations. Moreover, a thread waiting inside the JVM disappears when the process dies; restarting the application does not automatically resume an old `convertSendAndReceive(...)` call.

Accordingly, choose a fixed queue for **topology management** needs—do not treat it as a replacement for persisted request state, transactions, publisher confirms, safe retries, or monitoring.

## 8. Which Configuration Should You Choose in Practice?

| Scenario | Recommendation | Reason |
| --- | --- | --- |
| Spring Boot making short RPCs on RabbitMQ supporting Direct Reply-to | **Direct Reply-to** | Minimal config; no separate reply queue to manage. |
| Need observability and permissions on a named reply queue | **Fixed reply queue** | Stable name, easy to configure on the broker; requires a reply listener. |
| Multiple independent instances without manual queue naming | **Temporary AnonymousQueue** | Dedicated queue per instance, cleaned up automatically with lifecycle. |
| Multiple replicas sharing a single fixed reply queue | **Avoid competing-consumers setup** | Replies can be delivered to the wrong waiting instance. |
| Replies must survive client restarts or transactions run for minutes | **Design a stateful async workflow** | Blocking RPC and timeouts do not provide business recovery guarantees. |

For new Spring AMQP applications on RabbitMQ, typically start with **Direct Reply-to**; switch intentionally to fixed or temporary reply queues when specific topology, infrastructure, or operational requirements call for them.

## 9. Hands-On Testing

Enable only **one** reply configuration from Sections 4–6. You can run the request handler and caller in the same demo application; production systems usually separate them into two services.

1. Start RabbitMQ and the application containing `PricingRpcQueueConfig`, `PricingRpcHandler`, `PricingRpcClient`, and **one** reply configuration. Verify the application connects and the request queue is declared.
2. Once the listener is ready, invoke the `PricingRpcClient` Spring bean—for example from another controller or service—calling `getPrice("SKU-42")`.
3. Verify the expected result is `PRICE:SKU-42:129000`.
4. Send multiple SKUs in parallel and make the server return results with varying delays; verify each caller receives its matching reply.
5. Set `replyTimeout(1_000)` and simulate the server taking longer than 1 second; the caller must handle `null`/timeout without assuming the business operation was cancelled.
6. In the RabbitMQ Management UI, inspect the queues. With **fixed**, you will see `pricing.rpc.replies.client-a`; with **AnonymousQueue**, you will see a randomly generated queue name while the container is active; with **Direct Reply-to**, do not expect a physical application-created reply queue.
7. If using a fixed or temporary queue, stop the reply listener and send a request. Inspect the timeout and any queued messages. Restart the listener to observe late-reply behavior; do not treat a reply arriving after timeout as completing a request the caller already finished.

To simulate a timeout, temporarily modify the handler:

```java
@RabbitListener(queues = PricingRpcQueueConfig.REQUEST_QUEUE)
public String lookupPrice(String sku) throws InterruptedException {
    if ("SLOW".equals(sku)) {
        Thread.sleep(3_000); // Only for simulation in this exercise
    }
    return "PRICE:" + sku + ":129000";
}
```

This demo code intentionally blocks the listener thread. In production, long-running tasks should use proper work-queue design, load limits, and consistent timeouts; avoid arbitrarily blocking consumer threads.

## 10. Common Issues and Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Request is processed but caller still times out with fixed queue | `replyAddress` set without a reply listener; listener consuming the wrong queue. | Check `SimpleMessageListenerContainer`, `setQueueNames(...)`, and `setMessageListener(rpcTemplate)`. |
| Reply appears in queue but call does not complete | Mismatched correlation or reply consumed by another consumer. | Check correlation metadata, consumers on the reply queue, and client instance count. |
| Some replicas time out randomly | Replicas share a fixed reply queue as competing consumers. | Split reply queues per instance or switch to Direct Reply-to. |
| Temporary queue disappears | Connection closed; `exclusive`/`autoDelete` queue was removed. | Check connection health, listener lifecycle, and re-declaration behavior. |
| No reply queue visible in Management UI | Direct Reply-to is active; no regular reply queue exists. | Check `replyAddress` and Direct Reply-to mode; this may be expected. |
| `convertSendAndReceive(...)` returns `null` | No matching reply within `replyTimeout`; service failed or was slow. | Check request listener, processing duration, error logs, reply destination, and timeout. |
| Retrying after timeout performs business action twice | Server completed the first request even though client timed out. | Add an idempotency key and persist business state. |
| RabbitMQ is running but requests never reach handler | Request queue not declared or wrong routing key on default exchange. | Verify `pricing.rpc.requests` queue, listener, and vhost name. |

Beyond request/reply queue depth, monitor **RPC latency (p50/p95/p99), timeout rate, active pending requests, handler errors, late/unmatched-correlation replies**, and broker connection health. For recoverable errors, apply bounded retries and idempotency; otherwise, use dead-lettering and a dedicated investigation workflow on the request queue.

## 11. Self-Check Questions

1. When `RabbitTemplate` has no `replyAddress` configured and RabbitMQ supports Direct Reply-to, does it need to create a temporary reply queue for every request?
2. Why does a fixed reply queue require a `SimpleMessageListenerContainer` forwarding replies to that `RabbitTemplate`?
3. How can two replicas consuming the same fixed reply queue cause a client to time out even though the server replied?
4. How does `AnonymousQueue` differ from a durable queue in lifecycle and intended use?
5. If a client times out after 5 seconds while the server completes the transaction at 8 seconds, what consequence can an immediate retry cause?

**Suggested answers:** (1) No, Direct Reply-to is a dedicated mechanism that does not use regular reply queues; (2) the template needs to receive and correlate replies with pending calls; (3) A's reply may be consumed by B; (4) `AnonymousQueue` is instance-scoped and cleans up when its lifecycle ends; (5) the business operation may execute twice without idempotency.

## References

- [Spring AMQP Reference — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html): `RabbitTemplate`, reply-to, fixed reply queues, Direct Reply-to, and correlation.
- [Spring AMQP Reference — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): queue declarations, `RabbitAdmin`, and `AnonymousQueue`.
- [RabbitMQ — Direct Reply-to](https://www.rabbitmq.com/docs/direct-reply-to): reply-to mechanism without traditional queues, limitations, and delivery characteristics.
