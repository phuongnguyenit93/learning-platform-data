# Stateful vs. Stateless Retry and the Role of `messageId`

> **Chapter:** Reliability in Spring  
> **Scope:** Spring Boot and Spring AMQP with RabbitMQ AMQP 0-9-1; designing retries when `@RabbitListener` fails to process messages, distinguishing stateless/stateful retry, managing message identity, transactions, recovery, dead-lettering, and idempotency.

## 1. Problem: Transient Failure or Permanent Failure?

Suppose a payment service consumes `payment.requested` messages from RabbitMQ. The listener calls a payment API and updates state in a database. At least three scenarios can arise:

1. **Transient error:** the API returns `503`, a network timeout occurs, or the database is slow. After a short delay, the operation may succeed.
2. **Data error:** the payload is missing `paymentId` or violates schema. Resending the exact same message will likely keep failing.
3. **Unknown outcome:** the API accepted the request, but the response was lost. Retrying could process the payment twice unless downstream supports an idempotency key.

If you only configure the consumer to throw an exception and let the broker requeue continuously, a permanently broken message can trap the queue in a **redelivery loop**. If you ACK before business work finishes, errors can cost the message its chance to be processed. If retries run unchecked, the system can overload the target API.

Spring AMQP paired with Spring Retry provides **stateless retry** and **stateful retry** to govern retry attempts on a message. The crucial difference lies in the **boundary between attempts**, how transactions roll back, and how messages are recognized when redelivered by the broker.

### Learning Objectives

After this lesson, learners will be able to:

- Accurately explain retries within a single delivery versus retries across broker redeliveries.
- Choose between stateless and stateful retry based on transaction boundaries and failure modes.
- Configure Spring Boot or `RetryInterceptorBuilder` for `@RabbitListener`.
- Understand why stateful retry requires a stable `messageId` or equivalent `MessageKeyGenerator`.
- Distinguish `messageId`, `deliveryTag`, the `redelivered` flag, and a business event ID.
- Design `MessageRecoverer`, DLX/DLQ, retry limits, and idempotent consumers.
- Test scenarios involving missing `messageId`, crashes, multiple consumer instances/pods, and exhausted retry budgets.

## 2. Where Does Retry Fit in the Message Path?

```mermaid
flowchart TD
    P[Publisher emits event] --> E{RabbitMQ exchange}
    E --> Q[(Business queue)]
    Q --> C[Listener container]
    C --> R[Retry interceptor]
    R --> L["@RabbitListener / Business service"]
    L -->|Success| ACK[ACK delivery]
    L -->|Exception| R
    R -->|Retry per policy| L
    R -->|Budget exhausted, recover| M{MessageRecoverer}
    M -->|Reject, requeue=false| D[DLX / DLQ if configured]
    M -->|Republish| X[Error exchange / error queue]
```

In Spring AMQP, a `RabbitListenerContainerFactory` creates the listener container. The retry interceptor sits in the **advice chain** wrapping the listener invocation. When the listener throws an exception, the interceptor consults a `RetryPolicy` to see if attempts remain; `BackOffPolicy` controls the pause; `MessageRecoverer` decides the outcome once retries are exhausted.

Distinguish **three mechanisms that all share the word "retry"**:

| Mechanism | Where It Executes | When to Use |
| --- | --- | --- |
| **Consumer retry interceptor** | Spring AMQP container wrapping `@RabbitListener` | Retry when **message processing** fails |
| **Publisher / `RabbitTemplate` retry** | Message sender side | Retry when **publishing** or broker connection fails |
| **Broker redelivery / DLX retry** | Broker and topology | Redeliver unacked messages or route to retry/dead-letter queues |

This lesson focuses primarily on the **consumer retry interceptor**. Publisher retry does not automatically know whether the broker already received a message; DLX retry is a separate topology pattern. Do not treat these three mechanisms as a single feature.

### A Note on Spring `AUTO` Acknowledgement

`AcknowledgeMode.AUTO` in Spring AMQP means the container ACKs when the listener succeeds and handles rejection when the listener throws; it is **not the same** as AMQP `autoAck=true` or `AcknowledgeMode.NONE`. The retry interceptor interacts with exception handling and container ACK/NACK timing, so design both together.

## 3. What Is Stateless Retry?

**Stateless retry** retries the handler invocation **within the same call chain**, keeping the message inside the current invocation scope. The interceptor does not need to stitch together separate broker redeliveries into a shared retry history.

Example of a listener failing twice due to temporary API overload and succeeding on the third try:

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Spring Listener Container
    participant R as Stateless Retry Interceptor
    participant S as Business Service
    B->>C: delivery event=evt-42
    C->>R: invoke listener
    R->>S: attempt 1
    S-->>R: 503 / exception
    Note over R: backoff
    R->>S: attempt 2
    S-->>R: timeout / exception
    Note over R: backoff
    R->>S: attempt 3
    S-->>R: success
    R-->>C: return
    C-->>B: ACK
```

Under normal conditions, the broker observes **only one delivery** across the internal retry attempts; the message stays **unacked** until the listener finishes and the container issues ACK or final failure handling.

Stateless retry works well when:

- No outer transaction wrapping the interceptor is forced to roll back after an error.
- Transactions are started **inside each listener/service invocation** so the next attempt opens a fresh transaction.
- Transient failures clear after a few short retries, such as brief network timeouts or optimistic locking with a suitable retry strategy.
- Simple setup and clearly measurable, bounded attempt counts are preferred.

Stateless retry can be **unsuitable** if the listener executes inside an existing transaction started at a layer above the interceptor. After one failure, that transaction may already be marked rollback-only; retrying inside the same transaction cannot make it commit.

### Attempt Sequence and ACK Boundary

```text
broker delivery
  -> retry interceptor
       -> listener attempt 1 (fail)
       -> delay
       -> listener attempt 2 (fail)
       -> delay
       -> listener attempt 3 (success)
  -> listener returns
  -> container ACK
```

If all attempts fail, the interceptor calls `MessageRecoverer` if configured; whether ACK, REJECT, or republish occurs depends on the recoverer and container. A recoverer that logs and **returns normally** can cause the message to be treated as handled, so never assume the broker will automatically place it into a DLQ.

### Cost of Stateless Retry

During internal backoff delays, a consumer thread and an unacked delivery typically remain held. If each listener retries 5 times waiting tens of seconds each, available consumer capacity drops sharply. For downstream outages lasting minutes or hours, offload to a retry queue or durable scheduler rather than sleeping inside the consumer.

## 4. What Is Stateful Retry?

**Stateful retry** stores retry context **by message identity**, allowing the interceptor to recognize the same message when it arrives again on a subsequent execution. When an attempt fails, the exception can escape the interceptor so the container and transaction manager can roll back or reject/requeue per policy. The broker can then redeliver the message; the interceptor looks up its key to continue tracking attempts.

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Container / Transaction
    participant R as Stateful Retry
    participant S as Business Service
    B->>C: delivery eventId=evt-42, messageId=evt-42
    C->>R: messageId=evt-42
    R->>S: attempt 1
    S-->>R: exception
    R-->>C: throw to rollback
    C-->>B: reject / rollback / requeue per policy
    B->>C: redelivery same messageId
    C->>R: messageId=evt-42
    R->>S: attempt 2
    S-->>R: success
    R-->>C: return
    C-->>B: ACK
```

Typical flow:

1. The first delivery carries identity key `messageId=evt-42`.
2. Spring Retry records the failure in the application-side **retry context cache** under that key.
3. The exception exits across the processing boundary so the transaction layer can roll back.
4. If RabbitMQ redelivers the message, the interceptor retrieves the existing retry context by `messageId` instead of treating it as a brand-new message.
5. On success, the context is cleared and the container ACKs. Once the budget is exhausted, the recoverer is invoked to handle the uncompleted message.

Stateful retry fits when an **outer transaction** wrapping the invocation must roll back before retrying—such as a transaction managed by the listener container or higher-level advice—making retries inside the failed transaction invalid.

### Do Not Misinterpret "Stateful"

Standard Spring Retry state lives **in the memory of a single application instance** (retry context cache), not in a durable retry table shared across RabbitMQ consumers. Consequently:

- Process restarts or redeployments wipe attempt counts held in cache.
- If the message is redelivered to a different instance/pod, the new pod's cache will **not know** about attempts executed elsewhere.
- Changing keys, message IDs, or cache eviction can make an old message look like a new one.
- Stateful retry **does not** enforce cluster-wide retry caps or total attempt limits across all crashes.

If business rules mandate "at most N retries across all instances over 7 days", persist attempt counts durably or implement broker/application-backed retry/DLQ data structures. An in-RAM stateful interceptor is insufficient.

## 5. Direct Comparison: Stateless vs. Stateful Retry

| Criterion | Stateless Retry | Stateful Retry |
| --- | --- | --- |
| Tracking scope | Within a single retry interceptor invocation | Across multiple executions/redeliveries matched by message key |
| Requires unique `messageId`? | Not for internal retry tracking | **Yes**, or an alternative `MessageKeyGenerator` |
| Exception between attempts | Caught by interceptor and retried immediately | Can escape to trigger rollback and broker redelivery |
| Appropriate transaction boundary | No outer transaction, or new transaction started **inside each attempt** | Higher-level transaction needing rollback on each failure |
| Broker sees redelivery between attempts | Normally **no** | Typically **yes** via reject/rollback/requeue |
| Consumer thread held during backoff | Can be held across consecutive attempts | Depends on per-attempt lifecycle/config; does not provide free long-term delays |
| Attempt count survives restart / pod switch | No cross-process history | Default cache is also **not durable or cross-pod** |
| Complexity | Lower | Higher: message identity, cache, rollback, recoverer |
| Biggest risk | Retrying inside a rollback-only transaction; holding threads too long | Missing/changing message ID; requeue loops or state resets |

### How to Choose

- **Fast listener processing, transactions opened inside the service per attempt:** consider stateless with short backoff.
- **Transaction opened outside the retry layer requiring rollback before redelivery:** consider stateful.
- **Prolonged outages or retries spanning restarts:** design a retry queue, outbox, or durable retry state; do not expect either interceptor alone to solve it.
- **External side effects with unknown outcomes:** regardless of mode, use idempotency keys at the target and idempotent consumers.

## 6. Configuring Stateless Retry in Spring Boot

With **Spring Boot 3.x / Spring AMQP 3.x** and a `simple` listener container, configure a short retry cycle:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        prefetch: 5
        default-requeue-rejected: false
        retry:
          enabled: true
          stateless: true
          max-attempts: 4
          initial-interval: 500ms
          multiplier: 2.0
          max-interval: 5s
```

Meaning:

- `enabled=true`: Spring Boot attaches appropriate retry advice to the listener container.
- `stateless=true`: stateless retry interceptor.
- `max-attempts=4`: **at most four listener invocations in total**, including the first attempt and retries per policy.
- `initial-interval=500ms`, `multiplier=2.0`, `max-interval=5s`: capped exponential backoff.
- `acknowledge-mode=auto`: Spring ACKs after successful processing.
- `default-requeue-rejected=false`: errors not handled otherwise are rejected without requeue; if a DLX is configured on the broker, they can route to the dead-letter queue.

**Check version before copying configs:** starting in Spring Boot 4.x, configuration docs rename `max-attempts` to `max-retries` in the relevant retry properties. These two property names belong to **different release lines**; never set both at once. For a given project, inspect the configuration metadata of your exact Boot version and verify how "max retries/attempts" is counted. Java examples using `RetryInterceptorBuilder.maxAttempts(...)` later in this lesson make invocation counts more explicit.

Spring Boot normally **does not enable listener retry by default**. Therefore, seeing `@RabbitListener` redeliver endlessly does not prove Spring Retry is active: in many cases it is simply broker requeueing after an exception.

### Example Listener

```java
package com.example.payment.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PaymentListener {

    private final PaymentApplicationService service;

    public PaymentListener(PaymentApplicationService service) {
        this.service = service;
    }

    @RabbitListener(queues = "app.payment.requested.q")
    public void onPaymentRequested(String payload) {
        service.handlePaymentRequested(payload);
    }
}
```

`PaymentApplicationService` is the application-defined business service. This code lets exceptions propagate out on failure so the retry interceptor sees them; **never swallow exceptions and return normally**, as the container could ACK the delivery.

## 7. Configuring Stateful Retry in Spring Boot

Change `stateless: true` to `stateless: false` to enable stateful mode under the corresponding Spring Boot 3.x property group:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        prefetch: 5
        retry:
          enabled: true
          stateless: false
          max-attempts: 4
          initial-interval: 500ms
          multiplier: 2.0
          max-interval: 5s
```

With stateful retry, ensure **every message carries a stable identifier** from the producer before publishing. For messages missing an ID, Spring AMQP enforces strict behavior explained in the next section. If the application uses container-level transactions, configure the transaction manager, requeue/recovery policy, and consistent boundaries; simply setting `stateless=false` does not generate proper transaction handling by itself.

### Customizing the Listener Factory in Java

Example building a standalone factory with retry advice in Spring AMQP (imports target Spring AMQP 3.x and Spring Retry):

```java
package com.example.payment.config;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.retry.interceptor.StatefulRetryOperationsInterceptor;

@Configuration
public class StatefulRetryConfig {

    @Bean
    public SimpleRabbitListenerContainerFactory paymentStatefulFactory(
            ConnectionFactory connectionFactory) {

        StatefulRetryOperationsInterceptor advice =
                RetryInterceptorBuilder.stateful()
                        .maxAttempts(4)
                        .backOffOptions(500, 2.0, 5_000)
                        .recoverer(new RejectAndDontRequeueRecoverer())
                        .build();

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setPrefetchCount(5);
        factory.setAdviceChain(advice);
        return factory;
    }
}
```

Listener referencing the custom factory:

```java
@RabbitListener(
        queues = "app.payment.requested.q",
        containerFactory = "paymentStatefulFactory")
public void onPaymentRequested(String payload) {
    service.handlePaymentRequested(payload);
}
```

The listener snippet requires importing `RabbitListener` and having `PaymentApplicationService` or the injected `service` field available. Unlike Boot properties, a manually built factory **does not automatically inherit all** `spring.rabbitmq.listener.simple.*` settings; use your Spring Boot version's factory configurer or declare all needed options explicitly on the factory.

**Do not configure retries twice** (both Boot auto-retry and custom advice on the same container) without controlling ordering and effective attempt counts.

### Stateful Path During Broker Requeue

Stateful retry relies on the same message returning to the listener and being recognized by ID. When retrying through the broker, check transaction rollback, `defaultRequeueRejected`, the final exception type, and the recoverer. A setting that immediately rejects without requeue on the first attempt can prevent stateful retries from continuing. In the example, `RejectAndDontRequeueRecoverer` rejects without requeue once attempts are exhausted; for exhausted messages to reach a DLQ, the broker must have a matching dead-letter topology.

## 8. The Real Role of `messageId`

`messageId` is a **standard AMQP message property** populated by the producer on send. RabbitMQ does not force publishers to set this field, nor does the broker **automatically assign a reliable global `messageId` to every message**.

For **stateful retry**, the interceptor uses the message ID by default to link multiple deliveries of **the same message** to one retry context. If the ID is missing or changes between sends, attempt tracking can break or fail to work as configured.

### Producers Should Assign the ID Once

Spring AMQP producer example:

```java
package com.example.payment.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class PaymentPublisher {

    private final RabbitTemplate rabbitTemplate;

    public PaymentPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishPaymentRequested(
            String jsonBody,
            String eventId) {

        rabbitTemplate.convertAndSend(
                "app.payment.events",
                "payment.requested",
                jsonBody,
                message -> {
                    message.getMessageProperties()
                            .setMessageId(eventId);
                    message.getMessageProperties()
                            .setContentType("application/json");
                    return message;
                });
    }
}
```

Here `eventId` should be assigned prior to publishing, ideally persisted alongside the business record/outbox. If the application republishes the same **logical event**, reuse `eventId` rather than generating a new UUID on each retry. For serialized JSON, ensure the body is valid JSON; a properly configured converter also sets content type and metadata consistently.

When the producer cannot be modified, some Spring AMQP message converters support generating message IDs on the sending side. However, if ID generation creates **a new ID on every publish**, it does not provide a durable identity for the same event across producer retries. Distinguish clearly between **identifying a physical message** and **identifying a single business event**.

### Comparing Four Types of "IDs"

| Value | Source | Use as Stateful Retry Key? | Use as Business Idempotency Key? |
| --- | --- | --- | --- |
| AMQP `messageId` | Producer / message converter | **Yes**, when unique and stable | Yes, if defined to represent the logical event |
| `eventId` in payload | Business system | Possible via `MessageKeyGenerator` | **Yes**, when unique and durably persisted |
| AMQP `deliveryTag` | Broker on one channel | **No**: can change across redeliveries, channel-scoped | **No** |
| `redelivered` flag | Broker | **No**: just a boolean | **No** |

`redelivered=true` carries neither an attempt count nor a unique ID. Two independent publishes with identical payloads can each arrive with `redelivered=false` on their first delivery; thus this flag cannot detect business duplicates.

### What Happens When `messageId` Is Missing?

In stateful retry, Spring AMQP's default reaction to a message missing an ID is to **treat it as a fatal consumer error and stop the consumer**, after one legacy-compatibility cycle. Reason: the interceptor has no reliable key to track retry history.

Spring AMQP exposes the listener container property `statefulRetryFatalWithNullMessageId`:

- `true` (common default): a message without an ID is fatal to the consumer.
- `false`: a message without an ID is rejected after one retry under this mechanism and the consumer keeps running; the message may be dropped or routed to a DLQ if dead-lettering is configured.

Depending on version, this property can be set directly on the listener container or via a factory customizer. **Never guess an unsupported YAML key for your Boot version.** When integrating legacy producers without IDs, adding IDs at the source is preferred; relaxing the fatal policy is only an input-error mitigation.

## 9. Customizing Keys with `MessageKeyGenerator`

If a producer does not set AMQP `messageId` yet supplies a **stable, unique** business ID in a header or payload, you can customize the stateful retry key.

Example where the producer sets a guaranteed-unique `eventId` header:

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.retry.interceptor.StatefulRetryOperationsInterceptor;

StatefulRetryOperationsInterceptor interceptor =
        RetryInterceptorBuilder.stateful()
                .messageKeyGenerator((Message message) -> {
                    Object eventId = message.getMessageProperties()
                            .getHeaders().get("eventId");

                    if (!(eventId instanceof String id) || id.isBlank()) {
                        throw new IllegalArgumentException(
                                "Missing stable eventId for stateful retry");
                    }
                    return id;
                })
                .maxAttempts(4)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build();
```

`MessageKeyGenerator` accepts a Spring AMQP `Message` and returns a key for the retry context. This snippet shows interceptor setup; place it inside an appropriate `@Configuration`/factory on a Java version supporting `instanceof` pattern matching, and handle missing-ID policies intentionally.

**Requirements for a key generator:**

1. **Unique across distinct logical messages**; `orderId` alone is insufficient if one order emits multiple events.
2. **Stable across redeliveries**; never use current timestamps, `deliveryTag`, or newly generated random UUIDs.
3. **Consistent convention** across producers, consumers, and instances.
4. **Independent of fields that mutate** across retries (e.g., a `retryAttempt` header).
5. **Handle missing/invalid data** through an explicit error path instead of inventing arbitrary fallback keys.

If keys collide across two business messages, retry contexts merge erroneously, breaking attempt tracking. If the key changes between redeliveries, retry is no longer stateful for that message.

## 10. Transactions and Why Stateful Retry Exists

Consider a service updating a database within a transaction. If the retry interceptor sits **outside the service transaction**, each service call opens a new transaction:

```text
Stateless interceptor
    attempt 1 -> @Transactional service -> rollback
    attempt 2 -> @Transactional service -> rollback
    attempt 3 -> @Transactional service -> commit
Container -> ACK
```

This often works nicely: every attempt receives a fresh transaction rather than trying to continue a failed one.

Conversely, if a transaction wraps outside the interceptor:

```text
Container / outer transaction BEGIN
    Stateless interceptor
        attempt 1 -> exception, transaction marked rollback-only
        attempt 2 -> retries inside an already-invalid transaction
Container / outer transaction ROLLBACK
```

Here **stateful retry** lets the exception escape so the outer transaction rolls back, and the next attempt starts with a clean transaction when the broker redelivers the message.

### A Database Transaction and a RabbitMQ ACK Are Not Automatically Atomic

Even when `@Transactional` on a listener commits the database cleanly, a failure window remains:

1. Database commit finishes.
2. The process crashes or the broker connection drops before ACK reaches RabbitMQ.
3. RabbitMQ redelivers the message.
4. Without idempotency, the consumer applies the business mutation a second time.

Thus, **stateful retry and transactions do not equal exactly-once processing**. Implement explicit idempotency, such as a processed-event ID table with a unique constraint written in the same database transaction.

Furthermore, the transaction manager could be JDBC/JPA or AMQP channel transactions; define these boundaries clearly. Never assume `@Transactional` alone makes operations across RabbitMQ and a database atomic. A distributed transaction or alternative pattern must be chosen explicitly if special requirements exist.

## 11. When Retries Exhaust: `RejectAndDontRequeueRecoverer`, DLQ, and `RepublishMessageRecoverer`

A retry policy must define **where messages go on permanent failure**. Otherwise messages may disappear silently or loop forever.

### 11.1. `RejectAndDontRequeueRecoverer`

```java
RetryInterceptorBuilder.stateless()
        .maxAttempts(4)
        .backOffOptions(500, 2.0, 5_000)
        .recoverer(new RejectAndDontRequeueRecoverer())
        .build();
```

Once the limit is reached, `RejectAndDontRequeueRecoverer` rejects the message with **no requeue**. If the queue has a DLX and valid binding, RabbitMQ can route the message to the DLQ. Without a DLX or error-retention policy, the message may be dropped.

Distinguish **final rejection** from **requeueing during stateful attempts**: stateful retry needs redelivery until the budget expires; the recoverer decides the fate afterward. You cannot set `defaultRequeueRejected=false` at every layer and still expect redeliveries.

### 11.2. Broker-Managed DLX/DLQ

A familiar topology:

```mermaid
flowchart LR
    E{business.events} --> Q[(business.queue)]
    Q -->|reject / nack requeue=false| D{business.dlx}
    D -->|binding: business.failed| L[(business.dlq)]
```

When DLX is configured on the queue (via policy or queue arguments), the broker routes dead-lettered messages under the applicable rules. The DLQ must be monitored and have an operational workflow: fix bad data, check dependencies, run controlled replays, and avoid triggering new loops.

A DLQ **does not self-heal business logic**: landing in a DLQ only preserves and isolates failed messages for investigation when storage and routing are properly configured.

### 11.3. `RepublishMessageRecoverer`

`RepublishMessageRecoverer` **actively publishes** failed messages to another exchange/routing key and can add error details to headers:

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RepublishMessageRecoverer;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.retry.interceptor.RetryOperationsInterceptor;

RetryOperationsInterceptor advice =
        RetryInterceptorBuilder.stateless()
                .maxAttempts(4)
                .recoverer(
                        new RepublishMessageRecoverer(
                                rabbitTemplate,
                                "app.payment.error.exchange",
                                "payment.failed"))
                .build();
```

`rabbitTemplate` here is an injected instance; the error exchange and binding must exist. When the recoverer publishes successfully and **returns normally**, the original delivery is typically treated as **handled/ACKed**, so it will **not** go through the broker DLX rejection path. This is a major difference from `RejectAndDontRequeueRecoverer`.

For critical events, note additionally:

- Publishing to the error exchange can itself fail or yield an uncertain outcome.
- Configure confirms, returns, mandatory, and handle republish failures matching reliability targets.
- Filter exception headers so sensitive details are not leaked; stack traces can be very large.
- Never build an infinite retry/republish loop from the error queue back to the business queue.

### 11.4. Default Recoverer Differs Across Configuration Styles

Do not assume "retries exhausted goes to DLQ" in every setup. Spring AMQP docs note that a **default `MessageRecoverer`** may simply log WARN and consume the failure, whereas **Spring Boot auto-configuration when listener retry is enabled** can use `RejectAndDontRequeueRecoverer` by default. Distinguish **manually built interceptors** from **Spring Boot auto-configured retries**, verify runtime configuration, and test with a permanently failing message.

## 12. Four Cases That Corrupt Retry Counts

### 12.1. Missing `messageId`

The producer omits the ID while the consumer uses stateful retry; depending on settings, the consumer stops or rejects the message. Never use `deliveryTag` as an ID. Add IDs at the producer, or use a key generator extracting a stable business event ID.

### 12.2. Message Republished with a New ID

The producer has event `evt-42`, yet on timeout generates `evt-43` to republish. Stateful retry treats it as a new key, and consumers struggle to deduplicate. Persist `eventId` before the initial send and reuse it for **the same logical event**.

### 12.3. Consumer Switches Pods Between Redeliveries

Pod A fails twice; after requeue, Pod B receives the same `messageId` without A's in-memory context. Retry history restarts from zero. Use durable retry state if attempt limits must hold across pods and restarts.

### 12.4. Recoverer Swallows the Error

A custom recoverer that merely logs and returns causes the container to ACK the original message. If messages need investigation, persist/route them reliably before returning, or throw an exception understood by the container so the broker rejects and dead-letters.

## 13. Retry Interceptors Do Not Replace Consumer Idempotency

The same business event can still be processed again even with flawless retries, such as when a database commit succeeds yet the ACK is lost. Example:

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Payment Consumer
    participant D as Database
    Q->>C: evt-42
    C->>D: BEGIN; apply evt-42; mark processed; COMMIT
    D-->>C: committed
    Note over C,Q: Connection lost before ACK
    Q->>C: redelivery evt-42
    C->>D: check processed_events(evt-42)
    D-->>C: already processed
    C-->>Q: ACK without duplicate side effect
```

A standard pattern stores unique key `(consumer_name, event_id)` in the same transaction as business updates:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Pseudo-flow:

```text
BEGIN transaction
  INSERT (consumer_name, event_id)
    if conflict -> skip duplicate business effect
  if new -> execute business UPDATE / INSERT
COMMIT
ACK delivery
```

For external APIs such as payments, SMS, or email, also pass an idempotency key to the destination or maintain an intent/outcome workflow; a unique DB row cannot undo an external side effect that already fired.

**Distinct roles:**

- `messageId`/`eventId`: **identifies the message/event**.
- Stateful retry context: **tracks execution attempts** for the same message within an interceptor.
- Consumer idempotency: **prevents repeating business effects** across duplicates/redeliveries.
- Publisher confirms and outbox: **reduces risk of losing messages when sending**.

None of these mechanisms alone guarantees end-to-end exactly-once processing.

## 14. Retries, Backoff, and Business Flow Limits

Retries help overcome transient faults, yet also amplify load. If a queue receives 100 messages/second and failing messages retry four times, downstream could face around 400 calls/second during an outage, excluding external redeliveries.

Example budget:

| Parameter | Load-Test Starting Value | Notes |
| --- | --- | --- |
| Attempts | 3–4 | Includes initial execution, per your version's semantics |
| Initial backoff | 500 ms | For transient errors, tune to SLO |
| Multiplier | 2 | Expands delay, avoids thundering herds |
| Max interval | 5 s | Caps internal blocking |
| Prefetch/consumer | 2–10 | Tune alongside processing duration |
| DLQ | Enabled, monitored | Retains exhausted errors instead of silent drops |
| Idempotency | Keyed by `eventId` | Never assume retries invoke business code only once |

For HTTP `429`, honor `Retry-After` where appropriate; blindly increasing concurrency can worsen outages. For permanent data errors, classify exceptions and route to DLQ early rather than burning the full budget. Spring Retry offers fine-grained `RetryPolicy` options by error type; if basic builder options fall short, write and test a custom policy.

### Internal Backoff vs. Broker-Side Retries

- Stateless retry with backoff typically holds a consumer during retry pauses.
- Stateful retry performs rollback/redelivery, but does not mean the broker offers a **durable delay schedule**. Immediate broker requeueing can still cause heavy load.
- Retries spanning minutes or hours should use TTL/DLX retry queues, delayed delivery features, or a durable scheduler/outbox with scheduled timestamps.

To guard against overload, control **concurrency**, **prefetch**, database quotas, and API limits alongside retry counts.

## 15. Monitoring State and Operations

Track at minimum:

| Metric | Meaning |
| --- | --- |
| `retry_attempt_total` by listener and exception type | How many retries are occurring? |
| `retry_exhausted_total` | How many messages exhausted their retry budget? |
| `listener_success_total` / `listener_failure_total` | Actual completion rates |
| `redelivered_total` and broker `redeliver` rate | Broker-level redelivery volume |
| `queue_messages_ready` / `messages_unacknowledged` | Backlog and unacked count |
| `dlq_depth`, message age in DLQ | Are failed messages being triaged afterward? |
| `downstream_429_5xx_total`, p95/p99 latency | Are retries overloading downstream? |
| `idempotency_duplicate_total` | Are duplicate deliveries of the same eventId being skipped? |
| Consumer stopped/restarted events | Catch consumers halted by missing IDs in stateful mode |

Logs should include `eventId`/`messageId`, consumer name, exception class, retry attempt, routing key, and queue—avoiding sensitive payloads. Never use `redelivered=true` alone to deduce processing counts: it is not a retry counter.

A practical alert combines **growing DLQ without triage** and **oldest pending age** breaching SLAs. A small ready-queue depth can be misleading if many messages are already delivered and sitting unacked.

## 16. Practice Lab: Comparing Both Retry Modes

**Setup:** local RabbitMQ, exchange `app.payment.events`, queue `app.payment.requested.q`, and routing key `payment.requested`. Configure `AcknowledgeMode.AUTO` and reproducible exceptions in the business service; set up DLX/DLQ to verify rejections.

### Scenario A — Stateless Succeeds on Third Attempt

1. Configure `retry.enabled=true`, `stateless=true`, `max-attempts=4` (Spring Boot 3.x).
2. Make the listener intentionally throw a transient error on attempts 1 and 2, succeeding on attempt 3.
3. Publish a message with `messageId=evt-A`.
4. Observe three listener calls within one execution cycle and container ACK upon success.
5. Check broker delivery/redelivery counts to distinguish internal retries from broker redeliveries.

### Scenario B — Stateful Retry with `messageId`

1. Switch to `stateless=false`, ensuring the message carries `messageId=evt-B`.
2. Configure appropriate transactions so failed attempts roll back before the next try.
3. Throw errors on the first two attempts, succeeding on the third.
4. Observe broker redeliveries and the same ID linking retry contexts.
5. Verify the business transaction does not stay marked rollback-only on the new attempt.

### Scenario C — Message Missing ID

1. Send a message without `messageId` to a queue using stateful retry.
2. Observe the default consumer behavior and error details.
3. In the lab, set `statefulRetryFatalWithNullMessageId=false` on the listener container.
4. Re-test to observe the message rejected while the consumer stays running; check whether it lands in the DLQ or drops per topology.

### Scenario D — Exhausted Retries and Unprocessable Message

1. Create a payload that always triggers a validation error.
2. Configure `RejectAndDontRequeueRecoverer`, explicit attempt limits, and DLX/DLQ.
3. Verify the message ends up in the DLQ via broker dead-lettering.
4. Swap in `RepublishMessageRecoverer` in a separate run, observing the failed message published to the error exchange while the original bypasses broker DLX when recovery returns normally.
5. Verify message ID, error metadata, and absence of infinite loops.

### Scenario E — Multiple Instances / Restarts

1. Run two consumer instances with stateful retry, each having its own cache.
2. Trigger transient failures so messages requeue and can shift between instances.
3. Observe attempt counts in each instance's logs; never assume total attempts sum across pods.
4. Restart one instance mid-retry and observe how local state resets.
5. Describe how to persist retry state durably if global attempt limits are required.

### Passing Criteria

- Learners clearly pinpoint the **retry site**: internal invocation versus broker redelivery.
- A **stable message ID** or genuinely unique key generator is used for stateful mode.
- A clear **post-exhaustion path** ensures failed messages are not silently lost when retention is required.
- Retries produce no duplicate side effects thanks to idempotency.
- Learners understand that in-cache attempt caps are not durable quotas across restarts or pods.

## 17. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming stateless = no retry context | Misconception, since context exists per invocation | Distinguish invocation context from cross-redelivery tracking |
| Using stateless when an outer transaction is already rollback-only | Retries cannot salvage a failed transaction | Move transaction boundaries or use stateful retry appropriately |
| Enabling stateful without message IDs | Consumer may halt or reject messages | Producer supplies ID, or use a stable key generator |
| Using `deliveryTag` as retry key | Key changes per channel/delivery | Use `messageId` or business event ID |
| Generating a new ID on every republish | Breaks correlation and deduplication | Persist and reuse the initial ID |
| Assuming stateful cache survives restarts | Retry budget resets | Persist attempt counts in durable storage if required |
| Leaving recoverer or recovery policy undefined | Messages may look processed or loop forever | Specify reject/DLX/republish and test end-to-end |
| Assuming failed messages reach DLQ without a DLX | Messages may be dropped | Declare DLX and bindings, and verify empirically |
| Expecting broker DLX after `RepublishMessageRecoverer` succeeds | Misconception: original may be ACKed | Trace the recoverer's path |
| Catching exception in listener without rethrowing | Retry interceptor never sees the failure | Rethrow appropriate errors after logging/classifying |
| Using retries instead of idempotency | Duplicate side effects when ACKs are lost | Unique event ID and idempotent processing |
| Infinite retries against an overloaded downstream | Cascading overload, growing backlog | Backoff, circuit breakers, rate limits, DLQ |
| Assuming Spring Boot 3 and 4 share `max-attempts` | Config key may be ignored | Check version metadata and Boot release |
| Using `RabbitTemplate` retries to fix `@RabbitListener` errors | Wrong layer; has no effect on consumers | Configure retries on the listener container |

## 18. Self-Assessment Questions

1. Does stateless retry need `messageId` to remember attempt counts within a single delivery? Why or why not?
2. Which datum links a stateful retry context across multiple redeliveries?
3. Give an example where stateless retry fails because a transaction was marked rollback-only.
4. Why cannot stateful retry enforce total attempt limits across multiple pods and restarts?
5. What is the difference between `messageId` and `deliveryTag`?
6. With `max-attempts: 4` in Spring Boot 3.x, including the first attempt, at most how many times will the listener execute?
7. Does `RejectAndDontRequeueRecoverer` create a DLQ on its own?
8. Why might `RepublishMessageRecoverer` not trigger broker DLX for the original message?
9. If a broker ACK is lost after DB commit, what happens and how does idempotency help?
10. When should you switch from a short in-process retry interceptor to a durable retry queue or scheduler?

## 19. Key Takeaways

**Stateless retry** retries the listener within a single invocation and fits when no outer transaction wraps the interceptor or each attempt opens its own transaction. **Stateful retry** tracks the same message across redeliveries via `messageId` or a stable key, enabling integration with higher-level transaction rollbacks.

`messageId` plays a vital role yet **does not guarantee exactly-once processing**. IDs must be unique, stable, and paired with consumer idempotency. In-memory retry state does not persist across restarts or sync across pods. Building a reliable RabbitMQ system requires combining bounded retry policies, explicit recovery, DLX/DLQ, proper ACKs, clean transaction boundaries, publisher confirms, and comprehensive observability.

## References

- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html)
- [Spring AMQP — RetryInterceptorBuilder Javadoc (3.2)](https://docs.spring.io/spring-amqp/docs/3.2.9/api/org/springframework/amqp/rabbit/config/RetryInterceptorBuilder.StatefulRetryInterceptorBuilder.html)
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/)
- [Spring Boot — RabbitMQ AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
