# Stateless Retry and Stateful Retry for Listeners

**Chapter:** Message Retries

A `@RabbitListener` receives an `order.created` message and calls a database or payment API, but the dependency temporarily returns an error. If the message is dropped immediately, the event may never be processed. If `basicNack(requeue=true)` loops endlessly, the same message can return thousands of times and clog the queue. Spring AMQP integrates with **Spring Retry** to control attempt counts, backoff, and what happens once recovery options are exhausted.

There are two retry styles for message listeners:

- **Stateless retry:** retries multiple times **within a single delivery receipt / listener invocation**.
- **Stateful retry:** lets the error escape so the container/transaction **rolls back and redelivers the message**, then identifies the same message to resume retry state on subsequent deliveries.

These are not two queue types or two routing setups. They are **two ways of organizing retry state at the listener layer** in the **SPRING_AMQP** module: the system uses `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, publisher confirms, consumer ACKs, dead-lettering, and transactions for reliable asynchronous processing.

**After this lesson, you will be able to:**

1. Compare retry timing and the impact on ACKs, transactions, threads, and broker redelivery between the two styles.
2. Configure `RetryInterceptorBuilder.stateless()` and `RetryInterceptorBuilder.stateful()` with `SimpleRabbitListenerContainerFactory`.
3. Use `messageId`/`MessageKeyGenerator` properly in stateful retry and detect missing-identifier errors.
4. Distinguish **Spring Retry attempts**, **broker redelivery**, **publisher retry**, and **quorum delivery limit**.
5. Choose `RejectAndDontRequeueRecoverer`, `RepublishMessageRecoverer`, or another post-exhaustion action without unintended data loss.
6. Combine retries with DLX/DLQ, backoff, transactions, idempotency, and observability; test across consumer crash scenarios.

> **Version:** Primary content and example APIs target `spring-rabbit` from Spring AMQP 4.2 with Spring Boot 4.1 (RabbitMQ AMQP 0.9.1). In Spring AMQP 3.x/Spring Boot 3.x, configuration names differ such as `maxAttempts`/`maxRetries` and `max-attempts`/`max-retries`; always check documentation **for the exact dependency version in use**. Do not apply `@RabbitListener` examples verbatim to a generic AMQP 1.0 client.

## 1. Where Does Retry Sit in the Message Consumption Lifecycle?

Suppose:

```mermaid
flowchart LR
    P[Producer<br/>RabbitTemplate]
    X{{orders.events}}
    Q[(orders.work.q)]
    LC[Listener container<br/>Retry advice]
    H["@RabbitListener<br/>processOrder"]
    DB[(Database / External API)]
    DLX{{orders.dlx}}
    DLQ[(orders.failed.q)]
    P -->|order.created| X --> Q -->|basic.deliver| LC --> H --> DB
    LC -.->|Reject when attempts exhausted| DLX --> DLQ
```

In a typical **Spring `AcknowledgeMode.AUTO`** setup:

1. RabbitMQ delivers a delivery carrying a `deliveryTag` to the consumer.
2. The listener container enters the processing path with retry advice.
3. The advice invokes the business handler.
4. Handler returns normally → the container ACKs per configured conditions.
5. Handler throws an exception → the advice decides whether to retry or end in failure.
6. Once attempts are exhausted, a `MessageRecoverer` or exception reaches the container to decide ACK/reject/NACK.
7. If the broker receives a reject **without requeue** and the queue has a matching DLX/binding, the message is dead-lettered.

**Retry advice is not a queue-creation mechanism.** Exchanges, queues, bindings, and DLX/DLQ must exist independently. Likewise, retry **does not replace** publisher confirms, because the producer needs to know RabbitMQ accepted the message before the listener ever runs.

### 1.1. Three Distinct Concepts

| Concept | Who performs it? | Can a new delivery come from the broker? |
| --- | --- | --- |
| **Repeating handler calls within one delivery** | Spring Retry stateless | **Does not require** a new delivery |
| **Requeue/redelivery after rollback or NACK** | RabbitMQ + listener container | **Yes**; delivery tag and consumer may differ |
| **Republishing a new message** | Application/`RabbitTemplate`/recoverer | **Yes**; this is a **new publish**, not the same as old redelivery |

Therefore, never measure attempt counts using only the `redelivered` flag. In stateless retry, the same delivery may have invoked the method three times while `redelivered=false` remains accurate because the broker has not redelivered it.

## 2. Core Comparison: Stateless vs. Stateful

| Criterion | **Stateless retry** | **Stateful retry** |
| --- | --- | --- |
| Where attempts happen | Inside a single advice call to the handler | Can span **multiple broker deliveries** |
| Preserves `RetryContext` across deliveries? | Not needed; state belongs to one call cycle | **Yes**, keyed by the same message |
| Error before attempts exhaust | Advice can catch and re-invoke the handler | Usually lets the exception propagate to **roll back** transaction/container |
| What broker sees before exhaustion | Delivery stays outstanding, unACKed | May be rolled back/requeued and redelivered by broker |
| Requires stable `messageId` / identity? | No, no need to correlate deliveries | **Yes**; defaults to `MessageProperties.messageId` |
| Is a transaction mandatory? | No | Not required by the API, yet **especially useful** when an outer transaction must roll back |
| Fits best when | Handler has no outer transaction or starts a transaction **inside** each retry | Transaction starts higher in the call stack and must roll back before a new attempt |
| Backoff | Usually waits directly on the consumer thread while retrying within the same delivery | Coordinates state across deliveries; broker requeue timing and backoff depend on config |
| Impact on message ordering | Holds delivery while looping, can block the consumer | Requeuing can change ordering and receiving consumer |
| Final recovery | Recoverer after attempts exhaust | Recoverer handles the message tracked across deliveries |
| Complexity | Simpler | Higher: message identity, retry cache, rollback, recovery |
| Survives JVM restart? | No cross-delivery state to store | **Not by default**; retry context is usually in memory |
| Exactly-once? | **No** | **No** |

**Rule for choosing mode:** start from the **transaction boundary**; do not pick stateful merely thinking it stores retry results “more durably”.

## 3. Stateless Retry: Looping Inside One Listener Invocation

### 3.1. Sequence Illustration

Suppose configuration allows **1 initial run + up to 2 retries**:

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant C as Listener container
    participant R as Stateless RetryInterceptor
    participant H as Business handler
    Q-->>C: Deliver evt-100
    C->>R: Invoke
    R->>H: Attempt 1
    H-->>R: HTTP 503
    Note over R: Backoff 1s
    R->>H: Attempt 2
    H-->>R: HTTP 503
    Note over R: Backoff 2s
    R->>H: Attempt 3
    H-->>R: Success
    R-->>C: Success
    C-->>Q: basic.ack
```

The broker delivers **a single delivery**. All three handler calls occur while the delivery remains **unacked**. If the third attempt still fails, the recoverer or container decides how to finish.

### 3.2. Why Does It Fit When There Is No Outer Transaction?

Spring AMQP documentation recommends stateless retry when:

- The handler needs no transaction wrapping the entire retry advice.
- Or **the transaction is started inside the retry callback**, since each handler re-invocation can start a fresh transaction.

For example, a handler has `@Transactional` on a **Spring bean proxy invoked properly through its proxy**: the container's retry advice calls the method on each attempt, and the handler method's transaction is freshly established per call. This can work well, though you should verify advice ordering, bean proxying, and actual rollback behavior with integration tests.

**Unsuitable if a transaction was already opened outside the retry advice.** When the first attempt throws an exception, the outer transaction may be marked rollback-only and the connection/JPA session may no longer be usable, yet stateless retry still tries to call the handler again inside **the same transaction**.

### 3.3. When Does Stateless Become an “In-JVM Retry Storm”?

Suppose each listener calls an API that hangs for 2 seconds and fails, retrying 3 times with backoff. A single consumer can be tied up for many seconds on **one message**, causing:

- `messages_unacknowledged` to stay elevated.
- Queue `ready` depth to grow even with unchanged consumer count.
- Listener threads—and sometimes transactions/DB connections—to be held for long durations.
- Processing time to exceed the broker consumer acknowledgement timeout or shutdown timeout.
- With high `concurrency`, many listeners to retry together and pile load onto a failing API.

Stateless retry **is not broker-side delayed retry**. For delays lasting minutes or hours, it is usually better to **release the consumer** and move to a retry queue / delayed workflow rather than sleeping inside the listener.

## 4. Stateful Retry: Tracking the Same Message Across Redeliveries

### 4.1. Sequence with a Container-Level Transaction

Suppose a container uses a transaction manager outside the advice, and the handler throws an exception:

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant LC as Listener container + Transaction
    participant R as Stateful RetryInterceptor
    participant H as Handler
    Q-->>LC: Deliver evt-100 (messageId=evt-100)
    LC->>R: Invoke (key=evt-100)
    R->>H: Attempt 1
    H-->>R: Exception
    R-->>LC: Propagate exception
    LC->>LC: Rollback transaction
    LC-->>Q: Requeue/nack per config
    Q-->>LC: Redeliver evt-100
    LC->>R: Invoke (key=evt-100, retry context)
    R->>H: Attempt 2
    H-->>R: Success
    R-->>LC: Success
    LC-->>Q: ACK/commit per config
```

**Key difference:** the exception must escape so the container/transaction layer rolls back before the next retry. A retry context keyed by message identity lets the interceptor recognize a message that failed previously.

Do not turn the diagram into a rigid rule that “every attempt must occur on a new channel or JVM”. RabbitMQ may redeliver to **the same consumer**, another consumer, or another instance; exact behavior depends on retry policy, queue state, and topology.

### 4.2. Why Is a Stable Message Identifier Required?

Stateful retry must correlate:

```text
delivery 1: evt-100 -> failed attempt 1
delivery 2: evt-100 -> failed attempt 2
delivery 3: evt-100 -> success / exhausted
```

Typically Spring AMQP uses the **AMQP `messageId` property** as the key, yet this field is **optional in AMQP 0.9.1**. Producers must set it intentionally, or listener retry must provide an equivalent `MessageKeyGenerator`.

Never use:

- `deliveryTag`: valid only on one channel and changes upon redelivery.
- `consumerTag`: identifies a consumer registration, not a message.
- `redelivered`: boolean flag, not unique.
- `hashCode()` of the `byte[] body` array: object identity hash, can change.
- An `orderId` shared across **multiple distinct events** if the contract permits multiple valid messages for the same order.

**A stateful retry identity must be both unique per message to track and stable across redeliveries of that exact message.**

### 4.3. The `redelivered` Flag and `NewMessageIdentifier`

The stateful interceptor has a `NewMessageIdentifier` optimization; by default it can inspect `redelivered` to tell whether a delivery is likely a new message. That is a **retry-context lookup optimization**, not an idempotency mechanism.

`redelivered=false` does not mean the application has never seen **the same business event**: the producer may have republished a duplicate as a new AMQP message. Nor does `redelivered=true` prove the previous attempt committed to the DB. Only `eventId`/unique constraints prevent duplicated side effects.

### 4.4. Stateful Does Not Mean Retry State Is Persisted on the Broker

By default, the Spring Retry context/cache lives in **application process memory**. If the JVM restarts, the retry cache can be lost; if RabbitMQ redelivers to **another pod**, that pod does not automatically possess the old pod's full retry history.

Consequences:

- `maxRetries=2` is **not a durable guarantee** that a logical event will be processed at most three times across crashes/redeploys/pods.
- If you need a system-wide attempt budget, store a durable counter in DB/job state, or use a queue type's delivery-limit capability on a verified RabbitMQ version.
- Even while retry state survives in the JVM, duplicate publishes can still create duplicate logical events; separate idempotency is still required.

Stateful retry solves **coordinating retries and rollbacks** within a delivery flow; it is **not** a distributed workflow engine.

## 5. Preparing Exchanges, Queues, Bindings, and DLQ

The example uses a direct exchange `jobs.events`. A `job.run` message is sent to `jobs.work.q`. If retries exhaust and the recoverer requests reject without requeue, the broker routes it through `jobs.dlx` to `jobs.failed.q`.

```mermaid
flowchart LR
    P[Producer<br/>RabbitTemplate]
    E{{jobs.events}}
    W[(jobs.work.q)]
    L[Retrying listener]
    DLX{{jobs.dlx}}
    D[(jobs.failed.q)]
    P -->|job.run| E -->|binding| W
    W --> L
    W -.->|reject without requeue| DLX -->|job.failed| D
```

Local/test topology:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("local")
class LocalRetryTopology {

    @Bean
    Declarables retryResources() {
        DirectExchange events =
                new DirectExchange("jobs.events", true, false);
        DirectExchange dlx =
                new DirectExchange("jobs.dlx", true, false);

        Queue work = QueueBuilder.durable("jobs.work.q")
                .deadLetterExchange("jobs.dlx")
                .deadLetterRoutingKey("job.failed")
                .build();

        Queue dead = QueueBuilder.durable("jobs.failed.q").build();

        Binding workBinding = BindingBuilder.bind(work)
                .to(events).with("job.run");
        Binding deadBinding = BindingBuilder.bind(dead)
                .to(dlx).with("job.failed");

        return new Declarables(
                events, dlx, work, dead, workBinding, deadBinding);
    }
}
```

`Declarables` describes the topology so Spring `RabbitAdmin` can declare it when the application has permissions. Production typically manages exchanges/queues/bindings/DLX via IaC or operations teams; do not modify arguments of an existing queue simply by redeploying.

**DLX/DLQ must actually exist.** If the recoverer emits a reject-without-requeue signal yet the queue has no DLX or matching route, the message can be **discarded**.

## 6. Producer: Must Supply `messageId` for Stateful Retry

RabbitMQ does not auto-generate `MessageProperties.messageId` reliably to guarantee stateful identity. The producer explicitly sets it:

```java
import java.util.UUID;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class JobPublisher {

    private final RabbitTemplate template;

    JobPublisher(RabbitTemplate template) {
        this.template = template;
    }

    String publishNewJob(String jobId) {
        String messageId = UUID.randomUUID().toString();

        template.convertAndSend(
                "jobs.events",
                "job.run",
                jobId,
                message -> {
                    message.getMessageProperties()
                            .setMessageId(messageId);
                    return message;
                });

        return messageId;
    }
}
```

Here:

- `jobId` is business data.
- `messageId` identifies **an AMQP message** so stateful advice can recognize it across redeliveries.
- When the broker **redelivers the same message**, `messageId` retains its old value.
- If the producer republishes a new message due to timeout, decide the contract: preserve **eventId/idempotency key** for the logical event or create a new `messageId` per publish attempt. Never conflate the two identifiers casually.
- `RabbitTemplate.convertAndSend(...)` finishing does not mean the broker confirmed the publish; critical events need publisher confirms/returns.

Converters can optionally auto-generate message IDs if appropriate, but always inspect **the actual values at the broker/consumer** and uniqueness under load.

## 7. Stateless Retry Example with `SimpleRabbitListenerContainerFactory`

Primary example targeting **Spring AMQP 4.2**:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("stateless-demo")
class StatelessRetryConfig {

    @Bean("statelessListenerFactory")
    SimpleRabbitListenerContainerFactory statelessListenerFactory(
            ConnectionFactory connectionFactory) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setPrefetchCount(5);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);

        factory.setAdviceChain(
                RetryInterceptorBuilder.stateless()
                        .maxRetries(2) // Initial + up to 2 retries
                        .backOffOptions(1_000, 2.0, 5_000)
                        .recoverer(new RejectAndDontRequeueRecoverer())
                        .build());

        return factory;
    }
}
```

Here `backOffOptions(initialInterval, multiplier, maxInterval)` takes durations in **milliseconds**. With two retries, theoretical backoff is around 1 second then 2 seconds, subject to scheduler, execution, and version behavior.

Listener:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("stateless-demo")
class StatelessJobListener {

    private final JobHandler jobHandler;

    StatelessJobListener(JobHandler jobHandler) {
        this.jobHandler = jobHandler;
    }

    @RabbitListener(
            id = "jobs-stateless",
            queues = "jobs.work.q",
            containerFactory = "statelessListenerFactory")
    public void consume(String jobId) {
        jobHandler.execute(jobId);
    }
}
```

For the code to be meaningful, the application needs a business interface:

```java
public interface JobHandler {
    void execute(String jobId);
}
```

`JobHandler` is a user-defined interface, not part of Spring AMQP. With the default converter, a `String` payload fits the example; when consuming JSON DTOs, add the corresponding converter and validation.

### 7.1. Illustrative Timeline

```text
messageId=msg-123, handler calls an API returning 503:

t=0s      attempt #1 -> failure
t≈1s      attempt #2 -> failure
t≈3s      attempt #3 -> success

Spring Retry returns success.
Container AUTO ACKs the message.
Broker sees one acknowledged delivery.
```

If attempt #3 still fails, `RejectAndDontRequeueRecoverer` tells the container to **reject without requeue**. If the queue has a DLX, the message is routed to the DLQ.

**Do not enable** both `stateless-demo` and `stateful-demo` (next section) simultaneously on the same `jobs.work.q` when comparing the two modes; they become competing consumers and split messages across consumers via the broker.

### 7.2. Why Configure an Explicit Recoverer?

Without a proper recoverer configured, behavior upon retry exhaustion may surprise you. A default `MessageRecoverer` in Spring AMQP may simply log a warning and **swallow the error**; once the exception is swallowed, the container may ACK, and **the broker DLX will never receive the failed message**.

Therefore, when intending to use **broker DLX**, explicitly configure:

```java
.recoverer(new RejectAndDontRequeueRecoverer())
```

Then verify the message actually lands in `jobs.failed.q`. Never just read a “retries exhausted” log line and assume the DLQ received it.

## 8. Stateful Retry Example with Message Identity

When the listener needs the exception to **escape outside the advice** so the container transaction rolls back, use stateful retry:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("stateful-demo")
class StatefulRetryConfig {

    @Bean("statefulListenerFactory")
    SimpleRabbitListenerContainerFactory statefulListenerFactory(
            ConnectionFactory connectionFactory) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(1);
        factory.setPrefetchCount(1);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);

        factory.setAdviceChain(
                RetryInterceptorBuilder.stateful()
                        .maxRetries(2) // Requires the same messageId across redeliveries
                        .backOffOptions(1_000, 2.0, 5_000)
                        .recoverer(new RejectAndDontRequeueRecoverer())
                        .build());

        return factory;
    }
}
```

Listener:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("stateful-demo")
class StatefulJobListener {

    private final JobHandler jobHandler;

    StatefulJobListener(JobHandler jobHandler) {
        this.jobHandler = jobHandler;
    }

    @RabbitListener(
            id = "jobs-stateful",
            queues = "jobs.work.q",
            containerFactory = "statefulListenerFactory")
    public void consume(String jobId) {
        jobHandler.execute(jobId);
    }
}
```

All messages using this mode **must carry a unique/stable `messageId`** or an equivalent key generator. When the handler throws on the first run:

- The advice records the attempt under key `messageId`.
- The exception propagates out so the container/transaction rolls back.
- Depending on requeue/rollback policy, the broker redelivers the message.
- When the same `messageId` is redelivered **to the same JVM still holding the retry context**, the interceptor recognizes this as the next attempt.
- Once attempts are exhausted, `RejectAndDontRequeueRecoverer` requests reject without requeue so the message enters the DLQ if routed properly.

If a listener uses only the SMLC setup above **without an external transaction**, stateful retry can still execute retries, though the rationale for choosing that mode is weaker; place transactions where rollbacks are needed and test actual rollbacks.

### 8.1. Coordinating with a Transaction Wrapping the Listener

When the **container** manages a transaction manager, the transaction can wrap outside the retry advice. This is the primary scenario for stateful retry.

An **intentional** configuration:

```java
@Bean("statefulTransactionalFactory")
SimpleRabbitListenerContainerFactory statefulTransactionalFactory(
        ConnectionFactory rabbitConnectionFactory,
        org.springframework.transaction.PlatformTransactionManager
                businessTransactionManager) {

    var factory = new SimpleRabbitListenerContainerFactory();
    factory.setConnectionFactory(rabbitConnectionFactory);
    factory.setTransactionManager(businessTransactionManager);
    factory.setChannelTransacted(true);
    factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
    factory.setPrefetchCount(1);

    factory.setAdviceChain(
            RetryInterceptorBuilder.stateful()
                    .maxRetries(2)
                    .recoverer(new RejectAndDontRequeueRecoverer())
                    .build());

    return factory;
}
```

**Only use this configuration after clearly verifying** what `businessTransactionManager` is (e.g., DB) and how Spring synchronizes transactions with AMQP channels in your system. Never assume it creates an **atomic distributed XA transaction** between RabbitMQ and the database.

Because the container transaction **wraps the listener invocation**, a failed first attempt must roll back before retrying makes sense. Stateful advice enables that by letting the exception cross the outer boundary. Trying to use stateless retry in the same layout leaves an outer transaction already marked failed and unrecoverable across handler re-invocations.

### 8.2. Distinguishing from Method-Level `@Transactional`

A `@Transactional` annotation directly **on the handler** can cause **each handler call** to open its own transaction (depending on AOP/proxying). Therefore, **seeing `@Transactional` does not automatically mean stateful is mandatory**.

Draw the boundary:

```text
A. Container -> Stateless retry -> @Transactional handler
   Each attempt can get its own transaction if AOP is wired properly.
   Stateless can fit well.

B. Container transaction -> Stateful retry -> Handler
   Exception must escape retry advice so the outer transaction rolls back.
   Stateful is usually better suited.
```

This is a decision about **where the transaction begins**, not a blanket rule that “if DB uses transactions, use stateful”.

## 9. When a Message Has **No `messageId`**

AMQP 0.9.1 does not require senders to set `messageId`. Stateful retry needs a key by default. Per the Spring AMQP reference:

- Under stateful retry, a message with `messageId=null` is treated as **fatal to the consumer** by default after one retry; the consumer may be **stopped** to avoid undefined behavior.
- The listener container has a property `statefulRetryFatalWithNullMessageId`, defaulting to **`true`**.
- If set to **`false`**, the consumer is not stopped; the ID-less message is **rejected without requeue after one retry** and can enter the DLQ if the queue is configured for it.
- Test specifically on both `SimpleMessageListenerContainer` and `DirectMessageListenerContainer` if your application supports both.

**Do not solve this by arbitrarily using body bytes as the key.** Two distinct messages with identical bodies would collide in the same retry context; using array object identity is unstable across deserializations.

### 9.1. Custom `MessageKeyGenerator`

When you cannot change the producer yet messages carry a controlled `eventId` header, you can define:

```java
import org.springframework.amqp.rabbit.retry.MessageKeyGenerator;

@Bean
MessageKeyGenerator messageKeyGenerator() {
    return message -> {
        Object id = message.getMessageProperties()
                .getHeaders().get("eventId");

        if (id instanceof String eventId && !eventId.isBlank()) {
            return eventId;
        }

        // Never return deliveryTag, consumerTag, or byte[] identity.
        return null;
    };
}
```

Then wire it into the builder:

```java
RetryInterceptorBuilder.stateful()
        .messageKeyGenerator(messageKeyGenerator())
        .maxRetries(2)
        .recoverer(new RejectAndDontRequeueRecoverer())
        .build();
```

This example assumes `eventId` is **unique per message to track**, not shared across multiple events for one order. If the generator returns `null`, behavior depends on the Spring AMQP version; per modern Javadoc, it may skip stateful retries for that message and reject on failure. Do not rely on `null` as an automatic fallback while the producer contract remains unaligned.

For critical data, **the preferred solution** remains making the producer send a proper `messageId` from the start, rather than patching around it with hashes that do not guarantee uniqueness.

### 9.2. Stateful Retry Key vs. Idempotency Key

| Purpose | Example key | Scope |
| --- | --- | --- |
| Stateful retry | AMQP `messageId` or generator key | Identifies one message across deliveries in the retry cache |
| Business idempotency | `eventId` with DB unique constraint | Prevents duplicate side effects across producer retries, JVM restarts, and consumer instances |
| Publisher confirms correlation | `CorrelationData(eventId)` | Matches confirms to a publish attempt |
| Consumer ACK delivery tag | `deliveryTag` | ACKs a delivery **on the current channel** |
| Tracing | `traceId` | Correlates logs/spans; not necessarily unique per message |

You can design a stable `eventId` to serve multiple roles, but keep semantics distinct and verify uniqueness; **a stateful retry context is not an idempotency database**.

## 10. Spring Boot: Using YAML When Custom Java Advice Is Unneeded

Spring Boot supports listener retry under `spring.rabbitmq.listener.*.retry`. With **Spring Boot 4.1**, configuration is concise:

### 10.1. Stateless via YAML

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        concurrency: 2
        prefetch: 5
        acknowledge-mode: auto
        retry:
          enabled: true
          stateless: true
          max-retries: 2
          initial-interval: 1s
          multiplier: 2.0
          max-interval: 5s
```

`stateless: true` is also the default when listener retry is enabled in Boot. `max-retries: 2` means at most **two retries** after the initial attempt under Boot 4.1 semantics; specify it explicitly to avoid guessing.

### 10.2. Stateful via YAML

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        concurrency: 1
        prefetch: 1
        acknowledge-mode: auto
        retry:
          enabled: true
          stateless: false
          max-retries: 2
          initial-interval: 1s
          multiplier: 2.0
          max-interval: 5s
```

**Warning:** switching to `stateless: false` **does not auto-generate `messageId`** on producer messages. Messages must carry a valid ID or a configured `MessageKeyGenerator`. Also verify the recoverer and transaction boundary for your Boot version.

### 10.3. Boot 3.x Configuration Differs in Property Names

In **Spring Boot 3.5**, listener retry configuration metadata still uses:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        retry:
          enabled: true
          stateless: true
          max-attempts: 3
```

`max-attempts` means **total attempts** in Spring Boot 3.x (e.g., 3 = initial + 2 retries); it is **not a 1:1 count equivalent** to `max-retries` in Boot 4.1. Older Spring AMQP builders also had `maxAttempts(...)`; modern reference docs use `maxRetries(...)`. Never copy configuration and keep the same number without checking the release's semantics.

**Rule:** check your actual dependency tree and Spring Boot Configuration Metadata. Unknown properties may be silently ignored; the worst outcome is believing retry is active while the service actually requeues messages infinitely.

### 10.4. Boot Auto-Configuration or Custom Factory?

If you declare a new `SimpleRabbitListenerContainerFactory` bean and **skip Boot's configurer**, YAML properties may **not apply** to that factory. If you still want custom configuration, inject Boot's `SimpleRabbitListenerContainerFactoryConfigurer` to apply auto-configured settings before overriding.

To avoid **two stacked retry layers**:

- Choose **YAML/Boot auto-configured retry** *or* **custom `setAdviceChain(...)`** as the primary source of configuration.
- If different queues need different policies, define two named factories and reference `containerFactory` on `@RabbitListener`.
- Never let an endpoint receive Boot's retry advice while accidentally attaching another manual retry interceptor with different attempt counts without checking the execution chain.

## 11. Retries Exhausted: Recoverer Decides the Message's Fate

**This is where misunderstandings cause data loss.** Exhausting retries **does not automatically mean the broker puts the message into the DLQ**. How the recoverer exits decides whether the container ACKs or rejects and whether the broker ever sees a dead-letter event.

| Recoverer / exit behavior | Effect on original delivery | Automatically enters broker DLQ? |
| --- | --- | --- |
| `RejectAndDontRequeueRecoverer` | Throws `AmqpRejectAndDontRequeueException`; container rejects **without requeue** | **Possible**, if the queue has a valid DLX + route |
| Recoverer logs and returns normally | Exception is handled; container may ACK | **No**; broker considers it processed |
| `RepublishMessageRecoverer` | Application **publishes a new copy** to an error exchange/routing key; upon success original delivery is treated as recovered | Does not go through source queue's broker DLX; message lands at the **republish** destination |
| No recoverer / misconfigured | Depends on interceptor/container/default policy; may reject, requeue, or consume | **Never assume** |
| `ImmediateRequeueMessageRecoverer` | Requests message requeue | Not a durable terminal path; can cause loops |

**Key takeaway:** broker DLX handles **reject/nack without requeue from the source queue**, whereas `RepublishMessageRecoverer` is a **new publish** orchestrated by the application.

### 11.1. `RejectAndDontRequeueRecoverer` + DLX

```java
RetryInterceptorBuilder.stateless()
        .maxRetries(2)
        .recoverer(new RejectAndDontRequeueRecoverer())
        .build();
```

Queue `jobs.work.q` must have DLX `jobs.dlx`, binding `job.failed` to `jobs.failed.q`, and proper broker permissions. Without a target DLX, rejecting without requeue can **drop the message**.

`defaultRequeueRejected=false` on the listener container also routes certain unhandled exceptions to reject without requeue, yet it must not replace **explicitly defining a recovery strategy** on the interceptor.

### 11.2. `RepublishMessageRecoverer`

If you want to enrich the failure and route the message to a dedicated exchange published by the application:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.retry.RepublishMessageRecoverer;

@Bean
RepublishMessageRecoverer republishRecoverer(
        RabbitTemplate rabbitTemplate) {
    return new RepublishMessageRecoverer(
            rabbitTemplate, "jobs.error.events", "job.error");
}
```

Combined with the builder:

```java
RetryInterceptorBuilder.stateless()
        .maxRetries(2)
        .recoverer(republishRecoverer(rabbitTemplate))
        .build();
```

You must **provision `jobs.error.events` and bind `job.error`** to an error queue before using this example. This is an **alternative** to `jobs.dlx` in the lab; do not enable both expecting both to receive the same message.

`RepublishMessageRecoverer` can add failure metadata such as original exchange/routing key and exception headers. To avoid losing messages in the window between **error republish → original message ACK**, consider `RepublishMessageRecovererWithConfirms`, publisher confirms/returns, or a proper reconciliation workflow. Republish and ACK do not become a single atomic DB+broker transaction merely because a recoverer ran.

### 11.3. A Recoverer Can Swallow Exceptions

Do not write:

```java
(message, cause) -> {
    logger.warn("Skipping broken message", cause);
    // Returning normally: the message may be ACKed.
}
```

unless **the business genuinely permits dropping** the message. If you need to retain it for investigation, take a verifiable action: reject to DLQ, republish with confirmation, or persist to a quarantine/outbox store.

## 12. Retry Policy: Do Not Retry Every Exception

By default, Spring Retry can retry broad exception types. Yet a malformed JSON event or missing required field **will not become valid** 2 seconds later.

| Error group | Examples | Handling approach |
| --- | --- | --- |
| **Transient** | DB timeout, HTTP 503, rate limit, temporary connection pool exhaustion | Retry with backoff and limits |
| **Permanent** | Invalid JSON syntax, unsupported schema, invalid signature | Reject/quarantine/DLQ, alert producer |
| **Business conflict** | Order already canceled, stale version | Check state/reconcile; do not retry blindly |
| **Infrastructure outage** | Broker/network failure while publishing reply | Connection recovery and event state; not equivalent to handler error |
| **Duplicate** | EventId already processed | Idempotent handler returns success, container ACKs, no retry |

Use a `RetryPolicy`/`SimpleRetryPolicy` or predicate classifier appropriate to your version. Spring AMQP typically wraps handler exceptions in `ListenerExecutionFailedException`; if a classifier only inspects the outermost exception, you may retry the wrong failures. Enable **traverse causes** or inspect the true root cause in your policy.

For data errors occurring **before the handler is invoked** (such as message converter deserialization failures), retry advice and `ConditionalRejectingErrorHandler` can behave differently from exceptions thrown inside the handler. Integration-test conversion failures rather than only throwing `RuntimeException` inside the method.

## 13. Backoff, Prefetch, and Throughput

### 13.1. Exponential Backoff Does Not Turn a Consumer into a Scheduler

Example:

```text
Initial interval = 1s
Multiplier       = 2
Max interval     = 8s
Max retries      = 4

Wait intervals between attempts:
1s, 2s, 4s, 8s
Expected total wait ~15s (excluding processing time).
```

With **stateless** retry, these waits normally occupy the listener thread on the same delivery. If a pod has 10 consumers all retrying when the DB goes down, 10 threads can be tied up for 15 seconds or longer. This does not remove the payload from the queue; it still counts toward outstanding deliveries.

With **stateful** retry, the exception propagates to roll back and requeue. When the broker redelivers depends on consumer count, ordering, and requeue policies; do not assume setting `backOffOptions` creates a **durable broker-side delay** in every topology.

For multi-minute delays, use **retry queues + TTL/DLX** or a suitable delayed-message mechanism with durable attempt budgets. Never use infinite `basicNack(requeue=true)` for permanent errors.

### 13.2. Prefetch Multiplies Pending Deliveries

Suppose:

```text
instances = 4
consumers/instance = 5
prefetch = 20

Approximate maximum outstanding deliveries:
4 × 5 × 20 = 400
```

If a dependency fails, hundreds of messages can be held unacked/retrying and requeue simultaneously after a consumer crash. High prefetch improves throughput under healthy load, yet can amplify **redelivery storms** and extend how long consumers hold messages.

### 13.3. Both Stateless and Stateful Have Costs

| Signal | Stateless | Stateful |
| --- | --- | --- |
| Consumer thread held during a delivery | Noticeable with long backoffs | May hold less per cycle if rolled back/requeued, though policy-dependent |
| Broker redeliver rate | Not increased by internal retries | Can rise when exceptions cause requeues |
| Work ordering | Holds delivery while retrying | Requeuing can allow later messages to execute first |
| Retry context memory | Scoped to one invocation | Spans multiple deliveries in the JVM |
| Retry count across service restarts | In-flight state lost | Also not durable by default |
| DLQ after exhaustion | Needs recoverer/reject | Needs recoverer/reject |

**Do not choose stateful by default to boost throughput.** It mainly solves transaction rollback and attempt correlation. Benchmark both under realistic load and inspect queue ready/unacked/redelivery metrics.

## 14. RabbitMQ `delivery-limit` and Spring Retry Are Different

A RabbitMQ queue, especially a **quorum queue**, can enforce a broker-managed **delivery-limit**. This mechanism is **separate** from Spring's `RetryInterceptorBuilder.maxRetries(...)`.

| Mechanism | Where state lives | What does it bound? |
| --- | --- | --- |
| Spring stateless | Inside a single listener invocation | In-process handler invocations |
| Spring stateful | Process retry context/cache by message key | Attempts across deliveries **while state remains** |
| Quorum `x-delivery-limit` | Broker/queue per RabbitMQ version | Unsuccessful message deliveries per broker semantics |
| Retry queue + TTL/DLX | Broker queue policies and headers/metadata | Retry loops/delays per application-designed topology |
| DB attempt counter | Persistent application store | Business retry budget across pods/restarts |

**Never add or subtract these numbers as a single counter.** One stateless delivery can invoke the handler multiple times while the broker sees one delivery; a stateful attempt can cause a broker redelivery; when republishing a new message, the old message's delivery limit does not carry over.

Starting with RabbitMQ 4.0, quorum queues have a **default delivery limit of 20** unless overridden by policy/argument. RabbitMQ 4.3+ changes how certain requeue behaviors (such as `basic.nack`) are counted. If your architecture relies on `delivery-limit` to terminate retries, verify on your running broker version rather than treating a generic diagram as a guarantee.

## 15. Consumer ACK, Transactions, and Idempotency

### 15.1. Consumer ACK Is Not a Publisher Confirm

Producers using `RabbitTemplate` receive **publisher confirms** to know the broker handled the publish. Consumer containers send **consumer ACKs** once a delivery is processed according to the active mode. The two ACKs are **unrelated in terms of business confirmation**.

Listener retry occurs **after the message has reached a queue and been delivered**. It cannot fix a producer publishing to the wrong exchange or routing key. You need accurate exchanges/bindings and publisher returns/mandatory to catch NO_ROUTE.

### 15.2. ACK Timing Relative to DB Commit

Two sequences can cause incidents:

```text
A. DB commit succeeds -> JVM crashes before broker receives ACK
   => Broker redelivers -> handler may run again.

B. Broker receives ACK -> JVM crashes before DB commit
   => Message is gone and cannot redeliver -> side effects may be lost.
```

Solutions:

- Only ACK after business effects are durably persisted.
- Use `eventId` and a **unique constraint / atomic guard** inside the DB transaction.
- When an external API supports idempotency keys, pass that key across attempts.
- If business logic emits a new message after DB commit, consider a **transactional outbox**.
- Have reconciliation for uncertain outcomes.

### 15.3. DB Idempotency Example

```sql
CREATE TABLE processed_event (
    event_id VARCHAR(128) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Instead of:

```java
if (!repository.existsById(eventId)) {
    callPaymentApi();
    repository.save(eventId);
}
```

(which has a race condition), use atomic inserts/unique constraints and coordinate transactions/side effects architecturally. If the system calls **payments**, an idempotency key on the payment API is necessary even when your database already has a unique index.

**Never use the stateful retry cache for deduplication**, because that cache does not span every JVM, every republish, or every broker redelivery session.

## 16. Monitoring and Retry Runbook

Monitor at least:

| Metric (example names) | Purpose |
| --- | --- |
| `listener_attempts_total{queue,outcome}` | Handler attempts; stateless can exceed broker deliveries |
| `retry_exhausted_total{queue,cause}` | Messages that exhausted the retry budget |
| `retry_backoff_seconds` | Total time spent waiting in retries |
| `listener_processing_latency` | p50/p95/p99 latency including retries if measured end-to-end |
| `rabbitmq_queue_messages_ready` | Queue backlog |
| `rabbitmq_queue_messages_unacked` | Deliveries awaiting ACK |
| `rabbitmq_queue_redeliver_rate` | Broker redeliveries, often rises with stateful requeue |
| `dlq_message_count` | Messages rejected after exhaustion |
| `missing_message_id_total` | Violations of stateful identity contract |
| `outbox_pending_count` | Events awaiting broker confirmation |
| `idempotency_duplicate_total` | Logical duplicates suppressed |

These metric names are **suggestions**, not guaranteed defaults emitted by Spring/RabbitMQ. Never put `messageId`/`eventId` in metric labels due to high cardinality; put them in structured logs/traces instead.

### 16.1. Investigating “Message Retrying Forever”

1. Determine whether the message is in **stateless internal attempts** or **broker requeue/redelivery**.
2. Check `listener.simple.retry.stateless`/`direct.retry.stateless`, retry counts, exception class, and root cause.
3. Inspect `defaultRequeueRejected`, the recoverer, and whether `AmqpRejectAndDontRequeueException` is thrown.
4. Cross-check broker `ready`, `unacked`, `redeliver rate`, DLX/bindings, and DLQ.
5. If stateful, verify every message has a stable `messageId`, key generator does not collide, and retry context stays in the same JVM.
6. Check whether handler code swallows exceptions and returns success.
7. Measure backoff time and occupied consumers; is it piling load onto a degraded DB?
8. Inspect queue type/quorum `delivery-limit` and RabbitMQ version.
9. For messages in the DLQ, diagnose the failure, fix producer/schema/handler, then **replay with limits** while preserving `eventId`.
10. Alert when the same `eventId` appears repeatedly or DLQ depth spikes after a rollout.

### 16.2. Useful Processing State Log Fields

```text
eventId=evt-42
messageId=msg-42
queue=jobs.work.q
retryMode=STATEFUL
attempt=2
errorClass=TransientDependencyException
redelivered=true
outcome=RETRY_SCHEDULED
```

This is a structured logging template, not automatic broker attributes. If logs print attempt numbers from the Spring Retry context, verify semantics for your exact version. Never log payloads containing PII, tokens, or payment details into exception headers or DLQs without access controls.

## 17. Verifiable Comparison Lab Exercises

**Setup:** local/test RabbitMQ, a Spring Boot app with `spring-rabbit` and compatible Spring Retry dependencies, and topology `jobs.events` → `jobs.work.q` plus `jobs.dlx` → `jobs.failed.q`. Activate `local,stateless-demo` **or** `local,stateful-demo` for each run—never both profiles at once. Use a handler that simulates transient failures by `jobId` and counts invocations.

### Exercise A — Stateless Retry Within One Delivery

1. Enable `stateless-demo`, configure `maxRetries=2`.
2. For a job `job-a`, make the handler fail twice then succeed on the third attempt.
3. Observe three handler invocations while the broker made only one initial delivery.
4. Verify the listener ACKs and `jobs.failed.q` stays empty for this job.
5. Make all three attempts fail; verify the recoverer rejects without requeue and the message arrives in the DLQ.
6. Change `backOffOptions` and measure how long the listener thread is held.

**Expected:** internal attempts are coordinated by stateless advice; `redelivered` need not become true.

### Exercise B — Stateful Retry with `messageId`

1. Switch to `stateful-demo`, ensuring the producer sets a stable `messageId="msg-b"`.
2. Have the handler fail twice then succeed.
3. Observe container rollback/requeue per config and broker redelivery; correlate handler calls.
4. Verify each delivery keeps the same `messageId` yet receives a new `deliveryTag`.
5. Let failures continue until budget exhaustion and inspect the DLQ.
6. Restart the JVM mid-retry and observe why retry history **is not guaranteed to persist**.

**Expected:** stateful retry needs message identity to correlate attempts inside the JVM, yet it is not a durable counter.

### Exercise C — Missing `messageId`

1. Send a message without `MessageProperties.messageId`.
2. Enable default stateful retry and have the handler throw an exception.
3. Observe that the consumer may stop under `statefulRetryFatalWithNullMessageId=true`.
4. In an isolated test environment, change the container property to `false`.
5. Repeat and verify the message is rejected after one retry and enters the DLQ if routed properly.
6. Add the message ID to the producer contract and verify the problem disappears.

**Expected:** do not use stateful retry when message sources cannot guarantee valid identity.

### Exercise D — Transaction Rollback

1. Configure a container with a transaction manager outside the retry advice.
2. Have the handler update the DB and throw an exception.
3. Test **stateless** and record rollback-only/rollback behavior (against a test DB).
4. Test **stateful**, observing exception propagation, transaction rollback, broker requeue, and re-receipt.
5. When the handler succeeds, verify it commits only once.
6. Evaluate your real transaction boundaries before deciding the production mode.

**Expected:** understand why Spring docs favor stateful retry when an outer transaction must roll back.

### Exercise E — Two Different Recoverers

1. With `RejectAndDontRequeueRecoverer`, drive a job to failure exhaustion.
2. Observe the message moving from the work queue through the **broker DLX** to the DLQ.
3. Switch to `RepublishMessageRecoverer` with a **dedicated provisioned error exchange/queue**.
4. Verify a new message is republished with error headers while the original delivery is resolved.
5. Simulate an error publishing to the error exchange; evaluate `RepublishMessageRecovererWithConfirms`.
6. Compare data-loss risks across both branches.

**Expected:** never confuse application republishing with broker dead-lettering.

### Exercise F — Boot 3 vs. Boot 4 and Overlapping Configs

1. On Boot 4.1, use `retry.max-retries=2` and `retry.stateless=true`.
2. Verify 1 initial run + 2 retries per configuration.
3. On Boot 3.x (if available), use `retry.max-attempts=3` for the equivalent goal.
4. Try switching to `stateless=false` while intentionally omitting `messageId` in a test environment; observe the failure.
5. Check whether a custom listener factory picks up YAML settings.
6. Ensure only one retry advice/retry chain applies to the endpoint.

**Expected:** never copy property names and attempt counts verbatim across major versions.

### Exercise G — Load, Prefetch, and Retry Storms

1. Start 4 consumers, prefetch 20, with a producer steadily emitting 100 messages/s.
2. Simulate the DB/API returning 503 for a few seconds.
3. Measure active handlers, retry attempts, `ready`/`unacked`, and DLQ depth.
4. Compare stateless vs. stateful under load, inspecting broker redelivery rate and client hold time.
5. Increase backoff, reduce concurrency/prefetch, and evaluate the effect.
6. Define a service-wide throttling policy when downstream fails; avoid stacked retries in both HTTP clients and Rabbit listeners.

**Expected:** retries recover brief failures without triggering cascading outages.

## 18. Production Checklist

Before enabling listener retries on a critical queue:

- **Transaction boundary:** Is an outer transaction wrapping the retry advice? If so, must exceptions trigger rollback before each attempt?
- **Mode:** Did you choose stateless for simplicity or stateful for real rollbacks? Are there matching integration tests?
- **Message identity:** Do statefully retried messages carry a stable/unique `messageId` or reliable `MessageKeyGenerator`?
- **Retry budget:** Did you clearly calculate “initial + retries”, property names, and Spring Boot version semantics?
- **Failure classification:** Are unrecoverable parse/schema/business errors excluded from retries?
- **Backoff:** Is it bounded, jittered if needed, and short enough not to tie up listener threads too long?
- **Recoverer:** Upon exhaustion, does it reject, republish, or swallow exceptions? Did you test actual broker DLX/DLQ?
- **ACK:** Does the listener use AUTO or MANUAL? Are there paths that forget to ACK or ACK before DB commit?
- **Concurrency:** Will `prefetch × consumers × replicas` overload memory, broker, or downstream during retries?
- **Durability:** If a JVM/pod restarts or messages shift pods, is the retry budget still tracked? Is DB attempt counting required?
- **Idempotency:** Does `eventId` have a unique constraint and external idempotency key where needed?
- **Deployment:** Are queues/exchanges/bindings/DLX provisioned with managed migrations and rollbacks?
- **Observability:** Are retry attempts, exhaustion, missing IDs, redeliveries, DLQ, publisher confirms/returns, and business completion tracked separately?
- **Batch:** Is there a batch listener? If consumer-created batches are used, have per-message recovery limits been evaluated?
- **Runbook:** Have broker outages, JVM crashes, DLQ replays, and poison messages been tested in a disposable environment?

## 19. Misconceptions to Avoid

| Claim | Accurate understanding |
| --- | --- |
| “Stateful means retry state is durably shared across all pods.” | Context normally lives in JVM memory; not shared or durable by default |
| “Stateless cannot be used with a database.” | It works when the transaction starts **inside** each retry callback |
| “`@Transactional` always requires stateful retry.” | Check whether the transaction sits **outside or inside** the advice |
| “`maxRetries=2` means at most 2 handler calls.” | Under newer semantics it means at most **2 retries after the initial attempt** |
| “Boot 3 and 4 use the same property name.” | Boot 3.5 has `max-attempts`; Boot 4.1 has `max-retries` |
| “A redelivered message proves stateless retried it.” | Stateless retry can happen within one delivery without redelivery |
| “Stateful is safe even without `messageId`.” | Missing IDs can be fatal to the consumer or cause rejection; needs a contract |
| “Use `deliveryTag` as the retry key.” | Delivery tags change whenever channel or delivery changes |
| “Stateful `maxRetries` replaces quorum `delivery-limit`.” | Two different mechanisms with different scopes and counters |
| “Retry gives exactly-once.” | Retries can increase duplicates; idempotency is required |
| “Exhausted retries automatically go to DLQ.” | Requires a reject-without-requeue recoverer and valid DLX/binding |
| “`RepublishMessageRecoverer` is broker DLX.” | It is a new application-level publish |
| “Default recoverers always preserve failed messages.” | A default may log and ACK/consume |
| “Backoff = broker delay.” | Listener retry does not automatically create a delayed queue |
| “Adding consumers fixes poison messages.” | Can worsen retry storms; use error classification and DLQ |
| “Consumer ACK equals publisher confirm.” | Two distinct, independent acknowledgements |
| “Once DB commits, duplicates cannot happen.” | Crash before consumer ACK still causes redelivery |
| “HTTP client retries and Rabbit listener retries are independent.” | Stacked retries multiply downstream calls |

## 20. Summary

**Stateless retry** re-invokes the handler within **a single delivery handling pass**. It is simpler and fits most workloads without an outer transaction or where each attempt starts its own transaction. **Stateful retry** tracks messages by `messageId`/`MessageKeyGenerator` and lets exceptions **propagate to roll back** before broker redelivery; it fits when a transaction boundary wraps outside the retry advice.

Both require **explicit retry budgets, sensible backoff, error classification, recoverers, and verified DLQs**. Stateful retry **does not durably persist history across JVMs**; stateless retry **does not create broker delays**. Either way, messages can arrive multiple times when ACKs are lost or producers republish, making **idempotency** part of the business contract.

To operate Spring AMQP reliably, keep responsibilities separate: `RabbitTemplate` and publisher confirms/returns on the send side, exchanges/queues/bindings on the broker, listener containers with ACK/retry/DLQ on the receive side, transactions/outbox in business logic, and metrics/logs for end-to-end reconciliation.

### Official References

- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): stateless/stateful retry, `messageId`, recoverers, transactions, and broker-based retries.
- [Spring AMQP — RetryInterceptorBuilder Javadoc](https://docs.spring.io/spring-amqp/docs/4.0.0-M5/api/org/springframework/amqp/rabbit/config/RetryInterceptorBuilder.html): builder API, retry policy, attempts/backoff, and recoverer; check Javadoc matching the exact release in use.
- [Spring AMQP — StatefulRetryOperationsInterceptorFactoryBean](https://docs.spring.io/spring-amqp/docs/4.0.0-M5/api/org/springframework/amqp/rabbit/config/StatefulRetryOperationsInterceptorFactoryBean.html): exception propagation/rollback and message identity.
- [Spring AMQP — MessageKeyGenerator](https://docs.spring.io/spring-amqp/docs/3.2.5/api/org/springframework/amqp/rabbit/retry/MessageKeyGenerator.html): unique and repeatable key requirements across deliveries.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `acknowledgeMode`, `defaultRequeueRejected`, `prefetchCount`, and `statefulRetryFatalWithNullMessageId`.
- [Spring Boot 4.1 — Common Application Properties](https://docs.spring.io/spring-boot/4.1/appendix/application-properties/index.html): `spring.rabbitmq.listener.simple.retry.stateless` and `max-retries`.
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html): listener retry `max-attempts` in Spring Boot 3.x.
- [Spring Boot — AMQP Messaging](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): auto-configured listener factory, recoverer, and customizers.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): consumer ACK/NACK, publisher confirms, requeue, and redelivery.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): broker dead-letter routing when messages are rejected.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): broker delivery limits and poison message handling.
