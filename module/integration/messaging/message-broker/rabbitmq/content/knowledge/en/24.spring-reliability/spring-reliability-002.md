# Enabling Publisher Returns, Mandatory Flag, and Detecting Misrouted Messages in Spring AMQP

## 1. Lesson Objectives

In the **Reliability in Spring** chapter of the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module, a publisher uses `RabbitTemplate` to send messages to an exchange; the exchange relies on bindings and routing keys to find receiving queues. A `convertAndSend(...)` call completing on the application side **does not mean** the message has entered a queue. The exchange may exist without finding any matching queue, or the exchange targeted by the publisher may not exist at all.

This lesson addresses a critical requirement in asynchronous systems built with RabbitMQ and Spring AMQP: **detecting misrouted messages before the system considers a publish operation successful**.

After this lesson, you will be able to:

1. Explain the differences between **publisher returns**, **publisher confirms**, **consumer acknowledgements**, and **DLX/dead-lettering**.
2. Distinguish between a **non-existent exchange** and an **existing exchange with no binding/queue matching the routing key**.
3. Enable `spring.rabbitmq.publisher-returns`, `spring.rabbitmq.publisher-confirm-type=correlated`, and `spring.rabbitmq.template.mandatory` in Spring Boot.
4. Configure `RabbitTemplate.setReturnsCallback(...)` to capture `replyCode`, `replyText`, `exchange`, `routingKey`, and the returned message.
5. Use `CorrelationData` and `getReturned()` together with publisher confirms to classify **per-message** outcomes, avoiding mistaking `ack=true` for successful routing.
6. Write a Spring Boot example sending one correctly routed message and one misrouted message, and observe the `NO_ROUTE` scenario.
7. Build strategies for logging, alerting, controlled retries, and outbox persistence so business events are neither lost nor emitted inconsistently.
8. Test binding failures, wrong routing keys, missing exchanges, Alternate Exchanges, and confirmation timeouts.

### Running Example

The `order-service` emits an `OrderCreated` event to the topic exchange `shop.events`. An order-processing consumer only binds the routing key `orders.created`. If the producer accidentally sends `order.created` (missing the `s`), the `RabbitTemplate.convertAndSend(...)` call may not throw an exception at call time, yet the message **never reaches the intended queue**.

```text
                    RabbitTemplate
                          |
                 exchange: shop.events
                          |
           +--------------+------------------+
           |                                 |
 routingKey=orders.created            routingKey=order.created
           |                                 |
    matching binding                     NO MATCH
           |                                 |
 queue: shop.orders.created         mandatory=true?
           |                          /           \
     Listener receives          yes: basic.return   no: may be dropped
```

We will add **publisher return** collection so unroutable messages are detected and handled promptly.

> **Protocol scope:** The `mandatory`/`basic.return` feature in this lesson belongs to **AMQP 0-9-1**, using Spring AMQP `RabbitTemplate`/`CachingConnectionFactory`. Do not confuse it with the native RabbitMQ Stream Java Client, which has its own producer and offset/confirm APIs.

## 2. Four Signals You Must Distinguish

| Mechanism | Signal / Object | Question Answered | What It Does NOT Guarantee |
| --- | --- | --- | --- |
| **Publisher returns** | `basic.return`, Spring `ReturnsCallback` | Did the exchange **fail to route to any queue** when `mandatory` is enabled? | That a consumer processed it; that all expected queues received it |
| **Publisher confirms** | Broker `basic.ack`/`basic.nack`, Spring `ConfirmCallback`/`CorrelationData` | Did the broker accept or reject handling the publish under confirm semantics? | That a consumer processed the message; valid routing if returns are not checked |
| **Consumer acknowledgement** | Consumer `basicAck`/`basicNack` | Has the delivery currently handled by a consumer been acknowledged? | That the publisher received confirms; that database updates and ack are atomic |
| **Dead-lettering** | Queue sends message to DLX after TTL expiration, reject, delivery limit, etc. | Did the message **enter a queue** but fail to complete on the main path? | That the publisher got a return when first publishing with a wrong route |

These mechanisms operate at **different stages**:

```mermaid
flowchart LR
    P["Publisher"] -->|"basic.publish"| E["Exchange"]
    E -->|"Route found"| Q["Queue"]
    Q -->|"basic.deliver"| C["Consumer"]
    C -->|"basic.ack"| Q
    E -.->|"No matching queue, mandatory=true"| R["basic.return → publisher"]
    E -.->|"publisher confirm (ack/nack)"| P
    Q -.->|"dead-letter after enqueue"| DLX["Dead-letter exchange"]
```

**Most common misconception:** An exchange can finish processing a message **with no receiving destination** and the broker still sends **publisher confirm `ack=true`**. If the message was published with `mandatory=true`, the broker emits `basic.return` before the confirm. Therefore, **checking only `ack=true` is not enough** to conclude that a message reached at least one queue.

### 2.1. Why `convertAndSend` Alone Is Not Enough

`RabbitTemplate.convertAndSend(...)` sends a publish command over a channel. Returning normally from this method usually only tells you that **the client-side send did not throw a synchronous error**. Publishing in AMQP 0-9-1 is asynchronous. When the broker cannot route a message, the `basic.return` response or channel shutdown may arrive after the method has already returned.

The following code **does not handle reliability**:

```java
rabbitTemplate.convertAndSend(
    "shop.events",
    "order.created",         // Wrong: actual binding is orders.created
    "{\"orderId\":\"O-100\"}"
);

System.out.println("Sent successfully"); // PREMATURE CONCLUSION
```

Instead, the system should separate **sending the command**, **broker confirm**, **successful routing**, and **consumer processing**.

## 3. `mandatory`: Requesting Unroutable Messages Back

AMQP `basic.publish` has a `mandatory` flag. With Spring AMQP, it can be enabled on `RabbitTemplate` or via a Boot property. When the flag is set, if the exchange **cannot find a destination queue** via bindings/routing keys and any applicable alternate exchange, the broker emits `basic.return` for the client to handle.

### 3.1. Behavior Matrix

| Exchange and Routing | `mandatory` | Typical Outcome | How the Publisher Observes It |
| --- | --- | --- | --- |
| Exchange exists, routing key matches queue | `false` or `true` | Message enters at least one queue | Confirm + no return under full tracking conditions |
| Exchange exists, no route to any queue | `false` | Dropped or routed via Alternate Exchange if configured | **No return** due to mandatory; confirm may still ack |
| Exchange exists, no route to any queue | `true` | Broker sends message back via `basic.return` if no other route exists | `ReturnsCallback` / `CorrelationData.getReturned()` |
| Exchange **does not exist** | `true` or `false` | Protocol error, broker closes publish channel | Shutdown/confirm failure/cause; **not a normal `NO_ROUTE` return** |
| Exchange routes to **one** of several expected queues | `true` | At least one matching queue exists so **no return** | Must verify topology/bindings to guarantee full fan-out |
| Queue received the message, then consumer rejects or TTL expires | `true` | Happens **after routing** | DLX/DLQ, consumer metrics, not a publisher return |

**Key semantics:** `mandatory` guards against **routing to zero queues**. It does not require a consumer to be online, does not validate business rules, and does not verify that all *expected* queues received the message.

### 3.2. What Is `NO_ROUTE`?

The broker typically returns:

```text
replyCode = 312
replyText = NO_ROUTE
exchange = shop.events
routingKey = order.created
```

`312 NO_ROUTE` typically means the exchange exists but has no matching routing destination. `ReturnedMessage` also contains the **body and properties** of the returned message, which is useful when persisting to an error store or fixing routing.

**Do not** use the message body content as a unique identifier: attach an `eventId` or message ID at publish time, since two distinct messages can share an identical body.

### 3.3. How Alternate Exchange Affects the Outcome

RabbitMQ supports an **Alternate Exchange (AE)** to receive messages that the primary exchange cannot route. When the primary exchange forwards a message to an AE and the AE successfully routes it to a queue, the publisher may **not receive a return**, because the message now has a final destination.

Therefore:

- If you need to **collect every message not matching primary routes**, you can configure an AE with an `unrouted` queue.
- If you need to know whether a message reached the **intended business queue**, `mandatory` alone is not enough when an AE acts as a fallback; you must know the exact topology and monitor the fallback queue.
- An AE is typically defined using the `alternate-exchange` exchange argument or a policy; it is not a **dead-letter exchange** (DLX).

## 4. Enabling Publisher Returns in Spring Boot

### 4.1. Dependency

In a Maven Spring Boot project, add the starter (version managed by the Spring Boot BOM):

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

### 4.2. `application.yml`

Example with Spring Boot 3.x and a compatible Spring AMQP version:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /
    # username/password: supply via secret or environment variables.
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Each of the three fields serves a specific purpose:

1. `spring.rabbitmq.publisher-confirm-type: correlated` enables **correlated publisher confirms** on `CachingConnectionFactory`. `ConfirmType.CORRELATED` allows results to be tied to each send's `CorrelationData`.
2. `spring.rabbitmq.publisher-returns: true` enables **publisher returns** support on `CachingConnectionFactory`.
3. `spring.rabbitmq.template.mandatory: true` instructs `RabbitTemplate` to send messages with the mandatory flag.

**All three are valuable when you need to distinguish "broker accepted publish" from "message was unroutable".** Enabling only `publisher-returns=true` without `mandatory` is insufficient for the broker to return unroutable messages. Enabling `mandatory=true` without enabling returns support and registering callbacks/result handling also fails to create a reliable monitoring setup.

> **Note:** `template.mandatory` applies to the `RabbitTemplate` auto-configured by Spring Boot. If you declare a brand-new custom `RabbitTemplate` bean manually, call `setMandatory(true)` on that bean or ensure it is configured by the Boot configurer; Boot properties do not automatically modify every user-created template.

### 4.3. Direct Java Configuration (Without Boot Properties)

If the application manually creates and manages `CachingConnectionFactory` / `RabbitTemplate`, the core equivalent configuration is:

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory.ConfirmType;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

CachingConnectionFactory factory =
    new CachingConnectionFactory("localhost", 5672);

factory.setPublisherConfirmType(ConfirmType.CORRELATED);
factory.setPublisherReturns(true);

RabbitTemplate template = new RabbitTemplate(factory);
template.setMandatory(true);
template.setReturnsCallback(returned -> {
    System.err.printf("RETURN reply=%d/%s exchange=%s key=%s%n",
        returned.getReplyCode(),
        returned.getReplyText(),
        returned.getExchange(),
        returned.getRoutingKey());
});

// factory.destroy() when the application actually shuts down.
```

This snippet illustrates the three APIs; in Spring Boot, prefer **auto-configuration or a single consistently managed `ConnectionFactory` bean** to avoid accidentally opening extra connection factories. `setReturnsCallback` accepts **one callback per `RabbitTemplate`**; if multiple components call the setter, a later callback can overwrite an earlier one. Handle returns in one central place and dispatch events via a service/metrics layer.

## 5. Creating a Topology to Reproduce Misrouting

Create a topic exchange and one queue with **exactly one binding**:

```java
package example.reliability;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RoutingTopology {

    public static final String EXCHANGE = "shop.events";
    public static final String QUEUE = "shop.orders.created";
    public static final String ROUTING_KEY = "orders.created";

    @Bean
    public TopicExchange shopEventsExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue orderCreatedQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    public Binding orderCreatedBinding(
            TopicExchange shopEventsExchange,
            Queue orderCreatedQueue) {
        return BindingBuilder.bind(orderCreatedQueue)
            .to(shopEventsExchange)
            .with(ROUTING_KEY);
    }
}
```

RabbitMQ receives:

```text
exchange: shop.events  (topic)
         |
         | binding: orders.created
         v
queue: shop.orders.created
```

Verify in the RabbitMQ Management UI: the exchange exists and has a binding with routing key `orders.created`. **Do not add wildcard bindings like `orders.#` or `#`** when running the misrouting test, because they could accidentally route the wrong routing key.

### 5.1. How Topic Routing Differs from Direct Routing

- With a **topic exchange**, `orders.created` matches the exact binding `orders.created`; a binding `orders.*` also matches, while `orders.#` matches multiple levels.
- With a **direct exchange**, the binding key and routing key must match by exact string equality under direct routing.
- With a **fanout exchange**, the routing key is ignored; if a queue is bound, a message can be routed successfully even with a mistyped routing key.
- With the **default exchange** (empty string `""`), the routing key is typically the queue name. If the target queue does not exist and mandatory is enabled, the message can be returned.

Therefore, to test `NO_ROUTE`, you must **choose an exchange and binding known not to match**, rather than merely changing a string arbitrarily.

## 6. Capturing `ReturnedMessage` Events with `ReturnsCallback`

With the template configured via `application.yml`, register the callback at application startup:

```java
package example.reliability;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class PublisherReturnLogging {

    public PublisherReturnLogging(RabbitTemplate rabbitTemplate) {
        rabbitTemplate.setReturnsCallback(returned -> {
            var message = returned.getMessage();
            var properties = message.getMessageProperties();

            System.err.printf(
                "PUBLISH_RETURN code=%d text=%s exchange=%s " +
                "routingKey=%s messageId=%s%n",
                returned.getReplyCode(),
                returned.getReplyText(),
                returned.getExchange(),
                returned.getRoutingKey(),
                properties.getMessageId()
            );

            // Production: increment metrics/alerts, persist enough details to fix the route.
            // Do not log the entire body if it contains sensitive data.
        });
    }
}
```

When the exchange finds no matching queue, the callback can receive:

```text
PUBLISH_RETURN code=312 text=NO_ROUTE exchange=shop.events
routingKey=order.created messageId=evt-7e3...
```

**Fields of `ReturnedMessage`:**

| Field | What Is It Used For? | Common Mistake |
| --- | --- | --- |
| `getReplyCode()` | Classifies protocol return errors, typically `312` | Assuming every code represents a DB error by default |
| `getReplyText()` | Short description, e.g., `NO_ROUTE` | Relying on exact text literally as a long-term logic key |
| `getExchange()` | Identifies the exchange that received the publish | Not distinguishing original exchange vs. fallback AE in topology logs |
| `getRoutingKey()` | Compares against expected bindings | Logging without routing key, making investigation hard |
| `getMessage()` | Retrieves the payload/properties of the returned message | Logging raw bodies intact and leaking sensitive data |
| `getMessage().getMessageProperties().getMessageId()` | Correlates back to the business event if set | Expecting the broker to auto-generate an ID for every message |

The return callback executes **asynchronously**, so do not force it to perform heavy database operations or long external API calls. It should record logs/metrics or quickly hand off to a durable incident-persistence pipeline. If the callback fails or blocks for too long, result delivery can be delayed.

### 6.1. Avoiding Callback Conflicts

One `RabbitTemplate` has only **one** `ReturnsCallback` and one `ConfirmCallback`. If an application has multiple publisher modules:

- Create **one shared callback handler**, routing by `messageId`/`eventType` or metadata.
- Or create separate templates for independent flows, with compatible connection factory and returns/confirm settings.
- Avoid having one module register a callback in a constructor while another silently overwrites it in `@PostConstruct`.
- If using `RabbitTemplate` for **request/reply**, Spring may use returns to detect unroutable requests; check the callback constraints specific to the request/reply pattern to avoid hijacking a callback needed by the framework.

## 7. Combining Publisher Confirms to Know Each Message's Final Status

Using `ReturnsCallback` alone tells you when a message **has no route**, but does not represent all successfully sent messages. To combine both signals, enable `publisher-confirm-type=correlated` and pass a `CorrelationData` **with a unique ID** per publish attempt.

### 7.1. Decision Table

When **returns + mandatory + correlated confirms** are all active:

| Publisher Confirm | Returned Message | Appropriate Conclusion | Action |
| --- | --- | --- | --- |
| `ack=true` | `null` | The broker confirmed the publish, and no return was observed; provided returns infrastructure is active, at least one matching route exists | Mark `ROUTED_CONFIRMED`; do not claim the consumer processed it |
| `ack=true` | Non-`null` | The broker confirmed processing the publish command, **but the message could not be routed** | Mark `UNROUTABLE`, fix topology/routing, and retry safely |
| `ack=false` | Present or absent | The publish was not confirmed as successful by the broker/framework | Mark `NACK_OR_FAILURE`, inspect cause, and handle retry |
| Future timed out / no result yet | Unknown | **Uncertain** whether the broker received it | Keep `PENDING/UNKNOWN`, reconcile/retry with deduplication |
| `convertAndSend` threw synchronous exception | Not applicable | Could not send on current path | Record error / retain in outbox; do not mark delivered by default |

**Separating the two `ack=true` cases is the most important principle of this lesson.** An exchange can validly process a publish yet find no queue for the message. In that case, the broker emits `basic.return` before sending publisher `basic.ack`.

### 7.2. Sequence Flow

```mermaid
sequenceDiagram
    participant P as Spring Publisher
    participant E as RabbitMQ exchange
    P->>E: basic.publish mandatory=true, wrong routingKey
    Note over E: Exchange exists but no binding matches
    E-->>P: basic.return (312 NO_ROUTE, body, properties)
    E-->>P: publisher confirm basic.ack
    Note over P: confirm ack=true, returned != null
    P->>P: Mark UNROUTABLE, alert or retry with control
```

In Spring AMQP, `CorrelationData` has a future that completes when the confirm arrives. When returns are enabled and `CorrelationData` has a unique ID, `CorrelationData.getReturned()` is populated **before the confirm future completes**. The returns callback is also normally invoked before the confirm callback; Spring AMQP documentation notes a timeout-bounded coordination mechanism to prevent a stalled return callback from blocking indefinitely.

**Your design should inspect `getReturned()` right after the confirm future completes**, rather than relying on the order of log lines from two callbacks running on executors.

### 7.3. Publisher Code Classifying Outcomes

The code below uses the `RabbitTemplate` auto-configured by Spring Boot from `application.yml` in Section 4. `PublisherReturnLogging` from Section 6 is only for logging/metrics. Business decisions happen **once** in each `CorrelationData`'s future:

```java
package example.reliability;

import java.util.UUID;

import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {

    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public String sendOrderCreated(String orderId, boolean wrongRoute) {
        String eventId = UUID.randomUUID().toString();
        String routingKey = wrongRoute
            ? "order.created"  // intentionally wrong, does NOT match binding
            : "orders.created";

        CorrelationData correlationData = new CorrelationData(eventId);
        String payload = "{\"eventId\":\"" + eventId +
            "\",\"orderId\":\"" + orderId + "\"}";

        // Register future BEFORE publishing to avoid a race with very fast confirms.
        correlationData.getFuture().whenComplete((confirm, error) -> {
            if (error != null) {
                System.err.printf(
                    "PUBLISH_UNKNOWN eventId=%s error=%s%n",
                    eventId, error);
                // Keep outbox in an uncertain state; do not delete.
                return;
            }

            var returned = correlationData.getReturned();

            if (!confirm.isAck()) {
                System.err.printf(
                    "PUBLISH_NACK eventId=%s cause=%s%n",
                    eventId, confirm.getReason());
                return;
            }

            if (returned != null) {
                System.err.printf(
                    "PUBLISH_UNROUTABLE eventId=%s code=%d " +
                    "reason=%s exchange=%s key=%s%n",
                    eventId,
                    returned.getReplyCode(),
                    returned.getReplyText(),
                    returned.getExchange(),
                    returned.getRoutingKey());
                // Do not mark the message as delivered to a business queue.
                return;
            }

            System.out.printf(
                "PUBLISH_ROUTED_CONFIRMED eventId=%s%n", eventId);
            // Broker confirm received and no return observed in current config.
            // Still no proof that a consumer has processed the business logic.
        });

        try {
            rabbitTemplate.convertAndSend(
                "shop.events",
                routingKey,
                payload,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setContentType("application/json");
                    return message;
                },
                correlationData
            );
        } catch (RuntimeException publishError) {
            System.err.printf(
                "PUBLISH_SEND_ERROR eventId=%s error=%s%n",
                eventId, publishError);
            // If using an outbox: retain record for reconciliation/retry.
            // Do not assume RabbitMQ definitely did not receive the message.
        }

        return eventId; // return ID for tracing; does not assert publish succeeded
    }
}
```

Explanation:

1. Each publish generates `eventId` and `CorrelationData(eventId)`. This ID is **unique per send** and is also placed in `MessageProperties.messageId` for return logging and correlation.
2. The future handles the confirm for **that specific publish**; never use a global variable storing "the last return", because multiple events can be published concurrently.
3. When confirm `ack=true`, check **`getReturned()` before declaring the message routed**.
4. `getReason()` provides the cause in certain nack/framework failure cases and can be `null`.
5. `convertAndSend` is wrapped in `try/catch` to catch **synchronous** send errors; channel/broker errors can occur asynchronously and will not necessarily throw here.
6. The method returns `eventId` for tracing, **not a boolean "successfully delivered"** right after `convertAndSend`.

**Note on consistency:** In the example, the catch branch may log an error while the future has not yet completed or later completes with a framework error. If building a real outbox system, use a state machine that updates **idempotently** by `eventId`, not based on log count; final states should only transition on valid evidence.

### 7.4. Waiting for Confirm with a Timeout for Testing

In a lab exercise, you can use the future to wait for **one message's** outcome:

```java
CorrelationData data = new CorrelationData(UUID.randomUUID().toString());

rabbitTemplate.convertAndSend(
    "shop.events",
    "orders.created",
    "{\"orderId\":\"O-100\"}",
    data
);

CorrelationData.Confirm confirm =
    data.getFuture().get(10, java.util.concurrent.TimeUnit.SECONDS);

if (!confirm.isAck()) {
    throw new IllegalStateException("Broker did not confirm publish");
}
if (data.getReturned() != null) {
    throw new IllegalStateException(
        "Unroutable: " + data.getReturned().getReplyText());
}
```

This pattern is meant for tests, short batches, or admin tools; **do not call `future.get(...)` synchronously on every HTTP request/message** in high-load systems, as it reduces throughput and increases latency. In production, use asynchronous callbacks, an outbox, timeout monitoring, and bounded retries.

**Subtle point:** A client-side `TimeoutException` **does not prove the broker never received the message**. Mark it `UNKNOWN`; retrying can create a duplicate if the broker stored it but the confirm was lost.

## 8. Diagnosing Misrouting Scenario by Scenario

### 8.1. Wrong Routing Key While Exchange Exists

The topology binds only `orders.created`, and the producer sends `order.created`. Expected output when mandatory/returns are enabled:

```text
RETURN code=312 text=NO_ROUTE exchange=shop.events key=order.created
CONFIRM ack=true
RESULT=UNROUTABLE
```

Receiving a return signals that the broker **could not route to any queue**. The ACK confirm here indicates the publish was handled by the broker, **not compensation for having no receiving queue**.

### 8.2. Exchange Does Not Exist

The publisher sends:

```java
rabbitTemplate.convertAndSend(
    "shop.events.missing",
    "orders.created",
    "data"
);
```

The typical result is a **channel-level protocol exception**, because exchange `shop.events.missing` does not exist. The broker closes the channel, and Spring AMQP may emit a confirm failure/cause or log a shutdown. **Do not expect a `NO_ROUTE` callback**; `mandatory` does not turn "exchange does not exist" into "no matching queue".

When investigating, check:

- Does the exchange exist in the right vhost, with the exact name, casing, and publish permissions?
- Had `RabbitAdmin` declared the topology before the producer sent?
- Was there a network/authentication issue or declaration change causing channel closure?
- Are there logs for `channel shutdown`, `NOT_FOUND - no exchange`, or `PRECONDITION_FAILED`?

### 8.3. Queue Exists but Binding Is Missing

The existence of `shop.orders.created` does not mean `shop.events` routes to it. If the exchange lacks the `orders.created` binding, messages can be returned even though the queue is active and a listener may be waiting.

Check in RabbitMQ Management:

1. The application's actual vhost.
2. Exchange `shop.events` and its **Bindings**.
3. Destination queue name, exchange type, routing key, wildcard patterns.
4. Timing of binding creation relative to publish time.
5. Impact of policies / Alternate Exchanges.

### 8.4. Consumer Offline While Queue Exists

If the exchange routes the message to a queue, **a publisher return does not occur just because the consumer is offline**. Messages remain in `Ready` state until a consumer picks them up. This is the intended behavior of a queue.

Publisher returns verify **routing to a queue**, not "is a consumer actively processing right now". If business logic requires confirmation of final processing, use a **business acknowledgement / downstream event** or request/reply with timeout—do not assign that meaning to `mandatory`.

### 8.5. One of Two Expected Queues Lost Its Binding

A topic event is expected to reach both `billing` and `audit` queues. If only `billing` retains its binding, the message still routes to **one queue**, so **no return occurs**. A producer cannot rely on returns to verify the expected fan-out queue count.

Monitor topology and binding lists (via IaC / `RabbitAdmin` / management API), or design reconciliation steps at the business consumer tier.

### 8.6. Message TTL Expiration, Queue Overflow, or Dead-Lettering

A message entering a queue and later expiring via `x-message-ttl`, being `reject/nack`ed with `requeue=false`, or exceeding queue limits is a **post-routing issue**. These do not generate a `basic.return` for "no queue" at the exchange. Depending on the queue and `overflow`, publisher confirms may carry specific statuses; analyze those signals alongside DLX, DLQ, and queue metrics.

**Do not** use `mandatory` as a substitute for retries/DLX, processing confirmation, or load limiting.

## 9. Alternate Exchange and Alternatives to Returns

### 9.1. Configuring an Alternate Exchange

```java
import java.util.Map;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;

// Example standalone configuration inside a @Configuration managing a new exchange.
@Bean
public TopicExchange ordersWithAlternate() {
    return new TopicExchange(
        "shop.events.v2",
        true,
        false,
        Map.of("alternate-exchange", "shop.unrouted.ae")
    );
}

@Bean
public FanoutExchange unroutedAlternate() {
    return new FanoutExchange("shop.unrouted.ae", true, false);
}

@Bean
public Queue unroutedQueue() {
    return QueueBuilder.durable("shop.unrouted").build();
}

@Bean
public Binding unroutedBinding(
        Queue unroutedQueue, FanoutExchange unroutedAlternate) {
    return BindingBuilder.bind(unroutedQueue).to(unroutedAlternate);
}
```

With this topology, a message not matching any binding on `shop.events.v2` can be forwarded to `shop.unrouted.ae` and then `shop.unrouted`. If the fallback queue receives it, the publisher does not necessarily get a return; therefore, **you must monitor and process the `shop.unrouted` queue** as a separate error channel.

Choose **returns** when the publisher wants explicit feedback that a message was unroutable. Choose an **Alternate Exchange** when you want the broker to centrally collect misrouted messages in a fallback queue. Both can be combined, provided you understand precedence and final destinations so you do not miscount.

### 9.2. Do Not Equate AE and DLX

| Attribute | Alternate Exchange | Dead-letter Exchange |
| --- | --- | --- |
| Occurs when | Primary exchange cannot route a message | Message already entered a queue and was rejected, expired, overflowed, hit delivery limit, etc. |
| Configured on | Exchange (or policy) | Queue (or policy) |
| Purpose | Fallback route for messages matching no binding | Handle messages that cannot continue in the main queue |
| Interaction with mandatory | Message may route via AE and therefore not be returned | Does not change the initial publish-time mandatory outcome |

An AE does not guarantee business outcomes; a DLX does not fix misrouting on the primary exchange.

## 10. Designing Publish State, Outbox, and Controlled Retries

### 10.1. Suggested State Machine

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> SENDING: Worker reads outbox
    SENDING --> ROUTED_CONFIRMED: confirm ack && returned null
    SENDING --> UNROUTABLE: confirm ack && returned != null
    SENDING --> FAILED: confirm nack or deterministic error
    SENDING --> UNKNOWN: timeout / connection lost
    UNROUTABLE --> PENDING: Fix route + controlled retry
    FAILED --> PENDING: Retry after backoff
    UNKNOWN --> PENDING: Reconcile / idempotent retry
    ROUTED_CONFIRMED --> [*]
```

These state transitions are an illustrative business model. In practice, **a return callback can arrive before the confirm ack**, so do not delete the outbox record as soon as a return arrives. Do not let two callbacks race and overwrite the final state; idempotent transitions keyed by `eventId` keep operations clean.

### 10.2. A Simple Outbox Table

| Column | Purpose |
| --- | --- |
| `event_id` (unique) | Identifies the event, prevents duplicate scheduling |
| `exchange`, `routing_key` | Records the exact destination used for publishing |
| `payload`, `headers` | Sufficient data to replay when needed |
| `state` | `PENDING`, `SENDING`, `ROUTED_CONFIRMED`, `UNROUTABLE`, `UNKNOWN` |
| `attempts`, `next_retry_at` | Prevents infinite retries and paces backoff |
| `last_reply_code`, `last_reply_text` | Stores the unroutable reason |
| `last_confirm_cause`, `updated_at` | Diagnoses publisher failures |

Within a single DB transaction, the application writes the business record along with the outbox row. A worker publishes after commit; when the broker confirms with no return, the outbox row transitions to `ROUTED_CONFIRMED`. On timeout or network loss, **it is uncertain whether the message reached the broker**, so retrying can produce a duplicate. Consumers must be idempotent by `eventId`.

### 10.3. Retrying the Right Errors

- **UNROUTABLE due to wrong routing key:** inspect code/config/bindings; repeating the same message to the same broken exchange+key only amplifies the error. Pause retries until the topology is fixed.
- **Publisher nack / connection failure:** retry with exponential backoff, jitter, max attempts, and error monitoring.
- **Confirm timeout:** mark `UNKNOWN`, reconcile before marking failed; handle potential duplicates downstream if retrying.
- **Exchange does not exist:** verify topology declaration order, vhost, and permissions; fix the root cause before retrying.
- **Alternate queue receiving misrouted messages:** the triage, fix, and replay workflow from `unrouted` must track IDs and an audit trail to avoid infinite loops.

Never immediately republish inside `ReturnsCallback` in unbounded recursion. Keep callbacks short and controlled, delegating retries to an independent worker.

### 10.4. When Should an HTTP Caller Receive a Synchronous Error?

If an API returns `202 Accepted` immediately after writing to the outbox, the proper contract is that **the request was accepted and durably persisted for asynchronous dispatch**; it does not promise that the message is already in RabbitMQ or processed by a consumer.

If the API must prove the broker received and routed the message before returning success, it can await the confirm future (with a bounded timeout). Even with confirm + no return, however, consumer processing is still not proven. Document the API contract clearly so one "success" status is not overloaded across multiple steps.

## 11. Observability, Alerting, and Returned Data Security

### 11.1. Recommended Metrics

| Metric / Log | Suggested Labels | Purpose |
| --- | --- | --- |
| `publisher_returns_total` | exchange, replyCode, bounded routing category | Unroutable rate |
| `publisher_confirms_total` | exchange, ack/nack | Broker confirmation health |
| `publisher_confirm_latency_seconds` | exchange, outcome | Detects disk/network/replica bottlenecks |
| `publisher_unroutable_total` | exchange, eventType | Alerts on binding/routing bugs |
| `publisher_unknown_total` | exchange, cause | Timeout / network loss incidents |
| `outbox_pending_count` / `outbox_oldest_age` | service, eventType | Detects backlog |
| `unrouted_queue_ready` | queue | Monitors fallback queue if using an Alternate Exchange |

**Do not put `eventId`, arbitrary `routingKey`, UUIDs, or bodies into unbounded-cardinality metric labels.** Put those in structured logs with sampling/redaction; metric labels should only use small, bounded routing categories.

### 11.2. Diagnostic Logs

```text
2026-11-28T14:02:00+07:00 INFO  PUBLISH_ATTEMPT eventId=evt-92
    exchange=shop.events key=order.created mandatory=true
2026-11-28T14:02:00+07:00 WARN  PUBLISH_RETURN eventId=evt-92
    replyCode=312 replyText=NO_ROUTE exchange=shop.events key=order.created
2026-11-28T14:02:00+07:00 INFO  PUBLISH_CONFIRM eventId=evt-92 ack=true
2026-11-28T14:02:00+07:00 ERROR PUBLISH_OUTCOME eventId=evt-92 state=UNROUTABLE
```

This log snippet is illustrative. Under concurrent publishes, logs from the two callbacks may interleave; correlate accurately by **`eventId`/`CorrelationData`**. Never log payloads containing PII, payment data, passwords, or access tokens.

### 11.3. Operational Runbook When Returns Spike

1. Isolate the exchange, event type, routing key category, and onset time of the error.
2. Check RabbitMQ Management: vhost, exchange, bindings, queue existence, permissions, and `RabbitAdmin` state.
3. Inspect recent deployments for changes to routing keys, queue names, versions, or topology.
4. Check whether an Alternate Exchange / fallback queue exists and whether routing policies changed.
5. Preserve the outbox, pause hot retries, fix the binding/producer config, and run controlled batch replays.
6. Reconcile routed/consumed events and check for consumer duplicates.
7. Add an integration test for the failing key/route to prevent regressions.

## 12. Lab Exercise to Verify Outcomes

### 12.1. Environment

- RabbitMQ with AMQP 0-9-1 on `localhost:5672` and Management UI (if used for inspection).
- Spring Boot + compatible `spring-boot-starter-amqp`.
- `application.yml` from Section 4.2 with **correlated confirms, returns, and mandatory** enabled.
- Topology `shop.events`, `shop.orders.created`, binding `orders.created` as in Section 5.
- No AE or wildcard bindings accidentally catching wrong routing keys during the lab.

### 12.2. Three Core Test Cases

| Case | Action | Return? | Confirm? | Conclusion |
| --- | --- | --- | --- | --- |
| T1 — Valid route | Send `orders.created` to `shop.events` | No | Typically `ack=true` | `ROUTED_CONFIRMED`, message in queue (processing not yet asserted) |
| T2 — Misrouted | Send `order.created` to `shop.events` | `312 NO_ROUTE` | May still be `ack=true` | `UNROUTABLE`, do not treat publish as business-complete |
| T3 — Missing exchange | Send to `shop.events.missing` | No typical `NO_ROUTE` return | Failure/channel close; inspect cause | `PUBLISH_FAILURE`, fix exchange/vhost/config |

Do not assume publisher confirms always arrive instantaneously. If no confirm arrives within the test window, inspect network/broker health and record `UNKNOWN` rather than guessing the outcome.

### 12.3. Additional Test Cases

| Case | Change | Expected Observation |
| --- | --- | --- |
| T4 — Mandatory disabled | `template.mandatory=false`, keep returns enabled | Wrong route triggers no `basic.return`; confirm may still ack |
| T5 — Publisher returns disabled | `publisher-returns=false` | No returns callback infrastructure; cannot conclude routed from confirm alone |
| T6 — AE fallback | Declare AE and `unrouted` queue | Message failing primary bindings may land in fallback queue with no return |
| T7 — Consumer offline | Stop listener, queue/binding still exist | No return; message waits in queue |
| T8 — Only one binding of two expected queues | Remove one binding | No return as long as the remaining queue still routes |
| T9 — Network loss before confirm | Disconnect immediately after publish | Timeout/nack/framework failure; outbox keeps `UNKNOWN` state |
| T10 — High rate | Send thousands of messages with unique IDs | Callbacks do not stall; results match the right `CorrelationData` |
| T11 — Queue received then dead-lettered | Consumer reject / TTL expiration | No extra publisher return; check DLQ/metrics separately |
| T12 — Multiple templates | Templates A and B, each with its own callback | No accidental callback overwrite; each template reports its own results |

### 12.4. Passing Criteria

Learners complete the lesson when they can:

- Identify the exact three Spring Boot settings needed for **returns + mandatory + correlated confirms**.
- Deliberately reproduce `NO_ROUTE` and read exchange, routing key, reply code/text, and message ID.
- Explain the scenario of **`ack=true` occurring alongside a returned message**.
- Avoid conflating a **non-existent exchange** with **no matching binding**.
- Combine `CorrelationData.getReturned()` with the confirm future per publish.
- Explain the limits of mandatory: requires only one matching queue, and does not confirm consumer success.
- Describe an outbox, bounded retry, idempotency, and monitoring plan for production.

## 13. Self-Assessment Questions

1. **The exchange exists with no matching binding; `mandatory=false`. What happens?** — The message may be dropped or routed via an AE; no return occurs because of mandatory.
2. **Is enabling `publisher-returns=true` without enabling `mandatory` enough to receive `NO_ROUTE`?** — No.
3. **Does publisher confirm `ack=true` guarantee the message entered a queue?** — No; there can be a `basic.return` because it was unroutable.
4. **How do you classify combined confirm and return results?** — `ack=true` and `getReturned()!=null` means the message is unroutable; `ack=true` and `null` return (under valid configuration) means the broker confirmed the publish with routing.
5. **Will a non-existent exchange return `NO_ROUTE` through `ReturnsCallback`?** — Normally no. The broker closes the channel due to the missing exchange error.
6. **Does `mandatory` check whether a consumer is online?** — No, it only evaluates routing to a queue.
7. **You intend to deliver to two queues, but only one binding exists. Will you get a return?** — No, as long as it still routes to one queue.
8. **What happens if an AE fallback succeeds?** — The message may enter the fallback queue and not be returned.
9. **How do you tie returns/confirms to individual events in a system with concurrent publishers?** — Use `CorrelationData` with unique IDs, message IDs, and centralized handling.
10. **Does a confirm future timeout mean the broker did not store the message?** — No; it is an uncertain state requiring reconciliation and idempotency.
11. **Should the return callback query the DB and recursively republish immediately?** — No; keep it lightweight and delegate to a backoff retry worker.
12. **How do DLX and publisher returns differ?** — DLX handles messages after they entered a queue; returns reflect an exchange failing to route at publish time.

## 14. Key Takeaways

- `publisher-returns=true` enables the infrastructure; `template.mandatory=true` instructs the broker to return **unroutable** messages; `publisher-confirm-type=correlated` provides per-publish confirm outcomes.
- **`ReturnsCallback`** receives `ReturnedMessage` with `replyCode`, `replyText`, `exchange`, `routingKey`, body, and properties.
- **`ack=true` can still accompany a `NO_ROUTE` return**. Inspect `CorrelationData.getReturned()` before treating a publish as broker-confirmed **and routed**.
- A **non-existent exchange** usually triggers a **channel exception**, not a `NO_ROUTE` return.
- `mandatory` requires at least one matching queue; it does not prove every expected queue has a binding, an online consumer, or finished consumer processing.
- Protect data with **an outbox, timeouts, controlled retries, consumer idempotency**, and topology checks whenever returns occur.
- Separate logs/metrics for publishing, routing, consumer ack, and DLQ to investigate failures at the right layer.

## References

- [Spring AMQP — AmqpTemplate / Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): mandatory, ReturnsCallback, CorrelationData, return/confirm ordering.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): CachingConnectionFactory, ConfirmType.CORRELATED, publisherReturns.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.publisher-returns`, `publisher-confirm-type`, and `template.mandatory`.
- [Spring AMQP Samples — Publisher Confirms and Returns](https://github.com/spring-projects/spring-amqp-samples/tree/main/spring-rabbit-confirms-returns): configuration and callback examples.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): mandatory, unroutable messages, Alternate Exchange, and missing exchange errors.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ordering of `basic.return` and publisher `basic.ack`, broker confirms.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): routing, confirmation, and connection-loss handling.
