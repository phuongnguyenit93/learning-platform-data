# AmqpRejectAndDontRequeueException and Deliberately Stopping Requeueing

## Lesson Objectives

After this lesson, you will be able to:

1. Explain why a `@RabbitListener` throwing an exception can cause RabbitMQ to **continuously redeliver the same message**.
2. Use `org.springframework.amqp.AmqpRejectAndDontRequeueException` to instruct the listener container to reject a delivery with `requeue=false`, even when `defaultRequeueRejected=true`.
3. Distinguish between **reject without requeue**, **routing to a dead-letter exchange (DLX)**, **bounded retries**, and **successful ACK**; identify when a message is dropped from the queue without a DLQ.
4. Build a Spring Boot example comprising an exchange, queue, DLX, DLQ, producer, and consumer classifying business errors.
5. Select an appropriate policy in `AcknowledgeMode.AUTO` or `MANUAL`; avoid infinite requeue loops, accidental ACKs, and retries causing duplicate business effects.
6. Observe `x-death`, redelivery counts, DLQ message counts, and test error branches in a lab environment.

The **Reliability in Spring** chapter belongs to the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module, where Java/Spring AMQP applications use exchanges, queues, bindings, and routing for asynchronous messaging. After designing publisher confirms and consumer acknowledgements, we must decide: **when a message reaches a consumer yet definitely cannot be processed, should it keep being redelivered?**

`AmqpRejectAndDontRequeueException` is a concrete tool to answer **no** at the listener container level. It is especially useful when a payload violates schema, breaches an unfixable business contract, or an error has exceeded its allowed retry budget.

## 1. Problem: Failed Messages Requeued Infinitely

Suppose a producer sends order events to queue `shop.orders.events.q`. The consumer receives an `OrderCreated` message but encounters a record with an empty `orderId`:

~~~text
{
  "eventId": "evt-500",
  "orderId": "",
  "type": "OrderCreated"
}
~~~

No number of retries can supply the missing `orderId`. Yet with `AcknowledgeMode.AUTO` and the default `defaultRequeueRejected=true`, an ordinary exception thrown by the listener can lead to the following sequence:

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant L as Spring @RabbitListener
    B->>L: Deliver evt-500
    L->>L: Validate → missing orderId
    L--xB: Listener throws IllegalArgumentException
    Note over B,L: Container rejects/nacks with requeue=true by default
    B->>L: Redeliver evt-500
    L->>L: Still missing orderId
    L--xB: Exception again
    Note over B,L: Cycle can repeat continuously
~~~

The result can be high CPU usage, flooded error logs, perpetually busy consumers, delayed processing of valid messages behind it, and retries making zero progress.

**Not every error belongs immediately back in the queue.** Separate at least two categories:

- **Errors unrecoverable by re-reading the same payload:** missing required fields, invalid format, unsupported event type, business data definitively deemed unacceptable. Reject **without requeue**, log/route to DLQ for inspection.
- **Transient errors:** database timeout, HTTP 503, flaky network, overloaded dependency. Retries are viable, provided they have **bounds, backoff, and an exit path**, rather than infinite immediate requeues.

## 2. What Does This Exception Do?

Spring AMQP provides the class:

~~~java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;

throw new AmqpRejectAndDontRequeueException(
    "orderId must have a value"
);
~~~

Inside a listener container that **manages acknowledgements** (typically `AcknowledgeMode.AUTO`), this exception signals that **the received message should be rejected and must not be returned to the source queue**. Spring translates that decision into a negative acknowledgement or reject with `requeue=false` toward the broker.

Commonly used constructors:

~~~java
// Message only.
new AmqpRejectAndDontRequeueException("Invalid event");

// Preserve root cause for debugging and classification.
new AmqpRejectAndDontRequeueException(
    "Invalid order", validationException
);

// For special container/error handler and MANUAL scenarios.
new AmqpRejectAndDontRequeueException(
    "Unrecoverable", true, validationException
);
~~~

The third constructor takes a `rejectManual` parameter; only use it when you fully understand the error handler path and settlement responsibilities in `MANUAL`. In ordinary MANUAL listeners, it is safer and clearer to call `channel.basicReject(tag, false)` or `channel.basicNack(tag, false, false)` directly.

### Meaning of "Don't Requeue"

`requeue=false` means **do not return that delivery to the source queue for immediate redelivery**. The broker will:

1. Check whether the source queue has a **dead-letter exchange** configured.
2. If so, attempt to dead-letter the message to that exchange using the configured routing key; the message can enter the DLQ if bound.
3. If no DLX or valid routing target exists, the message may **be discarded**.

It does **not** mean "guaranteed to have moved into the DLQ", "persisted forever", or "the application can never see this message again". For instance, another process might read messages from the DLQ to replay them back to the source queue deliberately; that constitutes a **new publish**.

~~~mermaid
flowchart TD
    A["RabbitMQ delivers message"] --> B["Spring @RabbitListener<br/>AUTO"]
    B --> C{"Processed successfully?"}
    C -->|Yes| D["Container ACK"]
    C -->|No| E{"Error type?"}
    E -->|Unrecoverable| F["Throw AmqpRejectAndDontRequeueException"]
    E -->|Transient| G["Bounded retry / backoff"]
    G --> H{"Budget exhausted?"}
    H -->|No| B
    H -->|Yes| F
    F --> I["Container reject/nack<br/>requeue=false"]
    I --> J{"Queue has DLX and valid binding?"}
    J -->|Yes| K[("Dead-letter queue / parking")]
    J -->|No| L["Message may be discarded"]
~~~

### Three Ways to Direct Outcomes When a Listener Fails

| Approach | Meaning in `AUTO` Listener | Scope of Impact |
| --- | --- | --- |
| Throw ordinary business exception | Requeues according to `defaultRequeueRejected`, default `true` | Container-wide rule |
| Throw `AmqpRejectAndDontRequeueException` | **No requeue** regardless of `defaultRequeueRejected` | Single message execution |
| Throw `ImmediateRequeueAmqpException` | **Requests requeue** even when default is `false` | Single message execution |
| Configure `defaultRequeueRejected=false` | Defaults to no requeue for listener exceptions | All consumers in that container, unless overridden by special exceptions |
| Method returns normally | Container ACK | No listener-initiated reject |

**Dangerous trap:** if code does `catch (Exception ex) { log.error(...); }` and then **returns normally**, an `AUTO` container considers the listener successful and ACKs. You thereby lose the chance to reject or retry. Propagate errors to the container according to your chosen policy.

## 3. Distinguishing Requeue and Dead-Lettering

In RabbitMQ AMQP 0-9-1, a consumer can issue:

~~~java
// Finish message:
channel.basicAck(deliveryTag, false);

// Reject and redeliver (should not loop infinitely):
channel.basicNack(deliveryTag, false, true);

// Reject without redelivery; DLX if configured:
channel.basicNack(deliveryTag, false, false);
// or:
channel.basicReject(deliveryTag, false);
~~~

In `AUTO` mode, the Spring container issues the appropriate ACK/NACK/reject on behalf of business code. `AmqpRejectAndDontRequeueException` is the signal that selects the **no-requeue** branch when you are not interacting with `Channel` directly.

| Outcome | Message in Source Queue | What Happens Next? |
| --- | --- | --- |
| ACK | Delivery finished | Not dead-lettered by this delivery. |
| NACK/REJECT with `requeue=true` | May return to ready state and be redelivered | If error persists, easily becomes a tight loop. |
| NACK/REJECT with `requeue=false`, valid DLX | Leaves source queue | Broker attempts to route to the dead-letter exchange/queue. |
| NACK/REJECT with `requeue=false`, no DLX | Leaves source queue | Message may be permanently lost. |
| Connection lost while delivery is unacknowledged | Depends on queue survival | On normal durable queues, unacked messages can be redelivered. |

**Note:** A DLQ is just an ordinary queue. For a DLQ to actually retain messages, declare it durable with monitoring, retention, and triage workflows; if the DLX/binding is misconfigured, throwing the exception will not fix it on its own.

## 4. Complete Spring Boot Example: Deliberate Reject and Observing the DLQ

The example uses **Spring Boot 3.x / Spring AMQP 3.x**, Java 17+, and RabbitMQ running on `localhost:5672` in a lab vhost. If using Spring Boot 4.x, check API and configuration differences for that version.

We create a direct exchange to receive events, a processing queue, a DLX, and a DLQ. The consumer routes to the DLQ only payloads that **cannot possibly recover by re-reading**.

### 4.1. Dependencies and application.yml

In `pom.xml` using Spring Boot dependency management:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
~~~

In `src/main/resources/application.yml`:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        concurrency: 1
        prefetch: 10
        default-requeue-rejected: true
        retry:
          enabled: false
~~~

Here we keep `default-requeue-rejected: true` to **prove** `AmqpRejectAndDontRequeueException` still prevents requeueing per message. Setting `retry.enabled=false` makes the example easy to observe: no Spring Retry interceptor masks the listener's direct behavior.

`guest/guest` is strictly for local labs. In production, provision secrets and `configure`, `write`, `read` permissions on the exact virtual host; never hardcode real credentials.

### 4.2. Topology with DLX/DLQ

Create `src/main/java/com/example/reliability/ReliabilityTopology.java`:

~~~java
package com.example.reliability;

import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ReliabilityTopology {

    static final String EXCHANGE = "reliability.orders.x";
    static final String ROUTING_KEY = "order.created";
    static final String QUEUE = "reliability.orders.q";

    static final String DLX = "reliability.orders.dlx";
    static final String DLQ_ROUTING_KEY = "order.rejected";
    static final String DLQ = "reliability.orders.dlq";

    @Bean
    Declarables ordersDeclarables() {
        DirectExchange events = new DirectExchange(
            EXCHANGE, true, false
        );
        DirectExchange deadLetterExchange = new DirectExchange(
            DLX, true, false
        );

        Queue incoming = QueueBuilder.durable(QUEUE)
            .deadLetterExchange(DLX)
            .deadLetterRoutingKey(DLQ_ROUTING_KEY)
            .build();

        Queue failed = QueueBuilder.durable(DLQ).build();

        return new Declarables(
            events,
            deadLetterExchange,
            incoming,
            failed,
            BindingBuilder.bind(incoming)
                .to(events).with(ROUTING_KEY),
            BindingBuilder.bind(failed)
                .to(deadLetterExchange).with(DLQ_ROUTING_KEY)
        );
    }
}
~~~

Relationships:

~~~mermaid
flowchart LR
    P["Producer"] --> X{"reliability.orders.x<br/>direct"}
    X -->|"order.created"| Q[("reliability.orders.q")]
    Q --> L["Spring Listener"]
    L -->|OK → ACK| OK["Completed"]
    L -->|Reject, requeue=false| Q
    Q -->|dead-letter| DX{"reliability.orders.dlx<br/>direct"}
    DX -->|"order.rejected"| DQ[("reliability.orders.dlq")]
~~~

Rule: queue `reliability.orders.q` carries `x-dead-letter-exchange` and `x-dead-letter-routing-key` arguments; the broker uses the DLX only when a dead-letter trigger occurs. **The DLX must exist and have a matching binding** at the moment the message is actually dead-lettered.

To keep the lab concise, the example sets the DLX via `QueueBuilder`. In production, **RabbitMQ policies** are usually preferred over hardcoded `x-arguments` because they can be updated without deleting and redeclaring queues with conflicting arguments. The example queues are durable classic queues; when using quorum queues, also examine their replication and dead-lettering guarantees.

### 4.3. Consumer Classifying Errors

Create `src/main/java/com/example/reliability/OrderEventListener.java`:

~~~java
package com.example.reliability;

import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventListener {

    @RabbitListener(queues = ReliabilityTopology.QUEUE)
    public void handle(String payload) {
        // "ok:ORD-1001" is a valid event for this lab.
        if (payload.startsWith("ok:")
                && payload.length() > "ok:".length()) {
            String orderId = payload.substring("ok:".length());
            System.out.println("Processed order: " + orderId);
            return; // Spring AUTO will ACK the delivery.
        }

        // Invalid payload: retrying the same data will not help.
        IllegalArgumentException invalid =
            new IllegalArgumentException(
                "Unsupported or incomplete order event"
            );

        throw new AmqpRejectAndDontRequeueException(
            "Invalid event; send to dead-letter path", invalid
        );
    }
}
~~~

In this example, any value not matching `ok:ID` is deliberately rejected. This check is strictly for the lab; production should use a schema validator, error classification, and explicit reason codes rather than simple `startsWith` checks.

**Key takeaway:** this method **does not call `basicReject`**. It runs in `AUTO` mode so the container catches the exception, marks processing failed, and sends `requeue=false` to the broker. The broker decides DLX routing only after receiving reject/nack; the consumer does not publish directly to the DLQ.

### 4.4. Program Sending Two Test Messages

Create `src/main/java/com/example/reliability/ReliabilityApplication.java`:

~~~java
package com.example.reliability;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class ReliabilityApplication {
    public static void main(String[] args) {
        SpringApplication.run(ReliabilityApplication.class, args);
    }

    @Bean
    CommandLineRunner sendExamples(RabbitTemplate template) {
        return args -> {
            template.convertAndSend(
                ReliabilityTopology.EXCHANGE,
                ReliabilityTopology.ROUTING_KEY,
                "ok:ORD-1001"
            );
            template.convertAndSend(
                ReliabilityTopology.EXCHANGE,
                ReliabilityTopology.ROUTING_KEY,
                "invalid:"
            );
        };
    }
}
~~~

Spring Boot/Spring AMQP can use `RabbitAdmin` to declare the exchanges, queues, and bindings from the `Declarables` bean when the first connection opens. Once the listener queue is declared, the application processes `ok:ORD-1001` and rejects `invalid:`.

Expected output on a clean lab vhost:

~~~text
Processed order: ORD-1001

# Console will show a stack trace/ERROR for AmqpRejectAndDontRequeueException.
# Payload "invalid:" appears in reliability.orders.dlq.
# The invalid message is not continuously redelivered back to reliability.orders.q.
~~~

If you run again, `CommandLineRunner` sends **two more messages**, so the DLQ count will grow across runs; do not treat absolute message totals as proof if the vhost already contains old data.

## 5. Diagnosing the DLQ and the `x-death` Header

When a message is rejected with `requeue=false` and dead-lettering succeeds, RabbitMQ typically records history in `x-death` for AMQP 0-9-1 messages. Depending on version and path, the header may look structurally similar to:

~~~text
x-death:
  - queue: reliability.orders.q
    reason: rejected
    count: 1
    exchange: reliability.orders.x
    routing-keys: [order.created]
~~~

This is an **illustration** of common fields, not a mandatory YAML format returned by the broker. If a message traverses multiple DLXs, death entries may be aggregated per `queue/reason` pair. Other history fields like `x-first-death-queue` or `x-last-death-reason` may also appear.

Interpreting values accurately:

- `reason=rejected`: message received negative acknowledgement/reject without requeue.
- `reason=expired`: message TTL expired (does not prove listener failed).
- `reason=maxlen`: dropped due to queue length limit.
- `reason=delivery_limit`: exceeded quorum queue delivery limit.

`x-death` is metadata **added by the broker** after dead-lettering, not a full Java exception log. To trace business root causes, record event IDs, error codes, queue, exchange, and correlation IDs in logs/monitoring. Throwing `AmqpRejectAndDontRequeueException` does not automatically attach Java stack traces to the dead-lettered message.

### Checking via RabbitMQ CLI

In the lab vhost `/`:

~~~bash
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
rabbitmqctl list_bindings -p / source_name destination_name routing_key
~~~

Cross-check with the Management UI:

1. `reliability.orders.q` returns to nearly 0 ready/unacked once both messages finish processing, assuming no other publishers.
2. `reliability.orders.dlq` holds the `invalid:` message in ready state.
3. The DLQ has a binding from `reliability.orders.dlx` with `order.rejected`.
4. When inspecting the message in the DLQ, the `x-death` header shows reason `rejected`.

**Warning:** reading messages from the UI in an acknowledging mode alters queue counts. When merely investigating, pick a non-destructive inspection option or use a controlled test consumer.

## 6. When to Use the Exception vs. Changing `defaultRequeueRejected`

These two approaches have **different scopes**:

~~~yaml
# Example: global policy for every @RabbitListener using the simple container.
spring:
  rabbitmq:
    listener:
      simple:
        default-requeue-rejected: false
~~~

`defaultRequeueRejected=false` prevents requeueing for most listener exceptions, including transient dependency failures unless overridden by other rules. This is a **container-factory-wide** decision affecting every listener using that factory.

Conversely:

~~~java
if (isPermanentlyInvalid(event)) {
    throw new AmqpRejectAndDontRequeueException(
        "Non-retryable validation error"
    );
}
~~~

The exception applies only to **that specific message/execution**; other failures continue following the default policy. When a service has both permanent and transient errors, keeping the default `true` and classifying explicitly often communicates intent well. However, that **does not automatically bound retries for transient errors**; you still need retry/backoff.

| Need | Configuration / Action | Risk to Manage |
| --- | --- | --- |
| Individual invalid messages must leave the queue | Throw `AmqpRejectAndDontRequeueException` | Without a DLX, messages may be dropped. |
| All listener exceptions should go to DLQ | `defaultRequeueRejected=false` and configure DLX | Transient errors also leave the queue if no retry is configured. |
| One exception needs requeue despite default false | `ImmediateRequeueAmqpException` | Can create a hot loop if the error persists. |
| Reject only after N failed attempts | Bounded Spring Retry + `RejectAndDontRequeueRecoverer` | Exception classification, retry overhead, and idempotency state. |
| Catch error in listener and signal completion | Return normally → AUTO ACK | Message loss if business processing did not succeed. |

### Do Not Confuse with Other Exceptions

- `ImmediateRequeueAmqpException` forces the container to requeue, the opposite of `AmqpRejectAndDontRequeueException`.
- `ImmediateAcknowledgeAmqpException` expresses the intent to ACK immediately, not move the failed message to a DLQ. Misuse can lose data needed for investigation.
- `ListenerExecutionFailedException` is typically a wrapper around the exception thrown inside the listener; Spring inspects its cause chain to apply the appropriate requeue/reject policy.
- Ordinary `AmqpException` or unclassified business exceptions **do not automatically imply no-requeue**.

## 7. Combining with Bounded Retries

Immediate rejection fits **unrecoverable** errors. For transient errors such as `DatabaseUnavailableException`, you need retries over a bounded period. If repeated attempts still fail, you can finally reject without requeue so the message leaves the main queue.

Spring Boot can configure listener retries (example for Spring Boot 3.x):

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: true
        retry:
          enabled: true
          max-attempts: 3
          initial-interval: 1s
          multiplier: 2
          max-interval: 5s
~~~

With the default retry configuration normally provided by Spring Boot, once attempts are exhausted, `RejectAndDontRequeueRecoverer` tells the container not to requeue, allowing the broker to dead-letter if a DLX exists. `max-attempts=3` typically includes **the initial attempt plus retries**; verify against your application's exact version/retry config.

**Two conditions for genuinely reliable retries:**

1. Do not rely solely on `defaultRequeueRejected=true` for infinite retries. On error, enforce a max attempt cap and wait intervals, followed by a failure path.
2. **Classify exceptions in the retry policy.** A broadly configured retry interceptor may even retry `AmqpRejectAndDontRequeueException` if its default policy allows it; do not assume throwing this exception bypasses outer Spring Retry advice. Typically exclude validation errors from retriable exceptions and retry only recoverable connection/dependency exceptions.

### `RejectAndDontRequeueRecoverer` vs. `RepublishMessageRecoverer`

| Recoverer | When Retries Are Exhausted | How the Failed Message Leaves the Queue |
| --- | --- | --- |
| `RejectAndDontRequeueRecoverer` | Throws `AmqpRejectAndDontRequeueException` | Container rejects/nacks without requeue; broker may use DLX |
| `RepublishMessageRecoverer` | Republishes message to an app-specified error exchange, adding error headers | Once the recoverer succeeds, the source message is typically **ACKed**; broker does not auto-dead-letter it |
| `RepublishMessageRecovererWithConfirms` | Republishes with appropriate publisher confirm/return handling | Useful to reduce risk of losing messages between republish and source ACK |

For instance, an application wanting rich exception types and error headers may choose `RepublishMessageRecoverer`. However, this is a **new publish**, not RabbitMQ dead-lettering after reject. Ensure the error exchange exists and factor in confirms/returns before treating recovery as successful.

## 8. AUTO vs. MANUAL: Different Acknowledgement Responsibilities

### 8.1. AUTO: Typical Case for the Exception

~~~java
@RabbitListener(queues = ReliabilityTopology.QUEUE, ackMode = "AUTO")
public void consume(String payload) {
    if (!isValid(payload)) {
        throw new AmqpRejectAndDontRequeueException(
            "Validation failed"
        );
    }
    process(payload); // succeeds → container ACK
}
~~~

This is the clearest pattern. The container decides ACK/NACK based on the listener's outcome. The snippet uses `isValid` and `process` as **hypothetical business helpers**; the complete runnable Java class is `OrderEventListener` in Section 4.

### 8.2. MANUAL: Prefer Explicit Negative Acknowledgements

When configured with `ackMode="MANUAL"`, business code is responsible for settling each delivery. Illustrative example:

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;

@RabbitListener(queues = "orders.manual.q", ackMode = "MANUAL")
public void consumeManually(
        String payload,
        Channel channel,
        @Header(AmqpHeaders.DELIVERY_TAG) long tag) throws IOException {

    if (payload.startsWith("invalid:")) {
        // Settle invalid message, letting broker apply DLX if configured.
        channel.basicReject(tag, false);
        return;
    }

    // Synchronous processing example; ACK only after completion.
    performBusinessWork(payload);
    channel.basicAck(tag, false);
}
~~~

This method illustrates the ACK/NACK branches and assumes `performBusinessWork` is defined on the service. If business work throws an exception, there must be explicit handling so **deliveries are not left unacknowledged indefinitely**. Avoid calling `basicAck` inside `finally` or sending both ACK and NACK for the same tag.

**Do not treat `throw new AmqpRejectAndDontRequeueException(...)` in an ordinary MANUAL listener as strictly equivalent to `basicReject(tag, false)`.** Settlement responsibility and the error handler's `rejectManual` setting affect the outcome; use `Channel` operations directly when choosing MANUAL for explicit control.

### 8.3. Errors Occurring Before the Listener Is Invoked

A syntactically invalid JSON payload or bad content-type header can fail during **message conversion** before any code in `@RabbitListener` runs. The listener cannot throw a classifying exception itself in that case.

Spring AMQP uses `ConditionalRejectingErrorHandler` by default. Certain *fatal* errors like `MessageConversionException`, parameter mapping errors, or mismatched method signatures are classified by the framework as **reject without requeue**, even if the container defaults to requeueing. In modern Spring AMQP versions, the handler can also handle `MANUAL` cases via `rejectManual`.

Key point: **not every message error originates on the first line of your listener**. When the DLQ receives messages even though your handler never logged "received", inspect converter errors, schemas, type headers, and `ConditionalRejectingErrorHandler` before blaming the broker for misdelivery.

### 8.4. Fatal Messages Already Carrying `x-death`

In retry designs using DLQ TTL back to the source queue, a permanently broken message can enter a dead-letter loop. `ConditionalRejectingErrorHandler` includes logic to detect `x-death` on certain fatal errors and **discard the message** instead of dead-lettering it again, preventing loops. The `discardFatalsWithXDeath` property governs this behavior.

Therefore, **there is no guarantee every fatal error creates a new DLQ record**. If the application must archive every error sample for auditing, build dedicated parking/error storage, log metadata in a controlled manner, and test the error handler policy of your Spring version.

## 9. Stopping Requeue Does Not Replace Idempotency

Another common failure happens after the consumer **commits to the database**, yet the connection drops before the broker receives the ACK:

~~~mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as Spring Consumer
    participant DB as Database
    Q->>C: OrderPaid(eventId=evt-91)
    C->>DB: INSERT/UPDATE succeeds
    DB-->>C: Commit
    Note over C,Q: Connection lost before ACK reaches broker
    Q->>C: Redelivery eventId=evt-91 after reconnect
    C->>DB: Check if eventId already processed
    DB-->>C: Already present
    C-->>Q: ACK after verification
~~~

Throwing `AmqpRejectAndDontRequeueException` **does not provide exactly-once processing**. You still need:

- A **stable event ID** across publishes/retries, stored in the body or message properties.
- **Idempotent consumer:** a `processed_events` table with a unique key, or conditional business updates.
- **Proper database transactions:** persist business results and the processed marker inside the same transaction whenever possible.
- **Retry/DLQ observability:** exceptions are not a durable error-history store.
- **Publisher confirms/returns:** validate delivery to the broker and routability; this is separate from consumer rejection.

If a message triggers irreversible business side effects (payment, email), determine what effects already occurred before classifying it as "unprocessable". Rejecting too early after partial execution can leave the system missing completion steps or compensation workflows.

## 10. Designing a Safe Dead-Letter Path

### 10.1. Common Misconceptions

**Myth 1: Throwing an exception automatically sends messages to a DLQ.** False. If the source queue has no DLX configured, messages rejected without requeue may be dropped.

**Myth 2: If a DLX exists, a queue is guaranteed to receive it.** False. The exchange still needs a matching binding and a live target queue. RabbitMQ can fail to route dead-lettered messages.

**Myth 3: A DLQ is a "retry queue" by default.** False. A DLQ merely receives messages from the dead-letter path. Delayed retries require TTL/policies/consumers/republishing or suitable delayed retry features; looping back to the main queue unbounded creates cycles.

**Myth 4: Disabling requeue eliminates all duplicates.** False. Duplicates can still arise from publisher retries, lost acks, recovery, or non-idempotent business operations.

**Myth 5: Every rejected message remains in the DLQ forever.** False. A DLQ can hit max length, be deleted, expire via TTL, or fail to receive publishes; design durability, retention, and monitoring.

### 10.2. Dead-Letter Reliability

RabbitMQ typically dead-letters via internal republishing. Depending on queue type, settings, and target state, messages can be lost if the dead-letter path is unavailable. Quorum queues can support **at-least-once dead-lettering** when configured properly, using internal publisher confirms to strengthen guarantees; this has prerequisites regarding queue type, overflow, target, and related parameters. Do not assume that merely using quorum queues makes every dead-letter path at-least-once.

In production, prefer DLX policies that can be adjusted safely during operations, grant permissions so the source queue can use the DLX, and test when the target queue or DLX is temporarily unavailable. When zero event loss is mandatory, consider an outbox, durable error storage, or out-of-band reconciliation outside RabbitMQ.

### 10.3. Monitoring and Handling DLQ Messages

A sound DLQ workflow must answer:

1. **Who owns the DLQ?** Operations or a service with a dedicated consumer?
2. **When do alerts fire?** E.g., steady DLQ growth, oldest message exceeding a threshold, sudden spike in reject rates.
3. **Where are errors inspected?** Attach event ID, event type, schema version, and error code in logs/traces; never expose PII or secret payloads in public logs.
4. **How are messages fixed and replayed?** Replay only after fixing the root cause or transforming data, keep the event ID so consumers deduplicate, and cap replay counts.
5. **What if a message cannot be replayed?** Record the manual resolution, keep audit evidence for reconciliation, and enforce data retention policies.

## 11. Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Same broken message redelivered forever | Listener throws standard exception, `defaultRequeueRejected=true`; no bounded retry | Classify errors, use no-requeue exception for permanent failures, add retry/backoff for transient ones. |
| Throwing `AmqpRejectAndDontRequeueException` leaves DLQ empty | Missing DLX, wrong DLX name, bad binding/routing key, or discarded by fatal x-death rule | Check queue arguments/policies, DLX, bindings, error handler logs, and delivery timing. |
| Message arrives in DLQ without exception stack trace | Broker dead-lettering does not attach Java stack traces | Use logs/traces keyed by event ID or an error store; avoid stuffing sensitive stack traces in headers. |
| Setting `defaultRequeueRejected=false` loses transient-error messages | Container-wide policy rejects too early; no DLX or retry configured | Add bounded retries and a valid DLQ path, or classify per message. |
| Listener logs errors, queue shrinks, nothing in DLQ | Handler catches exception and returns → AUTO ACK; or misconfigured DLX | Ensure errors propagate to container; inspect ack mode and topology. |
| MANUAL listener throws and `messages_unacknowledged` climbs forever | Delivery not settled via ACK/NACK; error handler did not settle as assumed | In MANUAL mode, call `basicReject(tag, false)` or `basicNack(tag, false, false)` explicitly. |
| Broker closes channel with `unknown delivery tag` | Double ACK/NACK or wrong channel's tag | Settle once on the exact channel; avoid untracked async settlement. |
| Bounded retry runs validation errors multiple times | Retry interceptor wraps all exceptions including no-requeue | Configure an exception classifier; exclude permanent errors from retriable exceptions. |
| JSON error before listener executes still puts message in DLQ | Spring `ConditionalRejectingErrorHandler` marks it fatal | Check converters, content type, schema, and type headers. |
| After fix, replaying DLQ causes duplicate effects | Event was partially processed earlier or retried by publisher | Enforce idempotency by event ID and reconcile before replay. |

### Metrics to Monitor

- `messages_ready` and `messages_unacknowledged` on main queues; DLQ depth and oldest message age.
- Listener exception rate broken down by **transient / permanent / fatal conversion**.
- Reject-without-requeue count, requeue count, ACK throughput, and redelivery trends.
- Processing latency, external dependency timeouts, and Spring Retry execution counts.
- DLX routing failures, error queue availability, and RabbitMQ/Spring logs.
- Event ID / correlation ID, queue, routing key, application version, and schema version.

Counting log exceptions **does not equal** counting unique failed messages: one message can emit multiple exceptions during retries, whereas one rejected without requeue leaves the source queue after a single failure.

## 12. Self-Check Lab Exercise

Run on a **lab RabbitMQ instance**; never disrupt production connections or queues:

1. Run the Section 4 application on a clean test vhost. Verify `RabbitAdmin` declares `reliability.orders.x`, `reliability.orders.q`, `reliability.orders.dlx`, and `reliability.orders.dlq` with both bindings.
2. Observe `ok:ORD-1001` succeed. Confirm the main queue no longer holds it after the listener returns.
3. Observe `invalid:` trigger `AmqpRejectAndDontRequeueException` in the listener. Verify the DLQ receives the exact payload with `x-death.reason=rejected`, while the main queue does not redeliver infinitely.
4. On a **separate lab vhost**, omit the source queue's DLX configuration before creating the queue, re-run the test, and explain why the invalid message disappears from the queue without appearing in the DLQ. Do not mutate existing queue arguments by redeclaring with conflicting properties.
5. Create a test handler throwing a normal `IllegalStateException` with `defaultRequeueRejected=true` only in a time-boxed test. Observe redeliveries; stop the test to avoid infinite looping.
6. Enable bounded Spring Retry, test a transient failure, and verify that after retries exhaust, the recoverer sends the message to the DLQ. Confirm `max-attempts` matches your exact version's expectations.
7. Exclude a validation error from retries using an exception classifier. Confirm it is rejected immediately rather than retried like a connection error.
8. Test a `MANUAL` listener calling `basicReject(tag, false)` and verify the DLQ. Never ACK the same tag after rejecting.
9. Simulate DB commit completion followed by a lost ACK on a durable queue, confirming the idempotent consumer does not duplicate business effects.

**Completion criteria:** Accurately explain why `AmqpRejectAndDontRequeueException` stops default requeueing, what the DLX does when receiving a rejected message, how per-message reject decisions differ from container-wide policies, and how to build bounded retries for transient errors.

## 13. References

- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): `AmqpRejectAndDontRequeueException`, `ImmediateRequeueAmqpException`, retries, and recoverers.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `defaultRequeueRejected`, `AcknowledgeMode`, container error handling.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `ConditionalRejectingErrorHandler`, `rejectManual`, `discardFatalsWithXDeath`, and fatal conversion exceptions.
- [Spring AMQP API — AmqpRejectAndDontRequeueException](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/AmqpRejectAndDontRequeueException.html): constructors and `rejectManual` property.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): `@RabbitListener`, retry configuration, and exhaustion handling.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering conditions, `requeue=false`, `x-death`, policies, and dead-letter reliability.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): consumer ACK/NACK and boundaries with publisher confirms.

> **Key Takeaway:** `AmqpRejectAndDontRequeueException` is the decision to **stop redelivering an unprocessable message** in Spring AMQP. It instructs the container to use `requeue=false`; whether the message is preserved in a DLQ or dropped depends on RabbitMQ's DLX topology. Transient errors require bounded retries, while business side effects still require idempotency.
