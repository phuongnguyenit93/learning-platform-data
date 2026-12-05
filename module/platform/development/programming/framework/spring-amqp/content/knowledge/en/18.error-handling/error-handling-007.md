# ImmediateRequeueAmqpException and Intentional Requeue Requests

## 1. The Problem: Should a Failing Listener Redeliver the Message Immediately?

In the **SPRING_AMQP** module, producers use `RabbitTemplate` to send messages to an exchange; RabbitMQ picks target queues via routing keys and bindings; consumers use `@RabbitListener` for asynchronous processing. When a consumer method throws an exception, the broker and listener container must decide: **ACK, requeue, retry, or dead-letter**?

Consider an order-processing task:

1. `Order Service` publishes `OrderCreated(eventId=E101)`.
2. The message routes through an exchange and sits in queue `orders.process.q`.
3. `@RabbitListener` receives the delivery, but a transient condition is not ready yet.
4. The consumer wants to **put that exact delivery back onto the queue immediately**, rather than acknowledging success or sending it straight to a dead-letter queue (DLQ).

Spring AMQP provides **`ImmediateRequeueAmqpException`** to express this request to the listener container. Notably, it can **request a requeue even when the container is configured by default not to requeue on error**.

However, immediate requeueing easily creates hot loops if the error condition does not change. Therefore, it is a **delivery-control mechanism**, not a general-purpose retry solution.

### Lesson Objectives

After this lesson, you will be able to:

- Explain when `ImmediateRequeueAmqpException` is used and at which boundary it takes effect.
- Distinguish **broker nack/requeue** from **in-flight retry within one delivery** and **dead-lettering**.
- Understand the roles of `defaultRequeueRejected` and `AmqpRejectAndDontRequeueException`.
- Write a `@RabbitListener` that throws the exception to request intentional requeueing.
- Configure Spring Boot with RabbitMQ, exchanges, queues, bindings, and a DLQ, then observe redeliveries.
- Constrain immediate requeue usage to avoid hot loops, resource exhaustion, or duplicate processing.
- Choose backoff retries, DLQ/quarantine, or idempotency when business requirements grow more complex.

## 2. Choices When a Consumer Encounters an Error

Before using a specific exception, understand the possible outcomes of **a single delivery**.

| Decision | Semantics | What Can Happen Next? |
| --- | --- | --- |
| **ACK** | Consumer confirms the delivery is complete | Broker removes the delivery from the queue's pending work |
| **NACK/REJECT, requeue=true** | Consumer did not finish and asks the broker to make the message eligible for redelivery | Message may be delivered immediately to the same or another consumer |
| **NACK/REJECT, requeue=false** | Consumer refuses the delivery and does not want it returned to the source queue | Message may be dead-lettered if a valid DLX exists, or dropped |
| **In-listener retry** | Application re-invokes processing logic before returning the delivery to the broker | Still the same delivery; typically no broker redelivery yet |
| **Dead-letter/retry queue** | A delivery is routed to an error flow or delayed via topology | Can be inspected, delayed, and replayed per policy |

**`ImmediateRequeueAmqpException` corresponds to requesting "requeue=true" at the listener container/broker boundary**, where supported by the ACK mode and error handling. It does not tell Spring to sleep for a few seconds, does not increment a business retry counter, and does not create a DLQ.

```mermaid
flowchart TD
    P["RabbitTemplate publish"] --> E["Exchange"]
    E --> Q["Work queue"]
    Q --> L["@RabbitListener<br/>AUTO acknowledgement"]
    L --> OK{"Processing succeeded?"}
    OK -->|"Yes"| A["Container sends ACK"]
    OK -->|"Error needing immediate retry"| I["Throw ImmediateRequeueAmqpException"]
    I --> R["Container asks broker to requeue"]
    R --> Q
    OK -->|"Unprocessable error"| N["No requeue / reject"]
    N --> DLX["Dead-letter exchange if configured"]
    DLX --> DLQ["Dead-letter queue"]
```

### Why Is It Called "Intentional"?

For ordinary errors, the container can apply a **default** policy to decide whether to requeue or reject. With `ImmediateRequeueAmqpException`, **processing logic actively emits a signal**: *"I want the broker to make this delivery available again right now."*

That decision must come from understanding the **error's recoverability**, **retry cost**, **reordering risks**, and **safety of re-executing the message**.

## 3. What Is ImmediateRequeueAmqpException?

### 3.1. Package and Usage

Spring AMQP class:

```java
import org.springframework.amqp.ImmediateRequeueAmqpException;
```

Basic example:

```java
@RabbitListener(queues = "orders.process.q")
public void onOrder(String orderId) {
    if (dependencyBrieflyUnavailable()) {
        throw new ImmediateRequeueAmqpException(
                "Dependency not ready yet, requesting requeue"
        );
    }

    processOrder(orderId);
}
```

Here, `dependencyBrieflyUnavailable()` and `processOrder(...)` are illustrative methods. The exception is a **signal to the listener container**, not a direct call to `Channel.basicNack`.

In a standard **`AcknowledgeMode.AUTO`** listener container configuration:

1. The listener receives a delivery.
2. The handler method decides it cannot finish yet and throws `ImmediateRequeueAmqpException`.
3. The exception flows through the listener adapter/error-handling infrastructure.
4. The container recognizes the **requeue** request, even if the default policy is not to requeue.
5. The broker can redeliver the message.

**Scope note:** retry interceptors, custom error handlers, asynchronous listeners, MANUAL/NONE acknowledgement, and Spring AMQP versions can alter the exception's path. What you must verify is **whether the exception actually reaches the container and whether the delivery is actually requeued**.

### 3.2. What This Exception Does Not Do

`ImmediateRequeueAmqpException` **does not** automatically:

- Wait 1, 5, or 30 seconds before retrying.
- Limit how many times the message is redelivered.
- Guarantee the message goes to a different consumer.
- Fix schema-invalid JSON or recover a prolonged database outage.
- Create a dead-letter exchange or dead-letter queue.
- Commit a transaction or mark a business event processed.
- Preserve strict processing order relative to other messages.
- Provide exactly-once delivery or exactly-once side effects.

If a message cannot be processed due to **permanently malformed data**, immediate requeue is usually the wrong call: it repeats the exact same failure with no chance of self-healing.

## 4. How Does `defaultRequeueRejected` Affect Behavior?

The Spring AMQP listener container has the `defaultRequeueRejected` property, controlling default behavior when a listener throws an exception and the container must reject/nack the delivery.

In Spring Boot, you can configure the simple listener container:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
```

This prevents ordinary errors from **automatically requeueing infinitely**. Yet `ImmediateRequeueAmqpException` is an intentional override to that policy.

### Outcomes Table in AUTO Mode

Assuming the listener container runs in `AUTO`, with no retry interceptor altering the exception and no custom error handler swallowing it:

| Configuration / Exception | Expected Decision at Container Boundary |
| --- | --- |
| `defaultRequeueRejected=true` + regular exception | **Requeue** per default behavior |
| `defaultRequeueRejected=false` + regular exception | **Reject without requeue** |
| `defaultRequeueRejected=false` + `ImmediateRequeueAmqpException` | **Requests requeue** due to explicit signal |
| `defaultRequeueRejected=true` + `AmqpRejectAndDontRequeueException` | **No requeue** due to explicit signal |
| Listener completes normally | **ACK** |
| Consumer loses connection before ACK | Unacked delivery may be redelivered by broker |

This is the baseline rule of container exception handling, **not a guarantee across every configuration**. For example, retry advice may intercept the exception before the container sees it, and MANUAL ACK mode places ACK/NACK ownership on the application.

### Decision Flow

```mermaid
flowchart TD
    START["AUTO listener receives delivery"] --> EXEC["Run callback"]
    EXEC --> SUCCESS{"Callback returned normally?"}
    SUCCESS -->|"Yes"| ACK["Container ACK"]
    SUCCESS -->|"No"| KIND{"Exception type reaching container?"}
    KIND -->|"ImmediateRequeueAmqpException"| REQ["Requeue = true"]
    KIND -->|"AmqpRejectAndDontRequeueException"| NO["Requeue = false"]
    KIND -->|"Other exception"| DEFAULT{"defaultRequeueRejected?"}
    DEFAULT -->|"true"| REQ
    DEFAULT -->|"false"| NO
    REQ --> BROKER["Broker may redeliver"]
    NO --> DEAD["Dead-letter if DLX exists,<br/>or dropped"]
```

**Never wrap both special exceptions inside one another.** If an exception chain carries conflicting directives simultaneously, behavior depends on cause traversal and framework version. Pick **one clear decision** per error path, then verify with integration tests against your real configuration.

## 5. Distinguishing ImmediateRequeueAmqpException and AmqpRejectAndDontRequeueException

The two names are easily confused because both relate to requeueing with opposite meanings.

```java
import org.springframework.amqp.ImmediateRequeueAmqpException;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
```

| Criterion | `ImmediateRequeueAmqpException` | `AmqpRejectAndDontRequeueException` |
| --- | --- | --- |
| Intent | **Redeliver immediately** | **Do not return to source queue** |
| Typical use case | Transient condition likely to clear very soon | Invalid payload or unrecoverable error for this message |
| Effect on `defaultRequeueRejected` | Usually overrides default `false` to requeue | Usually overrides default `true` to prevent requeue |
| Broker action | Unacked delivery requeued via container NACK/REJECT | Reject/NACK without requeue |
| DLQ | Does not route to DLQ on its own | Can dead-letter if a valid DLX exists |
| Retry delay | No built-in delay | No retry on source queue |
| Main risk | **Hot loop**, starvation, load amplification | Message loss if DLX/error store is missing |

Classification example:

```java
public void consume(String payload) {
    if (payload.startsWith("invalid:")) {
        throw new AmqpRejectAndDontRequeueException(
                "Payload violates contract; route to DLQ"
        );
    }

    if (payload.startsWith("transient:")) {
        throw new ImmediateRequeueAmqpException(
                "Transient dependency unavailable"
        );
    }

    process(payload);
}
```

This snippet is conceptual. If `transient:` always throws, the message **will redeliver continuously**. To make it complete, ensure a recovery condition, retry cap, or transition to a delayed mechanism.

### Why Does Reject Without Requeue Need a DLX?

RabbitMQ only moves a message to a DLQ when a **dead-letter exchange**, routing/binding, and target queue are configured. Without a DLX, a message rejected without requeue **may be permanently discarded**.

Do not assume every message hitting `AmqpRejectAndDontRequeueException` automatically lands in a DLQ. Configure and observe both broker topology and consumer error handling.

## 6. How Does Broker Requeue Differ from In-Listener Retry?

A reliable system may need multiple retry tiers. Yet they differ in where the delivery is held and when control occurs.

### 6.1. Immediate Requeue via Broker

```text
Consumer A receives E101
    -> checks dependency, sees not ready
    -> throws ImmediateRequeueAmqpException
Listener container
    -> NACK/REJECT requeue=true
RabbitMQ
    -> marks message available for redelivery
    -> may deliver immediately to A or B
```

The new delivery may carry the `redelivered` flag. However, that flag **is not a retry counter**, does not replace an idempotency key, and does not guarantee a different consumer receives it next.

### 6.2. In-Application Retry

```text
RabbitMQ delivers E101 (one unacked delivery)
    -> Listener / Retry interceptor
       attempt 1: dependency 503
       wait backoff
       attempt 2: dependency 503
       wait backoff
       attempt 3: succeeds
    -> Container ACK
```

Here a retry interceptor re-invokes logic multiple times **without returning the delivery to the queue between attempts**. Spring Retry interceptors can configure `maxAttempts`, `backOffOptions`, and a `MessageRecoverer` using the appropriate API.

**If you add listener retry advice**, `ImmediateRequeueAmqpException` thrown by the listener may be caught/handled by the retry interceptor first instead of immediately triggering a broker requeue. When combining them, clarify **which layer owns retries** and test the full path from exception to container.

### 6.3. Delayed Queue-Based Retry

A topology can separate work queue, retry queue, and DLQ:

```mermaid
flowchart LR
    P["Producer"] --> Q["Work queue"]
    Q --> C["Consumer"]
    C -->|"Recoverable error"| R["Retry queue<br/>TTL or delayed mechanism"]
    R -->|"After delay<br/>per topology"| Q
    C -->|"Attempts exhausted / permanent error"| DLQ["DLQ / quarantine"]
    C -->|"Success"| OK["ACK"]
```

This is a **semantic diagram**, not something automatically achieved with `ImmediateRequeueAmqpException` alone. Delayed retry paths generally require republish/dead-letter/routing mechanics, message age policies, attempt counting, deduplication, and observability. When using TTL + DLX, configure exchanges/bindings/queues carefully and prevent uncontrolled dead-letter cycles.

### Choosing a Retry Mechanism

| Scenario | Option to Evaluate | Why |
| --- | --- | --- |
| A resource lock will release almost immediately, multiple workers and broker have headroom | **Immediate requeue**, used very cautiously | Proceeds without blocking a consumer thread, though prone to hot loops |
| DB/HTTP fails transiently for seconds or minutes | **Retry with backoff** | Reduces downstream spam and protects resources |
| API rate-limited with `Retry-After` | **Controlled delay** | Avoids worsening rate-limit pressure |
| Schema-invalid JSON, missing required fields | **Reject without requeue → DLQ/quarantine** | Immediate retry cannot fix the payload |
| Side effect committed but consumer lost ACK | **Idempotency / deduplication** | Redelivery can trigger duplicate execution |
| Processing must wait for another event to arrive | **Event-driven/workflow wait condition** | Continuous requeueing is a poor waiting mechanism |

## 7. When Is Immediate Requeue an Intentional Decision?

A fitting use case must satisfy **several conditions**:

1. **Truly brief error:** evidence that the condition changes very quickly.
2. **Immediate retry adds value:** not a situation guaranteed to keep failing for minutes.
3. **Controlled load:** broker, consumers, and downstream can absorb extra deliveries.
4. **Bound or exit path:** never let messages loop forever; transition to delay/DLQ.
5. **Idempotent logic:** the same message can safely run multiple times.
6. **Observability:** visibility into redelivery rate, errors, CPU, unacked count, and message age.

For example, if one worker holds a brief distributed lock and another worker just released it, requeueing might let a worker pick it up right after. Still, **RabbitMQ does not guarantee delivery to a different consumer**, so if the lock remains held, immediate requeueing can cause a storm.

### When Not to Use It

- Database maintenance lasting 30 minutes.
- Partner API returning HTTP 429 with an explicit retry window.
- Message contains unparseable JSON.
- Payment command failing due to insufficient balance.
- Consumer does not know whether duplicate execution is safe.
- Per-customer completion order is required and requeueing can reorder messages.
- Needing long-term message retention for audit without a DLQ/outbox.

**An exception with "Immediate" in its name is not a universal retry strategy.** Use it only when requesting the broker to requeue **right at the current processing boundary**.

## 8. Spring Boot Demo: One Requeued Failure, One Routed to DLQ

The lab aims to observe three messages:

- `transient:job-101`: first time the listener intentionally throws `ImmediateRequeueAmqpException`, second time it succeeds.
- `invalid:job-102`: listener throws `AmqpRejectAndDontRequeueException`, message goes to the DLQ when topology is valid.
- `ok:job-103`: listener succeeds and container ACKs.

To simulate a recoverable transient case, the lab uses an **in-memory receive counter**. This is **not** a durable retry counter for production: process restarts wipe the counter, and a message could keep requeueing after a restart.

### 8.1. Setup

Requirements:

- Java 17+.
- Spring Boot project with `spring-boot-starter-amqp` and compatible Spring AMQP version.
- Local RabbitMQ, e.g., a container with Management UI.
- Maven or Gradle.

Start RabbitMQ if no broker is running on those ports:

```bash
docker run -d --name rabbitmq-requeue-lab \
  -p 5672:5672 -p 15672:15672 rabbitmq:4-management
```

Management UI: `http://localhost:15672`, default local login `guest/guest`. Production requires dedicated accounts and secrets, never this lab configuration.

Maven dependency in the Spring Boot project:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

When running the app inside another Docker container, `localhost` inside the app **does not point to the RabbitMQ container**. Use the service name/hostname on the Docker network.

### 8.2. Listener and Publisher Configuration

File `src/main/resources/application.yml`:

```yaml
spring:
  application:
    name: immediate-requeue-lab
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
      simple:
        acknowledge-mode: auto
        concurrency: 1
        prefetch: 1
        default-requeue-rejected: false
        retry:
          enabled: false
```

Configuration choices explained:

- `acknowledge-mode: auto`: container decides ACK/REJECT when the callback returns or throws.
- `default-requeue-rejected: false`: ordinary errors do not requeue, **highlighting the explicit override of `ImmediateRequeueAmqpException`**.
- `prefetch: 1`: at most one unacked delivery per consumer, making each turn easy to observe.
- `concurrency: 1`: single consumer for readable logs, **not optimized for throughput**.
- `retry.enabled: false`: lab omits retry advice before the container so the exception's direct broker requeue is visible.
- Publisher confirms/returns are enabled for send-side reliability; the example omits full callbacks since the focus is consumer requeueing.

**Setting `default-requeue-rejected=false` without creating a DLX/DLQ** risks losing rejected messages. Therefore the topology below declares a DLX and target queue.

### 8.3. Declaring Exchange, Queue, Binding, and DLQ

File `RequeueTopology.java`:

```java
package com.example.requeue;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RequeueTopology {

    public static final String EXCHANGE = "lab.requeue.events";
    public static final String WORK_QUEUE = "lab.requeue.work.q";
    public static final String ROUTING_KEY = "jobs.process";

    public static final String DLX = "lab.requeue.dlx";
    public static final String DLQ = "lab.requeue.dead.q";
    public static final String DEAD_KEY = "jobs.dead";

    @Bean
    DirectExchange workExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    DirectExchange deadLetterExchange() {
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
                .with(ROUTING_KEY);
    }

    @Bean
    Binding deadBinding(
            @Qualifier("deadQueue") Queue queue,
            @Qualifier("deadLetterExchange") DirectExchange exchange) {

        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(DEAD_KEY);
    }
}
```

Key notes:

- `DirectExchange` matches binding keys directly against routing keys.
- Work queue is durable; holding unacked/ready messages does not imply exactly-once.
- The DLX must have a binding to the DLQ; otherwise rejected non-requeued messages can be lost from processing.
- In production, dead-letter topology can be managed via RabbitMQ **policies** so operations can adjust routing without redeclaring queues.
- Do not change `x-dead-letter-exchange` on an existing queue expecting RabbitMQ to update arguments automatically; `PRECONDITION_FAILED` may occur.
- Standard Spring Boot `RabbitAdmin` declares topology beans when opening the RabbitMQ connection.

### 8.4. `@RabbitListener` Intentionally Requeueing Once in the Lab

File `RequeueDemoListener.java`:

```java
package com.example.requeue;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.ImmediateRequeueAmqpException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RequeueDemoListener {

    private final ConcurrentMap<String, AtomicInteger> receiveCounts =
            new ConcurrentHashMap<>();

    @RabbitListener(queues = RequeueTopology.WORK_QUEUE)
    public void handle(Message message) {
        String payload = new String(
                message.getBody(),
                StandardCharsets.UTF_8
        );

        int attempt = receiveCounts
                .computeIfAbsent(payload, key -> new AtomicInteger())
                .incrementAndGet();

        boolean redelivered =
                message.getMessageProperties().isRedelivered();

        System.out.printf(
                "[RECEIVE] payload=%s attempt=%d redelivered=%s%n",
                payload, attempt, redelivered
        );

        if (payload.startsWith("invalid:")) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid payload, do not requeue: " + payload
            );
        }

        if (payload.startsWith("transient:") && attempt == 1) {
            throw new ImmediateRequeueAmqpException(
                    "Simulated transient error: requesting immediate broker requeue"
            );
        }

        System.out.println("[SUCCESS] processed: " + payload);
    }
}
```

Here there are three branches:

1. `invalid:...` → explicit **no requeue** → DLQ receives message if broker reject/dead-letter executes.
2. `transient:...` on **first delivery** → explicit **immediate requeue**.
3. `transient:...` on subsequent delivery or `ok:...` → completes normally → container **ACKs**.

**The `receiveCounts` counter is purely an illustration tool.** It groups every message with the same payload under one key, is not persisted to a DB, and is not shared across instances. Never use this as a production retry counter or idempotency check. Reliable tracking requires a message ID or business event ID paired with a durable retry policy.

Because the callback takes `org.springframework.amqp.core.Message`, the example decodes raw UTF-8 bytes manually. With real JSON DTOs, configure a compatible message converter and validation; conversion errors can surface **before the method is called**.

### 8.5. Producer Publishing via RabbitTemplate

File `RequeueDemoPublisher.java`:

```java
package com.example.requeue;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class RequeueDemoPublisher {

    private final RabbitTemplate template;

    public RequeueDemoPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publishSamples() {
        publish("transient:job-101");
        publish("invalid:job-102");
        publish("ok:job-103");
    }

    public void publish(String payload) {
        template.convertAndSend(
                RequeueTopology.EXCHANGE,
                RequeueTopology.ROUTING_KEY,
                payload
        );

        System.out.println("[PUBLISH] " + payload);
    }
}
```

The producer knows only the exchange, routing key, and payload. **It does not control consumer ACKs or requeues.** Returning from `convertAndSend` alone does not prove the broker persisted the message or that the listener finished processing it.

### 8.6. Starting the Application

File `RequeueDemoApplication.java`:

```java
package com.example.requeue;

import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
@EnableRabbit
public class RequeueDemoApplication {

    public static void main(String[] args) {
        SpringApplication.run(RequeueDemoApplication.class, args);
    }

    @Bean
    ApplicationRunner publishDemo(RequeueDemoPublisher publisher) {
        return args -> publisher.publishSamples();
    }
}
```

Run from the Maven project directory:

```bash
./mvnw spring-boot:run
```

On Windows PowerShell:

```powershell
.\mvnw.cmd spring-boot:run
```

When Spring boots, the `Queue`/`Exchange`/`Binding` beans are declared per admin config, the listener registers, and the runner publishes the three messages.

**Log ordering is not strictly deterministic** due to asynchronous publishing and consuming. On a clean lab run, output may resemble:

```text
[PUBLISH] transient:job-101
[PUBLISH] invalid:job-102
[PUBLISH] ok:job-103

[RECEIVE] payload=transient:job-101 attempt=1 redelivered=false
... ImmediateRequeueAmqpException ...
[RECEIVE] payload=transient:job-101 attempt=2 redelivered=true
[SUCCESS] processed: transient:job-101

[RECEIVE] payload=invalid:job-102 attempt=1 redelivered=false
... AmqpRejectAndDontRequeueException ...

[RECEIVE] payload=ok:job-103 attempt=1 redelivered=false
[SUCCESS] processed: ok:job-103
```

Depending on requeue policy, broker state, and message arrival timing, delivery order can vary; a requeued message may be placed near the head of the queue and delivered promptly. **Do not rely on the log order above as a delivery-order guarantee.**

### 8.7. Verification Results

With a clean lab broker, no competing consumers, and working topology:

| Message | Listener Behavior | Expected Outcome |
| --- | --- | --- |
| `transient:job-101` | Attempt 1 throws `ImmediateRequeueAmqpException`, attempt 2 succeeds | Redelivered; then ACKed, does not enter DLQ |
| `invalid:job-102` | Throws `AmqpRejectAndDontRequeueException` | Not requeued; enters DLQ if dead-lettering succeeds |
| `ok:job-103` | Returns normally | Container ACK |
| `lab.requeue.work.q` | All three messages processed | Ready/Unacked typically drop to 0 |
| `lab.requeue.dead.q` | No consumer reading DLQ | Expected to hold 1 failed message |

Open `http://localhost:15672` to inspect queues, consumer counts, deliver/ack/redelivery rates, and the DLQ. If consumers run quickly, you might miss the `Ready` state in a snapshot; combine payload-keyed logs with time-series metrics.

**Every launch of `ApplicationRunner` publishes three more messages.** Because the counter lives in RAM, a second run may behave differently if stale messages remain in the queue. Draw exact count conclusions only in an isolated lab with known initial state.

## 9. What Happens Inside the Listener Container?

### 9.1. AUTO Mode: Container Decides Requeue

Illustrative sequence:

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Spring Listener Container
    participant L as @RabbitListener
    B->>C: basic.deliver(E101)
    C->>L: handle(E101)
    L-->>C: throw ImmediateRequeueAmqpException
    C-->>B: reject/nack with requeue=true
    B->>C: redeliver E101 (possibly immediately)
    C->>L: handle(E101)
    L-->>C: returns normally
    C-->>B: basic.ack
```

In `AUTO` mode, the application throws an exception while the container performs **ACK/NACK at the AMQP layer**. This differs from calling `Channel` ACK/NACK directly via the RabbitMQ Java client.

### 9.2. MANUAL Mode: Do Not Use Exceptions to Replace Channel Calls

With `AcknowledgeMode.MANUAL`, the application normally owns ACKing/NACKing a specific delivery. To requeue intentionally, call `Channel.basicNack(...)` or `basicReject(...)` accordingly.

Illustrative MANUAL listener pattern:

```java
@RabbitListener(
    queues = "orders.manual.q",
    ackMode = "MANUAL"
)
public void consume(
        org.springframework.amqp.core.Message message,
        com.rabbitmq.client.Channel channel) throws java.io.IOException {

    long tag = message.getMessageProperties().getDeliveryTag();

    if (shouldRequeue(message)) {
        channel.basicNack(tag, false, true);
        return;
    }

    if (isInvalid(message)) {
        channel.basicReject(tag, false);
        return;
    }

    process(message);
    channel.basicAck(tag, false);
}
```

This is an illustrative snippet: `shouldRequeue(...)`, `isInvalid(...)`, and `process(...)` must be implemented.

- `basicNack(tag, false, true)`: asks the broker to requeue the delivery.
- `basicReject(tag, false)`: rejects without requeue.
- `basicAck(tag, false)`: confirms successful delivery.
- Pick **exactly one** outcome per delivery.
- ACK/NACK must run on the **exact channel that received the delivery tag**.

**Do not apply the advice "just throw `ImmediateRequeueAmqpException` everywhere" to MANUAL mode.** Error handlers and container settings can affect unacked deliveries; use explicit ACK/NACK or verify the exact framework behavior supported.

### 9.3. NONE Mode: No Unacked Delivery to Requeue Safely

`AcknowledgeMode.NONE` typically uses RabbitMQ auto-ack, meaning the broker considers the delivery complete without waiting for consumer acknowledgement. If the application fails, you cannot rely on `ImmediateRequeueAmqpException` to recover a message the broker already considers done.

For important workloads, use **AUTO or MANUAL** with explicit error handling, redelivery safety, and idempotency.

## 10. Why Can Immediate Requeue Create a Hot Loop?

Suppose a dependency goes down for 10 minutes while the listener throws `ImmediateRequeueAmqpException` on every attempt:

```text
RabbitMQ delivers E101
    ↓
Consumer: dependency unavailable
    ↓
ImmediateRequeueAmqpException
    ↓
Broker requeues E101
    ↓
RabbitMQ redelivers E101
    ↓
Consumer: dependency still unavailable
    ↓
... repeats with zero delay
```

Possible consequences:

- Application and broker CPU and network spike sharply.
- Logs fill up with the same exception.
- Other messages get delayed while consumers spin on a failing message.
- Processing order gets scrambled by redeliveries.
- Failing APIs/databases receive extra load instead of time to recover.
- Quorum queues may enforce **delivery limits/poison-message handling** that dead-letter or drop messages after repeated deliveries, depending on version/config.

### 10.1. Nothing Guarantees the Next Retry Will Be Better

RabbitMQ may redeliver to the very same consumer almost instantaneously. A failure **does not become recoverable** just because the message took another lap through the broker.

Therefore, use immediate requeue only when:

- The error condition can clear rapidly, **not a prolonged dependency outage**.
- There is a way to bound the loop or fall back to a delayed mechanism.
- Alerts fire when redelivery rates climb.
- Logic is idempotent because duplicate side effects can still occur.

### 10.2. Capping Attempts and Adding Delay

`ImmediateRequeueAmqpException` has no parameters like `maxAttempts=5` or `delay=30s`. To cap retries, place logic outside it:

- A Spring Retry interceptor with finite attempts/backoff and an appropriate recoverer.
- A retry queue with TTL/return routing after a delay.
- Broker-supported delayed delivery features where available.
- A scheduler/job store or stateful business workflow.

**Never use the demo's `ConcurrentHashMap` as a production retry counter.** When consumers restart or run across multiple replicas, an in-memory map becomes inconsistent. For reliable attempt tracking, use durable, observable state.

## 11. What Does Not Happen When a Message Is Merely Requeued?

Several metadata fields and mechanics are often misunderstood:

### 11.1. Requeueing Does Not Increment `x-death`

Headers such as `x-death` primarily record **dead-lettering** history. If a delivery is simply NACKed with `requeue=true` and redelivered within the same queue, **do not rely on `x-death` to count those requeue loops**.

With quorum queues, the broker may expose `x-delivery-count` and delivery limits; details depend on RabbitMQ version and queue type. Do not assume this counter exists uniformly on classic queues.

### 11.2. The Redelivered Flag Is Not an Attempt Counter

You can read:

```java
boolean redelivered =
        message.getMessageProperties().isRedelivered();
```

This flag tells you the broker marked the delivery as redelivered. It **does not tell you how many attempts occurred** and does not catch every kind of duplicate: a producer may republish the same business event with a brand-new message ID.

### 11.3. Requeue Does Not Mean Republished by the Producer

`ImmediateRequeueAmqpException` controls **a message already sitting in the work queue and being consumed**. It does not re-invoke `RabbitTemplate.convertAndSend(...)` and does not ask the producer to emit a new message.

Distinguish clearly:

| Action | Where It Originates |
| --- | --- |
| Requeue delivery requested by consumer | Broker and consumer channel |
| Republish an event after missing confirm | Producer |
| Republish to retry exchange/queue | Application/recoverer/topology |
| Dead-letter on reject/expire/delivery-limit | Broker per queue policy |

All of them can result in **the same business event being processed again**, yet their causes, ordering, and metadata differ.

## 12. Relationship with Publisher Confirms and Idempotency

A producer may have received a **publisher confirm ACK** for message E101 long beforehand. Later, the consumer throws `ImmediateRequeueAmqpException` dozens of times.

**The broker does not revoke a publisher confirm** just because the listener failed. Publisher confirms only verify that the broker accepted the publish under confirm rules; consumer ACK/requeue is a separate boundary.

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as RabbitMQ
    participant C as Consumer
    participant D as Database
    P->>B: publish(E101)
    B-->>P: publisher confirm ACK
    B->>C: deliver E101
    C-->>B: requeue (ImmediateRequeueAmqpException)
    B->>C: redeliver E101
    C->>D: update order
    D-->>C: commit
    C-->>B: consumer ACK
```

### When Can Duplicate Side Effects Still Happen?

Suppose a consumer updates the DB successfully, but a network drop prevents the ACK from reaching the broker. The message can redeliver and run again, even though the producer received a confirm earlier.

Defenses:

1. Attach a unique **`eventId`/`commandId`** at the producer.
2. Persist processed IDs and business state within a single appropriate DB transaction.
3. Enforce unique constraints or deduplication logic to prevent repeated side effects.
4. When the same ID arrives again, detect completion and ACK per business rules.
5. Alert when redelivery or retry counts cross thresholds.

For producers that both write to a DB and publish, `@Transactional` on a Java method **does not automatically make** a DB commit and a RabbitMQ publish into a single atomic distributed transaction. When durability is required, consider a **transactional outbox**.

## 13. Error Handlers and Advice Chains Can Change Outcomes

### 13.1. ConditionalRejectingErrorHandler

Spring AMQP listener containers have an error handler, typically using strategies that identify **unrecoverable fatal errors**. Certain data-conversion and argument-mapping errors may be treated as fatal: unparseable JSON bodies, missing required headers, mismatched parameter types, etc.

In default error paths, such failures can be converted into **reject without requeue** to keep poison messages from looping forever. Exact details vary by version and configuration.

**Do not assume `ImmediateRequeueAmqpException` applies to errors occurring before the business method runs.** If conversion fails before `@RabbitListener` is called, method code never gets the chance to throw it.

To handle parse/schema errors specifically, configure the error handler, converter, or quarantine logic at the appropriate layer.

### 13.2. Retry Interceptor Between Listener and Container

When retry is enabled on the Spring listener factory, the flow can look like:

```text
RabbitMQ delivery
    -> Listener container
        -> Retry advice / interceptor
            -> Business listener
        -> MessageRecoverer if attempts exhausted
    -> Container ACK/REJECT/REQUEUE per final outcome
```

If the business listener throws `ImmediateRequeueAmqpException`, the advice may:

- Re-run business logic within the same delivery.
- Apply backoff.
- Rethrow or hand off to the recoverer once attempts are exhausted.

Therefore, **never judge by exception name alone that the broker will redeliver exactly once**. Test through the real configuration including retry advice, error handler, ack mode, and DLX.

### 13.3. MessageRecoverer After Retries

A `MessageRecoverer` can:

- Reject without requeue after exhausting attempts.
- Republish to an error-handling exchange/queue.
- Request requeue if that is the chosen strategy.

These options have different durability and observability trade-offs. Notably, **republishing via a recoverer** differs from **broker requeueing of the same delivery**. Know when the source message is ACKed and when the downstream publish is confirmed.

## 14. Key Test Cases

### Test A — Ordinary Exception with `defaultRequeueRejected=false`

1. Keep `default-requeue-rejected=false`, AUTO acknowledgement, and a work queue with a DLX.
2. Add a listener branch throwing `IllegalArgumentException`.
3. Send a matching message.
4. Observe the message is rejected without requeueing and can enter the DLQ.

**Conclusion:** ordinary exceptions do not explicitly request requeueing; the container applies its default policy.

### Test B — `ImmediateRequeueAmqpException` Overriding Default Policy

1. Keep the same configuration above.
2. Send `transient:job-101`.
3. On attempt 1, listener throws `ImmediateRequeueAmqpException`.
4. Observe broker redelivery despite `defaultRequeueRejected=false`.
5. On attempt 2, listener succeeds and container ACKs.

**Conclusion:** this special exception intentionally requests requeueing in AUTO mode.

### Test C — `AmqpRejectAndDontRequeueException`

1. Send `invalid:job-102`.
2. Listener throws `AmqpRejectAndDontRequeueException`.
3. Inspect the DLQ, event ID, and error cause.
4. Verify there is no infinite redelivery loop.

**Conclusion:** permanent errors need an exit path instead of blind requeueing.

### Test D — Hot Loop

On an **isolated lab queue**, create a branch that always throws `ImmediateRequeueAmqpException`. Run it for a controlled window and be ready to stop the consumer.

Observe logs, delivery/redelivery rates, and CPU. Then **stop the consumer**, fix the logic, and restart. Never run this fault test on a production queue.

**Conclusion:** immediate requeue has no automatic backoff.

### Test E — Adding Retry Advice

Enable Spring listener retries with finite `maxAttempts` and backoff in a separate lab build. Compare how many times the **business method** executes versus how many times the broker **redelivers**.

**Conclusion:** application retry and broker requeue are two distinct layers; do not add counts naively without defining how each is tracked.

### Test F — Two Consumers on One Queue

Have consumers A and B both subscribe to `lab.requeue.work.q`. Request a requeue from A.

**Never assume B is guaranteed to receive the message.** The broker may redeliver to A, B, or schedule according to current consumer/channel state. If strict ownership coordination is needed, design an explicit mechanism.

## 15. Observability: What to Measure to Spot Harmful Requeues?

| Metric | Question It Answers | Warning Sign |
| --- | --- | --- |
| Delivery rate | How many deliveries/sec is the broker sending? | Spikes unrelated to new event volume |
| Redelivery rate | Are messages continually redelivering? | Sustained high redelivery rate |
| Ready/Unacked | Is backlog waiting or held by consumers? | Abnormal Unacked/Ready oscillations |
| Listener error count | Which branch is failing? | Same exception repeating rapidly |
| DLQ length | Are messages leaving work queue via dead-lettering? | Rapid growth with nobody investigating |
| Processing latency | How long do business callbacks take? | Rising due to overloaded downstream |
| Broker/client CPU & network | Is requeueing creating a hot loop? | Sharp spike while business throughput stalls |
| Unique business event IDs completed | How many **distinct** jobs actually finished? | Flat while deliveries climb |
| Quorum delivery count/limit (if applicable) | Is a message nearing poison-handling cutoff? | Risk of unexpected dead-letter/drop |

Log **`eventId`**, queue, routing key, attempt count via a proper tracker, `redelivered` flag, exception type, and processing duration. Avoid logging entire payloads if they contain personal data or secrets.

Desired log example:

```text
time       eventId  queue                phase       outcome
10:00:01   E101     lab.requeue.work.q   received    first-attempt
10:00:01   E101     lab.requeue.work.q   decision    immediate-requeue
10:00:01   E101     lab.requeue.work.q   redelivered true
10:00:02   E101     lab.requeue.work.q   completed   ack
10:00:03   E102     lab.requeue.work.q   rejected    DLQ
```

Timestamps are illustrative. When the broker requeues and another consumer grabs the message immediately, dashboards may not show a distinct `Ready` phase.

## 16. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Throwing `ImmediateRequeueAmqpException` yet message never returns | NONE/MANUAL ACK mode lacks expected NACK path; error handler/advice altered outcome | Inspect listener factory, container logs, ACK mode, and exception chain |
| Message loops endlessly, CPU/logs spike | Immediate requeue without backoff, non-self-healing error | Stop consumer cleanly; use bounded retry/backoff or DLQ |
| `defaultRequeueRejected=false` yet redeliveries still happen | Explicit requeue exception or connection lost before ACK | Check `ImmediateRequeueAmqpException`, `redelivered` flag, and container logs |
| Failed message missing from DLQ | Only requeued rather than dead-lettered, or wrong DLX/binding | Distinguish reject-no-requeue from requeue; verify topology |
| `x-death` does not grow despite many redeliveries | `x-death` tracks dead-lettering, not every requeue | Use redelivery metrics and queue-type-appropriate counters |
| Requeued message picked up by another consumer | Competing consumers | Design for idempotency; do not assume consumer affinity |
| Processing order differs from publish order | Requeue, concurrency, prefetch | Reassess ordering requirements and choose appropriate mechanisms |
| Spring Retry enabled and listener calls differ from broker deliveries | Retry interceptor runs within a single delivery | Separate in-process attempts from broker redeliveries |
| Quorum queue sends message to DLQ despite code always requeueing | Delivery limit / poison handling per version/policy | Inspect `x-delivery-count`, queue type, and active limits |
| Listener method never runs, yet error handler reports errors | Conversion/argument binding failed before method call | Check converter, schema, custom fatal exception strategy |
| Duplicate side effects after callback previously succeeded | ACK lost after DB commit or producer published duplicates | Idempotency via business ID and DB transactions |
| Producer got confirm ACK yet listener still fails | Publisher confirm and consumer ACK are independent | Monitor DLQ/retry and business completion separately |

## 17. Pre-Production Checklist

1. **Is this exception truly necessary?** If you want to wait a few seconds, retry with backoff is usually better.
2. **Which ACK mode?** AUTO is the primary target for this special exception; MANUAL needs explicit ACK/NACK logic.
3. **Is retry advice active?** The interceptor may catch the exception before it reaches the container.
4. **Does the error recover rapidly?** Is there evidence rather than mere hope?
5. **Is there a stopping threshold?** Where do repeatedly requeued messages go, and who gets alerted?
6. **Is there a DLQ/quarantine?** Do invalid messages have an inspection path instead of silent drops?
7. **Does idempotency protect side effects?** Are consumer restarts/redeliveries safe from duplicate effects?
8. **Do quorum poison-message limits apply?** Never assume infinite requeueing keeps messages forever.
9. **Does monitoring separate deliveries from business completion?** Rising deliveries do not mean work is finishing.
10. **Tested on real broker/versions?** Verify ACK, redelivery, error handler, and retry behavior.

## 18. Summary

**`ImmediateRequeueAmqpException` is an intentional signal telling the Spring AMQP listener container to ask RabbitMQ to requeue an incomplete delivery**, even when `defaultRequeueRejected=false` in supported modes.

```text
Very brief transient error
    -> throw ImmediateRequeueAmqpException
    -> container asks broker to requeue
    -> may redeliver immediately
    -> listener reprocesses; requires idempotency

Unrecoverable error with the same payload
    -> reject without requeue
    -> DLX/DLQ if topology is valid

Transient error needing recovery time
    -> retry with backoff / delayed queue
    -> cap attempts and monitor
```

Distinguish clearly:

- **Immediate requeue:** returns the message to the broker for redelivery.
- **Retry interceptor:** re-runs processing within the same delivery per application policy.
- **Dead-letter:** routes the message to an error flow rather than requeueing on the same queue.
- **Publisher confirm:** confirms broker acceptance of a publish, **not** consumer completion.
- **Consumer ACK:** confirms delivery completion per business/container logic.
- **Business completion:** business state must be controlled by the application using transactions, idempotency, and end-to-end tracking.

With Spring AMQP, RabbitMQ, and `@RabbitListener`, a reliable system needs to know not just **when to requeue**, but also **when not to requeue immediately** to avoid infinite loops, unfair starvation, duplicate data, and cascading failures.

### Official References

- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html)
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Listener Retry](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
