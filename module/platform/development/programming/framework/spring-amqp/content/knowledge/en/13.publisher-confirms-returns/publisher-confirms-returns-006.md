# Publisher Returns, mandatory, and ReturnsCallback

When an application sends a message using `RabbitTemplate`, calling `convertAndSend(...)` without throwing an exception **is not enough to assert that the message reached a queue**. For instance, exchange `orders.events` exists, the publisher sends routing key `order.unknown`, yet the exchange only has a binding for `order.created`. RabbitMQ can process the publish while **routing the message to zero queues**. If the application does not monitor this case, the message can be dropped without any clear signal to the publisher.

To detect **unroutable messages**, RabbitMQ supports the `mandatory` flag on `basic.publish` and the `basic.return` response. In Spring AMQP, `RabbitTemplate.ReturnsCallback` gives the application details of the returned message: exchange, routing key, reply code, reason text, and message content. These mechanisms have a distinct role from **publisher confirms** or **consumer acknowledgements**.

This lesson belongs to the **Confirms and Returns** chapter of the **SPRING_AMQP** module. We will configure `RabbitTemplate`, declare an exchange/queue/binding, test publishing with valid and invalid routing keys, handle `ReturnsCallback`, combine with publisher confirms, and design remediation flows so asynchronous tasks can reliably detect and handle routing failures.

## 1. What Problem Do Publisher Returns Solve?

In AMQP 0-9-1, the publisher **sends to an exchange**; the broker uses the exchange type and bindings to select queues. Possible outcomes include:

| Situation | Routing outcome | Does a publisher return occur? |
|---|---|---|
| Exchange exists, routing key matches at least one binding to a queue | Message is routed to queue(s) | **No**, because the message was routed |
| Exchange exists, no matching queue found, `mandatory=true` | Message has no destination queue | **Yes**, RabbitMQ normally sends `basic.return` if there is no fallback route |
| Exchange exists, no matching queue found, `mandatory=false` | Message has no destination queue | **No**; the message may be dropped by the broker |
| Queue exists and binding matches, but currently has no consumer | Message still enters the queue | **No**; returns do not report an absent consumer |
| Exchange does not exist | Publish violates topology; channel may close with `NOT_FOUND` | **No**, not via the normal return flow |
| Exchange has an alternate exchange configured | Message may route via the alternate exchange | Topology-dependent; do not infer routing solely from return presence/absence |

**Publisher return answers the question:** "Was the message **returned by the broker because it could not be routed to a queue** under the rules of this publish?" It does **not** answer "did the consumer succeed?" nor does it report every system failure.

```mermaid
flowchart TB
    P["Publisher: RabbitTemplate"] -->|"basic.publish(exchange, routingKey, mandatory)"| E{"Exchange exists?"}
    E -->|"No"| N["Channel error / NOT_FOUND"]
    E -->|"Yes"| R{"Route to queue exists?"}
    R -->|"Yes"| Q["Queue receives message"]
    R -->|"No"| M{"mandatory=true<br/>and no fallback route?"}
    M -->|"Yes"| RET["basic.return<br/>Spring ReturnsCallback"]
    M -->|"No"| DROP["May be dropped or<br/>handled via alternate exchange"]
    Q --> C["Consumer receives and ACKs/NACKs"]
```

With a `direct` exchange, the routing key must **match the binding key exactly**. With `topic`, the broker matches patterns using `*` and `#`. With `fanout`, the routing key typically does not affect routing. Therefore, return behavior depends directly on **exchange type and bindings**, not just a publisher flag.

## 2. The `mandatory` Flag Belongs to the Publish, Not the Queue

At the protocol level, `basic.publish` takes a `mandatory` parameter:

```text
basic.publish(
    exchange = "orders.events",
    routingKey = "order.unknown",
    mandatory = true,
    message = ...
)
```

When `mandatory=true`, the publisher asks RabbitMQ to **return unroutable messages** rather than silently dropping them in normal operation. The broker sends `basic.return` containing error info and the original message back to the publisher channel; Spring forwards that response to `ReturnsCallback`.

When `mandatory=false`, the broker need not send `basic.return` for an unroutable message. `RabbitTemplate.convertAndSend(...)` can return normally and a publisher confirm ACK can still arrive, even though zero queues received the message.

Important limitations:

- `mandatory` is a property of the **publisher / publish call**, not a property of a queue, exchange, or binding.
- This flag **does not tell the broker to wait for a consumer**. If a queue receives the message while consumers are offline or failing, publisher return is not triggered for that reason.
- This flag **does not enable publisher confirms**, route messages to a dead-letter queue, or create a retry policy.
- If the application uses an **alternate exchange** to handle unmatched messages, RabbitMQ can send the message to the fallback route; `mandatory` should not be relied on as the sole check for messages missing their intended queues.
- Spring must be configured to **receive publisher returns**. Setting `mandatory` without the matching factory setting/callback will not produce an observable error-handling flow in the application.

### 2.1. Required Spring Boot Configuration

For Spring Boot with RabbitMQ AMQP 0-9-1, the standard configuration is:

```yaml
# application.yml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest

    publisher-returns: true
    template:
      mandatory: true

    # Optional addition when also tracking publisher confirms:
    publisher-confirm-type: correlated
```

Meaning of each setting:

| Property | Effect |
|---|---|
| `spring.rabbitmq.publisher-returns=true` | Configures the connection factory so RabbitMQ publish returns can be dispatched to Spring. |
| `spring.rabbitmq.template.mandatory=true` | Sets the `mandatory` flag on the Spring Boot-configured `RabbitTemplate`. |
| `spring.rabbitmq.publisher-confirm-type=correlated` | Enables publisher confirms with `CorrelationData` per publish. **Not strictly required for returns**, though very helpful for reliability. |

This example targets local RabbitMQ. The `guest` account is typically restricted to loopback connections in default RabbitMQ configuration. In real environments, use appropriate accounts/permissions, TLS where needed, and externalized credentials.

If you **manually instantiate `RabbitTemplate`** with `new RabbitTemplate(connectionFactory)`, call `setMandatory(true)` on that template or apply equivalent customization; do not assume `spring.rabbitmq.template.mandatory` automatically applies to manually declared template beans.

## 3. Declaring a Topology to Test Unroutable Failures

We declare a direct exchange `orders.events`, queue `orders.created.q`, and binding key `order.created`:

```java
package com.example.orders.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ReturnsDemoTopology {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.created.q";
    public static final String ROUTING_KEY = "order.created";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersQueue() {
        return new Queue(QUEUE, true);
    }

    @Bean
    Binding ordersBinding(Queue ordersQueue, DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }
}
```

When `RabbitAdmin` is configured and connected to the broker, Spring AMQP can declare these topology beans. Ensuring the exchange exists before testing returns is critical: **publishing with an unmatched routing key to an existing exchange** demonstrates `NO_ROUTE`; publishing to a non-existent exchange is a different error class.

```mermaid
flowchart LR
    P["Publisher"] -->|"order.created"| E["Direct exchange<br/>orders.events"]
    E -->|"Binding key = order.created"| Q["Queue<br/>orders.created.q"]
    P2["Publisher"] -->|"order.unknown"| E
    E -.->|"No matching binding"| R["basic.return if mandatory=true"]
```

Note: if the broker **already has another binding** or an alternate exchange on `orders.events`, `order.unknown` may still be routed. For hands-on practice, use a dedicated test vhost or exchange name and inspect actual bindings before drawing conclusions.

## 4. Registering `RabbitTemplate.ReturnsCallback`

`RabbitTemplate.ReturnsCallback` is a publisher-side callback invoked by Spring when the broker returns a message. It receives a `ReturnedMessage` exposing:

| Method on `ReturnedMessage` | Data |
|---|---|
| `getMessage()` | `Message` containing body and `MessageProperties`, useful for retrieving the sent business `eventId`. |
| `getReplyCode()` | Broker reply code; common error is `NO_ROUTE`. |
| `getReplyText()` | Reason text, typically `NO_ROUTE` when unroutable. |
| `getExchange()` | Exchange of the returned publish. |
| `getRoutingKey()` | Routing key of the returned publish. |

In modern Spring AMQP, `ReturnsCallback` replaces the legacy `ReturnCallback` API. The following example uses the current callback.

```java
package com.example.orders.messaging;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class PublisherCallbacksConfig {
    private static final Logger log =
            LoggerFactory.getLogger(PublisherCallbacksConfig.class);

    @Bean
    RabbitTemplate rabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);

        // With a custom RabbitTemplate, explicitly set mandatory here.
        template.setMandatory(true);

        // Broker returned message because no queue matched.
        template.setReturnsCallback(returned -> {
            var props = returned.getMessage().getMessageProperties();
            String eventId = props.getMessageId();

            log.warn(
                "Unroutable eventId={}, exchange={}, routingKey={}, " +
                "replyCode={}, replyText={}",
                eventId,
                returned.getExchange(),
                returned.getRoutingKey(),
                returned.getReplyCode(),
                returned.getReplyText());

            // Production system: persist error state / hand off to error flow.
            // Avoid long blocking work or unbounded recursive republishing here.
        });

        template.setConfirmCallback((correlation, ack, reason) -> {
            String eventId =
                    correlation == null ? "unknown" : correlation.getId();

            if (!ack) {
                log.error(
                    "Publish NACK, eventId={}, reason={}", eventId, reason);
            } else {
                log.info("Broker confirmed publish, eventId={}", eventId);
            }
        });

        return template;
    }
}
```

This pattern uses **Spring's connection factory**, with Boot's `publisher-returns=true` and `publisher-confirm-type=correlated` settings from section 2 applied to the Boot-managed connection factory. Because the `RabbitTemplate` bean is created manually here, we configure `mandatory` and callbacks directly. If a template is already created/configured elsewhere, register callbacks on **the template actually used by your publisher**.

**Do not define multiple `RabbitTemplate` beans with the same name** when combining standalone examples. One template has one `ReturnsCallback`, so if multiple business domains need return notifications, centralize the callback and dispatch by `eventId`/event type instead of having components overwrite each other's callbacks.

### 4.1. When Is the Callback Invoked?

A sample sequence when sending with `mandatory=true`:

```mermaid
sequenceDiagram
    participant P as Publisher RabbitTemplate
    participant B as RabbitMQ exchange
    participant Q as Queue
    P->>B: basic.publish(orders.events, order.unknown, mandatory=true)
    B->>B: Look up bindings matching routing key
    Note over B,Q: No matching queue
    B-->>P: basic.return(NO_ROUTE, message)
    P->>P: ReturnsCallback(ReturnedMessage)
    opt Publisher confirms enabled
        B-->>P: basic.ack for publish
        P->>P: ConfirmCallback(ack=true)
    end
```

In the protocol model, the broker can send **return followed by confirm ACK for the same publish**. `Return` indicates the message was not routed; confirm ACK indicates the broker **processed the publish**, without contradicting the return.

When multiple messages are published concurrently, callbacks run asynchronously. Never guess "the next log line must belong to the send immediately before it" from `convertAndSend` call order. Use correlation IDs to track each event's status.

## 5. Sending Valid and Invalid Routing Keys to Observe Returns

The publisher example below uses **a stable event ID** per event. It sets that ID in `messageId` and a custom header so `ReturnsCallback` can recover business context, and also creates `CorrelationData` to correlate publisher confirms.

```java
package com.example.orders.messaging;

import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class DemoOrderPublisher {
    private final RabbitTemplate template;

    public DemoOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publishRoutable(String eventId) {
        publish(eventId, ReturnsDemoTopology.ROUTING_KEY);
    }

    public void publishUnroutable(String eventId) {
        publish(eventId, "order.unknown");
    }

    private void publish(String eventId, String routingKey) {
        CorrelationData correlation = new CorrelationData(eventId);

        template.convertAndSend(
            ReturnsDemoTopology.EXCHANGE,
            routingKey,
            "order-created:" + eventId,
            message -> {
                message.getMessageProperties().setMessageId(eventId);
                message.getMessageProperties().setHeader("eventId", eventId);
                return message;
            },
            correlation);
    }
}
```

Run sequentially:

```java
publisher.publishRoutable("evt-101");   // routing key order.created
publisher.publishUnroutable("evt-102"); // routing key order.unknown
```

With a topology that **only has binding `order.created`** and no alternate exchange:

| Event | What the broker does | What the publisher observes |
|---|---|---|
| `evt-101` sent with `order.created` | Routes into `orders.created.q` | No return; confirm ACK when broker confirms publish |
| `evt-102` sent with `order.unknown` | No queue matches binding | `ReturnsCallback` receives `evt-102` with `NO_ROUTE`; confirm can still ACK |

Add a consumer to verify the first case:

```java
package com.example.orders.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class DemoOrderConsumer {
    @RabbitListener(queues = ReturnsDemoTopology.QUEUE)
    public void consume(String payload) {
        System.out.println("Consumer received: " + payload);
    }
}
```

If you stop the consumer, `evt-101` still enters the queue and waits; **no publisher return occurs simply because the consumer is offline**. When the consumer restarts and receives the message, consumer acknowledgement belongs to **an independent mechanism** from publisher returns.

### 5.1. Results Must Be Handled Asynchronously

The call:

```java
template.convertAndSend(exchange, routingKey, payload);
```

can return before the publisher receives `basic.return` or a confirm. Therefore, a business API **should not immediately return "guaranteed routed"** merely because the method threw no exception. If a single operation needs a synchronous decision, await `CorrelationData.getFuture()` with a timeout and inspect the correlated returned message; in high-throughput production flows, update send states **asynchronously** with durable storage/reconciliation and retries.

`ReturnsCallback` may execute on a RabbitMQ/Spring callback thread. Do not perform long blocking operations, heavy database queries, or unbounded republishing inside the callback; instead, hand off a status record with ID to an appropriate error-handling component.

## 6. Distinguishing Return, Publisher Confirm, and Consumer Acknowledgement

These three signals are often mistaken for three levels of "ACK" on the same message. In reality, they have **different senders, receivers, and purposes**:

| Signal | Direction | What is confirmed/reported | What is NOT guaranteed |
|---|---|---|---|
| `basic.return` / `ReturnsCallback` | Broker → **publisher** | Message was **returned** by broker because it was unroutable under mandatory/return rules | Does not reflect whether a consumer ran; not emitted for every kind of publish error |
| Publisher `basic.ack` / `ConfirmCallback(ack=true)` | Broker → **publisher** | Broker processed/confirmed a publish | Does not prove a matching queue existed, a consumer received it, or business logic committed |
| Consumer `basic.ack` | **Consumer** → broker | A delivery was acknowledged by the consumer on its receive channel | Does not prove the publisher saw a confirm; does not create an end-to-end transaction |

An important scenario:

```text
Publisher sends order.unknown to orders.events
  → Broker checks bindings, no matching queue
  → Broker sends basic.return(NO_ROUTE) because mandatory=true
  → Broker can still emit publisher confirm ACK
  → Consumer receives no delivery from that publish
```

Therefore, **confirm ACK + return is not contradictory**. It means the broker processed the send per protocol, yet **could not route** the message. The application must record a routing error separately.

Conversely, when a publisher observes no return:

- A queue **may** have received the message and be waiting for a consumer.
- A consumer **may** have picked it up, be processing it, or have ACKed it.
- Returns may not be properly enabled, `mandatory` may be false, or the broker may have an alternate exchange.

Because of these possibilities, **no return does not equal successful business processing**. If business logic needs downstream completion status, consumers must emit outcome events, update a shared status store, or use an appropriate request–reply/outbox architecture.

### 6.1. CorrelationData Helps Pair Returns with Confirms

In Spring AMQP with correlated publisher confirms, `CorrelationData` binds an application ID to the publish. With Spring's correlated returns mechanism, `CorrelationData.getReturned()` provides the `ReturnedMessage` for that publish. When the confirm completes, Spring ensures the corresponding return information is populated before completing the future (for configurations/versions supporting correlated returns).

Example checking after sending with a `CorrelationData`:

```java
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.core.ReturnedMessage;

CorrelationData correlation = new CorrelationData("evt-103");

rabbitTemplate.convertAndSend(
        ReturnsDemoTopology.EXCHANGE,
        "order.unknown",
        "order-created:evt-103",
        correlation);

// Illustrative for tests/CLIs; do not block HTTP requests like this under high load.
CorrelationData.Confirm confirm =
        correlation.getFuture().get(10, TimeUnit.SECONDS);
ReturnedMessage returned = correlation.getReturned();

if (!confirm.isAck()) {
    System.err.println("Broker NACK: " + confirm.getReason());
} else if (returned != null) {
    System.err.println("Broker ACK but unroutable: "
            + returned.getReplyText());
} else {
    System.out.println("Broker ACK; no publisher return observed");
}
```

Real call sites must handle `TimeoutException`, `InterruptedException`, and `ExecutionException` (e.g., declaring `throws Exception` in a demo method). **Waiting past timeout does not prove the broker never received the message**; it only means the publisher received no reliable outcome within the observation window. In asynchronous applications, handle futures/callbacks without blocking threads.

**Do not equate `CorrelationData.getId()` with `MessageProperties.getMessageId()`:** you can intentionally set them to the same `eventId` for reconciliation, but that is an application convention. `CorrelationData` tracks the **publish call** and does not replace consumer delivery IDs.

### 6.2. ReturnsCallback Can Work Without Publisher Confirms

Publisher returns and publisher confirms are **two separate features**. To receive returns, the essentials are `publisher-returns=true`, `mandatory=true`, and `ReturnsCallback`. `publisher-confirm-type=correlated` is added when you also want broker publish ACK/NACK correlated via `CorrelationData`.

Do not disable returns just because confirms are enabled: a confirm ACK can still appear alongside a returned message. Conversely, tracking only returns without confirms leaves you blind to broker NACKs or confirms lost during disconnects.

## 7. Important Edge Cases

### 7.1. Queue Exists but Has No Consumers

Suppose `orders.created.q` is properly bound to `orders.events`, yet all `@RabbitListener`s are stopped. Publishing `order.created` still lets the broker **route the message into the queue**:

```text
exchange = orders.events
routingKey = order.created
queue = orders.created.q (bound, consumer_count = 0)
mandatory = true

Outcome: message enters the queue; no basic.return because a queue accepted it.
```

Publishers must monitor queue depth/ready counts, consumer counts, and processing latency to detect bottlenecks. `ReturnsCallback` is not a consumer health check.

### 7.2. Default Exchange with Queue Name as Routing Key

RabbitMQ provides the default exchange `""`, implicitly bound to every queue by **queue name**. To publish directly to a queue:

```java
rabbitTemplate.convertAndSend(
        "", "orders.created.q", "Message to existing queue");
```

If the publisher passes a queue name **that does not exist** in that vhost, mandatory/returns can detect it:

```java
rabbitTemplate.convertAndSend(
        "", "orders.not-found.q", "Message to missing queue");
```

Do not confuse a queue name with a custom exchange's routing key. On `orders.events` in our example, the routing key is `order.created`, whereas via the default exchange the routing key is `orders.created.q`. Both can reach the same queue via **two different paths**.

### 7.3. How Does an Alternate Exchange Affect Returns?

RabbitMQ supports an **alternate exchange (AE)** to handle messages unroutable on a primary exchange. When the primary exchange has an AE and a message matches no primary binding, the broker forwards it to the AE instead of returning it to the publisher under normal mandatory behavior.

Architecture example:

```mermaid
flowchart LR
    P["Publisher"] --> PE["Primary exchange<br/>orders.events"]
    PE -->|"matching binding"| Q["orders.created.q"]
    PE -->|"no match"| AE["Alternate exchange<br/>orders.unrouted"]
    AE --> U["Monitoring queue<br/>orders.unrouted.q"]
```

**Do not rely solely on publisher return metrics to detect misrouted messages when an AE is configured.** Messages can route via the fallback path without generating the return your app expected. Monitor AE queues/metrics and establish inspection, triage, and remediation workflows. On brokers using alternate exchanges, check the full topology before concluding an event was lost.

### 7.4. Return vs. Dead-Letter

**Publisher returns occur in the publish/routing phase** when a message cannot enter any queue under mandatory rules. **Dead-lettering occurs in the queue processing phase**, when a message already inside a queue is rejected with `requeue=false`, expires via TTL, or hits broker-managed dead-letter rules.

| Publisher return | Dead-letter |
|---|---|
| Broker returns message to publisher via `basic.return`. | Broker moves message from a queue to a dead-letter exchange, potentially into a DLQ. |
| Does not require a queue to have held the message. | Starts from a message already inside a queue meeting dead-letter criteria. |
| Observed in Spring via `ReturnsCallback`. | Consumer/ops monitor DLX, DLQ, headers like `x-death`, and retry policies. |
| Usually caused by mismatched exchange/binding/routing key. | Usually caused by processing failures, TTL, queue limits, or operational policy. |

Do not expect configuring `x-dead-letter-exchange` on a queue to "catch" messages that were never routed into that queue. To catch pre-queue routing failures, use mandatory/returns or an appropriate alternate exchange.

## 8. Designing a Reliable Publish Failure Flow

`ReturnsCallback` delivers a **signal of a routing failure**, yet merely logging inside the callback does not ensure system recovery. In real services, classify publish outcomes and tie them to a stable `eventId`:

| Observed outcome | Recommended interpretation | Suggested action |
|---|---|---|
| Confirm ACK, **return present** | Broker processed publish, but message did not reach the expected queue via normal routing. | Mark `UNROUTABLE`, record exchange/key/reply code, inspect topology; do not treat as business publish success. |
| Confirm ACK, **no return observed** | Broker confirmed publish; no return signal under current config. | Transition to `BROKER_CONFIRMED`; monitor queues/consumers independently. |
| Confirm NACK | Broker declined to confirm publish. | Record reason, decide retry by error type, preserve event ID. |
| Confirm wait expired or connection dropped | Publish state is **unknown**. | Reconcile or retry with bounds; idempotent consumer required since message may have reached broker. |
| `NOT_FOUND` due to missing exchange | Wrong topology or not declared in vhost. | Fix exchange/vhost config, permissions, or startup ordering; do not retry blindly without fixing. |
| Confirm ACK, queue holds message, no consumers | Message was routed; processing has not happened yet. | Monitor queue depth, message age, consumer health, and downstream retry/DLQ. |

**Never blindly auto-retry immediately upon receiving a return.** If the cause is a wrong routing key or missing binding, resending immediately to the same exchange/key simply produces **a flood of identical returns**. Retrying only makes sense once topology is fixed, event state is tracked, and rate/attempt caps are enforced.

### 8.1. Suggested State Machine for an Outbox Event

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> SENT: Call RabbitTemplate
    SENT --> BROKER_CONFIRMED: Confirm ACK, no return observed
    SENT --> UNROUTABLE: basic.return
    SENT --> RETRYABLE_FAILURE: Confirm NACK
    SENT --> UNKNOWN: Timeout / connection loss
    UNROUTABLE --> PENDING: Fix topology and allow retry
    RETRYABLE_FAILURE --> PENDING: Retry per policy
    UNKNOWN --> PENDING: Reconcile / bounded retry
    BROKER_CONFIRMED --> [*]
```

This is a **reference publish-side state model**, not a built-in RabbitMQ transaction. `BROKER_CONFIRMED` still does not prove the consumer committed business state; if downstream completion visibility is required, add consumer outcome events or status tracking.

When DB updates and message publishing must stay consistent, a **transactional outbox** is the standard solution: store the outbox event in the same DB transaction as the business change; a publisher worker emits events, records confirm/return outcomes, and retries or escalates to investigation. Consumers must still be **idempotent** to survive redeliveries after uncertain states.

### 8.2. Recording and Observing the Right Signals

Collect logs/metrics tagged with exchange, routing key, service, environment, and vhost where appropriate:

- Publish count and publisher confirm ACK/NACK counts and timeouts.
- Returned message count by `replyCode`/`replyText`; spikes after deploys often signal broken bindings/topology.
- `eventId`, `messageId`, or correlation ID to tie callbacks back to the source event.
- `ready`/`unacked` message counts, consumer count, redeliveries, and DLQ counts to observe **post-routing** behavior.
- Connection health, publisher blocked/unblocked status, and exchange/queue presence in the right vhost.

Never log full message bodies or all custom headers in production logs: returns carry **the original message** back to the publisher, including sensitive data. In particular, `replyText` may expose broker info, so handle log data per your security policy.

## 9. Troubleshooting: Why Isn't `ReturnsCallback` Firing?

| Symptom | Possible cause | Verification / fix |
|---|---|---|
| Sent bad key, no return received | `mandatory=false` or the template in use does not enable mandatory. | Check the exact `RabbitTemplate` bean and `setMandatory(true)`/`spring.rabbitmq.template.mandatory`. |
| `mandatory=true` yet callback never runs | `publisher-returns` is off on the connection factory, or `ReturnsCallback` wasn't registered on the active template. | Check Spring Boot properties or `CachingConnectionFactory.setPublisherReturns(true)` if configured manually. |
| Callback doesn't run because queue received it | A binding matched; a consumer may simply be stopped. | Inspect bindings and queue `ready`/`unacked` counts in the right vhost. |
| Message went to another queue without return | Another binding, fanout, or alternate exchange routed it. | Inspect full topology, exchange types, and `alternate-exchange` arguments. |
| Publisher threw `NOT_FOUND` | Exchange does not exist; this is a channel error, not normal `NO_ROUTE`. | Declare the right exchange, verify vhost/permissions, check channel errors in logs. |
| Confirm ACK appeared despite return | Publisher confirm confirms broker publish handling. | Classify `ack=true + returned != null` as **unroutable**, not end-to-end success. |
| Return fired but `eventId` is missing | Publisher didn't set `messageId`/business header or converter stripped properties. | Set IDs before publishing, standardize ID contract, inspect message properties in callback. |
| Multiple components set `ReturnsCallback`, only one receives events | Callbacks on the same template overwrote each other, or publishers use different templates. | Register one centralized callback and dispatch by event ID/type. |
| Published to default exchange, queue didn't receive | Routing key isn't the exact **queue name**, or queue isn't in that vhost. | Use `exchange=""` with routing key equal to queue name; check vhost. |
| Retrying right inside `ReturnsCallback` causes endless returns | Topology is still broken, with no backoff or retry limit. | Route errors into a stateful, bounded retry/investigation flow; fix bindings first. |

### 9.1. Inspection Steps in RabbitMQ Management UI

1. Select the exact **virtual host** the app connects to (different vhosts have isolated exchange/queue namespaces).
2. Confirm exchange `orders.events` exists, is of type `direct`, and has no alternate exchange diverting test routing.
3. Verify the binding from `orders.events` to `orders.created.q` has key `order.created`.
4. Verify the publisher passes `exchange="orders.events"` and `routingKey="order.unknown"` when testing `NO_ROUTE`, rather than accidentally calling the two-arg `convertAndSend(routingKey, payload)` overload.
5. Check `ReturnsCallback` logs, read `replyCode/replyText`, and verify the `eventId` of the published message.
6. Republish with the valid routing key `order.created`, check queue ready/deliver counts, and confirm the return **no longer occurs** for that message.

If Management UI shows `ready=0` after sending the valid key, that is **not necessarily an error**: the consumer may have received and ACKed it very quickly. Cross-check listener logs and delivery/ack rates.

## 10. Hands-On Labs

**Lab 1 — Verifying `mandatory`.** Use topology `orders.events` with only binding `order.created`. Send `order.unknown` with `mandatory=false`, then with `mandatory=true` and publisher returns enabled. Compare: the second case triggers `ReturnsCallback`, while confirm ACK can appear in both.

**Lab 2 — Queue with no consumer.** Keep the valid binding `order.created`, stop the listener, and publish. Verify `orders.created.q` increments `ready` **without generating a publisher return**. Restart the listener and watch the consumer receive the message.

**Lab 3 — Default exchange.** Send to `exchange=""` with valid queue name `orders.created.q` as routing key, then with non-existent queue `orders.missing.q`. Observe the difference between successful routing and `NO_ROUTE` return when mandatory is enabled.

**Lab 4 — Combining return and confirm.** Enable `publisher-confirm-type=correlated`, register both `ReturnsCallback` and `ConfirmCallback`. Attach `CorrelationData("evt-301")` to a send with an invalid key, record the returned message and ACK/NACK. Explain why ACK does not contradict return.

**Lab 5 — Distinguishing bad exchange vs. bad routing key.** Publish with a bad key to an existing exchange, then publish to a **non-existent** exchange (on a test broker only). Contrast `NO_ROUTE`/return with the `NOT_FOUND` channel error; do not lump both into one error category.

**Lab 6 — Alternate exchange.** Create a primary exchange with an alternate exchange leading to a monitoring queue. Send a routing key matching no primary binding and check whether the message lands in the monitoring queue. Explain why monitoring returns alone can miss messages diverted to fallback routes.

**Lab 7 — Bounded error handling.** Simulate five consecutive publishes with an invalid key. Do not recursively retry in the callback; store `eventId` with reason `UNROUTABLE`. After fixing the binding, republish using the **same event ID** under a bounded policy while verifying the consumer does not apply business logic twice.

## 11. Self-Assessment Questions

1. **Does `mandatory=true` guarantee a consumer received/processed the message?** No. It asks the broker to return unroutable messages under matching conditions.
2. **Is `ReturnsCallback` invoked when a queue holds a message but has no consumers?** Not merely for missing consumers; once a queue accepts the message, it is not unroutable.
3. **Can publisher confirm ACK and return occur for the same publish?** Yes. The broker processed the publish, yet no matching destination queue existed on that route.
4. **Is enabling `publisher-confirm-type=correlated` alone enough to receive returns?** No. You also need publisher returns enabled, `mandatory`, and a callback/correlated return check.
5. **Is publishing to a non-existent exchange reported to `ReturnsCallback` as `NO_ROUTE`?** Not in the normal flow; the broker closes the channel with a `NOT_FOUND` error.
6. **What can `ReturnedMessage.getMessage()` retrieve?** The body and `MessageProperties`, such as `messageId` or an `eventId` header set by the publisher.
7. **If a primary exchange has an alternate exchange, can you rely solely on `ReturnsCallback` to spot misrouted messages?** No. The broker may route messages to the alternate exchange, so you must monitor topology and fallback queues.
8. **Is `basic.return` the same as dead-lettering?** No. Return notifies the publisher during routing; dead-lettering moves messages from a queue to a DLX when dead-letter conditions trigger.
9. **When connection drops before publisher confirm, is it certain the broker never received the message?** No. The outcome is unknown; retries can create duplicates.
10. **When receiving a return due to a wrong routing key, what should you do before retrying?** Record the event ID/error state, inspect and fix the exchange/binding/routing key, then retry carefully.

**Key Takeaway:** To detect messages that **never reach a queue**, enable `mandatory` on `RabbitTemplate`, enable `publisher-returns` on the connection factory, and register `ReturnsCallback` to receive `ReturnedMessage`. Pair this with **publisher confirms** to know whether the broker ACKed/NACKed the publish, and track **consumer acknowledgements** and business completion separately. These are three distinct responsibility boundaries in a reliable Spring AMQP system.

### References

- Spring AMQP — [Publisher Confirms and Returns in RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html#publisher-confirms-and-returns).
- Spring AMQP — [RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html).
- RabbitMQ — [Publisher Confirms and the mandatory flag](https://www.rabbitmq.com/docs/confirms).
- RabbitMQ — [Exchanges, Bindings, and Alternate Exchanges](https://www.rabbitmq.com/docs/exchanges).
- RabbitMQ — [Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx).
