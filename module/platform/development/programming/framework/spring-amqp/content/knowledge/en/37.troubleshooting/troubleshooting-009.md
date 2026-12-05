# Infinite Retry/Requeue and Messages Not Reaching the DLQ

## 1. The Real-World Problem: Messages Loop Forever While the DLQ Stays Empty

In a **Spring AMQP** system using **RabbitMQ**, producers publish with `RabbitTemplate` to an exchange, the broker applies bindings to route into queues, and consumers process via `@RabbitListener`. When a listener throws an exception, two seemingly contradictory symptoms frequently arise:

- **Messages are reprocessed infinitely**: the same `eventId` or payload appears thousands of times in logs; CPU spikes, consumers fall behind on other messages, and queue depth never drops.
- **The dead-letter queue (DLQ) receives nothing**: even as listeners fail continuously, the DLQ count stays at 0; sometimes the main queue also loses messages.

For example, a payment service encounters a JSON message missing a required field:

~~~text
RabbitTemplate
   |
   v
payments.events.x --binding--> payments.process.q
                                     |
                                     v
                                @RabbitListener
                                     |
                              JSON parse fails
                                     |
                       error handled per policy
                          /                    \
                         v                      v
                 basic.nack/reject         ACK succeeds
                     /      \                    |
                    /        \                   +--> DLQ receives nothing
            requeue=true   requeue=false
                 |              |
                 v              v
          back to queue     Dead-letter exchange
           immediately           |
                 |               v
                 +--loop--   binding --> payments.dead.q
                                         (DLQ)
~~~

**The diagnostic key** is tracing **who decides ACK/NACK**, what `requeue` value is used, and only then checking the **dead-letter exchange (DLX), binding, and target queue**. There is no rule that "whenever a listener throws, RabbitMQ automatically sends it to the DLQ."

After this lesson, you will be able to:

1. Distinguish **client-side Spring Retry**, **broker requeue**, **delayed retry via TTL/DLX**, and **publisher retry**.
2. Diagnose why messages **requeue infinitely** or **vanish** after retries exhaust.
3. Configure `defaultRequeueRejected`, `AmqpRejectAndDontRequeueException`, `RetryInterceptorBuilder`, and `RejectAndDontRequeueRecoverer`.
4. Verify DLX, dead-letter routing keys, bindings, vhosts, permissions, policies, and queue arguments.
5. Interpret `redelivered`, `x-death`, and quorum-queue delivery-limit behavior in proper scope.
6. Reproduce these failures using Spring Boot, RabbitMQ, and Testcontainers without losing messages or triggering poison loops during remediation.

> **Version context:** primary code examples target **Java 17, Spring Boot 3.x, Spring AMQP 3.2.x, RabbitMQ 4.x**, AMQP **0-9-1**. For Spring Boot 4 / Spring AMQP 4, verify matching starters, APIs, and Jackson versions. Pay attention to quorum queue features introduced from RabbitMQ 4.0 onward when reading examples.

## 2. First Understand the Lifecycle of a Delivery

A message has at least **three distinct states**:

~~~text
[READY in queue]
        |
        | broker deliver
        v
[UNACKED on channel/consumer]
        |
        +---- basic.ack --------------------> [Removed from queue]
        |
        +---- basic.nack/reject(requeue=true) --> [Ready/redeliver]
        |                                          |
        |                                          +--> can form a loop
        |
        +---- basic.nack/reject(requeue=false) --> [DLX if configured]
                                                       |
                                                       +--> bound DLQ: awaiting triage
                                                       +--> no route/DLX: may be lost
~~~

**Producer confirmations do not sit on the consumer ACK diagram.** A publisher confirm ACK means the broker confirmed the publish under producer confirmation semantics; it **does not prove** a listener processed or ACKed the message. Likewise, `RabbitTemplate.convertAndSend()` returning is not a consumer ACK.

| Scenario | What does the broker normally do? | Does DLQ receive it? |
| --- | --- | --- |
| Listener completes normally, `AcknowledgeMode.AUTO` | Container ACKs the delivery. | **No**, because the message completed. |
| Listener throws, container NACKs with `requeue=true` | Message returns to ready/redeliver. | **No**, not via DLX at this step. |
| Listener throws, container rejects with `requeue=false` | Dead-letters if queue has a DLX and matching route. | **Possibly**, if the DLX path is valid. |
| Consumer dies/loses connection while unacked | Broker auto-requeues unacked deliveries after detecting channel/connection loss. | Does not auto-DLQ solely from disconnect. |
| Message expires via queue TTL | Dead-letters per policy if configured. | Possibly, with matching DLX/binding. |
| Quorum queue exceeds delivery limit | Broker drops or dead-letters per config. | Possibly, if a valid DLX exists. |
| Spring recoverer handles exception and returns normally | Container typically ACKs because the call after advice appears handled. | **No**, unless the recoverer itself publishes to an error exchange. |

### 2.1. Distinguishing ACK Modes

| Spring AMQP ACK mode | Meaning | Common mistake |
| --- | --- | --- |
| `AUTO` | Listener container decides ACK/NACK from method/advice outcome and error handler. | Assuming throwing from the method always routes to DLQ. |
| `MANUAL` | Application must ACK/NACK the exact delivery tag on the exact channel; certain fatal pre-listener errors are handled separately by error handlers. | Forgetting to ACK, double ACKing, or `basicNack(..., requeue=true)` forever. |
| `NONE` | Broker dispatches under auto-ack; expects no client ACK per delivery. | Expecting the broker to redrive a message from a listener exception after auto-ack. |

In `AUTO`, the name can mislead: **AUTO does not mean "always ACK."** It means the container automatically decides to **ACK if the method succeeds** or **NACK/reject if it fails**, depending on exception type and settings.

With `MANUAL`, never call `basicAck` manually and let another container layer ACK again. Delivery tags are valid **only on the channel that received the message**; double ACKs or cross-channel ACKs make the broker close the channel with `PRECONDITION_FAILED - unknown delivery tag`.

### 2.2. Seeing the Same `eventId` Repeatedly Is Not Always RabbitMQ Redelivery

Determine whether duplicates stem from:

1. Broker **redelivering** the same physical delivery after `requeue=true`, disconnect, or rollback.
2. Producer **republishing** the same business event due to publisher confirm timeout / outbox retry.
3. Another app **republishing** from a retry queue/DLQ.
4. A scheduled job re-dispatching work from the database.
5. Multiple business flows emitting **distinct events** with identical bodies.

Use a stably designed `eventId`/`messageId`, publish origin, traceId, `consumerQueue`, and broker headers to distinguish them. The `redelivered` flag is only a **hint** that the broker delivered it previously—**not a reliable attempt counter** and no substitute for idempotency.

## 3. Four Retry Mechanisms That Must Be Named Correctly

### 3.1. In-JVM Listener Retry: Spring Retry

When configured with a retry interceptor, the consumer can invoke **the same handler method multiple times within one delivery**:

~~~text
broker sends one physical delivery
    |
    v
RetryOperationsInterceptor
    +--> attempt 1: DB timeout
    +--> sleep/backoff
    +--> attempt 2: DB timeout
    +--> sleep/backoff
    +--> attempt 3: success
    |
    v
container ACK once
~~~

Strength: bounded attempts and backoff without a RabbitMQ network round-trip per local attempt. Limitation: **keeps the consumer thread and delivery unacked** throughout retries, raising latency and potentially blocking subsequent messages. If the container/process crashes, attempts on that delivery can restart from scratch after redelivery. Stateless retry **does not** maintain a persistent global attempt count across restarts.

### 3.2. Broker Immediate Requeue: `basic.nack(requeue=true)`

~~~text
broker -> consumer -> exception -> nack(requeue=true)
   ^                                            |
   |--------------------------------------------+
~~~

The broker can re-dispatch the message immediately to the same or another consumer, depending on queue order, prefetch, and consumer count. **This is not delayed retry.** If all consumers reject a poison message, the loop rapidly burns CPU, network, and logs.

### 3.3. Broker Delayed Retry: TTL/DLX or Broker-Supported Mechanisms

A classic pattern:

~~~text
work.q --reject(false)--> retry.exchange --> retry.5s.q
                                                |
                                           5-second TTL
                                                |
                                                v
                                     dead-letter to work.exchange
                                                |
                                                v
                                              work.q
~~~

This approach requires **cycle counting**, deadlines, a terminal DLQ, and a loop breaker. Without those, permanently invalid messages simply cycle with pauses between rounds rather than resolving.

Newer RabbitMQ versions also offer **quorum queue delayed retry** capabilities per their documentation. Never assume all brokers or queue types support the same features; check your live version and policies first.

### 3.4. Producer-Side Retry / Outbox Republish

When a producer misses a publisher confirm, it may republish the message; the consumer sees **two physical messages** carrying the same business event. This is **not** container requeue. Because the original publish may have succeeded despite the producer timeout, downstream processing must be **idempotent**.

### 3.5. Quick Comparison Table

| Mechanism | Where it runs | Delay between attempts? | When does DLQ appear? |
| --- | --- | --- | --- |
| Spring Retry stateless | Inside consumer JVM | According to backoff. | After attempts exhaust **and** recoverer/container chooses `reject(false)`, or recoverer publishes to an error exchange. |
| Broker `requeue=true` | RabbitMQ -> consumer | **No guaranteed delay**. | Never on this NACK alone. |
| Broker TTL/DLX retry queue | Across queues/DLXs | According to TTL/queue behavior. | Only when a terminal step routes to a valid DLX/error queue. |
| Quorum delivery limit | Broker quorum queue | According to delivery/requeue behavior. | When limit is exceeded **and** a valid dead-letter path exists. |
| Producer retry | Producer/outbox | Application-defined. | Does not move the original message to the consumer DLQ. |

**Always confirm which layer owns retry before tuning parameters.** Raising Spring Retry `maxAttempts` will not stop an infinite `nack(requeue=true)` loop afterward if the recoverer or container policy still requeues.

## 4. Decision Diagram: Why Is the DLQ Empty?

~~~text
                    Listener throws error
                           |
                           v
               Spring Retry / ErrorHandler
                           |
           +---------------+-----------------+
           |                                 |
    Exception handled                   Exception still
   by recoverer & returns                 propagates
           |                                 |
           v                                 v
      Container ACK                 Container decides settlement
           |                     +-----------+-----------+
           |                     |                       |
      DLQ receives          requeue=true            requeue=false
        nothing                  |                       |
                            requeue loop                 v
                                                Does queue have DLX?
                                                  /      \
                                                 /        \
                                                No        Yes
                                                |          |
                                             discard    Does DLX exist?
                                                           /     \
                                                          No     Yes
                                                          |        |
                                                         drop   Matching binding?
                                                                   /   \
                                                                  No   Yes
                                                                  |     |
                                                                 drop  DLQ
~~~

This diagram shows the **simplified** default flow for AMQP 0-9-1; quorum queue `at-least-once dead-lettering` can **retain messages at the source** when the target is unavailable instead of dropping immediately. Check queue type and broker policy before concluding a message was dropped.

| Observation | First place to investigate |
| --- | --- |
| Listener logs errors repeatedly; `redelivered=true`; queue ready/unacked fluctuates. | `defaultRequeueRejected=true`, `ImmediateRequeueAmqpException`, or `basicNack(true)`. |
| Listener logs 4 attempts for one delivery, then message disappears; DLQ is empty. | Retry recoverer **handled and returned**, causing the container to ACK. |
| NACK `requeue=false` happened yet DLQ is empty. | **Source queue** lacks DLX, DLX missing, wrong dead-letter routing key, missing binding, or DLQ in another vhost. |
| RabbitMQ logs precondition/permission errors. | Queue declared with mismatched args, user lacks read/write on DLX, or exchange/queue misprovisioned. |
| Main queue retains message across many requeues, DLQ empty. | Delivery limit not yet exceeded, classic queue lacks quorum-style limit, or policy not applied. |
| RabbitMQ 4.x quorum queue drops message after many attempts. | Likely exceeded **default `delivery-limit` of 20**, with no DLX configured or unroutable DLX. |
| DLQ climbs then drops unexpectedly. | Another listener/TTL/purge/auto-delete/consumer is draining the DLQ; never assume DLQ never received it. |
| Failed message lands in error exchange, broker DLQ stays empty. | `RepublishMessageRecoverer` uses **app republish + ACK original**, not broker dead-lettering. |

## 5. Safe Runbook for the First 10 Minutes

During a production retry loop, prioritize **stopping duplicate side effects and preserving evidence** rather than deleting queues or swapping policies immediately.

1. **Scope the blast radius:** identify broker, vhost, queue, consumer group, start time, event ID, and most recent deployment/config change.
2. **Protect business operations:** if side effects risk duplication (charging money, sending emails, creating shipments), verify idempotency or pause **only the affected consumer** per runbook; never purge the queue.
3. **Inspect broker state:** ready/unacked counts, publish/deliver/ack/redelivery rates, DLQ depth, consumer count, resource alarms, and logs.
4. **Inspect effective policy:** `x-dead-letter-exchange`, `x-dead-letter-routing-key`, policies, queue type, delivery-limit; distinguish queue arguments from policies.
5. **Grab a safe sample:** from logs/tracing or an existing failure store. If using Management "Get messages," understand that ACK/requeue choices mutate queue state; avoid arbitrary sampling in production.
6. **Classify the exception:** permanent parsing/validation/authorization error, or transient DB/KMS/network outage? Handled inside Spring Retry or thrown during conversion before entering the listener?
7. **Determine the settlement decision:** recoverer ACK, container `reject(false)`, `reject(true)`, manual ACK/NACK, or channel disconnect.
8. **Remediate safely:** fix config/error handler/retry policy or DLX routing; test with dummy messages in a test environment before rollout.
9. **Bounded redrive:** replay only unfinished events, preserving event IDs, monitoring DLQ entry or successful processing.
10. **Reconcile business state:** check database/outbox/inbox for missing or duplicate actions; close the incident only after end-to-end verification.

**Do NOT run** `rabbitmqctl purge_queue`, delete/redeclare queues, set infinite retries, or disable ACKs just to "clean up" dashboards. Those actions destroy messages and forensic evidence.

## 6. Spring AMQP: Does an Exception Lead to ACK, Requeue, or Reject?

### 6.1. `defaultRequeueRejected` Defaults to `true`

With `SimpleMessageListenerContainer` or `DirectMessageListenerContainer` and `AcknowledgeMode.AUTO`, `defaultRequeueRejected` controls whether messages **rejected due to listener exceptions** are requeued. The default is usually **`true`**.

Loop-prone example:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BrokenPaymentsListener {

    @RabbitListener(queues = "payments.process.q")
    public void process(String body) {
        // Permanent error: this message can NEVER parse no matter how many retries.
        throw new IllegalArgumentException("Unsupported payment schema");
    }
}
~~~

If this `IllegalArgumentException` is not classified as fatal by the error handler and the container requeues, the broker redelivers endlessly. **A business-thrown `IllegalArgumentException` is not automatically treated as a fatal conversion error across all Spring AMQP versions.**

A cautious configuration to **prevent infinite requeues** when a DLX is configured:

~~~yaml
# application.yml — Spring Boot 3.x, standard auto-config listener factory
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
~~~

Or in Java configuration:

~~~java
factory.setDefaultRequeueRejected(false);
~~~

**Warning:** setting `defaultRequeueRejected=false` **does not create a DLQ**. If the source queue lacks a valid DLX/route, the broker may **discard the message** on `reject(false)`. That is how an infinite loop turns into **silent message loss** if broker setup is incomplete.

### 6.2. Two Special Exceptions That Override the Default

| Exception | Primary effect in Spring AMQP | When to use |
| --- | --- | --- |
| `AmqpRejectAndDontRequeueException` | Requests reject **without requeue** even if `defaultRequeueRejected=true`. | Permanently invalid schema, contract rejection, poison messages. |
| `ImmediateRequeueAmqpException` | Requests **requeue** even if `defaultRequeueRejected=false`. | Rare cases with a clear reason requiring immediate redelivery. |

Minimal classification example:

~~~java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PaymentErrorClassificationExample {

    @RabbitListener(queues = "payments.process.q")
    public void process(String body) {
        if (body.startsWith("BAD:")) {
            throw new AmqpRejectAndDontRequeueException(
                    "Permanent schema violation");
        }

        // Other errors require a bounded retry policy.
    }
}
~~~

The code above **demonstrates the exception mechanism** and should not be enabled simultaneously with `BrokenPaymentsListener` on the same queue: two listeners would compete for messages and muddy test observations. In production, validate payloads and throw proper domain errors rather than checking string prefixes.

**Do not abuse `ImmediateRequeueAmqpException` for transient errors.** When a downstream DB is down for 10 minutes, immediate requeueing will not heal the DB; it only fuels a retry storm. Use bounded backoff, pausing, delayed retry queues, or outbox/failure stores as appropriate.

### 6.3. `ConditionalRejectingErrorHandler`: Failures Before Entering the Listener

Spring AMQP defaults to **`ConditionalRejectingErrorHandler`** on listener containers. It classifies certain errors as **fatal**, such as:

- `org.springframework.amqp.support.converter.MessageConversionException` when the converter cannot parse the body.
- `org.springframework.messaging.converter.MessageConversionException` when Spring's conversion service cannot bind an argument.
- Missing/invalid method parameters, method argument validation errors, and listener invocation errors recognized by the framework as unrecoverable.

This explains the behavior:

~~~text
Message bytes fail to parse
  |
  v
MessageConverter throws BEFORE @RabbitListener method
  |
  v
ConditionalRejectingErrorHandler classifies as fatal
  |
  v
reject(no requeue) if policy/ACK mode allows
  |
  v
DLX or drop
~~~

Therefore **seeing no logs inside the listener method body** does not mean the consumer never received the message. Inspect container-level conversion/handler errors and Spring AMQP loggers.

Per Spring AMQP documentation, this handler also **discards fatal messages already carrying `x-death`** when they cycle back through a broker DLX loop (`discardFatalsWithXDeath`, enabled by default in supported releases). In that scenario, a message can be **discarded client-side** rather than returning to the DLQ as expected. Do not disable that safeguard just to let a poison message spin; inspect its history and fix the retry architecture.

Under `AcknowledgeMode.MANUAL`, certain fatal exceptions occurring **before the listener** are rejected separately by the framework even though the method never got a chance to ACK/NACK; exact behavior depends on Spring AMQP version and `ConditionalRejectingErrorHandler.rejectManual`. Never assume all exceptions in manual mode behave identically.

### 6.4. Never Mix Retryable and Permanent Errors

Classification examples:

| Error | Type | Priority action |
| --- | --- | --- |
| Malformed JSON, missing required fields | Permanent once schema is known | Do not loop-retry; `reject(false)` to DLQ/quarantine. |
| Unsupported event schema version | Permanent for current consumer | DLQ, contract alert, or deploy updated decoder. |
| Unauthorized tenant | Security/permanent | Reject/quarantine and audit; never reroute to another tenant. |
| DB timeout or exhausted connection pool | Transient | Retry with bounded backoff or delay; enforce idempotency. |
| Broker connection dropped | Transient transport | Connection/container recovery; outbox protects producers. |
| Downstream API rate limit | Transient | Delayed retry, jitter, concurrency cap; avoid tight loops. |
| Unique constraint shows `eventId` already processed | Valid duplicate when idempotent | Skip side effects and ACK cleanly. |
| KMS outage during decryption | Transient infrastructure | Bounded retry/backoff, retain message. |
| Invalid AEAD tag | Tampering/invalid payload | Reject/quarantine, alert; never brute-force keys. |

**Do not configure retryability solely on outer exception classes** if Spring wraps failures in `ListenerExecutionFailedException`. When configuring Spring Retry classifiers, traverse the cause chain (e.g., `traverseCauses=true` on `SimpleRetryPolicy`) and test wrapped exceptions.

## 7. Spring Retry: Retries Exhausted Yet DLQ Remains Empty

### 7.1. "Bounded Retry" Does Not Specify How It Ends

Diagram:

~~~text
listener advice:
  retry attempt #1 FAIL
  retry attempt #2 FAIL
  retry attempt #3 FAIL
  retry attempt #4 FAIL
          |
          v
   MessageRecoverer
          |
          +--> returns normally ---> listener container ACK ---> DLQ empty
          |
          +--> throws ARADRE -----> container reject(false) ---> DLX
          |
          +--> RepublishMessageRecoverer ---> app publishes to error exchange
                                               + container ACKs original
~~~

Spring AMQP's **default recoverer** on retry interceptors can **log a warning and consume the message** once attempts exhaust. The container then treats the delivery as handled and ACKs it. **This is the number-one cause to inspect when retries finish yet the DLQ stays empty.**

If you want **broker dead-lettering** after retries exhaust, configure a recoverer that **throws `AmqpRejectAndDontRequeueException`**:

~~~java
new RejectAndDontRequeueRecoverer()
~~~

If you want **the application to republish to an error exchange** with stack/error headers attached, use `RepublishMessageRecoverer`, understanding that **the original delivery is ACKed** when the recoverer succeeds. That path **differs** from broker DLX; do not expect the source queue's broker DLQ to also receive a copy.

### 7.2. Configuring Bounded Retries with `RejectAndDontRequeueRecoverer`

The snippet below uses Spring AMQP 3.2 with `spring-retry`. `maxAttempts(4)` means **at most four executions of the method in one retry cycle**, including the initial attempt—not "four retries plus the first attempt."

~~~java
// BoundedPaymentListenerConfiguration.java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.retry.interceptor.RetryOperationsInterceptor;

@Configuration(proxyBeanMethods = false)
public class BoundedPaymentListenerConfiguration {

    @Bean
    RetryOperationsInterceptor paymentRetryInterceptor() {
        return RetryInterceptorBuilder.stateless()
                .maxAttempts(4)
                .backOffOptions(200, 2.0, 1000)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build();
    }

    @Bean("boundedPaymentListenerFactory")
    SimpleRabbitListenerContainerFactory boundedPaymentListenerFactory(
            ConnectionFactory connectionFactory,
            RetryOperationsInterceptor paymentRetryInterceptor) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setDefaultRequeueRejected(false);
        factory.setConcurrentConsumers(1);
        factory.setAdviceChain(paymentRetryInterceptor);
        return factory;
    }
}
~~~

~~~xml
<!-- Maven, Spring Boot 3.x; version managed by Spring BOM. -->
<dependency>
    <groupId>org.springframework.retry</groupId>
    <artifactId>spring-retry</artifactId>
</dependency>
~~~

Listener referencing the right bean:

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BoundedPaymentListener {

    @RabbitListener(
        id = "boundedPayments",
        queues = "payments.process.q",
        containerFactory = "boundedPaymentListenerFactory"
    )
    public void process(Message message) {
        String body = new String(
                message.getBody(), StandardCharsets.UTF_8);
        if (body.startsWith("BAD:")) {
            throw new IllegalArgumentException(
                    "Permanently invalid payment test payload");
        }
        if (body.startsWith("TEMP:")) {
            throw new IllegalStateException(
                    "Simulated temporary DB outage");
        }
        // Production: validate, dedupe eventId, business DB transaction.
    }
}
~~~

**Sample outcomes:**

- `BAD:...`: in this simple config it still retries up to four times (suboptimal), then the recoverer forces `reject(false)` -> broker DLX.
- `TEMP:...`: retries up to four times with exponential backoff; if still failing, `reject(false)` -> DLX.
- Valid message -> method returns cleanly, container ACKs -> **does not enter DLQ**.

In production, never waste four attempts on **BAD/permanent** errors. Add an exception-classifying **`RetryPolicy`** traversing causes, or split handling so permanent errors reject without entering the retry interceptor. The key lesson here is ensuring a **terminal path** after retries that preserves messages via DLX.

**State limitation:** this is **stateless retry** within one delivery invocation; if the process crashes and the broker redelivers, attempt counters restart. For retry budgets spanning restarts, use stateful retry with a stable **message ID** or persistent DB retry tracking / bounded broker retry policies. Never treat `maxAttempts(4)` as "four attempts lifetime" if redelivery can occur.

### 7.3. Why Switching to `RepublishMessageRecoverer` Produces No `x-death`

~~~java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RepublishMessageRecoverer;
import org.springframework.retry.interceptor.RetryOperationsInterceptor;

RetryOperationsInterceptor republishOnFailure(
        org.springframework.amqp.rabbit.core.RabbitTemplate template) {
    return RetryInterceptorBuilder.stateless()
            .maxAttempts(4)
            .recoverer(new RepublishMessageRecoverer(
                    template, "payments.errors.x", "payment.failed"))
            .build();
}
~~~

Here the recoverer **publishes the failed message itself** to `payments.errors.x` (optionally adding error headers) and then ACKs the original delivery upon normal completion. The broker **did not dead-letter** the message, so **broker-generated `x-death` from DLX will not appear** from this republish alone.

**Reliability requirement:** if the error republish fails or is unroutable, work can be lost or duplicated depending on outcome. When confirmed error republishing is required, consider `RepublishMessageRecovererWithConfirms` with publisher confirms/returns and idempotency; monitor outcomes and verify your framework version/API.

Do not pair `RejectAndDontRequeueRecoverer` with expecting "`RepublishMessageRecoverer` plus automatic broker DLX" on the same recovery branch without clear design. They are **two distinct terminal strategies**.

### 7.4. Stateful Retry, Transactions, and `messageId`

When transactions start above the interceptor or require rollback between attempts, Spring AMQP offers **stateful retry**:

~~~java
RetryOperationsInterceptor statefulRetry =
        RetryInterceptorBuilder.stateful()
                .maxAttempts(4)
                .backOffOptions(500, 2.0, 5000)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build();
~~~

This replaces the stateless interceptor—**never use both simultaneously**. Stateful retry requires message identity, typically via `MessageProperties.messageId`. If a message lacks an ID, behavior may stop the consumer or reject depending on `statefulRetryFatalWithNullMessageId` and Spring AMQP version. Test thoroughly before production. If retry state must survive restarts/process crashes, remember a stateful interceptor may still hold retry context in JVM memory; use persistent attempt tracking or broker policies if required by contract.

With `channelTransacted` or DB transactions, **rollback does not automatically mean reject without requeue**: `defaultRequeueRejected`, exception types, recoverers, container transactions, and RabbitMQ transactions interact. Test under your **exact transaction setup** rather than extrapolating from a simple stateless example.

### 7.5. Batch Listener Retries Are a Different Problem

If a producer packs **multiple logical events into one physical message**, one `reject(false)` can dead-letter **the entire physical batch**. With consumer-side batching, retry interceptors struggle to isolate which single event failed; Spring AMQP advises caution with retries on batch listeners, as recovery may not work identically to single-message listeners.

When investigating "10 valid messages landed in the DLQ alongside 1 poison event," inspect `BatchingRabbitTemplate` and batch listener settings. Idempotency by `eventId` is mandatory if the entire batch redelivers.

## 8. DLX and DLQ: You Need the Complete Exchange–Binding–Queue Chain

A **DLX (Dead Letter Exchange)** is an ordinary RabbitMQ exchange used by a source queue to **republish dead-lettered messages**. A **DLQ (Dead Letter Queue)** is simply a queue bound to that DLX with a matching key; RabbitMQ does not automatically create a queue named `<original>.dlq`.

~~~text
Producer
  |
  | exchange=payments.events.x
  | routingKey=payment.created
  v
DirectExchange payments.events.x
  |
  | binding payment.created
  v
Queue payments.process.q
  |  x-dead-letter-exchange = payments.dead.x
  |  x-dead-letter-routing-key = payment.failed
  |
  | reject(false) / expired / maxlen / delivery_limit
  v
DirectExchange payments.dead.x
  |
  | binding payment.failed
  v
Queue payments.dead.q
~~~

For messages to reach the DLQ, **all of these must hold simultaneously**:

1. The source queue has an active DLX configuration.
2. An **actual** dead-letter trigger occurs on the source queue, such as reject/NACK with `requeue=false`.
3. The DLX **exists in the same vhost** with the right exchange type.
4. The routing key used during dead-lettering matches a binding to the DLQ.
5. The DLQ exists and is not immediately drained/expired by consumers, TTL, or policies.
6. Permissions, queue types, target availability, and dead-letter strategy allow forwarding.

Declaring `QueueBuilder.durable("payments.dead.q")` alone **is not enough**; that queue must have a **binding from the DLX**.

### 8.1. Complete Java Topology for Testing

~~~java
// PaymentDeadLetterTopology.java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class PaymentDeadLetterTopology {
    public static final String EVENTS_X = "payments.events.x";
    public static final String EVENTS_KEY = "payment.created";
    public static final String MAIN_Q = "payments.process.q";
    public static final String DLX = "payments.dead.x";
    public static final String DL_KEY = "payment.failed";
    public static final String DLQ = "payments.dead.q";

    @Bean
    Declarables paymentDeclarables() {
        DirectExchange events = new DirectExchange(EVENTS_X, true, false);
        DirectExchange dead = new DirectExchange(DLX, true, false);

        // Using x-arguments to demonstrate a self-contained topology.
        // In production, prefer RabbitMQ policies so DLX can be updated dynamically.
        Queue main = QueueBuilder.durable(MAIN_Q)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DL_KEY)
                .build();
        Queue failed = QueueBuilder.durable(DLQ).build();

        Binding workBinding = BindingBuilder.bind(main)
                .to(events).with(EVENTS_KEY);
        Binding deadBinding = BindingBuilder.bind(failed)
                .to(dead).with(DL_KEY);

        return new Declarables(
                events, dead, main, failed, workBinding, deadBinding);
    }
}
~~~

**Points to verify in this code:**

- `events` and `dead` are **two separate exchanges**; do not mix up their names.
- `main` sets **two DLX arguments**; `failed` is the terminal target queue and does not automatically need its own DLX.
- `deadBinding` must use `DL_KEY` matching `deadLetterRoutingKey(DL_KEY)`.
- The broker/router ignores Java class names and inspects only **exchange, routing key, queue, and vhost**.
- `BoundedPaymentListener` from Section 7 consumes from `MAIN_Q` once the queue exists.

**Production warning:** RabbitMQ recommends configuring DLX via **policies** rather than hardcoding queue `x-arguments`. Arguments declared on an existing queue cannot normally be altered via redeclare; changing Java code and restarting can trigger `PRECONDITION_FAILED - inequivalent arg` rather than updating DLX.

### 8.2. Configuring DLX with a RabbitMQ Policy

When a queue **does not hardcode** `x-dead-letter-exchange`/`x-dead-letter-routing-key`, you can apply a policy:

~~~bash
# Example for default vhost / and queue payments.process.q.
# Demo/test environment command; requires appropriate admin account.
rabbitmqctl set_policy payment-dlx '^payments\.process\.q$' \
  '{"dead-letter-exchange":"payments.dead.x","dead-letter-routing-key":"payment.failed"}' \
  --apply-to queues --priority 10
~~~

**Important:** this command is **illustrative**; never apply it to production without checking existing policies. Regex `^payments\.process\.q$` targets only the sample queue. Create the DLX and DLQ binding before any messages are dead-lettered.

If a queue already hardcodes `x-dead-letter-exchange` in its arguments, **arguments normally take precedence over user policies**. Adding a new policy while the queue keeps using the old DLX is a classic diagnostic trap.

Never delete a production queue just "to switch to a policy"; migrating from x-arguments to policies requires a planned **data/topology migration** with appropriate cutover/rollback.

### 8.3. Common DLX Misconfiguration Table

| Misconfiguration | Visible outcome | How to verify |
| --- | --- | --- |
| DLQ exists, source queue has no DLX | `Reject(false)` can discard messages. | Inspect **source queue arguments/policy**, not just the DLQ. |
| DLX missing when dead-lettered | At-most-once RabbitMQ DLX can **silently drop**. | `list_exchanges` in the right vhost, broker logs. |
| DLX exists without matching binding | DLQ receives nothing due to unroutable. | `list_bindings`, compare routing keys. |
| Wrong DLX type: fanout/direct/topic | Key matching differs from design. | `list_exchanges name type`. |
| Wrong `x-dead-letter-routing-key` | DLX publishes with wrong key; DLQ binds another. | Effective queue arguments/policy and bindings. |
| Dead-letter routing key omitted | DLX reuses original routing key. | Check whether DLQ binding matches original key. |
| DLQ lives in another vhost | DLX in source vhost cannot route across vhosts via normal bindings. | `rabbitmqctl ... -p /vhost`, verify vhosts. |
| User lacks permissions on source queue/DLX | Queue declarations may fail per RabbitMQ permission checks. | Logs for `ACCESS_REFUSED`, `list_permissions`. |
| Edited arguments on existing queue | Redeclare fails with `PRECONDITION_FAILED`. | Startup logs, effective queue arguments. |
| DLQ has an active consumer | DLQ depth is low/0 despite receiving messages. | Check DLQ consumers and ACK rates. |
| DLQ has TTL/max-length/auto-delete | Messages expire/drop or queue vanishes. | Queue policies, TTL, limits, consumer lifecycle. |
| Spring error recoverer ACKs first | No dead-letter event reaches the broker. | Check retry advice and recoverer. |
| Manual mode calls `basicAck` inside catch | Original delivery is ACKed. | Read ACK paths and settlement logs, not just exceptions. |

### 8.4. With DLX, Missing Routes Can Still Lose Messages

RabbitMQ dead-letters by default via **at-most-once republishing**; in a cluster, if the target is unavailable or rejects/unroutes the message, **data loss can occur**. Having a correctly named DLX/binding **is not an absolute storage guarantee**.

RabbitMQ **quorum queues** support **at-least-once dead-lettering**, retaining messages at the source until the dead-letter target confirms, subject to specific requirements (`dead-letter-strategy=at-least-once`, `overflow=reject-publish`, existing DLX, and version requirements). Never copy policies mechanically across classic/quorum queues; see Section 12.

### 8.5. Never Let a DLQ Dead-Letter Back to the Source Without Bounds

A broken setup:

~~~text
payments.process.q
   |
   +-- reject(false) --> retry.exchange --> payments.retry.q
                                              |
                                              +-- TTL --> payments.events.x
                                                          |
                                                          v
                                                  payments.process.q
~~~

This is a **retry cycle**, not a terminal DLQ. Failing messages spin forever. RabbitMQ detects certain **dead-letter cycles lacking consumer rejections**, yet you must never rely on that to cap attempts: retry cycles driven by consumer rejections continue spinning, and messages may drop under other conditions.

For delayed retries, design explicitly:

~~~text
attempt 1 -> retry 5s -> attempt 2
                       -> retry 30s -> attempt 3
                                     -> terminal DLQ
~~~

**Pick one reliable place to track retry counts** and enforce a cap rather than returning failing messages to the main queue infinitely.

## 9. Inspecting RabbitMQ Directly via CLI and Management

### 9.1. Collect State from the Right Vhost

For the default vhost `/`:

~~~bash
# Check queue type, message counts, consumers, and queue arguments.
rabbitmqctl list_queues -p / name messages_ready \
  messages_unacknowledged consumers arguments policy

# Verify exchanges exist with the right type.
rabbitmqctl list_exchanges -p / name type durable

# Verify source exchange, destination queue, and binding routing keys.
rabbitmqctl list_bindings -p / source_name destination_name routing_key

# Inspect policies on the vhost.
rabbitmqctl list_policies -p /

# Check node resource alarms.
rabbitmq-diagnostics alarms
~~~

Commands illustrate broker/container CLI usage; exact columns/formatting vary by version. Run `rabbitmqctl help <command>` when needed. On non-default vhosts, replace `-p /` with **the actual vhost your app connections use**; identically named queues in two vhosts are distinct queues.

In RabbitMQ Management UI, inspect:

1. **Queues** -> source queue -> **Arguments/Policy**, `Ready`, `Unacked`, `Consumers`.
2. **Exchanges** -> dead-letter exchange -> **Bindings**.
3. **Queues** -> DLQ -> message count / consumer count / TTL / arguments.
4. **Connections/Channels** -> app connections, activity, blocked status.
5. **Overview/Metrics** -> deliver, redeliver, ack, nack, publish, drop, and node alarms.

**Do not confuse current queue depth with DLQ history.** If a DLQ consumer continuously ACKs messages, `messages_ready=0` does not prove the DLQ never received anything.

### 9.2. Interpreting a "Redelivered" Message Sample

A message carries `redelivered=true` when the broker re-dispatches a previously delivered message. This flag **carries no attempt count**, reveals nothing about Spring Retry in-process attempts, and does not prove business logic ever ran.

When RabbitMQ dead-letters a message, AMQP 0-9-1 headers typically include `x-death` history with `queue`, `reason`, `count`, `exchange`, `routing-keys`, and timestamps per version format. This reveals **which queue dead-lettered the message and why**.

Condensed example:

~~~text
headers:
  x-first-death-queue: payments.process.q
  x-first-death-reason: rejected
  x-first-death-exchange: payments.events.x
  x-last-death-queue: payments.process.q
  x-last-death-reason: rejected
  x-death:
    - queue: payments.process.q
      reason: rejected
      count: 2
      exchange: payments.events.x
      routing-keys: [payment.created]
~~~

`x-death` **does not increment on every `basic.nack(requeue=true)`**—it records **dead-letter events**, not every redelivery. Entries can also collapse by **(queue, reason)** pair rather than appending one entry per cycle. Therefore:

- `x-death.count=2` does not prove the listener was invoked only twice.
- `redelivered=true` without `x-death` does not prove DLX is broken; the message may simply have been requeued.
- Correlate **consumer attempts, broker outcomes, producer republishes, and business `eventId`**.

### 9.3. From RabbitMQ 4.0 Onward: Never Forge `x-death` Client-Side

From RabbitMQ 4.0 onward, **client-published `x-death` headers are not trusted as broker-generated dead-letter history**. Applications republishing messages for delayed retries must not copy/edit `x-death` to act as a retry counter.

Starting in **Spring AMQP 3.2**, `MessageProperties` provides `retryCount` (header `retry_count`) for broker-assisted retries: when the header is absent and server DLX history exists, the framework can derive counts from `x-death`; when **the app republishes itself**, it must **explicitly increment the retry count** in its controlled flow.

Conceptual snippet:

~~~java
Long attempts = message.getMessageProperties().getRetryCount();
if (attempts < 3L) {
    message.getMessageProperties().incrementRetryCount();
    // Controlled republish + confirm + outbox if needed.
} else {
    // Terminal: reject(false) or publish to failure store
    // without forming an infinite retry cycle.
}
~~~

**Note:** this API exists only in Spring AMQP versions supporting `retry_count`; do not paste it into older versions expecting it to work. This is only an **algorithm fragment** without persistence/confirm/ACK handling. If republishing succeeds and you then ACK the original, handle crash windows between the two steps to avoid lost or duplicated work.

## 10. Manual ACK: One Bad Line Can Trigger a Retry Storm

In `AcknowledgeMode.MANUAL`, the consumer explicitly calls `basicAck`, `basicNack`, or `basicReject` using the received **delivery tag**. A classic bug:

~~~java
try {
    paymentService.process(payload);
    channel.basicAck(tag, false);
} catch (Exception ex) {
    channel.basicNack(tag, false, true);  // requeue=true for EVERY error
}
~~~

If `payload` permanently violates schema, the broker receives `basicNack(..., requeue=true)` forever. **DLX never triggers** because requeue was requested; even a perfectly named DLQ will stay empty.

The opposite bug:

~~~java
try {
    paymentService.process(payload);
} catch (Exception ex) {
    log.error("Failure", ex);
}
channel.basicAck(tag, false);   // ACKs even after business failure
~~~

The message is removed from the queue; **DLQ stays empty** because you ACKed it.

### 10.1. Clear Branching Pattern for Manual ACK

~~~java
// ManualPaymentListenerConfig.java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ManualPaymentListenerConfig {
    @Bean("manualPaymentListenerFactory")
    SimpleRabbitListenerContainerFactory manualPaymentListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(10);
        return factory;
    }
}
~~~

~~~java
// ManualPaymentListener.java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualPaymentListener {

    @RabbitListener(
        queues = "payments.process.q",
        containerFactory = "manualPaymentListenerFactory"
    )
    public void handle(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String body = new String(
                message.getBody(), StandardCharsets.UTF_8);

        // Illustrative only; production must validate schema fully.
        if (body.startsWith("BAD:")) {
            // Poison message -> DLX when queue is properly configured.
            channel.basicReject(tag, false);
            return;
        }

        // For transient DB errors: DO NOT default to infinite nack(true).
        // Let exception propagate if container policy is tested,
        // or route to delayed retry with confirms and a terminal DLQ.
        processBusinessOnce(body);
        channel.basicAck(tag, false);
    }

    private void processBusinessOnce(String body) {
        // Replace with DB transaction + unique eventId/inbox.
    }
}
~~~

**Safety notes:**

- This example is an **alternative** to `BoundedPaymentListener` in Section 7; **do not run both listeners on the same queue** if you want deterministic test behavior.
- If `processBusinessOnce` throws, the container handles the exception per active policy/error handler; test manual mode explicitly so deliveries are not left unacked or unexpectedly requeued.
- Once `basicReject` or `basicAck` is called, **do not also throw** the same error if the container might settle the delivery a second time.
- With `basicNack(tag, multiple, requeue)`, `multiple=true` affects all unacked delivery tags **up to `tag`** on that channel. Never use `multiple=true` carelessly when processing concurrently.
- `AcknowledgeMode.NONE` is completely different: the broker auto-acks on dispatch, and listener exceptions will not trigger broker DLX automatically.

**For most business applications**, `AUTO` combined with a retry interceptor / exception classifier is easier to govern safely than hand-rolled manual ACKs unless you have specialized settlement requirements and thorough tests.

### 10.2. Catching and Returning Normally Also Causes an "Empty DLQ"

Even under `AUTO`:

~~~java
@RabbitListener(queues = "payments.process.q")
public void onMessage(String event) {
    try {
        paymentService.process(event);
    } catch (Exception ex) {
        log.warn("Payment processing failed", ex);
        // Swallows exception and RETURNS normally.
    }
}
~~~

The container sees the listener **return normally** and ACKs the message. If retry or DLQ handling is required, never swallow failures like this without recording them to a verified persistent failure store.

### 10.3. Error Handlers and Retry Advice Can Mask Original Exceptions

A `@RabbitListener(errorHandler = "...")` or container `ErrorHandler` can:

- Convert an exception into a return value/reply.
- Throw a completely different exception type.
- Treat the error as handled.
- Alter reject/requeue outcomes depending on version and mechanism.

When investigating, inspect **the listener code, retry advice chain, `RabbitListenerErrorHandler`, and container `errorHandler` together**. Never assume the broker received `basic.reject` solely from reading a stack trace inside the business service.

## 11. Case Studies: Recognizing Each Failure Pattern

### Case A — Immediate Requeue After Every Exception

**Symptoms:**

~~~text
10:00:00.100 process eventId=evt-17 failed: IllegalArgumentException
10:00:00.103 process eventId=evt-17 failed: IllegalArgumentException
10:00:00.106 process eventId=evt-17 failed: IllegalArgumentException
...
RabbitMQ: deliver/redeliver rate spikes, DLQ depth = 0
~~~

**Hypothesis:** `defaultRequeueRejected=true` and exception is not classified fatal; or manual `basicNack(..., true)`. **Verification:** inspect factory, error handler, ACK mode, manual channel calls, and redelivery metrics; test one poison message against a test broker.

**Remediation:** separate permanent vs transient errors; reject permanent failures with `requeue=false` into DLX/DLQ and keep idempotency. Use bounded backoff for transient errors rather than thousands of immediate requeues.

### Case B — Spring Retry Runs Four Times Then Message Vanishes

**Symptoms:**

~~~text
evt-21 attempt=1 error=DBTimeout
evt-21 attempt=2 error=DBTimeout
evt-21 attempt=3 error=DBTimeout
evt-21 attempt=4 error=DBTimeout
retry exhausted, WARN logged
main queue decreases; DLQ remains empty
~~~

**Hypothesis:** the default `MessageRecoverer` or a custom recoverer logged and returned normally, causing the container to ACK the original delivery.

**Remediation:** for broker DLX, configure `RejectAndDontRequeueRecoverer` (with valid DLX). For app-level republishing, use an explicit error exchange with confirms and understand that the source queue's broker DLQ will stay empty.

### Case C — Container Rejects (`false`), Misspelled DLX Name

**Symptoms:** container logs show reject without requeue, main queue shrinks, DLQ receives nothing. Queue arguments point to `payments.dead.events` while the actual exchange is `payments.dead.x`.

**Cause:** broker tries to dead-letter to a nonexistent exchange. Under at-most-once semantics, the message is dropped.

**Remediation:** inspect **effective queue arguments/policies**, fix the DLX name via a controlled topology migration, and ensure the exchange and DLQ binding are pre-provisioned. **Fixing the binding cannot recover already-dropped messages**; replay from an outbox or trusted source if available.

### Case D — DLX Exists, Yet No Matching Binding

~~~text
source queue x-dead-letter-routing-key = payment.failed
DLX type: direct
DLQ binding routing key = payment.failure  <-- mismatch!
~~~

Producer and listener run fine, yet the broker drops dead-lettered messages because **the DLX has no matching route**. Fix the binding to `payment.failed`; do not blindly switch the DLX to fanout "just to be safe" if that leaks messages to unauthorized queues.

### Case E — Restarted App After YAML Edit, Yet DLX Stays Old

**Symptoms:** Java `QueueBuilder` changed to `payments.dead.v2.x`; startup logs show `PRECONDITION_FAILED - inequivalent arg 'x-dead-letter-exchange'`, and consumers fail to open channels as expected.

**Cause:** the queue already exists with different arguments. RabbitMQ refuses to redeclare an existing queue with incompatible properties.

**Remediation:** never delete/purge a production queue to force argument changes. Prefer RabbitMQ policies for DLX in new designs, or perform a managed migration to a new queue while preserving old messages and rollback paths.

### Case F — The "DLQ" Is Actually a TTL Retry Queue

~~~text
work.q -> retry.q (TTL = 5s) -> work.q -> retry.q -> ...
~~~

`retry.q` looks empty most of the time because messages expire and return to `work.q`, with no **terminal DLQ** anywhere. That is an infinite delayed-retry loop.

**Remediation:** separate **retry queues** from the **terminal DLQ**, cap attempts using reliable metadata/persistent state or broker-supported limits, and route exhausted messages to the terminal DLQ instead of back to `work.q`.

### Case G — Quorum Queue Exceeds Delivery Limit Without a DLX

RabbitMQ **4.0+ quorum queues** enforce a **default delivery limit of 20** per RabbitMQ docs. When messages redeliver repeatedly past that limit, the broker can **drop messages** if no DLX is configured. Consequently the exact same app behaves very differently on classic vs quorum queues.

**Remediation:** check queue type, broker version, effective `delivery-limit`, and DLX configuration. Where dead-letter delivery must be protected, evaluate at-least-once dead-lettering separately.

### Case H — Fatal Conversion Error Already Carrying `x-death`

A message cycled from retry/DLX back into the main queue carrying `x-death`; its JSON/content encoding is still invalid. `ConditionalRejectingErrorHandler` can **discard fatal messages that already carry `x-death`** to prevent an infinite DLX cycle. Operators observe messages "disappearing" with an empty DLQ despite handler logs.

**Remediation:** trace the source of poison messages, check Spring warnings, break unbounded retry cycles, and store failure records safely. Do not disable `discardFatalsWithXDeath` without designing terminal handling.

### Case I — DLQ Receives Messages Yet Another Consumer Immediately ACKs Them

The DLQ has `Consumers > 0` and a "DLQ processor" ACKs or republishes messages immediately. Seeing queue depth 0 at query time does not prove DLX failed.

**Remediation:** inspect DLQ processor logs/metrics, failure stores, redrive history, and ACK rates. Never randomly stop a production DLQ consumer if it serves an active recovery workflow.

### Case J — Two Retry Layers Multiply Total Executions

~~~text
Spring Retry: 4 attempts per delivery
RabbitMQ broker retry: 5 deliveries
Potential listener invocations: up to 4 x 5 = 20
~~~

This is an **illustrative count for that exact configuration**, excluding reconnects, replays, and producer retries. No infrastructure layer knows the "system-wide retry budget" when each layer maintains its own independent counter.

**Remediation:** define a unified **retry budget** per event listing every layer and terminal condition; measure by `eventId`/logical operation rather than broker `redelivered` flags alone.

## 12. Quorum Queues: Delivery Limit and At-Least-Once Dead-Lettering

### 12.1. How Do They Differ from Classic Queues?

| Feature | Classic queue | Quorum queue |
| --- | --- | --- |
| Broker default `delivery-limit` of 20 in RabbitMQ 4.0+? | Not under the same quorum semantics. | **Yes**, per RabbitMQ 4.0+ docs. |
| Repeated NACK `requeue=true` | Can spin infinitely without app limits. | Has delivery-limit support, though policy, error type, and version matter. |
| Standard DLX dead-lettering | At-most-once by default. | At-most-once by default; configurable for at-least-once. |
| Automatically guarantees DLQ never loses messages? | **No.** | **Not automatically**; requires at-least-once config and prerequisites. |

**Upgrade note:** RabbitMQ 3.x quorum queues have different default delivery-limit behavior from RabbitMQ 4.0. Staging on 3.x may requeue "forever" while production on 4.x drops after the limit. Record **broker version + queue type + effective policy** in every incident report.

### 12.2. At-Least-Once Dead-Lettering Requires Specific Prerequisites

RabbitMQ quorum queues can retain dead-lettered messages at the source and **delete them only after the dead-letter target confirms**. An illustrative RabbitMQ policy definition might require:

~~~json
{
  "dead-letter-exchange": "payments.dead.x",
  "dead-letter-routing-key": "payment.failed",
  "dead-letter-strategy": "at-least-once",
  "overflow": "reject-publish",
  "max-length": 100000
}
~~~

This is an **illustrative policy definition**, not `application.yml`. Full prerequisites depend on broker version, required feature flags, a quorum source queue, and a valid target DLX/queue. Never apply it directly to production without verifying broker support, queue limits, and target health.

**Key trade-off:** when the DLQ/target cannot accept messages, the source quorum queue **retains dead-lettered deliveries**; they continue consuming resources and count toward queue limits. During prolonged target outages, the source queue can fill up and reject new publishes. At-least-once dead-lettering reduces transfer data loss, yet **is not free**.

### 12.3. When the Target DLQ Lacks Quorum or a Route

Under at-least-once, the broker logs inability to forward dead-letters when:

- The DLX was deleted.
- The DLX has no binding to a destination queue.
- The target queue's quorum is unavailable.
- Source/target hit limits or node/network state blocks confirmation.

Messages **stay at the source** and retry forwarding later instead of appearing immediately in the DLQ. Watch **broker logs, pending dead-letters, source queue metrics, and target availability**, not only DLQ depth.

**Never equate** a quorum queue's delivery limit with `RetryInterceptorBuilder.maxAttempts`. One counter lives on the broker while the other lives in the consumer JVM; coordinate them explicitly if an end-to-end business limit is required.

## 13. Integration Testing: Poison Messages Must Reach the DLQ

### 13.1. Preparing an Isolated Environment

A proper diagnostic test uses a **test broker** and a small isolated topology, never a production queue. To reproduce, use:

- Java 17, Spring Boot **3.1+**, `spring-boot-starter-amqp`, and `spring-retry`.
- `spring-boot-starter-test` (JUnit 5), `spring-boot-testcontainers`.
- Compatible `org.testcontainers:rabbitmq` and `org.testcontainers:junit-jupiter`.
- RabbitMQ 4.x in Testcontainers.

Illustrative Maven test dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.retry</groupId>
        <artifactId>spring-retry</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-testcontainers</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>rabbitmq</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Place the Java examples from Sections 7 and 8 inside a demo/test module. **Enable only `BoundedPaymentListener`** during this test—never run it simultaneously alongside `BrokenPaymentsListener`, `PaymentErrorClassificationExample`, or `ManualPaymentListener` on `payments.process.q`.

### 13.2. Testcontainers Context Importing Only Required Components

~~~java
// PaymentRetryDlqIntegrationTest.java
import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Import;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@SpringBootTest(classes = PaymentRetryDlqIntegrationTest.TestApp.class)
class PaymentRetryDlqIntegrationTest {

    @Container
    @ServiceConnection
    static RabbitMQContainer rabbit =
            new RabbitMQContainer("rabbitmq:4.1-management");

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @EnableRabbit
    @Import({
        PaymentDeadLetterTopology.class,
        BoundedPaymentListenerConfiguration.class,
        BoundedPaymentListener.class
    })
    static class TestApp {
    }

    @Autowired
    RabbitTemplate rabbitTemplate;

    @Test
    void poisonMessageIsDeadLetteredAfterBoundedRetries() {
        String payload = "BAD:evt-501";

        rabbitTemplate.convertAndSend(
                PaymentDeadLetterTopology.EVENTS_X,
                PaymentDeadLetterTopology.EVENTS_KEY,
                payload);

        // No @RabbitListener on the DLQ in this test; polling is for testing only.
        Message dead = rabbitTemplate.receive(
                PaymentDeadLetterTopology.DLQ, 15_000);

        assertNotNull(dead, "Poison message did not arrive at DLQ");
        assertEquals(payload,
                new String(dead.getBody(), StandardCharsets.UTF_8));

        // Header added by RabbitMQ on broker DLX, not app republish.
        Object deaths = dead.getMessageProperties()
                .getHeaders().get("x-death");
        assertNotNull(deaths, "Expected broker-generated x-death history");
    }
}
~~~

**Runtime prerequisites:** Docker/Testcontainers must be available with permission to launch containers. In simple tests, Boot's `RabbitAdmin` declares exchanges/queues/bindings before the listener starts consuming; if startup/declaration fails, fix the topology rather than adding `Thread.sleep(30000)`.

**Critical note:** `RabbitTemplate.receive(DLQ, timeout)` performs **consumer polling**, removing the message from the DLQ and—depending on template settings—**ACKing/deleting the delivery**. That is appropriate for **isolated tests**, never for "peeking" at messages in a **production DLQ** without evidence-preservation procedures.

### 13.3. Expected Outcomes

| Condition | Message path | Assertion |
| --- | --- | --- |
| `BAD:evt-501` | Listener fails -> retry interceptor max 4 attempts -> `RejectAndDontRequeueRecoverer` -> broker DLX. | DLQ has body and broker-added `x-death`. |
| `GOOD:evt-502` | Listener succeeds -> container ACK. | Source queue drains; event absent from DLQ. |
| `TEMP:evt-503` with persistent simulated DB outage | Retries with backoff -> exhausts attempts -> `reject(false)`. | DLQ receives event; no infinite hot loop. |
| Recoverer configured only to log and return | Retries exhaust yet container ACKs. | Main queue drains, **DLQ stays empty**. |
| Omit `deadBinding` or use wrong `DL_KEY` | Broker cannot route dead-letter. | DLQ stays empty; test catches broken topology. |
| Set `defaultRequeueRejected=true` and remove retry/terminal recoverer | Poison message requeues continuously. | Redelivery rate spikes; test **must enforce timeouts and stop the consumer**. |

**Never create infinite loops on a shared test broker** just to prove the bug. Compare small bounded attempt counts with an `AtomicInteger`, or run inside a resource-capped container and stop the consumer immediately after observing. Never put destructive fault-loop tests into CI targeting shared environments.

### 13.4. Add a Test Separating DLX from Application Republish

A separate test (separate context/recovery bean) can swap `RejectAndDontRequeueRecoverer` for `RepublishMessageRecoverer`:

~~~text
Original queue: payments.process.q
Error exchange: payments.errors.x
Error queue: payments.errors.q

Expected:
  error queue receives message with application-added exception headers
  original delivery is ACKed if republish succeeds
  original broker DLQ remains empty for this failure path
~~~

For critical applications, prefer `RepublishMessageRecovererWithConfirms` or an equivalent outcome-checked mechanism, then assert the application error queue and failure records. Do not require `x-death` along this republish path.

### 13.5. Test Transactions and Fail-After-Commit

Another vital test:

1. Consumer receives event with `eventId=evt-600`.
2. Database transaction writes the payment and inbox marker and commits.
3. Simulate consumer crash / lost channel **before the broker receives the ACK**.
4. Broker requeues/redelivers the event.
5. Consumer detects duplicate via unique `eventId`, skips charging again, and ACKs the new delivery.

Test harnesses alone only prove methods were called; to prove reliability, **assert database side effects**. When simulating crashes, avoid hardcoded sleeps; use test hooks/latches or test process control to hit the exact timing window.

## 14. Observability: Every Retry Layer Must Be Visible

### 14.1. Structured Logging

Example diagnostic event:

~~~json
{
  "timestamp": "2026-11-26T03:40:00Z",
  "level": "WARN",
  "event": "amqp.consumer.delivery_failed",
  "service": "payments-service",
  "broker": "orders",
  "vhost": "/",
  "queue": "payments.process.q",
  "eventId": "evt-501",
  "messageId": "evt-501",
  "redelivered": true,
  "ackMode": "AUTO",
  "retryLayer": "spring-retry",
  "errorCategory": "invalid_schema",
  "action": "reject_without_requeue"
}
~~~

This is an **application-proposed log schema**, not automatically emitted by RabbitMQ/Spring AMQP. Never log bodies containing account numbers, tokens, PII, raw exceptions leaking PII, or entire DLQ payloads. `eventId` may require masking or opaque IDs per security policy.

**Emit consistent fields**—`queue`, `eventId`, `exception_class`, `retryLayer`, and `action`—across retry listeners, recoverers, consumer settlement, and DLQ redrives. If each layer uses different field names, troubleshooting degrades into reading hundreds of stack trace lines without knowing which failure triggered the requeue.

### 14.2. Metrics to Measure

| Proposed metric (custom application) | Low-cardinality tags | Purpose |
| --- | --- | --- |
| `app_amqp_listener_attempts_total` | `queue_group`, `error_category`, `result` | Actual handler invocations, which can exceed deliveries. |
| `app_amqp_retry_exhausted_total` | `queue_group`, `retry_strategy` | Counts of exhausted Spring Retry budgets. |
| `app_amqp_recoverer_outcomes_total` | `recoverer_type`, `outcome` | Distinguishes default log-and-ACK from reject/republish. |
| `app_amqp_terminal_reject_total` | `queue_group`, `reason` | Tracks `reject(false)` executions. |
| `app_amqp_business_duplicates_total` | `operation_group` | Tracks redeliveries blocked from duplicating side effects. |
| `app_amqp_business_pending_age_seconds` | `operation_group` | Surfaces abandoned work even when queues ACKed. |

These are **illustrative application-defined metric names**, not built-in Spring Boot or RabbitMQ exporter names. Never use `eventId`, raw `customerId`, or exception messages as metric tags, as time-series cardinality will explode.

On the RabbitMQ layer, also track:

- Ready, unacked, and consumers for **both source and DLQ**.
- Deliver, redeliver, ack, nack, and reject rates.
- Queue ingress/egress and DLX routing activity where exposed by exporter/Management.
- Quorum source queue delivery limit / pending dead-letters where supported.
- Memory/disk alarms, blocked connections, channel closures, and node availability.

Exact metric names vary by RabbitMQ exporter / Prometheus plugin and version. Never assume `rabbitmq_queue_redeliver_total` or a `broker` tag exists everywhere; verify against your deployed exporter and add stable scrape labels if needed.

### 14.3. Meaningful Alerts

| Signal | Alert guidance |
| --- | --- |
| Sustained spike in redelivery rate with flat business completions | Suspect **requeue loop** or downstream outage; investigate immediately. |
| `retry_exhausted_total` rising while DLQ ingress = 0 | Check default recoverer ACK, manual acks, DLX/bindings, and DLQ consumers. |
| Oldest DLQ message age exceeds SLO | Failed work is not being triaged/redriven in time. |
| Ready/unacked spike alongside DB errors | Downstream bottleneck; apply backpressure/backoff. |
| Rising fatal conversion errors and `discardFatalsWithXDeath` | Schema/encoding drift or broker retry cycle; stop silent message drops. |
| Rising quorum at-least-once dead-letter pending | DLX target unavailable/unroutable or resource/permission limits hit. |
| Many duplicate events caught by DB inbox | Broker redeliveries or producer republishes happening; review retry budgets and confirm handling. |

**Never write alerts assuming "DLQ = 0 means healthy."** An empty DLQ can mean zero errors—or it can mean **messages were silently ACKed or dropped**. Cross-check source counts, outbox/inbox tables, and business state to tell which is true.

## 15. Safe Recovery and Redrive After Fixing the Bug

Moving messages from the DLQ back to the main queue is not simply republishing raw bodies:

~~~text
Business source/outbox
          |
          v
     Producer eventId
          |
          v
       Main queue
          |
          +---- temporary outage ------> retry with budget
          |
          +---- permanent failure -----> terminal DLQ
                                           |
                                           v
                                   Triage + diagnosis
                                           |
                                  fix schema/service/config
                                           |
                                           v
                                 Controlled redrive job
                                           |
                             confirm + audit + rate limit
                                           |
                                           v
                                Main queue, same eventId
                                           |
                                           v
                                  Idempotent consumer
~~~

### 15.1. Before Redriving Any Message

1. Confirm **the root cause is fixed**; otherwise messages will fail again and bounce right back to the DLQ.
2. Check whether the business event still needs execution; some events may have committed before an ACK was lost, or been cancelled by business rules.
3. Verify `eventId`/`businessOperationId`, tenant, `eventType`/`schemaVersion`, business expiration, and target permissions.
4. Determine the **original exchange and routing key** from a reliable source. If the DLX changed the routing key to `payment.failed`, do not mistakenly publish that key back to the main exchange.
5. Preserve the business ID so idempotent consumers stay safe. If schema transformation is needed, use an **explicit upcaster/migration** without altering event semantics.
6. Cap rate, concurrency, and attempts to avoid a DLQ storm from replaying everything at once.
7. Monitor publisher confirms/returns and record a **persistent redrive audit trail**; never treat an API send call as consumer completion.
8. Record outcomes—**success**, **already processed**, **still failing**, **quarantined**, **unknown**—and reconcile.

### 15.2. Inbox Idempotency Prevents Duplicate Side Effects

PostgreSQL table example:

~~~sql
CREATE TABLE processed_payment_events (
    consumer_name TEXT NOT NULL,
    event_id      TEXT NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

During processing:

~~~sql
INSERT INTO processed_payment_events(consumer_name, event_id)
VALUES ('payment-processor', :event_id)
ON CONFLICT DO NOTHING;
~~~

If **one row** inserts, apply business mutations and the inbox marker **inside the same DB transaction**. If zero rows insert because the key exists, treat as a duplicate and skip new side effects. If the transaction rolls back, both inbox and business state roll back together.

**Never insert into the inbox table only after sending emails or charging cards**, because crashing in between causes duplicate side effects. For external non-DB side effects, pair with downstream idempotency keys or compensating/reconciliation workflows.

### 15.3. DLQ Redrive Must Not Create a New Business Message

Example:

~~~text
eventId                = evt-900
original exchange      = payments.events.x
original routing key   = payment.created
business operation     = authorize-payment-900

DLQ delivery route     = payments.dead.x / payment.failed

Redrive:
  new AMQP publish attempt -> payments.events.x / payment.created
  same eventId             -> evt-900
  same business operation  -> authorize-payment-900
~~~

If publishing succeeds yet the consumer rejects again, investigate instead of auto-redriving forever. Enforce a **controlled redrive budget**, with audit records stored independently of `x-death` and JVM memory.

### 15.4. Quarantine Differs from DLQ

A DLQ is a general error queue for investigation, yet not every failed message should be eligible for automated replay. Messages involving:

- Suspected fraud.
- Invalid signatures/MACs or GCM authentication tags.
- Unauthorized tenants.
- Expired or cancelled business operations.
- Event schemas lacking a reliable conversion path.

...belong in a **quarantine** or persistent failure store with restricted access and explicit approval before redrive. Never automatically dump untrusted messages back onto the main queue simply because the main queue emptied.

## 16. Controlled Diagnostic Lab

**Context:** `payments-service` uses `RabbitTemplate`, exchange `payments.events.x`, queue `payments.process.q`, and `@RabbitListener`. Operations reports two issues: `BAD:evt-701` ran thousands of times, while `TEMP:evt-702` vanished after four retries leaving an empty DLQ.

### 16.1. Setup

1. Launch a test RabbitMQ via Testcontainers with exchanges/queues/bindings from `PaymentDeadLetterTopology`.
2. Write a listener throwing `IllegalArgumentException` on `BAD:...` and `IllegalStateException` on `TEMP:...`.
3. Configure the listener container in `AUTO` mode; log/metric `eventId` and `error_category`.
4. Note queue type (**classic or quorum**), RabbitMQ version, and active policies.

### 16.2. Experiment 1 — Infinite Requeue

In an **isolated test environment**, run a listener **without a retry interceptor** and with `defaultRequeueRejected=true`. Publish `BAD:evt-701`.

Observe over a **short, bounded window**:

- The listener fires continuously.
- Redelivery rate spikes.
- `redelivered=true` appears after the initial delivery.
- `x-death` stays absent if only NACK `requeue=true` occurred.
- DLQ stays empty since no dead-letter event happened.

**Stop the consumer after observing**—do not let the loop run indefinitely. Next, set `defaultRequeueRejected=false`, confirm DLX/bindings are configured, and publish a **new event ID** to verify the message lands in the DLQ.

### 16.3. Experiment 2 — Retries Exhausted Yet Original ACKed

Switch the listener factory to `RetryInterceptorBuilder.stateless().maxAttempts(4)`, testing first with the default recoverer or one that logs and returns.

Observe:

- The method runs up to four times in the retry cycle.
- Once the recoverer handles and returns, the container ACKs the original delivery.
- `payments.dead.q` receives nothing despite listener failures.

Switch to `RejectAndDontRequeueRecoverer`, re-run with a **new event ID**, and verify:

- The original delivery receives `reject(false)` after exhaustion.
- DLQ receives the message with `x-death` reason `rejected`.
- Infinite retries stop for that delivery (in a cycle-free topology).

### 16.4. Experiment 3 — Wrong Dead-Letter Binding

On the test broker, bind the DLX with key `payment.failure` while the source queue configures dead-letter routing key `payment.failed`. Publish a poison event.

Observe the DLQ receives nothing even though the message was not requeued. Run `list_bindings` and inspect `x-dead-letter-routing-key` to spot the mismatch. **Never delete a live production queue** to change arguments; use a fresh test vhost/queue for the lab.

### 16.5. Experiment 4 — Looping TTL Retry Queue

Create `retry.1s.q` with TTL dead-lettering back to the main exchange. Intentionally omit a terminal DLQ to observe messages looping back to the main queue. In the test, enforce an **app-level attempt cap** or stop manually after a few rounds.

Then add a **terminal DLQ** and track attempts via reliable metadata/persistent state. Verify permanent errors terminate in the DLQ after the configured rounds rather than returning to the main queue.

### 16.6. Experiment 5 — Quorum Delivery Limit

Create an isolated **quorum queue** in RabbitMQ 4.x with a low test-only `delivery-limit`, wired with DLX/binding to a terminal DLQ. Run a listener that rejects/requeues and observe behavior past the limit.

Compare against a classic test queue using the same producer/consumer, noting differences. Never skip app-level idempotency and retry budgets assuming quorum queues will "stop loops for you."

### 16.7. Expected Outcomes Matrix

| Scenario | Source queue | DLQ | Decisive indicator |
| --- | --- | --- | --- |
| Infinite NACK `requeue=true` | Message stays ready/unacked continuously | Empty | Redelivery rate and listener attempts climb. |
| Retry + default log/return recoverer | Drains after exhaustion | Empty | Original ACKed; no broker DLX event. |
| Retry + `RejectAndDontRequeueRecoverer` + valid DLX | Drains after exhaustion | Receives message | `x-death.reason=rejected`. |
| `Reject(false)` with missing DLX | Drains; drop risk | Empty | Queue arguments name wrong exchange. |
| `Reject(false)` with wrong DLX binding | Drains; drop risk | Empty | Dead-letter key mismatches binding. |
| DLQ has an auto-ACKing consumer | DLQ drains immediately | Appears empty on glance | DLQ consumer/ACK rate rises. |
| Unbounded TTL retry cycle | Keeps returning | Terminal DLQ empty | `x-death` shows dead-letters cycling across queues. |
| Quorum delivery limit with DLX | Ends after broker limit | May receive message | `delivery_limit`, broker policy/version. |
| Quorum at-least-once, DLQ target unavailable | Source retains pending dead-letters | Not yet in DLQ | Broker logs and source queue resource usage. |

## 17. Self-Check Questions

**Q1.** The listener throws repeatedly and RabbitMQ redelivers continuously. Why might the DLQ be empty?

**Answer:** If the container or manual code sends `basicNack/basicReject` with `requeue=true`, the message returns to the main queue and **has not been dead-lettered**. Check ACK mode, `defaultRequeueRejected`, and exception/retry policies.

**Q2.** Does `defaultRequeueRejected=false` guarantee messages enter the DLQ?

**Answer:** **No.** It only controls requeue on error; the source queue still needs a DLX, an existing exchange, matching routing key/binding, and an available target. Without them, messages can be discarded.

**Q3.** Spring Retry ran `maxAttempts(4)`; why did the message vanish afterward while the DLQ stayed empty?

**Answer:** The retry interceptor likely invoked its default recoverer, which **logs and returns**, prompting the container to ACK the original delivery. To broker dead-letter after exhaustion, use `RejectAndDontRequeueRecoverer`; for app-level error queues, use `RepublishMessageRecoverer` with proper confirmations.

**Q4.** Can `redelivered=true` tell you how many times a message was retried?

**Answer:** No. It is a boolean hint, not a counter. `x-death` tracks dead-letter history, **not immediate requeues**; use attempt metrics and `eventId` for full visibility.

**Q5.** The broker dead-letters from the source with key `payment.failed`, while the DLQ binds `payment.failure`. What happens?

**Answer:** On a direct DLX, no binding matches so the message **does not route to the DLQ**. Under at-most-once semantics, it can be lost. Fix the binding/key and verify active policies/arguments.

**Q6.** When the DLQ receives nothing, should you add a `@RabbitListener` on the DLQ to "activate" it?

**Answer:** No. Queues receive messages **without any consumer**; adding a listener may even ACK messages immediately, leaving the DLQ empty and hiding evidence. Check DLX, bindings, and dead-letter triggers first.

**Q7.** Why can `MessageConversionException` reject a message even though the `@RabbitListener` method never ran?

**Answer:** Conversion happens before the method; `ConditionalRejectingErrorHandler` classifies conversion errors as fatal and rejects without requeue. Check container/error-handler logs instead of only logs inside the listener.

**Q8.** Why avoid `basicNack(tag, false, true)` for every exception?

**Answer:** Permanent data errors never heal themselves, and immediate requeueing spins a loop burning CPU/network and starving valid messages. Classify errors, bound attempts, and route to DLQ/quarantine.

**Q9.** RabbitMQ 4.x quorum queues have a default delivery limit; can you skip having a DLQ?

**Answer:** No. Exceeding the limit without a DLX **drops messages**. Delivery limits stop infinite requeues, not replace retention, diagnosis, and recovery.

**Q10.** Why doesn't `RepublishMessageRecoverer` necessarily create `x-death`?

**Answer:** It is an **application-level republish** to an error exchange; the original delivery is ACKed after the recoverer succeeds, bypassing the broker DLX path. `x-death` is added by the broker during dead-lettering, not just because an app republished a failed message.

**Q11.** When a DLQ message is redriven, should it receive a new `eventId`?

**Answer:** Usually **no**, because it represents the same business operation. Keep `eventId`/operation ID stable so idempotent consumers prevent duplicate side effects, while tracking redrive attempts separately.

**Q12.** Queue `payments.dead.q` shows `messages_ready=0`. Can you conclude zero dead-letter events occurred?

**Answer:** No. A DLQ consumer may have ACKed them, TTL may have expired them, the queue may have been purged, or routing may have failed. Inspect DLQ consumers, publish/ack history, failure stores, and broker logs.

## 18. Checklist to Prevent Retry Loops and Lost Dead-Letters

### 18.1. At the Producer

- [ ] `RabbitTemplate` publishes to the right exchange, routing key, vhost, and queue contract.
- [ ] **Publisher confirms/returns** enabled appropriately; never treat `convertAndSend()` returning as processed.
- [ ] For unlosable events, use a **transactional outbox** or equivalent durable storage.
- [ ] Events carry stable `eventId`/business operation IDs—never mint new IDs per retry.
- [ ] Never copy or forge `x-death` client-side as a retry counter.

### 18.2. At the Spring AMQP Consumer

- [ ] Verified exact `AcknowledgeMode.AUTO/MANUAL/NONE` and resulting ACK/NACK behavior.
- [ ] Checked effective `defaultRequeueRejected` on the **exact listener container factory**.
- [ ] **Permanent** errors never trigger infinite `basicNack(..., true)`.
- [ ] **Transient** errors use backoff/jitter, attempt caps, and retry-storm safeguards.
- [ ] `AmqpRejectAndDontRequeueException` and `ImmediateRequeueAmqpException` used only with clear understanding of semantics.
- [ ] Checked `ConditionalRejectingErrorHandler`, fatal exceptions, `discardFatalsWithXDeath`, and manual-mode behavior.
- [ ] If using Spring Retry, verified **exhaustion recoverer**: log/ACK, `reject(false)`, or republish.
- [ ] With `RepublishMessageRecoverer`, verified error exchange, confirms/returns, and original ACK behavior.
- [ ] If using stateful retry, verified stable `messageId` presence and restart state behavior.
- [ ] Consumers never swallow exceptions and return normally when business logic failed.
- [ ] ACKs are never sent twice or on the wrong channel.
- [ ] Consumers enforce inbox/idempotency to block duplicate side effects on redelivery.
- [ ] For batch listeners, verified reject/ACK scope and duplicate amplification risks.

### 18.3. At the RabbitMQ Broker

- [ ] Source queue has an active DLX/policy—not merely a newly created DLQ.
- [ ] DLX **exists**, has the right type, and lives in the same vhost as the source.
- [ ] `x-dead-letter-routing-key` or original routing key **matches the DLQ binding**.
- [ ] Target queue exists and is not unexpectedly drained/trimmed by consumers, TTL, or max-length.
- [ ] User has proper permissions to declare/use the source queue and DLX.
- [ ] No hardcoded x-arguments silently override newly applied policies.
- [ ] Never change incompatible queue arguments via production redeclare; maintain a migration plan.
- [ ] No unbounded DLX/TTL cycles back to the main queue without a terminal DLQ and retry budget.
- [ ] For quorum queues, verified `delivery-limit`, dead-letter strategy, overflow policy, and target availability.
- [ ] Metrics/alerts cover redeliveries, retry exhaustion, DLQ oldest age, dead-letter failures, and source backlog.

### 18.4. In Operations and Recovery

- [ ] Runbook prioritizes **containment, damage reduction, and evidence preservation**, never purging queues.
- [ ] Every redrive preserves business event IDs and enforces authorization, auditing, rate limits, and deadlines.
- [ ] Failure stores classify `permanent`, `transient`, `security`, and `unknown`.
- [ ] Testcontainers tests cover **`reject(true)`**, **`reject(false)`**, **recoverer ACK**, **DLX misroute**, and **quorum delivery limits**.
- [ ] Reconciliation covers **source -> outbox -> broker -> consumer/inbox -> business outcomes**, not queue depth alone.
- [ ] Post-restart/deploy config verified via RabbitMQ Management/CLI, not inferred solely from `application.yml`.

## 19. Summary

When facing **infinite retry/requeue loops and an empty DLQ**, do not immediately blame RabbitMQ or assume the dead-letter exchange is broken. Split the problem into **two independent questions**:

1. **Was the message actually dead-lettered?** If the consumer sent `requeue=true`, if the Spring Retry recoverer **returned normally**, or if the listener **ACKed after catching**, then the broker **never received `reject(false)`** to route the message through the DLX.
2. **If dead-lettered, does the DLX path work?** Inspect the DLX on the **source queue**, exchange type, routing keys/bindings, vhost, permissions, x-arguments/policies, target queue, DLQ consumers, and queue-type dead-letter strategy.

In **Spring AMQP**, align `defaultRequeueRejected`, `AmqpRejectAndDontRequeueException`, **bounded retry interceptors**, and a **proper terminal recoverer**. In RabbitMQ, distinguish **immediate broker requeue**, **TTL/DLX retry cycles**, **quorum delivery limits**, and **at-least-once dead-lettering** by version. Finally, rely on **stable `eventId`s, outbox, inbox/idempotency, retry budgets, monitoring, and business reconciliation** so messages neither loop infinitely nor vanish silently during recovery.

### Official References

- [Spring AMQP – Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): `defaultRequeueRejected`, `AmqpRejectAndDontRequeueException`, `ImmediateRequeueAmqpException`, Spring Retry, and recoverers.
- [Spring AMQP – Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `ConditionalRejectingErrorHandler`, fatal exceptions, `x-death`, and manual ACK.
- [Spring AMQP – Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `defaultRequeueRejected`, container ACK modes, and consumer behavior.
- [Spring AMQP 3.2 – RetryInterceptorBuilder Javadoc](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/config/RetryInterceptorBuilder.html): `maxAttempts`, `backOffOptions`, and `recoverer`.
- [Spring AMQP – Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publish confirms/returns and send outcomes.
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter conditions, policies, routing keys, failure modes, `x-death`, and at-least-once.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): basic.ack/nack/reject, requeue loops, delivery tags, and redelivery.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limits, delayed retries, and at-least-once dead-lettering.
- [RabbitMQ – Limits and Timeouts](https://www.rabbitmq.com/docs/limits): quorum queue delivery limits and queue policies.
- [RabbitMQ – Access Control](https://www.rabbitmq.com/docs/access-control): user permissions, vhosts, exchanges, and queues.
- [Spring Boot – Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection` and test brokers.
