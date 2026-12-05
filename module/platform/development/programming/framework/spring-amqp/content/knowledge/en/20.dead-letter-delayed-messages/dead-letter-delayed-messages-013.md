# Preventing DLX cycles, lost routing keys, and header bloat

In an asynchronous processing system using **RabbitMQ and Spring AMQP**, a dead-letter exchange (DLX) routes unprocessable messages to another path. However, misconfiguring a DLX can cause messages to loop back to the old queue continuously, arrive at an exchange with no matching binding, or accumulate ever-growing metadata. All three bugs are hard to spot if you only watch whether `@RabbitListener` throws an exception.

This lesson belongs to the **Dead-letter and delayed messages** chapter of **SPRING_AMQP**. The focus is designing message paths, capping retries, preserving critical routing info when keys change, and keeping headers compact so retry, dead-lettering, and monitoring stay healthy.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain when RabbitMQ dead-letters a message and why `basic.nack(requeue=true)` does not equate to going through a DLX.
- Detect loops across queues/exchanges and design a terminal stop for failed messages.
- Distinguish the **initial routing key entering the queue** from the **dead-letter routing key**; verify exchanges, bindings, and actual routes.
- Read the `x-death` header to investigate dead-letter history without mistaking it for total consumer invocations.
- Bound retries, headers, and logged data; build a Spring AMQP configuration with a final error queue (terminal DLQ).

## 2. Mechanics to grasp before tackling the three failure modes

A queue can declare `x-dead-letter-exchange` (or configure DLX via a RabbitMQ policy) and optionally `x-dead-letter-routing-key`. When a message is dead-lettered, the **broker** republishes it to the configured DLX. Whether it reaches a target queue still depends on **exchange type**, **routing key**, and **bindings**.

Common dead-letter events:

| Reason | Condition | Typical `reason` value in `x-death` |
| --- | --- | --- |
| Consumer rejects | `basic.reject` or `basic.nack` with `requeue=false` | `rejected` |
| Message TTL expires | Per-message or queue TTL elapses | `expired` |
| Queue exceeds length limit | Queue limit config and matching overflow policy | `maxlen` |
| Quorum queue exceeds delivery limit | Message exceeds quorum queue redelivery limit | `delivery_limit` |

**Especially important distinction:**

- `basic.nack(requeue=true)` returns the message to the queue's delivery stream and **does not trigger the DLX** merely because the consumer failed.
- `basic.reject(requeue=false)` or `basic.nack(requeue=false)` tells the broker not to requeue the message; if the queue has a DLX, the message enters the dead-letter route.
- With Spring AMQP, whether an exception in `@RabbitListener` ends in requeue or reject also depends on container configuration, error handler, and retry advice. Never treat throwing an exception as proof that a message entered the DLQ.

Example: a producer sends to `orders.exchange` with routing key `orders.created`; queue `orders.work` has DLX `orders.dlx` and dead-letter routing key `orders.failed`. When the listener rejects the message with `requeue=false`, the broker routes it **a second time** through `orders.dlx` with key `orders.failed`.

~~~mermaid
flowchart LR
    P[Producer] -->|orders.created| EX[orders.exchange]
    EX -->|binding: orders.created| W[orders.work]
    W -->|reject, requeue=false| DX[orders.dlx]
    DX -->|binding: orders.failed| D[orders.dlq]
    D --> O[Investigate, fix data, controlled replay]
~~~

Queue `orders.dlq` in this design is a **terminal stop**: it does not declare a DLX back to `orders.work`, and no automatic consumer blindly pushes all failed messages back into the main flow.

## 3. First bug: DLX cycles and looping messages

### 3.1. How do cycles form?

**Case A — DLX points back to the source queue:**

1. A message in `orders.work` is rejected with `requeue=false`.
2. The DLX uses a routing key that routes the message right back into `orders.work`.
3. The consumer receives it again and keeps rejecting; the steps repeat.

**Case B — TTL retry queue:**

~~~text
orders.work
    -- dead-lettered because rejected -->
orders.retry.10s
    -- dead-lettered because TTL expired -->
orders.work
    -- fails again --> ...
~~~

This can be an **intentional** delay/retry strategy, yet it turns into an infinite loop without an attempt limit and a branch into a final DLQ.

**Case C — DLX is the default exchange (`""`):** The default exchange routes directly by **queue name**. If the dead-letter routing key matches the source queue's name, the message goes straight back to that queue. If the routing key matches no queue name, the message goes nowhere.

RabbitMQ detects certain **dead-letter cycles** and drops messages when a cycle passes through without any **reject**. This mechanism does not guarantee stopping every loop: a cycle containing `reject(requeue=false)` steps can still continue. Therefore, **never rely on the broker's cycle detector as a retry cap**.

### 3.2. Design rules to prevent cycles

- **Draw the routing graph:** each queue is a node; each DLX/TTL/replay relationship is an edge. Flag edges that can return to an earlier queue and allow return only under a **finite retry budget**.
- **Add a terminal DLQ:** the final queue has no DLX auto-routing back to the source. Replaying from the DLQ is a separate operation with data validation and rate limiting.
- **Cap attempts at the application layer:** choose at most N executions; after N attempts, reject to the DLQ or route to a confirmed terminal error stream.
- **Separate transient from unrecoverable errors:** downstream timeouts may be retried; malformed schemas or missing required fields should go to the DLQ early.
- **Add backoff:** retrying every few milliseconds stresses the broker and gives dependencies no time to recover.
- **Do not confuse requeue with controlled retry:** direct requeue can cause rapid redelivery loops without delay or application attempt tracking.

When using multiple TTL retry queues, setting a TTL **does not create a retry limit by itself**. You need explicit state-transition logic (e.g., finite tiered retries ending in a final DLQ) or bounded in-listener retries like the example below.

## 4. Second bug: losing or mismatching routing keys during dead-lettering

RabbitMQ uses the routing key **at dead-letter time** to route through the DLX:

- When a queue **does not configure** `x-dead-letter-routing-key`, the broker typically uses the message's original routing key (with additional details for `CC` routing keys).
- When a queue **configures** `x-dead-letter-routing-key`, the broker uses the specified key for dead-lettering. This is a new routing key for the DLX leg and need not match the key the producer originally sent.
- For a **direct exchange**, the binding key must match exactly. For a **topic exchange**, the binding pattern must match the routing key sent to the DLX. For the default exchange, the key must match the destination queue name.

Example where the DLX binding is `orders.failed`:

| Configuration of `orders.work` | Routing key on the DLX leg | Result |
| --- | --- | --- |
| `x-dead-letter-exchange=orders.dlx`; `x-dead-letter-routing-key=orders.failed` | `orders.failed` | Arrives at `orders.dlq` if binding matches |
| Has DLX but **no** dead-letter routing key | Typically keeps `orders.created` | Does not reach `orders.dlq` if only bound on `orders.failed` |
| DLX is default exchange `""` and key is `orders.dlq` | `orders.dlq` | Arrives at queue named `orders.dlq` if it exists |
| DLX is default exchange `""` and key is `orders.work` | `orders.work` | Risks looping back to the source queue |

### 4.1. Route-tracing checklist

When messages fail to appear in the DLQ, inspect **from source to destination** in order:

1. Does the source queue have the right active DLX and dead-letter routing key? **Policy** configuration and queue argument configuration can differ; hard-coded queue arguments can take precedence.
2. Is the listener actually rejecting with `requeue=false`, or is it requeuing so messages never enter the DLX?
3. Does the DLX exist with the exact name, right virtual host, right exchange type, and required permissions?
4. Does the binding from DLX to DLQ use the **post-dead-letter routing key**, rather than assuming the initial publish key?
5. Does the destination queue exist and accept messages? You can send a test message directly with the same exchange/key to verify routing.
6. If the **application manually republishes** for retry, is the code sending to the right exchange/key? `RabbitTemplate.convertAndSend` does not infer routing keys from queue names.

Do not assume a message definitely entered the DLQ just because `messages_ready` dropped on the source queue. Dead-lettering is an internal broker publish; an unroutable DLX path or unavailable target can lose the message under default settings. When higher guarantees are needed, evaluate quorum queue **at-least-once** dead-lettering per RabbitMQ version and deployment policies, paired with monitoring and duplicate handling.

## 5. Third bug: header bloat across retries or republishes

RabbitMQ attaches dead-letter history in the `x-death` header. Each entry can record queue, reason, count, exchange, routing keys, and timestamp; the broker may also populate first/last death summary fields depending on version.

**Logical illustration** (not actual AMQP wire bytes):

~~~json
{
  "x-death": [
    {
      "queue": "orders.work",
      "reason": "rejected",
      "count": 3,
      "exchange": "orders.exchange",
      "routing-keys": ["orders.created"]
    },
    {
      "queue": "orders.retry.10s",
      "reason": "expired",
      "count": 2,
      "exchange": "orders.retry.exchange",
      "routing-keys": ["orders.wait"]
    }
  ]
}
~~~

**Often-misunderstood detail:** RabbitMQ **aggregates/increments** `x-death` entries sharing the same **queue + reason** pair. A loop alternating cleanly between two queue/reason pairs does not append a brand-new `x-death` element on every pass. Even so, headers can still grow large when messages traverse many distinct queues or reasons, and especially when **the application keeps appending new metadata** on every republish.

Dangerous header growth patterns include:

- Appending full stack traces to `x-last-error` or an `x-error-history` list on every failure.
- Copying all previous headers and adding repeated `x-retry-*`, payload copies, HTTP responses, or sensitive info.
- Using dynamic queue routing flows that create many distinct queue/reason pairs in `x-death`.
- Stuffing large payloads into headers instead of the message body or an external store.

Oversized headers increase wire traffic and memory usage, clutter logs/traces, and can hit broker/client frame size or resource limits. There is no single universal size cap across all RabbitMQ versions and system configurations.

### 5.1. Choosing which metadata to keep

| Keep small and fixed-size | Avoid putting in headers |
| --- | --- |
| `messageId`, `correlationId`, `traceId` | Multi-page stack traces |
| `x-attempt` as a bounded updated integer | Unbounded appended error-history arrays |
| Short, cataloged `errorCode` | Repeated payload copies |
| Reference key to external error/log record | Personal data, tokens, raw HTTP responses |

Preserve broker-managed headers when the **broker dead-letters**. If the **application republishes** a new message, build headers from an allowlist copying only strictly necessary fields; never forge or manually edit `x-death`. To retain rich diagnostic details, write to bounded/retention-managed logs or external storage keyed by `messageId`.

### 5.2. Reading `x-death` for diagnostics without equating it to attempts

Type-safe example when receiving a Spring AMQP `Message`:

~~~java
Object raw = message.getMessageProperties()
        .getHeaders()
        .get("x-death");

if (raw instanceof java.util.List<?> deaths) {
    for (Object entry : deaths) {
        if (entry instanceof java.util.Map<?, ?> death) {
            Object queue = death.get("queue");
            Object reason = death.get("reason");
            Object count = death.get("count"); // usually a Number
            log.info("deadLetter queue={} reason={} count={}",
                    queue, reason, count);
        }
    }
}
~~~

`x-death.count` is the dead-letter count for one history group recorded by the **broker**; it does **not** reflect every application processing run or local retry within a single delivery. A `RetryInterceptor` may try four times inside the listener while producing only **one** dead-letter event once retries are exhausted. Never treat `x-death` as a universal counter across all retry mechanisms, and do not assume history ordering or format never varies across broker versions.

## 6. Spring AMQP example: bounded retry and terminal DLQ

The example below uses Spring Boot with `spring-boot-starter-amqp`. New messages go to `orders.work`; the listener tries up to **4 times** within one retry cycle, then rejects with `requeue=false` so the broker dead-letters to `orders.dlq`. Because `orders.dlq` has no DLX configured, the failure route has an explicit terminal stop.

### 6.1. Declaring exchanges, queues, and bindings

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderMessagingTopology {

    public static final String WORK_EXCHANGE = "orders.exchange";
    public static final String WORK_QUEUE = "orders.work";
    public static final String WORK_KEY = "orders.created";

    public static final String DLX_EXCHANGE = "orders.dlx";
    public static final String DLQ = "orders.dlq";
    public static final String DEAD_KEY = "orders.failed";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(WORK_EXCHANGE, true, false);
    }

    @Bean
    DirectExchange ordersDeadLetterExchange() {
        return new DirectExchange(DLX_EXCHANGE, true, false);
    }

    @Bean
    Queue ordersWorkQueue() {
        return QueueBuilder.durable(WORK_QUEUE)
                .deadLetterExchange(DLX_EXCHANGE)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean
    Queue ordersDeadLetterQueue() {
        // Do not configure a DLX on the terminal DLQ.
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding ordersWorkBinding() {
        return BindingBuilder.bind(ordersWorkQueue())
                .to(ordersExchange())
                .with(WORK_KEY);
    }

    @Bean
    Binding ordersDeadBinding() {
        return BindingBuilder.bind(ordersDeadLetterQueue())
                .to(ordersDeadLetterExchange())
                .with(DEAD_KEY);
    }
}
~~~

Here, the two keys `orders.created` and `orders.failed` are **intentionally distinct**. Queue `orders.work` belongs to the business exchange; queue `orders.dlq` belongs to the DLX and receives only messages with the matching dead-letter routing key.

### 6.2. Bounding retries in the listener container

~~~java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderListenerRetryConfig {

    @Bean
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            ConnectionFactory connectionFactory) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setDefaultRequeueRejected(false);
        factory.setAdviceChain(
                RetryInterceptorBuilder.stateless()
                        .maxAttempts(4)
                        .backOffOptions(1_000, 2.0, 5_000)
                        .recoverer(new RejectAndDontRequeueRecoverer())
                        .build());
        return factory;
    }
}
~~~

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventListener {

    @RabbitListener(queues = OrderMessagingTopology.WORK_QUEUE)
    public void process(String event) {
        if (event == null || event.isBlank() || event.contains("INVALID")) {
            throw new IllegalArgumentException("Invalid order event");
        }

        // Example: validate data, write idempotent result,
        // or call order-processing service.
    }
}
~~~

Configuring `maxAttempts(4)` **includes the initial run**: at most four handler invocations in this retry cycle. When all attempts fail, `RejectAndDontRequeueRecoverer` rejects without requeue; the DLX on `orders.work` routes the message to `orders.dlq`.

This example cleanly illustrates in-listener retry limits. In production systems, classify exceptions so malformed data isn't retried needlessly; avoid blocking listener threads with long retries on slow tasks; set timeouts on downstream calls; and make processing **idempotent** because messages can be redelivered after connection drops or restarts. Local retry is not a durable counter across consumer restarts.

**Existing queue note:** changing queue arguments like `x-dead-letter-exchange` directly in code can conflict with an already-declared queue on the broker. In operations, manage topology/policies consistently and plan queue migrations rather than assuming redeclaration updates existing config.

### 6.3. When do you need a delay queue?

If you need retries after tens of seconds or minutes without tying up a consumer thread, you can use an intermediate TTL queue:

~~~text
orders.work -- reject, requeue=false --> orders.retry.30s
orders.retry.30s -- expired --> orders.work
~~~

However, that topology **is not safe on its own**: the main queue could still be rejected endlessly. With this flow, the application must explicitly track the retry budget and **route messages to a terminal DLQ once attempts are exhausted**; the delay queue is only responsible for waiting. Choosing between retry and DLQ requires confirmed publish/routing logic, since a single queue only has one DLX configuration applied to its dead-letter events.

When the app manually publishes to a retry queue or DLQ, enable **publisher confirms**, handle **publisher returns** for unroutable messages, and only ACK the source message after an acceptable publish outcome. ACKing first and failing to publish risks losing the message; succeeding on publish and failing to ACK can create duplicates, making consumer idempotency essential.

## 7. Symptom-based observability and troubleshooting

| Symptom | Check first | Remediation |
| --- | --- | --- |
| Consumer receives the same message endlessly | `requeue`, retry policy, DLX pointing back to source queue | Block infinite requeues, add a retry budget and terminal DLQ |
| Source queue shrinks yet DLQ does not grow | DLX, bindings, dead-letter routing key, target queue | Test publishing directly with same exchange/key; fix binding or policy |
| `x-death.count` climbs while message keeps returning | Paths between work/retry queues and stopping rules | Enforce retry threshold and final error path |
| Abnormally large headers or logs | Custom error history, wholesale header copying on republish | Keep minimal metadata, cap error data |
| Many messages in DLQ with no alerts | Dashboards and alarms for `messages_ready`/message age | Track DLQ size, ingress rate, message age; configure alerts |
| Duplicate processing after recovery | Ack, publish confirm, redelivery, idempotency | Use business key or `messageId` to prevent applying side effects twice |

Metrics to collect: depth of `orders.work` and `orders.dlq`, DLQ ingress by `reason`, reject/redelivery rates, processing latency, retry counts, failed message age, returned publishes, and header size if the app republishes. In logs, prefer `messageId`, `correlationId`, queue, reason, count, and exception code; avoid logging full payloads or headers.

## 8. Pre-production verification scenarios

1. **Happy path:** publish a valid event to `orders.exchange` with key `orders.created`; listener processes once and message does not enter the DLQ.
2. **Poison message:** publish an event containing `INVALID`; verify the listener attempts at most four times in one retry cycle, then the message appears in `orders.dlq`. The `x-death` header shows a `rejected` event from `orders.work`.
3. **Wrong routing key:** in a test environment, remove the `orders.failed` binding or change the dead-letter key to a mismatched value; verify alerts/route checks catch the issue. Restore the binding before continuing.
4. **Looping prevention:** map out the intended TTL/retry topology; verify messages that exhaust budget land in the terminal DLQ and never return to the processing queue.
5. **Headers:** trigger controlled repeated failures and compare header size; verify no stack traces, sensitive data, or unbounded app-appended history arrays appear.
6. **Recovery/replay:** fix the root cause and replay a **bounded count** from the DLQ via the business publish path; verify duplicate handling and idempotent outcomes.

To trace a specific message, record **original exchange → original routing key → source queue → dead-letter reason → DLX → dead-letter routing key → binding → target queue**. That chain reveals exactly where the message went off track.

## 9. Summary

Reliable DLX design needs three complementary layers of defense:

1. **Bounded paths with a terminal stop:** allow only finite retry loops, and provide a terminal DLQ that never auto-routes back to the source.
2. **Explicit routing:** verify the dead-letter leg's routing key alongside exchange type, bindings, and target queue; never assume the initial routing key is always preserved.
3. **Bounded metadata:** understand `x-death` is broker-managed history, avoid stuffing errors/stack traces into headers, and monitor failed-message sizes and rates.

In **Spring AMQP**, `RabbitTemplate`, `@RabbitListener`, retry advice, DLX, and RabbitMQ policies must be designed as **one unified delivery pipeline**. A failed message should have a predictable fate: succeed within allowed attempts, or arrive at a final error queue with enough context for safe investigation and replay.
