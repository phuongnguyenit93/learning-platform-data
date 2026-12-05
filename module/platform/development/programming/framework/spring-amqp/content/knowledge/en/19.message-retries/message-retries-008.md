# `MessageRecoverer` After Retry Attempts Are Exhausted

## 1. Scenario: What If Retrying Three Times Still Fails?

In the **SPRING_AMQP** module, applications emit events via `RabbitTemplate` to a RabbitMQ exchange, the broker routes them via routing keys and bindings into a queue, and `@RabbitListener` processes them asynchronously. When a consumer fails, systems commonly configure **retries** to try several times before giving up.

Suppose a listener receives a command to send an invoice:

```java
@RabbitListener(queues = "invoices.send.q")
public void sendInvoice(String invoiceId) {
    invoiceService.send(invoiceId);
}
```

Because the email service is down, the listener throws an exception three times in a row. Without a termination rule, the message can keep requeuing endlessly, block the queue, spam the email provider, and complicate observability. Conversely, carelessly swallowing errors can cause the container to **ACK an unprocessed message**.

Spring AMQP provides the **`MessageRecoverer`** interface for **the handling step after `RetryInterceptor` decides attempts are exhausted**. A recoverer answers a concrete business question:

> “Processing could not complete after the allotted attempts: where should the message go, and how should the source delivery be settled?”

This lesson belongs to the **Message Retries** chapter and focuses on the end of retries rather than merely configuring attempt counts.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **retrying a delivery** from **broker requeue/redelivery**.
2. Explain accurately when `MessageRecoverer.recover(message, cause)` is invoked.
3. Compare `RejectAndDontRequeueRecoverer`, `RepublishMessageRecoverer`, and `ImmediateRequeueMessageRecoverer`.
4. Predict **ACK/reject/DLQ** behavior after the recoverer executes.
5. Configure retry advice together with `MessageRecoverer` on `SimpleRabbitListenerContainerFactory`.
6. Write a Spring Boot demo with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, and a DLQ.
7. Identify message-loss risks when a custom recoverer only logs and returns, or republishes without adequate guarantees.
8. Design backoff, idempotency, monitoring, and failed-message replay.

## 2. Where Does `MessageRecoverer` Sit in the Processing Path?

Overview diagram:

```mermaid
flowchart TD
    P["RabbitTemplate publisher"] --> X["Exchange"]
    X --> Q["Work queue"]
    Q --> C["Listener container<br/>receives delivery"]
    C --> R["Retry interceptor"]
    R --> L["@RabbitListener<br/>business logic"]
    L -->|"Success"| OK["Container ACK"]
    L -->|"Error, attempts remain"| R
    L -->|"Error, attempts exhausted"| MR["MessageRecoverer<br/>recover(message, cause)"]
    MR -->|"Throw AmqpRejectAndDontRequeueException"| N["Broker rejects, requeue=false"]
    MR -->|"Republish done, return normally"| ACK["Container ACKs source message"]
    MR -->|"Throw ImmediateRequeueAmqpException"| REQ["Broker requeues"]
    N --> DLX["DLX (if configured)"]
    DLX --> DLQ["DLQ"]
    ACK --> ER["Error exchange/queue<br/>if republish succeeded"]
    REQ --> Q
```

Key steps:

1. The broker delivers **one delivery** to the listener container.
2. Retry advice calls the business listener.
3. If the listener fails, the interceptor decides whether to retry.
4. Once **attempts are exhausted**, the interceptor invokes the configured recoverer.
5. Depending on whether the recoverer **returns normally** or **throws a special exception**, the container decides ACK/reject/requeue per the ACK mode and active error-handling policy.

**Not every `@RabbitListener` error automatically invokes a recoverer.** You must attach a retry interceptor/advice or equivalent retry config using a recoverer. In addition, conversion/argument-binding errors before the business method may be handled by another error-handler mechanism; verify advice and error-handler ordering for your version.

## 3. Retrying Within One Delivery Differs from Broker Requeue

### 3.1. Listener Internal Retry

With a **stateless retry interceptor**, multiple attempts normally execute within **the same message delivery from the broker**. The message stays in the Unacked state while the interceptor retries business logic.

```text
RabbitMQ
   |
   | basic.deliver(E101)
   v
Listener container
   |
   +-- attempt 1: fails
   |      wait backoff
   +-- attempt 2: fails
   |      wait backoff
   +-- attempt 3: fails
   |
   +-- MessageRecoverer runs after attempts exhaust
   |
   +-- ACK / REJECT / REQUEUE depending on recoverer outcome
```

If `maxAttempts=3`, it **normally includes the initial invocation**:

- Attempt 1: initial execution.
- Attempt 2: first retry.
- Attempt 3: second retry.
- After attempt 3 fails: invoke recoverer.

Never interpret `maxAttempts=3` as “one initial attempt plus three retries” (four total).

### 3.2. Broker Requeue/Redelivery

When the container sends `basicNack(..., requeue=true)` or the consumer/channel drops before ACK, the broker can put the message back for **another delivery**.

```text
Deliver E101 -> consumer fails
   -> NACK requeue=true
Broker places E101 back on queue
   -> deliver E101 again (same or different consumer)
```

At that point `redelivered` may be flagged, yet this is a new delivery—not merely re-invoking the method inside the same delivery.

### Comparison Table

| Criterion | Stateless retry | Broker requeue |
| --- | --- | --- |
| Who decides the next attempt? | Application retry interceptor | Broker after a matching NACK/reject signal |
| New delivery between attempts? | Usually no | Yes |
| Backoff | Configurable via retry policy | Direct requeue has no built-in backoff |
| Can another consumer receive the next attempt? | No, while inside one handling pass | Yes |
| Does `redelivered` reflect each attempt? | No | Can signal prior delivery |
| When attempts exhaust | Passes to `MessageRecoverer` | Must enforce separate limits/mechanisms |
| Risk | Keeps consumer/channel busy during long backoffs | Tight hot loop, reordered processing |

**Stateful retry** is another option: keeping retry state across qualifying deliveries/transactions, typically needing stable message IDs. State, rollbacks, requeues, and message ID requirements follow distinct rules; never treat stateless and stateful as interchangeable without testing.

## 4. What Contract Is `MessageRecoverer`?

Interface used in Spring AMQP:

```java
import org.springframework.amqp.rabbit.retry.MessageRecoverer;
```

Core contract:

```java
void recover(
    org.springframework.amqp.core.Message message,
    Throwable cause
);
```

Meaning of the two parameters:

- **`message`:** the AMQP message that failed after the retry sequence, including `byte[] body` and `MessageProperties`.
- **`cause`:** the failure passed by the retry infrastructure to the recoverer. It may wrap multiple exception layers; inspect the root cause when investigating.

`MessageRecoverer` **does not mean directly sending ACK or NACK on a RabbitMQ `Channel`**. It works with an AMQP `Message` and a `Throwable`. The final broker action depends on **whether the recoverer returns normally or throws an exception**, followed by listener container/ACK mode behavior.

### Crucial Rule

In a standard **stateless retry + `AUTO` listener container** pipeline:

- **Recoverer returns normally:** the retry interceptor treats the message as recovered; the callback exits as handled; the container can **ACK the source delivery**.
- **Recoverer throws `AmqpRejectAndDontRequeueException`:** the container normally **rejects/nacks without requeue**, allowing the message to be dead-lettered.
- **Recoverer throws `ImmediateRequeueAmqpException`:** the container normally **requests broker requeue**.
- **Recoverer throws another exception:** handled per error handler, `defaultRequeueRejected`, and related policies.

Therefore, **never write a recoverer that only logs and returns** when the business requires preserving unhandled messages. In `AUTO` mode, doing so can ACK the source message and remove it from the work queue.

## 5. Three Built-In `MessageRecoverer`s to Know

Spring AMQP supplies these commonly used recoverers:

| Recoverer | Behavior after retries exhaust | Source delivery outcome in AUTO mode | Good fit when |
| --- | --- | --- | --- |
| `RejectAndDontRequeueRecoverer` | Throws `AmqpRejectAndDontRequeueException` | Broker rejects without requeue; can dead-letter | You want the broker to move failed messages to DLX/DLQ |
| `RepublishMessageRecoverer` | Uses `AmqpTemplate` to republish the failed message to a specified exchange/routing key | When republish/recoverer succeeds and returns, container ACKs source message | You want to route failed messages to a dedicated quarantine/error flow with failure metadata |
| `ImmediateRequeueMessageRecoverer` | Throws `ImmediateRequeueAmqpException` | Broker requeues, may redeliver immediately | Only when there is a specific reason for the broker to retry immediately after local retries exhaust |

Classes typically live in package:

```java
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.amqp.rabbit.retry.RepublishMessageRecoverer;
import org.springframework.amqp.rabbit.retry.ImmediateRequeueMessageRecoverer;
```

**Never attach all three recoverers to one retry advice.** Pick one primary termination strategy, or implement a custom `MessageRecoverer` to classify errors in a controlled manner.

## 6. `RejectAndDontRequeueRecoverer`: Letting the Broker Dead-Letter

### 6.1. Mechanics

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Listener container
    participant L as Business listener
    participant R as Retry interceptor
    participant M as RejectAndDontRequeueRecoverer
    participant D as DLX / DLQ
    B->>C: deliver(E101)
    C->>R: invoke
    loop Up to maxAttempts
        R->>L: process E101
        L-->>R: exception
    end
    R->>M: recover(message, cause)
    M-->>C: AmqpRejectAndDontRequeueException
    C-->>B: reject/nack requeue=false
    B->>D: dead-letter if valid DLX exists
```

In this style, the application does not explicitly send a copy of the failed message to retain it in the DLQ. The **broker** performs dead-lettering upon receiving reject-without-requeue when the work queue configures a DLX.

### 6.2. Configuring via `RetryInterceptorBuilder`

```java
@Bean
RetryOperationsInterceptor retryAdvice() {
    return RetryInterceptorBuilder.stateless()
            .maxAttempts(3)
            .backOffOptions(500, 2.0, 2_000)
            .recoverer(new RejectAndDontRequeueRecoverer())
            .build();
}
```

Meaning:

- `maxAttempts(3)`: at most three invocations of processing logic including the first.
- `backOffOptions(500, 2.0, 2_000)`: wait ~500 ms before the next retry, multiplying by 2, capped around 2 seconds.
- `recoverer(...)`: when still failing after attempts, request **reject without requeue**.

Do not treat these numbers as an SLA. Real runtime also includes listener latency, scheduling, broker latency, and whether retries actually fire.

### 6.3. Prerequisites for Messages to Enter the DLQ

For the broker to dead-letter after a reject, all of these must hold:

1. The work queue exists.
2. The dead-letter exchange is declared.
3. The work queue has matching dead-letter configuration or policy.
4. The DLX routes to the DLQ via routing key/binding.
5. Broker permissions and resources satisfy dead-lettering requirements.

**Without a matching DLX, rejecting without requeuing can make messages vanish from the work queue with nowhere to inspect them.** This is a severe configuration error.

### 6.4. When to Choose It?

Fits well when you want to:

- Preserve failed messages in an **operational DLQ** using broker mechanisms.
- Capture `x-death` and broker dead-letter reasons.
- Allow investigation/replay after fixing bugs or external dependencies.
- Decouple the application from custom error-republishing logic.

Still, a DLQ is not infinite storage. Set retention, capacity limits, access controls, alerts, and replay procedures.

## 7. `RepublishMessageRecoverer`: Emitting Failed Messages to Another Exchange

### 7.1. Mechanics

`RepublishMessageRecoverer` uses `AmqpTemplate` to **publish a failed message** to a specified exchange, typically adding exception and original-message metadata into headers.

```mermaid
sequenceDiagram
    participant B as RabbitMQ work queue
    participant C as Listener + Retry advice
    participant M as RepublishMessageRecoverer
    participant X as Error exchange
    participant D as Error queue
    B->>C: deliver(E101)
    C->>C: processing attempts fail
    C->>M: recover(E101, cause)
    M->>X: RabbitTemplate republish(error key, E101 + metadata)
    X->>D: route failed copy
    M-->>C: return if republish completes per API
    C-->>B: ACK source delivery (AUTO)
```

**Key point:** this is an **application-level republish**, not broker dead-lettering:

- It can attach headers for exception details and original exchange/routing key.
- The source delivery is normally ACKed after the recoverer returns normally.
- If the error exchange fails to route or the broker has not confirmed the publish, data can be lost if the recoverer treats the send as done and ACKs the source.
- Republishing normally **does not generate broker `x-death` headers** because the message did not pass through queue dead-lettering. Do not rely on `x-death` as proof across republish-based recovery.

### 7.2. Example

```java
MessageRecoverer recoverer =
        new RepublishMessageRecoverer(
                rabbitTemplate,
                "orders.error.exchange",
                "orders.error"
        );
```

In this case:

- `rabbitTemplate` needs a broker connection and compatible converter/properties.
- `orders.error.exchange` must exist before the recoverer republishes.
- Routing key `orders.error` must have a binding to an error queue.
- If relying on republishing to preserve critical data, evaluate **publisher confirms/returns** or a confirms-aware recoverer supported by your Spring AMQP version.

### 7.3. The “Republish Then ACK” Risk

Suppose:

```text
T1 Work queue delivers E101
T2 Listener fails all retries
T3 Recoverer sends E101 to error exchange
T4 Application assumes send succeeded
T5 Container ACKs E101 on source queue
T6 Turns out error exchange has no binding to any queue
```

Without publisher returns/confirms or an outbox, E101 can disappear from the source queue **with no copy saved in the error queue**.

**`RabbitTemplate.send/convertAndSend` not throwing an exception does not prove the message entered the error queue.** When guarantees matter, evaluate `RepublishMessageRecovererWithConfirms` in your version's API or a publish/reconciliation mechanism with proper guarantees.

### 7.4. Pros and Costs

| Pros | What must be controlled |
| --- | --- |
| Separates error exchange/queue from work queue DLX | Requires dedicated topology and permissions |
| Can attach exception stacktrace and original routing metadata | Avoid leaking sensitive data and oversized headers |
| Fits quarantine/diagnostic workflows | Must guarantee error publishes actually route/confirm |
| Can select error routing keys by business domain | Avoid creating a republish loop back to the work queue |
| Allows custom logic during error handling | Recovery can create duplicates on uncertain connections/ACKs |

## 8. `ImmediateRequeueMessageRecoverer`: Why Exercise Extreme Caution?

### 8.1. Behavior

`ImmediateRequeueMessageRecoverer` actively **throws `ImmediateRequeueAmqpException`** once retry advice exhausts attempts. When the container catches this exception in a supported path, the broker is asked to requeue the message.

```java
@Bean
RetryOperationsInterceptor retryAdviceWithBrokerRequeue() {
    return RetryInterceptorBuilder.stateless()
            .maxAttempts(3)
            .backOffOptions(500, 2.0, 2_000)
            .recoverer(new ImmediateRequeueMessageRecoverer())
            .build();
}
```

That can lead to:

```text
Delivery 1:
    application attempts 1, 2, 3 all fail
    -> recoverer requests requeue

Delivery 2:
    application attempts 1, 2, 3 all fail
    -> recoverer requests requeue again

Delivery 3:
    ...
```

**`maxAttempts=3` only caps calls within one retry cycle; it does not bound total broker requeue cycles.** This is very easy to misunderstand.

### 8.2. Hot Loops and Poison Messages

If the failure does not change on its own (malformed JSON, validation failure, code bug), the broker can keep redelivering continuously. Consequences:

- CPU, network, and log volume spike.
- The same message hogs consumer processing time.
- Processing order gets scrambled.
- Broker/consumers churn through deliveries with zero business progress.
- On quorum queues, delivery-limit/poison-message handling may eventually cap redeliveries depending on version and policy.

When failures need time to recover, **longer backoff retries, delayed queues, schedulers, or condition-waiting workflows** usually work far better than endless immediate requeues.

### 8.3. When Should It Even Be Considered?

Consider it only if:

- The error is almost certainly transient and likely to clear right away.
- Broker and consumers can tolerate extra load from redeliveries.
- Operational caps or an escape path to delayed retry/DLQ exist.
- Behavior has been tested with both single and competing consumers.
- Side effects are idempotent.

Never use `ImmediateRequeueMessageRecoverer` as a default just “so messages aren't lost”. Misuse can cause **an incident worse than the original outage**.

## 9. Post-Exhaustion Decision Table

| Business need | Recoverer / mechanism to evaluate | What happens to source message |
| --- | --- | --- |
| Keep failed message for investigation in broker DLQ | `RejectAndDontRequeueRecoverer` + DLX | Rejected without requeue; broker dead-letters if configured properly |
| Classify error and publish to a separate error exchange | `RepublishMessageRecoverer` + proper confirms/returns | After successful republish, recoverer returns; source ACKed in AUTO |
| Immediately hand back to broker for consumer dispatch | `ImmediateRequeueMessageRecoverer` | NACK/reject `requeue=true` along supported path |
| Can handle safely via a business fallback | Controlled custom `MessageRecoverer` | If it returns normally, source counts as recovered; define clearly where state was persisted |
| Error requires waiting minutes/hours | Delayed retry queue or scheduler/outbox | Avoid tying up consumers or hot requeuing |
| Permanent error requiring audit | DLQ/quarantine with retention and alerts | Must store failure durably before dropping source |
| Requires exactly-once business side effects | Idempotency / DB transactions | Recoverers do not provide exactly-once by themselves |

## 10. Spring Boot Demo: Retry Three Times Then Enter DLQ

Let's build a **structurally runnable** example with:

- Direct exchange `lab.retry.events`.
- Work queue `lab.retry.work.q`.
- DLX `lab.retry.dlx` and DLQ `lab.retry.dead.q`.
- `@RabbitListener` handling three payload types: success, single transient failure, permanent failure.
- Stateless retry advice: at most **3 attempts** with backoff.
- `RejectAndDontRequeueRecoverer` on exhaustion.
- Producer `RabbitTemplate` publishing test messages.

To make the difference between application retries and broker redeliveries clear, the demo uses **one consumer, prefetch 1**, and logs attempts in memory. This is strictly a learning aid, not a durable retry counter.

### 10.1. Preparing RabbitMQ

Requirements:

- Java 17+.
- Spring Boot compatible with Spring AMQP and Spring Retry.
- Maven or Maven Wrapper.
- Local RabbitMQ.

Start a broker if nothing else occupies those two ports:

```bash
docker run -d --name rabbitmq-recoverer-lab \
  -p 5672:5672 -p 15672:15672 rabbitmq:4-management
```

Management UI: `http://localhost:15672`; local default environments can use `guest/guest`. Never use `guest` for production authentication.

### 10.2. Maven Dependencies

In Spring Boot `pom.xml`:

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

Note: some starters may pull Spring Retry transitively, yet **check or declare `spring-retry` explicitly** when using retry interceptors directly. Dependency versions should stay consistently managed by the Spring Boot BOM.

The example uses the **Spring AMQP API with `RetryInterceptorBuilder`, `SimpleRabbitListenerContainerFactory`, and `RejectAndDontRequeueRecoverer`**. On a different Spring AMQP version, check its exact APIs, imports, and retry integration.

### 10.3. `application.yml`

```yaml
spring:
  application:
    name: message-recoverer-lab
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      type: simple
      simple:
        retry:
          enabled: false

lab:
  seed: true
```

Here `spring.rabbitmq.listener.simple.retry.enabled=false` because we **attach retry advice manually** to the listener factory. Enabling automatic property-based retry at the same time as adding a custom interceptor without understanding how configs merge can create **two stacked retry layers** where listener invocations no longer equal 3 as expected.

The publisher confirms/returns properties support producer reliability. The demo omits full send-success callbacks; in production, handle confirms/returns properly rather than treating a `convertAndSend` return as proof the broker routed the message.

### 10.4. Source Structure

```text
src/main/java/com/example/recoverer/
  RecovererLabApplication.java
  RetryTopology.java
  RetryListenerConfig.java
  DemoOrderListener.java
  DemoPublisher.java
```

All classes below share package `com.example.recoverer`.

### 10.5. Declaring Topology and DLQ

Create `RetryTopology.java`:

```java
package com.example.recoverer;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RetryTopology {

    public static final String EXCHANGE = "lab.retry.events";
    public static final String WORK_QUEUE = "lab.retry.work.q";
    public static final String WORK_KEY = "orders.process";

    public static final String DLX = "lab.retry.dlx";
    public static final String DLQ = "lab.retry.dead.q";
    public static final String DEAD_KEY = "orders.dead";

    @Bean
    DirectExchange workExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    DirectExchange deadExchange() {
        return new DirectExchange(DLX);
    }

    @Bean
    Queue workQueue() {
        return QueueBuilder.durable(WORK_QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean
    Queue deadQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding workBinding(
            @Qualifier("workQueue") Queue queue,
            @Qualifier("workExchange") DirectExchange exchange) {

        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(WORK_KEY);
    }

    @Bean
    Binding deadBinding(
            @Qualifier("deadQueue") Queue queue,
            @Qualifier("deadExchange") DirectExchange exchange) {

        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(DEAD_KEY);
    }
}
```

The work queue has a DLX and dead-letter routing key. When the recoverer throws to reject without requeue, RabbitMQ can route the message to `lab.retry.dead.q`.

**DLX is not DLQ**: `lab.retry.dlx` is the exchange, while `lab.retry.dead.q` stores the messages. A missing binding or target queue prevents error routing from working as expected.

In production, consider **RabbitMQ policies** to adjust DLX/TTL without redeclaring queues; hardcoding dead-letter arguments in `QueueBuilder` here keeps the lab self-contained.

### 10.6. Configuring Retry Advice and Recoverer

Create `RetryListenerConfig.java`:

```java
package com.example.recoverer;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.retry.interceptor.RetryOperationsInterceptor;

@Configuration
public class RetryListenerConfig {

    @Bean
    RetryOperationsInterceptor retryAdvice() {
        return RetryInterceptorBuilder.stateless()
                .maxAttempts(3)
                .backOffOptions(500, 2.0, 2_000)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build();
    }

    @Bean("rabbitListenerContainerFactory")
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            ConnectionFactory connectionFactory,
            RetryOperationsInterceptor retryAdvice) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setConcurrentConsumers(1);
        factory.setPrefetchCount(1);
        factory.setDefaultRequeueRejected(false);
        factory.setAdviceChain(retryAdvice);

        return factory;
    }
}
```

Explanation:

1. `RetryInterceptorBuilder.stateless()` builds retry advice without cross-delivery retry state.
2. `maxAttempts(3)` invokes business logic at most **3 times within one delivery** per retry conditions.
3. `backOffOptions(500, 2.0, 2_000)` throttles retry rate.
4. `recoverer(new RejectAndDontRequeueRecoverer())` is **the terminal action** when errors persist.
5. The factory is named `rabbitListenerContainerFactory` so `@RabbitListener` uses it by default.
6. `AUTO` lets the container decide ACK/reject from the callback/advice result.
7. `defaultRequeueRejected(false)` clarifies no-requeue policy for other errors; the recoverer still supplies the explicit decision.

In projects using complex Spring Boot auto-configuration, use `SimpleRabbitListenerContainerFactoryConfigurer` to inherit Boot settings when creating a custom factory. The snippet above sets required attributes directly for clarity; do not assume all `spring.rabbitmq.listener.simple.*` properties automatically apply to this custom factory.

**Never attach a second retry advice to the same factory** without clarifying ordering and attempt counts; otherwise `maxAttempts` can multiply.

### 10.7. Listener Producing Three Different Outcomes

Create `DemoOrderListener.java`:

```java
package com.example.recoverer;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class DemoOrderListener {

    private final ConcurrentMap<String, AtomicInteger> attempts =
            new ConcurrentHashMap<>();

    @RabbitListener(queues = RetryTopology.WORK_QUEUE)
    public void onOrder(Message message) {
        String jobId = new String(
                message.getBody(),
                StandardCharsets.UTF_8
        );

        int attempt = attempts
                .computeIfAbsent(jobId, ignored -> new AtomicInteger())
                .incrementAndGet();

        boolean redelivered =
                message.getMessageProperties().isRedelivered();

        System.out.printf(
                "[LISTENER] job=%s attempt=%d redelivered=%s%n",
                jobId, attempt, redelivered
        );

        if (jobId.startsWith("invalid:")) {
            throw new IllegalArgumentException(
                    "Invalid payload: " + jobId
            );
        }

        if (jobId.startsWith("transient:") && attempt == 1) {
            throw new IllegalStateException(
                    "Simulated dependency error on first attempt"
            );
        }

        System.out.println("[LISTENER] completed: " + jobId);
    }
}
```

This handler highlights each case:

| Payload | Attempt 1 | Attempt 2 | Attempt 3 | Recoverer? |
| --- | --- | --- | --- | --- |
| `ok:job-100` | Succeeds | Not called | Not called | No |
| `transient:job-101` | Transient error | Succeeds | Not called | No |
| `invalid:job-102` | Fails | Fails | Fails | **Yes** |

`attempts` is an **in-RAM illustrative counter**. It does not survive restarts, and keying by payload cannot distinguish two separate messages with identical bodies. In production, use an **event ID** and proper state/deduplication policies.

With **stateless retry**, a listener can observe `attempt=1,2,3` while `redelivered=false` on all three because they occur inside **the same broker delivery**. That clearly distinguishes retry interceptors from broker requeues.

### 10.8. Publisher Sending Three Messages

Create `DemoPublisher.java`:

```java
package com.example.recoverer;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class DemoPublisher {

    private final RabbitTemplate template;

    public DemoPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void sendSamples() {
        send("ok:job-100");
        send("transient:job-101");
        send("invalid:job-102");
    }

    private void send(String payload) {
        template.convertAndSend(
                RetryTopology.EXCHANGE,
                RetryTopology.WORK_KEY,
                payload
        );

        System.out.println("[PUBLISH] " + payload);
    }
}
```

At the producer, `RabbitTemplate` only publishes to an exchange and routing key. **The producer does not directly know whether a recoverer ran or the consumer succeeded.** To track business completion, add result events, DB state, or workflow tracking.

### 10.9. Application Entry Class

Create `RecovererLabApplication.java`:

```java
package com.example.recoverer;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class RecovererLabApplication {

    public static void main(String[] args) {
        SpringApplication.run(RecovererLabApplication.class, args);
    }

    @Bean
    ApplicationRunner publishOnStart(DemoPublisher publisher) {
        return args -> publisher.sendSamples();
    }
}
```

Run from the project directory:

```bash
./mvnw spring-boot:run
```

On Windows PowerShell:

```powershell
.\mvnw.cmd spring-boot:run
```

On startup, `ApplicationRunner` publishes the three messages. The listener handles them under the retry advice. Simulated logs:

```text
[PUBLISH] ok:job-100
[PUBLISH] transient:job-101
[PUBLISH] invalid:job-102

[LISTENER] job=ok:job-100 attempt=1 redelivered=false
[LISTENER] completed: ok:job-100

[LISTENER] job=transient:job-101 attempt=1 redelivered=false
... IllegalStateException ...
[LISTENER] job=transient:job-101 attempt=2 redelivered=false
[LISTENER] completed: transient:job-101

[LISTENER] job=invalid:job-102 attempt=1 redelivered=false
... IllegalArgumentException ...
[LISTENER] job=invalid:job-102 attempt=2 redelivered=false
... IllegalArgumentException ...
[LISTENER] job=invalid:job-102 attempt=3 redelivered=false
... RejectAndDontRequeueRecoverer -> reject without requeue ...
```

**Log ordering can vary** due to async producer/consumer execution and broker scheduling. Real observation must follow message IDs and queues, never relying on a strict console line sequence.

### 10.10. Checking Results in the RabbitMQ Management UI

Open `http://localhost:15672` and inspect both queues:

| Queue | Expected result in a clean lab |
| --- | --- |
| `lab.retry.work.q` | All three messages processed or rejected; `Ready`/`Unacked` return to 0 after completion |
| `lab.retry.dead.q` | Contains **one** `invalid:job-102` message if DLX routed successfully and nothing consumes the DLQ |

Seeing `Ready=0` alone does not prove the listener succeeded; messages could have been dead-lettered or dropped. Check **listener logs, DLQ, delivery/ACK/reject rates, and business IDs**.

**Every application restart makes the runner publish three more messages.** Re-running against the same broker without resetting data accumulates more failed messages in the DLQ. Only purge queues in disposable test environments without important data.

## 11. Replacing `RejectAndDontRequeueRecoverer` with `RepublishMessageRecoverer`

Once you understand the DLX demo, you can try **an alternative**, without enabling two recoverers simultaneously on one advice.

### 11.1. Reusing the DLX as an Error Exchange

The demo topology already has:

```text
lab.retry.dlx --(orders.dead)--> lab.retry.dead.q
```

`RepublishMessageRecoverer` can also **publish directly to this exchange** with routing key `orders.dead`. Then the failed message leaves the application as a new publish, **not via broker dead-lettering**.

Replace `retryAdvice()` with this illustrative config:

```java
@Bean
RetryOperationsInterceptor retryAdvice(RabbitTemplate rabbitTemplate) {
    return RetryInterceptorBuilder.stateless()
            .maxAttempts(3)
            .backOffOptions(500, 2.0, 2_000)
            .recoverer(new RepublishMessageRecoverer(
                    rabbitTemplate,
                    RetryTopology.DLX,
                    RetryTopology.DEAD_KEY
            ))
            .build();
}
```

In `RetryListenerConfig.java`, replace the original `retryAdvice()` bean rather than **creating a duplicate bean with the same name**. Add imports:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.retry.RepublishMessageRecoverer;
```

Differences in outcome:

- The message is **republished** to the DLX using `RabbitTemplate`.
- The recoverer usually adds headers with exception and original-routing metadata.
- If the recoverer returns normally, the `AUTO` container typically **ACKs the source delivery**.
- The error queue still receives the message, though headers like `x-death` will not necessarily match broker dead-lettering.

### 11.2. Reading Failure Metadata

`RepublishMessageRecoverer` can attach headers such as:

- `x-exception-message`: exception summary.
- `x-exception-stacktrace`: stack trace, potentially very large.
- `x-original-exchange`: source exchange.
- `x-original-routingKey`: source routing key.

Check exact header names and size limits for your Spring AMQP version. Never log raw stack traces or payloads containing sensitive data to unprotected systems.

### 11.3. When Are Confirms Needed?

If the error queue is the **sole** store for failed messages, you must ensure the republish was **genuinely accepted and routed by the broker** before treating the data as safely preserved.

Options depending on version/mechanism:

- `RepublishMessageRecovererWithConfirms` where the API exists.
- Publisher confirms/returns and dedicated error-publisher error handling.
- A quarantine/outbox store with proper transactions to guarantee recoverability.
- Integration tests covering error exchange/binding/queue topology.

**Never interpret “the republish API returned” as an atomic transaction between source ACK and error publish.** A failure window or duplicates can still occur; consumers of the error queue must also be idempotent.

## 12. Writing a Custom `MessageRecoverer`: Easier Than You Think, With Big Traps

### 12.1. A Recoverer That Only Logs and Returns

This is an anti-example:

```java
MessageRecoverer dangerous = (message, cause) -> {
    System.err.println("Retry exhausted: " + cause.getMessage());
    // Throws nothing; saves nothing anywhere.
};
```

In an `AUTO` + stateless retry pipeline, the interceptor considers recovery complete; the container may **ACK the source message**. That means the job failed yet exists in no queue or DLQ. This is **business data loss** unless logging alone is a valid terminal outcome.

Only **return normally** when you have **genuinely completed recovery** per business contract—for example, durably persisting the message into a verified quarantine store or converting the failure into an acceptable final state.

### 12.2. Reject Recoverer That Records the Reason

Example custom recoverer rejecting without requeue after structured logging:

```java
@Bean
MessageRecoverer auditedRejectRecoverer() {
    return (message, cause) -> {
        String messageId =
                message.getMessageProperties().getMessageId();

        System.err.printf(
                "[RETRY EXHAUSTED] messageId=%s type=%s%n",
                messageId,
                cause.getClass().getSimpleName()
        );

        throw new AmqpRejectAndDontRequeueException(
                "Retry exhausted; reject for DLQ",
                cause
        );
    };
}
```

Required imports:

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.retry.MessageRecoverer;
```

Pass the bean to `RetryInterceptorBuilder...recoverer(auditedRejectRecoverer)`. If swapping recoverers in the demo, ensure **only one recovery strategy is bound to the retry advice**.

**Never dump full sensitive payloads or stack traces** into logs just for debugging. Log message ID, routing key, retry count, exception type, and trace ID in line with data-security policies.

### 12.3. Custom Recoverer Routing by Error Type

In real systems, you might classify:

```text
IOException / HTTP 503:
    -> after retries exhaust, route to delayed retry/quarantine

ValidationException / invalid JSON schema:
    -> reject without requeue, broker DLX

Business rule already completed:
    -> confirm idempotent completion, exit cleanly

Unknown exception:
    -> quarantine, alert, never swallow silently
```

Note: match exact exception classes and root causes; frameworks often wrap errors in `ListenerExecutionFailedException`. Never write classification rules that just match `cause.getMessage()` substrings.

When republishing from a custom recoverer, verify destination queue delivery and failure windows before returning so the source gets ACKed safely. If rerouting fails, surface the error rather than pretending recovery succeeded.

## 13. Stateful Retry and `MessageRecoverer`: Advanced Case

With **stateless retry**, attempts usually run back-to-back within one delivery; thus the demo counts three method calls without broker redeliveries.

**Stateful retry** can be paired with transactions and scenarios needing retry state preserved across deliveries. Key traits to keep in mind:

- Spring Retry needs to **identify the message** to retain retry state; `messageId` is critical metadata.
- Missing message IDs can trigger fatal/reject behavior depending on version and configuration.
- Requeuing/rolling back between attempts gives different semantics from stateless retry.
- `MessageRecoverer` remains the terminal hook when retry advice exhausts attempts in supported flows, yet **when it runs and how the broker ACKs** depend on retry state and transaction boundaries.

Conceptual snippet:

```java
RetryOperationsInterceptor advice =
        RetryInterceptorBuilder.stateful()
                .maxAttempts(3)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build();
```

This is a **standalone illustrative snippet**; do not drop it directly into the stateless demo without evaluating metadata, transactions, and Spring AMQP version.

**Never choose stateful solely because you want “durable retry”.** Design message identification, restart scenarios, and whether retry state must live across the entire application lifecycle explicitly.

## 14. `MessageRecoverer` and Different Failure Layers

A failure can happen at several points:

```mermaid
flowchart TD
    D["Broker delivers"] --> AMQP["AMQP MessageConverter"]
    AMQP -->|"Parse error"| ERR["Listener container error handler"]
    AMQP --> OK["Valid payload"]
    OK --> A["Method argument resolver"]
    A -->|"Binding error"| ERR
    A --> BUSINESS["@RabbitListener business logic"]
    BUSINESS -->|"Exception"| RETRY["Retry advice"]
    RETRY -->|"Attempts remain"| BUSINESS
    RETRY -->|"Attempts exhausted"| REC["MessageRecoverer"]
    REC --> RESULT["ACK / reject / requeue<br/>per outcome"]
    ERR --> RESULT
```

The diagram is conceptual: depending on where advice sits in the listener adapter/container, some conversion errors may be seen by `RetryInterceptor`, while others are caught earlier by the error handler.

Never conclude “every exception passes through `MessageRecoverer`” merely because the factory has retry advice.

### Which Errors Should Normally Not Be Retried Repeatedly?

| Error type | Can retrying verbatim self-heal? | Recommendation |
| --- | --- | --- |
| Broker/channel connection failure | Possibly | Infrastructure recovery/reconnect; distinct from business retry |
| DB connection timeout | Possibly | Backoff, bounded attempts, circuit breaker |
| HTTP 503/429 | Possibly | Backoff or delay honoring upstream signals |
| Syntactically invalid JSON | Almost never | DLQ/quarantine; fix producer/schema |
| Missing required field | Almost never | Validation and contract testing |
| Unauthorized resource access | Depends on cause | Separate security/config issues before retrying |
| Permanent business rule violation | No | Business rejection outcome; avoid retry loops |
| Previously completed duplicate | No need to repeat side effect | Idempotency, intentional ACK |

## 15. Reliability When Source ACK and Error Publish Are Non-Atomic

### 15.1. What Can Go Wrong?

In a republishing pipeline:

```text
1. Consumer receives E101 from work queue
2. Retries exhaust
3. Recoverer publishes E101 to error exchange
4. Error queue receives E101
5. Container ACKs source delivery
```

Failure windows:

- **After step 3, before 4:** the error publish might be unroutable; without returns handling, it looks like success.
- **After step 4, before 5:** consumer crashes; broker redelivers E101 on the work queue and recoverer republishes again → **duplicates in the error queue**.
- **After step 5:** source is ACKed; if the error queue loses data due to missing durability, the source is gone too.
- **Confirm timeout:** publish result is uncertain; retries must tolerate the message already existing at the destination.

Hence, a recoverer strategy does not provide **exactly-once** transfer from source queue to error queue.

### 15.2. Idempotency for Both Work Queue and DLQ

Attach a unique business ID such as `eventId=E101`:

- Work queue consumers track processing by `E101`.
- If retries/republishes create duplicates, error consumers do not open duplicate tickets.
- During DLQ replay, processing code checks business state before triggering side effects.
- “Already processed” markers should rely on proper unique constraints/transactions, not just an in-RAM cache.

### 15.3. What Does an Outbox Solve?

A **transactional outbox** helps when a publisher writes DB state and emits events, keeping the outbox record in the same DB transaction as the business update.

However, an outbox **does not automatically replace** a recoverer after consumer failure. For tasks requiring guaranteed failure capture, you can build a **quarantine store** or consumer-side outbox as needed. Whatever you use, define clearly when the source is ACKed and when recovery is durable.

## 16. Monitoring Retries and Recoverers

A good dashboard separates **message deliveries** from **business-logic attempts** and **recovery outcomes**.

| Metric / log | Question to answer | Anomaly signal |
| --- | --- | --- |
| Message delivery count | How many deliveries did the broker make? | Spikes with no business progress |
| Listener attempt count | How many times was the business method called? | Rises on retries, distinct from deliveries |
| Retry exhaustion count | How many messages exhausted attempts? | Spikes after deploying a new schema |
| Recoverer outcome | Reject / republish / requeue / normal return? | Recoverer swallowing errors or requeuing continuously |
| DLQ queue depth | How many messages await investigation? | Grows without an active remediation runbook |
| Error exchange confirms/returns | Did publishes to the error queue succeed? | Unroutable messages or confirm timeouts |
| Unacked count | Are many messages stuck in listener retry/backoff? | Prefetch saturated, throughput drops |
| Business completed unique IDs | How many **distinct** jobs finished? | Flat despite climbing retry counts |
| Processing latency | How much do retries stretch delivery handling? | p99 breaches SLA |
| Log exception category | Transient vs. unrecoverable? | Broad misclassifications |

### Minimum Logging to Include

```text
timestamp | eventId | queue              | phase        | attempt | outcome
10:00:01  | E101    | lab.retry.work.q   | listener     | 1       | failure
10:00:02  | E101    | lab.retry.work.q   | listener     | 2       | success
10:00:05  | E102    | lab.retry.work.q   | listener     | 1       | failure
10:00:06  | E102    | lab.retry.work.q   | listener     | 2       | failure
10:00:07  | E102    | lab.retry.work.q   | listener     | 3       | failure
10:00:07  | E102    | lab.retry.work.q   | recoverer    | -       | reject-no-requeue
```

This is purely illustrative logging. With real payloads, avoid writing tokens, PII, payment data, or full stack traces into systems without strict access control.

### Alerts to Configure

- Sudden per-minute spikes in retry exhaustion.
- DLQ backlog exceeding thresholds.
- Unroutable or NACKed error-exchange publishes.
- High recovery rate paired with low business success rate.
- Sustained growth in consumer Unacked from backoff or slow downstream services.
- Quorum queues unexpectedly hitting `delivery-limit`.

## 17. Extended Practice

### Exercise A — How Is `maxAttempts` Counted?

Set `maxAttempts=4`; have the listener always throw an exception.

**Expected:** the listener runs at most four times in one retry cycle (initial plus three retries), then the configured recoverer is invoked. Do not assume four broker redeliveries when using stateless retry.

### Exercise B — Log-Only Recoverer

Replace the recoverer with a lambda that logs and returns in a **separate lab**. Watch the source queue empty out after retries exhaust.

**Question:** why can that be business data loss? Because the pipeline treats the message as recovered, the `AUTO` container can ACK, and no durable store holds the failed message.

### Exercise C — Republish Missing a Binding

Use `RepublishMessageRecoverer` targeting a valid exchange with a routing key matching no destination queue.

**Question:** without proper publisher returns/confirms handling, what can happen to the source message? The recoverer can return and the container ACKs even though the failed copy never entered the intended queue.

### Exercise D — Immediate Requeue After Retries Exhaust

Switch to `ImmediateRequeueMessageRecoverer` with a listener that always fails. Watch deliveries and CPU in an isolated lab, then stop the consumer.

**Question:** why does `maxAttempts=3` not stop the same message from being processed hundreds of times? Because after each retry cycle, the recoverer asks the broker to requeue and start a fresh cycle.

### Exercise E — Retry Succeeds on Second Attempt

Send `transient:job-101`. Observe two listener attempts while the broker does not necessarily record a redelivery.

**Question:** why does the second attempt not necessarily have `redelivered=true`? Because `RetryInterceptor` re-invokes the method within the same delivery.

### Exercise F — DLQ Replay and Idempotency

After fixing `invalid:job-102`, replay the message from the DLQ to the work queue in a test environment. Use a stable event ID and unique constraint to ensure business side effects do not repeat.

**Question:** if the message previously committed to the DB yet lost its ACK before entering the DLQ, what could replay cause? Duplicate side effects if the consumer lacks idempotency.

## 18. Troubleshooting

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| `MessageRecoverer` is never called | No retry advice, failure before advice, or retries not exhausted | Check listener factory, interceptor chain, and error handler |
| `maxAttempts=3` set yet listener runs more often | Stacked retry layers or multiple broker requeue cycles | Separate method attempts from broker deliveries; inspect config |
| Exception exhausts retries yet queue loops endlessly | Recoverer requests requeue, or `defaultRequeueRejected` requeues | Use bounded retry and proper reject/DLQ |
| Error logged yet message disappears | Custom recoverer returns normally and container ACKs | Only return once recovery is safely persisted |
| `RejectAndDontRequeueRecoverer` runs yet DLQ is empty | DLX undeclared, wrong routing/binding, missing permissions, or dead-lettering failed | Inspect work queue policy and full topology |
| Republish called yet error queue is empty | Bad routing, missing exchange, returns not observed | Check confirms/returns, mandatory, and error bindings |
| DLQ holds multiple copies of the same event | Crash/disconnect between republish and source ACK | Make error consumers idempotent by event ID |
| No `x-death` after `RepublishMessageRecoverer` | App republish is not broker dead-lettering | Check exception/original headers instead of expecting `x-death` |
| `redelivered=false` during first two attempts | Stateless retry re-invokes logic inside one delivery | Track attempts and broker deliveries separately |
| Stateful retry fails to recognize message | Missing/unstable message ID or broken key strategy | Design stable IDs and inspect stateful configuration |
| Producer got confirm ACK yet consumer still fails | Publisher confirm does not mean consumer finished | Monitor retries, recoverer, DLQ, and business state |
| CPU spikes with `ImmediateRequeueMessageRecoverer` | Requeue triggers continuous broker delivery cycles | Stop cleanly, switch to backoff/delayed queue, cap and alert |
| Retries hold Unacked too long | In-consumer backoff or poor prefetch/concurrency sizing | Measure throughput/latency; tune backoff and retry architecture |
| App restart changes attempt counts | Demo counts in RAM | Persist event ID and retry state durably when needed |

## 19. Production Checklist Before Using `MessageRecoverer`

1. **Which layer runs retries?** Stateless retry, stateful retry, or broker requeue? Are two layers accidentally stacked?
2. **Is `maxAttempts` counted right?** Does it include the first attempt, and how many total runs can happen across broker redeliveries?
3. **Is backoff safe?** Does it relieve struggling DBs/APIs, or merely clog the queue?
4. **How does the recoverer exit?** Throw reject, throw requeue, or return after republish? Have ACK consequences been verified?
5. **Does the DLQ truly exist?** Have DLX, routing key, binding, queue, and permissions been tested end-to-end?
6. **If using `RepublishMessageRecoverer`, is error publishing verified?** Are publisher confirms/returns or equivalent safeguards enabled?
7. **Are duplicates prevented?** Are redeliveries and republish/ACK failures guarded by event IDs/transactions?
8. **Are permanent errors classified?** Invalid JSON schemas must not retry indefinitely.
9. **Does quorum delivery limit interfere?** Check broker version, queue type, and poison-message policies.
10. **Who owns the DLQ?** Are ownership, retention, alerts, dashboards, and replay procedures established?
11. **Are logs/metrics keyed by event ID?** Separate listener attempts, broker deliveries, and recoverer invocations.
12. **Have integration tests run against a real broker?** Especially unroutable exchanges, consumer crashes, and confirm timeouts.

## 20. Summary

`MessageRecoverer` is **the final decision point of retry advice** when a listener still fails to process a message after its allotted attempts.

```text
RabbitTemplate
    -> RabbitMQ Exchange -> Queue
    -> Listener container (AUTO)
    -> Retry interceptor
        attempt 1
        attempt 2
        attempt 3
    -> MessageRecoverer

       RejectAndDontRequeueRecoverer
           -> reject without requeue -> DLX/DLQ if configured

       RepublishMessageRecoverer
           -> publish to error exchange
           -> return normally -> ACK source in AUTO
           -> must ensure error publish is genuinely safe

       ImmediateRequeueMessageRecoverer
           -> requeue at broker
           -> can start a new retry cycle and hot loop
```

Three things to remember:

- **Exhausting retries does not automatically send a message to the DLQ.** Outcome depends on the recoverer and topology.
- **A recoverer returning normally can cause the source message to be ACKed.** Ensure recovery is truly complete before returning.
- **Retry, requeue, dead-lettering, and republishing do not create end-to-end exactly-once delivery.** You still need idempotency, publisher confirms/returns, timely acknowledgements, transactions/outbox, and observability.

With **Spring AMQP**, `RabbitTemplate` handles emitting messages, `@RabbitListener` handles business logic, and retry advice plus `MessageRecoverer` define what happens **after failures**. Choose a recovery strategy matching your SLA and error recoverability instead of retrying everything forever by default.

### Official References

- [Spring AMQP Reference — Message Listener Retry](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Spring AMQP Reference — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html)
- [Spring AMQP Reference — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP Reference — Republish Message Recoverer](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Spring AMQP API — MessageRecoverer](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/retry/MessageRecoverer.html)
- [Spring AMQP API — RejectAndDontRequeueRecoverer](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/retry/RejectAndDontRequeueRecoverer.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
