# Monitoring Confirm NACK, Return, Retry, and Dead-Lettering

> **Chapter:** Observability  
> **Module:** SPRING_AMQP — integrating RabbitMQ with Spring AMQP via `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings; operating acknowledgements, retries, dead-lettering, transactions, and observability for reliable asynchronous processing.
>
> **Scope:** RabbitMQ **AMQP 0-9-1** with Spring Boot 3.x / Spring AMQP 3.x. This lesson separates signals from **producer**, **consumer**, and **broker** to design metrics, logs, traces, alerts, and reconciliation strategies. For Spring Boot 4.x / Spring AMQP 4.x, check version-specific property names and APIs.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the exact meanings of **publisher confirm ACK/NACK**, **publisher return**, **consumer `basic.ack`/`basic.nack`**, retries, and dead-lettering.
2. Distinguish **broker-confirmed publish**, **routed message**, **successful consumer processing**, and **committed business state**.
3. Configure `RabbitTemplate` with correlated publisher confirms, mandatory returns, and `CorrelationData` to measure **publish outcomes per event**.
4. Instrument `@RabbitListener` with metrics/traces; track retry counts, retry exhaustion, latency, duplicate deliveries, and handler errors.
5. Read `x-death`, identify dead-letter causes, and measure DLQ backlog/age without mistaking it for a counter of all retries.
6. Design dashboards, alerts, and runbooks for **confirm NACKs, unroutable returns, timeouts, retry storms, and growing DLQs**.
7. Run fault-injection tests proving each signal fires properly and avoiding premature "success" markers.

### Lesson Context

An Order service emits `OrderCreated` via `RabbitTemplate` to direct exchange `orders.events.x` with routing key `order.created`. A Projection service uses `@RabbitListener` to read `orders.created.q` and update its database. Failed messages are dead-lettered to `orders.created.dlq`.

When a dashboard reports "send success 100%", some orders still lack data in Projection. The cause might be a **publisher return**, a producer counting only `send()` calls, consumer failures after a few retries, or messages landing in the DLQ. Finding out requires measuring **multiple independent stages** instead of a single `success` flag.

## 2. Same Words ACK/NACK, Two Opposite Directions

| Signal | Who sends to whom? | What question does it answer? | What does it NOT prove? |
|---|---|---|---|
| **Publisher confirm ACK** | RabbitMQ → producer, on publisher channel | Broker handled the publish under applicable exchange/queue rules | Does not prove the message routed to the **expected queue** without checking returns; does not prove consumer ran |
| **Publisher confirm NACK** | RabbitMQ → producer | Broker declined responsibility for one or more publishes | Does not reveal full business state on consumer/DB |
| **`basic.return`** | RabbitMQ → producer when `mandatory=true` | Message could not route to a matching queue (and was not handled via an eligible alternate route) | Does not mean publisher confirm will be a NACK |
| **Consumer `basic.ack`** | Consumer → RabbitMQ | Consumer confirms delivery completed its broker-side responsibility | Not a publisher confirm ACK; does not make DB and broker commit atomically |
| **Consumer `basic.nack`/`basic.reject`** | Consumer → RabbitMQ | Delivery rejected; may be requeued or dead-lettered | Not a publisher confirm NACK |
| **Retry in listener** | Spring Retry → handler callback | App retries processing the same delivery within one retry flow | Not a new broker requeue/dead-letter cycle |
| **Dead-letter** | Broker → dead-letter exchange | Message left source queue due to reject/expiration/limit policy | Does not guarantee the target queue persisted it safely in every config |

**Early takeaway:** "confirm ACK", "not returned", and "consumer ACK" are **three separate verification pillars**, before even counting the business transaction commit.

### 2.1. A Common Misconception: Return Before Confirm ACK

When publishing with mandatory routing (`mandatory=true`) to an **existing** exchange that has no matching queue binding:

```mermaid
sequenceDiagram
    participant P as RabbitTemplate / Producer
    participant X as RabbitMQ Exchange
    participant Q as Queue
    P->>X: basic.publish(mandatory=true, eventId=E42)
    X--xQ: No matching binding
    X-->>P: basic.return(replyText=NO_ROUTE)
    X-->>P: Publisher confirm basic.ack
    Note over P: return=true; confirm ACK=true
    Note over P: Publish did not enter target queue
```

RabbitMQ can send a **confirm ACK after the return** because the broker determined the message is unroutable and handled it according to protocol. Therefore:

- **Wrong:** "`ack=true`, so the order was definitely received by a worker."
- **Right:** "Broker ACKed the publish, yet the message was returned; routing failed. Fix the exchange/binding/routing key."

With Spring AMQP correlated confirms + returns, `CorrelationData.getReturned()` is populated **before the confirm future completes**. Thus you can inspect both when handling `getFuture()`.

### 2.2. Publisher NACK Is Rarer Than Return

Broker-generated publisher `basic.nack` is typically reserved for internal broker errors where the broker cannot take responsibility for a publish. It is **not** used to report an unroutable message. Additionally, Spring may synthesize a NACK result when the channel/connection closes while confirms are still outstanding, with `reason` describing the framework-side cause. **`reason` can be null** on some broker-generated NACKs.

Do not rely on "zero NACKs" as the sole metric of publish health. Most routing failures must be caught via returns; connection drops can leave outcomes in an **UNKNOWN** state.

### 2.3. Signals Across Two Paths

```mermaid
flowchart TD
    P["Producer: RabbitTemplate.send"]
    P --> PUB{"Publisher result"}
    PUB -->|ACK + no return| ROUTED["Broker handled publish"]
    PUB -->|ACK + return| NR["Unroutable: fix routing"]
    PUB -->|NACK| NK["Publish not confirmed"]
    PUB -->|Timeout / disconnect| UN["UNKNOWN: reconcile eventId"]
    ROUTED --> Q["Work Queue"]
    Q --> C["@RabbitListener"]
    C -->|Handler + DB commit OK| A["Consumer ACK"]
    C -->|Transient error| R["Bounded retry / backoff"]
    R -->|Success| A
    R -->|Retries exhausted| X["Reject requeue=false"]
    X --> D["DLX -> DLQ"]
    D --> OPS["Triage / fix / controlled replay"]
```

This diagram is a logical model, not an end-to-end atomic promise. In particular, losing confirmation after the broker already accepted the message can produce duplicates on producer retry; losing a consumer ACK after DB commit can trigger redelivery.

## 3. Designing a "Signal Ledger" by `eventId`

Every business flow needs at least two groups of IDs:

| Field | Definition | Stable across retry/replay? | Use as metric label? |
|---|---|---|---|
| `eventId` | Unique business ID of the event | **Yes**; keep identical when replaying the same event | **No**: very high cardinality |
| `aggregateId`/`orderId` | Order/entity affected by the event | **Yes** | Not in general metrics |
| `publishAttemptId` | ID of a single publish attempt | **No**, regenerated per attempt | No |
| `CorrelationData.id` | ID Spring uses to match confirms to publishes | Unique per in-flight publish attempt | No |
| `traceId`/`spanId` | Relationship across operations in a distributed trace | Follows trace context | Do not use as metric labels |
| `exchange`, `routingKey` | Target exchange and routing key | Per route | Possible if values are strictly bounded |
| `queue`, `listenerId` | Consuming queue and handler | Per config | Possible if cardinality is bounded |
| `deliveryTag` | Delivery ID **within the current channel** | **No**; changes on redelivery | No |
| `retryAttempt`/`retry_count` | Processing attempt per application policy | Per policy; clarify source | Prefer numeric buckets/histograms, not arbitrary labels |

Never rely solely on `messageId` or `deliveryTag` as the source of truth for business idempotency unless producers guarantee stable IDs. Put `eventId` in the payload/header and enforce a unique key in the consumer database.

### 3.1. State Sequence to Record

```text
event_created
  -> publish_attempt_started
  -> publish_sent (send call did not throw)
  -> publish_confirm_ack / publish_confirm_nack / publish_returned
  -> [or publish_outcome_unknown: timeout, connection lost]
  -> listener_delivery
  -> listener_attempt_failed / listener_attempt_succeeded
  -> retry_exhausted / dead_lettered / business_committed
  -> consumer_ack
```

This is an **event audit/log model**, not a claim that states are always linear. A return and confirm ACK can happen for **the same publish attempt**; retry attempts and dead-lettering can span multiple stages; one event can have multiple publish attempts.

### 3.2. Cardinality Rules

In metrics, keep low-cardinality labels: `app`, `result`, `exchange`, `queue`, `listener_id`, and normalized `exception_family`. In structured logs/traces, record `eventId`, `correlationId`, `orderId`, and redacted stack traces. Never put raw payloads, verbatim exception messages, request IDs, or arbitrary user-supplied routing keys into metric labels.

## 4. Spring Boot Configuration: Real Confirms and Returns

Spring Boot 3.x application example using RabbitMQ AMQP 0-9-1:

```xml
<!-- pom.xml: Spring Boot manages versions via its BOM -->
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.retry</groupId>
        <artifactId>spring-retry</artifactId>
    </dependency>
</dependencies>
```

```yaml
# application.yml — sample configuration for the hands-on lab
spring:
  application:
    name: order-service
  rabbitmq:
    host: localhost
    port: 5672
    username: order_app
    password: "<from-secret-store>"
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        concurrency: 2
        prefetch: 10
        default-requeue-rejected: false

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  metrics:
    tags:
      application: order-service
```

Meaning:

- `publisher-confirm-type=correlated` enables publisher ACK/NACK results tied to `CorrelationData`.
- `publisher-returns=true` enables `basic.return` callbacks on the connection factory.
- `template.mandatory=true` instructs the broker to return unroutable messages (instead of silently dropping them as non-mandatory publishes).
- `default-requeue-rejected=false` prevents listener exceptions from creating a hot requeue loop by default; **you must configure a DLX/DLQ** if rejected messages must be retained.
- Actuator/Prometheus exposes app metrics; protect endpoints with authentication and network controls rather than exposing internal metadata publicly.

Never set `channelTransacted=true` on a publisher channel while also expecting publisher confirms: RabbitMQ **does not support confirm mode and transactional mode on the same channel**. If using BE1PC with AMQP channel transactions, commit observability differs from publisher confirms.

## 5. Topology for Work Queue and DLQ

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

final class OrderRoutes {
    static final String EXCHANGE = "orders.events.x";
    static final String WORK = "orders.created.q";
    static final String KEY = "order.created";
    static final String DLX = "orders.dead.x";
    static final String DLQ = "orders.created.dlq";
    static final String DEAD_KEY = "created.failed";
    private OrderRoutes() {}
}

@Configuration
public class OrderTopology {
    @Bean
    Declarables orderDeclarations() {
        DirectExchange workX =
            new DirectExchange(OrderRoutes.EXCHANGE, true, false);
        DirectExchange deadX =
            new DirectExchange(OrderRoutes.DLX, true, false);

        Queue work = QueueBuilder.durable(OrderRoutes.WORK)
            .deadLetterExchange(OrderRoutes.DLX)
            .deadLetterRoutingKey(OrderRoutes.DEAD_KEY)
            .build();
        Queue dead = QueueBuilder.durable(OrderRoutes.DLQ).build();

        return new Declarables(
            workX, deadX, work, dead,
            BindingBuilder.bind(work).to(workX).with(OrderRoutes.KEY),
            BindingBuilder.bind(dead).to(deadX).with(OrderRoutes.DEAD_KEY)
        );
    }
}
```

In production, RabbitMQ **policies** are often more convenient than hardcoding `x-dead-letter-exchange` so configuration can change without redeclaring existing queues with new arguments. This example is illustrative; queues/exchanges must exist on the right vhost with proper `configure`/`write`/`read` permissions.

**Important:** DLX is itself an internal broker publish. Dead-lettering **can fail** if the destination exchange/binding/queue is unavailable. By default RabbitMQ dead-letters **without internal publisher confirms**; quorum queues offer **at-least-once dead-lettering** under appropriate configuration. Never assume "rejected means safely stored in the DLQ".

## 6. Tracking Publisher Outcomes Per Send

### 6.1. Choosing Callbacks or `CorrelationData` Futures

Spring's `RabbitTemplate` provides:

- `setConfirmCallback((correlationData, ack, cause) -> ...)` for publisher confirms.
- `setReturnsCallback(returned -> ...)` for returned messages.
- `CorrelationData.getFuture()` and `CorrelationData.getReturned()` to track individual publish attempts.

Each `RabbitTemplate` supports only **one confirm callback** and **one returns callback**. Never have multiple beans overwrite callbacks on the same template. For per-event measurement pipelines, the example below uses **`CorrelationData` futures**, avoiding confusion between aggregate callbacks and single-attempt tracking.

### 6.2. Publisher with Metrics and Structured Logs

```java
import io.micrometer.core.instrument.MeterRegistry;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ObservableOrderPublisher {
    private static final Logger log =
        LoggerFactory.getLogger(ObservableOrderPublisher.class);

    private final RabbitTemplate rabbit;
    private final MeterRegistry metrics;

    public ObservableOrderPublisher(
        RabbitTemplate rabbit,
        MeterRegistry metrics
    ) {
        this.rabbit = rabbit;
        this.metrics = metrics;
    }

    public void publish(String eventId, String json) {
        MessageProperties properties = new MessageProperties();
        properties.setMessageId(eventId);
        properties.setHeader("event-id", eventId);
        properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        Message message = new Message(
            json.getBytes(StandardCharsets.UTF_8), properties
        );

        // Separate correlationId per publish attempt.
        String attemptId = UUID.randomUUID().toString();
        CorrelationData correlation = new CorrelationData(attemptId);
        long start = System.nanoTime();
        metrics.counter("app.rabbit.publish.attempt").increment();

        try {
            rabbit.send(
                OrderRoutes.EXCHANGE,
                OrderRoutes.KEY,
                message,
                correlation
            );
        } catch (AmqpException sendError) {
            // Synchronous failure: does not guarantee the broker did not receive it.
            metrics.counter("app.rabbit.publish.send_error").increment();
            log.error(
                "rabbit.publish.send_error eventId={} attemptId={}",
                eventId, attemptId, sendError
            );
            throw sendError;
        }

        correlation.getFuture()
            .orTimeout(15, TimeUnit.SECONDS)
            .whenComplete((confirm, failure) -> {
                final String outcome;
                if (failure != null) {
                    // Timeout / connection failure: outcome may be UNKNOWN.
                    outcome = "unknown";
                } else if (!confirm.isAck()) {
                    outcome = "nack";
                } else if (correlation.getReturned() != null) {
                    // Broker may both ACK and return NO_ROUTE.
                    outcome = "returned";
                } else {
                    outcome = "ack_no_return";
                }

                metrics.counter(
                    "app.rabbit.publish.result", "outcome", outcome
                ).increment();
                metrics.timer(
                    "app.rabbit.publish.confirm.latency",
                    "outcome", outcome
                ).record(
                    System.nanoTime() - start, TimeUnit.NANOSECONDS
                );

                if (correlation.getReturned() != null) {
                    log.warn(
                        "rabbit.publish.return eventId={} attemptId={} " +
                        "replyCode={} replyText={}",
                        eventId,
                        attemptId,
                        correlation.getReturned().getReplyCode(),
                        correlation.getReturned().getReplyText()
                    );
                }
                log.info(
                    "rabbit.publish.result eventId={} attemptId={} outcome={}",
                    eventId, attemptId, outcome
                );
            });
    }
}
```

**How to read the outcomes:** `ack_no_return` means the broker confirmed the publish and no return was recorded on this attempt under the configured mode. It does **not** prove Projection processed it. `returned` means the message could not be routed as expected even though the broker may have confirm-ACKed. `nack` means broker/framework did not confirm success. `unknown` means the callback timed out or errored, leaving the outcome uncertain.

**Production note:** `CompletableFuture.orTimeout` completes the future exceptionally on expiry; a late-arriving broker confirm should not "flip" a business event from UNKNOWN to ACK by mutating old metrics. Keep a pending audit/table if late outcomes must be reconciled; never retry blindly. If an instance crashes before the callback fires, metrics miss the outcome: **pending state must live in durable storage** when zero event loss is required (e.g., transactional outbox).

### 6.3. `CorrelationData` and Returned Headers

When using publisher returns, `CorrelationData` must carry a unique ID per in-flight attempt so Spring can attach the returned message accurately. RabbitMQ sends `basic.return` **before** the publisher confirm when a mandatory message is unroutable, and Spring guarantees the returned field is populated before the confirm future completes in correlated mode.

A global `RabbitTemplate.ReturnsCallback` can count total returns across the template; however, to attribute a return to an **`eventId`**, extract properties/headers from the returned message or inspect `CorrelationData.getReturned()`. Avoid logging raw payloads if they contain PII, tokens, or financial data.

### 6.4. If You Need a Template-Wide Callback

```java
// Attach ONCE to a managed RabbitTemplate; API illustration:
rabbitTemplate.setConfirmCallback((correlation, ack, cause) -> {
    if (!ack) {
        log.warn("Publisher NACK corrId={} cause={}",
            correlation == null ? "<none>" : correlation.getId(),
            cause);
    }
});

rabbitTemplate.setReturnsCallback(returned -> {
    log.warn("Unroutable exchange={} routingKey={} code={}",
        returned.getExchange(),
        returned.getRoutingKey(),
        returned.getReplyCode());
});
```

This is an **illustrative snippet embedded in a configuration bean**, assuming `rabbitTemplate` and `log` exist. Do not simultaneously use this to re-count **the same** publisher outcome already counted by the future in Section 6.2, or dashboards will double-count. Pick one canonical counting source and assign a single owner for template-wide callbacks.

## 7. Observing `@RabbitListener` and Retries

Each **delivery** can trigger multiple **handler attempts**, especially when Spring Retry retries in-process. Counting every `@RabbitListener` invocation as a broker redelivery is wrong.

### 7.1. Three Levels to Measure

| Level | Measurement point | Meaning |
|---|---|---|
| Broker delivery | RabbitMQ delivers message to consumer | One actual delivery; `redelivered` indicates broker-side redelivery |
| Handler attempt | App executes listener body | May run multiple times per delivery when using stateless retry |
| Business commit | DB transaction or side effect succeeds | Actual outcome; should have business audit and idempotency |

Therefore, dashboards need distinct metrics: `delivery.redelivered`, `listener.attempt.failure`, `retry.exhausted`, `business.commit.success`, and `duplicate.suppressed`.

### 7.2. Container with Bounded Retry and DLQ

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.support.AmqpRejectAndDontRequeueException;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ObservedListenerConfig {
    private static final Logger log =
        LoggerFactory.getLogger(ObservedListenerConfig.class);

    @Bean("observedListenerFactory")
    SimpleRabbitListenerContainerFactory observedListenerFactory(
        ConnectionFactory connectionFactory,
        MeterRegistry metrics
    ) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setPrefetchCount(10);
        factory.setDefaultRequeueRejected(false);
        factory.setObservationEnabled(true);

        factory.setAdviceChain(
            RetryInterceptorBuilder.stateless()
                .maxRetries(2)
                .backOffOptions(250, 2.0, 2_000)
                .recoverer((message, cause) -> {
                    metrics.counter(
                        "app.rabbit.retry.exhausted",
                        "queue", OrderRoutes.WORK
                    ).increment();
                    log.warn(
                        "rabbit.retry.exhausted messageId={}",
                        message.getMessageProperties().getMessageId(),
                        cause
                    );
                    throw new AmqpRejectAndDontRequeueException(
                        "Retry budget exhausted", cause
                    );
                })
                .build()
        );
        return factory;
    }
}
```

In this example, **stateless** retries run inside listener advice with bounded backoff. `maxRetries(2)` expresses **two retries** per the retry builder alongside the initial attempt; verify the exact count via tests and handler attempt metrics when upgrading versions. When the recoverer throws `AmqpRejectAndDontRequeueException`, the container rejects without requeue so the broker dead-letters it if DLX/bindings are configured.

**What to avoid:** the default recoverer or a recoverer that returns normally treats the message as handled so the container ACKs it, **without sending it to the DLQ**. When using `RepublishMessageRecoverer`, the **application republishes** the message to another exchange; that does not create broker `x-death` by default. When error republishing must be confirmed by the broker, consider `RepublishMessageRecovererWithConfirms` and test routes/returns.

With an outer DB transaction whose rollback must go back through the broker, **stateful retry** may fit better than stateless; never copy this sample configuration into critical transactional workflows without verifying semantics. For async listeners (`CompletableFuture`, Kotlin `suspend`), verify advice/ACK lifecycle in your version and do not expect synchronous retry to catch errors occurring after callback return.

### 7.3. Handler Measuring Attempts and Business Outcomes

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ObservedOrderListener {
    private final ProjectionService service;
    private final MeterRegistry metrics;

    public ObservedOrderListener(
        ProjectionService service,
        MeterRegistry metrics
    ) {
        this.service = service;
        this.metrics = metrics;
    }

    @RabbitListener(
        id = "orders-created-listener",
        queues = OrderRoutes.WORK,
        containerFactory = "observedListenerFactory"
    )
    public void onMessage(Message raw) {
        metrics.counter(
            "app.rabbit.listener.attempt",
            "queue", OrderRoutes.WORK
        ).increment();

        boolean redelivered =
            raw.getMessageProperties().isRedelivered();
        if (redelivered) {
            // Counts per delivery if method-level retry advice is not used;
            // in this example the callback may run multiple times for one delivery.
            // Thus the metric is named attempt.redelivered, not delivery count.
            metrics.counter(
                "app.rabbit.listener.attempt.redelivered",
                "queue", OrderRoutes.WORK
            ).increment();
        }

        try {
            service.applyIdempotently(raw);
            metrics.counter(
                "app.rabbit.listener.attempt.result",
                "outcome", "success"
            ).increment();
        } catch (RuntimeException ex) {
            metrics.counter(
                "app.rabbit.listener.attempt.result",
                "outcome", "failed"
            ).increment();
            throw ex; // Let advice/container decide retry/reject.
        }
    }
}
```

`ProjectionService` is a business service you implement separately; it must return normally only after required transactions commit. If an `eventId` was already applied earlier, it must skip duplicate side effects and return per idempotency policy. HTTP/DB side effects outside the transaction must be managed explicitly.

**Subtlety:** When retry advice re-invokes the same listener method, `attempt.redelivered` counts **attempts on a delivery marked redelivered**, not independent broker deliveries. To count exact deliveries, place instrumentation at the container/consumer receive boundary or use broker metrics, rather than counting inside a retried handler.

### 7.4. When Should You Count Consumer NACKs?

Under the listener container's `AcknowledgeMode.AUTO`, the app normally **does not call `basicNack` directly**. Handler exceptions translate to reject/nack per policy. Accurate sources for "consumer nack/reject" counts include:

- Broker metrics for nack/reject/deliveries by queue or node, if your plugin/collector version exports them.
- Listener error/recoverer logs or callbacks classifying the cause.
- Quarantine/DLQ arrivals and `x-death.reason`.

Never assume `failed attempts = consumer nacks`: three attempts inside the handler can result in **one** final reject.

## 8. Dead-Lettering: What to Measure and How to Read `x-death`

RabbitMQ dead-letters a message from a source queue upon one of these common events:

1. Consumer rejects/nacks with `requeue=false`.
2. Message TTL expires.
3. Queue exceeds length limits and overflow policy drops/dead-letters it.
4. Quorum queue exceeds its **delivery limit**.

RabbitMQ adds dead-letter metadata to headers and may change the exchange/routing key on the new path.

### 8.1. Important Metadata

| Metadata | Meaning | Limitation |
|---|---|---|
| `x-death` | Dead-letter history of the message, collapsed by **queue + reason** pair | Not total in-process retries; does not count every requeue |
| `x-first-death-queue` | First queue that dead-lettered the message | Preserves initial origin |
| `x-first-death-reason` | Reason for the first dead-lettering | Does not change on subsequent dead-letter hops |
| `x-last-death-queue` | Most recent dead-lettering queue | Can change across multiple hops |
| `x-last-death-reason` | Most recent dead-lettering reason | Reflects only the latest dead-letter hop |
| `x-delivery-count` | Quorum queue metadata per version and delivery-limit semantics | Not synonymous with Spring handler retry count |
| `retry_count` | Application or Spring AMQP header/metadata in some republish retry flows | Must verify who increments it and version behavior; never blindly add to `x-death` |

Common `x-death.reason` values: `rejected`, `expired`, `maxlen`, `delivery_limit`. `x-death` entries are grouped by **queue and reason**, so an entry with `count=3` does not mean it is the 3rd retry of the business event if the message hopped across multiple queues.

Since RabbitMQ 4.0, the broker does not trust client-supplied `x-death` headers as broker history. Never forge `x-death` headers to fake retry counts when republishing. Spring AMQP 3.2 supports `retry_count` for broker-mediated retry flows; verify the source of that header in your running version before relying on it in code or dashboards.

### 8.2. Why Measuring DLQ Depth Alone Is Not Enough

`messages_ready` in the DLQ shows how many messages are currently waiting. It is **not the rate of newly dead-lettered messages** if a worker drains the DLQ continuously, does not prove every dead-lettered message arrived, and does not show how old the oldest failed event is.

Measure four signals:

- **DLQ depth:** how many messages are currently in the DLQ (ready and, if relevant, unacked).
- **DLQ ingress rate:** how many new messages entered the DLQ per window (from matching broker metrics or a dedicated collector/audit).
- **Oldest DLQ message age:** how long the oldest message has been waiting for triage; store `firstFailedAt` since producer `timestamp` is not dead-letter time.
- **Dead-letter reason distribution:** breakdown of `rejected`, `expired`, `maxlen`, `delivery_limit`, and paths per source queue.

**Never create a "logging-only" listener on the DLQ that returns normally**: under AUTO ack it will consume and delete messages from the DLQ. If you run a dedicated quarantine service, ACK only after **persisting a durable copy/metadata**, and pair it with a replay workflow.

### 8.3. Inspecting Headers on a Quarantined Message

```java
// When a quarantine consumer is genuinely responsible
// for receiving and persisting the message durably before ack:
MessageProperties props = raw.getMessageProperties();
Object xDeath = props.getHeaders().get("x-death");
Object firstReason =
    props.getHeaders().get("x-first-death-reason");
Object lastReason =
    props.getHeaders().get("x-last-death-reason");

log.info(
    "quarantine.headers messageId={} firstReason={} lastReason={} xDeath={}",
    props.getMessageId(),
    firstReason,
    lastReason,
    xDeath
);
```

This is a **code fragment** inside a properly designed handler, not a listener registered just to drain a DLQ. When logging `x-death`, avoid logging raw payloads/stack traces containing sensitive data; normalize reason/queue names before using them as metric labels.

### 8.4. Remember Broker Dead-Lettering Can Fail Too

If the DLX does not exist, a binding is wrong, or the target queue is unavailable, messages may never reach the DLQ as expected. RabbitMQ **quorum queues** support at-least-once dead-lettering using internal publisher confirms when properly configured; default settings on many queues do not provide that guarantee. Therefore, alongside depth, monitor broker logs/metrics for dead-letter failures and **actually test** the path from source queue to DLQ.

## 9. Micrometer Observation, Broker Metrics, and Distributed Tracing

### 9.1. Do Not Confuse Three Data Sources

| Source | Can observe | Cannot observe by itself |
|---|---|---|
| **RabbitMQ Prometheus plugin** | Connections, channels, queue backlog, deliver/ack/nack/return/routing at the plugin's configured detail level | Business transaction commits or individual `eventId`s |
| **Spring AMQP / Micrometer** | Template/listener latency and outcomes, observations/traces, custom application counters | Broker-internal dead-letter hops invisible to the app |
| **Database / business audit** | Applied events, suppressed duplicates, business version, outbox pending/sent | Network/broker confirm state unless explicitly stored |

A reliable dashboard connects all three layers. Seeing `queue_ready=0` alone could mean messages finished processing, were dead-lettered, misrouted, or were never published.

### 9.2. Enabling Micrometer Observation

Since Spring AMQP 3.0, `RabbitTemplate` and listener containers support Micrometer Observation. For custom template/factory beans:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RabbitObservationConfiguration {
    @Bean
    RabbitTemplate rabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMandatory(true);
        template.setObservationEnabled(true);
        return template;
    }

    // observationEnabled can be folded into the factory in Section 7.2,
    // avoiding duplicate factories with the same name or duplicate listeners.
}
```

In Section 7.2, `factory.setObservationEnabled(true)` enabled observation for annotated listeners using that factory. **Observation replaces the container's built-in legacy Micrometer timers** when enabled, preventing double-counting between legacy and observation timers. Default meters do not capture NACKs/returns/retry exhaustion: add the custom counters from Sections 6–8.

Micrometer Observation also supports context propagation and tracing depending on the configured `ObservationRegistry` and tracing bridge. A trace linking producer → consumer shows wait and processing intervals, yet if retries/republishes create new messages, design propagation/correlation intentionally rather than assuming every retry preserves the same trace.

### 9.3. Broker Metrics: One Deployment Approach

RabbitMQ provides the `rabbitmq_prometheus` plugin to export node/connection/queue metrics. Enabling the plugin is an administrative action **outside the application**, e.g. in a test environment:

```bash
rabbitmq-plugins enable rabbitmq_prometheus
```

A collector scrapes RabbitMQ's Prometheus endpoint on the configured port (typically `15692`). Exact series names and granularity (per-queue vs. aggregate, detailed families) depend on version/plugin and scraped endpoint. Never copy an arbitrary PromQL expression assuming it exists identically in every RabbitMQ setup.

Spring Boot apps can expose `/actuator/prometheus` (when enabled with the Prometheus registry). **Secure the endpoint**, separate application metrics from broker metrics, and attach `environment`/`app`/`queue` labels from a controlled allowlist.

### 9.4. Mapping Signals to Measurement Sources

| Signal | Suggested source | Labels / metadata | Goal |
|---|---|---|---|
| Publish attempts | Custom Micrometer counter | app, exchange | How many send attempts the producer initiated |
| Publisher ACK/NACK/RETURN/UNKNOWN | `CorrelationData` future and optional callbacks | outcome, exchange | Separate routing errors, NACKs, and timeouts |
| Publish confirm latency | Custom timer | outcome, exchange | Measure time from send to outcome |
| Listener processing latency | Spring Observation | listener id, destination | Spot fast/slow handlers and errors |
| Handler failed attempts | Custom counter in handler/retry layer | exception family, listener id | Catch recurring failures inside Spring Retry |
| Retry exhausted | `MessageRecoverer` / retry listener | queue, cause family | Count events exhausting retry budget |
| Consumer redeliveries | RabbitMQ metrics + `redelivered` header | queue / `eventId` in logs | Investigate lost ACKs / consumer crashes |
| Nack/reject | Broker metrics and container error handler | queue, reason | Diagnose hot requeues or rejects |
| DLQ ready/unacked | Broker metrics | queue/vhost | Measure backlog awaiting triage |
| Dead-letter ingress/failure | Broker metric/log or quarantine audit | source queue, reason | Detect source queues shedding messages |
| Business processed/deduplicated | DB/inbox + custom counter | logical consumer name | Verify real business effects |
| Outbox pending age | DB query + metrics | event type, status | Catch events committed to DB but not yet published |

## 10. Dashboards and SLOs Must Answer the Right Questions

### 10.1. Producer Dashboard

Show rates **over time**, not just cumulative totals since startup:

- Total `publish.attempt` and attempts/s.
- `publish.result` split into `ack_no_return`, `returned`, `nack`, and `unknown`.
- p50/p95/p99 `publish.confirm.latency`, pending confirm count, and channel/connection errors.
- `returned / attempts` ratio by exchange/routing configuration.
- Outbox pending count/age if events originate from database transactions.

Define **"publish accepted"** rigorously—for instance, publisher ACK **and** no return on a mandatory publish to the expected route. Even then, proving "fully processed" still requires consumer/DB audits.

### 10.2. Consumer Dashboard

- Handler attempts/s, failure attempts/s, and retry exhausted/s.
- Handler latency p95/p99, concurrency, prefetch, and downstream DB/HTTP latency.
- Consumer ACK/NACK/reject/redeliver rates from the broker.
- DLQ ingress/depth/oldest age and `x-death.reason` breakdown.
- Count of unique `eventId`s applied once and duplicates suppressed.
- Queue ready/unacked and consumer count; never equate `ready=0` with "all orders finished".

### 10.3. Illustrative Alert Thresholds

| Condition | Lab threshold (tune to baseline) | Impact and owner |
|---|---|---|
| Publisher NACK > 0 over 5 minutes | Alert above baseline | Producer/broker team; inspect internal broker errors |
| Returned > 0 on a route that must have a binding | Early warning | Platform/topology team; risk of dropped destination events |
| UNKNOWN rising steadily | Based on unreconciled count and pending age | SRE/on-call; check network/confirm latency, outbox |
| Retry exhausted > 0 | Per business SLO | Consumer owner; classify exceptions and inspect DLQ |
| DLQ oldest age exceeds 15 minutes | Example for low-latency SLA | Ops must triage/replay; tune threshold to business SLA |
| DLQ ingress spiking | Rate above baseline | Check schema drift, dependency outage, poison messages |
| Redelivery spike after broker restart | Short-term spike may be acceptable | Verify idempotency and zero duplicate side effects |
| High publish success yet low business success | Reconcile `eventId`/outbox and read model | Investigate routing, consumers, transactions |

These thresholds are **examples**, not RabbitMQ defaults or standard SLOs. Use multi-window burn-rate alerts for critical SLAs and avoid duplicate alerts across broker and app layers.

### 10.4. Sample PromQL on Custom Counters

With `MeterRegistry.counter("app.rabbit.publish.result", "outcome", ...)` from the example, Prometheus typically exposes `app_rabbit_publish_result_total` (depending on registry/naming conventions):

```promql
# Rate of abnormal publisher outcomes over 5 minutes:
sum by (outcome) (
  rate(app_rabbit_publish_result_total{
    outcome=~"nack|returned|unknown"
  }[5m])
)
```

```promql
# Listener retry-exhausted rate:
sum by (queue) (
  rate(app_rabbit_retry_exhausted_total[5m])
)
```

Both queries only illustrate **custom metrics declared in the sample code**. Check `/actuator/prometheus` to verify exact series names, labels, and aggregations before creating alerts. When an app restarts, Counters reset; use `rate/increase` instead of comparing raw Counter values across instances.

## 11. Real-World Scenario Analysis

### 11.1. Publisher ACK Yet Consumer Never Sees the Event

**Symptom:** `publish.result=ack_no_return` while no matching `business.processed` appears.

Check in sequence:

1. Did the producer actually use the intended exchange/routing key, vhost, and `mandatory`/returns settings?
2. Is the message sitting in ready/unacked, or did a consumer process/ack it before audit logging?
3. Did the message go through an alternate exchange, retry queue, or DLQ?
4. Does the consumer have connection/permission/missing-queue errors, concurrency=0, or slow processing?
5. Did the DB/inbox record `eventId` while the business metric was lost to an app crash or counter reset?

**Never declare a message "lost" simply because the queue is empty now**; an empty queue often means the message was processed and acked.

### 11.2. Many Returns Yet Zero NACKs

**Symptom:** Publisher `returned` climbs while confirm NACK stays near 0.

Action: inspect bindings/routing keys, whether the queue was declared after the exchange, vhost, deployment queue renames, and mandatory return handling. This is a **routing bug**, not automatically a broker failure. Never "fix" it by retrying publishes infinitely while the route remains broken.

### 11.3. Retry Attempts Climb Yet DLQ Does Not Grow

Possibilities:

- Stateless retry is still running within the same delivery and has not hit the limit yet.
- The recoverer returned normally so the container acked the event instead of rejecting it.
- `defaultRequeueRejected=true`/`ImmediateRequeueAmqpException` created a hot requeue loop.
- DLX/binding is misconfigured, so messages never reach the DLQ.
- A consumer is automatically draining the DLQ; flat depth hides ingress.
- Metrics count handler attempts rather than final rejected messages.

Inspect retry budget, recoverer, container requeue policy, `x-death`, broker logs, and DLX/DLQ routing. Never bulk-replay everything before finding the root cause.

### 11.4. DLQ Grows Because of `expired`, Not Consumer Exceptions

If `x-death.reason=expired` climbs, messages may be hitting TTL in a retry or work queue even when the listener throws zero exceptions. Measure queue age/backlog, TTLs, and downstream capacity; raising Spring `maxRetries` will not fix messages expiring before a listener ever sees them.

### 11.5. Consumer Committed DB Then Lost ACK

RabbitMQ may redeliver after connection loss. Rising `redelivered=true` and duplicate-suppressed metrics are not necessarily a new business error—they may show recovery working properly. What matters is whether **actual side effects duplicated** and whether the consumer ACKs cleanly after recognizing the duplicate.

## 12. Incident Runbook: From Signal to Action

| Initial signal | Immediate investigation | Recovery action | Closure evidence |
|---|---|---|---|
| **Publisher NACK** | Confirm reason, broker/channel logs, node health | Separate transient vs. config errors; controlled retry once outcome is clear | Events confirmed, zero pending |
| **Unroutable return** | Exchange, binding, routing key, vhost, deployment | Restore binding/topology; replay from durable source | Return rate back to baseline; events appear in consumer audit |
| **Confirm timeout / UNKNOWN** | Network, broker resource alarms, connection closes, pending confirms | Reconcile by `eventId`; never mark definitively FAILED | Each event classified or routed to reconciliation |
| **Handler retry storm** | Exception class, downstream outage, retry policy | Circuit breaker/backoff/quarantine; lower concurrency if needed | Retry rate drops; business commits recover |
| **DLQ ingress rising** | Source queue, reason, schema, retention | Fix root cause; filter and replay in controlled batches | DLQ age/depth drops with no duplicate side effects |
| **Dead-letters missing from DLQ** | Does DLX exist? Bindings/permissions? Target quorum healthy? | Fix topology; enable at-least-once DLX where supported and needed | Fault test source → target succeeds |

### 12.1. Safeguarding the Replay Process

Avoid an uncontrolled "replay all DLQ" button. Better workflow:

1. Sample failed messages and classify `x-death.reason`, business `eventId`, and schema/version.
2. Fix the bug or identify which events were already applied downstream.
3. Generate a `replayBatchId` for auditing and rate-limit the replay.
4. Use publisher confirms/returns when republishing.
5. Keep business `eventId` stable; consumers enforce idempotency.
6. Monitor success rate, duplicates, and fresh DLQ entries; pause immediately if errors recur.

If the producer DB commits and confirmation is lost, a **transactional outbox** preserves publish intent; producer and consumer must still handle duplicates. Replaying from a DLQ does not by itself guarantee end-to-end exactly-once processing.

## 13. Testing Observability: Failures Must Emit Signals

Run on a **test** broker/vhost/queue with dashboards and structured logs enabled. For each test, record `eventId` and `attemptId` to correlate producer, broker, and consumer evidence.

| Test | How to trigger | Primary expectation |
|---|---|---|
| **T1 — Happy path** | Send valid event to right exchange/routing key; consumer commits | Publisher `ack_no_return`, listener success, DB has business marker |
| **T2 — Unroutable** | Mandatory publish to existing exchange with no matching binding | `basic.return` / `returned` outcome; publisher confirm may still ACK |
| **T3 — Missing exchange** | Publish to a nonexistent exchange name in test | Broker channel exception, possible synthetic NACK/channel close; **do not expect `basic.return`** |
| **T4 — Broker publish NACK / fault** | Inject broker/channel fault in test | `nack` or `unknown` with reason; never marked consumer processed |
| **T5 — Disconnect before confirm** | Drop connection while confirm is in flight | Future timeout/exception; outcome UNKNOWN, requires reconciliation |
| **T6 — Transient handler failure** | DB times out a few times then recovers | Failed attempts rise, retries with backoff, eventually succeeds |
| **T7 — Retry exhausted** | Handler always throws exception | `retry.exhausted` rises, rejected without requeue, routed to DLQ via binding |
| **T8 — JSON/schema poison** | Send malformed payload | Classified non-retryable if policy exists; quarantined/DLQ with no hot loop |
| **T9 — TTL expired** | Let message expire via TTL in a test queue | Dead-letter reason `expired`, never reaches successful listener |
| **T10 — Quorum delivery limit** | Redeliver message past configured limit | `delivery_limit` dead-lettering per broker version/settlement semantics |
| **T11 — Broken DLX routing** | Misconfigure DLQ binding in test | Do not treat source reject as proof DLQ received it; broker logs/metrics show failure |
| **T12 — DB commit then lost consumer ACK** | Fault injection after commit before ack | Redelivery may occur; idempotency blocks duplicate side effects |
| **T13 — DLQ auto-drain** | Quarantine service acks after durable persistence | Depth may stay low despite high ingress; audit still surfaces it |
| **T14 — Metrics reset** | Restart service and compare Counters | Rate queries remain valid; raw counters are not naively summed |

### 13.1. Result Verification Checklist

For **each** test, record:

```text
eventId, publishAttemptId, traceId, exchange, routingKey, queue
publisher.send result, confirm ack/nack/unknown, confirm latency
returned? replyCode, replyText
consumer delivery/redelivered, listener attempts, retry exhausted
consumer final disposition: ack, reject/requeue, dead-letter
DLQ observed? x-death reason/history, ingress time
business DB transaction committed? duplicate suppressed?
broker/server/client version and observability instrumentation version
```

If a test **cannot reproduce the exact failure window** (for example losing a confirm after the broker already persisted the message), never record "PASS: confirmed zero message loss" solely because no NACK appeared. Record **UNKNOWN** and the `eventId`-based reconciliation step.

### 13.2. Self-Check Knowledge Questions

1. Why can RabbitMQ send `basic.return` and a publisher confirm ACK for **the exact same** message?
2. How does a publisher NACK differ from a consumer `basic.nack(requeue=false)`?
3. Should `CorrelationData.id` and `eventId` share the exact same value across all retries? Why or why not?
4. If Spring Retry invokes a handler three times for one delivery, did the broker redeliver three times?
5. Why is `x-death.count` not the total number of application retries?
6. If DLQ depth is 0 yet replay SLAs are breached, what possibilities remain?
7. Why can't a publisher confirm ACK prove the consumer DB transaction committed?
8. Is a connection drop after publish but before confirm classified as FAILED or UNKNOWN?
9. Why can a DLQ listener that only logs messages destroy investigative data?
10. Which ID must quarantine/replay keep stable to prevent duplicate side effects?

## 14. Key Takeaways and Official References

**Observing Spring AMQP means far more than turning on one "success" metric.** Producers have separate **confirm ACK/NACK** and **return** signals; consumers have **deliveries, handler attempts, retries, and ack/nack**; the broker has **dead-letter and queue state**; the database holds **business commits and idempotency**. Link these signals via `eventId`/`correlationId` in audits and traces while keeping high-cardinality IDs out of metric labels.

During incidents, **never confuse ACK with routed, return with NACK, retry with redelivery, or DLQ depth with total dead-lettered events**. Use correlated confirms + mandatory returns, explicit retry budgets + recoverers, DLQ retention/monitoring, and tests covering UNKNOWN outcomes. That design keeps asynchronous systems reliable and investigable down to individual events.

**Official references:**

- Spring AMQP — RabbitTemplate, Publisher Confirms and Returns: https://docs.spring.io/spring-amqp/reference/amqp/template.html
- Spring AMQP — Resilience, Retry, Recoverers: https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html
- Spring AMQP — Micrometer Observation: https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer-observation.html
- Spring AMQP — Micrometer Integration: https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer.html
- Spring AMQP — Micrometer Observation Metrics/Spans: https://docs.spring.io/spring-amqp/reference/appendix/micrometer.html
- RabbitMQ — Consumer Acknowledgements and Publisher Confirms: https://www.rabbitmq.com/docs/confirms
- RabbitMQ — Publisher Routing, Returns: https://www.rabbitmq.com/docs/publishers
- RabbitMQ — Dead Letter Exchanges and Safety: https://www.rabbitmq.com/docs/dlx
- RabbitMQ — Monitoring and Prometheus: https://www.rabbitmq.com/docs/monitoring
- Spring Boot — Metrics / Prometheus: https://docs.spring.io/spring-boot/reference/actuator/metrics.html
