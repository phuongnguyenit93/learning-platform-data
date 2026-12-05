# Manual ACK in Asynchronous Processing and Avoiding Premature Acknowledgement

A **Spring AMQP** application may receive a message with **@RabbitListener** and then invoke a database, REST API, payment service, or task running on a thread pool. If the listener **sends ACK before the asynchronous work actually finishes**, RabbitMQ considers the message done. When the app crashes after ACK yet before persisting data, the broker **no longer holds that message to redeliver**. This is a critical bug even if **RabbitTemplate** publishing and exchange/queue/binding routing were completely correct.

This lesson belongs to the **Consumer Acknowledgments** chapter of the **SPRING_AMQP** module: practicing consumer acknowledgements (ACK/NACK), async processing, retry/dead-lettering, transactions, idempotency, and observability to build reliable RabbitMQ flows.

**Core principle:** ACK must reflect **a completed outcome the application committed to**, not merely that the listener **started** a task.

After this lesson, you will be able to:

1. Distinguish Spring listener container **AUTO**, **MANUAL**, and **NONE**.
2. Spot **fire-and-forget** anti-patterns that trigger premature ACKs.
3. Return **CompletableFuture** or **Mono** from `@RabbitListener` so the container ACKs/NACKs upon async completion.
4. Perform manual **Channel.basicAck/basicNack** with the right delivery tag when explicit ACK control is required.
5. Handle failures, backpressure, consumer timeouts, redelivery, and dead-lettering without losing or duplicating business side effects unintentionally.

## 1. What does ACK confirm?

RabbitMQ separates **publisher confirms** on the sending side from **consumer acknowledgements** on the receiving side.

~~~mermaid
sequenceDiagram
    participant P as Publisher / RabbitTemplate
    participant B as RabbitMQ
    participant C as @RabbitListener
    participant DB as Database / API
    P->>B: Publish via exchange and binding
    B-->>P: Publisher confirm (if enabled)
    B->>C: Delivery from queue
    C->>DB: Business processing
    DB-->>C: Commit / success outcome
    C-->>B: Consumer basic.ack
~~~

**Consumer ACK** confirms that the delivery carrying a specific **delivery tag** on an AMQP channel has been accepted as complete by the consumer. Once the broker receives a valid ACK, the message leaves the queue's unacknowledged state.

ACK **is not** a distributed transaction between RabbitMQ and the database. If the DB commits yet the ACK is lost due to a closed connection, the broker can **redeliver** the message. Thus, even with properly timed ACKs, the system must remain ready for duplicates.

### Three outcome states to distinguish

| State | What happened | Should you ACK yet? |
| --- | --- | --- |
| Listener **received** message | Broker delivered bytes to consumer | **Not yet** if business work isn't done |
| Listener **scheduled** task on executor | A Future/Mono was created; work may not have run yet | **Not yet** |
| Task **succeeded**, required side effects committed | Application has proof of completion per business contract | **Safe to ACK** |
| Task failed before finishing | Message was not processed successfully | Needs **NACK/requeue or reject/dead-letter** per error type |
| Database committed yet connection died before ACK | Broker can redeliver | Use **idempotency** to reprocess safely |

## 2. Anti-pattern: listener returns before task completes

Suppose a listener receives an order-creation event and schedules a DB write:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class UnsafeOrderListener {
    private final AsyncOrderDispatcher dispatcher;

    public UnsafeOrderListener(AsyncOrderDispatcher dispatcher) {
        this.dispatcher = dispatcher;
    }

    @RabbitListener(queues = "lab.orders.unsafe")
    public void onOrder(String payload) {
        dispatcher.process(OrderEvent.parse(payload)); // Future is ignored!
    }
}
~~~

In standard Spring **AUTO acknowledge** mode:

1. The container invokes **onOrder(...)**.
2. **dispatcher.process(...)** quickly returns an in-progress **CompletableFuture**.
3. The **void** listener method finishes without throwing an exception.
4. The container considers the listener invocation successful and **can ACK** the delivery.
5. The async task keeps running—or fails/crashes **after the broker already received the ACK**.

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant L as Listener thread
    participant W as Async worker
    participant DB as Database
    B->>L: Deliver M1
    L->>W: Submit process(M1)
    W-->>L: CompletableFuture still incomplete
    L-->>B: AUTO ACK because void method returned
    W->>DB: Write M1
    DB--xW: Error / app crash
    Note over B,DB: M1 already ACKed; RabbitMQ will not auto-redeliver M1
~~~

**The bug isn't CompletableFuture or RabbitMQ**; the bug is **failing to bind task completion lifecycle to delivery acknowledgement lifecycle**.

### Variants that also cause premature ACKs

~~~java
@RabbitListener(queues = "lab.orders.unsafe")
public void wrong1(String payload) {
    executor.execute(() -> writeDatabase(payload));
    // returns immediately; Spring AUTO may ACK
}

@RabbitListener(queues = "lab.orders.unsafe")
public void wrong2(String payload) {
    remoteApi.callAsync(payload);
    // ignores callAsync outcome
}

@RabbitListener(queues = "lab.orders.unsafe", ackMode = "MANUAL")
public void wrong3(String payload, Channel channel, long deliveryTag)
        throws IOException {
    channel.basicAck(deliveryTag, false); // ACKs upfront
    executor.execute(() -> writeDatabase(payload));
}
~~~

These three snippets are **illustrative anti-patterns**, not runnable complete code. Beyond early ACKing, the last example would also need **@Header(AmqpHeaders.DELIVERY_TAG)** to inject the delivery tag properly; never assume an arbitrary `long` parameter automatically binds to the delivery tag.

**Rule:** if work runs asynchronously and the listener method doesn't wait for the result, you need a **deferred acknowledgement** mechanism. Two supported paths exist:

- **Preferred:** the `@RabbitListener` method **returns CompletableFuture/Mono** so Spring AMQP automatically ACKs/NACKs based on completion state.
- **Low-level control:** use **AcknowledgeMode.MANUAL**, retain the exact channel and delivery tag, and manually ACK/NACK **only once the task completes**.

## 3. AUTO, MANUAL, and NONE are not equivalent

Spring AMQP exposes **AcknowledgeMode** on the listener container:

| Mode | Who sends ACK? | What should the app do? | Risk |
| --- | --- | --- | --- |
| **AUTO** | Container ACKs when listener completes normally and handles exceptions per config | Synchronous method must finish work before returning | Void fire-and-forget ACKs before async task finishes |
| **MANUAL** | Listener or framework's async-aware mechanism sends ACK/NACK | Ensure every delivery gets a clear settlement outcome | Forgetting ACK leaves messages Unacked; early ACK loses work |
| **NONE** | No consumer acknowledgement; broker marks settled on dispatch (*auto-ack/no-ack*) | Use only when losing messages is acceptable | No redelivery mechanism if app dies after delivery |

**Common confusion:** Spring **AUTO** means **the container acknowledges automatically after the method succeeds**, unlike AMQP **autoAck=true** (Spring **NONE**). When a method returns a framework-recognized **Future/Mono**, ACKing can be deferred until the Future/Mono completes via async listener mechanics rather than right when the method returns.

### Global configuration in Spring Boot

Example **application.yml** for **simple listener containers**:

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 5
        concurrency: 2
~~~

If using **DirectRabbitListenerContainerFactory**, configuration sits under **spring.rabbitmq.listener.direct** instead of simple. When only one listener needs manual mode, use a dedicated factory or the annotation's **ackMode = "MANUAL"** attribute instead of forcing every listener into manual acknowledgement.

## 4. Two ways to defer ACK in Spring AMQP

| Approach | Who ACKs when async completes? | Pros | Caveats |
| --- | --- | --- | --- |
| **@RabbitListener returns CompletableFuture<?>** | **Spring AMQP container/adapter** | Concise, idiomatic async API, no direct Channel handling | Future must reflect real work; never swallow exceptions |
| **@RabbitListener returns Mono<?>** | **Spring AMQP** when reactive result completes | Fits Reactor and reactive pipelines | Never call `.subscribe()` inside a void listener; manage subscriptions/errors |
| **@RabbitListener void + Channel.basicAck/Nack** | **Your code**, inside completion callback | Direct control over delivery tag and ACK | Thread safety, double ACKs, closed channels, covering every error branch |

**Recommendation:** when business logic naturally returns **CompletableFuture** or **Mono**, let Spring AMQP manage ACK/NACK on the async result. Call `Channel.basicAck/basicNack` manually only when protocol-level control is genuinely needed and you guarantee **exactly one settlement** per delivery.

### Spring AMQP version notes

Per Spring AMQP documentation, async listeners support **CompletableFuture<?>** and **Mono<?>**. Releases starting from **2.2.21, 2.3.13, and 2.4.1** began automatically switching acknowledge mode to **MANUAL** upon detecting async return types; in modern releases, this behavior is built in. Still, **explicit MANUAL configuration** makes the ACK contract unmistakable during code review and operations.

**Kotlin suspend** functions are also supported in modern Spring AMQP releases (from 3.0.5 with matching coroutine dependencies). This lesson uses **Java 17 and CompletableFuture** to focus on the core principles.

## 5. Setting up the project and topology for hands-on practice

The example uses **Spring Boot 3.x, Java 17, Spring AMQP 3.x, RabbitMQ AMQP 0-9-1**. Dependencies:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    runtimeOnly("org.postgresql:postgresql")
}
~~~

The JDBC/PostgreSQL dependencies are needed only for durable persistence and **idempotency** later. If you only want to observe ACK timing, you can simulate delays in a service without a DB connection.

Example RabbitMQ connection in **application.yml**:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: app
    password: local_dev_password
    virtual-host: /
  datasource:
    url: jdbc:postgresql://localhost:5432/orders
    username: app
    password: local_db_password
~~~

These credentials are **lab examples**—create or replace them for your environment. Never commit production passwords to repositories; use a secret manager or environment variables.

### 5.1. Exchange, queue, binding, and dead-letter

We declare a primary queue for **order.created** events and a DLQ for non-requeued failing messages:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableRabbit
public class AsyncAckTopology {
    public static final String EXCHANGE = "lab.orders.events";
    public static final String QUEUE = "lab.orders.async";
    public static final String ROUTING_KEY = "order.created";
    public static final String DLX = "lab.orders.dlx";
    public static final String DLQ = "lab.orders.async.dlq";

    @Bean
    DirectExchange orderEventsExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    DirectExchange orderDeadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue asyncOrderQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("order.failed")
                .build();
    }

    @Bean
    Queue asyncOrderDlq() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding orderInputBinding(
            @Qualifier("asyncOrderQueue") Queue queue,
            @Qualifier("orderEventsExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with(ROUTING_KEY);
    }

    @Bean
    Binding orderDlqBinding(
            @Qualifier("asyncOrderDlq") Queue queue,
            @Qualifier("orderDeadLetterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with("order.failed");
    }
}
~~~

Java beans are **topology definitions**, while RabbitMQ itself must declare them via **RabbitAdmin** or infrastructure provisioning. If a queue already exists with mismatched arguments, redeclaration can be rejected with **PRECONDITION_FAILED**; never delete queues holding important data just to fix a mismatch.

**A DLQ does not work just because a bean named DLQ exists.** You need the DLX, matching binding, DLX publish permissions, and a dead-letter trigger. The main queue here uses DLX queue arguments for illustration; in operational systems, RabbitMQ admin policies are also a strong option.

### 5.2. Publisher sending events with stable IDs

For easy observation, the lab payload uses **eventId|orderId** instead of JSON:

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class AsyncOrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public AsyncOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String eventId, String orderId) {
        rabbitTemplate.convertAndSend(
                AsyncAckTopology.EXCHANGE,
                AsyncAckTopology.ROUTING_KEY,
                eventId + "|" + orderId,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setType("order.created");
                    return message;
                }
        );
    }
}
~~~

**eventId is generated when the business event is created**, not regenerated on a publish retry. If resending the same event after a confirm timeout, keep the original `eventId`. RabbitMQ does not automatically deduplicate publishes sharing a `messageId`; the consumer must be idempotent.

With real JSON payloads, define an event envelope containing **eventId, eventType, schemaVersion, occurredAt, and data** with an appropriate converter. Async ACK rules **do not change** with body format.

## 6. Preferred approach: `@RabbitListener` returning `CompletableFuture`

With a **CompletableFuture<?>** return type, Spring AMQP defers ACK until the future completes. When the future **completes normally**, the adapter/container ACKs; when it **completes exceptionally**, the framework decides NACK/requeue/reject per exception type and listener policy.

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant L as @RabbitListener
    participant W as Async worker
    participant DB as Database
    B->>L: Deliver M1
    L->>W: Submit task and obtain CompletableFuture
    L-->>B: Not yet ACKed; listener returns future
    W->>DB: Write and commit
    DB-->>W: Success
    W-->>L: Future completes successfully
    L-->>B: Spring AMQP ACKs M1
~~~

**The key difference from the anti-pattern:** the listener **returns the actual future representing real work**, rather than kicking off an async service and discarding the result in a **void** method.

### 6.1. Configuring MANUAL factory and prefetch

You can set **ackMode="MANUAL"** directly on the annotation or configure a purpose-built factory. Example factory for Spring Boot 3.x:

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class AsyncAckContainerConfig {

    @Bean("asyncAckFactory")
    SimpleRabbitListenerContainerFactory asyncAckFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);

        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(2);
        factory.setPrefetchCount(4);
        return factory;
    }
}
~~~

Setting **MANUAL** is semantically essential: the container **must not ACK as soon as the method returns the future**. With supported async return types in modern Spring AMQP, the framework can also auto-select MANUAL. Explicit configuration ensures reviewers don't mistake it for a void AUTO method.

**Important:** when returning a future this way, **never also call `Channel.basicAck`** in the listener. Spring AMQP manages ACK/NACK upon completion; manually ACKing too triggers **double ACK / unknown delivery tag**.

### 6.2. Separating the work executor from the listener container

Use a bounded thread pool rather than creating unbounded threads:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
public class OrderWorkExecutorConfig {

    @Bean("orderWorkExecutor")
    ThreadPoolTaskExecutor orderWorkExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(16);
        executor.setThreadNamePrefix("order-work-");
        return executor;
    }
}
~~~

In the lab, the pool has **4 worker threads** and **16 queue slots**. Under overload, submissions can be rejected; handle **RejectedExecutionException** or submission errors properly, monitor backlog, and tune concurrency/prefetch from real measurements.

### 6.3. Event record for input validation

~~~java
import java.util.UUID;

public record OrderEvent(UUID eventId, String orderId) {

    public static OrderEvent parse(String payload) {
        String[] parts = payload.split("\\|", -1);
        if (parts.length != 2 || parts[1].isBlank()) {
            throw new IllegalArgumentException(
                    "Expected eventId|orderId");
        }
        return new OrderEvent(UUID.fromString(parts[0]), parts[1]);
    }
}
~~~

This is a minimal illustrative format. Production systems need JSON schema validation, `schemaVersion`, tenant checks, and field length/type bounds. Input data errors **cannot be cured by infinite requeuing**.

### 6.4. Business service running transactions on the right thread

PostgreSQL example using **eventId** for deduplication inside **the same DB transaction** as updating the projection:

~~~sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(80) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE order_projection (
    order_id TEXT PRIMARY KEY,
    last_event_id UUID NOT NULL
);
~~~

Business service:

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderWriteService {
    private final JdbcTemplate jdbc;

    public OrderWriteService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(OrderEvent event) {
        int inserted = jdbc.update(
                """
                INSERT INTO processed_event(consumer_name, event_id)
                VALUES (?, ?)
                ON CONFLICT DO NOTHING
                """,
                "order-projection", event.eventId());

        if (inserted == 0) {
            return; // Same eventId already committed previously
        }

        jdbc.update(
                """
                INSERT INTO order_projection(order_id, last_event_id)
                VALUES (?, ?)
                ON CONFLICT (order_id)
                DO UPDATE SET last_event_id=EXCLUDED.last_event_id
                """,
                event.orderId(), event.eventId());
    }
}
~~~

**The transaction works together:** if updating the projection fails, the **processed_event** row rolls back too; if commit succeeds yet the consumer loses connection before ACK, redelivery sees the eventId already processed and ACKs without repeating side effects.

This snippet keeps only the latest event in a minimal projection; domains with complex ordering requirements need **aggregateVersion** or state-transition guards. PostgreSQL **ON CONFLICT** is vendor-specific; adapt for other databases.

### 6.5. Dispatcher running work on the executor and returning the real future

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class AsyncOrderDispatcher {
    private final Executor executor;
    private final OrderWriteService orderWriteService;

    public AsyncOrderDispatcher(
            @Qualifier("orderWorkExecutor") Executor executor,
            OrderWriteService orderWriteService) {
        this.executor = executor;
        this.orderWriteService = orderWriteService;
    }

    public CompletableFuture<Void> process(OrderEvent event) {
        return CompletableFuture.runAsync(
                () -> orderWriteService.applyOnce(event),
                executor
        );
    }
}
~~~

The future **completes successfully only after `applyOnce(...)` returns**. Because **OrderWriteService** is a Spring bean invoked via its proxy from the worker thread, **@Transactional** starts and commits the DB transaction **on the executing worker thread**. Never assume a transaction on the listener thread automatically propagates onto an executor thread.

What to avoid:

~~~java
public CompletableFuture<Void> wrong(OrderEvent event) {
    CompletableFuture.runAsync(
            () -> orderWriteService.applyOnce(event), executor);
    return CompletableFuture.completedFuture(null); // Fake completion!
}
~~~

This is an **anti-pattern**: the returned future immediately reports success even though real work hasn't finished. With an async-return listener, Spring ACKs on the **fake future**, reproducing the exact void fire-and-forget bug.

### 6.6. Listener returning the future linked to business completion

~~~java
import java.util.concurrent.CompletableFuture;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AsyncOrderListener {
    private final AsyncOrderDispatcher dispatcher;

    public AsyncOrderListener(AsyncOrderDispatcher dispatcher) {
        this.dispatcher = dispatcher;
    }

    @RabbitListener(
            queues = AsyncAckTopology.QUEUE,
            containerFactory = "asyncAckFactory")
    public CompletableFuture<Void> onOrder(String payload) {
        final OrderEvent event;
        try {
            event = OrderEvent.parse(payload);
        } catch (IllegalArgumentException ex) {
            // Poison message: instruct framework to reject without requeue.
            return CompletableFuture.failedFuture(
                    new AmqpRejectAndDontRequeueException(
                            "Invalid order event", ex));
        }

        try {
            // Spring keeps delivery Unacked until this future completes.
            return dispatcher.process(event);
        } catch (RuntimeException ex) {
            // Even if executor submission fails before creating a future,
            // return a failed async result so the framework NACKs.
            return CompletableFuture.failedFuture(ex);
        }
    }
}
~~~

**Why wrap future creation in `try/catch`?** Spring AMQP docs note that if an exception occurs **synchronously inside the method** before an async result is returned, the application should catch and return an appropriate failed async result. In the example above:

- Malformed event → **failed future** wrapping **AmqpRejectAndDontRequeueException**, so the framework rejects without requeue into the DLQ when DLX is configured.
- Work task succeeds and DB commits → future completes normally → framework ACKs.
- Work task fails → future completes exceptionally → framework applies requeue/reject per exception type and error policy.
- Executor rejects task → caller returns a failed future, **never falsely marking work successful**.

**Do not call** `channel.basicAck`/`basicNack` inside this method or the dispatcher. The official ACK mechanism is **Spring AMQP async-return completion**.

### 6.7. Returning `Mono<?>` instead of `CompletableFuture<?>`

If your app uses Reactor, the **@RabbitListener** method can return **Mono<?>**. Let Spring subscribe and observe completion:

~~~java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@Component
public class ReactiveStyleOrderListener {
    private final OrderWriteService writeService;

    public ReactiveStyleOrderListener(OrderWriteService writeService) {
        this.writeService = writeService;
    }

    @RabbitListener(
            queues = AsyncAckTopology.QUEUE,
            containerFactory = "asyncAckFactory")
    public Mono<Void> onOrder(String payload) {
        return Mono.fromRunnable(() ->
                    writeService.applyOnce(OrderEvent.parse(payload)))
                .subscribeOn(Schedulers.boundedElastic())
                .onErrorMap(
                        IllegalArgumentException.class,
                        ex -> new AmqpRejectAndDontRequeueException(
                                "Invalid event", ex))
                .then();
    }
}
~~~

This is an **alternative** to the CompletableFuture listener—**do not run both listeners on the same queue** if testing one flow cleanly. Using `Mono` requires matching **Reactor** artifacts on the classpath; `boundedElastic` fits blocking JDBC work, though scheduler capacity limits still require monitoring.

**Never do this:**

~~~java
@RabbitListener(queues = AsyncAckTopology.QUEUE)
public void wrongReactive(String payload) {
    Mono.fromRunnable(() -> writeService.applyOnce(
            OrderEvent.parse(payload)))
        .subscribe();
    // void return can AUTO ACK before the Mono finishes.
}
~~~

**The difference:** **returning Mono** hands completion tracking to Spring AMQP; **subscribing inside a void method and returning** breaks the link between completion and ACK.

### 6.8. Never swallow errors with `exceptionally`/`onErrorResume`

Incorrect example:

~~~java
return dispatcher.process(event)
        .exceptionally(ex -> {
            log.error("Failed", ex);
            return null; // Future has now become COMPLETED SUCCESSFULLY!
        });
~~~

Once the post-error future resolves as **successful**, Spring AMQP may ACK even though the DB never committed. To log while preserving failure state, use **whenComplete**:

~~~java
return dispatcher.process(event)
        .whenComplete((result, failure) -> {
            if (failure != null) {
                log.error("Order processing failed", failure);
            }
        });
~~~

These snippets illustrate logic inside a listener having `dispatcher`, `event`, and `log`; standalone fragments omit class/import boilerplate to compare behavior.

Likewise, in Reactor, **onErrorResume(error -> Mono.empty())** turns an error into successful completion. Do so only when business policy **intentionally treats that case as handled** (for example, a confirmed duplicate), never to "hide errors from logs."

## 7. Low-level control: manual ACK using `Channel`

Some systems must decide ACK/NACK inside a library callback or cannot change a method signature to Future/Mono. In those cases, use **void `@RabbitListener` + `AcknowledgeMode.MANUAL`** and retain **Channel + deliveryTag** for **that specific delivery**.

### 7.1. RabbitMQ Java client API

| Command | Meaning |
| --- | --- |
| **channel.basicAck(tag, false)** | ACKs strictly the delivery with that tag |
| **channel.basicNack(tag, false, true)** | NACKs one delivery, **requeue=true** |
| **channel.basicNack(tag, false, false)** | NACKs one delivery, **no requeue**; routes to DLX if configured |
| **channel.basicReject(tag, false)** | Rejects one delivery without requeue |
| **channel.basicAck(tag, true)** | ACKs multiple deliveries up to that tag on **the same channel**; unsuitable for typical async callbacks |

A delivery tag **is not** a `messageId` or `eventId`. RabbitMQ assigns it per delivery on a channel and it changes on redelivery. You must ACK/NACK on **the exact channel that received the delivery**, never an arbitrary `RabbitTemplate` channel.

### 7.2. Manual ACK after future completion

This is an **alternative** to `AsyncOrderListener` in section 6.6; never deploy both on the same queue in the same test:

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class ChannelManagedAsyncListener {
    private static final Logger log =
            LoggerFactory.getLogger(ChannelManagedAsyncListener.class);

    private final AsyncOrderDispatcher dispatcher;

    public ChannelManagedAsyncListener(AsyncOrderDispatcher dispatcher) {
        this.dispatcher = dispatcher;
    }

    @RabbitListener(
            queues = AsyncAckTopology.QUEUE,
            ackMode = "MANUAL")
    public void onOrder(
            String payload,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag)
            throws IOException {

        final OrderEvent event;
        try {
            event = OrderEvent.parse(payload);
        } catch (IllegalArgumentException invalid) {
            channel.basicReject(deliveryTag, false);
            return;
        }

        final CompletableFuture<Void> result;
        try {
            result = dispatcher.process(event);
        } catch (RuntimeException submitFailure) {
            // Executor didn't accept the task: no business result occurred.
            channel.basicNack(deliveryTag, false, true);
            return;
        }

        result.whenComplete((ignored, error) -> {
            try {
                if (error == null) {
                    channel.basicAck(deliveryTag, false);
                } else {
                    Throwable cause = error;
                    while (cause instanceof CompletionException
                            && cause.getCause() != null) {
                        cause = cause.getCause();
                    }
                    boolean permanent =
                            cause instanceof AmqpRejectAndDontRequeueException;
                    channel.basicNack(deliveryTag, false, !permanent);
                }
            } catch (IOException | RuntimeException ackFailure) {
                log.error(
                        "ACK/NACK failed on original channel; tag={}",
                        deliveryTag,
                        ackFailure);
                // Do not re-ACK on a new channel with the old tag.
            }
        });
    }
}
~~~

**Benefit:** because the container is in **MANUAL** mode, when the void method returns after registering the callback, RabbitMQ keeps the delivery **Unacked**. Only when the callback receives the final result does the code ACK/NACK.

**Practical limitations of this example:**

- This sample requeues transient errors via **basicNack(..., true)**. Production needs **bounded retries with backoff**, otherwise the broker can spin a hot requeue loop.
- If the channel/connection dies before the callback runs, the ACK call fails. The broker requeues unacked messages upon detecting channel closure; redelivery must be handled via idempotency.
- This code accesses **Channel from a completion callback that may run on another thread**. The RabbitMQ Java client discourages sharing Channels arbitrarily across threads. Single-delivery ACKs with `multiple=false` can be safe under documented constraints, yet you must avoid unsynchronized multi-operation Channel usage or batch ACKs from cross-thread callbacks.
- For complex concurrency, **prefer Spring-managed async return types** over hand-rolling ACK coordination across worker threads.

### 7.3. Never use `multiple=true` inside async callbacks

Suppose a channel has three unacknowledged deliveries:

~~~text
tag=11 -> very slow task (not yet complete)
tag=12 -> fast task (completed)
tag=13 -> medium task (not yet complete)
~~~

If tag 12's callback calls:

~~~java
channel.basicAck(12L, true);
~~~

The broker ACKs all unacked deliveries **up to tag 12 on that channel**, including **tag 11** even though its task hasn't finished. That is premature acknowledgement.

Inside independent completion callbacks, always use:

~~~java
channel.basicAck(12L, false);
~~~

With multiple threads touching the same `Channel`, **`multiple=true` also risks double-ACKs**, causing channel-level exceptions. Never use batch ACKs without strictly controlling completion order and the state of every tag on that channel.

## 8. When an async task fails: ACK, requeue, or dead-letter?

Errors must be classified; you cannot ACK every exception just to clear the queue, nor should you requeue every exception forever.

| Outcome type | Desired behavior | Why |
| --- | --- | --- |
| Work succeeded and required side effects committed | **ACK** | Delivery can finish |
| Event confirmed already processed via idempotency key | **ACK** | Redelivery creates no new side effect |
| Malformed JSON or missing required field, unfixable by retry | **Reject/NACK without requeue**; DLQ if configured | Prevents poison-message loops |
| Dependent API temporarily failing, recoverable | **Bounded retry + backoff**, optionally via retry queue | Avoids hot retries and congestion |
| Executor full or infrastructure overloaded | Shed load, retry safely per policy | Never ACK when work wasn't even accepted |
| Connection/channel lost before ACK | Cannot prove broker received ACK | Accept redelivery; idempotent consumer |
| Future never completes | Delivery stays Unacked until timeout/channel close | Requires timeouts and monitoring |

### 8.1. How Spring AMQP classifies failed async results

Per **Asynchronous @RabbitListener Return Types**, when an async result completes exceptionally:

- Under default policy (**defaultRequeueRejected=true**), the message is normally **requeued**.
- **AmqpRejectAndDontRequeueException** requests **no requeue**, regardless of `defaultRequeueRejected`.
- When **defaultRequeueRejected=false**, **ImmediateRequeueException** can force requeue in appropriate cases.
- Final behavior also depends on exception type, error handler, and listener container settings.

Example returning an explicit failed future for contract-violating messages:

~~~java
return CompletableFuture.failedFuture(
        new AmqpRejectAndDontRequeueException(
                "Invalid message, send to DLQ"));
~~~

To avoid infinite loops on transient errors, use bounded retry advice with backoff, a dead-letter/TTL retry queue, or a stateful retry scheduler. Which fits best depends on ordering, latency, and durability needs.

**Never blindly do this:** returning `CompletableFuture.completedFuture(null)` on exception just so the container ACKs. That falsely marks failure as success and loses unexecuted work.

### 8.2. Dead-lettering requires valid topology

Given primary queue **lab.orders.async** configured with:

~~~text
x-dead-letter-exchange = lab.orders.dlx
x-dead-letter-routing-key = order.failed
~~~

When a message is rejected/nacked **without requeue** and the broker dead-letters successfully, it lands in **lab.orders.async.dlq** via the DLX and binding.

~~~mermaid
flowchart TD
    IN[("lab.orders.async")] --> H["Async @RabbitListener"]
    H -->|"Complete success"| ACK["ACK -> ends delivery"]
    H -->|"Permanent failure"| NACK["Reject / NACK requeue=false"]
    NACK --> DLX{"lab.orders.dlx"}
    DLX --> DLQ[("lab.orders.async.dlq")]
    H -->|"Transient failure"| RET["Bounded retry/backoff"]
~~~

**Do not treat DLQ as an unconditional storage guarantee**: DLX, bindings, target queue, and permissions must all exist; dead-letter policies, queue types, and internal confirm mechanics affect guarantees. Monitor **DLQ Ready**, declaration errors, and dead-letter rates.

### 8.3. Never let failed futures turn into "success"

Transformations on CompletableFuture/Reactor can alter the final state:

| Transformation | Preserves error? | Effect on ACK |
| --- | --- | --- |
| **whenComplete(...)** logging only, no new throw | Usually **preserves** original failure state | Framework still sees failure |
| **exceptionally(ex -> null)** | **No**; turns failure into success | Can ACK despite task failure |
| **handle((x,ex) -> defaultValue)** | Depends on callback; easily swallows errors | Can mistakenly ACK |
| **onErrorResume(ex -> Mono.empty())** | **No**, if returning successful Mono | Can mistakenly ACK |
| **CompletableFuture.failedFuture(ex)** | **Yes** | Framework can NACK/reject |
| **Mono.error(ex)** | **Yes** | Framework can NACK/reject |

Recover to "success" only when business rules permit—such as confirming **the event was already processed and committed** via an idempotency key.

## 9. Backpressure: prefetch and executor must match

Deferred ACKs keep messages **Unacked** longer. That is expected when honoring real work completion, yet without capacity bounds, the app can pile up queued executor tasks or let the broker push too many deliveries.

### 9.1. Prefetch limits unacked messages

RabbitMQ supports **basic.qos/prefetch**; in Spring Boot:

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 4
        concurrency: 2
~~~

With two SMLC consumers and prefetch 4, typically up to around **8 unacked deliveries** stay in flight across those consumers (absent other limits/policies). The broker stops pushing further deliveries to a consumer at its limit until an ACK frees a slot.

This bounds **in-flight deliveries**, not the total tasks the entire app could create from other sources. Across multiple instances, total deliveries multiply by consumer count.

### 9.2. Coordinating worker pool and prefetch

In our example:

~~~text
Listener container: 2 consumers x prefetch 4 ≈ 8 max Unacked
Work executor:       4 worker threads + 16-task queue

Messages are ACKed only once tasks finish.
~~~

If each task takes several seconds, slow ACKs keep deliveries Unacked; Ready can grow if publishers outpace consumers. Raising prefetch to 100 won't speed up the database; it merely shifts backlog from the broker into client memory, increasing wait times and memory usage.

**Tuning workflow:**

1. Measure p50/p95/p99 business processing latency.
2. Measure active workers, executor queue size, and task rejection rate.
3. Measure Ready, Unacked, deliver rate, ACK rate, and redelivery rate in RabbitMQ.
4. Start with small prefetch for slow tasks, raising incrementally based on throughput/latency data.
5. Add consumers or instances only if the bottleneck is CPU and downstream can handle it; if DB/APIs are saturated, adding consumers can worsen things.

**If using Single Active Consumer (SAC):** even with multiple registered listeners, the broker delivers only to the single active consumer on the queue. Scaling standby listeners won't parallelize that queue; still control prefetch, task concurrency, and ordering scope.

### 9.3. Executor task rejection

When **ThreadPoolTaskExecutor** fills up, **CompletableFuture.runAsync(...)** can throw immediately on submit, **before any Future is created**. That is why **AsyncOrderListener.onOrder(...)** in section 6 catches `RuntimeException` and returns **failedFuture(ex)**.

That alone **does not make retries safe**: if the broker requeues immediately while the system remains overloaded, the message bounces straight back into a hot loop. Add load shedding, retries with backoff, consumer caps, or a delayed retry queue; inspect executor pressure charts before adjusting prefetch.

## 10. Timeouts, task cancellation, and connection changes

Async work without deadlines is an operational hazard. A Future that never completes leaves a message Unacked, consumes prefetch credit, and can trigger broker-side timeouts.

### 10.1. Defining a business timeout

Example adding an async deadline:

~~~java
return dispatcher.process(event)
        .orTimeout(30, java.util.concurrent.TimeUnit.SECONDS);
~~~

This snippet illustrates a listener returning `CompletableFuture`. If the future hasn't finished within **30 seconds**, it completes exceptionally; the framework handles the failure per error policy. **However, a CompletableFuture timeout does not cancel underlying background work.** The task may still write to the DB or call an API after the message was requeued to another consumer.

This creates a race:

~~~text
Worker A starts task M1
    |
    +-- 30s deadline expires
    +-- Future fails -> broker requeues M1
    +-- Worker B picks up M1
    |
    +-- Worker A may still continue calling DB/API
~~~

Therefore, when using timeouts:

- Align **real timeouts** on JDBC/HTTP/transactions and cancellation hooks—not just `CompletableFuture` timeouts.
- Use **idempotency keys** and conditional DB updates, or fencing/versioning if stale tasks can outlive message ownership.
- Avoid immediate retries if downstream hasn't recovered from failure or overload.
- Assess consequences if an old task and a redelivered task both trigger external non-DB side effects.

### 10.2. Broker consumer delivery acknowledgement timeout

RabbitMQ monitors deliveries left Unacked too long per broker/queue settings. If a consumer holds a message Unacked beyond the threshold and the broker closes the channel, unacked deliveries can **requeue**. Exact config names and thresholds depend on RabbitMQ version/deployment; never assume one fixed minute count universally.

**Distinguish:**

- **Heartbeat** detects dead connections.
- **Application task timeout** bounds business execution time.
- **Consumer acknowledgement timeout** protects the broker from deliveries stuck Unacked indefinitely.

Set these limits deliberately; never pick an async timeout shorter than real execution time and cause constant duplicates.

### 10.3. Connection drops before or after ACK

~~~mermaid
flowchart TD
    S["Task committed DB"] --> A{"Did broker receive ACK?"}
    A -->|"Yes"| OK["Message finishes on queue"]
    A -->|"No / uncertain"| RE["Connection drops -> possible redelivery"]
    RE --> D["Check eventId already processed"]
    D -->|"Already committed"| SKIP["Skip side effect, ACK new delivery"]
    D -->|"Not yet committed"| PROCESS["Process/commit then ACK"]
~~~

**Delivery tags do not survive across new deliveries.** When a message redelivers, the broker issues a tag scoped to the new channel. Never save an old tag to ACK a new delivery, never ACK on another channel, and never assume an ACK send error can be fixed by retrying on a new channel.

## 11. Manual ACK is not exactly-once

Two critical failure windows exist:

| Failure window | Without protection | Remediation |
| --- | --- | --- |
| **ACK before DB commit**, then crash | Broker doesn't redeliver; business updates lost | Only ACK once future proves completion/commit |
| **DB commit before ACK**, then connection drops | Broker can redeliver; side effects repeat | Idempotency inside transaction with side effect |

No simple ACK/commit ordering creates an **atomic commit across RabbitMQ and the DB**. Even with AMQP **channelTransacted** or Java `@Transactional`, understand each transaction's boundary. A standalone database transaction never turns into a distributed ACID transaction with the broker.

### Safe processing pattern by `eventId`

~~~text
Delivery M1 (eventId = E-1001)
    |
    v
BEGIN DB TRANSACTION
  INSERT processed_event(consumer, eventId)
      ON CONFLICT DO NOTHING
  If INSERT succeeded:
      write business side effects
  If already exists:
      skip repeating side effects
COMMIT
    |
    v
Future completes successfully
    |
    v
Consumer ACK
~~~

When the side effect is an **external payment API**, the consumer's DB transaction does not make the HTTP call atomic. Use **downstream idempotency keys**, a durable outbox, or API reconciliation.

### Both producer and consumer must be reliable

On the sending side, a publisher can also lose confirm results, resend events, and produce duplicates. A complete pipeline may need:

- **RabbitTemplate** publishing with publisher confirms/returns and proper exchange/binding routing.
- **Transactional outbox** on the producer if events must persist atomically with business transactions.
- **Stable eventId** across publish retries and consumer redeliveries.
- **Consumer async acknowledgement** strictly after processing finishes.
- **Idempotent consumers** and controlled retry/dead-lettering.

## 12. Hands-on lab: proving ACK appears only after task completion

The goal is observing a message pass through three stages:

~~~text
Ready -> Unacked (worker processing) -> ACK, leaves queue
~~~

**Lab components:**

1. RabbitMQ with the **Management** plugin (typically port **15672** in labs).
2. PostgreSQL with `processed_event` and `order_projection` tables from section 6.
3. Beans **AsyncAckTopology**, **AsyncAckContainerConfig**, **OrderWorkExecutorConfig**, **OrderWriteService**, **AsyncOrderDispatcher**, **AsyncOrderListener**, and **AsyncOrderPublisher**.
4. Enable **only one listener implementation** at a time; never run the future-returning listener, reactive listener, and manual-channel listener concurrently on the same queue.

### 12.1. Adding a controlled delay to observe Unacked

In a lab environment, temporarily modify the dispatcher to **wait 5 seconds before starting the DB transaction**:

~~~java
public CompletableFuture<Void> process(OrderEvent event) {
    return CompletableFuture.runAsync(() -> {
        try {
            Thread.sleep(5000);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted", ex);
        }
        orderWriteService.applyOnce(event);
    }, executor);
}
~~~

Use `Thread.sleep` strictly to **simulate slow work** in a lab; never use sleep as a production retry or rate-limiting strategy. This runs on an executor thread, **without holding an open DB transaction while sleeping**.

### 12.2. Publishing a message via `RabbitTemplate`

To invoke the publisher in a lab without building an API endpoint, add an `ApplicationRunner` gated by a default-off flag:

~~~java
import java.util.UUID;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration(proxyBeanMethods = false)
class LabSenderConfig {

    @Bean
    ApplicationRunner sendDemo(
            AsyncOrderPublisher publisher,
            Environment environment) {
        return args -> {
            if (!environment.getProperty(
                    "demo.publish-on-start", Boolean.class, false)) {
                return;
            }

            String eventId = UUID.randomUUID().toString();
            publisher.publish(eventId, "O-1001");
        };
    }
}
~~~

Enabling **demo.publish-on-start=true** makes the runner generate **a brand-new logical event**. To test **retries of the same event**, keep the generated `eventId` and **do not rerun the runner to simulate a publish retry**, since a new run creates a new UUID. To test deduplication, pass the same `eventId` and call **publisher.publish(eventId, "O-1001")** twice intentionally in a lab flow.

### 12.3. Observing the broker over time

1. Start RabbitMQ, PostgreSQL, and the app; verify **lab.orders.async**, the DLQ, and bindings exist.
2. Publish one message via **AsyncOrderPublisher**.
3. During the 5-second worker wait, open **RabbitMQ Management → Queues → lab.orders.async**.
4. Observe **Unacked** staying elevated while the worker runs; the message was not ACKed merely because the listener returned **CompletableFuture**.
5. Once `workService` commits and the future completes, verify **Unacked drops**, **ACK rate ticks up**, and **processed_event** contains the `eventId`.
6. Publish another copy with the same `eventId` and confirm the service skips duplicate side effects while the listener still completes normally and the broker ACKs the new delivery.

Management metrics have sampling lag, and fast messages can deliver and ACK faster than the UI refresh interval. The 5-second delay makes observation clear; combine with logs and rate charts if needed.

### 12.4. Simulating a permanently invalid message

Send a body that doesn't match `eventId|orderId`, for example:

~~~text
not-an-event
~~~

The listener in section 6.6 returns a **failed future** containing **AmqpRejectAndDontRequeueException**. With a valid DLX, the message appears in **lab.orders.async.dlq** instead of requeuing endlessly.

Verify:

- The handler writes no projection for the invalid body.
- The consumer never invents a new `eventId` for a malformed message.
- The DLQ receives the message with dead-letter metadata for diagnosis.
- The message doesn't cycle back to the main queue repeatedly.

If nothing reaches the DLQ, inspect bindings/queue arguments, permissions, broker version, logs, and the error handler. Never assume a message reached the DLQ solely because the listener threw an exception.

### 12.5. Simulating connection loss while Unacked

Test in the **lab**:

1. Send a valid message and wait until **Unacked** appears.
2. Force-stop the consumer instance or close its connection from Management—strictly in an environment with no critical data.
3. Once the broker detects channel/connection closure, **unacked** messages return to Ready or move to another consumer.
4. Restart the consumer and check **redelivered** and idempotency state.

If the task committed before connection loss yet ACK never reached the broker, redelivery must remain safe. Never expect Spring AMQP to send an ACK over an old channel after connection loss.

## 13. Observing async acknowledgements in operations

In RabbitMQ Management, key metrics are:

| Metric | Meaning for manual/async ACK |
| --- | --- |
| **Messages Ready** | Messages not yet dispatched by the broker |
| **Messages Unacked** | Deliveries dispatched yet awaiting ACK |
| **Deliver rate** | Rate broker pushes messages to consumers |
| **Ack rate** | Rate broker receives ACKs |
| **Redelivered rate** | Frequency of redeliveries |
| **Consumers** | Subscription count; verify against concurrency/replicas |
| **Connection/Channel status** | Detects reconnects, channel exceptions, consumer timeouts |
| **DLQ Ready / dead-letter rate** | Rate of rejected/dead-lettered failures |

If RabbitMQ runs under Docker Compose as service **rabbitmq**, use:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_queues -p / name consumers messages_ready messages_unacknowledged
docker compose exec rabbitmq rabbitmqctl list_channels connection number consumer_count
~~~

These commands reflect broker state only, and column names can vary across versions. To prove **side effects committed**, inspect the database or downstream system; **Unacked=0** alone never proves all business work succeeded because messages could have been rejected, discarded, or dead-lettered.

### Application logs and metrics

Logs should capture:

~~~text
eventId=e5b8... queue=lab.orders.async
phase=received deliveryTag=12

eventId=e5b8... phase=business_committed durationMs=5030
eventId=e5b8... phase=async_completed outcome=SUCCESS
~~~

With async-return listeners, the framework sends the ACK; an **async_completed** log does not guarantee the broker received the ACK over the network. For end-to-end auditing, correlate DB state alongside broker metrics and connection logs.

Useful metrics:

- **In-flight async task count** and oldest active task age.
- **Executor active threads, task queue size, rejected tasks**.
- **Business processing latency** by queue/eventType.
- **Listener failures** split by transient vs. permanent.
- **RabbitMQ Ready/Unacked, consumer disconnects, dead-letter backlog**.

Never put every message's unique **eventId** into metric labels due to extreme cardinality. Keep `eventId` in logs/traces with sensitive-data masking.

## 14. Troubleshooting common issues

| Symptom | Typical cause | Fix |
| --- | --- | --- |
| Void listener returns immediately, queue Unacked drops fast despite empty DB | **AUTO ACK** on method return | Return **CompletableFuture/Mono** or use MANUAL ACK after completion |
| Using CompletableFuture yet message still ACKs before real task finishes | Returning **completedFuture(null)** or a future not tied to real work | Return the actual future of the DB/API operation |
| Future fails yet broker still ACKs | **exceptionally/onErrorResume** swallowed the error | Preserve exceptional completion or handle failure intentionally |
| MANUAL configured yet Unacked grows endlessly | A handler branch skips ACK/NACK; Future never completes | Ensure every branch settles, add timeouts and monitoring |
| `basicAck` throws **unknown delivery tag** | Double ACK, wrong channel tag, or unintended `multiple=true` | ACK each delivery once, on its exact channel, with **multiple=false** |
| DB committed yet message processed again | Lost ACK or connection closed before ACK | Deduplicate **consumer+eventId** in the same DB transaction |
| Parse error triggers requeue loop | Poison messages unclassified | **AmqpRejectAndDontRequeueException**, DLQ, and retry policy |
| Transient API error causes hot requeue loop | `requeue=true` with no backoff | Delayed bounded retries; inspect external dependency |
| Executor full, task never ran yet listener reports success | Ignored submit error or returned completed future | Return failed future and design backpressure |
| Timeout causes two workers to write concurrently | Old task kept running after message redelivered | Enforce real side-effect timeouts, idempotency/fencing |
| Using AUTO while calling `basicAck` manually | Double ACK; channel may close | Pick one consistent ACK mechanism |
| MANUAL enabled yet DLQ stays empty | Queue lacks DLX/binding or dead-letter routing fails | Inspect topology and Management |
| Channel closed due to delivery ACK timeout | Task ran too long or future hung | Set sensible deadlines, measure latency, configure timeouts |
| Switched SMLC to DMLC yet settings had no effect | Listener uses a different factory | Check **containerFactory** on annotation and matching properties |

## 15. Self-check questions

**Question 1.** A listener has signature `void handle(String payload)`, calls `CompletableFuture.runAsync(...)`, and returns normally. Under AUTO ACK, what can happen before the async task finishes?

**Question 2.** In modern Spring AMQP, `@RabbitListener` returns **CompletableFuture<Void>**. While the Future is incomplete, should the container ACK right after the listener returns?

**Question 3.** Why shouldn't you use **exceptionally(ex -> null)** just to log errors on a listener's returned Future?

**Question 4.** Three delivery tags—11, 12, and 13—exist on the same channel. Tag 12's task finishes before tag 11. Should you call **basicAck(12,true)**? Why or why not?

**Question 5.** DB commit succeeds yet connection drops before ACK. Can the broker redeliver? What protection is required?

**Question 6.** A Future never completes and the broker holds the message Unacked for minutes. Which timeouts must you monitor?

**Question 7.** With an async-return listener, when a message is permanently malformed, how do you avoid infinite requeuing and route it to a DLQ?

**Question 8.** A Future times out after 30 seconds. Does that guarantee the worker running the JDBC/API call stopped?

**Question 9.** Can you both return a CompletableFuture for Spring completion-based ACK and also call `basicAck` manually on the same message?

**Question 10.** Why doesn't raising prefetch from 4 to 100 guarantee faster processing when the database is already saturated?

**Suggested answers:**

1. The container can **ACK prematurely** because the void method ended before the async task completed.
2. **No.** Spring ties ACK/NACK to async completion; the container must semantically operate in **MANUAL** mode.
3. Because that turns an exceptional Future into **success**, triggering ACK even though business logic didn't complete.
4. **No.** `multiple=true` also ACKs unfinished tag 11; call **basicAck(12,false)**.
5. **Yes.** Deduplicate by `eventId` alongside side effects inside the matching DB transaction.
6. **Application task timeout**, **consumer acknowledgement timeout**, connection/heartbeat timeouts, and external DB/API timeouts.
7. Return a failed future wrapping **AmqpRejectAndDontRequeueException** and ensure valid DLX/binding/DLQ setup.
8. **No.** A `CompletableFuture` timeout may not cancel real execution; add task-level cancellation/deadlines and idempotency.
9. **No.** Two ACK mechanisms on the same delivery cause double ACK and channel exceptions.
10. Prefetch only widens the **in-flight** message window; the DB bottleneck remains, while Unacked and memory climb.

## 16. Pre-deployment checklist

Before shipping manual/async ACK to production, verify:

1. **Who owns ACK?** Spring AMQP's async-return adapter or manual `Channel` code? Pick **only one**.
2. **What defines completion?** Does the Future/Mono complete **only after** required commits/calls succeed?
3. **Are any exceptions swallowed?** Audit `exceptionally`, `handle`, `onErrorResume`, and all fallbacks.
4. **Synchronous errors before creating the Future?** Return an appropriate failed future rather than letting uncontrolled errors slip?
5. **Manual Channel ACK:** using the exact delivery tag/channel and **multiple=false** in async callbacks?
6. **Backpressure:** are `prefetch × consumer count`, executor size/queue, and downstream capacity aligned?
7. **Timeouts/cancellation:** tested long tasks, ACK timeouts, and connection recovery?
8. **Retry/dead-letter:** permanent errors routed out of loops, transient errors bounded with backoff?
9. **Idempotency:** `eventId` stable across publish retries and redeliveries, side effects atomically deduplicated?
10. **Observability:** monitoring Ready/Unacked, ACK/redeliveries, DLQ, executor saturation, and business latency?
11. **Topology:** exchanges, queues, bindings, DLX, and RabbitMQ permissions properly declared?
12. **Recovery:** tested DB commit followed by lost ACK, hung futures, and consumer restarts?

**Conclusion:** the goal of **manual ACK in async processing** is not "calling ACK by hand at all costs," but ensuring **RabbitMQ receives ACK only after the real work is finished**. With Spring AMQP, **@RabbitListener returning CompletableFuture/Mono** is usually the cleanest way to defer ACK; **Channel.basicAck/basicNack** is the low-level option requiring careful management of delivery tags, callbacks, and thread safety. Combining proper ACK timing with **RabbitTemplate, exchanges/queues/bindings, retries, dead-lettering, idempotency, transactions, and observability** yields a resilient async pipeline.

### Further reading

- [Spring AMQP – Asynchronous @RabbitListener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html)
- [Spring AMQP – Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP – Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [Spring AMQP – Error Handling](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/error-handling.html)
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ – Java Client API: Channels and Concurrency](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
