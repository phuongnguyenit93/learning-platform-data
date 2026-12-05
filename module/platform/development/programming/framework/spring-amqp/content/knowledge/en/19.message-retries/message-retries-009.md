# `RejectAndDontRequeueRecoverer` and `RepublishMessageRecoverer`

A Spring AMQP application is consuming order events from RabbitMQ. The listener calls a payment service and hits a timeout. After several failed retries, the system must decide **what to do with the failed message**. Without a clear termination rule, the message can keep getting redelivered indefinitely, tie up consumers, and flood logs.

In Spring AMQP, two `MessageRecoverer` implementations are commonly used **after retries are exhausted**:

- **`RejectAndDontRequeueRecoverer`**: raises `AmqpRejectAndDontRequeueException`, causing the container to **reject/nack without requeue**. If the source queue has a valid dead-letter exchange (DLX), the **RabbitMQ broker** moves the message to the DLQ.
- **`RepublishMessageRecoverer`**: the application **publishes a copy of the failed message** to a specified error exchange/routing key, attaching metadata about the exception and original message. When recovery returns normally under container `AUTO` mode, the original delivery **is ACKed by the container**.

Both options handle the same retry-exhaustion point, yet **differ in who moves the failed message, what metadata is preserved, when ACK happens, and what risks arise if error routing fails**. This lesson belongs to the **Message Retries** chapter of the **SPRING_AMQP** module, combining `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, acknowledgements, publisher confirms, retries, dead-lettering, transactions, and system observability to build reliable asynchronous processing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify when `MessageRecoverer` is invoked in the Spring Retry chain.
2. Distinguish `RejectAndDontRequeueRecoverer` from `RepublishMessageRecoverer` all the way to the failure queue.
3. Configure `RetryInterceptorBuilder.stateless()` with `maxAttempts` and backoff.
4. Attach retry advice and a recoverer to the right `SimpleRabbitListenerContainerFactory`.
5. Distinguish broker DLX `x-death` from republish `x-exception-*` and `x-original-*` headers.
6. Explain why republish + ACK is non-atomic and when publisher confirms/returns are needed.
7. Test the same `@RabbitListener` in both recoverer modes and inspect RabbitMQ Management.

## 2. Where Does the Recoverer Sit in the Processing Flow?

~~~mermaid
flowchart TD
    P["RabbitTemplate producer"] --> E["Exchange + binding"]
    E --> Q["Work queue"]
    Q --> C["Listener container"]
    C --> R["Retry interceptor"]
    R --> L["@RabbitListener"]
    L -->|"Success"| A["Container ACK"]
    L -->|"Retries remain"| B["Backoff and re-invoke handler"]
    B --> L
    L -->|"Attempts exhausted, still failing"| M{"MessageRecoverer"}
    M -->|"RejectAndDontRequeueRecoverer"| RJ["Reject requeue=false"]
    RJ --> DX["Broker DLX -> DLQ if bound"]
    M -->|"RepublishMessageRecoverer"| RP["RabbitTemplate publishes error message"]
    RP -->|"Recovery succeeds"| OA["Container ACKs original"]
    RP -->|"Recovery fails"| U["Container handles exception further<br/>needs safe policy"]
~~~

The **retry interceptor** controls handler invocation counts and waits. The **recoverer** only runs once all attempts fail and retries finish; it does not decide `maxAttempts` or backoff itself.

| Component | Responsibility | Example |
|---|---|---|
| `@RabbitListener` | Business message processing | Save order, call API |
| `RetryOperationsInterceptor` | Re-invokes listener after exceptions per retry policy | Three attempts and backoff |
| `MessageRecoverer` | Decides termination after retries exhaust | Reject or republish |
| `ConditionalRejectingErrorHandler` | Classifies container-level errors, including pre-listener errors | Fatal conversion rejected without requeue |
| `RabbitTemplate` | Publishes events or failed messages | Publishes to error exchange |
| `basicAck/basicReject/basicNack` | Acknowledges/rejects delivery on consumer channel | ACK, requeue, or dead-letter |
| DLX / DLQ | Broker handles dead-lettered messages | Work queue → DLX → DLQ |

**Not every exception is guaranteed to pass through a recoverer.** Conversion/argument-binding failures before `@RabbitListener` runs may go through the container error handler. Specific exception types and advice chain ordering also affect the path. This lesson focuses on business errors thrown **inside the listener**.

## 3. `maxAttempts` and Stateless Retry

In Spring Retry, `maxAttempts(3)` means **at most three total handler invocations** (the initial call plus up to two retries), not three retries on top of the initial call.

~~~text
One broker delivery (deliveryTag=17):
  attempt 1 -> listener throws
  backoff
  attempt 2 -> listener throws
  backoff
  attempt 3 -> listener throws
  MessageRecoverer(message, lastException)
~~~

With **stateless retry**, the attempt sequence runs inside a single delivery pass in the application. The broker **does not send another `basic.deliver` per attempt**:

- `deliveryTag` typically stays unchanged across local attempts.
- `redelivered` can stay `false` across all three listener invocations.
- `x-death` does not count local attempts; it reflects **broker dead-lettering**.
- Only when terminating via reject without requeue can the broker move the delivery to the DLX.

**Stateful retry** maintains state across handling passes/redeliveries depending on configuration and message-identity requirements. Never blindly apply observations about stateless retry to stateful retry or broker-side TTL/DLX retries.

| Retry mechanism | Where does looping happen? | Built-in delay? | Signal |
|---|---|---|---|
| Spring Retry stateless | Inside listener invocation | Yes, if backoff is configured | Multiple attempt logs per single delivery |
| `basicNack(..., requeue=true)` | Broker returns message to queue | No bounded backoff | Can redeliver continuously |
| Retry via TTL/DLX or delayed exchange | Broker/topology | Delays can be designed | Fresh enqueue/dead-letter transitions |

Never combine bounded stateless retry with unbounded `requeue=true`; the same message will keep cycling forever.

## 4. `RejectAndDontRequeueRecoverer`: Broker Dead-Lettering

`RejectAndDontRequeueRecoverer` lives in package `org.springframework.amqp.rabbit.retry`. When invoked after retries exhaust, it logs the failure and throws `AmqpRejectAndDontRequeueException`. The container responds with **reject or NACK with `requeue=false`**, instead of putting the message right back on the work queue.

~~~text
Work queue
  -> listener fails on attempts 1/2/3
  -> RejectAndDontRequeueRecoverer
  -> AmqpRejectAndDontRequeueException
  -> Consumer reject/nack (requeue=false)
  -> Broker dead-letters via DLX if configured
  -> DLQ if binding/routing is valid
~~~

**This recoverer does not use `RabbitTemplate` to copy the message and does not create a DLQ itself.** Moving the message from the work queue to the DLQ is performed by RabbitMQ.

### Conditions to Reach the DLQ

1. The source queue has a properly configured DLX (matching queue arguments or policy).
2. The DLX exists, and bindings/routing keys deliver the message to the DLQ.
3. The destination queue exists and the broker can execute dead-lettering.
4. The message takes the **no-requeue** path, not `requeue=true`.

Without a valid dead-letter path, a message rejected without requeue **can be dropped**, rather than kept automatically in some hidden queue.

### The `x-death` Header

A broker-dead-lettered message typically carries an **`x-death`** header describing dead-letter history (such as reason `rejected`, source queue, and related fields). It **is not the number of times `@RabbitListener` was called by Spring Retry**. Three internal attempts followed by one broker dead-lettering do not turn into three `x-death` events.

### When to Choose It?

Suitable when the source queue already has a broker-managed DLX/DLQ setup and you want to **hand the failed message over to the broker after retries exhaust**. The advantage is a simple application error path; to investigate detailed exceptions, pair it with proper logging/tracing or an error-tracking system, since DLX primarily preserves broker metadata.

## 5. `RepublishMessageRecoverer`: Application Emits the Failed Message

`RepublishMessageRecoverer` also belongs to `org.springframework.amqp.rabbit.retry` and uses `RabbitOperations` (usually `RabbitTemplate`) to **republish the message** to a chosen error exchange and routing key, adding exception details.

~~~text
Work queue
  -> listener fails on attempts 1/2/3
  -> RepublishMessageRecoverer
  -> RabbitTemplate.send(errorExchange, errorRoutingKey, message)
  -> Error exchange -> Error queue
  -> Recoverer finishes normally
  -> Container AUTO ACKs original delivery
~~~

Unlike broker DLX:

- The source queue **does not need a DLX** to use the republish path.
- Error exchange, binding, error queue, and publish permissions must be valid.
- The new message can include headers explaining the exception and original publication source.
- When the recoverer returns normally under `AcknowledgeMode.AUTO`, the original delivery is **ACKed** by the container rather than rejected for broker dead-lettering.
- This is **a new publication**, not an atomic transaction with ACKing the original message.

### Commonly Seen Metadata

| Header | Role |
|---|---|
| `x-exception-message` | Final failure message triggering recovery |
| `x-exception-stacktrace` | Stack trace for investigation |
| `x-original-exchange` | Original exchange from delivery metadata |
| `x-original-routingKey` | Original routing key from delivery metadata |

Exact headers may vary by Spring AMQP version and configuration. **Never assume `x-death` will appear** on an application-republished message: the broker attaches `x-death` on dead-letter paths, not on every publish to an error queue.

Stack traces and exception messages can expose sensitive data and bloat message size; restrict read permissions, retention, logging, and metadata size on error queues.

### When to Choose It?

Suitable when you need a **dedicated error exchange, routing by error type, or exception metadata for investigation**. In return, the application must verify whether the republish **was genuinely confirmed and routed by the broker**; otherwise the original delivery might be ACKed while the error queue never received the failed message.

## 6. Comparing the Two Recoverers

| Criterion | `RejectAndDontRequeueRecoverer` | `RepublishMessageRecoverer` |
|---|---|---|
| After retries exhaust | Throws exception requesting reject without requeue | Publishes a copy of the failed message |
| Who moves the failed copy? | **RabbitMQ broker** via DLX | **Application** via `RabbitTemplate` |
| Source queue needs DLX? | Yes, to retain errors in DLQ | Not required |
| Path to error queue | DLX + binding | Error exchange + binding |
| Settlement of original delivery | Reject/NACK without requeue | Container ACKs when recovery returns normally in `AUTO` |
| Typical metadata | `x-death` added by broker | `x-exception-*`, `x-original-*` |
| Primary risk | Broken DLX/binding, dead-letter never reaches target queue | Failed/unroutable republish, missing confirm, duplicate error copies |
| What to monitor | Reject/DLQ, broker dead-lettering | Publisher confirms/returns, error queue, retry ID |

**Neither recoverer can be declared safer from its API alone.** Actual guarantees depend on broker queue types, durability, routing, publisher confirms, timeouts, idempotency, and operations.

## 7. Lab with Spring Boot and RabbitMQ

Examples target **Java 17+, Spring Boot 3.x, Spring AMQP 3.x, and compatible Spring Retry**. For newer lines, pick APIs matching your actual version rather than mixing dependencies across generations.

### 7.1. Local Broker

~~~bash
docker run -d --name rabbitmq-recoverer-lab -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 -e RABBITMQ_DEFAULT_USER=lab -e RABBITMQ_DEFAULT_PASS=lab123456 rabbitmq:4-management
~~~

Management UI is usually at `http://localhost:15672`, credentials `lab/lab123456`. Use these credentials only in a local lab; production needs TLS, secret management, and proper vhost permissions. If another RabbitMQ instance already uses those ports, use your existing broker or change port mappings.

### 7.2. Maven Dependencies

In a Spring Boot app with parent/BOM:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.retry</groupId>
        <artifactId>spring-retry</artifactId>
    </dependency>
</dependencies>
~~~

Do not pick a `spring-rabbit`/`spring-retry` version conflicting with the BOM. `spring-retry` supplies the retry interceptor infrastructure used below.

### 7.3. `application.yml`: Choosing a Recoverer

~~~yaml
server:
  port: 8080

demo:
  retry:
    recoverer: reject # change to republish to test the second path

spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: lab
    password: lab123456
    listener:
      type: simple
      simple:
        concurrency: 1
        max-concurrency: 1
        prefetch: 1
        acknowledge-mode: auto
        default-requeue-rejected: true
~~~

`default-requeue-rejected: true` is used here solely to highlight recoverer behavior in the lab. **Do not treat this value as a complete production retry policy**, since exceptions bypassed by the interceptor/recoverer could cause tight requeue loops. Classify exceptions and bound retries properly.

**Do not also enable** `spring.rabbitmq.listener.simple.retry.enabled=true` when attaching the Java interceptor below: two retry layers can stack and alter total attempt counts unexpectedly.

## 8. Topology: Broker DLQ and Application Error Queue

We create two error paths for comparison:

~~~mermaid
flowchart TD
    P["RabbitTemplate"] --> EX["demo.retry.events"]
    EX -->|"order.created"| W["demo.retry.work"]
    W --> L["@RabbitListener + 3 attempts"]
    L -->|"success"| A["ACK"]
    L -->|"reject recoverer"| RJ["Reject requeue=false"]
    RJ --> DX["demo.retry.dlx"]
    DX -->|"order.dead"| DLQ["demo.retry.dlq"]
    L -->|"republish recoverer"| RP["RabbitTemplate republish"]
    RP --> ER["demo.retry.errors"]
    ER -->|"order.failed"| EQ["demo.retry.error.queue"]
    RP -->|"recovery succeeds"| AO["ACK original delivery"]
~~~

**These are two mutually exclusive modes.** A failed message does not automatically enter both queues just because both queues exist.

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RetryLabTopology {

    @Bean
    DirectExchange retryEvents() {
        return new DirectExchange("demo.retry.events", true, false);
    }

    @Bean
    DirectExchange retryDlx() {
        return new DirectExchange("demo.retry.dlx", true, false);
    }

    @Bean
    DirectExchange retryErrors() {
        return new DirectExchange("demo.retry.errors", true, false);
    }

    @Bean
    Queue retryWorkQueue() {
        return QueueBuilder.durable("demo.retry.work")
                .deadLetterExchange("demo.retry.dlx")
                .deadLetterRoutingKey("order.dead")
                .build();
    }

    @Bean
    Queue retryDeadQueue() {
        return QueueBuilder.durable("demo.retry.dlq").build();
    }

    @Bean
    Queue retryErrorQueue() {
        return QueueBuilder.durable("demo.retry.error.queue").build();
    }

    @Bean
    Binding retryWorkBinding(Queue retryWorkQueue,
                             DirectExchange retryEvents) {
        return BindingBuilder.bind(retryWorkQueue)
                .to(retryEvents)
                .with("order.created");
    }

    @Bean
    Binding retryDeadBinding(Queue retryDeadQueue,
                             DirectExchange retryDlx) {
        return BindingBuilder.bind(retryDeadQueue)
                .to(retryDlx)
                .with("order.dead");
    }

    @Bean
    Binding retryErrorBinding(Queue retryErrorQueue,
                              DirectExchange retryErrors) {
        return BindingBuilder.bind(retryErrorQueue)
                .to(retryErrors)
                .with("order.failed");
    }
}
~~~

Spring Boot can declare exchange/queue/binding beans on the broker via `RabbitAdmin` when auto-declaration applies. If an old queue already exists with different DLX arguments, RabbitMQ may fail with `PRECONDITION_FAILED inequivalent arg`. Never delete queues holding live data just to make a demo run.

## 9. Listener Factory: Selecting the Recoverer via Property

Only **one listener factory and one `@RabbitListener`** consume the work queue. Change `demo.retry.recoverer` and restart the app to compare without two consumers in different modes competing on the same queue.

~~~java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.retry.MessageRecoverer;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.amqp.rabbit.retry.RepublishMessageRecoverer;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.retry.interceptor.RetryOperationsInterceptor;

@Configuration
public class RetryLabListenerConfig {

    @Bean("ordersRetryFactory")
    SimpleRabbitListenerContainerFactory ordersRetryFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory,
            RabbitTemplate rabbitTemplate,
            @Value("${demo.retry.recoverer:reject}") String mode) {

        if (!mode.equals("reject") && !mode.equals("republish")) {
            throw new IllegalArgumentException(
                    "demo.retry.recoverer must be reject or republish");
        }

        MessageRecoverer recoverer = mode.equals("republish")
                ? new RepublishMessageRecoverer(
                        rabbitTemplate, "demo.retry.errors", "order.failed")
                : new RejectAndDontRequeueRecoverer();

        RetryOperationsInterceptor retryInterceptor =
                RetryInterceptorBuilder.stateless()
                        .maxAttempts(3)
                        .backOffOptions(500L, 2.0, 2000L)
                        .recoverer(recoverer)
                        .build();

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        // Inherit Boot connection, prefetch, ACK, and other settings.
        configurer.configure(factory, connectionFactory);
        factory.setAdviceChain(retryInterceptor);
        return factory;
    }
}
~~~

Explanation:

1. `stateless()` repeats invocations within one delivery.
2. `maxAttempts(3)`: at most **three handler calls**, including the initial run.
3. `backOffOptions(500L, 2.0, 2000L)`: initial wait 500 ms, multiplier 2, capped at 2000 ms; not broker-side TTL.
4. `recoverer(...)`: handles the message once all attempts fail.
5. `configurer.configure(...)`: preserves Spring Boot defaults before attaching advice.
6. `factory.setAdviceChain(...)`: the retry interceptor must belong to **the factory used by the listener**.

This example reads a raw `Message` payload so simulated failures arise **inside the listener method**, avoiding confusion with pre-listener conversion errors. Production requires a retry policy **applying only to qualifying exceptions**; the lab builder is intentionally simple and does not classify individual exception types.

## 10. Consumer Simulating Attempts and Outcomes

We use three order prefixes:

- `OK-`: succeeds on the first try; no recoverer needed.
- `FLAKY-`: fails the first two tries, succeeds on the third; **no recoverer needed**.
- `FAIL-`: fails all three attempts; **recoverer is called**.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RetryLabOrderListener {
    private static final Logger log =
            LoggerFactory.getLogger(RetryLabOrderListener.class);

    // For lab observation only; not a durable retry store.
    private final ConcurrentHashMap<String, AtomicInteger> calls =
            new ConcurrentHashMap<>();

    @RabbitListener(
            id = "retryLabOrderListener",
            queues = "demo.retry.work",
            containerFactory = "ordersRetryFactory")
    public void receive(Message message) {
        MessageProperties properties = message.getMessageProperties();
        String eventId = properties.getMessageId();
        String orderId = new String(
                message.getBody(), StandardCharsets.UTF_8);

        if (eventId == null || eventId.isBlank()) {
            throw new IllegalStateException(
                    "This lab expects messageId");
        }

        int attempt = calls.computeIfAbsent(
                eventId, key -> new AtomicInteger()).incrementAndGet();

        log.info(
                "ATTEMPT eventId={} orderId={} attempt={} "
                        + "deliveryTag={} redelivered={} thread={}",
                eventId, orderId, attempt,
                properties.getDeliveryTag(),
                properties.isRedelivered(),
                Thread.currentThread().getName());

        if (orderId.startsWith("FAIL-")
                || (orderId.startsWith("FLAKY-") && attempt <= 2)) {
            throw new IllegalStateException(
                    "Simulated downstream failure for " + orderId);
        }

        // Production: validate, process idempotently, commit DB, then ACK.
        log.info("SUCCESS eventId={} attempt={}", eventId, attempt);
        calls.remove(eventId);
    }
}
~~~

**The `calls` counter must not be used in production.** It is lost on restarts, inconsistent across multiple instances, and retains keys indefinitely for failing messages. **Spring Retry's interceptor** is what actually caps attempts in the lab; the counter merely logs progress.

For a fresh `FLAKY-` message, logs normally show attempts 1, 2, 3, and `SUCCESS`. For `FAIL-`, all three attempts throw and enter the recoverer. If the connection drops mid-flight, the broker can redeliver the original, starting a new execution cycle; an in-memory log counter would then no longer reflect attempts within a single delivery accurately.

## 11. Producer Publishing Messages with `RabbitTemplate`

We send UTF-8 text while setting `messageId` as the event tracking key:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/lab/recoverer")
public class RetryLabPublisher {
    private final RabbitTemplate rabbitTemplate;

    public RetryLabPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @PostMapping("/send")
    public ResponseEntity<Map<String, String>> send(
            @RequestParam(defaultValue = "FAIL-1001") String orderId) {

        if (!orderId.startsWith("FAIL-")
                && !orderId.startsWith("FLAKY-")
                && !orderId.startsWith("OK-")) {
            return ResponseEntity.badRequest().body(
                    Map.of("error", "Use FAIL-, FLAKY- or OK- prefix"));
        }

        String eventId = UUID.randomUUID().toString();
        MessageProperties properties = new MessageProperties();
        properties.setMessageId(eventId);
        properties.setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN);
        properties.setContentEncoding("utf-8");
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        properties.setHeader("eventId", eventId);

        Message message = new Message(
                orderId.getBytes(StandardCharsets.UTF_8), properties);

        rabbitTemplate.send(
                "demo.retry.events", "order.created", message);

        return ResponseEntity.accepted().body(
                Map.of("eventId", eventId, "orderId", orderId));
    }
}
~~~

HTTP `202 Accepted` here only means the endpoint invoked `send` without a synchronous error; it is **not a publisher confirm or consumer ACK**. If the business needs verification that the broker accepted and routed the publication, enable publisher confirms/returns with proper handling.

## 12. Exercise A: `RejectAndDontRequeueRecoverer`

In `application.yml`, choose:

~~~yaml
demo:
  retry:
    recoverer: reject
~~~

Start the broker, start Spring Boot, and send:

~~~bash
curl -X POST "http://localhost:8080/lab/recoverer/send?orderId=FAIL-1001"
~~~

On Windows PowerShell, use `curl.exe` instead of the `curl` alias if syntax differs.

Illustrative log output:

~~~text
ATTEMPT eventId=E1 orderId=FAIL-1001 attempt=1 deliveryTag=1 redelivered=false
ATTEMPT eventId=E1 orderId=FAIL-1001 attempt=2 deliveryTag=1 redelivered=false
ATTEMPT eventId=E1 orderId=FAIL-1001 attempt=3 deliveryTag=1 redelivered=false
... RejectAndDontRequeueRecoverer: retries exhausted ...
~~~

Points to verify:

1. `attempt` increments 1, 2, 3 while `deliveryTag` can stay identical because this is **stateless local retry**.
2. The recoverer does not touch `demo.retry.errors`; it tells the container to **reject without requeue**.
3. The broker routes the message via `demo.retry.dlx` to `demo.retry.dlq` when topology is valid.
4. Messages arriving in the DLQ via dead-lettering may carry `x-death` with reason `rejected`.

In RabbitMQ Management, open **Queues and Streams → demo.retry.dlq**. No consumer reads the error queue in this lab, so the message stays in `Ready` for inspection.

### Verifying Successful Messages Never Invoke the Recoverer

~~~bash
curl -X POST "http://localhost:8080/lab/recoverer/send?orderId=OK-1002"
curl -X POST "http://localhost:8080/lab/recoverer/send?orderId=FLAKY-1003"
~~~

`OK-` succeeds on attempt 1; `FLAKY-` succeeds on attempt 3. The recoverer **only runs when no attempt succeeds**, so these messages never enter the DLQ via recovery.

## 13. Exercise B: `RepublishMessageRecoverer`

Update the property:

~~~yaml
demo:
  retry:
    recoverer: republish
~~~

**Restart the application** so the listener factory picks up the new recoverer. Never run two instances with different modes simultaneously on `demo.retry.work` while comparing scenarios: they act as competing consumers and produce unpredictable results.

Send a new event:

~~~bash
curl -X POST "http://localhost:8080/lab/recoverer/send?orderId=FAIL-2001"
~~~

After three failed attempts, `RepublishMessageRecoverer`:

1. Sends a copy via `RabbitTemplate` to `demo.retry.errors` with routing key `order.failed`.
2. The broker routes the republished copy to `demo.retry.error.queue`.
3. The error message typically carries `x-exception-message`, `x-exception-stacktrace`, `x-original-exchange`, and `x-original-routingKey`.
4. If the recoverer finishes normally under `AUTO`, the container **ACKs the original delivery**. On this branch, the original message does not enter the DLX via rejection.

Illustrative log:

~~~text
ATTEMPT eventId=E2 orderId=FAIL-2001 attempt=1 deliveryTag=2 redelivered=false
ATTEMPT eventId=E2 orderId=FAIL-2001 attempt=2 deliveryTag=2 redelivered=false
ATTEMPT eventId=E2 orderId=FAIL-2001 attempt=3 deliveryTag=2 redelivered=false
... RepublishMessageRecoverer: republished to error exchange ...
~~~

Open **RabbitMQ Management → demo.retry.error.queue** and inspect headers. **Do not assume `x-death` is present**, because this is a fresh application publication rather than a broker dead-letter from the source queue.

### Lab Outcome Comparison Table

| Message | Attempts in one delivery | Recoverer? | `reject` mode | `republish` mode |
|---|---:|---|---|---|
| `OK-...` | 1 | No | ACK, skips DLQ | ACK, skips error queue |
| `FLAKY-...` | 3 | No, succeeded on attempt 3 | ACK | ACK |
| `FAIL-...` | 3, all failed | **Yes** | Reject `requeue=false` → broker DLQ | Publish error exchange → error queue; ACK original if recovery succeeds |

If the broker disconnects or error publishing fails, outcomes can differ. This describes the **happy error path**, not an exactly-once guarantee under failures.

## 14. When Republish Fails: Loss, Duplicates, and Confirmation

### 14.1. A Successful Send Call Does Not Prove the Error Queue Received the Message

If `demo.retry.errors` exists yet the `order.failed` binding was deleted, the republish can be **unroutable**. Without `mandatory` enabled on the producer, the broker can drop the copy without sending a publisher return; a publisher confirm ACK (even if enabled) does not prove it entered a queue either.

With a standard recoverer, if `RabbitTemplate.send` throws no exception and the recoverer returns normally, the `AUTO` container can ACK the original delivery. **Failing to verify error routing risks silently losing failure details.**

### 14.2. Publisher Confirms/Returns for Error Publications

For critical error flows, evaluate:

- Enabling **correlated publisher confirms** to learn whether the broker ACKed/NACKed the republish.
- Enabling **`mandatory` and publisher returns** to detect republished messages routing to no queue.
- Using **`RepublishMessageRecovererWithConfirms`** if supported by your Spring AMQP version, or implementing an equivalent confirms/returns-checking recoverer.
- Defining explicit timeouts; if no confirm arrives, mark status **UNKNOWN** rather than assuming the broker never received it.

**Do not assume `RepublishMessageRecoverer` automatically waits for all confirms/returns merely because you set `publisher-confirm-type: correlated`.** Waiting/verification behavior must be chosen and configured explicitly for your framework version and connection factory.

### 14.3. Republish and Original ACK Are Not an Atomic Transaction

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Listener + Recoverer
    participant B as RabbitMQ
    participant E as Error queue
    B->>C: Deliver original
    C->>C: Retries exhausted
    C->>B: Publish failed message
    B->>E: Route error copy
    B-->>C: Publisher confirm (when enabled)
    Note over B,C: Disconnect/crash can happen right here
    C-->>B: ACK original delivery
~~~

If the error queue **already received the republish** yet the ACK for the original delivery fails to reach the broker, the original message can be redelivered, retried again, and produce a **second failed copy**. Error consumers need idempotency by `eventId` or a durable business key.

Conversely, if the container ACKs the original before the error publication was genuinely confirmed and routed by the broker, the message can disappear from both the work queue and error queue. Higher reliability requires confirmed publication, reconciliation state, idempotency, and a failure-handling plan.

### 14.4. Broker DLX Is Not Completely Immune to Failures Either

The `RejectAndDontRequeueRecoverer` path is not automatically 100% immune just because the broker executes it. Queue type, durability, dead-letter policies, broker outages, and RabbitMQ version affect guarantees. For critical messages, evaluate quorum queues, stronger dead-letter guarantees if supported by your broker, and monitoring actual messages arriving in the DLQ.

## 15. Spring `AUTO`/`MANUAL` and Pre-Listener Errors

### 15.1. The Lab Uses `AUTO` for Clear ACK Ownership

With `spring.rabbitmq.listener.simple.acknowledge-mode=auto`, the container manages consumer ACKs:

- Listener succeeds → container ACKs.
- Retries exhaust + reject recoverer → handler throws requesting **reject without requeue**.
- Retries exhaust + republish recoverer returns normally → container ACKs original.

**Spring `AUTO` differs from RabbitMQ consumer `autoAck=true`.** With `AUTO`, the broker keeps messages in the Unacked state until the container sends acknowledgement.

### 15.2. Do Not Copy This Behavior Blindly to `MANUAL`

In `MANUAL` mode, the application manages `Channel` and `deliveryTag`. A recoverer returning normally **does not automatically satisfy manual ACK rules in every configuration**; you must decide who ACKs the original after recovery, who rejects, and how pre-handler conversion errors are handled.

~~~text
MANUAL ACK must define:
  Success -> when to ACK after business commit?
  Retries exhausted + reject recoverer -> container or code rejects?
  Retries exhausted + republish recoverer -> who ACKs original?
  Pre-listener conversion error -> which error handler runs?
  Republish succeeded yet original ACK lost -> how to deduplicate?
~~~

Never ACK twice, never ACK on a different channel, and never store `deliveryTag` as an event ID. Tags are valid only on the current delivery's channel; an invalid ACK can cause the broker to close the channel with `unknown delivery tag`.

### 15.3. `ConditionalRejectingErrorHandler` Differs from `MessageRecoverer`

At the container layer, `ConditionalRejectingErrorHandler` typically detects fatal errors such as conversion or argument-binding failures before the handler runs. It can trigger `AmqpRejectAndDontRequeueException` **without running through the entire business retry loop**.

A real policy should classify:

- Fixed data errors → do not retry the same bytes endlessly; quarantine/DLQ.
- Transient infrastructure errors → bounded retry/backoff and recoverer.
- Programming bugs → alert, isolate, and enforce clear rules rather than infinite retries by default.

## 16. Designing Retries for Production

### 16.1. Selection Table by Condition

| Scenario | Approach | Reason |
|---|---|---|
| Invalid JSON syntax / unsupported schema | Fatal → reject/quarantine | Retrying does not fix broken data |
| Database timeout / API 503 | Bounded retry/backoff, then recoverer | Likely to recover after waiting |
| Source queue has a controlled broker DLX | Reject recoverer is a good fit | Leverages broker dead-lettering |
| Need exception metadata and flexible error routing | Republish recoverer is a good fit | Application chooses error exchange/routing |
| Unclear whether error publish was confirmed | Mark UNKNOWN; reconcile/retry idempotently | Avoids ACKing original while recovery is uncertain |
| Business DB committed yet original ACK lost | Idempotent consumer | Broker may redeliver |

### 16.2. Proper Ordering of Business Logic and ACK

~~~text
Receive event with stable eventId
  -> Validate schema + required fields
  -> Check processed_event(eventId)
  -> Execute business transaction
  -> Insert processed_event(eventId) in the same DB transaction
  -> COMMIT
  -> Consumer ACK

On transient error:
  -> Bounded retry + backoff
  -> Exhausted -> recoverer per policy

On unrecoverable error:
  -> Reject/quarantine or defined business failure state
~~~

RabbitMQ consumer ACK and database commit **are not in a single atomic transaction by default**. If commit succeeds and ACK is lost, the broker can redeliver. A stable `eventId` paired with a unique constraint/idempotency store prevents repeating side effects.

If the application both commits DB changes and emits another event, consider a **transactional outbox**. Publisher confirms/returns guard the publish side; consumer ACKs, retries, and recoverers guard the consumption side. No single mechanism creates exactly-once processing on its own.

### 16.3. Preserving Business IDs Across Retries and Republishes

- `eventId`: identifies **the same business event**, unchanged across retries.
- `publishAttemptId`: identifies **each publication attempt** when reconciling confirms/returns.
- `messageId`: AMQP property controlled by the producer; follow consistent rules.
- `deliveryTag`: identifies a delivery **on a single channel**, unstable across reconnects.
- `consumerTag`: identifies a consumer subscription, not an idempotency key.

Note that republished copies may retain some metadata from the old message; never assume every header keeps the exact same meaning after republishing—especially routing fields, receive timestamps, and dead-letter history.

## 17. Observing RabbitMQ Management and Logs

Open `http://localhost:15672` and inspect:

| Queue | Used for | What to observe |
|---|---|---|
| `demo.retry.work` | Main consumer | Ready, Unacked, Consumers, deliver/ack rates |
| `demo.retry.dlq` | Broker dead-letter after reject | `x-death`, message ID, reason `rejected` |
| `demo.retry.error.queue` | App republish after retry exhaustion | `x-exception-*`, `x-original-*`, event ID |

Do not attach a consumer to the error queues in the lab so messages stay in `Ready` for inspection. When using **Get messages** in Management, choose the ACK/requeue option carefully: observing can mutate queue state.

### Log Fields to Include

~~~text
timestamp, eventId, publishAttemptId, queue, exchange, routingKey,
deliveryTag, consumerTag, redelivered, retryAttempt, exceptionClass,
recovererType, recoveryExchange, recoveryRoutingKey,
publisherConfirm, publisherReturn, finalDeliveryDecision
~~~

Never log payloads containing tokens/PII unconditionally. Exception stack traces on error messages also require appropriate retention and access controls.

### Warning Signals

1. Retry rates and failures/attempt spiking rapidly.
2. DLQ or error queue accumulating continuously.
3. Work queue Ready/Unacked climbing while Consumer count drops.
4. Error publications hitting confirm NACKs, timeouts, or publisher returns.
5. Duplicate `eventId` counts rising after reconnects/retries.
6. Error queues lacking investigation/replay workflows and retention policies.

`Ready=0` does not prove business success: messages may have been ACKed, dead-lettered, republished, or dropped.

## 18. Common Pitfalls

| Symptom | Common cause | Fix |
|---|---|---|
| After three attempts, message loops forever | Wrong listener factory/advice, recoverer not running, or another exception requeuing | Check `containerFactory`, interceptor chain, and error handler |
| Reject recoverer runs yet DLQ stays empty | Wrong DLX/binding, or source queue lacks DLX | Inspect queue arguments, exchange, routing key, permissions |
| Republish recoverer runs yet error queue stays empty | Wrong error exchange/routing key, publisher returns/confirms unchecked | Check bindings and publish results |
| Two attempts instead of three | Misconfigured `maxAttempts`, handler succeeded early, or another interceptor | Remember `maxAttempts` includes the first call |
| `redelivered=false` despite three attempt logs | Stateless local retry creates no broker redeliveries | Count attempts in Spring interceptor/logs |
| Missing `x-death` on error message | Message took the application republish path | Look for `x-exception-*` and `x-original-*` |
| Republish creates duplicate error copies | Lost original ACK or multiple retry publications | Enforce idempotency by `eventId` and track attempts |
| Malformed JSON skips recoverer | Conversion failed before method/advice or marked fatal by container | Check converter and `ConditionalRejectingErrorHandler` |
| `MANUAL` ACK causes Unacked to grow | Recovery ran without explicit ACK handling | Design ACK/reject per branch on the right channel |
| Changing property has no effect on mode | App not restarted or listener uses a different factory | Check config, bean names, and active consumers |
| Oversized error headers / data leaks | Republish adds full stack traces and exception text | Cap logs/headers and restrict error queue access |
| Producer receives ACK yet consumer fails | Publisher confirm is independent of consumer outcome | Track listener ACKs, DLQ, and business state |

**Diagnostic order:** capture `eventId` → identify listener factory and advice → count attempts → check which recoverer actually ran → inspect original delivery ACK/reject → inspect DLX or error exchange → check headers/confirms/returns → reconcile business outcome.

## 19. Hands-On Exercises

**Exercise A — Comparing the Two Recoverers.** Send `FAIL-...` in `reject` mode and `republish` mode separately. Compare attempts, destination error queue, headers, and how the original delivery settled. Explain how broker DLX differs from app republishing.

**Exercise B — Succeeding on the Final Attempt.** Send `FLAKY-...`. Why do neither mode's recoverers run even though the handler threw exceptions twice?

**Exercise C — Missing Binding on Error Exchange.** In an isolated lab, remove the `order.failed` binding on `demo.retry.errors`. Analyze the consequences of relying solely on `RabbitTemplate.send` without `mandatory`/returns/confirms.

**Exercise D — Missing DLX.** In an isolated lab, create a source queue without a DLX and use the reject recoverer. Predict what happens and write a pre-deployment DLQ verification checklist.

**Exercise E — Broker Redelivery vs. Local Retry.** Compare `deliveryTag`/`redelivered` across three stateless attempts against one real `basicNack(requeue=true)`. Never leave infinite requeues running.

**Exercise F — Connection Lost Between Republish and ACK.** If the error queue already received the failed copy yet the original was not ACKed, what can the broker do? Propose idempotency for error consumers and an UNKNOWN state for lost confirms.

**Exercise G — Production Design.** Given 10 million events/day, 7-day failed-message retention, sensitive data, and partner-based routing, propose a recoverer, header security, retry/backoff, dead-lettering, confirms, monitoring, and replay workflow.

## 20. Self-Check Questions

**Question 1.** Does `RejectAndDontRequeueRecoverer` publish a copy of the message to the DLQ itself?

**Answer:** No. It triggers a reject-without-requeue decision; the **broker** dead-letters via DLX if topology is valid.

**Question 2.** Does `RepublishMessageRecoverer` require the work queue to have a DLX?

**Answer:** No. It uses `RabbitTemplate` to publish to an **error exchange**, requiring a matching binding and error queue.

**Question 3.** Does `maxAttempts(3)` mean three retries after the initial attempt?

**Answer:** No. It normally includes **one initial attempt + two retries**, totaling three attempts.

**Question 4.** Why does `redelivered=false` not prove the handler ran only once?

**Answer:** Stateless retry can invoke the handler across multiple attempts **within one broker delivery**.

**Question 5.** Do `x-death` and `x-exception-stacktrace` mean the same thing?

**Answer:** No. `x-death` reflects broker dead-letter history; `x-exception-stacktrace` is typically added by the republish recoverer for exception diagnostics.

**Question 6.** Does a successful republish guarantee the original delivery and error message are processed exactly-once?

**Answer:** No. Republish and original ACK are non-atomic; confirms/returns, idempotency, and reconciliation are still required.

**Question 7.** Why should you avoid unbounded `requeue=true` when a downstream dependency fails?

**Answer:** It can cause a hot loop, spiking CPU/logs with zero progress. Use bounded retry/backoff and terminal recovery.

**Question 8.** If the error exchange exists yet has no matching binding, what can happen?

**Answer:** The republished copy never reaches an error queue. Without detecting this via `mandatory`/returns/confirms, the container can still ACK the original once the recoverer returns.

**Question 9.** Why can't you apply the assumption “recoverer returning means ACK” to every `MANUAL` listener?

**Answer:** In `MANUAL` mode, the application must manage delivery acknowledgements itself across failure and recovery paths.

## 21. Key Takeaways

- **`MessageRecoverer` executes after retries exhaust**; it does not decide attempt counts or backoff itself.
- **`RejectAndDontRequeueRecoverer` → reject without requeue → broker DLX/DLQ** when routing is valid. **`RepublishMessageRecoverer` → app republishes to error exchange → container ACKs original** on a normal recovery return under `AUTO`.
- **Metadata differs between the two paths**: `x-death` records broker dead-letter history, whereas `x-exception-*`/`x-original-*` usually accompany republished messages.
- **Republish + ACK is not an atomic transaction.** Check publisher confirms/returns, timeouts/UNKNOWN outcomes, unroutable conditions, and idempotency.
- **Reliable retries require error classification, `maxAttempts`, backoff, proper ACKs, transactions/outbox, and observability**; no recoverer provides exactly-once processing on its own.
