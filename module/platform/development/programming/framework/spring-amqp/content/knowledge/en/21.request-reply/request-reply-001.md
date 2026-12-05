# Request–Reply Pattern over RabbitMQ and Cost Comparison with HTTP Calls

## 1. Problem Statement and Learning Objectives

RabbitMQ is commonly used to **dispatch asynchronous work**: the sender publishes a message and moves on, while the receiver processes it when resources are available. Sometimes, however, a service needs to send a request through RabbitMQ and **wait for a specific result** to decide the next step. This is the *request–reply* pattern (also known as RPC over a message broker).

In Spring AMQP, `RabbitTemplate` provides the `convertSendAndReceive(...)` API to send a request and wait for a response; on the handling side, you can use `@RabbitListener` and return a value. This mechanism still relies on familiar RabbitMQ concepts: **exchange**, **queue**, **binding**, message routing, delivery acknowledgements, timeouts, and error handling.

After this lesson, you should be able to:

- Explain the request–reply flow, the roles of `replyTo` and `correlationId`, and why having a queue does not make the call asynchronous from the requester's perspective.
- Write a minimal RPC example using `RabbitTemplate` and `@RabbitListener`, configure timeouts, and handle missing or error responses.
- Distinguish request–reply from one-way event-driven communication, and compare its cost, latency, and failure behavior against synchronous HTTP.
- Identify the safeguards required when adopting this pattern in production: idempotency, bounded retries, dead-lettering, observability, and load limiting.

## 2. How Does Request–Reply Work?

Suppose the **Order** service needs to calculate a shipping fee owned by the **Quote** service, and communication between the two services goes through RabbitMQ. An RPC request must have a path for **both the request and the response**:

1. The Order service sends a request message to an exchange, using a routing key so RabbitMQ routes it into the Quote service's queue.
2. The request carries `replyTo` (the address to send the response to) and `correlationId` (an identifier to match the response to the waiting request).
3. A consumer receives the request from the queue, executes the business logic, and sends a reply message to `replyTo`, preserving correlation with the original request.
4. `RabbitTemplate` receives the reply with the matching `correlationId` and completes the waiting call. If the timeout expires, the call returns `null` per the `convertSendAndReceive(...)` contract.

```mermaid
sequenceDiagram
    autonumber
    participant A as Order Service
    participant T as RabbitTemplate
    participant M as RabbitMQ
    participant B as @RabbitListener - Quote
    A->>T: convertSendAndReceive(request)
    T->>M: Publish request (routing key, replyTo, correlationId)
    M->>B: Deliver from request queue
    B->>B: Calculate shipping fee
    B-->>M: Publish reply to replyTo
    M-->>T: Deliver reply matching correlationId
    T-->>A: Result or timeout
```

### Roles of Fields and Components

| Component | Role | Common Misconception |
|---|---|---|
| Request exchange + routing key | Routes the request message to the appropriate queue | The exchange does not execute business logic; bindings determine which queue receives the message. |
| Request queue | Holds requests waiting for a consumer to process (per durability and TTL settings) | The queue can persist even after the client times out, so the server may still process an old request. |
| `replyTo` | Specifies the address where the reply should be sent | This is the address for returning the result, not the queue receiving requests. |
| `correlationId` | Matches a response to a request, especially when multiple calls are waiting concurrently | It does not by itself guarantee exactly-once business processing. |
| Reply timeout | Bounds how long the caller waits for a result | A timeout does not cancel a request already in the queue, nor does it prove the server has not processed it. |
| Consumer acknowledgement (ack) | Tells the broker that message delivery/consumption has been acknowledged | Acknowledging the request does not mean the client received the reply or that the business operation reached its final state. |

When the client uses Spring AMQP, `RabbitTemplate` typically manages `replyTo`, `correlationId`, and the reply listener automatically; you do not need to write a dedicated consumer just to correlate responses in a basic setup. On RabbitMQ servers supporting **direct reply-to**, Spring AMQP can use the special `amq.rabbitmq.reply-to` address to receive replies without declaring a regular reply queue per call. This mechanism reduces queue management overhead, but replies are not durably persisted like queued jobs; if the client disconnects or stops waiting, the reply may be lost. When a fixed reply queue is needed, you must configure the consumer, correlation, and reply lifecycle more carefully.

> **Key takeaway:** Request–reply over RabbitMQ is a *synchronous call on the caller side* when using `convertSendAndReceive(...)`. Passing a message through a broker does not make the waiting execution flow asynchronous. If you want to decouple lifecycles, consider sending a command and receiving an event/callback later, or returning a `jobId` to poll for status.

## 3. Implementation Example with Spring AMQP

This example uses a `String` payload to stay focused on request–reply mechanics. In a real system, define a versioned JSON contract, validate input data, and configure matching message converters on both the sender and receiver. Assume **each unit** costs 12,000 VND; the client sends a quantity and the server returns the total amount.

### 3.1. Adding the Dependency and Connecting to RabbitMQ

With Spring Boot, add the starter (its version is managed by the project BOM):

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

```yaml
# application.yml - development environment example
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
```

Do not use default credentials in production; configure accounts, virtual host permissions, and TLS according to your operating infrastructure.

### 3.2. Declaring the Exchange, Queue, Binding, and RabbitTemplate

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QuoteRpcTopology {
    public static final String EXCHANGE = "quote.rpc.exchange";
    public static final String REQUEST_QUEUE = "quote.rpc.requests";
    public static final String ROUTING_KEY = "quote.calculate";

    @Bean
    DirectExchange quoteExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue quoteQueue() {
        return QueueBuilder.durable(REQUEST_QUEUE).build();
    }

    @Bean
    Binding quoteBinding(Queue quoteQueue, DirectExchange quoteExchange) {
        return BindingBuilder.bind(quoteQueue)
                .to(quoteExchange)
                .with(ROUTING_KEY);
    }

    @Bean
    RabbitTemplate rabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setReplyTimeout(3_000L); // wait at most 3 seconds for a reply
        return template;
    }
}
```

A `direct` exchange routes requests by exact routing key match. A `durable` queue allows the queue declaration to survive broker restarts; **per-message durability** also depends on delivery mode, publisher confirms, and broker limits. Having a durable queue does not make replies over direct reply-to durable.

In practice, the client and worker are usually **two separate Spring Boot applications**. They must agree on the exchange name, routing key, and queue name; topology declarations can live in the service that owns the queue or in a shared provisioning step. In a minimal example, the classes below can run in the same application to observe the flow. With Spring AMQP outside Spring Boot, you must enable listener support via `@EnableRabbit` if it is not already configured.

### 3.3. Worker Handling the Request and Returning the Response

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class QuoteRpcHandler {

    @RabbitListener(queues = QuoteRpcTopology.REQUEST_QUEUE)
    public String calculate(String payload) {
        try {
            int quantity = Integer.parseInt(payload);
            if (quantity <= 0) {
                return "ERR:INVALID_QUANTITY";
            }
            return Long.toString(quantity * 12_000L);
        } catch (NumberFormatException ex) {
            return "ERR:INVALID_QUANTITY";
        }
    }
}
```

When the request carries `replyTo`, Spring AMQP's listener infrastructure can automatically send the return value of the `@RabbitListener` method back to that address. Returning an error string following an `ERR:...` contract is an intentional choice for this example: if the method throws an exception, you need an explicit error-handling policy; do not assume a consumer-side exception automatically turns into an HTTP-like error response for the caller.

### 3.4. Caller Sending and Waiting for the Reply

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class QuoteRpcClient {
    private final RabbitTemplate rabbitTemplate;

    public QuoteRpcClient(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public long calculateTotal(int quantity) {
        Object reply = rabbitTemplate.convertSendAndReceive(
                QuoteRpcTopology.EXCHANGE,
                QuoteRpcTopology.ROUTING_KEY,
                Integer.toString(quantity));

        if (reply == null) {
            throw new IllegalStateException("RabbitMQ RPC timed out");
        }
        if (!(reply instanceof String result)) {
            throw new IllegalStateException("Invalid RPC reply format");
        }
        if (result.startsWith("ERR:")) {
            throw new IllegalArgumentException(result);
        }
        return Long.parseLong(result);
    }
}
```

Calling `calculateTotal(3)` is expected to return `36000` when the worker is operating normally. If no response arrives within 3 seconds, `convertSendAndReceive(...)` returns `null`. For real-world requirements, handle connection/publish failures, reply format errors, and business error responses separately; they have different root causes and retry policies. Flows using `CompletableFuture` or async APIs can free the caller thread, but they still have to deal with correlation, timeouts, and the business workflow waiting for the result.

## 4. Cost Comparison with Synchronous HTTP

Both HTTP and RabbitMQ can be used for request–response communication between services. The main differences lie in the **transport path, intermediate resources, and behavior when the receiver is slow or unavailable**.

| Criterion | Synchronous HTTP | Request–Reply over RabbitMQ |
|---|---|---|
| Path | Client → HTTP server → client | Caller → broker → request queue → consumer → broker → caller |
| Intermediaries | May involve gateway/proxy/load balancer | Requires broker, exchange, binding, request queue, and reply path |
| Caller-side call | Waits for response unless an async API is chosen | `convertSendAndReceive(...)` also waits for response |
| Latency | Usually fewer routing hops on a stable network | Adds publish, broker, queue wait, processing, and reply delivery time |
| When worker is slow | Client waits until timeout; server may become overloaded | Requests can queue up; caller still times out if waiting too long |
| When worker is temporarily down | Typically gets a connection error or timeout | Requests can be buffered until the worker returns if configured, though replies may arrive after timeout |
| Load control | Connection pool, rate limit, circuit breaker, gateway | Prefetch, consumer concurrency, queue depth, TTL, DLQ, message and concurrent RPC limits |
| Contract and observability | Status codes, headers, familiar HTTP tracing | Requires result/error conventions, correlation, trace propagation in message headers, and queue metrics |
| Operations | Standard HTTP infrastructure | Must also operate broker, queues, consumers, retries, DLQs, and acknowledgement policies |

### 4.1. Latency and Number of In-Flight Requests

The duration of an RPC call can be modeled as:

\[
T_{RPC} \approx T_{publish\ request} + T_{queue} + T_{process} + T_{publish\ reply} + T_{deliver\ reply}
\]

For HTTP, latency generally starts from `T_network + T_server` (plus possible queueing, proxy, TLS, and retry time). Actual timing components depend on architecture; **there is no guarantee that RPC over RabbitMQ is always slower in every scenario**, but it adds a broker hop and a reply path, making it unlikely to beat a direct call in latency for a small, fast query under normal conditions.

By Little's Law, the average number of waiting requests is approximately:

\[
L = \lambda \times W
\]

Where `λ` is the request rate per second and `W` is the time each request spends waiting (in seconds). As a **hypothetical** example, with 200 RPCs/sec and an end-to-end latency of 0.4 seconds, there are on average about **80 in-flight calls**. If a worker takes an average of 100 ms per request and 10 consumers process sequentially, ideal capacity is only about **100 requests/sec** before overhead. With sustained input at 200 requests/sec, the queue grows continuously, and latency and timeout rates climb accordingly. This is an illustrative calculation and does not replace real load testing.

The RPC timeout must be smaller than the timeout budget of the upstream call. For instance, if an HTTP API has a 2-second deadline, configuring `replyTimeout = 3_000 ms` for an internal RPC will cause the upstream request to expire before the RPC finishes. In addition to timeouts, you must bound the number of concurrent calls so resources are not exhausted when the broker or consumers run into trouble.

### 4.2. Adding a Queue Does Not Remove Synchronous Coupling

If the Order service can only return a response after receiving a quote, endpoint availability still depends on both the Quote service and RabbitMQ. A queue can **buffer requests** across brief outages, but the caller cannot wait forever. Once the timeout expires, a request already enqueued may still be processed by a worker and produce side effects.

Therefore, switching from `HTTP GET /quote` to `RabbitTemplate.convertSendAndReceive(...)` solely to "make it asynchronous" usually does not solve the problem. If long-running work or waiting is acceptable, a `submit → jobId → status/event` design lets the initial HTTP request finish quickly while the result is tracked afterward.

## 5. Failure Behavior and Reliability

RabbitMQ acknowledgement signals must be understood accurately:

- **Publisher confirm** indicates that the broker acknowledged the publish under the confirm mechanism; it does not confirm that business logic succeeded or that the caller received the reply.
- **Unroutable message returns** (when `mandatory` and an appropriate return callback are configured) help detect publishes that never reached a queue; you should not wait for the reply timeout to expire before investigating routing errors.
- **Consumer ack** confirms that the message was processed at the consumption level per the ack mode; sending and receiving the reply are separate steps.
- **A valid reply** is what signals the RPC contract result to the caller; the application must still validate payload data and business state.

| Failure | Caller Symptom | Required Handling |
|---|---|---|
| Wrong routing key or missing binding | No reply received; may time out | Monitor unroutable/return callbacks, verify topology, and report clear errors. |
| Worker down or processing too slowly | Request may sit in the queue; caller times out | Set deadlines, use TTL if appropriate, cap backlog, and monitor queue depth. |
| Client times out, worker still succeeds | Caller sees no result even though business logic ran | Use a `requestId`/idempotency key, query state, or reconcile before retrying. |
| Late reply or client disconnected | No caller waiting for the reply; direct reply-to may drop the response | Account for late replies in design; consider a durable result channel if needed. |
| Listener throws an exception | Depending on config, request may retry/requeue/DLQ; caller usually gets no business reply | Distinguish retryable vs. permanent errors, return intentional error codes, or report outcomes via another channel. |
| Redelivery or caller retry | A business operation may execute multiple times | Implement idempotent handling keyed by a business key; do not assume exactly-once. |
| Broker disruption | Connection errors, publish failures, or timeouts | Limit retries with backoff and jitter, enforce an overall deadline, and provide a degradation path. |

### Idempotency and Correlation Are Not the Same

`correlationId` helps Spring AMQP **match the right response** to a waiting call. A `requestId` or **idempotency key** helps business logic recognize an operation that has already been processed. For example, a "debit order X" request times out after executing; if the caller retries and the worker lacks a deduplication key, the account risks being debited twice. The standard approach is to carry a stable operation ID across all retries, persist state/results under that ID using an appropriate atomic write mechanism, and return the previous result when a duplicate request arrives.

Never retry indefinitely. For transient errors, configure a finite number of retries with backoff; for permanent data errors, return a business error or route the message to a DLQ per policy. A DLQ helps investigate failed requests, but it **does not automatically notify a caller that already timed out**. Do not use an RPC timeout as a job cancellation mechanism on the broker; if cancellation is required, design an explicit protocol and handle race conditions between completion and cancellation.

## 6. Observability and Operations

In production, you should monitor at minimum:

1. **On the caller:** total RPCs sent, successes, business errors, timeouts, publish/connection errors; p50/p95/p99 latency histograms; in-flight RPC count and remaining deadline budget.
2. **On the broker:** `ready`/`unacked` message counts in the request queue, ingress/egress rates, consumer count, unroutable publishes, redeliveries, messages routed to the DLQ, connection/channel health, and memory/disk usage.
3. **On the consumer:** processing latency, errors by type, retry count, concurrent worker count, and requests rejected due to overload.
4. **Per call:** a stable business `requestId`, `correlationId` for RPC, and trace context in message headers; avoid logging sensitive data.

Define SLAs and end-to-end latency in terms of both **queue wait time** and **processing time**. A deep queue with healthy consumers often signals that incoming traffic exceeds capacity. Simply increasing the timeout makes callers wait longer and increases backlog; measure and address the root cause of overload instead.

## 7. When Should You Choose Each Approach?

**Prefer HTTP/gRPC for short request–response calls** when the caller needs an immediate response, the request/response contract is clear, and the provider is directly reachable. You can leverage built-in timeouts, cancellation (if supported by both ends), status/error codes, load balancing, circuit breakers, and distributed tracing. This is usually the simpler choice for checking inventory or fetching real-time pricing.

**Consider request–reply over RabbitMQ** when the system already operates RabbitMQ, consumers only accept requests from the broker, you need routing via exchanges/routing keys, or you need a queue to absorb short bursts. Be prepared for the extra cost of the broker, correlation, timeouts, and late-reply edge cases. This remains a model bound to a finite response deadline, not a default solution for long-running work.

**Prefer asynchronous commands/events** when the work takes a long time, can be processed later, or the caller does not need the result immediately. For example: emit `OrderPlaced`, return `202 Accepted` with a `jobId`, let the consumer process and emit `ShippingFeeCalculated`, and have the client receive updates via polling/webhook/WebSocket as needed. This decouples processing time from the HTTP request wait time, at the cost of managing state and eventual consistency.

A useful design litmus test: "If the worker succeeds **after the caller times out**, what must happen to the business state?" If the answer is unclear, resolve the state contract and idempotency before choosing between HTTP, RabbitMQ RPC, or commands/events.

## 8. Self-Check Exercises

1. Run the demo with payloads `3` and `-1`. State the expected output; point out where business errors are handled and where timeouts are handled.
2. Stop the consumer temporarily, send a request with a 3-second timeout, and then restart the consumer. Explain why the caller may have already timed out while the worker still receives the request.
3. Change the routing key to a value that does not match any binding. Predict the outcome; add publisher return/confirm observation to distinguish a routing failure from a slow worker.
4. Propose a JSON schema containing `requestId`, `orderId`, `quantity`, and `deadlineAt`, and a response containing `requestId`, `status`, `amount`, and `errorCode`. Describe how the worker ensures a retried `requestId` does not execute side effects twice.
5. Suppose the system receives 50 requests/sec, p95 processing time is 600 ms, and the upstream HTTP API has an 800 ms deadline. Analyze whether to use direct request–reply or asynchronous job submission; list at least two metrics you need to measure before deciding.

**Remember:** `RabbitTemplate.convertSendAndReceive(...)` makes request–reply concise to implement, but the application still has to handle late replies, timeouts, duplicate messages, and load pressure. Storing requests in a queue is a broker property, whereas **end-to-end business result** reliability is the responsibility of application design.
