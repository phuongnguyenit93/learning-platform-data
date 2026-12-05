# @SendTo, Return Values, and Reply Messages

In the **Declarative Listeners** chapter of **SPRING_AMQP**, a **@RabbitListener** method does more than just receive and process messages. When the method **returns a value**, Spring AMQP can convert that value into a **reply message** and publish it to an appropriate reply destination. The **@SendTo** annotation declares a **fallback reply address** when the incoming request lacks a **replyTo** property.

This topic connects three parts of Spring AMQP: **RabbitTemplate** on the sending side, **exchanges/queues/bindings** at the routing layer, and **@RabbitListener** on the processing side. The running example is a quote calculation service: the caller sends a request, and the listener computes and returns a result. This lesson also clarifies when to use request/reply and how to handle empty results, timeouts, exceptions, converters, correlation, and reliability limits.

> **Key point:** **@SendTo is not a standalone command to send an arbitrary new message.** It specifies where the listener sends its **return value** when applicable. If the request already carries an AMQP **replyTo** property, Spring AMQP prioritizes that address; **@SendTo is only the fallback**.

## 1. How Are a Request and Reply Created?

~~~mermaid
sequenceDiagram
    participant C as Caller / RabbitTemplate
    participant E as Request exchange
    participant Q as Request queue
    participant L as @RabbitListener
    participant R as Reply destination
    C->>E: Publish request (replyTo + correlation)
    E->>Q: Route via binding
    Q->>L: Delivery
    L->>L: Run business logic
    L->>R: Publish return value
    R-->>C: Reply to caller-specified destination
    Note over C: Correlate reply with matching request
~~~

On the caller side:

1. **RabbitTemplate** publishes a request to an **exchange + routing key**.
2. When calling **convertSendAndReceive(...)**, the template manages setting the reply address and required correlation mechanism.
3. The caller waits for a reply or stops when **replyTimeout** expires.

On the listener side:

1. **@RabbitListener** receives the message from the **request queue**.
2. Spring converts the body into method arguments via the message converter.
3. The listener returns a non-**void/null** value.
4. Spring converts that value into a reply message and sends it to the request's **replyTo** address; if absent, it falls back to **@SendTo**.
5. The reply consumer receives the response; **RabbitTemplate** correlates the response with the waiting request.

The **request queue** and **reply destination** serve two different roles. They can use completely different exchanges/queues; returning a `String` from a listener does not mean that `String` lands back in the same request queue.

## 2. Three Ways to Write a Listener: `void`, Return Value, and Returning `Message`

| Listener Style | Expected Behavior | When to Use |
|---|---|---|
| **void handle(Request)** | No return value sent as a reply | Event consumer, fire-and-forget |
| **String handle(Request)** | Spring can build a reply from the `String` | Simple RPC, text responses |
| **ReplyDto handle(Request)** | Converter serializes DTO into the reply | Async API with a clear contract |
| **org.springframework.messaging.Message<ReplyDto>** | Returns payload plus extra headers | Replies needing metadata |
| **org.springframework.amqp.core.Message** | Returns constructed body bytes and AMQP properties | Low-level control over the reply |
| **CompletableFuture<ReplyDto>** | Replies once async work completes (in supported versions/configs) | Avoid holding listener threads during I/O waits |

**Do not confuse the return type with the reply destination.** The return type determines **body and metadata**; **replyTo/@SendTo** determines the **route**. Returning a DTO does not guarantee the message converter knows how to serialize it to JSON unless configured.

### 2.1. Listener Returning `null` or Nothing

If a method returns **void** or **null**, normally **no reply message** is sent. For a caller using **convertSendAndReceive(...)**, this can result in a **reply timeout**.

Do not use `null` to represent a "not found" business outcome when the caller needs a definite answer. Return a **reply DTO with an explicit status** such as **NOT_FOUND** or **VALIDATION_ERROR**.

### 2.2. Exceptions Do Not Automatically Become Error Replies

If a listener throws an exception during processing, Spring AMQP **does not turn that exception into a normal response DTO** for the caller by default. Depending on the error handler, requeue, retry, and DLX settings, the request may be redelivered or dead-lettered while the caller times out waiting for a reply.

To return structured business errors, design a **ReplyDto** with status/errorCode fields and catch errors **expected by the contract**. Never disguise transient infrastructure failures as fake success responses.

## 3. How Does `@SendTo` Pick the Reply Destination?

In Spring AMQP, a **@RabbitListener** method can declare:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.SendTo;
import org.springframework.stereotype.Component;

@Component
public class GreetingListener {
    @RabbitListener(queues = "greetings.requests.q")
    @SendTo("greetings.replies.q")
    public String greet(String name) {
        return "Hello, " + name;
    }
}
~~~

When the listener returns a `String`, Spring AMQP sends the reply:

- **If the request has `replyTo`:** uses the request's **replyTo**.
- **If the request has no `replyTo`:** uses **greetings.replies.q** from **@SendTo**.
- **If neither is present:** no valid reply destination is defined; returning data without specifying a reply route will not reliably deliver a response to the caller.

Here, the **greetings.replies.q** queue must already exist or be declared by the app/operations. A queue name string in **@SendTo** does not guarantee the queue exists.

### 3.1. `exchange/routingKey` Syntax

The value of **@SendTo** is not an HTTP URL. Spring AMQP parses it as a reply address in the form **exchange/routingKey**:

| `@SendTo` Value | Reply Exchange | Routing Key |
|---|---|---|
| **greetings.replies.q** | Default exchange (empty name) | greetings.replies.q |
| **/greetings.replies.q** | Default exchange | greetings.replies.q |
| **greetings.replies/rpc.result** | greetings.replies | rpc.result |
| **greetings.replies/** | greetings.replies | Empty string |
| **/** or empty string | Default exchange | Empty string |

The first form is convenient when replies go straight to a **fixed-name queue**: the default exchange routes by queue name. The **exchange/routingKey** form fits when you want explicit bindings and managed reply routing.

**Watch out for slashes:** **exchange/routingKey** is Spring AMQP's reply-address parsing convention, not topic exchange routing-key syntax. Keep exchange/queue names clean and avoid embedding **/** in names to prevent ambiguity.

### 3.2. Precedence of `replyTo` vs. `@SendTo`

~~~mermaid
flowchart TD
    A["@RabbitListener finishes"] --> B{"Non-null return value?"}
    B -->|"No"| X["No automatic reply sent"]
    B -->|"Yes"| C{"Request has replyTo?"}
    C -->|"Yes"| D["Send to request's replyTo"]
    C -->|"No"| E{"Valid @SendTo present?"}
    E -->|"Yes"| F["Send per @SendTo"]
    E -->|"No"| G["Missing reply destination<br/>needs config or error handling"]
~~~

This explains a common surprise: you add **@SendTo("my.fixed.reply.queue")**, yet when the caller uses **RabbitTemplate.convertSendAndReceive(...)**, the response **does not enter the fixed queue**. That is expected behavior, because the template attached its own **replyTo** for the request/reply call.

## 4. Complete Practice: `replyTo` from `RabbitTemplate` and Fallback `@SendTo`

This example uses **Spring Boot + Spring AMQP** with an integer-doubling service. To keep things easy to observe, both request and reply bodies are **String**, without depending on a JSON converter.

### 4.1. Dependency and Connection

In Maven:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

Sample **application.yml**, assuming local RabbitMQ already has the user and vhost:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: app_dev
    username: learn_amqp
    password: ${RABBITMQ_PASSWORD}
    template:
      reply-timeout: 5s
~~~

**reply-timeout** is the business response wait limit on **RabbitTemplate**, not the **publisher confirm timeout**. Supply real passwords via environment variables/secrets. In production, review SLOs and actual processing times before setting timeouts.

### 4.2. Declaring Request/Reply Topology

Use a request exchange and a separate reply exchange to demonstrate routing. The fixed reply queue serves as the **fallback** when callers do not set `replyTo`.

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RpcTopology {
    public static final String REQUEST_EXCHANGE = "calc.rpc.requests";
    public static final String REQUEST_KEY = "calc.double";
    public static final String REQUEST_QUEUE = "calc.rpc.requests.q";

    public static final String REPLY_EXCHANGE = "calc.rpc.replies";
    public static final String REPLY_KEY = "calc.result";
    public static final String FALLBACK_REPLY_QUEUE =
            "calc.rpc.fallback.replies.q";

    @Bean
    public Declarables rpcResources() {
        DirectExchange requests =
                new DirectExchange(REQUEST_EXCHANGE, true, false);
        DirectExchange replies =
                new DirectExchange(REPLY_EXCHANGE, true, false);

        Queue requestQueue =
                QueueBuilder.durable(REQUEST_QUEUE).build();
        Queue fallbackQueue =
                QueueBuilder.durable(FALLBACK_REPLY_QUEUE).build();

        return new Declarables(
                requests,
                replies,
                requestQueue,
                fallbackQueue,
                BindingBuilder.bind(requestQueue)
                        .to(requests)
                        .with(REQUEST_KEY),
                BindingBuilder.bind(fallbackQueue)
                        .to(replies)
                        .with(REPLY_KEY)
        );
    }
}
~~~

**RabbitAdmin** can auto-declare these beans once Spring Boot establishes the connection and auto-declaration is enabled. Request and reply live in the same **app_dev** vhost.

### 4.3. Writing `@RabbitListener` with `@SendTo`

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.SendTo;
import org.springframework.stereotype.Component;

@Component
public class DoubleNumberListener {

    @RabbitListener(queues = RpcTopology.REQUEST_QUEUE)
    @SendTo("calc.rpc.replies/calc.result")
    public String doubleNumber(String input) {
        int value = Integer.parseInt(input);
        return "result=" + (value * 2);
    }
}
~~~

Upon receiving **"21"**, the method returns **"result=42"**. Spring AMQP uses the message converter to build the reply body from the `String`. With **SimpleMessageConverter**, `String` is encoded as text data.

If the request has `replyTo`, the reply goes to `replyTo`. If not, Spring uses **calc.rpc.replies/calc.result**, routing via the binding to **calc.rpc.fallback.replies.q**.

This code simplifies validation. In a real system, validate inputs, enforce bounds to avoid integer overflow on multiplication, and return explicit status codes for business errors.

### 4.4. Calling Request/Reply with `convertSendAndReceive`

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class DoubleNumberClient {
    private final RabbitTemplate rabbitTemplate;

    public DoubleNumberClient(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public String calculate(int value) {
        Object result = rabbitTemplate.convertSendAndReceive(
                RpcTopology.REQUEST_EXCHANGE,
                RpcTopology.REQUEST_KEY,
                Integer.toString(value)
        );

        if (result == null) {
            throw new IllegalStateException(
                    "No reply received within timeout"
            );
        }
        if (!(result instanceof String)) {
            throw new IllegalStateException(
                    "Unexpected reply type: " + result.getClass()
            );
        }
        return (String) result;
    }
}
~~~

Calling **calculate(21)** returns **result=42** if the listener replies before `replyTimeout` with no routing or conversion errors.

**Note:** **RabbitTemplate.convertSendAndReceive(...)** typically uses **direct reply-to** when RabbitMQ supports it and no custom reply queue is configured on the template. Spring AMQP manages **replyTo/correlation** for the call. Therefore, the reply **does not pass through the fallback reply exchange** in the example.

If no reply arrives before the timeout, standard Spring AMQP versions return **null**; the application must handle it explicitly rather than assuming `null` is a valid business outcome.

### 4.5. Testing `@SendTo` Without `replyTo`

Use a fire-and-forget send **without waiting for a reply**:

~~~java
rabbitTemplate.convertAndSend(
        RpcTopology.REQUEST_EXCHANGE,
        RpcTopology.REQUEST_KEY,
        "21"
);
~~~

When the publisher does not set **replyTo**, the listener still returns **result=42**; Spring uses **@SendTo** to publish to **calc.rpc.replies** with routing key **calc.result**. The message routes to **calc.rpc.fallback.replies.q**.

To observe it, do not run a separate consumer on the fallback queue; open RabbitMQ Management UI, select the right vhost, and inspect the **Ready** message in this queue.

**Important difference:** **convertAndSend(...)** only publishes the request and does not retrieve a reply. If the caller needs the return value directly, use request/reply or set up a consumer on the reply queue with explicit correlation.

## 5. Request/Reply with Direct Reply-To

RabbitMQ provides **direct reply-to** for lightweight RPC so callers can receive replies without creating a dedicated reply queue per request.

~~~mermaid
flowchart LR
    C["RabbitTemplate<br/>convertSendAndReceive"] --> E["Request exchange"]
    E --> Q[("Request queue")]
    Q --> L["@RabbitListener<br/>return value"]
    L --> R["Direct reply-to<br/>amq.rabbitmq.reply-to"]
    R --> C
~~~

### 5.1. Direct Reply-To vs. Fixed Reply Queue

| Criterion | Direct Reply-To | Fixed Reply Queue |
|---|---|---|
| Usage | `RabbitTemplate` can choose it automatically when supported | Application manages the reply queue/listener |
| Requires declaring a separate reply queue | Usually no | Yes |
| Reply topology overhead | Low | Higher |
| Reply persistence | **Not a normal durable queue** | Depends on queue/message settings |
| Use case | Short RPCs that tolerate timeouts and retries | Need full control over reply consumers, concurrency, or custom topology |
| Correlation | Template handles request/reply matching | Must be configured carefully, especially with concurrent in-flight requests |

**Direct reply-to has at-most-once semantics for replies**: if the caller disconnects or stops listening, the reply is lost. It is **not** a substitute for durable queues or long-running workflows.

Even with a fixed durable reply queue, durability alone does not guarantee the waiting caller is still alive, knows the ID, or can handle a late reply; explicit lifecycle and correlation handling remain necessary.

### 5.2. Timeouts Do Not Cancel Work

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant Q as Request queue
    participant L as Listener
    C->>Q: Request A
    Q->>L: Delivery A
    Note over L: Long-running task
    Note over C: replyTimeout expires
    C-->>C: convertSendAndReceive returns null
    L->>C: Reply A arrives late
    Note over C: Request already timed out<br/>Late reply may be discarded
~~~

**A reply timeout is only the caller's wait limit.** It does not automatically send a cancel command to the listener. If the caller retries request A, the listener may execute it **twice**; request/reply does not guarantee exactly-once processing.

Therefore, for operations with side effects (payments, bookings, invoicing), always use a **requestId/idempotency key** and proper state transitions. Long-running work is generally better modeled as **command + result event** rather than blocking an HTTP thread on RabbitMQ RPC.

## 6. Return Values and `MessageConverter`

The Java value returned from **@RabbitListener** passes through the message conversion layer. With the wrong converter, a reply may arrive yet fail deserialization on the caller.

| Listener Return Type | Typical Converter | Reply Body / Properties |
|---|---|---|
| **String** | `SimpleMessageConverter` | Text bytes, usually `contentType` `text/plain` |
| **byte[]** | `SimpleMessageConverter` | Binary bytes |
| **Java DTO** | JSON `MessageConverter` | JSON, `contentType` `application/json` |
| **Spring Messaging `Message<T>`** | Converter + header mapping | Payload and headers supplied by the method |
| **Spring AMQP `Message`** | No second body conversion needed | Body bytes/properties constructed by the method |

When client and listener live in separate codebases or languages, standardize **contentType, charset, schemaVersion, and reply DTO** rather than relying on internal Java class names in type headers.

### 6.1. Returning DTOs with a JSON Converter

For Spring AMQP 3.x with Jackson 2, a common setup:

~~~java
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JsonReplyConverterConfig {

    @Bean
    public MessageConverter jsonMessageConverter() {
        return new Jackson2JsonMessageConverter();
    }
}
~~~

To use this converter, the project needs a compatible Jackson version and both **RabbitTemplate** and the **listener factory** must use it. For Spring AMQP 4.x/Jackson 3, use the version-appropriate converter and imports.

The DTO can be a record:

~~~java
public record CalculationReply(
        String requestId,
        String status,
        Integer result,
        String errorCode
) {}
~~~

An **alternative** listener example—do not run it simultaneously with **DoubleNumberListener** on the same request queue if testing a single flow:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.SendTo;
import org.springframework.stereotype.Component;

@Component
public class JsonCalculationListener {

    @RabbitListener(queues = RpcTopology.REQUEST_QUEUE)
    @SendTo("calc.rpc.replies/calc.result")
    public CalculationReply process(String requestId) {
        return new CalculationReply(
                requestId,
                "OK",
                42,
                null
        );
    }
}
~~~

The returned **CalculationReply** is serialized to JSON by the configured JSON converter. This snippet only demonstrates reply structure; in a real application, define a request DTO and compute the actual result.

**Do not assume** `SimpleMessageConverter` turns arbitrary DTOs into JSON. If the caller receives `byte[]` or fails parsing, verify the active converters and the reply's `contentType`.

### 6.2. Returning Extra Headers with Spring Messaging `Message`

When replies need metadata, you can return **org.springframework.messaging.Message<T>**:

~~~java
import org.springframework.messaging.Message;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.messaging.handler.annotation.SendTo;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(queues = RpcTopology.REQUEST_QUEUE)
@SendTo("calc.rpc.replies/calc.result")
public Message<String> handleWithHeader(String input) {
    return MessageBuilder.withPayload("received:" + input)
            .setHeader("reply-schema-version", 1)
            .setHeader("service-name", "calculator")
            .build();
}
~~~

This is an **illustrative method inside a Spring-managed bean**, not a complete class. Use it in place of other listeners on the same queue.

Note there are **two distinct `Message` types**:

- **org.springframework.messaging.Message<T>**: Spring Messaging abstraction containing payload and headers.
- **org.springframework.amqp.core.Message**: low-level AMQP message with `byte[]` body and `MessageProperties`.

When you need a specific **contentType** on a serialized reply, Spring AMQP offers attributes such as **replyContentType** and **converterWinsContentType** on `@RabbitListener`, or you can return an AMQP `Message` with controlled properties. Pick what fits your converter and version.

### 6.3. Using `ReplyPostProcessor` to Add Metadata

Spring AMQP supports post-processing replies before sending, such as adding tracing or version headers. A **ReplyPostProcessor** receives both request and reply, which is useful when propagating select metadata to the response.

Example business behavior:

~~~text
Request:
  headers.request-id = req-101
  body = "21"

Reply:
  headers.request-id = req-101
  headers.reply-version = 1
  body = "result=42"
~~~

Never blindly copy sensitive headers from request to reply. In particular, **correlationId/replyTo** are used to match requests and replies; do not overwrite them without understanding how `RabbitTemplate` manages them.

## 7. `@SendTo` Supports Placeholders and SpEL

Beyond a static reply destination, **@SendTo** accepts configuration placeholders or expressions.

### 7.1. Configuration Placeholders

~~~yaml
app:
  rpc:
    fallback-reply-address: calc.rpc.replies/calc.result
~~~

Example on a listener:

~~~java
@RabbitListener(queues = RpcTopology.REQUEST_QUEUE)
@SendTo("${app.rpc.fallback-reply-address}")
public String process(String input) {
    return "received:" + input;
}
~~~

Spring resolves the placeholder when initializing the listener. It suits varying fallback destinations across environments, not dynamic per-message routing.

### 7.2. Initialization Expressions vs. Runtime Expressions

| Syntax | Evaluation Time | Use Case |
|---|---|---|
| **#{...}** | Once when initializing the listener | Fetch reply address from a bean/config |
| **!{...}** | Per request/reply | Pick destination dynamically from request and return value |
| **${...}** | Configuration placeholder | Fallback address from application properties |

Example **runtime SpEL**:

~~~java
@RabbitListener(queues = "calc.rpc.request.dynamic.q")
@SendTo("!{'calc.rpc.replies/' + result.routeKey()}")
public RoutedReply processDynamic(String input) {
    return new RoutedReply("calc.result", "received:" + input);
}
~~~

Here **RoutedReply** is an application DTO with a **routeKey()** method; the request queue and target bindings must be declared separately. This snippet demonstrates syntax and does not replace the complete topology in Section 4.

The runtime evaluation context includes **request**, **source**, and **result**. Generated destinations must be **valid, permitted addresses**; never concatenate untrusted caller-supplied values directly into exchange or routing key names, to prevent misrouting or sending data to unintended places.

**Precedence note:** these **@SendTo** expressions still act only as fallbacks. If the request carries **replyTo**, the listener uses `replyTo` instead of the declared fallback expression.

## 8. Multi-Method Listeners and `@RabbitHandler`

A bean can declare a **class-level `@RabbitListener`** with multiple **@RabbitHandler** methods to handle different payloads. **@SendTo** can also be placed at the class level as a default reply address.

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitHandler;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.SendTo;
import org.springframework.stereotype.Component;

@Component
@RabbitListener(queues = "commands.requests.q")
@SendTo("commands.replies.q")
public class CommandHandler {

    @RabbitHandler
    public String handleText(String text) {
        return "text:" + text;
    }

    @RabbitHandler
    public String handleNumber(Integer value) {
        return "number:" + value;
    }
}
~~~

This is an illustrative model; **commands.requests.q** and **commands.replies.q** must be declared, and a `MessageConverter` must distinguish and convert `String` and `Integer` payloads. If the converter returns `String` for everything, the `Integer` handler will never be selected.

**@RabbitHandler** picks the method by converted payload type. **Class-level @SendTo** sets the fallback reply address, while the request's **replyTo** property still takes precedence when present.

## 9. Returning `CompletableFuture` and Asynchronous ACK

A listener may need to call an asynchronous service and send the reply once the result is ready.

~~~java
import java.util.concurrent.CompletableFuture;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.SendTo;

@RabbitListener(queues = "calc.rpc.async.requests.q")
@SendTo("calc.rpc.replies/calc.result")
public CompletableFuture<String> processAsync(String input) {
    return CompletableFuture.supplyAsync(
            () -> "result=" + (Integer.parseInt(input) * 2)
    );
}
~~~

This is an **illustrative method**—place it in a Spring bean, declare the queue, and use an appropriate executor in real deployments. Never use an unbounded common thread pool for long blocking tasks or work with strict SLAs.

For supported async return types like **CompletableFuture** (and **Mono** with Reactor), Spring AMQP requires **manual acknowledgment** semantics so the request is not ACKed before the future finishes. Modern Spring AMQP versions can switch automatically to `MANUAL` upon detecting async return types; verify exact behavior for your library version and listener factory.

If the future completes exceptionally, the message is requeued or rejected based on exception type, container config, and error handler. If an exception is thrown **before the future is even created**, ensure it surfaces cleanly so the message is not ACKed prematurely or lost.

**Do not treat async returns as an exactly-once guarantee.** Requests can still be redelivered if a connection drops before ACK; business handlers must remain idempotent if they produce side effects.

## 10. Designing Stateful Replies Instead of Leaving Callers Guessing

In the quote example, an invalid request due to a nonexistent product ID should not be represented by returning `null` and forcing the caller to time out.

A clear reply contract:

~~~json
{
  "requestId": "req-1001",
  "status": "NOT_FOUND",
  "result": null,
  "errorCode": "PRODUCT_NOT_FOUND",
  "message": "Product not found"
}
~~~

Possible defined statuses:

| Status | Meaning | What Should the Caller Do? |
|---|---|---|
| **OK** | Result available | Use the result |
| **VALIDATION_ERROR** | Request violates contract | Fix the request; do not retry verbatim |
| **NOT_FOUND** | Entity does not exist | Handle appropriately in business logic |
| **CONFLICT** | State transition disallowed | Adjust workflow or data |
| **TEMPORARILY_UNAVAILABLE** | Temporarily unable to fulfill | Retry with backoff if the operation is idempotent |

These statuses are an **application contract**, not AMQP error codes. RabbitMQ does not automatically attach them to responses.

For unexpected exceptions, let listener error handling/retry/DLQ process them and alert operators. If an application converts an exception into an error reply, explicitly define **ACK/requeue of the original request**, logging, and caller retry rules so you do not send an error response while silently reprocessing the request again.

## 11. Troubleshooting When Listener Returns Yet Caller Sees No Reply

| Symptom | Possible Cause | Inspection Steps |
|---|---|---|
| **convertSendAndReceive returns null** | Reply timeout, listener returned nothing/errored, reply never arrived | Inspect listener logs and `replyTimeout` |
| **@SendTo queue has no messages** | Request carried `replyTo`, so `@SendTo` was skipped | Check the request's `replyTo` property |
| **Listener returns null** | No response is sent | Return an explicit reply status |
| **Listener returns DTO, caller reads byte[]** | Mismatched `MessageConverter` | Check `contentType` and converters on both sides |
| **No request delivery** | Wrong exchange, binding, routing key, or vhost | Inspect request queue and consumer count |
| **Fallback queue has messages, yet caller times out** | Caller used `convertSendAndReceive`, but reply was misrouted due to manual config | Inspect `replyTo`/correlation |
| **Reply arrives after timeout** | Slow processing, network delay, too-low timeout | Monitor latency and late replies |
| **Listener reprocesses the same request** | Request redelivery or caller retry | Use `requestId`/idempotency key |
| **Fixed reply queue has no binding** | `@SendTo` uses an unroutable `exchange/routingKey` | Inspect reply exchange and bindings |
| **Only some consumer instances fail** | Converter/schema mismatch across versions | Check rollout and compatibility |

### 11.1. What Metadata Should Be Monitored?

When debugging, log meaningful fields:

~~~text
requestId=req-1001
requestExchange=calc.rpc.requests
requestRoutingKey=calc.double
requestQueue=calc.rpc.requests.q
replyTo=amq.rabbitmq.reply-to...
replyOutcome=OK
processingLatencyMs=28
replyRoundTripMs=41
~~~

These values are illustrative—do not assume a specific `replyTo` suffix format. Depending on Spring AMQP mode, `replyTo` may be a direct reply-to address or a configured reply queue.

Never log payloads with sensitive data; keeping **requestId, correlationId, contentType, errorCode, and latency** is usually enough to diagnose routing and serialization issues.

## 12. When Should You Use Request/Reply Over RabbitMQ?

Request/reply provides an RPC-like experience, yet the caller still depends on the remote service's processing speed.

| Need | Request/Reply with `RabbitTemplate` | Command + Result Event |
|---|---|---|
| Fast result, tens to hundreds of ms | Fits well if latency and timeouts are managed | May add unnecessary complexity |
| Tasks taking minutes/hours | Poor fit to hold a caller waiting | Usually much better suited |
| Caller always online to receive result | Can use direct reply-to | Events stored in durable queues for later consumption |
| Multi-step flows, retries, redeliveries | Requires extra correlation and idempotency design | Easier to model asynchronous workflows |
| Tolerating caller disconnects | Direct reply-to does not guarantee durable replies | Durable result events and persisted state |

For example, instead of waiting for report generation inside **convertSendAndReceive(...)**, you can:

1. Publish a **report.generate** command with a `requestId`.
2. Worker consumes and ACKs after processing per policy.
3. Publish **report.generated** or **report.failed** events.
4. Caller queries status via database/API or receives a dedicated notification.

**@SendTo is great for short, simple replies**, yet should not be forced as a durable job-completion mechanism for all workloads.

## 13. Reliability: Replies Do Not Replace Publisher Confirms or Consumer ACKs

A reliable request/reply flow separates at least four distinct steps:

1. **Request publish:** Caller can enable publisher confirms/returns to verify the broker accepted the publish and routed the message.
2. **Request delivery:** Listener consumes the message from the queue.
3. **Reply publish:** Listener returns data and Spring sends the reply; if the reply path fails, the caller may time out.
4. **Request ACK:** Listener container settles the request delivery per `AUTO`/`MANUAL` mode and error strategy.

**Never treat these four steps as a single atomic transaction.** If the listener commits to the database and fails while sending the reply, the request may be redelivered or retried by the caller, causing duplicate side effects. Apply idempotency, transactions, retries, and DLQs per business requirements.

In standard **AUTO** listeners, the container ACKs upon successful execution. With **MANUAL**, the app must ACK/NACK with the right delivery tag and channel; for async returns, follow the acknowledgment behavior of your Spring AMQP version.

**A reply timeout is not proof that business execution failed.** Work may have completed while the reply was lost or delayed. For critical requests, use `requestId` and a status-lookup API to resolve ambiguous outcomes.

## 14. Self-Check Practice Exercises

### Exercise A — Without `replyTo`, `@SendTo` Is Used

1. Declare the topology from Section 4.
2. Run **DoubleNumberListener** and ensure the fallback queue is empty.
3. Call **RabbitTemplate.convertAndSend(...)** with input **"21"** and no `replyTo`.
4. Verify the fallback queue receives **"result=42"**.
5. Explain why the `convertAndSend` caller does not automatically receive the result string.

### Exercise B — With `replyTo`, `@SendTo` Is Ignored

1. Call **DoubleNumberClient.calculate(21)**.
2. Verify it returns **"result=42"**.
3. Inspect the `replyTo` property on the request if you have an observation tool available.
4. Confirm the reply does not need to pass through **calc.rpc.fallback.replies.q**.
5. Explain direct reply-to and how `RabbitTemplate` correlates replies with requests.

### Exercise C — Listener Returns `null`

Modify the test listener to return `null`. Call **convertSendAndReceive** and record what happens when `replyTimeout` expires. Then replace `null` with a reply DTO carrying status **NOT_FOUND**, and compare how cleanly the caller handles it.

### Exercise D — Wrong Fallback Reply Routing

Change **@SendTo** to **calc.rpc.replies/missing.key** without creating a matching binding. Send a request without `replyTo`. Observe how the message fails to enter the fallback queue and discuss how to enable publisher returns/monitoring on the listener side to detect unroutable replies.

### Exercise E — Returning DTOs and Headers

Replace the `String` reply with **CalculationReply**, configure a JSON converter on both caller and listener, and test:

- Serializing the DTO cleanly to JSON with `contentType` `application/json`.
- Returning an extra **reply-schema-version** header.
- Introducing an incompatible schema version change to observe deserialization failures.
- Ensuring two listeners are not reading the same queue when verifying a single reply.

### Exercise F — Timeouts and Idempotency

Create a request with **requestId=req-1001**, make the listener take longer than `replyTimeout`, and have the caller retry with the same `requestId`. Simulate a database side effect and design it so the effect happens **only once** even across multiple deliveries.

## 15. Things to Remember

- **@RabbitListener** can **return a value**; Spring AMQP turns it into a reply message when a valid reply destination exists.
- **@SendTo is a fallback reply address**: used only when the request lacks **replyTo**.
- **@SendTo("exchange/routingKey")** targets an exchange and routing key; **@SendTo("queueName")** sends via the default exchange to that queue name.
- **RabbitTemplate.convertSendAndReceive(...)** manages request/reply and correlation, usually via direct reply-to; **convertAndSend(...)** does not wait for replies.
- **Void/null** normally sends no reply; exceptions do not automatically turn into business error DTOs.
- **MessageConverter** controls how return values are serialized/deserialized; JSON DTOs require aligned converters and schemas.
- **Reply timeouts do not cancel tasks**; the request may have succeeded while the reply was lost or delayed.
- **Publisher confirms, returns, consumer ACKs, retries, dead-lettering, and idempotency** remain essential for reliable asynchronous processing in Spring AMQP.

### Official References

- [Spring AMQP — Reply Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/reply.html): return values, `@SendTo`, `replyTo`, SpEL, and `ReplyPostProcessor`.
- [Spring AMQP — Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html): `RabbitTemplate`, direct reply-to, and `replyTimeout`.
- [Spring AMQP — Reply ContentType](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/reply-content-type.html): converters and reply content types.
- [Spring AMQP — Asynchronous @RabbitListener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): `CompletableFuture`, `Mono`, and acknowledgements.
- [RabbitMQ — Direct Reply-to](https://www.rabbitmq.com/docs/direct-reply-to): reply mechanism and at-most-once limitations.
