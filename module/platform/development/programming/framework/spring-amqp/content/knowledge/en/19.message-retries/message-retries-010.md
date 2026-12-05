# `RepublishMessageRecovererWithConfirms` and Reliability When Forwarding Errors

A Spring AMQP listener reads an `order.created` event, invokes a business service, and hits consecutive failures. After exhausting allowed retries, the application wants to send the message to an **error queue** for investigation or later processing. An operation that looks simple:

```java
rabbitTemplate.send("orders.error.exchange", "order.failed", failedMessage);
```

carries a real risk: the send call returning **does not prove the broker received and routed the failed message successfully**. If the consumer ACKs the original right then while the copy sent to the error queue never arrived, the message can be lost from both paths.

Spring AMQP provides **`RepublishMessageRecovererWithConfirms`** to reduce this risk: once the retry policy exhausts, the recoverer **republishes** the failed message and **waits for publisher confirmation** before completing. With `ConfirmType.CORRELATED`, it also checks publisher returns to detect **unroutable** messages. However, **republish and ACKing the original message still do not form an atomic transaction**; you must design for success, failure, and uncertain outcomes.

This lesson belongs to the **Message Retries** chapter of the **SPRING_AMQP** module: learn how to build reliable asynchronous processing using `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, publisher confirms/returns, consumer ACKs, retries, dead-lettering, transactions, and monitoring. The central theme is **reliability when forwarding failed messages after retries exhaust**.

After this lesson, you will be able to:

1. Distinguish broker dead-lettering from application-driven republishing of failed messages.
2. Explain the roles of `MessageRecoverer`, stateless retry interceptors, and `RepublishMessageRecovererWithConfirms`.
3. Distinguish `SIMPLE` vs. `CORRELATED` confirms, publisher ACK/NACK, publisher returns, and timeouts.
4. Predict what happens to the **original delivery** when republishing with or without confirms.
5. Build a Spring Boot demo forwarding failed messages to an error queue with publisher confirms and a fallback queue.
6. Recognize **failure windows** that can cause message loss or duplicates.
7. Design observability, idempotency, outboxes, bounded retries, and controlled replay workflows.

## 1. Three Phases: Processing, Retrying, Recovering

A consumption pipeline typically has three phases:

1. **Receive:** RabbitMQ delivers the message via queue/consumer to the listener container.
2. **Retry:** handler throws an exception; the interceptor retries per policy, optionally waiting for backoff.
3. **Recovery:** after retries exhaust, the recoverer picks the terminal action — reject for broker dead-lettering, log/discard, requeue, or republish to an error flow.

```mermaid
flowchart LR
    P["Order Producer<br/>RabbitTemplate"] -->|"order.created"| X{"orders.events"}
    X --> Q[("orders.input.q")]
    Q --> L["@RabbitListener<br/>business handler"]
    L -->|"Fails"| R{"Retry interceptor<br/>bounded attempts"}
    R -->|"Attempts left"| L
    R -->|"Exhausted"| C["RepublishMessageRecovererWithConfirms"]
    C -->|"Publish + wait confirm"| E{"orders.errors.exchange"}
    E -->|"order.failed"| EQ[("orders.errors.q")]
    C -. "completed normally" .-> ACK["Container ACK<br/>original delivery"]
```

The dashed line shows behavior **when the recoverer finishes normally and the listener container uses a matching acknowledge mode**. It does not mean the broker moves the original to a DLQ: here **the application executes a brand-new publish**.

### 1.1. Why Not Just Call `RepublishMessageRecoverer`?

Spring AMQP has long offered `RepublishMessageRecoverer` to forward failed messages to a designated exchange, usually attaching exception metadata. It helps preserve failed messages for analysis.

However, the standard variant does not necessarily wait for publisher confirm outcomes before returning. Once the recoverer returns normally, the listener container can treat the original delivery as handled and ACK it. If the error publish has not yet been confirmed by the broker, that leaves a reliability gap.

**`RepublishMessageRecovererWithConfirms`** is a subclass adding a step to **await confirms/returns** before considering recovery complete. It was introduced in Spring AMQP **2.3.3**; the APIs in this lesson use current Spring AMQP 4.x syntax.

### 1.2. Different Post-Retry Terminal Strategies

| Recoverer / approach | Action after retries exhaust | Characteristics |
|---|---|---|
| Default recoverer of standard retry configs | May log and swallow the error by default | Does not mean “send message to DLQ” by default |
| `RejectAndDontRequeueRecoverer` | Requests reject without requeue | Broker can dead-letter **the original message** when the queue has a DLX |
| `ImmediateRequeueMessageRecoverer` | Requests immediate requeue | Can cause tight redelivery loops if the error persists |
| `RepublishMessageRecoverer` | Actively publishes the failed message to an exchange/routing key | Does not force waiting for broker confirm on the republish |
| **`RepublishMessageRecovererWithConfirms`** | Republishes **and awaits publisher confirm**; with `CORRELATED`, can detect returns | Reduces premature ACK of the original, yet does not eliminate all failure windows |

No single choice turns consuming, publishing, and database writes into an **exactly-once transaction**.

## 2. How Does Republishing Differ from Broker Dead-Lettering?

Both mechanisms can put messages into failure queues, yet the actor executing the move differs.

| Aspect | **Broker DLX / dead-letter** | **Application republish recoverer** |
|---|---|---|
| Who routes the failed message? | RabbitMQ upon dead-letter condition | Spring AMQP code using `RabbitTemplate` |
| Trigger condition | Reject/NACK without requeue, TTL, overflow, matching delivery limit | Retry interceptor invokes recoverer after attempts exhaust |
| Separate client-side publish? | No client republish | **Yes** |
| Java exception details | Broker has no native knowledge of Java stack traces | Recoverer can attach exception headers |
| Transfer confirmation | Governed by dead-letter mechanics and queue type/broker config | Can await publisher confirms/returns via recoverer with confirms |
| Original message state | Removed from source queue per broker conditions | Container settles ACK/NACK after recoverer result |
| Failure risk | Missing DLX binding, unavailable target; guarantees vary by queue type | Failed republish, confirm timeout, original ACK unsent or lost |

**Crucial point:** when `RepublishMessageRecovererWithConfirms` republishes **successfully** and returns normally, the `AUTO` container usually ACKs **the original message**. RabbitMQ **does not also dead-letter the original message** simply because the source queue declares a DLX.

A DLX on the source queue can still serve as a **fallback route** if the recoverer **throws an exception** and the container rejects the original without requeue—but that is a separate branch, not part of the same republish action.

```mermaid
flowchart TD
    O[("Source queue<br/>original delivery")] --> L["Retry + Recoverer"]
    L -->|"Republish ACK + route OK"| ERR[("Error queue<br/>new copy")]
    L -->|"Normal return"| AC["Container ACKs original"]
    L -->|"Republish NACK / return / timeout"| EX["Recoverer throws exception"]
    EX -->|"Container rejects original<br/>requeue=false, with DLX"| FALL[("Fallback DLQ<br/>broker dead-letter")]
    EX -->|"No DLX / broker error"| U["Needs investigation;<br/>risk of loss or requeue"]
```

The diagram assumes the listener container is in **`AUTO`** mode and failure handling when the recoverer fails is configured as in the example below. With `MANUAL`, transactions, or other policies, outcomes must be verified against that configuration's contract.

## 3. Publisher Confirms and Returns: Two Separate Questions

For the failed-message republish, you must answer both simultaneously:

1. **Did the broker confirm the publish?** → Publisher confirm ACK/NACK.
2. **Does the message reach a destination queue or bounce back?** → Publisher return when `mandatory=true` and returns are enabled.

An existing exchange with **no matching binding** can still emit a publisher confirm **ACK** because the broker processed the publish, while returning the message with `replyText=NO_ROUTE`. If you only check ACK, the message may **never enter the error queue**.

### 3.1. Key Outcomes

| Publish to error exchange | Confirm | Return | How recovery should interpret it |
|---|---|---|---|
| Exchange has valid binding, broker accepts | ACK | None | Reasonable basis to treat republish as broker-confirmed per queue/exchange semantics |
| Exchange exists, routing key misses, `mandatory` enabled | May ACK | **Yes, typically `NO_ROUTE`** | Must **not** be treated as successfully moved to error queue |
| Broker NACKs the publish | **NACK** | Likely none | Recoverer must report failure |
| No confirm within deadline | **Uncertain** | May not have arrived | Broker may already have received it; do not assume definitely unpublished |
| Exchange does not exist | Channel error / negative outcome depending on timing | Not a typical `NO_ROUTE` | Configuration/topology error needing investigation |
| Confirm ACK yet error consumer later fails | ACK | None | Publisher confirm does not guarantee the error queue handler finished |

### 3.2. `CORRELATED` vs. `SIMPLE`

`RepublishMessageRecovererWithConfirms` supports both confirm types:

| `ConfirmType` | How the recoverer checks | Strength | Limitation |
|---|---|---|---|
| **`CORRELATED`** | Attaches correlation data to the republish, awaits confirm; detects returns if configured properly | Knows ACK/NACK and can detect unroutable messages | Does not guarantee consumer processing; timeouts stay ambiguous |
| **`SIMPLE`** | Calls `waitForConfirmsOrDie()` on the channel | Simple channel-level confirm wait | Does not replicate `CORRELATED`'s publisher-return correlation |
| No confirms | Does not wait for broker confirmation | Simpler config | Easily treats recovery as successful too early |

When the goal is **delivering errors to a specific queue**, `CORRELATED` plus `mandatory=true` and publisher returns is usually the choice to evaluate because it detects **unroutable** publishes.

### 3.3. Notable Exceptions

Per Spring AMQP:

- `AmqpNackReceivedException`: broker sent a negative acknowledgement for the republish in correlated mode.
- `AmqpMessageReturnedException`: message was returned by the broker because it was unroutable under publisher-return conditions.
- Confirm timeout or connection/channel errors: recoverer cannot conclude success and throws a corresponding exception.

Never catch all exceptions, log, and **return normally**, because the container can treat the original message as successfully recovered and ACK it.

### 3.4. What Does `setConfirmTimeout` Do?

The recoverer exposes:

```java
recoverer.setConfirmTimeout(10_000L);
```

The unit is **milliseconds**, and the API default is **10 seconds**. This deadline bounds how long the recoverer waits for confirmation results; it is **not** a message TTL, does not cap business handler runtime, and does not guarantee the broker never received the publish if the wait expires.

If 10 seconds elapses, the accurate conclusion is **“no definitive confirmation within 10 seconds”**, not “the error message definitely never reached the broker”.

## 4. Execution Order and Where the Original Message Gets ACKed

Consider an `AUTO` consumer with a retry interceptor:

```mermaid
sequenceDiagram
    participant Q as Source queue
    participant L as Listener container
    participant R as Retry interceptor
    participant H as Business handler
    participant C as Recoverer with confirms
    participant E as Error exchange / queue
    Q->>L: Deliver(original, tag=5)
    L->>R: Invoke listener
    loop Handler fails, retry budget remains
        R->>H: Process message
        H-->>R: Exception
    end
    R->>C: Retries exhausted -> recover(original, exception)
    C->>E: Republish error copy
    E-->>C: Publisher confirm ACK / return?
    alt ACK and no return
        C-->>R: Recovery complete
        R-->>L: Execution finishes normally
        L-->>Q: ACK original
    else NACK, return, timeout, exception
        C-->>R: Recovery failed (throw)
        R-->>L: Exception
        L-->>Q: Follow error handling/requeue/DLX
    end
```

**This is the genuine extra reliability of the `WithConfirms` class:** instead of stopping at “publish was called”, it waits for a proper broker response before letting the container settle the original delivery.

Even so, two steps remain separate:

1. Broker confirms publishing **the error copy**.
2. Consumer/container ACKs **the original delivery**.

If the process dies **between those two steps**, the error copy may already sit in the error queue while the original remains unACKed and gets redelivered after reconnect. The result can be **two error copies of the same event**.

### 4.1. Realistic Guarantees

You can expect:

- Reduced risk of **ACKing the original before knowing the republish failed**.
- Detection of NACKs, returns, or timeouts, giving the container a chance to handle the original per policy.
- Preservation of failure metadata and original source info on the republished message.
- Observability of error forwarding via publisher confirms/returns.

**You cannot expect:**

- An atomic transaction between source queue and error queue from confirms alone.
- Exactly-once transfer or exactly-once business processing.
- Broker confirms replacing error-worker consumer ACKs.
- Network drops or timeouts to tell you definitively whether the broker received the message.
- A non-durable error queue to become durable just because publisher ACK is enabled.

### 4.2. Failure-Window Matrix

| When failure occurs | Possible consequence | Mitigation |
|---|---|---|
| Before republish | Original stays unacked or handled per container error policy | Controlled requeue/recovery fallback |
| Mid-publish, before confirm | Unknown whether broker received the error copy | Timeout + exception, stable ID, idempotency |
| Broker NACK | Republish was not confirmed successfully | Do not treat recovery as completed |
| Broker returns `NO_ROUTE` | No destination queue under return rules | Mandatory/returns, fix binding and alert |
| Error queue has copy yet original unACKed | Possible **two copies** after original redelivery | Deduplicate by event ID / recovery key |
| Original ACKed, error queue later loses data due to durability config | Failure data not preserved as expected | Durable queues, persistent messages, publisher confirms, HA policies |
| Container ignores recoverer exception | Original may be ACKed/dropped on the wrong branch | Never swallow exceptions; test failure paths |
| Fallback DLX is also misrouted | Original message can lose its trail | Separate fallback, test topology, and alert |

## 5. Choosing Stateless Retry or Stateful Retry?

Spring AMQP provides retry interceptors; the recoverer runs when the retry policy exhausts.

**Stateless retry** retries within the same listener invocation, convenient when runs are independent and **no outer transaction must roll back on every retry**.

**Stateful retry** retains retry state across deliveries and fits better in some outer-transaction scenarios, yet requires stable message identification (usually `messageId`). If `messageId` is missing or mapped poorly, stateful policy may behave unexpectedly.

| Criterion | Stateless retry | Stateful retry |
|---|---|---|
| Simplicity | Easy for labs; each delivery executes in one scope | Requires message identity and retry state lifecycle |
| Outer transaction around handler | Unsuitable if the outer transaction must roll back every time | Often more suitable |
| Backoff | Configurable | Configurable |
| Recoverer on exhaustion | Yes | Yes |
| Prevents duplicate processing after reconnect | **No** | **Does not replace idempotency** |
| Republish-then-lost-ACK window | Still exists | Still exists |

In this lab, we pick **stateless retry** to focus on the recoverer's publisher confirms. When moving to production with database transactions, evaluate stateful retry, idempotency, and transaction boundaries instead of copying settings blindly.

### 5.1. `maxRetries` vs. `maxAttempts` Across API Generations

In Spring AMQP 4.2 using Spring Framework 7 retry abstractions, the builder uses:

```java
RetryInterceptorBuilder.stateless()
        .maxRetries(2)
        .backOffOptions(500, 2.0, 2_000)
        .recoverer(recoverer)
        .build();
```

`maxRetries(2)` sets at most two retries **after the initial attempt**, meaning at most **three handler invocations** when all fail. Older Spring AMQP docs/versions had `maxAttempts(3)`—which counted the initial attempt too. **Pick the exact API matching the version you compile against**, rather than mechanically renaming calls.

Backoff `500, 2.0, 2000` means an initial wait around 500 ms, doubling up to 2,000 ms. That is local retry and can hold consumer threads while waiting; if a dependency fails for minutes, consider a circuit breaker or broker retry queue/schedule.

## 6. Spring Boot Example: Republishing to an Error Queue with `CORRELATED` Confirms

This lab demonstrates the full chain:

- Producer uses `RabbitTemplate` to send string messages to a direct exchange.
- Main queue delivers to `@RabbitListener`.
- Listener intentionally throws errors for event IDs starting with `fail-`.
- Retry interceptor runs bounded retries.
- `RepublishMessageRecovererWithConfirms` forwards failures to the error exchange and **awaits confirm**.
- Error queue holds messages for inspection.
- Main queue has a **separate broker DLX fallback** to observe the path when the recoverer cannot republish.

### 6.1. Preparing RabbitMQ

With Docker on a lab machine:

```bash
docker run -d --rm --name rabbitmq-republish-lab -p 5672:5672 -p 15672:15672 -e RABBITMQ_DEFAULT_USER=demo -e RABBITMQ_DEFAULT_PASS=demo-local-only rabbitmq:4-management
```

Ports and login:

- RabbitMQ AMQP: `localhost:5672`.
- Management UI: `http://localhost:15672`.
- Lab username/password: `demo` / `demo-local-only`.

This is a single-node demo setup, not HA. Never use demo credentials or expose wide-open management ports in production.

### 6.2. Choosing Matching Dependencies

With **Spring Boot 4.2.x + Spring AMQP 4.2.x + RabbitMQ AMQP 0-9-1**, use:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-rabbitmq'
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
```

With **Spring Boot 3.x or 4.0–4.1**, the RabbitMQ AMQP 0-9-1 starter was typically named `spring-boot-starter-amqp`. In Boot 4.2, that name targets AMQP 1.0 integration; to use RabbitMQ AMQP 0-9-1's `RabbitTemplate`, select `spring-boot-starter-rabbitmq`.

**Retry version note:** Spring AMQP 4.x uses Spring Framework 7 retry abstractions for certain interceptors; the example below uses `org.springframework.amqp.rabbit.config.StatelessRetryOperationsInterceptor` from Spring AMQP 4.2. In Spring AMQP 3.x, interceptor types and Spring Retry builders/dependencies differ. Never mix imports from both generations.

### 6.3. `application.yml`

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: demo
    password: demo-local-only

    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true

    listener:
      type: simple
      simple:
        concurrency: 1
        max-concurrency: 1
        prefetch: 5
        acknowledge-mode: auto
```

Three settings work together in this lab:

- `publisher-confirm-type: correlated`: enables correlated publisher confirmations on the connection factory.
- `publisher-returns: true`: receives messages returned by the broker via publisher returns.
- `template.mandatory: true`: requests returns when the exchange exists yet no route matches; omitting it can result in **ACK while the message never reaches the error queue** and the recoverer never notices.

**Note:** if you declare a custom `RabbitTemplate` replacing Boot's auto-configured bean, ensure the template **actually used by the recoverer** also has `mandatory=true` and a connection factory supporting correlated confirms/returns. Setting properties on a different template bean is not enough.

### 6.4. Declaring Topology: Three Explicit Paths

Create `RetryRoutes.java` in a package scanned by Spring Boot:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RetryRoutes {

    public static final String MAIN_EXCHANGE = "retry.orders.events";
    public static final String MAIN_QUEUE = "retry.orders.input.q";
    public static final String MAIN_KEY = "order.created";

    public static final String ERROR_EXCHANGE = "retry.orders.error.exchange";
    public static final String ERROR_QUEUE = "retry.orders.error.q";
    public static final String ERROR_KEY = "order.failed";

    // Used when application republish fails to complete.
    public static final String FALLBACK_DLX = "retry.orders.fallback.dlx";
    public static final String FALLBACK_QUEUE = "retry.orders.fallback.q";
    public static final String FALLBACK_KEY = "recoverer.failed";

    @Bean
    DirectExchange mainExchange() {
        return new DirectExchange(MAIN_EXCHANGE, true, false);
    }

    @Bean
    DirectExchange errorExchange() {
        return new DirectExchange(ERROR_EXCHANGE, true, false);
    }

    @Bean
    DirectExchange fallbackExchange() {
        return new DirectExchange(FALLBACK_DLX, true, false);
    }

    @Bean
    Queue mainQueue() {
        return QueueBuilder.durable(MAIN_QUEUE)
                .deadLetterExchange(FALLBACK_DLX)
                .deadLetterRoutingKey(FALLBACK_KEY)
                .build();
    }

    @Bean
    Queue errorQueue() {
        return QueueBuilder.durable(ERROR_QUEUE).build();
    }

    @Bean
    Queue fallbackQueue() {
        return QueueBuilder.durable(FALLBACK_QUEUE).build();
    }

    @Bean
    Binding mainBinding(
            @Qualifier("mainQueue") Queue queue,
            @Qualifier("mainExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with(MAIN_KEY);
    }

    @Bean
    Binding errorBinding(
            @Qualifier("errorQueue") Queue queue,
            @Qualifier("errorExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with(ERROR_KEY);
    }

    @Bean
    Binding fallbackBinding(
            @Qualifier("fallbackQueue") Queue queue,
            @Qualifier("fallbackExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with(FALLBACK_KEY);
    }
}
```

Topology diagram:

```mermaid
flowchart LR
    P["RabbitTemplate<br/>producer"] -->|"order.created"| M{"retry.orders.events"}
    M --> Q[("retry.orders.input.q")]
    Q --> L["@RabbitListener<br/>retry interceptor"]
    L -->|"recoverer republishes<br/>after retries exhausted"| E{"retry.orders.error.exchange"}
    E -->|"order.failed"| EQ[("retry.orders.error.q")]
    Q -. "Container rejects original<br/>and broker DLX fallback" .-> D{"retry.orders.fallback.dlx"}
    D -. "recoverer.failed" .-> FQ[("retry.orders.fallback.q")]
```

**Distinguish error queue from fallback queue:** the error queue receives the application's republished copy with exception metadata; the fallback queue only receives the original via broker DLX if the container rejects without requeue and the broker/route works. On success, the original is ACKed and **never** dead-lettered to fallback.

In production, to adjust DLX without redeclaring queues with different `x-arguments`, consider RabbitMQ policies where supported.

### 6.5. Configuring the Recoverer and Retry Interceptor

Create `ErrorRecoveryConfiguration.java`:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.config.StatelessRetryOperationsInterceptor;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.retry.RepublishMessageRecovererWithConfirms;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ErrorRecoveryConfiguration {

    @Bean
    RepublishMessageRecovererWithConfirms errorRecoverer(
            RabbitTemplate rabbitTemplate) {

        var recoverer = new RepublishMessageRecovererWithConfirms(
                rabbitTemplate,
                RetryRoutes.ERROR_EXCHANGE,
                RetryRoutes.ERROR_KEY,
                CachingConnectionFactory.ConfirmType.CORRELATED);

        // Only bounds how long to wait for confirm result.
        recoverer.setConfirmTimeout(10_000L);
        return recoverer;
    }

    @Bean
    StatelessRetryOperationsInterceptor retryAdvice(
            RepublishMessageRecovererWithConfirms errorRecoverer) {

        return RetryInterceptorBuilder.stateless()
                .maxRetries(2)
                .backOffOptions(500, 2.0, 2_000)
                .recoverer(errorRecoverer)
                .build();
    }

    @Bean
    SimpleRabbitListenerContainerFactory retryListenerFactory(
            ConnectionFactory connectionFactory,
            StatelessRetryOperationsInterceptor retryAdvice) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setPrefetchCount(5);
        factory.setConcurrentConsumers(1);

        factory.setAdviceChain(retryAdvice);

        // Demo only: recoverer fails -> exception escapes to container;
        // reject original so broker can use fallback DLX.
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

**Four key decisions explained:**

1. `RepublishMessageRecovererWithConfirms` uses the `RabbitTemplate` configured with correlated confirms and returns.
2. `maxRetries(2)` caps handler retries; once still failing, `recoverer(...)` runs. Do not write a custom `while(true)` retry loop.
3. `setAdviceChain(retryAdvice)` attaches the interceptor to the **listener container factory**. Never create an interceptor bean alone expecting every listener to pick it up automatically.
4. `setDefaultRequeueRejected(false)` illustrates **broker DLX fallback when the recoverer throws**. It also affects other exceptions escaping to the container; production must classify errors and design explicitly rather than copying this flag unconditionally.

**Important note on ACK mode:** the example uses `AUTO`. When the recoverer returns normally, the container ACKs the original. If switching to `MANUAL`, build and thoroughly test your own ACK mechanism; there is no guarantee the recoverer auto-ACKs deliveries in a `MANUAL` handler.

### 6.6. Listener Intentionally Failing on `fail-*` Event IDs

Create `RetryOrderListener.java`:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RetryOrderListener {

    @RabbitListener(
            id = "retryOrdersListener",
            queues = RetryRoutes.MAIN_QUEUE,
            containerFactory = "retryListenerFactory")
    public void handle(String eventId) {

        System.out.println("HANDLER_ATTEMPT eventId=" + eventId);

        if (eventId.startsWith("fail-")) {
            throw new IllegalStateException(
                    "Simulated downstream failure: " + eventId);
        }

        System.out.println("HANDLER_SUCCESS eventId=" + eventId);
    }
}
```

In the lab, `fail-100` fails all attempts and reaches the recoverer. `evt-101` succeeds without invoking the recoverer.

In real code, the listener should invoke a transactional/idempotent service and classify transient vs. permanent failures. Always throwing `IllegalStateException` here simply simulates an observable poison message.

### 6.7. Producer and HTTP Endpoint

Create `RetryDemoPublisher.java`:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class RetryDemoPublisher {
    private final RabbitTemplate rabbitTemplate;

    public RetryDemoPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void send(String eventId) {
        rabbitTemplate.convertAndSend(
                RetryRoutes.MAIN_EXCHANGE,
                RetryRoutes.MAIN_KEY,
                eventId);
    }
}
```

Create `RetryDemoController.java`:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class RetryDemoController {
    private final RetryDemoPublisher publisher;

    public RetryDemoController(RetryDemoPublisher publisher) {
        this.publisher = publisher;
    }

    @PostMapping("/lab/retry/{eventId}")
    public ResponseEntity<Void> publish(
            @PathVariable String eventId) {
        publisher.send(eventId);
        return ResponseEntity.accepted().build();
    }
}
```

Place these classes in a package scanned by `@SpringBootApplication`, then start the broker and Spring Boot application.

### 6.8. Sending Two Messages to Compare

```bash
curl -X POST http://localhost:8080/lab/retry/evt-101

curl -X POST http://localhost:8080/lab/retry/fail-100
```

Expected outcomes:

| Event | Handler | Retry | Final outcome if broker/topology healthy |
|---|---|---|---|
| `evt-101` | Succeeds | No retry needed | Container ACKs original; no error copy |
| `fail-100` | Always throws | Bounded retries | Recoverer republishes to `retry.orders.error.q`, awaits correlated confirm, then container ACKs original |
| Error exchange exists, binding missing | Handler fails as above | Retries exhausted | Publisher return; recoverer throws; container failure/fallback branch can trigger |
| Broker cannot confirm republish | Handler fails as above | Retries exhausted | Timeout/NACK/connection exception; recovery is NOT treated as complete |

HTTP 202 in the demo **only means the endpoint called the send API** without awaiting the initial send's publisher confirm. It does not prove the listener finished retrying or the error queue received a message.

### 6.9. Observing in the Management UI

Open `http://localhost:15672` and inspect:

- `retry.orders.input.q`: ready/unacknowledged after processing.
- `retry.orders.error.q`: body of the failed event and message properties/headers attached by the recoverer.
- `retry.orders.fallback.q`: normally empty on the primary path.
- Exchanges/bindings: confirm ACKs only make sense within accurate topology context.
- App logs: `HANDLER_ATTEMPT` counts, exceptions, recoverer status, and any confirm/return errors.

Never try to use log line numbers as delivery identifiers. Retries within one invocation and redeliveries after reconnect are distinct mechanisms that can produce multiple logs for the same event ID.

## 7. Exception Metadata on Republished Messages

`RepublishMessageRecoverer` and the `WithConfirms` subclass can attach headers describing the failure and original publication source. Useful headers to watch include:

| Information | Purpose |
|---|---|
| Exception message header | Explains why the handler failed |
| Exception type / stack trace header when enabled | Aids debugging Java errors without re-running |
| `x-original-exchange` | Traces the exchange the message came from |
| Original routing key header | Shows the routing key before republish |
| Message ID / business `eventId` | Identifies the same event across attempts |
| Custom headers / `schemaVersion` | Classifies whether to fix, replay, or quarantine |

Spring AMQP 4.2 docs note: **stack traces are no longer included by default** due to message size and sensitive data. When truly needed, you can enable `includeStackTrace(true)` on the recoverer **where supported by your version's API**; evaluate frame size limits and security policies.

Across versions, **header names and contents can change**; avoid writing error-queue consumers that blindly hardcode header string literals instead of using constants/APIs matching your Spring AMQP version.

### 7.1. Exception Metadata Must Not Contain Secrets

Stack traces, SQL, URLs, or payloads can contain PII or tokens. When placing exception info in headers:

- Avoid logging full stack traces on every message.
- Never put raw access tokens, passwords, or connection URLs into exception messages.
- Enforce broker/client frame and header size limits.
- Configure queue retention, access control, and auditing on error/quarantine areas.
- Keep event IDs and concise error codes for rapid triage.

**Headers do not replace a business event ID.** To replay an event, you must know which business action the original belonged to and whether it already succeeded earlier.

### 7.2. Persistence and Republished Messages

When a consumer receives a message, the broker maps delivery mode into Spring's received delivery mode property. Recoverers have mechanisms to set delivery mode on republished messages if unset; the typical default in `MessageProperties` is **PERSISTENT**.

However:

- A `PERSISTENT` message does not make a **non-durable queue** durable.
- A durable queue is not enough if messages are sent with non-persistent delivery mode.
- Confirms indicate the broker processed the publish per destination semantics; they do not replace backups, HA, disks, and storage policies.
- When using quorum queues, evaluate quorum availability and quorum-specific dead-letter semantics.

For critical failed data, use durable error queues and matching retention/replication policies.

## 8. Testing Error Paths Without Conflating Scenarios

The goal is to **verify each signal individually**, not merely check “is there a message in a queue?”.

### 8.1. Recovery Happy Path

1. Main exchange/queue have valid bindings.
2. Error exchange/queue have a valid binding for `order.failed`.
3. Send `fail-200`.
4. Handler fails; interceptor retries within budget.
5. Recoverer republishes and awaits confirm.
6. Error queue holds the message; original was ACKed by the container.

This test is essential before deployment. Inspect source queue, error queue, error headers, and confirm logs where available.

### 8.2. Testing `NO_ROUTE`: Deleting the Error Queue Binding

**Only in an isolated lab broker**, delete the binding from `retry.orders.error.exchange` to `retry.orders.error.q`, while **keeping the exchange itself**. Then send `fail-201`.

With correlated returns and `mandatory`, the error republish can be returned by the broker with `NO_ROUTE` even alongside a publisher confirm ACK. The recoverer detects the return and throws `AmqpMessageReturnedException`; this is a recovery **failure**, not success.

If the listener container configures reject without requeue and the source queue has a fallback DLX, the original **can** be moved by the broker to `retry.orders.fallback.q`. Always verify empirically: broker/channel drops or broken fallback bindings can change the result.

### 8.3. Testing Publisher NACK

Publisher NACK is hard to trigger deterministically merely by altering routing keys; `NO_ROUTE` normally triggers a publisher return **with ACK**, not NACK. Use a test setup with a controllable broker/proxy or mock the recoverer when verifying the `AmqpNackReceivedException` branch.

Never assume “a missing binding produces a NACK” and write retry logic catching only NACKs.

### 8.4. Testing Confirm Timeout / `UNKNOWN` Outcome

In lab/staging, simulate network loss or broker stalls right after the recoverer begins publishing; observe the timeout per `setConfirmTimeout(...)` and the container's exception-handling branch.

Never assume a timeout means **no republish happened**: the broker may have received the message while the confirm was lost before reaching the consumer process. Upon reconnect, the original may redeliver and emit a second failed copy.

### 8.5. Testing Crash After Confirm Before Original ACK

This is a critical non-atomicity window. Simulate it in an integration test by stopping the consumer/container right after recovery is confirmed by the broker yet before the original ACK is recorded by the broker.

Expected outcome can be:

- Error queue already holds `fail-202`.
- Original remained unACKed and redelivers after reconnect.
- It fails again, and the recoverer republishes another `fail-202`.
- Error queue holds two copies for the same event ID.

**This test proves the need for idempotency**, not a flaw in confirms.

## 9. Why Is a Recoverer Returning Normally Such a Strong Signal?

In an `AUTO` listener container, settlement usually hinges on whether the listener/retry advice exits normally or throws an exception.

- Recoverer **returns normally**: retry interceptor considers recovery done; container can ACK the original.
- Recoverer **throws an exception**: error bubbles to the container, triggering retry/error handling/requeue/reject for the original delivery per configuration.
- Errors before the handler runs (conversion/argument resolution) may go to the container error handler via another branch; never assume every error passes through retry advice.

**Never turn a recoverer into “best-effort” code that catches all exceptions and returns**:

```java
// Anti-example: can cause the container to ACK the original even though publishing failed.
try {
    rabbitTemplate.send(ERROR_EXCHANGE, ERROR_KEY, message);
} catch (Exception publishError) {
    log.error("Failed to republish", publishError);
    // Swallowing error -> container may treat as recovered.
}
```

When writing a custom recoverer, define strict return/throw conditions and how the original settles. `RepublishMessageRecovererWithConfirms` handles waiting for confirmation so you do not misimplement this critical step yourself.

### 9.1. Original ACK Also Depends on Container Mode

| Container mode | After recoverer returns normally |
|---|---|
| `AUTO` | Container normally ACKs original under success semantics |
| `MANUAL` | Handler or supported mechanism must ensure ACK/NACK; do not copy `AUTO` expecting the recoverer to confirm ACKs automatically |
| `NONE` | Broker does not wait for consumer ACK; unsuitable for protecting the original when republish fails |

Thus, when a recoverer must **protect error forwarding**, the example defaults to `AUTO` to leverage the “recoverer confirms → container ACKs original” sequence. With `MANUAL`, design and thoroughly test channel/`deliveryTag` ownership, double-ACK risks, and cases where the handler is never invoked.

### 9.2. NACK/Requeue After Recoverer Failure Is a Business Decision

If republishing fails, there are several ways to keep the original:

1. **Requeue** the original and retry after infrastructure recovers. Needs backoff/limits to avoid hot redelivery.
2. **Reject without requeue + broker DLX fallback**. Useful when fallback topology is strictly independent of the broken republish path and the broker can still dead-letter.
3. **Stop/pause the listener** and intervene operationally so the original is not blindly churned; evaluate unacked counts and shutdown behavior.
4. **Persist state to a durable store** before ACKing under your own architecture (outbox/inbox), then forward errors from another worker.

The example uses option 2 for observation; **do not assume it suits every production outage**. If the recoverer failed because the entire broker became unavailable, the fallback DLX on that same broker may not work at that moment either.

## 10. Controlling Duplicates and Idempotency When Forwarding Errors

Suppose the original carries `eventId=evt-300`. After retries exhaust:

```text
Delivery 1:
  republish(evt-300) -> broker ACK
  process crashes before ACKing original

Delivery 2 (redelivery of original):
  republish(evt-300) -> broker ACK
  container ACKs original successfully

Error queue may hold:
  error-copy-1 of evt-300
  error-copy-2 of evt-300
```

**What you must not do:** use `deliveryTag` or confirm callback sequence numbers to deduplicate failed copies. Delivery tags change across channels/redeliveries, and publisher confirm correlation applies per publish attempt.

### 10.1. Two Types of IDs

| ID | Meaning | During error forwarding / retry |
|---|---|---|
| `eventId` | Business identity of an event | **Keep stable** |
| `publishAttemptId` | Identity of one publish/recovery attempt | Can be generated fresh each time |
| `messageId` | AMQP property set by producer per contract | Should stay stable or be mapped clearly |
| `deliveryTag` | Delivery ID on consumer channel | Never use for cross-redelivery deduplication |
| `CorrelationData.id` | Links publisher confirm to an attempt | Distinct from `eventId` when retries happen |

In the error queue, attach `eventId`, error category, and a logical recovery ID so operators recognize two error copies belong to the same event. When replaying, use an **idempotent consumer** so business side effects do not repeat.

### 10.2. A Deduplication Pattern

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(128) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
```

Inside the business handler:

```text
BEGIN DB TRANSACTION
  INSERT processed_events(event_id) with unique constraint

  if already processed:
      skip duplicate side effects
  if new:
      apply business logic + update state
COMMIT

Handler returns normally -> container ACKs
```

Use transactions for the processed marker and business updates; never rely on an in-RAM `HashSet`. For error/quarantine queues, replay workers also need unique state tracking or an explicit duplicate policy.

### 10.3. How Does Transactional Outbox Help?

If Order Service writes an order and emits an event:

- Persist the business record + outbox event in **one database transaction**.
- A worker publishes from the outbox, tracks confirms/returns, and retries uncertain outcomes.
- Consumers handle events idempotently.
- When consumers fail after bounded retries, the recoverer forwards messages to the error queue with confirms.

Outbox prevents **DB commit with no event published**. Recoverer with confirms prevents **original ACK before error-forwarding results are known**. The two mechanisms cover **different failure windows** and do not add up to automatic exactly-once delivery.

## 11. Transactions, Confirms, and Data Durability

### 11.1. A Publisher Confirm Is Not a Transaction

A publisher confirm is the broker's signal about **a single publish**, not a two-phase transaction spanning:

- The unacked message in the source queue.
- The newly published message in the error queue.
- The handler's database.
- External APIs or email services.

Even when both source and error queues live on the same broker, forwarding via client publish followed by original ACK remains **two logical actions**. To get a different commit boundary, evaluate RabbitMQ channel transactions and Spring AMQP transaction semantics; never assume a republish shares a transaction with the consumer merely because they share a `ConnectionFactory`.

### 11.2. Durable Does Not Mean “Never Lost”

Reliability also depends on:

- Whether queues are durable.
- Persistent vs. non-persistent delivery mode of messages.
- Queue type (classic/quorum) and broker write/replication guarantees.
- Accurate routing to destination queues via returns/`mandatory`.
- Broker cluster/network partitions and recovery.
- TTL, `max-length`, overflow, or operator policies that can drop messages after publishing.

A `publisher confirm ACK` is an important safeguard, yet **does not mean error events are retained forever or already processed**. Configure retention, monitoring, and replay capabilities matching business requirements.

### 11.3. Quorum Queues and Dead-Letter Strategies

With quorum queues, features like delivery limits, dead-letter strategies, and quorum availability have specific rules. Never generalize from a classic/durable queue lab that all queue types share identical durability guarantees.

If using **broker dead-lettering** instead of republishing, verify dead-letter conditions and guarantees for your exact queue type. If using **recoverer with confirms**, you still must account for broker confirms on the new message and the separate original-ACK window described above.

## 12. Observability and Alerting in Production

A reliable error-forwarding path must let you answer:

- Did the message fail business processing?
- How many retries ran, and why did each fail?
- Was the recoverer actually invoked?
- Did the broker ACK the republish?
- Were there any `NO_ROUTE` publisher returns?
- Was the original ACKed, requeued, or routed to fallback dead-letter?
- Does the error queue contain failed messages, and is a worker/process inspecting them?
- Are there multiple failed copies for the same event?

### 12.1. Metrics to Track

| Metric | Interpretation |
|---|---|
| `listener_failures_total` | Failed handler attempts |
| `retry_exhausted_total` | Events/deliveries exhausting retry budget |
| `recovery_republish_attempts_total` | How many times the recoverer tried publishing an error copy |
| `recovery_confirm_acks_total` | How many error republishes the broker ACKed |
| `recovery_confirm_nacks_total` | Broker NACKs |
| `recovery_returns_total` | Returned messages, especially `NO_ROUTE` |
| `recovery_confirm_timeouts_total` | Republishes lacking definitive confirmation by deadline |
| `error_queue_depth` | Failed messages awaiting investigation |
| `fallback_queue_depth` | Originals moved to fallback by broker |
| `redelivery_rate` | Are original deliveries reappearing after crashes/ACK loss? |
| `oldest_error_message_age` | Are failed messages being neglected too long? |
| `duplicate_event_ids_total` | Are duplicate error copies or side effects occurring? |

Metric names in the table are **instrumentation suggestions**, not built-in defaults emitted by Spring AMQP. Use Micrometer, Spring Boot Actuator, RabbitMQ Management/Prometheus, and structured logs as appropriate.

### 12.2. Useful Structured Logs

A recovery log entry should include:

```json
{
  "eventId": "evt-300",
  "queue": "retry.orders.input.q",
  "errorExchange": "retry.orders.error.exchange",
  "errorRoutingKey": "order.failed",
  "retryOutcome": "EXHAUSTED",
  "republishOutcome": "CONFIRMED",
  "failureClass": "IllegalStateException"
}
```

This is an **illustrative** log schema, not a default Spring AMQP format.

Never log full sensitive JSON payloads or unbounded stack traces. Include `traceId`/`correlationId` and standardized error codes as needed. When inspecting payloads, use quarantine queues with proper access controls and retention.

### 12.3. Diagnostic Tree

```text
Message fails after retries exhausted
|
+-- Was the recoverer invoked?
|     |
|     +-- No -> check containerFactory, adviceChain, conversion errors
|     |
|     +-- Yes
|          |
|          +-- Confirm ACK and no return?
|          |       -> check error queue, message persistence, other consumers
|          |
|          +-- Return NO_ROUTE?
|          |       -> check exchange, binding, mandatory, vhost
|          |
|          +-- Confirm NACK?
|          |       -> check broker/connection/channel, log cause
|          |
|          +-- Confirm timeout?
|                  -> uncertain state; check error queue
|                    and possible duplicates after original redelivery
|
+-- Was original ACKed or sent to fallback?
      -> monitor source queue, messages_unacknowledged,
        fallback DLX, consumer recovery, and queue policies
```

### 12.4. Avoid “Fixing” via Hot Retries

If an error exchange has a broken binding, immediately requeuing the original in a tight loop only repeats the failure. Safer actions include:

- Stopping/pausing the listener to repair topology.
- Using a verified broker fallback DLQ or parking-lot queue.
- Bounding attempts with backoff/jitter.
- Alerting operators when publisher returns/timeouts climb.
- Ensuring replays are approved and idempotent.

## 13. Common Misconceptions

| Misconception | Accurate explanation |
|---|---|
| “Once the recoverer calls `RabbitTemplate.send`, the message is in the error queue.” | Must check confirms and possible returns |
| “Publisher ACK proves a queue received the message.” | Exchange can ACK while returning `NO_ROUTE` if no binding matches |
| “`SIMPLE` and `CORRELATED` are identical in every respect.” | `CORRELATED` correlates outcomes and detects returns in the recoverer |
| “Confirm timeout means the broker never received the error copy.” | Outcome is uncertain; the broker may already have received it |
| “Enabling `WithConfirms` guarantees exactly-once transfer.” | Republish and original ACK are non-atomic; duplicates can happen |
| “After the recoverer republishes, broker DLX also gets the original.” | Under `AUTO` with normal recoverer return, container ACKs original—no broker DLX |
| “Having a source DLX is enough if the error exchange breaks.” | Fallback relies on container rejecting properly and working DLX topology |
| “Every error before the listener runs through the retry interceptor.” | Early conversion failures can be handled by the container error handler |
| “Setting `maxRetries` infinitely prevents message loss.” | Causes hot retries, ties up threads, and masks topology faults |
| “`MANUAL` mode auto-ACKs after the recoverer succeeds.” | `MANUAL` requires explicit ACK ownership design |
| “Confirmed republish means the error worker processed it.” | Confirm only covers publishing from the app to the broker |
| “A durable error queue guarantees zero message loss.” | Still depends on persistence, queue policies, replication, TTL, and overflow |
| “Two error copies prove the broker double-delivered.” | Original can redeliver if republish was ACKed yet process lost the original ACK |
| “Delivery tag works as a deduplication key.” | Tags are channel-scoped; use a stable event ID |
| “Republishing is broker dead-lettering.” | One is client publishing; the other is a broker condition and action |

## 14. Hands-On Exercises

### Exercise 1 — Trace the Error-Forwarding Path

From `RabbitTemplate.convertAndSend(...)` to `@RabbitListener`, trace the message path when the handler fails and `RepublishMessageRecovererWithConfirms` runs. Mark two checkpoints: **broker confirms error republish** and **consumer ACKs original**.

### Exercise 2 — ACK Without a Destination Queue

The error exchange exists, yet the `order.failed` binding was removed. The recoverer receives a publisher confirm ACK and a `NO_ROUTE` publisher return. Should this count as a successful recovery? Why is `CORRELATED + mandatory + publisher-returns` critical?

### Exercise 3 — Uncertain Timeout

The recoverer sends the error copy, waits 10 seconds, and times out. One minute later, an operator finds the failed copy in the error queue and sees the original redelivered. Is that contradictory? Design deduplication for error copies sharing an event ID.

### Exercise 4 — Post-Confirm Window

Message `evt-700` is republished and receives a broker ACK, yet the consumer dies before ACKing the original. Describe the redelivery sequence and maximum possible error copies if this repeats. Why can't publisher confirms alone solve this?

### Exercise 5 — Distinguishing Recovery Paths

In the topology from section 6, when does the error queue receive a message? When can the fallback DLQ receive the original? Why does the error queue not necessarily contain `x-death` even though the source queue configures a fallback DLX?

### Exercise 6 — `SIMPLE` or `CORRELATED`?

Write a comparison table showing how `WithConfirms` handles both modes on broker NACK, ACK, and returned messages. Why does `SIMPLE`'s `waitForConfirmsOrDie()` not provide the same `NO_ROUTE` detection as `CORRELATED` in this model?

### Exercise 7 — Choosing a Retry Budget

A handler calls a downstream API returning HTTP 503 for 15 minutes. Should you set `maxRetries=1000` with short backoff? Propose bounded retries, backoff, circuit breakers, fallback DLQ, and controlled recovery.

### Exercise 8 — Broken Exception Handling

A custom recoverer catches `AmqpMessageReturnedException`, logs it, and returns. What can happen to the original in an `AUTO` container? Rewrite the return/throw rule so failed republishes are never treated as complete.

### Exercise 9 — End-to-End Tests

Design integration tests covering: a successful event, a failed event with confirmed republish, a failed event with a deleted error binding, a confirm timeout, and a consumer disconnect right after confirm. Verify source/error/fallback queues, ACK states, and duplicates for each.

### Exercise 10 — Production Design

Design an order-processing system with a producer transactional outbox, publisher confirms/returns, quorum queues where appropriate, bounded listener retries, `RepublishMessageRecovererWithConfirms`, error/quarantine queues, idempotency, and metrics. Specify which stage each mechanism protects.

### Exercise 11 — Distinguishing Metadata

An event is sent twice and fails twice. Explain the difference between `eventId`, `messageId`, `CorrelationData.id`, delivery tag, `x-original-exchange`, and exception headers. Which ID prevents duplicate side effects?

### Exercise 12 — Replay Workflow

An error queue holds 300 messages from an older schema version. Outline a workflow for investigating, fixing converters/schemas, verifying compatibility, rate-limited batch replay, idempotency checks, and post-replay verification. Why can't you simply dump everything straight back into the main queue?

## 15. Reference Documentation

APIs and semantics in this lesson draw from official Spring AMQP/RabbitMQ documentation. When applying them, verify against your exact dependency versions:

- [Spring AMQP 4.2 — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): recoverers, retries, confirms/returns, and original ACK handling.
- [Spring AMQP — RepublishMessageRecovererWithConfirms API](https://docs.spring.io/spring-amqp/docs/current/api/org/springframework/amqp/rabbit/retry/RepublishMessageRecovererWithConfirms.html): constructors, `ConfirmType`, `setConfirmTimeout`.
- [Spring AMQP — RepublishMessageRecoverer API](https://docs.spring.io/spring-amqp/docs/current/api/org/springframework/amqp/rabbit/retry/RepublishMessageRecoverer.html): exception headers, routing key, and delivery mode.
- [Spring AMQP — RetryInterceptorBuilder API](https://docs.spring.io/spring-amqp/docs/current/api/org/springframework/amqp/rabbit/config/RetryInterceptorBuilder.html): `stateless`, `maxRetries`, `backOffOptions`, and `recoverer`.
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated confirms, mandatory, and publisher returns.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): ACK modes, `defaultRequeueRejected`, advice chains, and lifecycle.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): guarantee boundaries of both confirmation mechanisms.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): broker DLX, routing, and dead-letter conditions.

## 16. Core Takeaways

- **`RepublishMessageRecovererWithConfirms`** forwards failed messages **after retries exhaust** and **awaits publisher confirmation** before completing recovery; unlike a recoverer that only fires publish.
- **`CORRELATED` + `publisher-returns=true` + `mandatory=true`** detects both **broker NACKs** and messages **returned due to `NO_ROUTE`**. Broker ACK alone does not prove a destination queue exists.
- **If the recoverer finishes normally in an `AUTO` container, the original is usually ACKed** and will not be broker-dead-lettered merely because the source queue has a DLX.
- **If the recoverer throws an exception**, the container needs a policy for the original: bounded requeue, reject/DLX fallback, or stopping for investigation. Never swallow exceptions just to “keep things running”.
- **A confirm timeout does not prove the publish failed.** The broker may have received the error copy while the confirmation was lost on the wire.
- **Republish and original ACK are non-atomic**; crashing between those two points can create duplicate error copies. Deduplicate using a **stable business event ID**, never a delivery tag.
- **Reliably storing failed messages** also depends on durable queues, persistent messages, accurate topology, broker availability, retention, and observability.
- **End-to-end reliability** combines publisher confirms/returns, bounded retries, DLQs, idempotency, outboxes, database transactions, and a safe replay workflow.

Once you understand clearly when a recoverer is allowed to **return successfully**, when it must **throw**, and how the original ACK follows afterward, you can build observable, recoverable error-handling flows that minimize message loss without promising exactly-once guarantees beyond what RabbitMQ actually provides.
