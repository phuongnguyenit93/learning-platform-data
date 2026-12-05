# @Payload, Data Validation, and Pre-Invocation Errors

## 1. The Problem: A Message Reached the Queue, Yet the Listener Never Ran

In a **Spring AMQP** system using RabbitMQ, the producer sends commands via `RabbitTemplate`; exchanges and bindings route commands into queues; and a listener declared with `@RabbitListener` receives and processes them. A confusing situation often arises where RabbitMQ has delivered the message to the consumer, yet the very first log line inside the listener method **never appears**:

~~~java
@RabbitListener(queues = "orders.commands.q")
public void handle(@Payload @Valid PlaceOrderCommand command) {
    System.out.println("ENTERED LISTENER: " + command.orderId());
    // Does not reach here if JSON cannot be converted to PlaceOrderCommand
    // or @Payload fails the configured validation step.
}
~~~

This can happen when:

1. The payload is invalid JSON, has the wrong `contentType`, or cannot be mapped to the DTO.
2. The payload converts into the DTO, but its values violate `@NotBlank`, `@Positive`, `@Valid`, etc.
3. The method requires a mandatory header that the message lacks, or a parameter cannot be resolved.
4. The listener adapter cannot match an appropriate method for the message.

These errors happen in **Spring's reception, conversion, and argument-resolution layer**, meaning **before the business method is invoked**. Therefore, writing a `try/catch` inside the method body alone is **not enough**. You need to understand `@Payload`, the conversion pipeline, Bean Validation, the listener container error handler, and how RabbitMQ handles ACK/NACK/requeue/dead-lettering.

This lesson in the **Declarative Listeners** chapter guides you through setting up a reliable pipeline for **Spring AMQP + RabbitMQ AMQP 0-9-1**. The focus is distinguishing between:

- **Technically and structurally valid payloads** that the method can receive.
- **Data valid against declarative constraints** before processing begins.
- **Business success** after the method executes.

These three are distinct and must never be assumed just because a message entered the queue.

## 2. The Pipeline of a `@RabbitListener`

For a method-level listener, the path typically involves two conversion layers: from **AMQP Message** to a Java payload, and from **Spring Messaging Message** to the method parameters.

~~~mermaid
flowchart TD
    P["Producer RabbitTemplate<br/>JSON body + properties"]
    Q["RabbitMQ exchange → queue"]
    C["Listener container receives delivery"]
    M["AMQP MessageConverter<br/>byte[] → object/DTO"]
    R["HandlerMethodArgumentResolver<br/>@Payload, @Header, @Headers"]
    V{"Bean Validation<br/>@Valid / @Validated?"}
    H["Invoke @RabbitListener method"]
    DB["Business processing / transaction"]
    ACK["Container consumer ACK"]
    E["Pre-invocation error<br/>conversion / argument / validation"]
    EX["In-method error"]
    EH["Error handling<br/>reject/requeue/DLX per policy"]
    P --> Q --> C --> M --> R --> V
    M -. "fails" .-> E
    R -. "fails" .-> E
    V -- "invalid" --> E
    V -- "valid" --> H --> DB --> ACK
    DB -. "exception" .-> EX --> EH
    E --> EH
~~~

This is the conceptual flow for `@RabbitListener` with a payload converted before invocation. In Spring AMQP, the **exact execution order** also depends on the converter, method signature, adapter, type metadata, and configuration. In some cases the message adapter converts directly to the inferred method parameter type; in others, an additional conversion happens at the Spring Messaging layer.

| Stage | What Is Checked? | Potential Failures | Is the Method Called? |
| --- | --- | --- | --- |
| Delivery reception | Queue, consumer, channel, RabbitMQ delivery | Connection drop, consumer cancelled | No, if delivery does not reach the adapter. |
| AMQP message conversion | `contentType`, JSON syntax, DTO, type mapping | `MessageConversionException`, Jackson/serialization errors | Usually no. |
| Argument resolution | `@Payload`, `@Header`, method parameter types | Missing header, cannot convert argument, no matching handler | No. |
| Bean Validation | `@Valid`/`@Validated` with a registered validator | `MethodArgumentNotValidException` or its wrapper | No. |
| Listener body | DB, API, domain invariants, transactions, side effects | Business exceptions, DB timeout | Yes, though it may fail. |
| Delivery acknowledgement | ACK/NACK/reject per container and ack mode | Connection lost, ACK fails to reach broker | Completion does not guarantee the broker received the ACK. |

**Key point:** a pre-invocation error is still a **delivery processing error**, and the listener container/error handler must decide what to do with the message. It does not automatically turn into a publisher confirm NACK: publisher confirms belong to the producer publishing to RabbitMQ.

## 3. What Does `@Payload` Do?

### 3.1. Marking the Parameter That Receives the Message Content

`@Payload` belongs to Spring Messaging:

~~~java
import org.springframework.messaging.handler.annotation.Payload;

public void handle(@Payload PlaceOrderCommand command) {
    // command receives the payload value after conversion.
}
~~~

This annotation tells the framework that the `command` parameter is the **payload**, distinct from header metadata or the raw AMQP `Message`.

For a simple listener method with a single non-infrastructure parameter, Spring usually infers that parameter as the payload **even without writing `@Payload`**:

~~~java
@RabbitListener(queues = "orders.commands.q")
public void handle(PlaceOrderCommand command) {
    // Can receive the payload via @RabbitListener's inference mechanism.
}
~~~

Writing `@Payload` explicitly is helpful when the method also includes `@Header`, `@Headers`, or when you want to make the listener contract clear to readers.

### 3.2. `@Payload` Does Not Automatically Validate Data

These two declarations:

~~~java
public void handle(@Payload PlaceOrderCommand command) { ... }
~~~

and:

~~~java
public void handle(@Payload @Valid PlaceOrderCommand command) { ... }
~~~

**Are not equivalent.** `@Payload` identifies the payload mapped into the parameter. `@Valid` asks **Bean Validation** to check constraints on the DTO **if a validator has been configured for listener argument resolution**.

`@Payload` also does not automatically convert arbitrary byte arrays into DTOs. You need a suitable `MessageConverter`: for example, a JSON converter for JSON, rather than relying on the default `SimpleMessageConverter` to handle complex objects.

### 3.3. `required=true`, `required=false`, and Null Values

`@Payload` has a `required` attribute, which defaults to `true`:

~~~java
public void handle(@Payload(required = false) PlaceOrderCommand command) {
    // Even though missing payload is allowed, still handle command == null.
}
~~~

Setting `required=false` **does not turn syntactically invalid JSON into valid JSON**; conversion can fail **before** checking whether the payload is required. For business commands like placing an order, keep the payload required and fail clearly rather than letting `null` slip into services.

### 3.4. Distinguishing `@Payload`, `@Header`, and Raw `Message`

~~~java
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.messaging.handler.annotation.Payload;

@RabbitListener(queues = "orders.commands.q")
public void handle(
        @Payload @Valid PlaceOrderCommand command,
        @Header(name = "x-request-id", required = false) String requestId) {
    // command: business data; requestId: application header.
}
~~~

If `@Header(required=true)` requests a header that is absent, argument resolution fails before the method is called. With a raw `org.springframework.amqp.core.Message`, the application can read `getBody()` and `getMessageProperties()` manually, but it must handle parsing/validation itself instead of going through payload conversion.

**Do not confuse `@Payload` with Spring MVC's `@RequestBody`.** Both deal with data binding, but operate in completely different transport pipelines.

## 4. Data Validation Layers: What Can Be Checked Where?

A JSON message can be **syntactically valid** yet invalid for business rules. Separate the validation layers:

| Layer | Error Example | Mechanism | Detectable Before Calling Method? |
| --- | --- | --- | --- |
| Transport/protocol | Message undelivered, channel closed | RabbitMQ/client/container | Yes, before method invocation. |
| Content/serialization | Corrupt JSON; numeric field contains an object; unknown converter type | `MessageConverter`, Jackson | Yes. |
| DTO structure | Missing required field, blank string, negative number | Bean Validation: `@NotNull`, `@NotBlank`, `@Positive` | Yes, if a validator is enabled. |
| Schema/contract | Unsupported `schemaVersion`, wrong event type | Converter/type mapping or custom validator | Possibly, depending on integration point. |
| Business rules | Order already paid, out of stock, insufficient balance | Service/domain/DB | Usually inside the method or called service. |
| Side effects | DB timeout, downstream HTTP error | Transaction/retry policy | Only occurs during actual execution. |

**Distinction:** business invariants can sometimes live in custom validators, but Bean Validation fits best for **input contracts** that do not depend on mutable state. Rules like "customer still has enough credit at commit time" require transactions and domain services—they cannot be guaranteed by `@Valid` prior to method invocation.

## 5. DTOs with Bean Validation Constraints

Example command for placing an order using Java 17 records:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Positive;
import java.math.BigDecimal;
import java.util.List;

public record OrderLine(
        @NotBlank String sku,
        @Positive int quantity
) {}

public record PlaceOrderCommand(
        @NotBlank String commandId,
        @NotBlank String orderId,
        @NotNull @DecimalMin("0.01") BigDecimal total,
        @NotBlank @Pattern(regexp = "[A-Z]{3}") String currency,
        @NotEmpty List<@Valid OrderLine> lines
) {}
~~~

The constraints check:

- `commandId` and `orderId` must not be null or whitespace-only.
- `total` is required and at least `0.01`; unlike `@Positive` if small decimal bounds are needed.
- `currency` is a three-uppercase-letter string (a **format** check only; it does not verify the currency code actually exists).
- `lines` is non-empty; `@Valid` on the list element type validates every `OrderLine`, ensuring `quantity > 0`.

Valid JSON:

~~~json
{
  "commandId": "cmd-1001",
  "orderId": "ORD-1001",
  "total": 250000.00,
  "currency": "VND",
  "lines": [
    {"sku": "BOOK-001", "quantity": 2}
  ]
}
~~~

JSON that is **syntactically valid but violates constraints**:

~~~json
{
  "commandId": "",
  "orderId": " ",
  "total": -100,
  "currency": "vn",
  "lines": [
    {"sku": "", "quantity": 0}
  ]
}
~~~

The second JSON deserializes into `PlaceOrderCommand`, yet must be blocked at the validation step **if a validator has been wired into the listener**.

### 5.1. `@NotNull` vs. `@NotBlank` vs. `@NotEmpty`

| Constraint | Common Target | Key Detail |
| --- | --- | --- |
| `@NotNull` | Any reference type | Only forbids `null`; allows empty strings. |
| `@NotBlank` | `String` / `CharSequence` | Forbids `null` and whitespace-only strings. |
| `@NotEmpty` | String, collection, map, array | Forbids `null`/empty, but does not validate element contents. |
| `@Positive` | Numbers | Must be greater than 0; for money, `@DecimalMin` is often used. |
| `@Pattern` | Strings | Checks regex; does not verify a business entity exists. |
| `@Valid` | Nested DTOs / container elements | Enables cascading validation; requires constraints on child DTOs. |

If you want to verify that the total equals the sum of line items, that is **cross-field validation** or domain validation; you can write a custom class-level constraint, but the service still needs to recalculate/reconcile against product prices stored in the database.

## 6. Configuring Spring Boot, JSON Converter, and Validator

The example below targets **Spring Boot 3.x**, **Spring AMQP 3.x**, Java 17+, and RabbitMQ **AMQP 0-9-1**. In Spring AMQP 4.x, JSON converters moved toward Jackson 3; pick the API matching your project version and never mix Jackson 2 and Jackson 3 packages.

### 6.1. Dependencies

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    implementation 'org.springframework.boot:spring-boot-starter-json'
    implementation 'org.springframework.boot:spring-boot-starter-validation'
}
~~~

These three dependencies serve three distinct roles:

1. `starter-amqp`: `RabbitTemplate`, `@RabbitListener`, listener containers, and RabbitMQ interaction.
2. `starter-json`: Jackson JSON support for DTO bodies; may also be brought in transitively via another starter.
3. `starter-validation`: Jakarta Validation API and provider (typically Hibernate Validator) so `@NotBlank`, `@Positive`, etc. actually execute.

**Having `@Valid` in code without a validation provider or without configuring a validator for the listener** means you cannot assume payloads are being validated.

### 6.2. Connection and Test Policy Choices

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
~~~

In this learning example, `default-requeue-rejected: false` prevents hot loops when messages are rejected. **Do not copy this straight into production** without error classification: without retry advice or a custom error policy, even transient exceptions like DB timeouts could be rejected without requeuing.

`acknowledge-mode: auto` here means **Spring container AUTO**, where the container sends consumer ACKs **after the listener succeeds**; it is not RabbitMQ `autoAck=true`. When errors happen before or inside the method, the container decides reject/requeue according to its error handling.

### 6.3. Declaring the Jackson JSON Converter

~~~java
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderJsonConfiguration {

    @Bean
    Jackson2JsonMessageConverter jackson2JsonMessageConverter() {
        return new Jackson2JsonMessageConverter();
    }
}
~~~

In Spring Boot 3.x, the converter bean can be auto-configured onto the Boot-managed `RabbitTemplate` and listener container factory. If your app defines a custom `RabbitTemplate` or custom container factory, **verify and attach the message converter to those beans**; otherwise the producer might send JSON while the listener still uses another converter.

In Spring AMQP 4.x, use the corresponding converter:

~~~java
// Spring AMQP 4.x: equivalent idea, using Jackson 3.
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;

@Bean
JacksonJsonMessageConverter jsonMessageConverter() {
    return new JacksonJsonMessageConverter();
}
~~~

This snippet is a **version-specific alternative**, not to be placed alongside a Jackson 2 bean in the same real configuration.

### 6.4. Enabling Bean Validation for `@RabbitListener` Arguments

An explicit way is supplying `DefaultMessageHandlerMethodFactory` with a `Validator` to `RabbitListenerEndpointRegistrar`:

~~~java
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.annotation.RabbitListenerConfigurer;
import org.springframework.amqp.rabbit.config.RabbitListenerEndpointRegistrar;
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.handler.annotation.support.DefaultMessageHandlerMethodFactory;
import org.springframework.validation.Validator;

@Configuration
@EnableRabbit
public class RabbitMethodValidationConfiguration
        implements RabbitListenerConfigurer {

    private final Validator validator;

    public RabbitMethodValidationConfiguration(Validator validator) {
        this.validator = validator;
    }

    @Override
    public void configureRabbitListeners(
            RabbitListenerEndpointRegistrar registrar) {
        DefaultMessageHandlerMethodFactory factory =
                new DefaultMessageHandlerMethodFactory();
        factory.setValidator(validator);
        factory.afterPropertiesSet();
        registrar.setMessageHandlerMethodFactory(factory);
    }
}
~~~

With `spring-boot-starter-validation`, Spring Boot 3.x usually provides an injectable `Validator` bean. If none exists in your environment, you can declare `LocalValidatorFactoryBean` per Spring Validation docs. Alternative configuration mechanisms via registrar/handler method factory can vary across versions, but the principle remains **wiring a validation provider into listener argument resolution**, not merely annotating the DTO with `@Valid`.

**Distinguish the two pieces of configuration:**

- `Jackson2JsonMessageConverter` handles **converting bytes into the DTO**.
- `DefaultMessageHandlerMethodFactory#setValidator(...)` handles **validating the DTO before invoking the listener method**.

Neither replaces the other. When a DTO deserializes cleanly yet violates `@NotBlank`, the expected error is a validation error, not a JSON syntax error.

## 7. Declaring Topology and a Validated Listener

### 7.1. Exchange, Queue, Binding, and DLQ

Declare a command queue and a dead-letter queue to observe rejected messages:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderListenerTopology {
    public static final String EXCHANGE = "orders.commands";
    public static final String ROUTING_KEY = "orders.place";
    public static final String QUEUE = "orders.commands.q";
    public static final String DLX = "orders.dlx";
    public static final String DLQ = "orders.invalid.q";

    @Bean
    DirectExchange ordersCommandsExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    DirectExchange ordersDlx() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue ordersCommandsQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("orders.invalid")
                .build();
    }

    @Bean
    Queue ordersInvalidQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding ordersCommandsBinding(
            Queue ordersCommandsQueue, DirectExchange ordersCommandsExchange) {
        return BindingBuilder.bind(ordersCommandsQueue)
                .to(ordersCommandsExchange)
                .with(ROUTING_KEY);
    }

    @Bean
    Binding ordersInvalidBinding(
            Queue ordersInvalidQueue, DirectExchange ordersDlx) {
        return BindingBuilder.bind(ordersInvalidQueue)
                .to(ordersDlx)
                .with("orders.invalid");
    }
}
~~~

In a learning environment, `RabbitAdmin` can declare these topology beans upon connecting to RabbitMQ. RabbitMQ dead-letters messages rejected without requeuing **if the queue has a properly declared DLX**. If the DLX or DLQ binding is wrong, messages will not land where expected for inspection.

**Operational note:** RabbitMQ recommends considering **policies** for DLX instead of hardcoding `x-dead-letter-exchange` in queue arguments when flexible production changes are needed. The example above favors being self-contained for practice.

### 7.2. Listener Protected by `@Payload @Valid`

~~~java
import jakarta.validation.Valid;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Component;

@Component
public class PlaceOrderListener {

    private final OrderApplicationService orderService;

    public PlaceOrderListener(OrderApplicationService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(queues = OrderListenerTopology.QUEUE)
    public void handle(@Payload @Valid PlaceOrderCommand command) {
        // Only reaches here if conversion and configured validation succeed.
        orderService.placeOrder(command);
    }
}
~~~

`OrderApplicationService` is the application's business service: performing idempotency by `commandId`, checking DB records, saving the order, and committing the transaction. The full service implementation is omitted since this lesson focuses on **pre-processing before the listener method is invoked**.

With the setup in Section 6:

1. Valid JSON, DTO passes constraints → invokes `handle(...)` and runs business logic.
2. Malformed JSON / cannot deserialize → converter error **before** `handle(...)`.
3. JSON parses into DTO, but `orderId=""` or `quantity=0` → Bean Validation error **before** `handle(...)`.
4. Valid JSON and Bean Validation passes, but DB reports the order already exists → error **inside the service**; must be handled via idempotency or dedicated exception classification.

### 7.3. Sample Producer

~~~java
import java.math.BigDecimal;
import java.util.List;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class PlaceOrderPublisher {

    private final RabbitTemplate rabbitTemplate;

    public PlaceOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void sendValidCommand() {
        PlaceOrderCommand command = new PlaceOrderCommand(
                "cmd-1001",
                "ORD-1001",
                new BigDecimal("250000.00"),
                "VND",
                List.of(new OrderLine("BOOK-001", 2))
        );
        rabbitTemplate.convertAndSend(
                OrderListenerTopology.EXCHANGE,
                OrderListenerTopology.ROUTING_KEY,
                command,
                message -> {
                    message.getMessageProperties().setMessageId(command.commandId());
                    return message;
                }
        );
    }
}
~~~

The JSON converter configured on `RabbitTemplate` serializes the command to JSON. If a `String` is sent using the default converter while a DTO is expected on the receiving end, check `contentType`, encoding, and the actual converters, not just the queue name.

## 8. Errors Occurring Before the Method: Where Does `try/catch` Go?

### 8.1. Why `try/catch` Inside `handle` Is Not Enough

The following **only catches exceptions thrown after the method has started**:

~~~java
@RabbitListener(queues = "orders.commands.q")
public void handle(@Payload @Valid PlaceOrderCommand command) {
    try {
        processOrder(command);
    } catch (Exception exception) {
        // Cannot catch JSON converter or @Valid errors occurring before invocation.
        throw exception;
    }
}
~~~

When the converter fails to build `PlaceOrderCommand`, or the validator rejects the payload, Spring cannot call `handle(...)` yet. Consequently, the exception never enters that `try/catch` block.

The error may be wrapped in `ListenerExecutionFailedException` or identified via a deeper cause such as `MessageConversionException`, `MethodArgumentNotValidException`, or `MessageHandlingException`. Exact class names and wrappers can differ across stages and Spring AMQP versions; always inspect the **root cause**, not just the outermost exception type.

### 8.2. Container `ErrorHandler`

The listener container uses an `ErrorHandler` mechanism to deal with exceptions raised during reception and listener invocation. In standard Spring AMQP setups, `ConditionalRejectingErrorHandler` identifies certain **fatal exceptions** (such as conversion/argument errors) and wraps them in `AmqpRejectAndDontRequeueException`, causing the message to be rejected without requeuing.

That is why malformed JSON can go straight to the DLQ while a database exception under another configuration might be requeued or retried. **Never assume every error shares the same policy**; verify the active error handler, ack mode, `defaultRequeueRejected`, retry advice, and DLX.

| Case | Usually Belongs to Layer | Recommended Handling |
| --- | --- | --- |
| Malformed JSON syntax | Converter | Reject without requeue; log root cause; dead-letter if DLX exists. |
| Cannot map JSON to DTO type | Converter/type mapping | Check schema/converter; reject/DLQ; avoid hot retries for permanent failures. |
| DTO violates `@Valid` | Argument validation | Reject/DLQ or record contract violation per policy; skip business execution. |
| Missing `@Header(required=true)` | Argument resolution | Fix producer contract; reject/DLQ if message cannot self-heal. |
| DB timeout / downstream network failure | Method/service | Bounded retries with backoff; route to DLQ after max attempts. |
| Unrecoverable business rule violation | Method/service | Do not requeue endlessly; classify business failure and handle separately. |

### 8.3. `RabbitListenerErrorHandler` vs. Container `ErrorHandler`

Spring AMQP lets you declare `@RabbitListener(errorHandler = "...")` to attach a `RabbitListenerErrorHandler` at the adapter layer when a listener invocation fails. This provides a central place to log/handle errors that reach the adapter.

However, **do not rely solely on `RabbitListenerErrorHandler` to catch every early error**. A conversion failure can happen before the adapter constructs the Spring Messaging message or before method selection; in that case, the listener-specific error handler **may not be invoked**. To handle pre-invocation errors consistently, inspect and configure **container-level error handling**.

A system can use both handlers:

- **Adapter/listener-specific:** handles supplementary logic when execution reaches that layer.
- **Listener container:** decides delivery disposition when an exception escapes, including reject/requeue, DLX, and logging.

**Never swallow an error and return normally** unless you genuinely want the consumer to ACK that message. If an error handler hides an exception and returns a normal result when business processing failed, the container may treat the delivery as successful depending on mode.

## 9. ACK, Reject, Requeue, and DLQ on Validation Failures

### 9.1. Three Acknowledgement Modes to Distinguish

| Spring Container Ack Mode | How It Works | Risk When Validation Fails |
| --- | --- | --- |
| `AUTO` | Container ACKs after the method succeeds; decides reject/requeue on exception. | Needs error handler/retry/DLX to avoid loops or losing visibility into errors. |
| `MANUAL` | Application/handler is responsible for ACK/NACK by design. | If an error occurs **before the method runs**, the method never gets to call `basicAck`; an appropriate error strategy is required. |
| `NONE` | Broker delivers with auto-ack; broker does not wait for manual ACKs. | The message is already considered done by the broker **before validation**; unsuitable when failure control is needed. |

Spring's `AcknowledgeMode.AUTO` **is not** AMQP `autoAck=true`. With `AUTO`, the container ACKs upon listener completion; errors are classified and handled by the container according to configuration.

### 9.2. When Does Dead-Lettering Occur?

A message rejected **without requeuing** is routed by RabbitMQ to a dead-letter exchange if the queue has a valid DLX configured:

~~~mermaid
flowchart LR
    I["orders.commands.q"]
    CV["Converter + @Valid"]
    OK["handle() + business commit + ACK"]
    FAIL["Pre-method exception"]
    DLX["orders.dlx"]
    DLQ["orders.invalid.q"]
    I --> CV
    CV -- "valid" --> OK
    CV -- "conversion/validation fail" --> FAIL
    FAIL -- "reject(requeue=false)" --> DLX --> DLQ
~~~

**Having a DLX does not guarantee every exception gets dead-lettered.** When an error handler returns `requeue=true`, the message goes back to the source queue. When a message was already ACKed or never entered the queue, DLX cannot recover it. If the DLX or its binding is misconfigured, the message will not reach the DLQ as expected.

### 9.3. Why Unlimited Retries Are Dangerous

A payload `{"quantity": 0}` violating `@Positive` will still fail on the 10,000th delivery unless the producer fixes the data. Immediate, continuous requeuing burns CPU, network, and logs, and can starve valid messages.

Best practices:

1. Separate **permanent errors** (converter/contract/validation) from **transient errors** (database/network).
2. Permanent errors: reject without requeue and route to DLQ/quarantine with full traceability.
3. Transient errors: bounded retries with backoff; send to DLQ or investigation state once exhausted.
4. Use stable event/command IDs so consumers deduplicate redeliveries.
5. Monitor ready/unacknowledged message counts, redeliveries, and DLQ depth rather than counting application exceptions alone.

## 10. Validation Groups and Custom Validation

### 10.1. `@Valid` with the Default Group

`@Valid` runs Bean Validation using the default group when no group mechanism is specified. For the order placement payload:

~~~java
@RabbitListener(queues = OrderListenerTopology.QUEUE)
public void handle(@Payload @Valid PlaceOrderCommand command) {
    // With the default group, checks constraints like @NotBlank, @Positive...
}
~~~

If create vs. update commands require distinct rules, you can define validation groups and use `@Validated(...)` when the Spring Messaging argument resolver/validator is configured accordingly. Conceptual example:

~~~java
public interface CreateGroup {}
public interface UpdateGroup {}

// On the listener parameter:
// void handle(@Payload @Validated(CreateGroup.class) CreateCommand command)
~~~

Avoid overloading a single DTO with dozens of groups. Having an explicit command type per business action (such as `PlaceOrderCommand` and `CancelOrderCommand`) is typically simpler and reduces the risk of producer schema changes breaking consumers.

### 10.2. Custom Class-Level Constraints

If a constraint spans multiple DTO fields—for example, total must equal the sum of line items *supplied by the producer*—you can write a custom class-level Bean Validation constraint. Still, do not treat that validation as a replacement for domain transactions; product prices and promotions may have changed in the database by the time the message is consumed.

**Design principle:** before the method runs, validate **structure, completeness, format, and constraints that do not require DB reads**. Inside the method/service, enforce **commit-time business invariants**, authorization, idempotency, and external dependencies.

## 11. Verifying with Three Types of Messages

To clearly see when **the method has not executed**, test on local RabbitMQ with a listener that logs at the start of the method. Never intentionally send malformed data to production queues.

### 11.1. Case A: Valid JSON and DTO Passes Validation

The producer calls `PlaceOrderPublisher.sendValidCommand()` from Section 7. The listener should:

- Be invoked with a valid `PlaceOrderCommand`.
- Print/log at the beginning of the method if you added logging.
- Persist business changes successfully, followed by the container sending ACK.

If the service still throws an exception, that is an **in-method error**, not a Bean Validation error.

### 11.2. Case B: Syntactically Valid JSON That Violates Constraints

Send a DTO with `orderId=" "`, `currency="vn"`, and `quantity=0` via the JSON converter:

~~~java
PlaceOrderCommand invalid = new PlaceOrderCommand(
        "cmd-invalid-001",
        " ",
        new java.math.BigDecimal("-100"),
        "vn",
        java.util.List.of(new OrderLine("", 0))
);

rabbitTemplate.convertAndSend(
        OrderListenerTopology.EXCHANGE,
        OrderListenerTopology.ROUTING_KEY,
        invalid
);
~~~

This snippet belongs inside a method with a `RabbitTemplate rabbitTemplate` bean. When listener validation is wired properly, the DTO is instantiated, yet fails constraints; **the method body does not run**. With the example settings `default-requeue-rejected=false` and a valid DLX, the message is dead-lettered to `orders.invalid.q`.

If the listener still executes despite an invalid DTO, verify that `Validator` is actually attached to `RabbitListenerEndpointRegistrar` and that `@Valid`, `@NotBlank`, and `@Positive` are placed on the right types/parameters.

### 11.3. Case C: Unconvertible JSON

To test JSON syntax errors, send a raw `Message` with `contentType=application/json` and an invalid body:

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;

MessageProperties properties = new MessageProperties();
properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
properties.setMessageId("cmd-broken-json-001");

Message broken = new Message(
        "{not-valid-json".getBytes(StandardCharsets.UTF_8),
        properties
);

rabbitTemplate.send(
        OrderListenerTopology.EXCHANGE,
        OrderListenerTopology.ROUTING_KEY,
        broken
);
~~~

Here we avoid `convertAndSend` because the producer needs to intentionally send a **malformed JSON body**. Place this inside a method with a `RabbitTemplate rabbitTemplate` bean. The listener converter cannot parse the body; failure occurs **before Bean Validation runs** and before the listener method starts.

### 11.4. Comparing Outcomes

| Test Case | JSON Parse | Bean Validation | `handle(...)` Called? | Expected Outcome |
| --- | --- | --- | --- | --- |
| A: Valid DTO | Pass | Pass | **Yes** | Service runs; ACK after success. |
| B: DTO violates constraints | Pass | Fail | **No** | Validation error; reject/requeue/DLQ per policy. |
| C: Malformed JSON | Fail | Not run | **No** | Converter error; reject/requeue/DLQ per policy. |
| D: Valid DTO, DB timeout | Pass | Pass | **Yes** | Business/transient exception; retry per policy. |

Although both B and C may end up in the DLQ, they have **different root causes**. Distinguishing the causes helps you fix producer schemas, converters, or data rules instead of pointlessly increasing retries.

## 12. Observability and Error Classification

Useful fields for logs and metrics:

| Field | Purpose |
| --- | --- |
| `messageId` or `commandId` | Identify the same logical command across retries and redeliveries. |
| `correlationId` | Correlate the message with the originating workflow/request. |
| `appId` and `type` | Know which producer and message contract sent the data. |
| Exchange, routing key, queue, vhost | Verify routing path before listener delivery. |
| `contentType` and type headers | Diagnose converter, JSON, and inferred target type. |
| Exception **root cause** | Separate conversion, validation, missing header, and business errors. |
| `redelivered`, `x-death` when present | Observe broker/topology redelivery and dead-letter history. |
| Delivery ACK/reject/requeue | Know how the message was settled at the broker. |
| DLQ depth / oldest message age | Detect ongoing contract mismatches or poison messages. |

### 12.1. Diagnostic Table

| Symptom | Causes to Check | Action |
| --- | --- | --- |
| `@Valid` present, yet listener still receives `orderId=""` | Validation provider/handler method factory unconfigured or annotation misplaced. | Check starter validation, registrar, DTO constraints; write invalid-payload unit test. |
| Raw `byte[]` or `LinkedHashMap` arrives at listener | Wrong converter or missing type mapping. | Use JSON converter, clear inferred type, valid schema/headers. |
| `MessageConversionException` before first method log | Bad JSON syntax/contentType/schema or trusted type headers error. | Inspect root cause; fix publisher/contract, dead-letter permanent errors. |
| `MethodArgumentNotValidException` | DTO parsed, but failed Bean Validation. | Fix data or contract; reject/DLQ per policy. |
| Missing required `@Header` | Producer omitted application header. | Update producer, or make optional if business rules allow. |
| Message requeued continuously despite unchanged JSON | Error handler/policy requeues permanent errors. | Stop hot retries, classify fatal errors, use DLX/quarantine. |
| DLQ empty despite repeated listener errors | Missing DLX, wrong binding, message still requeuing, or already ACKed. | Check queue arguments/policy, ack mode, and message state. |
| Consumer method runs multiple times for the same command | Redelivery after lost ACK or producer retry. | Enforce idempotency by `commandId` in a DB transaction. |

### 12.2. Separating Metrics by Stage

- `listener_conversion_failures_total`: messages that failed to convert to a DTO.
- `listener_validation_failures_total`: messages converted to a DTO that failed constraints.
- `listener_business_failures_total`: method ran, but business service failed.
- `listener_success_total` and processing latency: actual success after input checks.
- `queue_ready`, `queue_unacknowledged`, `dlq_depth`: broker queue state.

These names are **recommended application metric names**, not mandatory RabbitMQ built-ins. Include the same message ID/correlation ID in logs to trace a single delivery, while **never dumping full payloads containing sensitive data** into error logs.

## 13. Impact of Validation on Transactions, Retries, and Idempotency

### 13.1. Validating Before the Method Does Not Mean Exactly-Once Processing

Suppose a command is valid, the listener updates the DB successfully, and the connection drops before the consumer ACK reaches RabbitMQ. The broker redelivers the message. `@Valid` passes again on the next attempt, and the service risks creating a duplicate order without idempotency.

Solution:

1. Producer attaches a **stable commandId/eventId**, preserving the ID when retrying the same logical command.
2. Consumer checks `processed_commands(commandId)` in the database.
3. Record completion **in the same transaction** as business state changes whenever feasible.
4. Only acknowledge the delivery after the transaction commits.
5. Distinguish consumer retries from producer publish retries; both can produce duplicate deliveries.

Never use `deliveryTag` as a business ID: a delivery tag belongs to a single channel and delivery attempt, and is not preserved across redeliveries.

### 13.2. `@Valid` Is Not a Complete Security Layer

Payloads from a queue remain untrusted input from another system. Beyond constraints:

- **Restrict trusted packages/type mapping** on your JSON converter; never blindly deserialize class names provided by external headers.
- **Enforce broker and vhost permissions**, protect credentials/TLS; `appId` in a message is not producer authentication.
- **Limit payload sizes**, nested structures, and collection sizes to prevent memory/CPU exhaustion.
- **Verify domain authorization** and referenced entities inside the service transaction; never trust arbitrary IDs from messages.
- **Version contracts** so newer producers do not break older consumers with mass conversion failures.

### 13.3. When Do You Need a Custom Error Policy?

A real system often applies:

- **Permanent input errors:** conversion/validation/type mismatch → reject without requeue, send to DLQ, alert producer team.
- **Transient processing errors:** DB timeout, downstream outage → bounded retries with backoff, then DLQ.
- **Already-processed duplicate commands:** idempotent consumer confirms prior completion → ACK without repeating side effects.
- **Unknown business outcome:** e.g., DB commit may have succeeded before connection drop → reconcile by command ID before retrying.

Avoid blanket policies like "requeue every exception" or "dead-letter every exception" when business cases differ. Error classification is core to reliable asynchronous design.

## 14. Deployment Checklist

Before letting a listener receive production traffic, verify:

| Check | Why It Matters |
| --- | --- |
| Producer and consumer agree on JSON schema, encoding, `contentType` | Prevents pre-method converter failures. |
| `@Payload`/method signature states the exact DTO type | Argument resolver gets unambiguous target type info. |
| DTO defines appropriate constraints, including nested DTOs | Rejects malformed structures before business logic. |
| Validation provider and validator wired into method factory | Ensures `@Valid` actually executes. |
| Tested invalid JSON and DTO constraint violations separately | Confirms conversion vs. validation error routing. |
| Error handler distinguishes fatal vs. transient policies | Prevents infinite requeues or dropping retryable messages. |
| Queue has valid, verified DLX/DLQ | Retains rejected messages for analysis. |
| Appropriate ack mode, tested connection/ACK loss | Clear delivery behavior when processing fails. |
| Consumer idempotent by event/command ID | Prevents duplicate side effects on redelivery. |
| Logs, metrics, and alerts cover pre-invocation errors | Avoids silent message drops just because the method logged nothing. |

## 15. Self-Check Questions

**Question 1.** Does `@Payload` automatically guarantee `orderId` is non-empty?

**Answer:** No. `@Payload` only marks the payload parameter; checking contents requires constraints and `@Valid`/a configured validator on the listener.

**Question 2.** Do syntactically invalid JSON and a DTO violating `@NotBlank` fail at the same stage?

**Answer:** No. Malformed JSON fails during conversion; DTO constraint violations are Bean Validation errors after parsing succeeds.

**Question 3.** Why can't a `try/catch` at the top of `handle(...)` catch every converter error?

**Answer:** Because conversion and argument resolution run **before the method is invoked**; when they fail, the method is never entered.

**Question 4.** Does `@RabbitListener(errorHandler="...")` guarantee catching every JSON conversion failure?

**Answer:** No. Some errors occur before the listener adapter layer is reached; container-level error handling must be configured and monitored.

**Question 5.** With Spring `acknowledge-mode=AUTO`, has the consumer ACKed before the method runs?

**Answer:** No. Container `AUTO` acknowledges after successful processing, unlike AMQP auto-ack (`NONE`).

**Question 6.** If JSON has a permanent schema error, will raising requeues from 3 to infinite fix the message?

**Answer:** No. Reject/dead-letter/quarantine it and fix the producer or deploy a schema-compatible consumer; hot retries only repeat the exact same error.

**Question 7.** Once a DTO passes `@Valid`, can you skip DB checks and idempotency?

**Answer:** No. `@Valid` checks input constraints; it does not verify current DB state, transactions, authorization, or single execution of side effects.

**Question 8.** What should you use to validate a mandatory header field before the method runs?

**Answer:** Declare `@Header` with `required=true` from Spring Messaging. If the header is missing, argument resolution fails before invocation and follows the error policy.

## 16. References

- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener`, `@Payload`, method parameters, and listener adapters.
- [Spring AMQP — Annotation-driven Conversion](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/conversion.html): converters, inferred argument types, and message method structure.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `ConditionalRejectingErrorHandler`, fatal errors, reject/requeue.
- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): JSON serialization/deserialization, converter type mapping.
- [Spring Framework — @Payload](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/messaging/handler/annotation/Payload.html): `required` and payload parameter semantics.
- [Spring Framework — Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html): Jakarta Bean Validation, `@Valid`, `Validator`, and constraints.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): consumer acknowledgements and publisher confirms are separate mechanisms.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): handling non-requeued rejected messages and DLQ routing conditions.

**Key takeaway:** `@Payload` maps the message body to a listener parameter; `@Valid`/`@Validated` with a configured validator checks DTOs **before invoking the method**. When JSON conversion, argument resolution, or validation fails, `@RabbitListener` may **never be invoked**, making an in-method `try/catch` insufficient. Combine **the right message converter, Bean Validation, container error handling, ACK/reject/requeue policies, DLX/DLQ, retries with backoff, transactions, and idempotency** so asynchronous messages are handled safely and observably.
