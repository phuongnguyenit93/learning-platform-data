# Returning Exceptions Over Request–Reply and Converter Limits

In Spring AMQP, calling `RabbitTemplate.convertSendAndReceive(...)` can send a request to RabbitMQ and wait for a reply from a `@RabbitListener`. When the listener succeeds, its return value can be converted into a reply. **However, when the listener throws an exception, Spring does not automatically send the exception back to the caller**: by default the error enters the listener container's handling path, while the caller may wait until `replyTimeout` expires without receiving any response.

Spring AMQP lets you alter this behavior using `@RabbitListener(returnExceptions = "true")` and `RabbitListenerErrorHandler`. However, sending a raw `Throwable` over a message brings **limitations around converters, Java serialization, data types, library versions, and security**. For systems using JSON or multiple languages, returning an **error DTO/envelope** with an error code and public message is usually far better than transmitting Java exceptions.

This lesson belongs to the **Error Handling** chapter of the **SPRING_AMQP** module. We will set up exchanges, queues, and bindings, send requests via `RabbitTemplate`, consume via `@RabbitListener`, test returning exceptions, inspect both converter types, and tie everything to ACK/NACK, retries, dead-lettering, transactions, and observability in reliable asynchronous systems.

## 1. How Does Request–Reply over RabbitMQ Differ from HTTP?

Request–reply is a **two-message** pattern: the request is published to an exchange and routed to a processing queue; the reply is a separate publish from the listener to a reply destination. `RabbitTemplate` manages the `replyTo` address and correlation, but the broker **does not automatically turn Java exceptions into responses**.

```mermaid
sequenceDiagram
    participant C as Caller / RabbitTemplate
    participant E as Request exchange
    participant Q as Request queue
    participant L as @RabbitListener
    participant R as Reply destination
    C->>E: Publish request + replyTo + correlation
    E->>Q: Route per binding
    Q->>L: Deliver request
    alt Processing succeeds
        L->>R: Publish success result
        R-->>C: Reply matched to request
    else Listener throws exception, returnExceptions disabled
        L-->>Q: Error handed to container for ACK/NACK/retry/DLQ
        Note over C: May hit replyTimeout if no reply is sent
    else returnExceptions=true and compatible converter
        L->>R: RemoteInvocationResult containing exception
        R-->>C: Adapter decodes and throws AmqpRemoteException
    end
```

Independent layers of responsibility:

| Question | Mechanism | Conclusion |
|---|---|---|
| Did the broker accept the **request publish**? | Publisher confirms | Does not prove the listener processed it or sent a reply. |
| Did the request reach a matching queue? | Exchange/binding; mandatory/returns | Does not prove a consumer is ready. |
| Did the listener process the request successfully? | Business logic and ACK/NACK | Does not automatically send status to the caller. |
| Did the caller receive a reply? | `replyTo`, correlation, and `replyTimeout` | Reflects only the request–reply path; does not guarantee end-to-end exactly-once. |
| Did the caller receive the **business error**? | `returnExceptions` or error DTO from `errorHandler` | Depends on converter, reply publish capability, and error-handling policy. |

An RPC timeout **does not prove the request was never processed**. The listener may have committed to the DB while the reply was lost, failed conversion, or arrived too late. Callers wishing to retry must use a **stable `requestId`/`eventId`** and idempotent processing.

## 2. Default Behavior: Consumer Exceptions Do Not Automatically Become Responses

Consider a simple handler:

```java
@RabbitListener(queues = "rpc.calc.requests.q")
public String calculate(String command) {
    if ("fail".equals(command)) {
        throw new IllegalArgumentException("Invalid calculation");
    }
    return "OK:" + command;
}
```

If the caller sends `"fail"` with `convertSendAndReceive(...)`, the listener throws an exception. **With no special configuration**, the error bubbles to the container, typically wrapped in `ListenerExecutionFailedException`; the container decides reject/requeue or DLX based on retry/error handlers and configuration. It does not automatically turn `IllegalArgumentException` into a reply sent to the caller.

| Observer | What It Sees |
|---|---|
| Listener | Application exception, logged stack trace, and delivery metadata. |
| Listener container | Listener failure; ACK/NACK policy, `defaultRequeueRejected`, retry advice, and DLQ. |
| `RabbitTemplate` caller | May receive `null` when `replyTimeout` expires; may also receive publish/connection exceptions depending on failure. |
| RabbitMQ | Request may be requeued and redelivered or dead-lettered, depending on handling. |

**Do not treat `null` as "the consumer rejected the business request."** It only indicates the template received no reply within the timeout window (unless the application explicitly designed null/no-reply semantics). Systems must clearly distinguish **business errors**, **transport errors**, and **unknown outcomes**.

## 3. Three Error-Response Approaches and Selection Criteria

| Approach | When Listener Fails | What Does the Caller Receive? | Best Fit |
|---|---|---|---|
| **Default: leave error to container** | Exception handled via retry, requeue, reject, or DLX. | May time out; no automatic error reply. | Fire-and-forget work queues; transient errors needing retry/DLQ. |
| **`returnExceptions=true`** | Spring wraps exception in `RemoteInvocationResult` for the reply. | With a compatible adapter, receives `AmqpRemoteException` carrying server cause. | Trusted Java–Java integrations, experiments, or legacy apps tightly controlling serialization. |
| **`errorHandler` returns error DTO** | Handler converts failure into a **contractual reply value**. | Receives JSON object with `ok=false`, `code`, `message`. | Cross-service RPC, JSON, polyglot clients requiring a stable contract. |

**Do not confuse "returning an error to the caller" with "sending the error to a DLQ."** If the error handler **returns a normal object**, the exception may be considered handled and the container ACKs the request per configuration. That request **does not automatically enter a DLQ**. Conversely, if the handler **rethrows**, the container executes retry/requeue/DLQ and the caller may receive no reply.

## 4. Shared Topology for Both Examples

We use one direct exchange and **two separate queues**: one for returning Java exceptions and one for JSON error responses. Separating queues lets us test both converters without accidentally creating competing consumers speaking different protocols on the same queue.

```java
package com.example.rpc;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RpcTopology {
    public static final String EXCHANGE = "rpc.demo.events";
    public static final String JAVA_QUEUE = "rpc.demo.java.q";
    public static final String JSON_QUEUE = "rpc.demo.json.q";
    public static final String JAVA_KEY = "rpc.java";
    public static final String JSON_KEY = "rpc.json";
    public static final String DLX = "rpc.demo.dlx";
    public static final String DLQ = "rpc.demo.failed.q";
    public static final String DLQ_KEY = "rpc.failed";

    @Bean
    DirectExchange rpcExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue javaRpcQueue() {
        return new Queue(JAVA_QUEUE, true);
    }

    @Bean
    Queue jsonRpcQueue() {
        return QueueBuilder.durable(JSON_QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DLQ_KEY)
                .build();
    }

    @Bean
    DirectExchange rpcDeadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue rpcDeadLetterQueue() {
        return new Queue(DLQ, true);
    }

    @Bean
    Binding javaRpcBinding(@Qualifier("javaRpcQueue") Queue queue,
                           @Qualifier("rpcExchange") DirectExchange rpcExchange) {
        return BindingBuilder.bind(queue).to(rpcExchange).with(JAVA_KEY);
    }

    @Bean
    Binding jsonRpcBinding(@Qualifier("jsonRpcQueue") Queue queue,
                           @Qualifier("rpcExchange") DirectExchange rpcExchange) {
        return BindingBuilder.bind(queue).to(rpcExchange).with(JSON_KEY);
    }

    @Bean
    Binding rpcDeadLetterBinding(
            @Qualifier("rpcDeadLetterQueue") Queue queue,
            @Qualifier("rpcDeadLetterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(DLQ_KEY);
    }
}
```

`RabbitAdmin` can declare these beans upon connecting to the broker if the application is configured appropriately. Queues and exchanges **must actually exist** on the exact virtual host; defining Java beans alone does not prove the broker accepted the declaration. If resources with the same names already exist with different properties, the broker may return `PRECONDITION_FAILED`.

With **Spring Boot 3.x**, the standard dependency is `spring-boot-starter-amqp`; with Boot 4.x, use the corresponding RabbitMQ AMQP 0-9-1 starter. The snippets here illustrate modern Spring AMQP APIs; **specifically, the JSON example below targets Spring AMQP 3.2.x / Spring Boot 3.x** to use `Jackson2JsonMessageConverter`. On Spring AMQP 4.x, match the corresponding converter class name (such as `JacksonJsonMessageConverter`) instead of copying imports verbatim.

```yaml
# application.yml — local development environment
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
```

RabbitMQ normally restricts the `guest` account to loopback logins only. In production, use dedicated accounts with proper permissions, secrets, and TLS where required.

Queue `rpc.demo.json.q` in the example configures a **DLX/DLQ** for failures still handed down to the container. This protects failed messages; **it does not mean every business error returned as JSON will appear in the DLQ**. Once the error handler turns a failure into a valid reply, the request may be ACKed and never dead-lettered. Because the two queues use different consumer types, deployments must ensure each queue is served by the matching endpoint/converter.

## 5. The `returnExceptions=true` Mechanism: Returning Java Exceptions to the Caller

Since Spring AMQP 2.0, `@RabbitListener` exposes the `returnExceptions` attribute. When set to `"true"`, exceptions thrown by the listener can be wrapped by Spring into `org.springframework.amqp.support.converter.RemoteInvocationResult` and sent **over the reply path**. A client using `RemoteInvocationAwareMessageConverterAdapter` unwraps it and throws `org.springframework.amqp.AmqpRemoteException`, linking the server-side stack trace context to the client side.

### 5.1. Listener Intentionally Throwing an Exception

```java
package com.example.rpc;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class JavaExceptionRpcListener {

    @RabbitListener(
            queues = RpcTopology.JAVA_QUEUE,
            returnExceptions = "true")
    public String execute(String command) {
        if (command.startsWith("invalid:")) {
            throw new IllegalArgumentException("Invalid command");
        }
        return "OK:" + command;
    }
}
```

This example uses `String` for simple request payloads, while the **error reply** is a Java object containing an exception. `returnExceptions` in the annotation is a **String** (`"true"`), not an unquoted boolean `true`.

When the caller uses a template with the default converter, the returned result may be an unwrapped `RemoteInvocationResult`. To receive the exception as a Java exception on the client side, use the adapter provided by Spring.

### 5.2. Caller Template Receiving and Unwrapping Remote Exceptions

```java
package com.example.rpc;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.RemoteInvocationAwareMessageConverterAdapter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class JavaRpcClientConfig {

    @Bean("javaRpcTemplate")
    RabbitTemplate javaRpcTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMessageConverter(
                new RemoteInvocationAwareMessageConverterAdapter());
        template.setReplyTimeout(5_000); // milliseconds
        return template;
    }
}
```

```java
package com.example.rpc;

import org.springframework.amqp.AmqpRemoteException;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class JavaRpcCaller {
    private final RabbitTemplate javaRpcTemplate;

    public JavaRpcCaller(
            @Qualifier("javaRpcTemplate") RabbitTemplate javaRpcTemplate) {
        this.javaRpcTemplate = javaRpcTemplate;
    }

    public String call(String command) {
        try {
            Object result = javaRpcTemplate.convertSendAndReceive(
                    RpcTopology.EXCHANGE, RpcTopology.JAVA_KEY, command);

            if (result == null) {
                throw new IllegalStateException(
                        "No reply received before reply timeout");
            }
            return (String) result;
        } catch (AmqpRemoteException remote) {
            // Demo: distinguish server-side exception from timeout.
            throw new IllegalStateException(
                    "RPC request failed on server", remote);
        }
    }
}
```

Expected flow in a **trusted Java–Java environment with compatible converters/deserializers**:

| Request | Listener | Caller |
|---|---|---|
| `"ping"` | Returns `"OK:ping"` | Receives `String` `"OK:ping"`. |
| `"invalid:123"` | Throws `IllegalArgumentException` | Adapter may throw `AmqpRemoteException` wrapping the server exception. |
| No reply before timeout | Listener never ran, reply lost, or slow | `convertSendAndReceive` may return `null`; distinct from a decoded remote exception. |

**Do not deploy this raw Java-serialization example between untrusted systems.** Replies carrying `RemoteInvocationResult`/`Throwable` require Java serialization, enforcing tight classpath/version coupling and deserialization restrictions. Failing to allowlist required classes can make **reading the reply itself fail**, instead of throwing `AmqpRemoteException`. That is why this lesson demonstrates the mechanic while recommending a **JSON error DTO** for production systems.

### 5.3. Why `RemoteInvocationResult` Is Not an Ordinary JSON Reply

`RemoteInvocationResult` holds **either a success value or a `Throwable`**, not a publicly defined JSON DTO. When `returnExceptions=true`, Spring must transmit an exception in a message:

```mermaid
sequenceDiagram
    participant C as Java RPC caller
    participant L as @RabbitListener returnExceptions=true
    participant S as Server MessageConverter
    participant R as Caller Adapter
    C->>L: Request "invalid:123" + replyTo
    L->>L: throw IllegalArgumentException
    L->>S: RemoteInvocationResult(exception)
    S-->>R: Reply as Java-serialized object
    R->>R: Deserialize + unwrap
    R-->>C: throw AmqpRemoteException
```

A Java exception typically has a concrete class, message, cause chain, stack trace, and internal fields. A JSON converter has no automatic, safe, portable way to serialize that entire structure into a clean contract. Specifically, the Spring AMQP Reference notes that `returnExceptions` normally works only with `SimpleMessageConverter` using Java serialization; `Throwable` is usually **unsuitable for JSON serialization**.

### 5.4. Java Deserialization Limits and Security

Spring AMQP's `SimpleMessageConverter` supports `String`, `byte[]`, and Java-serialized `Serializable` objects. When reading messages with content type `application/x-java-serialized-object`, the converter deserializes bytes into Java objects. **This is a security boundary**: deserializing Java objects from untrusted data creates deserialization gadget vulnerabilities.

Per current Spring AMQP documentation, the deserialization allowlist **defaults to empty** in the converter's protection mechanism; you must configure explicit `allowedListPatterns` if using Java-serialized exceptions in a controlled environment. **Never enable trust-all just to make a demo work**, especially on queues accessible to external publishers. Both sides must also align versions and classpaths for every class involved in serializing the exception.

Other risks to weigh:

- Exception stack traces and messages can leak class names, internal paths, SQL statements, system config, or private data.
- Java caller and Java server become **tightly coupled to each other's exception models**; .NET, Python, or Node.js apps cannot easily decode `RemoteInvocationResult`.
- Library upgrades, `serialVersionUID` changes, or moved exception packages can break reply decoding.
- A Java serialization failure **when sending the reply** may leave the caller seeing only a timeout; `returnExceptions=true` does not guarantee replies are always published.

**Usage conclusion:** reserve `returnExceptions=true` for narrow internal environments where Java serialization is actively governed. For business APIs serving multiple clients, use stable error codes and an error DTO.

## 6. Specific Limitations of `MessageConverter` in Request–Reply

An RPC typically involves **at least two conversion boundaries** (four steps):

1. **Caller → request:** `RabbitTemplate.convertSendAndReceive(...)` uses the template's converter to convert an object into a `Message` (body + properties).
2. **Server → listener:** the listener container's converter converts the AMQP message into arguments matching `@RabbitListener`.
3. **Server → reply:** the return value or error handler return is converted into a reply message.
4. **Reply → caller:** `RabbitTemplate`'s converter reads the reply and converts it back into a Java object.

A system can successfully read requests yet **fail to write or read replies**, because both directions carry different types. With `returnExceptions=true`, this is the most common pitfall: a `String` or JSON request succeeds, while the exception reply fails contract serialization.

| Converter / Condition | Request | Success Reply | Java Exception Reply |
|---|---|---|---|
| `SimpleMessageConverter` with `String` | Usually straightforward | Simple `String` | Requires Java serialization and matching allowlist/classpath. |
| `RemoteInvocationAwareMessageConverterAdapter` (Simple delegate) | Delegate's behavior | Delegate's behavior | Unwraps `RemoteInvocationResult` into `AmqpRemoteException` if deserializable. |
| `Jackson2JsonMessageConverter` / `JacksonJsonMessageConverter` | JSON DTO with type mapping | Matching JSON DTO | **Do not** assume it can serialize Java `Throwable`/`RemoteInvocationResult`. |
| Raw `byte[]` / custom converter | Application-defined | Application-defined | Must design custom error format and decoding logic. |
| Polyglot caller/server | JSON/Protobuf usually convenient | Contract DTO | Java-serialized exceptions are not portable. |

Beyond format, converters depend on `contentType`, `contentEncoding`, type headers, Java type mappers, trusted packages, and conversion order. **Setting `contentType=application/json` does not magically make an arbitrary object JSON-serializable**; payloads must obey format, schema, and converter security rules.

## 7. Recommended Pattern: Errors as a Structured JSON Response

In cross-service RPC contracts, represent **both success outcomes and business errors with a DTO**:

```json
{
  "ok": false,
  "code": "INVALID_REQUEST",
  "result": null,
  "message": "Invalid request"
}
```

This example **omits exception classes, stack traces, and internal method names**. Callers branch on `ok` and `code`; `message` is safe public text that can be localized for display. Both sides must agree on contract versions and separate retryable error codes from permanent business failures.

### 7.1. Defining Request and Reply DTOs

Java 17+ example (place each `public record` in its own file):

```java
// RpcRequest.java
package com.example.rpc;

public record RpcRequest(String requestId, String operation, int amount) {
}
```

```java
// RpcResponse.java
package com.example.rpc;

public record RpcResponse(
        boolean ok,
        String code,
        String result,
        String message) {

    public static RpcResponse success(String result) {
        return new RpcResponse(true, "OK", result, null);
    }

    public static RpcResponse invalid(String message) {
        return new RpcResponse(false, "INVALID_REQUEST", null, message);
    }
}
```

`requestId` is the business ID used for idempotency/deduplication on RPC retries. It is **not** the consumer's `deliveryTag`. Spring's `RabbitTemplate` maintains its own reply correlation and stores correlation metadata in message properties; business logic must never assume those IDs are identical.

### 7.2. Configuring the JSON Converter for Both Caller and Listener

The snippet below targets **Spring AMQP 3.2.x**; the JSON converter is `Jackson2JsonMessageConverter`:

```java
// JsonRpcConfig.java
package com.example.rpc;

import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class JsonRpcConfig {

    @Bean("rpcJsonConverter")
    Jackson2JsonMessageConverter rpcJsonConverter() {
        return new Jackson2JsonMessageConverter();
    }

    @Bean("rpcJsonListenerFactory")
    SimpleRabbitListenerContainerFactory rpcJsonListenerFactory(
            ConnectionFactory connectionFactory,
            @Qualifier("rpcJsonConverter") Jackson2JsonMessageConverter converter) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(converter);
        factory.setPrefetchCount(10);
        // Exceptions not converted into a reply by errorHandler will be
        // rejected without requeue; the queue has a dedicated DLX/DLQ.
        factory.setDefaultRequeueRejected(false);
        return factory;
    }

    @Bean("jsonRpcTemplate")
    RabbitTemplate jsonRpcTemplate(
            ConnectionFactory connectionFactory,
            @Qualifier("rpcJsonConverter") Jackson2JsonMessageConverter converter) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMessageConverter(converter);
        template.setReplyTimeout(5_000);
        return template;
    }
}
```

Define `rpcJsonConverter`, `rpcJsonListenerFactory`, and `jsonRpcTemplate` **once**; do not mix this with other configurations declaring beans of the same names. Because two templates exist (`javaRpcTemplate` and `jsonRpcTemplate`), services must use `@Qualifier` to select the right converter/protocol.

In Spring AMQP 4.x, the newer Jackson converter uses different class names. The concepts remain identical, but **verify imports, constructors, and `ObjectMapper`/type-mapper settings for your version** before migrating code. Specifically, never wire `RemoteInvocationAwareMessageConverterAdapter` with a JSON converter expecting it to auto-convert `Throwable` into a JSON DTO.

### 7.3. Listener Using `errorHandler` to Return `RpcResponse`

The handler executes business logic while the error handler classifies failures:

```java
// JsonRpcListener.java
package com.example.rpc;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class JsonRpcListener {

    @RabbitListener(
            queues = RpcTopology.JSON_QUEUE,
            containerFactory = "rpcJsonListenerFactory",
            errorHandler = "rpcJsonErrorHandler")
    public RpcResponse handle(RpcRequest request) {
        if (request.requestId() == null || request.requestId().isBlank()) {
            throw new IllegalArgumentException("Missing requestId");
        }
        if (request.amount() < 0) {
            throw new IllegalArgumentException("Negative amount");
        }

        if ("ping".equals(request.operation())) {
            return RpcResponse.success("pong");
        }
        if ("simulate-temporary-failure".equals(request.operation())) {
            throw new IllegalStateException("Temporary backend unavailable");
        }
        throw new IllegalArgumentException("Unsupported operation");
    }
}
```

`errorHandler` is the **Spring bean name**, not an exception class name. Here we do **not** set `returnExceptions="true"`: business errors are meant to become a JSON DTO, not a Java-serialized `RemoteInvocationResult`.

```java
// JsonRpcErrorHandling.java
package com.example.rpc;

import org.springframework.amqp.rabbit.listener.api.RabbitListenerErrorHandler;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class JsonRpcErrorHandling {

    @Bean("rpcJsonErrorHandler")
    RabbitListenerErrorHandler rpcJsonErrorHandler() {
        // Spring AMQP 3.2.x: handleError(raw, channel, converted, failure).
        return (raw, channel, converted, failure) -> {
            Throwable cause = failure;
            while (cause != null) {
                if (cause instanceof IllegalArgumentException) {
                    return RpcResponse.invalid(
                            "Invalid request data or operation");
                }
                if (cause instanceof
                        org.springframework.amqp.support.converter.MessageConversionException
                        || cause instanceof
                        org.springframework.messaging.converter.MessageConversionException) {
                    return RpcResponse.invalid(
                            "Unable to parse request format");
                }
                cause = cause.getCause();
            }

            // Do not turn transient infrastructure failures into business replies.
            // Hand the error back to the listener container for DLX/DLQ/retry.
            throw failure;
        };
    }
}
```

**Why can `converted` be `null` in the error handler?** Per Spring AMQP, since version 2.2.18, when conversion failures reach the annotated listener error handler layer, the `org.springframework.messaging.Message<?>` argument may be `null`. This lets the app return an error code for unconvertible requests. However, if failure occurs **earlier** at the protocol/adapter layer or the reply cannot be published, there is no guarantee the caller always receives an error DTO.

Never log `raw.getBody()` verbatim in the error handler: invalid payloads may carry sensitive data or corrupt bytes. This example catches two common client-side errors and returns a safe message. Other errors are rethrown for container handling. On the JSON queue, `setDefaultRequeueRejected(false)` pairs with the DLX/DLQ declared in `RpcTopology`: transiently failing requests enter an investigative queue instead of requeueing infinitely. **This is an illustrative policy; production may require bounded retries with backoff before moving to the DLQ.**

### 7.4. Caller Receives Response and Inspects Code Instead of Catching Remote Exceptions

```java
// JsonRpcCaller.java
package com.example.rpc;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class JsonRpcCaller {
    private final RabbitTemplate jsonRpcTemplate;

    public JsonRpcCaller(
            @Qualifier("jsonRpcTemplate") RabbitTemplate jsonRpcTemplate) {
        this.jsonRpcTemplate = jsonRpcTemplate;
    }

    public RpcResponse invoke(RpcRequest request) {
        Object reply = jsonRpcTemplate.convertSendAndReceive(
                RpcTopology.EXCHANGE,
                RpcTopology.JSON_KEY,
                request);

        if (reply == null) {
            // Unknown whether the server processed or committed business changes.
            throw new IllegalStateException("RPC reply timed out");
        }
        if (!(reply instanceof RpcResponse response)) {
            throw new IllegalStateException(
                    "Unexpected reply type: " + reply.getClass().getName());
        }
        return response;
    }
}
```

When both sides share matching DTOs/converters and compatible type mappings, expected outcomes are:

| Request | Listener / errorHandler | Caller Receives |
|---|---|---|
| `new RpcRequest("req-01", "ping", 1)` | Returns `RpcResponse.success("pong")`. | `ok=true`, `code="OK"`. |
| `new RpcRequest("req-02", "ping", -1)` | Throws `IllegalArgumentException`; error handler returns error DTO. | `ok=false`, `code="INVALID_REQUEST"`. |
| `new RpcRequest("req-03", "simulate-temporary-failure", 1)` | Throws `IllegalStateException`; error handler rethrows to container. | May hit `replyTimeout`; request may be rejected to DLQ. |
| Invalid JSON request | Converter may throw before method; error handler may be called with `converted=null`. | May receive `INVALID_REQUEST` **if** error reaches error handler and reply succeeds; not guaranteed for all protocol errors. |

The `instanceof RpcResponse` check relies on the JSON converter deserializing replies into the typed DTO. Across distinct classpaths/languages, configure safe type mapping or use `convertSendAndReceiveAsType(...)` with `SmartMessageConverter` and `ParameterizedTypeReference<RpcResponse>` where appropriate. If the converter returns a `Map`, a cast failure reflects a **type mapping** issue, not the listener "failing to send a reply."

**Separate error DTOs from DLQs:** when `RpcResponse.invalid(...)` is returned by the error handler, the request has a **contractual reply** and is typically ACKed once the container sends the reply. When `IllegalStateException` is rethrown, no error DTO is sent, and the container coordinates failure handling per policy—routing to the DLQ in this example for later operational handling.

## 8. `RabbitListenerErrorHandler` Is Not the Container `ErrorHandler`

Spring AMQP has **at least two error-handling layers**:

| Layer | Typical API | Which Errors Does It Receive? | Can It Produce a Reply? |
|---|---|---|---|
| **Annotation listener** | `@RabbitListener(errorHandler = "...")` with `RabbitListenerErrorHandler` | Exceptions during listener method invocation and certain conversion failures at the method adapter layer. | **Yes**, by returning an object to the normal reply pipeline. |
| **Listener container** | `ErrorHandler`, commonly `ConditionalRejectingErrorHandler` | Errors escaping to the container, including unhandled exceptions, fatal conversion errors, and pre-method invocation failures. | Does not natively carry a business-reply contract. |
| **Publisher / RPC caller** | `RabbitTemplate`, reply converter, `replyTimeout`, publisher returns/confirms | Publish errors, missing replies, malformed replies, or properly returned remote errors. | Acts as the result consumer; does not control server ACKs. |

### 8.1. Two Converters Can Fail at Two Different Times

```mermaid
flowchart TB
    REQ["Request bytes + properties"] --> CONV1{"Inbound convert?"}
    CONV1 -->|"Fails at listener adapter"| EH["RabbitListenerErrorHandler<br/>converted may be null"]
    CONV1 -->|"Succeeds"| METHOD["@RabbitListener method"]
    METHOD -->|"Throws error"| EH
    METHOD -->|"Returns result"| CONV2["Outbound reply convert"]
    EH -->|"Returns RpcResponse"| CONV2
    EH -->|"Rethrows exception"| CONT["Container error handling<br/>retry / reject / requeue / DLX"]
    CONV2 -->|"Succeeds"| REPLY["Publish reply to replyTo"]
    CONV2 -->|"Fails"| FAIL["No valid reply<br/>caller may time out"]
```

Since Spring AMQP **2.2.18**, certain conversion errors are forwarded to `RabbitListenerErrorHandler` with the converted Spring Messaging message argument **set to `null`**. Never write an error handler assuming `converted.getHeaders()` is always non-null; that causes a `NullPointerException` right inside the error-handling path.

Examples comparing conversion errors vs. business errors:

| Error | Where Does It Occur? | Did Business Handler Run? |
|---|---|---|
| Non-JSON bytes with `contentType=application/json` | Listener JSON converter | **No**; may reach annotation error handler with `converted=null` if caught at that layer. |
| JSON DTO missing/wrong types failing deserialization | Converter/type mapper | Usually **no**. |
| `@Valid` fails when validator configured | Method validation/binding step | Method may **not have run**; may be handled by adapter/handler. |
| `throw new IllegalArgumentException(...)` in service | Business method | **Ran**; exception can reach annotation error handler. |
| Serializing `RpcResponse` to JSON fails | Outbound reply converter | Method may have **run/committed**, yet reply could not be sent. |
| Caller cannot deserialize reply | `RabbitTemplate` reply converter | Server may have sent reply cleanly; caller still raises an error. |

### 8.2. `ConditionalRejectingErrorHandler` and "Poison Messages"

`ConditionalRejectingErrorHandler` is Spring AMQP's standard container-level error handler. For errors classified as fatal—such as `MessageConversionException`, `MethodArgumentNotValidException`, or mismatched data types—it can **reject without requeueing** to prevent malformed messages from clogging the queue. Exact error lists and defaults depend on version and `FatalExceptionStrategy`.

This matters because `defaultRequeueRejected=true` does not mean **every failure** must requeue: fatal exception handling overrides it to break poison-message loops. Conversely, once an annotation-level error handler returns an error DTO and considers the failure handled, the container error path may never receive an exception to trigger fatal rejection.

If the queue has a DLX, a message rejected without requeue can go to a DLQ for inspection. Never assume JSON failures **both** return a reply **and** land in a DLQ: those are two paths with distinct semantics. If the system requires **both a caller error notice and a durable audit record**, design that explicitly—such as writing audit/outbox entries inside a transaction or emitting a confirmed, idempotent error event.

### 8.3. Returning from Error Handler Does Not Mean Business Work Was Rolled Back

Suppose a listener calls an external API and then throws `IllegalArgumentException`, and the error handler returns `RpcResponse.invalid(...)`. The caller receives a structured business error, yet side effects before the exception **may already have happened**. Likewise, when the container ACKs a request after sending a reply, that does not prove the DB transaction and reply publish formed an atomic distributed transaction.

Therefore:

- Validate requests **before** performing critical side effects.
- For operations that may be retried, use a stable `requestId`/`eventId` and an idempotency store.
- Only return a "not executed" error code when you are sure no business action ran; if state is uncertain, expose an explicit `UNKNOWN` status/code.
- Never use `returnExceptions` to mask transaction rollbacks or infrastructure errors that callers must handle through other workflows.

## 9. `replyTo`, `@SendTo`, and Direct Reply-To

When a caller uses `RabbitTemplate.convertSendAndReceive(...)`, Spring normally prepares `replyTo`/correlation automatically to receive replies. A listener returning a value sends the reply to that `replyTo` address. Consequently, the two earlier examples **did not need** to declare a reply queue or add `@SendTo`.

If an application needs a **default** reply destination when requests **omit `replyTo`**, you can use `@SendTo`:

```java
@RabbitListener(queues = "rpc.demo.java.q")
@SendTo("rpc.demo.explicit.replies.q")
public String handle(String input) {
    return "OK:" + input;
}
```

**This is an alternative syntax example—do not run it concurrently with the Java listener from section 5.** Queue `rpc.demo.explicit.replies.q` must exist for replies to route via the default exchange. In annotated listeners, `@SendTo` applies **when the request lacks a `replyToAddress`**; it does not override the dynamic reply address set by the caller's `RabbitTemplate`.

### 9.1. Direct Reply-To Is Not an Ordinary Application Queue

When RabbitMQ supports `amq.rabbitmq.reply-to`, `RabbitTemplate` typically uses **direct reply-to** instead of creating a fixed reply queue per RPC. Spring manages this automatically; do not declare a `Queue("amq.rabbitmq.reply-to")` bean or attach a `@RabbitListener` to that name in RPC callers.

If you configure a **fixed reply queue** yourself, you must wire a reply listener container and ensure correlation/instance isolation. Multiple caller instances sharing one fixed reply queue can **compete** for replies and steal each other's responses if misconfigured. Choose a fixed reply queue only for concrete requirements, not to "enable" exception replies.

### 9.2. Caller Timeouts Are Outside `errorHandler`'s Control

`RabbitTemplate` defaults to a `replyTimeout` of about **5 seconds** (adjustable via `setReplyTimeout(...)` or configuration). If no reply arrives before the deadline, `convertSendAndReceive(...)` usually returns `null`. Distinguish this from:

- `AmqpRemoteException`: caller **received and decoded** a reply carrying a remote exception.
- `AmqpMessageReturnedException`: request was returned by the broker as unroutable under `mandatory`/publisher returns.
- `MessageConversionException` on caller: reply arrived, but the converter **could not parse it**.
- `AmqpException` from transport: connection, channel, or publish failure.

Do not set a massive `replyTimeout` to mask converter failures. Monitor latency, readiness, queue backlogs, reply publish errors, and caller-side conversion; long timeouts merely tie up caller resources longer.

### 9.3. Late Replies and Correlation

If the server takes longer than the timeout, the caller may have stopped waiting by the time the reply arrives. Spring's `RabbitTemplate` uses correlation to match replies to requests, yet a **late reply cannot turn back time** or undo an earlier failure view. If the caller retries with a fresh request ID, the server could execute the same business action twice; preserve a stable `requestId` or check status before retrying.

With fixed reply queues, correlation metadata becomes even more critical; never share a fixed reply queue config across multiple instances without following Spring AMQP's exact guidance. Direct reply-to simplifies reply consumer lifecycles, while offering **no** at-least-once or durable reply guarantees.

## 10. Publisher Return Is a Routing Error, Not a Listener Return Exception

In request–reply, a caller may publish a request to an **exchange with no matching binding**. In that case the listener **never ran**; there is no business exception for `returnExceptions` or `RabbitListenerErrorHandler` to turn into a reply.

With publisher returns enabled and `mandatory=true` on the RPC template, Spring can throw `AmqpMessageReturnedException` when a request cannot be routed. On a request–reply `RabbitTemplate`, avoid registering an arbitrary `ReturnsCallback` on the same template if internal RPC mechanics rely on managing returns to report synchronous errors.

```yaml
# Addition to application.yml for test environments
spring:
  rabbitmq:
    publisher-returns: true
```

On a manually constructed template in our example, you can call:

```java
jsonRpcTemplate.setMandatory(true);
// Run after the connection factory enables publisher returns.
```

Caller-side differentiation example:

```java
import org.springframework.amqp.AmqpRemoteException;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.core.AmqpMessageReturnedException;

// Illustrative error-classification snippet; use the matching RPC template:
try {
    Object reply = rpcTemplate.convertSendAndReceive(
            "rpc.demo.events", "rpc.missing.binding", "ping");
    if (reply == null) {
        System.out.println("No reply; outcome unknown");
    }
} catch (AmqpMessageReturnedException unroutable) {
    System.err.println("Request could not be routed");
} catch (AmqpRemoteException remoteFailure) {
    System.err.println("Received a serialized remote exception");
}
```

This snippet is a **scenario pattern**, not a standalone class; `rpcTemplate` must point to the configured template with returns enabled. Verify the exact `AmqpMessageReturnedException` import for your Spring AMQP version. When an exchange does not exist, the broker may close the channel with `NOT_FOUND`—which **differs** from an existing exchange returning an unbound request with `NO_ROUTE`.

**A publisher confirm ACK does not mean the listener processed the request.** It confirms broker acceptance of the publish, not the RPC reply, does not replace reply timeouts, and does not send business exceptions back to the caller.

## 11. Complete Error Decision Matrix for Request–Reply

Never handle every failure with a single `catch (Exception) { retry(); }` branch. Scenarios carry distinct meanings:

| Scenario | How Caller Should Classify | Immediately Resend? | Notes |
|---|---|---|---|
| `RpcResponse(ok=true)` | Success per contract | No | May still validate reply payload fields. |
| `RpcResponse(ok=false, code=INVALID_REQUEST)` | **Permanent** input business error | **No**, unless request changes | Never infinitely resend identical invalid requests. |
| `RpcResponse(ok=false, code=NOT_FOUND)` | Domain business error | Depends on contract | Do not confuse with RabbitMQ `NOT_FOUND` for a missing exchange. |
| `AmqpRemoteException` | Serialized Java error received from server | Depends on normalized error type | Never expose exception class/stack trace as a public contract. |
| `AmqpMessageReturnedException` | Unroutable request publish | **No** until topology is fixed | Check exchange, routing key, binding, and virtual host. |
| `null` reply due to timeout | **Unknown state** | Only with idempotency/reconciliation | Server may have committed while reply was lost. |
| JSON reply conversion failure | Reply received but **unreadable by caller** | Do not retry blindly | Fix schema, type mapping, or converter. |
| Channel/connection failure | Transport failure; publish outcome uncertain | Controlled retry | Distinguish whether broker received it and keep `requestId`. |
| Server throws transient error and message goes to DLQ | Request had no reply; needs operations | Depends on workflow | Prevent caller retries from duplicating work already sitting in the DLQ. |

A **JSON error contract** can include fields such as `requestId`, `retryable`, `timestamp`, and `details` (sanitized validation field errors). Avoid letting every service invent arbitrary error code names. Define stable enum/string codes, document versioning, cap retries, and enforce idempotency rules.

## 12. Trade-Offs of Turning Exceptions into Responses

Returning errors to callers surfaces input errors immediately, yet alters queue-processing semantics:

```mermaid
flowchart TB
    REQ["Request enters queue"] --> L["Listener"]
    L -->|"Business error"| EH["RabbitListenerErrorHandler"]
    EH -->|"Returns RpcResponse(ok=false)"| CONV["Convert and publish reply"]
    CONV -->|"Succeeds"| ACK["Container ACKs request per policy"]
    EH -->|"Throws exception"| RETRY["Container handles exception"]
    RETRY -->|"Retry/requeue"| REQ
    RETRY -->|"Reject requeue=false"| DLX["DLX / DLQ if configured"]
```

Key considerations:

1. **Validation errors:** should not requeue; returning `INVALID_REQUEST` lets callers fix input. The consumer can ACK the request since a terminal outcome was produced.
2. **Transient external service failures:** either retry boundedly or return `SERVICE_UNAVAILABLE` with a `retryable` flag per design. If you return an error reply and ACK, **the message leaves the queue**; retry responsibility shifts to the caller/workflow.
3. **Errors where DB commit status is uncertain:** never claim "definitely failed" if side effects could have occurred. Use an `UNKNOWN` status or query transaction state by request ID.
4. **Missing `replyTo`:** the error handler can return an object, yet without a valid reply path the caller receives nothing; `@SendTo` acts only as an explicit fallback.
5. **Reply publish failure:** errors may enter container error handling; never assume the request will always reprocess safely. Inspect ACK mode, transactions, and listener/reply settings.
6. **High-durability reply outcomes:** direct reply-to is optimized for RPC, not as a durable business event store. If callers must recover across restarts, persist job state separately and expose async event/status APIs.

### 12.1. Choosing Synchronous vs. Asynchronous Deliberately

RabbitMQ request–reply is still RPC: callers couple to consumer latency and availability. If work takes minutes, a better pattern is:

```text
Caller  →  publish command(requestId)
       ←  accepted/requestId (fast)

Worker  →  processes asynchronously
        →  emits Completed/Failed event or updates status store

Caller  →  queries status by requestId or subscribes to completion event
```

For long-running jobs, this avoids holding threads/connection resources waiting for replies and clarifies state after timeouts. Request–reply suits fast, time-bounded operations with crisp error contracts; not every RabbitMQ task should be RPC.

## 13. Common Converter Pitfalls When Switching to JSON

| Symptom | Common Cause | Resolution |
|---|---|---|
| Caller gets `byte[]` or `Map` instead of `RpcResponse` | Converters mismatched, missing type headers, or reply type mapping | Align JSON converters, explicit type mappings, and trusted DTOs. |
| Server logs `MessageConversionException` before method runs | Corrupt bytes, wrong content type/encoding, untrusted type header, or incompatible DTO | Safely check raw content type, schema/version, and factory converter. |
| `returnExceptions=true` works with Simple but fails with Jackson | `Throwable` / `RemoteInvocationResult` is not a suitable JSON DTO | Use `RabbitListenerErrorHandler` returning `RpcResponse` instead of serializing exceptions. |
| Caller cannot decode `RemoteInvocationResult` | Java deserialization blocked by allowlist, missing classpath class, or version skew | Avoid JDK serialization; if unavoidable, allowlist trusted classes and test both ends. |
| Error handler throws `NullPointerException` | Handler code assumed `converted` is always non-null, even on request conversion failures | Null-check `converted` and read raw `MessageProperties` cautiously for correlation. |
| Reply lacks expected data despite valid listener return | Outbound converter differs from inbound converter, reply serialization failed, or wrong `replyTo` | Check factory, converters, reply logs, correlation, and reply destination. |
| `RpcResponse` sent yet caller still times out | Late reply, correlation mismatch, caller disconnected, or reply converter/queue issue | Measure timings, check direct reply-to/fixed reply queue, and inspect both-side logs. |
| JSON mapping breaks after deploy | Renamed DTO fields, enum/constructor changes, or altered type-mapper rules | Use schema evolution, contract tests, versioning, and safe deserialization config. |
| Exception object exposes internal details | Sending raw `Throwable` or exposing `exception.getMessage()` publicly | Return fixed error codes, sanitized messages, and keep details in access-controlled logs. |
| Error reply treated as successful business action | Caller checked only "reply non-null" without checking `ok/code` | Callers must evaluate `RpcResponse.ok` and `code` per contract. |

### 13.1. A Converter Error Can Happen **After** DB Commit

This scenario is especially dangerous:

```text
Caller publishes request(requestId=req-100)
→ Listener receives DTO and updates DB
→ DB COMMIT
→ Listener returns complex Java object
→ Reply MessageConverter throws serialization error
→ Caller hits replyTimeout
→ Caller retries request(req-100)
```

Without idempotency, the exact same business operation can run **twice**. Whether returning Java exceptions or JSON DTOs, protect transactions against redeliveries/retries. A sound side-effect design:

```sql
-- Example: using request_id as an idempotency key inside the DB transaction.
CREATE TABLE rpc_processed_requests (
    request_id VARCHAR(128) PRIMARY KEY,
    operation VARCHAR(80) NOT NULL,
    response_code VARCHAR(64) NOT NULL,
    response_payload TEXT
);
```

Illustrative workflow: in the same transaction as data mutations, store `request_id` + final status/response; when a duplicate request with the same ID arrives, **return the stored outcome** instead of re-executing side effects. Protect concurrency with unique constraints and proper transaction isolation/locking, not an in-memory `containsKey` check.

## 14. Observability, Security, and Operational Criteria

An RPC system over RabbitMQ must observe the **request path**, **reply path**, and **error-handling path**:

| Metric / Log | Question Answered |
|---|---|
| Request publish count, publish confirms, and returns | Were requests rejected by the broker or unable to reach a queue? |
| RPC reply latency (P50/P95/P99) | Is the server slow or is the reply path degraded? |
| Reply timeout count | How many requests missed their reply deadline? |
| `INVALID_REQUEST` and business error codes | Which caller keeps sending contract-invalid payloads? |
| Inbound/outbound conversion failures | Are failures happening reading requests, serializing responses, or deserializing replies? |
| Container rejects/requeues and DLQ depth | Where are exceptions not turned into replies ending up? |
| Consumer count, `messages_ready`, `messages_unacknowledged` | Are listeners active and keeping up with backlog? |
| `requestId`, `correlationId`, trace ID | Can you correlate a request with its reply, retries, and logs on both sides? |

In the RabbitMQ Management UI, inspect **Connections/Channels**, `rpc.demo.json.q`, and `rpc.demo.failed.q`. Growing error-queue depth signals transport/backend failures, while rising `RpcResponse(ok=false)` counts will not necessarily grow the DLQ because the error handler resolves and ACKs those requests.

In multi-tenant or multi-publisher systems, **never treat `originService`/`tenantId` headers as authentication**. Enforce publish permissions at the broker/vhost level and business authorization in services; never let clients control type mappers to deserialize arbitrary classes. When logging exceptions, scrub tokens, secrets, SQL connection strings, and personal data.

### 14.1. Checklist Before Enabling Java Exception Replies

- Both client and server run Java with compatible classpaths/versions.
- Only trusted publishers access the queue and connections enforce access controls.
- JDK deserialization uses an explicit allowlist; trust-all is never enabled.
- Error messages/stack traces never leak sensitive data.
- Tests cover reply timeouts, serialize/deserialize errors, broker disconnects, and duplicate requests.
- A migration plan to JSON error DTOs exists if polyglot or independently versioned clients are ever needed.

If any item fails, **prefer JSON error DTOs** and never send raw `Throwable` objects over the broker.

## 15. Step-by-Step Exercises

**Exercise 1 — Proving listener errors do not automatically become replies.** Use `rpc.demo.java.q`, but temporarily **remove `returnExceptions="true"`** from the Java listener in section 5. Send `"invalid:123"` via `convertSendAndReceive(...)` with a short timeout on a test broker. Observe server exceptions, queue/requeue state, and the caller's return value. Explain why the caller does not automatically receive `IllegalArgumentException`.

**Exercise 2 — Testing `returnExceptions` in a trusted Java setup.** Enable `returnExceptions="true"` on `JavaExceptionRpcListener`. Use `RemoteInvocationAwareMessageConverterAdapter` on the caller. Only in an isolated test environment, configure a deserialization allowlist **for permitted classes** and ensure client/server share matching library versions. Send valid and invalid requests; distinguish `AmqpRemoteException` from timeout `null`. Never enable trust-all.

**Exercise 3 — Switching from Java exceptions to JSON error DTOs.** Use `JsonRpcConfig`, `JsonRpcListener`, and `JsonRpcErrorHandling` from section 7. Send `new RpcRequest("req-01","ping",1)` and `new RpcRequest("req-02","ping",-1)`. Inspect the `RpcResponse` replies, confirm no Java exception class appears in JSON, and ensure the caller checks `ok/code`.

**Exercise 4 — Request conversion failure.** Use a test publisher to send non-JSON bytes with `contentType=application/json` to `rpc.demo.json.q`. Verify `handle(RpcRequest)` is not invoked and check whether the annotation error handler receives `converted=null`. If sending the reply fails, contrast that with errors hitting container `ConditionalRejectingErrorHandler`; do not assume every bad byte sequence becomes a response.

**Exercise 5 — Backend errors going to DLQ instead of returning `INVALID_REQUEST`.** Send `new RpcRequest("req-03","simulate-temporary-failure",1)`. The error handler must rethrow instead of faking a validation error. With no-requeue and DLX/DLQ configured in the demo, inspect `rpc.demo.failed.q`. Observe that the caller may time out; explain why this is an **operational policy**, not an ideal error contract for every RPC.

**Exercise 6 — Testing both converter directions.** In a test environment, intentionally configure the caller with Simple converter and the server with Jackson converter, then send `RpcRequest`. Record whether the failure happens during request serialization, inbound conversion, outbound conversion, or reply deserialization. Restore matching converters and prove it works. Never alter a live production queue with data to test.

**Exercise 7 — Routing errors are not listener exceptions.** Enable `publisher-returns` on the connection factory and `mandatory=true` on the RPC template, then send a request with routing key `rpc.not.bound` to `rpc.demo.events`. Observe `AmqpMessageReturnedException` (under configured return handling) versus `AmqpRemoteException` and `RpcResponse.invalid(...)`. Fix the binding/routing key rather than retrying the same mistake forever.

**Exercise 8 — Reply timeout after DB commit.** Simulate the server committing a transaction successfully while delaying the reply past the timeout. The caller sees a timeout and retries with the **same `requestId`**. Use a unique constraint/transaction to return the stored result without executing DB changes a second time. Explain why timeouts do not imply business failure.

**Exercise 9 — Missing `replyTo` and `@SendTo`.** Send a one-way `convertAndSend` message to a test queue whose listener returns a value without `replyTo`. Observe reply-related logs/behavior. Use a separate test listener with `@SendTo` pointing to an existing reply queue and compare; never place two competing listeners on the same queue.

**Exercise 10 — Fixed reply queues and correlation.** On a test broker, configure a template with a dedicated fixed reply queue and matching reply listener container. Send concurrent requests and verify correlation. Never share a fixed reply queue between competing caller instances. Switch back to direct reply-to to compare deployment complexity.

## 16. Self-Assessment Questions

1. **Does a `@RabbitListener` throwing an exception automatically return that exception to the caller?** No. By default, errors pass down to the listener container, and the caller may hit `replyTimeout`.
2. **Which `@RabbitListener` attribute enables returning exceptions to the sender?** `returnExceptions = "true"`.
3. **What type does Spring wrap the server exception in before sending?** `RemoteInvocationResult`.
4. **Which converter/adapter lets the caller rethrow remote errors as Java exceptions?** `RemoteInvocationAwareMessageConverterAdapter`, with compatible delegate/serialization.
5. **Which exception type does the caller normally catch upon successful unwrapping?** `AmqpRemoteException`.
6. **Why shouldn't `returnExceptions=true` be used directly with a JSON converter?** `Throwable` and `RemoteInvocationResult` are not portable/safe JSON error DTOs; they usually require Java serialization.
7. **Is it safe to enable trust-all Java deserialization just to receive remote exceptions?** No. Use an explicit allowlist in trusted environments; prefer JSON error DTOs.
8. **What can `RabbitListenerErrorHandler` return?** Either a normal result for Spring to send as a reply, or rethrow an exception for container handling.
9. **When the error handler returns `RpcResponse(ok=false)`, does the request go to the DLQ?** No. It is usually treated as handled and the container ACKs; build explicit auditing if failed payloads must be saved.
10. **Is `converted` inside the error handler always non-null?** No. For conversion failures before the method, in supported Spring AMQP versions, that argument can be `null`.
11. **What can a JSON error occurring after DB commit cause?** The reply fails or the caller hits a conversion error and retries, applying business effects twice without idempotency.
12. **Does `@SendTo` override a caller-provided `replyTo`?** Not on the standard path. It serves as a fallback reply destination when requests omit `replyToAddress`.
13. **Does `convertSendAndReceive(...)` returning `null` prove the request was never processed?** No. It only tells you the caller received no reply before the deadline.
14. **How do publisher returns differ from remote exceptions?** Returns are routing failures before reaching any listener; remote exceptions are listener failures sent back via the reply mechanism.
15. **Why must fixed reply queues be configured carefully across multiple replicas?** Instances can compete for replies; correlation and reply listeners must be isolated properly to prevent stealing responses.
16. **Should DB timeout errors always be converted to `INVALID_REQUEST`?** No. Preserve transient vs. permanent classification, retry/DLQ/status tracking, and idempotency policies.
17. **Does Spring AUTO ACK mean broker no-ack?** No. The container ACKs after successful handling; when returning an error DTO, the request may be ACKed because the failure was handled.
18. **What matters more than server exception class names when designing public RPCs?** Stable error codes, crisp JSON contracts, safe public messages, bounded timeouts/retries, and idempotency.

## 17. Summary of Design Choices

| Goal | Preferred Approach |
|---|---|
| Return valid business result | Listener returns a DTO with explicit schema/versioning. |
| Return validation or business-rule errors to caller | `RabbitListenerErrorHandler` (or intentional service logic) returns an **error DTO** with `ok/code/message`. |
| Handle transient backend failures | Bounded retries, backoff, DLQ/status workflows, and timeout tracking; do not fake client input errors. |
| Legacy Java integration requiring `Throwable` | Consider `returnExceptions=true` + `RemoteInvocationAwareMessageConverterAdapter` only on controlled Java–Java paths with safe deserialization. |
| Polyglot communication | JSON/Avro/Protobuf and stable error envelopes; no Java serialization. |
| When requests fail routing | Mandatory/returns, fix exchange/binding; do not expect `RabbitListenerErrorHandler` to run. |
| When caller times out after side effects | Idempotency by `requestId`, persisted state/results, or transactional outbox/inbox. |
| Long-running work | Asynchronous command + completion status/events instead of holding reply waits too long. |

**Key takeaway:** Distinguish three distinct paths. **(1)** Listener throws by default → container handles it and the caller may time out. **(2)** `returnExceptions="true"` → Spring attempts to send `RemoteInvocationResult`; callers receive `AmqpRemoteException` only when converters and Java deserialization align. **(3)** `RabbitListenerErrorHandler` returns a **JSON error DTO** → caller gets a structured business response; the request is usually treated as handled rather than entering a DLQ. The third option fits cross-service RPC best, while still requiring careful handling of converter failures, reply timeouts, retries, correlation, and idempotency.

### References

- Spring AMQP — [Handling Exceptions in @RabbitListener](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/error-handling.html).
- Spring AMQP — [Request/Reply Messaging](https://docs.spring.io/spring-amqp/reference/amqp/request-reply.html).
- Spring AMQP — [Reply Management and @SendTo](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/reply.html).
- Spring AMQP — [Message Converters and Java Deserialization](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html).
- Spring AMQP — [Listener Container Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html).
- Spring AMQP — [Asynchronous @RabbitListener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html).
- Spring AMQP Javadoc — [RemoteInvocationAwareMessageConverterAdapter](https://docs.spring.io/spring-amqp/docs/3.2.8/api/org/springframework/amqp/support/converter/RemoteInvocationAwareMessageConverterAdapter.html).
- Spring AMQP Javadoc — [RabbitListenerErrorHandler](https://docs.spring.io/spring-amqp/docs/3.2.5/api/org/springframework/amqp/rabbit/listener/api/RabbitListenerErrorHandler.html).
- RabbitMQ — [Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms).
