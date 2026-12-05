# Classifying Transient Errors vs. Errors Unrecoverable by Retry

## 1. Why Shouldn't Every Error Be Retried?

When using **Spring AMQP** to connect to RabbitMQ, a producer sends an event via `RabbitTemplate` to an exchange, the message is routed via a routing key and binding to a queue, and `@RabbitListener` receives and processes it. When a consumer fails, a more important question than “how many times should we retry?” is:

> **Is the next run likely to succeed without changing the message, code, or configuration?**

If the database is temporarily overloaded, retrying after a delay may succeed. If the JSON has an invalid schema or the order ID does not exist because the input data is nonsensical, trying the same operation a thousand times only creates extra load and logs. If the consumer calls a payment system, the payment side may **have already executed the transaction** before the response timed out; blind retries could even double-charge the customer.

Examples of three error categories:

~~~text
Message: order.created eventId=evt-1001

A. DB returns "connection unavailable"
   -> Can recover once the DB comes back.
   -> Bounded retry with backoff.

B. amount=-100 or JSON cannot be parsed
   -> The same message under the same contract will keep failing.
   -> Do not retry; reject/DLQ and fix producer/schema.

C. Payment API call times out after the request was sent
   -> Unknown whether the payment was recorded.
   -> Reconcile by idempotency key before sending again.
~~~

In the **Message Retries** chapter, this lesson explains how to classify **transient**, **permanent/non-retryable**, and **unknown outcome** failures; how Spring AMQP handles exceptions from `@RabbitListener`; how to use Spring Retry, ACK/NACK, reject/requeue, and dead-lettering; and how to configure attempt limits, backoff, idempotency, transactions, and system observability.

The focus is **consumer-side message processing**. Producer-side publish retries via `RabbitTemplate` are also distinguished, because the two retry directions create different forms of duplication. The Spring Java examples use **Spring Boot 3.x / Spring AMQP 3.x / RabbitMQ AMQP 0-9-1**; when using Spring AMQP 4.x or RabbitMQ 4.3+, check the version notes.

## 2. Classifying the Three Processing Outcomes

### 2.1. Transient / Retryable Errors

Errors caused **outside the payload** that are likely to improve after a delay or once infrastructure recovers:

- Database connection interrupted; transaction deadlock that can be retried per policy.
- Dependent API returns `503 Service Unavailable` or `429 Too Many Requests` with a valid `Retry-After`.
- Connection to a downstream service reset and the system determines the operation **has not produced side effects**.
- A resource lock temporarily held by another service.
- A quota or rate limit designed to allow retrying after a wait.

Critical condition: **retry is only reasonable if the operation is idempotent or guarded against re-execution**. A transient error does not automatically mean retrying immediately is always right.

For instance, a DB transaction that hit a deadlock can be retried from the start **if the entire transaction rolled back** and the code produced no non-rollbackable side effects outside the transaction.

### 2.2. Errors Unrecoverable by Retry Alone (Permanent / Non-Retryable)

Deterministic errors given **the same message and current contract**:

- Body is not valid JSON, or `contentType` / encoding is wrong.
- Cannot deserialize due to missing type mapping or incompatible schema.
- DTO violates `@NotBlank`, `@Positive`, format rules, or required fields.
- `eventType`/`schemaVersion` is unsupported by the consumer.
- Business rules conclude the operation **cannot be performed**: order already canceled, invalid requested operation, resource permanently deleted.
- Bad permissions or fixed credentials, or missing exchange/queue due to misconfiguration: retrying repeatedly before fixing infrastructure will not help.

Do not say “every `RuntimeException` is permanent” or “every database exception is transient”. You must evaluate **the semantics of the root cause and the business context**. A duplicate-key error may indicate **it was already processed successfully earlier** (an idempotent duplicate), or it may genuinely be invalid data.

### 2.3. Ambiguous / Unknown Outcomes

This is the category most likely to cause severe bugs:

~~~text
Consumer -> PaymentService: charge(orderId=ORD-1001)
PaymentService: commits transaction successfully
Network: response lost
Consumer: receives SocketTimeoutException
~~~

From the consumer's perspective, the operation might **have already succeeded**. If it calls `charge(...)` again with a new ID, the customer could be charged twice. The proper approach is:

1. Attach a stable **idempotency key** or transaction/reference ID.
2. Query/reconcile status on the receiver side using that key.
3. Only retry the same logical operation when the API contract allows it.
4. Mark the status as `UNKNOWN` if it cannot be determined yet, rather than blindly lumping it into `RETRYABLE`.

### 2.4. Decision Table

| Situation | Initial classification | Appropriate action |
| --- | --- | --- |
| Database timeout before starting transaction | Transient | Bounded retry with backoff if infrastructure permits. |
| DB deadlock, transaction rolled back | Transient | Retry from a safe transaction boundary. |
| Malformed JSON before entering method | Non-retryable | Container error handler rejects without requeue; DLQ if DLX exists. |
| `@Valid` validation fails | Non-retryable | DLQ/quarantine, fix upstream data. |
| New event type not yet deployed | Do not retry immediately | Quarantine, deploy compatible consumer, then replay with controls. |
| Downstream API 503 | Potentially transient | Backoff/circuit breaker; verify idempotency. |
| Payment API timeout after request sent | Unknown outcome | Reconcile by idempotency key; do not blindly send duplicates. |
| Event already present in `processed_events` table | Processed duplicate | Treat as idempotent success and ACK. |
| Business rule permanently rejects | Non-retryable | Record reason, emit appropriate response/compensation, ACK or DLQ per contract. |
| Exchange does not exist when producer publishes | Misconfiguration | Fix topology/permissions; do not requeue consumer to fix producer. |

Not every `non-retryable` error belongs in a DLQ. For example, a command to “cancel an already-canceled order” may be defined by the domain as a **successful no-op**; in that case, ACK is right. A DLQ is for **messages unprocessable under the contract**, whereas expected business outcomes can be recorded as normal outcomes.

## 3. Which Layers Does an Error Pass Through in Spring AMQP?

~~~mermaid
flowchart TD
    P["RabbitTemplate producer"]
    X["Exchange → binding → queue"]
    L["Listener container receives delivery"]
    C{"Message conversion<br/>+ argument validation"}
    M["@RabbitListener invokes service"]
    CL{"Classify root cause"}
    RET["Bounded retry<br/>backoff"]
    R["Reject without requeue<br/>DLX / DLQ"]
    O["Reconcile UNKNOWN<br/>idempotency"]
    A["Successful ACK<br/>or idempotent no-op"]
    P --> X --> L --> C
    C -- "Invalid/fatal" --> R
    C -- "Valid" --> M --> CL
    CL -- "Transient" --> RET
    RET -- "Retry succeeds" --> A
    RET -- "Attempts exhausted" --> R
    CL -- "Non-retryable" --> R
    CL -- "Unknown outcome" --> O
    O -- "Already processed" --> A
    O -- "Safe to retry" --> RET
    CL -- "Success" --> A
~~~

Spring AMQP has distinct layers:

| Layer | Example mechanism | Meaning |
| --- | --- | --- |
| AMQP message conversion | `MessageConverter`, Jackson JSON | If JSON/type is invalid, the listener method may never run. |
| Handler/validation | `@Payload`, `@Valid`, `@Header` | Argument resolution/validation errors can occur before invocation. |
| Listener method | `@RabbitListener` and domain service | Throws transient/permanent/ambiguous exceptions per application contract. |
| Retry advice | `RetryOperationsInterceptor`, `RetryTemplate` | Retries listener invocation under a bounded policy before the error escapes to the container. |
| Container `ErrorHandler` | `ConditionalRejectingErrorHandler` | Classifies certain fatal exceptions and decides to reject without requeuing. |
| RabbitMQ broker | `basic.ack`, `basic.reject`, `basic.nack`, DLX | Finalizes/requeues/dead-letters the delivery per consumer signals. |

Because JSON errors can be thrown **before the method is invoked**, a `try/catch` block inside `@RabbitListener` cannot catch every error. At the same time, some retry advice only wraps method invocation and does not necessarily handle early conversion failures. Therefore, you need **policy at the container level too**, not only inside business code.

## 4. Spring AMQP Does Not Know by Default Which Errors Are Retryable

In a listener container, an exception escaping the method is usually wrapped in `ListenerExecutionFailedException`. How the container responds to the broker depends on:

- `acknowledge-mode`: `AUTO`, `MANUAL`, or `NONE`;
- `defaultRequeueRejected`;
- Spring Retry advice/recoverer if attached;
- exception types such as `AmqpRejectAndDontRequeueException` or `ImmediateRequeueAmqpException`;
- `ConditionalRejectingErrorHandler` and `FatalExceptionStrategy`;
- RabbitMQ's DLX/DLQ policy and queue type.

**Do not assume “default retry” includes backoff and a maximum attempt count.** Requeuing a delivery on the broker can cause continuous redelivery without proper delay/limit mechanisms. `Spring Retry` also retries broadly by default and needs an exception classifier to avoid retrying permanent errors.

### 4.1. Two Exceptions Controlling Requeue Behavior

In Spring AMQP:

~~~java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.ImmediateRequeueAmqpException;
~~~

- `AmqpRejectAndDontRequeueException`: requests rejecting **without requeue** when the error reaches the container, regardless of container-level `defaultRequeueRejected`.
- `ImmediateRequeueAmqpException`: requests **requeuing** the delivery, commonly used when the container's default policy does not requeue.

**Warning about retry advice:** when an interceptor sits outside the method, the interceptor itself must also be configured to recognize non-retryable exceptions. Merely throwing `AmqpRejectAndDontRequeueException` **inside the method** does not guarantee the advice will not retry that exception before it reaches the container.

### 4.2. Fatal Exceptions Before the Method

Spring AMQP's default `ConditionalRejectingErrorHandler` recognizes several **unrecoverable** exception types, typically:

- `org.springframework.amqp.support.converter.MessageConversionException`;
- `org.springframework.messaging.converter.MessageConversionException`;
- `org.springframework.messaging.handler.annotation.support.MethodArgumentNotValidException`;
- listener parameter type errors, `ClassCastException`, or mismatched methods in the cases listed by the framework.

When classified as fatal, the handler can throw `AmqpRejectAndDontRequeueException` so the broker does not requeue. Spring AMQP also has special handling for fatal messages that already carry an `x-death` header to prevent dead-letter loops; exact behavior may depend on version and configuration.

**Do not expand the fatal list to “every RuntimeException”.** Exceptions from DB timeouts usually need separate evaluation. If you define a custom `FatalExceptionStrategy`, ensure it inspects the actual root cause inside `ListenerExecutionFailedException`.

## 5. Comparing Three Retry Tiers: Local, Broker, and Delayed

| Retry type | Where does it execute? | Pros | Risks/limitations |
| --- | --- | --- | --- |
| **Local stateless retry** | Spring Retry reruns the listener before the method invocation returns. | Simple, low network overhead, suits very brief transient glitches. | Holds the delivery unacked and occupies a consumer thread; can slow the queue. |
| **Local stateful retry** | Spring Retry stores retry state by message ID, typically coordinating rollback/redelivery. | Useful when an outer transaction must roll back before retrying. | Requires stable message identity and clear transaction/requeue rules. |
| **Broker immediate requeue** | Consumer NACKs/rejects with `requeue=true`; broker redelivers. | Does not hold retry sleep inside the method; another consumer can pick it up. | Easily causes a high-speed **redelivery loop**, increases load, has no built-in backoff. |
| **Delayed retry** | Retry queue with TTL + DLX, scheduler/DB job, or queue-type/version-specific features. | Controlled wait, avoids hot loops, suits longer outages. | Topology, durability, retry accounting, and loss/duplication risks are more complex. |
| **Manual replay from DLQ** | Operator/replay tool after fixing the bug. | Suits permanent schema/contract errors at ingestion time. | Must prevent duplicates and avoid replaying before the bug is fixed. |

Choose the mechanism based on **how long the failure is expected to last**. A brief DB deadlock may fit a few local retries; a 30-minute outage of a downstream service should not be handled with `Thread.sleep(30 minutes)` inside a listener.

### 5.1. Stateless and Stateful Are Not Equivalent

**Stateless retry** re-invokes the listener within the same execution chain, suitable when the service can re-run and a fresh transaction is opened on each retry (or there is no outer transaction). It is unsuitable if **a transaction outside the advice** was already marked rollback-only after the first attempt.

**Stateful retry** is suitable when a surrounding transaction must roll back between redeliveries. The retry context is keyed by message identity (usually `messageId`); a missing ID can affect recovery behavior. Verify semantics with your transaction manager, container factory, and Spring AMQP version.

Do not enable stateful retry merely because it sounds “more durable”: retry state does not replace an inbox/outbox database and does not create exactly-once delivery.

## 6. Self-Contained Example: Event, Queue, Exchange, and Listener

The following example targets **Spring Boot 3.x, Spring AMQP 3.x, Java 17+** and RabbitMQ AMQP 0-9-1. A simple application receives order-created events, validates data, and calls an application service.

### 6.1. Dependencies

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    implementation 'org.springframework.boot:spring-boot-starter-json'
    implementation 'org.springframework.retry:spring-retry'
}
~~~

`spring-retry` must be on the classpath when using Spring Retry interceptors. In Spring Boot 3.x, the Jackson JSON converter ships with Jackson 2; if moving to Spring AMQP 4.x/Jackson 3, update the converter and starter/dependencies to a compatible set.

`application.yml` for the lab:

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
        prefetch: 5
~~~

`guest/guest` is only for localhost demos; production needs dedicated accounts/vhosts/permissions along with secrets protection and TLS.

### 6.2. Topology Declaration with DLX/DLQ

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderRetryTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String ROUTING_KEY = "order.created";
    public static final String QUEUE = "orders.process.q";
    public static final String DLX = "orders.dead";
    public static final String DLQ = "orders.failed.q";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    DirectExchange deadExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("orders.failed")
                .build();
    }

    @Bean
    Queue deadQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding ordersBinding(Queue ordersQueue, DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }

    @Bean
    Binding deadBinding(Queue deadQueue, DirectExchange deadExchange) {
        return BindingBuilder.bind(deadQueue)
                .to(deadExchange)
                .with("orders.failed");
    }
}
~~~

Spring `RabbitAdmin` can declare the topology from these beans when the connection is properly configured. In production, RabbitMQ recommends considering **policies** for DLX so you can adjust them without redeclaring queues; in the lab, queue arguments keep the example self-contained.

**Important:** rejecting without requeuing only routes to a DLQ if **the DLX and target binding exist and are valid**. Without a DLX configured, RabbitMQ can discard the message. A DLX does not automatically turn every error into a retry with backoff.

### 6.3. DTO and Business Exceptions

~~~java
public record OrderCreatedEvent(
        String eventId,
        String orderId,
        long amount,
        String schemaVersion
) {}
~~~

Two exceptions express **error semantics**, rather than forcing callers to infer them from a generic error code:

~~~java
public class TransientDependencyException extends RuntimeException {
    public TransientDependencyException(String message, Throwable cause) {
        super(message, cause);
    }
}

public class InvalidOrderEventException extends RuntimeException {
    public InvalidOrderEventException(String message) {
        super(message);
    }
}
~~~

Place the two public classes in **two separate Java files** when implementing a real project. These are lesson code snippets and are not meant to be concatenated into a single file.

### 6.4. Listener Checking the Contract Before Side Effects

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {
    private final OrderProcessingService orderService;

    public OrderCreatedListener(OrderProcessingService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(
            queues = OrderRetryTopology.QUEUE,
            containerFactory = "ordersRetryFactory")
    public void handle(OrderCreatedEvent event) {
        if (event.eventId() == null || event.eventId().isBlank()) {
            throw new InvalidOrderEventException("Missing eventId");
        }
        if (!"1".equals(event.schemaVersion())) {
            throw new InvalidOrderEventException("Unsupported schemaVersion");
        }
        if (event.amount() <= 0) {
            throw new InvalidOrderEventException("amount must be positive");
        }

        // Service must record an idempotency marker in the same business transaction.
        // If a dependency fails transiently, the service can throw
        // TransientDependencyException with the root cause.
        orderService.applyIdempotently(event);
    }
}
~~~

`OrderProcessingService` is a domain/application service implemented by the project. Contract:

~~~java
public interface OrderProcessingService {
    // Success / already-processed no-op -> return.
    // Transient dependency -> TransientDependencyException.
    // Unknown outcome -> requires reconciliation by eventId.
    void applyIdempotently(OrderCreatedEvent event);
}
~~~

**Do not throw `TransientDependencyException` for every poorly understood error.** If the DB reports a unique constraint violation because `eventId` was already processed, the service should intentionally detect the duplicate and return success/no-op so the listener ACKs instead of retrying or dead-lettering.

## 7. Configuring Retry Classified by Exception

### 7.1. Why Inspect the Cause Chain?

Spring listeners often wrap exceptions in `ListenerExecutionFailedException`. If a retry classifier only inspects the outermost class, both `InvalidOrderEventException` and `TransientDependencyException` may look identical.

Spring Retry supports `SimpleRetryPolicy` with `traverseCauses=true`, enabling classification by the underlying cause:

~~~java
import java.util.HashMap;
import java.util.Map;
import org.springframework.retry.policy.SimpleRetryPolicy;

Map<Class<? extends Throwable>, Boolean> retryable = new HashMap<>();
retryable.put(TransientDependencyException.class, true);
retryable.put(InvalidOrderEventException.class, false);

// 4 TOTAL executions: initial attempt + up to 3 retries.
// traverseCauses=true: inspect underlying causes inside wrappers.
// defaultValue=false: undeclared errors are not retried.
SimpleRetryPolicy policy =
        new SimpleRetryPolicy(4, retryable, true, false);
~~~

`maxAttempts=4` means **total invocations**, not four retries after the initial attempt. Using `defaultValue=false` is conservative: when a new exception type appears, classify it explicitly before deciding to retry. In production, specify exact timeout types, DB errors, and HTTP status codes that are retryable instead of relying solely on outer wrapper names.

### 7.2. Retry Interceptor with Exponential Backoff and Recoverer

~~~java
import java.util.Map;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.retry.interceptor.RetryOperationsInterceptor;
import org.springframework.retry.policy.SimpleRetryPolicy;

@Configuration
public class OrderRetryConfiguration {

    @Bean
    Jackson2JsonMessageConverter ordersJsonConverter() {
        return new Jackson2JsonMessageConverter();
    }

    @Bean
    RetryOperationsInterceptor orderRetryInterceptor() {
        SimpleRetryPolicy policy = new SimpleRetryPolicy(
                4,
                Map.of(
                        TransientDependencyException.class, true,
                        InvalidOrderEventException.class, false
                ),
                true,
                false
        );

        return RetryInterceptorBuilder.stateless()
                .retryPolicy(policy)
                .backOffOptions(500L, 2.0, 5_000L)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build();
    }

    @Bean
    SimpleRabbitListenerContainerFactory ordersRetryFactory(
            ConnectionFactory connectionFactory,
            Jackson2JsonMessageConverter ordersJsonConverter,
            RetryOperationsInterceptor orderRetryInterceptor) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(ordersJsonConverter);
        factory.setPrefetchCount(5);
        factory.setConcurrentConsumers(2);
        factory.setDefaultRequeueRejected(false);
        factory.setAdviceChain(orderRetryInterceptor);
        return factory;
    }
}
~~~

**What this configuration means:**

1. `retryPolicy` allows retries **only** for `TransientDependencyException` found in the cause chain.
2. `backOffOptions(500, 2.0, 5000)` produces increasing waits between attempts, capped at 5 seconds in this example. Do not rely on this backoff for multi-hour outages.
3. `RejectAndDontRequeueRecoverer` runs when retries cannot continue or attempts are exhausted; it requests rejecting without requeue, allowing the message into the DLQ when a DLX is configured.
4. `setAdviceChain(...)` attaches retry to this listener container factory; it does not automatically apply to every other listener in the application.
5. `setDefaultRequeueRejected(false)` prevents other escaping errors from being immediately requeued in a hot loop; this is an **intentional example policy**. Production can use tailored policies per error group and route.
6. With Spring Boot auto-configuration, if you create a custom factory, configure its converter, retry, and error handling explicitly; do not assume all settings from the default factory are copied over automatically.

**Version note:** the Java example uses `Jackson2JsonMessageConverter` for Spring AMQP 3.x. Spring AMQP 4.x moves to the Jackson 3–based `JacksonJsonMessageConverter` API; choose dependencies and converters matching your Spring/Boot versions. Spring Retry APIs must also match your version.

### 7.3. Do Not Confuse a Recoverer with “Business Success”

A Spring Retry `MessageRecoverer` can **handle the error and return normally**. If a default recoverer merely logs/swallows the error without throwing an exception, the container may **ACK the message** and RabbitMQ **will not dead-letter it**, even though business logic never completed.

That is why the example uses `RejectAndDontRequeueRecoverer` when the goal is reject/DLQ after retries. Another option is `RepublishMessageRecoverer` to **republish the failed message to an error exchange** with exception metadata attached. When that recoverer republishes successfully and returns, the original delivery may be ACKed; you must design for publisher confirms/returns and the crash risk between republish and ACK when high reliability is required.

**Do not use both recovery strategies for the same error without understanding the final result:**

- `RejectAndDontRequeueRecoverer` → broker rejects the old delivery; DLX dead-letters it if configured.
- `RepublishMessageRecoverer` → application actively publishes a new message to an error exchange; the old delivery may be ACKed.

These two mechanisms are not identical in durability, headers, routing, or message loss/duplication risks.

## 8. Producer Sending Events with a Stable ID

If the listener expects `OrderCreatedEvent` as JSON, the producer needs a matching converter. Example of an explicit `RabbitTemplate`:

~~~java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderPublisherConfiguration {

    @Bean
    RabbitTemplate rabbitTemplate(
            ConnectionFactory connectionFactory,
            Jackson2JsonMessageConverter ordersJsonConverter) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMessageConverter(ordersJsonConverter);
        return template;
    }
}
~~~

Producer:

~~~java
import java.util.UUID;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate template;

    public OrderEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(OrderCreatedEvent event) {
        template.convertAndSend(
                OrderRetryTopology.EXCHANGE,
                OrderRetryTopology.ROUTING_KEY,
                event,
                message -> {
                    message.getMessageProperties().setMessageId(event.eventId());
                    return message;
                }
        );
    }

    public void publishOne() {
        String id = UUID.randomUUID().toString();
        publish(new OrderCreatedEvent(id, "ORD-1001", 250_000L, "1"));
    }
}
~~~

**Note:** when retrying **the same logical event** because the producer does not know whether the publisher confirm arrived, preserve the same `eventId/messageId`; do not call `publishOne()` again to generate a fresh UUID for an old event. Consumers cannot rely on delivery tags to detect producer-side duplicates.

`RabbitTemplate.convertAndSend(...)` not throwing an exception **does not mean** the consumer processed the message. Publisher confirms/mandatory returns belong to the send phase, whereas listener retry and ACK/NACK belong to the receive phase.

## 9. When an Error Occurs Before the @RabbitListener Method

A malformed JSON message can fail at **message conversion** before Spring calls `OrderCreatedListener.handle(...)`. When that happens:

- The method cannot `catch` the error because it has not been invoked yet.
- `RetryOperationsInterceptor` attached to method invocation is not the sole handling mechanism.
- The container's `ConditionalRejectingErrorHandler` can identify conversion or argument validation errors as **fatal** and reject without requeue.
- The DLQ receives the message only if a valid dead-letter topology exists; without a DLX, the broker may discard it.

Example malformed body:

~~~text
Body: {"eventId": "evt-1001", "amount": }
contentType: application/json

=> Jackson JSON converter cannot parse it.
=> Do not requeue this message indefinitely.
=> Log root cause and hold the failed message in DLQ/quarantine if needed.
~~~

Do not try to solve this by **catching every error and throwing `ImmediateRequeueAmqpException`**. Doing so can defeat poison-message removal and trigger a requeue loop.

## 10. Local Retry Keeps the Delivery Unacked

During local stateless retry, the listener can execute multiple times **before the container acknowledges the delivery**. Suppose four retries run with backoff:

~~~text
T0:       Broker delivers evt-1001 -> UNACKNOWLEDGED
T0:       Attempt #1 -> DB timeout
T0+0.5s:  Attempt #2 -> DB timeout
T0+1.5s:  Attempt #3 -> DB timeout
T0+3.5s:  Attempt #4 -> succeeds
T0+...:   Container ACK
~~~

During that interval, the delivery may still occupy **a prefetch slot**; with many consumers and slow retries, throughput drops and `messages_unacknowledged` climbs. If retry/blocking lasts longer than the broker's **consumer acknowledgement timeout**, the channel may be closed before ACK.

Tune these together:

- `maxAttempts`: total attempts, including the initial one.
- Backoff: increasing wait time; add jitter if many replicas retry concurrently.
- Prefetch: number of unACKed deliveries a consumer can hold.
- Concurrency: number of parallel consumers, sized to CPU/DB/downstream capacity.
- Service and broker consumer ACK timeouts; do not let retries hold deliveries indefinitely.

For multi-minute outages, consider **delayed retry** or a durable job/outbox instead of sleeping a listener thread.

## 11. Broker Requeue Has No Built-In Backoff

### 11.1. Why Can `requeue=true` Cause a Hot Loop?

If the listener always throws and the container repeatedly rejects/NACKs with `requeue=true`, the broker can immediately redeliver the message:

~~~mermaid
flowchart LR
    Q["orders.process.q"]
    C["@RabbitListener"]
    E["Transient failure?"]
    Q -->|"Deliver"| C -->|"NACK/requeue=true"| Q
    C -->|"No delay, repeats"| E
~~~

When all consumers immediately reject the same message, the requeue/redelivery loop consumes CPU, network, and logs without helping downstream recover any faster. Setting `requeue=true` provides no exponential backoff on its own.

### 11.2. BasicReject and BasicNack: Differences in Newer RabbitMQ

In RabbitMQ AMQP 0-9-1, `basic.reject` rejects **a single delivery**, while `basic.nack` can reject multiple deliveries with `multiple=true`. However, in **RabbitMQ 4.3+**, quorum queues also distinguish these two signals when counting poison-message failures:

| Requeue signal | RabbitMQ 4.3+ with quorum queues | Implication |
| --- | --- | --- |
| `basic.reject(requeue=true)` | Counted as a failed delivery attempt; increments `delivery-count`. | Can reach `delivery-limit` and be dead-lettered/dropped. |
| `basic.nack(requeue=true)` | Treated as an unprocessed delivery signal; increments `acquired-count`, **does not increment `delivery-count`**. | Relying solely on `delivery-limit` may **not** stop a NACK loop. |

This is **version- and queue-type-dependent behavior**. In RabbitMQ **4.2 and earlier**, requeue counting differs. Do not rely on one fixed rule across all brokers. When designing poison-message policies for quorum queues, check **RabbitMQ version, queue arguments/policies, `x-delivery-count`, and `x-acquired-count`**, and verify whether the Spring container emits ACK, NACK, or Reject.

RabbitMQ 4.0+ has a default quorum queue `delivery-limit` of **20** in many setups, but this limit does not replace a business retry policy. Once the limit is exceeded, the message is dead-lettered or dropped depending on DLX. For classic queues, do not assume the same delivery-limit mechanism exists.

### 11.3. Be Careful with Manual ACK/NACK

~~~java
// Inside a @RabbitListener method with AcknowledgeMode.MANUAL:
channel.basicAck(deliveryTag, false);           // Complete the delivery.
channel.basicReject(deliveryTag, false);        // Reject without requeue.
channel.basicNack(deliveryTag, false, true);    // Requeue; can create a hot loop.
~~~

These are **three mutually exclusive alternatives**; **never call all three for the same delivery**. `deliveryTag` is channel-scoped, not an event ID. Double ACK/NACK can close the channel due to an invalid delivery tag. Do not attempt Manual ACK while the listener factory is still set to `AUTO`, sending overlapping ACKs.

## 12. Delayed Retry and DLQ: Designing the Path

A retry topology with backoff can look like this:

~~~mermaid
flowchart LR
    MAIN["Main queue<br/>orders.process.q"]
    C["Consumer"]
    R["Retry queue<br/>TTL/backoff"]
    DL["Dead-letter exchange"]
    FINAL["Final DLQ<br/>orders.failed.q"]
    MAIN --> C
    C -- "Transient, attempts remaining" --> R
    R -- "Delay expired, return to main" --> MAIN
    C -- "Permanent or attempts exhausted" --> DL --> FINAL
~~~

**Note on semantics:** with TTL + DLX, messages can loop *main → retry queue → main*. Design clearly:

- What is the maximum number of attempts? Track the count properly without resetting indefinitely.
- Are retries counted by **business attempts** or **broker deliveries**?
- Is `eventId` kept stable? Yes.
- After exhausting attempts, does the message go to a **final DLQ** or get discarded?
- Are DLX/bindings correct, with no infinite loop?
- What guarantees apply to delivery/requeue and cross-queue publishing if a broker/node fails?

RabbitMQ offers newer **quorum queue delayed retry** options in supported versions; when using them, compare with TTL/DLX topology and choose the mechanism fitting your queue type, version, and data guarantees. Do not assume all classic/quorum queues or all RabbitMQ releases share the same feature.

### 12.1. A DLQ Is Not “Immediate Retry Storage”

A **final DLQ** isolates messages that cannot be processed under current conditions, preserving evidence for investigation, contract fixes, and replay. A **retry queue** is an intentional waiting area for recoverable errors.

If every failed message goes to a DLQ with TTL and automatically returns to main with no limit, permanent JSON errors will cycle forever. You need a **terminal exit**, bounded attempts, and alerts.

### 12.2. Do Not Assume `x-death` Is an Exact Attempt Count

`x-death` is metadata added/updated by the broker during dead-lettering, containing information such as reason, queue, exchange, and count as aggregated by RabbitMQ. It **does not automatically equal** the number of times your Java method ran, especially when:

- Local retries run multiple times on **one delivery**.
- The producer explicitly republishes a new message.
- The message traverses multiple retry queues.
- The broker modifies/overwrites/condenses certain headers across dead-lettering.

If you need exact business retry limits, maintain a system-controlled `attemptId` or retry state, keep the same `eventId` for the logical event, and treat broker headers as supplementary signals.

## 13. Retrying Safely Is Not Possible When Outcome Is Unknown

For actions with **external side effects**, especially payments, sending emails, dispatching notifications, or mutating external APIs:

~~~text
Step 1: Consumer calls downstream to place order/charge.
Step 2: Downstream COMMITS successfully.
Step 3: Connection drops before response reaches consumer.
Step 4: Listener throws timeout.
Step 5: Local retry executes the same action again.
~~~

The retry can cause a **double charge**, two emails, or two orders unless safeguarded.

Solution:

1. Generate a stable `operationId`/`idempotencyKey` for **one logical operation**, independent of attempt ID.
2. Send the key to downstream on every retry, if downstream supports idempotency.
3. If downstream supports querying status by key, reconcile before issuing another mutation.
4. If the outcome remains unknown, mark `UNKNOWN` for ongoing reconciliation rather than “assuming failure” and issuing a new request.
5. When emitting downstream events based on side effects, use a **transactional outbox** or an equivalent reliable mechanism.

**Consumer and producer idempotency solve different layers:**

- The producer may resend an event after losing a publisher confirm.
- The broker may redeliver when the consumer commits the DB but loses the ACK.
- The consumer may retry a downstream call.

All three carry duplication risks. A stable `eventId` and transaction/idempotency contracts are the foundation for surviving those retry loops.

## 14. Transactional Outbox, Inbox, and the ACK Boundary

### 14.1. Inbox / Idempotent Consumer

Sample table:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      VARCHAR(100) NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

When the consumer receives `evt-1001`, within **a single database transaction**:

1. Attempt to claim the `(consumer_name, event_id)` key.
2. If it already exists in a completed state, treat it as a duplicate and **do not re-run side effects**.
3. If not present, execute business logic and mark processed **in the same transaction**.
4. After a successful commit, the listener returns so the `AUTO` container sends ACK.

Do not record `processed` first and perform business logic in a separate transaction: if it crashes between the two steps, a retry may see “already processed” and skip work that never finished. For side effects outside the DB, you need downstream idempotency or explicit saga/compensation.

### 14.2. Outbox at the Producer

The producer writes business data and an outbox event record in the same DB transaction. A publisher worker sends events from the outbox, awaits publisher confirm/return, and updates status. If no confirm arrives, the event **may or may not have entered the broker**; the worker retries with **the same event ID**.

Outbox reduces the risk of **missed publishes**, while inbox/idempotency reduces the risk of **duplicate processing**. Neither turns RabbitMQ into exactly-once delivery; together they enable **at-least-once processing with controlled side effects**.

### 14.3. Choosing ACK Mode

| Spring ACK mode | Meaning | Considerations during retry |
| --- | --- | --- |
| `AUTO` | Container ACKs after method succeeds; handles errors per container policy. | Local retry keeps delivery unacked; final failure is decided by recoverer/error handler. |
| `MANUAL` | Code calls `basicAck/basicNack/basicReject`. | Must acknowledge exactly once; errors before method need container error handler; do not confuse `deliveryTag` with `eventId`. |
| `NONE` | Broker does not wait for ACK after delivery/processing. | If consumer fails, broker may consider delivery done; unsuitable when reliable retry is needed. |

Do not confuse Spring's `AcknowledgeMode.AUTO` with RabbitMQ's `autoAck=true`. Under AUTO, the container ACKs after processing; under NONE, the broker does not wait for manual ACKs.

## 15. Controlling Total Attempts and Time Budgets

A retry policy should not specify only `maxAttempts`. Control:

| Component | Meaning |
| --- | --- |
| Max attempts | Total processing attempts for one logical event, including the initial attempt by convention. |
| Per-attempt timeout | Maximum wait per downstream/DB call. |
| Backoff + jitter | Reduces simultaneous retries across many service replicas. |
| Total retry budget | Maximum elapsed time from first receipt before routing to delayed retry/DLQ. |
| Circuit breaker | Reduces downstream calls when a dependency is failing broadly. |
| Consumer prefetch | Avoids pulling too many unACKed deliveries upfront. |
| Consumer acknowledgement timeout | Broker may close the channel if a delivery is held too long. |
| DLQ/quarantine policy | Terminal path when errors are unrecoverable or attempts are exhausted. |

### 15.1. Example of Calculating Total Local Retry Duration

Suppose four attempts, each with a 3-second timeout, and backoffs of 0.5 s, 1 s, and 2 s between attempts:

\[
\text{Worst-case local duration} \approx 4\times3 + 0.5+1+2 = 15.5\text{ seconds}
\]

This excludes application, DB, and ACK overhead. If the broker consumer timeout is near that threshold, reduce the total retry budget or switch to delayed retry so deliveries are not held too long. In practice, do not set the consumer timeout too low; check the RabbitMQ threshold in effect.

### 15.2. Retry Storm

When 20 replicas simultaneously call a failing service and each instance retries multiple times immediately, load on downstream can multiply right when it is weakest. Use **exponential backoff, jitter, circuit breakers, bounded concurrency**, and the ability to return events to a durable queue during prolonged incidents.

Do not leave long `Thread.sleep(...)` calls inside listeners as a production solution for multi-minute outages.

## 16. Observability: Count Failures by Cause, Not Just Exceptions

### 16.1. Useful Metrics

| Suggested metric | Meaning |
| --- | --- |
| `message_processing_success_total` | Number of successful business executions / idempotent no-ops. |
| `message_failure_total{classification}` | Failures grouped by transient/permanent/unknown. |
| `message_retry_attempt_total{reason}` | Actual retry attempts performed by Spring/app. |
| `message_retry_exhausted_total` | Events exceeding the retry budget. |
| `message_dlq_total{reason}` | Messages sent to DLQ by cause group. |
| `message_reconciliation_pending` | Events with unknown external side-effect outcomes. |
| `message_duplicate_suppressed_total` | Previously processed events safely skipped. |
| `queue_messages_ready` / `queue_messages_unacknowledged` | Backlog and unACKed deliveries. |
| `queue_redeliver_rate` | Rate at which the broker redelivers messages. |
| `listener_processing_duration` p95/p99 | Processing latency and impact of synchronous retries. |
| `downstream_failure_rate` / `downstream_circuit_open` | Distinguishes dependency outages from poison messages. |

The names above are **recommended application instrumentation**, not built-in Spring/RabbitMQ metrics by default. Logs should include `eventId`, `attemptId`, `correlationId`, exchange, routing key, queue, vhost, exception root cause, retry classification, and outcome.

### 16.2. Diagnostic Table

| Symptom | Suspect | How to check |
| --- | --- | --- |
| Malformed JSON message processed in an endless loop | Fatal conversion not rejected, or DLX loop. | Container ErrorHandler, content type, DLX, `x-death`. |
| DB timeouts rising, unacked rising | Local retry too long or DB pool exhausted. | Retry policy, prefetch, DB timeout, concurrency. |
| DLQ empty despite continuous errors | Recoverer “logs and swallows error”, missing DLX, or still requeuing. | `MessageRecoverer`, `defaultRequeueRejected`, queue arguments. |
| One payment recorded twice | Retry after timeout without reconciliation/idempotency. | Stable operation ID, downstream idempotency logs. |
| Quorum queue never hits delivery limit despite repeated requeues | RabbitMQ 4.3+ and `basic.nack(requeue=true)` not incrementing delivery-count. | Broker version, `x-acquired-count`, `x-delivery-count`, actual reject/nack. |
| Consumer channel closed during long retries | Consumer ACK timeout. | Broker logs, processing duration, prefetch, retry budget. |
| Retry count in logs exceeds broker redelivery count | Local Spring Retry runs within the same delivery. | Interceptor metrics vs RabbitMQ headers. |
| Message with same eventId arrives again after lost publisher confirm | Producer publish retry. | Outbox attempts, eventId, deduplication. |

A good dashboard must distinguish **application retry attempts** from **broker redeliveries**; they are not a single shared counter.

## 17. Lab Exercises by Failure Category

Practice with a local RabbitMQ instance with Management UI and Spring Boot 3.x. Never inject simulated failures on production queues.

| Step | Action | What to verify |
| --- | --- | --- |
| 1 | Start the topology in section 6 and listener with retry factory in section 7. | Exchange, main queue, DLX/DLQ, and converter work. |
| 2 | Send a valid `OrderCreatedEvent`. | Service succeeds, consumer ACKs, nothing enters DLQ. |
| 3 | Make the service throw `TransientDependencyException` twice then succeed on the third try. | Retry advice runs three attempts with backoff; only one broker delivery. |
| 4 | Make the service always throw `TransientDependencyException`. | All four attempts exhaust; recoverer rejects without requeue; DLQ receives message if DLX is right. |
| 5 | Send an event with `amount=-100`. | `InvalidOrderEventException` is not retried repeatedly; error is handled per policy. |
| 6 | Send a raw syntactically invalid JSON message with content type JSON. | Converter/handler reports fatal before method; inspect DLQ and root cause. |
| 7 | Briefly stop the DB then bring it back. | Local retry can succeed for brief outages; for long outages, test delayed retry so consumer threads aren't tied up. |
| 8 | Have mock payment commit successfully then throw timeout. | Consumer does not create duplicate charges when retrying with same idempotency key/reconciling. |
| 9 | Re-send the same `eventId` as a new message. | Inbox/unique eventId blocks duplicate side effects; listener ACKs no-op. |
| 10 | Enable continuous `requeue=true` only in an isolated lab. | Observe redelivery loop; compare against bounded backoff and DLQ. |
| 11 | If using RabbitMQ 4.3+ quorum queues, verify the difference between `basic.reject` and `basic.nack` via headers/broker metrics. | Do not mistakenly rely on delivery-limit to stop a NACK loop. |
| 12 | Intentionally route an exhausted message to DLQ, fix code/schema, then replay with controls. | EventId stays preserved, no duplicate side effects, replay audit exists. |

### Result Recording Template

~~~text
Spring AMQP / RabbitMQ version:
Queue type: classic / quorum
Message ID / Event ID:
Publish attempt ID:
Listener delivery number (if measurable):
Spring Retry attempt number:
Root cause:
Classification: TRANSIENT / PERMANENT / UNKNOWN / DUPLICATE
Configured maxAttempts:
Backoff / jitter:
Duration of attempts and total:
ACK / NACK / reject / requeue:
RabbitMQ redelivered / x-death / x-delivery-count:
DLQ outcome:
Idempotency result:
DB transaction / downstream reconciliation:
~~~

To test malformed JSON, use `RabbitTemplate.send(...)` with a raw `org.springframework.amqp.core.Message` and `contentType=application/json`; do not merely send a String that the converter labels `text/plain` and assume the listener is validating JSON. Tests must separate **conversion failures before the method** from **business exceptions inside the method**.

## 18. Common Mistakes

**“If it's an exception, just retry five times.”** No. Invalid JSON or validation failures will stay invalid; retrying only adds load.

**“Every timeout is retryable.”** No. Timeouts after downstream may have committed must be reconciled by idempotency key.

**“With Spring Retry enabled, we don't need a DLQ.”** No. Once attempts are exhausted or errors are non-retryable, you still need an inspectable outcome/quarantine.

**“Using a DLQ means messages can never be lost.”** No. You must configure DLX/bindings, queue durability, queue type, and dead-letter safety; DLX can have limits when brokers/nodes are unavailable.

**“`defaultRequeueRejected=false` is smart error classification.”** No. It is a blanket policy that can reject transient errors too without separate retry advice/handlers.

**“Throwing `AmqpRejectAndDontRequeueException` makes Spring Retry always skip it.”** Not automatically. Retry advice needs an exception classifier; otherwise the advice may still retry before the error reaches the container.

**“`x-death` tells the exact number of times code processed the message.”** No. Spring Retry, republishes, and dead-lettering create multiple distinct attempt layers.

**“Quorum `delivery-limit` always stops `requeue=true`.”** No. RabbitMQ 4.3+ distinguishes `basic.reject` from `basic.nack` in incrementing `delivery-count`.

**“Prefetch=1 guarantees single execution.”** No. A lost ACK after DB commit can still trigger redelivery; idempotency is required.

**“A recoverer returning normally means business logic succeeded.”** No. A recoverer may simply log and cause the container to ACK; choose recovery semantics deliberately.

**“A DLQ loop with TTL is a complete retry policy.”** No. You need bounded attempts, a terminal exit, preserved IDs, observability, and poison-message handling.

## 19. Self-Check Questions

**Question 1.** With syntactically invalid JSON, will retrying after 5 seconds help parse the message?

**Answer:** No, if the body/contract has not changed. Reject without requeuing and route to DLQ/quarantine to fix.

**Question 2.** How many retries after the initial attempt does `maxAttempts=4` in `SimpleRetryPolicy` allow?

**Answer:** At most **3 retries**, for a total of 4 invocations if prior attempts fail and the policy allows it.

**Question 3.** Why is `traverseCauses=true` needed?

**Answer:** Because Spring listeners may wrap business errors in `ListenerExecutionFailedException`; the classifier needs to inspect deeper causes to classify accurately.

**Question 4.** A payment API times out when it may already have charged the user—should you send a new request with a new idempotency key?

**Answer:** No. Reconcile, and if retrying, use the same key per the contract to avoid double charging.

**Question 5.** How do `AmqpRejectAndDontRequeueException` and `ImmediateRequeueAmqpException` differ?

**Answer:** One requests rejecting without requeue; the other requests requeuing. The retry interceptor still needs its own classifier before the error reaches the container.

**Question 6.** Why can't `RepublishMessageRecoverer` and `RejectAndDontRequeueRecoverer` be treated as identical?

**Answer:** One **publishes a new error message** to an error exchange; the other tells the broker to **reject the original delivery** to trigger DLX. Side effects, confirms, and message paths differ.

**Question 7.** On RabbitMQ 4.3+ using quorum queues, will repeated `basic.nack(requeue=true)` definitely trigger `delivery-limit`?

**Answer:** No. Under 4.3+ semantics, NACK requeue does not increment `delivery-count`; you need application-level retry limits or version-appropriate reject behavior.

**Question 8.** Why does a consumer need idempotency even when publisher confirms and bounded retries are in place?

**Answer:** Because the producer may resend after a lost confirm and the broker may redeliver after a lost ACK; retry advice can also re-invoke the service. None of those three creates exactly-once side effects on its own.

## 20. References

- [Spring AMQP 3.2 — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/3.2/amqp/resilience-recovering-from-errors-and-broker-failures.html): stateless/stateful retry, `RetryInterceptorBuilder`, `MessageRecoverer`, `RepublishMessageRecoverer`, and cause-chain classification.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `ConditionalRejectingErrorHandler`, fatal conversion/validation, and reject/requeue.
- [Spring Retry — SimpleRetryPolicy](https://docs.spring.io/spring-retry/docs/current/apidocs/spring.retry/org/springframework/retry/policy/SimpleRetryPolicy.html): `maxAttempts`, retryable exception map, `traverseCauses`.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK and requeue/redelivery loops.
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `basic.reject`/`basic.nack`, including version-dependent differences in poison-message accounting.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limit, poison messages, `x-delivery-count`, and delayed retry mechanisms by version.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter reasons, DLX policies, dead-lettering safety, and limitations.
- [Spring AMQP — Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): prefetch, ACK mode, and listener container behavior.

**Remember:** In **Spring AMQP**, before retrying you must classify **transient errors**, **errors unrecoverable by retrying the same message**, and **unknown side-effect outcomes**. Use **Spring Retry with an exception classifier, bounded attempts, and backoff** for brief transient errors; use **reject without requeue + DLX/DLQ** for poison messages; use **reconciliation/idempotency keys** for uncertain outcomes. When outages last longer, consider delayed retry or durable jobs rather than hot requeues. Finally, combine **RabbitTemplate publisher confirms**, proper exchange/queue/binding routing, `@RabbitListener` ACK, transactions, outbox/inbox, and observability to build a reliable asynchronous processing system.
