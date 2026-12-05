# MessageListenerAdapter and Mapping Messages to Methods

When RabbitMQ delivers a message to a consumer, an application does not necessarily have to write a `MessageListener` class coupled directly to `org.springframework.amqp.core.Message`. In **Spring AMQP**, `MessageListenerAdapter` acts as an intermediary that lets a **POJO (Plain Old Java Object)** receive message contents through plain Java methods. The adapter handles data conversion and locates the target method; the **listener container** is the component that connects to the queue, receives deliveries, and coordinates acknowledgements.

For example, an order management application has two queues, `orders.billing.adapter` and `orders.audit.adapter`. A single delegate POJO can define `processBilling(String)` and `writeAudit(String)`. We map **queue name → method name** in `MessageListenerAdapter` without adding `if/else` branches inside each handler method.

This lesson belongs to the **Message Consumption** chapter of the **SPRING_AMQP** module. We will set up an exchange, queues, and bindings, publish via `RabbitTemplate`, consume via `MessageListenerAdapter`, explore `MessageConverter`, default methods, queue/consumer-tag mapping, RPC replies, as well as considerations for ack, retry, dead-lettering, transactions, and observability in reliable asynchronous systems.

## 1. Where Does the Adapter Sit in the Consumption Flow?

Data flow from producer to handler method:

```mermaid
flowchart TD
    P["Producer: RabbitTemplate"] --> E{{"DirectExchange"}}
    E -->|"orders.billing"| Q1[("orders.billing.adapter")]
    E -->|"orders.audit"| Q2[("orders.audit.adapter")]
    Q1 --> C["SimpleMessageListenerContainer"]
    Q2 --> C
    C --> A["MessageListenerAdapter"]
    A --> V["MessageConverter.fromMessage(...)"]
    V --> M{"Map consumerQueue → method"}
    M -->|"orders.billing.adapter"| B["delegate.processBilling(String)"]
    M -->|"orders.audit.adapter"| D["delegate.writeAudit(String)"]
    M -->|"no match"| F["delegate.handleMessage(String)"]
```

There are three distinct roles:

| Component | Responsibility | Not Responsible For |
| --- | --- | --- |
| **RabbitMQ broker** | Routes messages to queues via exchanges and bindings; dispatches deliveries | Does not select the POJO's Java method |
| **Listener container** (`SimpleMessageListenerContainer`, `DirectMessageListenerContainer`) | Opens connections/channels, registers consumers, dispatches deliveries to listener, coordinates ack, concurrency, and recovery | Does not inherently know which business method fits |
| **`MessageListenerAdapter`** | Receives deliveries from container, converts payload, and invokes a delegate method by name or mapping | Does not create queues, configure exchanges, or maintain connections itself |
| **Delegate POJO** | Validates payload, executes business logic, throws exception on failure | Does not need RabbitMQ APIs when using AUTO acknowledgement |

**Distinguish the two "listeners":** `MessageListenerAdapter` implements the listener interface so the container can invoke it; the **delegate** is the business object the adapter calls via reflection. Do not annotate this example's delegate with `@RabbitListener` while also registering the adapter in a container on the **same queue**, as that can create **two competing consumers**.

## 2. How Does It Differ from MessageListener and @RabbitListener?

Spring AMQP offers multiple consumption styles, not just one:

| Approach | Example | Advantages | When to Use |
| --- | --- | --- | --- |
| `MessageListener` | `void onMessage(Message message)` | Explicit control over raw message/headers | Low-level consumers, diagnostic tools |
| `ChannelAwareMessageListener` | `onMessage(Message, Channel)` | Provides channel for manual ack/reject when needed | Specialized integrations, MANUAL ack |
| **`MessageListenerAdapter`** | Delegate `processBilling(String)`, mapped via config code | Keeps POJO independent of Rabbit APIs, selects method by queue | Existing systems, dynamic registration, or manual method dispatch |
| **`@RabbitListener`** | `@RabbitListener(queues="...")` | Concise declaration, built-in type conversion, argument resolution, and error handlers | **Preferred** for most new Spring Boot apps |

`MessageListenerAdapter` is neither "newer" nor "better" than `@RabbitListener`; it is **a different configuration option**. For multiple annotated methods receiving DTOs, `@RabbitListener` is usually easier to read and maintain. For delegate POJOs where you do not want annotations, or a single container consuming multiple queues with manual method dispatch, the adapter is useful. See [Spring AMQP – Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html).

## 3. Default handleMessage and Custom Methods

Per the Spring AMQP API, when constructing:

```java
MessageListenerAdapter adapter = new MessageListenerAdapter(delegate);
```

the adapter defaults to looking for a method named **`handleMessage`** on `delegate`. You can change it via:

```java
adapter.setDefaultListenerMethod("processBilling");
```

Or pass it at construction time:

```java
MessageListenerAdapter adapter =
        new MessageListenerAdapter(delegate, "processBilling");
```

Simple POJO example:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public class BillingHandler {
    private static final Logger log =
            LoggerFactory.getLogger(BillingHandler.class);

    public void handleMessage(String payload) {
        log.info("Billing received: {}", payload);
        // Process business logic and persist idempotency in DB in real deployments.
    }
}
```

With the default `SimpleMessageConverter`, a message with a text body and matching `contentType` is typically converted to **`String`** before being passed to the delegate. If the content type/payload is incompatible, the adapter may receive `byte[]` or another type and fail to find a matching method. Thus, **a matching method name with a mismatched parameter type can still fail**.

### How is the method name selected?

When custom mappings exist, `MessageListenerAdapter`'s default lookup order is:

1. Take the **consumer queue name** from `MessageProperties.consumerQueue` and look up an entry in the map.
2. If not found, try the **consumer tag** from `MessageProperties.consumerTag`.
3. If still not found, fall back to the **default listener method**, which defaults to `handleMessage`.

This is **consumer-side** mapping: the queue is determined after broker routing, not by the `routingKey` sent by the producer. Do not treat an `eventType` header or `type` property as the adapter's default mapping key.

## 4. Preparing the Spring Boot Project and RabbitMQ

Maven dependency in a Spring Boot project using a compatible parent/BOM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

For Gradle:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-amqp'
```

Example `application-local.yml` against a preconfigured test RabbitMQ broker:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: app_local
    password: local-demo-only
    virtual-host: orders_local
```

These are **local illustrative credentials**, not production accounts. The broker must have the user/vhost with proper permissions; when running the app inside another container, `localhost` may resolve to the app container rather than the broker. In real deployments, supply secrets via environment variables/secret managers and enable TLS as required.

### 4.1. Declaring exchange, two queues, and bindings

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AdapterDemoTopology {
    public static final String EXCHANGE = "orders.adapter.events";
    public static final String BILLING_QUEUE = "orders.billing.adapter";
    public static final String AUDIT_QUEUE = "orders.audit.adapter";
    public static final String BILLING_KEY = "orders.billing";
    public static final String AUDIT_KEY = "orders.audit";

    @Bean
    public DirectExchange adapterExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue adapterBillingQueue() {
        return QueueBuilder.durable(BILLING_QUEUE).build();
    }

    @Bean
    public Queue adapterAuditQueue() {
        return QueueBuilder.durable(AUDIT_QUEUE).build();
    }

    @Bean
    public Binding adapterBillingBinding(
            @Qualifier("adapterBillingQueue") Queue queue,
            @Qualifier("adapterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(BILLING_KEY);
    }

    @Bean
    public Binding adapterAuditBinding(
            @Qualifier("adapterAuditQueue") Queue queue,
            @Qualifier("adapterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(AUDIT_KEY);
    }
}
```

The declaration above defines **two separate queues** to test two methods. Spring Boot normally auto-configures `RabbitAdmin` when the starter and conditions allow; verify that the exchange, queues, and bindings are **actually created on RabbitMQ** before testing, rather than treating Spring bean creation as proof that the broker holds the topology.

## 5. Complete Example: One POJO, Two Methods

### 5.1. Delegate independent of Spring AMQP APIs

A POJO accepting plain `String`, reusable in standalone unit tests:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public class OrderOperations {
    private static final Logger log =
            LoggerFactory.getLogger(OrderOperations.class);

    public void processBilling(String payload) {
        log.info("[billing] received={}", payload);
        // In practice: validate, persist invoice data, guard duplicates with eventId.
    }

    public void writeAudit(String payload) {
        log.info("[audit] received={}", payload);
        // In practice: persist audit record with retention and security rules.
    }

    public void handleMessage(String payload) {
        log.warn("[fallback] message={}", payload);
        // Demo fallback only. Production should decide explicitly how to handle
        // unmapped/new queues instead of silently ignoring business logic.
    }
}
```

In this demo, logging `payload` is only appropriate for non-sensitive text in **local/test** environments. In production, log only `eventId`, message type, queue, and status; avoid leaking customer data or tokens into logs.

### 5.2. Declaring MessageListenerAdapter and container

```java
import java.util.Map;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.amqp.rabbit.listener.adapter.MessageListenerAdapter;
import org.springframework.amqp.support.converter.SimpleMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AdapterConsumerConfiguration {

    @Bean
    public MessageListenerAdapter orderListenerAdapter(OrderOperations handler) {
        MessageListenerAdapter adapter =
                new MessageListenerAdapter(handler, "handleMessage");

        adapter.setQueueOrTagToMethodName(Map.of(
                AdapterDemoTopology.BILLING_QUEUE, "processBilling",
                AdapterDemoTopology.AUDIT_QUEUE, "writeAudit"
        ));

        // Explicit for text demo; the adapter itself also defaults
        // to SimpleMessageConverter when no other converter is configured.
        adapter.setMessageConverter(new SimpleMessageConverter());
        return adapter;
    }

    @Bean
    public SimpleMessageListenerContainer orderAdapterContainer(
            ConnectionFactory connectionFactory,
            MessageListenerAdapter orderListenerAdapter) {
        SimpleMessageListenerContainer container =
                new SimpleMessageListenerContainer(connectionFactory);
        container.setQueueNames(
                AdapterDemoTopology.BILLING_QUEUE,
                AdapterDemoTopology.AUDIT_QUEUE);
        container.setMessageListener(orderListenerAdapter);
        container.setAcknowledgeMode(AcknowledgeMode.AUTO);
        container.setConcurrentConsumers(1);
        container.setPrefetchCount(10);
        return container;
    }
}
```

**This is an active consumption setup**, not just instantiating an adapter by itself:

1. Spring Boot supplies `ConnectionFactory` with configured host, vhost, credentials, and TLS.
2. `SimpleMessageListenerContainer` registers consumers on **both queues**.
3. The adapter knows the delegate `OrderOperations`, default method `handleMessage`, and the queue → method map.
4. When `orders.billing.adapter` receives a delivery, the adapter invokes `processBilling(String)`.
5. When `orders.audit.adapter` receives a delivery, the adapter invokes `writeAudit(String)`.

`@EnableRabbit` is not needed for **containers declared manually as Java beans** like this example: `@EnableRabbit` primarily enables infrastructure for `@RabbitListener` annotations. If an app already uses `@RabbitListener` elsewhere, annotation-driven and manual containers can coexist, though you must avoid having them unintentionally consume from the same queue.

### 5.3. Producer sending text via RabbitTemplate

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class AdapterDemoPublisher {
    private final RabbitTemplate template;

    public AdapterDemoPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void sendBilling(String text) {
        template.convertAndSend(
                AdapterDemoTopology.EXCHANGE,
                AdapterDemoTopology.BILLING_KEY,
                text);
    }

    public void sendAudit(String text) {
        template.convertAndSend(
                AdapterDemoTopology.EXCHANGE,
                AdapterDemoTopology.AUDIT_KEY,
                text);
    }
}
```

With `SimpleMessageConverter`, a `String` is typically converted into a text message with appropriate `contentType` metadata. Do not pass a Java record/DTO directly to `convertAndSend` expecting the default converter to produce JSON automatically: configure a JSON converter or serialize beforehand per an agreed contract.

### 5.4. Sending test messages when the local profile is active

```java
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
public class AdapterDemoRunner {
    @Bean
    @Profile("local")
    ApplicationRunner sendSamples(AdapterDemoPublisher publisher) {
        return args -> {
            publisher.sendBilling("bill:ORD-1001");
            publisher.sendAudit("audit:ORD-1001");
        };
    }
}
```

Start the app with profile `local` once RabbitMQ is ready, then observe:

```text
[billing] received=bill:ORD-1001
[audit] received=audit:ORD-1001
```

The order of these two logs is **not guaranteed** because consumers operate asynchronously. The runner demonstrates publishing on local startup: production should not automatically emit business events on every process restart.

## 6. Queue/Consumer-Tag Mapping and Fallback

`setQueueOrTagToMethodName(Map<String,String>)` is `MessageListenerAdapter`'s mapping API. This mapping is not based on class names, does not inspect an `eventType` header, and does not alter exchange routing.

```java
adapter.setQueueOrTagToMethodName(Map.of(
        "orders.billing.adapter", "processBilling",
        "orders.audit.adapter", "writeAudit"
));
adapter.setDefaultListenerMethod("handleMessage");
```

When multiple queues are attached to the same container, queue names are usually **more stable than consumer tags** for mapping. Consumer tags can be reassigned by the broker/client when containers reconnect or scale consumers, so never use auto-generated tags as business identifiers. If your project uses explicit tags and maps by tag, you must control tag uniqueness and lifecycle.

### Fallback can become a design bug

If queue `orders.refund.adapter` is added to `container.setQueueNames(...)` and you forget to add a mapping, the adapter may invoke the default `handleMessage`. If that method merely logs and returns, a listener container in AUTO mode may **ack the message**, causing refund tasks to **never be processed properly**.

In real systems, you should:

- Treat the list of subscribed queues and method mappings as tested configuration.
- Avoid a "log and ignore" fallback for important business work; consider **throwing an exception** to trigger explicit error handling combined with safe retry/DLQ.
- Before adding a new queue, add both the handler method and integration tests for its mapping.
- Check queue/vhost permissions and policies before deploying, since the wrong queue can cause the adapter to invoke a method on the **wrong data context**.

### Routing based on headers instead of queue name?

If multiple event types arrive in the **same queue** and you want to select a method by `eventType` or a custom header, `setQueueOrTagToMethodName` **does not solve that**. Options include:

1. Using `@RabbitListener` with multiple `@RabbitHandler` methods and appropriate conversion/type dispatch rules.
2. Defining a single `handleMessage` method and dispatching events in a service using validated schema/type metadata.
3. Subclassing `MessageListenerAdapter` and overriding **`getListenerMethodName(Message originalMessage, Object extractedMessage)`**, then testing method and data constraints. This is an advanced customization; avoid it if queue-based mapping suffices.

Example illustrating only how to resolve the method name (not a complete class):

```java
@Override
protected String getListenerMethodName(
        org.springframework.amqp.core.Message originalMessage,
        Object extractedMessage) {
    Object type = originalMessage.getMessageProperties()
            .getHeaders().get("eventType");
    if ("orders.cancelled".equals(type)) {
        return "handleCancellation";
    }
    return super.getListenerMethodName(originalMessage, extractedMessage);
}
```

With such an override, the delegate must expose `handleCancellation` with matching parameter types; never trust arbitrary headers to invoke method names via unchecked reflection.

## 7. MessageConverter and Method Signature Matching

**By default, the adapter uses `SimpleMessageConverter`**, not a JSON converter for arbitrary DTOs. For an incoming message, the converter reads the body and properties and passes a Java object into the delegate method.

| Incoming Queue Message | Common Conversion | Suitable Delegate | Notes |
| --- | --- | --- | --- |
| Text `text/plain` | `String` | `processBilling(String)` | Charset must match between producer and consumer |
| Binary `application/octet-stream` | `byte[]` | `processBytes(byte[])` | POJO must know the byte layout |
| Java-serialized object | Deserialized per converter rules (if permitted) | Method accepting matching type | **Not recommended** for untrusted sources |
| JSON `application/json` | Depends on configured converter; Simple will not create arbitrary DTOs | `processBilling(OrderEvent)` **only when converter yields that type** | Requires JSON converter, schema, and proper type mapping |

### 7.1. Sending a JSON DTO to an adapter

Suppose a business record:

```java
public record OrderEvent(String eventId, String orderId, String type) {}
```

To use delegate `processBilling(OrderEvent event)`, producer and adapter must **agree on serializer/converter**. In Spring AMQP 3.x, `Jackson2JsonMessageConverter` can be used; newer Spring AMQP lines may provide a converter for Jackson 3. With a plain POJO adapter, ensure **type mapping/headers or class mapper** settings can deserialize to `OrderEvent`.

Example configuring the adapter when the project already has a suitable JSON converter:

```java
// Replace the adapter's SimpleMessageConverter when using JSON:
adapter.setMessageConverter(jsonMessageConverter);
```

**Common pitfall:** a `MessageConverter` bean applied by Spring Boot to `RabbitTemplate` or `@RabbitListener` **does not automatically apply** to a `MessageListenerAdapter` you instantiate yourself with `new`. You must inject the matching converter into the adapter per your configuration. Unlike `@RabbitListener` methods that infer parameter types, do not assume the adapter infers DTO types from method signatures in all cases.

With multiple microservices, **do not rely rigidly on the producer's Java class name** in JSON headers to classify data. Prefer stable type IDs/schema versions, restrict deserializable classes, and validate data on the consumer. Avoid native Java deserialization for untrusted messages.

### 7.2. Receiving raw Message when inspecting properties

If you want to handle raw `org.springframework.amqp.core.Message` instead of a converted payload, `MessageListenerAdapter` allows **disabling the converter**:

```java
MessageListenerAdapter adapter = new MessageListenerAdapter(rawHandler);
adapter.setMessageConverter(null);
```

Delegate:

```java
public void handleMessage(org.springframework.amqp.core.Message message) {
    String id = message.getMessageProperties().getMessageId();
    // Inspect contentType, headers, bytes, and schema in a controlled way.
}
```

Do not use a method taking `String` if you disabled the converter and configured the adapter to pass raw `Message`. For logic needing `Channel` access to ack manually, use `ChannelAwareMessageListener` or an adapter overriding `buildListenerArguments(...)` after verifying the contract; never assume a plain POJO automatically gets `Channel` injected.

## 8. Methods Returning Values and RPC Replies

If a delegate returns `void`, the adapter finishes processing the delivery without sending an application-level reply. If the delegate returns **a non-null value**, the adapter can convert that result into a reply message, typically used when the request includes **`replyTo`** or the adapter has a configured response destination.

```java
public String handleMessage(String request) {
    return "ACK:" + request;
}
```

**This is not a consumer acknowledgement.** The string `"ACK:..."` is the **payload of a new reply message**. Consumer ACK/NACK is a separate AMQP frame handled by the listener container according to its acknowledgement mode.

Conditions to remember:

- Automatic reply sending requires invoking the adapter through its **`ChannelAwareMessageListener` entry point** (typically supplied by a Spring message listener container).
- A reply target must exist via the request's `replyTo` property or configured response exchange/routing; otherwise do not expect the system to know where to reply.
- `MessageConverter` is used to convert the return value into a message; content type and reply type must be compatible with the caller.
- Broker-based RPC **is not a cross-producer–consumer transaction**; callers need timeouts, correlation IDs, and handling for late or duplicate replies.

For events/commands **not needing replies**, prefer `void` methods to avoid unintended responses. If a business flow needs request/reply semantics, evaluate `RabbitTemplate.convertSendAndReceive(...)` alongside explicit timeout/response design rather than merely changing a delegate return type from `void` to `String`.

## 9. Ack, Retry, and Dead-Lettering When a Method Fails

In the Section 5 example, the container is configured with:

```java
container.setAcknowledgeMode(AcknowledgeMode.AUTO);
```

Spring AMQP's **AUTO acknowledgement** does not mean RabbitMQ auto-acks immediately upon delivery. It means **the container decides whether to ack/reject** based on the listener's execution result. When the method completes normally, the container generally acks; when it throws an exception, the container/error handler can reject, requeue, or route to a DLX depending on settings.

```mermaid
flowchart TD
    Q[("Queue")] --> C["Container + Adapter"]
    C --> D["Delegate method"]
    D -->|"Success"| A["Consumer ack"]
    D -->|"Throws exception"| EH["Error handler / retry policy"]
    EH -->|"Retry + backoff"| D
    EH -->|"Reject, requeue=true"| Q
    EH -->|"Reject, requeue=false"| DL{{"DLX if configured"}}
    DL --> DQ[("Dead-letter queue")]
```

### Example: classifying permanent errors

If malformed data cannot be fixed by retrying, delegate code can throw Spring AMQP's conventional exception:

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;

public void processBilling(String payload) {
    if (payload == null || !payload.startsWith("bill:")) {
        throw new AmqpRejectAndDontRequeueException(
                "Unsupported billing payload");
    }
    // Actual business processing.
}
```

`AmqpRejectAndDontRequeueException` instructs the container not to return the message to the queue when handled by the appropriate mechanism. The message only reaches a DLQ if the **queue has a configured DLX and valid destination binding**; otherwise, the message may be dropped. Reflection/conversion failures can occur **before the delegate executes**, so `try/catch` inside the POJO does not cover all failures.

### Choosing retry behavior by error category

| Error | Handling to Consider | What to Verify |
| --- | --- | --- |
| Invalid schema | Reject without requeue; DLQ for investigation | Converter/error handler actually rejects |
| Temporary HTTP timeout | Bounded retries, backoff, then DLQ | No infinite immediate requeue |
| Database unavailable | Throttle load, controlled retries | Load levels, transactions, and recovery time |
| Missing method or parameter mismatch | Fix mapping/MessageConverter | Do not turn config bugs into retry loops |
| Consumer crashes before ack | Broker may redeliver | Handler idempotency keyed by `eventId` |

`prefetch` and concurrency settings belong to the **listener container**, not `MessageListenerAdapter`. With multiple consumers on the **same queue**, each delivery is dispatched to one consumer at a time; that is load sharing, not broadcast. If multiple processing groups must each receive an event, bind **separate queues** to the appropriate exchange.

### Transaction boundary

If the method writes to the DB and the process crashes before ack, the message may be redelivered. **There is no exactly-once guarantee** solely from the adapter, AUTO ack, or quorum queues. Use `eventId`/business keys with database uniqueness constraints or appropriate transactions to implement idempotency. If the delegate both writes to a DB and publishes another RabbitMQ event, evaluate a **transactional outbox** when consistency is required; RabbitMQ transactions do not automatically merge with DB transactions into a distributed transaction.

## 10. Hands-On Verification of Invoked Methods

### 10.1. Verifying exact mapping

In local/test:

1. Start RabbitMQ and verify user/vhost and queues `orders.billing.adapter`, `orders.audit.adapter`.
2. Confirm exchange `orders.adapter.events` has bindings with keys `orders.billing` and `orders.audit`.
3. Run the app with profile `local` so `AdapterDemoRunner` sends two messages.
4. Watch `OrderOperations` logs: billing messages must enter `processBilling`, audit messages must enter `writeAudit`.
5. Temporarily point the billing mapping to `writeAudit`, re-send in test, and observe **the same queue invoking a different method**. Restore the correct config afterward.
6. Try a nonexistent method name like `doesNotExist` and observe the error handler/reflection error. Never test on production queues.

**Note:** the `Ready` message count may drop to 0 very quickly because the consumer received them; an empty queue alone does not prove messages were not sent. Inspect logs, `Unacked`, deliver rates, and business processing results.

### 10.2. Verifying fallback

In a test environment, add a new queue bound to the exchange **without adding a mapping**; let the container consume from it and send a message. Observe default `handleMessage` being invoked. Then change the fallback to **throw a controlled error** to see why silently ignoring messages is dangerous.

Creating extra queues modifies topology and requires broker permissions; delete test queues once you confirm no needed data remains.

### 10.3. Verifying payload errors

Send a payload not matching `bill:` to `orders.billing.adapter` if you enabled the validation from Section 9:

```java
publisher.sendBilling("INVALID_PAYLOAD");
```

Confirm the method throws an exception and the container handles it per current policy. To observe a DLQ, configure a DLX + binding for the queue beforehand and ensure retries do not create an unbounded redelivery loop.

### 10.4. Unit testing the delegate and integration testing the adapter

Separate two test layers:

- **POJO unit tests:** call `processBilling("bill:ORD-1001")` and `writeAudit("audit:ORD-1001")` directly to test validation, mocked database services, and idempotency logic. No broker needed.
- **Integration tests:** use a test RabbitMQ broker (or Testcontainers with dynamic endpoints), set up topology, publish messages, await processing signals, and assert the expected method was called. **Do not rely on fixed `Thread.sleep` as proof**; use `CountDownLatch`/Awaitility with explicit timeouts and assertions.
- **Negative tests:** wrong mapping, wrong content type, missing queue, delegate throwing exceptions; verify logs, ack/reject, retry/DLQ, and application error handling.

For repeated test runs, use suite-specific queues or reset state properly so results are not affected by leftover messages from previous runs.

## 11. Common Errors and How to Isolate Them

| Symptom | Common Cause | How to Verify |
| --- | --- | --- |
| Adapter created but receives no messages | Not attached to a listener container or container not started | Check `container.setMessageListener(adapter)` and active consumers in RabbitMQ UI |
| `NoSuchMethodException` or invocation error | Wrong mapped method name or parameter type mismatches converted payload | Check delegate, public method signatures, converter, and content type |
| Message goes to the wrong method | Wrong queue→method map; multiple queues on one container with missing config | Inspect `consumerQueue`, mapping, and queue names in UI |
| Default method receives unexpected messages | New queue missing an entry in the map | Add mapping and fail-fast tests |
| Receives `byte[]` instead of `String` | Content type/encoding incompatible with `SimpleMessageConverter` | Inspect raw message and AMQP properties |
| JSON does not become a DTO | Adapter lacks JSON converter or type mapping | Inject matching converter/class mapper and test producer-consumer |
| Method returns a string but no reply arrives | Missing `replyTo`/response destination or reply converter | Inspect request properties and container entry point |
| Failed message redelivered endlessly | Error handler requeues without retry limit/backoff | Classify errors and configure retry/reject/DLX |
| Two handlers read one queue, yet only one receives each message | Competing consumers, not fan-out | Separate queues per group if all must receive events |
| Message processed twice | Consumer restart/crash before ack, redelivery, or producer retry | Use `eventId` and database idempotency |
| Consumer active yet broker blocks or backlog grows | Insufficient resources, overly high concurrency/prefetch, or slow method | Monitor `Ready`, `Unacked`, broker disk/RAM, and container logs |

### Production observability

Metrics/logs to track: consumer count, queue `Ready`/`Unacked`, delivery and ack/reject rates, converter/reflection errors, retries, redeliveries, and DLQs. Log **queueName, handlerName, eventId, correlationId, duration, outcome**, avoiding payloads with sensitive info. Do not use auto-generated `consumerTag` values as high-cardinality metric labels.

If `@RabbitListener` or an adapter repeatedly fails to connect, check RabbitMQ user/vhost/permissions, network/TLS, and queue declarations. Topology errors can surface as consumer errors rather than method-resolution bugs.

## 12. Checklist and Self-Check Questions

Before considering your adapter setup reliable:

- [ ] Can distinguish listener container, adapter, and delegate POJO; know which owns connections and acknowledgements.
- [ ] Know `handleMessage` is the default method and how to change it via `setDefaultListenerMethod(...)`.
- [ ] Can map **queue name or consumer tag → method name** and understand the fallback order.
- [ ] Declared exchange, queues, and bindings in the right vhost; verified live topology before publishing.
- [ ] Delegate has public methods with parameter types matching the adapter's `MessageConverter`.
- [ ] Understand when to use raw `Message`, `String`, `byte[]`, or JSON DTOs; avoid uncontrolled native Java deserialization.
- [ ] Do not treat delegate return values as consumer acks; configure reply-to only when request/reply is genuinely needed.
- [ ] Configured bounded retries, backoff, DLQ, and idempotency for failed/redelivered messages.
- [ ] Tested mappings, fallbacks, and error cases against a local/test broker.
- [ ] Added metrics/logging by queue, handler, and business outcome without leaking sensitive payloads.

Self-check:

1. Why can a delegate POJO receive messages without importing `RabbitTemplate` or `Channel`?
2. If a container consumes both `orders.billing.adapter` and `orders.audit.adapter`, does the adapter pick methods by routing key or by `consumerQueue`?
3. When the map lacks the current queue but contains the `consumerTag`, what does the adapter do? What if neither matches?
4. Why is having a `MessageListenerAdapter` bean without calling `setMessageListener(...)` insufficient to receive messages?
5. When a producer sends JSON and the delegate expects `OrderEvent`, why must you check the converter/type mapping?
6. How does returning a `String` from an adapter method differ from consumer ACK?
7. If the fallback merely logs and returns under AUTO ack mode, what risk arises when adding a queue and forgetting its mapping?
8. Why can a message be redelivered after the DB has already committed? Does the adapter guarantee exactly-once processing?

## 13. Official Documentation

- [Spring AMQP – Asynchronous Consumer / MessageListenerAdapter](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): delegate POJOs, default methods, queue/tag mapping, containers, and custom method resolution.
- [Spring AMQP API – MessageListenerAdapter 3.2.x](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/listener/adapter/MessageListenerAdapter.html): constructors, `setDefaultListenerMethod`, `setQueueOrTagToMethodName`, `getListenerMethodName`.
- [Spring AMQP – Message Conversion](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): `SimpleMessageConverter`, JSON converters, and type headers.
- [Spring AMQP – Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/containerAttributes.html): ack, requeue, prefetch, concurrency, and retry/error handling.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): meaning of ack/nack and differences between publisher and consumer confirmations.

**Key Takeaway:** `MessageListenerAdapter` bridges RabbitMQ deliveries and **POJO methods**. Method names are resolved by **consumer queue → consumer tag → default `handleMessage`**, while payloads are converted via `MessageConverter`. Attach the adapter to a **listener container**, verify the exchange/queue/binding and method signatures, and never confuse mapping with broker routing or return values with consumer acknowledgement. A reliable Spring AMQP consumer also requires conversion error handling, ack/retry/DLQ, idempotency, and thorough observability.
