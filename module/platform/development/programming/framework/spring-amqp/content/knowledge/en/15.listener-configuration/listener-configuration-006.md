# @RabbitHandler and Payload-Type Dispatch in Spring AMQP

A RabbitMQ queue can carry multiple **event types**: `OrderCreated`, `OrderCancelled`, `OrderPaid`, and so on. If you write a single listener taking an `Object` parameter and chain together `instanceof` checks, the code quickly becomes a hard-to-maintain business router. Spring AMQP provides class-level `@RabbitListener` combined with multiple `@RabbitHandler` methods to dispatch messages based on the **Java type of the converted payload**.

This lesson belongs to the **Declarative Listeners** chapter of the **SPRING_AMQP** module: integrating RabbitMQ via `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings, and building asynchronous processing with routing, acknowledgements, retries, dead-lettering, transactions, and observability. You will learn how to pick the right handler, configure message conversion so Spring recognizes the payload type, handle unmatched or ambiguous cases, and avoid confusing `@RabbitHandler` with broker routing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **method-level** `@RabbitListener` from **class-level** `@RabbitListener` with multiple `@RabbitHandler` methods.
2. Explain why the **converted payload type** is the basis for Spring's handler selection—routing keys and exchange names do not pick the method.
3. Build a listener for multiple concrete DTOs, adding `@Header`, `@Payload`, and a default handler when appropriate.
4. Configure a JSON `MessageConverter` and type metadata so a class-level listener knows whether a payload is `OrderCreated` or `OrderCancelled`.
5. Handle missing-handler errors, ambiguous handler matches, bad type headers, invalid JSON, and unintended fallbacks.
6. Verify which handler runs, ACK/retry/DLQ outcomes, and consumer idempotency.

## 2. Where `@RabbitHandler` Sits in the Message Path

A message is published by a producer to an exchange, routed by RabbitMQ to a queue via bindings, and received by a listener container as a **delivery**. Spring AMQP converts the body into a Java object and selects the `@RabbitHandler` method matching **that object's type**.

~~~mermaid
flowchart LR
    P["RabbitTemplate<br/>publish JSON event"] --> E["Exchange<br/>orders.events"]
    E -->|"Binding key"| Q["Queue<br/>orders.events.q"]
    Q --> C["Listener container<br/>AMQP MessageConverter"]
    C --> S{"Payload type?"}
    S -->|"OrderCreated"| H1["@RabbitHandler<br/>onCreated"]
    S -->|"OrderCancelled"| H2["@RabbitHandler<br/>onCancelled"]
    S -->|"No matching handler"| H3["@RabbitHandler(isDefault=true)<br/>onUnknown, if present"]
~~~

| Component | Role | Does Not Handle |
|---|---|---|
| Exchange and binding | Selects which queue receives the message | Does not select the `@RabbitHandler` method |
| Class-level `@RabbitListener` | Registers one listener endpoint for the specified queues | Does not automatically infer all handler DTO types |
| AMQP `MessageConverter` | Turns body bytes/properties into a Java payload | Does not invoke business handlers |
| Method-level `@RabbitHandler` | Processes payloads of a matching type | Does not create extra queues/consumers per method |
| Error handler / ack mode | Handles listener errors and ack/reject/requeue per config | Does not fix a malformed payload into a valid schema |

**Core point:** A class-level `@RabbitListener(queues = "orders.events.q")` is **a single listener endpoint**—each `@RabbitHandler` is not a separate RabbitMQ subscription. All methods receive deliveries from that endpoint; Spring picks the method after conversion. With multiple application instances listening on the same queue, they remain **competing consumers**, rather than every method receiving a copy of each message.

## 3. Two Ways to Use `@RabbitListener`

### 3.1. Method-Level: One Method Is the Endpoint

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SingleOrderListener {

    @RabbitListener(queues = "orders.created.q")
    public void onCreated(OrderCreated event) {
        // Handle a single message type.
    }
}
~~~

Here, the framework knows the target method **before** converting the message, so it can use the `OrderCreated` parameter type to help infer the target type when JSON lacks a type header, depending on the converter and version.

### 3.2. Class-Level: Multiple `@RabbitHandler` Methods

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitHandler;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
@RabbitListener(queues = "orders.events.q")
public class MultiOrderListener {

    @RabbitHandler
    public void onCreated(OrderCreated event) {
        // Handle OrderCreated.
    }

    @RabbitHandler
    public void onCancelled(OrderCancelled event) {
        // Handle OrderCancelled.
    }
}
~~~

In this style, the listener container **does not yet know** whether to call `onCreated` or `onCancelled` when it begins converting the body. Thus the message converter needs a way to determine the payload type (for example via type headers, a class mapper, or agreed metadata). Only after conversion produces an object does the framework select the matching handler.

| Criterion | Method-level `@RabbitListener` | Class-level `@RabbitListener` + `@RabbitHandler` |
|---|---|---|
| Processing methods per endpoint | One target method | Multiple handlers in one class |
| When target method is known | Before conversion | After conversion, based on Java payload type |
| Inferring target DTO from method | Possible when conditions allow | **Does not** infer from a single method before conversion |
| Role of JSON type headers | May be optional for a concrete DTO | Usually crucial so the converter produces distinct DTOs |
| Selection by routing key | No, unless custom code/endpoint design handles it | No; handler is chosen by payload type |
| Using raw AMQP `Message` as primary payload | Supported | For raw messages, use a method-level listener |

Do not mix styles by placing `@RabbitListener` separately on **each** `@RabbitHandler` just to simulate "multiple handlers of one listener." If you want completely independent queues, create separate method-level listeners or separate beans per endpoint.

## 4. Rules for Selecting a `@RabbitHandler` Method

Under Spring AMQP's multi-method listener mechanism, once the payload is converted, the framework searches for **a single unique method matching** the payload type. The type is matched against **a single unannotated parameter**, or **a parameter annotated with `@Payload`**. Metadata parameters like `@Header` are not method selection criteria.

Example:

~~~java
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.Payload;

@RabbitHandler
public void onCreated(
        @Payload OrderCreated event,
        @Header(AmqpHeaders.RECEIVED_ROUTING_KEY) String routingKey) {
    System.out.println("Created " + event.orderId()
            + " via " + routingKey);
}
~~~

The handler here is still chosen because the payload is `OrderCreated`, **not** because of the `routingKey` value. `@Header` supplies extra data to the method after the method has been selected.

Rules to remember:

1. **The converted payload type** must be compatible with the handler's payload parameter.
2. **A single unique matching handler** must be resolved to be invoked. Multiple ambiguous matches represent a signature design error to fix.
3. If no handler matches, a `@RabbitHandler(isDefault = true)` method can serve as a fallback.
4. If neither normal handlers nor a fallback can handle the message, the error flows into the listener container's error handling.
5. Never rely on **method declaration order** in Java source code to prioritize one handler over another.

### Not Selected by Routing Key, `eventType`, or Method Name

Suppose two messages share the same Java type `OrderEvent`, with routing keys `order.created` and `order.cancelled`. Writing two methods:

~~~java
@RabbitHandler
public void created(OrderEvent event) { /* ... */ }

@RabbitHandler
public void cancelled(OrderEvent event) { /* ... */ }
~~~

Is **not** valid dispatch logic: both declare the exact same payload type, regardless of differing method names. Spring cannot pick based on method name or routing key. You need **two distinct payload types** (`OrderCreated`, `OrderCancelled`), a single handler that dispatches on `eventType`, or separate queues/listeners in your topology.

### Inheritance and Ambiguity

For instance, if the payload is `String` while one handler accepts `CharSequence` and another accepts `java.io.Serializable`, both interfaces are assignable from `String`. Do not expect Spring to guess your business intent. Design non-overlapping handler types and test with real payloads to ensure a single method is selected unambiguously.

## 5. Complete Example with Two DTOs

Suppose a single queue `orders.events.q` receives two event types. A service uses `RabbitTemplate` to publish DTOs, and a class-level listener handles each by type.

### 5.1. Defining the Event Contracts

The example below uses Java `record`; you can substitute POJOs if your Java/Jackson version does not fit. Place each `public record` in **a separate Java file**.

~~~java
// OrderCreated.java
package com.example.orders.events;

import java.math.BigDecimal;

public record OrderCreated(
        String eventId,
        String orderId,
        BigDecimal totalAmount,
        int schemaVersion) {
}
~~~

~~~java
// OrderCancelled.java
package com.example.orders.events;

public record OrderCancelled(
        String eventId,
        String orderId,
        String reason,
        int schemaVersion) {
}
~~~

Choosing two distinct Java types is crucial: **this is what Spring uses to dispatch to `@RabbitHandler`** after conversion. `schemaVersion` helps govern the JSON contract, while `eventId` helps the consumer deduplicate business logic. These two fields **do not replace** type mapping on their own.

### 5.2. RabbitMQ Routing: One Queue, Two Bindings

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersTopology {

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    Queue ordersEventsQueue() {
        return QueueBuilder.durable("orders.events.q").build();
    }

    @Bean
    Binding ordersCreatedBinding(Queue ordersEventsQueue,
                                 DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersEventsQueue)
                .to(ordersExchange)
                .with("order.created");
    }

    @Bean
    Binding ordersCancelledBinding(Queue ordersEventsQueue,
                                   DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersEventsQueue)
                .to(ordersExchange)
                .with("order.cancelled");
    }
}
~~~

This is **broker routing**: the direct exchange selects the queue when the routing key matches either binding. Both keys lead into the **same** queue. Choosing `onCreated` vs. `onCancelled` happens **later in Java**, not in RabbitMQ.

`Queue`, `DirectExchange`, and `Binding` beans are only declared on the broker when declaration infrastructure such as `RabbitAdmin`, the right vhost, and configure permissions are present. If topology is already managed by IaC, do not define conflicting beans just to start a listener.

### 5.3. Shared JSON Converter for Producer and Listener

With **Spring AMQP 3.x / Jackson 2**, you can declare a converter:

~~~java
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AmqpMessageConfig {

    @Bean
    MessageConverter amqpJsonConverter() {
        return new Jackson2JsonMessageConverter();
    }
}
~~~

In a standard auto-configured Spring Boot app, an appropriate `MessageConverter` bean is automatically wired into `RabbitTemplate` and the listener factory. If you manually instantiate `RabbitTemplate` or the listener factory, **verify the actual converter on both sides** so the publisher does not send JSON while the listener still uses `SimpleMessageConverter`.

With **Spring AMQP 4.0+ / Jackson 3**, the corresponding converter is `JacksonJsonMessageConverter`; do not copy Jackson 2 imports or Jackson 2 mapper constructors into a Jackson 3 setup. Other examples in this lesson use the general `MessageConverter` API, so choose the concrete class matching the Spring AMQP version resolved by your BOM/dependency graph.

### 5.4. Producer Publishing Two Object Types

~~~java
import com.example.orders.events.OrderCancelled;
import com.example.orders.events.OrderCreated;
import java.math.BigDecimal;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrdersPublisher {

    private final RabbitTemplate rabbitTemplate;

    public OrdersPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void sendExamples() {
        rabbitTemplate.convertAndSend(
                "orders.events",
                "order.created",
                new OrderCreated("evt-101", "O-101",
                        new BigDecimal("199.00"), 1));

        rabbitTemplate.convertAndSend(
                "orders.events",
                "order.cancelled",
                new OrderCancelled("evt-102", "O-102",
                        "Customer request", 1));
    }
}
~~~

`convertAndSend` uses the template's converter to turn DTOs into JSON bytes/properties when a JSON converter is configured. Spring's JSON converter typically sends type metadata like `__TypeId__` via its mapper; the consumer uses that metadata to reconstruct the Java type **before selecting the handler**. Do not treat Java DTO class names as a mandatory part of the RabbitMQ protocol; this is an application-level serialization agreement.

### 5.5. Class-Level Listener and Two Handlers

~~~java
import com.example.orders.events.OrderCancelled;
import com.example.orders.events.OrderCreated;
import org.springframework.amqp.rabbit.annotation.RabbitHandler;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Component;

@Component
@RabbitListener(id = "orders-multi", queues = "orders.events.q")
public class OrdersMultiHandler {

    @RabbitHandler
    public void onCreated(
            @Payload OrderCreated event,
            @Header(AmqpHeaders.RECEIVED_ROUTING_KEY) String key) {
        System.out.printf(
                "CREATED id=%s key=%s%n", event.eventId(), key);
        // Record eventId for deduplication before applying business changes.
    }

    @RabbitHandler
    public void onCancelled(OrderCancelled event) {
        System.out.printf("CANCELLED id=%s%n", event.eventId());
        // Order cancellation flow.
    }
}
~~~

Once the JSON converter resolves `OrderCreated`, Spring invokes `onCreated`; for `OrderCancelled`, it invokes `onCancelled`. `@Header(AmqpHeaders.RECEIVED_ROUTING_KEY)` retrieves delivery metadata for logging/checking, **not** as a condition Spring uses to pick the handler.

**Easy-to-miss detail:** `@RabbitListener(id = "orders-multi", queues = "orders.events.q")` registers only one listener endpoint. To increase throughput, you can tune container concurrency as needed, yet each replica/consumer still receives one delivery at a time and dispatches it to **one** matching handler.

## 6. Default Handler: `@RabbitHandler(isDefault = true)`

If no method matches the payload type, you can declare **one** fallback handler:

~~~java
@RabbitHandler(isDefault = true)
public void onUnknown(Object payload) {
    throw new IllegalArgumentException(
            "Unsupported order event payload: "
                    + (payload == null
                    ? "null"
                    : payload.getClass().getName())
    );
}
~~~

This handler can be added to `OrdersMultiHandler`. The `isDefault` feature has been available since Spring AMQP **2.0.3**; **at most one default method** may be declared in the handler set. The fallback runs when no regular handler matches; do not treat it as a workaround for **two handlers matching** the same payload type. Ambiguities must be fixed in signatures or conversion rather than relying on a default.

### Choosing Fallback Behavior by Business Need

| Fallback Behavior | Effect | When to Use |
|---|---|---|
| Log briefly and return normally | Container may ack delivery in AUTO mode | Only when unknown messages **are allowed to be ignored** by contract |
| Throw an exception | Enters configured error handler/requeue/retry/DLQ | When data errors must be reported or quarantined |
| Persist unknown event elsewhere and return | Preserves trace, though requires transaction/idempotency design | When inspecting new schemas without stalling the queue |
| Manually dispatch by `eventType` field | Fallback becomes a secondary business router | When payload is intentionally an envelope and typed handlers cannot be used |

In the example, throwing `IllegalArgumentException` signals an unsupported data error. **Do not assume** this exception goes straight to the DLQ: requeuing, retries, rejections, and dead-lettering still depend on `AcknowledgeMode`, the error handler, retry interceptors, DLX/bindings, and active policies. For poison messages that fail repeatedly, configure an explicit stop condition.

If you want to process a raw `org.springframework.amqp.core.Message` without converting its body, Spring AMQP documentation recommends using a **method-level `@RabbitListener`** instead of relying on `@RabbitHandler` in a class-level listener. The default handler receives the **converted** payload, not a guaranteed raw AMQP message.

## 7. Why the JSON Converter Governs Handler Selection

This is the trickiest part of multi-method listeners. When a message arrives, Spring executes in sequence:

~~~mermaid
flowchart TD
    M["AMQP Message<br/>JSON body + headers"] --> A{"AMQP MessageConverter"}
    A -->|"Produces OrderCreated"| C["Payload type = OrderCreated"]
    A -->|"Produces OrderCancelled"| D["Payload type = OrderCancelled"]
    A -->|"Missing type mapping<br/>produces Map/byte[]/String"| U["Other payload type"]
    C --> H1["@RabbitHandler(OrderCreated)"]
    D --> H2["@RabbitHandler(OrderCancelled)"]
    U --> F{"Has default handler?"}
    F -->|Yes| HD["@RabbitHandler(isDefault=true)"]
    F -->|No| ERR["No matching handler found error"]
~~~

### 7.1. Method-Level Listeners Have a Type Inference Advantage

When `@RabbitListener` sits directly on a method with **one** typed payload parameter, the framework can pass the inferred argument type to the converter. When `@RabbitListener` sits on a class with multiple `@RabbitHandler` methods, the framework **does not know the target handler before conversion**, so it cannot infer a target type from a single method as in the single-handler case.

Therefore, merely creating the `OrderCreated` DTO and writing:

~~~java
@RabbitHandler
public void handle(OrderCreated event) { /* ... */ }
~~~

is not enough if the incoming body is JSON and the converter only returns a `LinkedHashMap` due to **missing type headers and no type mapping**. The `OrderCreated` handler will not be picked just because the JSON happens to contain `orderId` and `totalAmount` keys.

### 7.2. JSON from a Spring Producer

A `RabbitTemplate` producer with an appropriate Jackson JSON converter might send:

~~~text
body: {"eventId":"evt-101","orderId":"O-101",...}
contentType: application/json
headers:
  __TypeId__: com.example.orders.events.OrderCreated
~~~

This is an **illustration**, not a requirement that every JSON producer must send Java class names. The receiver must have the matching class and proper type-mapping permissions. If class/package names differ, map type aliases instead of coupling to Java class names.

### 7.3. JSON from a Non-Java Producer

A producer written in Node.js, Go, or Python typically sends only a JSON body and `contentType = application/json`:

~~~json
{
  "eventId": "evt-101",
  "eventType": "order.created",
  "orderId": "O-101",
  "schemaVersion": 1
}
~~~

Without type headers or additional converter configuration, deserializing JSON into a `Map` is normal behavior. In that case, Spring cannot automatically pick `@RabbitHandler(OrderCreated)` solely from `eventType` inside the JSON body.

Reasonable design approaches:

1. **Agree on a type alias in AMQP headers** (e.g., `__TypeId__ = order.created.v1`) and map alias → DTO on the consumer.
2. **Use method-level listeners** with concrete DTOs on separate queues, when routing topology allows.
3. **Use an envelope type** (e.g., `EventEnvelope`) and a single handler branching on `eventType`, if you intentionally want a Java-independent wire contract.
4. **Use a custom converter** with a contract mapping `eventType` or an application header safely to DTOs before handler selection.

Never trust arbitrary class names sent by untrusted producers to instantiate arbitrary classes in the JVM.

## 8. Mapping Logical Type IDs Instead of Java Class Names

When multiple Java services use different package layouts, logical type IDs reduce coupling. For example, the producer sets `__TypeId__: order.created.v1`, and the consumer maps that alias to `OrderCreated.class`.

With **Spring AMQP 3.x / Jackson 2**, you can configure `DefaultClassMapper`:

~~~java
import com.example.orders.events.OrderCancelled;
import com.example.orders.events.OrderCreated;
import java.util.Map;
import org.springframework.amqp.support.converter.DefaultClassMapper;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class EventTypeMappingConfig {

    @Bean
    MessageConverter amqpJsonConverter() {
        DefaultClassMapper mapper = new DefaultClassMapper();
        mapper.setIdClassMapping(Map.of(
                "order.created.v1", OrderCreated.class,
                "order.cancelled.v1", OrderCancelled.class
        ));
        mapper.setTrustedPackages("com.example.orders.events");

        Jackson2JsonMessageConverter converter =
                new Jackson2JsonMessageConverter();
        converter.setClassMapper(mapper);
        return converter;
    }
}
~~~

This is an **alternative** to the simple converter bean in Section 5.3—**do not** place both beans serving the same role in one configuration without knowing which converter is active. When the mapper is shared by producer and consumer, aliases are written/read consistently; for non-Java producers, ensure the header matches the defined aliases.

**Watch out for version differences:** specific APIs for class mappers, constructors, trusted packages, and Jackson mappers change across Spring AMQP lines. For Spring AMQP 4.0+/Jackson 3, use compatible converters and type mappers rather than passing a Jackson 2 `ObjectMapper` into newer classes. When migrating alias mapping to 4.x, check the Javadoc for `JacksonJsonMessageConverter`, `DefaultJacksonJavaTypeMapper`, or the equivalent mapper in your exact version.

### Security Responsibilities of Type Mapping

- Use centrally managed aliases and restrict which DTO classes may be deserialized.
- Lock down trusted packages/class mappers when producers are untrusted; avoid blindly allowing `*`.
- `__TypeId__` is merely producer-supplied metadata, **not proof of producer identity**.
- When separate classes share a schema, agree explicitly on `schemaVersion`, unknown fields, and compatibility windows.

## 9. Method Parameters: Payload, Headers, and Metadata

`@RabbitHandler` can accept additional metadata without changing handler selection criteria.

~~~java
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.Payload;

@RabbitHandler
public void onCancelled(
        @Payload OrderCancelled event,
        @Header(AmqpHeaders.RECEIVED_ROUTING_KEY) String routingKey) {

    if (event.schemaVersion() != 1) {
        throw new IllegalArgumentException("Unsupported schema version");
    }
    System.out.println(event.orderId() + " routed with " + routingKey);
}
~~~

Notes:

- A single unannotated payload parameter is normally treated as the payload; adding `@Payload` makes intent explicit.
- `@Header` reads application/AMQP metadata after conversion and selection; a missing header causes an argument binding failure if declared as required.
- Adding **two unmarked parameters** can prevent the framework from identifying the payload parameter.
- Do not confuse `org.springframework.messaging.Message` with `org.springframework.amqp.core.Message`; they serve different processing layers.
- If you need to enforce route-specific business invariants, inspect the received routing key **after the handler has been selected**.

Do not try to use `@RabbitHandler` as a dynamic routing annotation based on a header or exchange name. Keep responsibilities clear: the broker routes to a queue; the converter determines the Java type; the handler executes business logic.

## 10. Unmatched Handlers, Ambiguity, and Exceptions

| Symptom | Common Cause | Resolution |
|---|---|---|
| No matching handler | Converted payload is a `Map`, while handlers expect DTOs | Check JSON converter, type header, or class mapper |
| Unexpected handler runs | Actual payload has a different type than expected | Log class name/ID safely; check serializer and aliases |
| Multiple handlers match | Two methods accept the same type or overlapping interfaces/supertypes | Design unambiguous types and remove redundant methods |
| `@RabbitHandler(isDefault=true)` runs frequently | Messages are not converting to concrete DTOs | Investigate the converter instead of hiding errors with fallback |
| JSON parse error | Malformed body or mismatched content type/charset | Block poison messages; classify as permanent error |
| Trusted packages error | Type header points to a disallowed class/package | Verify sender, mapping, and trust policy |
| Fallback throws exception and message requeues endlessly | Default error handler/requeue setting inappropriate | Configure bounded retries and DLX/DLQ |
| Right routing key, but handler does not run | Routing only delivers to the queue; conversion/dispatch failed | Inspect container logs and queue unacked/DLQ |

### Why You Shouldn't Arbitrarily Add `@RabbitHandler(Object)`

A regular (non-`isDefault=true`) method accepting `Object` matches almost everything since nearly any Java payload is assignable to `Object`. Mixing it with specific handlers easily creates confusing match conflicts. When you need a fallback, **mark it with `isDefault = true`** to communicate clear intent and test with unknown payloads.

### When No Default Handler Exists

If the converted payload matches no handler, the framework raises a method-selection error before entering any business handler. The exception is handled by the listener container/error handler, not automatically caught by an unannotated method. Check complete listener endpoint logs rather than assuming the message landed in a DLQ.

### When Failures Happen Before Dispatch

If the JSON body is malformed or blocked by an invalid type header, **conversion fails before Spring selects any `@RabbitHandler`**. Even a default handler cannot "catch" pre-dispatch conversion exceptions. Handle those via container error handling, retry/reject/DLX, or dedicated error management tools.

## 11. Ack, Retry, Dead-Lettering, and Deduplication

Switching `@RabbitListener` from method-level to class-level **does not** automatically change ack semantics. The container still manages delivery reception, method dispatch, acknowledgements, and exception handling per configuration.

~~~mermaid
flowchart TD
    Q["RabbitMQ queue<br/>delivery"] --> C["MessageConverter"]
    C -->|"Conversion fails"| X["Listener error handling"]
    C -->|"Converted to Java object"| D{"Handler selection"}
    D -->|"Unique match"| H["@RabbitHandler invoked"]
    D -->|"No match / ambiguous"| X
    H -->|"Business processing succeeds"| ACK["Ack per container ack mode"]
    H -->|"Business throws exception"| X
    X --> POLICY["Retry/requeue/reject/DLX<br/>per configuration"]
~~~

| Topic | Meaning When Using `@RabbitHandler` |
|---|---|
| `AcknowledgeMode.AUTO` | Container normally acks after listener succeeds; invokes error handling on failure |
| `AcknowledgeMode.MANUAL` | Application is responsible for ack/nack on the delivery's channel |
| Retry | Retries can happen at the listener/container level or via dedicated retry topology |
| Dead-letter | Messages only reach a DLX when broker dead-letter conditions are met with declared topology |
| Idempotency | Every logical event should carry a stable ID; consumers may redeliver after disconnects |
| Publisher confirms | Confirms the broker accepted the publish, not which handler ran or that business logic succeeded |

If a handler updates the database and then throws before acking, the message can be redelivered. When the business method runs a second time, `@RabbitHandler` does not prevent duplicates. Persist/deduplicate `eventId` within the appropriate business boundary and understand the transaction boundary between your database and RabbitMQ.

**Do not assume "one queue + multiple handlers" acts as a single cross-event transaction.** Each delivery is consumed and acknowledged individually; handlers are simply per-message processing branches.

## 12. Using `@RabbitHandler` Across Multiple Queues or Multiple Services

A class-level listener can specify multiple queues, for example:

~~~java
@RabbitListener(queues = { "orders.events.q", "orders.audit.q" })
public class SharedHandlers {
    @RabbitHandler
    public void onCreated(OrderCreated event) { /* ... */ }

    @RabbitHandler
    public void onCancelled(OrderCancelled event) { /* ... */ }
}
~~~

Spring still chooses handlers by **payload type**. Which queue delivered the message **does not** pick the method. While supported, listening to multiple queues in one class can blur business responsibilities and observability. Only group them if they share **compatible message contracts and processing policies**.

If two services listen to the **same fixed queue**, RabbitMQ distributes messages across competing consumers—each message goes to one consumer rather than being broadcast to both services. If both audit and fulfillment need independent copies, create two queues with appropriate bindings to the exchange and give each service its own listener.

### One Class or Multiple Classes?

Prefer a class-level listener with multiple handlers when:

- Events belong to **the same business domain** and share consumer policies.
- The JSON converter resolves **concrete DTO types** before dispatch.
- Methods remain clean and unlikely to collide as type hierarchies grow.

Prefer method-level listeners or separate classes when:

- Different event types need **different concurrency, prefetch, retries, DLQs, or permissions**.
- Events have **separate schemas and ownership** across teams.
- Producers supply no type metadata, making routing keys the stable classifier.
- You need raw **AMQP `Message`** access or custom header/body inspection before decoding.

Never cram every event in the system into one multi-method endpoint just to reduce the number of Java classes.

## 13. Observing and Testing Which Handler Was Selected

To verify behavior, track **which message reached the queue**, **which class the converter produced**, and **which method executed**.

### 13.1. Preparing an Integration Test

1. Use a dedicated test RabbitMQ broker and the topology from Section 5; never share queues with production.
2. Verify `orders.events.q` receives both `order.created` and `order.cancelled` routing keys.
3. Ensure producer and listener use compatible JSON converters and messages carry expected type headers/aliases.
4. Stop any stray consumers so another instance does not steal test messages.
5. Inside both handlers, record `eventId` in a test collector/thread-safe queue or countdown latch; avoid asserting solely on `System.out`.

### 13.2. Test Matrix

| Scenario | Input / Metadata | Expected Handler | What to Observe |
|---|---|---|---|
| A | `OrderCreated` JSON-converted with valid type metadata | `onCreated` | Correct DTO and `eventId` |
| B | `OrderCancelled` JSON-converted | `onCancelled` | Exactly one handler invoked |
| C | Valid JSON without type header; converter returns `Map` | Default handler, if present | Does not enter `onCreated` |
| D | Unrecognized type header | Conversion failure or fallback depending on config | Actual error handler / DLQ |
| E | Two handlers with overlapping types | Ambiguity detected | Never "guess" by source order |
| F | Truncated or invalid JSON | Conversion fails before handler | No business method invoked |
| G | Handler throws exception | Listener follows ack/retry policy | Redelivery/requeue/DLX and attempt count |
| H | Two routing keys produce **one Java type** | No method branching by key | Change DTOs, queues, or dispatch strategy |

### 13.3. Testing One Path with `RabbitTemplate`

Example inside a Spring Boot integration test with `RabbitTemplate` and matching topology:

~~~java
import java.math.BigDecimal;

rabbitTemplate.convertAndSend(
        "orders.events",
        "order.created",
        new OrderCreated(
                "evt-test-1", "O-TEST-1", new BigDecimal("12.50"), 1)
);
~~~

After publishing, await asynchronously using a latch or await utility (do not check immediately and assume failure). Assert `onCreated` received `evt-test-1` and `onCancelled` did not. Then publish `OrderCancelled` and invert the assertions.

To test missing type metadata, construct an AMQP `Message` with UTF-8 JSON and `contentType = application/json` without `__TypeId__`, then send via `RabbitTemplate.send(...)`. Verify whether the default handler or error handler runs according to your actual converter; do not assume JSON field names select DTOs automatically.

### 13.4. Measure Outcomes, Not Just Logs

Fields worth logging (without leaking sensitive data):

- `eventId`, `eventType` / agreed schema version.
- Invoked handler (`onCreated`, `onCancelled`, fallback).
- Converted payload class name (in controlled test environments only).
- Received routing key, vhost/queue, and essential message headers.
- Processing duration, exception category, retries, DLQ count, unacked count.

A publisher confirm `ack=true` does not prove `@RabbitHandler` processed the message. Check consumer metrics, business side effects, or valid processing checkpoints.

## 14. Common Design Mistakes

### Mistake 1 — Selecting Methods by Routing Key

~~~java
// Invalid for dispatch semantics: both accept the same type.
@RabbitHandler public void created(OrderEvent event) { }
@RabbitHandler public void cancelled(OrderEvent event) { }
~~~

**Fix:** create two separate payload types, use one handler branching on `eventType`, or split queues/listeners per routing key.

### Mistake 2 — Missing JSON Converter Configuration

Producer sends JSON objects while consumer uses a converter returning `byte[]`. DTO handlers never match.

**Fix:** confirm both `RabbitTemplate` and listener container use `Jackson2JsonMessageConverter` (Jackson 2/Spring AMQP 3.x) or `JacksonJsonMessageConverter` (Jackson 3/Spring AMQP 4.x).

### Mistake 3 — Assuming Method Parameters Infer Types Before Dispatch

Class-level listener has two handlers, and producer sends JSON without type metadata. Converter produces `Map`, and no DTO handler matches.

**Fix:** supply type IDs/alias mappers, custom conversion, or switch to method-level listeners where topology permits.

### Mistake 4 — Catching Everything as `Object` and Ignoring It

A default `Object` handler just logs "unknown" and returns, causing the container to ack and **silently drop new business messages** that lack a handler.

**Fix:** treat unknown events as a policy decision: quarantine, reject/DLQ, alert, or intentionally skip with observability.

### Mistake 5 — Opening `trustedPackages` Too Broadly

Message headers can carry sender-specified Java class names. Trusting unnecessary packages widens deserialization risk.

**Fix:** restrict mappings/trusted sources and use logical event IDs rather than blindly trusting external metadata.

### Mistake 6 — Thinking Every Handler Gets Its Own Consumer

One queue with three `@RabbitHandler` methods does not create three broker subscriptions.

**Fix:** treat a class-level listener as **one endpoint**; if different concurrency or retry settings are needed, split endpoints or configure containers by responsibility.

## 15. Self-Check Exercises

### Exercise 1 — What Drives `@RabbitHandler` Selection?

A message arrives with routing key `order.cancelled`, yet the converter produces an `OrderCreated` object. Which handler will likely run?

**Hint:** the handler accepting `OrderCreated`, because method selection depends on the converted Java payload type, not the routing key. If this is unexpected, inspect type headers and application validation.

### Exercise 2 — Why Didn't a `Map` Match the DTO?

The JSON body has `orderId` and `schemaVersion`, yet `onCreated(OrderCreated)` does not run; the fallback receives a `LinkedHashMap`.

**Hint:** a class-level listener cannot infer a target DTO from a single method before selecting the handler. Provide type metadata/mappings or adjust converter design.

### Exercise 3 — One Default or Multiple Defaults?

Can you declare `@RabbitHandler(isDefault=true)` on both `Object` and `String`?

**Answer:** no; at most one default method is allowed. To handle `String` specially, add a regular `@RabbitHandler` for `String` and leave the default for everything else.

### Exercise 4 — Two Methods with the Same Type

Two handlers both take `OrderEvent` with different method names. Will Spring dispatch randomly or by declaration order?

**Answer:** never rely on either assumption. The handler set fails to resolve a unique method; use distinct types or branch manually inside a single handler.

### Exercise 5 — Non-Spring Producer

A Go producer sends JSON with `contentType=application/json` and no `__TypeId__`. The consumer has two DTO handlers. Propose two designs so messages are processed cleanly.

**Hint:** use a logical type ID in headers paired with a class mapper; or use an envelope DTO and branch by `eventType` inside one handler; or split into separate queues and method-level listeners per routing key.

### Exercise 6 — Does a Failing Handler Go Straight to the DLQ?

`onCancelled` throws an exception due to a database timeout. Is the message guaranteed to enter the DLQ immediately?

**Answer:** no. It depends on ack mode, error handler, requeue policy, retry interceptor, and actual DLX/bindings. Transient errors need bounded retries and idempotency.

### Exercise 7 — Class-Level or Method-Level?

You have three distinct flows: payments (needs strict concurrency limits), emails (long retries), and auditing (safe to drop on error). Should you group them in one class-level listener on a single queue?

**Hint:** do not combine them just for shorter code. They need different consumption/ack/retry/concurrency policies; split them into separate queues and listener endpoints.

### Exercise 8 — Writing a Handler-Selection Test

Given `OrderCreated` and `OrderCancelled` DTOs, design a test proving each input calls only its intended handler and unknown JSON is never silently lost.

**Hint:** use a test RabbitMQ broker and thread-safe latch/collector, publish both types with distinct IDs, and verify type headers and invoked methods. Send a message without type metadata to confirm the default/error handler follows the contract, and inspect the DLQ if configured.

## 16. Checklist When Using `@RabbitHandler`

- [ ] `@RabbitListener` is placed **on the class** and processing methods have matching `@RabbitHandler` annotations.
- [ ] Each method has a single identifiable payload parameter with no overlapping types causing ambiguity.
- [ ] Never rely on method names, routing keys, or declaration order to infer handler selection.
- [ ] Distinguish **RabbitMQ routing** (exchange/binding/queue) from **Spring dispatch** (converted payload type).
- [ ] Configure the right Spring AMQP JSON converter on both publisher and listener container.
- [ ] For JSON multi-method listeners, define clear type metadata/class mappers/aliases or a custom converter strategy.
- [ ] Do not depend on single-method type inference when `@RabbitListener` is at the class level.
- [ ] If using a fallback, declare at most one `@RabbitHandler(isDefault = true)` and define a clear unknown-event policy.
- [ ] Do not try to use a default handler to catch **pre-conversion** errors.
- [ ] Restrict trusted packages/class mappings and validate schema versions and producer origins.
- [ ] Explicitly configure ack/retry/error handler/DLX for conversion failures, unknown types, and business exceptions.
- [ ] Use stable event IDs and idempotent consumers to avoid duplicate processing on redelivery.
- [ ] Test match, no-match, ambiguity, malformed JSON, bad type headers, and rolling schema changes.
- [ ] Check the Reference/Javadoc for your project's exact Spring AMQP version instead of copying classes/behaviors from newer branches.

## 17. Official References

- [Spring AMQP — Multi-method Listeners](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/method-selection.html): class-level `@RabbitListener`, multiple `@RabbitHandler` methods, method selection, and default handlers.
- [Spring AMQP — Message Conversion for Annotated Methods](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/conversion.html): message conversion ordering and dispatch by converted payload.
- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): JSON type mapping, Jackson, and inferred type info.
- [Spring AMQP 3.2 — Message Converters](https://docs.spring.io/spring-amqp/reference/3.2/amqp/message-converters.html): rules for the Jackson 2/Spring AMQP 3.x branch.
- [Spring AMQP — @RabbitHandler Javadoc](https://docs.spring.io/spring-amqp/docs/3.2.5/api/org/springframework/amqp/rabbit/annotation/RabbitHandler.html): `isDefault`, payload parameter matching rules, and version introduced.
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): declaring endpoints and topology via annotations.

**Key takeaway:** `@RabbitHandler` does not route by routing key or header; it picks **a single unique method matching the Java payload after message conversion** inside a `@RabbitListener` class. To work reliably with multiple JSON types, design distinct DTOs, reliable converters/type mappings, and a fallback with explicit error policies. Once you understand the boundary between routing, conversion, handler selection, and acknowledgements, you can build Spring AMQP consumers that are far easier to scale and verify.
