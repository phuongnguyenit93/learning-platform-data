# Broker built-in delayed retry by queue type and supported version

> **Scope:** RabbitMQ paired with Spring AMQP (`RabbitTemplate`, `@RabbitListener`), focusing on **broker-managed delayed redelivery**. The version milestones below are cross-checked against RabbitMQ 4.3 and 4.4 documentation (as of November 2026).

## 1. The problem: why delay retries?

Suppose an order-processing app receives a message requesting payment confirmation. The payment service returns HTTP 429 for a few seconds. If the consumer immediately puts the message back onto the queue, it can receive the exact same message almost instantaneously, fail again, and create a **hot requeue loop**:

```text
RabbitMQ queue → @RabbitListener → 429 error → immediate requeue
               ↑                                     |
               └─────────────────────────────────────┘
```

The consequence is rapid execution spikes, wasting CPU, connections, and logs while piling pressure onto an already overloaded downstream system. Calling `Thread.sleep()` inside the listener does not cleanly solve it: it blocks a consumer thread and reduces throughput for other messages.

**Broker built-in delayed retry** allows a consumer to return a message to the queue; the broker holds it in an unready state until the delay elapses before redelivering. Starting in RabbitMQ **4.3+, this capability is built into quorum queues**, removing the need to create a chain of retry queues + TTL + dead-letter exchanges (DLX) just to wait.

```mermaid
sequenceDiagram
    participant P as Producer (RabbitTemplate)
    participant Q as Quorum queue, RabbitMQ >= 4.3
    participant C as Consumer (@RabbitListener)
    P->>Q: Publish order-42
    Q->>C: Delivery order-42
    C->>Q: basic.reject(tag, requeue=true)
    Note over Q: Hold message internally until retry time
    Q-->>C: Redelivery after delay
    C->>Q: basic.ack(tag)
```

Distinction to keep clear: this mechanism handles **messages already delivered that failed processing**. It differs from **delayed messages** (producer specifies initial delivery time), **deferred messages** (consumer explicitly stashes a message and retrieves it via token), and **dead-lettering** (moving messages to an error path).

## 2. Support matrix by version and queue type

| RabbitMQ | Classic queue | Quorum queue | Stream | Delayed retry approach |
| --- | --- | --- | --- | --- |
| 3.13 and 4.0–4.2 | No built-in delayed retry | No built-in delayed retry yet | Does not use queue requeue semantics | Use TTL + DLX, app-level retry, or a scheduling solution |
| **4.3** | **Not supported** | **Supported**, configured per queue/policy, linear backoff | Not applicable | Use native delayed retry if the queue is quorum |
| **4.4** | **Not supported** | **Supported**, inherited from 4.3 | Not applicable | Native delayed retry; adds more delay features for quorum queues |

Starting in RabbitMQ 4.4, quorum queues also add:

- **Delayed messages:** producer sets `x-opt-delivery-time` to specify initial delivery time; set via AMQP 1.0 message annotation or an AMQP 0-9-1 `long` header.
- **Deferred messages:** an AMQP 1.0 consumer temporarily stores a message with a deferral token and fetches it later. This handles unmet business preconditions rather than time-based error retries.

**Do not assume** every queue has delayed retry just because you use Spring AMQP or a new RabbitMQ version. You must verify all three: **broker version ≥ 4.3**, **`x-queue-type=quorum`**, and **delayed retry config enabled**. By default this mode is `disabled`.

> The `x-delayed-message` exchange from the `rabbitmq_delayed_message_exchange` plugin is a separate option for delaying **initial publish/routing**. It is not native redelivery on quorum queues; using it for retries usually requires the application to republish the message.

## 3. How does the broker hold messages and calculate wait times?

When a delivery is **returned to the queue** with requeue enabled, RabbitMQ decides whether to delay based on `delayed-retry-type`. If enabled, the quorum queue keeps the message in an internal delayed state until its next eligible delivery time; only then does it become deliverable. The message never detours through a retry queue and is not republished just to wait.

Quorum queues use **linear backoff** with an upper bound:

```text
delay_ms = min(delayed_retry_min_ms × delivery_count, delayed_retry_max_ms)
```

For example, with `min=2_000 ms` and `max=10_000 ms`, for failures that **increment `delivery-count`**, the delays are:

| `delivery-count` | Calculation | Wait time |
| ---: | ---: | ---: |
| 1 | min(2 × 1, 10) seconds | 2 seconds |
| 2 | min(2 × 2, 10) seconds | 4 seconds |
| 3 | min(2 × 3, 10) seconds | 6 seconds |
| 4 | min(2 × 4, 10) seconds | 8 seconds |
| 5 or more | Hits maximum cap | 10 seconds |

**Formula warning:** returning a message does not always increment `delivery-count`. In RabbitMQ 4.3+, `basic.nack` is not treated as a failed delivery, so repeated nacks may only incur the **minimum delay** instead of ramping up. To get "1st failure → 2nd failure → ... → limit reached → DLQ," you must choose the right consumer settlement method.

## 4. `basic.reject` vs `basic.nack`: differences that determine behavior

RabbitMQ 4.3 separates two counters:

- `x-acquired-count`: how many times the broker handed the message to a consumer (does not assert the app processed it).
- `x-delivery-count`: how many times the broker recorded a **failed delivery**. Quorum queue `delivery-limit` in 4.3+ relies on this counter.

| Consumer action (AMQP 0-9-1) | Returned to queue? | Increments `delivery-count`? | Config type that delays it |
| --- | --- | --- | --- |
| `basicAck(tag, false)` | No, completed | No | Not needed |
| `basicReject(tag, true)` | Yes | **Yes** | `failed` or `all` |
| `basicNack(tag, false, true)` | Yes | **No** | `returned` or `all` |
| `basicReject(tag, false)` / `basicNack(tag, false, false)` | No; discarded or dead-lettered if DLX exists | Not used to schedule retry | Not applicable |
| Consumer/channel disconnects while unacked | Broker may redeliver | Yes, as a failed delivery | `failed` or `all` |

*Counting rules in this table apply to RabbitMQ 4.3+. In 4.2 and earlier, delivery-limit logic differed; do not carry old assumptions into 4.3.*

Values of `delayed-retry-type`:

| Value | Meaning | Use case |
| --- | --- | --- |
| `disabled` | No delay (default) | Feature turned off |
| `failed` | Delays only returns marked as failures, e.g., `basic.reject(..., true)` | **Fits transient-error retries combined with delivery limit** |
| `returned` | Delays only returns that do not increment `delivery-count`, e.g., `basic.nack(..., true)` | Returning a message not ready to process yet without counting a failure |
| `all` | Delays both groups | Suppresses hot requeues regardless of return type |

Important example: setting `delayed-retry-type=all` while the consumer keeps calling `basicNack(tag, false, true)` **will apply delay**, yet `delivery-count` will not increase, so `delivery-limit` will not stop the loop. When you need bounded retries ending in a DLQ, use `basicReject(tag, true)` or enforce another explicit counting and termination mechanism.

## 5. Broker configuration: prefer policies for easy updates

With RabbitMQ 4.3+ and a **quorum queue** named `orders.jobs`, we configure delays only for true failures from 2s to 10s and cap failed deliveries:

```bash
# Run in an environment with rabbitmqctl (Bash-style shell syntax).
rabbitmqctl set_policy orders-retry '^orders\.jobs$' \
  '{"delayed-retry-type":"failed","delayed-retry-min":2000,"delayed-retry-max":10000,"delivery-limit":5}' \
  --apply-to quorum_queues --priority 10
```

The three delayed-retry keys used in a **policy** are:

| Policy key | Equivalent queue argument | Meaning |
| --- | --- | --- |
| `delayed-retry-type` | `x-delayed-retry-type` | `disabled` / `all` / `failed` / `returned` |
| `delayed-retry-min` | `x-delayed-retry-min` | Minimum delay, **milliseconds**, required when enabled |
| `delayed-retry-max` | `x-delayed-retry-max` | Maximum delay, **milliseconds**, optional |

`delivery-limit` is a separate policy key capping failed deliveries; queue declarations use `x-delivery-limit`. Once exceeded, the message may be dead-lettered if the queue has a DLX, or dropped otherwise. Since RabbitMQ 4.0, quorum queues default to a delivery limit of 20; the example above lowers it to 5 for easy observation. This is **not** a generic retry count across all nack types.

You can also configure via queue arguments at declaration time, for example:

```java
Queue retryQueue = QueueBuilder.durable("orders.jobs")
    .quorum()
    .withArgument("x-delayed-retry-type", "failed")
    .withArgument("x-delayed-retry-min", 2000)
    .withArgument("x-delayed-retry-max", 10000)
    .deliveryLimit(5)
    .build();
```

**Pick one primary source of truth per parameter.** When declaration arguments and a policy define the same setting, queue arguments generally take precedence; fixed `x-arguments` typically force app changes or queue redeclaration to update. Policies are far more convenient operationally. Above all, never attempt to redeclare an existing queue with inequivalent arguments: the broker can return `PRECONDITION_FAILED`.

## 6. Spring AMQP integration: topology, listener, and DLQ path

Consider an order-job processing system. `RabbitTemplate` sends messages to `orders.jobs` via the default exchange; `@RabbitListener` processes and decides `ack/reject`. The `orders.failed` error queue holds uncompletable messages for inspection or manual handling.

### 6.1. Declaring the quorum queue and dead-letter route

Assuming the **delayed retry policy from section 5 is already applied**, the Java config only declares topology. This code runs in a Spring Boot app configured to connect to RabbitMQ:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RabbitTopology {
    @Bean
    Queue ordersJobs() {
        return QueueBuilder.durable("orders.jobs")
            .quorum()
            .deadLetterExchange("orders.dlx")
            .deadLetterRoutingKey("orders.failed")
            .build();
    }

    @Bean
    DirectExchange ordersDlx() {
        return new DirectExchange("orders.dlx", true, false);
    }

    @Bean
    Queue ordersFailed() {
        return QueueBuilder.durable("orders.failed").build();
    }

    @Bean
    Binding ordersFailedBinding(Queue ordersFailed, DirectExchange ordersDlx) {
        return BindingBuilder.bind(ordersFailed)
            .to(ordersDlx)
            .with("orders.failed");
    }
}
```

Here `orders.jobs` is a quorum queue; `orders.failed` holds failed messages (choose queue type as required). In production, make sure bean names and DLX settings do not conflict with existing topology.

### 6.2. Publishing with `RabbitTemplate`

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    void send(String orderId) {
        // Default exchange ("") routes by queue name.
        rabbitTemplate.convertAndSend("", "orders.jobs", orderId);
    }
}
```

The producer sends **normally**, without attaching TTLs or picking a retry exchange. When high reliability is required, enable and handle **publisher confirms**; successful producer publishing does not replace consumer acknowledgement.

### 6.3. Listener classifying errors and manual settlement

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
class OrderConsumer {
    private final OrderService orderService;

    OrderConsumer(OrderService orderService) {
        this.orderService = orderService;
    }

    @RabbitListener(queues = "orders.jobs", ackMode = "MANUAL")
    public void onOrder(
            String orderId,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag) throws IOException {
        try {
            orderService.process(orderId);
            channel.basicAck(deliveryTag, false); // Work complete.
        } catch (TemporaryProcessingException ex) {
            // Transient error: broker holds and retries with linear backoff.
            // basic.reject increments delivery-count (RabbitMQ 4.3+).
            channel.basicReject(deliveryTag, true);
        } catch (PermanentProcessingException ex) {
            // Invalid data: do not retry, move to DLX if configured.
            channel.basicReject(deliveryTag, false);
        }
    }
}
```

`OrderService`, `TemporaryProcessingException`, and `PermanentProcessingException` are illustrative application-defined business types. With `ackMode="MANUAL"`, each message must be **settled exactly once**; never ack again after `basicReject`. Connection/channel drops can occur before settlement and cause redelivery: business handling should be **idempotent** (e.g., check if the order was already paid before recording another transaction).

With the policy above, when the payment API temporarily rate-limits: `basicReject(tag, true)` increments `delivery-count` → message waits 2, 4, 6... seconds (capped at 10s) → broker redelivers. On permanent errors: `basicReject(tag, false)` uses the DLX immediately. Once failures exceed `delivery-limit`, the broker likewise sends the message to the DLX if configured.

**Spring AMQP version note:** settlement behavior when a listener throws an exception depends on Spring AMQP version, container, batching, and ack mode. Spring AMQP documentation notes a change starting in **4.0.6**: where appropriate, the container switches to rejecting per message so the broker counts failures; earlier or under certain configs, the container may use `basic.nack` (including multi-delivery nacks). Therefore, never assume simply "throwing an exception" always increments `x-delivery-count` on RabbitMQ 4.3+. The manual example above explicitly uses `basicReject` for consistent counting.

## 7. Comparing native delayed retry vs TTL + DLX vs app-level retry

| Option | Where message waits during delay | Pros | Cons / warnings |
| --- | --- | --- | --- |
| **Native delayed retry** (quorum, RabbitMQ ≥ 4.3) | Inside the original quorum queue | Minimal topology, no republish needed to wait, broker handles backoff | Quorum-only; must use the right reject/nack and version |
| **TTL + DLX cycle** | TTL retry queue, expires and dead-letters back to original queue | Works with older brokers and multiple queue types | Extra queues/bindings, dead-letter/republish hops, must manage loss/duplicates and ordering |
| **Retry in Spring** (`RetryTemplate`/interceptor) | Inside the consumer process | Easy for a few rapid retries within one delivery | Keeps consumer busy during backoff; does not replace broker delayed redelivery |
| **Republish via scheduler or delayed-message plugin** | Exchange/plugin/scheduling service | Supports flexible scheduling patterns | Must handle republish → ack ordering and potential duplicates/failures across non-atomic steps |

Example of the legacy flow:

```mermaid
flowchart LR
    A[Original queue] --> B[Consumer]
    B -->|Reject, requeue=false| C[DLX]
    C --> D[TTL retry queue]
    D -->|TTL expired, dead-letter| A
```

This flow remains useful when supporting RabbitMQ prior to 4.3 or classic queues. However, native delayed retry avoids pushing messages through dead-letter paths just to wait. **Do not use a DLX as a waiting loop if native delayed retry already serves the same goal**, as it makes configuration harder to reason about.

Native delayed retry reduces risks from **republishing to retry**, yet **does not create exactly-once processing**. A consumer can still write to the DB and lose connectivity before `basicAck`, causing redelivery. Idempotency, monitoring, and terminal error handling remain essential.

## 8. Limits and safe operations

1. **Choose the right retry scenarios.** Per-message transient errors (per-customer rate limits, single-row DB locks) fit well. If the entire database is down, pausing the consumer may be better than cycling every message through retries.
2. **Enforce a termination point.** Set an appropriate `delivery-limit`, configure DLX/DLQ routing, and maintain a runbook for repeatedly failing messages. With `basic.nack`, RabbitMQ 4.3+ delivery limit does not automatically cap retries.
3. **Monitor queues.** Check effective policy, queue type, delayed message counts, `x-delivery-count` and `x-acquired-count`, failure rates, DLQ depth, and time-to-completion latency. RabbitMQ 4.3+ Management UI surfaces quorum delayed retry metrics.
4. **Test upgrades.** When migrating from 4.2 → 4.3, specifically verify `basic.nack` semantics: delivery-count increment rules changed. Also verify whether Spring AMQP containers emit reject or nack.
5. **Account for overload and ordering.** Delayed messages may be delivered after newer ones; if strict per-business-key ordering is required, design serialization, idempotency, or appropriate features (such as RabbitMQ 4.4 deferred messages over AMQP 1.0).
6. **Know queue costs.** Quorum queues provide durable storage and replication at higher resource cost and are not optimal for every workload; choose quorum for reliability and needed features, not merely because it sounds "newer."

## 9. Verification lab on RabbitMQ 4.3+

**Goal:** demonstrate broker-managed delays on a quorum queue and explain differences among reject, nack, and dead-lettering.

**Setup:** RabbitMQ 4.3+ with Management UI; Spring Boot with `spring-boot-starter-amqp`; topology `orders.jobs`, `orders.dlx`, `orders.failed` as shown; `orders-retry` policy from section 5. Do not add a retry interceptor in this exercise so broker retries are observed directly.

| Test | Action | Expected behavior to verify |
| --- | --- | --- |
| A — Success | `orderService.process` completes, listener calls `basicAck` | Message never reappears |
| B — Transient error | Throw `TemporaryProcessingException` twice, then succeed | Retries wait increasingly by `delivery-count`; final success is acked |
| C — Permanent error | Throw `PermanentProcessingException` | Message goes to `orders.failed` via DLX with no further retries |
| D — Limit exceeded | Always throw transient error; observe after `delivery-limit` | Message enters DLQ; source queue does not loop forever |
| E — Compare nack | Separate test listener calls `basicNack(tag, false, true)` | With `failed` policy, no failed-type delay applies; `delivery-count` does not rise |
| F — Switch mode | Change policy to `all`, repeat nack case | Message gets delayed, yet ramping per nack count is **not** guaranteed and delivery limit does not advance on nack |

To measure timing, log on **every receipt**: business key, timestamp, `x-delivery-count`, `x-acquired-count`, and `redelivered` flag; compare elapsed intervals against configured delays. That proves far more than log ordering alone. When testing on existing queues, verify the effective policy applies and avoid altering production queue configs.

**Self-check questions:**

1. RabbitMQ 4.2 has quorum queues but no native delayed retry. What options exist for a 5-second retry delay?
2. Why can `basicNack(tag, false, true)` prevent a message from ever reaching the DLQ even with `delivery-limit=5` on RabbitMQ 4.3?
3. When using policy `delayed-retry-type=failed`, what should the consumer call to record a transient failure and schedule delayed redelivery?
4. In RabbitMQ 4.4, how does a producer-scheduled delayed message differ from delayed retry in when the delay is decided?
5. Why is idempotency still required even when the broker handles delayed retries?

## 10. Official references

- [RabbitMQ — Quorum Queues: Delayed Retry, Poison Message Handling, and Policy Support](https://www.rabbitmq.com/docs/quorum-queues).
- [RabbitMQ 4.3 Highlights — Delayed Retries (23/04/2026)](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release).
- [RabbitMQ 4.4 Highlights — Delayed Messages, Delayed Retry, Deferred Messages (20/10/2026)](https://www.rabbitmq.com/blog/2026/10/20/rabbitmq-4.4-release).
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx).
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack).
- [Spring AMQP — Broker Delivery Limits and Error Handling](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html).
- [Spring AMQP — Configuring `@RabbitListener` and Manual Acknowledgement](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html).

**Remember:** native delayed retry is a **quorum queue capability starting in RabbitMQ 4.3**, enabled via policy/arguments; retry behavior and failure limits also depend on how the consumer **rejects/nacks**. In Spring AMQP, manage settlement explicitly and design a DLQ for unprocessable messages.
