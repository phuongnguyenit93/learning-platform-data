# Container ErrorHandler and RabbitListenerErrorHandler

## Lesson Objectives

In **Spring AMQP**, producers use **RabbitTemplate** to publish messages to RabbitMQ; **exchanges** route them via **bindings** to queues, and **@RabbitListener** executes business logic. When a consumer encounters an error, a critical question arises: **who sees the error first, who decides whether to retry, when is the message ACKed/NACKed, and when does it go to a dead-letter queue (DLQ)?**

Spring AMQP has **two error-handler layers that are easily confused**:

1. **The listener container's ErrorHandler**, typically **ConditionalRejectingErrorHandler**. It handles errors reaching the container layer, classifies fatal errors, and influences reject/requeue decisions.
2. **RabbitListenerErrorHandler**, attached directly to a **@RabbitListener(errorHandler="...")** endpoint. It is invoked inside the annotation listener adapter layer, can inspect the raw AMQP Message, converted Spring Messaging Message, and exception, and can either **return a result** or **rethrow the exception**.

This lesson belongs to the **Error Handling** chapter and focuses on their differences, execution order, practical configuration examples, and scenarios involving invalid messages, temporary DB disconnects, retries, dead-lettering, transactions, and idempotency.

After this lesson, you will be able to:

1. Distinguish **container ErrorHandler** from **RabbitListenerErrorHandler** by scope, timing, signature, and responsibility.
2. Describe the error flow from **MessageConverter → @RabbitListener → RabbitListenerErrorHandler → container ErrorHandler → broker**.
3. Understand **ConditionalRejectingErrorHandler**, **FatalExceptionStrategy**, fatal conversion/argument errors, and the **rejectManual** and **discardFatalsWithXDeath** options.
4. Configure handlers via **SimpleRabbitListenerContainerFactory.setErrorHandler(...)** and **@RabbitListener(errorHandler=...)**.
5. Know when **returning** from RabbitListenerErrorHandler treats the error as handled, and when **throwing** lets the container continue processing it.
6. Design bounded retries, DLQs, ACKs, and idempotent consumers while avoiding poison-message loops or message loss from swallowing errors.

## 1. Context: An Error Can Happen Before or Inside the Listener

A message does not fail only inside business code. Consider these scenarios:

- A message has syntactically invalid JSON, so the converter cannot build the DTO.
- The JSON is valid, but a required field is missing, causing **MethodArgumentNotValidException** during validation.
- The DTO is valid, but calling the database times out.
- A payment API receives a command, yet the connection drops before returning a result.
- The listener finishes DB writes, but the ACK is lost and the broker redelivers the message.
- Retries are exhausted, so the message needs to go to a DLQ for inspection.

~~~mermaid
flowchart TD
    P["RabbitTemplate publish"] --> X{"orders.events exchange"}
    X --> Q[("orders.created.work queue")]
    Q --> C["Listener container receives delivery"]
    C --> V["AMQP converter + listener adapter"]
    V --> D{"Conversion succeeded?"}
    D -->|"No"| H["@RabbitListener errorHandler<br/>when supported by adapter"]
    D -->|"Yes"| L["@RabbitListener method"]
    L --> B{"Handler succeeded?"}
    B -->|"Yes"| A["ACK per ackMode"]
    B -->|"No"| H
    H --> T{"Return or throw?"}
    T -->|"Return result, valid handling"| R["Adapter continues reply/complete"]
    T -->|"Throw"| E["Container ErrorHandler"]
    E --> F{"Fatal or policy?"}
    F -->|"Reject without requeue"| DLQ["DLX / DLQ if configured"]
    F -->|"Requeue"| Q
~~~

This is a **conceptual diagram** and does not mean every error must pass through `RabbitListenerErrorHandler`. If the endpoint does not configure one, or the failure occurs before the listener adapter gains control of the message, the exception can go straight to the container.

**An ErrorHandler is not a message recoverer, not a DLX, and not RabbitAdmin.** Marking an exception as reject-without-requeue only routes to a DLQ when the **broker has an appropriate dead-letter topology**.

## 2. Comparing the Two ErrorHandlers

| Criterion | Container ErrorHandler | RabbitListenerErrorHandler |
| --- | --- | --- |
| Interface | **org.springframework.util.ErrorHandler** | **org.springframework.amqp.rabbit.listener.api.RabbitListenerErrorHandler** |
| Where configured? | Listener container/factory | **@RabbitListener(errorHandler="beanName")** |
| Scope | Endpoints/consumers using the configured container or factory | The endpoint specifying that handler name |
| Primary input | **Throwable** | Raw AMQP Message, AMQP Channel (newer API), converted Spring Messaging Message (may be null), **ListenerExecutionFailedException** |
| Processing layer | Container, outside the listener adapter | Annotated listener adapter, closer to the business method |
| Can return a reply? | **No**; `handleError` returns void | **Yes**; return value can be processed as a request/reply |
| Controlling reject/requeue | Via exception/fatal classification, coordinated with container policy | Can throw **AmqpRejectAndDontRequeueException** or **ImmediateRequeueAmqpException** to hand decision down to container |
| JSON error before method runs | Can handle exceptions received from adapter/container | Some versions invoke the handler with converted message **null** when conversion fails inside the adapter |
| Primary use case | Fatal rules across listener groups, logging/metrics, preventing infinite redelivery | Per-method error policy, standardized request/reply error responses, adding endpoint context |

**They do not replace each other:** configuring **@RabbitListener(errorHandler="...")** does not disable the container's error handler. If the endpoint handler rethrows, the container still gets the chance to classify and act according to its configuration.

### 2.1. Execution Order When a Listener Throws

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Listener container
    participant A as Annotated listener adapter
    participant L as @RabbitListener method
    participant H as RabbitListenerErrorHandler
    participant E as Container ErrorHandler
    B->>C: Deliver OrderCreated
    C->>A: Invoke adapter
    A->>L: invoke method
    L--xA: throw business exception
    A->>H: handleError(raw, channel, converted, wrapped error)
    alt Handler returns a result
        H-->>A: return result
        A-->>C: process reply/complete per endpoint
        C-->>B: ACK per mode if successful
    else Handler throws an exception
        H--xA: throw
        A--xC: propagate
        C->>E: handleError(Throwable)
        E--xC: reject marker or rethrow
        C-->>B: reject/requeue or DLX per policy
    end
~~~

If a handler **returns normally** and the adapter completes processing, under **AcknowledgeMode.AUTO** the container may send an ACK; therefore, **returning a result to mask an unhandled business error** can forfeit retry opportunities.

## 3. Container ErrorHandler: ConditionalRejectingErrorHandler

Spring AMQP typically uses **ConditionalRejectingErrorHandler** by default for message listener containers. It implements **org.springframework.util.ErrorHandler**, with the method:

~~~java
void handleError(Throwable t);
~~~

It inspects the exception and cause chain. For errors judged **fatal**, the handler throws **AmqpRejectAndDontRequeueException** so a clearly unprocessable message is not cycled infinitely through the queue.

### 3.1. Notable Default Fatal Errors

In Spring AMQP 3.x branches, **DefaultExceptionStrategy** can treat the following errors as fatal when they are causes related to listener execution:

| Exception | Common Error Source | Why Retrying As-Is Rarely Helps |
| --- | --- | --- |
| **org.springframework.amqp.support.converter.MessageConversionException** | AMQP MessageConverter cannot read body/content type | Body/metadata do not change across retries |
| **org.springframework.messaging.converter.MessageConversionException** | Additional conversion in Spring Messaging | Incompatible with target method parameter types |
| **MethodArgumentNotValidException** | `@Valid` or Bean Validation on argument | Data fails validation constraints |
| **MethodArgumentTypeMismatchException** | Argument does not match method parameter type | Cannot invoke the matching endpoint |
| **NoSuchMethodException** | Dispatch cannot find a suitable handler | Contract/method mapping mismatch |
| **ClassCastException** | Type mismatch along adapter path | Payload incompatible with expected type |

**This table does not claim every RuntimeException is fatal.** Database errors, HTTP timeouts, or regular business exceptions need dedicated policies. Furthermore, the default fatal list is a **Spring AMQP** policy, not an automatic classification by the RabbitMQ broker.

### 3.2. Why `defaultRequeueRejected=true` Is Not Enough to Predict Outcomes

A container may configure:

~~~java
factory.setDefaultRequeueRejected(true);
~~~

This value normally allows requeueing when a listener fails **without any other directive**. However, **ConditionalRejectingErrorHandler** can identify a conversion error as fatal and throw **AmqpRejectAndDontRequeueException**, **overriding** the default requeue behavior.

Thus:

- **Transient DB error:** may be requeued if no other retry/recoverer dictates otherwise.
- **Fatal JSON error:** typically rejected **without requeue** under the default strategy.
- **Application explicitly throws AmqpRejectAndDontRequeueException:** requests reject without requeue.
- **Application throws ImmediateRequeueAmqpException:** requests requeue via supported mechanism.

**Requeue=true is not delayed retry**: messages can be redelivered very rapidly, creating a poison-message loop if failures persist.

### 3.3. Extending FatalExceptionStrategy Yourself

You may want to treat **InvalidOrderEventException** as a permanent error while allowing database connection errors to retry. A safe approach is to **extend DefaultExceptionStrategy**, preserving default fatal errors:

~~~java
import org.springframework.amqp.rabbit.listener.ConditionalRejectingErrorHandler;

public class OrderFatalExceptionStrategy
        extends ConditionalRejectingErrorHandler.DefaultExceptionStrategy {

    @Override
    protected boolean isUserCauseFatal(Throwable cause) {
        return cause instanceof InvalidOrderEventException
                || super.isUserCauseFatal(cause);
    }
}
~~~

**InvalidOrderEventException** is an application-defined business exception:

~~~java
public class InvalidOrderEventException extends RuntimeException {
    public InvalidOrderEventException(String message) {
        super(message);
    }
}
~~~

When initializing the container factory, pass the strategy to the container error handler:

~~~java
factory.setErrorHandler(
        new ConditionalRejectingErrorHandler(
                new OrderFatalExceptionStrategy()));
~~~

**Do not write a FatalExceptionStrategy that marks every exception fatal** if your system experiences transient network/DB errors: you could reject valid work and lose retry opportunities.

### 3.4. `x-death` and `discardFatalsWithXDeath`

RabbitMQ can add **x-death** once a message has passed through a dead-letter flow. A topology using TTL + DLX to return messages from a retry queue to the work queue can cause **permanently failing messages to loop**.

**ConditionalRejectingErrorHandler** provides the **discardFatalsWithXDeath** option. In versions supporting this feature, by default a message that **already carries `x-death` and is again classified as fatal** can be **logged and discarded** to break endless DLQ/retry cycles.

~~~java
ConditionalRejectingErrorHandler errorHandler =
        new ConditionalRejectingErrorHandler();
errorHandler.setDiscardFatalsWithXDeath(true);
factory.setErrorHandler(errorHandler);
~~~

**Warning:** discard is not equivalent to "guaranteed retention in the DLQ." If preserving forensic records is mandatory, design a **parking queue, audit storage, or dedicated quarantine workflow**, track discard metrics, and test against your exact RabbitMQ/Spring AMQP versions. Only disable this setting once another loop-prevention mechanism is in place.

### 3.5. Fatal Errors When `ackMode=MANUAL`

Some conversion errors happen **before the listener is invoked**, so under **MANUAL** the application has no opportunity to call `basicAck`/`basicNack`. To prevent messages from getting stuck unacked, modern Spring AMQP versions default to **rejecting fatal messages even in MANUAL** (the **rejectManual=true** option).

~~~java
ConditionalRejectingErrorHandler errorHandler =
        new ConditionalRejectingErrorHandler();
errorHandler.setRejectManual(true);
factory.setErrorHandler(errorHandler);
~~~

**Do not interpret this as Spring managing all MANUAL ACKs.** For messages that successfully enter the listener, the application remains responsible for acknowledging under MANUAL mode. **`setRejectManual(false)`** can leave fatal deliveries stuck unacked; understand the trade-offs before changing it.

## 4. RabbitListenerErrorHandler: Handling Errors Close to the Method

The **RabbitListenerErrorHandler** interface lets a **@RabbitListener** endpoint attach an error handler by bean name.

~~~java
@RabbitListener(
        queues = "orders.created.work",
        containerFactory = "ordersListenerFactory",
        errorHandler = "orderEndpointErrorHandler")
public void onOrder(OrderCreated event) {
    // ...
}
~~~

This is **not** a container factory bean name or a property on `MessageConverter`. The handler applies only to the specified endpoint.

### 4.1. API Signature Differs Across Versions

In older branches, the interface signature took three parameters:

~~~java
Object handleError(
        org.springframework.amqp.core.Message rawMessage,
        org.springframework.messaging.Message<?> convertedMessage,
        ListenerExecutionFailedException exception)
        throws Exception;
~~~

Since **Spring AMQP 3.1.3**, the API also exposes **Channel**. In **Spring AMQP 3.2.x**, the abstract signature takes **four parameters**:

~~~java
Object handleError(
        org.springframework.amqp.core.Message rawMessage,
        com.rabbitmq.client.Channel channel,
        org.springframework.messaging.Message<?> convertedMessage,
        ListenerExecutionFailedException exception)
        throws Exception;
~~~

Consequently, **three-parameter lambdas from older examples will not compile with 3.2.x**. This lesson uses **Spring AMQP 3.2.x** for the complete examples below; if your codebase uses 3.0/3.1 or 4.x, check **RabbitListenerErrorHandler** for your exact version.

### 4.2. Meaning of Each Parameter

| Parameter | Type | What to Watch Out For |
| --- | --- | --- |
| **rawMessage** | org.springframework.amqp.core.Message | `byte[]` body, AMQP properties, and delivery metadata; may not be decoded yet |
| **channel** | com.rabbitmq.client.Channel | Used when highly controlled manual ack/nack is needed |
| **convertedMessage** | org.springframework.messaging.Message&lt;?&gt; | May be **null** if conversion failed before creating the Spring Messaging Message |
| **exception** | ListenerExecutionFailedException | Wrapper containing the cause; exposes **getCause()** and failed message details |

Since **Spring AMQP 2.2.18** patch releases, converter failures inside the annotated listener adapter can still invoke **RabbitListenerErrorHandler** with **convertedMessage=null**. Handler code **must null-check** it before calling `getPayload()`/`getHeaders()`.

**Do not assume every pre-method error goes through the endpoint handler**: errors at the container, connection, queue declaration, or pre-adapter stages may be handled differently.

### 4.3. How Return Differs from Throw

| Action by RabbitListenerErrorHandler | Effect |
| --- | --- |
| **return an object** | Adapter treats it as the handling result; if **replyTo/@SendTo** exists, may send it as a reply |
| **return null** | Usually no reply; if the adapter completes normally, the container may ACK in AUTO |
| **throw original exception** | Error propagates to container; container ErrorHandler/retry policy can decide reject/requeue |
| **throw AmqpRejectAndDontRequeueException** | Signals no requeue so it routes to DLQ if configured |
| **throw ImmediateRequeueAmqpException** | Requests requeue per supported semantics |
| **Log and return when business work is incomplete** | Risk of **accidental ACK** and losing retry capability |

**Returning an ErrorResponse is not a dead-letter operation.** In request/reply, the response is sent over the appropriate reply route. For a one-way listener with no reply destination, returning an object can fail due to a missing reply destination; if you intend to acknowledge an event handled down another path, durably persist the outcome before returning.

## 5. Complete Spring Boot Example: Two Handler Layers

Suppose an Order Service emits **OrderCreated** events, and an Audit Service writes projections from queue **orders.created.work**. If the payload violates the contract, the message must be quarantined; if the database fails temporarily, the application needs bounded retries.

Examples use **Java 17**, **Spring Boot 3.x** (matching **Spring AMQP 3.2.x**), and RabbitMQ AMQP 0.9.1. Ensure **spring-boot-starter-amqp** and Jackson JSON are on the classpath with appropriate vhost/user permissions.

### 5.1. DTO and Business Exception

~~~java
package com.example.orders;

public record OrderCreated(
        String eventId,
        String orderId,
        long totalAmount) {
}
~~~

The **InvalidOrderEventException** exception defined in section 3.3 is thrown when the DTO parses cleanly but violates the business contract.

### 5.2. Exchange, Queue, Binding, and DLQ

~~~java
package com.example.orders;

import org.springframework.amqp.core.*;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderTopology {
    @Bean
    TopicExchange ordersExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    DirectExchange ordersDlx() {
        return new DirectExchange("orders.dlx", true, false);
    }

    @Bean
    Queue ordersWorkQueue() {
        return QueueBuilder.durable("orders.created.work")
                .deadLetterExchange("orders.dlx")
                .deadLetterRoutingKey("order.created.failed")
                .build();
    }

    @Bean
    Queue ordersDlq() {
        return QueueBuilder.durable("orders.created.dlq").build();
    }

    @Bean
    Binding workBinding(
            @Qualifier("ordersWorkQueue") Queue queue,
            TopicExchange ordersExchange) {
        return BindingBuilder.bind(queue)
                .to(ordersExchange)
                .with("order.created");
    }

    @Bean
    Binding dlqBinding(
            @Qualifier("ordersDlq") Queue queue,
            DirectExchange ordersDlx) {
        return BindingBuilder.bind(queue)
                .to(ordersDlx)
                .with("order.created.failed");
    }
}
~~~

**RabbitAdmin** or a provisioning tool must declare these resources. A **durable queue** and durable exchange are foundational, but publish reliability still requires **publisher confirms/mandatory returns**, persistent messages, and an appropriate retry/outbox strategy.

RabbitMQ **dead-letters** when a message is rejected without requeue and the queue has a matching DLX/binding. Without a DLX or route to a target queue, messages may be dropped; verify the topology and monitor the DLQ.

### 5.3. JSON Converter and Container ErrorHandler

~~~java
package com.example.orders;

import java.util.Map;
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.listener.ConditionalRejectingErrorHandler;
import org.springframework.amqp.support.converter.DefaultClassMapper;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class OrderListenerConfiguration {

    @Bean
    DefaultClassMapper orderClassMapper() {
        DefaultClassMapper mapper = new DefaultClassMapper();
        mapper.setIdClassMapping(
                Map.of("order.created.v1", OrderCreated.class));
        mapper.setTrustedPackages("com.example.orders");
        return mapper;
    }

    @Bean
    Jackson2JsonMessageConverter orderJsonConverter(
            DefaultClassMapper orderClassMapper) {
        Jackson2JsonMessageConverter converter =
                new Jackson2JsonMessageConverter();
        converter.setClassMapper(orderClassMapper);
        return converter;
    }

    @Bean
    SimpleRabbitListenerContainerFactory ordersListenerFactory(
            ConnectionFactory connectionFactory,
            Jackson2JsonMessageConverter orderJsonConverter) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(orderJsonConverter);
        factory.setConcurrentConsumers(2);
        factory.setPrefetchCount(10);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        factory.setErrorHandler(
                new ConditionalRejectingErrorHandler(
                        new OrderFatalExceptionStrategy()));
        return factory;
    }
}
~~~

**Explanation:**

- **setErrorHandler(...)** attaches the handler at the **container** level for listeners using this factory.
- **ConditionalRejectingErrorHandler** classifies fatal errors and converts them into reject-without-requeue when appropriate.
- **setDefaultRequeueRejected(false)** is chosen for the demo so unrecovered errors do not spin in a requeue loop; for transient DB errors, add bounded retries before falling through to the DLQ.
- **AcknowledgeMode.AUTO** lets the container ACK upon successful handling; if the endpoint error handler rethrows, the container handles the failure per policy.
- **DefaultClassMapper** uses a stable alias and restricts trusted packages. This protects type resolution; it **does not replace payload validation**.
- Spring Boot auto-configured factory settings may not apply automatically when you define a custom factory bean like this.

### 5.4. RabbitListenerErrorHandler Attached to the Endpoint

~~~java
package com.example.orders;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.listener.api.RabbitListenerErrorHandler;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderEndpointErrorConfiguration {
    private static final Logger log =
            LoggerFactory.getLogger(OrderEndpointErrorConfiguration.class);

    @Bean
    RabbitListenerErrorHandler orderEndpointErrorHandler() {
        // Spring AMQP 3.2.x: four-parameter lambda.
        return (rawMessage, channel, convertedMessage, exception) -> {
            String eventId = rawMessage.getMessageProperties().getMessageId();
            Throwable cause = exception.getCause();

            log.warn("Order listener failed eventId={} cause={}",
                    eventId,
                    cause == null ? "unknown" : cause.getClass().getSimpleName());

            if (convertedMessage == null) {
                log.warn("Converted Spring message unavailable: "
                        + "possibly a conversion failure");
            }

            if (cause instanceof InvalidOrderEventException) {
                throw new AmqpRejectAndDontRequeueException(
                        "Invalid OrderCreated event: " + eventId, exception);
            }

            // Transient/unknown error: handled by container + retry policy.
            throw exception;
        };
    }
}
~~~

**Never write the entire `rawMessage.getBody()` to logs** if messages contain sensitive data. In edge-case failures, `rawMessage` and metadata should also be checked safely before access; do not let logging code throw a new exception that masks the original error.

With deeply wrapped **exceptions**, checking **getCause()** once may not reach the root cause. Production code should use a utility to inspect the cause chain and a stable classification strategy, rather than relying on unstructured **exception.getMessage()** text for financial/transactional decisions.

### 5.5. Listener and Producer

~~~java
package com.example.orders;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumer {
    private final OrderProjectionService projectionService;

    public OrderConsumer(OrderProjectionService projectionService) {
        this.projectionService = projectionService;
    }

    @RabbitListener(
            id = "orders-created-listener",
            queues = "orders.created.work",
            containerFactory = "ordersListenerFactory",
            errorHandler = "orderEndpointErrorHandler")
    public void handle(OrderCreated event) {
        if (event.eventId() == null || event.eventId().isBlank()
                || event.orderId() == null || event.totalAmount() < 0) {
            throw new InvalidOrderEventException(
                    "Missing event fields or invalid amount");
        }
        projectionService.applyIdempotently(event);
    }
}
~~~

~~~java
package com.example.orders;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(ConnectionFactory connectionFactory,
                          Jackson2JsonMessageConverter converter) {
        this.rabbitTemplate = new RabbitTemplate(connectionFactory);
        this.rabbitTemplate.setMessageConverter(converter);
    }

    public void publish(OrderCreated event) {
        rabbitTemplate.convertAndSend(
                "orders.events", "order.created", event,
                message -> {
                    message.getMessageProperties().setMessageId(event.eventId());
                    return message;
                });
    }
}
~~~

This example intentionally shares a converter so the producer sets **__TypeId__=order.created.v1** and the consumer resolves the DTO using the same alias. Across independent services, each service can map the same alias to its own local Java class.

**OrderProjectionService** is a business dependency implemented by the application, responsible for transactions/idempotency. Do not treat this snippet as production-ready without adding publisher confirms, an outbox, bounded retries, TLS/secrets, and monitoring.

### 5.6. Tracing the Paths of Three Scenarios

| Scenario | Failure Point | RabbitListenerErrorHandler | Container ErrorHandler / ACK |
| --- | --- | --- | --- |
| Valid event, DB write succeeds | None | Does not run | Container AUTO ACK |
| Valid DTO, negative totalAmount | Listener throws InvalidOrderEventException | Logs, throws reject without requeue | Container handles reject; broker DLX if configured |
| Undecodable JSON | Converter/adapter before method | **May** be invoked with `convertedMessage` null | If error still propagates: default fatal classification, reject without requeue |
| DB timeout | Listener/service throws | Logs, rethrows | Per retry policy; in demo config `defaultRequeueRejected=false` rejects when unrecovered |
| Connection lost before broker receives ACK | After handler succeeds | Does not necessarily run | RabbitMQ may redeliver; idempotency protects DB |

**The container ErrorHandler is not always the "final logger"** if the error was completely handled by an endpoint handler returning a value, or absorbed by a retry advice/recoverer under another policy.

## 6. When RabbitListenerErrorHandler Returns an ErrorResponse

A specific scenario is **request/reply over RabbitMQ**. The consumer receives a request, validates it, and returns a reply; if validation fails, instead of letting the sender time out, the endpoint can return a standardized **ErrorResponse**.

~~~java
package com.example.orders;

public record ValidationErrorResponse(
        String code,
        String message,
        String correlationId) {
}
~~~

~~~java
@Bean
RabbitListenerErrorHandler validationReplyErrorHandler() {
    return (raw, channel, converted, ex) ->
            new ValidationErrorResponse(
                    "INVALID_ORDER",
                    "Request could not be processed",
                    raw.getMessageProperties().getCorrelationId());
}
~~~

~~~java
@RabbitListener(
        queues = "orders.validation.requests",
        errorHandler = "validationReplyErrorHandler")
public OrderValidationResponse validate(OrderValidationRequest request) {
    return orderValidationService.validate(request);
}
~~~

This example **assumes** the request queue, **OrderValidationRequest/OrderValidationResponse** DTOs, reply-to, and matching converter are configured. For the JSON reply to work, ensure the listener reply converter can serialize **ValidationErrorResponse** and the sender accepts responses per the request/reply contract.

If **RabbitListenerErrorHandler returns an ErrorResponse**, the exception **may be treated as handled** and the container ACKs in AUTO mode. That is intentional when the consumer has genuinely replied **"invalid request"**; do not use the same pattern for a one-way event that failed on DB access and still needs retrying.

### 6.1. `returnExceptions=true` Is Not a Setting to Enable by Default

**@RabbitListener(returnExceptions="true")** sends exceptions back to the sender in request/reply via **RemoteInvocationResult** and adapter mechanics. This mechanism transmits exceptions via serialization, generally suited to **SimpleMessageConverter** inside a trusted Java ecosystem; it is **not suitable for sending arbitrary exceptions over JSON**.

In polyglot/microservice architectures, prefer returning an **error DTO** with non-sensitive code/message fields distinguishing business vs. infrastructure errors, instead of serializing internal exceptions/stack traces across the broker.

**Do not confuse with a DLQ:** `returnExceptions` returns information to the caller; it **does not route failed requests to a dead-letter queue**.

## 7. When Do You Need a Retry Interceptor Instead of an ErrorHandler?

**An ErrorHandler classifies/reacts when an error occurs**; it is not an automatic retry scheduler with backoff.

Real systems deal with two groups:

- **Permanent:** malformed JSON, unsupported `schemaVersion`, invalid tenant/account, missing parameters. Retrying the exact same message multiple times will not help.
- **Transient:** database temporarily unavailable, external API timeout, exhausted connection pool, flaky dependency service. Needs **bounded** retries, delay/backoff, and observability.

For listener containers, Spring Retry offers **RetryOperationsInterceptor** and recoverers. An example configuration adds an advice chain:

~~~java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;

factory.setAdviceChain(
        RetryInterceptorBuilder.stateless()
                .maxAttempts(3)
                .backOffOptions(500L, 2.0, 3_000L)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build());
~~~

This is an **additional configuration snippet** for the factory in section 5.3, requiring **Spring Retry** on the classpath and compatible APIs. **maxAttempts(3)** includes the initial attempt; once retries are exhausted, the recoverer throws reject-without-requeue so the message can go to a DLQ.

**The order of advice/recoverer/error handler and what exception type the endpoint error handler throws** affect actual retry behavior. If business logic flags an event as permanent before it reaches the retry advice, do not keep retrying it simply because a broad interceptor policy was applied. To classify accurately, configure a selective `RetryPolicy` or separate permanent/transient flows by contract.

### 7.1. Synchronous Retry vs. Broker-Based Retry

| Approach | Where Does It Happen? | Advantages | Limitations |
| --- | --- | --- | --- |
| **Stateless retry interceptor** | Inside the listener invocation | Easy to set up, fast recovery for brief blips | Holds thread/consumer, does not alter message body |
| **Immediate broker requeue** | RabbitMQ redelivers after reject | No custom scheduling needed | Prone to hot loops, no built-in backoff |
| **TTL + DLX retry queue** | Dedicated queue with TTL returning to main queue | Broker-side delay | Needs loop prevention, `x-death`/retention management |
| **App persists failed job then ACKs** | Durable database/job scheduler | Full policy and delay control | Only ACK after the **job is durably persisted** |
| **Quarantine/DLQ** | Dedicated queue holding poison messages | Aids investigation and replay | Does not fix payloads automatically; needs operations |

**Do not use an ErrorHandler merely to log and return** when the real intent is to retry. To let the container know processing failed, throw an appropriate exception or durably persist the work elsewhere before acknowledging.

### 7.2. An ErrorHandler Does Not Automatically Eliminate Duplicate Risk

Under **AcknowledgeMode.AUTO**, if the DB commit finishes but the ACK never reaches RabbitMQ, the message can be redelivered. If the publisher retried due to a lost confirm, there may also be **two publishes of the same event**. Those are distinct failure modes, yet both cause the consumer to see the same `eventId` multiple times.

Design consumers to be idempotent regardless of how well error handlers and DLQs are configured.

## 8. ACK/NACK with an ErrorHandler: AUTO, MANUAL, NONE

| Mode | When Endpoint Handler Returns Normally | When Exception Propagates to Container |
| --- | --- | --- |
| **AUTO** | Container may ACK per policy; does not mean DB committed if code mishandled the error | Container ErrorHandler/retry/recoverer drives reject/requeue |
| **MANUAL** | **Application must still ACK/NACK** unless another mechanism confirmed | Pre-method fatal errors may be rejected by container per **rejectManual**; business errors require careful tag handling |
| **NONE** | Broker auto-acks upon delivery without waiting for handler | Cannot rely on the broker to redeliver auto-acked messages |

### 8.1. MANUAL Example with Channel

In Spring AMQP 3.2.x, `RabbitListenerErrorHandler` receives **Channel** as its second parameter. Under MANUAL, you can decide to NACK inside the handler, while guarding against double ack/nack.

~~~java
@Bean
RabbitListenerErrorHandler manualRejectingErrorHandler() {
    return (raw, channel, converted, exception) -> {
        long tag = raw.getMessageProperties().getDeliveryTag();

        // Illustrates an intentional reject branch only.
        // Must ensure the tag has not already been ACKed/NACKed.
        channel.basicReject(tag, false);
        return null;
    };
}
~~~

**Do not copy this snippet verbatim to production without tracking ACK state.** When `convertedMessage` is null or the failure occurs before the method, the broker/container may have separate policies. Manual rejection must use the **exact channel and deliveryTag**, handle `IOException`, and ensure no other layer ACKs/NACKs the same delivery.

If your goal is simply **not to requeue permanent errors** in AUTO mode, **throwing AmqpRejectAndDontRequeueException** is usually cleaner and less error-prone than calling `Channel` manually inside an endpoint handler.

### 8.2. Flow-Control Exception Types

| Exception | Primary Meaning |
| --- | --- |
| **AmqpRejectAndDontRequeueException** | Requests rejecting the message without requeue |
| **ImmediateRequeueAmqpException** | Requests requeue per container semantics |
| **ImmediateAcknowledgeAmqpException** | Directs special acknowledgement handling; never use to hide unhandled errors |
| **ListenerExecutionFailedException** | Wrapper recording listener execution failure with failed message details |
| **MessageConversionException** | Failure decoding message via converter |
| **MethodArgumentNotValidException** | Argument validation failure before method execution |

Exception classes **do not create a DLQ on their own**: RabbitMQ only dead-letters according to configured triggers and topology; if DLX/binding is missing, messages may be dropped.

## 9. Fatal Errors and `x-death`: Avoiding DLQ Loops

Suppose a worker receives malformed JSON and it gets dead-lettered to **orders.created.dlq**. An operator or automated retry policy pushes that message back to the work queue. The exact same failure happens a second time.

~~~text
orders.created.work
    │ [fatal conversion]
    ▼
orders.dlx → orders.created.dlq
    │ [replay/TTL retry]
    ▼
orders.created.work
    │ [same fatal conversion]
    ▼
... loops if unbounded ...
~~~

If a message already has **x-death** and fails again with a fatal error, **ConditionalRejectingErrorHandler** can apply **discardFatalsWithXDeath**. This is **loop prevention**, not a replacement for a safe quarantine process.

A rigorous operational design needs:

1. **Controlled retention of raw messages/metadata** without leaking sensitive fields.
2. **Tracking DLX reason**, source queue, and retry count; recording `eventId`/`correlationId` when available.
3. **Setting max retry limits** and defining a cutoff into a parking queue.
4. **Never replaying infinitely automatically** when the consumer does not yet support the schema.
5. **Never letting discards happen silently** for critical business events; emit metrics/alerts and audit logs per security policy.

### `x-death` Is Not an Exact Business Processing Count

The `x-death` header records a message's **dead-lettering** history according to RabbitMQ. It **does not count internal retries** by Spring Retry interceptors and **does not count duplicates** caused by publisher retries.

To know how many times an event was processed, define and store **attemptId/attemptCount** in your retry-management layer instead of inferring it solely from `x-death`.

## 10. Idempotency: An ErrorHandler Does Not Provide Exactly-Once

Imagine two incidents:

~~~text
A. Publisher sends OrderCreated(eventId=e-101), loses confirm, and resends.
   The broker may hold two messages with the same eventId.

B. Consumer writes to the database successfully, but connection drops before ACK.
   RabbitMQ may redeliver the original delivery.
~~~

Even a well-configured error handler **cannot automatically prevent** these two scenarios. Consumers must determine whether an event has already produced its business effect.

### 10.1. Transactional Deduplication

PostgreSQL example:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderProjectionService {
    private final JdbcTemplate jdbcTemplate;
    private final OrderProjectionRepository repository;

    public OrderProjectionService(
            JdbcTemplate jdbcTemplate,
            OrderProjectionRepository repository) {
        this.jdbcTemplate = jdbcTemplate;
        this.repository = repository;
    }

    @Transactional
    public void applyIdempotently(OrderCreated event) {
        int inserted = jdbcTemplate.update(
            """
            INSERT INTO processed_events (consumer_name, event_id)
            VALUES (?, ?)
            ON CONFLICT DO NOTHING
            """,
            "order-projection", event.eventId());

        if (inserted == 0) {
            return; // Duplicate, do not apply side effects a second time.
        }

        repository.apply(event);
        // Same DB transaction as processed_events.
    }
}
~~~

**OrderProjectionRepository** is an application-implemented repository. Ensure it shares the same transaction manager/database and that the transaction actually commits before the listener returns normally. If writing the projection fails, the transaction must roll back `processed_events` as well.

For external side effects such as sending emails or charging payments, use a **notification outbox**, provider idempotency keys, and reconciliation; a local DB transaction cannot roll back an email that has already been sent.

### 10.2. Retries Must Preserve a Fixed `eventId`

If a producer hits a confirm timeout and retries, **do not generate a new `eventId`** for the same event. Keep the stable `eventId` from the original outbox record, use a separate `CorrelationData`/attemptId per publish attempt, and track duplicate metrics on the consumer.

**`redelivered=false` does not prove an event has not been processed**: a duplicate from a publisher retry is a brand-new publish and can arrive for the first time with the flag set to `false`.

## 11. Error Handling with Transactions and Async Listeners

### 11.1. Database Transactions and Container ACK

In the standard model:

~~~text
Delivery
  → @RabbitListener calls service
  → service opens DB transaction
  → writes projection + processed_events
  → COMMIT
  → service returns, listener returns
  → container ACKs per policy
~~~

If the DB rolls back, the exception must propagate out so the container knows processing failed. If code catches the exception and returns **without a durable recovery plan**, an AUTO container may ACK by mistake.

If **channelTransacted=true**, the broker also has to commit the AMQP channel; that is **not** an atomic distributed transaction between RabbitMQ and the database.

### 11.2. Async Return Types

For **@RabbitListener** methods returning **CompletableFuture** or **Mono**, modern Spring AMQP supports coordinating ACKs with **async completion**, often requiring MANUAL mode handled appropriately by the container. Since Spring AMQP 3.0.5, **RabbitListenerErrorHandler** is also integrated into certain async failure flows; verify exact behavior for your version.

**Do not return an already-completed CompletableFuture while actual work continues in the background** assuming the ACK will wait for the work. The future must represent the **entire outcome requiring acknowledgement**.

When an async error handler is invoked, pay close attention to replies, exception completion, and ACK/NACK mechanics. Do not write sync and async error handlers assuming identical behavior across all versions.

## 12. Observability: Tracking Both Errors and Actual Outcomes

Logging stack traces inside an ErrorHandler is not enough. Monitor at least:

| Metric/Log | Meaning |
| --- | --- |
| **listener_error_total** by exception class | Errors originating from handler/adapter |
| **conversion_error_total** | Poison JSON, mismatched type headers/schema |
| **fatal_reject_total** | Failures rejected without requeue |
| **requeue_total / redeliver rate** | Signs of hot retries or intermittent connections |
| **retry_attempt_total** | Application-internal retry count, distinct from `x-death` |
| **dlq_messages_ready** | Error backlog requiring investigation |
| **fatal_discard_with_xdeath_total** | Messages discarded by loop-prevention policy |
| **queue_unacked** | Delivered messages awaiting ACK; critical for MANUAL |
| **handler_duration_p95/p99** | Business processing latency |
| **duplicate_event_total** | `eventId` already present in `processed_events` |
| **publisher_confirm_nack / returns** | Sender-side failures, independent of consumer error handlers |

Useful logs should include **eventId**, **correlationId**, **queue**, **routing key**, **consumer id**, **exception category**, **attemptNo**, and **decision=ACK/REQUEUE/DLX/DISCARD**. Never log raw payloads or credentials containing sensitive data.

**The ErrorHandler only knows about exceptions during processing; it does not prove the publisher routed the message or that an external API completed.** Combine RabbitMQ Management/Micrometer Observation with DB and business state.

## 13. Common Configuration Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Configured `errorHandler` on `@RabbitListener`, but factory did not change | Confused **RabbitListenerErrorHandler** with **container ErrorHandler** | Use the right API: annotation attribute or `factory.setErrorHandler` |
| Endpoint handler not invoked | Wrong bean name, annotation infrastructure disabled, error occurred outside adapter | Check id, bean, converter, container logs |
| Handler lambda fails to compile | Used 3-parameter signature against 4-parameter API | Check Spring AMQP version and interface signature |
| `NullPointerException` inside error handler | **convertedMessage=null** on conversion failure | Null-check; read `rawMessage` safely |
| Error DTO returned but no reply arrives | One-way listener lacking `replyTo`/`@SendTo` | Return DTOs only in configured request/reply flows |
| Business error occurs yet broker ACKs | Handler caught and returned, or recoverer treated error as handled | Propagate exception or durably persist responsibility before returning |
| Malformed JSON requeues continuously | Missing fatal policy or custom handler replaced default | Use `ConditionalRejectingErrorHandler` and a DLQ |
| DB timeout sent straight to DLQ | `defaultRequeueRejected=false` without bounded retry | Add a retry interceptor/policy for transient errors |
| Message enters DLQ then vanishes on replay | Handler's `discardFatalsWithXDeath` | Monitor discards and design a parking queue |
| Messages stuck unacked in MANUAL | Forgot ACK/NACK or `rejectManual` altered | Check channel/tag, pre-method fatals, mode |
| Duplicates after reconnect | Lost ACK or publisher retry | Idempotency by `eventId`, unique constraint |
| DLQ does not receive rejected messages | Missing DLX, binding, or permissions | Inspect RabbitMQ topology and queue type |
| Retry count mismatches `x-death` | In-memory retries do not dead-letter | Track attempt counts separately |
| Logs leak too much sensitive payload | ErrorHandler logs full body/headers | Redact, sample, enforce RBAC and proper retention |
| Enabled `returnExceptions` with JSON | Java exceptions are not JSON-friendly | Return a stable error DTO or propagate to container |

### Layered Diagnostic Workflow

1. **Identify error source:** connection/container, message conversion, method argument, business logic, or reply generation?
2. **Check which handler ran:** endpoint `RabbitListenerErrorHandler` or container `ErrorHandler`?
3. **Inspect actual exception and cause chain:** what does `ListenerExecutionFailedException` wrap?
4. **Check ACK mode:** AUTO/MANUAL/NONE, `defaultRequeueRejected`, `rejectManual`, and action invoked.
5. **Check retry policy:** did advice chain/recoverer return normally or rethrow?
6. **Check broker:** queue ready/unacked, DLX/DLQ, `x-death`, redeliveries, consumer count.
7. **Check business state:** did DB commit? Is `eventId` already processed? Does an external API have an uncertain state?
8. **Test on a test queue:** change one variable at a time and observe metrics and ACK/DLQ results.

## 14. Hands-On Exercises

### Exercise 1 — Comparing the Two ErrorHandlers

Create **orders.created.work** with `SimpleRabbitListenerContainerFactory` and a **@RabbitListener(errorHandler="orderEndpointErrorHandler")**. Intentionally throw `InvalidOrderEventException`. Log the invocation order of the endpoint handler and container handler; explain when one of them is not called.

### Exercise 2 — Malformed JSON Before Method Invocation

Using `Jackson2JsonMessageConverter`, publish a message with **contentType=application/json** and a syntactically invalid body. Verify the listener method never runs. Observe **convertedMessage=null** if the adapter invokes `RabbitListenerErrorHandler`; compare with container fatal classification and DLQ delivery. Never test on a production queue.

### Exercise 3 — Return or Throw?

Create two endpoint handler variants: (a) return `null` after durably persisting a failed job; (b) throw `AmqpRejectAndDontRequeueException`. Under **AUTO**, compare ACK/DLQ results. Explain why returning normally without durably recording recovery responsibility can lose work.

### Exercise 4 — Customizing FatalExceptionStrategy

Extend **DefaultExceptionStrategy.isUserCauseFatal** to flag `InvalidOrderEventException` while keeping DB timeouts transient. Test a negative-amount payload versus an offline database and document the handling path for each case.

### Exercise 5 — Bounded Retry

Add a stateless retry interceptor with **maxAttempts=3** and exponential backoff. Simulate DB failures twice followed by success on the third attempt; verify the message does not go to the DLQ. Next, let the DB fail continuously and verify the recoverer triggers reject without requeue.

### Exercise 6 — MANUAL Mode and Fatal Conversion

Set **ackMode=MANUAL**, `prefetch=3`, and send poison JSON. Observe **rejectManual=true** handling errors that never reach the method. Then consume a valid message without ACKing and watch RabbitMQ `unacked` climb. Explain the difference.

### Exercise 7 — `x-death` and Replay

Send a failing message to the DLQ, then use a test tool to replay the message carrying `x-death` back into the work queue. Observe `ConditionalRejectingErrorHandler`'s loop-prevention behavior. Design a parking queue/audit trail so investigative data is not lost.

### Exercise 8 — Request/Reply ErrorResponse

Use a `@RabbitListener` returning a reply and a `RabbitListenerErrorHandler` returning **ValidationErrorResponse** on invalid requests. Configure `reply-to`/`@SendTo` and a JSON converter; prove the sender receives the error DTO rather than confusing it with a DLQ or thrown-exception serialization.

### Exercise 9 — Duplicates Due to Lost ACK

Insert an `eventId` into `processed_events` inside the business transaction, then simulate a connection drop before consumer ACK. When the broker redelivers, verify the listener skips the duplicate side effect and ACKs normally. Explain why an ErrorHandler alone cannot provide exactly-once delivery.

### Self-Assessment Questions

1. At which layers do **org.springframework.util.ErrorHandler** and **RabbitListenerErrorHandler** differ?
2. Why can JSON errors happen before the `@RabbitListener` method executes?
3. What does the default container handler do with certain fatal conversion errors?
4. Does **defaultRequeueRejected=true** guarantee every error gets requeued?
5. When can **convertedMessage=null** occur inside `RabbitListenerErrorHandler`?
6. In Spring AMQP 3.2.x, how many parameters does `RabbitListenerErrorHandler` take?
7. When an endpoint handler **returns an ErrorResponse**, does the broker automatically dead-letter the failing message?
8. Why can returning `null` from an endpoint handler cause an AUTO container to ACK?
9. What are the purpose and risk of **discardFatalsWithXDeath**?
10. Does **rejectManual=true** make Spring manage all ACKs in MANUAL mode?
11. Does **x-death** count every retry made by `RetryOperationsInterceptor`?
12. Why must `processed_events` and business side effects share the same DB transaction?
13. When should you use **AmqpRejectAndDontRequeueException** instead of **ImmediateRequeueAmqpException**?
14. Is enabling **returnExceptions=true** suitable as a JSON contract between microservices?
15. Which metrics distinguish a retry loop, conversion errors, and a DB outage?

## 15. Official References

- [Spring AMQP 3.2 — Handling Exceptions for Annotated Listeners](https://docs.spring.io/spring-amqp/reference/3.2/amqp/receiving-messages/async-annotation-driven/error-handling.html): `RabbitListenerErrorHandler`, `returnExceptions`, null converted messages, and reply semantics.
- [Spring AMQP 3.2 — Exception Handling](https://docs.spring.io/spring-amqp/reference/3.2/amqp/exception-handling.html): `ConditionalRejectingErrorHandler`, fatal exceptions, `x-death`, and `rejectManual`.
- [Spring AMQP 3.2 API — RabbitListenerErrorHandler](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/listener/api/RabbitListenerErrorHandler.html): updated signature receiving `Channel` in 3.2.
- [Spring AMQP 3.2 API — AbstractRabbitListenerContainerFactory](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/config/AbstractRabbitListenerContainerFactory.html): `setErrorHandler` and container factory properties.
- [Spring AMQP 3.2 API — ConditionalRejectingErrorHandler](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/listener/ConditionalRejectingErrorHandler.html): `DefaultExceptionStrategy`, `rejectManual`, `discardFatalsWithXDeath`.
- [Spring AMQP — Listener Retry](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): retry/recovery and broker failures.
- [Spring AMQP — Asynchronous @RabbitListener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): async completion and acknowledgement.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK, requeue, and publisher confirms.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter triggers, `x-death`, routing, and DLX policies.

---

**Key takeaway:** **RabbitListenerErrorHandler** handles errors at an **individual `@RabbitListener` endpoint**: it can return a reply/mark the error handled or rethrow. The **container ErrorHandler**, typically **ConditionalRejectingErrorHandler**, handles errors at the container layer and classifies **fatal** failures to prevent infinite requeueing. **Returning normally can result in an ACK**, whereas **rejecting without requeue only routes to a DLQ when the topology supports it**. Neither handler replaces retry policies, DLQs, publisher confirms, transactions, or idempotency. Manage errors by layer, never swallow unfinished business failures, and monitor **redeliveries, unacked, DLQ, conversion errors, DB commits, and duplicate `eventId`s**.
