# Impact of Blocking Retries on Consumers and Prefetch

In an order-processing system, a consumer picks up a job from RabbitMQ and calls a billing API. The API temporarily returns HTTP 503. If Spring AMQP performs **in-listener retries with wait intervals between attempts**, the consumer can hold one message for several seconds even though the actual business call takes only tens of milliseconds. During that window, messages already dispatched by the broker under **prefetch** can sit **unacknowledged**, while newer messages are delayed or left waiting for another consumer.

This is the lesson **“Impact of Blocking Retries on Consumers and Prefetch”** in the **Message Retries** chapter of the **SPRING_AMQP** module. It explores how to combine `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, consumer acknowledgements, Spring Retry, dead-lettering, transactions, and observability to build reliable asynchronous processing **without accidentally exhausting consumer capacity when downstream fails**.

After this lesson, you will be able to:

- Explain how **blocking retry** holds the listener execution thread and why it differs from **broker redelivery**.
- Distinguish `prefetchCount`, consumer count, active handler invocations, `messages_unacknowledged`, and `messages_ready` backlog.
- Estimate the impact of `maxAttempts`, backoff, and concurrency on latency, throughput, and deliveries prefetched to consumers.
- Compare `SimpleMessageListenerContainer` (SMLC) with `DirectMessageListenerContainer` (DMLC) when handlers block for long durations.
- Configure bounded retries via Spring Boot or `RetryInterceptorBuilder` and handle attempt exhaustion.
- Decide when to keep retries short in-process vs. moving to **delayed/broker-level retries** to free consumers.
- Write tests and dashboards to detect consumer starvation, rising unacked counts, poison-message loops, and duplicate processing risks.

> **Scope:** Examples target Java 17+, Spring Boot 3.x, Spring AMQP 3.x, Spring Retry, and RabbitMQ over AMQP 0-9-1. Exact behavior depends on version, queue type, acknowledge mode, listener factory, and broker configuration. Intentionally injected failures should run only on a practice broker/vhost; never disrupt production queues holding live data.

## 1. Normal Flow: Broker Delivers Message, Container Processes and ACKs

A simple architecture:

```mermaid
flowchart LR
    P[Producer<br/>RabbitTemplate] -->|charge.request| X[Direct exchange<br/>payments.commands.x]
    X -->|binding charge.request| Q[(payments.commands.q)]
    Q -->|basic.deliver| LC[Spring AMQP<br/>listener container]
    LC -->|invoke| H[@RabbitListener<br/>Charge handler]
    H -->|HTTP/DB| DS[Downstream]
    LC -.ACK on successful handling.-> Q
```

With Spring's `AcknowledgeMode.AUTO`:

1. RabbitMQ delivers a message to a consumer subscribed to the queue.
2. The listener container receives the delivery, converts the payload, and invokes the handler.
3. The handler succeeds; the container sends a **consumer ACK** to the broker.
4. The broker removes the acknowledged delivery from the queue per queue semantics.

If the handler fails, the container or advice chain can apply retry, requeue, reject, or a recoverer. **Spring's `AUTO` is not RabbitMQ's `autoAck=true`**: while processing is incomplete, the message typically remains unacknowledged.

### 1.1. Four Concepts Often Confused

| Concept | Example | What does it measure/bound? |
| --- | --- | --- |
| **Consumer concurrency** | Two SMLC consumers or two DMLC consumers per queue | How many threads/consumers can process deliveries in parallel. |
| **Prefetch / QoS** | `prefetchCount=20` | Maximum unACKed deliveries the broker can dispatch ahead per consumer in standard setups. |
| **Active handlers** | One consumer calling an API | Work actually being executed at a given instant. |
| **Unacked deliveries** | Broker displays `messages_unacknowledged=40` | Deliveries dispatched for which the broker has not yet received an ACK; includes actively running messages plus prefetched ones waiting on the consumer side. |

**Prefetch 20 does not turn one consumer into 20 parallel processing threads.** With standard synchronous listeners, one consumer runs only one handler call at a time; remaining prefetched deliveries sit waiting on the client/container.

### 1.2. How Does RabbitMQ Apply `basic.qos`?

In RabbitMQ AMQP 0-9-1, standard prefetch limits apply **per consumer**, rather than acting simply as a whole-application global cap. Spring containers configure `prefetchCount`/`basic.qos`; setting `globalQos=true` or sharing a channel across multiple consumers changes the scope of that limit and carries different overhead.

A handy estimate for **one queue, prefetch P, and C independent consumers**:

\[
\text{max unACKed deliveries (approx.)} \le C \times P
\]

This is the steady-state dispatch ceiling, **not the number of messages always in RAM**, nor throughput. Actual totals depend on queue type, consumer/channel setup, ACK mode, global QoS, and broker conditions.

## 2. What Is Blocking Retry?

**Blocking retry** occurs when retry logic keeps the listener invocation/execution thread and re-runs the work after a wait interval. For example, Spring Retry's `RetryOperationsInterceptor` with `ExponentialBackOffPolicy` typically waits by sleeping/blocking the thread between attempts.

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Consumer thread
    participant API as Downstream API
    B->>C: Deliver E-101 (unACKed)
    C->>API: Attempt 1
    API-->>C: HTTP 503
    Note over C: Backoff 1 second (thread waits)
    C->>API: Attempt 2
    API-->>C: HTTP 503
    Note over C: Backoff 2 seconds (thread waits)
    C->>API: Attempt 3
    API-->>C: OK
    C-->>B: Consumer ACK E-101
```

In the example above:

- There is **only one AMQP delivery** from the broker for `E-101` across all three API calls.
- There is **only one ACK** after processing succeeds.
- The broker continues to treat the message as **unacked** while the consumer waits during backoff.
- Other prefetched messages must wait for the consumer to become free again.

`maxAttempts=3` in standard Spring Retry configuration **includes the initial attempt**, not “three retries plus one initial attempt”. If all fail, the interceptor delegates to a recoverer or throws so the container decides ACK/requeue/reject.

### 2.1. Blocking Retry Is Not Requeue/Redelivery

| Criterion | In-process blocking retry | Broker requeue/redelivery | Delayed retry via queue or scheduler |
| --- | --- | --- | --- |
| Who decides the next attempt? | Spring Retry/interceptor inside consumer JVM. | Broker redelivers after matching reject/requeue or consumer disconnect. | Application or retry topology routes message to wait and return later. |
| Does the consumer thread wait during backoff? | **Yes**, when using blocking backoff. | Usually does not hold the old thread for an intentional delay. | Does not need to hold a listener thread during the delay. |
| Is the in-flight message ACKed between attempts? | Usually **not yet**. | Old delivery finishes/requeues, then another delivery appears. | Source delivery must be acknowledged per policy after safely forwarding the message. |
| Does RabbitMQ's `redelivered` increment per in-process attempt? | **No**; no broker redelivery happens between attempts. | Can be marked `redelivered` by the broker on redelivery. | Depends on republish/dead-letter design; may be a new message/delivery. |
| Where is the retry count stored? | Spring's retry context during execution. | Application/broker metadata per topology and retry mechanism. | Headers/attempt metadata and durable state stores. |
| Primary risk | Starvation, latency, unacked/prefetch accumulation. | Tight requeue loops, fairness issues, and duplicate deliveries. | Topology complexity, forwarding reliability, dead-letter cycles. |

**Important distinction:** `@Retryable` on an internal service can also block the thread; retry does not have to sit in the Rabbit listener advice chain. Placing **both `@Retryable` and a listener retry interceptor** can unintentionally multiply total downstream calls.

## 3. When Retries Block, How Is Prefetch Affected?

Consider a queue with:

- `concurrency = 2`: two consumers.
- `prefetch = 20`: each consumer can hold up to ~20 unACKed deliveries.
- A message hits a downstream failure and waits in retry for several seconds.

The broker may already have delivered nearly **40 unACKed messages** across both consumers. While both consumers sit in retry waits, **unprocessed prefetched messages** stay held on the consumer side; newer messages sit in `ready` on the broker. The system appears to have online consumers, yet job completion stalls sharply.

```mermaid
flowchart TB
    Q[(RabbitMQ queue)]
    Q -->|prefetch <= 20| C1[Consumer 1<br/>E-101 in retry/backoff]
    Q -->|prefetch <= 20| C2[Consumer 2<br/>E-102 in retry/backoff]
    C1 --> P1[19 other deliveries waiting<br/>unACKed]
    C2 --> P2[19 other deliveries waiting<br/>unACKed]
    Q --> R[Remaining ready messages<br/>awaiting dispatch]
```

This illustrates a **possible state**, not a claim that the broker always fills `C × P`. With light queue depth or fast consumer ACKs, `unacked` can stay lower.

### 3.1. Blocking Retries Hold Processing Slots, Not Just Messages

When a consumer thread waits 5 seconds to retry:

1. It cannot use those 5 seconds to complete other messages in a synchronous listener model.
2. The retrying message still counts toward unACKed deliveries.
3. Unprocessed prefetched messages also consume consumer **prefetch credit**.
4. The broker cannot dispatch more once the consumer hits its QoS limit.
5. Raising `prefetch` will not make a sleeping thread process more messages.

A misleading side effect: `messages_ready` can look **low** because the broker already pushed part of the backlog into `unacked`, even though the application has not finished business work. Reading `ready` alone and concluding “the queue is nearly empty” is wrong.

### 3.2. Does a Smaller Prefetch Fix Starvation?

Lowering prefetch—say from 20 to 1—makes each consumer hold fewer unprocessed deliveries. That improves **fairness**, limits messages “pinned” behind a retrying consumer, and lowers client memory usage.

However, if **both** consumers are stuck in blocking retries, dropping prefetch to 1 **does not make them finish faster**. Fixing the root cause requires shortening listener backoff, scaling consumers carefully, moving long retries to non-blocking mechanisms, or resolving the downstream outage.

### 3.3. Prefetch Is Not Thread Count

These configurations are not equivalent:

| Configuration | Concurrent consumers | Approx. unACKed ceiling | Parallel execution capacity |
| --- | ---: | ---: | --- |
| `C=1, P=50` | 1 | 50 | Usually only **one** synchronous handler call at a time. |
| `C=5, P=10` | 5 | 50 | Up to **five** synchronous handlers running concurrently. |
| `C=10, P=1` | 10 | 10 | Up to **ten** handlers running concurrently, minimal buffering per consumer. |

Having the same unACKed ceiling does not mean identical throughput. Each consumer/channel adds connection, thread, memory, and downstream load costs; concurrency cannot scale infinitely.

## 4. Calculating Backoff Cost and Throughput Impact

Suppose a message fails twice and succeeds on the third try:

- Downstream call duration per attempt: **40 ms**.
- Backoff before attempt 2: **1,000 ms**.
- Backoff before attempt 3: **2,000 ms**.

Total time the message occupies one consumer slot is approximately:

\[
T_{\text{consumer}} =
T_{\text{attempts}} + T_{\text{backoff}}
= (3\times 40) + 1000 + 2000 = 3120\text{ ms}
\]

If the message succeeds on the first try, processing takes ~**40 ms**. Retrying increased consumer occupancy from 40 ms to 3,120 ms — **78×** for one message in this example.

With `C=2` consumers continuously handling such messages with no other bottleneck, theoretical processing-time throughput is bounded by:

\[
\text{throughput upper bound} \approx
\frac{C}{T_{\text{consumer}}}
= \frac{2}{3.12}\approx 0.64\ \text{message/s}
\]

Whereas if every message finishes in 40 ms, the same two consumers have a theoretical handler-time ceiling around:

\[
\frac{2}{0.04}=50\ \text{message/s}
\]

**This is a rough estimate, not an empirical benchmark.** Real workloads include network, serialization, broker, database, threading, publish rate, batching, timeouts, and failure distributions. Still, it shows why short per-message retry waits can severely bottleneck throughput during widespread errors.

### 4.1. Maximum Total Duration by `maxAttempts`

With `maxAttempts = N`, the maximum wait added by the retry policy is the sum of inter-attempt delays:

\[
T_{\text{backoff}} = \sum_{i=1}^{N-1} d_i
\]

If `maxAttempts=4` with backoffs of 1 s, 2 s, and 4 s, the consumer can wait **7 seconds**, excluding downstream call time. If each attempt also has a 10-second HTTP timeout, one message can tie up a consumer for nearly **47 seconds** before recovery runs.

**Bound both:** downstream call timeouts **and** total attempts/backoff. Setting `maxAttempts` without HTTP/DB timeouts does not ensure a message finishes within a bounded time as expected.

## 5. SMLC vs. DMLC When Listeners Block on Retries

Spring AMQP commonly uses two primary listener containers for AMQP 0-9-1:

- **`SimpleMessageListenerContainer` (SMLC):** uses consumers plus an internal queue/task executor structure decoupling delivery reading from listener invocation.
- **`DirectMessageListenerContainer` (DMLC):** invokes listeners directly on RabbitMQ client dispatch threads, with `consumersPerQueue` configuring consumers per queue.

When handlers run **blocking retries**, differences in where handlers execute and how threads are managed matter.

| Concern | SMLC | DMLC |
| --- | --- | --- |
| Thread held by blocking retry | SMLC consumer/task-executor thread executing the listener. | RabbitMQ client listener-dispatch thread used by DMLC. |
| Scaling concurrency | `concurrentConsumers`, `maxConcurrentConsumers`. | `consumersPerQueue`. |
| Prefetch | `prefetchCount` per consumer via QoS. | `prefetchCount` per consumer via QoS. |
| Other queues | Shared pools/configs can suffer if all workers block. | Per-queue consumers are more isolated, yet still share executor/client resources on a shared factory. |
| Safe to sleep long in handler? | No; holds workers and unACKed deliveries. | Be extra cautious blocking client dispatch threads for long. |
| When multi-minute delays are needed | Consider delayed retries / separate retry queue. | Also avoid blocking threads; raising `consumersPerQueue` does not solve the root cause. |

**Never conclude “DMLC can never affect other queues”**: consumers can still share RabbitMQ client executors, connection/channel resources, network, and downstream services. If many DMLC handlers sleep simultaneously, dispatch resources can saturate and add latency to other consumers.

### 5.1. Note on Heartbeats and the RabbitMQ Client

A long blocking retry **does not automatically mean** RabbitMQ heartbeats will stop, since I/O and heartbeats may be managed by separate components/threads. However, blocking too many client dispatch threads or exhausting executors can degrade responsiveness, delivery throughput, cancellation, and recovery.

Choose timeouts and backoffs based on measured client/container behavior and monitor connection health. Never treat “sleeping longer than the heartbeat interval always kills the connection” as a universal rule.

### 5.2. Do Not Scale Concurrency Merely to Mask a Failing Downstream

Scaling from two to ten consumers when downstream returns 503 can multiply retry traffic or HTTP connections to downstream **tenfold**, making recovery even harder. Before scaling:

1. Measure failure rates and backoff durations.
2. Put timeouts, circuit breakers, or rate limiters in front of downstream.
3. Account for threads/connections per consumer.
4. Cap retries within resource budgets.
5. For prolonged outages, move messages to delayed retries instead of sleeping all consumers.

### 5.3. Can SMLC Auto-Scaling Rescue Throughput?

SMLC can scale consumers between `concurrentConsumers` and `maxConcurrentConsumers` based on activity and thresholds. Yet auto-scaling is no reliable cure for blocking retries: sleeping consumers may not trigger activity scaling the way you expect, and you remain capped by max concurrency and downstream capacity.

During widespread failures, **adding consumers may just create more sleeping threads** and inflate `unacked` counts.

## 6. Configuring Blocking Retries via Spring Boot

One starting point uses Spring Boot properties for the simple listener container. Lab-only example:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 2
        prefetch: 5
        default-requeue-rejected: false
        retry:
          enabled: true
          stateless: true
          max-attempts: 4
          initial-interval: 1s
          multiplier: 2
          max-interval: 4s
```

Configuration breakdown:

| Property | Value | Effect |
| --- | --- | --- |
| `type: simple` | Simple container | Applies `listener.simple` settings to matching auto-configured listeners. |
| `concurrency: 2`, `max-concurrency: 2` | Two consumers | Keeps two steady threads for lab observation. |
| `prefetch: 5` | Five deliveries/consumer | Two consumers can hold around ten unACKed messages when backlog is sufficient. |
| `acknowledge-mode: auto` | Container ACK | ACKs after handler success/recovery per policy. |
| `retry.enabled: true` | Enables Spring Retry | Runs retries in listener advice when triggered. |
| `retry.stateless: true` | Stateless | Retries in-JVM within the current delivery handling, normally holding the thread during backoffs. |
| `retry.max-attempts: 4` | Four max executions | **One initial attempt + up to three retries**. |
| `retry.initial-interval: 1s`, `multiplier: 2`, `max-interval: 4s` | Backoff 1s → 2s → 4s | Can sleep a thread for 7s total if all attempts fail. |
| `default-requeue-rejected: false` | No default requeue after final failure | Once retries exhaust and container rejects, message can dead-letter if broker has a DLX. |

**Recoverer warning:** Spring Boot's retry recovery behavior varies by version/properties. Never read the table above and assume messages are guaranteed to reject into the DLQ. Verify the **actual recoverer**, return/throw rules, and `defaultRequeueRejected` on your running container.

Spring Retry must be on the classpath per your project's dependency management. For custom listener factories, Boot properties above **do not automatically apply all settings** unless configured via Boot's configurer or equivalent.

### 6.1. A Listener to Verify Retry Timing

```java
import java.time.Instant;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class PaymentRetryDemoListener {
    private final ConcurrentHashMap<String, AtomicInteger> attempts =
            new ConcurrentHashMap<>();

    @RabbitListener(queues = "lab.payments.commands.q")
    public void handle(String jobId) {
        int n = attempts
                .computeIfAbsent(jobId, ignored -> new AtomicInteger())
                .incrementAndGet();

        System.out.printf(
                "time=%s jobId=%s attempt=%d thread=%s%n",
                Instant.now(), jobId, n,
                Thread.currentThread().getName());

        if (jobId.startsWith("FAIL-")) {
            throw new IllegalStateException("Demo: downstream unavailable");
        }
        System.out.println("Processed: " + jobId);
    }
}
```

This code uses an in-memory map to **observe method invocation counts**, not as a durable retry counter; it can increment across **multiple broker deliveries**, not just one Spring Retry session. On restart, the map clears; never use it for production idempotency.

With a single listener and retry enabled, `FAIL-001` logs multiple lines spaced by backoff intervals, **yet the broker did not necessarily redeliver between attempts**. Check `redelivered` flags and consumer metrics to distinguish Spring Retry attempts from broker redeliveries.

### 6.2. Avoid Accidentally Stacking Two Retry Layers

Suppose a service declares:

```java
@org.springframework.retry.annotation.Retryable(maxAttempts = 3)
public void charge(String paymentId) {
    // HTTP request to downstream.
}
```

If the listener also attaches a retry interceptor with `maxAttempts=4`, prolonged failures can cause **one delivery to trigger up to 12 charge-level attempts** (4 listener rounds × 3 service calls) depending on proxies and retry policies.

That does not even count automatic retries inside HTTP clients, database drivers, or broker redeliveries. Manage the **total retry budget** for the business operation, not each layer in isolation.

## 7. Manual Configuration: Explicit Retry Interceptor and Recoverer

When you need explicit control over post-exhaustion behavior, build a custom listener container factory and attach a `RetryOperationsInterceptor` with `RejectAndDontRequeueRecoverer`.

### 7.1. Java Configuration Template

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RetryListenerFactoryConfig {

    @Bean
    SimpleRabbitListenerContainerFactory retryingListenerFactory(
            ConnectionFactory connectionFactory,
            SimpleRabbitListenerContainerFactoryConfigurer bootConfigurer) {

        var factory = new SimpleRabbitListenerContainerFactory();

        // Inherit Boot's converter, observation, and baseline settings
        // depending on version and active properties.
        bootConfigurer.configure(factory, connectionFactory);

        var interceptor = RetryInterceptorBuilder.stateless()
                .maxAttempts(4)
                .backOffOptions(1000, 2.0, 4000)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build();

        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(2);
        factory.setPrefetchCount(5);
        factory.setDefaultRequeueRejected(false);
        factory.setAdviceChain(interceptor);
        return factory;
    }
}
```

Then the listener references `containerFactory` explicitly:

```java
@RabbitListener(
        queues = "lab.payments.commands.q",
        containerFactory = "retryingListenerFactory")
public void handlePaymentJob(String paymentId) {
    // No need to write a for-loop + Thread.sleep inside the method.
    // Throw an exception on business failure so the interceptor handles it.
}
```

**These two snippets are an alternative to the Boot-only retry in section 6**; never enable both retry interceptors together and inadvertently multiply total attempts. When using `SimpleRabbitListenerContainerFactoryConfigurer`, if Boot already added retry advice from properties, prevent stacking two advice layers; in a simple lab, **disable `spring.rabbitmq.listener.simple.retry.enabled` when using a custom factory** so this interceptor is the sole retry configuration.

### 7.2. What Happens After All Four Attempts Fail?

In this example:

1. The listener method is invoked at most four times for one message delivery via stateless retry.
2. Between failed attempts, backoff holds the thread.
3. `RejectAndDontRequeueRecoverer` signals reject without requeue once exhausted.
4. The container settles the delivery per ACK/NACK rules; on reject with `requeue=false`, the broker can dead-letter the message if the queue has a DLX and valid routing.

**Without a DLX**, reject without requeue can discard the message. **Having a DLX without a destination binding** also fails to deliver to a DLQ. For critical messages, test end-to-end all the way into the failure queue or event state store.

### 7.3. Never Use a “Log and Return” Recoverer Unintentionally

A recoverer that catches the exception, logs it, and returns as if recovered can cause the container to **ACK the source message**. A poison message then vanishes from the queue without completing business work.

If the goal is retaining failed messages for investigation, pick an explicit mechanism: broker DLX, application republish with send confirmation, or recording failure state in durable storage. Never let success vs. data loss depend on whether a callback printed a few log lines.

## 8. Complete Topology for Testing Blocking Retries and DLQ

A lab topology with direct exchange, work queue, and dead-letter queue:

```mermaid
flowchart LR
    P[Producer] -->|charge.request| X[payments.commands.x]
    X --> Q[(lab.payments.commands.q)]
    Q -->|delivery| L[Listener + blocking retry]
    L -->|success| ACK[ACK]
    L -->|exhausted| RJ[reject / requeue=false]
    RJ --> DLX[payments.dlx]
    DLX -->|charge.failed| DQ[(lab.payments.dead.q)]
```

### 8.1. Declaring Spring AMQP Topology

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
class PaymentLabTopology {
    @Bean
    DirectExchange paymentsCommandsExchange() {
        return new DirectExchange("payments.commands.x", true, false);
    }

    @Bean
    DirectExchange paymentsDeadLetterExchange() {
        return new DirectExchange("payments.dlx", true, false);
    }

    @Bean
    Queue labPaymentsQueue() {
        return QueueBuilder.durable("lab.payments.commands.q")
                .withArgument("x-queue-type", "classic")
                .deadLetterExchange("payments.dlx")
                .deadLetterRoutingKey("charge.failed")
                .build();
    }

    @Bean
    Queue labPaymentsDeadQueue() {
        return QueueBuilder.durable("lab.payments.dead.q")
                .withArgument("x-queue-type", "classic")
                .build();
    }

    @Bean
    Binding paymentsCommandsBinding(
            @Qualifier("labPaymentsQueue") Queue queue,
            @Qualifier("paymentsCommandsExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange)
                .with("charge.request");
    }

    @Bean
    Binding paymentsDeadBinding(
            @Qualifier("labPaymentsDeadQueue") Queue queue,
            @Qualifier("paymentsDeadLetterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange)
                .with("charge.failed");
    }
}
```

These beans describe the topology; `RabbitAdmin` or provisioning scripts must successfully create them on the broker. **Main queues are classic** here for concrete testing with prefetch and delivery modes. With quorum queues, replication, overflow, delivery limits, and dead-letter semantics can differ; never change `x-queue-type` on an existing queue expecting automatic data migration.

This lab example sets `x-dead-letter-exchange` directly. In production, frequently adjusted settings like DLX/TTL should consider **RabbitMQ policies** to avoid redeclaration conflicts. Never apply DLX changes to a queue holding live data without checking argument compatibility and broker permissions.

### 8.2. Publisher Sending a Persistent Message

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class PaymentJobPublisher {
    private final RabbitTemplate template;

    PaymentJobPublisher(RabbitTemplate template) {
        this.template = template;
    }

    void publish(String jobId) {
        template.convertAndSend(
                "payments.commands.x",
                "charge.request",
                jobId,
                message -> {
                    message.getMessageProperties()
                            .setMessageId(jobId);
                    message.getMessageProperties().setDeliveryMode(
                            MessageDeliveryMode.PERSISTENT);
                    return message;
                });
    }
}
```

`RabbitTemplate.convertAndSend` returning without exception **is not a publisher confirm**. For critical data, you need correlated publisher confirms, mandatory/returns, and an outbox if recovery is required when a producer dies before publishing. Those guarantees are **separate** from consumer attempt counts.

### 8.3. Updating the Listener to Use the Custom Factory

When using the factory in section 7, update the lab listener from section 6.1 to:

```java
@RabbitListener(
        queues = "lab.payments.commands.q",
        containerFactory = "retryingListenerFactory")
public void handlePaymentJob(String jobId) {
    if (jobId.startsWith("FAIL-")) {
        throw new IllegalStateException("Transient failure (demo)");
    }
    System.out.println("Handled: " + jobId);
}
```

**Do not register both listeners from sections 6.1 and 8.3 on the same queue simultaneously** when measuring single-consumer retry timing: they will compete for deliveries. Section 6.1 demonstrates attempt observation; section 8.3 demonstrates factory wiring.

## 9. When to Move from Blocking Retry to Off-Consumer Delayed Retry?

Blocking retry has the virtue of **simplicity** and works well when failures clear within milliseconds or hundreds of milliseconds. However, if downstream can stay down for **minutes**, sleeping hundreds of listener threads is poor resource usage.

An alternative architecture is:

1. The consumer receives the message on the work queue.
2. On a transient error, the app decides **the next attempt and retry time**.
3. The message is reliably forwarded to a **delayed retry queue/scheduler**.
4. The consumer **finishes the current delivery** (ACK or reject/no-requeue depending on the forwarding mechanism) and is freed to process other messages.
5. Once eligible, the message returns to the work queue or is published for processing.

```mermaid
flowchart LR
    P[Producer] --> X[Work exchange]
    X --> W[(Work queue)]
    W --> C[Consumer]
    C -->|Success + ACK| OK[Completed]
    C -->|Transient failure| R[(Retry queue / scheduler)]
    R -->|After delay| X
    C -->|Retry budget exhausted| D[(Parking / DLQ)]
```

**Core difference:** you still wait before reprocessing the message, yet **the consumer does not sleep to count the delay**. `unacked` messages on the work queue and waiting threads drop sharply, while waiting messages can be monitored separately.

### 9.1. Comparing the Two Models

| Criterion | Blocking retry in Spring Retry | Off-consumer retry |
| --- | --- | --- |
| Implementation complexity | Usually low: interceptor + backoff + recoverer. | Higher: retry queues/delay scheduler, metadata, routing, recovery. |
| Holds thread during delay | **Yes**. | **No**, once message is safely forwarded. |
| Keeps source delivery `unacked` during delay | Usually **yes**. | Usually **no**, once source delivery is safely settled. |
| 100 ms delay | Can be reasonable. | May add unnecessary broker hops. |
| 5-minute delay | Unsuitable across many concurrent consumers. | Better suited if topology/reliability meet requirements. |
| Attempt observability | Retry context or custom consumer metrics. | Separate metadata/queues; easier backlog visibility, more complex. |
| Message-loss risk when forwarding | Does not change queues between attempts. | Must guarantee safe forwarding before ACKing source. |
| Infinite retry risk | If attempts are unbounded or retry layers stack. | If missing retry budget/parking queue or creating DLX cycles. |

### 9.2. Retry Queue with TTL and DLX

A common RabbitMQ topology uses:

- `payments.work.q` for active consumption.
- `payments.retry.10s.q` holding messages with a 10-second TTL.
- Retry queue DLX routing expired messages back to `payments.work.x`/work queue.
- `payments.parking.q` retaining messages that exceeded their retry budget for investigation.

Spring AMQP fragment describing **only the retry queue**:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;

@Bean
Queue paymentRetryTenSecondsQueue() {
    return QueueBuilder.durable("payments.retry.10s.q")
            .ttl(10_000)
            .deadLetterExchange("payments.work.x")
            .deadLetterRoutingKey("charge.request")
            .build();
}
```

This is **not a complete topology**: you must also declare `payments.work.x`, bindings from it to the work queue, publish/dead-letter paths into the retry and parking queues, and proper permissions. To change TTL flexibly, prefer RabbitMQ policies where supported instead of hardcoding queue arguments.

**TTL caveat:** when mixing different per-message TTLs in a single queue, an expired message is not necessarily removed immediately if it sits behind a message with a longer TTL; actual delay can exceed expectations. Separate fixed-delay retry queues, schedulers, or tested broker delay features are options depending on requirements.

### 9.3. Forwarding to a Retry Queue and ACKing Source Has a Failure Gap

A pattern prone to data loss:

```java
// DO NOT use as a safe default transaction:
template.convertAndSend("payments.retry.x", "delay.10s", message);
channel.basicAck(deliveryTag, false);
```

If publishing to the retry queue has not been confirmed by the broker yet the consumer ACKs the original, the message can be lost. If the broker accepted the retry copy yet the consumer dies before ACKing the original, **two copies** can be processed later.

Therefore the system needs:

- Publisher confirms/returns for republishing (if the app performs republishing).
- In Spring AMQP, a fresh `CorrelationData` per republish to link publisher confirms with event ID/attempt ID; never equate `RabbitTemplate` returning with a broker ACK.
- Never ACK the source before safe forwarding criteria are met; if forwarding fails, hold or allow redelivery per policy.
- Stable message IDs and **consumer idempotency** to tolerate duplicates.
- Retry budgets/parking queues and DLQ monitoring.
- Never assume RabbitMQ and database operations automatically form an atomic distributed transaction.

**Broker dead-lettering** from work queue to retry queue has different semantics from **application republishing**. Verify dead-letter guarantees for your exact queue type and broker version, especially under strict reliability needs. Quorum queues provide stronger dead-letter mechanics when properly configured, yet never assume every mode offers identical delivery guarantees.

### 9.4. Why Must There Be a Parking Queue or Stop Point?

An unbounded `work queue → retry queue → work queue` setup creates an endless loop for a schema-invalid message. **Unrecoverable** errors (corrupt JSON, missing required fields, incompatible version) must be **rejected/parked/alerted** rather than re-queued every 10 seconds forever.

Track `retryCount` in reliable application-managed metadata or leverage broker-managed headers like `x-death` within each topology's real constraints. Distinguish:

- Spring Retry `attempt` within **one delivery**;
- RabbitMQ broker **redelivery** after requeue;
- **Dead-letter** transitions across queues;
- Application **republish** count to a retry exchange.

These counters are not equal and should never be blindly summed or read interchangeably to enforce retry budgets.

## 10. Calculating Average Throughput When Only a Fraction of Messages Fail

Not every message fails; the danger is that a **small failure rate** can consume most of total consumer time.

Suppose:

- 80% of messages succeed immediately, taking **50 ms**;
- 20% of messages need retries/backoff, taking **3.12 s**;
- **Two** consumers each execute handlers synchronously.

Average consumer occupancy time:

\[
E[T] = 0.8 \times 0.05 + 0.2 \times 3.12
= 0.664\text{ seconds}
\]

Theoretical handler-time throughput bound:

\[
\text{throughput} \lesssim \frac{2}{0.664}
\approx 3.01\text{ message/s}
\]

If **100%** of messages succeeded in 50 ms, the same two consumers have a theoretical ceiling of:

\[
\frac{2}{0.05} = 40\text{ message/s}
\]

Thus, just 20% of messages hitting blocking retries can cut handler-time capacity by more than **tenfold** in this model. That is why you should measure **failure rate × blocking time** alongside consumer count.

### 10.1. Setting Retry Budgets Against SLAs

If a task has an SLA to complete or enter investigation within **10 seconds**, calculate:

\[
T_{\text{total}} =
\sum T_{\text{downstream-attempt}}
+ \sum T_{\text{backoff}}
+ T_{\text{serialization/DB/overhead}}
\]

Example:

| Parameter | Option A | Option B |
| --- | ---: | ---: |
| Max attempts | 4 | 3 |
| Timeout per attempt | 4 s | 1 s |
| Total backoff | 7 s | 1.5 s |
| Approx. max time | 23 s + overhead | 4.5 s + overhead |
| Meets 10 s SLA? | No | Likely, verify by measurement |

A backoff schedule that looks like “just a few seconds” can still breach an SLA when downstream calls stall. If an SLA allows minutes of total duration yet consumers cannot sleep that long, offload waiting to the broker/scheduler or an explicit async state machine.

### 10.2. Failures Are Often Correlated

Average models using fixed probabilities are only approximations. In real life, downstream errors **correlate in time**: when the database goes down, most messages fail together. Failure rates jump toward 100%, putting **every consumer** into blocking retries simultaneously.

Always simulate **failure storms**, not just one bad message among a thousand good ones.

## 11. Designing Isolation for Workloads with Different Failure Profiles

Not every queue should share one listener factory or retry policy.

Suppose a system has:

- `payments.capture.q`: critical payments where downstream can time out at 5 seconds;
- `notifications.email.q`: emails that can wait minutes without hurting UI responsiveness;
- `analytics.events.q`: best-effort processing where TTL-expired events can be dropped.

If all three queues are consumed by one listener with a shared blocking retry policy, failing payment messages can hog threads and stall analytics/emails, or vice versa.

### 11.1. Separating Listeners/Factories by Priority

| Workload type | Retry guidance | Resources |
| --- | --- | --- |
| Payments | Very short retries for transient glitches, then delayed retry/investigation; idempotent by transaction ID. | Dedicated container, low prefetch, tight monitoring. |
| Email sending | Delay/retry queues with longer waits; avoid sleeping threads for minutes. | Dedicated container, provider rate limits. |
| Analytics | Few retries or drop if reconstructible, per business contract. | Separate container, appropriate quotas and TTL. |
| Poison messages | No blocking retries on permanently invalid payloads. | Reject/DLQ, schema validation, and alerts. |

**There is no universal optimal prefetch across all queues.** For multi-second work needing fairness, test `prefetch=1` or small values. For ultra-fast work with high broker/network latency and quick ACKs, higher prefetch can boost throughput. Always measure latency, unacked, memory, and fairness under realistic load.

### 11.2. Distinguishing FIFO from Consumer Fairness

If a message at the head of a queue hits a 10-second blocking retry, one consumer holds it for a long time. With multiple consumers and large prefetch, other consumers have already “reserved” subsequent messages. Message completion **will no longer strictly match publish order**, especially when concurrency > 1 or retries happen.

If the business requires strict ordering per aggregate:

1. Define the ordering key, such as `accountId`.
2. Evaluate partitioning, single-active-consumer, consumer serialization, and queue-type limits.
3. Account for how retry delays affect the next message for the same aggregate.
4. Never set `prefetch=1` alone and claim global exactly-once ordered processing.

### 11.3. A Circuit Breaker Does Not Replace a Retry Policy

When downstream fails continuously, a circuit breaker can trip to OPEN and **fail fast** on new calls. That shortens per-attempt waits and protects downstream, yet for listener containers:

- Circuit-breaker exceptions still need classification.
- The retry interceptor may still retry the same exception repeatedly unless configured to exclude it.
- Do not let OPEN silently ACK away messages without a recovery plan.
- Consider routing jobs to a retry queue upon hitting OPEN instead of sleeping consumers.

Coordinating backoff, circuit breakers, timeouts, concurrency, and retry budgets must form a **unified policy**.

## 12. ACK/NACK, Transactions, and Idempotency Under Blocking Retries

### 12.1. With `AUTO`, When Is a Message ACKed?

In a stateless Spring Retry setup on a listener container using `AcknowledgeMode.AUTO`:

| Moment | Typical state |
| --- | --- |
| Broker delivers message | Delivery appears in `unacked`. |
| Attempt 1 fails | Spring Retry holds the call; delivery remains incomplete. |
| Backoff between attempts | Delivery stays in `unacked`; consumer thread waits. |
| Final attempt succeeds | Interceptor returns normally; container ACKs per policy. |
| Attempts exhaust, recoverer rejects/no requeue | Container rejects or NACKs `requeue=false`; broker may DLX. |
| Attempts exhaust, recoverer **returns normally** | Container may treat message as handled and ACK; must be intentional. |

With `AcknowledgeMode.MANUAL`, listener code manages ACK/NACK by delivery tag and channel, aside from special infrastructure situations. Never apply the `AUTO` table assuming the framework ACKs on behalf of `MANUAL` code.

### 12.2. Consumer Dies Mid-Backoff

Suppose:

1. Broker delivers `E-700`; listener calls downstream.
2. Downstream returns 503; Spring Retry sleeps 2 seconds.
3. Java process crashes or connection drops.
4. Broker sees the unACKed delivery; once it detects the consumer/channel is gone, it can redeliver the message.

On redelivery, a **brand-new retry context** starts from attempt 1. If you must cap attempts across **multiple deliveries/restarts**, do not rely solely on stateless retry counters; use durable metadata/state or an appropriately designed stateful/broker-level mechanism.

### 12.3. Side Effect Succeeds Then ACK Is Lost

A message retries multiple times and finally commits to the database. If the process dies **before the ACK reaches the broker**, the same message can be redelivered. Nothing in blocking retry guarantees exactly-once execution.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant L as Consumer
    participant DB as Business DB
    Q->>L: Deliver E-700
    L->>DB: Attempt 1: timeout
    Note over L: Backoff / retry
    L->>DB: Attempt 2: commit OK
    DB-->>L: Commit succeeded
    L--xQ: ACK lost before reaching broker
    Q->>L: Redelivery E-700
    L->>DB: Deduplicate by eventId
    DB-->>L: Already processed
    L-->>Q: ACK without repeating side effect
```

Reliable consumers need **stable event/job IDs**, unique constraints or inbox/deduplication tables, and proper transactions. AMQP `messageId` helps correlation, yet the broker never deduplicates messages automatically simply because `messageId` matches.

### 12.4. RabbitMQ and Database Transactions

Spring AMQP can use AMQP channel transactions and coordinate with Spring transaction management per configuration. However, a database `@Transactional` **does not automatically create an atomic distributed transaction** with RabbitMQ. If the DB commits yet the ACK is lost, the message still redelivers; if publishing a retry message succeeds yet the source ACK is lost, two copies can exist.

For producers emitting events after DB updates, consider a **transactional outbox**. For consumers, implement idempotency and timely ACKs. Blocking retry decides **when to retry**, not end-to-end consistency.

## 13. Observability: Detecting Consumers Stuck in Blocking Retries

In production, never monitor only `messages_ready` or “is the app alive”. A listener container can report healthy consumer counts while spending most of its time inside `Thread.sleep`/backoff making zero business progress.

### 13.1. Metrics to View Side by Side

| Metric / signal | Source | How to read during blocking retries |
| --- | --- | --- |
| `messages_ready` | RabbitMQ queue metrics | Messages awaiting broker dispatch; grows if ACK throughput trails publish rate. |
| `messages_unacknowledged` | RabbitMQ | Messages dispatched to consumers without ACK; can stay high while consumers sleep. |
| `consumer_count` | RabbitMQ | Shows subscribed consumers; **does not prove productive processing**. |
| Publish rate | RabbitMQ/producer | If steady while ACK throughput drops, backlog grows. |
| ACK/delivery rate | RabbitMQ | Falling ACKs signal stalled completion; pair with business metrics. |
| Redelivery rate | RabbitMQ | Typically **does not rise for in-process attempts**; rises when broker redelivers. |
| Listener attempt count | App/Spring Retry metrics | Counts **handler calls**, distinct from broker deliveries. |
| Retry backoff time | App metrics | Time consumers spend waiting between attempts. |
| Handler processing latency | App timer | Jumps sharply if timed across the full retry interceptor and backoff. |
| Downstream error rate / timeouts | HTTP client/DB metrics | Direct trigger of retry storms. |
| Active/busy listener threads | Thread pool/observability | Ratio of threads processing or waiting in retries vs. total consumers. |
| DLQ/parking depth | Broker | Jobs that exhausted retry budgets or were rejected. |

**Note:** Spring Retry “attempt counts” do not necessarily appear as automatic metrics. Emit them via `RetryListener`, spans, or counters in advice/handlers. Metric names in the table are suggestions, not guarantees that RabbitMQ or Micrometer exports those exact names.

### 13.2. Comparing `ready` and `unacked` Over Time

| Observation | Possible interpretations |
| --- | --- |
| `ready` rises, `unacked` hovers near `C×P`, ACK rate low | Consumers saturated prefetch and are slow or in retry/backoff. |
| `ready` low, `unacked` high, business completion rate low | Messages were dispatched ahead yet haven't finished; risk of stalling outside `ready`. |
| `ready` rises, `consumer_count=0` | Listener stopped/not started, wrong queue/vhost, or registration error. |
| `ready` low, `unacked` low, ACK rate low | Possibly no traffic, broken routing, slow producer, or messages returned/routed elsewhere. |
| `redelivery` rises, errors unchanged | Likely broker requeue loop or dropping consumer connections; not necessarily internal stateless retries. |
| `DLQ` grows rapidly | Many messages exceeding retry budgets or marked fatal; inspect producer schema/downstream. |

**Never jump to conclusions from a single metric.** Low `ready` and high `unacked` can be normal if handlers process legitimate long jobs with healthy progress. Also inspect latency distributions, completion counts, and downstream error rates.

### 13.3. Thread Dumps When Suspecting Retries Are Holding Consumers

If consumer counts look normal yet throughput nears zero:

1. Check how many listener/dispatch threads the app has.
2. Capture a thread dump in an authorized environment.
3. Inspect call stacks for `RetryTemplate`, backoff/sleepers, HTTP/DB timeouts, or lock contention.
4. Correlate sleep/backoff durations with `maxAttempts`/`initialInterval`/`multiplier` configs.
5. Cross-check queue `ready`/`unacked` at the same timestamp.

A thread dump may reveal waiting threads, yet **do not assume every wait is a bug**. A few waiting workers do not cause starvation if SLAs and capacity remain healthy.

### 13.4. Bounded-Cardinality Metric Labels

You can attach labels like `listenerId`, `queueType`, `exceptionCategory`, and `outcome`. Avoid putting unbounded values like `messageId`, `jobId`, or `tenantId` in metric tags; use logs/traces by ID to inspect individual events.

Example retry-focused log entry:

```json
{
  "eventId": "evt-901",
  "queue": "lab.payments.commands.q",
  "listenerId": "paymentRetryListener",
  "attempt": 3,
  "maxAttempts": 4,
  "lastFailure": "HTTP_503",
  "plannedBackoffMs": 4000,
  "threadName": "orders-listener-2",
  "outcome": "RETRY_SCHEDULED_IN_PROCESS"
}
```

This log does not appear automatically from Spring AMQP; instrument listeners, advice, or retry policies per your project version. Never log full bodies, credentials, or downstream tokens.

## 14. Common Symptoms and Root Causes

| Symptom | Possible cause | Check / remediation |
| --- | --- | --- |
| Broker shows consumers online yet messages stall | All consumer threads stuck in blocking retries or downstream timeouts. | Inspect thread dumps, retry attempts, latency, downstream health; shorten in-consumer backoff. |
| `messages_unacknowledged` high, `messages_ready` low | Prefetch holds many deliveries at consumers. | Compare `C×P`, lower prefetch for fairness, measure ACK throughput. |
| Raised prefetch yet throughput stays flat | Handlers blocked in retries or slow downstream. | Raising prefetch adds no threads; tune concurrency/retry design. |
| Raised concurrency yet downstream got slower | Retry storm amplifies load on failing service. | Add rate limits/circuit breakers, reduce in-flight work; switch to delayed retries. |
| One failing message nearly freezes the queue | Low C, high P, long listener wait; maybe single consumer. | Shorter retries, bounded extra consumers, or separate retry queue. |
| Redelivery rate stays 0 despite many handler calls | In-process retries create no broker redeliveries. | Instrument Spring Retry attempts; do not rely solely on `redelivered`. |
| Messages vanish after attempts exhaust | Recoverer ACKs/logs-and-returns, or reject/no-requeue lacks a DLX. | Check recoverer, DLX, dead-letter routing, and end-to-end tests. |
| Failed messages loop endlessly | Broker requeue loop or unbounded DLX retry cycle. | Enforce max attempts, delayed retry budget, parking queue, `x-death`/state. |
| More retries than configured | Retries stacked across HTTP client, service `@Retryable`, and listener interceptor. | Audit all retry layers; cap total attempt budget. |
| Already-processed messages redeliver after restart | ACK missed broker or non-durable stateful counter. | Use idempotent consumers, event IDs, transactions, and explicit retry state. |
| DMLC shows high latency when some handlers sleep | Client dispatch executor occupied by sleeping consumers. | Monitor executor, isolate factories/connections if needed, move to delayed retries. |
| Queue backlog stays high after lowering prefetch | Root cause is blocking time/downstream, not prefetch alone. | Compute `E[T]`, fix infra failure, and adjust capacity. |
| Queue overflow/rejected publishes during failure storm | ACK rate drops, ready/unacked pile up, queue limits hit. | Producer backpressure, publisher confirms/NACKs, SLA/retention, alerts. |
| Killing consumer mid-retry causes unexpected redeliveries | Message was unACKed when channel/connection closed. | Monitor broker metrics, idempotency, and drain/shutdown behavior. |
| Retry queue holds many expired messages | Head-of-queue TTL/expiry, bad DLX routing, or broken consumer retries. | Review TTL semantics, DLX bindings, queue type, delay topology. |

### 14.1. Never Use `defaultRequeueRejected=true` as a Delayed Retry

Once Spring Retry exhausts attempts, if the container **immediately requeues** the failed message, the broker can redeliver that same message and start **a brand-new Spring Retry cycle**. Thus, a 4-attempt cap within one delivery will not stop endless attempts across redeliveries.

For permanent errors, this creates a hot loop:

```text
deliver -> Spring Retry 4 times -> requeue
        -> deliver -> Spring Retry 4 times -> requeue
        -> ...
```

Define what happens on exhaustion explicitly: **reject + DLQ**, **bounded requeue**, or **forward to delayed retry**. A single `maxAttempts` parameter does not govern the message's entire lifecycle.

### 14.2. Converter Errors Differ from Downstream Errors

If JSON is invalid and cannot deserialize to the listener's DTO, failure happens **before the method is invoked**. Spring AMQP's `ConditionalRejectingErrorHandler` can classify some conversion failures as fatal and reject without requeuing. Depending on where the advice interceptor sits, conversion errors may not even go through the same retry count as exceptions thrown inside business methods.

For poison messages, never loop blocking retries without changing schema/payload. Use safe logging, DLQs, validation, and a fix-and-replay workflow after root-cause analysis.

### 14.3. Spring Retry `@Recover` and `MessageRecoverer` Are Different Concepts

`@Recover` belongs to Spring Retry's annotation-driven proxy/method retries. Spring AMQP's `MessageRecoverer` is used by AMQP retry interceptors—for example `RejectAndDontRequeueRecoverer` or `RepublishMessageRecoverer`.

They differ in scope and message handling. **Do not add `@Recover` to a listener and assume the broker will dead-letter properly** when an AMQP retry interceptor exhausts attempts; verify the actual advice and recoverer.

## 15. Building a Test Matrix Before Changing Retry or Prefetch Settings

The tests below require a dedicated test RabbitMQ instance, not just mocked listener methods. Unit tests verify handler exceptions, yet cannot prove `unacked` state, broker redeliveries, or DLX routing.

| Test | Setup / stimulus | What to verify |
| --- | --- | --- |
| **T1 — Happy path** | `C=2, P=5`, all messages fast | Healthy ACK rate; ready/unacked drop to 0. |
| **T2 — One message fails then succeeds** | Downstream returns 503 twice, OK on third | Handler runs three times; consumer held during backoff; single delivery ACKs at end. |
| **T3 — Two consumers retrying together** | First two messages fail, many good messages follow | ACK throughput drops, `unacked` nears `C×P`, good messages delayed. |
| **T4 — Prefetch 1 vs. 20** | Same C and same failures/backoff | Compare `unacked`, fairness, throughput; `prefetch=1` does not fix sleeping. |
| **T5 — Concurrency 1 vs. 4** | Same workload | Measure threads, concurrent downstream calls, and total throughput, not just single-message latency. |
| **T6 — Retry exhaustion + DLX** | Failures exceed `maxAttempts` | Recoverer rejects/no-requeue; DLQ receives message if routing is valid. |
| **T7 — Retry exhaustion without DLX** | Same failures, no DLX configured | Confirm risk of messages being discarded after reject; never do this on critical data. |
| **T8 — Requeue after Spring Retry exhausts** | `defaultRequeueRejected=true`, no proper recoverer | Multiple broker deliveries exceed total retry budget; observe hot loop. |
| **T9 — DMLC vs. SMLC** | Independent queue sets, identical workload | Measure thread usage, consumer responsiveness, throughput, `unacked`, and cross-queue impact. |
| **T10 — Consumer shutdown mid-backoff** | Kill test process/connection while message is unACKed | Broker redelivers; idempotency keeps side effects exact. |
| **T11 — Long HTTP timeout** | 10 s per-attempt timeout with prior backoff | Total consumer occupancy far exceeds backoff sum alone. |
| **T12 — Stacked retry layers** | Service `@Retryable` + listener retry | Count real downstream calls and prove attempt multiplication. |
| **T13 — 10s retry queue** | Reliably forward message to delayed retry | Consumer is freed; message returns after delay; retry count bounded. |
| **T14 — Poison message** | Schema-invalid JSON | No sleeping/tight retry loops; proper fatal handling/DLQ. |
| **T15 — Broker confirm on republish** | Network drop during retry forwarding | Do not ACK source without basis; retries and idempotency handle uncertain outcome. |
| **T16 — Restart under backlog** | Broker/consumer restart with many unACKed | Queue/ACK/consumer recovery matches real semantics; no lost/duplicated business effects. |

### 15.1. Measurements to Record per Run

Create a results table:

| Parameter / result | Value |
| --- | --- |
| Container | SMLC or DMLC |
| Consumer count | C |
| Prefetch per consumer | P |
| Max attempts / backoff | N and wait intervals |
| Downstream timeout | Milliseconds |
| Failure rate | % of total workload |
| Messages published / confirmed | Counts correlated by ID |
| Messages ready/unacked over time | Time series |
| ACK throughput | Messages/s |
| p95 end-to-end processing latency | Milliseconds |
| DLQ/parking messages | Count |
| Broker redeliveries / Spring Retry attempts | **Two separate counters** |
| Active listener threads/channels | Over time |

Never compare two configurations if **external wait times, payload sizes, message counts, queue types, prefetch limits, or consumer counts** inadvertently differ. In labs, use separate queues or run sequentially to prevent competing consumers.

## 16. Do Stateful Retry and Async Listeners Eliminate Blocking?

Two other approaches often mentioned when blocking retries cause trouble are **stateful retry** and **asynchronous listener processing**. Understand their limits before adopting them.

### 16.1. How Does Stateful Retry Differ from Stateless?

In Spring Retry:

- **Stateless retry** normally runs multiple attempts within one listener-advice invocation, with `RetryContext` scoped to that call. Backoff can block the thread; the message usually stays unACKed.
- **Stateful retry** preserves retry state tied to a message across related executions/deliveries. It typically suits transactional/rollback workflows because retry state survives the first thrown exception.

| Aspect | Stateless | Stateful |
| --- | --- | --- |
| Retry state | Mostly within one interceptor execution. | Correlated across multiple runs of the same message via message identity. |
| Message ID | Helpful for observability/idempotency. | **Especially critical** to identify the message and restore retry state. |
| Transaction rollback | Simple for flows needing no state across deliveries. | Common when rollback/redelivery is part of the design. |
| Automatically becomes delayed retry? | **No**. | **No**. |
| Guaranteed not to hold listener thread while waiting? | No; backoff can block. | **Cannot generalize**; depends on interceptor, policy, and exception/transaction handling. |
| Automatically preserves exact count across restarts? | No. | Not by default; retry state/cache has its own limits and lifecycle. |

**Stateful retry is not a “non-blocking retry switch”.** It solves managing retry state across thrown exceptions/rollbacks, not replacing delay queues/schedulers when you want to **schedule work minutes later while freeing consumers completely**.

One notable issue: if a message lacks `messageId` and no proper key generator is configured, the stateful interceptor cannot recognize the same message across deliveries. In Spring AMQP, handling ID-less messages and reject/no-requeue depends on version and config; test explicitly.

### 16.2. Do Async Listener Return Types Automatically Free Broker Credit?

Some Spring AMQP versions support listeners returning async types such as `CompletableFuture`. While the calling thread may return early, **the message usually stays unACKed** until completion/recovery is processed per the active mode and framework.

This can free **execution threads**, yet does not necessarily release **prefetch credit / unacked deliveries**. Spawning unbounded async futures/tasks just shifts the bottleneck from listener threads to executors, memory, and connection pools.

When using asynchronous listeners:

1. Read the exact acknowledge-mode rules for your Spring AMQP version.
2. Bound in-flight async tasks.
3. Handle completion success/failure and manual/automatic ACK per supported APIs.
4. Ensure you never ACK before side effects satisfy success criteria.
5. Test consumer shutdown, timeouts, failed futures, and redelivery.

**An async handler does not turn a blocking HTTP client into non-blocking I/O**, nor does it replace broker-level delayed retries.

### 16.3. Choosing Which Model?

| Scenario | Recommendation |
| --- | --- |
| Rare errors clearing in 50–200 ms; few attempts | Short blocking retry can be simple and good enough. |
| Transient errors lasting 10–30 s under moderate load | Measure C/P/SLA impact; consider moving to a retry queue. |
| Downstream can be offline for minutes | Delayed retry/scheduler; avoid sleeping many listener threads. |
| Need DB rollback and retry state across broker redeliveries | Evaluate stateful retry with transactions/idempotency. |
| Async handler, many I/O calls | Async listener with bounded in-flight work and explicit ACK, plus tailored timeouts/retries. |
| Schema-invalid payload or permanent error | Do not blocking-retry; reject/DLQ, fix contract, and replay afterward. |

## 17. Step-by-Step Hands-On Labs

Exercises use a **test RabbitMQ vhost** and the declared `lab.payments.*` queues; never inject mass errors on queues serving real users. For accurate measurements, run only one listener/container version on the work queue at a time.

### Exercise 1 — Observing Three Attempts Without Three Broker Deliveries

1. Create the listener from section 6.1 with `maxAttempts = 3` and backoffs 1s, 2s.
2. Send `FAIL-001` to `lab.payments.commands.q`.
3. Watch log timestamps/threads and count method invocations.
4. Use broker metrics to observe one delivery staying `unacked` across attempts.
5. After attempts exhaust, record what the recoverer did: reject, requeue, or other.

Explain in one paragraph: **Spring Retry attempts do not equal RabbitMQ redeliveries**.

### Exercise 2 — Increasing Prefetch from 1 to 20

1. Keep `concurrency=1` on a test queue holding 100 messages where the first message hits prolonged failures.
2. Run `prefetch=1` and `prefetch=20` sequentially with identical payloads, retries, timeouts, and downstream stub.
3. Measure `ready`, `unacked`, and when a subsequent healthy message begins processing.
4. Explain why `prefetch=20` does not let one consumer process 20 messages in parallel.

Never look solely at `ready` dropping to conclude higher throughput; measure **ACK rate** and completion time.

### Exercise 3 — Two Consumers Sleeping Together

1. Configure `concurrency=2`, `prefetch=5`.
2. Publish two failing messages to occupy both consumers, followed by 20 valid messages.
3. Observe processing latency on the valid messages and `unacked`.
4. Shorten in-consumer backoff or move the two failing jobs to delayed retry; compare latency on remaining jobs.

State the **root cause**: the queue did not lack registered consumers—the consumers were busy waiting in retries.

### Exercise 4 — Comparing SMLC and DMLC

1. Create two identical queue sets with **different names**, or run SMLC and DMLC sequentially.
2. For SMLC, keep `concurrentConsumers=2` and `prefetch=5`.
3. For DMLC, use `consumersPerQueue=2` with the same prefetch.
4. Run a workload with 20% retrying messages and measure threads, ACK rate, p95 end-to-end latency, `unacked`, and impact on other queues.

Never assume DMLC is always faster; record client executor limits and actual measurements.

### Exercise 5 — Exhausting Retry Budget and Entering DLQ

1. Use section 8's topology with `payments.dlx` and `lab.payments.dead.q`.
2. Configure `RetryInterceptorBuilder.stateless()` with `maxAttempts=4` and `RejectAndDontRequeueRecoverer`.
3. Publish `FAIL-002`.
4. Verify the listener runs at most four attempts for that delivery, then the broker rejects/no-requeue.
5. Inspect the message in the DLQ and compare ID/body/headers with the source.

**If the message misses the DLQ**, inspect exchanges/bindings, permissions, dead-letter config, and recoverer—not just exception logs.

### Exercise 6 — Requeue Loop After Spring Retry Exhausts

In the lab, let a permanent error requeue after `maxAttempts`. Watch one message cycle through **multiple rounds** of Spring Retry. Record separately:

- Total method attempts;
- Broker redelivery count or `redelivered` flag;
- Total loop duration;
- Actual business side effects.

Stop the experiment quickly to avoid a hot loop. Fix via reject/no-requeue + DLQ or a retry queue with a terminal stop.

### Exercise 7 — HTTP Timeout Longer Than Backoff

Use a downstream stub responding slower than the timeout:

1. Set HTTP timeout to 5 seconds.
2. Set `maxAttempts=3` with 1s and 2s backoffs.
3. Predict total consumer occupancy on the failure path: nearly **18 seconds** plus overhead.
4. Measure actual duration and explain why looking only at total backoff = 3 seconds is misleading.
5. Adjust timeout/attempt policy to meet your business SLA.

### Exercise 8 — Non-Blocking Delayed Retry

Create a 10-second delayed retry queue and a separate work queue. On transient failures, forward the job into retry with proper confirmation, then settle the source delivery. Only after the delay should the message return to the work queue.

Compare:

| Metric | Blocking 10 seconds | Delayed retry 10 seconds |
| --- | --- | --- |
| Listener thread during wait | Busy/waiting | Free to process other work |
| Work queue `unacked` for waiting message | Usually stays held | Released after safe forwarding |
| Where waiting message resides | Retry context and unACKed broker delivery | Retry queue/scheduler |
| Complexity and forwarding risk | Lower | Requires confirms/DLX/recovery |

Never ACK the source message before the retry copy is assured per business rules; test the case where retry publish succeeds yet source ACK is lost.

### Exercise 9 — Idempotent Consumer Across Retries and Redeliveries

Have the consumer process `evt-777`, commit to the database, and kill the process before ACK. On broker redelivery, the consumer checks `eventId` in the dedupe table and skips repeating side effects.

**Goal:** prove retry/backoff/prefetch cannot substitute for idempotency and proper transaction design.

### Exercise 10 — Dashboard for a Failure Storm

Simulate 80–100% of messages hitting downstream 503s briefly on a test broker. Track:

- `messages_ready`, `messages_unacknowledged`;
- consumer count and waiting threads;
- ACK throughput, p95 latency, downstream error rate;
- Spring Retry attempts vs. broker redeliveries;
- DLQ depth and retry queue count.

Propose at least two alerts: normal consumer count paired with near-zero ACK rate and high `unacked`; rapidly rising DLQ alongside conversion or downstream errors.

## 18. Decision Checklist and Review Questions

### Pre-Production Checklist for Blocking Retries

1. **Error classification:** Retry only errors with a genuine chance of recovery; never loop malformed JSON or broken contracts.
2. **Attempt budget:** Bounded `maxAttempts`, knowing whether the number includes the initial attempt.
3. **Total timeout:** Sum downstream timeouts, backoff intervals, and overhead; compare against SLA.
4. **Container choice:** Understand SMLC vs. DMLC, handler execution threads, and cross-queue impact.
5. **Prefetch/concurrency:** Test `prefetch=1` or low values for slow work; scale concurrency carefully per capacity.
6. **Explicit ACKs:** Know which listener/recoverer ACKs, rejects/no-requeue, or requeues; never swallow exceptions accidentally.
7. **Retry termination:** Have a DLX/parking queue or business failure state; verify failed messages actually arrive there.
8. **No loops:** Avoid endless immediate requeues and unbounded DLX cycles.
9. **Idempotency:** Keep duplicate handling safe across disconnects, retries, DB commits, and restarts.
10. **Durable origin:** Producer confirmations/outbox when protecting messages before broker acceptance.
11. **Observability:** Measure ready, unacked, ACK throughput, downstream errors, retry attempts, redeliveries, and DLQ separately.
12. **Failure-storm tests:** Simulate correlated mass failures, not only isolated single-message errors.
13. **Escape plan:** Have a path to delayed retries if blocking duration threatens SLAs or outages drag on.

### Self-Check Questions

1. Why does `prefetch=20` not allow a single synchronous consumer to execute 20 handlers in parallel?
2. When stateless Spring Retry runs three attempts in one listener invocation, does the broker necessarily see three deliveries?
3. With `C=3` and `P=10` on one queue, what is the approximate unACKed ceiling under standard QoS?
4. Why can raising prefetch cause `messages_ready` to drop without increasing business throughput?
5. If a message takes 30 ms on success yet hits backoffs of 1s+2s+4s on failure, how long does it occupy a consumer across four failing attempts?
6. How do SMLC and DMLC differ in listener execution threads and concurrency settings?
7. Why can increasing concurrency while downstream returns HTTP 503 make the outage worse?
8. Does `maxAttempts=4` mean four retries after the first attempt or four total attempts?
9. Why can `defaultRequeueRejected=true` cause infinite attempts even when Spring Retry sets `maxAttempts`?
10. How does `RejectAndDontRequeueRecoverer` affect ACK/NACK and DLQ once retries exhaust?
11. If a recoverer merely logs and returns normally, can the source message get ACKed?
12. Why is waiting 10 minutes inside a consumer less efficient than moving the message to a retry queue?
13. After republishing a message to a retry queue, what error can ACKing the source before confirm cause?
14. Does off-consumer retry automatically provide exactly-once processing?
15. If a consumer dies while sleeping, what can happen to an unACKed delivery?
16. Does stateful retry automatically mean non-blocking or durable across all restarts?
17. How do broker redelivery counts and Spring Retry attempt counts differ?
18. How can you tell a queue is stalled by blocking retries rather than missing consumers?
19. Why can sharing one listener between payments and analytics cause head-of-line blocking?
20. When should you pick `prefetch=1` instead of 20, and vice versa?

## 19. References

- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): Spring Retry, advice chains, retry recoverers, and connection errors.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): prefetch, concurrency, acknowledgements, and container attributes.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): `SimpleMessageListenerContainer` and `DirectMessageListenerContainer`.
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener` and choosing a listener container factory.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): fatal message conversion and `ConditionalRejectingErrorHandler`.
- [Spring Boot — AMQP Messaging](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): RabbitMQ listener retry/acknowledge configuration and templates.
- [Spring Retry — Reference](https://docs.spring.io/spring-retry/docs/current/reference/html/): retry policies, backoff, and stateful/stateless retry.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): `basic.qos`, unACKed limits, and per-consumer semantics.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): consumer ACK/NACK, requeue, and publisher confirms.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer concurrency, throughput, and prefetch considerations.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter routing, reject/TTL conditions, and limitations.
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): retry queue TTL and expiration caveats.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limits, dead-lettering, and queue replication.

**Remember:** Blocking retries inside a listener hold **the execution thread** and typically keep **the delivery unACKed** throughout attempts and backoffs. Prefetch governs how many messages the broker can dispatch ahead to a consumer—**it does not increase parallel handler execution**; oversized prefetch can trap many messages in `unacked` while all consumers sleep. Bound attempts + timeouts + backoffs, tune concurrency/prefetch from measurements, classify permanent errors to DLQs, and offload long delays to retry queues/schedulers when needed. Regardless of approach, explicit ACKs, idempotency, publisher confirms, and monitoring ready/unacked/throughput remain independent safeguards against losing or double-processing messages.
