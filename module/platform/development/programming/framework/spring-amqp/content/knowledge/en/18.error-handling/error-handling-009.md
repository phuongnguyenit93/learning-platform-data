# Poison Messages, x-death, and Preventing Infinite Loops in Spring AMQP

A message that throws an exception can be redelivered by RabbitMQ multiple times. If the message itself is malformed, carries an unsupported schema, or repeatedly triggers an invariant failure, **requeueing immediately** will not help the system recover. Instead, it can spike CPU, flood logs, starve healthy messages behind it, and spin a failing task thousands of times. Such a message is commonly called a **poison message**.

This lesson belongs to the **Error Handling** chapter of the **SPRING_AMQP** module. When integrating RabbitMQ with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings, you must design retries, consumer acknowledgements, dead-lettering, transactions, and monitoring so that **a single failing message cannot cripple the whole queue's availability**. The two core concepts are recognizing **poison messages** and accurately understanding **`x-death`**—RabbitMQ's dead-letter history, **not** a counter of every listener failure.

## 1. Learning Objectives

Upon completing this lesson, you will be able to:

1. Distinguish **permanent** errors, **transient** errors, and errors with **uncertain outcomes**.
2. Explain three distinct loops: direct `requeue=true`, the **DLX → TTL retry queue → work queue** loop, and **manual republishing**.
3. Read `x-death` fields: `queue`, `reason`, `count`, `time`, `exchange`, `routing-keys`; understand how RabbitMQ aggregates history by `{queue, reason}` pairs.
4. Avoid confusing `x-death` with `redelivered`, `x-delivery-count`, message IDs, or application retry counts.
5. Understand `ConditionalRejectingErrorHandler` and `discardFatalsWithXDeath` behavior in Spring AMQP.
6. Choose bounded retries, backoff, quarantine/DLQ, and idempotency for consumption flows.
7. Understand quorum queue `delivery-limit` constraints, especially `basic.nack` semantics changes starting in RabbitMQ 4.3.
8. Configure and verify a safe poison-message handling model in Spring AMQP.

## 2. What Is a Poison Message?

A **poison message** is a message that consistently prevents consumers from processing it successfully under current conditions, risking endless redelivery and retries. The cause can lie in data, code, environment, or consumer configuration.

| Error Category | Examples | Should You Immediately Retry the Same Bytes? |
|---|---|---|
| **Permanently bad data** | Unparseable JSON, unsupported schema version, malformed ID | Usually **no**; fix producer/schema or quarantine |
| **Invariant business failure** | Command disallowed under unchanging business rules | Usually **no**; reject or quarantine explicitly |
| **Transient dependency failure** | Database timeout, HTTP 503, downstream broker unavailable | Can retry **boundedly with backoff** |
| **Unknown outcome** | Database commit succeeded, but connection dropped before consumer ACK | May redeliver; requires **idempotency** before reprocessing |
| **Deployment defect** | Missing Jackson module, wrong class mapping, missing permissions | Must fix app/config; continuous retries will not solve it |

A message failing on its **very first attempt** is not automatically labeled poison. Conversely, syntactically invalid JSON can be recognized as unprocessable for the current converter on the very first attempt. Retry decisions should depend on **whether the error can self-heal over time** and whether re-executing the business action is safe.

### How Do Poison Loops Affect the System?

~~~mermaid
flowchart LR
    Q["Queue: work.q"] --> C["@RabbitListener"]
    C --> F["Unrecoverable failure"]
    F --> N["basic.nack / reject<br/>requeue=true"]
    N --> Q
    F -.-> M["CPU, network, logs spike<br/>other messages starve"]
~~~

A queue may have low `messages_ready` yet extremely high delivery/redelivery rates because the exact same message is spinning. Never judge system health by queue depth alone.

## 3. Identifying Three Common Loop Patterns

| Loop Type | Path | Does It Create `x-death`? | Risk |
|---|---|---|---|
| **Direct requeue** | `work.q → consumer → requeue=true → work.q` | **Not from requeueing alone**; no dead-letter event | Hot loop; same message redelivered rapidly |
| **DLX + TTL retry queue** | `work.q → DLX → retry.q → TTL expires → DLX → work.q` | **Yes**, on each dead-letter hop across queues | Delayed loop, yet **still infinite** without a retry budget |
| **Manual republish** | Consumer publishes message again as a fresh publish and ACKs old one | Does not automatically increment `x-death` for new publish | Duplicates, lost attempt state, wrong ACK timing |

### 3.1. `requeue=true` Does Not Mean Dead-Lettering

When a listener fails and the container sends `basic.reject(..., true)` or `basic.nack(..., true)`, RabbitMQ **puts the delivery back on the queue**. There is no routing to a dead-letter exchange, so **`x-death` does not increment from direct requeueing**.

This is critical: a message can be redelivered hundreds of times while `x-death` **does not exist**. Checking `x-death == null` and concluding "never retried yet" is wrong.

### 3.2. Only Dead-Lettering Updates `x-death` History

RabbitMQ dead-letters a message under qualifying conditions, such as:

1. Consumer sends `basic.reject` or `basic.nack` with `requeue=false`.
2. Message expires due to TTL in the queue.
3. Queue drops messages because it exceeded a length limit (`max-length`).
4. Quorum queue exceeds `delivery-limit` per broker version semantics.

These transitions are recorded in **`x-death` in AMQP 0-9-1** if the message continues routing, capturing history and reason details. **A queue expiring and being deleted** does not mean every message inside it gets dead-lettered the way per-message TTL expiration does.

### 3.3. Republishing Is a Brand-New Publish

If an application uses `RabbitTemplate.convertAndSend` to re-send a payload to an exchange, RabbitMQ treats it as **a brand-new publish**. The application must explicitly preserve event IDs and attempt metadata. Since RabbitMQ 4.0, the broker does not treat client-supplied `x-death` headers as valid broker history; **never forge or edit `x-death`** to steer retries.

## 4. What Is `x-death` and Where Is It Stored?

`x-death` is a **RabbitMQ-generated header** on AMQP 0-9-1 messages when they are dead-lettered. It is typically an **array of AMQP tables** (exposed in the Java client as a `List` of `Map`s), not a single integer.

Simplified JSON-like illustration for readability:

~~~json
{
  "x-death": [
    {
      "queue": "orders.retry.q",
      "reason": "expired",
      "count": 2,
      "time": "2026-11-26T02:00:00Z",
      "exchange": "orders.retry.x",
      "routing-keys": ["retry"]
    },
    {
      "queue": "orders.work.q",
      "reason": "rejected",
      "count": 2,
      "time": "2026-11-26T01:59:30Z",
      "exchange": "orders.work.x",
      "routing-keys": ["work"]
    }
  ]
}
~~~

**This is not literal wire JSON.** In RabbitMQ, headers use AMQP types: `time` is a timestamp, `count` is numeric, and `routing-keys` is an AMQP array. Exact values and ordering in the example are purely illustrative.

### Common Fields

| Field in Each Entry | Meaning |
|---|---|
| `queue` | Queue **that the message left when dead-lettered**; not necessarily the queue currently being read |
| `reason` | Dead-letter reason: `rejected`, `expired`, `maxlen`, `delivery_limit` |
| `count` | Number of times dead-lettered from **that queue with that reason** |
| `time` | First dead-letter timestamp for that `{queue, reason}` pair in current AMQP 0-9-1 representation |
| `exchange` | Exchange prior to the first dead-letter for that `{queue, reason}` pair |
| `routing-keys` | Routing keys prior to the first dead-letter for that pair |
| `original-expiration` | Original per-message TTL, if present; may be saved by broker before clearing expiration on dead-letter |

When the same message is dead-lettered multiple times from **the same queue with the same reason**, RabbitMQ **merges the history** rather than appending a new entry each time. `count` increments on the matching entry. Therefore:

- `x-death.length` is **not** the number of times a message was dead-lettered.
- `x-death[0].count` is **not** the global retry count everywhere.
- Element order reflects the **most recent dead-letter event** at the aggregated-pair level.
- The `queue` field is the source queue of the dead-letter event, **not** the exchange or target DLQ.

### Example Interpreting `{queue, reason}` Pairs

A message travels through:

~~~text
Pass 1: work.q  --rejected--> retry.q
Pass 2: retry.q --expired-->  work.q
Pass 3: work.q  --rejected--> retry.q
Pass 4: retry.q --expired-->  work.q
~~~

Upon returning to `work.q`, `x-death` may have two entries:

| queue | reason | count |
|---|---|---:|
| `retry.q` | `expired` | 2 |
| `work.q` | `rejected` | 2 |

This history **does not include** the final successful pass, internal listener HTTP calls, or `requeue=true` loops between dead-letter events.

## 5. Distinguishing `x-death` from Other Redelivery Indicators

| Signal | Who Sets It? | What Does It Measure? | Pitfalls |
|---|---|---|---|
| Delivery `redelivered` | RabbitMQ | Flag indicating delivery was previously handed out and returned | Boolean; gives no attempt count |
| `x-death` | RabbitMQ on dead-letter | Dead-letter history aggregated by `{queue, reason}` | Does not count direct requeues |
| `x-first-death-queue/reason/exchange` | RabbitMQ | Info about the very first dead-letter event | Not an attempt counter |
| `x-last-death-queue/reason/exchange` | RabbitMQ | Info about the most recent dead-letter event, on supported versions | Does not reveal full history |
| `x-delivery-count` | Quorum queue on supported versions | Failed deliveries per quorum semantics | Differs from `x-death.count`; 4.3 changed rules |
| `x-acquired-count` | RabbitMQ 4.3+ quorum queue | Times message was acquired by a consumer | Acquisition does not mean the business method ran |
| Custom `retry-attempt` | Application | Attempts per **application retry contract** | Must guard against missing/spoofed headers and preserve on republish |
| `eventId` / `messageId` | Producer/application | Logical ID of event/message | ID does not reflect delivery counts |

For instance, receiving a message with `redelivered=true` and no `x-death` is completely normal for a directly requeued message. Conversely, a message arriving from a retry queue via DLX into `work.q` carries `x-death`, yet you must not assume it is **the same delivery on the same channel**.

## 6. Safely Reading `x-death` in Spring AMQP

In a listener accepting a raw Spring AMQP `Message`, you can inspect headers:

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.amqp.core.Message;

public final class DeadLetterHistory {

    private DeadLetterHistory() {}

    public static long countFor(
            Message message, String queue, String reason) {
        Object raw = message.getMessageProperties()
                .getHeaders().get("x-death");

        if (!(raw instanceof List<?> entries)) {
            return 0L; // No broker history visible.
        }

        long count = 0;
        for (Object entry : entries) {
            if (!(entry instanceof Map<?, ?> item)) {
                continue;
            }

            if (queue.equals(String.valueOf(item.get("queue")))
                    && reason.equals(String.valueOf(item.get("reason")))) {
                Object value = item.get("count");
                if (value instanceof Number number) {
                    count += number.longValue();
                }
            }
        }
        return count;
    }
}
~~~

This snippet uses Java 17+ and checks runtime types before reading, avoiding unsafe casts directly to `List<Map<String, Object>>` or `Long`. Usage:

~~~java
long rejectedFromWork = DeadLetterHistory.countFor(
        message, "orders.work.q", "rejected");

long expiredFromRetry = DeadLetterHistory.countFor(
        message, "orders.retry.q", "expired");
~~~

**Limitation of this code:** `0` means **no matching dead-letter history was found in headers**, not proof the message never failed before. `countFor` reports per-queue/reason stats, **not a universal business retry counter**. When producers can republish fresh messages, broker history on the new message will not match the prior one; manage explicit attempt budgets.

If an application uses AMQP 1.0 instead of AMQP 0-9-1, metadata lives in `x-opt-deaths` inside message annotations; the Java code above targets Spring AMQP over RabbitMQ AMQP 0-9-1.

## 7. Why Using `x-death` Alone to Cap Retries Is Insufficient

Some guides use a rule like: "If `x-death[0].count >= 3`, stop retrying." That rule is **not generally sound** because:

1. Messages never dead-lettered have no `x-death`, even after many `requeue=true` loops.
2. `x-death[0]` is the most recent `{queue, reason}` entry, not necessarily `work.q/rejected` that you meant to measure.
3. A message may pass through multiple retry queues with `reason=expired`; each `{queue, reason}` holds its own `count`.
4. Manual republishing creates a fresh message with different metadata, breaking continuous retry tracking from headers.
5. An application may reprocess after an operator replays from the DLQ under a fresh or existing attempt budget.
6. `x-death` is broker metadata: use it as **historical evidence**, never modified by clients to "reset retries."

**Recommended approach:** define an explicit **retry budget** by error type, for example:

~~~text
Transient database/API error:
  attempt 1: immediate
  attempt 2: after 1 second
  attempt 3: after 5 seconds
  then: quarantine / DLQ + alert

Permanent schema/conversion error:
  attempt 1: reject without requeue → DLQ/quarantine
~~~

You can use `x-death` as **one input** to count trips through a retry queue in a fixed topology, provided you write and test that exact logic carefully. When retries span republishes, direct requeues, and DLQ replays, maintain application attempt metadata alongside a **stable event ID** and duplicate-handling strategy.

## 8. `ConditionalRejectingErrorHandler` and Poison Messages

In many Spring AMQP setups, `ConditionalRejectingErrorHandler` is the default error handler on listener containers. It separates exceptions considered **fatal** at message conversion or method invocation layers to prevent infinite retries on uninterpretable payloads.

Error types commonly recognized by the default fatal exception strategy in supported versions include:

- `org.springframework.amqp.support.converter.MessageConversionException`.
- `org.springframework.messaging.converter.MessageConversionException`.
- Parameter binding/validation failures such as `MethodArgumentNotValidException` or `MethodArgumentTypeMismatchException`.
- Certain method selection or casting errors such as `NoSuchMethodException` or `ClassCastException`.

**Note:** this is not a comprehensive list of all business validations. An `IllegalArgumentException` thrown in business logic is not automatically treated as fatal by every error strategy.

~~~mermaid
flowchart TD
    M["Delivery from RabbitMQ"] --> C{"Conversion and listener"}
    C -->|"Success"| ACK["Container ACK"]
    C -->|"Exception"| E["ConditionalRejectingErrorHandler"]
    E --> F{"Fatal per strategy?"}
    F -->|"No"| P["Container decides<br/>requeue/retry per policy"]
    F -->|"Yes, no x-death yet"| N["Reject without requeue<br/>may DLX"]
    F -->|"Yes, x-death present<br/>discardFatalsWithXDeath=true"| D["Log + discard<br/>do not return to DLX loop"]
~~~

### 8.1. Why Must Fatal Errors Have Dedicated Handling?

If a consumer receives `{"orderId":}`, Jackson conversion fails before the business handler is invoked. Retrying those exact bytes against the same converter will never succeed. `ConditionalRejectingErrorHandler` can wrap fatal errors in `AmqpRejectAndDontRequeueException` so the container rejects without requeue, even when `defaultRequeueRejected=true`.

This does not guarantee the message actually lands in a DLQ: the DLX might not exist or might lack a matching binding. Dead-letter flows must be tested end-to-end.

### 8.2. `discardFatalsWithXDeath` to Break DLQ → Work Loops

Since Spring AMQP **2.1**, `ConditionalRejectingErrorHandler` detects messages that already carry `x-death` and continue triggering a fatal-classified exception. Under the appropriate default configuration (`discardFatalsWithXDeath=true`), the handler **logs and discards** the message instead of sending it back into the DLX/retry-queue loop.

Suppose:

~~~text
work.q (bad JSON) --reject without requeue--> retry.q
retry.q --TTL expired--> work.q
work.q (JSON still bad) --fatal + x-death--> discard
~~~

**This is a system-protecting loop breaker, yet it can drop messages you intended to keep for investigation.** Therefore, if audit/forensics are needed, separate a **terminal quarantine** path from a retry queue that loops back to the work queue. Never assume a fatal message with `x-death` will dead-letter a second time to the same DLQ.

In supported Spring AMQP versions, you can alter this with `setDiscardFatalsWithXDeath(false)`; **do not disable it merely to "avoid losing messages"** unless another loop-stopping mechanism is in place.

### 8.3. Fatal Errors Before the Method in MANUAL Mode

Since Spring AMQP **2.1.9**, the error handler provides `rejectManual`, allowing fatal errors to be rejected without requeue **even when the listener uses MANUAL acknowledgement**, because the business method was never called to ACK/NACK. When changing behavior with `rejectManual=false`, verify that messages do not remain stuck unacked forever.

These behaviors are **version-dependent**, and newer releases may add options to stop the container on fatal errors. Always check the docs/Javadoc for your running Spring AMQP version.

## 9. Avoiding Misconceptions Around `defaultRequeueRejected`

The listener container's `defaultRequeueRejected` controls reject/nack behavior when a listener fails and no special rule overrides it:

| Configuration / Behavior | Typical Outcome |
|---|---|
| `AcknowledgeMode.AUTO`, ordinary exception, default `true` | Direct requeue, risks looping |
| `AcknowledgeMode.AUTO`, ordinary exception, default `false` | Reject without requeue → DLX if configured, else discard |
| Throw `AmqpRejectAndDontRequeueException` | Requests **no requeue** regardless of default |
| Throw `ImmediateRequeueAmqpException` | Requests **requeue** regardless of default; watch out for hot loops |
| Fatal conversion intercepted by error handler | May reject or discard per `x-death` even when default is `true` |
| `AcknowledgeMode.NONE` | Broker treats delivery as ACKed on dispatch; cannot recover via exception requeue |
| `AcknowledgeMode.MANUAL` | App code owns ACK/NACK; must also account for pre-method fatals |

Setting `defaultRequeueRejected=false` can stop hot loops, but **it does not mean every error gets a DLQ** or that transient errors get bounded retries. Verify the **exact listener container**, retry advice, and active error handler before tuning.

## 10. Safe Model: Source Queue → Terminal DLQ

The simplest design to stop permanently failing messages from looping is:

~~~mermaid
flowchart LR
    P["RabbitTemplate producer"] --> X["lab.poison.x"]
    X -->|"work"| Q["lab.poison.work.q"]
    Q --> C["@RabbitListener"]
    C -->|"Success"| A["Consumer ack"]
    C -->|"Failure, no requeue"| D["lab.poison.dlx"]
    D -->|"dead"| DLQ["lab.poison.dlq<br/>terminal quarantine"]
~~~

### 10.1. Declaring Exchange, Work Queue, and DLQ

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PoisonLabTopology {

    @Bean
    DirectExchange poisonWorkExchange() {
        return new DirectExchange("lab.poison.x", true, false);
    }

    @Bean
    DirectExchange poisonDeadLetterExchange() {
        return new DirectExchange("lab.poison.dlx", true, false);
    }

    @Bean
    Queue poisonWorkQueue() {
        return QueueBuilder.durable("lab.poison.work.q")
                .deadLetterExchange("lab.poison.dlx")
                .deadLetterRoutingKey("dead")
                .build();
    }

    @Bean
    Queue poisonDeadLetterQueue() {
        return QueueBuilder.durable("lab.poison.dlq").build();
    }

    @Bean
    Binding poisonWorkBinding(Queue poisonWorkQueue,
                              DirectExchange poisonWorkExchange) {
        return BindingBuilder.bind(poisonWorkQueue)
                .to(poisonWorkExchange)
                .with("work");
    }

    @Bean
    Binding poisonDeadLetterBinding(Queue poisonDeadLetterQueue,
                                    DirectExchange poisonDeadLetterExchange) {
        return BindingBuilder.bind(poisonDeadLetterQueue)
                .to(poisonDeadLetterExchange)
                .with("dead");
    }
}
~~~

This topology **does not retry automatically**; it provides a terminal destination to retain deliveries rejected without requeue, expired by TTL, or hitting matching broker conditions. `RabbitAdmin` or provisioning infrastructure must actually declare resources in the right virtual host. DLX is set via `x-` arguments in this lab for visibility; in production RabbitMQ typically recommends **policies** for easier changes without recreating queues.

If a queue already exists with different arguments, redeclaring with new code can throw `PRECONDITION_FAILED`. Never delete a production queue holding messages just to test topology changes.

### 10.2. Listener with Explicit Decisions for Permanent Errors

~~~java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PoisonLabListener {

    @RabbitListener(
        queues = "lab.poison.work.q",
        containerFactory = "poisonListenerFactory")
    public void onMessage(String body) {
        if (body.startsWith("INVALID:")) {
            throw new AmqpRejectAndDontRequeueException(
                    "Unsupported message contract");
        }

        if (body.startsWith("DB_DOWN:")) {
            throw new IllegalStateException(
                    "Database temporarily unavailable");
        }

        // Complete business processing before method returns.
    }
}
~~~

This uses a `String` payload for the lab. With a JSON converter, messages can fail **before the method runs**; in that case `ConditionalRejectingErrorHandler` handles it instead of `if (body.startsWith(...))`. In real systems, separate permanent business exceptions from transient failures rather than using one fallback for everything.

### 10.3. AUTO Listener Configuration Avoiding Infinite Requeue

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PoisonLabListenerConfiguration {

    @Bean
    SimpleRabbitListenerContainerFactory poisonListenerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        factory.setConcurrentConsumers(1);
        factory.setPrefetchCount(1);
        return factory;
    }
}
~~~

`defaultRequeueRejected=false` keeps ordinary exceptions from requeueing when no retry/error handler overrides them. Thus `DB_DOWN:` in this example **will go straight to the DLQ** unless retries are configured—an **intentional limitation** of this lab step. To retry transient errors, add a bounded retry policy as shown next.

**Boot configuration note:** `SimpleRabbitListenerContainerFactoryConfigurer` uses APIs from matching Spring Boot versions; building a factory manually without the configurer may omit converters, retries, observation, transactions, ack settings, and application properties. Verify the matching API for your Boot version.

## 11. Bounded Retries with Spring Retry and Recoverers

To handle recoverable `DB_DOWN:` failures, one option is Spring Retry **on the listener thread** with finite attempts and backoff. Once the budget is exhausted, `RejectAndDontRequeueRecoverer` requests rejection without requeue so the source queue dead-letters to the DLQ.

Illustrative example (**for Spring AMQP 3.2 branch**):

~~~java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.retry.interceptor.RetryOperationsInterceptor;

RetryOperationsInterceptor retryAdvice =
        RetryInterceptorBuilder.stateless()
                .maxAttempts(3)
                .backOffOptions(500L, 2.0, 2000L)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build();

// Attach to listener factory before container creation:
// factory.setAdviceChain(retryAdvice);
~~~

`maxAttempts(3)` on this illustrative builder API denotes **total configured attempts**, not "3 fresh broker redeliveries." On other API versions, the setter may be `maxRetries(...)` with different semantics; check the Javadoc for your resolved version. Always **test the actual number of business method invocations** rather than guessing from method names.

`stateless` fits cases with no outer transaction requiring rollback across attempts. If the listener participates in an outer transaction requiring rollback, inspect **stateful retry** and message identity requirements; do not copy a stateless interceptor assuming transactions remain safe.

### 11.1. Separating Transient and Permanent Failures

By default, a retry interceptor may retry many exception types, including unretryable failures if no classifier is configured. Therefore:

- Invariant JSON/schema errors: reject/quarantine immediately or configure **no retry**.
- Transient DB/API failures: retry with backoff, capped attempts, timeouts, and circuit breakers.
- Uncertain outcomes: enforce idempotency and verify side-effect state before resending.

Never replace error classification with a blanket "retry every error 3 times" rule. If building a cause classifier, remember listener exceptions may be wrapped in `ListenerExecutionFailedException`; the classifier must walk the cause chain properly.

### 11.2. Recoverers Can Change the Dead-Letter Path

| Recoverer | Typical Outcome | Consequence |
|---|---|---|
| `RejectAndDontRequeueRecoverer` | Throws `AmqpRejectAndDontRequeueException` once retries exhaust | Broker can dead-letter from the source queue |
| `RepublishMessageRecoverer` | Publishes a **new message** to an error exchange, then may return normally | Source delivery may be **ACKed**, bypassing the source queue's DLX |
| `RepublishMessageRecovererWithConfirms` | Variant waiting for broker confirms on the recovery publish | Safer handling of republish outcomes; still not a distributed transaction |
| Recoverer swallows error and returns | Container treats recovery as finished | No broker reject/DLX unless explicitly performed |

Consequently, **an empty DLQ does not prove listeners had zero errors**: messages may have been republished to a separate error exchange and ACKed at the source. Inspect both attached retry advice/recoverers and message routing.

## 12. TTL Retry Queues: Useful Pattern, Easy to Turn Infinite

A common pattern uses a waiting queue with TTL:

~~~mermaid
flowchart LR
    W["work.q<br/>consumer processing"] -->|"reject, requeue=false"| X1["retry.x<br/>DLX from work.q"]
    X1 --> R["retry.q<br/>x-message-ttl = 30 seconds"]
    R -->|"expired → DLX"| X2["work.x"]
    X2 --> W
~~~

### Why Isn't TTL Alone a Retry Policy?

The setup above **spaces out** processing attempts, yet **does not cap cycles**. If a message has permanently invalid schema, it cycles through DLX → TTL → DLX endlessly. On each cycle, `x-death` increments `count` for `work.q/rejected` and `retry.q/expired`; that only records history and **does not automatically move messages to a terminal DLQ upon hitting a threshold**.

In a real topology, add an **explicit decision point** before letting a message return:

~~~mermaid
flowchart TD
    M["Transient failure message"] --> B{"Retry budget remaining?"}
    B -->|"Yes"| WAIT["Wait per backoff<br/>retry queue / delayed retry"]
    WAIT --> WORK["Redeliver to work consumer"]
    WORK -->|"Still failing"| B
    WORK -->|"Succeeded"| ACK["Consumer ack"]
    B -->|"Exhausted"| Q["Terminal quarantine / DLQ<br/>does not auto-route back to work"]
~~~

That decision point can be implemented by application code tracking retry attempts and **republishing with confirms**, or through a broker's **supported** delayed-retry/delivery-limit feature on matching RabbitMQ versions. If you use a retry queue that dead-letters back to the source queue, make sure explicit logic diverts messages to a terminal queue once budget runs out—otherwise the topology **remains an infinite loop**.

### 12.1. TTL Can Introduce Delays and Skew

- Queue/message TTL and expiration behavior depend on queue type and version.
- Messages may not exit the queue to the exact millisecond; backlogs and ordering can shift.
- A retry queue's TTL differs from **overall business TTL**; stale messages may no longer be valid after multiple delays.
- On dead-lettering, the broker may strip per-message expiration and store it in `original-expiration` to avoid accidental repeated expiration in target queues.
- Retries must not overload an already struggling downstream service.

Avoid creating dozens of TTL queues just to simulate "1s, 2s, 4s, 8s" retries without weighing operational overhead, queue count, ordering, metrics, and DLX structure.

## 13. Is RabbitMQ's Built-in Dead-Letter Cycle Detection Enough?

RabbitMQ includes detection for certain dead-letter loops: when the exact same message returns to **the same queue** via a dead-letter cycle **without any rejection along the entire cycle**, the broker may **drop the message** to prevent endless automatic cycling.

For example, if a queue dead-letters to the default exchange and routes right back to itself with no consumer rejection, the broker detects the cycle and drops it. However, **never treat this as a complete retry budget**:

- If a consumer rejects inside the cycle, cycle-detection conditions differ.
- Direct requeue loops are not dead-letter cycles controlled by this mechanism.
- The outcome may be a **discard**, not guaranteed delivery to a terminal DLQ.
- It does not replace error classification, backoff, or idempotent application logic.

Production designs require **intentional stop conditions**, never relying on the broker silently dropping messages when a topology accidentally forms a cycle.

## 14. Quorum Queues and `delivery-limit`: Version-Specific Protections

Quorum queues offer broker-level poison-message protection, though you must read the exact **RabbitMQ version**.

| Version | Key Details |
|---|---|
| RabbitMQ 3.13.x | No default `delivery-limit` of 20 like 4.x |
| RabbitMQ **4.0–4.2** | Quorum queues default to `delivery-limit=20`; counters and returns follow that branch's semantics |
| RabbitMQ **4.3+** | Delivery-limit relies on `delivery-count` rather than `acquired-count`; `basic.nack(requeue=true)` no longer increments `delivery-count` as before |
| RabbitMQ **4.3+** | `x-acquired-count` tracks consumer acquisitions; `x-delivery-count` tracks delivery failures per broker rules |

**Crucial distinction:** On RabbitMQ 4.3+, `basic.nack` with `requeue=true` can allow messages to return **indefinitely** **without hitting `delivery-limit`**, whereas `basic.reject` marks a failed delivery and counts under corresponding broker rules. If your app relied on the broker capping `basic.nack` loops, **re-verify when upgrading from 4.2 or earlier**.

Quorum queues in 4.0+ default to a limit of 20, yet that number alone should not replace a retry policy. Once `delivery-limit` is exceeded, messages may dead-letter if a DLX is configured or **be dropped** if no path exists. When multiple unacked messages are requeued in bulk, the limit can affect multiple deliveries together.

### 14.1. Configuring `delivery-limit`

On quorum queues and supported brokers, `delivery-limit` can be set via a **policy** or queue argument `x-delivery-limit`. Example policy to verify per vhost and priority:

~~~bash
rabbitmqctl set_policy --apply-to quorum_queues \
  "quorum-poison-limit" "^orders\.critical\.q$" \
  '{"delivery-limit":10}'
~~~

**Important:** verify exact syntax, `--apply-to`, and policy format against your running `rabbitmqctl` version. If the CLI lacks the `apply-to` value shown, use the policy format documented for your version. Never apply commands to a production broker without verifying behavior on a real test queue first.

The default of `20` applies only to **quorum queues in those specified versions**, not broadly to classic queues. Setting `delivery-limit=-1` disables protection for backwards compatibility in some cases, yet reintroduces infinite-loop risk; it should not be the default choice.

### 14.2. Quorum Delayed Retry Can Replace TTL Loops

Starting in RabbitMQ 4.3, quorum queues support delayed retry with linear backoff; this can avoid hot requeues without cycling DLX/TTL topologies. Verify queue type, version, and delayed-retry configuration rather than assuming every cluster supports it.

On supported versions, pairing delayed retry + `delivery-limit` + terminal dead-lettering is worth evaluating. You must still handle **idempotency, permanent data errors, and successful DLX delivery**.

## 15. Do Not Mistake Broker DLX for Absolute Delivery Guarantees

The path:

~~~text
work.q --(reject requeue=false)--> dead-letter exchange --> terminal DLQ
~~~

can fail if the target exchange does not exist, bindings do not match, the target queue fails, or dead-lettering guarantees are weaker than expected. In some configurations, the broker republishes to a DLX with **at-most-once** semantics, meaning messages can be lost if the target queue rejects or drops them. Quorum queues support **at-least-once dead-lettering** when configured properly, with specific conditions and operational costs.

Therefore:

- DLX and DLQ must exist with valid bindings, the same virtual host, and proper permissions.
- Verify queue type and dead-letter strategy in your real cluster.
- Emit metrics for dead-letter failures, DLQ depth/age, and terminal handling.
- Retaining a message in a DLQ does not mean it was functionally processed.
- A terminal DLQ **must never auto-DLX back to the work queue** without a controlled replay process.

If using `RepublishMessageRecoverer`, configure publisher confirms on the recovery publish appropriately. Do not ACK the source message after an unconfirmed publish if high durability is required.

## 16. Managing DLQ Replays Without Recreating Loops

A DLQ is a place to **investigate and decide**, not a queue meant to "auto-retry until it works."

Safe replay procedure:

1. Inspect message ID, schema version, reason, `x-death` history, age, and root cause.
2. Classify: invalid payload, fixed bug, recovered transient dependency, or message too stale to run.
3. Ensure listener code/config is fixed before replaying poison messages.
4. Separate **logical event ID** from the fresh publish; keep the event ID for deduplication, and optionally attach `replay-id`/audit metadata.
5. Replay in small batches with rate limits, publisher confirms/returns, and metrics; never dump an entire DLQ back onto the main queue.
6. Monitor end-to-end results; if messages still fail, move them to a separate quarantine or stop replaying per budget.

### Example Replay Contract

~~~json
{
  "eventId": "evt-105",
  "schemaVersion": 2,
  "replayId": "incident-2026-11-26-batch-01",
  "retryAttempt": 1
}
~~~

This is an **illustrative application contract**, not a mandatory broker header. `retryAttempt` in app payload/headers must have explicit semantics and must not replace `x-death` without agreement; `replayId` identifies the replay batch, while `eventId` is the logical ID used for idempotency.

**Never manually edit `x-death` in a replay tool** to make "messages look brand new." Broker-managed history should remain intact as source evidence, while the application can store separate retry audit records to enforce processing budgets.

## 17. Manual Ack and Safe Error Handling

With `AcknowledgeMode.MANUAL`, the listener owns settlement decisions:

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(
    queues = "lab.poison.work.q",
    containerFactory = "manualPoisonListenerFactory")
public void receive(Message message, Channel channel) throws IOException {
    long tag = message.getMessageProperties().getDeliveryTag();

    try {
        // Synchronous and idempotent business processing.
        handleMessage(message);
        channel.basicAck(tag, false);
    } catch (InvalidPayloadException ex) {
        // Do not retry the exact same payload infinitely.
        channel.basicReject(tag, false);
    } catch (TemporaryDependencyException ex) {
        // Illustrative only: DO NOT continuously requeue=true in production.
        channel.basicNack(tag, false, true);
    }
}
~~~

`handleMessage`, `InvalidPayloadException`, and `TemporaryDependencyException` are **illustrative application components**. `manualPoisonListenerFactory` must be created with `AcknowledgeMode.MANUAL` to use this code; never run this listener on an AUTO factory while calling ack/nack manually, to avoid double settlement.

Critical rules:

- A delivery tag is valid only on **the channel that delivered the message**. Ack/nack on another channel can fail with `PRECONDITION_FAILED`.
- Each delivery must be settled **exactly once**. Sending ack and then nack for the same tag is invalid.
- With direct `requeue=true`, enforce an **external budget/backoff**; never copy the snippet above verbatim under production load.
- If exceptions escape outside those `catch` blocks, understand your active error-handling/manual-ack strategy so messages do not stay `unacked` forever.
- Losing connection before ack leaves delivery state uncertain; the broker may redeliver even if business side effects completed.

## 18. Transactions and Idempotency: Preventing Duplicate Processing

Poison messages do not just add load; consumer redeliveries can create **duplicate side effects**:

~~~text
T1: Consumer receives eventId=evt-300
T2: Database write succeeds
T3: RabbitMQ connection drops before basicAck
T4: Broker redelivers evt-300
T5: Consumer attempts database write a second time
~~~

If the handler is not idempotent, records can be duplicated or payments charged twice. A common defense:

1. Messages carry a unique, stable `eventId` generated by the producer.
2. Within the **same database transaction** as side effects, insert `processed_event(event_id)` protected by a unique constraint.
3. If the event ID was already processed, acknowledge the delivery **without** repeating business side effects.
4. Once the database transaction commits, the consumer ACKs RabbitMQ; if the ACK is lost, redelivery remains safe thanks to the unique key.

This is **at-least-once + idempotency**, not a global exactly-once guarantee. A RabbitMQ transaction and a JDBC transaction **do not automatically merge into** an atomic distributed transaction. On the producer side, a transactional outbox ensures publish intent is not lost when the database commits before the broker receives the event.

## 19. Observing Poison-Message Loops in Production

Watching queue depth alone is not enough. A dashboard should track:

| Metric | Question Answered | Anomaly Indicator |
|---|---|---|
| Delivery/redelivery rate | Are messages redelivering too fast? | High redeliveries while business throughput stalls |
| Listener exception rate by type | Schema issue or downstream outage? | Same exception repeating on the same event ID |
| Queue `messages_ready` | How many messages await delivery? | Steady climb or sharp oscillation |
| Queue `messages_unacknowledged` | How many deliveries await ACK? | Prefetch saturation, hung listener, or missed ACKs |
| DLQ depth and oldest age | Are messages piling up needing intervention? | Growing DLQ with stale unprocessed items |
| Aggregated `x-death` reason/queue | Why are messages leaving the queue? | Specific `work.q/rejected` pair climbing abnormally |
| Retry attempted/exhausted | Is the retry budget burning too quickly? | Surge of messages hitting terminal queue |
| Broker memory/disk alarms | Is the broker overloaded? | Publishing/consuming throttled or blocked |
| Downstream latency/error rate | Is a DB/API failing? | Retries worsening downstream degradation |

Minimal logs should carry `eventId`, source queue, routing key, exception category, **application-managed** retry attempt, summarized `x-death` if present, correlation ID, and decision `ack/requeue/dead-letter`. Never log full payloads containing sensitive data.

### Three Easily Confused Symptom Patterns

**A. Hot requeue:** small queue depth, very high redelivery rate, spiking CPU/logs. Check `defaultRequeueRejected`, `ImmediateRequeueAmqpException`-style throws, manual `basicNack(true)`, and broker quorum counting rules.

**B. DLX retry cycle:** no immediate hot loop because of TTL, yet `x-death` for `work.q/rejected` and `retry.q/expired` climbs over time. Verify a terminal budget exists.

**C. Intentional discard:** fatal messages carrying `x-death` get discarded by `ConditionalRejectingErrorHandler`; DLQ stops growing despite fatal listener logs. Check `discardFatalsWithXDeath`, queue type, and error handler logs.

## 20. Hands-On Lab: Injecting Faults with a Stop Condition

**Run only in a test RabbitMQ environment** with isolated queues, exchanges, and vhosts. Never intentionally trigger hot loops on a production broker or shared queues.

### Step A — Testing Rejection to a Terminal DLQ

1. Use the topology from section 10, `defaultRequeueRejected=false`, `AcknowledgeMode.AUTO` listener.
2. Publish `OK:1001` and `INVALID:1002`.
3. Wait for `OK:1001` to complete; verify it does not enter the DLQ.
4. For `INVALID:1002`, verify `lab.poison.dlq` receives it and `x-death` contains `lab.poison.work.q/rejected`.
5. Inspect `x-death.count` for that pair, **without treating it as total listener attempts**.

### Step B — Testing a Transient Error with Bounded Retries

1. Add the retry advice from section 11 to a dedicated test listener.
2. Have the handler simulate transient failure a fixed number of times, then succeed; track with a thread-safe counter/latch.
3. Verify handler invocation count matches config, rather than inferring from `x-death`.
4. Next, simulate an unrecoverable failure; once budget exhausts, verify the DLQ receives the message.
5. Verify the broker stops redelivering after terminal rejection.

### Step C — Proving `x-death` Does Not Count `requeue=true`

1. Build a manual-ack test listener allowing **at most two** deliveries of a message with a unique ID.
2. On delivery 1, call `basicNack(tag, false, true)` and record `redelivered` and headers.
3. On delivery 2, call `basicReject(tag, false)` to **stop** rather than looping forever.
4. Verify: `x-death` did not increment from the nack-requeue step; only after dead-lettering does history appear in the DLQ.
5. On a quorum queue, record your **RabbitMQ version** and inspect `x-delivery-count`/`x-acquired-count` per version.

### Step D — TTL Cycling and Fatal Discard

Build a TTL retry topology only in a monitored test environment with a **loop breaker**. Let a malformed JSON message bounce from the retry queue back to the work queue and record:

- Whether `x-death` records `rejected` and `expired` properly.
- How the error handler recognizes the pre-listener fatal error.
- Whether the message is discarded by `discardFatalsWithXDeath` or routed to terminal quarantine.
- Whether default discard risks dropping messages needed for investigation.

**Never let a TTL queue cycle back to work endlessly without controls.** If testing dozens of cycles, mock the counter or use a budgeted replay scheduler instead of burning broker resources.

### Step E — Quorum Queues Across Versions

If you have test brokers on RabbitMQ 4.2 and 4.3+, test the same failing message in bounded steps:

1. `basic.reject(requeue=true)`.
2. `basic.nack(requeue=true)`.
3. Disconnect while holding an unacked delivery.

Record effects on `x-delivery-count`, `x-acquired-count` (if present), and `delivery-limit`. Never assume reject and nack share identical counting semantics across all versions.

## 21. Minimum Test Matrix

| Scenario | Expected Behavior | Evidence |
|---|---|---|
| Message succeeds | ACKed, not in DLQ | Business outcome and queue |
| Malformed JSON, no `x-death` yet | Fatal conversion rejected without requeue by error handler | Container logs, DLQ if configured |
| Malformed JSON, `x-death` present | May discard when `discardFatalsWithXDeath=true` | Error-handler logs, do not assume DLQ grows |
| Transient exception with bounded retries | Retried per budget/backoff, then succeeds or terminates | Business attempt counter, elapsed time |
| `basicNack(requeue=true)` | Message may redeliver | `redelivered` flag; do not assume `x-death` grows |
| Work → TTL retry → work | Each dead-letter hop logs `{queue, reason}` history | `x-death` pairs `rejected`/`expired` |
| Quorum `delivery-limit` | Dropped or DLXed once broker hits limit | Broker version, count semantics, terminal queue |
| DLX missing binding | Message never reaches terminal queue | Topology/permissions check, broker logs |
| Worker restart during retry | Unacked message may redeliver | Event ID idempotency |
| Double manual ACK | May close channel with unknown delivery tag | Channel log/exception |

Await asynchronous outcomes using latches/await utilities instead of asserting immediately after publishing. When testing DLQs, use a clean test queue with a single test listener so competing consumers do not skew results.

## 22. Self-Check Exercises

### Exercise 1 — Does `x-death` Count Requeues?

A message receives `basic.nack(requeue=true)` 100 times on a classic queue without ever passing through a DLX. Must `x-death.count = 100`?

**Answer:** no. Direct requeueing is not dead-lettering; the message may have no `x-death` at all.

### Exercise 2 — History Aggregation

A message passes through `work.q/rejected` 3 times and `retry.q/expired` 3 times. Must `x-death` have six entries?

**Answer:** no. RabbitMQ aggregates by `{queue, reason}`; typically there are two entries with `count=3` each.

### Exercise 3 — Why Is `x-death[0].count` Not an Attempt Count?

A message has `x-death[0]` as `retry.q/expired` with count 2, and `x-death[1]` as `work.q/rejected` with count 2. Why is reading `x-death[0].count` as the total processing count unsafe?

**Hint:** the first element describes a single `{queue, reason}` pair, not total business invocations; other requeues/republishes are excluded.

### Exercise 4 — Fatal Already Carrying `x-death`

After a TTL retry, a malformed JSON message returns to the work queue and triggers a converter fatal error again. Why might Spring AMQP discard it without dead-lettering again?

**Answer:** `ConditionalRejectingErrorHandler` with `discardFatalsWithXDeath=true` can log and discard fatal messages carrying `x-death` to break the cycle.

### Exercise 5 — Temporary Database Outage

The database is down for 5 minutes. Should the listener continuously throw `ImmediateRequeueAmqpException` or use backoff and limits?

**Answer:** use retries with backoff, attempt limits, circuit breakers, and terminal handling; immediate requeueing can cause a hot loop.

### Exercise 6 — Quorum Queues in RabbitMQ 4.3

An app uses `basic.nack(requeue=true)` on a RabbitMQ 4.3 quorum queue expecting the default `delivery-limit` of 20 to stop every loop automatically. Why does this expectation fail?

**Answer:** starting in 4.3, `basic.nack` with requeue no longer increments `delivery-count` as before, allowing loops without hitting `delivery-limit`. Enforce explicit retry strategies and verify version semantics.

### Exercise 7 — Terminal DLQ vs. Retry Loop

A queue named `orders.dlq` has a TTL and dead-letters back to `orders.work.q`. Is this a terminal quarantine?

**Answer:** no; that is a time-delayed retry loop. A terminal DLQ must not automatically route back to work without an explicit replay decision.

### Exercise 8 — Republish Recoverer

Why can `RepublishMessageRecoverer` leave the source queue's `x-dead-letter-exchange` DLQ empty even when the listener fails?

**Answer:** the recoverer publishes a new message to an error exchange and returns normally, causing the container to ACK the source delivery. This bypasses broker reject/DLX mechanics.

### Exercise 9 — Deduplication

A consumer commits to the database successfully, then loses connection before ACKing. The message redelivers. Is `x-death` enough to avoid duplicate writes?

**Answer:** no. Use a unique event ID and idempotency inside the database transaction; `x-death` only tracks dead-letter history.

## 23. Pre-Production Checklist

- [ ] Classify **permanent, transient, and unknown-outcome** errors; never retry all exceptions identically.
- [ ] Verify `AcknowledgeMode`, `defaultRequeueRejected`, and the effective listener container factory.
- [ ] Never use infinite `requeue=true` as a retry strategy.
- [ ] If using Spring Retry, configure retry budget/backoff/recoverer and version-accurate attempt counting.
- [ ] Separate **TTL retry queues** from **terminal DLQs**; avoid infinite DLX loops.
- [ ] Read `x-death` by `{queue, reason, count}`, never treating `x-death[0]` as total retries.
- [ ] Never forge or reset `x-death` from producers to trick the broker.
- [ ] Verify `ConditionalRejectingErrorHandler`, `discardFatalsWithXDeath`, and fatal exceptions for your Spring AMQP version.
- [ ] Verify `x-delivery-count`, `x-acquired-count`, `delivery-limit`, and nack/reject semantics for your RabbitMQ version and queue type.
- [ ] On RabbitMQ 4.3+ quorum queues, do not expect `basic.nack(requeue=true)` to increment `delivery-count`.
- [ ] Declare and test DLX/queues/bindings/permissions, and monitor dead-letter failures.
- [ ] Do not assume durable DLXs/queues guarantee at-least-once dead-lettering; verify the applicable strategy.
- [ ] Replay DLQs selectively with stable `eventId`s, rate limits, and audit trails.
- [ ] Keep consumers idempotent with downstream timeouts; never ACK before critical side effects commit.
- [ ] Monitor redelivery rate, retry attempts/exhaustion, DLQ depth/age, queue ready/unacked, and exception types.
- [ ] Test against real RabbitMQ: malformed JSON, DB down, network drops, TTL cycles, broker restarts, manual ACK, and version upgrades.
- [ ] Ensure no poison message can trap the system in an unalerted infinite loop.

## 24. Official References

Behaviors of `x-death`, `delivery-limit`, and error handlers can evolve across **RabbitMQ/Spring AMQP versions**. Always check against your deployed versions:

- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter causes, `x-death`, history merging, cycle detection, and republish safety.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): poison message handling, `delivery-limit`, `x-delivery-count`, `x-acquired-count`, and 4.3 differences.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.ack`, `basic.reject`, `basic.nack`, redelivery, and transactions.
- [RabbitMQ — Time-To-Live](https://www.rabbitmq.com/docs/ttl): message TTL, expired messages, and retry queues.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/parameters): configuring DLX and queue policies.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `ConditionalRejectingErrorHandler`, fatal conversion, `discardFatalsWithXDeath`.
- [Spring AMQP 3.2 — Resilience / Recovering from Errors](https://docs.spring.io/spring-amqp/reference/3.2/amqp/resilience-recovering-from-errors-and-broker-failures.html): `RetryInterceptorBuilder`, `RejectAndDontRequeueRecoverer`, `RepublishMessageRecoverer`.
- [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): ack mode, `defaultRequeueRejected`, error handler, and prefetch.

**Key takeaway:** `x-death` is **dead-letter history**, not an odometer for every retry. `requeue=true` can spark a hot loop without touching `x-death`; DLX/TTL can create slow yet infinite loops; manual republishing has separate semantics. Use **bounded retries, backoff, terminal DLQs, verified error handlers, and idempotent consumers**, while tracking quorum queue differences between RabbitMQ 4.2 and 4.3+, so one poison message never escalates into a system-wide Spring AMQP outage.
