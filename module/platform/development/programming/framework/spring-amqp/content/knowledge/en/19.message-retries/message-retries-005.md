# `messageId` and Identity Keys in Stateful Retry

## 1. Purpose and Real-World Scenario

In the **SPRING_AMQP** module, `RabbitTemplate` sends messages to a RabbitMQ exchange; the exchange relies on routing keys and bindings to route messages to a queue. `@RabbitListener` receives messages and executes asynchronous work. When transient errors occur, consumers typically need **bounded retries**. Yet if every failure causes the broker to **redeliver** the message, how does Spring know whether three deliveries are **the same message sharing one retry budget**?

The answer is a **stable identity key across redeliveries**. With Spring AMQP **stateful retry**, this key defaults to AMQP `MessageProperties.messageId`. If the producer omits `messageId`, or reuses the same one across distinct messages, retry tracking can malfunction.

Example of an order-created event:

```text
Business event:  order.created, eventId=evt-42
Publish attempt: messageId=pub-7b8f
RabbitMQ queue:  orders.inbox

Delivery #1 -> consumer tries processing -> DB timeout -> requeue
Delivery #2 -> consumer tries processing -> DB timeout -> requeue
Delivery #3 -> consumer tries processing -> still fails -> recoverer -> DLQ
                    │
                    └── All must look up the same retry key pub-7b8f
```

After this lesson, you will be able to:

1. Distinguish **stateless retry** from **stateful retry**, especially when the container must roll back a transaction and re-receive the same message.
2. Explain why `messageId` is an **optional** AMQP property yet critical for stateful retry.
3. Choose a key that is **unique across distinct tracked messages** and **unchanged across redeliveries of the same message**.
4. Configure `RetryInterceptorBuilder.stateful()`, `MessageKeyGenerator`, retry attempts, and `MessageRecoverer`.
5. Handle `messageId=null`, distinguishing `statefulRetryFatalWithNullMessageId` from self-constructed fallback keys.
6. Understand the limits of the retry context cache, duplicate messages, quorum queue delivery limits, acknowledgements, and dead-lettering.
7. Run a Spring Boot example with a publisher setting `messageId`, a listener with transient failures, and a poison message going to the DLQ after retries exhaust.

> **Version scope:** Java snippets are based on common APIs of **Spring Boot 3.x, Spring AMQP 3.2.x, and Spring Retry**. Method names, dependencies, or default policies may change across major versions. Verify against your project's versions before using in production. This lesson focuses on **message identity in stateful retry**, not every form of RabbitMQ retry.

## 2. Three Layers of Identifiers Often Confused

A message carries several ID fields serving different purposes. Never pick just any field containing “ID” and use it as a retry key.

| Identifier | Where it appears | Scope and purpose | Suitable as a stateful retry key? |
|---|---|---|---|
| **`messageId`** | `MessageProperties.getMessageId()` | ID set by publisher/converter for **an AMQP message** | **Yes**, if unique and preserved on broker redelivery |
| **Business `eventId`** | Application header or payload | Stable ID for **a business event**, used for reconciliation/idempotency | Possibly, **if** it matches retry counting scope and is not reused wrongly |
| **`publishAttemptId`** | Application header set by publisher | Distinguishes each publish attempt of an event | **Can be very suitable** when each publish should have its own retry budget |
| **`correlationId`** | `MessageProperties.getCorrelationId()` | Links requests, traces, conversations, or workflows | **Not by default**, since multiple messages often share one correlation ID |
| **`CorrelationData.id`** | Publisher-side object in `RabbitTemplate` | Matches publisher confirms to a publish attempt | **Does not automatically appear at the consumer** or become `messageId` |
| **`deliveryTag`** | `MessageProperties.getDeliveryTag()` at consumer | Identifies a delivery **within one AMQP channel** | **No**: changes across channels/redeliveries |
| **`consumerTag`** | Subscription metadata | Identifies the receiving consumer | **No**: many messages share the same tag |
| **`receivedRoutingKey`** | Delivery metadata | Routing key of the current delivery | **No**: many messages share the same routing key |
| **`redelivered`** | Delivery metadata | Broker flag indicating possible prior delivery | **No**: boolean, does not identify a message |

**`messageId` is an AMQP basic property**, not an arbitrary entry in the `getHeaders()` map. Read it directly:

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;

public void inspect(Message message) {
    MessageProperties properties = message.getMessageProperties();

    String messageId = properties.getMessageId();
    String correlationId = properties.getCorrelationId();
    long deliveryTag = properties.getDeliveryTag();
    Object businessEventId = properties.getHeaders().get("eventId");
}
```

RabbitMQ **does not require** publishers to set `messageId` and **does not guarantee it is a unique UUID**. Generation rules, scope, and ID stability must be defined by the producer or integration contract.

## 3. Where Do Stateless Retry and Stateful Retry Differ?

### 3.1. Stateless Retry: Re-Invocations Within One Call

With **stateless retry**, a retry interceptor normally keeps retries within the scope of **the current handler invocation**. Upon failure, the interceptor retries the logic per the retry policy before returning or throwing an exception to the listener container.

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Listener container
    participant R as Stateless retry advice
    participant H as @RabbitListener

    B->>C: Deliver message (delivery #1)
    C->>R: Invoke
    R->>H: Attempt 1
    H--xR: Timeout
    R->>H: Attempt 2
    H--xR: Timeout
    R->>H: Attempt 3
    H-->>R: Success
    R-->>C: Handler finishes
    C->>B: Consumer ACK
```

All handler calls in the diagram belong to **one delivery** being processed by the container. If a transaction outside the interceptor must roll back immediately on error, keeping multiple attempts inside the same call context may be unsuitable.

### 3.2. Stateful Retry: Remembering State Across Redeliveries

With **stateful retry**, the interceptor maintains a **`RetryContext`** keyed by a **message key**. When the method fails, the exception can propagate out so the container rolls back/NACKs/requeues, and a subsequent delivery uses **the same key** to retrieve prior retry state.

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Listener container
    participant R as Stateful retry advice
    participant K as RetryContextCache
    participant H as @RabbitListener

    B->>C: Delivery #1 (messageId=pub-123)
    C->>R: Invoke
    R->>K: Key=pub-123: create state, attempt 1
    R->>H: Process
    H--xR: Timeout
    R--xC: Propagate exception to container
    C->>B: Rollback/requeue per policy
    B->>C: Delivery #2 (messageId=pub-123)
    C->>R: Invoke
    R->>K: Key=pub-123: retrieve state, attempt 2
    R->>H: Process
    H--xR: Timeout
    R--xC: Propagate exception
    C->>B: Requeue
    B->>C: Delivery #3 (messageId=pub-123)
    C->>R: Invoke
    R->>K: Key=pub-123: state already exists
    R->>H: Process
    H-->>R: Success
    R->>K: Complete / clear retry context
    R-->>C: Success
    C->>B: Consumer ACK
```

The diagram illustrates the **principle**, not a guarantee of exact NACK frames, advice call timing, or ordering across every listener container. With transaction managers, retry recoverers, queue types, and async callbacks, the lifecycle can vary. The core idea is **the same key links the processing attempts**.

### 3.3. Why Does Stateful Need Identity While Stateless Usually Does Not?

Stateless retry can keep a local attempt counter inside a single invocation. Stateful retry must answer:

> “Is the delivery that just arrived a message that failed earlier, or a new message needing its own retry budget?”

Without identity:

- Counting restarts from scratch on every broker delivery, causing infinite retries.
- Or retry state of two different messages gets mixed, causing one message to be declared “exhausted” prematurely.

**A valid key satisfies two properties simultaneously:**

1. **Stable (repeatable):** the same message across redeliveries yields **the same key**.
2. **Distinct (unique):** two different messages needing independent tracking do not accidentally share **the same key** within the retry context cache.

## 4. Why Can't `deliveryTag` and `redelivered` Be Used as Retry Keys?

### 4.1. `deliveryTag` Is Channel-Scoped

```text
Channel A:
  message pub-123 -> deliveryTag=7

Connection drops, message redelivered over Channel B:
  message pub-123 -> deliveryTag=1

New message on Channel C:
  message pub-456 -> deliveryTag=1
```

If the retry key were `deliveryTag`:

- **The same message** would get a different key after redelivery.
- **Two different messages** could share tag `1` on different channels.

Thus, `deliveryTag` is only for ACKing/NACKing/rejecting on **the exact consumer channel**, never for identifying messages across deliveries.

### 4.2. `redelivered` Is a Boolean, Not an ID

`redelivered=true` helps the framework **estimate that this is not the first delivery**; Spring AMQP offers the `NewMessageIdentifier` API to customize detecting fresh deliveries, with default behavior tied to `redelivered`.

Yet this flag **does not identify a message**:

- Many messages share `redelivered=false`.
- Many messages share `redelivered=true`.
- A producer can re-emit the same business event as **a new publish**, initially carrying `redelivered=false`.

`NewMessageIdentifier` is a separate decision **from** `MessageKeyGenerator`. Do not confuse “detecting a fresh delivery” with “producing a unique key for a message”.

### 4.3. Body Hashes Are Not a Safe Default Either

It may be tempting to use the message bytes as the key:

```java
// Not reliable enough to use as a default:
Object unsafeKey = message.getBody();
```

`byte[]` in Java uses **object identity** for `equals`/`hashCode` unless wrapped in a value-comparing object. Two deliveries deserialized into two different `byte[]` instances produce different keys.

Even a hash of the **content** carries risks: two distinct business messages with identical bodies may need independent retry budgets; some hashes can collide, and changing metadata/encoding makes keys unstable. Only use content as a key when a **verified unique and stable convention** exists.

## 5. `messageId` Is the Default Key for Stateful Retry

In Spring AMQP's `RetryInterceptorBuilder.stateful()`, **`messageId` is the default key** used to identify a message.

```text
AMQP MessageProperties
  messageId = "pub-7b8f"        <-- default retry key
  correlationId = "checkout-42" <-- tracing/request scope, not default
  headers:
    eventId = "evt-42"          <-- business event ID
    schemaVersion = 1
```

A message **requeued and redelivered** by the broker normally preserves `messageId`, because it is a property set by the publisher on the message. Throughout a normal redelivery sequence, the same key lets Spring restore pending attempts.

However, when an application **republishes a new message**, whether properties are preserved or changed depends on your code/converter/recoverer. If the publisher emits **a new publish attempt** with a new `messageId`, its stateful retry counter starts a new sequence as well.

### 5.1. Setting `messageId` at the Publisher

This is the most direct and controllable approach:

```java
import java.util.UUID;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId, String eventId) {
        String publishMessageId = UUID.randomUUID().toString();

        rabbitTemplate.convertAndSend(
                "orders.events",
                "order.created",
                "ORDER:" + orderId,
                amqpMessage -> {
                    var p = amqpMessage.getMessageProperties();
                    p.setMessageId(publishMessageId);
                    p.setCorrelationId(eventId);
                    p.setHeader("eventId", eventId);
                    return amqpMessage;
                });
    }
}
```

The `MessagePostProcessor` above receives the **Spring AMQP `Message` after conversion**, letting you set `MessageProperties.messageId` before publishing. `UUID.randomUUID()` is called **once per publish** and never regenerated at the listener on each delivery.

**A note on resending:** If the application calls `publish(...)` again for the same `eventId`, it generates a new `messageId`. That is intentional in this example: **each publish attempt gets its own retry budget**, while `eventId` stays unchanged so consumers deduplicate business effects.

### 5.2. Do Not Confuse `CorrelationData.id` with `messageId`

When using publisher confirms:

```java
CorrelationData correlation = new CorrelationData("send-attempt-42");
rabbitTemplate.convertAndSend(
        "orders.events", "order.created", "ORDER:42", correlation);
```

Here `CorrelationData` serves to **correlate the publisher confirm result with the publish attempt**. `CorrelationData.getId()` **does not automatically become `MessageProperties.messageId`**. If consumer-side stateful retry requires `messageId`, the publisher must still populate that property via a converter, message post-processor, or equivalent configuration.

### 5.3. Setting `createMessageIds` on the Converter

Some `MessageConverter` implementations provided by Spring AMQP can auto-generate message IDs when converting objects into AMQP Messages. For a converter supporting this property:

```java
import org.springframework.amqp.support.converter.SimpleMessageConverter;

SimpleMessageConverter converter = new SimpleMessageConverter();
converter.setCreateMessageIds(true);

rabbitTemplate.setMessageConverter(converter);
```

This is an **alternative configuration option** to setting `messageId` manually on every `convertAndSend`. Verify that your actual converter supports `setCreateMessageIds` and only rely on it when the flow passes through that converter. If code calls `RabbitTemplate.send(...)` with a pre-built AMQP `Message`, do not assume the converter will re-run to inject an ID.

In multi-producer systems, standardize **who is responsible for creating `messageId`**, the ID format, and how republished messages are handled.

## 6. How Does Stateful Retry Use `RetryContextCache`?

Spring Retry supports storing `RetryContext` across invocations, usually via a **`RetryContextCache`**. The cache key is the value extracted from the message by the stateful retry interceptor.

```mermaid
flowchart LR
    D1["Delivery #1<br/>messageId=A"] --> K1["Key A"]
    D2["Delivery #2<br/>messageId=A"] --> K1
    D3["Delivery #1<br/>messageId=B"] --> K2["Key B"]
    K1 --> CA[("RetryContextCache<br/>A: attempts=2")]
    K2 --> CB[("RetryContextCache<br/>B: attempts=1")]
```

A **key collision** can cause two unrelated messages to read/write the same retry state:

```text
Message X: messageId=constant-key, failure count=2
Message Y: messageId=constant-key, first delivery

Risk: Y is treated as if X already retried twice.
```

A **key that changes per delivery** causes every failure to start a fresh state:

```text
Message X:
  delivery #1 -> key=UUID-1 -> attempt=1
  delivery #2 -> key=UUID-2 -> attempt=1
  delivery #3 -> key=UUID-3 -> attempt=1
```

Both break the goal of bounding retries for **the same message**.

### 6.1. Stateful Cache Is Not a Durable Retry Counter by Default

The retry context normally resides in **memory of the handling Java process**. Never assume it is shared across:

- Two different Spring Boot instances.
- Two JVMs running on two nodes.
- One process before and after a restart.
- Two interceptors using separate context caches.

If a message is retried on instance A and the broker then delivers it to instance B, **B may have no prior retry state**. Even within one instance, cache size limits and eviction policies affect state lifetime.

Therefore:

> **`maxAttempts` in stateful retry is neither a cluster-wide durable counter nor an absolute RabbitMQ redelivery cap.**

If the product requires a shared retry threshold across restarts/clusters, add durable tracking or an appropriate broker delivery limit (such as quorum queues) and explicitly design the cache's role.

### 6.2. Message Identity Differs from Business Idempotency

The stateful retry key answers: **“Does this delivery belong to the same cached retry sequence?”**

The idempotency key answers: **“Have the business side effects of this event already been executed?”**

These are two different questions. For example:

```text
Business event ID  = evt-42  (preserved when producer retries publishing)
Publish attempt #1 = pub-A   (messageId=pub-A)
Publish attempt #2 = pub-B   (messageId=pub-B)

Consumer receives both pub-A and pub-B:
  Stateful retry: two keys pub-A and pub-B, tracked independently.
  Idempotency DB: same evt-42, business update applied only once.
```

**Never use a stateful `RetryContextCache` as a business deduplication table.** Cache entries can expire, be cleared upon success, or be lost on restart.

## 7. Missing `messageId`: Why Can't It Be Ignored?

AMQP 0-9-1 **does not require** `messageId`. If an external producer omits this field, default stateful retry lacks a reliable key.

In Spring AMQP 3.x/3.2.x, the listener container has the property:

```java
setStatefulRetryFatalWithNullMessageId(boolean value)
```

Policy described in the Spring AMQP documentation:

- **Default `true`:** a message missing `messageId` under stateful retry can be treated as **fatal to the consumer**; the container may stop the consumer after a special retry path. This is **not** an infinite retry up to `maxAttempts`.
- **Set to `false`:** instead of stopping the consumer, the ID-less message is **rejected without requeue** after special missing-ID handling; if the queue has a DLX/binding it can enter the DLQ, otherwise it may be dropped.

How Spring AMQP handles missing IDs has changed across versions; do not infer behavior from older docs or solely from the name `maxAttempts`.

### 7.1. Why Can the Default Stop the Consumer?

Stateful retry needs to link deliveries to enforce the retry budget. Without a key, the framework cannot tell whether a subsequent delivery is **the same message** or a different one. Raising a fatal error alerts operators that the data contract fails stateful retry prerequisites instead of silently looping forever.

However, stopping a consumer can stall the entire queue. In many systems, **not letting one producer omitting `messageId` halt the whole consumer** is an acceptable choice, provided a DLQ/quarantine and clear alerts exist.

### 7.2. Configuring Not to Stop the Consumer on Missing ID

Because this property lives on the **listener container**, set it via the factory's container customizer:

```java
SimpleRabbitListenerContainerFactory factory =
        new SimpleRabbitListenerContainerFactory();

factory.setConnectionFactory(connectionFactory);
factory.setContainerCustomizer(container ->
        container.setStatefulRetryFatalWithNullMessageId(false));
```

This is a **snippet inside a factory bean configuration**, assuming `connectionFactory` is injected. When adding it to an application, attach **stateful retry advice** to the same factory and ensure the listener actually references that factory.

**Crucial point:** `false` is a policy for coping with ID-less messages, **not a mechanism to synthesize a new ID**. If you want full stateful retry for messages lacking `messageId` that have another stable key, use a `MessageKeyGenerator` as shown next.

### 7.3. Do Not Fix It by Generating a UUID Inside the Consumer

This is **wrong**:

```java
// WRONG: every delivery gets a brand new value.
MessageKeyGenerator generator = message ->
        UUID.randomUUID().toString();
```

The next delivery of the same message receives a different UUID; the old retry context can never be found. If you need a UUID, **generate it at the publisher** and set `MessageProperties.messageId` before the initial publish.

## 8. Customizing `MessageKeyGenerator`

Spring AMQP provides:

```java
org.springframework.amqp.rabbit.retry.MessageKeyGenerator
```

This functional interface accepts a **Spring AMQP `Message`** and returns the key used for stateful retry. You pass an implementation to:

```java
RetryInterceptorBuilder.stateful()
        .messageKeyGenerator(customGenerator)
        .build();
```

The key must be **repeatable across redeliveries** and **unique across messages** within the intended scope. Do not confuse it with a `MessagePostProcessor`, which modifies messages at publish time.

### 8.1. Example: Extracting the Key from a `publishAttemptId` Header

In legacy systems, some producers omit `messageId` yet consistently set a unique, stable `publishAttemptId` application header.

```java
import org.springframework.amqp.rabbit.retry.MessageKeyGenerator;

MessageKeyGenerator generator = message -> {
    Object raw = message.getMessageProperties()
            .getHeaders().get("publishAttemptId");

    if (raw instanceof String attemptId && !attemptId.isBlank()) {
        return "orders:" + attemptId;
    }

    // Must define policy for missing key.
    return null;
};
```

**Explanation:**

- The `orders:` prefix namespaces this flow separately from other message types **if they share a `RetryContextCache`**.
- `publishAttemptId` must be generated **before publishing**, preserved across redeliveries, and never reused for independent publish attempts.
- Returning `null` gives Spring Retry no key to retain state. Exact fallback/reject details depend on interceptor/container/version; define a missing-key policy and test it—**never treat `null` as a “random key”**.

This is a **transitional workaround** when you do not control the producer. Long-term, standardize `messageId` or a message identity contract at the publishing boundary.

### 8.2. A Generator Preferring `messageId` with a Fallback

```java
import org.springframework.amqp.rabbit.retry.MessageKeyGenerator;

public final class StableOrderMessageKeyGenerator
        implements MessageKeyGenerator {

    @Override
    public Object getKey(org.springframework.amqp.core.Message message) {
        var p = message.getMessageProperties();
        String messageId = p.getMessageId();
        if (messageId != null && !messageId.isBlank()) {
            return "amqp-id:" + messageId;
        }

        Object raw = p.getHeaders().get("publishAttemptId");
        if (raw instanceof String value && !value.isBlank()) {
            return "publish-attempt:" + value;
        }

        // Never invent a new ID during consumption.
        return null;
    }
}
```

**Collision warning:** Two producers can generate colliding `messageId` values without a uniqueness convention. When partitioning by tenant or source, construct keys like `tenant/source/messageId` **only if those tenant/source fields are trustworthy and stable**. Arbitrarily including routing key/queue or redelivery flags in the key can cause the key to change after dead-lettering/retrying.

### 8.3. Do Not Blindly Use the Business Event ID

`eventId` can work well as a key when **each event is published once as a single message** and the broker redelivers that exact message. However, if the publisher application retries by **publishing a new message** carrying the same `eventId`, two concurrent messages could share the same stateful retry budget.

When separation is needed:

```text
eventId          = evt-42   // business dedupe
publishAttemptId = send-1   // retry-state identity for the first message

eventId          = evt-42
publishAttemptId = send-2   // retry-state identity for the second message
```

Remember that **business idempotency** must still prevent duplicate side effects between `send-1` and `send-2`.

## 9. `NewMessageIdentifier`: A Different API from `MessageKeyGenerator`

Spring AMQP's stateful builder also exposes:

```java
RetryInterceptorBuilder.stateful()
        .newMessageIdentifier(customNewMessageIdentifier)
        .build();
```

`NewMessageIdentifier` helps the interceptor decide **whether a delivery is a “new message”** for state optimization/management. The Javadoc describes the default as checking the `redelivered` flag.

This is a **separate decision** from `MessageKeyGenerator`:

| API | Primary question |
|---|---|
| `MessageKeyGenerator` | **Which message is this?** Which key looks up `RetryContextCache`? |
| `NewMessageIdentifier` | **Should this delivery be recognized as new or previously delivered?** |

A stable key remains a mandatory design requirement. `NewMessageIdentifier` is not a way to “replace `messageId`” or compute a key from a boolean flag. Only customize it with a clear grasp of delivery semantics and testing on real queues/brokers.

## 10. Configuring Stateful Retry in Spring Boot

### 10.1. Dependencies

To use `@RabbitListener` and `RetryInterceptorBuilder.stateful()` with Spring Retry, the project needs Spring AMQP and Spring Retry. With Gradle Groovy DSL:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    implementation 'org.springframework.retry:spring-retry'
}
```

With Maven:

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

Keep dependencies managed by the Spring Boot parent/BOM; do not pull in a Spring Retry major version incompatible with your Spring Framework/AMQP release.

### 10.2. Spring Boot `application.yml`

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        concurrency: 1
        prefetch: 1
        default-requeue-rejected: true
```

**Note:** These properties do not enable a **stateful retry interceptor** by themselves. We attach the interceptor to the listener factory in Java configuration in the next section.

Here:

- `AUTO`: container manages ACK/NACK based on listener/advice outcome.
- `prefetch=1` and `concurrency=1`: makes redeliveries and retry counts easier to observe in the lab.
- `default-requeue-rejected=true`: supports the requeue path on non-terminal retry failures.
- Once attempts exhaust, `RejectAndDontRequeueRecoverer` requests **no requeue**, overriding the intermediate failure path.

Do not copy these lab settings mechanically into production. For real workloads, benchmark prefetch/concurrency, build appropriate retry backoff, and enforce idempotency.

### 10.3. Creating the Stateful Interceptor and Listener Factory

Example `StatefulRetryConfiguration.java`:

```java
package com.example.statefulretry;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.retry.interceptor.StatefulRetryOperationsInterceptor;

@Configuration
public class StatefulRetryConfiguration {

    @Bean
    StatefulRetryOperationsInterceptor statefulRetryAdvice() {
        return RetryInterceptorBuilder.stateful()
                .maxAttempts(3)
                .backOffOptions(200, 2.0, 1_000)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build();
    }

    @Bean
    SimpleRabbitListenerContainerFactory statefulRetryListenerFactory(
            ConnectionFactory connectionFactory,
            SimpleRabbitListenerContainerFactoryConfigurer bootConfigurer,
            StatefulRetryOperationsInterceptor statefulRetryAdvice) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        bootConfigurer.configure(factory, connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setPrefetchCount(1);
        factory.setConcurrentConsumers(1);
        factory.setDefaultRequeueRejected(true);
        factory.setAdviceChain(statefulRetryAdvice);

        // Lab: if messageId is missing, reject without requeue
        // instead of treating it as fatal and stopping the consumer.
        factory.setContainerCustomizer(container ->
                container.setStatefulRetryFatalWithNullMessageId(false));

        return factory;
    }
}
```

**Points to read carefully:**

1. `RetryInterceptorBuilder.stateful()` builds **stateful retry advice**, not stateless.
2. `maxAttempts(3)` expresses **up to three executions counted as attempts by the policy**, normally including the first. Actual broker redeliveries can be affected by transactions/containers.
3. `backOffOptions(200, 2.0, 1_000)` configures the backoff schedule in Spring Retry's API; it **does not create a delay queue in RabbitMQ**.
4. `RejectAndDontRequeueRecoverer` signals reject without requeue once retries exhaust and the error persists. It differs from a recoverer that logs and **swallows** the error.
5. `setAdviceChain(...)` binds advice to the **actual listener container factory**; the `@RabbitListener` bean must point to this exact factory.
6. `setStatefulRetryFatalWithNullMessageId(false)` is a missing-ID handling policy, not an ID generator.

**Why use Boot's configurer?** `SimpleRabbitListenerContainerFactoryConfigurer` lets the factory inherit Spring Boot's baseline settings (connection, listener defaults, converter... per config) before applying lesson-specific overrides. If the app has multiple factories, use explicit bean names and `containerFactory` attributes.

### 10.4. Adding `MessageKeyGenerator` When Not Using `messageId`

For a producer that omits `messageId` yet sends a stable `publishAttemptId` header, replace the advice bean with:

```java
@Bean
StatefulRetryOperationsInterceptor statefulRetryAdvice() {
    return RetryInterceptorBuilder.stateful()
            .messageKeyGenerator(
                    new StableOrderMessageKeyGenerator())
            .maxAttempts(3)
            .backOffOptions(200, 2.0, 1_000)
            .recoverer(new RejectAndDontRequeueRecoverer())
            .build();
}
```

This is an **alternative**, not a second bean named `statefulRetryAdvice` in the same configuration. If the fallback key is also missing, the application must have clear handling rules and integration tests; never let ID-less messages turn into infinite retries.

## 11. Complete Spring Boot Example: Message Succeeding After Retry and Poison Message

We create a dedicated topology for the lab:

- Main queue: `demo.stateful.orders`.
- DLX: `demo.stateful.dlx`.
- DLQ: `demo.stateful.dead`.
- Routing: use RabbitMQ's default exchange `""` when sending to keep focus on retry identity.
- Listener: `AcknowledgeMode.AUTO` with **stateful retry advice** from section 10.

The goal is to verify that **`messageId` stays intact when the broker redelivers** and **the retry budget does not reset to 1 after each delivery** within the same runtime.

### 11.1. Topology and DLQ

File `StatefulRetryTopology.java`:

```java
package com.example.statefulretry;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class StatefulRetryTopology {

    public static final String INPUT_QUEUE = "demo.stateful.orders";
    public static final String DLX = "demo.stateful.dlx";
    public static final String DLQ = "demo.stateful.dead";
    public static final String DEAD_KEY = "order.failed";

    @Bean
    Queue statefulInputQueue() {
        return QueueBuilder.durable(INPUT_QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean
    DirectExchange statefulDlx() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue statefulDeadQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding statefulDeadBinding(
            @Qualifier("statefulDeadQueue") Queue queue,
            @Qualifier("statefulDlx") DirectExchange exchange) {

        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(DEAD_KEY);
    }
}
```

When the main queue has `x-dead-letter-exchange` and `x-dead-letter-routing-key` configured, messages rejected/NACKed with `requeue=false` after retry exhaustion can move to the DLQ if the broker has the matching exchange, binding, and permissions.

**DLX/DLQ are not auto-created merely by configuring a recoverer.** Spring Boot typically uses `RabbitAdmin` to declare exchange/queue/binding beans if auto-declaration is enabled and the connection has permissions. Be careful redeclaring an existing queue with different arguments; it can fail with `PRECONDITION_FAILED`.

### 11.2. Publisher Attaching a Unique ID per Publish

File `StatefulOrderPublisher.java`:

```java
package com.example.statefulretry;

import java.util.UUID;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class StatefulOrderPublisher {

    private final RabbitTemplate rabbitTemplate;

    public StatefulOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public String send(String payload, String eventId) {
        String publishAttemptId = UUID.randomUUID().toString();

        rabbitTemplate.convertAndSend(
                "", StatefulRetryTopology.INPUT_QUEUE, payload,
                message -> {
                    var properties = message.getMessageProperties();
                    properties.setMessageId(publishAttemptId);
                    properties.setHeader("eventId", eventId);
                    properties.setHeader(
                            "publishAttemptId", publishAttemptId);
                    return message;
                });

        return publishAttemptId;
    }
}
```

Distinction:

- `messageId = publishAttemptId`: key used for **stateful retry**.
- `headers["eventId"]`: business key supporting **idempotency**, preserved when re-sending the same event.
- `publishAttemptId` in headers: extra metadata for debugging or custom key generators.

The publisher uses `RabbitTemplate.convertAndSend(...)` with a `MessagePostProcessor`. No JSON DTO is required to demonstrate retry identity; the payload is a plain text string.

### 11.3. Listener Illustrating Three Scenarios

File `StatefulOrderListener.java`:

```java
package com.example.statefulretry;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class StatefulOrderListener {

    private final ConcurrentHashMap<String, AtomicInteger> seen =
            new ConcurrentHashMap<>();

    @RabbitListener(
            queues = StatefulRetryTopology.INPUT_QUEUE,
            containerFactory = "statefulRetryListenerFactory")
    public void receive(Message message) {

        var properties = message.getMessageProperties();
        String messageId = properties.getMessageId();
        String payload = new String(
                message.getBody(), StandardCharsets.UTF_8);

        // Use this counter solely as a lab observation marker.
        int attempt = seen.computeIfAbsent(
                messageId, ignored -> new AtomicInteger())
                .incrementAndGet();

        System.out.printf(
                "messageId=%s attemptObserved=%d redelivered=%s payload=%s%n",
                messageId,
                attempt,
                properties.getRedelivered(),
                payload);

        if (payload.startsWith("POISON:")) {
            throw new IllegalArgumentException(
                    "Unsupported permanent payload");
        }

        if (payload.startsWith("TRANSIENT:") && attempt < 3) {
            throw new IllegalStateException(
                    "Simulated temporary dependency failure");
        }

        System.out.println("PROCESSED messageId=" + messageId);
    }
}
```

Here:

1. The method accepts **Spring AMQP `Message`** so `MessageProperties.messageId` and the `redelivered` flag are clearly visible.
2. `ConcurrentHashMap` is **the lab's own observation counter**, **not** Spring Retry's `RetryContextCache`.
3. `TRANSIENT:...` fails the first two times and succeeds on the third **within the same process**, once requeued and re-entered into the listener.
4. `POISON:...` fails all three times; the retry advice uses `RejectAndDontRequeueRecoverer` to stop requeuing and let the DLX handle it.

**Guard when testing missing IDs:** For tests that intentionally publish messages without `messageId`, `computeIfAbsent(messageId, ...)` above will fail because `ConcurrentHashMap` rejects `null` keys. Use a **separate listener** or check `messageId==null` before logging if you test the missing-ID path. In the stateful retry configuration above, the interceptor normally handles missing IDs **before invoking business logic**.

**Never ship the `seen` counter to production** to drive idempotency or retry policy: it is non-durable, unshared across instances, and ignores cache rules. In production, track business event IDs and business state durably.

### 11.4. Bootstrapping and Sending Test Data

File `StatefulRetryApplication.java`:

```java
package com.example.statefulretry;

import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
@EnableRabbit
public class StatefulRetryApplication {

    public static void main(String[] args) {
        SpringApplication.run(StatefulRetryApplication.class, args);
    }

    @Bean
    ApplicationRunner sendSamples(StatefulOrderPublisher publisher) {
        return args -> {
            publisher.send("ORDER:101", "evt-101");
            publisher.send("TRANSIENT:102", "evt-102");
            publisher.send("POISON:103", "evt-103");
        };
    }
}
```

With the `application.yml` in section 10, you can start a local RabbitMQ broker if Docker is available:

```bash
docker run -d --name rabbitmq-stateful-retry-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

Then run Spring Boot using whichever wrapper the project uses:

```bash
./mvnw spring-boot:run
# Or:
./gradlew bootRun
```

Sample log output **may** look like:

```text
messageId=A attemptObserved=1 redelivered=false payload=ORDER:101
PROCESSED messageId=A

messageId=B attemptObserved=1 redelivered=false payload=TRANSIENT:102
messageId=B attemptObserved=2 redelivered=true  payload=TRANSIENT:102
messageId=B attemptObserved=3 redelivered=true  payload=TRANSIENT:102
PROCESSED messageId=B

messageId=C attemptObserved=1 redelivered=false payload=POISON:103
messageId=C attemptObserved=2 redelivered=true  payload=POISON:103
messageId=C attemptObserved=3 redelivered=true  payload=POISON:103
... RejectAndDontRequeueRecoverer / error handler ...
```

`A`, `B`, `C` here are shorthand for real UUIDs. **Do not treat this log as a guaranteed fixed delivery count** across every broker/container setup; it is the expected result of testing **one consumer, prefetch 1, stateful retry `maxAttempts` 3, within the same runtime**.

### 11.5. Observing in RabbitMQ Management

Open `http://localhost:15672` with your lab credentials if running RabbitMQ Management. Verify:

1. Queue `demo.stateful.orders` exists, has a consumer, and does not hold `POISON` forever in an endless requeue loop.
2. Exchange `demo.stateful.dlx` is direct and has a binding with key `order.failed` to `demo.stateful.dead`.
3. Queue `demo.stateful.dead` receives `POISON:103` after retries exhaust and broker dead-lettering succeeds.
4. The message in the DLQ may contain `x-death` metadata or dead-letter headers per your RabbitMQ version; do not treat them as a count of Java invocations inside Spring Retry.
5. Message `TRANSIENT:102` succeeds after redelivery, showing **the same `messageId`** in logs.

If the queue already held data from an earlier run, observed counts may be higher than expected. Use dedicated lab resources and clean them safely; never delete production queues just to run an example.

## 12. `RetryContextCache`, Cache Limits, and Multiple Consumers

### 12.1. A Message Moves to Another Instance

In a two-pod deployment:

```text
Pod A: receives messageId=pub-42, fails attempt 1
       cache A stores retry context for pub-42

RabbitMQ redelivers messageId=pub-42 to Pod B

Pod B: cache B knows nothing about A's attempt 1
       may treat this as a brand new retry context
```

Actual behavior depends on container/transaction/caching setup and whether the app shares retry state. **Never assume one listener's memory cache is shared with another pod.**

If total delivery retries must be a hard **cluster-wide** cap, consider:

- A durable retry ledger keyed by business event ID or publish attempt ID.
- Broker-level redelivery capping if supported by the queue type (e.g., quorum queues).
- Queue/policy-based delayed retries with explicit attempt tracking.
- Dead-lettering/quarantine and alerting when limits are exceeded.

### 12.2. Mind Cache Evictions

Retry contexts of completed messages should not be kept indefinitely. Conversely, if a cache entry is evicted before a message redelivers, it may **fail to find prior attempts**. Spring Retry supports advanced cache/policy configuration via `RetryOperations`/`RetryTemplate` when needed.

If customizing the cache:

1. Align TTL and size limits with requeue/delay durations.
2. Ensure keys implement stable `equals`/`hashCode`.
3. Monitor cache saturation, memory usage, and state lookup misses.
4. Test restarts, scale-outs, queue backlogs, and mid-flight disconnects.

**Do not treat an external cache as an “exactly-once switch”**: tracking retry counts and guaranteeing single business execution are two separate problems.

### 12.3. Multiple Consumers on the Same Queue Can Increase Actual Attempts

With `concurrency > 1`, a message can be redelivered to a different consumer. Sharing the same advice/cache within one process can correlate state by key; however, once a message crosses **JVMs/pods**, local caches are not shared automatically. Consumers stopping or rejoining after downtime complicate retry semantics further.

In the lab, use `concurrency=1` for clear observation. In production, test under **realistic load and topology** before claiming “at most three deliveries”.

## 13. Recovery After Exhaustion: Reject or Republish?

Stateful retry is incomplete if you only say “try three times” without knowing what happens after the final attempt. Spring AMQP lets you configure a **`MessageRecoverer`**.

| Recovery | What happens at the application level? | Consequences to understand |
|---|---|---|
| `RejectAndDontRequeueRecoverer` | Signals **reject without requeue** after retries exhaust | Broker can dead-letter if DLX is configured |
| `RepublishMessageRecoverer` | Publishes a **new message** with failure metadata to a specified exchange/routing key | Must evaluate publish confirms, returns, republish failures, and idempotency |
| Custom recoverer that **returns normally** | Treats the error as recovered | Container may ACK the original delivery; **no automatic broker dead-lettering** |
| `ImmediateRequeueMessageRecoverer` | Requests requeue | Can create loops if the failure is unfixable |

**Common trap:** If a recoverer **swallows the exception and considers recovery complete**, the original delivery is usually ACKed by the container; you cannot expect the broker to dead-letter the original message automatically. To use **broker DLX**, the recoverer must emit an appropriate reject-without-requeue path.

### 13.1. Why Choose `RejectAndDontRequeueRecoverer` for the Lab?

The lab's main queue has a DLX. After three attempts exhaust, the recoverer signals **do not requeue**. The broker then dead-letters the message to the configured DLQ. This is the simplest path for observing state correlation across retries.

If choosing `RepublishMessageRecoverer` in a real system, clarify whether it **preserves or changes `messageId`**, retain the original event ID, and ensure the new publication is confirmed before ACKing the original message. Do not reuse an immutable key across retry hops if it unintentionally shares retry state.

### 13.2. Do Not Handle Poison Messages with Unbounded Retries

Malformed JSON payloads, missing required schema fields, or unsupported class types usually **will not become valid simply through broker redelivery**. You should:

- Catch permanent errors with an exception strategy, reject without requeue, or quarantine.
- Apply bounded retries only to transient errors like network timeouts.
- Check conversion errors that can occur **before the listener method runs**; they may be handled by the container's error handler.
- Preserve event ID and failure cause for recovery after fixing the bug.

## 14. Stateful Retry, Transactions, and Acknowledgement

Stateful retry is especially meaningful when a **transaction boundary outside the retry callback** must roll back on listener failure.

For example, a consumer updates a database and then encounters an error. If the transaction must roll back immediately, retrying right away inside **the same failed transaction** can be unsafe. Stateful retry lets the error propagate to the container/transaction layer to roll back, then reprocesses when the broker redelivers.

However, this **does not guarantee an atomic transaction across the database and RabbitMQ**:

```text
DB commit succeeds -> consumer crashes before ACK -> broker redelivers.
DB rollback        -> broker requeues              -> message is retried.
```

You must use **business idempotency** to prevent duplicate side effects in the crash-after-DB-commit scenario.

### 14.1. Choosing Ack Mode

| Ack mode | Relevance to stateful retry |
|---|---|
| `NONE` | No unacked delivery for the broker to requeue based on processing result; unsuitable for stateful retry relying on broker redelivery |
| `AUTO` | Container can reject/NACK/requeue based on advice/transaction/error policy; chosen in this lab |
| `MANUAL` | Application owns ACK/NACK; must coordinate advice, transactions, and exception propagation carefully to avoid double or missed ACKs |

The lab example uses `AUTO`; do not call `Channel.basicAck(...)` inside the listener. If switching to `MANUAL`, design **a single owner for each ACK/NACK/reject decision** instead of arbitrarily adding manual ACK calls onto the example.

### 14.2. What Happens When Broker Delivery Limits Are Also Active?

RabbitMQ quorum queues can enforce a **delivery limit** and track delivery counts. If the broker dead-letters a message before Spring stateful retry reaches `maxAttempts`, **the broker policy wins at the queue layer** because the message is no longer redelivered to the listener as before.

Do not add or subtract Spring Retry attempts and broker-counted deliveries without checking exact semantics. Application retries, NACK requeues, reconnects, quorum delivery limits, and dead-lettering operate with **different counters and scopes**.

## 15. Designing Good Keys: Criteria and Anti-Examples

### 15.1. Design Checklist

A well-chosen retry key should:

- **Exist before the initial publish occurs.**
- **Remain stable across every redelivery of that exact message.**
- **Be unique** across the set of messages that may coexist in the retry context cache.
- **Have a consistent representation** (`String` or value object with stable `equals/hashCode`).
- **Not depend** on ephemeral consumer/channel/queue details if the message can move.
- **Not be controlled solely by untrusted data** where key collision could cause valid messages to be rejected.
- **Contain no secrets** or personal data exposed in logs/metrics.
- **Have explicit behavior when null/blank**, never silently inventing a new ID in the consumer.

### 15.2. Anti-Examples Table

| Key generation approach | Problem |
|---|---|
| `UUID.randomUUID()` inside `getKey(...)` | Same message gets a fresh key on every redelivery |
| `message.getMessageProperties().getDeliveryTag()` | Tag changes across channels/deliveries, collides easily |
| `message.getMessageProperties().getReceivedRoutingKey()` | Many messages share the key; can change across DLX |
| `message.getMessageProperties().getCorrelationId()` | Multiple messages in one request/trace often share correlation IDs |
| `message.getMessageProperties().getRedelivered()` | Boolean, does not distinguish messages |
| `message.getBody()` directly | `byte[]` hashes by object identity, unstable |
| `new String(body)` as key | Two messages can share identical bodies; encodings may vary |
| `"constant"` | All messages share a single retry budget |
| `messageId` reused by producer across all events | Different messages collide on retry state |
| Unvalidated `tenantId + ":" + eventId` | Can work under a contract, yet must be validated to avoid unintended sharing across publishes |

## 16. Observability and Troubleshooting

### 16.1. Logging Both Message and Event IDs

A diagnostic log record might include:

```text
messageId=pub-7b8f
eventId=evt-42
receivedRoutingKey=order.created
consumerQueue=demo.stateful.orders
redelivered=true
processingAttemptObserved=2
errorCategory=TRANSIENT
```

Distinguish `processingAttemptObserved` in lab code from Spring's internal retry counter. Avoid logging sensitive bodies or putting `messageId` into **high-cardinality metric labels**.

### 16.2. Common Failure Symptoms

| Symptom | Possible cause | Diagnosis and fix |
|---|---|---|
| Consumer stops right after enabling stateful retry | Message lacks `messageId`, default fatal policy | Inspect publisher properties; set ID at source or configure missing-ID policy with DLQ |
| Message retried unusually few times despite `maxAttempts=3` | Missing stable key | Check `messageId`/custom generator and missing-ID policy |
| Retry budget keeps resetting to attempt 1 | Key changes per redelivery or cache loses state | Log key per message; check process restarts/cache eviction |
| Two distinct events affect each other's counters | Key collision, e.g. constant or shared correlation ID | Ensure key is unique per tracked publish attempt |
| One event processed multiple times despite successful retry | Crash before ACK, duplicate publish | Persist idempotency by event ID in a durable store |
| Message missing from DLQ after retry exhaustion | Recoverer returns normally or wrong DLX/binding | Use a proper reject recoverer; verify DLX and queue |
| Message enters DLQ before Spring exhausts attempts | Quorum delivery limit, fatal error handler, timeout | Inspect broker policies, converter, and container logs |
| Retry count resets to 1 after restart | `RetryContextCache` is non-durable | Add a durable retry ledger or broker cap if global bounds are required |
| New message with same `eventId` lacks an independent budget | Used `eventId` as retry key across multiple publishes | Use `publishAttemptId` for retries, `eventId` for deduplication |
| Only publisher confirm callback has a correlation ID | AMQP `messageId` was never set | Populate `MessageProperties.messageId` before publishing |
| Never seeing `redelivered=true` | Producer publishes a new message instead of broker requeuing old delivery | Distinguish republish from requeue; inspect `eventId` and `messageId` |
| Payload conversion fails before handler invocation | Wrong JSON type mapping/schema | Handle via converter/error handler, not only `try/catch` in listener |
| Interceptor configuration has no effect | Listener uses a different container factory | Check `containerFactory` in `@RabbitListener` |
| Retries repeat endlessly across multiple pods | Each pod keeps an isolated retry cache | Test scale-out and use durable/broker limits when needed |

### 16.3. Operational Metrics to Track

| Suggested metric | Purpose |
|---|---|
| `consumer_retry_attempt_total` | Listener processing attempts |
| `consumer_retry_exhausted_total` | Exhausted retry budgets |
| `consumer_missing_message_id_total` | Messages lacking an ID for retry |
| `consumer_retry_key_collision_total` | Key collisions detected by application checks |
| `queue_messages_unacknowledged` | Delivered messages awaiting ACK |
| `queue_dead_letter_ready` | DLQ backlog |
| `consumer_processing_duration` | Processing latency per delivery |

These are **suggested metric names**, not claims that Spring AMQP exports these exact names by default. Integrate Micrometer and RabbitMQ Management while keeping metric label cardinality bounded.

## 17. Self-Check Exercises

### Question 1. Why does stateful retry need a message key?

**Answer:** Because failed attempts can end one delivery, after which the broker delivers **another delivery** of the same message. The interceptor needs a key to look up the retry context and continue the counter instead of treating every delivery as brand new.

### Question 2. Does RabbitMQ automatically generate `messageId` by requirement?

**Answer:** No. It is an optional AMQP property, typically set by the publisher or converter. If omitted, default stateful retry can trigger the container's fatal/missing-ID policy.

### Question 3. Can `deliveryTag` be used as a stateful retry key?

**Answer:** No. A delivery tag is channel-scoped and can change across deliveries, whereas a retry key must stay stable across redeliveries.

### Question 4. Should two different messages sharing a `correlationId` use `correlationId` as the key?

**Answer:** Usually no. Correlation IDs are commonly shared across multiple messages in a workflow, risking **mixing retry contexts**. Only use it if the contract proves uniqueness at the message level.

### Question 5. Does `maxAttempts(3)` guarantee the whole cluster delivers a message at most three times even across restarts?

**Answer:** No. Default `RetryContextCache` is not a cluster-wide durable counter. Messages can shift between pods or lose state on restart. Use broker delivery limits or a durable retry ledger if a global cap is required.

### Question 6. If `statefulRetryFatalWithNullMessageId=false`, does Spring automatically attach an ID to the message?

**Answer:** No. This setting changes the handling policy for **messages missing an ID**—typically letting the consumer stay up and rejecting the message without requeue—rather than generating a stable key for stateful retry.

### Question 7. What happens if `MessageKeyGenerator` returns a new UUID on every call?

**Answer:** The same message receives a different key on every redelivery, so retry contexts cannot be linked. Generate the UUID **before publishing** and send it with the message.

### Question 8. Event `evt-42` is published twice with different `messageId`s. Which key prevents double charging?

**Answer:** Use the **business event ID `evt-42`** in a durable idempotency mechanism. The two `messageId`s manage retry budgets for the two publish attempts, which is insufficient to prevent duplicate business side effects.

### Question 9. Why can a recoverer returning normally prevent a message from reaching the DLQ?

**Answer:** Once the recoverer “absorbs” the error, the container may ACK the original delivery. The broker only dead-letters via reject/NACK without requeue or matching broker conditions, not merely because a recoverer logged an error.

### Question 10. Can a JSON converter error before the listener method be caught with `try/catch` inside `@RabbitListener`?

**Answer:** No. The method may not have been invoked yet. Configure the converter, container error handler, fatal exception strategy, retry/recovery, and DLQ accordingly.

### Hands-On Lab

1. Run the lab in section 11 with the three messages. Record `messageId` and `redelivered` across receipts; confirm a single publish retains its ID.
2. Modify the publisher **in the lab environment only** to omit `messageId`; observe `statefulRetryFatalWithNullMessageId=false` and DLQ behavior.
3. Try a `MessageKeyGenerator` reading the `publishAttemptId` header instead of default `messageId`; verify the message resolves to the same key across redeliveries.
4. Intentionally assign the same `messageId` to two distinct messages in an **isolated test** and observe why key collisions are dangerous.
5. Restart the consumer mid-delivery; observe that retry state can be lost when the cache is non-durable.
6. Scale to two consumers/pods in a test environment, test the “cluster-wide `maxAttempts`” assumption, and design a retry ledger if a hard cap is needed.
7. Emit two publish attempts for the same `eventId`; implement idempotency to prove one event triggers only one side effect.

## 18. References

- [Spring AMQP 3.2 — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/3.2/amqp/resilience-recovering-from-errors-and-broker-failures.html): stateful/stateless retry, message ID requirement, `MessageKeyGenerator`, and missing-ID policies.
- [Spring AMQP 3.2 API — RetryInterceptorBuilder.StatefulRetryInterceptorBuilder](https://docs.spring.io/spring-amqp/docs/3.2.9/api/org/springframework/amqp/rabbit/config/RetryInterceptorBuilder.StatefulRetryInterceptorBuilder.html): `messageKeyGenerator(...)` and `newMessageIdentifier(...)`.
- [Spring AMQP 3.2 API — MessageKeyGenerator](https://docs.spring.io/spring-amqp/docs/3.2.5/api/org/springframework/amqp/rabbit/retry/MessageKeyGenerator.html): key uniqueness and repeatability across redeliveries.
- [Spring AMQP — AbstractMessageListenerContainer API](https://docs.spring.io/spring-amqp/docs/3.2.5/api/org/springframework/amqp/rabbit/listener/AbstractMessageListenerContainer.html): `setStatefulRetryFatalWithNullMessageId(...)`.
- [Spring AMQP — Container Factory API](https://docs.spring.io/spring-amqp/docs/3.2.5/api/org/springframework/amqp/rabbit/config/AbstractRabbitListenerContainerFactory.html): `setContainerCustomizer(...)` and listener factory configuration.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, ACK/NACK, and redelivery.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX, dead-letter routing, and policies.

## Key Takeaways

- **Stateful retry must recognize the same message across multiple deliveries.** By default Spring AMQP uses **`MessageProperties.messageId`** as the key.
- **Keys must stay stable across redeliveries and unique across messages.** Never use `deliveryTag`, `consumerTag`, the `redelivered` flag, routing keys, or UUIDs generated inside the consumer.
- `messageId` is an optional AMQP field; **publishers/converters must set it before publishing** if consumers rely on default stateful retry.
- `MessageKeyGenerator` allows an alternative key under a **reliable identity contract**; `NewMessageIdentifier` serves a different purpose and does not replace key generation.
- **Missing `messageId` can be treated as fatal to the consumer** by Spring AMQP's defaults; `statefulRetryFatalWithNullMessageId=false` changes missing-ID handling without creating an ID.
- **A retry key is not a business idempotency key.** Multiple publish attempts can carry different `messageId`s for the same `eventId`; consumers still need durable idempotency.
- **`RetryContextCache` is neither durable nor cluster-wide by default.** If strict retry bounds across restarts/scale-out are required, combine broker policies, retry ledgers, DLX/DLQ, and monitoring.
- Reliable asynchronous processing requires coordinating **`RabbitTemplate`, `@RabbitListener`, exchanges/queues/bindings, consumer acknowledgements, retries, dead-lettering, transactions, and system observability** — not just a single ID or interceptor.
