# Combining Spring Retry with DLX Without Creating Infinite Loops

## 1. Scenario: A Failing Message Looping Forever

Suppose `Order Service` sends order-creation events to queue `orders.created.q`. `Inventory Service` uses `@RabbitListener` to reserve stock, yet the database is temporarily unreachable. If the consumer keeps failing and asking RabbitMQ to **requeue immediately**, the broker can redeliver the exact same message continuously. The consumer throws again, receives it again, and throws again: a hot loop burning CPU, network, and broker resources without helping the database recover.

A practical design normally separates two stages:

1. **Short, bounded retry right inside Spring:** retry processing a few times with increasing pauses for transient errors.
2. **Terminate the delivery once chances run out:** reject/nack with `requeue=false`, letting RabbitMQ move the message to a **dead-letter exchange (DLX)** and **dead-letter queue (DLQ)** where an operator or dedicated process reviews it.

This lesson belongs to the **Reliability in Spring** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module, targeting asynchronous messaging systems built with RabbitMQ via Java/Spring AMQP, exchanges, queues, bindings, routing, publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

After this lesson, you will be able to:

- Distinguish **consumer-side Spring Retry**, **broker requeue**, **dead-lettering**, and **republishing**.
- Configure `RetryOperationsInterceptor` with finite attempts and backoff for `@RabbitListener`.
- Use `RejectAndDontRequeueRecoverer` to move failed messages to a DLX per queue configuration.
- Declare exchanges/queues/bindings for main queues and DLQs without forming infinite return cycles.
- Measure retry counts, detect poison messages, preserve business identity when reprocessing, and test the terminal path.

## 2. Four Mechanisms Commonly Confused

| Mechanism | Where It Executes | When Does It Happen? | What to Watch Out For |
| --- | --- | --- | --- |
| **Spring Retry** | Inside consumer process | Listener throws exception; advice/interceptor re-invokes handler per retry policy. | Has attempt cap and backoff; typically holds **one delivery pending ack** while retrying. |
| **Broker requeue** | RabbitMQ broker | Consumer sends `basicNack(..., requeue=true)` or `basicReject(..., requeue=true)`, or unacked delivery returns when connection/channel closes. | Can redeliver very rapidly, even to another consumer; without a stop strategy it loops. |
| **Dead-lettering via DLX** | RabbitMQ broker | Message is rejected/nacked with `requeue=false`, expires TTL, exceeds queue length limit, or hits another broker-supported dead-letter condition. | Source queue must have a DLX and valid route; DLX is only an exchange, needing a queue/binding to store messages. |
| **Application-side republish** | Producer/consumer code | Application explicitly publishes a new message to another exchange/queue. | This is a brand-new publish; handle publish confirms and old-message ack carefully to avoid loss/duplication. |

**Spring Retry does not create a DLQ on its own.** The retry mechanism only re-invokes logic per policy; DLX/DLQ is declared in RabbitMQ. Conversely, configuring a DLX alone does not add backoff or attempt caps inside Spring.

### Flow with a Stopping Point

```mermaid
flowchart TD
    P[Publisher] --> X{{orders.events.x}}
    X -->|orders.created| Q[(orders.created.q)]
    Q --> L[@RabbitListener]
    L --> D{Processed successfully?}
    D -->|Yes| ACK[Container basicAck]
    D -->|No| R{Internal retries remaining?}
    R -->|Yes| BO[Bounded backoff]
    BO --> L
    R -->|Exhausted| NACK[RejectAndDontRequeueRecoverer]
    NACK -->|basicReject / basicNack requeue=false| DLX{{orders.dlx}}
    DLX -->|orders.failed| DLQ[(orders.failed.q)]
    DLQ --> HOLD[Retain for inspection and controlled reprocessing]
```

The DLQ in the diagram is a **deliberate terminal destination**. Never attach TTL/DLX to automatically bounce every failed message in the DLQ back into `orders.created.q`; only reprocess once the root cause is understood and with bounded retries.

## 3. Conditions Determining Whether a Message Enters the DLQ

Under Spring Rabbit's `AcknowledgeMode.AUTO`, the listener container typically sends `basicAck` after the handler succeeds. When the handler throws an exception, the container applies error handlers, retry advice, and decides whether to reject/nack or requeue per configuration.

In this lesson, we choose:

1. **`acknowledge-mode: auto`:** the container owns acknowledgements.
2. **Stateless retry with `maxAttempts(3)`:** at most **three handler executions per delivery**, consisting of the initial attempt plus up to two retries.
3. **`RejectAndDontRequeueRecoverer`:** once attempts are exhausted, tells the container **not to requeue** the message.
4. **DLX on the source queue:** RabbitMQ routes rejected messages to the DLQ if the exchange and binding exist and are valid.

Failure of a message to reach the DLQ can stem from several causes: the listener swallowed an exception and returned normally (causing the container to ack), missing DLX, non-existent DLX or mismatched binding, permission errors, or misconfigured listener/recoverer wiring.

### Three Reactions to an Exception

| Behavior After Listener Fails | Broker Handling of Delivery | Risk |
| --- | --- | --- |
| `basicAck` or handler catches error and returns normally | Message treated as handled. | Loses retry opportunities and never reaches DLQ despite business failure. |
| `basicNack(..., requeue=true)` | Message returns to source queue for redelivery. | Unbounded hot loop for permanent errors. |
| `basicReject(..., requeue=false)` or `basicNack(..., requeue=false)` | Message removed from source queue; if validly configured, broker dead-letters it. | Must ensure DLX/DLQ exist and are monitored. |

Do not mix `acknowledge-mode: manual` (manually acking/nacking in the listener) with retry/recoverer configurations that assume the container owns acks under `AUTO`. Design those two acknowledgement models separately.

## 4. Preparing the Spring Boot Project

The examples below use Java 17+, Spring Boot 3.x, Spring AMQP 3.x, and AMQP 0-9-1. The APIs illustrated are `RabbitTemplate`, `@RabbitListener`, `SimpleRabbitListenerContainerFactory`, and Spring Retry interceptors. With other Spring Boot/Spring AMQP versions, check dependencies and APIs before applying to production.

### 4.1. Maven Dependencies

In a project using the Spring Boot parent/BOM for version management, declare:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.retry</groupId>
        <artifactId>spring-retry</artifactId>
    </dependency>
</dependencies>
```

With Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
    implementation("org.springframework.retry:spring-retry")
}
```

`spring-boot-starter-amqp` provides Spring Rabbit and AMQP abstractions. `spring-retry` supplies the retry infrastructure needed when configuring `RetryOperationsInterceptor` manually. There is no need to pin a different RabbitMQ Java Client version outside Spring Boot's dependency management.

**One retry path is enough for this example:** we configure Spring Retry via a Java interceptor; do not enable `spring.rabbitmq.listener.simple.retry.enabled=true` simultaneously, to avoid accidentally nesting retry layers.

### 4.2. RabbitMQ Connection and Listener Mode

In `src/main/resources/application.yml`:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 4
        prefetch: 5
        default-requeue-rejected: false
```

`RABBITMQ_USERNAME` and `RABBITMQ_PASSWORD` are supplied via environment variables/secrets, never hardcoded in source code. `localhost` works only when the broker is reachable from the Java runtime environment; Docker/Kubernetes usually needs a service name. Standard non-TLS AMQP port is `5672`; using TLS requires configuring the TLS listener and certificate verification appropriately.

**Spring's** `acknowledge-mode: auto` means the container sends ack after success, unlike native `basicConsume()` with `autoAck=true`, which does not wait for business processing. `default-requeue-rejected: false` acts as an extra safeguard for ordinary exceptions not yet converted to `AmqpRejectAndDontRequeueException` by retry advice. In the main example, `RejectAndDontRequeueRecoverer` itself decides not to requeue after exhaustion.

For certain conversion errors occurring **before entering the listener/advice**, Spring Rabbit's error handler may apply a separate fatal policy. Therefore, this configuration does not imply every error type always runs through all three retry attempts.

## 5. Declaring the Main Queue, DLX, and DLQ

In a test environment, create the topology:

```mermaid
flowchart LR
    PUB[OrderPublisher] -->|orders.created| MAIN_EX{{Direct exchange<br/>orders.events.x}}
    MAIN_EX -->|orders.created| MAIN_Q[(Main queue<br/>orders.created.q)]
    MAIN_Q -->|reject requeue=false<br/>x-dead-letter-exchange| DEAD_EX{{Direct DLX<br/>orders.dlx}}
    DEAD_EX -->|orders.failed| DEAD_Q[(DLQ<br/>orders.failed.q)]
```

For clarity, use one main queue and one dedicated DLQ. The source queue carries two arguments: `x-dead-letter-exchange` and `x-dead-letter-routing-key` pointing to the dead-letter exchange and the DLQ's routing key. **The DLQ has no dead-letter setting pointing back to the main queue.**

Create `src/main/java/example/reliability/LocalRetryTopology.java`:

```java
package example.reliability;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("local")
public class LocalRetryTopology {
    public static final String MAIN_EXCHANGE = "orders.events.x";
    public static final String MAIN_QUEUE = "orders.created.q";
    public static final String MAIN_KEY = "orders.created";
    public static final String DEAD_EXCHANGE = "orders.dlx";
    public static final String DEAD_QUEUE = "orders.failed.q";
    public static final String DEAD_KEY = "orders.failed";

    @Bean
    public DirectExchange ordersExchange() {
        return new DirectExchange(MAIN_EXCHANGE, true, false);
    }

    @Bean
    public DirectExchange ordersDeadLetterExchange() {
        return new DirectExchange(DEAD_EXCHANGE, true, false);
    }

    @Bean
    public Queue ordersMainQueue() {
        return QueueBuilder.durable(MAIN_QUEUE)
                .deadLetterExchange(DEAD_EXCHANGE)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean
    public Queue ordersDeadLetterQueue() {
        // No DLX, TTL, or return route back to the main queue here.
        return QueueBuilder.durable(DEAD_QUEUE).build();
    }

    @Bean
    public Binding ordersMainBinding(
            @Qualifier("ordersMainQueue") Queue queue,
            @Qualifier("ordersExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(MAIN_KEY);
    }

    @Bean
    public Binding ordersDeadBinding(
            @Qualifier("ordersDeadLetterQueue") Queue queue,
            @Qualifier("ordersDeadLetterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(DEAD_KEY);
    }
}
```

`@Profile("local")` limits auto-declaring the example topology to local runs. In production, agree on ownership between apps and infrastructure: if IaC/broker policies own DLX, services only publish/consume existing resources without altering queue arguments. Hardcoded (`x-arguments`) declarations can trigger `PRECONDITION_FAILED` if a queue of the same name already exists with different attributes. RabbitMQ supports configuring dead-lettering via policies, and centralized policy management is usually easier to evolve than hardcoded `x-dead-letter-exchange`; if both a policy and an explicit x-argument exist, the client argument generally takes precedence.

**Note on durability:** a `durable` queue does not automatically make all messages durable. Publishers must consider `deliveryMode=PERSISTENT`, publisher confirms, and broker availability. Dead-lettering also carries specific guarantee limits; do not assume a DLX always transfers data successfully when the target queue, permissions, or cluster suffers an outage.

## 6. Configuring Bounded Retries for `@RabbitListener`

Spring Rabbit lets you attach `RetryOperationsInterceptor` to the listener container's advice chain. When a handler raises a transient business error, the interceptor retries within **the same delivery processing flow**. Once the cap is exceeded, `RejectAndDontRequeueRecoverer` tells the container to reject without requeue.

Create `src/main/java/example/reliability/RetryListenerConfiguration.java`:

```java
package example.reliability;

import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RetryListenerConfiguration {

    @Bean("boundedRetryContainerFactory")
    public SimpleRabbitListenerContainerFactory boundedRetryContainerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        // Preserve Boot-configured properties: ack mode, prefetch,
        // concurrency, converter, and other container settings.
        configurer.configure(factory, connectionFactory);

        factory.setAdviceChain(
                RetryInterceptorBuilder.stateless()
                        .maxAttempts(3)
                        .backOffOptions(500L, 2.0, 2_000L)
                        .recoverer(new RejectAndDontRequeueRecoverer())
                        .build()
        );

        return factory;
    }
}
```

`ConnectionFactory` here is Spring's `org.springframework.amqp.rabbit.connection.ConnectionFactory`, not the native `com.rabbitmq.client.ConnectionFactory`. `SimpleRabbitListenerContainerFactoryConfigurer` applies Spring Boot's `spring.rabbitmq.listener.simple.*` settings onto the custom factory.

Parameter meanings:

| Setting | Demo Value | Meaning |
| --- | --- | --- |
| `stateless()` | Enabled | Retries occur while the interceptor still holds the same delivery; does not persist retry state across broker redeliveries. |
| `maxAttempts(3)` | 3 | **Initial invocation + up to 2 retries**, not 3 additional retries. |
| `backOffOptions(500, 2.0, 2000)` | Milliseconds | Retry pause doubles with a 2-second cap; for three attempts, typical waits are 500 ms then 1,000 ms. |
| `RejectAndDontRequeueRecoverer` | Enabled | Once retries exhaust, triggers reject without requeue so the source queue dead-letters per RabbitMQ config. |

**Limitation:** in-process retries keep a consumer thread busy during processing and backoff waits; many failing messages arriving concurrently can starve capacity for healthy messages. For delays spanning minutes or hours, consider delayed retry via queues or schedulers with a **finite retry budget**, rather than sleeping threads for long durations.

### Why Not Choose `ImmediateRequeueMessageRecoverer` Here?

`ImmediateRequeueMessageRecoverer` or throwing `ImmediateRequeueAmqpException` expresses intent to return the message to the source queue. Without an added broker-side redelivery limit, permanently failing messages can cycle endlessly. This lesson uses a **terminal dead-letter** after internal retries so there is an observable stopping point.

## 7. Minimal Listener and Publisher for Testing

### 7.1. Listener Throwing Exceptions for Spring Retry

Create `src/main/java/example/reliability/OrderConsumer.java`:

```java
package example.reliability;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumer {

    @RabbitListener(
            queues = LocalRetryTopology.MAIN_QUEUE,
            containerFactory = "boundedRetryContainerFactory"
    )
    public void consume(String payload) {
        System.out.println("Processing delivery: " + payload);

        // Strictly to simulate a poison message in a test environment.
        if (payload.startsWith("fail:")) {
            throw new IllegalStateException("Simulated inventory failure");
        }

        System.out.println("Processed successfully: " + payload);
    }
}
```

If the payload is `ok:order-101`, the listener returns normally: the container ACKs and the message does not enter the DLQ. With `fail:order-102`, the handler throws on all three attempts. After the final retry, the recoverer rejects without requeue; the broker dead-letters that delivery to `orders.failed.q` if the topology is valid.

**Never catch exceptions just to log and return:** under `acknowledge-mode: auto`, swallowing an error and returning normally can cause the message to be acked even though business work did not finish. If handling errors inside the listener, return only when a valid business outcome was achieved or an alternative fallback succeeded reliably.

### 7.2. Test Publisher

Create `src/main/java/example/reliability/OrderPublisher.java`:

```java
package example.reliability;

import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String eventId, String payload) {
        rabbitTemplate.convertAndSend(
                LocalRetryTopology.MAIN_EXCHANGE,
                LocalRetryTopology.MAIN_KEY,
                payload,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                }
        );
    }
}
```

`eventId` is the business event identifier supporting logging and idempotency. This snippet does not yet implement publisher confirms or a transactional outbox; `convertAndSend()` succeeding **does not confirm consumer processing** nor provide exactly-once delivery. In production, pair it with publisher confirms and appropriate durable event persistence.

### 7.3. Spring Boot Entry Point

Create `src/main/java/example/reliability/RetryDlqApplication.java`:

```java
package example.reliability;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class RetryDlqApplication {
    public static void main(String[] args) {
        SpringApplication.run(RetryDlqApplication.class, args);
    }
}
```

When testing locally, set `SPRING_PROFILES_ACTIVE=local`, configure credentials/vhost, and call `OrderPublisher.publish("evt-101", "ok:order-101")` and `OrderPublisher.publish("evt-102", "fail:order-102")` from an integration test or dev-only endpoint. Do not automatically emit dummy messages on every service startup.

### 7.4. Expected Runtime Behavior

For a successful message, logs normally show one `Processed successfully` line. For the intentionally failing message, you will see three `Processing delivery: fail:order-102` lines (matching three attempts), after which the message appears in **`orders.failed.q`** with broker-added dead-letter metadata. Do not rely on strict log ordering under multiple consumers, and do not assume internal retries represent three new broker deliveries.

Inspect `orders.created.q` and `orders.failed.q` in the RabbitMQ Management UI under the proper vhost: once settled, the failed message is gone from the source queue and stored in the DLQ; counts may differ if another consumer reads the DLQ or you sent extra messages. **No automatic DLQ consumer is configured** in this example so messages needing investigation are not accidentally deleted.

## 8. Breaking Loops in Both Spring and RabbitMQ

Loops can arise at multiple layers. Inspect the complete path, not just `maxAttempts`.

### 8.1. In-Process Retries Must Be Bounded

A `RetryOperationsInterceptor` with finite max attempts stops once the handler repeatedly throws. Yet if the exhausted interceptor throws in a way that makes the container send **`requeue=true`**, the broker issues a new delivery and starts back at attempt one. Thus **`maxAttempts=3` can still loop infinitely across deliveries**.

Hence the terminal boundary must be **reject/nack with `requeue=false`**, or an external retry mechanism with an enforced budget. In our example, `RejectAndDontRequeueRecoverer` and the defensive `default-requeue-rejected=false` setting prevent automatic requeueing of ordinary exceptions.

### 8.2. The DLQ Is a Terminal Destination—Do Not Loop Back to the Main Queue

A dangerous loop-prone setup:

```text
main queue --reject--> DLX --> DLQ --TTL expires--> main exchange --> main queue
```

If the message still carries a permanent error and lacks a reliably enforced attempt budget, it can cycle endlessly. TTL only delays the loop; **TTL does not bound iteration counts**. Never configure the example's DLQ to dead-letter back into the main queue automatically.

For retries longer than a few seconds, design **dedicated retry queues** or a scheduler, enforcing fixed tiers or a retry budget checked/persisted before every forward. For example, allow only `main -> retry-1 -> retry-2 -> terminal-DLQ`, with no route from `terminal-DLQ` back to `main`. With app-managed republishing, separate logical `eventId` from attempt ID, update attempt counts prior to resending, and protect with idempotency.

### 8.3. `x-death` and `redelivered` Are Not Spring Retry Counts

RabbitMQ can add the `x-death` header when dead-lettering a message, recording queue, reason, and dead-letter count; exact encoding, ordering, and fields can depend on broker version. `x-death` does not increment on each Spring Retry handler call **within the same delivery**. Nor is the `redelivered` flag a reliable attempt counter.

Therefore, never treat `x-death.count == maxAttempts` as the number of Spring Retries executed. When designing cross-broker retries, manage the retry budget at an appropriate control tier rather than relying solely on headers carried on the message. Headers can be altered or dropped across republishes; a message lacking `x-death` is not guaranteed never to have been processed.

### 8.4. DLQ Consumers Must Not Create a New Loop

A consumer reading the DLQ that blindly republishes every received message back to the main exchange defeats the terminal stop we just built. If the DLQ `@RabbitListener` uses AUTO ack while the redrive tool returns immediately after submitting an async task, the message can be deleted before replay is actually confirmed.

Treat redrive as a **controlled administrative/recovery operation**: record the failure reason, fix the root cause or filter poison messages, limit replay counts, confirm publishing to the target exchange, and ACK the DLQ copy only once business conditions are satisfied. For any message that can be replayed, the primary consumer must be idempotent.

### 8.5. Avoid Unintended Stacking of Multiple Retry Mechanisms

In Spring, retries can exist at several layers: container Spring Retry interceptor, `@Retryable` on services, HTTP/database client retries, republish jobs, and broker requeues. If each layer retries three times, total calls to downstream dependencies can multiply across layers (e.g., 3 × 3 = 9, excluding broker redeliveries).

Pick **one unified retry budget matching business needs**, knowing which layer holds threads/deliveries, which creates new messages, and where the stopping point lies. Retries with proper backoff and jitter prevent all consumers from slamming a recovering dependency simultaneously.

## 9. When to Retry vs. When to Reject Immediately

Not every exception merits retrying. Retrying invalid JSON merely wastes resources, whereas transient database or API errors often clear after a brief pause.

| Error Type | Examples | Generally Sensible Handling |
| --- | --- | --- |
| **Transient** | Database timeout, brief network glitch, downstream overload notice. | Several retries with backoff, then DLQ or bounded delayed retry. |
| **Permanent data error** | Bad schema, missing required fields, invalid identifiers. | Reject without requeue and route to DLQ/quarantine for inspection; avoid wasteful retries. |
| **Failure after partial execution** | Database commit succeeded, error before ack. | Clear idempotency and transaction boundaries; redelivery can still occur. |
| **Broker / topology unavailable** | Unbound DLX, changed queue arguments, missing permissions. | Fix configuration and broker; do not blindly raise `maxAttempts`. |

The `RetryInterceptorBuilder.stateless()` example above retries exceptions thrown from the listener under the default policy. When business workflows encounter mixed error types, configure exception classification in the retry policy or isolate permanent errors; account for Spring listener wrapper exceptions. Do not assume merely throwing `AmqpRejectAndDontRequeueException` from a business method bypasses every outer retry layer.

**Note on conversion errors:** malformed JSON can fail inside the converter before the `@RabbitListener` method executes. Spring Rabbit's `ConditionalRejectingErrorHandler` classifies certain fatal errors to reject without requeue; exact behavior depends on version and configuration. Test data errors and business errors separately rather than inferring all exception paths from one test case.

## 10. Acknowledgement and Data Consistency When Writing

Retry + DLX mainly decides **where a message goes when the handler fails**; it does not guarantee exactly-once business execution. Consider these cases:

| Failure Timing | What Can Happen | Design Requirement |
| --- | --- | --- |
| Handler fails before DB write | Spring retries within the same delivery. | Distinguish transient vs. permanent errors; pick appropriate backoff. |
| Partial DB write before handler throws | Retries may repeat partially completed work. | Transactions, outbox, and idempotency. |
| DB commits, connection drops before ack | Broker can redeliver even though business work finished. | Check whether `eventId` was already processed; avoid deducting inventory twice. |
| Retries exhaust, DLX/DLQ broken or unbound | Message may fail to land in DLQ as expected. | Monitor DLX, verify config/permissions, check dead-letter guarantees per queue type. |
| Operator redrives DLQ to main queue | Creates a new delivery of the same logical event. | Cap redrives and preserve logical event ID for deduplication. |

For a Spring app using `acknowledge-mode: auto`, so the container ACKs after DB writes succeed, the handler should complete synchronously within the proper transaction boundary. Never ACK immediately after submitting work to a background executor without durable handoff guarantees.

When consistency across a database and RabbitMQ publisher is required, the **transactional outbox** pattern paired with publisher confirms is typically helpful. For consumer deduplication, record processed-event IDs or use conditional updates/unique constraints in the same business transaction. These complement retries and DLQs; raising retry counts cannot replace them.

## 11. Testing to Prove No Infinite Loops Remain

In an isolated local/test setup, execute these cases:

| Case | Action | Expectation |
| --- | --- | --- |
| **T1 — Success** | Publish `ok:order-101`. | Listener runs once normally; container ACKs; nothing enters DLQ. |
| **T2 — Poison message** | Publish `fail:order-102`. | Handler runs at most three attempts in the same delivery; then rejects without requeue; DLQ receives one message if DLX route is valid. |
| **T3 — Consumer restart** | After T2, restart the application. | Message stays in DLQ; does not jump back to main queue on consumer restart. |
| **T4 — Wrong DLX/binding** | On a test vhost, deliberately misconfigure dead-letter routing. | Observe message missing from DLQ; check logs/metrics instead of assuming DLX always saves messages. |
| **T5 — Conversion error** | Send wrong payload type to a DTO-converting listener in a dedicated test. | Observe error handler; do not assume the business handler runs three times. |
| **T6 — Slow downstream simulation** | Increase simulated latency and error volume. | Monitor busy threads, `unacked`, `ready`, and DLQ depth; confirm resources do not exhaust. |
| **T7 — Manual redrive** | Only after fixing root cause, replay one DLQ message via a controlled tool. | No infinite replay; stable ID retained and consumer is idempotent. |

### Metrics to Monitor

- **Listener:** total deliveries, handler invocations, retry counts, exception types, backoff durations, final success/failure.
- **Broker:** `messages_ready` and `messages_unacknowledged` on main queue; DLQ message count and age; consumer count and delivery rate.
- **Redrive workflow:** pending review count, replayed count, continued failures, and retry budget breaches.
- **Business tier:** database/API latency, transient errors, replayed or deduplicated event counts.

Correlate logs by `eventId`/`messageId`, routing key, and timestamp; avoid printing passwords, URIs with secrets, or full sensitive payloads. A steadily growing DLQ signals a root cause requiring resolution, not an invitation to blindly auto-replay everything.

## 12. Common Configuration Pitfalls

| Symptom | Common Cause | What to Check |
| --- | --- | --- |
| Failed message redelivered forever, never enters DLQ | Recoverer requeues, `defaultRequeueRejected=true`, missing terminal reject, or consumer/redrive loop. | Final exception, advice chain, and routing paths. |
| `maxAttempts=3` yet total executions are much higher | Broker redeliveries or stacked retry layers. | Separate handler attempts from broker deliveries; audit `@Retryable`/interceptors/republishes. |
| DLQ empty despite listener rejects | Missing DLX, unbound DLX, wrong vhost/permissions, or dead-lettered elsewhere. | `x-dead-letter-exchange`, routing key, queue bindings, and broker logs. |
| Message "lost" after failure | Handler swallowed exception and returned; no DLX configured; dead-letter publish failed. | ACK/NACK behavior, DLX, broker errors, and error handling code. |
| `PRECONDITION_FAILED` on startup | Queue already exists with different DLX/arguments. | Compare queue arguments/policies; plan migration instead of blind redeclaration. |
| Consumer hangs/slows during downstream outage | Internal backoff occupies threads; poor prefetch/concurrency. | Measure latency, thread usage, and `unacked`; shorten in-process retries, use budgeted delayed retries if needed. |
| DLQ reprocessed and repeats failure | DLQ consumer auto-republishes or TTL queue loops back to main. | Remove circular routes or add finite retry budgets and separate redrive workflows. |

## 13. Self-Assessment Questions and Exercises

1. Why can setting `maxAttempts(3)` still cause infinite processing if the final error makes the container requeue to the broker?
2. With `maxAttempts(3)`, how many times does the listener run for one delivery? Does `x-death` increment three times?
3. What does `RejectAndDontRequeueRecoverer` do, and what RabbitMQ topology must exist for the message to enter the DLQ?
4. Why is a DLQ with TTL dead-lettering back to the main queue risky without a loop counter?
5. Why is Spring's `AcknowledgeMode.AUTO` not synonymous with the broker auto-acking immediately on delivery?
6. Must a schema-invalid JSON message necessarily pass through three `@RabbitListener` invocations? What handles errors before the method?
7. If a business handler commits the DB and loses the connection before ACK, can retries and DLQ prevent duplicate processing? Which mechanism is required?
8. When a 30-minute retry delay is needed, what alternative should be considered instead of keeping a consumer thread sleeping in Spring Retry?

**Extended exercise:** design a system where transient failures undergo short consumer retries, prolonged failures land in a terminal DLQ, and an operator redrive tool replays them. Specify the total retry budget, wait times, replay ownership, logical event ID, where publisher confirms are checked, and how duplicates are prevented.

**Completion criteria:** Configure Spring Retry with **finite max attempts**, attach a recoverer to reject with **`requeue=false`**, declare and observe main queue → DLX → terminal DLQ, prove a poison message halts after the expected attempts, and distinguish application retries from broker redeliveries. This provides the basis for building reliable RabbitMQ consumers in Spring AMQP without creating infinite retry loops.
