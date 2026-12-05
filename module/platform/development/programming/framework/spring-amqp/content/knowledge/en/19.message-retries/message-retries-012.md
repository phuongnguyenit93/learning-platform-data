# When to Use Local Retry vs. Moving to a Delayed Queue?

A `@RabbitListener` can encounter errors when calling a database, an HTTP API, or decoding data. If an operation hits a 100 ms network hiccup, retrying right inside the same consumer can be the simplest solution. However, if a partner returns `429 Too Many Requests` asking to wait two minutes, holding a listener thread asleep to retry wastes resources, keeps the delivery unacknowledged, and blocks other messages. In that situation, **offloading retries to a delayed queue** is usually a better fit.

This lesson belongs to the **Message Retries** chapter of the **SPRING_AMQP** module. When integrating RabbitMQ with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings, your retry choice directly impacts **acknowledgements, consumer concurrency, dead-lettering, transactions, processing order, idempotency, and observability**. This lesson helps you decide between **local retry (in-process retry)** and **broker-based delayed retry**, while avoiding turning failed messages into infinite loops.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **local in-listener retry**, **immediate broker requeue**, and **delayed retry via a queue**—three distinct mechanisms often lumped together as “retry”.
2. Evaluate expected error recovery duration, attempt counts, thread/channel resources, throughput, and business priority to pick the right mechanism.
3. Configure Spring Retry with `SimpleRabbitListenerContainerFactory`, `RetryInterceptorBuilder`, backoff, and `RejectAndDontRequeueRecoverer`.
4. Design a **work queue → delayed retry queue → work queue** topology with a stop point at a **terminal DLQ**.
5. Explain the risk of **retry publish succeeding while original ACK fails**, and why publisher confirms do not create an atomic transaction.
6. Use retry budgets and event IDs rather than misreading `x-death` as a global business retry count.
7. Test retries, poison messages, broker restarts, DLQs, idempotency, and real latency before deployment.

## 2. Three Mechanisms to Name Accurately

| Mechanism | Path | Where does waiting happen? | What state is the original message in? |
|---|---|---|---|
| **Local retry** | `@RabbitListener → error → Spring Retry/backoff → re-invoke listener` | **Inside the JVM**, usually holding the listener thread | Delivery usually stays **unacked** until completion/recovery |
| **Immediate requeue** | `@RabbitListener → basic.reject/nack(requeue=true) → broker redelivers` | Broker **does not guarantee a delay** | Delivery returns to the queue and can redeliver almost immediately |
| **Delayed retry** | `@RabbitListener → publish/dead-letter → retry queue/delayed mechanism → work queue` | **Inside the broker or a durable scheduler** | Original delivery must be settled; a copy will be redelivered later |

~~~mermaid
flowchart TD
    Q["Work queue"] --> L["@RabbitListener"]
    L --> E{"Which error?"}
    E -->|"Very brief transient"| R["Local retry<br/>a few tries + short backoff"]
    R -->|"Success"| A["Ack"]
    R -->|"Still failing, long wait needed"| H["Handoff to delayed retry"]
    E -->|"Long wait needed"| H
    E -->|"Permanent: invalid schema"| D["Reject without requeue<br/>terminal DLQ"]
    H --> W["Retry queue / scheduler<br/>bounded wait"]
    W --> Q
~~~

**Decision point:** `Thread.sleep(30_000)` inside a listener is **not** a delayed queue. It still ties up the thread, keeps the delivery unacked, and consumes prefetch credit. Conversely, `basicNack(tag, false, true)` is **not** delayed retry: the broker can redeliver almost instantaneously.

## 3. What Does “Local” Mean in Spring AMQP?

For a synchronous listener using `AcknowledgeMode.AUTO`, Spring AMQP can attach a **retry interceptor** to the listener container. When the method throws an exception, the interceptor re-invokes the same handler within the current delivery handling scope per the retry policy and backoff.

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Listener container
    participant R as Spring Retry
    participant S as Business service
    B-->>C: Deliver M1
    C->>R: Invoke handler
    R->>S: Attempt 1
    S-->>R: Timeout
    Note over R: Backoff 300 ms<br/>listener thread still busy
    R->>S: Attempt 2
    S-->>R: Success
    R-->>C: Success
    C->>B: basic.ack(M1)
~~~

In **stateless local retry**, the broker typically sees **one single delivery**, even though the business method ran multiple times. These retries do not increment `x-death` or set `redelivered`, because no broker dead-letter or requeue occurred.

Key traits:

- The handler and backoff occupy a listener **processing slot** for the duration of retries.
- With `SimpleMessageListenerContainer` (SMLC), the listener invoker runs on the container's `TaskExecutor`.
- With `DirectMessageListenerContainer` (DMLC), business callbacks run on RabbitMQ Java client dispatch threads; sleeping for long especially risks stalling callbacks.
- The broker may already have prefetched other messages; while the handler sleeps in backoff, those deliveries keep holding unacked credit.
- If the app/container disconnects, unacked deliveries can be redelivered; in-memory JVM retry counters are not durable history.

### Stateless and Stateful Are Not the Same

**Stateless retry** retries inside a single listener invocation, fitting when there is no outer transaction needing rollback across attempts. **Stateful retry** preserves state across delivery runs, better suiting designs with an outer transaction that must roll back, yet requiring stable message identity (`messageId` or `MessageKeyGenerator`).

Never choose stateful merely thinking “I want multiple retries”, or stateless merely because config is shorter. Transaction boundaries, message identity, and post-exhaustion recoverer behavior are the real criteria.

## 4. When Is Local Retry a Good Choice?

Local retry usually fits when:

1. Errors **are likely to clear fast**, such as optimistic lock conflicts, brief HTTP timeouts, or momentarily busy pools.
2. **Attempt counts are small**: e.g., 2–3 total attempts with backoffs of a few hundred milliseconds.
3. Holding the listener thread carries acceptable cost for your current concurrency.
4. You want to keep processing simple without extra exchanges/queues/metadata for long retries.
5. Business logic allows retrying because idempotency exists or no irreversible side effects ran yet.
6. You have a **recoverer/terminal handler** once attempts run out.

Example of an optimistic lock conflict:

~~~text
Attempt 1: update row -> OptimisticLockException
Backoff: 100 ms
Attempt 2: re-read row version -> update succeeds
Ack message after business logic succeeds
~~~

If each DB call takes ~40 ms and backoff is 100 ms, holding the worker briefly can make sense. Still, measure **p95/p99 latency**, error frequency, and thread saturation rather than picking one universal threshold for every system.

### When Should You Avoid Local Retry?

- An external service returns `Retry-After: 120` seconds.
- A downstream dependency suffers a multi-minute outage.
- Thousands of messages fail together; sleeping every consumer balloons backlog rapidly.
- The handler holds a lock, database transaction, or scarce resource while waiting.
- Workers/deployments may change between attempts; JVM memory is not for long-term retry schedules.
- You want independent tracking of retry counts, dead-lettering, alerts, and retention limits.

**Thresholds are not hard rules:** “under one second local, over one second delayed” is only a heuristic. With 2 consumers, waiting 3 seconds can hurt badly; under ultra-low traffic, waiting 3 seconds might be fine.

## 5. Configuring Local Retry with Spring Boot

On Spring Boot 3.x versions supporting these properties, you can configure the default `SimpleRabbitListenerContainerFactory`:

~~~yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        concurrency: 4
        prefetch: 10
        retry:
          enabled: true
          max-attempts: 3
          initial-interval: 300ms
          multiplier: 2.0
          max-interval: 2s
~~~

In this configuration, `max-attempts: 3` means **at most three listener calls including the first**, not three retries on top of the first. On consecutive failures, illustrative waits are **300 ms** and **600 ms**, excluding execution time per attempt.

Points to check:

- Spring Boot applies properties to the **default factory**; listeners specifying `containerFactory="specialFactory"` may not inherit those settings.
- Do not merely enable `retry.enabled` and assume exhausted messages always land in a DLQ; define the final recoverer/error handler and configure the DLX.
- `default-requeue-rejected: false` prevents broker hot requeues after final failure, yet can also reject transient errors without proper recoverers/retries.
- Property names/bindings vary across Spring Boot versions, especially with custom factories or Spring AMQP dependency overrides. Check application properties for your exact version.

## 6. Configuring Local Retry in Java with a Terminal Recoverer

To attach a tailored policy to a listener, build a factory using Spring Boot's configurer. This example targets Spring Boot/Spring AMQP versions with these APIs:

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LocalRetryConfiguration {

    @Bean
    SimpleRabbitListenerContainerFactory localRetryFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);

        factory.setAdviceChain(
                RetryInterceptorBuilder.stateless()
                        .maxAttempts(3)
                        .backOffOptions(300L, 2.0, 2000L)
                        .recoverer(new RejectAndDontRequeueRecoverer())
                        .build()
        );
        return factory;
    }
}
~~~

Note: `RetryInterceptorBuilder.stateless()` applies **Spring Retry inside the listener chain**. Upon exhaustion, `RejectAndDontRequeueRecoverer` tells the container to **reject without requeue**. If the work queue has a valid terminal DLX, the broker routes the message to the DLQ; without a DLX/binding, the message can be discarded.

Never attach manual advice **and** also enable Boot retry without checking, as you can accidentally nest two retry layers and exceed intended attempts. If the listener has an outer transaction, consider **stateful retry** rather than applying stateless retry blindly.

### Listener and Exception Classification

~~~java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryUpdateListener {

    private final InventoryService inventoryService;

    public InventoryUpdateListener(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @RabbitListener(
        queues = "inventory.update.q",
        containerFactory = "localRetryFactory")
    public void onMessage(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                    "Missing orderId");
        }
        inventoryService.updateForOrder(orderId);
    }
}
~~~

`InventoryService` is an illustrative business component. Exceptions seen by Spring Retry may be wrapped in `ListenerExecutionFailedException`; **default retry policies can retry permanent errors too** unless a classifier is configured. An exception intended for final rejection does not automatically make the interceptor skip earlier attempts.

To **exclude schema errors from retries right away**, configure an exception classifier with `traverseCauses`, or route permanent data errors through a dedicated path. Verify behavior for your Spring Retry version and confirm listener invocation counts with integration tests.

## 7. Delayed Retry: Moving Wait Time Off the Listener Thread

When waits span seconds, minutes, or hours, it usually makes more sense to **settle the original delivery** and let the broker/scheduler hold a retry copy until later.

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ work queue
    participant L as Listener
    participant P as RabbitTemplate retry publisher
    participant R as RabbitMQ delayed retry queue
    B-->>L: Delivery M1
    L->>L: Attempt 1 -> transient failure
    L->>P: Publish retry copy M1' + attempt=1
    P->>R: Send to retry exchange/queue
    R-->>P: Publisher confirm (if enabled)
    L->>B: Ack original delivery once handoff is safe
    Note over R: Hold ~30 seconds per message TTL
    R-->>B: Expired -> dead-letter to work exchange
    B-->>L: Delivery M1'
~~~

Advantages:

- The listener thread is freed immediately after the **handoff**.
- No delivery sits unacked just to sleep for a long wait.
- Easy to monitor retry-waiting queues separately from the active work queue backlog.
- You can adjust worker counts between attempts and throttle re-intake when the system recovers.
- Delays can be structured into backoff tiers (e.g., 30 seconds, 2 minutes, 10 minutes).

In return, the system must manage **retry copies, routing, publisher confirms/returns, retry attempt metadata, idempotency, DLQs**, and the non-atomic publish/ack risks.

## 8. Decision Table: Local or Delayed?

| Question | Lean toward local retry | Lean toward delayed retry |
|---|---|---|
| How quickly do failures usually clear? | Tens or hundreds of ms | Tens of seconds to many minutes |
| Expected retry count | Small (e.g., 2–3) | Multiple wait stages with explicit budgets |
| Listener concurrency | Spare capacity and rare errors | Scarce threads/consumers, large backlog |
| Can deliveries stay unacked? | Acceptable briefly | Undesirable to hold unacked for long |
| Need retry schedule to survive restarts? | Unimportant or safe to redo | Need durable schedule across deploys/restarts |
| Processing order | Want minimal reordering within one consumer | Acceptable if retries run behind newer messages |
| Infrastructure complexity | Prefer simplicity | Willing to manage extra queues/exchanges/monitoring |
| Permanent data error | **Choose neither** | **Choose neither**: terminal DLQ/quarantine |
| Uncertain whether business transaction committed? | Retry only if side effects are idempotent | Clarify state before handoff/replay |

### A Practical Rule

Use **local retry** for rare errors expected to resolve quickly with minimal worker occupancy. Use **delayed retry** when **freeing resources** while external dependencies remain down is paramount. Use **terminal reject/DLQ** for data or contracts that cannot succeed without fixing code or messages.

There is no absolute time cutoff. Decide by **percentage of worker capacity tied up during failures**, throughput, service-level objectives, and broker operational overhead.

## 9. Quick Concurrency Budget Math Before Choosing

Suppose you run:

~~~text
4 replicas
4 consumers / replica
= 16 consumer slots

Each failing message:
  attempt 1: 200 ms
  backoff 1: 2 seconds
  attempt 2: 200 ms
  backoff 2: 5 seconds
  attempt 3: 200 ms

Total time holding one slot ≈ 7.6 seconds.
~~~

If **all 16 consumers simultaneously** hit failures, for the next ~7.6 seconds zero slots remain to process new messages on this workload. That excludes slow I/O, JVM queueing, and transaction time. Setting `prefetch=50` does not create 50 extra business threads; it just leaves many messages **unacked** while consumers sleep.

When switching to a retry queue, a brief failure plus handoff finishes in a couple hundred milliseconds, freeing threads for other messages. In exchange, the broker holds the copies awaiting retry; if 100,000 messages all wait 10 minutes, monitor **queue capacity, quotas, TTL/DLX, and re-entry surge capacity when they return together**.

### Avoiding a “Retry Storm” When Downstream Recovers

A major outage followed by identical 30-second retries can send a wave of messages back all at once. Mitigations:

- Exponential backoff with **jitter** where the scheduling mechanism supports it.
- Consumer concurrency/throughput caps aligned with downstream capacity.
- Dividing retry stages into sensible buckets or using a scheduler with per-message delays.
- Circuit breakers stopping new requests from overloading a recovering dependency.
- Tracking queue age and enforcing business expiration deadlines on messages.

Good retries do more than avoid losing messages; they also **prevent incidents from cascading**.

## 10. Illustrative Topology: Work, Delayed Retry, and Terminal DLQ

In the lab, we use **application republish to retry queue** instead of letting the work queue DLX straight into the retry queue. Reason: the application controls how many times to retry, while permanent or exhausted failures go to the **terminal DLQ**.

~~~mermaid
flowchart LR
    P["Producer"] --> WX["lab.retry.work.x<br/>direct"]
    WX -->|"work"| WQ["lab.retry.work.q"]
    WQ --> L["@RabbitListener"]
    L -->|"Transient, budget remains"| RX["lab.retry.delay.x<br/>direct"]
    RX -->|"delay"| RQ["lab.retry.delay.30s.q<br/>TTL 30s"]
    RQ -->|"TTL expired<br/>DLX to work.x"| WX
    L -->|"Permanent/exhausted<br/>reject false"| DX["lab.retry.dead.x"]
    DX -->|"dead"| DQ["lab.retry.dead.q<br/>terminal"]
~~~

**Look closely at the two different flows:**

- Retry: the consumer **publishes a new copy** to `lab.retry.delay.x`, awaits proper confirmation, and returns so `AUTO` ACKs the original delivery. Only after the delay queue's TTL expires does it dead-letter the retry copy back to the work queue.
- Terminal: the consumer throws `AmqpRejectAndDontRequeueException` or the container rejects without requeue; the broker uses the **work queue's DLX** to route the original delivery to the terminal queue.

If you wire **work queue DLX directly to retry queue** and retry queue TTL dead-letters back to work queue, the topology **can loop infinitely**. Using that variant requires a layer enforcing attempt budgets and a terminal exit; TTL alone is not a retry limit.

## 11. Declaring the Topology in Spring AMQP

Example for a Spring Boot app with `spring-boot-starter-amqp`, AMQP 0-9-1, and `RabbitAdmin`/proper topology management:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DelayedRetryTopology {

    @Bean
    DirectExchange retryWorkExchange() {
        return new DirectExchange("lab.retry.work.x", true, false);
    }

    @Bean
    DirectExchange retryDelayExchange() {
        return new DirectExchange("lab.retry.delay.x", true, false);
    }

    @Bean
    DirectExchange retryDeadExchange() {
        return new DirectExchange("lab.retry.dead.x", true, false);
    }

    @Bean
    Queue retryWorkQueue() {
        return QueueBuilder.durable("lab.retry.work.q")
                .deadLetterExchange("lab.retry.dead.x")
                .deadLetterRoutingKey("dead")
                .build();
    }

    @Bean
    Queue retryDelayQueue() {
        return QueueBuilder.durable("lab.retry.delay.30s.q")
                .ttl(30_000)
                .deadLetterExchange("lab.retry.work.x")
                .deadLetterRoutingKey("work")
                .build();
    }

    @Bean
    Queue retryTerminalQueue() {
        return QueueBuilder.durable("lab.retry.dead.q").build();
    }

    @Bean
    Binding retryWorkBinding(
            Queue retryWorkQueue, DirectExchange retryWorkExchange) {
        return BindingBuilder.bind(retryWorkQueue)
                .to(retryWorkExchange).with("work");
    }

    @Bean
    Binding retryDelayBinding(
            Queue retryDelayQueue, DirectExchange retryDelayExchange) {
        return BindingBuilder.bind(retryDelayQueue)
                .to(retryDelayExchange).with("delay");
    }

    @Bean
    Binding retryTerminalBinding(
            Queue retryTerminalQueue, DirectExchange retryDeadExchange) {
        return BindingBuilder.bind(retryTerminalQueue)
                .to(retryDeadExchange).with("dead");
    }
}
~~~

This is a **lab topology**; do not copy queue names and TTLs to production without reviewing:

1. `30_000` is in milliseconds. The delay queue has no business consumer; it holds messages until TTL expires.
2. Retried copies are **dead-lettered from the delay queue**, so `x-death` upon returning to the work queue can show `queue=lab.retry.delay.30s.q, reason=expired`.
3. The work queue only DLXs **to the terminal queue**, never dead-lettering itself to the retry queue.
4. Exchanges/queues/bindings must be declared in the **right virtual host** with matching permissions. If resources already exist with different arguments/durability/type, redeclaring can fail with `PRECONDITION_FAILED`.
5. In production, RabbitMQ recommends managing TTL/DLX via **policies** when frequent changes are needed; hardcoded queue arguments cannot be altered easily on existing queues.

## 12. Handoff Mechanics: Publish Retry First, ACK Original After

Suppose a consumer receives `eventId=evt-201` while a dependency is temporarily down. The app wants to send a copy to the delay queue and then ACK the original:

~~~text
1. Receive original delivery M0 from work.q.
2. Read retryAttempt and eventId per contract.
3. If budget remains, create copy M1 with retryAttempt+1.
4. Publish M1 to delay exchange.
5. Verify publisher confirm and mandatory return.
6. Only once handoff is confirmed, complete listener so container ACKs M0.
7. If handoff fails, do NOT ACK M0 as if forwarding succeeded.
~~~

**A risk publisher confirms alone cannot eliminate:**

~~~mermaid
sequenceDiagram
    participant L as Consumer
    participant P as Retry publisher
    participant B as RabbitMQ
    L->>P: Publish M1 retry copy
    P->>B: basic.publish(M1)
    B-->>P: Publisher confirm ACK
    Note over L: M1 confirmed by broker
    L--xB: Connection lost before ACKing M0
    Note over B: M0 may redeliver<br/>while M1 also waits in retry
~~~

The system can then hold **two copies of the same logical event**. That is the tradeoff of “publish copy + ack original” handoffs across two independent settlements. **Publisher confirms are not a distributed transaction** across publish and consumer ACK, nor across the business database. Systems need idempotency/stable event IDs and explicit handling for uncertain outcomes.

### What If Publishing Fails?

Never return normally and let the container ACK the original when the retry copy is not confirmed by the broker. Throw/signal failure so the container follows its settlement policy, while alerting on retry-infrastructure failures. Nor should you blindly `basicNack(requeue=true)` continuously when the broker is down: that creates a hot loop. Use backoff/recovery, retry caps, and publish-failure monitoring.

## 13. Example Consumer Forwarding Messages to a Delay Queue

The example prioritizes **clarity of mechanics**, using raw `Message` to preserve body and application headers without mixing JSON converter versions. It targets Spring AMQP 3.x with `CorrelationData.getFuture()` and matching callbacks.

### 13.1. Configuring Publisher Confirms and Returns

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
~~~

**This configuration is an illustrative skeleton, not a complete durability guarantee.** If using a custom `RabbitTemplate` or `ConnectionFactory`, verify confirms/returns are actually enabled. `mandatory=true` and `publisher-returns=true` detect unroutable publishes; a broker confirm ACK alone **does not prove** the message entered the destination queue without mandatory returns.

### 13.2. Listener with a Budget of at Most Three Delay Handoffs

~~~java
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class DelayedRetryConsumer {

    private static final int MAX_DELAY_HANDOFFS = 3;
    private final RabbitTemplate rabbitTemplate;
    private final OrderProcessor orderProcessor;

    public DelayedRetryConsumer(
            RabbitTemplate rabbitTemplate, OrderProcessor orderProcessor) {
        this.rabbitTemplate = rabbitTemplate;
        this.orderProcessor = orderProcessor;
    }

    @RabbitListener(queues = "lab.retry.work.q")
    public void consume(Message source) throws Exception {
        MessageProperties original = source.getMessageProperties();
        String eventId = (String) original.getHeaders().get("event-id");
        if (eventId == null || eventId.isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                    "event-id is required");
        }

        Object raw = original.getHeaders().get("retry-attempt");
        int attempt = raw instanceof Number n ? n.intValue() : 0;
        if (attempt < 0 || attempt > MAX_DELAY_HANDOFFS) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid retry-attempt");
        }

        try {
            orderProcessor.handle(eventId, source.getBody());
        } catch (PermanentOrderException error) {
            throw new AmqpRejectAndDontRequeueException(
                    "Permanent failure for event " + eventId, error);
        } catch (TemporaryOrderException error) {
            if (attempt >= MAX_DELAY_HANDOFFS) {
                throw new AmqpRejectAndDontRequeueException(
                        "Retry budget exhausted for " + eventId, error);
            }
            publishRetryCopy(source, eventId, attempt + 1);
            // AUTO listener returns => container ACKs original delivery.
        }
    }

    private void publishRetryCopy(
            Message source, String eventId, int nextAttempt)
            throws Exception {

        MessageProperties old = source.getMessageProperties();
        MessageProperties copy = new MessageProperties();
        copy.setContentType(old.getContentType());
        if (old.getContentEncoding() != null) {
            copy.setContentEncoding(old.getContentEncoding());
        }
        copy.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        copy.setMessageId(old.getMessageId());
        copy.setCorrelationId(old.getCorrelationId());

        for (Map.Entry<String, Object> e : old.getHeaders().entrySet()) {
            if (!e.getKey().startsWith("x-")) {
                copy.setHeader(e.getKey(), e.getValue());
            }
        }
        copy.setHeader("retry-attempt", nextAttempt);
        copy.setHeader("event-id", eventId);
        Message retryMessage = new Message(
                source.getBody().clone(), copy);

        CorrelationData correlation = new CorrelationData(
                "retry:" + eventId + ":" + nextAttempt
                        + ":" + UUID.randomUUID());

        rabbitTemplate.send(
                "lab.retry.delay.x", "delay", retryMessage, correlation);

        CorrelationData.Confirm confirm =
                correlation.getFuture().get(5, TimeUnit.SECONDS);

        if (!confirm.isAck() || correlation.getReturned() != null) {
            throw new IllegalStateException(
                    "Retry copy not confirmed/routed: " + eventId);
        }
    }
}
~~~

Here `OrderProcessor`, `PermanentOrderException`, and `TemporaryOrderException` are **business components you must define** in the application. `CorrelationData.Confirm` and `getReturned()` must be checked against **your exact Spring AMQP version**; this snippet illustrates one API variant, not a drop-in across every version.

**Read the boundaries carefully:**

- The `event-id` header must be created by the producer **stably across every retry**. Never generate a new event ID when republishing the same logical event.
- `retry-attempt` is the **application's attempt budget**, not `x-death.count`. `MAX_DELAY_HANDOFFS=3` allows up to three **delay handoffs** beyond the initial processing attempt.
- The snippet preserves application headers while stripping broker-generated `x-*` headers. This is an illustrative convention; in production, whitelist headers per contract and size limits.
- Awaiting the confirm future with a timeout avoids **blindly ACKing the original**. If confirmation is uncertain, the original may still need reprocessing, so idempotency remains mandatory.
- The code intentionally **does not attach extra Spring Retry advice**: copy-publish failures and business failures follow different policies. In production, define recovery when the retry exchange/broker fails without unbounded auto-requeue.
- A publisher confirm ACK does not mean the consumer has run the retried copy yet. Monitor and test the retry queue and its DLX path back to the work queue too.

### 13.3. Why Is This Code Still Not Exactly-Once?

There remains a gap between **confirming the retry copy** and **ACKing the original**. If the ACK is lost, both copies can be processed. When strong consistency is required, use event IDs with idempotency, persist handoff/retry state in a database, or use a transactional outbox. Simply raising the publisher confirm timeout will not solve this.

## 14. Stopping Point: Terminal DLQ and Permanent Errors

A retry system is safe only when it knows **when to stop retrying**.

| Condition | Decision | Reason |
|---|---|---|
| Invalid JSON or unreadable by converter | Reject/quarantine immediately | The same bytes will keep failing |
| Unsupported schema version | Terminal DLQ; alert to upgrade producer/consumer | Waiting longer does not change decoding capability |
| 100 ms DB timeout, first occurrence | Short local retry with backoff | High chance of quick recovery |
| HTTP 429, `Retry-After` 60s | Bounded delayed retry | Sleeping a worker for 60s is wasteful |
| Payment API timeout that may have charged | Check status/idempotency before retrying | Cannot blindly retry |
| Retry budget exhausted | Terminal queue + alert/runbook | Avoids hot loops and infinite delay loops |
| Event exceeded business expiration | Reject/quarantine or compensating action | Even a successful retry may violate business rules |

**Never confuse a “terminal DLQ” with a “retry queue with TTL”.** A terminal DLQ holds messages for inspection and controlled decisions; it **never dead-letters back to the work queue automatically**. A queue named `*.dlq` configured with TTL and DLX routing back to work is actually a retry queue, not terminal quarantine.

### Poison Messages and `ConditionalRejectingErrorHandler`

Spring AMQP includes `ConditionalRejectingErrorHandler` to recognize certain fatal conversion/method-binding errors and reject without requeue even when general settings favor requeuing. If a fatal message already carries `x-death`, depending on version and `discardFatalsWithXDeath`, the handler may even discard it to break dead-letter cycles.

Therefore, if your design requires **capturing every failed message for inspection**, test actual error-handler behavior and terminal topology rather than assuming every failure enters the business listener and then the DLQ.

## 15. `x-death` Helps Observability, Yet Is Not a General Retry Budget

When a message is dead-lettered, RabbitMQ adds the `x-death` header (AMQP 0-9-1) with entries grouped by **queue and reason**. For example:

~~~text
x-death:
  - queue: lab.retry.delay.30s.q
    reason: expired
    count: 2
~~~

This tells you the message **expired and dead-lettered from the delay queue** twice in broker history. However:

- Local Spring Retry **does not** increment `x-death`.
- Direct `basicNack(requeue=true)` **does not** create dead-letter history just from requeuing.
- Republishing a new copy may not retain prior broker history; RabbitMQ 4.0+ does not accept client-forged `x-death` headers as broker-managed metadata.
- `x-death[0].count` describes only **one queue/reason**, not total business attempts.
- Manual replay from a DLQ must have an explicit policy on **whether to reset or preserve the retry budget**.

In section 13's model, application-set `retry-attempt` tracks delay handoffs, while `x-death` provides broker observability. Sanitize headers arriving from untrusted producers; rely on trusted event IDs and RabbitMQ publish/consume permissions.

## 16. TTL/DLX or Delayed Exchange / Quorum Delayed Retry?

Multiple mechanisms introduce delays, and they are not identical:

| Mechanism | How it works | Pros | Limitations |
|---|---|---|---|
| **TTL + DLX retry queue** | Message waits in queue; upon TTL expiration dead-letters to work exchange | No extra plugin; easy to illustrate | Extra topology, dead-letter overhead, attempt budget tracking |
| **Fixed delay buckets** | `retry.10s.q`, `retry.1m.q`, `retry.5m.q` | Easy stage and backoff control | More queues/bindings, stage orchestration needed |
| **Per-message TTL in one queue** | Each message carries its own expiration | Customizable per-message delay | Suffers from **head-of-line blocking**: expired messages sit behind unexpired ones |
| **Delayed message exchange plugin** | Exchange holds message until scheduled routing time | Supports per-message delays | Plugin/version dependent, specific durability/operability traits; not present on all brokers |
| **Quorum delayed retry** | Broker feature in supporting RabbitMQ versions | Reduces need for DLX loops, broker-native semantics | Must check queue type/version, delay config, and delivery limit |
| **External durable scheduler/outbox** | Retry schedule stored in DB/orchestration service | Flexible policy and audit control | Operational complexity; must maintain data consistency |

RabbitMQ offers **quorum queue delayed retry** in newer releases; on RabbitMQ 4.3+ systems, consult the quorum queue / delayed retry docs before building new TTL/DLX loops. Never assume your running cluster supports this feature or that classic queues behave identically.

### Head-of-Line Blocking and TTL

If a single queue holds:

~~~text
M1: TTL = 5 minutes, arrived first
M2: TTL = 10 seconds, arrived second
~~~

In some **per-message TTL** setups, M2 can remain un-dead-lettered even after expiring because it sits behind unexpired M1. Consequently, **one queue mixing per-message TTLs is not a second-accurate scheduler**. Using separate retry buckets with **fixed queue-level TTLs** avoids this queueing anomaly for many workloads, or choose an appropriate scheduling mechanism.

TTL expiration is also not a guarantee of exact-millisecond redelivery. Broker load, queue semantics, dead-lettering, and downstream backlogs can extend real latency.

## 17. Processing Order and Idempotency

Moving failed message M2 to a delay queue lets the work queue continue processing M3 and M4 before M2 returns. Thus, delayed retry commonly **alters completion order** relative to initial publish order.

~~~text
Publish:    M1 -> M2 -> M3
Consume:    M1 ✔, M2 fails -> retry 30s, M3 ✔
After 30s:  M2 returns and processes ✔
Completion: M1 -> M3 -> M2
~~~

If events are independent, this is acceptable and improves throughput. If M3 **strictly depends on M2**, never swap local retry for delayed retry while ignoring ordering constraints.

Options to consider:

- Attach per-aggregate sequence numbers and defer out-of-order early arrivals.
- Partition messages by aggregate key if workload and topology support it.
- Design idempotent **state machines** rather than relying purely on arrival order.
- Use locks or dedicated queues for groups genuinely requiring strict ordering, accepting lower throughput.

**Idempotency is mandatory for both retry approaches.** Even local retry can execute side effects twice if the first attempt partially succeeds before throwing. After reconnects, the broker can also redeliver unacked messages. Stable event IDs and unique constraints inside business transactions protect against duplicate damage.

## 18. Case Studies: Picking Retries for Real Failures

### 18.1. Optimistic Lock Conflict Updating Inventory

**Context:** two consumers update the same SKU; one transaction hits an optimistic lock conflict. Contention normally clears quickly.

**Choice:** local retry 2–3 attempts with short backoff (e.g., 50–200 ms), re-reading state before retrying. If conflicts persist, route to terminal handling or a controlled serialization queue.

**Avoid:** retrying infinitely inside the old rolled-back transaction; start a proper fresh transaction boundary per attempt.

### 18.2. Email API Returns HTTP 429, `Retry-After` 90 Seconds

**Context:** retrying early is guaranteed to hit rate limits again.

**Choice:** delayed retry around the requested wait, adding jitter and capping total attempts/message age. Free listener slots for other events.

**Avoid:** sleeping 100 listener threads for 90 seconds or hammering `basicNack(requeue=true)`.

### 18.3. JSON Payload with Unsupported Schema Version

**Context:** consumer code cannot deserialize or validate the current payload.

**Choice:** terminal reject/quarantine with metadata to investigate producer/schema; fix and replay with controls.

**Avoid:** local retries or hours-long TTL loops—the same bytes with the same converter will keep failing.

### 18.4. Payment Request Times Out, Outcome Unknown

**Context:** the payment gateway may have charged the card, yet the response was lost.

**Choice:** query status by idempotency key/transaction reference before retrying; if waiting for partner settlement, use bounded delayed retry.

**Avoid:** firing a brand-new charge immediately assuming “timeout means never charged”.

### 18.5. 15-Minute Database Outage

**Context:** every consumer throws connection exceptions; 30,000 messages are queued.

**Choice:** circuit breaker, stop/pause consumption if appropriate, delayed retry/backpressure with rate-limited recovery. Monitor DLQ and message age.

**Avoid:** letting `defaultRequeueRejected=true` create a hot loop or holding every worker in long backoffs.

## 19. Mandatory Test Matrix

| Test | Setup / action | Expected verification |
|---|---|---|
| A | Local retry: fail attempt 1, succeed attempt 2 | Method called twice, delivery ACKed; `x-death` does not increment |
| B | Local retry: fail across all max attempts | Terminal recoverer runs; message enters terminal DLQ via DLX if valid |
| C | Local retry with nearly full thread pool | Other handlers wait during backoff; measure active threads, ready/unacked |
| D | Delayed retry: transient error, budget remaining | Copy published with confirm/routing, original ACKed, copy sits in delay queue |
| E | Delay TTL expires | Copy dead-letters back to work exchange and is reconsumed |
| F | Delayed retry budget exhausted | Rejected without requeue and terminal DLQ receives message |
| G | Retry exchange missing / wrong binding | Handoff fails; original is NOT ACKed as if retried |
| H | Broker disconnects between copy confirm and original ACK | Possible duplicate; consumer idempotency blocks duplicate side effects |
| I | Malformed JSON | No infinite retries; error handler/quarantine handles per policy |
| J | `basicNack(requeue=true)` | No guaranteed delay; can hot loop |
| K | Two ordered dependent messages | Retrying M2 allows M3 to finish first; ordering design remains safe |
| L | Broken DLX/TTL path | Alerts/metrics catch messages failing to return to work or reach terminal |

### How to Structure Tests

1. Use a test RabbitMQ broker and dedicated queues/exchanges, never production.
2. Give each scenario a distinct **`eventId`** and clean queue; enable only needed consumers.
3. For local retry, use counters/latches to verify **business attempt counts** and real backoffs, not just exception assertions.
4. For delayed queues, inspect **messages inside the retry queue**, TTL timing, confirm/return callbacks, and subsequent reprocessing.
5. Use Awaitility/latches or bounded waits for async assertions instead of asserting immediately after `convertAndSend`.
6. Verify the terminal queue does not automatically loop back to work, and test broker restarts/disconnects.
7. Check unacked counts, DLQ depth, broker logs, and database side effects to confirm end-to-end behavior.

Never run hot-loop stress tests on a shared broker. With `defaultRequeueRejected=true`, ensure a test safeguard stops the listener after a fixed attempt count or duration.

## 20. Operational Observability and Alerting

Do not measure only “retry succeeded”. Dashboards must distinguish **retry latency** from **held resources**:

| Metric | Local retry | Delayed retry |
|---|---|---|
| Handler attempts / message | Spring Retry counter or business metric | Application `retry-attempt` and per-consumption counts |
| Listener active threads | Rises during retries/backoff | Typically drops after handoff |
| `messages_unacknowledged` | Delivery can stay unacked across all attempts | Original delivery settles after handoff |
| Queue ready backlog | Can grow while workers are occupied | Work queue keeps flowing; retry queue holds waiting copies |
| Retry queue depth / oldest age | No separate queue | Essential to spot waiting schedules |
| Publisher confirm/return errors | Not required for local retries | Critical when publishing retry copies |
| DLQ/quarantine count | After final recoverer/reject | After attempt budget exhaustion or permanent errors |
| p95/p99 business latency | Includes local backoff | End-to-end including time spent in retry queue |

**Useful alerts:** retry queue oldest age breaches SLA; work queue backlog climbs while local retries occupy all consumer slots; missing publisher confirms; rising returns from broken bindings; terminal DLQ spiking by exception type; events retrying repeatedly with no business progress.

Logs should include `eventId`, `retry-attempt`, error type, scheduled delay, actual delay, exchange/routing key, confirm outcome, and DLQ decision. Never log bodies containing personal data or tokens.

## 21. Common Mistakes and Fixes

| Design mistake | Consequence | Fix |
|---|---|---|
| Using `Thread.sleep(60_000)` in a listener to “delay” | Ties up workers/channels; backlog grows | Move to delayed queue/scheduler |
| `basicNack(requeue=true)` expecting a 30-second wait | Broker can redeliver immediately | Use broker delay mechanism or queue TTL |
| `defaultRequeueRejected=true` with no cap | Poison hot loop | Classify + finite retries + terminal exit |
| Work DLX ↔ retry TTL forming an infinite cycle | Failed messages cycle forever | Add attempt budgets and terminal routing |
| Publishing copy and returning without confirm | May ACK original even if copy never arrived | Use confirms/returns and strict handoff checks |
| Trusting publisher ACK means copy reached intended queue | Unroutable messages can still confirm | Mandatory returns and binding tests |
| Confirming copy and assuming zero duplicates | Original ACK can be lost | Stable event IDs and idempotency |
| Using `x-death[0].count` as total retries | Miscounts requeues, local retries, and republishes | Maintain explicit attempt metadata contract |
| Same retry policy for invalid JSON and HTTP 503 | Wastes resources; fills delay queue with poison | Separate permanent vs. transient errors |
| Retrying M2 while treating M3 as independent | Corrupted business ordering | Sequencing / state machines / aggregate ordering |
| Forgetting to monitor retry queue oldest age | Delayed messages stall unnoticed | Metrics, SLAs, dead-letter alerts |
| Enabling two retry layers together uncontrollably | Multiplies attempts unexpectedly | Define ordering, budgets, and ownership |

## 22. Self-Check Exercises

### Exercise 1 — Local Retry or Delayed Retry?

An API occasionally returns 503 and recovers within 200 ms; listener concurrency=20, low traffic. Which should you start with?

**Suggested answer:** short local retry for a few attempts with brief backoff, measuring thread occupancy and failure rate; on exhaustion, route to terminal or a budgeted delayed stage.

### Exercise 2 — `Retry-After` 120 Seconds

A service returns `429` with `Retry-After: 120`. Should the listener thread run `sleep(120_000)`?

**Answer:** no, when concurrency and threads matter. Choose delayed retry or a durable scheduler with matching delay, backpressure, and attempt caps.

### Exercise 3 — Why Is NACK Not a Delay?

A listener throws `ImmediateRequeueAmqpException`. Is the message guaranteed to redeliver after at least one second?

**Answer:** no. It is a requeue request; the broker can redeliver immediately with no built-in backoff schedule.

### Exercise 4 — Local Max Attempts

How many handler calls and backoff waits does `maxAttempts(3)` with `backOffOptions(300, 2.0, 2000)` typically produce when always failing?

**Answer:** up to 3 total attempts and two illustrative waits of 300 ms and 600 ms, excluding business method duration and version-specific config differences.

### Exercise 5 — Non-Atomic Handoff

The consumer received a confirm for the retry copy yet lost the connection before ACKing the original. State the risk.

**Answer:** the original can redeliver while the retry copy also exists, creating duplicates. You need event IDs and idempotent consumers; confirms do not create an atomic transaction.

### Exercise 6 — `x-death` and Attempts

Spring Retry calls a listener 3 times within one delivery and then ACKs. Will `x-death.count=3`?

**Answer:** no. Local retries alone generate zero dead-letter events.

### Exercise 7 — Terminal Queue

A queue named `orders.dlq` has a TTL and dead-letters back to the work queue. Is it truly a terminal DLQ?

**Answer:** no—it is a timed retry queue. A terminal queue does not automatically return messages to work without an approved replay.

### Exercise 8 — Processing Order

M1, M2, and M3 are published in order; M2 enters a 30-second delayed retry. Can M3 complete before M2?

**Answer:** yes. If M3 depends on M2, add sequencing logic or dedicated ordering rather than relying solely on queue FIFO.

### Exercise 9 — When to Avoid All Retries?

A consumer hits an unsupported schema version. Will raising local retries or TTL delays help?

**Answer:** usually no; permanent errors belong in terminal/quarantine storage, followed by schema/code fixes and controlled replay afterward.

## 23. Pre-Production Checklist

- [ ] Classify exceptions into **permanent, transient, and unknown outcome**; never retry every error identically.
- [ ] Define concrete retry budgets and business deadlines; route exhausted messages to terminal DLQ/quarantine.
- [ ] For local retries, calculate consumer slots held by attempts/backoff and prefetched unacked messages.
- [ ] For DMLC, remember listener callbacks execute on RabbitMQ client dispatch threads; avoid arbitrary long sleeps.
- [ ] Use Spring Retry `maxAttempts`, backoff, recoverer, and exception classifier matching your version.
- [ ] Avoid overlapping local retry advice and Boot auto-retry without knowing combined total attempts.
- [ ] For delayed retries, verify clear work/delay/terminal topology with no infinite TTL/DLX loops.
- [ ] When publishing retry copies, enable confirms + returns/mandatory per publish route; never ACK the original when handoff is uncertain.
- [ ] Accept the publish-confirm/consumer-ack gap and enforce **event IDs + idempotency**.
- [ ] Validate schemas/headers when copying messages; never forge broker-managed `x-death` headers.
- [ ] Never confuse `basicNack(requeue=true)` with delayed retry.
- [ ] Evaluate queue-level TTL buckets, per-message TTL head-of-line blocking, and version-specific broker delay features.
- [ ] Add backpressure/jitter to prevent retry storms when downstream recovers.
- [ ] If business logic depends on ordering, design explicit sequencing/aggregate keys before offloading to delay queues.
- [ ] Monitor retry attempts, active threads, ready/unacked, delay-queue oldest age, publish confirms/returns, and DLQs.
- [ ] Test against real RabbitMQ: success after retry, exhaustion, poison JSON, missing bindings, disconnects, duplicates, restarts, and replays.
- [ ] If self-managing topology, verify permissions, vhosts, queue types, TTL/DLX policies, and durability.

## 24. Official References

APIs and delay mechanisms can vary by **Spring AMQP, Spring Boot, and RabbitMQ version**. Cross-check against the exact versions your application runs:

- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): local retry, stateful/stateless, `RetryInterceptorBuilder`, recoverers, and error classification.
- [Spring AMQP 3.2 — Resilience](https://docs.spring.io/spring-amqp/reference/3.2/amqp/resilience-recovering-from-errors-and-broker-failures.html): Spring AMQP 3.x examples, broker-based retries, and recoverers.
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `AcknowledgeMode`, `defaultRequeueRejected`, `prefetch`, concurrency.
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, mandatory returns, and publish outcomes.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): auto-configuration of listener factories and templates.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX, retry cycles, `x-death`, and delayed retries.
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): queue-level TTL, per-message TTL, and head-of-line blocking.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limits, poison messages, and version-specific delayed retry capabilities.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): limits of ack/nack, redelivery, and publisher confirms.

**Remember:** **Local retry** works best for errors expected to clear rapidly in a few attempts; it is simple yet **ties up listener threads and normally keeps deliveries unacked**. **Delayed queues** fit when long waits are needed, retry schedules must be controlled, and workers must stay free for other messages; they require **safe handoffs, bounded attempts, idempotency, and a terminal DLQ**. Both must have a stopping point—an uncapped `requeue=true` or TTL/DLX cycle can turn a transient glitch into a system-wide outage.
