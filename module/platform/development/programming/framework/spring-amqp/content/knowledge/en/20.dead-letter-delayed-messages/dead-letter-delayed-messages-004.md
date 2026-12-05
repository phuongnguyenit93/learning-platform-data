# x-death, queue-hop history, and counting processing attempts

In an asynchronous processing system using **RabbitMQ and Spring AMQP**, a message can fail at a consumer, pass through a dead-letter exchange (DLX), wait inside a delay queue, and then return to the processing queue. To cap retries and investigate why a message landed in a dead-letter queue (DLQ), you must understand the `x-death` header accurately.

This lesson belongs to the **Dead-letter and delayed messages** chapter; it focuses on how RabbitMQ records *dead-letter* events, how Spring AMQP reads that history, and how to count retries without confusing them with how many times `@RabbitListener` actually executed.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain when RabbitMQ creates or updates `x-death` and what its `reason` values mean.
- Read the `queue`, `reason`, `count`, `exchange`, `routing-keys`, and `time` fields, as well as `x-first-death-*` and `x-last-death-*` headers.
- Distinguish **dead-letter event count** from **delivery count**, **listener invocation count**, and **application retry count**.
- Configure the path `work queue → TTL retry queue → work queue` using Spring AMQP.
- Safely read `x-death` from `MessageProperties`, cap how many times a message returns to the processing queue, and catch miscounting pitfalls.
- Know when to use Spring AMQP's `retry_count` header or a dedicated counter instead of `x-death`.

## 2. When does a message become a dead letter?

RabbitMQ creates a dead-letter event when a queue removes a message from the normal processing flow and transfers it to a configured DLX. Examples:

| `reason` in `x-death` | Situation | What to remember |
| --- | --- | --- |
| `rejected` | Consumer calls `basic.reject` or `basic.nack` with `requeue=false`; in Spring AMQP, this can be triggered via `AmqpRejectAndDontRequeueException`. | Only this **non-requeued** rejection dead-letters via the rejection branch. |
| `expired` | Message TTL expires in the queue. | Commonly appears on a **retry queue** with a TTL that sends messages back to the work queue. |
| `maxlen` | Queue exceeds its length limit and the message is dropped per the overflow policy. | This is a capacity event, not a consumer processing failure. |
| `delivery_limit` | A quorum queue exceeds its delivery limit and moves the message to the DLX. | Quorum queue delivery counters follow separate rules from `x-death.count`. |

If the queue has no matching DLX, you cannot assume the message will be stored in a DLQ. You must also configure the DLX, bindings, and proper permissions so the message routes to its destination.

**Operations that do NOT automatically increment `x-death`:**

- Listener fails and retries locally within the same delivery (for example, Spring Retry re-invoking the method).
- Consumer sends `nack/reject` with `requeue=true`, causing the broker to redeliver the message **without** dead-lettering through a DLX.
- Application calls `RabbitTemplate.send(...)` to publish a new message or manually republish an existing message; that is a client publish action, not a broker dead-letter event.
- Listener processes the message successfully and ACKs it.

Therefore, `x-death` is not a log of every consumer invocation.

## 3. Shape and meaning of `x-death`

In the AMQP 0-9-1 protocol commonly used by Spring AMQP, `x-death` is an **array of tables/maps**, updated by RabbitMQ whenever a message is dead-lettered. Illustrative example after a message goes through two retry rounds:

```json
{
  "x-death": [
    {
      "queue": "orders.retry.5s.q",
      "reason": "expired",
      "count": 2,
      "exchange": "orders.retry.x",
      "routing-keys": ["orders.retry"],
      "time": "2026-11-26T02:00:05Z"
    },
    {
      "queue": "orders.work.q",
      "reason": "rejected",
      "count": 2,
      "exchange": "orders.main.x",
      "routing-keys": ["orders.work"],
      "time": "2026-11-26T02:00:00Z"
    }
  ],
  "x-first-death-queue": "orders.work.q",
  "x-first-death-reason": "rejected",
  "x-first-death-exchange": "orders.main.x",
  "x-last-death-queue": "orders.retry.5s.q",
  "x-last-death-reason": "expired",
  "x-last-death-exchange": "orders.retry.x"
}
```

> This is a **simplified representation** for readability. On the AMQP wire, `x-death` is an array of AMQP tables and `time` is a timestamp type, not necessarily an ISO 8601 string as shown in the illustrative JSON.

| Field | Accurate reading |
| --- | --- |
| `queue` | Name of the **queue the message left when dead-lettered**, not the next receiving queue. |
| `reason` | Dead-letter reason, such as `rejected` or `expired`. |
| `count` | Number of dead-letter events aggregated into the **same `(queue, reason)` pair**. Read as a long integer (`long`/`Number`). |
| `exchange` | Exchange the message was published to **before the first dead-letter event in this group**; not necessarily the target DLX. |
| `routing-keys` | Routing keys attached to the message before the first dead-letter event in this group. |
| `time` | The **first** time that `(queue, reason)` group was recorded in AMQP 0-9-1. |
| `original-expiration` | Optional: original `expiration` property value if present; RabbitMQ strips per-message TTL during dead-lettering to avoid unintended immediate re-expiration. |

**RabbitMQ compacts history by `(queue, reason)` pair.** For instance, if the same message is `rejected` from `orders.work.q` three times, there is usually one entry with `count=3` instead of three separate entries. If it also `expired` from `orders.retry.5s.q` three times, that is a *separate entry* with `count=3`.

The array is ordered by **recency of the dead-letter event**, with the first element being the group where the most recent event occurred. However, because repeated events are merged, it is **not a complete hop-by-hop route history**. You cannot rely solely on this array to reconstruct the exact timestamp of every queue traversal.

### First and last death summary headers

RabbitMQ also attaches headers:

- `x-first-death-queue`, `x-first-death-reason`, `x-first-death-exchange`: store the **first** dead-letter source and reason, unchanged on subsequent events.
- `x-last-death-queue`, `x-last-death-reason`, `x-last-death-exchange`: store the **most recent** dead-letter source and reason, updated later.

For example, a message returning to the work queue after expiring in a retry queue will have `x-first-death-reason=rejected` but `x-last-death-reason=expired`. These two values do not contradict each other; they describe two different milestones.

**Note:** `exchange` and `routing-keys` in a group are recorded from the group's first dead-letter event. If bindings or routing change while a message is in flight, do not treat them as a record of every latest step.

## 4. Tracking a message across multiple queues

Suppose three main routes are configured:

- `orders.main.x` routes `orders.work` to `orders.work.q`.
- `orders.work.q` has DLX `orders.retry.x`, routing key `orders.retry`.
- `orders.retry.5s.q` receives from `orders.retry.x`, has a 5-second TTL, and its DLX returns to `orders.main.x` with routing key `orders.work`.

```mermaid
flowchart LR
    P[Producer] --> MX[orders.main.x]
    MX --> W[orders.work.q]
    W --> C[Spring @RabbitListener]
    C -- "error, reject: requeue=false" --> DLX[orders.retry.x]
    DLX --> R[orders.retry.5s.q]
    R -- "TTL expired: expired" --> MX
```

Timeline when the listener fails consecutively:

| Milestone | What happens | Group `(orders.work.q, rejected)` | Group `(orders.retry.5s.q, expired)` |
| --- | --- | ---: | ---: |
| First delivery to work queue | Never dead-lettered yet | 0 (not present) | 0 (not present) |
| Listener 1st attempt fails, rejects without requeue | Message moves to retry queue | 1 | 0 |
| Retry queue TTL expires, message returns to work queue | Broker dead-letters from retry queue | 1 | 1 |
| Listener 2nd attempt fails, rejects without requeue | Message returns to retry queue | 2 | 1 |
| 2nd TTL expires, message returns to work queue | Starts 3rd processing attempt | 2 | 2 |
| Listener 3rd attempt fails; 3rd retry TTL expires | Message returns to work queue for 4th attempt | 3 | 3 |

Just before the 4th processing attempt in **this exact model**:

```text
work_queue_rejected_count = x-death.count(queue=orders.work.q, reason=rejected) = 3
current_work_queue_attempt = work_queue_rejected_count + 1 = 4
```

This formula only holds under explicit assumptions: every previous cycle ended with `rejected` from the **same work queue**, the broker preserved the same dead-letter chain, there was no local retry or other requeue, and no independent flow injected messages into the queue. It does not automatically prove business logic ran only four times.

**Why not sum all `count` values?** On the 4th processing attempt, the sum of both groups is `3 + 3 = 6`, which is six **queue departures via dead-lettering**, comprising three consumer rejections and three TTL expirations. That is not six business handler executions.

## 5. Example configuration with Spring AMQP

The following example uses Spring Boot with `spring-boot-starter-amqp` and a RabbitMQ broker. Exchanges are `direct`; queue, exchange, and routing key names are declared explicitly to trace the path.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderRetryTopology {
    public static final String WORK_EXCHANGE = "orders.main.x";
    public static final String WORK_QUEUE = "orders.work.q";
    public static final String WORK_KEY = "orders.work";

    public static final String RETRY_EXCHANGE = "orders.retry.x";
    public static final String RETRY_QUEUE = "orders.retry.5s.q";
    public static final String RETRY_KEY = "orders.retry";

    @Bean
    DirectExchange workExchange() {
        return new DirectExchange(WORK_EXCHANGE);
    }

    @Bean
    DirectExchange retryExchange() {
        return new DirectExchange(RETRY_EXCHANGE);
    }

    @Bean
    Queue workQueue() {
        return QueueBuilder.durable(WORK_QUEUE)
                .deadLetterExchange(RETRY_EXCHANGE)
                .deadLetterRoutingKey(RETRY_KEY)
                .build();
    }

    @Bean
    Queue retryQueue() {
        return QueueBuilder.durable(RETRY_QUEUE)
                .ttl(5_000)
                .deadLetterExchange(WORK_EXCHANGE)
                .deadLetterRoutingKey(WORK_KEY)
                .build();
    }

    @Bean
    Binding workBinding() {
        return BindingBuilder.bind(workQueue())
                .to(workExchange()).with(WORK_KEY);
    }

    @Bean
    Binding retryBinding() {
        return BindingBuilder.bind(retryQueue())
                .to(retryExchange()).with(RETRY_KEY);
    }
}
```

**Points to check:** `deadLetterExchange(...)` and `deadLetterRoutingKey(...)` are **settings on the source queue**. `orders.work.q` defines the path on reject; `orders.retry.5s.q` defines the path when TTL expires. These are two independent dead-letter actions, producing two `x-death` groups.

`ttl(5_000)` is a queue TTL limit, not a guarantee that the listener will receive the message again after exactly 5,000 ms. Actual delay depends on expiration mechanics, routing, and broker load. In practice, consider using **policies** to adjust DLX/TTL more flexibly, since altering arguments of an existing queue can cause `PRECONDITION_FAILED` on redeclaration.

## 6. Reading and counting `x-death` in Java

Spring AMQP exposes the decoded list via `MessageProperties.getXDeathHeader()`. It may be `null` on the first delivery. Map values have generic types, so check types before converting.

```java
import java.util.List;
import java.util.Map;
import org.springframework.amqp.core.MessageProperties;

public final class XDeathReader {
    private XDeathReader() {}

    public static long count(
            MessageProperties properties,
            String queue,
            String reason
    ) {
        List<Map<String, ?>> history = properties.getXDeathHeader();
        if (history == null || history.isEmpty()) {
            return 0L;
        }

        return history.stream()
                .filter(item -> queue.equals(item.get("queue")))
                .filter(item -> reason.equals(item.get("reason")))
                .map(item -> item.get("count"))
                .filter(Number.class::isInstance)
                .mapToLong(value -> ((Number) value).longValue())
                .sum();
    }
}
```

This helper only counts dead-letter events for the **caller-specified queue and reason**; it does not sum arbitrary groups. `Number.longValue()` avoids wrongly assuming `count` is always an `Integer`. In a valid broker-generated header, there is typically only one group per `(queue, reason)` pair; `sum()` keeps the method clear while scanning the list.

Example reading inside a listener:

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderHistoryLogger {
    @RabbitListener(queues = OrderRetryTopology.WORK_QUEUE)
    public void onMessage(Message message) {
        var properties = message.getMessageProperties();

        long priorRejects = XDeathReader.count(
                properties,
                OrderRetryTopology.WORK_QUEUE,
                "rejected"
        );
        long thisWorkDelivery = priorRejects + 1;

        System.out.printf(
                "messageId=%s, priorRejects=%d, thisWorkDelivery=%d%n",
                properties.getMessageId(),
                priorRejects,
                thisWorkDelivery
        );

        // Process business logic or branch to retry here.
        // Returning normally => container typically ACKs successfully
        // in AUTO acknowledge mode.
    }
}
```

This is a **header observation** example, not retry-triggering code: if the listener returns normally, a container in `AUTO` mode ACKs the message. To observe `rejected` and the TTL cycle from section 4, the business listener must encounter an error and apply an appropriate reject policy. Also, `messageId` may be absent if the publisher didn't set one; use a dedicated business identifier to correlate logs.

## 7. Using the counter to limit retries

Suppose you want at most **4** business executions on the work queue: the initial run and up to 3 retries. After a transient error, the decision can be written as:

```java
long priorRejects = XDeathReader.count(
        message.getMessageProperties(),
        OrderRetryTopology.WORK_QUEUE,
        "rejected"
);
long currentAttempt = priorRejects + 1;

try {
    orderService.process(message.getBody());
} catch (TemporaryOrderException ex) {
    if (currentAttempt < 4) {
        // Container must reject/nack without requeue,
        // so the broker moves the message from work queue through DLX.
        throw new AmqpRejectAndDontRequeueException(
                "Retry through orders.retry.x", ex
        );
    }

    // Limit reached: persist durably or publish with confirmation
    // to a parking queue, with failure reason and business metadata.
    parkingService.storeFailure(message, currentAttempt, ex);
    // Only return so the container ACKs after persistence succeeds.
}
```

In this snippet, `orderService`, `parkingService`, and `TemporaryOrderException` are application-implemented components. When `currentAttempt=4` still fails, the app moves the message to **parking** for investigation instead of rejecting back to the retry queue. One way to implement parking is publishing via `RabbitTemplate` to a dedicated exchange/queue with **publisher confirms, unroutable return checks, and failure handling before ACKing**. If moving to parking fails, there must be a recovery/durable fallback; do not ACK merely because send was invoked.

Permanent errors like malformed payloads or schema violations should generally move to quarantine early rather than exhausting all retries. Operations should be idempotent by business key to avoid duplicate side effects when the broker redelivers the same message.

**Spring AMQP note:** `ConditionalRejectingErrorHandler` has special handling for certain *fatal* errors; when it detects `x-death`, it may log and discard the message to prevent poison loops. Always verify the actual error handler and exception classification before assuming every listener failure returns to the retry queue.

## 8. Cases where `x-death` is not enough to count attempts

Naming a variable `retryCount` from `x-death.count` without clarifying its origin leads to wrong decisions in these scenarios:

| Scenario | What `x-death` reflects | Better counting approach |
| --- | --- | --- |
| Local retry within one delivery (Spring Retry) | May still be 0 because the broker has not dead-lettered yet. | Retry counter inside the application or interceptor. |
| `requeue=true` | Does not generate a `rejected` dead-letter on each requeue. | Dedicated delivery/requeue policy; quorum queues provide delivery headers. |
| TTL loop work ↔ retry | Contains both `rejected` **and** `expired` groups. | Count only `(work queue, rejected)` to measure work failures. |
| Message traverses multiple work queues | Each queue and reason has its own group. | Target the exact business queue or maintain a unified app counter. |
| App manually republishes via `RabbitTemplate` | Client publish is not broker dead-lettering; history may stop incrementing. | App header like `retry_count`/`app-retry-count` or durable state. |
| Quorum queue exceeds `delivery-limit` | May contain a `reason=delivery_limit` group once dead-lettered. | Also check quorum queue delivery metrics and RabbitMQ version rules. |

### Are `redelivered` and `x-delivery-count` different from `x-death`?

Yes. The `redelivered` flag indicates the broker is redelivering a message; it **does not represent a count**. Quorum queues also provide `x-delivery-count` to track failed deliveries per queue rules; `x-death.count` only records departures via dead-lettering. The two counters are not interchangeable.

Recent RabbitMQ versions changed how quorum queues compute the delivery limit (especially since RabbitMQ 4.3). When using quorum queues, verify the exact broker version and `basic.reject`/`basic.nack` behavior before building retry caps on `x-delivery-count`.

## 9. RabbitMQ 4.x and Spring AMQP's `retry_count` header

There is a crucial distinction between **broker-managed dead-lettering** and **client-managed republishing**:

1. When the broker moves a message through a DLX, RabbitMQ updates `x-death` for that dead-letter event.
2. When an application recreates/republishes a message via `RabbitTemplate`, you should not forge `x-death` expecting RabbitMQ to keep incrementing it. Starting in RabbitMQ 4.0, the broker does not trust/process client-supplied `x-death` that way.

Spring AMQP **since 3.2** includes an application header `retry_count` and APIs `MessageProperties.getRetryCount()`, `setRetryCount(long)`, and `incrementRetryCount()`. When `retry_count` is not set yet but broker-created DLX history exists, Spring AMQP can map `x-death.count` into this property. When the application **manually republishes** to retry, the application itself must increment the counter.

```java
// Illustrative manual republish in Spring AMQP 3.2+:
var properties = message.getMessageProperties();
long retries = properties.getRetryCount();

if (retries < 3) {
    properties.incrementRetryCount();
    rabbitTemplate.send("orders.main.x", "orders.work", message);
} else {
    // Move to parking / record final failure state.
}
```

**Do not mix formulas:** `getRetryCount()` is an abstraction for broker-backed retries, whereas `XDeathReader.count(work, "rejected")` counts **a specific queue/reason pair**. If a system mixes DLX and manual republishing, define *one* counting policy for retry cap decisions and test transitions between the two mechanisms.

When emitting a new message from the application to a parking queue, do not expect old `x-death` history to remain intact and recognized by the broker. To preserve investigation trails, write attempt counts, original queue, failure reason, correlation ID, and timestamps into **application metadata or a dedicated database**.

## 10. Real-world observation and diagnostics

When a message gets stuck or shows up in a DLQ, investigate in order:

1. **Identify the message:** extract the business key/correlation ID (do not rely solely on `deliveryTag`, as tags are channel-scoped).
2. **Read origin:** inspect `x-first-death-queue` and `x-first-death-reason` to see where the first event occurred.
3. **Read most recent event:** inspect `x-last-death-*` and the first entry of `x-death`; compare against the queue currently holding the message.
4. **Count the right group:** filter `x-death` by `queue` **and** `reason`, then read `count` as `long`.
5. **Check topology:** verify DLX, bindings, routing keys, and TTL on each queue; source queues must have a valid path to target queues.
6. **Review app logs:** correlate listener execution timestamps, exceptions, ACK/NACKs, publish confirms, and business data.

Log/metric fields should include `messageId` or `orderId`, `sourceQueue`, `deadLetterReason`, `deadLetterCount`, `currentAttempt`, and `correlationId`. However, **do not treat the number of groups in `x-death` as the exact total historical event count**: history is compacted. If step-by-step tracing is needed, emit explicit events/logs or use proper observability tooling.

Common mistakes:

- **Using `x-death[0].count` as retry count:** the first element may be `(retry queue, expired)`, completely different from counting work queue retries.
- **Summing every count:** one TTL retry loop normally records two dead-letter events.
- **Assuming `x-death` always exists:** first deliveries normally do not carry this header.
- **Casting `count` to `Integer`:** some decoders produce `Long`; checking `Number` is safer.
- **Treating `time` as the group's latest timestamp:** in AMQP 0-9-1 it is the group's first occurrence time.
- **Relying on `requeue=true` to increment `x-death`:** requeue is not dead-lettering; it can cause a hot loop.
- **ACKing before safely saving/publishing to parking:** if parking did not receive the message before work ACKed, data can be lost.
- **Trying to steer the broker by manually writing `x-death`:** this header is broker-managed; use `retry_count` or custom metadata for client republishes.

## 11. Self-verification exercise

Use the topology from section 5 and a message with a unique `orderId`. To observe, have the listener intentionally raise a transient failure and throw `AmqpRejectAndDontRequeueException` while `priorRejects < 3`; on the fourth attempt, succeed or move the message to parking via a safe completion branch. Each time the message arrives at the work queue, log:

```text
orderId | priorRejects(work,rejected) | expired(retry,expired) | currentAttempt
A-101   | 0                           | 0                      | 1
A-101   | 1                           | 1                      | 2
A-101   | 2                           | 2                      | 3
A-101   | 3                           | 3                      | 4
```

Then try three changes and explain the outcome:

1. Change the filter `reason` from `rejected` to `expired` while keeping `queue=orders.work.q`: nothing matches, because `expired` happens at the **retry queue**.
2. Replace reject with `requeue=true`: observe why `x-death` does not grow across listener invocations; stop the experiment early to avoid a hot loop.
3. Inspect the same message in the retry queue before its TTL expires: you will typically see `rejected` on work incremented while `expired` on retry has **not** incremented yet for the current cycle.

In the RabbitMQ Management UI, inspect headers of a message fetched from the appropriate queue to verify `x-death`; avoid using `Get messages` with unclear requeue/ack modes in environments handling real data. When continuous failures occur, enforce attempt caps and a parking queue to avoid infinite loops.

## 12. Key takeaways

- `x-death` reflects **broker dead-letter history**, compacted by `(queue, reason)` and ordered by most recent event.
- The `count` of `(work queue, rejected)` can derive how many times a message retried back to the work queue **only when** topology and retry rules are consistent.
- `expired` at the delay queue is a separate dead-letter event; do not add it to handler execution counts.
- `x-first-death-*` identifies the origin; `x-last-death-*` identifies the most recent dead-letter event.
- Manual republish, Spring Retry, `requeue=true`, and quorum delivery counters follow different rules; choose matching counters and ACK strategies.

### References

- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter conditions, `x-death` structure, `reason` values, first/last death.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limit, `x-delivery-count`, and version differences.
- [Spring AMQP — Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): DLX-based retry, manual republish, and `retry_count`.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): error handlers and fatal error behavior when `x-death` is present.
