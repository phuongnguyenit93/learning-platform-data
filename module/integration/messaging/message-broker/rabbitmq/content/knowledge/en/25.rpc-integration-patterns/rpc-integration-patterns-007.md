# `RabbitTemplate` request-reply and `AsyncRabbitTemplate`

> **Chapter:** RPC and integration patterns  
> **Scope:** RabbitMQ AMQP 0-9-1 with Java, Spring Boot, and Spring AMQP; synchronous request/reply via `RabbitTemplate`, asynchronous via `AsyncRabbitTemplate`, `replyTo`/`correlationId`, Direct Reply-To, timeouts, reliability, resource limits, and testing.

## 1. The problem: needing a result from another service

Suppose the checkout service needs a **shipping quote** from the shipping service before confirming an order. One integration approach is sending a request over RabbitMQ and receiving a reply message:

```text
Checkout Service                            Shipping Service
  requestQuote(sku, area)
       |                                           ^
       | publish request                           |
       v                                           |
  Exchange -> shipping.quote.requests.q -> @RabbitListener
       ^                                           |
       |               publish reply               |
       +------------ reply destination <-----------+
```

A single call may overlap in time with hundreds of other requests. Therefore, the client must know **which reply matches which request**, **how long to wait**, and **what to do when no reply arrives**. Spring AMQP supports these tasks via `RabbitTemplate` and `AsyncRabbitTemplate`.

Within RabbitMQ, this is **request/reply (RPC-style messaging)**: a client sends a request to a queue listened to by a server, and the server processes it and sends a response to a destination specified by the client. Distinguish this style from:

- **Work queue**: the API typically returns a `jobId` while a background task executes; no direct RabbitMQ reply is required.
- **Pub/sub**: a single event can route to multiple queues; there is no one-request-to-one-response relationship.
- **HTTP synchronous call**: receives results over the HTTP connection; with RabbitMQ, the response is **a separate message** on the broker.
- **`AsyncRabbitTemplate`**: does not block the calling thread while awaiting the reply, yet it is **still a request/reply model**, not fire-and-forget or job scheduling.

### Learning objectives

After this lesson, learners can:

1. Explain the roles of the request exchange/queue, `replyTo`, and `correlationId`.
2. Write a Spring Boot app using `@RabbitListener` to return replies and `RabbitTemplate.convertSendAndReceive` to receive results synchronously.
3. Write an `AsyncRabbitTemplate` client handling `CompletableFuture`, timeouts, and routing errors.
4. Compare Direct Reply-To with named reply queues, explaining durability and scale-out limitations.
5. Design timeouts, retries, idempotency, backpressure, and RPC observability when services fail or slow down.

## 2. The request/reply flow over RabbitMQ

A request typically carries three core pieces of information:

- **Request address:** the exchange and routing key the client publishes to.
- **`replyTo`:** the address where the responder sends the result back.
- **`correlationId`:** the key helping the client match a response to a waiting request.

```mermaid
sequenceDiagram
    participant C as Checkout / RPC Client
    participant R as RabbitMQ
    participant S as Shipping / @RabbitListener
    C->>R: publish request<br/>routingKey=shipping.quote<br/>replyTo=...<br/>correlationId=c-100
    R->>S: deliver request
    S->>S: Compute shipping fee
    S->>R: publish reply to replyTo<br/>correlationId=c-100
    R->>C: deliver reply
    C->>C: Match c-100 to waiting request
```

| Concept | Who creates/manages it? | Purpose |
| --- | --- | --- |
| **Request queue** | Broker/application topology | Holds requests awaiting responder processing |
| **`replyTo`** | Client or Spring template | Specifies where the client receives replies |
| **`correlationId`** | Client/Spring template | Matches a reply to the right request |
| **`messageId`** | Publisher if desired | Identifies a message/event; does not replace `correlationId` |
| **`deliveryTag`** | Broker per consumer channel | ACK/NACK deliveries; never use as an RPC ID |
| **Publisher confirm** | Broker sent to publisher | Confirms broker took responsibility for the publish |
| **Reply message** | Sent by responder | Business result from the queried service |

A properly correlated reply **does not prove** every business side effect is exactly-once. If a reply is lost, the client may not know whether the responder finished processing.

### Who manages `replyTo` and correlation?

At the low-level AMQP layer, developers set `replyTo`/`correlationId` manually and maintain a pending-request map. With `RabbitTemplate.sendAndReceive` or `convertSendAndReceive` and `AsyncRabbitTemplate`, most of this plumbing is handled by the library. A responder written with `@RabbitListener` can simply **return a value**; Spring AMQP's reply mechanism converts the value into a reply message, sends it to `replyTo`, and maintains correlation.

You do not need to create a reply queue manually for the default **Direct Reply-To** option when the broker supports it. Still, you must understand its limits in section 8.

## 3. Choosing synchronous or asynchronous invocation

| Criterion | `RabbitTemplate` request/reply | `AsyncRabbitTemplate` |
| --- | --- | --- |
| Primary API | `sendAndReceive` / `convertSendAndReceive` | Corresponding methods returning a future |
| Calling thread | Blocks until reply or timeout | Returns a `CompletableFuture` right after initiating request |
| Value on success | `Message` or converted object | Future completes with `Message` or object |
| Reply timeout | Typically returns `null` | Future completes exceptionally with `AmqpReplyTimeoutException` |
| Default timeout | About **5 seconds** (`replyTimeout`) | About **30 seconds** (`receiveTimeout`) |
| Correlation | Managed by template | Managed by template |
| Best when | Few RPCs, blocking caller thread is acceptable, simple API | Many in-flight RPCs, callbacks, or async composition |
| Does NOT solve | Responder crashes, lost replies, duplicate side effects | Same risks; a future is not a durable job |

These defaults and APIs are documented in Spring AMQP; to enforce SLOs, **always configure explicit timeouts** rather than relying on defaults.

**Architectural choice:** RPC usually fits short, fast, time-bounded queries such as fetching config, pricing, or checking inventory. For multi-minute tasks (report exports, video encoding, batch jobs), consider a work queue + `jobId`/dedicated status store.

## 4. Preparing the Spring Boot project

Add `spring-boot-starter-amqp` to a Java/Maven-configured Spring Boot application:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Example `application.yml` using local RabbitMQ:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /
    username: guest
    password: guest
    publisher-confirm-type: correlated
    publisher-returns: true
    listener:
      simple:
        concurrency: 2
        max-concurrency: 6
        prefetch: 5
        acknowledge-mode: auto
```

`guest/guest` is normally restricted by RabbitMQ to localhost connections; production requires dedicated accounts, secrets, TLS as needed, and vhost permissions. Publisher confirm/return properties only enable broker-level publish feedback; **they do not replace business replies**.

To keep learning focused, the first implementation uses `String` for requests and replies, matching `SimpleMessageConverter`. For DTOs/JSON, configure an appropriate message converter and verify type mappings between client and server (section 11).

## 5. Declaring request topology with Spring beans

In this example, checkout queries shipping via queue `app.shipping.quote.requests.q`. The exchange is direct with routing key `shipping.quote`:

```java
package com.example.rpc.config;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QuoteRpcTopology {

    public static final String REQUEST_EXCHANGE = "app.shipping.rpc";
    public static final String REQUEST_QUEUE = "app.shipping.quote.requests.q";
    public static final String REQUEST_KEY = "shipping.quote";

    @Bean
    public DirectExchange shippingRpcExchange() {
        return new DirectExchange(REQUEST_EXCHANGE, true, false);
    }

    @Bean
    public Queue shippingQuoteRequestQueue() {
        return QueueBuilder.durable(REQUEST_QUEUE).build();
    }

    @Bean
    public Binding shippingQuoteBinding(
            @Qualifier("shippingQuoteRequestQueue") Queue queue,
            @Qualifier("shippingRpcExchange") DirectExchange exchange) {

        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(REQUEST_KEY);
    }
}
```

In Spring Boot with an active `RabbitAdmin`, `Queue`, `Exchange`, and `Binding` beans are declared on the broker when the connection is established.

**Distinction to keep in mind:** the request queue exists on the broker, whereas Direct Reply-To may **not create a real reply queue**. Never declare a queue named `amq.rabbitmq.reply-to` as a business queue.

When split into separate client and server deployments, only the deployment assigned topology ownership needs to declare these beans; clients can simply know the exchange/routing key once infrastructure provisions the resources.

## 6. Responder: returning results directly from `@RabbitListener`

A Spring AMQP responder can return a value from a `@RabbitListener` method. Spring creates the reply message using the request's `replyTo`.

```java
package com.example.rpc.shipping;

import com.example.rpc.config.QuoteRpcTopology;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ShippingQuoteResponder {

    @RabbitListener(queues = QuoteRpcTopology.REQUEST_QUEUE)
    public String calculateQuote(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }

        // Fixed demo calculation to test RPC; real logic can query tariffs.
        int fee = sku.startsWith("HEAVY") ? 95000 : 30000;
        return "sku=" + sku + ";feeVnd=" + fee;
    }
}
```

When a client sends `"SKU-1024"`, an example reply is:

```text
sku=SKU-1024;feeVnd=30000
```

Things to note:

- `@RabbitListener` handles requests **asynchronously relative to the producer**, though **the method runs synchronously on the consumer thread**.
- Returning a `String` lets the framework construct and send the reply. There is no need to manually read `replyTo` and publish the reply here.
- If the method throws an exception, **do not assume the client receives an error object by default**. Depending on the container/error handler, the request may be rejected/requeued/dead-lettered while the client times out.
- If a listener has a return value but the request carries no `replyTo` and no `@SendTo` is configured, sending the reply lacks a target and can fail.
- If a responder should **not** send a reply, make the listener return `void`; do not expect the client to receive a response.

### Server can process multiple requests concurrently

Because multiple consumers can read the same request queue, one instance or multiple responder pods can process many RPCs concurrently. However, increasing `concurrency` increases load on underlying databases/APIs. Request/reply does not eliminate physical resource limits; always set quotas and timeouts on both client and server sides.

## 7. Synchronous client with `RabbitTemplate.convertSendAndReceive`

Create a dedicated `RabbitTemplate` for RPC to configure the reply timeout. If your application already uses Spring Boot's auto-configured `RabbitTemplate` with suitable settings, you can inject that bean instead of declaring another.

```java
package com.example.rpc.config;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RpcClientConfig {

    @Bean("rpcRabbitTemplate")
    public RabbitTemplate rpcRabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setReplyTimeout(4_000L); // 4 seconds
        template.setMandatory(true);       // Works with publisher-returns
        return template;
    }
}
```

Client class:

```java
package com.example.rpc.checkout;

import com.example.rpc.config.QuoteRpcTopology;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class ShippingQuoteClient {

    private final RabbitTemplate rpcRabbitTemplate;

    public ShippingQuoteClient(
            @Qualifier("rpcRabbitTemplate") RabbitTemplate rpcRabbitTemplate) {
        this.rpcRabbitTemplate = rpcRabbitTemplate;
    }

    public String getQuote(String sku) {
        Object response = rpcRabbitTemplate.convertSendAndReceive(
                QuoteRpcTopology.REQUEST_EXCHANGE,
                QuoteRpcTopology.REQUEST_KEY,
                sku);

        if (response == null) {
            throw new QuoteUnavailableException(
                    "Timed out waiting for shipping quote: " + sku);
        }
        if (!(response instanceof String quote)) {
            throw new IllegalStateException(
                    "Unexpected RPC response type: " + response.getClass());
        }
        return quote;
    }

    public static class QuoteUnavailableException extends RuntimeException {
        public QuoteUnavailableException(String message) {
            super(message);
        }
    }
}
```

**When `getQuote` is called**, the current thread **blocks** until a response arrives or `replyTimeout` expires. On expiration, `convertSendAndReceive` normally returns `null`; the application must treat that as an **unknown outcome**, never assuming the server did not process the request.

For unroutable requests, `mandatory=true` combined with publisher returns and appropriate settings can make `RabbitTemplate` throw `AmqpMessageReturnedException` instead of waiting until timeout. Distinguish routing errors, connection errors, and reply timeouts when deciding whether to retry or how to respond to the HTTP client.

### Differences between `sendAndReceive` and `convertSendAndReceive`

| API | Input | Output | When to use |
| --- | --- | --- | --- |
| `sendAndReceive(exchange, key, Message)` | `Message` with raw body bytes + properties | Raw reply `Message` | Need full control over body and properties |
| `convertSendAndReceive(exchange, key, Object)` | Java object encoded by converter | Decoded object from converter | Common case for Strings/DTOs |
| `convertSendAndReceiveAsType(...)` | Java object and expected return type | Decoded value per type token | Generic replies like `List<Quote>` with `SmartMessageConverter` |

Do not manually set `contentType=application/json` when the converter sends Java serialized objects or non-JSON Strings. Both sides must agree on a compatible serialization contract.

## 8. `replyTo`, `correlationId`, and Direct Reply-To

### 8.1. Default reply-to mechanism

When no named reply queue is set, `RabbitTemplate` typically **automatically selects Direct Reply-To if the broker supports it**, or falls back to an appropriate reply queue mechanism. Direct Reply-To is a RabbitMQ feature using the special address `amq.rabbitmq.reply-to`. It avoids creating a dedicated physical queue per RPC.

```mermaid
flowchart LR
    A[Client RabbitTemplate] -->|request| E{shipping.rpc}
    E --> Q[(shipping.quote.requests.q)]
    Q --> B[Shipping Responder]
    B -->|replyTo=amq.rabbitmq.reply-to...| R{RabbitMQ direct reply routing}
    R -->|reply message| A
```

Spring AMQP manages the reply listener/container and correlation mapping for the client. In standard Direct Reply-To mode, developers **do not need to create an extra `@RabbitListener` for replies** or a named reply queue.

Direct Reply-To avoids queue create/destroy overhead and suits short RPCs. However, it has an important caveat: **replies have at-most-once semantics and are not durably buffered by the broker**. If the requester disconnects or falls behind, replies can be lost. Thus, an RPC timeout does not prove the responder did not finish; design retries and idempotency for requests.

### 8.2. Template-managed Correlation ID

With multiple in-flight requests:

```text
Request A: correlationId = c-100
Request B: correlationId = c-101
Reply B arrives first -> matched to c-101
Reply A arrives next  -> matched to c-100
```

`RabbitTemplate` normally generates correlation IDs automatically to match replies. By default, the template can overwrite caller-provided correlation IDs. If you genuinely need application-provided IDs, configure `setUserCorrelationId(true)` on `RabbitTemplate` and **guarantee uniqueness yourself**.

For non-Spring responders, read `replyTo` and `correlationId` from the request, publish the reply to the right address, and copy the correlation ID so the client correlates accurately. With `@RabbitListener` returning a value, Spring normally handles this automatically.

### 8.3. Correlation ID vs. publisher `CorrelationData`

Despite similar names, these are two different concepts:

- **AMQP `correlationId`**: links a reply to an RPC request.
- **Spring `CorrelationData`**: tracks publisher confirms/returns for a publish call.

Receiving a **publisher ACK** only proves the broker took responsibility for the request publish per confirm mode, **not that the server finished and sent a reply**. Conversely, receiving a reply shows the request reached a responder, but does not replace business-level reliability policies for other operations.

## 9. When should you use a fixed reply queue?

A **named reply queue** is useful when you need control over consumers, reply flows, or want the broker to buffer replies across brief interruptions. Unlike Direct Reply-To, a real reply queue can be declared with custom attributes and consumed by a listener container.

```mermaid
flowchart LR
    C[RPC Client instance A] -->|request, replyTo=rpc.reply.a| E{Request exchange}
    E --> Q[(Request queue)]
    Q --> S[RPC Server]
    S -->|publish to default exchange<br/>routingKey=rpc.reply.a| RA[(Reply queue A)]
    RA --> C
```

When using `RabbitTemplate` with a **fixed reply queue**, you must wire a reply listener container to the template and configure the reply address accurately; otherwise, the client receives no replies and times out. Principle configuration example (when intentionally moving off Direct Reply-To):

```java
package com.example.rpc.config;

import org.springframework.amqp.core.Queue;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class FixedReplyQueueConfig {

    public static final String REPLY_QUEUE = "rpc.reply.checkout.instance-a";

    @Bean
    public Queue rpcReplyQueue() {
        return new Queue(REPLY_QUEUE, true);
    }

    @Bean
    public RabbitTemplate fixedReplyRabbitTemplate(
            ConnectionFactory connectionFactory) {

        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setReplyAddress(REPLY_QUEUE);
        template.setReplyTimeout(5_000);
        return template;
    }

    @Bean
    public SimpleMessageListenerContainer rpcReplyListenerContainer(
            ConnectionFactory connectionFactory,
            @Qualifier("fixedReplyRabbitTemplate") RabbitTemplate fixedReplyRabbitTemplate) {

        SimpleMessageListenerContainer container =
                new SimpleMessageListenerContainer(connectionFactory);
        container.setQueueNames(REPLY_QUEUE);
        container.setMessageListener(fixedReplyRabbitTemplate);
        return container;
    }
}
```

**This example is an alternative** to the earlier Direct Reply-To template; in real integration use `@Qualifier` whenever multiple `RabbitTemplate` beans exist to avoid ambiguous injection. Never register both client configs in the same app with ambiguous bean wiring.

Points to remember when scaling:

1. **Each client instance/template needs its own reply queue**; otherwise, instances compete for replies and may receive responses belonging to other instances' requests.
2. A durable reply queue does not guarantee lossless replies by itself: check message persistence, reply publisher confirms, consumer ACKs, and recovery workflows.
3. Clean up **orphan/late replies**, set TTLs, and monitor backlogs so reply queues do not grow indefinitely.
4. Deploying multiple pods with the exact same fixed reply queue name is a serious operational bug. Use a per-instance naming/lifecycle mechanism if choosing this model.
5. Direct Reply-To is usually simpler for small RPCs; a fixed reply queue suits cases where reply retention, observability, and consumer control outweigh volatile reply semantics.

## 10. `AsyncRabbitTemplate`: returning a future instead of blocking

`AsyncRabbitTemplate` provides `sendAndReceive` and `convertSendAndReceive` methods similar to `RabbitTemplate`, returning results via `CompletableFuture`. This enables non-blocking clients: the calling thread can continue other work, or the future can integrate with an async HTTP endpoint.

In Spring AMQP 3.x, the main classes are:

| Type | Role |
| --- | --- |
| `org.springframework.amqp.rabbit.AsyncRabbitTemplate` | Sends requests and manages replies asynchronously |
| `org.springframework.amqp.rabbit.RabbitConverterFuture<T>` | Future for a converted result |
| `org.springframework.amqp.rabbit.RabbitMessageFuture` | Future for an unconverted `Message` reply |
| `CompletableFuture<T>` | Standard Java callback/composition API |
| `AmqpReplyTimeoutException` | Reply did not arrive on time; completes the future exceptionally |
| `SmartLifecycle` | Manages template start/stop with application lifecycle |

### Bean configuration

```java
package com.example.rpc.config;

import org.springframework.amqp.rabbit.AsyncRabbitTemplate;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AsyncRpcConfig {

    @Bean
    public AsyncRabbitTemplate asyncRabbitTemplate(
            ConnectionFactory connectionFactory) {

        AsyncRabbitTemplate template = new AsyncRabbitTemplate(
                connectionFactory,
                QuoteRpcTopology.REQUEST_EXCHANGE,
                QuoteRpcTopology.REQUEST_KEY);

        template.setReceiveTimeout(8_000L); // 8 seconds
        template.setMandatory(true);         // Works with publisher-returns
        return template;
    }
}
```

The constructor in the example uses **Direct Reply-To** and preconfigures default request exchange and routing key. `AsyncRabbitTemplate` manages reply reception through the configured mechanism; as a `SmartLifecycle` Spring bean, it starts/stops with the `ApplicationContext`. No separate `@RabbitListener` is needed to read Direct Reply-To replies.

In apps with multiple `RabbitTemplate`/connection factory configurations, verify permissions, converters, publisher returns, and confirms on the right instance. Avoid sharing a `RabbitTemplate` that already has custom return/confirm callbacks with `AsyncRabbitTemplate` if the library API relies on those callbacks for request/reply: callback conflicts can occur.

## 11. Complete asynchronous client

```java
package com.example.rpc.checkout;

import com.example.rpc.config.QuoteRpcTopology;
import java.util.concurrent.CompletableFuture;
import org.springframework.amqp.rabbit.AsyncRabbitTemplate;
import org.springframework.amqp.rabbit.RabbitConverterFuture;
import org.springframework.stereotype.Service;

@Service
public class AsyncShippingQuoteClient {

    private final AsyncRabbitTemplate asyncRabbitTemplate;

    public AsyncShippingQuoteClient(AsyncRabbitTemplate asyncRabbitTemplate) {
        this.asyncRabbitTemplate = asyncRabbitTemplate;
    }

    public CompletableFuture<String> getQuoteAsync(String sku) {
        RabbitConverterFuture<String> future =
                asyncRabbitTemplate.<String>convertSendAndReceive(
                        QuoteRpcTopology.REQUEST_EXCHANGE,
                        QuoteRpcTopology.REQUEST_KEY,
                        sku);

        return future.thenApply(reply -> {
            if (reply == null || reply.isBlank()) {
                throw new IllegalStateException("Empty shipping quote");
            }
            return reply;
        });
    }
}
```

Usage:

```java
CompletableFuture<String> quoteFuture =
        asyncShippingQuoteClient.getQuoteAsync("SKU-1024");

// Calling thread does not need to wait here.
quoteFuture.whenComplete((quote, error) -> {
    if (error != null) {
        System.err.println("RPC failed: " + error.getMessage());
    } else {
        System.out.println("RPC reply: " + quote);
    }
});
```

`whenComplete` is invoked when the future completes; calling code does not need to call `get()` or `join()` immediately. If another part of the program calls `get()`, it blocks the thread at that point. **Using `AsyncRabbitTemplate` does not make the responder faster and does not make network calls infallible.**

### Distinguishing immediate send errors from future errors

Some errors occur **immediately upon invocation** (e.g., invalid connection/configuration), while reply timeouts, returned messages, and post-publish failures cause **the future to complete exceptionally**. Clients should handle both:

- Synchronous exceptions when initiating the RPC.
- `future.whenComplete((result, error) -> ...)` for errors arising afterward.
- Caps on waiting futures and cleanup when requests time out.
- Never block or run heavy work directly on the callback thread; offload substantial CPU/I/O work to a bounded executor.

### Do not stack mismatched timeouts

If an HTTP request times out at 2 seconds while `AsyncRabbitTemplate.receiveTimeout=30 seconds`, the HTTP client has already given up while the RabbitMQ client still holds the pending future. Define an **overall deadline** and budget it across layers:

```text
HTTP client deadline:             5.0 s
Application overhead:             0.2 s
RabbitMQ request/reply timeout:   3.5 s
Buffer to return HTTP response:   1.3 s
```

This is just an example time budget; adjust according to request p95/p99, queue wait time, responder load, and retry policies.

## 12. How do the two templates' timeouts differ?

### `RabbitTemplate`

`RabbitTemplate` has `replyTimeout`, defaulting to roughly **5,000 ms**. When no reply arrives within that window, `sendAndReceive` and `convertSendAndReceive` typically return **`null`**.

```java
Object reply = rpcRabbitTemplate.convertSendAndReceive(
        QuoteRpcTopology.REQUEST_EXCHANGE,
        QuoteRpcTopology.REQUEST_KEY,
        "SKU-1024");

if (reply == null) {
    // Timed out. Unknown whether responder finished processing.
}
```

### `AsyncRabbitTemplate`

`AsyncRabbitTemplate` has `receiveTimeout`, defaulting to roughly **30,000 ms**. On expiration, the future completes exceptionally with `AmqpReplyTimeoutException`, typically handled in a callback:

```java
RabbitConverterFuture<String> future =
        asyncRabbitTemplate.<String>convertSendAndReceive(
                QuoteRpcTopology.REQUEST_EXCHANGE,
                QuoteRpcTopology.REQUEST_KEY,
                "SKU-1024");

future.whenComplete((reply, error) -> {
    if (error != null) {
        // Classify timeout, broker return, connection error, or conversion error.
        // Log correlation/request ID; do not infer server did not process.
    } else {
        // Use reply.
    }
});
```

**Do not confuse** `RabbitTemplate`'s `replyTimeout` with `AsyncRabbitTemplate`'s `receiveTimeout`. Configuring one does not configure the other.

### When a reply arrives late

```mermaid
sequenceDiagram
    participant C as Client
    participant R as RabbitMQ
    participant S as Responder
    C->>R: RPC request c-100
    R->>S: Deliver c-100
    Note over C: 4-second deadline
    C->>C: Timeout, discard waiting state
    S->>S: Finishes after 6 seconds
    S->>R: Reply c-100
    Note over R,C: Reply may not arrive or is treated as late/unmatched
```

Spring templates contain correlation logic to avoid matching late replies to other requests. However, an overdue reply cannot rescue an already-closed HTTP request. Never treat timeout as a command to **cancel** responder work: a client-side RPC timeout does not roll back transactions or halt server execution.

## 13. Publisher confirm, returned request, and reply are three distinct signals

When reliability matters, distinguish:

| Signal | What does it mean? | What does it NOT tell you? |
| --- | --- | --- |
| Publisher `basic.ack` | Broker accepted responsibility for the request publish per confirm mode | Whether the responder finished processing |
| Publisher `basic.return` with `mandatory=true` | Request could not route to a queue per return conditions | Not a business response |
| RPC reply | Responder sent a result | Whether other workflow side effects were exactly-once |
| Consumer ACK request | Broker notified that delivery was processed | Whether the client received the reply |

`RabbitTemplate` can enable mandatory and publisher returns to detect unroutable requests instead of waiting for timeouts. Requirements include `publisherReturns=true` on the connection factory and not overriding the return callback in a way that conflicts with the RPC template.

With `AsyncRabbitTemplate`, you can enable publisher confirms and read confirm outcomes separately from the future:

```java
// When configuring AsyncRabbitTemplate:
template.setEnableConfirms(true);

// At the caller:
RabbitConverterFuture<String> future =
        asyncRabbitTemplate.<String>convertSendAndReceive(
                QuoteRpcTopology.REQUEST_EXCHANGE,
                QuoteRpcTopology.REQUEST_KEY,
                "SKU-1024");

// If enableConfirms and connection factory supports publisher confirms:
CompletableFuture<Boolean> confirmFuture = future.getConfirm();
if (confirmFuture != null) {
    confirmFuture.whenComplete((ack, error) -> {
        if (error != null || Boolean.FALSE.equals(ack)) {
            // Publisher did not receive a valid confirm ACK.
        }
    });
}
```

These two snippets belong in **two different configuration/call sites**, not inside one method. If the reply arrives before the publisher confirm, the library may discard the late confirm since the reply proves the request reached the responder; do not gate RPC completion on the confirm future once a valid reply arrives.

**Operational note:** replies sent over Direct Reply-To can be lost even after the request received a broker publisher confirm; request publisher confirms do not make replies durable.

## 14. Choosing a contract for business errors

A responder throwing an exception does not guarantee the client receives a structured error object. When an error occurs before the server sends a reply, the client may only see a **timeout**. To let clients distinguish `NOT_FOUND`, `INVALID_REQUEST`, or `PRICING_UNAVAILABLE`, define an explicit response contract.

Example JSON envelope:

```json
{
  "requestId": "quote-219",
  "status": "ERROR",
  "errorCode": "INVALID_SKU",
  "message": "SKU is not supported",
  "data": null
}
```

With an envelope, there are two main choices:

1. **Return a business response** for classified, handled errors; the listener completes and the framework sends the reply.
2. **Throw an exception** for infrastructure/transient failures; the container applies retry/NACK/DLQ policies while the client may time out.

Do not hide infrastructure failures by returning `status=SUCCESS` without results. Also avoid leaking stack traces, tokens, or sensitive details in replies sent to clients.

### Illustrating a responder returning controlled business errors

```java
@RabbitListener(queues = QuoteRpcTopology.REQUEST_QUEUE)
public String quote(String sku) {
    if (sku == null || sku.isBlank()) {
        return "ERROR:INVALID_SKU";
    }
    return "OK:" + sku + ":30000";
}
```

This is only a String contract for learning; production should use versioned DTO/JSON envelopes with schema validation. If multiple responder instances share one request queue, all must understand the same contract.

## 15. Idempotency: timeouts can create duplicate requests

Consider this sequence:

```mermaid
sequenceDiagram
    participant C as RPC Client
    participant R as RabbitMQ
    participant S as Inventory Service
    participant D as Database
    C->>R: reserveStock(requestId=reserve-42)
    R->>S: request
    S->>D: Decrement stock, COMMIT
    Note over C,R: Reply lost or arrives past deadline
    C->>C: RPC timeout
    C->>R: Retry reserveStock(requestId=reserve-42)
    R->>S: request delivered again
    S->>D: Check if requestId already processed
    D-->>S: Committed on previous attempt
    S->>R: Return old result, do not decrement stock again
```

If an RPC only performs a **side-effect-free lookup**, a retry is relatively simple. For `reserveStock`, `chargePayment`, or `createOrder`, however, a "client timeout" can happen **after the database commit** on the server. Retrying with a fresh ID risks applying the side effect twice.

Solution:

- Client creates a **unique business `requestId`** before sending and preserves it when retrying **the same logical request**.
- Responder persists processing history or an idempotency key in a durable transaction alongside the business mutation.
- Upon receiving the same `requestId`, the responder returns the **same saved result** or current processed status without repeating side effects.
- If the system calls a third-party API, pass an idempotency key to that API or use an outbox/saga workflow; a unique DB record alone does not guarantee external calls happen only once.

**`correlationId` matches responses for each request/reply exchange; `requestId` deduplicates business operations across retries.** The two IDs may differ. `messageId` can also carry a business ID if specified by the contract, though you should not assume every library preserves an invariant ID across producer retries automatically.

### Illustrative idempotency table

```sql
CREATE TABLE processed_rpc_requests (
    operation VARCHAR(80) NOT NULL,
    request_id VARCHAR(120) NOT NULL,
    response_payload JSONB,
    status VARCHAR(20) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (operation, request_id)
);
```

When implementing, handle claim and commit **atomically** so two workers cannot execute the same `requestId` concurrently; consider a `PROCESSING` state with a lease or row lock and crash recovery. Avoid holding a DB transaction open while waiting on slow external APIs. For complex flows, use a state machine/saga to handle uncertain outcomes.

## 16. Common pitfalls in request/reply

| Scenario | What the client sees | Actual meaning | How to handle |
| --- | --- | --- | --- |
| Missing queue/request route | Returned message (if mandatory/returns enabled) or timeout | Broker did not route request to intended queue | Check exchange, binding, vhost, permissions |
| Responder not started | Timeout; request may sit in queue | Request may still be waiting | Check consumer count, backlog |
| Slow responder | Timeout | May still be executing | Clear deadlines and safe idempotent retries |
| Responder finished, reply lost | Timeout | Side effect may have committed | Use `requestId` + idempotent responder |
| Client disconnects under Direct Reply-To | Timeout/error | Volatile reply may be lost | Reconnect, controlled retry |
| Reply correlation mismatch | Timeout or reply ignored | Could not correlate request/reply | Check correlation ID and reply handler |
| Reply content type/type mapping mismatch | Conversion exception | Message arrived but failed decoding | Align serializer/DTO/schema |
| Responder throws exception | Depends on retry and timeout | No default business reply | Error contract or retry/DLQ |
| Fixed reply queue shared across pods | One pod steals another pod's reply | RPC times out despite server reply | Unique reply queue per instance |
| Too many in-flight RPCs | Thread/future/channel/connection pool pressure | Rising latency, cascading timeouts | Bulkheads, admission control, timeouts |

Multiple failures can share the same "timeout" symptom, so instrument **layer-by-layer causes** across both the broker and responders.

## 17. Backpressure and timeout design in production

RPC over a message broker still faces capacity limits:

```mermaid
flowchart LR
    C[RPC Client / HTTP endpoint] -->|bounded in-flight| B[(Request queue)]
    B -->|prefetch| R[Responder consumers]
    R --> D[(Database)]
    R --> E[External API]
    R -->|reply| C
    M[Metrics / Alerts] -.-> C
    M -.-> B
    M -.-> R
```

If each request averages 200 ms at the responder and you need 50 req/s, you need roughly **10 concurrent invocations** at steady state (`50 × 0.2 = 10`). That is only a Little's Law estimate, excluding p95/p99, bursts, DB contention, and queue wait times. If the database allows at most 6 concurrent queries for this service, raising consumers to 40 will not automatically speed up RPCs.

A realistic policy enforces controls across layers:

| Layer | Control | Why |
| --- | --- | --- |
| Client | Timeouts/deadlines, bounded in-flight RPCs | Prevent unbounded thread/future buildup |
| HTTP caller | Deadline smaller than or aligned with RPC timeout | Prevent client abandoning while RPC lingers |
| Request queue | Durable/quorum per goals, intentional max-length policy | Protect broker resources |
| Responder listener | Proper concurrency, prefetch, ACK mode | Throttle incoming work |
| DB/API | Semaphores, connection pools, rate limits, circuit breakers | Protect dependencies |
| Retry | Backoff, max attempts, and idempotency | Avoid retry storms and duplicate side effects |
| Reply path | Direct Reply-To or appropriate fixed queue | Match volatile vs. durable requirements |
| Operations | p95/p99 metrics and DLQs | Diagnose root causes of timeouts |

**`AsyncRabbitTemplate` still needs a cap on pending futures.** If 2,000 HTTP requests/second arrive while responders complete only 200 RPCs/second, async calls avoid blocking some threads, yet request queues, memory, and pending futures still grow. Build a bulkhead with a bounded semaphore/queue at the client, cap waiting requests, and return controlled overload errors beyond the threshold.

## 18. Metrics and tracing for RPC

Carry and propagate:

- **`requestId`:** stable across logical retries.
- **`correlationId`:** matches request/reply for one exchange, managed by the template or configured explicitly.
- **`traceId`:** links traces across HTTP ingress, publish, consumer, and reply.
- **`operation`:** e.g., `shipping.quote`.
- **`schemaVersion`:** supports contract compatibility.

Useful metrics:

| Metric | Question |
| --- | --- |
| `rpc_request_total` by operation/status | How many RPCs were sent and completed? |
| `rpc_round_trip_seconds` p50/p95/p99 | How long did callers wait for replies? |
| `rpc_timeout_total` | Which operations time out most often? |
| `rpc_pending_futures` | How many requests are currently waiting? |
| `rpc_returned_total` | Are requests unroutable? |
| `rpc_publisher_nack_total` | Are broker publish errors occurring? |
| `rpc_late_reply_total` | Are replies arriving after timeouts? |
| `request_queue_ready/unacked` | Is the responder building a backlog? |
| `responder_processing_seconds` | Server-side business duration |
| `responder_error_total` / `dlq_depth` | Data errors, downstream outages, poison requests? |
| `idempotency_hit_total` | How many duplicate requests were caught? |

Metric names are illustrative; use RabbitMQ Management/Prometheus and Spring Boot Actuator/Micrometer, plus custom business instrumentation. Avoid logging sensitive payloads, tokens, or payment details; log useful IDs, operation names, latencies, and error codes.

### Tracing does not replace RPC correlation

You can propagate W3C `traceparent` via headers to continue tracing inside the responder, but **`traceId` does not replace `correlationId`**. One trace can span multiple distinct RPCs. Never use `deliveryTag` as a long-lived tracing key either, as tags are scoped to a single channel.

## 19. End-to-end test scenarios

In a lab environment, use local RabbitMQ with Spring Boot client and responder, declaring queues/bindings per section 5. You can run client and responder as two separate processes to simulate network failures.

### Test A — synchronous happy path

1. Start RabbitMQ and `ShippingQuoteResponder`.
2. Client calls `getQuote("SKU-1024")` with `replyTimeout=4s`.
3. Verify output `sku=SKU-1024;feeVnd=30000`.
4. Send multiple concurrent requests with different SKUs; verify replies never mix.

### Test B — asynchronous happy path

1. Define an `AsyncRabbitTemplate` bean with `receiveTimeout=8s`.
2. Call `getQuoteAsync("SKU-1024")` and register `whenComplete`.
3. Observe the method returning the future before the reply is processed.
4. Verify the future completes with the expected String without calling `get()` on the sending thread.

### Test C — timeout and late reply

1. Make the responder sleep 6 seconds while client `RabbitTemplate.replyTimeout=2s`.
2. Verify the client gets `null` and treats it as a timeout state.
3. Repeat with `AsyncRabbitTemplate.receiveTimeout=2s`; verify the future completes exceptionally.
4. After 6 seconds, observe the responder can still finish; never assume timeout cancels the transaction.

### Test D — unroutable request

1. Change the routing key to an unbound value.
2. Enable `publisher-returns=true` and `mandatory` on the template.
3. Send a request; observe returned-message error or timeout depending on actual configuration.
4. Restore the binding and retry. Distinguish routing errors from slow responders.

### Test E — lost reply under Direct Reply-To

1. Send a request and drop the client connection before the responder sends the reply.
2. Observe the reply is not durably held by the broker for the disconnected requester.
3. Reconnect the client and resend with **the same business requestId**.
4. If the responder has side effects, verify idempotency prevents executing twice.

### Test F — scale-out and fixed reply queues

1. Run two client instances with two waiting requests.
2. Under Direct Reply-To, verify correlation and routing back to the right instance.
3. When switching to fixed reply queues, configure **separate reply queues** and containers per instance.
4. Intentionally share one reply queue in the lab to observe misrouted replies/timeouts; then restore separate queues.

### Test G — load limits

1. Send a burst of 100 concurrent RPCs to a responder with 2 consumers.
2. Measure `rpc_pending_futures`, request queue ready depth, p95 latency, and timeouts.
3. Cap max in-flight at the client; try increasing responder concurrency while DB/API capacity remains.
4. Choose optimal limits based on successful throughput and response time, not just published message rate.

### Passing criteria

Learners accurately explain the relationship **request publish → request queue → responder → reply destination → correlation**, distinguish synchronous vs. asynchronous timeouts, understand Direct Reply-To volatility, handle duplicates via stable business IDs, and never mistake publisher ACKs for business replies.

## 20. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming `convertSendAndReceive` only needs a queue name, ignoring exchange/key | Requests never reach responder | Verify exchange/routing key/bindings |
| Manually declaring queue `amq.rabbitmq.reply-to` | Misunderstands Direct Reply-To pseudo-queue | Let Spring template manage Direct Reply-To |
| Treating `AsyncRabbitTemplate` as fire-and-forget | Unhandled timeout/error futures | Always observe completion/exceptions |
| Calling `future.join()` immediately after sending | Loses non-blocking caller benefits | Compose callbacks; block only when truly needed |
| Not configuring timeouts | RPCs hang past SLO, threads/futures pile up | Set explicit deadlines |
| Retrying requests with a new business ID | Duplicate side effects | Preserve `requestId` across retries and use idempotent responder |
| Using `correlationId` as a business transaction ID | May differ on each RPC attempt | Separate `requestId` from correlation |
| Mistaking publisher confirm for a reply | Returning success early before responder runs | Distinguish confirms from business responses |
| Sharing a fixed reply queue across pods | Replies arrive at wrong client, timeouts | Dedicated reply queue per instance/template |
| Trusting Direct Reply-To to retain replies across disconnects | Replies can be lost | Evaluate fixed queues and matching semantics |
| Putting stack traces in business responses | Leaks internal system details | Use controlled error envelopes |
| Not capping in-flight RPCs | Memory/channel/queue backlogs surge | Bulkheads, rate limits, backpressure |
| Using RPC for multi-minute jobs | High timeouts and tight coupling | Work queue + `jobId`/status or event callbacks |
| Setting JSON contentType when converter does not emit JSON | Deserialization failures | Standardize converters and contracts |
| Responder swallows exceptions and returns fake success | Corrupt business data | Classify errors, error contract, retry/DLQ |

## 21. Self-check questions

1. What do a request and reply use `replyTo` and `correlationId` for?
2. What does `RabbitTemplate.convertSendAndReceive` return when `replyTimeout` expires?
3. How does `AsyncRabbitTemplate.convertSendAndReceive` differ in threading and return type?
4. Why does Direct Reply-To avoid creating reply queues yet remain unsuitable when replies must be stored durably?
5. Why shouldn't two client pods share the same fixed reply queue name?
6. Does a publisher confirm ACK prove the responder finished processing?
7. If a responder commits successfully while the client times out, how should retries avoid charging twice?
8. How do `messageId`, `correlationId`, `requestId`, and `deliveryTag` differ?
9. Why does calling `get()` on a future immediately make the app block just like synchronous RPC?
10. When is RPC request/reply better than a work queue returning `202 + jobId`?
11. If the client timeout is 3 seconds while the responder requires at least 6 seconds, can raising concurrency solve everything?
12. What timeouts and quotas prevent request buildup when a downstream service slows down?

## 22. Key takeaways

Both `RabbitTemplate` and `AsyncRabbitTemplate` implement **request/reply over RabbitMQ**, handling request publishing, setting `replyTo`, and correlating responses. `RabbitTemplate` waits synchronously and typically returns `null` on reply timeout; `AsyncRabbitTemplate` returns a future for async completion handling and signals timeouts exceptionally on the future.

Direct Reply-To reduces reply queue management overhead, yet replies **are not durably stored**, so reply loss and timeouts must always be anticipated in design. Reliable RPC requires explicit timeouts/deadlines, handling returned messages and publisher confirms, idempotent responders, in-flight caps matched to server capacity, and choosing work queues whenever tasks exceed reasonable wait times.

## Official references

- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html)
- [Spring AMQP — AsyncRabbitTemplate Javadoc](https://docs.spring.io/spring-amqp/docs/3.2.8/api/org/springframework/amqp/rabbit/AsyncRabbitTemplate.html)
- [Spring AMQP — RabbitTemplate and AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [Spring Boot — RabbitMQ AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [RabbitMQ — RPC Tutorial (Java)](https://www.rabbitmq.com/tutorials/tutorial-six-java)
- [RabbitMQ — Direct Reply-To](https://www.rabbitmq.com/docs/direct-reply-to)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
