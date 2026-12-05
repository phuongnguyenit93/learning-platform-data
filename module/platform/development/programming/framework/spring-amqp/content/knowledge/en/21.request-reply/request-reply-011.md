# `convertSendAndReceiveAsType()` for Complex Reply Types

In an asynchronous architecture with **RabbitMQ and Spring AMQP**, most messages can be handled in a fire-and-forget manner. Sometimes, however, one component must send a request and **wait for a reply** from another service. Spring AMQP supports this *request–reply* pattern via `RabbitTemplate` and `@RabbitListener`.

For simple responses like `String` or a single non-generic DTO, `convertSendAndReceive()` may suffice. For responses with **nested generics**, such as `Reply<PageResult<OrderView>>`, `List<OrderView>`, or `Map<String, List<OrderView>>`, you need to supply complete type information to the message converter. The **`convertSendAndReceiveAsType()` method paired with `ParameterizedTypeReference<T>`** solves this problem.

This lesson belongs to the **Request and Reply** chapter of the **SPRING_AMQP** module. Alongside type conversion, we will trace the request path, configure exchange–queue–binding, read results accurately, handle timeouts, and identify the reliability boundaries of RPC over a message broker.

## 1. Objectives

After this lesson, you will be able to:

- Distinguish `convertSendAndReceive()` from `convertSendAndReceiveAsType()` when replies contain generics.
- Declare `ParameterizedTypeReference<Reply<PageResult<OrderView>>>` properly.
- Configure a JSON `MessageConverter` supporting type-aware conversion for `RabbitTemplate` and `@RabbitListener`.
- Send a request to an exchange/routing key and receive a reply converted to the exact Java type without unsafe casts.
- Distinguish business error replies, message conversion errors, and cases where no reply arrives before timeout.
- Design DTOs, timeouts, routing, and observability for safe request–reply flows.

## 2. How Does Request–Reply Work?

The application invokes what looks like a Java method, yet the actual processor is a RabbitMQ consumer. Fundamentally, there are still **two separate messages**: a request sent to a processing queue and a reply sent back to where the caller is waiting.

~~~mermaid
sequenceDiagram
    participant C as Client / RabbitTemplate
    participant X as Request exchange
    participant Q as orders.search.queue
    participant S as @RabbitListener
    participant R as Reply destination

    C->>X: publish SearchOrdersRequest
    X->>Q: route via orders.search
    Q->>S: deliver request
    Note over C,S: Request carries reply-to and correlation information
    S->>R: publish Reply<PageResult<OrderView>>
    R-->>C: matched to waiting request
    C->>C: JSON -> declared generic type
~~~

Normally `RabbitTemplate` manages **reply-to** and **correlation** metadata for synchronous calls. When the broker supports it, Spring AMQP can use RabbitMQ's *direct reply-to* mechanism, so a basic example does not need a fixed reply queue. A `@RabbitListener` method returning a value has its return value converted into a reply by the listener adapter and sent using the metadata attached to the request.

**Important distinction:** request–reply is a **synchronous call from the calling thread's perspective**. Even though a broker sits underneath, the thread calling `convertSendAndReceiveAsType()` still waits until a reply arrives or the timeout expires. If an immediate result is not needed, publishing an event and processing asynchronously is usually a better fit.

### 2.1. Path of a Call

1. `RabbitTemplate` uses a converter to serialize the request object into a RabbitMQ message.
2. The request is published to an **exchange** with a **routing key**; the binding routes the message into the consumer's queue.
3. The listener receives the request and runs business logic.
4. The listener's return value is converted into a reply message; the framework uses reply-to/correlation metadata to send it back to the corresponding client.
5. `RabbitTemplate` receives the reply and uses a generic-aware converter with `ParameterizedTypeReference<T>` to construct an object of type `T`.

The crux of this lesson lies in **step 5**: a JSON message does not inherently carry full Java type structure such as `Reply<PageResult<OrderView>>` in a safe, consistent way across all cases.

## 3. Why Is `convertSendAndReceive()` Insufficient for Generics?

Suppose the JSON reply has this structure:

~~~json
{
  "success": true,
  "data": {
    "items": [
      {
        "orderId": "ORD-101",
        "total": 149000,
        "status": "PAID"
      }
    ],
    "page": 0,
    "size": 20,
    "totalElements": 1
  },
  "error": null
}
~~~

We want the Java representation to be:

~~~java
Reply<PageResult<OrderView>>
~~~

If you call:

~~~java
Object reply = rabbitTemplate.convertSendAndReceive(
        "orders.rpc.exchange",
        "orders.search",
        request);
~~~

the static return type is only `Object`. Depending on the converter, type headers in the message, and deserialization settings, the returned value might be a DTO, a `Map`, or an object whose generic parts were decoded as `LinkedHashMap`. Casting as shown below does not guarantee the elements inside `data.items` are actually `OrderView`:

~~~java
@SuppressWarnings("unchecked")
Reply<PageResult<OrderView>> typed =
        (Reply<PageResult<OrderView>>) reply; // Does not prove nested types
~~~

The reason is Java **type erasure**: at runtime, `Reply<PageResult<OrderView>>` cannot be fully represented by a raw `Class<Reply>`. A reference like `Reply.class` lacks type information for both `PageResult` and `OrderView`.

Spring provides `ParameterizedTypeReference<T>` to capture a generic type descriptor, including nested type arguments:

~~~java
import org.springframework.core.ParameterizedTypeReference;

ParameterizedTypeReference<Reply<PageResult<OrderView>>> replyType =
        new ParameterizedTypeReference<>() {};
~~~

The braces `{}` create an **anonymous subclass**, retaining the concrete type information in the anonymous class definition. The same `replyType` instance can be reused across multiple RPC calls sharing that data contract.

> **Note:** `ParameterizedTypeReference` tells the **receiving converter** the target type. It does not fix malformed JSON, turn every converter into a JSON converter, prevent lost messages, or guarantee the server actually sent the agreed structure.

## 4. The `convertSendAndReceiveAsType()` API

Common call pattern when specifying an exchange and routing key:

~~~java
T response = rabbitTemplate.convertSendAndReceiveAsType(
        exchange,
        routingKey,
        requestObject,
        parameterizedTypeReference);
~~~

Where:

| Component | Role |
| --- | --- |
| `exchange` | Exchange receiving the request, e.g., `orders.rpc.exchange` |
| `routingKey` | Request routing key, e.g., `orders.search` |
| `requestObject` | Request DTO; converted into a message by the converter |
| `parameterizedTypeReference` | Describes the **complete** reply type expected by the client |
| Return value | `T` after conversion, or `null` if no reply arrives within the timeout |

`RabbitTemplate` also provides overloads for sending with default routing settings or modifying the message before publishing. The ability to convert **according to `ParameterizedTypeReference`** depends on the converter configured on the template; the converter must support type-aware conversion, typically a `SmartMessageConverter` implementation such as Spring AMQP's JSON converter. If the template still uses a default converter that does not support complex reply types, conversion will fail.

## 5. Complete Example: Searching Orders and Receiving `Reply<PageResult<OrderView>>`

This lab uses Java 17+, Spring Boot 3.x, and Spring AMQP 3.x with `Jackson2JsonMessageConverter`. Place the classes in the same package (e.g., `com.example.ordersrpc`). For other Spring AMQP versions, check the Jackson message converter class and API for your project version; the `ParameterizedTypeReference` principle remains unchanged.

### 5.1. Defining the DTO Contract

Instead of returning `Object` or `Map<String, Object>`, define the business reply contract explicitly. The example below uses Java `record` types for concise DTOs:

~~~java
package com.example.ordersrpc;

import java.math.BigDecimal;
import java.util.List;

public final class RpcDtos {

    private RpcDtos() {
    }

    public record SearchOrdersRequest(
            String customerId,
            int page,
            int size
    ) {}

    public record OrderView(
            String orderId,
            BigDecimal total,
            String status
    ) {}

    public record PageResult<T>(
            List<T> items,
            int page,
            int size,
            long totalElements
    ) {}

    public record RpcError(
            String code,
            String message
    ) {}

    public record Reply<T>(
            boolean success,
            T data,
            RpcError error
    ) {}
}
~~~

The target type on the client side is:

~~~java
RpcDtos.Reply<RpcDtos.PageResult<RpcDtos.OrderView>>
~~~

Thanks to `PageResult<T>`, the same reply envelope can also serve `ProductView`, `InvoiceView`, and so on. For each call, however, the client must declare the exact **concrete type** it expects. The API contract should specify required fields, error representation, JSON field names, and compatibility rules when DTOs evolve.

### 5.2. Configuring the Exchange, Queue, Binding, and JSON Converter

~~~java
package com.example.ordersrpc;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class RpcMessagingConfig {

    public static final String EXCHANGE = "orders.rpc.exchange";
    public static final String REQUEST_QUEUE = "orders.search.queue";
    public static final String REQUEST_KEY = "orders.search";

    @Bean
    DirectExchange ordersRpcExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersSearchQueue() {
        return QueueBuilder.durable(REQUEST_QUEUE).build();
    }

    @Bean
    Binding ordersSearchBinding(
            Queue ordersSearchQueue,
            DirectExchange ordersRpcExchange) {
        return BindingBuilder.bind(ordersSearchQueue)
                .to(ordersRpcExchange)
                .with(REQUEST_KEY);
    }

    @Bean
    MessageConverter jsonMessageConverter() {
        return new Jackson2JsonMessageConverter();
    }

    @Bean
    RabbitTemplate rabbitTemplate(
            ConnectionFactory connectionFactory,
            MessageConverter jsonMessageConverter) {
        var template = new RabbitTemplate(connectionFactory);
        template.setMessageConverter(jsonMessageConverter);
        template.setReplyTimeout(5_000); // 5 seconds, in milliseconds
        return template;
    }

    @Bean
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            ConnectionFactory connectionFactory,
            MessageConverter jsonMessageConverter) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(jsonMessageConverter);
        return factory;
    }
}
~~~

To use `convertSendAndReceiveAsType()`, **`RabbitTemplate`'s reply converter must understand the generic type** passed in. `Jackson2JsonMessageConverter` handles JSON and supports type-aware conversion. If one side uses JSON while the other uses Java serialization or a custom converter that ignores this structure, reply conversion will fail or produce an unexpected data shape.

In this example, `setReplyTimeout(5_000)` bounds how long the calling thread waits. This timeout **does not** automatically cancel work already started by the server-side listener.

### 5.3. Listener Receiving the Request and Returning a Generic DTO

~~~java
package com.example.ordersrpc;

import java.math.BigDecimal;
import java.util.List;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderSearchListener {

    @RabbitListener(queues = RpcMessagingConfig.REQUEST_QUEUE)
    public RpcDtos.Reply<RpcDtos.PageResult<RpcDtos.OrderView>> search(
            RpcDtos.SearchOrdersRequest request) {

        if (request.customerId() == null
                || request.customerId().isBlank()
                || request.page() < 0
                || request.size() < 1
                || request.size() > 100) {
            return new RpcDtos.Reply<>(
                    false,
                    null,
                    new RpcDtos.RpcError(
                            "INVALID_REQUEST",
                            "customerId, page, or size is invalid"));
        }

        // Sample data for illustration; in production fetch from service/repository.
        var order = new RpcDtos.OrderView(
                "ORD-101",
                new BigDecimal("149000"),
                "PAID");

        var page = new RpcDtos.PageResult<>(
                List.of(order),
                request.page(),
                request.size(),
                1L);

        return new RpcDtos.Reply<>(true, page, null);
    }
}
~~~

When a `@RabbitListener` returns an object, Spring AMQP's listener adapter serializes the return value into a reply message and sends it to the reply address provided by the caller. You do not need to call `basicPublish` manually for each request under this default request–reply mechanism.

Here we **explicitly return business errors via the `Reply` DTO**. If the listener throws an exception without a mechanism converting it into a matching reply, do not assume the client will receive the Java exception as a `Reply<RpcError>`. Depending on listener and error-handling setup, the client may simply observe a timeout.

### 5.4. Client Calling with `ParameterizedTypeReference`

~~~java
package com.example.ordersrpc;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.stereotype.Service;

@Service
public class OrderSearchClient {

    private static final ParameterizedTypeReference<
            RpcDtos.Reply<RpcDtos.PageResult<RpcDtos.OrderView>>>
            RESPONSE_TYPE = new ParameterizedTypeReference<>() {};

    private final RabbitTemplate rabbitTemplate;

    public OrderSearchClient(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public RpcDtos.PageResult<RpcDtos.OrderView> searchOrders(
            String customerId, int page, int size) {

        var request = new RpcDtos.SearchOrdersRequest(
                customerId, page, size);

        RpcDtos.Reply<RpcDtos.PageResult<RpcDtos.OrderView>> reply =
                rabbitTemplate.convertSendAndReceiveAsType(
                        RpcMessagingConfig.EXCHANGE,
                        RpcMessagingConfig.REQUEST_KEY,
                        request,
                        RESPONSE_TYPE);

        if (reply == null) {
            throw new IllegalStateException(
                    "RPC timeout: did not receive order search reply");
        }

        if (!reply.success()) {
            String code = reply.error() != null
                    ? reply.error().code() : "UNKNOWN_ERROR";
            throw new IllegalArgumentException(
                    "RPC business error: " + code);
        }

        if (reply.data() == null) {
            throw new IllegalStateException(
                    "RPC response missing data field");
        }

        return reply.data();
    }
}
~~~

Now the compiler knows `reply.data()` is `PageResult<OrderView>`, and each element in `reply.data().items()` is expected to be an `OrderView` after the converter deserializes the JSON with the full target type:

~~~java
RpcDtos.PageResult<RpcDtos.OrderView> page =
        orderSearchClient.searchOrders("CUS-001", 0, 20);

for (RpcDtos.OrderView order : page.items()) {
    System.out.println(order.orderId());
    System.out.println(order.total());
}
~~~

No `(OrderView) map.get(...)`, `@SuppressWarnings("unchecked")`, or manual JSON parsing is needed.

## 6. Other Complex Reply Types

`ParameterizedTypeReference` helps whenever the target type contains parameterized types. Common patterns:

| Reply Type | Type Reference Example |
| --- | --- |
| List of DTOs | `new ParameterizedTypeReference<List<OrderView>>() {}` |
| Paginated result | `new ParameterizedTypeReference<PageResult<OrderView>>() {}` |
| Multi-level wrapper | `new ParameterizedTypeReference<Reply<PageResult<OrderView>>>() {}` |
| Map of lists | `new ParameterizedTypeReference<Map<String, List<OrderView>>>() {}` |
| List of wrappers | `new ParameterizedTypeReference<List<Reply<OrderView>>>() {}` |

Example with a map:

~~~java
ParameterizedTypeReference<
        java.util.Map<String, java.util.List<RpcDtos.OrderView>>> type =
        new ParameterizedTypeReference<>() {};

java.util.Map<String, java.util.List<RpcDtos.OrderView>> result =
        rabbitTemplate.convertSendAndReceiveAsType(
                "reports.rpc.exchange",
                "orders.by-status",
                new RpcDtos.SearchOrdersRequest("CUS-001", 0, 20),
                type);
~~~

This snippet only illustrates declaring the type reference; to run it for real, you need the matching exchange, binding, and consumer returning `Map<String, List<OrderView>>`.

**Avoid a common mistake when writing generic helpers:** `new ParameterizedTypeReference<List<T>>() {}` inside a method with an unbound type parameter `T` does not magically turn `T` into `OrderView` at runtime. Create the type reference where **the concrete type is known**, or construct it from a complete `Type` supplied by the caller.

### 6.1. `Optional<T>`, Interfaces, and Polymorphism

Not every Java type maps cleanly to JSON:

- `Optional<T>` requires matching converter/Jackson module setup and consistent JSON conventions; for RPC, missing values are usually easier to manage via `data: null` plus an explicit business status.
- Interfaces, abstract classes, or multiple subtypes may require controlled Jackson polymorphism configuration or mapping to a concrete DTO.
- Never allow arbitrary class names from untrusted JSON/headers just to achieve polymorphic results; prefer concrete DTOs and allowlisted subtypes.
- Spring Data's `Page<T>` is an interface carrying framework-specific behavior/metadata; `PageResult<T>` is a cleaner, more compatible wire-format DTO.

## 7. Common Errors and Diagnostics

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Result is a `Map`/`LinkedHashMap` and casting to DTO fails | Used an API without full generic info; converter/headers inferred another type | Use `AsType` with `ParameterizedTypeReference`, review JSON converter |
| Exception when calling `convertSendAndReceiveAsType` | Converter does not support parameterized-type conversion | Use a suitable `SmartMessageConverter`, such as Spring AMQP's JSON converter |
| `null` after waiting | No reply arrived before `replyTimeout` | Check route, listener, reply-to, processing time, and broker logs |
| Reply received, but nested fields are `null` | JSON missing fields, DTO mismatch, or contract version mismatch | Inspect actual JSON, schema, and Jackson mappings |
| Server logs an error while client only times out | Listener threw an exception without producing a business reply | Define a `Reply<T>` wrapper for expected errors; monitor exceptions |
| Wrong recipient or request never arrives | Exchange, routing key, binding, or virtual host mismatch | Verify topology and actual routing path |
| Same DTO fails deserialization after deployment | Changed field names, enums, numeric types, or date formats | Version contracts and verify client/server compatibility |

**Do not lump failure types together:**

1. **Business error with a reply:** the client receives `Reply.success=false` with a well-defined `error.code`.
2. **Timeout:** `convertSendAndReceiveAsType()` returns `null` because no reply arrived within the wait window; do not assert the server never processed it.
3. **Connection, publish, or conversion error:** the call may throw an exception; monitor these causes separately instead of treating every error as a timeout.

When no reply arrives, trace **request ID → exchange → binding → queue → listener → reply-to/correlation → client**. Seeing the request enter the queue is not enough to claim the reply was sent and correlated properly.

## 8. Timeouts, Retries, and RPC Correctness

### 8.1. Timeouts Do Not Cancel Server-Side Work

Suppose the client waits 5 seconds, while the server-side query takes 8 seconds:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server listener
    C->>S: requestId=REQ-42
    Note over S: Slow processing
    Note over C: 5 seconds elapsed: timeout
    S-->>C: Late reply arrives
    Note over C: Caller already stopped waiting
~~~

A late reply may no longer have a consumer waiting for the corresponding call. Therefore, align timeouts with actual processing times and SLAs. Log `requestId`, `correlationId`, total duration, and timeout counts for investigation.

### 8.2. Retries Can Create Duplicate Requests

If the client times out and retries, the first request **may have already succeeded**. For side-effecting operations (placing orders, debiting funds, deducting stock), the client must send an **idempotency key** and the server must ensure a business request is never applied twice.

For example, instead of:

~~~java
record ChargeRequest(String accountId, long amount) {}
~~~

consider:

~~~java
record ChargeRequest(
        String requestId,
        String accountId,
        long amount
) {}
~~~

The server persists processing state keyed by `requestId` or an equivalent business key using a reliable mechanism. Including a `requestId` field is **not enough** unless the server checks for duplicates and protects the write with appropriate synchronization/transactions.

### 8.3. Publish Reliability Does Not Mean Business Processing Finished

- **Publisher confirm** tells you the broker confirmed the publish; it does not mean the listener finished business logic.
- **Publisher return** when mandatory routing is enabled detects unroutable messages; it does not replace a reply from the server.
- **Consumer ack** tracks request processing on the queue; it is distinct from whether the caller received a reply.
- `replyTimeout` caps how long the caller waits; it is neither a durable retry mechanism nor a guarantee a reply will always arrive.

For critical operations requiring status tracking, consider a command + event model or an asynchronous job with queryable state rather than holding many threads waiting on long RPCs.

## 9. Hands-On Practice and Testing

You can practice with a single RabbitMQ instance, a Spring Boot module using the AMQP starter, and the sample code from Section 5. Start the application and verify `orders.rpc.exchange`, `orders.search.queue`, and the `orders.search` binding are declared.

### Scenario A — Receiving a Reply with Nested Types

Invoke:

~~~java
var page = orderSearchClient.searchOrders("CUS-001", 0, 20);
System.out.println(page.items().get(0).orderId());
~~~

Expect `ORD-101` to print and `page.items().get(0)` to be an `OrderView`. Set a breakpoint to verify the runtime class of the element rather than relying only on the compiler-inferred variable type.

### Scenario B — Business Error Still Returns a Reply

Send a request with `page=-1`. The listener builds `Reply.success=false`, `error.code=INVALID_REQUEST`. The client receives a valid transport-level reply and maps it to a business exception per application policy.

### Scenario C — Timeout

Temporarily make the listener take longer than `replyTimeout` in a test environment. Verify `RabbitTemplate` does not receive a reply in time, the client handles `null`, and logs show the server may continue processing. Restore normal processing time afterward.

### Scenario D — Missing Binding or Wrong Routing Key

In a test environment, send a request with a routing key that has no matching binding and observe receiving no reply. Distinguish **unroutable requests** from **requests that reached the listener without a reply** using metrics and logs. If you need proactive detection of unroutable publishes, configure mandatory routing, publisher returns, and handle returned messages appropriately.

### Scenario E — Contract Version Mismatch

In a test environment, temporarily change the type of a reply field (for example, sending a string where the client expects an integer) and observe how the converter behaves. Use JSON compatibility tests and contract versioning before deploying client and server independently.

### Pre-Production Checklist

- [ ] Server and client agree on JSON format, DTOs, generic types, and contract version.
- [ ] `RabbitTemplate` uses a converter supporting `ParameterizedTypeReference`.
- [ ] Exchange, queue, binding, routing key, and virtual host are verified.
- [ ] Client enforces timeouts and separates business errors from transport/deserialization errors.
- [ ] Request IDs/correlation are logged to trace request–reply without logging sensitive data.
- [ ] Retries (if any) are bounded; side-effecting operations enforce idempotency.
- [ ] Metrics cover response latency, timeouts, conversion errors, routing errors, and backlog depth.

## 10. Key Takeaways

`convertSendAndReceiveAsType()` is the right choice when a Spring AMQP client **needs to wait for a reply with multi-level generic types**. Paired with `ParameterizedTypeReference<Reply<PageResult<OrderView>>>`, it enables the JSON converter to reconstruct the exact DTO structure and avoid unsafe casts on nested collections.

However, **getting the data type right is only part** of reliable request–reply. Systems also require consistent JSON converters, accurate exchanges–queues–bindings, explicit error reply contracts, deliberate timeouts, correlation observability, and idempotency whenever clients can retry requests. In the **SPRING_AMQP** module, that is how `RabbitTemplate`, `@RabbitListener`, and RabbitMQ combine to handle request–reply predictably in real environments.
