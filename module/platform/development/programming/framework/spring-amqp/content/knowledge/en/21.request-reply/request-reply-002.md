# `sendAndReceive()` and `convertSendAndReceive()` in Spring AMQP

In systems using RabbitMQ, most messages are sent in a *fire-and-forget* style: the sender emits an event or dispatches work and continues execution without waiting for a return value. Sometimes, however, one component needs to ask another component and receive a result immediately within the processing flow. **Request–reply (RPC over a message broker)** addresses that need.

Spring AMQP provides two key API groups on `RabbitTemplate`:

- `sendAndReceive()`: sends a pre-built `Message` and receives a `Message`, giving direct control over the body, headers, and AMQP metadata.
- `convertSendAndReceive()`: accepts a Java object, uses a `MessageConverter` to build the message before sending, and converts the reply message back into an object upon receipt.

Both APIs use RabbitMQ for message transport, but **the client-side call is synchronous**: the calling thread blocks until a reply arrives or the timeout expires. Understanding how requests are created, replies are routed, payloads are converted, and timeouts are handled helps you build reliable flows without mistaking RPC for ordinary event publishing.

## 1. How Does the Request–Reply Mechanism Work?

Suppose the Order service needs to look up information handled by the Inventory service:

1. The client sends a request to an exchange with a routing key so the broker routes it to the request queue.
2. RabbitMQ delivers the message to a consumer listening on that queue.
3. The consumer processes it and publishes a reply message to the reply address specified by the request.
4. `RabbitTemplate` receives the reply, matches it to the waiting call, and returns the result to the client.

`replyTo` indicates where to send the response; `correlationId` matches the reply to the corresponding request. For standard RPC, **`RabbitTemplate` manages this reply address and correlation metadata**. The application does not need to create a separate reply queue for each individual call.

```mermaid
sequenceDiagram
    participant C as Client / RabbitTemplate
    participant X as RabbitMQ Exchange
    participant Q as Request Queue
    participant W as @RabbitListener
    C->>X: Request (routing key, replyTo, correlation)
    X->>Q: Route request
    Q->>W: Deliver request
    W->>W: Process business logic
    W-->>C: Reply via RabbitMQ (matching correlation)
    Note over C: Calling thread waits until reply or timeout
```

RabbitMQ supports *direct reply-to*, which `RabbitTemplate` typically uses when the broker and configuration allow it. This mechanism optimizes receiving replies without creating a physical reply queue per request. If an application uses a fixed reply queue, you need to configure a listener for that queue and handle correlation accordingly.

**Distinguish two properties:** transmitting the request and reply over RabbitMQ is message exchange; `sendAndReceive()` and `convertSendAndReceive()` themselves still block the caller's thread until completion. Therefore, RPC over a broker does not automatically make the calling code asynchronous.

## 2. Comparing the Two APIs

| Criterion | `sendAndReceive()` | `convertSendAndReceive()` |
|---|---|---|
| Input data | `org.springframework.amqp.core.Message` | A Java object (`Object`) |
| Return data | `Message` or `null` | `Object` or `null` |
| Payload conversion | Caller builds and reads the byte array manually | `MessageConverter` converts on send and receive |
| Metadata control | Directly via `MessageProperties` | Possible via overloads taking `MessagePostProcessor` or converter config |
| Typically used when | You need to manipulate bytes, content type, headers, or custom protocols | Sending Strings/DTOs where business logic prefers Java objects |
| Reply timeout | Configured on `RabbitTemplate` | Same configuration on `RabbitTemplate` |

Representative overloads:

```java
Message sendAndReceive(String exchange, String routingKey, Message request);

Object convertSendAndReceive(String exchange, String routingKey, Object request);
```

There are also overloads that omit the exchange/routing key and use the template's default configuration. In systems with multiple exchanges, pass the exchange and routing key explicitly to keep routing easy to control.

The name `convertSendAndReceive()` does not imply asynchronous conversion; *convert* refers to serializing and deserializing the payload through a message converter.

## 3. Complete Example with Spring Boot and RabbitMQ

This example uses an RPC endpoint named `echo`: the client sends a string; the worker returns the string prefixed with `"Received: "`. Both calling styles below share the same exchange, queue, and consumer.

### 3.1. Declaring Dependencies and Connection Settings

For a Spring Boot application using Gradle:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
}
```

Example `application.yml` when RabbitMQ runs on your development machine:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
```

The `guest/guest` account in this example is only suitable for a local RabbitMQ instance with default settings. In real deployment environments, use dedicated credentials, security settings, and environment-specific connection details.

### 3.2. Creating the Exchange, Queue, and Binding

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class RpcTopologyConfig {

    public static final String EXCHANGE = "demo.rpc.exchange";
    public static final String REQUEST_QUEUE = "demo.rpc.requests";
    public static final String ROUTING_KEY = "demo.rpc.echo";

    @Bean
    public DirectExchange rpcExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    public Queue requestQueue() {
        return QueueBuilder.durable(REQUEST_QUEUE).build();
    }

    @Bean
    public Binding requestBinding(
            @Qualifier("requestQueue") Queue queue,
            @Qualifier("rpcExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(ROUTING_KEY);
    }
}
```

Here, a `direct` exchange performs exact routing-key matching. Messages sent to `demo.rpc.exchange` with routing key `demo.rpc.echo` arrive at `demo.rpc.requests`. The queue is declared durable so queue metadata survives broker restarts; durability of individual messages also depends on delivery mode and related configuration.

### 3.3. Consumer Receiving Requests and Returning Replies

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class EchoRpcListener {

    @RabbitListener(queues = RpcTopologyConfig.REQUEST_QUEUE)
    public String echo(String request) {
        return "Received: " + request;
    }
}
```

With `@RabbitListener`, Spring AMQP turns the method's return value into a reply when the request has an appropriate reply address. You do not need to call `RabbitTemplate.convertAndSend()` inside the listener just to send the result back to the caller. If the listener throws an exception, you cannot assume by default that the client will receive a business reply; error handling and reply policies must be configured explicitly.

### 3.4. Approach 1 — `sendAndReceive()` with `Message`

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class EchoRpcClient {

    private final RabbitTemplate rabbitTemplate;

    public EchoRpcClient(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public String echoRaw(String text) {
        byte[] requestBody = text.getBytes(StandardCharsets.UTF_8);

        MessageProperties properties = new MessageProperties();
        properties.setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN);
        properties.setContentEncoding(StandardCharsets.UTF_8.name());
        properties.setHeader("source", "order-service");

        Message request = new Message(requestBody, properties);

        Message reply = rabbitTemplate.sendAndReceive(
                RpcTopologyConfig.EXCHANGE,
                RpcTopologyConfig.ROUTING_KEY,
                request
        );

        if (reply == null) {
            throw new IllegalStateException("Did not receive an RPC reply within the timeout");
        }

        return new String(reply.getBody(), StandardCharsets.UTF_8);
    }
}
```

**Key points to understand:**

- `Message` consists of `byte[] body` and `MessageProperties`. The caller encodes the String to UTF-8 and decodes the reply body manually.
- `contentType` indicates the payload type; `contentEncoding` describes the character encoding. The `source` header illustrates attaching business metadata.
- `RabbitTemplate` populates and manages the metadata needed for the RPC call. Avoid manually setting or overwriting `replyTo` or `correlationId` unless you have an explicit design and reply-queue configuration.
- When `null` is returned, the caller knows no valid reply arrived within the timeout, **not that the worker definitely did not process the request**.

In applications that exchange binary payloads, non-standard message formats, or need to inspect reply headers, working directly with `Message` offers tighter control.

### 3.5. Approach 2 — `convertSendAndReceive()` with Java Objects

You can add the following method to the same `EchoRpcClient`:

```java
public String echoConverted(String text) {
    Object reply = rabbitTemplate.convertSendAndReceive(
            RpcTopologyConfig.EXCHANGE,
            RpcTopologyConfig.ROUTING_KEY,
            text
    );

    if (reply == null) {
        throw new IllegalStateException("RPC reply timed out");
    }
    if (!(reply instanceof String)) {
        throw new IllegalStateException(
                "Unexpected reply type: " + reply.getClass().getName()
        );
    }
    return (String) reply;
}
```

With the default `SimpleMessageConverter`, a `String` is typically turned into a text message, and a text reply is converted back into a `String`. As a result, the code does not need to manually build `MessageProperties` or read `byte[]`.

Example results when invoked:

```text
echoRaw("hello")       -> "Received: hello"
echoConverted("hello") -> "Received: hello"
```

Both methods return the same output, but their working contracts differ: `echoRaw()` works directly with AMQP message structure, whereas `echoConverted()` works with Java objects via a converter.

## 4. MessageConverter Determines the Received Data Type

`convertSendAndReceive()` performs two conversions:

```text
Java request
    -- MessageConverter.toMessage() --> AMQP request
    -- RabbitMQ / @RabbitListener --> AMQP reply
    -- MessageConverter.fromMessage() --> Java reply
```

Key considerations:

| Payload | Approach |
|---|---|
| `String` | `SimpleMessageConverter` is usually sufficient for text content |
| `byte[]` | Can be sent directly, but both sides must agree on encoding and content |
| Java DTO/record | Prefer a JSON converter compatible with your Spring AMQP version and configured on both sides |
| Binary data or specialized schemas | Consider raw `Message`, a custom converter, or a schema-backed format |

Example data contract for a business RPC:

```java
public record StockRequest(String productId, int quantity) {}

public record StockReply(String productId, boolean available) {}
```

If the client sends `StockRequest` via `convertSendAndReceive()` and the listener returns `StockReply`, both sender and receiver must agree on the format (e.g., JSON), type mapping, and `MessageConverter` configuration. In Spring Boot, you can declare an appropriate converter bean for your Spring AMQP version and ensure both the template and listener container use that converter.

**Do not assume** that simply passing a DTO causes `SimpleMessageConverter` to serialize it as JSON or reliably reconstruct the expected class. With the default converter, support depends on object type and content type; Java serialization is not a good default for cross-service communication due to compatibility and security risks. With JSON, control type mapping or trusted packages, and account for generic fallback types (such as `Map`) when type metadata is absent.

When you need a generic return type like `List<StockReply>`, look into `convertSendAndReceiveAsType()` paired with a `SmartMessageConverter` that supports type information. For simple business code, keeping payloads and contracts straightforward is usually easier to operate.

## 5. Timeouts, Errors, and RPC Correctness

### 5.1. Reply Timeout

`RabbitTemplate` has a `replyTimeout` property measured in **milliseconds**; the default is typically **5,000 ms**. It can be adjusted when configuring the template:

```java
RabbitTemplate template = new RabbitTemplate(connectionFactory);
template.setReplyTimeout(10_000); // 10 seconds
```

This illustrates creating a template manually; in a Spring Boot application, configure the actual `RabbitTemplate` bean used by the client. Do not accidentally instantiate a separate template and change the timeout on a bean that is never called.

When the timeout expires, the synchronous API returns `null` if no reply has arrived. Common causes include:

- Incorrect routing key or binding so the request never reaches the right queue.
- No active consumer, a failing consumer, or processing taking longer than the timeout.
- The consumer finished processing without sending a reply, or the reply was lost/arrived too late.
- System overload, network latency, or broker delays increasing round-trip time.

A timeout differs from a connection error: AMQP operations may throw an exception when communication or valid publishing fails. Callers must handle both a `null` return **and** exceptions, and should also enforce deadlines at the business layer.

### 5.2. A Timeout Does Not Mean the Request Failed

Suppose the client waits 3 seconds, while the worker finishes a write operation after 4 seconds. The client sees a timeout, even though the operation may have succeeded. If the client blindly resends the same request, it risks executing the business operation twice.

For state-mutating operations (creating orders, debiting funds, allocating inventory), you should:

1. Include a stable `businessRequestId` in the payload/header to identify the business operation.
2. Design the consumer to be **idempotent**, so reprocessing the same request does not duplicate side effects.
3. Explicitly define retry policies, backoff, and maximum attempt limits.
4. Provide a way to query the outcome after a timeout when high accuracy is required.

The protocol-level `correlationId` matches replies to requests; it does not replace a business idempotency key.

### 5.3. Distinguishing Publish Confirms, Consumer Acks, and Replies

| Mechanism | What Does It Confirm? | What Does It Not Guarantee? |
|---|---|---|
| Publisher confirm | Broker processed the publish under the confirm mechanism | That the consumer completed business processing |
| Consumer ack | Consumer acknowledged receipt/processing per its ack policy | That the caller definitely received the RPC reply |
| RPC reply | Caller received a matching reply message | That all related side effects are valid unless the application defines a clear contract |

Thus, publisher confirms, consumer acks, and RPC replies serve different purposes. A `convertSendAndReceive()` call returning a result does not substitute for defining business-level success and failure semantics.

### 5.4. Retries, Dead-Lettering, and Error Reporting

If a consumer encounters an error, you can configure retries with backoff and route messages exceeding the retry limit to a dead-letter exchange/queue for investigation. However, worker-side retries may take longer than the caller's `replyTimeout`. Both policies must be designed together.

For expected business errors (such as `PRODUCT_NOT_FOUND`), one option is returning a structured reply:

```json
{
  "requestId": "req-123",
  "success": false,
  "errorCode": "PRODUCT_NOT_FOUND",
  "message": "Product not found"
}
```

This style of response lets the client distinguish a handled business error from a transport timeout. Do not assume every exception thrown inside `@RabbitListener` automatically becomes a JSON reply or a Java exception forwarded to the client.

## 6. Running Request–Reply Reliably in Production

**Routing:** verify exchanges, queues, bindings, routing keys, and consumer counts. If a request is unroutable, the client typically only observes a timeout; mandatory/returned-message handling and publisher confirms help detect some unrouted publishes, depending on configuration.

**Observability:** log `businessRequestId`, correlation identifiers where appropriate, routing key, start/end timestamps, and outcome. Track RPC latency, timeout rate, queue depth, unacked messages, and consumer count; keep sensitive data out of logs.

**Resources:** each synchronous call holds a waiting thread. Thousands of concurrent requests can exhaust threads or degrade API response times. Cap concurrency, set reasonable timeouts, and consider `AsyncRabbitTemplate` or an event-driven model when waiting immediately for a result is unnecessary.

**Reliability:** direct reply-to is optimized for short-lived responses, not as durable storage for replies retrieved hours later. If you need long-term result storage, step-by-step status updates, or a long-running workflow, persist business state and emit events instead of holding an RPC call open.

**Data contract:** align on payload versioning, content type, encoding, JSON type mapping, error codes, and idempotency semantics. Test success paths, stopped consumers, slow replies, unroutable messages, and duplicate deliveries.

## 7. When to Choose Which Method?

- Choose **`sendAndReceive()`** when you need low-level message control: building the body manually, setting headers, reading reply metadata, or working with binary payloads or custom integration protocols.
- Choose **`convertSendAndReceive()`** when requests and replies map cleanly to Strings or DTOs and both sides share a `MessageConverter`. This is usually the more concise choice for business RPCs.
- Consider **avoiding synchronous RPC** for long-running, multi-step work or when an immediate result is not required. Sending commands/events, returning a job ID, and updating results later fits better in many asynchronous architectures.

### Self-Check Questions

1. Why can calling `convertSendAndReceive()` still block an application's HTTP threads?
2. What is the difference between a `Message` and a Java object before and after conversion?
3. Why might a timed-out request still have modified data on the consumer side?
4. How do `correlationId` and `businessRequestId` solve two different problems?
5. Why is it important to distinguish publisher confirms, consumer acks, and RPC replies?

**Remember:** both APIs use Spring AMQP's request–reply mechanism and return `null` when the reply timeout expires. The core difference is the **payload abstraction level**: `sendAndReceive()` works directly with `Message`, while `convertSendAndReceive()` uses a `MessageConverter` to communicate using Java objects.
