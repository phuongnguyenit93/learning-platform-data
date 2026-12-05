# Per-message TTL limits and head-of-line blocking

> **Chapter:** Dead-letter and delayed messages  
> **Technology:** Spring AMQP, RabbitMQ  
> **Focus:** Why a message with a short TTL can still be routed through a dead-letter exchange very late when queued behind a message with a long TTL.

## 1. Real-world problem

Suppose an ordering system needs asynchronous delayed actions: send a payment reminder after 5 seconds, cancel an unpaid order after 60 seconds, and retry tasks after varying delays. With **Spring AMQP**, the application can use `RabbitTemplate` to send messages to RabbitMQ, attach per-message TTLs, and configure a **dead-letter exchange (DLX)** to forward expired messages to a processing queue. `@RabbitListener` will receive messages from that processing queue.

This pattern is simple to implement but has an important limitation: **TTL is the maximum lifetime in a queue, not a promise that RabbitMQ will dispatch the message the moment TTL ends**. When messages with different TTLs sit in the same FIFO queue, an already-expired message can be trapped behind an unexpired message at the head of the queue. This is **head-of-line blocking**.

After this lesson, you will be able to:

- Attach per-message `expiration` with `RabbitTemplate` and distinguish it from queue-level TTL.
- Explain the difference between when a message **logically expires** and when RabbitMQ **removes/dead-letters** it.
- Set up exchanges, queues, bindings, and a DLX in Spring AMQP to observe head-of-line blocking.
- Choose an appropriate design when multiple delay levels are needed, while understanding accuracy and reliability boundaries.

## 2. How does per-message TTL work?

RabbitMQ supports TTL mechanisms whose names are easily confused:

| Mechanism | Configuration | Meaning |
| --- | --- | --- |
| **Per-message TTL** | AMQP `expiration` property, a **string containing milliseconds**; Spring AMQP: `MessageProperties#setExpiration("5000")` | That specific message may remain in a queue up to roughly 5,000 ms if unconsumed. |
| **Per-queue message TTL** | `message-ttl` policy or `x-message-ttl` queue argument | All messages in the queue share the same TTL limit. |
| **Queue TTL** | `expires` in policy or `x-expires` | Specifies when an unused **queue itself** expires; not a message delay mechanism. |

When a message is subject to both per-message TTL and `x-message-ttl`, RabbitMQ applies the **lower value**. TTL applies per queue residency: a message routed into two queues can expire at two different times. TTL also does not guarantee the message stays for the full duration: if a consumer is waiting, it may be delivered immediately before expiring.

Example sending a message that lives at most 5 seconds:

```java
rabbitTemplate.convertAndSend("demo.delay.exchange", "delay", "order-42", message -> {
    message.getMessageProperties().setExpiration("5000"); // milliseconds, String type
    return message;
});
```

`expiration` is not a `LocalDateTime` or absolute timestamp. RabbitMQ interprets it as a **TTL duration in milliseconds**. The value must be a valid non-negative numeric string; passing `"5s"`, `"PT5S"`, or a raw integer directly for this AMQP property is invalid.

If the queue has a DLX configured and an expired message is evicted, RabbitMQ dead-letters it through that exchange. Without a valid dead-letter target, the message may be discarded without reaching the desired processing queue. Dead-lettering is a routing action, **not equivalent to a scheduler executing a task**.

## 3. Head-of-line blocking: why can a 5-second TTL wait nearly 60 seconds?

Consider a delay queue **with no consumer**, where messages enter the same queue in order:

1. **A** enters first, TTL = **60 seconds**.
2. **B** enters right after, TTL = **5 seconds**.

```text
Right after publishing:

    Queue head                                     Queue tail
         |                                             |
         v                                             v
    +--------------------+     +--------------------+
    | A: TTL 60 seconds  | --> | B: TTL 5 seconds   |
    +--------------------+     +--------------------+

After about 5 seconds:

    +--------------------+     +--------------------+
    | A: NOT expired     | --> | B: EXPIRED         |
    +--------------------+     +--------------------+
              ^                         |
              |                         +-- Not at queue head yet:
              +-- blocking                  not dead-lettered yet

After about 60 seconds:

    A expires and leaves queue head -> B becomes queue head
    -> B was already expired -> B can now be dead-lettered.
```

| Approximate time | State of A | State of B |
| --- | --- | --- |
| `t = 0 s` | A enters queue, expires around `t ≈ 60 s`. | B enters after, expires around `t ≈ 5 s`. |
| `t ≈ 5 s` | A is not expired yet, still at queue head. | **B is logically expired**, but not dead-lettered yet because it sits behind A. |
| `t ≈ 60 s` | A expires, gets evicted and dead-lettered if DLX is valid. | B reaches queue head; once checked, B can be dead-lettered immediately. |
| Outcome | A is delayed ~60 seconds as designed. | B may wait ~60 seconds instead of 5 seconds—roughly 55 seconds late. |

**Key point:** RabbitMQ guarantees an expired message will not be delivered to a consumer as a valid message, but does not guarantee cleaning up or dead-lettering it the instant the TTL clock ticks out. With per-message TTL, expired messages sitting behind unexpired ones continue consuming resources and counting in queue stats. In quorum queues, per-message TTL messages are dead-lettered when reaching the head of the queue; in classic queues, cleanup may also be triggered by events such as policy changes.

This behavior is especially visible in the **TTL + DLX as a delay queue** pattern, because delay queues typically have no consumer: messages only leave when they expire and get dead-lettered. If a consumer reads directly from the delay queue, messages get consumed immediately and the TTL wait ceases to work.

## 4. Hands-on with Spring AMQP

The demo topology uses **one delay queue** to deliberately reproduce the issue:

```mermaid
flowchart LR
    P["RabbitTemplate: A 60 s, B 5 s"] -->|"routing key: delay"| DE["demo.delay.exchange"]
    DE --> DQ[("demo.delay.queue<br/>FIFO; no consumer")]
    DQ -->|"Expired and dead-lettered"| WX["demo.work.exchange (DLX)"]
    WX -->|"routing key: work"| WQ[("demo.work.queue")]
    WQ --> L["@RabbitListener"]
```

Here `demo.work.queue` is the **post-delay processing queue**, not necessarily a final error store. The term DLX refers to how messages leave the origin queue upon expiration; business logic can continue normally at the new destination.

### 4.1. Declaring exchanges, queues, and bindings

In a Spring Boot app connected to RabbitMQ, add `spring-boot-starter-amqp` if not already present. The config below sets a DLX on the delay queue and **omits** `x-message-ttl`, because each message carries its own TTL:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;

@Configuration
@EnableRabbit
public class TtlDemoTopology {
    public static final String DELAY_EXCHANGE = "demo.delay.exchange";
    public static final String DELAY_QUEUE = "demo.delay.queue";
    public static final String WORK_EXCHANGE = "demo.work.exchange";
    public static final String WORK_QUEUE = "demo.work.queue";

    @Bean
    DirectExchange delayExchange() {
        return new DirectExchange(DELAY_EXCHANGE);
    }

    @Bean
    DirectExchange workExchange() {
        return new DirectExchange(WORK_EXCHANGE);
    }

    @Bean
    Queue delayQueue() {
        return QueueBuilder.durable(DELAY_QUEUE)
                .deadLetterExchange(WORK_EXCHANGE)
                .deadLetterRoutingKey("work")
                .build();
    }

    @Bean
    Queue workQueue() {
        return QueueBuilder.durable(WORK_QUEUE).build();
    }

    @Bean
    Binding delayBinding() {
        return BindingBuilder.bind(delayQueue())
                .to(delayExchange()).with("delay");
    }

    @Bean
    Binding workBinding() {
        return BindingBuilder.bind(workQueue())
                .to(workExchange()).with("work");
    }
}
```

Once configured, Spring AMQP uses AMQP administration infrastructure to declare these components on the broker. The two bindings serve distinct roles: the first routes new messages into the delay queue; the second routes dead-lettered messages into the work queue. **Do not place a `@RabbitListener` on `demo.delay.queue`** in this experiment.

In operations, RabbitMQ recommends configuring DLX/TTL via **policies** so they can be tuned without redeclaring queues; `QueueBuilder` here keeps the example self-contained and easy to read. If a queue of the same name already exists with different arguments, the broker can reject declaration; use a fresh queue name or manage queue configuration cleanly in your test environment.

### 4.2. Publishing two messages with different TTLs

The `CommandLineRunner` below automatically sends A then B when the test app starts. Only enable this runner in a demo environment so messages aren't resent on every restart.

```java
import java.time.Instant;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.CommandLineRunner;
import org.springframework.stereotype.Component;

@Component
public class TtlDemoPublisher implements CommandLineRunner {
    private final RabbitTemplate rabbitTemplate;

    public TtlDemoPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @Override
    public void run(String... args) {
        publish("A-60s", 60_000L);
        publish("B-5s", 5_000L);
    }

    private void publish(String payload, long ttlMillis) {
        System.out.println("Published " + payload + " at " + Instant.now());
        rabbitTemplate.convertAndSend(
                TtlDemoTopology.DELAY_EXCHANGE,
                "delay",
                payload,
                message -> {
                    message.getMessageProperties()
                            .setExpiration(Long.toString(ttlMillis));
                    return message;
                }
        );
    }
}
```

`RabbitTemplate.convertAndSend(...)` converts the payload, runs the `MessagePostProcessor` to set TTL, and publishes to the exchange with the specified routing key. Each message carries its own `expiration` value. TTL here does not sleep any Java thread or create an in-app timer.

### 4.3. Receiving messages after dead-lettering

```java
import java.time.Instant;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class TtlDemoConsumer {
    @RabbitListener(queues = TtlDemoTopology.WORK_QUEUE)
    public void handle(String body) {
        System.out.println("Received " + body + " at " + Instant.now());
    }
}
```

For a default local RabbitMQ instance, Spring Boot connection settings typically look like:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
```

The default `guest` account is only suitable for local testing; real deployments require dedicated accounts and permissions.

### 4.4. Reading the results properly

Start the application with the broker running and the demo queues empty. Watch publish/receive timestamps in the logs and message counts in `demo.delay.queue` via the RabbitMQ Management UI:

1. Shortly after startup, both A and B sit in the delay queue, **with A at the head**.
2. After about 5 seconds, B's TTL has elapsed, yet B usually **has not appeared** in the work queue; A has not expired yet.
3. Around 60 seconds, A expires and is dead-lettered; only then can B leave the delay queue. The work listener receives both close together, even though B only had a 5-second TTL.
4. Queue depth metrics can still count B while it is expired but not yet evicted. Inspect logs, queue depth, and receive timestamps together rather than guessing from a single metric.

This is the **expected behavior**, not a millisecond-accurate SLA. Observed timings can vary with load, queue type, when the broker executes expiration, and system settings. If messages route to the wrong queue, the work exchange lacks a matching binding, or a consumer reads directly from the delay queue, behavior will differ from this experiment.

## 5. How to avoid head-of-line blocking for multi-tier delays

### Option A: group queues by delay tier

Instead of mixing 5-second and 60-second TTLs in one queue, create separate queues with **queue-level** TTLs, for example:

```text
             +--> retry.5s.queue  (x-message-ttl: 5000)  --+
Producer ----|                                              +--> work.exchange --> work.queue
             +--> retry.60s.queue (x-message-ttl: 60000) --+
```

Each queue holds messages with the same delay duration, so short-wait messages are not blocked by long-wait messages in **another queue**. Example queue declaration:

```java
@Bean
Queue retry5sQueue() {
    return QueueBuilder.durable("retry.5s.queue")
            .ttl(5_000)
            .deadLetterExchange(TtlDemoTopology.WORK_EXCHANGE)
            .deadLetterRoutingKey("work")
            .build();
}
```

You need a binding routing messages to `retry.5s.queue` and an equivalent queue/binding for the 60-second tier. Avoid adding widely varying per-message `expiration` values inside the same bucket, as that can reintroduce head-of-line blocking. Bucketed queues fit retry/backoff with a few fixed tiers, at the cost of managing more queues and lacking high-precision arbitrary delays.

### Option B: use an appropriate scheduling mechanism

- **Delayed-message exchange** (if the corresponding plugin is installed and supported on your RabbitMQ version): supports per-publish delays with its own routing mechanism; check plugin limits, lifecycle, and supportability before adopting.
- **Persistent-data scheduler** (database, job scheduler): store `dueAt`, poll/wake due tasks, and publish to the work queue; ideal when you need long schedules, cancellation or rescheduling, recovery control, and business-grade accuracy.
- **Broker-assisted retry**: if using quorum queues with built-in delayed retry features, check RabbitMQ version support before building custom dead-letter loops.

| Requirement | Preferred direction | Trade-offs to accept |
| --- | --- | --- |
| A few fixed retry tiers, e.g., 5 s / 60 s / 5 min | Delay queues with fixed `x-message-ttl` | Multiple queues, and TTL is not a precision timer. |
| Per-message custom delay with moderate accuracy | Infrastructure-appropriate delayed-message mechanism | Depends on broker/plugin support and storage behavior. |
| Absolute wall-clock schedules, editable/cancellable, long horizons | Persistent scheduler + `RabbitTemplate` | Must design schedule management, replay, and deduplication. |

## 6. Ensuring reliable operations and observability

**Check topology.** The DLX must exist, and the dead-letter routing key must match a destination queue binding. Without a DLX or valid route to a queue, you cannot assume messages will reach the work queue. Queues should match data durability needs; publisher confirms tell you the broker accepted the initial publish, **not** that a future dead-letter transfer succeeded. Depending on queue type and settings, dead-lettering also has different forwarding guarantee options.

**Check observability.** Log a `messageId`, publish timestamp, and expected TTL; also record the consumer arrival timestamp to measure drift. Monitor `messages_ready`, dead-letter rate, processing throughput, and storage metrics. Expired per-message TTL messages can sit behind unexpired head items, so a high `ready` count does not mean every item still has remaining TTL. RabbitMQ provides dead-letter history headers like `x-death` with reason `expired` to trace message lifecycles.

**Separate errors from delays.** When `@RabbitListener` fails, choose retry, `ack`/`nack`, or dead-lettering by error type; do not confuse `rejected` with `expired`. When reusing TTL + DLX for retries, cap attempt counts and prevent infinite loops. Consumers should be idempotent whenever business logic must not run twice.

**Do not treat TTL as an execution deadline.** TTL specifies queue retention limits; actual execution also depends on dead-lettering, routing, the target queue, and consumer capacity. Define business requirements in terms of **acceptable latency** and pick a scheduling mechanism accordingly.

## 7. Common misconceptions

| Claim | Correction |
| --- | --- |
| "B has `expiration = 5000`, so the listener will definitely receive it in exactly 5 seconds." | False: B only expires by TTL after ~5 seconds; dead-lettering also depends on queue position and broker activity. |
| "Expired messages disappear from every metric immediately." | False: with per-message TTL, expired messages behind the head can keep taking space and appearing in queue counts. |
| "`x-expires` is the TTL applied to each message." | False: `x-expires` governs the lifetime of an unused queue; `x-message-ttl` sets queue-level message TTL. |
| "You can put a listener on the delay queue to wait for TTL." | False for this pattern: the listener can consume messages before TTL elapses, defeating DLX-based delay. |
| "Moving A and B to two queues with 5-second TTL solves all timing issues." | Fixed queues remove cross-tier blocking, yet still do not guarantee millisecond-exact delivery. |

## 8. Key takeaways

In **Spring AMQP**, `RabbitTemplate` can set per-message `MessageProperties.expiration`; RabbitMQ evaluates queue TTL and uses a DLX if expired messages should be dead-lettered. However, **TTL expiration does not mean immediate dead-lettering**. Mixing different TTLs inside a single FIFO delay queue lets an unexpired item at the head trap already-expired items behind it for a long time. Therefore, use fixed-TTL queues for retry tiers, or choose an appropriate scheduling mechanism when flexible and accurate delays are required.

### References

- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): per-message TTL, queue message TTL, expired messages behind head.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter reasons, routing keys, and the `x-death` header.
- [Spring AMQP — Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): `RabbitTemplate`, `convertAndSend`, and `MessagePostProcessor`.
