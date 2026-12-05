# Proxy Limitations, Generic Methods, and Ambiguous Handler Selection

## Lesson Objectives

In the **SPRING_AMQP** module, Spring Boot typically uses `RabbitTemplate` to publish messages to a RabbitMQ exchange and `@RabbitListener` to read messages from a queue. For a simple listener with a single payload-receiving method, handler invocation looks straightforward. Yet when combined with **Spring AOP proxies**, **generic methods**, **multiple `@RabbitHandler` methods**, and **message conversion**, seemingly valid signatures can cause method-not-found errors, type conversion failures, or **ambiguous handler selection**.

This topic belongs to the **Declarative Listeners** chapter and centers on three questions:

1. Which listener methods can actually **be invoked through a Spring proxy**?
2. How do Java generics and **type erasure** affect how the framework determines payload types?
3. When a class defines multiple `@RabbitHandler` methods, **which method does the framework select**, and when does selection become ambiguous?

After this lesson, you will be able to design maintainable annotated listeners, diagnose dispatch failures, configure appropriate converters, and verify listener behavior with real messages rather than relying solely on Java method signatures.

> **Version scope:** Examples use Spring Boot 3.x with Spring AMQP 3.x and Jackson 2.x. Converter class names, default proxy rules, and certain APIs can change across Spring Framework/Boot/AMQP versions. Always verify against your project's actual version stack. Examples use RabbitMQ over AMQP 0-9-1.

## 1. Path from Queue to Listener Method

First, distinguish the **four steps** that normally take place for a declarative listener:

```mermaid
flowchart LR
    Q[("RabbitMQ queue")] --> LC["Listener container<br/>receives AMQP Message"]
    LC --> MC["MessageConverter<br/>byte[] to Java payload"]
    MC --> HA["Listener adapter<br/>resolves handler method"]
    HA --> PR["Spring bean / AOP proxy"]
    PR --> H["Business method"]
```

Depending on listener configuration, internal ordering details may vary, yet this model helps locate where an error occurs:

| Stage | Responsibility | Error Example |
|---|---|---|
| **Container** | Registers consumer and pulls deliveries from the queue | Wrong queue name, missing permissions, closed connection |
| **Converter** | Converts AMQP body to `String`, DTO, or another payload | Malformed JSON, missing type metadata |
| **Handler dispatch** | Picks the method matching the payload | Two `@RabbitHandler` methods both match |
| **Proxy invocation** | Executes the actual method on the Spring bean | Method not exposed by proxy, advice does not run |

One critical pitfall: **confirming a payload reached the right queue does not tell you which method will run**. RabbitMQ only knows exchanges, bindings, queues, and deliveries; it **never picks a Java `@RabbitHandler` method**.

### Two Different Annotation Models

**A method-level listener:**

```java
@Component
public class SimpleOrderListener {

    @RabbitListener(queues = "orders.created")
    public void onOrder(String payload) {
        System.out.println(payload);
    }
}
```

In this case, `@RabbitListener` sits directly on the **method**. No `@RabbitHandler` is needed.

**A class-level listener containing multiple handlers:**

```java
@Component
@RabbitListener(queues = "domain.events")
public class DomainEventListener {

    @RabbitHandler
    public void handle(OrderCreated event) {
        // Handle order created event.
    }

    @RabbitHandler
    public void handle(PaymentCaptured event) {
        // Handle payment captured event.
    }
}
```

In this second model, `@RabbitListener` sits on the **class**, and `@RabbitHandler` sits on the methods. Spring AMQP picks the method primarily from the **converted Java payload type**, not using routing keys as a default selector.

These two styles have different semantics. Do not annotate multiple methods with `@RabbitListener` just to mimic a class-level listener's dispatch without accounting for consumer counts and queues.

## 2. How Do Spring AOP Proxies Affect Listeners?

In Spring, a bean can be wrapped in an AOP proxy when using `@Transactional`, `@Async`, security advice, metrics, or custom aspects. The container invokes the **bean registered in Spring**, which may be a **proxy** rather than the direct target instance.

```mermaid
flowchart LR
    L["RabbitListener adapter"] --> P{"Spring proxy"}
    P --> AD["Advice<br/>transaction / tracing"]
    AD --> T["Target object<br/>business handler"]
```

The proxy determines which methods are callable and whether advice executes. Two mechanisms matter:

| Feature | **JDK dynamic proxy** | **Class-based / CGLIB proxy** |
|---|---|---|
| Proxy basis | One or more interfaces | Subclass of the target class |
| Exposed methods | Methods of interfaces implemented by the proxy | Overridable methods on the class |
| Methods only on concrete class | **Not** present on the JDK proxy's API | Usually reachable if the method is proxyable |
| Class implementing no interface | Cannot create an interface-based proxy | Can use a class-based proxy if subclassing is allowed |
| `final` class/method | Not subject to CGLIB subclass restrictions | `final` class cannot be subclassed; `final` method cannot be overridden for advice |
| Risk for annotated listeners | Listener needs a method absent from the interface | Listener/advice fails if method or class is `final`, `private`, or un-advisable |

**Core point:** when the framework discovers an annotated method on the target class yet the final bean is a **JDK proxy**, that method must **be reachable through the proxy's API**. A method existing only on the implementation and missing from the interface can cause listener registration or invocation to fail.

### 2.1. Example: JDK Proxy Not Exposing the Method

```java
public interface OrderProcessor {
    void process(String orderId);
}

@Component
public class OrderConsumer implements OrderProcessor {

    @Override
    public void process(String orderId) {
        // Order processing business logic.
    }

    @RabbitListener(queues = "orders.created")
    public void receive(String payload) {
        process(payload);
    }
}
```

If `OrderConsumer` is wrapped in a **JDK proxy** implementing only `OrderProcessor`, the proxy exposes `process` but **does not expose `receive`**. In a proxy-based setup, Spring AMQP may detect the listener method on the target class yet fail to invoke it via the bean proxy. Depending on version and startup timing, errors occur during endpoint creation or handler registration.

Just because `receive` is `public` does not mean it gets added to the JDK proxy's interfaces automatically.

### 2.2. Fix 1: Expose the Listener Method via an Interface

If you want to keep JDK proxies, include the invoked method in an interface:

```java
public interface OrderMessagePort {
    void receive(String payload);
}

@Component
public class OrderMessageAdapter implements OrderMessagePort {

    @Override
    @RabbitListener(queues = "orders.created")
    public void receive(String payload) {
        // Process payload.
    }
}
```

The `receive` method is now part of the interface API. Still, how Spring reads annotations across interfaces/implementations and applies AOP advice should be **tested in a real application context**. Never assume every combination of annotations, JDK proxies, and nested proxies behaves identically across versions.

For ports-and-adapters architectures, another clean approach is keeping the **listener adapter** free of complex proxies and delegating to an AOP-managed business service:

```java
@Component
public class OrderListenerAdapter {

    private final OrderApplicationService service;

    public OrderListenerAdapter(OrderApplicationService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.created")
    public void receive(String payload) {
        service.processOrder(payload);
    }
}
```

The **thin listener + proxied service** pattern typically simplifies transactions, security, retries, and testing.

### 2.3. Fix 2: Use Class-Based Proxies

In environments using Spring AOP, depending on proxy activation and version, you can configure class-based proxies instead of JDK proxies:

```java
@Configuration
@EnableTransactionManagement(proxyTargetClass = true)
public class TransactionProxyConfiguration {
    // @Transactional beans will use class-based proxies under this config.
}
```

Or with Spring Boot AOP auto-configuration, use the property:

```yaml
spring:
  aop:
    proxy-target-class: true
```

**Not every bean automatically becomes a proxy** just by setting that property. It affects AOP mechanisms honoring that proxy setting. Nor is there any good reason to flip class-based proxying globally just to paper over an unclear listener architecture.

### 2.4. CGLIB Limitations

Class-based proxies work by subclassing, so:

- A `final class` cannot be subclassed.
- A `final method` cannot be overridden to apply advice.
- A `private method` cannot receive advice via overriding.
- Methods not properly exposed through the proxy can still fail listener invocation.

Never equate **the listener method ran** with **AOP advice definitely executed**. A handler can run while a misplaced `@Transactional` or aspect silently does nothing.

## 3. Self-Invocation and Advice Ordering

A classic Spring AOP mistake is **calling another method on `this`**:

```java
@Service
public class OrderService {

    public void handle(String payload) {
        saveOrder(payload); // Direct call on this.
    }

    @Transactional
    public void saveOrder(String payload) {
        // Update database.
    }
}
```

When `handle` calls `saveOrder` via `this`, the call **bypasses the Spring AOP proxy**; `@Transactional` on `saveOrder` will not activate under proxy mode. A listener running without errors does not prove a transaction was started.

Safer pattern:

```java
@Component
public class OrderListener {

    private final OrderService service;

    public OrderListener(OrderService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.created")
    public void receive(String payload) {
        service.saveOrder(payload);  // Call through the Spring bean proxy.
    }
}
```

With `@Async` or executor delegation, another issue arises: the listener method may return before async work actually finishes. When designing consumer acknowledgements, check the **listener container, return type, framework async support, and ack mode**; never just slap on `@Async` for parallelism and assume messages will be acked only after work completes.

## 4. Generic Methods and Java Type Erasure

Generics give Java compile-time type safety, yet the JVM executes under **type erasure**. Consequently, generics **do not create distinct runtime overloads** for each type argument.

Example:

```java
public class EventEnvelope<T> {
    private T data;

    public T getData() {
        return data;
    }
}
```

The two signatures below **cannot coexist as valid Java overloads** differing only by generic type argument:

```java
// DOES NOT COMPILE: name clash due to type erasure.
void handle(java.util.List<OrderCreated> events) { }
void handle(java.util.List<PaymentCaptured> events) { }
```

After erasure, both take a raw `java.util.List`. Likewise, two handlers taking `EventEnvelope<OrderCreated>` and `EventEnvelope<PaymentCaptured>` share the **same raw payload type `EventEnvelope`** at runtime.

### 4.1. Generic Handlers Do Not Identify Message Types

```java
public <T> void handle(T payload) {
    // T is a type variable, not a concrete event type at runtime.
}
```

In many contexts, this signature erases to `Object`. It provides no clear distinction between `OrderCreated` and `PaymentCaptured` in a class-level multi-handler listener.

**Never use an unbounded generic method in place of an event-type dispatch table.** When two distinct events must be handled, provide two concrete DTOs and methods accepting concrete types:

```java
@RabbitHandler
public void onOrderCreated(OrderCreated payload) { }

@RabbitHandler
public void onPaymentCaptured(PaymentCaptured payload) { }
```

### 4.2. Where Do Generics Work Well?

Generics remain useful in:

- **Lower-layer services:** `EventProcessor<T>` with typed implementations called by listeners.
- **DTO wrappers:** `EventEnvelope<T>` when type binding is defined by the converter/schema contract.
- **Shared logic APIs:** `handleEvent(T event)` invoked from concrete handlers.

Example:

```java
public interface EventProcessor<T> {
    void process(T event);
}

@Service
public class OrderCreatedProcessor
        implements EventProcessor<OrderCreated> {

    @Override
    public void process(OrderCreated event) {
        // Business logic.
    }
}

@Component
public class OrderCreatedListener {
    private final EventProcessor<OrderCreated> processor;

    public OrderCreatedListener(
            EventProcessor<OrderCreated> processor) {
        this.processor = processor;
    }

    @RabbitListener(queues = "orders.created")
    public void receive(OrderCreated event) {
        processor.process(event);
    }
}
```

Here the **listener boundary accepts concrete `OrderCreated`**. Generics stay inside the service layer, where Spring resolves implementations via qualifiers, generic metadata, or bean wiring. With multiple implementations, use `@Qualifier` if injection becomes ambiguous.

### 4.3. `Message<List<T>>` Does Not Solve Dispatch Either

`org.springframework.messaging.Message<List<OrderCreated>>` carries generic type info in the Java signature, yet the actual payload object is still just a `List`. In multi-handler dispatch, method selection uses the **converted payload type** and converter/adapter metadata; never assume the list preserves a runtime `OrderCreated` element type to distinguish two handlers.

When classifying messages by business type, prefer:

1. Making **event type** an explicit part of the data contract.
2. Using **distinct DTOs** at the listener boundary.
3. Or **splitting queues/endpoints** when two message types have different lifecycles or reliability needs.
4. For generic wrappers, using controlled converters and type mappings to resolve concrete types before dispatch.

## 5. How `@RabbitHandler` Selection Works in Class-Level `@RabbitListener`

When placing `@RabbitListener` on a class and multiple `@RabbitHandler` annotations on methods, Spring AMQP tries to select **one handler matching the Java payload object produced by the converter**.

```mermaid
flowchart TD
    M["Message from RabbitMQ"] --> C["Convert body to Java payload"]
    C --> T{"Payload runtime type?"}
    T -->|"OrderCreated"| H1["onOrderCreated(OrderCreated)"]
    T -->|"PaymentCaptured"| H2["onPaymentCaptured(PaymentCaptured)"]
    T -->|"Other type"| D["Default @RabbitHandler<br/>if present"]
    T -->|"Multiple matching candidates"| A["Ambiguous dispatch<br/>error handling"]
```

Example:

```java
@Component
@RabbitListener(queues = "domain.events")
public class MultiMethodListener {

    @RabbitHandler
    public void onOrderCreated(OrderCreated event) {
        System.out.println("Order: " + event.orderId());
    }

    @RabbitHandler
    public void onPaymentCaptured(PaymentCaptured event) {
        System.out.println("Payment: " + event.paymentId());
    }

    @RabbitHandler(isDefault = true)
    public void onUnsupported(Object payload) {
        System.err.println(
                "Unsupported converted payload: " + payload.getClass());
    }
}
```

**`@RabbitHandler(isDefault = true)`** acts as a fallback handler when no matching typed handler is found. It **does not resolve ambiguities**: if multiple specialized handlers match, adding a default handler will not tell Spring which specialized branch to choose.

### 5.1. Selection Is by Type, Not Routing Key

Suppose two messages arrive:

```text
routingKey = order.created   payload class = OrderCreated
routingKey = order.updated   payload class = OrderCreated
```

If the class-level listener only has `@RabbitHandler void handle(OrderCreated event)`, **both messages go to the same method** despite differing routing keys. To branch by routing key, read `AmqpHeaders.RECEIVED_ROUTING_KEY` explicitly or separate queues/listener endpoints in your topology.

```java
@RabbitHandler
public void onOrder(
        OrderCreated payload,
        @Header(AmqpHeaders.RECEIVED_ROUTING_KEY) String routingKey) {

    if ("order.created".equals(routingKey)) {
        // Handle created.
    } else {
        // Review contract: same DTO, different routing key.
    }
}
```

`@Header` is a **secondary parameter** of the selected method. It **is not a discriminator** used to select among multiple `@RabbitHandler` methods sharing the same payload type.

### 5.2. Interface-Induced Ambiguity

Suppose a DTO implements two interfaces:

```java
interface Auditable { }
interface RetryableEvent { }

final class SpecialEvent
        implements Auditable, RetryableEvent { }
```

Two handlers:

```java
@RabbitHandler
public void onAuditable(Auditable event) { }

@RabbitHandler
public void onRetryable(RetryableEvent event) { }
```

`SpecialEvent` satisfies **both interfaces**. If the framework cannot resolve a single most-specific method, the listener throws an **ambiguous methods** error rather than picking randomly. In production design, **never rely on method declaration order** to break ties.

Solutions include adding an explicit `onSpecial(SpecialEvent event)` handler, building an explicit dispatcher after decoding the event type, or splitting queues/endpoints. Always test at runtime; class hierarchies and "most specific" resolution rules can vary across versions.

### 5.3. Superclass-Induced Ambiguity

For example, an event `PremiumOrderCreated extends OrderCreatedBase`. If the listener defines:

```java
@RabbitHandler
public void onBase(OrderCreatedBase event) { }

@RabbitHandler
public void onPremium(PremiumOrderCreated event) { }
```

In Java, a `PremiumOrderCreated` payload matches both signatures. While some dispatch paths pick the **more specific** handler, relying on deep inheritance hierarchies for handler routing is brittle—especially when combined with interfaces and converters.

For critical business flows, keep handlers on **non-overlapping payload types**, or use an explicit dispatcher. Never treat "it ran once" as proof that future subtypes will not introduce ambiguity.

### 5.4. Two Methods with the Same Payload Type but Different Headers

The snippet below is not valid overload dispatch for a class-level listener:

```java
@RabbitHandler
public void handleCreated(
        OrderCreated event,
        @Header("kind") String kind) { }

@RabbitHandler
public void handleUpdated(
        OrderCreated event,
        @Header("operation") String operation) { }
```

Both handlers take **payload `OrderCreated`**. The `kind` and `operation` headers are only parameters bound **after** selecting the handler. They do not imply a default rule sending messages with one header to one method.

Replace with:

```java
@RabbitHandler
public void onOrder(
        OrderCreated event,
        @Header(value = "operation", required = false)
        String operation) {

    switch (operation == null ? "" : operation) {
        case "CREATED" -> handleCreated(event);
        case "UPDATED" -> handleUpdated(event);
        default -> throw new IllegalArgumentException(
                "Unsupported operation: " + operation);
    }
}
```

Or split the events into `OrderCreated` and `OrderUpdated` with distinct schemas rather than overloading one DTO with multiple meanings.

## 6. Role of the Message Converter in Dispatch

A multi-handler listener does not inspect raw JSON/XML to guess Java classes. It uses the **Java payload after conversion**. Thus if the converter returns `String` or `byte[]` instead of the expected DTO, typed handlers will not be chosen even if the JSON fields are valid.

```text
RabbitMQ AMQP body: {"orderId":"O-42"}
       |
       +-- SimpleMessageConverter --> String or byte[]
       |                                  |
       |                                  +--> @RabbitHandler(String/byte[])
       |
       +-- JSON converter + type metadata --> OrderCreated
                                           |
                                           +--> @RabbitHandler(OrderCreated)
```

### 6.1. Inferred Types and Type Headers

When a method-level `@RabbitListener` has one concrete payload parameter, the framework infers the **target payload type** from the handler signature and passes it to the converter. In a **class-level listener with multiple `@RabbitHandler` methods**, there is no single target type to infer upfront.

With Jackson converters, many setups require **type metadata** in AMQP headers (like `__TypeId__` written by the converter) or a clearly defined mapping/envelope mechanism. When converters are inconsistently configured, the listener may receive a `Map`, `String`, or `byte[]` and fail to find a matching handler.

Never accept arbitrary Java class names from untrusted producers for unrestricted deserialization. Restrict allowed DTOs and prefer **contract-stable type IDs** rather than exposing internal class names across integration boundaries.

### 6.2. When to Split Listeners by Queue

If producer and consumer are independent services, each event has its own schema, and retry/DLX rules differ, the cleanest approach is usually:

```java
@RabbitListener(queues = "orders.created")
public void onCreated(OrderCreated event) { }

@RabbitListener(queues = "payments.captured")
public void onCaptured(PaymentCaptured event) { }
```

This gives you:

- Topology defines **which event type goes to which queue**.
- Each listener has **one clear target type**.
- Conversion or business errors for one event type rarely impact the other.
- Retry, dead-letter, concurrency, prefetch, and metrics can be tuned per queue.

Multi-method `@RabbitHandler` remains useful when multiple payload types genuinely share **the same queue and processing policy**, though it is not always the better choice.

## 7. Spring Boot Example: Multiple Handlers, JSON Format, and Type Metadata

The following example illustrates a class-level listener with **two handlers having non-overlapping payload types**, using a consistent Jackson converter on both publisher and listener.

### 7.1. Dependencies and Environment

With Gradle Groovy DSL:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
}
```

With Maven:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

This example uses Spring AMQP 3.x's `Jackson2JsonMessageConverter`. On newer Spring AMQP major versions, use the matching converter supported by that library; never mix classes across two major lines.

You can run RabbitMQ locally with Docker:

```bash
docker run -d --name rabbitmq-listener-dispatch-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

`src/main/resources/application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
```

`guest/guest` credentials are only for local learning environments per RabbitMQ policy. Real environments must use dedicated accounts and encrypted connections.

### 7.2. Two Unrelated DTOs

File `OrderCreated.java`:

```java
package com.example.listenerdispatch;

public record OrderCreated(String orderId, String customerId) {
}
```

File `PaymentCaptured.java`:

```java
package com.example.listenerdispatch;

public record PaymentCaptured(String paymentId, String orderId) {
}
```

These are two concrete Java records with no overlapping inheritance or interfaces at handler selection time, providing a clean starting point for testing dispatch.

### 7.3. One Exchange, One Queue, Multiple Routing Keys

File `ListenerTopology.java`:

```java
package com.example.listenerdispatch;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ListenerTopology {

    public static final String EXCHANGE = "demo.domain.events";
    public static final String EVENT_QUEUE = "demo.domain.handlers";

    @Bean
    TopicExchange domainExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue domainQueue() {
        return QueueBuilder.durable(EVENT_QUEUE).build();
    }

    @Bean
    Binding domainBinding(
            @Qualifier("domainQueue") Queue queue,
            @Qualifier("domainExchange") TopicExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with("#");
    }
}
```

The `#` binding on the topic exchange accepts all routing keys in the lab. **The routing key only decides whether messages enter the queue**, while which method runs inside the class-level listener depends on the **converted payload**.

### 7.4. Configuring the Converter on Both Template and Container

File `ListenerJsonConfiguration.java`:

```java
package com.example.listenerdispatch;

import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ListenerJsonConfiguration {

    @Bean
    MessageConverter amqpJsonConverter() {
        return new Jackson2JsonMessageConverter();
    }

    @Bean
    RabbitTemplate rabbitTemplate(
            ConnectionFactory connectionFactory,
            MessageConverter amqpJsonConverter) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMessageConverter(amqpJsonConverter);
        return template;
    }

    @Bean
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory,
            MessageConverter amqpJsonConverter) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setMessageConverter(amqpJsonConverter);
        return factory;
    }
}
```

Note how the listener factory uses **Boot's configurer** to inherit Boot-configured container settings (such as concurrency, prefetch, and compatible options) before setting the AMQP converter used by this example.

In real environments, configure a type mapper and trusted packages allowing only approved DTOs; this example puts producer and consumer in the same package to avoid cross-service class name mismatches. Multi-service systems should standardize **stable type IDs** or schema contracts instead of relying solely on generated Java class names in headers.

### 7.5. Class-Level Listener with Two `@RabbitHandler` Methods

File `DomainHandlers.java`:

```java
package com.example.listenerdispatch;

import org.springframework.amqp.rabbit.annotation.RabbitHandler;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
@RabbitListener(queues = ListenerTopology.EVENT_QUEUE)
public class DomainHandlers {

    @RabbitHandler
    public void onOrderCreated(
            OrderCreated event,
            @Header(AmqpHeaders.RECEIVED_ROUTING_KEY) String routingKey) {
        System.out.printf(
                "ORDER: id=%s customer=%s key=%s%n",
                event.orderId(), event.customerId(), routingKey);
    }

    @RabbitHandler
    public void onPaymentCaptured(PaymentCaptured event) {
        System.out.printf(
                "PAYMENT: id=%s order=%s%n",
                event.paymentId(), event.orderId());
    }

    @RabbitHandler(isDefault = true)
    public void onUnsupported(Object payload) {
        System.err.println(
                "Unexpected payload type: " + payload.getClass().getName());
    }
}
```

Points to observe:

- Both specialized handlers take **two distinct concrete DTO classes**.
- `@Header(AmqpHeaders.RECEIVED_ROUTING_KEY)` only lets the handler read metadata after selection.
- `onUnsupported` serves as a fallback for converted payloads that match no concrete handler. It does not handle JSON parse errors or type-mapper failures occurring **before handler selection**.

When using this class with AOP, keep the listener free of complex proxies and delegate to separate business services carrying `@Transactional` or required advice.

### 7.6. Producer Sending Two Events to the Same Queue

File `DomainPublisher.java`:

```java
package com.example.listenerdispatch;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class DomainPublisher {

    private final RabbitTemplate rabbitTemplate;

    public DomainPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishExamples() {
        rabbitTemplate.convertAndSend(
                ListenerTopology.EXCHANGE,
                "order.created",
                new OrderCreated("ORD-42", "CUS-7"));

        rabbitTemplate.convertAndSend(
                ListenerTopology.EXCHANGE,
                "payment.captured",
                new PaymentCaptured("PAY-99", "ORD-42"));
    }
}
```

`RabbitTemplate` uses the JSON converter; in the same application, compatible type metadata lets the listener reconstruct both DTOs cleanly. If an external producer sends identical JSON bodies without type headers, **fix the converter/mapping** rather than expecting Spring to infer DTOs from routing keys.

### 7.7. Running the Application

File `ListenerDispatchApplication.java`:

```java
package com.example.listenerdispatch;

import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
@EnableRabbit
public class ListenerDispatchApplication {

    public static void main(String[] args) {
        SpringApplication.run(ListenerDispatchApplication.class, args);
    }

    @Bean
    ApplicationRunner publishOnce(DomainPublisher publisher) {
        return args -> publisher.publishExamples();
    }
}
```

Run using your project's build tool:

```bash
./mvnw spring-boot:run
# Or:
./gradlew bootRun
```

Once `RabbitAdmin` declares the queue/exchange/binding and the listener deserializes the payloads, expected logs are:

```text
ORDER: id=ORD-42 customer=CUS-7 key=order.created
PAYMENT: id=PAY-99 order=ORD-42
```

**Do not treat log order as a system guarantee** when concurrency increases, messages requeue, or consumers process asynchronously. This lesson observes **method dispatch**, not end-to-end ordering guarantees.

## 8. Error-Prone Designs and How to Rewrite Them

### 8.1. Two Handlers Both Taking `Object`

Invalid dispatch design:

```java
@RabbitHandler
public void handleOrder(Object body) { }

@RabbitHandler
public void handlePayment(Object body) { }
```

Both accept the exact same `Object` payload type. Renaming the methods does not make them distinct payload handlers. Replace them with two concrete DTOs, or use **one** `@RabbitHandler` taking `Object` and dispatching explicitly on a validated event type.

### 8.2. Headers Are Not Used to Select Handlers

Wrong expectation:

```java
@RabbitHandler
public void onCreated(
        String payload,
        @Header("eventType") String eventType) { }

@RabbitHandler
public void onCancelled(
        String payload,
        @Header("eventAction") String action) { }
```

Since both accept `String`, differing headers do not resolve the ambiguity. Fix this by using a **single `String` handler** that reads the expected header and dispatches, using a converter producing two distinct DTOs, or splitting queues.

### 8.3. Omitting Type Headers with Multiple DTOs

If a producer sends JSON bytes without type info while the listener defines `OrderCreated` and `PaymentCaptured` handlers, the converter will not know which class to instantiate. Do not try to work around it with `@Header("type")` on two methods; instead:

1. Standardize the format and **stable type IDs** across producer and consumer.
2. Configure the converter to allow only approved DTOs.
3. Or route the two event types to two separate queues so each listener has an explicit target type.

### 8.4. `final` Listener Class with CGLIB

For instance, a `final` class annotated with an AOP annotation requiring class-based proxies. CGLIB cannot subclass that class. If an AOP proxy is needed, remove `final`, move advice to a separate proxied service, or choose an appropriate proxy strategy. Never disable AOP just to make an error vanish when transactions or security are genuinely needed.

### 8.5. Proxy Interface Missing the Listener Method

If the target class is JDK-proxied and the listener method exists only on the implementation, Spring may fail to invoke it through the proxy. Add the method to the interface, change proxy strategy, or—better yet—extract a thin listener adapter that calls the proxied service.

## 9. Conversion, Dispatch, and Acknowledgement Errors

A failing handler directly impacts **consumer acknowledgements**, retries, and dead-lettering.

```mermaid
flowchart TD
    Q[("Queue")] --> CONV{"Deserialize payload"}
    CONV -->|"Success"| SELECT{"Select @RabbitHandler"}
    CONV -->|"Conversion error"| ERROR["Container error handling"]
    SELECT -->|"Exactly one method"| BUSINESS["Invoke handler"]
    SELECT -->|"No match / ambiguous method"| ERROR
    BUSINESS -->|"Success"| ACK["Ack per container mode"]
    BUSINESS -->|"Exception"| ERROR
    ERROR -->|"Requeue per policy"| Q
    ERROR -->|"Reject without requeue"| D["DLX / DLQ if configured"]
```

Key distinctions:

1. **Conversion errors** happen before selecting `@RabbitHandler`; a fallback handler cannot rescue bytes that failed to deserialize.
2. **Ambiguous handler errors** mean the framework could not decide on a single handler after getting a Java payload; this is not an exchange/queue binding error.
3. **In-handler errors** occur after method selection; depending on the container, exceptions trigger requeue, retries, or dead-lettering.
4. Under Spring AMQP's common `AcknowledgeMode.AUTO`, the container manages ack/nack based on execution outcome. Never call `basicAck` yourself unless configured for `MANUAL`.
5. **Infinite retries** on schema-incompatible messages or ambiguous handlers will never magically make the data valid.

For high reliability, separate **permanent errors** (malformed JSON, unsupported events, dispatch ambiguity) from **transient errors** (database/network timeouts) so you can configure appropriate retries, backoff, and DLX rules.

### 9.1. Do Not Use `@Async` to Fix Dispatch Issues

Some apps see slow listeners and slap `@Async` on the handler. That **cannot fix** proxy, multi-handler, or generic conversion issues; instead, it alters when the method returns relative to container acknowledgement.

For concurrency, tune `concurrency`, `prefetch`, listener container factories, queue counts, and idempotency. Use framework-supported async return types when appropriate while verifying ack and error propagation in your exact version.

## 10. Step-by-Step Handler Selection Diagnostics

When messages enter the queue yet the right method does not run, follow this sequence:

| Step | Question | Tools / Observations |
|---|---|---|
| 1 | Was the message routed to the queue? | RabbitMQ Management: exchanges, bindings, queue metrics |
| 2 | Does the listener container have active consumers? | Consumer count, Spring startup logs |
| 3 | What is the AMQP message's content type? | `MessageProperties.contentType`, test payload sample |
| 4 | Which runtime payload class does the converter produce? | Log payload type in converter or converter unit test |
| 5 | Are type headers/contracts right? | `__TypeId__` or stable event type + mapping |
| 6 | How many `@RabbitHandler` methods match in the class-level listener? | List parameter types and superclass/interface relationships |
| 7 | Is the bean AOP-proxied? | Spring AOP inspection in tests, JDK vs. CGLIB proxy type |
| 8 | Is the handler callable through the proxy? | Interface methods, `final`/`private`, annotation placement |
| 9 | How does the container handle exceptions? | Retry/requeue, DLX, listener error logs |
| 10 | Does a fix hold across restarts? | Integration test with the exact converter/proxy configuration |

Helpful diagnostic log example:

```text
queue=domain.events
contentType=application/json
declaredEventType=order.created
convertedPayloadClass=com.example.listenerdispatch.OrderCreated
listenerBeanProxyType=CGLIB
selectedHandler=DomainHandlers.onOrderCreated
deliveryRedelivered=false
```

This is a **desired log template**, not a format Spring AMQP emits automatically. Avoid printing full payloads or sensitive headers, and never put high-cardinality event IDs into metric labels.

## 11. What Should Unit Tests and Integration Tests Verify?

**Converter unit test:** serialize and deserialize both DTOs; assert the Java payload class returned by `fromMessage(...)` is `OrderCreated` or `PaymentCaptured`, not just that the JSON syntax is valid.

**Proxy context test:** boot the Spring context with the relevant AOP annotations, verify the listener bean is registered, and confirm the handler method can be invoked while proxies are active. A unit test calling `new DomainHandlers()` directly **will never catch** JDK proxy errors.

**RabbitMQ integration test:** against a test broker, verify sequentially:

1. Publish an `OrderCreated`, wait and observe `onOrderCreated`.
2. Publish a `PaymentCaptured`, wait for `onPaymentCaptured`.
3. Publish a message with a valid content type yet missing type metadata to observe converter handling.
4. Publish an unsupported event and verify fallback or rejection policy.
5. To verify ambiguity behavior, write a **test-only** listener with two interface handlers matching one payload, and assert the framework's dispatch error.
6. When `@Transactional`/AOP is present, confirm advice genuinely runs through the bean proxy instead of merely checking the method was called.

**Never use poison messages or production data** to test handler failures. For error tests, set bounded retries and dedicated DLQs to avoid infinite requeue loops.

### Verifying via Listener ID

You can assign a stable ID to the endpoint:

```java
@RabbitListener(
        id = "domainEventsListener",
        queues = "domain.events")
```

The ID helps look up the exact listener container in `RabbitListenerEndpointRegistry` and operational logs/metrics. However, an endpoint ID **does not resolve `@RabbitHandler` ambiguity**; that remains a payload type and method dispatch concern.

## 12. Summary Table of Issues and Fixes

| Symptom | Possible Cause | Priority Fix |
|---|---|---|
| Listener method cannot be invoked on JDK proxy | Method exists only on implementation, missing from interface | Expose method on interface or extract thin listener adapter; consider class-based proxy |
| `final` method receives no advice | Class-based proxy cannot override | Use non-final methods or move advice to a separate service |
| Handler runs, yet transaction does not start | Self-invocation or annotation placed where proxy does not intercept | Call service bean through proxy; test real transactions |
| Two `@RabbitHandler` methods both take `String` | Same payload type, distinguished only by name/headers | Keep one handler or split into two DTOs/queues |
| Two handlers take two interfaces, payload implements both | Multiple matching candidates | Use concrete payload handler or explicit dispatcher |
| `handle(List<A>)` and `handle(List<B>)` fail to compile | Java type erasure | Use concrete wrappers / distinct methods / separate endpoints |
| Specialized handler skipped; fallback receives `Map`/`String` | Converter did not produce expected DTO | Check type headers, content type, allowed types, and converter |
| No matching handler despite valid message | Runtime payload class does not match method | Align data contract and converter |
| Default handler does not run on corrupt JSON | Conversion fails before dispatch | Handle via error handler, retry/DLX; do not rely on fallback |
| Message requeued endlessly on handler selection error | Retry/requeue applied to permanent errors | Classify fatal errors, cap retries, and configure DLQ |
| Multiple listeners on one queue, inconsistent outcomes | Competing consumers, concurrency, or mismatched versions | Align contracts across consumers or split queues |
| Different `eventType` headers always hit the same method | Handler selection uses payload type, not headers by default | Dispatch inside one method or split DTOs/endpoints |

## 13. Self-Check Questions and Practice Exercises

### Question 1. How does `@RabbitListener` on a method differ from on a class?

**Answer:** On a method, it declares **one direct handler method** for the endpoint. On a class combined with `@RabbitHandler` on methods, the framework picks the handler based on the **converted payload type**. The two approaches are not interchangeable in all respects.

### Question 2. Does a JDK proxy automatically expose every public method of the implementation?

**Answer:** No. A JDK dynamic proxy only exposes methods from the **interfaces** implemented by the proxy. Implementation-only methods do not appear on the proxy.

### Question 3. Can you declare two `@RabbitHandler` methods taking `List<OrderCreated>` and `List<PaymentCaptured>` with the same method name?

**Answer:** Java rejects it with a name clash due to **type erasure**: both parameters erase to raw `List`. Even with different method names, class-level runtime dispatch should not rely on generic container element types to distinguish events.

### Question 4. Two handlers take the same `OrderCreated`, each with a different `@Header`. Will the framework pick by header?

**Answer:** Not by default in multi-method `@RabbitHandler` dispatch. Handlers are picked by payload type; `@Header` binds parameters **after** method selection.

### Question 5. The converter returns `String` while the class has `@RabbitHandler(OrderCreated)`. What happens?

**Answer:** The `OrderCreated` handler does not match a `String` payload. If a suitable default handler exists, the fallback runs; otherwise, a no-matching-method error occurs. Configure the converter to produce the DTO.

### Question 6. Does `@RabbitHandler(isDefault = true)` resolve all ambiguities?

**Answer:** No. The default handler only runs when **no specialized handler matches**, not to arbitrate when two specialized handlers both match the same payload.

### Question 7. Why isn't a unit test calling `new MyListener().handle(...)` directly sufficient?

**Answer:** It bypasses RabbitMQ delivery, AMQP conversion, the listener adapter, Spring bean proxies, and error handling. Issues tied to JDK/CGLIB proxies or multi-handler dispatch only surface in proper context/integration tests.

### Question 8. Why isn't adding `@Async` a fix for handler selection?

**Answer:** `@Async` alters method execution via AOP; it does not redefine payload types or `@RabbitHandler` selection rules. It can also complicate acknowledgements and error propagation.

### Hands-On Exercises

Starting from the `DomainHandlers` example:

1. Add a `@RabbitHandler` accepting `String` and send a text message with the test publisher. Observe the converter and which handler runs.
2. Replace both records with a single `DomainEvent` wrapper and try adding two `@RabbitHandler` methods accepting that wrapper with different headers. Predict why handler selection becomes ambiguous.
3. Split `OrderCreated` and `PaymentCaptured` onto two separate queues/listeners; compare converter setup and error behavior when one DTO changes schema.
4. Move `@Transactional` logic into an injected service, then verify via an integration test that the transaction actually activates when the listener invokes the service.
5. Lower retry attempts in a lab environment and confirm the DLQ receives conversion/dispatch failures per the configured policy.

## 14. References

- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): using `@RabbitListener`, class-level listeners, and `@RabbitHandler`.
- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): conversion, inferred types, and type metadata.
- [Spring Framework — Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html): JDK/CGLIB proxies, `final`/`private`, and self-invocation.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): containers, acknowledgements, concurrency, and error handling.

## Key Takeaways

- **`@RabbitListener` on a method** declares a single listener method; **`@RabbitListener` on a class combined with `@RabbitHandler`** chooses methods primarily by the converted Java payload type.
- **JDK proxies expose only interface methods**; class-based proxies are constrained by `final` classes/methods. Separating a thin listener adapter from AOP services is usually easier to test.
- **Java type erasure** prevents `List<A>` and `List<B>` from acting as distinct runtime payload types for dispatch; generics do not replace explicit type metadata.
- **`@Header` is not a default `@RabbitHandler` discriminator**. Two handlers sharing a payload type or overlapping interfaces cause ambiguous selection.
- **The converter determines the runtime payload type**. For multi-handler JSON listeners, align type metadata, schemas, and allowed types; conversion failures occur before handler selection.
- **A default handler is only a fallback**—it cannot fix conversion errors or ambiguous matches.
- Reliability requires **proper routing, consumer acknowledgements, bounded retries, dead-lettering, transactions, and system observability**, not merely checking whether a listener method runs.
