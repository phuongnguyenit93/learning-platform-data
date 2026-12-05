# Timing of ACK When a Listener Returns Successfully

## Lesson Objectives

In **Spring AMQP**, **RabbitTemplate** sends messages to RabbitMQ via an **exchange**, **routing key**, and **binding**; **@RabbitListener** receives messages from a queue for background processing. To decide when RabbitMQ is allowed to remove a message from the queue, the consumer needs an **acknowledgement** (ACK) mechanism.

An easy-to-remember statement—though **not completely sufficient on its own**—is:

> With **AcknowledgeMode.AUTO**, Spring AMQP automatically ACKs when the listener processes successfully; if the listener throws an exception, the container applies the error policy instead of ACKing normally.

The core focus of **"Timing of ACK When a Listener Returns Successfully"** is defining **what "success" means**, **where the ACK can be sent**, and why **the method returning** does not mean **the broker has definitely received the ACK**, nor does it mean **business logic ran exactly once**.

After this lesson in the **Consumer Acknowledgments** chapter, you will be able to:

1. Draw the timeline **delivery → converter → handler → return → container ACK → broker**.
2. Distinguish **Spring AUTO**, **MANUAL**, and **NONE**, without confusing AUTO with RabbitMQ auto-ack.
3. Explain how **exceptions**, **catching and returning**, **retry interceptors**, **message conversion**, and **error handlers** affect ACK/NACK decisions.
4. Understand cases where ACK is not emitted immediately after every invocation: **SMLC batchSize**, **DMLC messagesPerAck/ackTimeout**, **channel transactions**, and **async listeners**.
5. Identify the "duplicate window": the database committed, yet the consumer loses connection before the ACK reaches the broker.
6. Apply **idempotency**, **retry/DLQ**, **prefetch**, **publisher confirms**, and metrics to build reliable consumers.

## 1. What signal is an ACK?

In RabbitMQ AMQP 0.9.1, every delivery that has not been ACKed is work the broker still considers **unacknowledged**. In an acknowledged mode, the broker pushes the message to the consumer along with a **delivery tag** on the receiving channel. The consumer sends **basic.ack** when accepting completion of that delivery.

~~~mermaid
sequenceDiagram
    participant P as Producer / RabbitTemplate
    participant B as RabbitMQ
    participant C as Spring Listener Container
    participant L as @RabbitListener
    P->>B: basic.publish OrderCreated
    B->>C: basic.deliver (deliveryTag=17)
    Note over B: Delivery is unacked
    C->>L: Convert body and invoke handler
    L-->>C: Return successfully
    C-->>B: basic.ack(deliveryTag=17)
    Note over B: Broker records ACK and removes delivery from queue backlog
~~~

**ACK is not a new message** and does not travel through an exchange/binding. It is a **protocol frame** sent over the **exact AMQP channel** that received the delivery.

| Concept | Direction | What does it confirm? |
| --- | --- | --- |
| **Publisher confirm** | Broker → publisher | Broker accepted a publish according to confirm semantics |
| **Consumer ACK** | Consumer/container → broker | Consumer accepted completion of a message delivery |
| **Database commit** | Application → database | Business data committed per the DB transaction |
| **HTTP/email/payment outcome** | External system → application | An external side effect has or has not completed |
| **CorrelationId / messageId / eventId** | Business/AMQP metadata | Identification and tracing; does not itself confirm processing |

**Publisher confirm and consumer ACK are independent.** RabbitMQ may have confirmed a publish long ago while the consumer has not received the message yet, or has received it but hasn't finished processing.

### Delivery tag is not eventId

**deliveryTag** is an identifier for **one delivery on one channel**. If the connection drops and the broker redelivers the message on a new channel, the deliveryTag belongs to the new channel's scope—it is not a fixed key for the event. When manually ACKing/NACKing, you must use the **exact receiving channel** and the corresponding delivery's tag.

**eventId** supplied by the producer should stay stable across publisher retries and consumer redeliveries. That is the proper basis for preventing duplicate business side effects.

## 2. With Spring AUTO, when exactly does ACK happen?

The common default mode of a Spring listener container is **AcknowledgeMode.AUTO**. In the **normal synchronous path**, the container receives the delivery, the converter converts the message type, and the listener processes it; if that process finishes **with no exception escaping outward**, the container sends ACK according to its configuration.

~~~text
T0  RabbitMQ delivers OrderCreated to consumer (deliveryTag=17).
T1  Spring receives AMQP Message and converts body to OrderCreated DTO.
T2  Spring invokes the @RabbitListener method.
T3  Method writes to database, commits successfully, returns normally.
T4  Container records successful processing.
T5  Container emits basic.ack (or batches ACK per batch settings).
T6  RabbitMQ receives ACK; message is no longer an unacknowledged delivery.

  T3 != T5 != T6
~~~

**T3, T5, and T6 are three distinct moments.** The listener's outcome lets the container **decide** to ACK; the ACK frame still has to be sent over the channel and received by the broker. There is no contract saying the "return statement" is the exact moment the broker removes the message.

In the default case of **SMLC with batchSize=1**, without special transactions and with a synchronous listener, ACK is typically sent per message right after the handler runs successfully. However, that is not invariant across all container types and configurations; batching and async cases are analyzed in later sections.

### 2.1. What does "method returns successfully" mean?

Spring observes the **execution outcome of the listener adapter/container**, without knowing the direct business meaning of your code:

- Method completes normally with no exception escaping: **success** according to the container mechanism.
- Method has a **void** return type and completes normally: still considered success.
- Method returns **null** normally: null itself is not a NACK signal.
- Method returns **a DTO** to build a reply: reply handling by the adapter can affect overall success depending on request/reply settings.
- Method throws an exception outward: the container enters error handling, retrying/rejecting/requeuing per policy.
- Method catches an error and **returns normally**: to the container, this usually counts as **processed successfully**, even if business logic failed.
- Method returns **CompletableFuture/Mono**: when using supported async mechanisms, ACK ties to **future completion**, not merely when the method returns the future.

Therefore, "success" here means **no unhandled exception signaled failure to the container**, not that Spring automatically verified the email was sent or the database is consistent.

### 2.2. Synchronous success example

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {
    private final OrderProjectionService projectionService;

    public OrderCreatedListener(OrderProjectionService projectionService) {
        this.projectionService = projectionService;
    }

    @RabbitListener(
            id = "orders-projection-listener",
            queues = "orders.created.work",
            containerFactory = "ordersListenerFactory",
            ackMode = "AUTO")
    public void onOrderCreated(OrderCreated event) {
        // Must return only after the processing transaction commits.
        projectionService.applyIdempotently(event);
    }
}
~~~

**OrderCreated** is a DTO decoded by the JSON converter; **OrderProjectionService** is a business service implemented by the application. If **applyIdempotently** throws an exception out of the method, the container **does not send a normal success ACK**.

If **applyIdempotently** swallows an exception internally and returns normally, the listener also returns normally. Spring cannot infer that the DB write never happened.

### 2.3. Do not confuse ACK with the return statement

~~~mermaid
flowchart TD
    B["Broker delivers message"] --> C["Spring converter and listener adapter"]
    C --> V{"Unhandled exception?"}
    V -->|"No"| S["Container evaluates processing as successful"]
    S --> A["Send ACK per batch/transaction/async policy"]
    V -->|"Yes"| R["Retry/error handler/reject or requeue"]
    R --> D{"Does recovery mark the error as handled?"}
    D -->|"Yes"| H["Per recoverer/container semantics:<br/>may ACK or reject"]
    D -->|"No"| N["NACK/reject, requeue or DLX"]
~~~

A **retry interceptor** or **recoverer** can change the final result observed by the container. Looking only at exceptions inside your method code is not enough: you must inspect the outer advice and error-handler layers as well.

## 3. AUTO is not broker auto-ack

This is a key distinction in Spring AMQP:

| Spring **AcknowledgeMode** | What the broker sees | Who is responsible? | When the handler fails |
| --- | --- | --- | --- |
| **AUTO** | Consumer registered in ACK-required mode; container sends ACK/NACK per outcome | **Spring container** | Retries/rejects/requeues per configuration; does not ACK normally when an exception escapes |
| **MANUAL** | Consumer registered in ACK-required mode | **Application code** must call basicAck/basicNack | If neither ACK nor NACK is sent, delivery can stay unacked until the channel closes |
| **NONE** | Broker **auto-acks** delivery when pushing to consumer | **Broker** treats delivery as done | Message can be lost even if the handler hasn't finished processing |

Spring's **AUTO** name means **Spring manages sending ACK automatically**. Meanwhile, "auto-ack" in RabbitMQ terminology corresponds to **AcknowledgeMode.NONE**.

### When is AUTO appropriate?

Usually the first choice for **synchronous handlers**: process inside the method, propagate exceptions on failure, configure retry/DLQ, and enforce idempotency. The container manages deliveryTag/ACK on the application's behalf, reducing protocol mistakes.

### When is MANUAL appropriate?

When you need explicit ACK control tied to a special flow's outcome, or use async callbacks where the container cannot judge completion from a synchronous return. You must guarantee every success/failure branch makes a safe ACK/NACK decision.

### When is NONE appropriate?

Only when the workload is truly **best effort** and tolerates losing events after delivery, such as non-critical telemetry. Do not use NONE for payments, inventory updates, required emails, or jobs requiring reliable delivery.

## 4. Common trap: catching an exception and returning

Look at this listener:

~~~java
@RabbitListener(
        queues = "orders.created.work",
        ackMode = "AUTO")
public void unsafeHandler(OrderCreated event) {
    try {
        orderRepository.saveProjection(event);
        externalNotifier.send(event);
    } catch (Exception ex) {
        log.error("Unable to process order {}", event.orderId(), ex);
        // Does not rethrow, does not record work for recovery.
    }
    // Method returns normally -> container can ACK.
}
~~~

If **externalNotifier.send** or **orderRepository.saveProjection** fails, the code only logs and exits. **Spring AUTO still treats it as success**, because no exception escaped.

One fix when broker retry is needed is **rethrowing the exception**:

~~~java
@RabbitListener(
        queues = "orders.created.work",
        ackMode = "AUTO",
        containerFactory = "ordersListenerFactory")
public void safeHandler(OrderCreated event) {
    try {
        projectionService.applyIdempotently(event);
    } catch (TransientDataAccessException ex) {
        log.warn("Temporary DB issue, eventId={}", event.eventId(), ex);
        throw ex; // Let container/retry advice handle the failure.
    }
}
~~~

In this example, **TransientDataAccessException** comes from Spring DAO, and **projectionService** is a business dependency. This is illustrative: configure bounded retries and a real DLQ so a transient error does not make the broker requeue continuously without backoff.

### When is catch-and-return valid?

There are cases where the handler validly finishes upon seeing a duplicate event:

~~~java
@RabbitListener(queues = "orders.created.work", ackMode = "AUTO")
public void handle(OrderCreated event) {
    if (projectionService.alreadyProcessed(event.eventId())) {
        // Business data was already committed on a previous run.
        return; // ACKing the duplicate message is reasonable.
    }
    projectionService.applyIdempotently(event);
}
~~~

However, a **check-then-insert** pattern suffers from race conditions with multiple parallel consumers. A production implementation should use a **unique constraint + transaction** rather than calling alreadyProcessed before processing. Section 10 provides a safer example.

**Rule:** returning normally should only happen when the work **is complete**, or when the event **is safely identified as a duplicate/no-op**. Never treat "logged the exception" as completion.

## 5. Spring Boot code: proving AUTO ACK timing

The example uses **Java 17**, **Spring Boot 3.x**, **Spring AMQP 3.x**, and RabbitMQ AMQP 0.9.1. For Spring AMQP 4.x, use the corresponding converter API (Jackson 3). This is an educational example; configure connections and credentials for your environment.

### 5.1. Maven dependency

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

If the application receives JSON DTOs, include the corresponding Jackson dependency. Spring Boot provides a BOM for version management; do not manually mix Spring AMQP/Jackson branches.

### 5.2. Event DTO

~~~java
package com.example.contract;

public record OrderCreated(
        String eventId,
        String orderId,
        long totalAmount) {
}
~~~

### 5.3. Declaring exchange, queue, and DLQ

~~~java
package com.example.amqp;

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
                .deadLetterRoutingKey("orders.created.failed")
                .build();
    }

    @Bean
    Queue ordersDlq() {
        return QueueBuilder.durable("orders.created.dlq").build();
    }

    @Bean
    Binding ordersWorkBinding(
            @Qualifier("ordersWorkQueue") Queue queue,
            TopicExchange ordersExchange) {
        return BindingBuilder.bind(queue)
                .to(ordersExchange)
                .with("order.created");
    }

    @Bean
    Binding ordersDeadLetterBinding(
            @Qualifier("ordersDlq") Queue queue,
            DirectExchange ordersDlx) {
        return BindingBuilder.bind(queue)
                .to(ordersDlx)
                .with("orders.created.failed");
    }
}
~~~

**RabbitAdmin** or a provisioning tool must declare the topology; @Configuration beans alone will not route messages if the app never opens an AMQP connection or lacks declare permissions. In production, you can use **RabbitMQ policies** to manage DLX rather than hardcoding x-dead-letter arguments.

### 5.4. Factory: AUTO, prefetch, converter

~~~java
package com.example.amqp;

import com.example.contract.OrderCreated;
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
public class OrderConsumerConfiguration {
    @Bean
    Jackson2JsonMessageConverter orderJsonConverter() {
        return new Jackson2JsonMessageConverter();
    }

    @Bean
    SimpleRabbitListenerContainerFactory ordersListenerFactory(
            ConnectionFactory connectionFactory,
            Jackson2JsonMessageConverter orderJsonConverter) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(orderJsonConverter);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(10);
        factory.setBatchSize(1); // Easy to observe ACK per individual message.
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
~~~

**AcknowledgeMode.AUTO** lets the container manage ACK after the handler outcome. **batchSize=1** keeps the demo from grouping multiple messages into a single SMLC ACK. **defaultRequeueRejected(false)** stops failed messages from being requeued infinitely by default; if the queue has a DLX and the message is rejected without requeue, the broker can route it to the DLQ.

**Attention:** this is a manually configured factory bean. Properties for Spring Boot's auto-configured listener factory do not automatically apply to this custom factory. Pick a single configuration source or use Boot's factory configurer if you need to inherit properties.

### 5.5. JSON publisher and AUTO listener

~~~java
package com.example.amqp;

import com.example.contract.OrderCreated;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate template;

    public OrderPublisher(
            org.springframework.amqp.rabbit.connection.ConnectionFactory cf,
            Jackson2JsonMessageConverter converter) {
        this.template = new RabbitTemplate(cf);
        this.template.setMessageConverter(converter);
    }

    public void publish(OrderCreated event) {
        template.convertAndSend(
                "orders.events",
                "order.created",
                event,
                message -> {
                    message.getMessageProperties()
                            .setMessageId(event.eventId());
                    return message;
                });
    }
}
~~~

~~~java
package com.example.amqp;

import com.example.contract.OrderCreated;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderListener {
    private final OrderProjectionService projectionService;

    public OrderListener(OrderProjectionService projectionService) {
        this.projectionService = projectionService;
    }

    @RabbitListener(
            id = "order-projection",
            queues = "orders.created.work",
            containerFactory = "ordersListenerFactory",
            ackMode = "AUTO")
    public void handle(OrderCreated event) {
        projectionService.applyIdempotently(event);
        // When the call returns normally:
        // Container can ACK the message per configuration.
    }
}
~~~

**OrderProjectionService** is assumed responsible for DTO validation, database persistence, and idempotency. **OrderListener** does not call basicAck itself in AUTO. If the body fails to convert, the error can occur **before the method** and flow through the container's error handling.

You must enable **publisher confirms/returns** to verify the producer reliably reached the broker/queue; **consumer AUTO ACK adds no guarantees to the publish step**.

### 5.6. Configuring via application.yml instead of a custom factory

If relying on **Spring Boot's auto-configured factory**, you can use:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 4
        prefetch: 10
        default-requeue-rejected: false
~~~

**guest/guest** is only suitable for default local RabbitMQ environments. When using the custom factory from section 5.4, do not assume these Boot properties automatically apply to your separate factory. To preserve Boot auto-configuration, use the Boot-provided factory or **SimpleRabbitListenerContainerFactoryConfigurer**.

## 6. What happens if the listener throws an exception?

In **AUTO**, when an exception escapes the listener, the container does not treat processing as successful. It may retry via a **listener retry interceptor**, or subsequently **reject/nack** according to the error handler and configuration.

~~~mermaid
flowchart TD
    A["Delivery"] --> C["Convert + invoke @RabbitListener"]
    C --> D{"Listener/adapter finished?"}
    D -->|"Success"| ACK["ACK per container policy"]
    D -->|"Exception"| RET["Retry advice / error handler"]
    RET --> E{"Was the error handled successfully?"}
    E -->|"Yes, via recoverer"| RES["Per recovery outcome:<br/>ACK or reject"]
    E -->|"No"| NACK["Reject/NACK"]
    NACK --> K{"requeue?"}
    K -->|"true"| Q["Return to queue and potentially redeliver"]
    K -->|"false"| DLX["Dead-letter if DLX configured<br/>or discard"]
~~~

### 6.1. defaultRequeueRejected

| Option | Meaning on reject without another override |
| --- | --- |
| **true** (common default) | Failed message can be requeued for broker redelivery |
| **false** | Failed message is rejected without requeue; goes to DLX if configured, otherwise may be discarded |

**Immediate requeue is not retry with backoff.** A poison message requeued continuously can trigger a tight hot loop spiking CPU, network, and delivery counts.

### 6.2. Exceptions that dictate behavior

Spring AMQP provides exceptions to express explicit policy:

- **AmqpRejectAndDontRequeueException**: requests rejection without requeue.
- **ImmediateRequeueAmqpException**: requests immediate requeue along the appropriate handling path.
- **ImmediateAcknowledgeAmqpException**: requests immediate acknowledgement in container contexts that support it; do not use it to "hide" unhandled business errors.

Do not arbitrarily throw one of these exceptions to "fix" every error: the choice must align with the error type and whatever business side effects already ran.

### 6.3. Conversion errors before the method

~~~text
RabbitMQ delivery
    ↓
AMQP MessageConverter
    ↓
[Malformed JSON / untrusted class]
    ↓
Listener method NOT YET INVOKED
    ↓
Container ErrorHandler / ConditionalRejectingErrorHandler
    ↓
Reject/requeue/dead-letter per policy
~~~

**A try/catch placed inside @RabbitListener cannot catch errors occurring before the listener is invoked.** Spring AMQP provides **ConditionalRejectingErrorHandler**, which typically treats certain conversion/argument resolution errors as fatal with a matching reject policy; exact behavior depends on version, root exception, and container settings.

Therefore, you cannot claim that **every exception in AUTO is requeued**. Distinguish logic errors inside the method from container decoder/fatal errors and retry advice/recoverers.

### 6.4. A retry interceptor can alter the ACK outcome

Suppose the handler fails twice but succeeds on the third attempt. If **RetryOperationsInterceptor** wraps the invocation and finishes successfully, the container receives a final **success** outcome, so the normal ACK path proceeds.

If a **MessageRecoverer** handles an exhausted-retry message by **durably recording the failure details** and then returns normally, understand that recovery's meaning: the container may consider the failure resolved and ACK. If you want the broker to **dead-letter via DLX**, use a suitable recoverer/rejection policy; do not assume every returning recoverer automatically sends to a DLQ.

## 7. Is ACK always emitted immediately after one message?

**No.** Under simple defaults, AUTO typically ACKs per message upon successful processing. However, the container may **batch ACKs**, or require a **transaction commit** before the broker treats deliveries as settled.

### 7.1. SimpleMessageListenerContainer: batchSize

With **SimpleMessageListenerContainer (SMLC)**, setting **batchSize** greater than 1 tells the container to try processing multiple messages before ACKing; it may wait until a receive timeout to close out a group smaller than batchSize. When using transacted channels, this is also when the channel commit happens.

~~~java
SimpleRabbitListenerContainerFactory factory =
        new SimpleRabbitListenerContainerFactory();
factory.setConnectionFactory(connectionFactory);
factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
factory.setBatchSize(5);
factory.setPrefetchCount(10);
~~~

Illustrative timeline:

~~~text
Listener processes M1 successfully → ACK may not be sent yet
Listener processes M2 successfully → ACK may not be sent yet
Listener processes M3 successfully → ACK may not be sent yet
Listener processes M4 successfully → ACK may not be sent yet
Listener processes M5 successfully → container sends grouped ACK per policy
~~~

This is **ACK grouping**, not necessarily a single invocation receiving **List<Message>**. Do not confuse SMLC's **batchSize** for ACK decisions with **consumerBatchEnabled**, which passes a list of messages to a batch listener method.

If **prefetchCount < batchSize**, Spring AMQP adjusts the minimum prefetch so the batch can be satisfied. If handling M5 fails, ACK/reject handling for previously completed messages follows container semantics—do not infer that all five fail identically under every configuration.

### 7.2. DirectMessageListenerContainer: messagesPerAck and ackTimeout

DMLC provides **messagesPerAck** to reduce ACK frame frequency on high-volume workloads; **ackTimeout** governs when the container decides to flush an ACK before reaching the count threshold.

~~~java
DirectRabbitListenerContainerFactory factory =
        new DirectRabbitListenerContainerFactory();
factory.setConnectionFactory(connectionFactory);
factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
factory.setConsumersPerQueue(2);
factory.setPrefetchCount(20);
factory.setMessagesPerAck(10);
factory.setAckTimeout(2_000);
~~~

**This is configuration code inside a @Bean method**, not a standalone app. These setters belong to **DirectRabbitListenerContainerFactory** in matching Spring AMQP releases; verify your exact version before applying.

**messagesPerAck=10** means completed listeners may not be ACKed individually right away. When enough messages finish or the timeout condition is met, ACK is sent via the container mechanism. When no new messages arrive, timeout checks can be **approximate**, depending on **monitorInterval**.

**Do not use messagesPerAck with channelTransacted=true**; Spring AMQP documentation states this configuration is incompatible with transactional channels. If **prefetch < messagesPerAck**, the container may raise prefetch to remain compatible.

### 7.3. Comparing the two ACK batching approaches

| Capability | SMLC | DMLC |
| --- | --- | --- |
| **batchSize** affects ACK | **Yes** | Not the equivalent mechanism |
| **messagesPerAck** | Not an SMLC property | **Yes** |
| **ackTimeout/monitorInterval** for messagesPerAck | No | **Yes** |
| **channelTransacted** | Yes, commits per transaction/batch policy | Yes, though cannot combine with messagesPerAck |
| **Benefit of batching ACK** | Reduces ACK/transaction overhead | Reduces ACK frames under heavy traffic |
| **Trade-off** | More messages may redeliver if connection drops before ACK | Similarly widens unacknowledged delivery window |

**Key message:** "the listener returned" may only mean **it is eligible for ACK**, not that the broker received the ACK at that exact instant. Never deduce ACK timing solely from logs inside the method.

## 8. ACK and transactions: not a single shared commit

If **channelTransacted=true** is enabled, RabbitMQ requires a **channel transaction commit** to finalize transactional AMQP operations. **AcknowledgeMode.AUTO** and **channelTransacted** are complementary settings, not synonyms.

~~~java
SimpleRabbitListenerContainerFactory factory =
        new SimpleRabbitListenerContainerFactory();
factory.setConnectionFactory(connectionFactory);
factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
factory.setChannelTransacted(true);
factory.setBatchSize(1);
~~~

In this scenario, the listener returns successfully, yet the broker still needs the AMQP channel commit to succeed. If the transaction/commit fails, you cannot look at a **handler returned** log and assume the message was ACKed.

### 8.1. Database transactions differ from AMQP transactions

Suppose a handler performs database work:

~~~java
@RabbitListener(queues = "orders.created.work", ackMode = "AUTO")
public void onEvent(OrderCreated event) {
    orderProjectionService.applyInDatabaseTransaction(event);
}
~~~

With a Spring-proxied service and an active **@Transactional** annotation, **applyInDatabaseTransaction** typically returns only after the DB transaction commits. Only then does the listener return and the container consider ACKing. This is the desired ordering for DB work:

~~~text
Receive delivery → DB transaction starts
    → UPDATE + COMMIT succeed
    → listener method returns
    → container emits ACK per policy
    → broker receives ACK
~~~

Yet a **gap** remains: the DB commit finishes, and the process or connection fails **before the ACK reaches the broker**. The broker can then redeliver the message. There is no single atomic transaction automatically spanning **DB and RabbitMQ** merely because both support transactions.

If a **@Transactional** method is invoked via self-invocation bypassing the proxy, the expected transaction may not apply at all. Verify actual transaction boundaries.

### 8.2. What if ACK reaches the broker before an external API finishes?

This happens if the handler **spawns a background thread / fire-and-forget and returns**:

~~~java
@RabbitListener(queues = "orders.created.work", ackMode = "AUTO")
public void unsafeAsync(OrderCreated event) {
    executor.execute(() -> paymentGateway.charge(event));
    // Listener returns IMMEDIATELY; async task is not done.
    // Container can ACK even if charging fails later.
}
~~~

Even though this looks like asynchronous processing, Spring receives no **result future** to coordinate ACK. This is an **unsafe** pattern for operations that must succeed.

## 9. Listeners returning CompletableFuture/Mono: when does ACK happen?

Spring AMQP supports several **asynchronous return types** such as **CompletableFuture** and **Mono**. Under framework-supported configurations, the container requires **MANUAL acknowledgement** so it does not ACK prematurely as soon as the method returns the future. ACK/NACK is coordinated with **completion outcome**.

Spring AMQP documentation notes automatic detection of async return types and switching to MANUAL starting in patch releases **2.2.21 / 2.3.13 / 2.4.1**, plus Kotlin suspend support in later versions. Exact behavior depends on version; verify your listener factory setup and error policy.

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Spring async listener adapter
    participant L as @RabbitListener method
    participant F as CompletableFuture
    B->>C: deliver OrderCreated
    C->>L: invoke async method
    L-->>C: return CompletableFuture immediately
    Note over C: Do not ACK just because method returned
    F-->>C: complete successfully
    C-->>B: ACK upon successful completion
~~~

Example:

~~~java
import java.util.concurrent.CompletableFuture;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AsyncOrderListener {
    private final OrderAsyncService orderAsyncService;

    public AsyncOrderListener(OrderAsyncService service) {
        this.orderAsyncService = service;
    }

    @RabbitListener(
            queues = "orders.created.async",
            containerFactory = "asyncOrdersFactory")
    public CompletableFuture<Void> handle(OrderCreated event) {
        return orderAsyncService.applyIdempotentlyAsync(event);
    }
}
~~~

**OrderAsyncService** is an application-defined abstraction; the returned future **must complete successfully only once the work being acknowledged has actually finished**. If the future completes before the DB commit or API call completes, ACK still happens too early.

In this example, **orders.created.async** is a separate queue and **asyncOrdersFactory** must be configured appropriately; do not share a queue with another listener when testing independently. Never return an already-completed future while dispatching the real work onto another thread unlinked from the outcome.

### When the future completes exceptionally

An **exceptional completion** can cause the container to NACK/requeue/reject depending on the exception, **defaultRequeueRejected**, and the error handler. Do not assume every async error is requeued or sent to a DLQ. If an exception happens **before the method returns the future**, handle or wrap the error to match your version's async contract; Spring docs explicitly call out this edge case.

**Key distinctions:**

- Synchronous AUTO: returning normally is when the container decides to ACK.
- Supported async: returning the **future** is not completion; ACK follows **future completion**.
- Fire-and-forget: returning early can trigger premature ACK with no tracking of the result.

## 10. Crash after DB commit but before broker ACK

This is the single most important scenario for understanding why **AUTO ACK does not equal an exactly-once business effect**.

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Order Consumer
    participant DB as Database
    B->>C: deliver eventId=e-101
    C->>DB: Begin + insert projection + eventId
    DB-->>C: COMMIT OK
    Note over C: Listener returns normally
    C--xB: ACK lost because connection died
    Note over B: Unacked delivery is requeued
    B->>C: redeliver eventId=e-101
    C->>DB: Check whether eventId was processed
    DB-->>C: Safe duplicate
    C-->>B: ACK
~~~

Once the database commits, the business effect has occurred. Yet if the ACK never reaches the broker, RabbitMQ cannot infer the DB finished. When the channel/connection closes, unacknowledged deliveries return to the queue and can be dispatched to another consumer.

**Redelivered=true** helps diagnostics, but is insufficient for deduplication:
- A producer may retry the same eventId as a **new** message, whose first delivery has redelivered=false.
- Consumers must not rely on deliveryTag because it is channel-scoped and changes per delivery.
- External side effects (emails, payments) may have already executed even though the ACK was lost.

**Solution:** design for **at-least-once delivery + idempotent business operations**.

### 10.1. The processed_events table

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

### 10.2. Single DB transaction for deduplication and side effect

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderProjectionService {
    private final JdbcTemplate jdbcTemplate;
    private final OrderProjectionRepository projectionRepository;

    public OrderProjectionService(
            JdbcTemplate jdbcTemplate,
            OrderProjectionRepository repository) {
        this.jdbcTemplate = jdbcTemplate;
        this.projectionRepository = repository;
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
            return; // Event already processed by this consumer group.
        }

        projectionRepository.apply(event);
        // Transaction commits successfully before the call returns normally.
    }
}
~~~

**OrderProjectionRepository** is an application-supplied business repository; **@Transactional** must bind to a transaction manager for the same database holding **processed_events** and the projection. If the projection insert fails, the transaction **rolls back the processed_events row as well**, allowing safe retry.

On duplicates, the method returns normally because we determined the event needs no reprocessing. The container can safely ACK the duplicate message without repeating the side effect.

### 10.3. External side effects are even trickier

If the listener calls APIs to send emails, charge cards, or grant permissions:
- A local DB transaction cannot un-send an email.
- Record a **notification_outbox** or **payment_request** with a stable idempotency key, committed in the same DB transaction.
- An external worker uses the provider's idempotency key where supported; run reconciliation if external state is uncertain.
- Only ACK once follow-up responsibility is **durably persisted** in your own work-tracking system per clear business design.

Never equate **message ACKed** with "the user is guaranteed to receive only one email."

## 11. MANUAL ACK: direct timing comparison with AUTO

In MANUAL, returning from the method **does not automatically send ACK**. The application must call basicAck/basicNack on the **matching Channel**.

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(
        queues = "orders.created.manual",
        containerFactory = "manualOrdersFactory",
        ackMode = "MANUAL")
public void handleManually(Message message, Channel channel)
        throws IOException {
    long tag = message.getMessageProperties().getDeliveryTag();

    try {
        orderService.processAndCommit(message);
        channel.basicAck(tag, false); // Only ACK after processing succeeds.
    } catch (RuntimeException failure) {
        channel.basicNack(tag, false, false);
        // requeue=false: DLQ when queue has DLX, otherwise discarded.
    }
}
~~~

**Illustrative example:** **manualOrdersFactory**, **orders.created.manual**, and **orderService** must be configured/implemented. Classify temporary vs. permanent errors instead of always NACKing without requeue.

| Detail | AUTO | MANUAL |
| --- | --- | --- |
| Method returns normally | Container can ACK per policy | No automatic ACK; code must have ACKed or delivery stays unacked |
| Handler throws | Container error handling decides | App/container have specific behavior per exception and config; never forget to settle the tag |
| Who calls basicAck | Container | Application |
| Risk of double ACK | Not manually ACKed when container-managed | Possible if code ACKs the same tag multiple times |
| Use when | Standard synchronous handlers | Special lifecycles / application-coordinated ACK |
| Idempotency | **Still required** | **Still required** |

**basicAck(tag, false)** confirms one exact delivery; **multiple=true** can ACK multiple unacknowledged deliveries on the same channel, requiring extreme care under parallel processing. If you ACK the same tag twice or ACK on another channel, RabbitMQ can close the channel with **PRECONDITION_FAILED - unknown delivery tag**.

Never write MANUAL code while leaving an AUTO container to also ACK the same delivery: that causes double ACKs or lifecycle drift.

## 12. Prefetch and ACK control consumer backpressure

**Prefetch** caps how many **unacked** messages RabbitMQ can deliver to a consumer under standard QoS. An ACK reaching the broker frees a "slot" for the next delivery.

For example, a listener with **prefetch=10** may be processing message 1 while messages 2–10 were pre-delivered and wait client-side. If message 1 runs slowly, unacked stays elevated even as queue ready drops.

| Example configuration | Consumers | Prefetch/consumer | Potential unacked deliveries |
| --- | ---: | ---: | ---: |
| SMLC: concurrency=2 | 2 | 10 | Around 20 |
| SMLC scaled to 5 consumers | 5 | 20 | Around 100 |
| DMLC: 3 consumers/queue, listening to 2 queues | 6 | 20 | Around 120 |

These are **QoS upper estimates** in simple setups; actual metrics also depend on global QoS/batching, backlog, consumer speed, and broker state.

**Batch ACK can keep messages unacked longer** even after the listener returns, increasing how many deliveries reprocess if the connection drops. Increasing batchSize/messagesPerAck for throughput trades off against **bulk redelivery** risk.

With **ackMode=NONE**, the broker auto-acks, so unacked-delivery prefetch does not function the same way as in AUTO/MANUAL.

### Ordering issues

With multiple consumers, requeues, or retries, **business completion order** can differ from publish order. If an order has events **OrderCreated → OrderPaid → OrderCancelled**, use aggregateId, version/sequence numbers, and out-of-order handling; do not trust post-return ACKs to preserve global business ordering.

## 13. Monitoring ACK timing with metrics and logs

Observability isn't just knowing the method was called—it's knowing **whether deliveries were ACKed**, **rejected**, **redelivered**, or **dead-lettered**.

| Signal | Meaning | Hint |
| --- | --- | --- |
| **queue messages_ready** | Messages waiting to be delivered to consumers | Sustained growth indicates insufficient processing capacity |
| **queue messages_unacknowledged** | Delivered messages awaiting broker ACK | Rises on slow handlers, high prefetch, missing MANUAL ACK, or ACK batching |
| **deliver/ack rate** | Broker delivery vs. ACK receipt rate | Compare throughput and timing |
| **redeliver rate** | Deliveries being resent | Investigate connection drops, handler exceptions, retry loops |
| **DLQ depth** | Failed messages that could not succeed | Alert, classify failures, and replay |
| **handler latency P95/P99** | Business processing duration | Tune concurrency and prefetch |
| **DB commit failures** | Business transaction errors | Distinguish from ACK errors |
| **duplicate_event_total** | Already-processed eventIds seen again | Validate idempotency |
| **connection/channel churn** | Connection resets or channel closures | Root cause of lost ACKs and redeliveries |
| **batch/ack settings** | batchSize/messagesPerAck/ackTimeout | Explains ACK rate lagging handler return count |

A **"listener success"** log written right before return **is not proof RabbitMQ received the ACK**. To verify the broker processed the ACK frame, correlate **broker acknowledgements**, channel health, and event lifecycles; there is not always a per-message callback telling the app "the broker received your consumer ACK" like publisher confirms.

### Safe tracing

Log **eventId**, **queueName**, **consumerName**, **correlationId**, DB commit timing, and handler outcome at an appropriate level. Never log full bodies containing personal data. RabbitMQ Management UI shows consumer count, ready, unacked, and delivery/ack rates; Spring AMQP and Micrometer Observation support per-listener instrumentation when properly configured for your version.

## 14. Testing ACK timing with realistic failures

**Never use production queues** to test message failures. Stand up a test topology, isolate test queues, and compare DB row counts against broker delivery metrics.

### Scenario A — AUTO success

1. Configure **SMLC, AUTO, batchSize=1**, with a consumer taking 500 ms per event.
2. Publish one OrderCreated.
3. While the handler runs, watch queue **unacked**.
4. After the handler returns, watch the ACK rate and unacked drop.
5. Record the timeline; do not claim the broker ACKed at the exact millisecond of the return log.

### Scenario B — Catch and return

1. Intentionally throw a DB exception in the handler, catch it, and only log it.
2. Let the handler return normally.
3. Observe the container ACKing per policy even though no projection was written.
4. Fix the code to propagate the exception or durably persist a recovery job before returning.
5. Explain why **how the code is written**, not just ackMode, determines message loss.

### Scenario C — Escaping exception and DLQ

1. Use **AUTO** and a queue with a DLX.
2. Set **defaultRequeueRejected=false** and bounded retries where needed.
3. Have the handler throw an unhandled exception.
4. Verify the message is rejected without requeue and lands in the DLQ.
5. Contrast with **defaultRequeueRejected=true**, avoiding infinite requeue loops in long-running tests.

### Scenario D — DB commit followed by lost ACK

1. Create **processed_events** with a unique constraint inside the projection transaction.
2. Let the handler commit successfully.
3. Use fault injection to kill the connection before the broker receives ACK; random broker shutdowns may not reliably hit the race.
4. Let the container reconnect and the broker redeliver.
5. Verify the projection changes only once while the duplicate message is safely ACKed.

### Scenario E — Batch ACK

1. Run **SMLC batchSize=1**, publish 20 messages.
2. Run **SMLC batchSize=5** with the same workload.
3. Compare ACK frame counts, unacked duration, and redelivery exposure on connection drops.
4. Repeat using **DMLC messagesPerAck=10** and a bounded ackTimeout.
5. Do not combine messagesPerAck with a transactional channel.

### Scenario F — Fire-and-forget vs. async future

1. Write an AUTO listener that spawns a thread to send email and returns immediately.
2. Force the email task to fail after the method returned.
3. Observe that ACK may have already been sent prematurely.
4. Rewrite using **CompletableFuture** per your version's async @RabbitListener support and verify ACK happens only on completion.
5. Test both exceptional completion and errors thrown before creating the future.

### Scenario G — Forgetting to ACK in MANUAL

1. Configure MANUAL with prefetch=3.
2. Consume three messages without ACKing or NACKing.
3. Observe **messages_unacknowledged** climbing and the broker halting further deliveries once prefetch is reached.
4. Close the channel/connection and observe the broker requeuing unacknowledged deliveries.
5. Fix the code to cover every success/failure branch without double ACKing tags.

## 15. Operational checklist

- **Choose the right mode:** AUTO for standard synchronous handlers, MANUAL when direct control is genuinely required; NONE only when message loss is acceptable.
- **Never swallow errors:** if business work didn't complete, propagate the exception or durably record follow-up responsibility before returning.
- **Check transaction scope:** DB commits before the listener returns; account for the gap before broker ACK.
- **Avoid fire-and-forget:** async work needs a future/completion tied to ACK, or a committed outbox/job record.
- **Size batch/prefetch properly:** batchSize (SMLC), messagesPerAck/ackTimeout (DMLC), channelTransacted, and concurrency all impact timing.
- **Classify retries:** transient errors get bounded retry/backoff, permanent errors go to DLQ/error channel; avoid hot requeue loops.
- **Prevent duplicates:** stable eventId, unique constraint, shared transaction with business writes; external APIs need their own idempotency.
- **Observe both sides:** handler success logs + broker ready/unacked/ACK rate + DLQ + DB commits + duplicate counts.
- **Don't confuse with publisher side:** RabbitTemplate publish confirms are separate from @RabbitListener consumer ACKs.

## 16. Review questions and design exercises

1. Is Spring **AUTO** the same as RabbitMQ **auto-ack**? Which mode corresponds to broker auto-ack?
2. With AUTO, when a handler throws a RuntimeException outward, does the container send a normal success ACK?
3. If a handler catches an exception and returns, why can the container still ACK even though the DB wasn't updated?
4. Why doesn't a **"method returned"** log prove the broker received basicAck?
5. How does **SMLC batchSize=5** affect ACK timing?
6. What does **DMLC messagesPerAck=10** paired with ackTimeout do? Can it be combined with channelTransacted=true?
7. With **CompletableFuture**, should ACK align with method return or future completion?
8. If an email is sent on a background thread while the listener method already returned, what risk arises?
9. Why can a DB commit followed by a connection drop before ACK cause a message to be processed again?
10. Why is **deliveryTag** unsuitable for deduplication? How is **eventId** different?
11. How can failing to ACK/NACK in MANUAL affect queue **unacked** counts and prefetch?
12. Does defaultRequeueRejected=false create retry backoff on its own?
13. Why must JSON errors occurring before the method runs be handled by the container error handler?
14. How do publisher confirms, consumer ACKs, and business transactions answer different questions?
15. Design an email-sending workflow: which AUTO/MANUAL mode, transaction/outbox, DLQ, idempotency, and metrics ensure work is never lost?

### Extended exercise: mapping the success boundary

Given the pipeline **Order Service → orders.events exchange → orders.created.work → OrderProjectionListener → PostgreSQL**, build a table for each stage: *message reaches queue*, *broker delivers*, *converter finishes*, *DB commits*, *listener returns*, *container sends ACK*, *broker receives ACK*. For each stage, state what the system knows, what remains uncertain, and how recovery must work if the process crashes there.

## 17. Official references

- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): acknowledgeMode, batchSize (SMLC), messagesPerAck/ackTimeout (DMLC), prefetch, and channelTransacted.
- [Spring AMQP — Asynchronous @RabbitListener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): CompletableFuture/Mono, MANUAL acknowledgement, and async completion.
- [Spring AMQP — Handling Exceptions](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/error-handling.html): error handlers and exception listeners.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): ConditionalRejectingErrorHandler, fatal errors during conversion.
- [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): SMLC and DMLC.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): concurrent consumers and throughput impact.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): deliveryTag, basicAck/basicNack, prefetch, redelivery, and differences from publisher confirms.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer lifecycle, delivery timeout, QoS, and dispatch.

---

**Key takeaway:** With **Spring AMQP AcknowledgeMode.AUTO**, a **synchronous @RabbitListener returning successfully** makes the container **eligible to ACK** the message; it does **not** mean the broker receives the ACK at the exact return line. ACKs can be batched via **SMLC batchSize** or **DMLC messagesPerAck**, governed by transactions, or tied to **async completion**. **Catching errors and returning** can cause messages to be ACKed even when business logic failed. Even after a database commit, a **lost ACK** can trigger redelivery. Therefore, rely on **idempotent consumers, retry/DLQ, proper prefetch, and monitoring broker unacked/ACK rates**, rather than listener success logs alone.
