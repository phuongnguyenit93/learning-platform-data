# Request-reply via reply queue and `correlationId`

## 1. The problem: getting a result from an asynchronous call

RabbitMQ is often used to emit one-way events: a publisher sends a message to an exchange, the broker routes it through a binding into a queue, and a consumer processes it without the publisher waiting. However, some business flows need to **send a request and receive a corresponding result**, such as `Pricing Service` asking `Tax Service` for an order's tax amount, or `Order Service` asking the inventory system to check availability before confirming an order.

The **request-reply (RPC over messaging)** pattern organizes a two-way exchange on AMQP infrastructure:

1. The client creates a request message and places the **reply destination** in the `replyTo` property.
2. The client attaches a **correlation identifier** `correlationId` to recognize the response belonging to that exact request.
3. The server receives the request from the request queue, performs the work, and publishes the response to `replyTo`, **preserving the original `correlationId`**.
4. The client reads the message from the reply queue and looks up `correlationId` to complete the waiting call.

This lesson belongs to the **RPC and integration patterns** chapter in module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, targeting asynchronous messaging systems with exchanges, queues, bindings, and routing via Java or Spring AMQP; alongside practicing publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, security, and cluster operations.

After this lesson, you will be able to:

- Explain the roles of `replyTo` and `correlationId` in an RPC round trip.
- Create a **temporary reply queue** for a client using the RabbitMQ Java Client and write a server that replies with the matching correlation ID.
- Manage multiple concurrent requests with a collection of pending calls without mixing up responses across them.
- Identify timeouts, late replies, duplicate requests/responses, and the limitations of RPC over a broker.
- Distinguish the manual Java Client pattern from Spring AMQP's `RabbitTemplate.convertSendAndReceive(...)`.

## 2. How does RPC over RabbitMQ differ from standard HTTP calls?

An HTTP call typically binds request and response to a protocol-managed connection/stream. In RabbitMQ, **the request and response are two independent AMQP messages**, potentially traveling through different queues, and both sides must manage correlation, timeouts, error payloads, and connection lifecycles.

```mermaid
sequenceDiagram
    autonumber
    participant C as RPC Client
    participant RQ as Request queue
    participant S as RPC Server
    participant REP as Reply queue

    C->>REP: Declare temp queue + register consumer
    C->>RQ: Publish request [replyTo, correlationId=abc-123]
    RQ->>S: Deliver request
    S->>S: Execute business logic
    S->>REP: Publish response [correlationId=abc-123]
    S-->>RQ: ACK request after reply publish
    REP->>C: Deliver response
    C->>C: Look up abc-123 and complete future
```

In the diagram, the request queue can be a durable queue with multiple competing servers; the reply queue usually belongs to **one client or one client instance**. The server ACKing the request after publishing the response does not prove the client received the response: stronger reliability requires combining publisher confirms, idempotency, and mechanisms to handle unknown outcomes.

| Component | Responsibility | Notes |
| --- | --- | --- |
| **Request exchange / queue** | Receives and distributes requests to servers. | The example uses default exchange `""` and an explicitly named queue. |
| **`replyTo`** | Specifies where the server should send the response. | For regular reply queues, usually the queue name; this is an AMQP property, not an arbitrary header. |
| **`correlationId`** | Links a request with its response. | Must be copied verbatim into the response by the server. |
| **Reply queue** | Holds responses for the client. | Can be temporary, exclusive/auto-delete; separate from the request queue. |
| **Pending map/future** | Matches responses to waiting calls. | Must remove entries on success, error, or timeout. |
| **Timeout** | Limits how long to wait for a result. | Does not automatically cancel work running on the server. |

**`correlationId` is not a routing key.** RabbitMQ uses exchanges, routing keys, and bindings to pick queues; the correlation ID is used by the **application** to find the right call. With `replyTo` alone and no `correlationId`, a client making parallel requests cannot tell which request a response belongs to.

## 3. How to choose a reply queue?

### 3.1. Temporary queue, dedicated to a single connection/client

In the Java Client, a concise option for hands-on practice:

```java
String replyQueue = channel.queueDeclare("", false, true, true, null)
                           .getQueue();
```

Parameters of `queueDeclare(queue, durable, exclusive, autoDelete, arguments)`:

| Parameter | Value | Meaning |
| --- | --- | --- |
| Queue name | `""` | Asks the broker to generate a unique name, e.g., `amq.gen-...`; client retrieves the returned name. |
| `durable` | `false` | Queue is not preserved across broker restarts. |
| `exclusive` | `true` | Queue belongs to the declaring connection; other connections cannot use it as a regular queue. |
| `autoDelete` | `true` | Queue can be deleted when the last consumer cancels after having had a consumer. |
| `arguments` | `null` | No extra TTL/limits in the demo. |

An **exclusive** queue is also deleted when its owning connection closes. This fits short interactive calls; a response arriving after the client closes its connection may have nowhere left to land.

RabbitMQ provides a **default exchange** (`""`) with automatic bindings to every queue by its queue name. Thus, the server can publish the response as follows:

```java
channel.basicPublish("", replyTo, replyProperties, responseBytes);
```

Here `replyTo` is the queue name supplied by the client, used as the routing key on the default exchange. The broker **does not** automatically read `replyTo` and forward the response: the server must actively publish to that address.

### 3.2. Fixed or shared reply queues

In long-running services, you can create **one reply queue per client instance** and reuse it across many RPC calls. Instances need isolated reply queues or a strict response-distribution strategy. If multiple instances put competing consumers on **the same reply queue**, instance A may pick up a response meant for instance B; A's pending map lacks that correlation ID, so the response may be ignored and B times out.

Do not solve this by infinitely requeuing unrecognized responses. Define clear reply queue ownership, clean up timed-out requests, monitor late replies, and design a proper scale-out strategy. Fixed/durable queues need storage, message count limits, and cleanup policies; do not assume replies stay around long like business events.

### 3.3. Direct Reply-To

RabbitMQ also features **Direct Reply-To** via the special address `amq.rabbitmq.reply-to`. It optimizes RPC by enabling replies without declaring a regular reply queue per client. However, Direct Reply-To lacks the storage characteristics of durable reply queues and can lose responses if the client is unavailable; do not treat it as guaranteed response storage.

In this lesson, we deliberately use a **real reply queue** to make `replyTo`, the default binding, and queue lifecycle explicit. When using Spring AMQP, `RabbitTemplate` can automatically use Direct Reply-To when supported by configuration and broker; the differences are covered in section 8.

## 4. Pure Java Client example: RPC squaring service

We implement a server that accepts `"square:7"` and returns `"49"`. This example focuses on the messaging mechanics rather than representing a calculation that requires a network RPC. Java 17+ and RabbitMQ Java Client 5.x are sufficient.

### 4.1. Dependency and connection configuration

In a standalone Maven project:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.22.0</version>
</dependency>
```

`5.22.0` is an **illustrative version**, not a claim of the latest release. Real projects must choose a compatible version and maintain their own dependency update policy.

The two programs below read `RABBITMQ_HOST`, `RABBITMQ_PORT`, `RABBITMQ_VHOST` (with local defaults) and require `RABBITMQ_USERNAME` and `RABBITMQ_PASSWORD` from environment variables. Do not hardcode credentials in source code or repositories. The broker must be listening on the AMQP port (commonly `5672` without TLS), and the account needs permissions in the chosen vhost.

### 4.2. Server: reading requests and copying the correlation ID

Create `src/main/java/example/rpc/SquareRpcServer.java`:

```java
package example.rpc;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;

public final class SquareRpcServer {
    private static final String REQUEST_QUEUE = "demo.rpc.square.requests";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "localhost"));
        factory.setPort(Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        factory.setUsername(requiredEnv("RABBITMQ_USERNAME"));
        factory.setPassword(requiredEnv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection("square-rpc-server");
             Channel channel = connection.createChannel()) {

            channel.queueDeclare(REQUEST_QUEUE, true, false, false, null);
            channel.basicQos(10);

            channel.basicConsume(REQUEST_QUEUE, false, (consumerTag, delivery) -> {
                long deliveryTag = delivery.getEnvelope().getDeliveryTag();
                String replyTo = delivery.getProperties().getReplyTo();
                String correlationId = delivery.getProperties().getCorrelationId();

                if (replyTo == null || replyTo.isBlank()
                        || correlationId == null || correlationId.isBlank()) {
                    // Request breaks RPC contract: do not requeue endlessly.
                    channel.basicReject(deliveryTag, false);
                    return;
                }

                try {
                    String request = new String(
                            delivery.getBody(), StandardCharsets.UTF_8);
                    String response = calculate(request);

                    AMQP.BasicProperties replyProps =
                            new AMQP.BasicProperties.Builder()
                                    .correlationId(correlationId)
                                    .contentType("text/plain")
                                    .build();

                    // replyTo is the routing key to the reply queue via the default exchange.
                    channel.basicPublish(
                            "", replyTo, replyProps,
                            response.getBytes(StandardCharsets.UTF_8));

                    // Published response; not guaranteed the client received it.
                    channel.basicAck(deliveryTag, false);
                } catch (Exception failure) {
                    System.err.println("RPC handling failed: " + failure);
                    // Demo stopping point; configure DLX to retain failed requests.
                    channel.basicNack(deliveryTag, false, false);
                }
            }, consumerTag -> System.out.println("Consumer cancelled: " + consumerTag));

            System.out.println("RPC server listening. Press Enter to stop.");
            System.in.read();
        }
    }

    private static String calculate(String request) {
        if (!request.startsWith("square:")) {
            return "ERROR:unknown-operation";
        }
        try {
            long input = Long.parseLong(request.substring("square:".length()));
            return Long.toString(Math.multiplyExact(input, input));
        } catch (NumberFormatException | ArithmeticException invalid) {
            return "ERROR:invalid-number-or-overflow";
        }
    }

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing environment variable: " + key);
        }
        return value;
    }
}
```

Key aspects of the server:

- `basicConsume(..., false, ...)` uses **manual acknowledgement**. The server does not ACK upon receiving the request.
- The server reads `replyTo` and `correlationId` from the **request properties**; the response preserves that exact `correlationId`.
- The server deterministically handles invalid input with an `ERROR:...` response, avoiding pointless retry loops on bad data.
- `basicQos(10)` limits unACKed deliveries within the prefetch scope; a server instance can run multiple consumers/channels if scaling is needed.
- The server uses `basicNack(..., requeue=false)` on unhandled exceptions to avoid infinite loops; configure DLX/DLQ on the request queue to investigate errors.

**Reliability limit of the demo code:** `basicPublish` only sends the response and then `basicAck`s the request, **without publisher confirms** for the response. If the connection drops at the exact wrong moment, the client might miss the response even though the server ACKed the request. Production requires confirm/return policies and duplicate handling rather than treating this demo as exactly-once RPC.

### 4.3. Client: creating the reply queue and awaiting the matching correlation ID

Create `src/main/java/example/rpc/SquareRpcClient.java`:

```java
package example.rpc;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class SquareRpcClient {
    private static final String REQUEST_QUEUE = "demo.rpc.square.requests";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "localhost"));
        factory.setPort(Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        factory.setUsername(requiredEnv("RABBITMQ_USERNAME"));
        factory.setPassword(requiredEnv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection("square-rpc-client");
             Channel channel = connection.createChannel()) {

            // For the lab, declare with the same attributes as the server.
            // Production usually provisions request queues via a single clear owner.
            channel.queueDeclare(REQUEST_QUEUE, true, false, false, null);

            String replyQueue = channel.queueDeclare(
                    "", false, true, true, null).getQueue();
            String correlationId = UUID.randomUUID().toString();
            CompletableFuture<String> responseFuture = new CompletableFuture<>();

            // Register reply consumer BEFORE publishing request to avoid race.
            channel.basicConsume(replyQueue, true, (consumerTag, delivery) -> {
                String receivedId = delivery.getProperties().getCorrelationId();
                if (!correlationId.equals(receivedId)) {
                    // Do not complete the wrong request.
                    System.err.println("Ignored unknown correlationId: " + receivedId);
                    return;
                }
                responseFuture.complete(new String(
                        delivery.getBody(), StandardCharsets.UTF_8));
            }, consumerTag -> {
                responseFuture.completeExceptionally(
                        new IllegalStateException("Reply consumer cancelled"));
            });

            AMQP.BasicProperties requestProps =
                    new AMQP.BasicProperties.Builder()
                            .replyTo(replyQueue)
                            .correlationId(correlationId)
                            .contentType("text/plain")
                            .deliveryMode(2) // Persistent request for durable queue.
                            .build();

            channel.basicPublish(
                    "", REQUEST_QUEUE, requestProps,
                    "square:7".getBytes(StandardCharsets.UTF_8));

            try {
                String response = responseFuture.get(5, TimeUnit.SECONDS);
                System.out.println("RPC response=" + response
                        + ", correlationId=" + correlationId);
            } catch (TimeoutException timeout) {
                System.err.println("RPC timeout; server might still be processing "
                        + correlationId);
                // Cannot infer that the request definitely was not processed.
            }
        }
    }

    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing environment variable: " + key);
        }
        return value;
    }
}
```

**Why should the client register the consumer before sending?** The server can process very fast. If the client publishes the request and then registers the reply consumer, the reply may already sit in the queue and be read once the consumer starts, but creating/checking request lifecycle state becomes prone to race conditions or unintended timeouts when managing multiple calls. The clear order is **declare queue → register consumer → record pending request → publish**.

This example sends only **one request**, so a single `CompletableFuture` and checking one `correlationId` suffice. For multiple concurrent requests, do not create a new listener for every request; share one reply consumer and use a `ConcurrentHashMap` to match responses. The next section covers this pattern.

### 4.4. Expected output and limitations

Run the server in one terminal, then run the client with appropriate environment configuration. If topology and broker permissions are valid, the client should print:

```text
RPC response=49, correlationId=550e8400-e29b-41d4-a716-446655440000
```

The UUID above is just an example; the actual value will differ. If the client times out while the server finishes calculating later, the response may be sent to a reply queue that was already deleted when the client closed its connection. That is a **late response**, not evidence that the server failed to process the request.

`autoAck=true` on the reply consumer causes the broker to treat the response as delivered without waiting for the application to confirm persisting the result. This simplifies short-lived RPCs, but is unsuitable when responses must be durably retained. The request publisher also omits publisher confirms; `deliveryMode(2)` requests message persistence, but **does not replace confirms** and depends on the queue/broker.

## 5. Multiple pending requests on the same reply queue

In a real service, many threads can make RPC calls at the same time. If every call opened its own connection and queue, broker resource usage would grow rapidly. The standard pattern is **one reply consumer per instance**, with multiple pending requests distinguished by `correlationId`:

```java
// Structural illustration, not a standalone runnable class.
ConcurrentMap<String, CompletableFuture<String>> pending =
        new ConcurrentHashMap<>();

// When starting a new request:
String correlationId = UUID.randomUUID().toString();
CompletableFuture<String> future = new CompletableFuture<>();
pending.put(correlationId, future); // Register BEFORE publishing.

// When the single reply consumer callback receives a response:
String receivedId = delivery.getProperties().getCorrelationId();
CompletableFuture<String> waiting = pending.remove(receivedId);
if (waiting != null) {
    waiting.complete(new String(delivery.getBody(), StandardCharsets.UTF_8));
} else {
    // Unknown, duplicate, or post-timeout response.
    logUnknownReply(receivedId);
}

// When timing out/cancelling a request:
pending.remove(correlationId, future);
```

Names like `delivery` and `logUnknownReply` assume the callback context of a full client class. When implementing, ensure success, timeout, cancellation, and publish-error paths all clean up entries to prevent **memory leaks**.

**Important note on channel thread safety:** In the RabbitMQ Java Client, multiple threads should not call `basicPublish` concurrently on a single `Channel`. If multiple threads issue RPCs, serialize publish calls on a dedicated channel or give each worker its own publisher channel; they can still share an appropriate `Connection`. The reply callback should primarily look up the pending map and complete the future; avoid running long blocking business logic inside the callback.

### State table of an RPC call

| State | Event | Client action |
| --- | --- | --- |
| `PENDING` | Correlation ID generated and future registered. | Publish request, catch synchronous send errors. |
| `WAITING` | Request sent, no reply seen yet. | Wait within configured timeout. |
| `SUCCEEDED` | Received response with matching correlation ID. | Complete future and remove pending entry. |
| `REMOTE_ERROR` | Server returned response describing a business error. | Return structured error to caller; do not treat as broker NACK. |
| `TIMED_OUT` | Wait deadline expired. | Remove pending entry; record uncertain outcome; consider retry/idempotency. |
| `CANCELLED` | Caller cancelled request. | Remove pending entry; handle late replies; do not assume server stopped. |

When the client shuts down, remaining pending futures should be completed with an appropriate error. With exclusive queues, closing the connection also deletes the reply queue; requests already on the broker may still be processed afterward.

## 6. Timeouts, retries, and correlation do not solve exactly-once

**A timeout is a wait limit, not a remote cancellation command.** After a timeout, at least three things could have happened:

1. The request never reached the broker or was rejected: the server may never have seen it.
2. The server received it and is still processing: the result will arrive late.
3. The server finished processing, but the response could not be routed, the reply queue was deleted, or the client missed it.

The client **cannot tell** which case occurred solely from a `TimeoutException`. Resending a "debit account" or "reserve stock" request without business safeguards can cause the server to apply the effect twice.

### Distinguishing business request ID from `correlationId`

| ID | Lifecycle | Purpose |
| --- | --- | --- |
| `businessRequestId` / idempotency key | Remains identical across retries of the same logical request. | Server recognizes it was already processed and can return the recorded result. |
| `correlationId` | Can be generated fresh for **each attempt**, as long as the response preserves that attempt's ID. | Client matches the reply message to the specific call's waiting future. |
| AMQP `messageId` | Depends on contract, typically tied to a publish attempt or logical message. | Tracing; does not by itself make the broker deduplicate. |

An idempotent design usually stores `businessRequestId`, processing status, and the response (or a reference to the result) in a durable data store within the business transaction. When receiving the same ID again, the server skips repeating side effects and returns the known result. If no result exists yet, define how to return an `IN_PROGRESS` status or perform a bounded wait.

Publisher confirms tell you the broker handled the publish at the broker level; consumer acknowledgements tell the broker a consumer confirmed the delivery; idempotency prevents repeated side effects. **No single mechanism makes RPC over RabbitMQ end-to-end exactly-once.**

### Server retries and DLQ

If the server encounters a transient error while processing a request, you can use Spring Retry or a custom retry policy, but you must bound attempts and decide when to route the request to a DLQ. A dead-lettered request **does not automatically generate a response** for the client; the client may still time out. If the business requires fast failure reporting, the server can produce a structured error response when appropriate while recording state for investigation.

Avoid unbounded `reject requeue=true` loops. In RPC, caller retries combined with server retries and broker redeliveries can rapidly multiply execution attempts.

## 7. Security and load limits for request-reply

`replyTo` is supplied by the client inside the message; therefore, the server should not treat it as unconditionally trustworthy. An unauthorized producer might try to make the server send data to an unintended queue.

Measures to consider:

- Grant **vhost**, exchange, and queue permissions under least privilege; use separate credentials/secrets for producers and servers.
- Authenticate/authorize requests at the application layer, validate payload schemas, and **never include sensitive data in responses** if caller identity is unverified.
- Limit message size, processing timeouts, in-flight request counts, prefetch, and worker counts; measure queue depth and RPC latency.
- Restrict `replyTo` naming/scope via contract and broker permissions. In a multi-tenant network, do not let a server publish freely to arbitrary queues simply because a client specified a queue name.
- Use TLS and verify certificates across untrusted networks; never log passwords or payloads containing secrets.
- For temporary reply queues, close connections/channels cleanly so the broker reclaims resources; for fixed-name queues, establish TTLs, storage caps, and cleanup procedures.

**Why does RPC amplify load?** Each request generates at least one outbound message and one reply message, plus resources held while waiting for a result. If all web threads block waiting on a slow downstream service, waiting threads/connections can pile up and propagate failures. Set clear timeouts, cap concurrency, apply bulkheads/circuit breakers where appropriate, and favor event-driven models when an immediate result is not truly needed.

## 8. Spring AMQP: `RabbitTemplate.convertSendAndReceive(...)`

Spring Rabbit provides a request-reply API to reduce boilerplate for managing `replyTo`, reply consumers, and correlation. Spring Boot applications typically only need `spring-boot-starter-amqp` and broker settings.

### 8.1. Dependency and configuration

In Maven with the Spring Boot parent/BOM:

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
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/}
```

### 8.2. Client-side gateway

```java
package example.rpc.spring;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class SquareRpcGateway {
    private final RabbitTemplate rabbitTemplate;

    public SquareRpcGateway(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public String square(long input) {
        Object reply = rabbitTemplate.convertSendAndReceive(
                "", "demo.rpc.square.requests", "square:" + input);

        if (reply == null) {
            throw new IllegalStateException("RPC timed out without a reply");
        }
        return (String) reply;
    }
}
```

In a standard setup, `RabbitTemplate` manages correlation and reply reception for `convertSendAndReceive(...)`; if `replyTimeout` expires, the method can return `null` instead of a response. Set **reply timeout** according to SLA requirements, such as `spring.rabbitmq.template.reply-timeout: 5s` when Boot manages the template, or `rabbitTemplate.setReplyTimeout(5000L)` on a custom template.

A `RabbitTemplate` can use **Direct Reply-To** when supported by the broker and client. This does not necessarily declare a temporary queue via `queueDeclare("",...)` like the Java Client code in section 4. If the application needs a fixed reply queue or custom behavior, you must configure `replyAddress` and a corresponding reply listener container per Spring Rabbit mechanics; do not just set a queue name in a property and expect the framework to handle everything automatically.

### 8.3. Spring-side server with `@RabbitListener`

```java
package example.rpc.spring;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SquareRpcHandler {

    @RabbitListener(queues = "demo.rpc.square.requests")
    public String handle(String request) {
        if (!request.startsWith("square:")) {
            return "ERROR:unknown-operation";
        }
        try {
            long input = Long.parseLong(request.substring("square:".length()));
            return Long.toString(Math.multiplyExact(input, input));
        } catch (NumberFormatException | ArithmeticException invalid) {
            return "ERROR:invalid-number-or-overflow";
        }
    }
}
```

With the default listener adapter and message conversion, Spring passes the converted request into the method and **uses the return value to build a reply** sent to the caller's `replyTo`. The framework manages replies and correlation; you do not call `basicPublish` with `replyTo` yourself in simple handlers. If you manually construct reply messages, use custom message converters, or configure containers manually, verify header/correlation contracts for your specific version and wiring.

In the demo application, the request queue must already exist on the broker before the listener starts, or be declared via topology beans/controlled `RabbitAdmin`. `@RabbitListener(queues = "...")` by itself **does not fully define exchanges, bindings, and queues**. In production, ensure topology is provisioned by the proper owner and prevent unprivileged runtime services from accidentally creating resources.

### Comparing Java Client and Spring AMQP

| Requirement | Pure Java Client | Spring AMQP |
| --- | --- | --- |
| Publish request | `channel.basicPublish(...)` with `replyTo`, `correlationId`. | `RabbitTemplate.convertSendAndReceive(...)`. |
| Create reply queue/consumer | Manual `queueDeclare`, `basicConsume`. | `RabbitTemplate` usually manages the reply path; can use Direct Reply-To. |
| Correlate replies | Manually check response properties and manage pending map. | Template handles correlation internally for standard cases. |
| Server sends response | Manually publish to request `replyTo` and copy `correlationId`. | `@RabbitListener` return value is converted into a reply by the adapter. |
| Timeouts, duplicates, idempotency | Application responsibility. | Still application responsibility; template does not create exactly-once. |
| Low-level control | Flexible, but more lifecycle/connection boilerplate. | Less boilerplate; requires understanding converter/container/template configuration. |

## 9. When to use RPC vs. events?

RPC over RabbitMQ is helpful when the system already uses the broker, requests have acceptable latency, and the caller genuinely needs a result. However, it **still creates temporal coupling**: the caller must wait long enough for the server or handle timeouts.

| Scenario | Usually appropriate pattern | Reason |
| --- | --- | --- |
| User needs calculated tax displayed immediately | HTTP/gRPC or messaging RPC with clear timeout | Direct answer required. |
| Send email after order creation | One-way event | Caller does not need to block the request waiting for email delivery. |
| Report export taking several minutes | Command + `jobId` + completion event/status | Reduces waiting threads and timeout risk. |
| Small lookup between two services already integrated via RabbitMQ | Request-reply via Spring Rabbit/Java Client | Reuses messaging infrastructure, but must manage correlation and deadlines. |
| Payments or fund transfers | API/command with idempotency and durable state | Timeout does not prove non-execution; cannot rely solely on correlation ID. |

Avoid building deep synchronous RPC chains across multiple services over RabbitMQ without overall timeouts, load limits, and fallbacks. Guaranteeing **message** reliability does not equate to guaranteeing availability of the entire business chain.

## 10. Testing and diagnosing request-reply

| Test case | How to execute | Expectation |
| --- | --- | --- |
| **T1 — Happy path** | Start server, then client sends `square:7`. | Receives `49` with matching correlation ID. |
| **T2 — Server not running** | Run client first with no server consumer. | Request may wait in request queue; client times out; server started later can still process it. |
| **T3 — Invalid input** | Send `square:abc` or `unknown:7`. | Server returns structured error keeping correlation ID, no infinite requeue. |
| **T4 — Late response** | Temporarily increase server processing time beyond timeout. | Client times out; late response may be ignored or its reply queue already deleted. |
| **T5 — Wrong correlation ID** | In a test vhost, send a reply with another ID to the reply queue. | Client does not complete the wrong future; logs unknown reply. |
| **T6 — Concurrent requests** | Use pending map and distinct correlation IDs. | Each response completes only its own future; no pending leaks on timeout. |
| **T7 — Client restart** | Stop client while server is still processing. | Exclusive reply queue is deleted; server may have nowhere left to deliver response. |
| **T8 — Business retry** | Resend request with old business ID and new attempt/correlation ID. | Idempotent server does not repeat side effects; each attempt is traceable. |

### Common symptoms and causes

| Symptom | What to check |
| --- | --- |
| Client always times out | Did request enter the right queue/vhost? Is server consuming? Is `replyTo` valid? Permissions to publish response? Reply consumer registered? |
| Server logs processing, client gets nothing | Reply queue deleted/no consumer, wrong routing key, late response, wrong correlation ID. |
| Client receives wrong or missing responses when scaling | Multiple instances sharing one reply queue as competing consumers; inconsistent correlation mapping. |
| Request processed multiple times | Requeue/redelivery, client retry after timeout, missing idempotency key. |
| Reply queue/connection count grows rapidly | Creating a queue/connection per request without cleanup; reuse per instance or consider Direct Reply-To. |
| High CPU/latency | Too many waiting callers, slow server, unsuitable prefetch/concurrency, heavy business work in reply callback. |

When debugging, log **`correlationId`, `businessRequestId`, exchange/routing key, reply queue, start/end timestamps, timeout, and exception class**. Avoid logging credentials or sensitive payloads; on the broker inspect `messages_ready`, `messages_unacknowledged`, consumer count, and connection/channel counts in the right vhost.

## 11. Production implementation principles

1. **Enforce deadlines:** callers must not wait indefinitely; propagate or manage total timeouts per SLA.
2. **Correlate accurately:** use an independent correlation ID per call/attempt, preserve it in responses, and clean up pending state across all lifecycle paths.
3. **Ensure idempotency:** servers must recognize duplicate business requests on caller retries or broker redeliveries.
4. **Never assume durable replies:** exclusive queues and Direct Reply-To can lose data on client disconnect; if long-term results are needed, store business state separately.
5. **Handle errors explicitly:** define error responses and DLQ/retry paths; a dead-lettered message does not automatically return an error to the caller.
6. **Control load:** use prefetch, bounded worker pools, in-flight request limits, and latency monitoring.
7. **Protect `replyTo`:** authenticate callers, restrict broker permissions, and do not leak sensitive data to arbitrary reply addresses.
8. **Separate messaging guarantees from business guarantees:** publisher confirms, manual ACK, durable request queues, DLX/quorum queues, and outboxes improve reliability, but do not automatically produce exactly-once RPC.

## 12. Self-assessment questions

1. Where is `replyTo` located in an AMQP message, and how does the server use it to publish the response?
2. Does RabbitMQ use `correlationId` to route to a queue, or does the application use it to match responses?
3. Why shouldn't two client instances share a single reply queue with competing consumers without a dedicated distribution design?
4. What properties does `queueDeclare("", false, true, true, null)` configure, and what happens when the owning connection closes?
5. Does a client timeout prove the server has not processed the request? Which ID must be preserved on retry to ensure idempotency?
6. Why must the reply consumer and pending request be registered **before** publishing in an RPC design?
7. If the server ACKs a request right after `basicPublish` of the response and the connection drops, what can happen? How far do publisher confirms help?
8. Does `RabbitTemplate.convertSendAndReceive(...)` necessarily create a real reply queue like the Java Client demo?
9. When should you return a `jobId` and emit a completion event instead of waiting on a long RPC?

**Completion criteria:** write an RPC client that creates a reply queue and passes `replyTo` and `correlationId`; write an RPC server that returns responses to the right queue with the right correlation ID; explain how to manage multiple waiting futures, handle timeouts/late replies, and choose appropriately between Java Client, Spring AMQP RPC, and event-driven messaging. This provides the foundation for combining request-reply with publisher confirms, consumer acknowledgements, retries, dead-lettering, and reliable RabbitMQ operations.
