# CompletableFuture from CorrelationData and Asynchronous Confirm Handling

When an application sends a message via `RabbitTemplate.convertAndSend(...)`, returning normally from the method **does not mean** RabbitMQ successfully processed the publish. The connection may drop right after the producer sends the data; the broker may reject the publish; or the exchange may receive the message yet find no matching queue to route it to. If the application simply logs "sent" and deletes the source data, events can be lost silently without clear trace.

In **Spring AMQP**, `CorrelationData` provides **`CompletableFuture<CorrelationData.Confirm>`** so producers can track publisher confirm outcomes per send **without blocking threads with `Future.get()`**. Combined with **publisher returns**, the application can also detect unroutable messages.

This lesson is in the **Confirms and Returns** chapter of the **SPRING_AMQP** module. We will configure Spring Boot/RabbitMQ, write an asynchronous producer with `RabbitTemplate`, classify **ACK, NACK, returned, and timeout**, verify with exchange–queue–binding topology, and safely design retries, idempotency, dead-lettering, transaction boundaries, and system observability.

## 1. Publisher Confirm and Publisher Return Answer Two Different Questions

**Publisher confirm** is the AMQP feedback from RabbitMQ to the producer indicating whether the broker processed a publish at the broker level. It is not a consumer acknowledgement.

**Publisher return** is the feedback path for a message that **could not be routed to a queue** under `mandatory` publish semantics. It is not a `NACK`, nor is it a message dead-lettered after a consumer processing failure.

```mermaid
flowchart LR
    P["Producer / RabbitTemplate"] -->|"basic.publish"| E{{"RabbitMQ exchange"}}
    E -->|"routing key matches"| Q[("Queue")]
    E -->|"no destination and mandatory"| R["basic.return"]
    E -. "basic.ack or basic.nack (publisher confirm)" .-> P
    R -. "ReturnedMessage" .-> P
    Q --> C["@RabbitListener"]
    C -. "consumer ack/nack" .-> Q
```

| Outcome | Where it originates | What it tells you | What it does **not** guarantee |
| --- | --- | --- | --- |
| Publisher **ACK** | Broker → producer | Broker confirmed the publish under publisher confirms rules | Right destination queue, all consumers done, DB committed |
| Publisher **NACK** | Broker/framework → producer | Publish was not confirmed successfully; may include a reason | Automatically proving the message definitely never arrived in all failure cases |
| Publisher **return** | Broker → producer | Message could not be routed and was returned under `mandatory`/returns settings | That the publisher confirm must be NACK |
| Consumer **ACK** | Consumer → broker | Consumer acknowledged its delivery | That other consumers succeeded, or exactly-once DB transaction |
| Consumer **reject/nack** | Consumer → broker | Consumer rejected/returned the delivery per configured mode | That the producer receives a corresponding publisher NACK |

The most easily confused case: **publishing to an existing exchange with a routing key that matches no bindings**. RabbitMQ can return a **publisher ACK** because it processed the publish, while simultaneously sending a **publisher return** because there was no destination queue. Thus `confirm.isAck() == true` is **not sufficient** to conclude the event was routed.

### Producer-Side Decision Matrix

| Confirm | ReturnedMessage | Practical conclusion | Sample handling |
| --- | --- | --- | --- |
| ACK | No return | Broker confirmed; no unroutable signal under returns config | Record `CONFIRMED_NO_RETURN`, continue tracking consumer independently |
| ACK | Return present | Broker confirmed publish, but message was returned as unroutable | Record `UNROUTABLE`, fix exchange/binding/routing key |
| NACK | Present or absent | Broker/framework did not confirm success | Record `NACK`, check reason and retry policy |
| No confirm after wait threshold | Insufficient data | Outcome is **uncertain** | Mark `UNKNOWN`, trace and retry with idempotency |
| Error right at `convertAndSend()` | Insufficient data | Possible conversion/connection error before or during publish | Classify exception; do not assume the future will always complete |

This matrix assumes **publisher confirms and publisher returns are properly enabled**. If returns are not enabled, `CorrelationData.getReturned()` being `null` **does not prove** routing succeeded.

## 2. CorrelationData and CompletableFuture Mechanics

`CorrelationData` resides in `org.springframework.amqp.rabbit.connection`. Each publish can create an instance to correlate broker results back to a specific send call.

Key APIs in Spring AMQP 3.x:

```java
CorrelationData correlation = new CorrelationData("attempt-unique-id");

CompletableFuture<CorrelationData.Confirm> future =
        correlation.getFuture();

future.whenComplete((confirm, failure) -> {
    if (failure != null) {
        // Abnormal error in future completion path.
    } else if (confirm.isAck()) {
        // Broker ACK.
    } else {
        String reason = confirm.getReason(); // May be null.
        // Broker/framework NACK.
    }
});

ReturnedMessage returned = correlation.getReturned(); // May be null.
```

This is an **illustrative snippet**, not a complete Java method. Key types and members:

- `CorrelationData.getId()`: **publish attempt** identifier set by the application or generated by the framework.
- `getFuture()`: `CompletableFuture<CorrelationData.Confirm>`; supports `whenComplete`, `thenApply`, and other asynchronous composition methods.
- `CorrelationData.Confirm.isAck()`: `true` when the broker confirms, `false` when reporting NACK.
- `CorrelationData.Confirm.getReason()`: NACK reason **if present**—never assume it is non-null; broker-generated NACKs may have no reason string.
- `CorrelationData.getReturned()`: a `ReturnedMessage` if the message was unroutable and returns are active; contains the message plus reply code/text, exchange, and routing key.

In older Spring AMQP releases, the future API or returned-message accessor name may differ. This lesson targets **Spring AMQP lines where `CompletableFuture` and `getReturned()` are used** (typically Spring AMQP 3.x). Let Spring Boot's parent/BOM manage dependencies and check the actual API rather than manually mixing `spring-rabbit`/RabbitMQ client versions.

### Distinguishing `eventId`, `messageId`, and `CorrelationData.id`

| ID | Scope | Example | Keep same on retry? |
| --- | --- | --- | --- |
| **`eventId`** | Business event | `evt-47` | **Yes**, when retrying the same event |
| AMQP **`messageId`** | Message metadata on the wire | `evt-47` | Should remain stable for the same event when used for deduplication |
| **`CorrelationData.id`** | One **publish attempt** from producer | `pub-8e5...` | Should **differ** per new publish attempt to distinguish confirmations |
| AMQP **`correlationId`** | Related request/workflow chain | `req-120` | Depends on tracing/business intent |

**`CorrelationData.id` does not automatically become the AMQP `messageId` or `correlationId`.** They serve different purposes; never assume RabbitMQ uses them to deduplicate messages automatically.

## 3. Configuring Spring Boot to Enable Publisher Confirms and Returns

In a Spring Boot app with parent/BOM, declare the starter:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Example `src/main/resources/application-local.yml` for **local/test** RabbitMQ:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: app_local
    password: local-demo-only
    virtual-host: orders_local

    publisher-confirm-type: correlated
    publisher-returns: true

    template:
      mandatory: true
```

Explanation of the three core properties:

1. **`publisher-confirm-type: correlated`**: activates correlated publisher confirms, required to use per-send futures on `CorrelationData`.
2. **`publisher-returns: true`**: enables receiving publisher returns from RabbitMQ.
3. **`template.mandatory: true`**: instructs the broker to return unroutable messages instead of silently dropping them under default publish behavior.

The account and vhost above are **practice broker placeholders**, not production values. Production must inject secrets, configure TLS, and enforce appropriate publish permissions and topology. If you define a custom `RabbitTemplate` or `ConnectionFactory` instead of the auto-configured beans, **verify that the actual bean in use** enables correlated confirms and returns; YAML properties may not apply to custom factories depending on how they are declared.

### Do Not Confuse the Three Publisher Confirm Modes

| Mode | Meaning in Spring Boot / Spring Rabbit | Suitable for |
| --- | --- | --- |
| `none` | Disables publisher confirms under configured settings | When broker confirmation is not required; generally unsuitable for critical events |
| `simple` | Supports synchronous confirmation in scoped operations | Batch/operation-level confirm waits where blocking a thread is acceptable |
| **`correlated`** | Correlates each publish with `CorrelationData`/callback | **This lesson:** tracking many asynchronous publishes |

To build an asynchronous producer with per-event futures, use **`correlated`**, not `simple` or `none`.

## 4. Declaring Exchange, Queue, and Binding for Testing

We use a **`DirectExchange`** with one queue matching routing key `orders.created`. Sending `orders.unknown` to the same exchange creates an easily verifiable **unroutable** scenario.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConfirmDemoTopology {
    public static final String EXCHANGE = "orders.confirm.demo";
    public static final String QUEUE = "orders.confirm.queue";
    public static final String ROUTING_KEY = "orders.created";

    @Bean
    DirectExchange confirmDemoExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue confirmDemoQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding confirmDemoBinding(
            Queue confirmDemoQueue,
            DirectExchange confirmDemoExchange) {
        return BindingBuilder.bind(confirmDemoQueue)
                .to(confirmDemoExchange)
                .with(ROUTING_KEY);
    }
}
```

With Spring Boot and a properly auto-configured `RabbitAdmin`, these beans are declared on the broker upon connecting. Verify in the RabbitMQ Management UI: exchange `orders.confirm.demo` must be **direct**, queue `orders.confirm.queue` must exist in the right vhost, and the binding key must be `orders.created`. If topology is missing, confirm/return experiments may behave unexpectedly.

## 5. Java Example: Fully Asynchronous Confirm Handling

The example below uses Java 17+, Spring Boot, and Spring AMQP where `CorrelationData.getFuture()` returns `CompletableFuture`. To avoid depending on a separate JSON converter, the producer sends a **String** (illustrative payload). With the default converter for `String`, content type may be `text/plain`; for JSON messaging, configure a converter and consistent schema with the consumer.

### 5.1. Producer: Combining Confirm and Returned into a Single Result

```java
import java.util.UUID;
import java.util.concurrent.CompletableFuture;

import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.ReturnedMessage;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class AsyncConfirmOrderPublisher {

    public enum Status {
        CONFIRMED_NO_RETURN,
        UNROUTABLE,
        NACK
    }

    public record PublishOutcome(
            String eventId,
            String attemptId,
            Status status,
            String detail
    ) {}

    private final RabbitTemplate rabbitTemplate;

    public AsyncConfirmOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public CompletableFuture<PublishOutcome> publish(
            String eventId, String payload, String routingKey) {

        // A new correlation ID for EACH publish attempt, including retries.
        CorrelationData data = new CorrelationData(UUID.randomUUID().toString());
        CompletableFuture<PublishOutcome> result = new CompletableFuture<>();

        // Attach callback before sending so an early confirm is never missed.
        data.getFuture().whenComplete((confirm, failure) -> {
            if (failure != null) {
                result.completeExceptionally(failure);
                return;
            }

            // When confirms + returns are enabled, returned data is attached
            // before the confirm future completes.
            ReturnedMessage returned = data.getReturned();

            if (!confirm.isAck()) {
                result.complete(new PublishOutcome(
                        eventId, data.getId(), Status.NACK,
                        confirm.getReason())); // reason may be null
            } else if (returned != null) {
                result.complete(new PublishOutcome(
                        eventId, data.getId(), Status.UNROUTABLE,
                        "replyCode=" + returned.getReplyCode()
                                + ", replyText=" + returned.getReplyText()
                                + ", routingKey=" + returned.getRoutingKey()));
            } else {
                result.complete(new PublishOutcome(
                        eventId, data.getId(), Status.CONFIRMED_NO_RETURN,
                        "Broker ACK; no publisher return observed"));
            }
        });

        try {
            rabbitTemplate.convertAndSend(
                    ConfirmDemoTopology.EXCHANGE,
                    routingKey,
                    payload,
                    message -> {
                        message.getMessageProperties().setMessageId(eventId);
                        message.getMessageProperties()
                                .setHeader("eventType", "orders.created");
                        return message;
                    },
                    data);
        } catch (AmqpException exception) {
            // Conversion/connection/publish can fail immediately at the call site.
            // Do not wait forever for a confirm that may never arrive.
            result.completeExceptionally(exception);
        }

        return result;
    }
}
```

**Characteristics of this sample code:**

- `publish(...)` returns `CompletableFuture<PublishOutcome>` right after issuing the publish call; it **does not wait for the broker confirm with `get()`** on the caller thread. Note that `convertAndSend` itself can still briefly block or throw synchronously, so "asynchronous" here primarily refers to **awaiting the confirm**.
- Each send has its own `CorrelationData` with a random ID; the event's `eventId` stays stable for consumer deduplication.
- **`data.getFuture().whenComplete(...)`** only transforms the result into a lightweight status object; it does not call DB/APIs or republish directly inside the callback.
- **`data.getReturned()`** is checked after confirm; with proper API and returns settings, returned message data is populated on the correlation data before the confirm future completes.
- The `NACK` branch treats `getReason()` as optional; **never log the body** of a returned message as it may contain sensitive data.
- Direct exceptions during publish complete the result future exceptionally; **do not convert every synchronous error into a NACK**, as they represent different failure paths.

To conclude **routed to the expected queue**, you must verify topology, returns, and system-specific requirements. `CONFIRMED_NO_RETURN` only expresses **ACK and no return signal**, not that consumers succeeded or that every expected queue received the message.

### 5.2. Caller Consuming the Result Without Blocking

For example, a calling service:

```java
publisher.publish(
        "evt-1001",
        "Order created: ORD-1001",
        ConfirmDemoTopology.ROUTING_KEY
).whenComplete((outcome, failure) -> {
    if (failure != null) {
        log.warn("Publish failed before/while awaiting confirm",
                failure);
        return;
    }

    switch (outcome.status()) {
        case CONFIRMED_NO_RETURN ->
                log.info("Broker confirmed attempt={}", outcome.attemptId());
        case UNROUTABLE ->
                log.warn("Publish returned, eventId={}, detail={}",
                        outcome.eventId(), outcome.detail());
        case NACK ->
                log.warn("Broker NACK, eventId={}, reason={}",
                        outcome.eventId(), outcome.detail());
    }
});
```

This snippet assumes `publisher` and `log` are injected/initialized in the caller class. It illustrates consuming the future, not a complete Java class.

**Never perform `future.get()`, `join()`, slow DB queries, or bulk retries inside the broker callback.** `whenComplete` may run on the confirm completion thread or the framework executor. For durable state updates, hand off the result to an internal queue or appropriate executor and ensure idempotency. In current Spring AMQP, framework threads dispatch callbacks, yet keeping callbacks short and non-blocking remains essential.

## 6. Sequence of Return and Confirm

With publisher returns, `mandatory=true`, and `CorrelationData` attached to a publish, RabbitMQ can emit both **`basic.return`** and **publisher ACK**.

```mermaid
sequenceDiagram
    participant P as Spring Publisher
    participant E as RabbitMQ Exchange
    P->>E: publish(exchange, invalidRoutingKey, correlationData)
    Note over E: No matching binding
    E-->>P: basic.return (unroutable)
    Note over P: CorrelationData.setReturned(...)
    E-->>P: publisher confirm ACK
    Note over P: CompletableFuture<Confirm> completes
    P->>P: confirm.isAck()==true && getReturned()!=null
```

In Spring AMQP versions supporting `getReturned()`, returned data is attached to `CorrelationData` **before the confirm future completes**. This allows handling both outcomes inside **one** `whenComplete` rather than using two unrelated callbacks.

`RabbitTemplate.ReturnsCallback` remains useful when an application wants a centralized return handler; only **one returns callback** can be set per template. Once you classify returns via `CorrelationData.getReturned()`, be careful not to **record the same error twice** if a global returns callback is also active. If a returns callback runs too slowly, confirm completion ordering can hit framework dispatch timeouts; keep callbacks lightweight and non-blocking.

### What If a Message Routes to One Queue but Misses Two Others?

Publisher returns are **not a tool for verifying the entire list of expected subscribers**. For instance, if a fanout exchange should serve `billing`, `notification`, and `analytics`, yet only one queue remains bound: the message still routes to **at least one** queue, so **no return is emitted** for the two missing bindings.

To guarantee all groups receive events, manage topology, verify bindings, monitor consumers/queues/DLQs, and implement business-level completion tracking when needed. Publisher confirms and returns only observe the broker-level publish step.

## 7. Managing CompletableFuture Timeouts Properly

A future may remain incomplete due to a dropped connection, broker failure, or prolonged confirmation processing. Never wait indefinitely inside an HTTP request or retain thousands of pending records in RAM.

If you want a timeout **on observation** without altering `CorrelationData`'s original future, create a dependent stage:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;

CompletableFuture<AsyncConfirmOrderPublisher.PublishOutcome> publishFuture =
        publisher.publish("evt-1002", "Order created: ORD-1002", "orders.created");

// Create a separate stage; avoid calling orTimeout() directly on publishFuture
// if you still want to observe a late confirm on the original future.
publishFuture
        .thenApply(Function.identity())
        .orTimeout(10, TimeUnit.SECONDS)
        .whenComplete((outcome, failure) -> {
            if (failure != null) {
                // Timeout/exception => outcome may be uncertain.
                // Record and hand off to a dedicated reliable mechanism.
            } else {
                // Evaluate CONFIRMED_NO_RETURN / UNROUTABLE / NACK.
            }
        });
```

`orTimeout` **completes the future it is called on exceptionally** when expired; hence this example creates a **new dependent stage** before applying the timeout. That allows the original `publishFuture` to still complete if a late confirm arrives.

**A timeout does not prove the publish failed.** The broker may have received the message while the response failed to reach the producer in time. Republishing without a stable `eventId` and an idempotent consumer can produce duplicates.

In production, bound pending confirmations, track wait latency metrics, define timeout policies, and support **recovery after producer restarts**. An in-memory `CompletableFuture` vanishes if the JVM dies; it is not durable state persistence.

### Why Not Just `get(10, TimeUnit.SECONDS)`?

```java
// Synchronous illustration: blocks calling thread for up to 10 seconds.
CorrelationData.Confirm confirm =
        correlationData.getFuture().get(10, TimeUnit.SECONDS);
```

This fits **tests or synchronous operational tools** when `InterruptedException`, `ExecutionException`, and `TimeoutException` are handled. For high-throughput producers, blocking wastes threads and slows requests. `whenComplete`/composed futures handle outcomes asynchronously, though they **do not replace** backpressure and pending-state tracking.

## 8. Practicing Three Important Scenarios

### 8.1. Case A: Successful Publish to Queue

1. Start local RabbitMQ and the Spring Boot app with profile `local`.
2. Open the Management UI and verify exchange `orders.confirm.demo`, queue `orders.confirm.queue`, and binding key `orders.created`.
3. Call:

```java
publisher.publish("evt-good-1", "order-created", "orders.created");
```

4. Observe the future complete with `Status.CONFIRMED_NO_RETURN`; the message appears in the queue or is immediately consumed if the listener is running.

**Caveat:** If the queue has an active listener, `Ready=0` does not mean the message was lost. Check consumer logs, delivery rates, `Unacked`, and business outcomes separately.

### 8.2. Case B: Exchange Exists, Wrong Routing Key

Call the same publisher with a different routing key:

```java
publisher.publish("evt-unroutable-1", "order-created", "orders.unknown");
```

Because the direct exchange has no matching binding, with `mandatory=true` and returns enabled, `CorrelationData.getReturned()` holds the returned message details. Normally the producer receives **ACK + returned**, so the application outcome is **`UNROUTABLE`**, not `NACK`.

Inspect `replyCode`, `replyText`, `exchange`, and `routingKey` to diagnose the cause. Log only necessary technical metadata, not the full returned message body.

### 8.3. Case C: Broker Cannot Confirm

In a **test** environment, stop the broker before sending or temporarily sever the network connection. Depending on timing:

- `RabbitTemplate.convertAndSend()` may throw `AmqpConnectException`/`AmqpException` **immediately at the call site**.
- If the publish already entered the send path and the connection drops, the framework may synthesize a publisher NACK with a reason, or the future may not complete within your observation window.
- If the caller only observes a timeout, **you cannot conclude** whether the broker received the message.

Do not rely on publishing to a non-existent exchange to simulate a "guaranteed NACK" across all versions; RabbitMQ may close the channel with a protocol error, and how the framework surfaces that into the future depends on timing. The goal of testing is to **observe and classify actual outcomes accurately**, not force every failure under one label.

### Verification Summary Table

| Test case | RabbitMQ topology | Expected | Also observe |
| --- | --- | --- | --- |
| A | Valid exchange + binding | ACK, no return | Queue depth, consumer, `eventId` |
| B | Valid exchange, unmatched key | ACK **and** return | Reply code/text, routing key |
| C | Broker down / network cut | Exception, NACK, or timeout depending on timing | Connection logs, pending confirms |

**Do not run network fault experiments in production** without an approved change procedure. In local tests, restore the broker and confirm queues/consumers operate normally after each test.

## 9. Retry, Idempotency, and Transactional Outbox

Publisher confirms are not a complete solution for "DB committed, publish outcome uncertain".

Suppose an application creates an order:

```text
1. DB commits Order(ORD-1001)
2. Producer publishes orders.created
3. RabbitMQ receives event
4. Connection drops before producer receives confirm
5. Producer times out and does not know if the broker received the event
```

If the producer republishes, the message may appear **twice**. If the producer does not republish, the message may be lost in case the broker actually never received it.

### Recommended Approach

1. **Stable `eventId`:** Each business event has one unique ID; every retry of that event keeps the same ID.
2. **Per-attempt `CorrelationData.id`:** Each publish attempt gets a fresh ID to correlate that specific attempt's ACK/NACK/return without overwriting history.
3. **Idempotent consumer:** The consumer checks `eventId` or a business key using a DB constraint/transaction to avoid applying side effects twice.
4. **Transactional outbox when needed:** Write the event to an outbox table **in the same business DB transaction**. A worker publishes messages and records states/attempts; ACKs/returns/timeouts drive controlled redelivery.
5. **Bounded retries:** Auto-retry only when policy allows, with backoff and alerts; distinguish topology-induced unroutables from transient broker unavailability.

| Outcome | Suggested handling |
| --- | --- |
| `CONFIRMED_NO_RETURN` | Record that the broker confirmed the publish; proceed to downstream tracking if business requires |
| `UNROUTABLE` | Inspect exchange/binding/routing key, raise config alert; do not infinitely retry the same bad routing key |
| `NACK` | Record reason if available, check broker health; bounded retry with deduplication |
| Synchronous exception | Classify converter, network, permission, or topology errors; avoid infinitely retrying invalid payloads |
| Timeout/`UNKNOWN` | Keep event pending/durable, check broker health, retry with idempotency; never assume it wasn't sent |

**An outbox does not automatically make consumers exactly-once.** It solves consistency between DB writes and event emission, typically delivering **at-least-once publication**. Consumers must still tolerate duplicate sends/deliveries.

## 10. Combining with `@RabbitListener`, Retries, DLQ, and Observability

To observe downstream delivery, add a demo listener on the declared queue:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ConfirmDemoConsumer {
    private static final Logger log =
            LoggerFactory.getLogger(ConfirmDemoConsumer.class);

    @RabbitListener(queues = ConfirmDemoTopology.QUEUE)
    public void consume(Message message) {
        String eventId = message.getMessageProperties().getMessageId();
        log.info("Received eventId={}, bodyBytes={}",
                eventId, message.getBody().length);

        // In a real system: validate, process idempotently,
        // complete business work before acknowledging per listener config.
    }
}
```

**A listener receiving the message does not alter the publisher's future.** Publish confirms and consumer acknowledgements are two independent mechanisms. Listener errors may be retried/requeued or dead-lettered per container, queue, and DLX settings; the publisher does not receive a new NACK just because a consumer failed a few seconds later.

For production observability, track these signals:

- **Publish attempts:** total send count, `CONFIRMED_NO_RETURN`, `UNROUTABLE`, `NACK`, exception, `UNKNOWN`, confirm latency, and pending confirm count.
- **Connection/channel:** reconnects, shutdowns, broker blocked/unblocked alarms, TLS/certificate health, and permissions.
- **Routing:** returns by exchange/routing key, missing bindings, expected target queue counts.
- **Consumer:** delivery rate, `Ready`, `Unacked`, processing duration, redeliveries, retries, and DLQ depth.
- **Business:** unpublished outbox count, deduplicated duplicate count, unresolved errors, and oldest event age.

Include `eventId`, `attemptId`, and tracing context in logs/traces where appropriate, while avoiding **high-cardinality metric labels** built from individual `eventId`/`attemptId` values. Detailed IDs belong in structured logs or traces; metrics should aggregate by bounded dimensions such as exchange, event type, and outcome code.

## 11. Common Mistakes When Using CompletableFuture

| Mistake | Why it is dangerous | How to fix |
| --- | --- | --- |
| Checking only `confirm.isAck()` | ACK can still accompany a returned message | Also check `CorrelationData.getReturned()` when returns are enabled |
| Forgetting `publisher-confirm-type: correlated` | No correlated confirm mechanism exists per `CorrelationData` | Inspect actual `CachingConnectionFactory`/template beans |
| Enabling returns without `mandatory` | Broker won't necessarily return unroutable messages | Set `template.mandatory=true` or an appropriate mandatory expression |
| Reusing one `CorrelationData` across publishes | Cannot distinguish attempts; correlation collisions occur | Create a fresh instance/ID for **each** publish |
| Assuming `getReason()` is never null | Broker NACKs may have no specific reason text | Handle `null` safely and check broker logs |
| Calling `future.get()` on request threads | Blocks threads, slashes throughput, causes cascading timeouts | Use `whenComplete` and asynchronous coordination |
| Calling `orTimeout()` directly on the shared root future | Completes the root future exceptionally before a late confirm can arrive | Chain a dependent stage to observe timeouts independently |
| Retrying inside the confirm callback | Risks deadlocks/blocking or retry storms | Hand off retry decisions to an executor/outbox/worker with backoff |
| Treating timeout as guaranteed publish failure | Broker may already have received the event | Keep `eventId` stable and consumers idempotent |
| Treating a return as a consumer reject | Returns happen at the **routing stage**, not in the consumer | Distinguish returns from consumer ack/nack/DLQ |
| Losing state across JVM restarts | `CompletableFuture` lives in RAM | Use an outbox or durable publish ledger when events cannot be lost |
| Logging bodies and putting IDs in metric labels | Data leaks or cardinality explosion | Redact payloads, use structured logs, and keep metric labels bounded |

### Quick Self-Check Questions

1. Why does `convertAndSend()` returning without throwing an exception still not prove the message entered a queue?
2. When `confirm.isAck() == true` and `getReturned() != null`, what happened during the publish?
3. How should `CorrelationData.id` change across two retries of the same `eventId`?
4. Which parts of asynchronous publisher handling do `thenApply`, `whenComplete`, and `orTimeout` assist with? Do they persist state across JVM restarts?
5. What distinct roles do `publisherConfirmType=correlated` and `mandatory=true` play?
6. Why can publisher ACKs never replace consumer ACKs, idempotency, or DB transactions?

## 12. Official Documentation for Version Verification

- [Spring AMQP – RabbitTemplate / Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData.getFuture()`, confirm callbacks, returns, and processing order.
- [Spring AMQP API – CorrelationData](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/connection/CorrelationData.html): `getFuture()`, `getReturned()`, `getId()`.
- [Spring AMQP API – CorrelationData.Confirm](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/connection/CorrelationData.Confirm.html): `isAck()`, `getReason()`.
- [Spring AMQP API – RabbitTemplate](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/core/RabbitTemplate.html): `convertAndSend(..., CorrelationData)` and `MessagePostProcessor` overloads.
- [RabbitMQ – Publisher Confirms](https://www.rabbitmq.com/docs/confirms): AMQP 0-9-1 publish confirmations and guarantee scope.
- [RabbitMQ – Publishers](https://www.rabbitmq.com/docs/publishers): routing, `mandatory`, unroutable messages, and disconnect scenarios.

**Key Takeaway:** With Spring AMQP, configure **`publisher-confirm-type: correlated`**, create a **distinct `CorrelationData` per publish**, and observe `getFuture().whenComplete(...)` to handle ACK/NACK asynchronously. When unroutable detection is required, enable **publisher returns + mandatory** and check `getReturned()` alongside the confirm result. **ACK is not consumer success; timeout is not certain failure.** Building a truly reliable RabbitMQ system requires bounded retries, `eventId`/idempotency, an outbox where needed, queue monitoring, and downstream error handling.
