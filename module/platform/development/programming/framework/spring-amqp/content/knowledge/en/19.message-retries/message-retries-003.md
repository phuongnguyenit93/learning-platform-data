# RetryTemplate and Retry Interceptors by Version Line

## 1. Why Understand Retries by Spring Version?

In a **SPRING_AMQP** application, `RabbitTemplate` sends events to RabbitMQ via an exchange, routing key, and binding; `@RabbitListener` reads messages from a queue and executes business logic. Errors can occur on either side:

- The publisher cannot reach the broker or loses the connection mid-publish.
- While the consumer is processing a message, the database temporarily goes down.
- A payload with an invalid schema causes the listener to throw an error that **cannot be fixed by retrying**.
- The broker delivers a message, the consumer commits to the database, yet the ACK fails to reach the broker, leading to redelivery.
- The producer republishes because it did not receive a publisher confirm, creating another message carrying the same event ID.

Spring provides **retry** to re-execute a failed operation according to a policy, backoff, and recovery strategy. However, the retry API **changed across version lines**: Spring AMQP 2.x–3.x uses the Spring Retry library, whereas Spring AMQP 4.x moves to the retry API in Spring Framework Core. Even with the same class name `RetryTemplate`, imports, configuration, and attempt-count semantics of related APIs can differ.

This lesson belongs to the **Message Retries** chapter of the Spring AMQP module and focuses on:

1. Choosing the right `RetryTemplate` for **publisher-side `RabbitTemplate` calls**.
2. Choosing the right **stateless/stateful retry interceptor** for consumer-side `@RabbitListener`.
3. Distinguishing configuration between **Spring Boot 3.x / Spring AMQP 3.x** and **Spring Boot 4.x / Spring AMQP 4.x**.
4. Understanding how a recoverer decides between ACK, reject, requeue, or republish after retries are exhausted.
5. Using backoff, DLX/DLQ, publisher confirms, event IDs, and idempotency so retries neither lose nor double-process messages.
6. Designing tests and observability when upgrading versions.

**Convention in this lesson:** version-labeled Java examples **must not be mixed in the same codebase**. Pick one project version line, verify dependency management/Javadoc for that exact release, and use the matching examples.

## 2. Three Retry Layers Often Confused

```mermaid
flowchart LR
    S["Order Service"] -->|"RabbitTemplate publish"| P["Publisher retry<br/>RetryTemplate"]
    P --> X["RabbitMQ Exchange"]
    X -->|"binding"| Q["billing.orders Queue"]
    Q -->|"delivery"| A["Listener retry advice<br/>stateless/stateful"]
    A --> L["@RabbitListener<br/>Billing handler"]
    L --> DB["Billing DB"]
    A -->|"retries exhausted"| R["Recoverer"]
    R -->|"reject, no requeue"| DLX["DLX → DLQ"]
    R -->|"republish per contract"| ERR["Error Exchange"]
```

| Layer | Where does it happen? | Typical causes | Basic behavior |
| --- | --- | --- | --- |
| **Publisher retry** | `RabbitTemplate` before/during send operation | Connection/transport failure, certain `AmqpException`s | Retries **the send call**; can create duplicates if the previous attempt reached the broker |
| **Listener retry** | Advice around `@RabbitListener` invocation | Handler throws exception from a dependency or business logic | Reruns the handler per policy; then calls recoverer or lets the container handle the error |
| **Broker redelivery / dead-letter retry** | RabbitMQ queue and listener container | NACK/reject with requeue, channel closed before ACK, TTL/DLX, quorum delivery limit | Can redeliver the **delivery** or move it to another queue; attempt count and delay depend on broker policy |

In addition, **connection recovery** is a mechanism to reconnect to the broker, not automatically equivalent to business retry. `CachingConnectionFactory` and listener containers manage certain reconnect scenarios; they do not remember every uncertain publish outcome and do not make business handlers idempotent.

### 2.1. A Single Error Can Traverse Multiple Layers

For example, Billing Service receives `evt-101` and hits a database timeout:

1. The advice retries the handler three times on the consumer.
2. All three attempts fail; the recoverer requests reject without requeue.
3. RabbitMQ dead-letters the message to the DLQ if a valid DLX exists.
4. An operator fixes the issue and redrives the message to the main queue.
5. The consumer receives `evt-101` again; if the previous run partially committed side effects, idempotency must block duplicate processing.

**Multi-layer retries do not add up simply like an unbounded multiplication.** If the publisher also resends the same event, total handler executions can spike quickly. Each layer needs its own retry budget and metrics.

## 3. Compatibility Matrix: Spring Retry → Spring Core Retry

This is the most important part of the topic **“by version line in use”**.

| Project line | Primary retry runtime used in Spring AMQP | `RetryTemplate` import | How attempt count is configured | Migration notes |
| --- | --- | --- | --- | --- |
| Spring Boot 2.x / Spring AMQP 2.x | Spring Retry per BOM version | `org.springframework.retry.support.RetryTemplate` | `maxAttempts` in legacy policy | Legacy line; check exact API because minor versions differ |
| **Spring Boot 3.x / Spring AMQP 3.x** | **Spring Retry** (typically Spring Retry 2.x) | `org.springframework.retry.support.RetryTemplate` | `maxAttempts` is usually **total invocations**, including the first | Has `RetryInterceptorBuilder.stateless()/stateful()` using `maxAttempts(...)` |
| **Spring Boot 4.x / Spring AMQP 4.x** | **Spring Framework Core Retry** (Spring Framework 7.x) | `org.springframework.core.retry.RetryTemplate` | `maxRetries` is usually **retry attempts after the first** | Old Spring Retry APIs were replaced in Spring AMQP integration |
| Custom version/BOM projects | Must inspect actual dependencies | Do not infer from class name | Rely on Javadoc for the exact artifact | Do not copy imports from examples of another major version |

Major change in Spring AMQP 4.0: the `org.springframework.retry:spring-retry` dependency for built-in retry integration was replaced by Spring Framework's `org.springframework.core.retry` API; code creating policies, retry templates, and advice/customizers must be reviewed. In particular, **Spring Boot 4** provides `RabbitTemplateRetrySettingsCustomizer` and `RabbitListenerRetrySettingsCustomizer`; older generic customization hooks such as `RabbitRetryTemplateCustomizer` must be reviewed when upgrading.

### 3.1. Avoiding the “maxAttempts = maxRetries” Bug

To invoke an operation **at most three times, including the first attempt**:

| API | Expression | Maximum total invocations |
| --- | --- | --- |
| Spring Retry / Spring AMQP 3.x | `maxAttempts(3)` | 3 = 1 initial + 2 retries |
| Spring Core Retry / Spring AMQP 4.x | `maxRetries(2)` | 3 = 1 initial + 2 retries |
| Spring Boot 3.x YAML config | `retry.max-attempts: 3` | 3 |
| Spring Boot 4.x YAML config | `retry.max-retries: 2` | 3 |

**Do not simply rename the property and keep the value `3`:** in many 4.x APIs, that leads to **four total invocations** instead of three. When upgrading, run tests that count invocations and explicitly state “total attempts” rather than ambiguously writing “retry=3”.

### 3.2. Process to Identify Version Before Writing Code

Trace from **the project's actual build system and dependencies** during development/QA (this lesson does not require running a build):

1. Identify the Spring Boot major/minor and Spring AMQP version managed by the BOM.
2. Check the actual APIs on the classpath for `RetryTemplate`, `RetryPolicy`, and `RetryInterceptorBuilder`.
3. Check the valid property keys in Spring Boot's configuration metadata for that exact version.
4. Pick **one** retry mechanism per listener; do not enable Boot auto-retry and also attach advice doing the same job without accounting for total attempts.
5. Test invocation counts, delays, exceptions, and recoverers before upgrading production.

The following examples strictly separate **“for 3.x”** and **“for 4.x”** to avoid import/compile errors.

## 4. Retry Configuration in Spring Boot: Two Different YAMLs

### 4.1. Spring Boot 3.x / Spring AMQP 3.x

The configuration below fits the Spring Boot 3.x line, using `max-attempts` to express total attempts:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: ${RABBITMQ_VHOST:/}
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        prefetch: 20
        retry:
          enabled: true
          stateless: true
          max-attempts: 3
          initial-interval: 500ms
          multiplier: 2.0
          max-interval: 5s
    template:
      retry:
        enabled: true
        max-attempts: 3
        initial-interval: 500ms
        multiplier: 2.0
        max-interval: 5s
```

**The two retry blocks serve two distinct purposes:**

- `listener.simple.retry.*`: retries when the consumer callback fails.
- `template.retry.*`: retries synchronous errors during `RabbitTemplate` operations, usually related to broker connectivity.

You can enable either one or both if explicitly required; consumer retry does not imply publisher retry, and vice versa.

### 4.2. Spring Boot 4.x / Spring AMQP 4.x

Spring Boot 4.x renames the corresponding attempt-count property to `max-retries`:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: ${RABBITMQ_VHOST:/}
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        prefetch: 20
        retry:
          enabled: true
          stateless: true
          max-retries: 2
          initial-interval: 500ms
          multiplier: 2.0
          max-interval: 5s
    template:
      retry:
        enabled: true
        max-retries: 2
        initial-interval: 500ms
        multiplier: 2.0
        max-interval: 5s
```

The configurations in sections 4.1 and 4.2 have **equivalent intent: one initial run and up to two retries**. Do not mix `max-attempts` and `max-retries` in the same profile and expect the framework to infer what you meant.

**Why emphasize this?** Spring Boot may ignore unrecognized properties depending on binding settings; the service still boots yet runs with a different default retry behavior than expected. Always verify effective configuration and actual execution counts in tests.

### 4.3. Adding Delay Does Not Create a Delayed Queue

`initial-interval`, `multiplier`, and `max-interval` create **client/application-side** backoff within the retry scope itself. For stateless listeners, a delivery can remain held during retries; a worker sleeping between attempts still occupies application resources.

If you need delays of minutes or hours, consider a **retry queue/DLX**, scheduler, or durable job storage. Do not use long in-process sleep/backoff for thousands of deliveries and expect the container to scale infinitely.

### 4.4. Direct Listener Container

The examples above use `listener.type: simple`. For `DirectRabbitListenerContainerFactory`, Spring Boot provides the `spring.rabbitmq.listener.direct.retry.*` namespace per version line. Container mechanics, prefetch, and concurrency are not identical to the simple container; configure the exact factory that `@RabbitListener` uses.

## 5. RetryTemplate on the Publisher: Purpose and Limits

`RabbitTemplate.convertAndSend(...)` can encounter `AmqpException` when failing to acquire a channel or when a connection breaks. `RetryTemplate` helps re-execute **the send call** according to a retry policy.

```mermaid
sequenceDiagram
    participant A as OrderService
    participant R as RetryTemplate
    participant T as RabbitTemplate
    participant B as RabbitMQ
    A->>T: convertAndSend(eventId=evt-101)
    T->>R: retry operation
    R->>B: publish attempt 1
    B--xR: connection/error
    Note over R,B: First publish outcome may be uncertain
    R->>B: publish attempt 2
    B-->>R: send succeeded at call level
    R-->>A: return
    Note over A,B: Does not guarantee only one copy in broker
```

**`RetryTemplate` does not replace publisher confirms/returns.** A send call returning normally may only prove the client handed the publish command to the channel; the broker can still handle confirms asynchronously or return the message if no route matches. If the connection drops after the broker accepted the message, retrying can produce duplicate messages.

### 5.1. Spring AMQP 3.x: Configuring RabbitTemplate with Spring Retry

Example **for Spring Boot 3.x / Spring AMQP 3.x only**, with a compatible Spring Retry dependency on the classpath:

```java
package example.messaging;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import org.springframework.retry.backoff.ExponentialBackOffPolicy;
import org.springframework.retry.policy.SimpleRetryPolicy;
import org.springframework.retry.support.RetryTemplate;

@Configuration
public class PublisherRetryConfig3 {

    @Bean
    RabbitTemplate rabbitTemplate(ConnectionFactory connectionFactory) {
        RetryTemplate retry = new RetryTemplate();

        // Maximum 3 total attempts, including the first.
        retry.setRetryPolicy(new SimpleRetryPolicy(3));

        ExponentialBackOffPolicy backoff = new ExponentialBackOffPolicy();
        backoff.setInitialInterval(500L);
        backoff.setMultiplier(2.0);
        backoff.setMaxInterval(5_000L);
        retry.setBackOffPolicy(backoff);

        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setRetryTemplate(retry);
        return template;
    }
}
```

When defining a custom `RabbitTemplate` bean yourself, some Spring Boot auto-configuration settings (converter, callbacks, observation, publisher confirms...) may **not be applied automatically** as they would on a Boot-created template. In real projects, prefer `spring.rabbitmq.template.retry.*` when sufficient, or use `RabbitTemplateConfigurer` to inherit required settings before customizing cleanly.

Do not register `PublisherRetryConfig3` alongside a 4.x publisher config bean. If the IDE reports `org.springframework.retry.*` does not exist, do not mistakenly import `org.springframework.core.retry.*` into a 3.x example.

### 5.2. Spring AMQP 4.x: RabbitTemplate Using Spring Core Retry

Example **for Spring Boot 4.x / Spring AMQP 4.x only**, based on Spring Framework 7's `org.springframework.core.retry`:

```java
package example.messaging;

import java.time.Duration;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import org.springframework.core.retry.RetryPolicy;
import org.springframework.core.retry.RetryTemplate;

@Configuration
public class PublisherRetryConfig4 {

    @Bean
    RabbitTemplate rabbitTemplate(ConnectionFactory connectionFactory) {
        // 1 initial + up to 2 retries => max 3 invocations.
        RetryPolicy policy = RetryPolicy.builder()
                .maxRetries(2)
                .delay(Duration.ofMillis(500))
                .multiplier(2.0)
                .maxDelay(Duration.ofSeconds(5))
                .build();

        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setRetryTemplate(new RetryTemplate(policy));
        return template;
    }
}
```

Here `RetryPolicy.builder().maxRetries(2)` expresses **two retries after the initial attempt**, unlike the older Spring Retry `new SimpleRetryPolicy(3)`.

If deep customization is unnecessary, prefer the matching Boot 4.x properties, or `RabbitTemplateRetrySettingsCustomizer` to adjust Boot's integrated retry settings. Do not add legacy `spring-retry` expecting Spring AMQP 4 to automatically pick up the old APIs.

### 5.3. Why Is an Outbox Needed Even with RetryTemplate?

Suppose a publisher emits event `evt-101`:

1. The broker receives copy 1, and the publisher confirm is lost.
2. The client sees an error or timeout per the active mechanism.
3. `RetryTemplate` or the dispatcher sends copy 2.
4. The consumer receives both copies, each carrying `messageId=evt-101`.

Therefore:

- The event ID must be generated **once** in the business layer and preserved across every attempt.
- To guarantee the event is not lost if the producer crashes, store the event/outbox **in the same transaction as the business state change**.
- Confirms/returns and outbox state should distinguish `CONFIRMED`, `UNROUTABLE`, and `UNKNOWN`.
- Consumers must be idempotent, typically via a unique key on `(consumerName,eventId)`.

An in-memory retry inside `RabbitTemplate` **is not equivalent to an outbox workflow that survives restarts**.

## 6. Listener Retry Interceptor: Purpose of the Advice Chain

On the consumer side, an interceptor wraps **a single listener invocation**. When the handler throws an exception, the interceptor decides whether to retry per policy, applies backoff, and delegates to a **recoverer** once the budget is exhausted.

```mermaid
flowchart TD
    Q["Queue delivery"] --> C["Listener container"]
    C --> A["Retry advice/interceptor"]
    A --> H["@RabbitListener handler"]
    H --> DEC{"Handler succeeded?"}
    DEC -->|Yes| ACK["Container ACK per ack mode"]
    DEC -->|No| RET{"Retry budget left?"}
    RET -->|Yes| WAIT["Backoff then retry"]
    WAIT --> H
    RET -->|No| REC["MessageRecoverer"]
    REC -->|Throw reject| DLX["Broker rejects without requeue<br/>DLX if configured"]
    REC -->|Republish succeeded| ERROR["Error exchange / error queue"]
    REC -->|Handle and return normally| ACK
```

**Danger point:** if a recoverer merely logs and returns normally, the container may treat the delivery as handled and send an ACK; the message may **never enter the broker's DLQ**. Always pick a recoverer matching your contract.

### 6.1. Stateless Retry

Stateless retry invokes the handler multiple times **within the same advice call**, without remembering retry state across broker redeliveries.

- Simpler; suits pure logic or transactions started **inside each attempt**.
- A delivery can remain unacknowledged during retries/backoff.
- If the handler already produced side effects before throwing, subsequent attempts may repeat them.
- Stateless retry cannot persist attempt counts across process restarts.
- Once retries are exhausted, the recoverer decides to reject, republish, or log.

### 6.2. Stateful Retry

Stateful retry tracks context by **message identity** to maintain retry state across invocations/redeliveries, suitable when a transaction outside the retry must roll back and the exception must propagate out to the container.

- Requires a stable, sufficiently unique **message key**, usually taken from AMQP `messageId`.
- When the handler fails, the exception can propagate so the container rolls back/rejects and triggers a new delivery.
- A subsequent redelivery can resume the prior retry state while the retry context remains available.
- If the process restarts or the context cache expires, do not assume the counter resumes accurately from the previous run.
- Stateful retry does not replace broker-side delivery counts or retry state stored **durably** in a DB.

With stateful retry, **messages missing `messageId` are a real issue**. Spring AMQP provides `statefulRetryFatalWithNullMessageId`; settings governing stopping the consumer or rejecting ID-less messages vary by version. Never enable stateful retry on a queue receiving messages from producers that omit `messageId` without testing first.

### 6.3. Decision Table: Stateless vs. Stateful

| Scenario | Lean toward | Why |
| --- | --- | --- |
| Read-only handler or idempotent logic, transaction opened inside method | **Stateless** | Can re-run inside a single advice invocation |
| Transaction started **outside** retry scope and must roll back on error | **Stateful** | Exception must escape to the container/transaction boundary |
| Message has a stable event ID and needs retry state across redelivery | **Stateful**, if policy fits | Has identity to reuse retry context |
| Message lacks a stable ID | **Stateless** or fix publisher contract | Stateful easily mishandles missing keys |
| Retry delay lasts minutes | **Broker retry queue / scheduler / durable job** | Should not hold consumer threads/channels during long backoff |
| External API is non-idempotent | Not solved by mode selection alone | Retries can invoke the API multiple times; need operation IDs/reconciliation |

**Note:** Interceptor statefulness does not mean a durable database workflow. In-memory retry state can be lost if the application dies; use outbox/inbox or appropriate broker metadata when state must survive restarts.

## 7. Spring AMQP 3.x: Configuring Retry Interceptor with Spring Retry

This example is **for Spring Boot 3.x / Spring AMQP 3.x only**. It uses `RetryOperationsInterceptor` and `RetryInterceptorBuilder` with `maxAttempts(3)`.

### 7.1. Stateless Interceptor with RejectAndDontRequeueRecoverer

```java
package example.messaging;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import org.springframework.retry.interceptor.RetryOperationsInterceptor;

@Configuration
public class BillingRetryConfig3 {

    @Bean
    RetryOperationsInterceptor billingRetryAdvice() {
        return RetryInterceptorBuilder.stateless()
                .maxAttempts(3) // 1 initial + up to 2 retries
                .backOffOptions(500L, 2.0, 5_000L)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build();
    }

    @Bean("billingListenerContainerFactory")
    SimpleRabbitListenerContainerFactory billingListenerContainerFactory(
            ConnectionFactory connectionFactory,
            RetryOperationsInterceptor billingRetryAdvice) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        factory.setAdviceChain(billingRetryAdvice);
        return factory;
    }
}
```

Listener using this factory:

```java
package example.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingRetryListener {

    @RabbitListener(
            id = "billing-retry-listener",
            queues = "billing.orders",
            containerFactory = "billingListenerContainerFactory")
    public void handle(String orderId) {
        // Re-invoked on exceptions per retry policy.
        // Side effects must be idempotent.
        processOrder(orderId);
    }

    private void processOrder(String orderId) {
        // Call real transactional service.
    }
}
```

The `billing.orders` queue and a matching binding—such as exchange `orders.events` + routing key `orders.created`—must exist. `@RabbitListener` only specifies which queue to consume from; it does not prove the topology has been created on the broker.

**Important warning:** when building a listener factory yourself, be aware of settings that Spring Boot auto-configuration normally applies (converters, observation, error handlers, prefetch, retry, transaction settings). To inherit Boot's configuration, use the appropriate `SimpleRabbitListenerContainerFactoryConfigurer` and override what you need. Never let a listener receive Boot auto-configured retry while also wrapping it in extra retry advice without accounting for total attempts.

### 7.2. Spring AMQP 3.x Stateful Interceptor

In the same version line, the alternative example:

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.retry.interceptor.StatefulRetryOperationsInterceptor;

StatefulRetryOperationsInterceptor advice =
        RetryInterceptorBuilder.stateful()
                .maxAttempts(3)
                .backOffOptions(500L, 2.0, 5_000L)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build();
```

This is an **alternative variant to stateless advice**; do not attach both to the same listener unless you have a very specific coordinated design. Producers must set a stable `messageId`, or you must configure a suitable `MessageKeyGenerator`; test missing IDs, redeliveries, and transaction rollbacks.

## 8. Spring AMQP 4.x: Retry Interceptor Moves to Core Retry

Spring AMQP 4.0 switches its built-in retry integration to **Spring Framework Core Retry**. Conceptually, stateless/stateful listener interceptors and `MessageRecoverer` still exist, but **do not copy `org.springframework.retry.*` imports or `maxAttempts` verbatim from 3.x examples**.

### 8.1. Stateless Interceptor in Spring AMQP 4.x

Example of a dedicated factory for Boot 4.x / Spring AMQP 4.x:

```java
package example.messaging;

import org.aopalliance.intercept.MethodInterceptor;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingRetryConfig4 {

    @Bean
    MethodInterceptor billingRetryAdvice() {
        return RetryInterceptorBuilder.stateless()
                .maxRetries(2) // 1 initial + up to 2 retries
                .backOffOptions(500L, 2.0, 5_000L)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build();
    }

    @Bean("billingListenerContainerFactory")
    SimpleRabbitListenerContainerFactory billingListenerContainerFactory(
            ConnectionFactory connectionFactory,
            MethodInterceptor billingRetryAdvice) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        factory.setAdviceChain(billingRetryAdvice);
        return factory;
    }
}
```

`MethodInterceptor` serves as the general advice type. In Spring AMQP 4.x, concrete retry interceptor implementations/contracts build on Core Retry; the `@RabbitListener(containerFactory = "billingListenerContainerFactory")` declaration can stay similar to the 3.x example.

If the application runs Spring Boot 4 and wants to avoid Java retry boilerplate, configuring `spring.rabbitmq.listener.simple.retry.max-retries` from section 4.2 with an appropriate `MessageRecoverer` bean is usually simpler. For complex custom interceptors, consult the Javadoc for your exact release.

### 8.2. Stateful Interceptor in Spring AMQP 4.x

An example highlighting the API difference:

```java
import org.aopalliance.intercept.MethodInterceptor;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;

MethodInterceptor statefulAdvice = RetryInterceptorBuilder.stateful()
        .maxRetries(2)
        .backOffOptions(500L, 2.0, 5_000L)
        .recoverer(new RejectAndDontRequeueRecoverer())
        .build();
```

This is a **snippet** to compare builders, not a bean to add to the factory alongside stateless advice. With stateful retry, ensure stable message IDs and test transactions/requeues; never assume that simply changing `maxAttempts` to `maxRetries` preserves every legacy semantic.

### 8.3. New Spring Boot 4 Customizers

Spring Boot 4 introduces dedicated hooks:

- `RabbitTemplateRetrySettingsCustomizer`: modifies retry settings Boot applies to the publisher/template.
- `RabbitListenerRetrySettingsCustomizer`: modifies retry settings for listeners.

This is the migration path if a project previously used `RabbitRetryTemplateCustomizer`. Pull exact interfaces and callback parameters from the **Spring Boot 4 Javadoc for your running version**; do not import old classes or assume legacy hooks are still invoked.

**Goal of migration:** preserve the same retryable exception types, attempt counts, backoff, final recoverer destination, and metrics. Do not settle for merely getting the code to compile.

## 9. Recoverer Decides the Delivery's Fate After Retries Exhaust

One of the most dangerous operational mistakes is letting retries exhaust and **assuming the message automatically went to the DLQ**. What actually happens depends on the recoverer and listener container.

| Action on exhaustion | Behavior | Outcome for the delivery |
| --- | --- | --- |
| `RejectAndDontRequeueRecoverer` | Throws an exception requesting reject without requeue | Broker can dead-letter if the queue has a valid DLX; otherwise the message is discarded |
| `RepublishMessageRecoverer` | Publishes the message to an error exchange/routing key, adding exception metadata | If the recoverer succeeds and returns normally, the original delivery may be ACKed; the failed message **does not go through the source queue's DLX** via rejection |
| `RepublishMessageRecovererWithConfirms` | Like republish recoverer, but supports checking publisher confirms/returns per configuration | Reduces the risk of ACKing the original message when error publishing fails; still must handle uncertain outcomes |
| Recoverer logs and returns | Swallows the error after retries | Delivery may be treated as successfully processed/ACKed; risk of message loss without other storage |
| `ImmediateRequeueMessageRecoverer` or `ImmediateRequeueAmqpException` | Requests requeue | Can re-trigger the failure; requires limits at another layer |
| Custom recoverer | Decided by application code | Must test ACK/reject, publish confirms, and crash windows |

### 9.1. RejectAndDontRequeueRecoverer: Choose When Broker DLX Exists

Example primary queue with DLX:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;

Queue workQueue = QueueBuilder.durable("billing.orders")
        .deadLetterExchange("orders.dead")
        .deadLetterRoutingKey("orders.failed")
        .build();
```

You also must declare the `orders.dead` exchange, DLQ queue, and `orders.failed` binding properly on the broker. When the advice exhausts its budget, the recoverer requests reject without requeue; the broker attempts to dead-letter the delivery if DLX is configured appropriately.

**DLX does not 100% guarantee failed messages are safely stored under every topology and failure mode.** Verify that the DLQ exists, routing is accurate, broker policies match, and dead-letter counts/failures are monitored.

### 9.2. RepublishMessageRecoverer: Different from Broker Dead-Lettering

Example for AMQP versions supporting the recoverer:

```java
import org.springframework.amqp.rabbit.retry.RepublishMessageRecoverer;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

RepublishMessageRecoverer recoverer =
        new RepublishMessageRecoverer(
                rabbitTemplate, "errors.events", "billing.failed");
```

When the recoverer **republishes successfully**, the container can ACK the original delivery. The error queue receives a **new publish** through `errors.events`, not necessarily carrying `x-death` like a broker DLX path.

This design works well when you need to route failed payloads to a structured error exchange with exception metadata. However, if the exchange/routing is wrong or the connection drops during republish, **uncertain outcomes** easily arise. For critical data, consider `RepublishMessageRecovererWithConfirms` or a durable error/outbox workflow.

### 9.3. Do Not Let Exception Stack Traces Bloat Headers

Some versions of `RepublishMessageRecoverer` attach exception metadata, stack traces, and original message info; exact behavior and defaults have evolved across versions (for example, Spring AMQP 4.x avoids attaching full stack traces by default in certain configurations).

Never pass tokens, credentials, or PII in exception headers. Oversized headers can hit frame limits or spike memory; log full exceptions in secure observability systems while keeping event ID, error type, timestamp, and enough context in the DLQ for redriving.

## 10. Stateless, Stateful, and Transaction Boundaries: Picking the Right Rollback Point

### 10.1. Stateless Retry When the Transaction Starts Inside the Handler

Example:

```java
@Component
class BillingListener {
    private final BillingService billingService;

    BillingListener(BillingService billingService) {
        this.billingService = billingService;
    }

    @RabbitListener(
            queues = "billing.orders",
            containerFactory = "billingListenerContainerFactory")
    void consume(String orderId) {
        billingService.applyOnce(orderId);
    }
}

@Service
class BillingService {
    @Transactional
    public void applyOnce(String orderId) {
        // DB transaction per invocation.
        // Needs a stable event ID and a unique constraint in a real DB.
    }
}
```

Because `BillingService` is a separate bean, `@Transactional` calls go through a proxy. If the handler throws and the transaction rolls back, stateless advice can re-invoke the handler; the retry enters a fresh DB transaction.

This is an **illustrative pattern**: in production, the method should receive an event ID rather than just an order ID, deduplicating by `(consumerName,eventId)` so previously committed messages are not reprocessed.

### 10.2. Stateful Retry When the Transaction Sits Outside the Callback

When a transaction is opened by the container or before the retry advice, retrying immediately inside the same transaction already marked rollback-only may make no sense. Stateful advice lets the exception escape to the container, roll back, and reprocess by identity on a later delivery/invocation.

Check:

- Advice ordering in `setAdviceChain(...)`.
- `channelTransacted` and the actual transaction manager.
- `AcknowledgeMode.AUTO/MANUAL` and `defaultRequeueRejected`.
- Stable `messageId` or `MessageKeyGenerator`.
- How the app behaves on missing IDs, expired/restarted contexts, and multiple pods.
- Final recoverer and DLQ semantics.

Do not just flip `stateless: false` in YAML and assume transactions will coordinate properly. This change requires **integration tests** against both broker and DB.

### 10.3. Stateful Retry Does Not Replace Inbox Idempotency

Even though stateful advice tracks retry counts, two separate publishes of the same event can still create duplicates, or stateful retry state can be lost when a process restarts. To protect side effects:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE
        NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

In the same DB transaction as the business update, insert the event ID under a unique constraint. If it already exists, return normally so the container ACKs the duplicate. Never rely on a local in-memory `Set<String>` as a deduplication guarantee across multiple pods.

## 11. Classifying Exceptions: Which Errors Should Be Retried?

Every retry policy must answer: **which errors might resolve if retried?**

| Error | Example | Typical handling |
| --- | --- | --- |
| Transient infrastructure failure | Broker/DB timeout, HTTP 503 | Bounded retry with backoff |
| Contention error | Optimistic locking conflict | Retry if operation is idempotent and conflict can resolve |
| Permanent payload error | Invalid JSON, missing required field | **Do not retry**; reject/quarantine |
| Contract mismatch | Producer sends schema v3, consumer only supports v1 | Do not tight-loop retry; requires upgrade/migration |
| Authorization error | Wrong credentials/vhost/permissions | Do not retry thousands of times; alert operations |
| Permanent business rule | Order already canceled, cannot be paid | Business decision: ACK with audit or error queue; do not blindly retry |
| External API timeout after side effect | Charge may already have happened | Use idempotency key/provider reconciliation; do not blindly call again |

### 11.1. Spring AMQP 3.x: Watch Out for Wrapped Exceptions

Listener exceptions are often wrapped by Spring in `ListenerExecutionFailedException`. If `RetryPolicy` only checks the **outermost exception class**, a JSON parse failure could be mistaken for a transient error; inspect the cause chain.

In Spring Retry, `SimpleRetryPolicy` or classifiers provide an option to **traverse causes**. When building custom policies, inspect underlying causes rather than retrying every `ListenerExecutionFailedException` identically.

### 11.2. Spring AMQP 4.x: Spring Core Retry Has a Different Policy API

Spring Framework 7's Core Retry `RetryPolicy.builder()` classifies via `includes(...)`, `excludes(...)`, and predicates; this API differs from the older `SimpleRetryPolicy` and `BinaryExceptionClassifier`. Do not copy a `Map<Class<? extends Throwable>, Boolean>` from Spring Retry into a 4.x policy without adapting it.

**Operational strategy:** default retry behavior may be broader than you want. Proactively classify exceptions—especially conversion errors, business validation failures, and ambiguous payment states.

## 12. Broker-Side Retries: TTL/DLX, Quorum Delivery Limit, and Tracking

In-process retry via advice is convenient for short delays. For longer retries or retries that must survive restarts, some architectures use broker queues or durable jobs.

### 12.1. Retry Queues and DLX

```mermaid
flowchart LR
    P["orders.events"] --> Q["billing.orders"]
    Q -->|"reject / republish per policy"| RET["billing.retry.queue<br/>with message TTL"]
    RET -->|"TTL / dead-letter"| P
    Q -->|"exhausted / permanent error"| DEAD["billing.dead.queue"]
```

This structure is **not automatically safe** if DLX forms an infinite loop: you must enforce counters/budgets, conditional routing, retention limits, and dead-letter cycle prevention.

A retry queue with `x-message-ttl` applies to queued messages, yet **it is not a precision scheduler**. For multi-minute retry delays, verify TTL expiration/head-of-line behavior, cluster behavior, and message ordering.

### 12.2. RabbitMQ Quorum Queue Delivery Limit

Quorum queues can use `x-delivery-limit` to cap redeliveries based on how the broker counts unsuccessful deliveries. This is a **broker-level mechanism**, not equivalent to `RetryTemplate.maxAttempts` or `RetryPolicy.maxRetries`.

Starting in Spring AMQP 4.0.6, per-delivery settlement behavior was adjusted to better support quorum queue unsuccessful-delivery counting when the container manages ACK/NACK. With `MANUAL` mode, exposed `Channel` usage, or multi-delivery batching, users may need to manage rejections explicitly. When operating quorum queues, verify broker version, queue type, delivery limit, and settlement behavior for your exact Spring AMQP patch version.

### 12.3. Retry Count and `x-death`

RabbitMQ can record `x-death` when the broker dead-letters a message. This header has broker-managed semantics and should not be forged manually to bump counters. RabbitMQ 4.x does not trust client-supplied `x-*` headers the same way it trusts broker-generated ones.

Spring AMQP 3.2+ adds support for `retry_count`/`MessageProperties.getRetryCount()` in applicable flows to help track republish retries when needed. Still, **never use `redelivered` or `x-death` alone as an idempotency key**; they do not replace a stable event ID and business transaction.

## 13. Retries and Publisher Confirms: Uncertain Outcomes Still Create Duplicates

Suppose a producer emits event `evt-101`:

```mermaid
sequenceDiagram
    participant O as Outbox Publisher
    participant R as RabbitTemplate retry
    participant B as RabbitMQ
    participant C as Billing Consumer
    O->>R: publish(evt-101)
    R->>B: attempt 1
    B->>C: deliver evt-101
    B--xR: Confirm/connection unclear
    R->>B: attempt 2 same evt-101
    B->>C: deliver evt-101 again
    C->>C: Inbox unique(eventId) blocks duplicate side effect
```

To operate reliably:

1. **Generate the event ID when the event originates**, not a new UUID on every retry attempt.
2. Use publisher confirms and mandatory returns according to your routing contract.
3. Persist an outbox record if you need recovery after a process crash.
4. Distinguish `ACK without return`, `ACK with return`, `NACK`, and `TIMEOUT/UNKNOWN`.
5. Retry `UNKNOWN` with backoff while keeping the same event ID.
6. Keep consumers idempotent so duplicates do not multiply real side effects.

**No `RetryTemplate` creates end-to-end exactly-once delivery on its own.** When both publisher and consumer retry, the chance of duplicates rises; that is normal behavior in an at-least-once design.

## 14. End-to-End Example: Topology, Publisher, Listener, and DLQ

### 14.1. Topology Declaration

```java
package example.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String KEY = "orders.created";
    public static final String QUEUE = "billing.orders";
    public static final String DLX = "billing.dead";
    public static final String DLQ = "billing.dead.queue";
    public static final String DEAD_KEY = "orders.failed";

    @Bean
    Declarables billingResources() {
        DirectExchange primary = new DirectExchange(EXCHANGE, true, false);
        DirectExchange dead = new DirectExchange(DLX, true, false);

        Queue work = QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
        Queue failure = QueueBuilder.durable(DLQ).build();

        Binding route = BindingBuilder.bind(work).to(primary).with(KEY);
        Binding deadRoute = BindingBuilder.bind(failure).to(dead).with(DEAD_KEY);
        return new Declarables(primary, dead, work, failure, route, deadRoute);
    }
}
```

`RabbitAdmin` can declare these resources if configured with appropriate permissions. If a queue already exists with different arguments, the broker can reject with `PRECONDITION_FAILED`; never delete production queues just to run a lab.

### 14.2. Publisher Keeping `messageId` Stable

```java
package example.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate template;

    public OrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void send(String eventId, String orderId) {
        template.convertAndSend(
                BillingTopology.EXCHANGE,
                BillingTopology.KEY,
                orderId,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties()
                            .setType("orders.created");
                    return message;
                });
    }
}
```

Although the example uses a text payload for simplicity, the event ID must still **be generated outside** `send`, typically from a domain event or outbox record. Never generate a new ID when the template retries a logical event.

### 14.3. Consumer Throwing Transient Errors for Advice to Retry

```java
package example.messaging;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingConsumer {
    private final BillingTransactionalService billingService;

    public BillingConsumer(BillingTransactionalService billingService) {
        this.billingService = billingService;
    }

    @RabbitListener(
            id = "billing-retry-listener",
            queues = BillingTopology.QUEUE,
            containerFactory = "billingListenerContainerFactory")
    public void onOrder(Message message) {
        String eventId = message.getMessageProperties().getMessageId();
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing eventId");
        }

        String orderId = new String(
                message.getBody(), java.nio.charset.StandardCharsets.UTF_8);

        // DB service must check eventId and remain idempotent.
        billingService.processOnce(eventId, orderId);
    }
}
```

If the event ID is missing, the example throws `IllegalArgumentException`; in production you need a **no-retry** policy for this class of error to avoid wasting retries. `BillingTransactionalService` is a domain service you implement using DB transactions and unique keys; it is not a built-in Spring AMQP API.

### 14.4. Idempotency of BillingTransactionalService

SQL example:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE NOT NULL
        DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE billing_requests (
    event_id VARCHAR(100) PRIMARY KEY,
    order_id VARCHAR(100) NOT NULL,
    state VARCHAR(40) NOT NULL
);
```

Transaction snippet:

```java
package example.messaging;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BillingTransactionalService {
    private final JdbcTemplate jdbc;

    public BillingTransactionalService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void processOnce(String eventId, String orderId) {
        int inserted = jdbc.update(
                "INSERT INTO processed_events(consumer_name, event_id) "
                + "VALUES (?, ?) ON CONFLICT DO NOTHING",
                "billing-orders-created", eventId);

        if (inserted == 0) {
            return; // Already processed by another transaction.
        }

        jdbc.update(
                "INSERT INTO billing_requests(event_id, order_id, state) "
                + "VALUES (?, ?, ?)",
                eventId, orderId, "PENDING");
    }
}
```

Here, inserting into the inbox and inserting the business record occur **in the same database transaction**; if the business SQL fails, the inbox insert rolls back too. When the handler returns normally, Spring `AUTO` sends ACK; if commit fails, the exception propagates to the interceptor for retry/recovery.

**Do not run multiple 3.x/4.x listener configuration classes from sections 7 and 8 simultaneously**: they share the factory bean name `billingListenerContainerFactory`. A project selects one version and one source of retry config.

## 15. Testing Retries Across Version Lines

### 15.1. The Most Important Test: Counting Invocations

For a handler that always throws an exception in the lab:

| Configuration | Initial call | Additional retries | Maximum total calls |
| --- | --- | --- | --- |
| Spring AMQP 3.x advice `maxAttempts(3)` | 1 | 2 | 3 |
| Spring AMQP 4.x advice `maxRetries(2)` | 1 | 2 | 3 |
| Boot 3.x `retry.max-attempts: 3` | 1 | 2 | 3 |
| Boot 4.x `retry.max-retries: 2` | 1 | 2 | 3 |
| Spring AMQP 4.x `maxRetries(3)` | 1 | 3 | 4 |

**Rule for reading test results:** count handler calls within **a single controlled retry sequence**. If the broker requeues after exhaustion, the message can start **a new retry sequence** and total executions will exceed the table. Use `RejectAndDontRequeueRecoverer`/DLQ or an appropriate test mode to terminate the loop.

### 15.2. Brokerless Tests: Policy and Backoff

With Spring Retry 3.x:

1. Use a real `RetryTemplate` with a callback that increments a counter and always throws.
2. Configure `SimpleRetryPolicy(3)` and a short backoff for testing.
3. Verify the callback is invoked exactly three times before the exception/recovery occurs.
4. Use a callback that succeeds on the second attempt, and verify no third attempt runs.

With Spring Core Retry 4.x:

1. Use `RetryPolicy.withMaxRetries(2)` or the equivalent builder.
2. Instantiate `new RetryTemplate(policy)` and call `invoke(...)` with a counter-incrementing lambda.
3. Verify at most three invocations.
4. Assert delays within a reasonable tolerance rather than exact milliseconds due to thread scheduling.

Do not mix `org.springframework.retry.*` imports in tests targeting Spring Framework 7.x.

### 15.3. Integration Tests Against a Real RabbitMQ Broker

Practice on a local/test broker:

1. Declare exchange `orders.events`, queue `billing.orders`, DLX `billing.dead`, and queue `billing.dead.queue`.
2. Pick **one** Spring Boot/Spring AMQP version; configure retry per section 4 without attaching advice twice.
3. Publish event `evt-test-001` via `RabbitTemplate` with a fixed `messageId`.
4. Have the handler simulate a temporary database error twice, then succeed on the third attempt. Record the invocation count and confirm the container ACKs on success.
5. Have a second handler always throw. After exhaustion, verify `RejectAndDontRequeueRecoverer` causes reject without requeue and delivery to the DLQ (if topology is valid).
6. Send a message with an invalid schema or missing event ID; confirm the classifier avoids futile retries once policy is tailored properly.
7. Simulate publisher connection/confirm loss in the test environment and let the publisher retry the same event ID; verify the inbox blocks duplicate side effects.
8. Stop the application mid-backoff; restart it and observe message redelivery/context reset.
9. With stateful advice, test a message missing an ID and inspect error/consumer behavior per configuration rather than assuming normal retries.
10. Compare logs/metrics between Boot 3.x and 4.x after migration, paying close attention to both property names and total attempts.

### 15.4. Scenario-Based Labs

**Lab A — Retry disabled:** Remove `retry.enabled`, keep `default-requeue-rejected=true` in a test environment, and make the handler always fail. Observe the risk of continuous redelivery, then fix it with bounded retry and a recoverer. Do not leave a hot loop running.

**Lab B — Bad routing:** Publish to an exchange with a routing key matching no queue; enable mandatory returns. Verify the **listener retry interceptor never runs** because the message never reached the queue. This is a publisher routing/topology error that consumer retries cannot fix.

**Lab C — Log-only recoverer:** In an isolated lab, use a recoverer that only logs and returns normally. Verify the original message can get ACKed without reaching the DLQ; switch to a reject recoverer to observe the difference.

**Lab D — Stateful + rollback:** Enable stateful advice on a queue with stable message IDs, trigger a handler transaction rollback, and check attempt counts and redelivery state. Restart the app mid-cycle to observe that retry context is not durable by default.

**Lab E — Slow retry queue:** Use a broker retry queue with TTL and DLX, and compare client resource usage during long backoffs against an in-process interceptor; evaluate SLA, deadlines, duplicates, and dead-letter cycle risks.

## 16. Common Configuration Mistakes During Version Upgrades

| Symptom | Common cause | Fix |
| --- | --- | --- |
| `ClassNotFoundException: org.springframework.retry...` on Boot 4 | Copied Spring Retry 3.x imports | Use Spring Core Retry API or Boot 4 customizers |
| `ClassNotFoundException: org.springframework.core.retry...` on Boot 3 | Copied Spring Framework 7 examples | Switch back to Spring Retry matching Boot 3 |
| `maxAttempts(...)` not found on AMQP 4 builder | API changed naming/semantics | Use 4.x `maxRetries(...)` and adjust the **value** to match total attempts |
| Boot 4 still uses `retry.max-attempts` in YAML | Property no longer applies to that configuration line | Change to `retry.max-retries` and verify property binding |
| Total handler calls increased after migration | Kept `3` when changing `maxAttempts` → `maxRetries` | Write an invocation-count test; convert 3 attempts to 2 retries |
| Messages skip DLQ even after exhaustion | Default recoverer logs/discards or custom recoverer returns | Choose `RejectAndDontRequeueRecoverer`/republish strategy; test ACK/reject |
| Messages requeue indefinitely | No retry budget or still requeuing on exhaustion | Bound attempts, pick recoverer, and set DLX/DLQ policy |
| Stateful retry stops consumer when `messageId` is missing | Identity not provided per contract | Have producer set `messageId` or configure key generator / null-ID behavior |
| Handler still retries permanent business errors | Policy retries all exceptions; wrapper hides root cause | Classify exceptions and traverse the cause chain |
| Publisher sends duplicates after reconnect | Previous publish attempt may have reached broker | Keep event ID, outbox, publisher confirms/returns, and idempotent consumer |
| DLQ stays empty after reject | Missing DLX, wrong binding, or wrong vhost | Check broker topology and reply/metrics |
| Enabled Boot retry and custom advice together | Two retry advice layers on the same listener | Pick one policy source or explicitly budget the combined total |
| Short retries worsen DB congestion | Too many consumers retry immediately together | Use exponential backoff + jitter, concurrency limits, and circuit breakers |
| Long retries drive up unacked prefetch | Worker threads hold deliveries during backoff | Use durable retry queues/delayed jobs when needed |
| Attempt count “resets” after reboot | In-memory retry context is not durable | Use broker delivery limits, `retry_count`, or DB tracking as needed |

## 17. Observing Retries: What to Record to See the Real Failure?

### 17.1. Publisher

- `eventId` and publish attempt ID, exchange, routing key.
- Synchronous template errors; retry count, delay, and exception class.
- Publisher confirms ACK/NACK, returns/unroutable, and timeouts.
- Outbox status: `PENDING`, `RETRY_WAIT`, `CONFIRMED`, `UNKNOWN`, `ROUTING_ERROR`.
- `oldest_pending_age` and publish-attempts-per-event ratio.

**Do not just count normal `convertAndSend` returns.** That does not measure how many events consumers have processed.

### 17.2. Consumer

- Listener ID, queue name, event/message ID.
- **Interceptor** attempt count, **broker redelivery** count, and duplicate events suppressed by the inbox.
- Single handler attempt duration; total duration including backoff.
- Exception root cause/category: transient, permanent, conversion, authorization.
- Exhaustion count, recoverer invoked, and reject/republish outcome.
- `messages_ready`, `messages_unacknowledged`, consumer count, retry queue depth, and DLQ.
- Transaction commits/rollbacks and ACK latency.

Across multiple pods, in-memory retry counters live per instance; equating them with global attempt counts can mislead troubleshooting.

### 17.3. Useful Alerts

| Signal | When to alert |
| --- | --- |
| Retry exhausted spikes suddenly | Dependency down, bad deploy, or schema mismatch |
| DLQ depth grows continuously | Unhandled poison message or consumer bug |
| Publisher returns increase | Wrong routing key, binding, or vhost |
| Unacked stays high for long | Slow handler/backoff, stuck consumer, or missing manual ACK |
| Publisher confirm timeouts rise | Broker/network trouble or resource pressure |
| Inbox duplicates climb | Heavy producer retries or consumer redeliveries after ACK loss |
| Oldest outbox event age exceeds SLA | Dispatcher unable to complete publishing |
| End-to-end message latency climbs | Backoff or queue delays impacting business SLAs |

## 18. Project Retry Checklist

- [ ] Identified Spring Boot, Spring AMQP, and retry APIs **from actual BOM/versions**.
- [ ] For Boot 3.x, used `org.springframework.retry.*` and `max-attempts`; for Boot 4.x, used `org.springframework.core.retry.*` and `max-retries` in the right places.
- [ ] Converted **total attempts**, not just property names.
- [ ] Distinguished publisher retry from consumer advice retry, broker redelivery, and connection recovery.
- [ ] Defined clear transaction boundaries; chose stateless/stateful based on rollback needs and message identity.
- [ ] For stateful retry, ensured stable `messageId` or key generator; tested missing IDs.
- [ ] Retried only recoverable exceptions; avoided tight retries on conversion/business validation errors.
- [ ] Bounded retry budget and backoff; added jitter when multiple instances retry concurrently.
- [ ] Chose an explicit recoverer; avoided log-only recoverers accidentally swallowing messages.
- [ ] Verified DLX/DLQ/error exchanges exist, bindings are accurate, monitored, and have redrive procedures.
- [ ] Avoided stacking Boot auto-retry and custom interceptors without accounting for total budget.
- [ ] Configured publisher confirms/returns and outbox where lost publish intent is unacceptable.
- [ ] Made consumers idempotent by `eventId`, backed by unique constraints and proper transactions.
- [ ] Protected external API side effects with idempotency keys or reconciliation.
- [ ] Tested real broker failures, DB rollbacks, retry exhaustion, restarts, and all recoverer branches.
- [ ] Separated metrics for in-process attempts, broker redeliveries, DLQ, and business outcomes.

## 19. Self-Assessment Questions

1. At which stage does `RabbitTemplate` retry differ from the retry interceptor around `@RabbitListener`?
2. Why can a publisher retry on connection loss produce two messages with the same event ID?
3. From which two packages do Spring AMQP 3.x and 4.x obtain `RetryTemplate`?
4. Do `maxAttempts(3)` in Spring Retry 3.x and `maxRetries(3)` in Spring Core Retry 4.x yield the same total number of invocations?
5. If you want **at most three total runs**, what values do you set for legacy `maxAttempts` and new `maxRetries`?
6. How do `application.yml` properties change when upgrading from Spring Boot 3 to 4?
7. Why can a recoverer that only logs and returns prevent a message from reaching the DLQ even after retries exhaust?
8. When should you choose `RejectAndDontRequeueRecoverer` vs. `RepublishMessageRecovererWithConfirms`?
9. How does stateless retry hold a delivery during backoff? What identification requirement does stateful retry have?
10. Why cannot stateful retry replace a `processed_events` table in the DB?
11. If an exception is wrapped in `ListenerExecutionFailedException`, what must a custom retry policy pay attention to?
12. Does enabling `listener.retry.enabled=true` retry a publish that failed to route to any queue? Why or why not?
13. Why does a retry queue with TTL/DLX still need attempt limits and dead-letter cycle protection?
14. During a version upgrade, what should you test to confirm handler invocation counts did not increase?
15. What is the difference between **publisher NACK**, **consumer NACK**, and **retry exhausted**?
16. When a RabbitMQ queue is a quorum queue, does `x-delivery-limit` replace all client-side retry strategies?

## 20. Official References for Version Verification

- [Spring AMQP 3.2 — Resilience, retry interceptors, stateful/stateless](https://docs.spring.io/spring-amqp/reference/3.2/amqp/resilience-recovering-from-errors-and-broker-failures.html).
- [Spring AMQP 3.2 — RabbitTemplate and RetryTemplate](https://docs.spring.io/spring-amqp/reference/3.2/amqp/template.html).
- [Spring AMQP 4.0 — Migration from Spring Retry to Core Retry](https://docs.spring.io/spring-amqp/reference/4.0/whats-new.html).
- [Spring AMQP 4.0 — Resilience and retry interceptors](https://docs.spring.io/spring-amqp/reference/4.0/amqp/resilience-recovering-from-errors-and-broker-failures.html).
- [Spring AMQP 4.0 — RabbitTemplate retry](https://docs.spring.io/spring-amqp/reference/4.0/amqp/template.html).
- [Spring Framework 7 — Core Retry / RetryPolicy](https://docs.spring.io/spring-framework/reference/core/resilience.html).
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/).
- [Spring Boot 4.0 — Common Application Properties](https://docs.spring.io/spring-boot/4.0/appendix/application-properties/).
- [Spring Boot 4.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide).

These are **references to verify exact details against your project's dependency versions**. Specifics such as `maxRetries`, customizer names, retry listener support, or delivery-limit counting may be added or adjusted in minor/patch releases. When implementing, consult documentation matching the version you run rather than mixing examples across branches.

**Remember:** **`RetryTemplate` handles retries on the operation caller side; the listener retry interceptor handles retries around the consumer handler.** Spring AMQP 3.x builds on **Spring Retry** with `maxAttempts`, whereas Spring AMQP 4.x moves to **Spring Core Retry** with `maxRetries`; Spring Boot configuration must change accordingly. Retries are only safe with **error classification, bounded budgets, backoff, the right recoverer, and idempotency**. They do not replace publisher confirms, consumer ACKs, transactional outboxes, DLX/DLQ, or control over business side effects.
