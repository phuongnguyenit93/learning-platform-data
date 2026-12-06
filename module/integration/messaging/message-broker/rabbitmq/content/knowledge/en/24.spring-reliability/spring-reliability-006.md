# Configuring Retry Interceptors with Backoff and Attempt Limits in Spring AMQP

A `@RabbitListener` processing orders can encounter transient failures: a busy database, downstream HTTP `503`, or transaction deadlocks. Retrying after a pause may allow the message to succeed. However, if the message violates schema or a dependency stays down for an extended period, **unbounded retries increase load, tie up consumer threads, and can stall the queue**.

In the **Reliability in Spring** chapter, Spring AMQP's `retry interceptor` allows capping the number of attempts, setting wait intervals (**backoff**), and deciding what happens once attempts are exhausted. This lesson focuses on `@RabbitListener` and `SimpleRabbitListenerContainerFactory` in Spring Boot using RabbitMQ **AMQP 0-9-1**. This mechanism is distinct from `RabbitTemplate` producer retries, automatic RabbitMQ connection recovery, and broker-managed retry queues.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish in-process consumer retries, broker requeue/redelivery, retry queues, and connection recovery.
- Use `RetryInterceptorBuilder.stateless()`, `stateful()`, `maxRetries`, `backOffOptions`, and `MessageRecoverer`.
- Accurately count the initial execution, additional retries, and wait durations.
- Configure listener retries via `application.yml` matching your Spring Boot version or via a Java advice chain.
- Choose `RejectAndDontRequeueRecoverer` or `RepublishMessageRecoverer` once attempts are exhausted.
- Design a safe dead-letter flow, classify exceptions, monitor behavior, and handle duplicates with idempotency.

## 2. Where Does the Retry Interceptor Sit in the Processing Flow?

`RetryOperationsInterceptor` lives in the **listener container's advice chain**. With stateless retries, when the listener method throws an exception, the interceptor can re-invoke the handler within the same message delivery after a wait interval. RabbitMQ **does not need to send a new delivery** between internal attempts.

```mermaid
flowchart TD
    Q["RabbitMQ<br/>billing.orders"] --> D["Listener container<br/>receives one delivery"]
    D --> I["Retry interceptor"]
    I --> L{"@RabbitListener<br/>succeeds?"}
    L -->|"Yes"| ACK["Container ack"]
    L -->|"Error, retries left"| B["Wait backoff"]
    B --> L
    L -->|"Retries exhausted"| R["MessageRecoverer"]
    R -->|"RejectAndDontRequeueRecoverer"| N["Reject/Nack<br/>requeue=false"]
    N --> X{"Valid DLX and route?"}
    X -->|"Yes"| DLQ["Dead-letter queue"]
    X -->|"No"| DROP["Message may be dropped"]
    R -->|"RepublishMessageRecoverer"| PUB["Publish to error exchange<br/>ack original if recovery succeeds"]
```

**Broker redelivery** is a separate mechanism: when a delivery is rejected/nacked with `requeue=true` or the connection drops before ack, RabbitMQ can redeliver the message. It does not automatically apply the retry interceptor's backoff across deliveries. Requeueing immediately can cause failing messages to loop continuously.

| Mechanism | Executed By | Characteristics |
| --- | --- | --- |
| Stateless retry interceptor | Spring Retry around listener | Repeats handler calls within the same delivery, with application-side backoff |
| Stateful retry interceptor | Spring Retry + state keyed by message identity | Fits when an outer transaction must roll back and the broker redelivers the message |
| Broker requeue/redelivery | RabbitMQ + listener container | Broker redelivers the message; does not infer internal retry counts |
| Retry queue + TTL/DLX or delay | RabbitMQ topology | Longer delays without holding consumer threads while waiting |
| Connection recovery | Spring AMQP | Re-establishes connections/consumers when the broker or network fails |
| `RabbitTemplate` retry | Spring Retry on producer | Retries send calls; not `@RabbitListener` retries |

## 3. Counting Attempts and Exponential Backoff

Suppose a message is processed at most **three times**: the initial run plus two retries, with a 1-second initial backoff, multiplier of 2, and 5-second cap.

| Handler Call | Example Result | Wait Before Call |
| --- | --- | --- |
| 1: initial attempt | Error | 0 seconds |
| 2: first retry | Error | 1 second |
| 3: second retry | Success or error | 2 seconds |
| If call 3 still fails | Invoke recoverer | No further attempts |

With the Java API `RetryInterceptorBuilder.stateless().maxRetries(2)`, `2` means **two additional retries**, resulting in up to **three handler invocations**. Do not confuse `maxRetries` with Spring Boot 3.x's `max-attempts`, where total attempts typically include the initial invocation.

```text
delay(k) = min(maxInterval, initialInterval * multiplier^(k - 1))

initial=1s, multiplier=2, max=5s
Consecutive wait intervals: 1s, 2s, 4s, 5s, 5s, ...
```

In this three-call example, total backoff is **1 + 2 = 3 seconds**, plus business execution time on each attempt. If a downstream call times out after 20 seconds per try, total time holding the consumer can exceed 63 seconds.

Backoff in a **stateless interceptor** generally holds the worker thread while waiting. Therefore, avoid multi-minute backoffs if you need steady throughput; consider broker-based retry queues or scheduled retries for long delays.

## 4. Enabling Retries via Spring Boot Configuration

Spring Boot provides properties for listener retries. **The limit property name differs between versions 3.x and 4.x**; check the exact version you are running.

### 4.1. Spring Boot 3.5.x: `max-attempts`

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        retry:
          enabled: true
          stateless: true
          max-attempts: 3
          initial-interval: 1s
          multiplier: 2.0
          max-interval: 5s
```

In Spring Boot 3.5, `max-attempts: 3` means **up to 3 total attempts**, including the initial run and two retries. Listener retry is disabled by default.

### 4.2. Spring Boot 4.x: `max-retries`

Per Spring Boot 4.x configuration documentation, the property was renamed to `max-retries`, specifying the **number of additional retries**:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        retry:
          enabled: true
          stateless: true
          max-retries: 2
          initial-interval: 1s
          multiplier: 2.0
          max-interval: 5s
```

These two YAML snippets are **mutually exclusive alternatives**; never specify both keys in the same application. When upgrading Spring Boot, check configuration metadata and run a test counting handler invocations. For `listener.type: direct`, the matching retry properties sit under `spring.rabbitmq.listener.direct.retry.*`.

Spring Boot provides a default recoverer for listener retries—typically `RejectAndDontRequeueRecoverer`—when retry is enabled via properties. If you need custom retry conditions, recoverers, or per-listener settings, use the Java configuration below.

## 5. Configuring `RetryInterceptorBuilder` in Java

Spring AMQP offers two builders:

- `RetryInterceptorBuilder.stateless()`: suits synchronous processing without an outer transaction outside the interceptor requiring rollback.
- `RetryInterceptorBuilder.stateful()`: suits cases requiring retry state to be preserved by message identity across executions.

Primary builder methods include `maxRetries(n)`, `backOffOptions(initialInterval, multiplier, maxInterval)` in **milliseconds**, and `recoverer(messageRecoverer)`.

Example creating a dedicated listener factory for billing in **Spring Boot 3.5.x**:

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingRetryConfig {
    @Bean
    SimpleRabbitListenerContainerFactory billingRetryFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);

        factory.setAdviceChain(
                RetryInterceptorBuilder.stateless()
                        .maxRetries(2) // Initial attempt + up to 2 retries
                        .backOffOptions(1_000L, 2.0, 5_000L)
                        .recoverer(new RejectAndDontRequeueRecoverer())
                        .build());
        return factory;
    }
}
```

`SimpleRabbitListenerContainerFactoryConfigurer` reuses Spring Boot's settings before attaching the advice chain. In **Spring Boot 4.0**, this configurer's import moved to `org.springframework.boot.amqp.autoconfigure`; newer 4.x releases may differ, so check the API for your BOM. `RetryInterceptorBuilder`, `SimpleRabbitListenerContainerFactory`, and `RejectAndDontRequeueRecoverer` remain in Spring AMQP.

**When using this Java factory**, keep `spring.rabbitmq.listener.simple.retry.enabled=false` (or unset). Do not accidentally let Boot create retry advice and then attach another custom retry interceptor: nested retries can multiply total execution counts beyond expectations.

The listener explicitly references the factory:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {

    @RabbitListener(
            queues = "billing.orders",
            containerFactory = "billingRetryFactory")
    public void onOrderCreated(String orderId) {
        createInvoiceIdempotently(orderId);
    }

    private void createInvoiceIdempotently(String orderId) {
        // Create invoice in a transaction keyed by durable idempotency.
        // Throw exception when downstream has a transient failure.
    }
}
```

This example targets a `@RabbitListener` receiving `String` and does not require a JSON converter. Only listeners pointing to `billingRetryFactory` use this custom retry policy. In production code, make business logic clear enough to separate retryable errors from permanently bad data.

## 6. After Retries Are Exhausted, Where Does the Message Go?

`MessageRecoverer` decides the next step once the interceptor has invoked the handler the maximum number of times and still failed:

| Recoverer | Action | Fate of Original Message |
| --- | --- | --- |
| `RejectAndDontRequeueRecoverer` | Throws `AmqpRejectAndDontRequeueException` | Container rejects with `requeue=false`; broker dead-letters if a DLX exists |
| `RepublishMessageRecoverer` | Publishes message to an error exchange with error details | If the recoverer returns normally, original is acked; bypasses source queue DLX |
| `RepublishMessageRecovererWithConfirms` | Republishes with publisher confirm/return checking | Detects when the broker fails to confirm the error message |
| Custom recoverer that only logs and returns | Finishes normally | Original may be acked and lost if not stored elsewhere |
| No recoverer specified on builder | Behavior depends on interceptor default / Boot setup | Never assume a DLQ is guaranteed; configure explicitly |

### 6.1. Using `RejectAndDontRequeueRecoverer` with a DLX

`RejectAndDontRequeueRecoverer` **does not create a DLQ**. It merely makes the container ask RabbitMQ to reject without requeue. If the queue has a dead-letter exchange, the message routes to the DLQ. Otherwise, the message **may be discarded**.

```mermaid
flowchart LR
    P["Order producer"] --> X{{"orders.events"}}
    X --> Q["billing.orders"]
    Q --> L["BillingListener<br/>Retry interceptor"]
    L -->|"Exhausted -> reject(false)"| D{{"billing.dlx"}}
    D -->|"routingKey=failed"| DLQ["billing.orders.failed"]
```

Example topology **strictly for a dedicated test vhost**:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingTopology {

    @Bean
    TopicExchange ordersExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    DirectExchange billingDlx() {
        return new DirectExchange("billing.dlx", true, false);
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable("billing.orders")
                .deadLetterExchange("billing.dlx")
                .deadLetterRoutingKey("failed")
                .build();
    }

    @Bean
    Queue billingFailedQueue() {
        return QueueBuilder.durable("billing.orders.failed").build();
    }

    @Bean
    Binding orderBinding(Queue billingQueue, TopicExchange ordersExchange) {
        return BindingBuilder.bind(billingQueue)
                .to(ordersExchange).with("orders.created");
    }

    @Bean
    Binding dlqBinding(Queue billingFailedQueue, DirectExchange billingDlx) {
        return BindingBuilder.bind(billingFailedQueue)
                .to(billingDlx).with("failed");
    }
}
```

The DLX is specified via `x-arguments` at queue declaration for easy lab inspection. In production, RabbitMQ recommends **policies** for flexible DLX management; altering hardcoded `x-dead-letter-exchange` on an existing queue can cause `406 PRECONDITION_FAILED`. Never delete a queue holding data just to modify one attribute.

### 6.2. Using `RepublishMessageRecoverer`

If you want failed messages **explicitly published** to a separate exchange:

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RepublishMessageRecoverer;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

// rabbitTemplate is injected; billing.error.exchange and binding must already exist.
var interceptor = RetryInterceptorBuilder.stateless()
        .maxRetries(2)
        .backOffOptions(1_000L, 2.0, 5_000L)
        .recoverer(new RepublishMessageRecoverer(
                rabbitTemplate, "billing.error.exchange", "billing.error"))
        .build();
```

This snippet replaces the Section 5 interceptor/recoverer with an alternative; attach `interceptor` to the factory. `RepublishMessageRecoverer` can attach error metadata alongside the original exchange/routing key in headers. Once republish succeeds and the recoverer returns normally, **the original message is acked**, so it does not simultaneously go through the source queue's broker DLX.

For critical messages, consider `RepublishMessageRecovererWithConfirms` to confirm error-exchange publishes and handle confirm/route failures. Do not put raw stack traces containing secrets into headers without security review and size limits.

## 7. Stateless vs. Stateful Retry: Choosing by Transaction Boundary

### 7.1. Stateless Retry

`RetryInterceptorBuilder.stateless()` runs retries within the **same listener invocation**. This is the simpler choice when:

- The handler runs synchronously; any necessary transactions begin **inside each attempt**.
- Transient failures are expected to clear quickly.
- Holding a consumer thread during backoff will not starve capacity.
- Behavior when retries exhaust is clearly defined.

Because the broker does not necessarily receive reject/requeue between handler invocations, RabbitMQ fields like `redelivered` or `x-delivery-count` **cannot accurately count** Spring's stateless retries.

### 7.2. Stateful Retry

`RetryInterceptorBuilder.stateful()` tracks state by **message identity** across invocations. It fits when a transaction outside the listener interceptor must roll back after an exception instead of retrying inside an already-tainted transaction.

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;

var statefulInterceptor = RetryInterceptorBuilder.stateful()
        .maxRetries(2)
        .backOffOptions(1_000L, 2.0, 5_000L)
        .recoverer(new RejectAndDontRequeueRecoverer())
        .build();
```

When using stateful retries, keep in mind:

1. **A stable message key is required**, defaulting to `MessageProperties.messageId`. Producers should set a unique message ID, or the app must supply an appropriate `MessageKeyGenerator`.
2. Missing `messageId` triggers special handling: by default it can be treated as a fatal consumer error after the relevant attempt. `statefulRetryFatalWithNullMessageId` can be adjusted per your Spring AMQP version's policy, though providing a stable identity from the producer is best.
3. When a transaction rolls back, the broker may redeliver the message. Monitor both **stateful** execution attempts and broker deliveries.
4. Never assign a fresh `messageId` on each redelivery of the **same business message**, or retry state will fail to recognize it.
5. Verify transaction manager, acknowledgements, redelivery, listener concurrency, and state cache behavior before broad rollout.

For services without an outer transaction needing rollback, stateless is usually simpler and a sensible default.

## 8. Classifying Exceptions to Avoid Wasteful Retries

By default, Spring Retry may retry many exception types. That works for demos, yet is insufficient for production services. Malformed payloads do not become valid by re-processing identical bytes.

| Error | Potentially Self-Healing? | Recommended Handling |
| --- | :---: | --- |
| Transient database timeout | Possibly | Short bounded retry with backoff |
| Downstream HTTP `503`, `429` | Possibly | Retry within budget; respect rate limits / circuit breakers |
| Deadlock / lock contention | Possibly | Retry if operation is safe to re-run |
| Malformed JSON syntax | No | Reject/DLQ, investigate producer |
| Unsupported schema version | No without code change | Route to version handler or quarantine |
| Missing required field | No | Validate and route to DLQ |
| Wrong vhost permissions or queue type | Not a transient business error | Fix security/topology; do not loop handler |
| Coding bug like `NullPointerException` | Usually no | Investigate code, isolate/replay after fix |

Exceptions from `@RabbitListener` are normally wrapped in `ListenerExecutionFailedException`. If you configure retries by **root cause type**, your classifier must be configured to **traverse the cause chain**; otherwise it sees only the wrapper and misclassifies.

Spring Retry supports configuring `RetryPolicy` and exception classification beyond the basic builder API. In versions supporting `SimpleRetryPolicy`, you can enable **traverse causes** when selecting retriable exception types. Always verify constructor signatures and retry builders against your project BOM's Spring Retry version; never write a filter inspecting only the outer exception.

**Do not catch all exceptions and call `Thread.sleep(...)` inside the listener itself.** That hides errors, bypasses standard recoverers, and complicates metrics and graceful shutdown.

## 9. How Retry, Requeue, Acknowledgement, and DLQ Interact

| Final Outcome | Behavior with `AcknowledgeMode.AUTO` | Consequence |
| --- | --- | --- |
| Handler succeeds on first run or a retry | Container acks delivery after processing finishes | Message removed from queue once broker processes ack |
| Retries exhausted, `RejectAndDontRequeueRecoverer` | Container rejects/nacks with `requeue=false` | May reach DLQ if broker is properly configured |
| Retries exhausted, `RepublishMessageRecoverer` completes | Container acks original | New copy sent to error exchange |
| Retries exhausted, recoverer only logs and returns | May ack original | Trace may be lost unless error was saved elsewhere |
| Exception escapes past interceptor | Follows `defaultRequeueRejected` and special exceptions | May requeue or dead-letter |

`spring.rabbitmq.listener.simple.acknowledge-mode: auto` means **the Spring container acks after the handler finishes**, **not** `autoAck=true` in the RabbitMQ Java Client. When switching to `AcknowledgeMode.MANUAL` and calling `basicAck`/`basicNack` manually, design settlement order carefully to avoid duplicate acks, premature acks, or stuck unacked messages.

Three critical cases:

- `defaultRequeueRejected=true` can cause ordinary errors to requeue **infinitely** if no termination policy exists.
- `AmqpRejectAndDontRequeueException` forces no-requeue regardless of the ordinary default.
- `ImmediateRequeueAmqpException` can force requeue, so never use it to retry permanently bad data.

Fatal errors during the **message conversion step before the listener method runs** are handled separately by `ConditionalRejectingErrorHandler`. Do not assume malformed JSON travels through the exact same retry loop as exceptions thrown inside your business method.

## 10. Hands-On: Verifying Attempt Counts and DLQ Behavior

### 10.1. Illustrative Listener

To keep observations simple, use `String` payloads rather than JSON. Tracking invocation counts in RAM below is **strictly for experimentation**, not an idempotency mechanism:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class DemoRetryListener {
    private final ConcurrentHashMap<String, AtomicInteger> calls =
            new ConcurrentHashMap<>();

    @RabbitListener(
            queues = "billing.orders",
            containerFactory = "billingRetryFactory")
    public void onMessage(String orderId) {
        int attempt = calls.computeIfAbsent(
                orderId, ignored -> new AtomicInteger()).incrementAndGet();

        System.out.printf("orderId=%s attempt=%d%n", orderId, attempt);

        if (orderId.startsWith("always-fail-")) {
            throw new IllegalStateException("Simulated permanent failure");
        }
        if (orderId.startsWith("fail-twice-") && attempt <= 2) {
            throw new IllegalStateException("Simulated transient failure");
        }

        System.out.println("Handled order: " + orderId);
    }
}
```

With `maxRetries(2)`, publishing `fail-twice-001` produces the expected log sequence:

```text
orderId=fail-twice-001 attempt=1
(wait roughly 1 second)
orderId=fail-twice-001 attempt=2
(wait roughly 2 seconds)
orderId=fail-twice-001 attempt=3
Handled order: fail-twice-001
```

If `always-fail-001` is sent, the handler is called up to three times in one stateless cycle; then the recoverer requests reject without requeue. If the DLX/DLQ from Section 6.1 is declared, the message appears in `billing.orders.failed`.

`ConcurrentHashMap` here is unsafe for counting retries across restarts, multiple replicas, or distinct redeliveries. A message can be re-processed after an ACK failure. In production, identify events by a stable `eventId` and guard business writes using a unique constraint or `processed_events` table within the **same transaction** as business mutations.

### 10.2. Practice Steps

1. Create a **test vhost**, declare exchange `orders.events`, queue `billing.orders`, DLX, and queue `billing.orders.failed`.
2. Use `billingRetryFactory` with `maxRetries(2)`, `backOffOptions(1_000, 2.0, 5_000)`, and `RejectAndDontRequeueRecoverer`. Keep Boot's auto-configured retry disabled for that factory.
3. Publish `ok-001`: confirm the handler runs once and the message is acked.
4. Publish `fail-twice-001`: confirm three calls, waits near 1 and 2 seconds, and **does not** enter the DLQ.
5. Publish `always-fail-001`: confirm three calls, broker receives reject without requeue, and the message enters the DLQ when routed validly.
6. Create another test queue **without a DLX**, force the handler to fail, and explain why the rejected message can be discarded. Never alter or delete business queues containing live data.
7. Switch to `RepublishMessageRecoverer` on the test vhost, creating the corresponding error exchange and binding; confirm the error queue receives the republished message while the source queue acks once recovery completes.
8. Restart the test RabbitMQ instance while an unacked message exists: observe the difference between **broker redelivery** and **internal retries**; the same message can be re-processed after reconnect.

**Completion criteria:** You can explain how many times the handler runs, the waits between tries, what the recoverer decides, and the difference between DLX-backed rejection and a republish recoverer.

## 11. Production Limitations

### 11.1. Retries Do Not Equal Exactly-Once

Suppose the consumer commits an invoice transaction, yet the connection breaks before the broker receives the ack. RabbitMQ can redeliver the same message even though the interceptor succeeded. `maxRetries(2)` **does not establish an absolute lifetime execution cap** if the broker redelivers, the producer republishes, or the app restarts.

The system needs:

- Producers preserving a stable `eventId` when resending **the same event**.
- Idempotent consumers keyed by event ID / business key using durable storage and transactions.
- Publisher confirms/returns to verify the broker accepted and routed the message.
- Observability for retry rates, DLQ counts, redelivery rates, and error rates.

### 11.2. Stateful Retry and Quorum Delivery Limit

Quorum queues can enforce a **delivery limit** at the broker. This limit tracks broker redeliveries/requeues under RabbitMQ rules, **not** Java handler invocation counts inside stateless retry. How delivery counts accumulate depends on ack/nack usage and RabbitMQ/Spring AMQP versions.

With broker retries via DLX/republishing, do not assume client-supplied `x-death` headers will be trusted by RabbitMQ 4.x. Spring AMQP supports `retry_count` in certain republish flows; if used, increment it intentionally according to your exact API version.

### 11.3. Long Retries Reduce Throughput

If 20 consumers all sleep for 5 seconds due to a downstream outage, the system holds many threads busy while processing very few messages. For capacity planning, monitor concurrency, prefetch, database/HTTP timeouts, retry counts, backoff intervals, and downstream resource limits.

For prolonged outages, prefer delayed retry queues or explicit replay/alert workflows instead of blocking consumer threads for long periods.

### 11.4. Retrying Batch Listeners

Spring AMQP advises against simple retries for **consumer-created batches**, because the framework cannot identify which specific message in the batch failed. For producer-created batches inside a single AMQP message, the entire batch can be handled as one message; during recovery, handle the original message structure and its limits properly.

## 12. Diagnosis and Monitoring

| Symptom | Likely Cause | Diagnostic Action |
| --- | --- | --- |
| Handler logs loop endlessly despite low `maxRetries` | After each local retry cycle, the broker redelivers | Check `defaultRequeueRejected`, recoverer, and redelivery flag |
| `maxRetries(2)` shows 3 invocations | Initial run + 2 retries | Expected behavior |
| `max-attempts` ignored after upgrade | Spring Boot 4 uses `max-retries` | Check version-specific configuration metadata |
| Messages vanish after exhausting retries | Recoverer returns normally or rejects without DLX | Inspect recoverer, DLX policy, and bindings |
| DLQ stays empty | Wrong dead-letter exchange, routing key, or permissions | Check broker topology and logs |
| Downstream overwhelmed during incidents | Too many concurrent retries, small backoff | Increase backoff appropriately, cap concurrency, add circuit breaker |
| Duplicate business effects after reconnect | Missing idempotency or transaction decoupled from ack | Use event ID + unique constraint |
| Stateful retry stops consumers | Missing `messageId` or unstable message key | Check key generator and null-message-ID policy |
| Queue backlog spikes | Consumers stalled in backoff | Measure wait durations and consider retry queues |

Collect metrics on **attempt counts, retry exhaustion counts, DLQ entries, retry duration, handler latency, queue lag, and active consumer count**. Metric names like `business_retry_attempts_total` are merely examples of **application-defined** metrics, not RabbitMQ built-ins.

Never log full payloads or secrets when recording errors. Log `messageId`, event type, exception class, correlation ID, and timestamps at an appropriate detail level.

## 13. Self-Assessment Questions

1. How does stateless retry differ from broker requeueing in terms of delivery count?
2. With `maxRetries(2)`, at most how many times is the handler called if the first two attempts fail?
3. Why can `max-attempts: 3` (Boot 3.5) and `max-retries: 2` (Boot 4) express the same three executions?
4. With initial=1s, multiplier=2, max=5s, what are the initial wait intervals?
5. Why can long backoffs hurt consumer throughput even when CPU usage is low?
6. Does running `RejectAndDontRequeueRecoverer` guarantee the message lands in a DLQ?
7. How does `RepublishMessageRecoverer` differ from broker DLX regarding its action on the original message?
8. Why can a recoverer that only logs and returns cause message loss?
9. When is stateful retry more suitable than stateless, and why does it require a `messageId`?
10. When writing an exception classifier, why must you consider `ListenerExecutionFailedException` and its inner cause?
11. Why does a successful retry still not guarantee exactly-once business results?
12. Is a quorum queue's delivery limit equal to Spring interceptor retry attempts?
13. If invalid JSON fails before the listener method runs, which error handler should you inspect?

## References

- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): stateless/stateful retry, backoff, recoverers, broker delivery limit, and exception classification.
- [Spring AMQP — RetryInterceptorBuilder API](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/config/RetryInterceptorBuilder.html): `stateless()`, `stateful()`, `maxRetries(...)`, `backOffOptions(...)`, and `recoverer(...)`.
- [Spring AMQP — RejectAndDontRequeueRecoverer API](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/retry/RejectAndDontRequeueRecoverer.html): reject-without-requeue behavior.
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/): `spring.rabbitmq.listener.simple.retry.max-attempts`.
- [Spring Boot 4.0 — Common Application Properties](https://docs.spring.io/spring-boot/4.0/appendix/application-properties/): `spring.rabbitmq.listener.simple.retry.max-retries` and backoff parameters.
- [Spring Boot 4.0 — AMQP](https://docs.spring.io/spring-boot/4.0/reference/messaging/amqp.html): listener retry and recoverer configuration.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): requeue, DLX, policies, and routing to DLQ.

**Key Takeaway:** A retry interceptor requires **bounded attempts, appropriate backoff, and an explicit recoverer**. Count initial runs and extra retries accurately, pick properties matching your Spring Boot version, classify recoverable errors, and verify DLQ operation before deploying. Retries must always be paired with idempotency to avoid duplicate business side effects.
