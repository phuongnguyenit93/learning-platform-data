# Comparing Successful Routing, Unroutable Messages, and Non-Existent Exchanges

In an application integrating RabbitMQ with **Spring AMQP**, calling `RabbitTemplate.convertAndSend(...)` does not by itself prove the message reached the intended queue, nor does it mean `@RabbitListener` processed it successfully. A message may be **routed properly**, published to an exchange **with no matching queue**, or sent to a **non-existent exchange**. These three outcomes have very different mechanisms and failure signals.

This lesson belongs to the **Message Routing** chapter of the **SPRING_AMQP** module. Accurately distinguishing these three publish outcomes is foundational for designing exchanges, queues, bindings, `RabbitTemplate`, `@RabbitListener`, publisher confirms/returns, retries, dead-lettering, transactions, and monitoring in reliable asynchronous systems.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish **publish**, **route**, **enqueue**, **deliver**, **acknowledge**, and **business processing completion**.
- Predict outcomes when an exchange exists with or without a matching binding, and when an exchange does not exist.
- Understand the meaning of `mandatory`, `basic.return`, publisher confirms (`basic.ack`/`basic.nack`), and channel-closing `404 NOT_FOUND` errors.
- Enable and observe publisher confirms/returns in Spring AMQP without misinterpreting an `ack=true` callback.
- Design experiments and diagnostic procedures for routing errors, including alternate exchanges, the default exchange, and dead-lettering.

## 2. The path of a message

~~~mermaid
flowchart LR
    P["Producer<br/>RabbitTemplate"] -->|"basic.publish<br/>exchange + routing key"| E["Exchange"]
    E -->|"Matching binding exists"| Q["Queue"]
    Q -->|"Delivery"| C["Consumer<br/>@RabbitListener"]
    E -->|"No path to queue"| U["Unroutable"]
    P -.->|"Exchange does not exist"| X["Channel error<br/>404 NOT_FOUND"]
~~~

When calling:

~~~java
rabbitTemplate.convertAndSend(
        "orders.events",
        "order.created",
        "{\"orderId\":\"O-1001\"}"
);
~~~

the first two strings have distinct roles:

| Parameter | Example value | What does the broker use it for? |
|---|---|---|
| **Exchange** | `orders.events` | Locate the target exchange inside the active virtual host |
| **Routing key** | `order.created` | Match bindings according to the exchange type |
| **Message body** | JSON containing `orderId` | Data placed into the queue; the broker does not parse JSON to route via direct/topic exchanges |

An exchange must exist before the broker can route through it. Once the exchange exists, routing depends on **exchange type, bindings, and routing key/headers**. If a route matches, the message enters a queue; only afterward does the broker deliver the message to a consumer.

States to separate clearly:

1. **Published:** the producer executed the send operation on the client/connection; how the broker handled it may still be unknown.
2. **Accepted/confirmed:** the publisher received the broker's publish outcome via confirm (if enabled).
3. **Routed/enqueued:** at least one queue was selected as a destination and the broker handled enqueuing according to queue properties.
4. **Delivered:** the broker handed a delivery to a consumer.
5. **Consumer acknowledged:** the consumer/container sent an acknowledgement for that delivery.
6. **Business completed:** actual business logic finished per the application contract, potentially including database commits or external calls.

These steps are **not equivalent**. For instance, a message routed into a queue without an active consumer is still a successful route; a publisher confirm callback with `ack=true` also does not prove business logic ran.

## 3. Comparison table of the three mandatory cases

Assume the broker has no alternate exchange configured on the test exchange and the queue applies no immediate eviction policy. With `mandatory` and publisher confirms properly configured:

| Publish scenario | What does the broker see? | `basic.return` when `mandatory=true` | Publisher confirm | Queue outcome |
|---|---|---|---|---|
| **A. Exchange exists, routing matches** | Exchange finds at least one queue via bindings | Not returned for missing route | Usually `ack` once broker processed publish | Message is routed to matching queue(s) |
| **B. Exchange exists, no route** | Finds no destination queue | `basic.return`, typically code `312 NO_ROUTE` | Can still `ack` because the exchange handled the publish | No queue receives the message via that route |
| **C. Exchange does not exist** | Specified exchange cannot be found | **Not** a `NO_ROUTE` case; no normal return | Do not rely on normal confirms to identify it; channel errors/closes | Message is not routed by that exchange |

Two key variants of **B**:

- **`mandatory=false` (often default when unconfigured):** the broker may drop unroutable messages **without sending `basic.return`**; if publisher confirms are enabled, the publish may still be `ack`ed.
- **`mandatory=true`:** if no matching queue is found in the end, the broker can send `basic.return` back to the publisher. For Spring AMQP to observe returns, enable publisher returns and register the callback or use the corresponding return-handling mechanism.

**Case C is not "unroutable due to a wrong binding."** Publishing to a non-existent exchange is a **channel-level** protocol error; RabbitMQ typically responds with `channel.close` and code `404 NOT_FOUND`. This is not a `basic.return` signal with `312 NO_ROUTE`.

> **Diagnostic rule:** `ack=true` on a publisher confirm does not mean the message reached the target queue. To detect unroutable messages, inspect **publisher returns**; to detect a missing exchange, inspect **channel errors/exceptions/logs** and associated publisher confirm state.

## 4. Case A — Successful routing

Topology definition:

~~~text
Exchange: orders.events
Type:     direct
Queue:    orders.created.q
Binding:  orders.events --[order.created]--> orders.created.q

Publish:
  exchange   = orders.events
  routingKey = order.created
  body       = {"orderId":"O-1001"}
~~~

With a **direct exchange**, binding key `order.created` matches routing key `order.created` verbatim. The exchange can route the message to `orders.created.q`. If multiple queues share the same binding key, the broker can route one copy to **each matching queue**. If a single queue has multiple bindings matching the same message, that queue does not receive duplicate copies of one publish solely from overlapping bindings.

~~~mermaid
flowchart TD
    P["basic.publish<br/>orders.events / order.created"] --> E["Direct exchange<br/>orders.events"]
    E -->|"Binding order.created"| Q1["orders.created.q"]
    E -->|"If another queue also binds<br/>with the same key"| Q2["orders.audit.q"]
~~~

"Successful routing" requires **the exchange having a path to a matching destination queue**, not immediate `@RabbitListener` execution. Possible situations include:

- The listener has not started yet, so the message rests in the queue.
- The listener is busy, prefetch is full, or the consumer has not acknowledged yet.
- The queue enforces TTL, max-length, or overflow policies causing the message to expire or drop later; initial routing was still valid.
- The consumer receives the message and then throws an exception, requeues, or dead-letters it. That is a **delivery processing** issue, not a binding lookup issue.

**Observable signals:** no `basic.return` for `NO_ROUTE`; publisher confirm is usually `ack=true` if the broker accepted the publish. To confirm the exact target, inspect bindings and queues or attach message ID/correlation ID and reconcile against actual receipts.

## 5. Case B — Exchange exists, yet message is unroutable

Suppose the queue only has binding key `order.created`, yet the producer publishes:

~~~java
rabbitTemplate.convertAndSend(
        "orders.events",
        "order.cancelled",
        "{\"orderId\":\"O-1001\"}"
);
~~~

Routing key `order.cancelled` **does not match** the direct exchange binding `order.created`. When no other queue matches and no alternate exchange routes the message, this is an **unroutable** situation.

### 5.1. mandatory=false

With `mandatory=false`, RabbitMQ may discard unroutable messages without returning the payload to the publisher. The producer's `send` finishes with no obvious synchronous exception, and publisher confirm can still report `ack=true`. Thus, a system that checks only exceptions or logs only confirm `ack=true` **can silently lose messages from wrong routing keys**.

### 5.2. mandatory=true

With `mandatory=true` and publisher returns enabled, the broker returns the message via `basic.return`. Typical signal details:

~~~text
Reply code: 312
Reply text: NO_ROUTE
Exchange:   orders.events
Routing key: order.cancelled
Returned body: {"orderId":"O-1001"}
~~~

Code `312 NO_ROUTE` states that the broker found no matching route; it does not mean the exchange is missing. Log the exchange, routing key, message ID/correlation ID, and retry metadata for diagnostics.

With publisher confirms, both `basic.return` and `basic.ack` can arrive for **the same publish**: the broker returns it because it could not route, yet still `ack`s having processed the publish. Hence, **returns and confirms carry two independent meanings**. RabbitMQ emits the return before the corresponding publisher confirm; applications should correlate both results by message/correlation ID rather than relying solely on callback arrival order.

### 5.3. Why not blindly retry with the same routing key?

If a message failed due to a typo like `order.cancelled` or a missing binding, resending with **the exact same exchange and routing key on the same topology** will keep failing. Address the root cause:

1. Verify the exchange, virtual host, and exchange type.
2. Inspect actual binding keys/arguments.
3. Decide whether to fix the routing key, add the proper binding, or divert the message to an incident queue.
4. Retry only after confirming routing conditions changed or under a bounded retry strategy.

**Important:** A **queue's** dead-letter exchange (DLX) does not collect messages that never entered the queue. If a message is dropped at the exchange for lacking a route, it never enters the queue's dead-letter lifecycle.

## 6. Case C — Publishing to a non-existent exchange

Suppose the broker **does not have** exchange `orders.missing` in the connection's virtual host:

~~~java
rabbitTemplate.convertAndSend(
        "orders.missing",
        "order.created",
        "{\"orderId\":\"O-1001\"}"
);
~~~

RabbitMQ cannot run direct/topic/fanout/headers routing because the exchange name **points to no real resource**. In AMQP 0-9-1, publishing to a non-existent exchange triggers a channel-level error, typically carrying a message similar to:

~~~text
reply-code=404
reply-text=NOT_FOUND - no exchange 'orders.missing' in vhost '/'
class-id=60, method-id=40
~~~

`class-id=60, method-id=40` corresponds to AMQP 0-9-1's `basic.publish` operation. Exact wording may vary across RabbitMQ/client versions and actual virtual hosts.

Impact:

- The broker closes the **channel** that caused the error; the underlying TCP connection is not necessarily closed.
- The publish call may raise an exception in the application, or the error may be observed via callbacks/logs because channel closure arrives **asynchronously**. Never assume every `convertAndSend` throws synchronously on that exact line.
- A closed channel can no longer be used; the client/framework can open a fresh channel for subsequent sends, yet channel recovery **does not fix** a wrong exchange name.
- That published message was never routed; do not misinterpret the event as `312 NO_ROUTE`.

If publisher confirms are active, a channel error can affect pending confirms. Handle **failed/uncertain publish states**, channel errors, and controlled resending properly; never treat the absence of a return as proof of success.

### Comparing the two frequently confused codes

| Code | Typical condition | Error scope | Remediation focus |
|---|---|---|---|
| **312 NO_ROUTE** | Exchange exists, message reached zero queues, `mandatory=true` | `basic.return` on publish | Check bindings/routing key and fallback routes |
| **404 NOT_FOUND** | Published to an exchange that does not exist in the virtual host | Protocol error closing the channel | Check exchange declaration, virtual host, startup ordering, and permissions/config |

Code 404 can also appear in other AMQP operations when a resource is missing; always read the **specific operation and logs** before concluding the error came from `basic.publish`.

## 7. Spring AMQP hands-on: declaring a minimal topology

The following example uses **Spring Boot with `spring-boot-starter-amqp`**, a running RabbitMQ broker, and valid connection settings. We create one direct exchange, one durable queue, and one binding to reproduce all three scenarios deliberately.

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RoutingTopology {

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    Queue ordersCreatedQueue() {
        return QueueBuilder.durable("orders.created.q").build();
    }

    @Bean
    Binding ordersCreatedBinding(DirectExchange ordersExchange,
                                 Queue ordersCreatedQueue) {
        return BindingBuilder.bind(ordersCreatedQueue)
                .to(ordersExchange)
                .with("order.created");
    }
}
~~~

A properly configured `RabbitAdmin` can declare these exchange, queue, and binding beans when the app connects to RabbitMQ. Spring Boot normally auto-configures basic setups, though you should verify an `AmqpAdmin` exists with declare permissions on the target virtual host.

For test C to remain valid, do **not** declare `orders.missing` anywhere in the test environment. Names in this example are for practice only; avoid colliding with production resources.

### 7.1. Enabling publisher confirms and publisher returns

For Spring Boot versions supporting the properties below, example config:

~~~properties
spring.rabbitmq.publisher-confirm-type=correlated
spring.rabbitmq.publisher-returns=true
spring.rabbitmq.template.mandatory=true
~~~

- `publisher-confirm-type=correlated`: enables tracking publish confirms via correlation data/callbacks when the connection factory is configured accordingly.
- `publisher-returns=true`: enables receiving messages returned by the broker.
- `template.mandatory=true`: requests returning messages if unrouted to any queue per AMQP rules; essential when testing Case B.

Exact property names and support depend on your **Spring Boot version**. Check the configuration docs for your project's exact release. If you define a custom `ConnectionFactory` or `RabbitTemplate`, make sure the corresponding options are actually applied rather than assuming properties automatically configure custom beans.

### 7.2. Centralized callback configuration on RabbitTemplate

The example below defines a dedicated template with `mandatory=true` and publisher callbacks; the Spring Boot-provided connection factory must have publisher confirms/returns enabled as in Section 7.1.

~~~java
import java.nio.charset.StandardCharsets;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RoutingPublisherConfiguration {

    @Bean
    RabbitTemplate rabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setMandatory(true);

        template.setReturnsCallback(returned -> {
            String body = new String(
                    returned.getMessage().getBody(),
                    StandardCharsets.UTF_8
            );
            System.err.printf(
                    "RETURN code=%d reason=%s exchange=%s key=%s body=%s%n",
                    returned.getReplyCode(),
                    returned.getReplyText(),
                    returned.getExchange(),
                    returned.getRoutingKey(),
                    body
            );
        });

        template.setConfirmCallback((correlationData, ack, cause) -> {
            String id = correlationData == null
                    ? "unknown" : correlationData.getId();
            System.out.printf(
                    "CONFIRM id=%s ack=%s cause=%s%n",
                    id, ack, cause
            );
        });

        return template;
    }
}
~~~

In this example:

- `ReturnsCallback` receives information from `basic.return`. That is the evidence source for unroutable messages when `mandatory=true`.
- `ConfirmCallback` handles publisher confirms; `ack` reflects the broker confirming publish handling under confirm semantics, **not** successful consumer execution or guaranteed queue entry.
- `RabbitTemplate` supports only one primary returns callback and one confirm callback per template; register callbacks centrally where the template is managed so other components do not overwrite them.
- Printing the body to logs is only for visibility in this lab example; real applications should restrict sensitive fields, payload sizes, and attach appropriate IDs.

When declaring your own `RabbitTemplate` bean, you become responsible for custom template settings such as converters, retry templates, and message post-processors if needed. Publisher confirm/return options must still be enabled on the connection factory. Do not declare a second bean for the same purpose without verifying which template the producer actually injects.

### 7.3. Sending three messages with correlation IDs

~~~java
import java.util.UUID;

import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class RoutingPublisher {
    private final RabbitTemplate rabbitTemplate;

    public RoutingPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public String publish(String exchange, String routingKey, String body) {
        String id = UUID.randomUUID().toString();
        CorrelationData correlation = new CorrelationData(id);
        rabbitTemplate.convertAndSend(
                exchange, routingKey, body, correlation
        );
        return id;
    }
}
~~~

Invoke the three tests sequentially in a test environment:

~~~java
// A: Exchange exists, routing matches a queue.
String routedId = publisher.publish(
        "orders.events", "order.created", "OrderCreated:O-1001"
);

// B: Exchange exists, yet no binding matches.
String unroutableId = publisher.publish(
        "orders.events", "order.cancelled", "OrderCancelled:O-1001"
);

// C: Exchange has never been declared.
String missingExchangeId = publisher.publish(
        "orders.missing", "order.created", "OrderCreated:O-1001"
);
~~~

These three calls demonstrate independent scenarios. In practice, call C can throw an exception or emit an asynchronous channel error; do **not** let test C obscure observation of A/B. Run each test separately if needed and inspect corresponding logs/callbacks.

For per-message tracking in real applications, instead of merely printing timestamped logs, use `CorrelationData` and confirm/return futures supported by your Spring AMQP version. Design explicit timeouts, unknown outcome states, and error handling.

## 8. Predicting and verifying results of each test

Assume `orders.events` is a direct exchange with **only** one binding `order.created` to `orders.created.q`, no alternate exchange, and all settings applied:

| Test | ReturnsCallback | ConfirmCallback | Broker/queue |
|---|---|---|---|
| **A. `orders.events` + `order.created`** | No `NO_ROUTE` | Usually `ack=true` | Queue receives message, barring storage/policy rules |
| **B. `orders.events` + `order.cancelled`** | `312 NO_ROUTE` with mandatory | May be `ack=true` | No queue routed by that exchange |
| **C. `orders.missing` + `order.created`** | No normal `312 NO_ROUTE` | Never assume a successful confirm | Logs/exception report `404 NOT_FOUND`; channel closes |

**Reproducing safely:** declare only the topology from Section 7, pause any listener reading `orders.created.q` or use a dedicated test queue; record message counts before and after publishing A. For B, observe the publisher return. For C, inspect client/channel error logs of that publish call. If a listener is running, queue depth may drop to 0 immediately as the consumer picks up messages, so an empty queue is **not sufficient proof** of routing failure.

In the RabbitMQ Management UI, inspect the right virtual host under **Exchanges**, **Queues**, and **Bindings**. From the application side, attach a publisher correlation ID and observable message ID/header to reconcile publish, enqueue, delivery, and business logs.

### When you want to conclude "the consumer processed it"

Publisher callbacks are not enough. You must observe the listener receiving the message, business processing outcomes, and acknowledgements per your configured mode. For systems updating a database, useful evidence is a committed transaction and persisted idempotency key. If a consumer receives and fails, redelivery or DLQ routing can happen after initial routing already succeeded.

## 9. Mandatory, publisher returns, confirms, and consumer ACKs

These are four distinct mechanisms:

| Mechanism | Who emits the signal? | Which question does it answer? | What it cannot prove |
|---|---|---|---|
| **mandatory flag** | Set by producer in publish command | "If unroutable in the end, should the broker return the message?" | That the message routed successfully |
| **basic.return** | Sent by broker to publisher | "Message had no matching queue under mandatory rules" | Missing exchange or consumer failure |
| **Publisher confirm ack/nack** | Sent by broker to publisher on confirm channel | "How did the broker process the publish under confirm semantics?" | That a consumer received and processed business logic |
| **Consumer basic.ack/nack/reject** | Sent by consumer to broker | "Was this delivery handled/acknowledged or does it need further handling?" | That the producer knows the business outcome |

Publisher confirm `nack` typically appears only when the broker cannot handle a publish due to an internal issue. **Never use `nack` as the standard signal for `NO_ROUTE`**; a message returned via `basic.return` can still carry a publisher confirm `ack`.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant E as RabbitMQ Exchange
    participant Q as Queue
    P->>E: basic.publish (mandatory=true)
    alt Route matches
        E->>Q: Enqueue message
        E-->>P: Publisher confirm ack (on successful processing)
    else No route
        E-->>P: basic.return (312 NO_ROUTE)
        E-->>P: Publisher confirm ack may still occur
    else Exchange does not exist
        E-->>P: channel.close (404 NOT_FOUND)
    end
~~~

Callbacks arrive asynchronously, so logs from multiple publishes can interleave. Under high publish volume, identify messages/correlation data accurately so you never confuse message B's return with message A's confirm.

## 10. Variants that affect conclusions

### 10.1. An alternate exchange can rescue a message missing primary bindings

RabbitMQ supports **alternate exchanges (AE)**: if the primary exchange cannot route a message, the broker can forward it to the configured alternate exchange. For example:

~~~text
orders.events (direct)
  binding: order.created -> orders.created.q
  alternate-exchange: unrouted.events

unrouted.events (fanout)
  binding -> orders.unrouted.q
~~~

When publishing `order.cancelled` to `orders.events`, the primary binding misses, yet the alternate exchange can deliver the message to `orders.unrouted.q`. If a queue ends up receiving it, this is **no longer an unrouted-to-any-queue situation**. Depending on the AE path and settings, the publisher may **not** receive a return, even though the message never reached the original business queue.

Therefore, `no basic.return` does not prove a message reached the **intended queue**; it only indicates the broker did not emit a return under the observed configuration. Always check for an alternate exchange if messages disappear from expected queues.

If the alternate exchange also routes to zero queues and the message was published with `mandatory=true`, check policies and the final routing path to understand the return outcome. When an AE is present, never apply a simplified A/B matrix without knowing the full topology.

### 10.2. The default exchange is always present in a virtual host

RabbitMQ provides the empty-named **default exchange** `""`, which is a special direct exchange. Queues normally have an automatic binding to the default exchange equal to the **exact queue name**. For example:

~~~java
rabbitTemplate.convertAndSend(
        "",                    // Default exchange.
        "orders.created.q",    // Routing key = queue name.
        "OrderCreated:O-1001"
);
~~~

If `orders.created.q` exists, the message can route through the default exchange. If the queue name is misspelled or the queue does not exist yet, that is **unroutable through an existing exchange**, not "exchange does not exist." With `mandatory=true`, you can receive `NO_ROUTE`.

### 10.3. Exchange type changes matching rules

| Exchange | Basic routing condition | Common mistake |
|---|---|---|
| **direct** | Routing key equals binding key | Sending `order.created.v2` when binding is only `order.created` |
| **topic** | Binding pattern applies `*` and `#` to routing key | Assuming `order.*` matches `order.eu.created` |
| **fanout** | Delivers to bound queues regardless of routing key | Exchange has no bindings yet assuming the right key will route |
| **headers** | Matches headers per binding arguments, e.g., `x-match` | Setting the right routing key while omitting a required header |

With topic exchanges, `*` matches **exactly one** segment; `#` matches **zero or more** segments. With headers exchanges, header data types and values matter. Do not generalize direct exchange binding rules to all exchange types.

### 10.4. Wrong virtual host looks like "resource not found"

Two virtual hosts can both contain a queue named `orders.created.q` with different exchanges/bindings. If an app connects to vhost `/test` while the topology only exists in `/production`, the broker **cannot find the exchange in the active vhost** and may close the channel with 404. Verify connection URI/virtual host, permissions, and environment before creating extra topology.

### 10.5. Exchange exists, yet topology declaration fails

If an app declares an exchange with the same name but **different type/durability/arguments** from the existing exchange, the broker can respond with `PRECONDITION_FAILED` (typically code `406`) on the declare command. This is a **resource declaration** error, not a per-message `NO_ROUTE` return signal.

An application hitting declaration errors cannot assume publishes went through a new topology. Perform controlled topology migrations.

## 11. Do not confuse unroutable messages with retries and dead-lettering

An example comparing three error layers:

~~~mermaid
flowchart TD
    P["Publish message"] --> EX{"Does exchange exist?"}
    EX -->|No| X["404 NOT_FOUND<br/>channel error"]
    EX -->|Yes| RT{"Target queue exists?"}
    RT -->|No| NR["Unroutable<br/>return if mandatory"]
    RT -->|Yes| Q["Enqueue to queue"]
    Q --> C["Consumer processes"]
    C --> OK{"Processing succeeded?"}
    OK -->|Yes| ACK["Ack delivery"]
    OK -->|No| RETRY["Nack/reject, retry/requeue/DLX<br/>per configuration"]
~~~

**Dead-lettering** normally applies when a message **has already entered a queue** and is subsequently rejected/nacked without requeue, hits TTL expiration, exceeds queue limits, or triggers another supported condition. A publish unroutable due to a missing binding never enters the queue, so the queue's DLX does not pick it up automatically.

If the system needs to handle unroutable publishes, consider:

- **Publisher returns + persisting failed events** to fix routing or resend under control.
- **Alternate exchange** as a routing path for messages unmatched on the primary exchange.
- **Stateful outbox/retry** when end-to-end durability is a business requirement.

If a message already routed yet the consumer failed processing, use bounded retry/requeue/DLX and idempotency. Do not use a producer retry loop to fix failures in a consumer that already received the message, since republishing can introduce extra copies.

## 12. Designing monitoring and responses per scenario

| Observed signal | How to interpret | First action |
|---|---|---|
| Confirm `ack=true`, no return | Broker confirmed publish; does not prove intended queue entry | Inspect topology, queues, and consumers if business logic did not run |
| Return `312 NO_ROUTE` | Broker could not route and returned message per mandatory | Check exchange type, bindings, routing key, AE, and vhost |
| `404 NOT_FOUND` error on publish | Specified exchange does not exist in channel's vhost | Check exchange name, permissions/declaration, startup order, and connection config |
| `406 PRECONDITION_FAILED` on declare | Resource definition conflicts with broker | Compare existing topology and plan migration |
| Messages pile up in queue, consumer idle | Routing likely succeeded, yet delivery/consumer is stalled | Check consumer count, unacked count, listener errors, prefetch |
| DLQ grows | Message entered queue then entered dead-letter stream | Investigate exceptions, reject/nack, TTL, queue policies, retry loops |

Useful fields for logs/metrics:

1. Stable **publishId/messageId or correlationId** to match publishers with listeners.
2. **Exchange, routing key, virtual host, exchange type**, and expected destination resources.
3. **Publisher confirm status**, return code/reason, and channel errors logged separately.
4. **Queue depth, consumer count, unacked count, DLQ depth**, along with application error rates.
5. **Timestamp and topology config version**, especially during rolling deploys across replicas.

Avoid logging full bodies or sensitive headers. Use IDs, schema versions, and minimized metadata for tracing, while safely handling **uncertain** publish outcomes (e.g., losing connection while awaiting a confirm): retries may produce duplicates, so consumers must be idempotent.

## 13. Scenario-based testing lab

Run the following tests on a test RabbitMQ broker where you can inspect topology. To isolate results, execute **one test per run**, use distinct correlation IDs, and capture logs/callbacks.

| Scenario | Setup | Publish | Expected outcome |
|---|---|---|---|
| **A1. Direct route match** | Direct exchange + queue + binding `order.created` | Key `order.created` | Message enters queue; no `NO_ROUTE` return |
| **A2. Multiple queues same key** | Add audit queue with binding `order.created` | Key `order.created` | Each queue receives one routed copy |
| **B1. Unroutable, mandatory=true** | No binding for `order.cancelled` | Key `order.cancelled` | Return `312 NO_ROUTE`; confirm may still ack |
| **B2. Unroutable, mandatory=false** | Keep B1 topology, disable mandatory | Key `order.cancelled` | No mandatory return; confirm may ack |
| **C1. Non-existent exchange** | Confirm `orders.missing` absent in vhost | Exchange `orders.missing` | Channel error `404 NOT_FOUND`, no `312 NO_ROUTE` |
| **D1. Default exchange, queue exists** | Queue `orders.created.q` exists | Empty exchange; key equals queue name | Message enters queue |
| **D2. Alternate exchange** | Attach AE to primary exchange, bind AE to fallback queue | Key unmatched on primary | Message enters fallback queue; no automatic return |

### A/B/C observation procedure

1. Create and verify Section 7 topology in the RabbitMQ Management UI.
2. Pause listeners so messages are not immediately consumed from queues, or use a dedicated test queue.
3. Enable confirms, returns, and mandatory; verify callbacks are attached to the **exact RabbitTemplate** invoked by the producer.
4. Send A; observe the queue receiving the message and the publisher confirm.
5. Send B; observe the `312 NO_ROUTE` return callback and correlate with the confirm using the same correlation ID.
6. Send C separately; observe the exception/log/channel closure, then verify fresh connection/channel recovery if continuing to publish.
7. If outcomes differ from expectations, check alternate exchanges, other bindings, vhost, policies, and running listeners before blaming RabbitMQ.

### Exercise 1 — Confirm ACK yet no message

A producer publishes `order.cancelled` to a direct exchange that only has binding `order.created`. Publisher confirm reports `ack=true`, yet no message appears in the queue. Explain why and propose configuration to detect it.

**Suggested answer:** the broker can ack an unroutable publish. Enable `mandatory=true`, publisher returns, and `ReturnsCallback`/equivalent handling to observe `NO_ROUTE`; fix bindings/routing keys or design an AE.

### Exercise 2 — Distinguishing NO_ROUTE and NOT_FOUND

A publisher sends to `orders.events` with a wrong key and gets `312 NO_ROUTE`; next it sends to `orders.evnts` and gets a `404 NOT_FOUND` channel closure.

**Suggested answer:** in the first case the exchange exists and no route matched; in the second case the exchange name is wrong or missing in that virtual host. Do not try fixing a 404 error by changing binding keys without checking the exchange.

### Exercise 3 — Default exchange

Queue `reports.q` exists, while exchange `reports.direct` does not. Do publishing to `""` with routing key `reports.q` and publishing to `reports.direct` with the same routing key produce the same result?

**Suggested answer:** no. The default exchange exists built-in and normally routes by queue name; `reports.direct` does not exist and causes a channel error when published to.

### Exercise 4 — Why is there no return despite a wrong primary binding?

A direct exchange has a fanout alternate exchange pointing to `orders.unrouted.q`. The producer uses a routing key matching no primary binding yet sees no `NO_ROUTE`.

**Suggested answer:** the alternate exchange likely routed the message to the fallback queue. Inspect the AE queue rather than treating the absence of a return as proof it reached the primary queue.

### Exercise 5 — Separating publish and consume failures

A message entered `orders.created.q`, the listener threw an exception, and the message appeared in the DLQ. Must the producer re-send from scratch?

**Suggested answer:** initial routing already succeeded; this is a delivery processing failure governed by consumer retry/DLX policies. Whether the producer re-sends depends on business requirements and system state, and doing so carelessly can create duplicates.

## 14. Pre-deployment producer checklist

- [ ] Verify exact **exchange name**, exchange type, virtual host, and when resources are declared.
- [ ] Verify actual queues/bindings or headers/alternate exchanges; do not infer solely from code.
- [ ] Enable publisher confirms when proof of broker publish handling is needed.
- [ ] Enable mandatory + publisher returns when detecting unroutable messages is needed.
- [ ] Handle `312 NO_ROUTE` as a routing error, distinct from channel-closing `404 NOT_FOUND` on missing exchanges.
- [ ] Never treat publisher confirm `ack=true` as a consumer ACK or proof of entry into the intended queue.
- [ ] Under concurrent publishing, use correlation data/IDs to link returns, confirms, exceptions, and business state.
- [ ] Design sensible retries; persistent routing errors require fixing topology or routing keys before resending.
- [ ] Distinguish unroutable messages from queue DLX, consumer exceptions, and message expiration.
- [ ] Test A/B/C against RabbitMQ matching target version/configuration; monitor logs, queues, returns, and confirms.

**Takeaway:** **Successful routing** means the exchange found matching queues; **unroutable** means the exchange exists yet has no path to any queue, potentially emitting `basic.return` when `mandatory=true`; **non-existent exchange** triggers a channel error, typically `404 NOT_FOUND`. These three outcomes require separate monitoring and handling mechanisms. Mastering this distinction prevents Spring AMQP systems from silently dropping messages, speeds up topology troubleshooting, and builds verifiable asynchronous workflows.
