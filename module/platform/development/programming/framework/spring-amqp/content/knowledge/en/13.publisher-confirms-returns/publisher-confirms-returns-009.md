# Publishing to a Non-Existent Exchange and Channel Closure Errors in Spring AMQP

When an application sends an `order.created` event via `RabbitTemplate`, the publisher needs to know **whether the broker accepted the message, whether the exchange exists, and whether the message was routed into a queue**. These three questions are often lumped together as "publish succeeded", leading to faulty error handling: either the app retries endlessly when the exchange config is missing, or records success even though the message never reached a queue.

In RabbitMQ using **AMQP 0-9-1**, if a client performs `basic.publish` to **an exchange that does not exist in the current virtual host**, RabbitMQ treats it as a **channel-level protocol error**, typically replying with `channel.close` and code **`404 NOT_FOUND`**. This is **not** the "exchange exists but routing key matches no binding" case, which triggers `basic.return` when the publisher enables `mandatory`.

This lesson belongs to the **Confirms and Returns** chapter of Spring AMQP, focusing on channel lifecycle after a `NOT_FOUND` error, observing publisher confirms/returns, `RabbitTemplate` examples, and designing reliable asynchronous handling without confusing topology errors with routing errors.

After this lesson, you can:

- Accurately describe how RabbitMQ reacts when publishing to a non-existent exchange.
- Distinguish **`channel.close`**, **publisher confirm ACK/NACK**, **publisher return**, and **consumer acknowledgement**.
- Explain why `mandatory=true` **does not turn a missing exchange into a returned message**.
- Configure Spring Boot/Spring AMQP to monitor confirms, returns, and channel errors.
- Diagnose root causes: wrong exchange name, wrong vhost, missing declaration, deployment ordering, auto-deleted resources, and permission errors.
- Design responses: verify topology, avoid tight retries, record unknown outcomes, and use outbox/idempotency where needed.

## 1. Path of a Publish

```mermaid
flowchart LR
    PUB["Spring publisher<br/>RabbitTemplate"] -->|"basic.publish<br/>exchange + routingKey"| EX["RabbitMQ exchange"]
    EX -->|"matching binding"| Q["Queue"]
    Q -->|"basic.deliver"| C["Consumer<br/>@RabbitListener"]
    EX -.->|"basic.return<br/>if unroutable + mandatory"| PUB
    EX -.->|"publisher confirm<br/>on publish channel"| PUB
    C -.->|"consumer ACK/NACK"| Q
```

Normally a publisher does not send directly to a queue, but to an **exchange**, supplying a **routing key** and body. The exchange selects queues based on bindings:

```java
rabbitTemplate.convertAndSend(
        "orders.events",     // exchange
        "order.created",     // routing key
        "ORD-1001");        // payload
```

For this operation to be meaningful, exchange `orders.events` must exist in the **exact virtual host**, and if the message is expected in a queue, an appropriate binding to the target queue must exist.

The following situations **differ at the protocol level**:

| Situation | What does RabbitMQ do? | What must the publisher monitor? |
| --- | --- | --- |
| Exchange exists, binding to queue exists | Routes message to matching queue | Confirm publish outcome; handle consumer separately |
| Exchange exists, **no matching queue** | With `mandatory=true`, returns `basic.return`; without another handler, message may be dropped | Return **and** confirm |
| **Exchange does not exist** | Replies `404 NOT_FOUND` and closes the **publishing channel** | Shutdown/channel exception, unresolved confirm state |
| Exchange exists but publisher lacks `write` permission | Broker may reject operation on permissions, typically a channel error | Check permissions on vhost/exchange |
| Resource with same name has mismatched attributes | On declare, broker may return `PRECONDITION_FAILED`, closing the declaring channel | Diagnose declaration conflict; do not confuse with routing error |

**Key point:** `mandatory`/`basic.return` handles **a valid exchange failing to route a message**, not catching "exchange not found".

## 2. What Happens When the Exchange Does Not Exist?

Suppose the publisher calls:

```java
rabbitTemplate.convertAndSend(
        "orders.events.missing",
        "order.created",
        "ORD-1001");
```

The broker has no exchange named `orders.events.missing` in the virtual host selected by the current connection.

```mermaid
sequenceDiagram
    participant APP as Spring application
    participant CH as AMQP publish channel
    participant MQ as RabbitMQ broker
    APP->>CH: basic.publish("orders.events.missing")
    CH->>MQ: Publish frames
    MQ-->>CH: channel.close(404 NOT_FOUND)
    CH-->>APP: Shutdown / channel exception
    APP->>APP: Identify topology error and publish outcome
    Note over APP,MQ: Connection may remain open; this channel is now closed
```

In RabbitMQ AMQP 0-9-1, the protocol response typically reads like:

```text
NOT_FOUND - no exchange 'orders.events.missing' in vhost '/orders'
reply-code=404
class-id=60  (basic)
method-id=40 (publish)
```

This is an **example message**; exact exception class names, log strings, and how exceptions surface to the app depend on RabbitMQ Java Client version, Spring AMQP version, and exact channel-closure timing.

### 2.1. Why Close the Channel Instead of Returning a Java Error Right Away?

`basic.publish` is an **asynchronous** protocol operation: the client writes frames onto the channel, and the broker processes them afterward. The broker does not return a direct synchronous RPC response for every `basic.publish` like HTTP request–response.

Consequently, this can happen:

1. `RabbitTemplate.convertAndSend(...)` finishes writing data and **returns normally**.
2. The broker discovers the exchange does not exist and sends `channel.close(404)`.
3. The channel closes **after** the publish call already returned.
4. Spring/Java client logs channel shutdown; pending publisher confirms may be affected.

In other cases, if the channel closed earlier or the client detects a broken channel while operating, `RabbitTemplate` may throw synchronously. **Never rely solely on `try/catch` around `convertAndSend` to assume every missing-exchange error has been caught.**

### 2.2. Does Closing a Channel Close the Connection Too?

Not necessarily. AMQP separates:

- **Connection:** higher-level physical/logical connection to the broker.
- **Channel:** logical stream over a connection where publish/consume/declare operations run.

When RabbitMQ closes **a channel** due to `NOT_FOUND`, **the connection normally stays open** and other channels can continue working. That closed channel object **cannot be reused**. Spring's `CachingConnectionFactory` may provision a fresh channel for subsequent operations depending on caching/recovery behavior.

However, obtaining a new channel **does not fix the missing exchange**. Without declaring the exchange or fixing the publish target, the next send will hit `404 NOT_FOUND` again.

**Do not confuse with connection errors:** broker restarts, network drops, heartbeat timeouts, or connection-level protocol exceptions have broader scope than closing a single channel.

## 3. Comparing Missing Exchange vs. Unroutable Message

Both often manifest at the business level as "consumer didn't receive it", yet their handling is completely different.

### 3.1. Exchange Exists, Routing Key Does Not Match

Suppose topic exchange `orders.events` exists and queue `orders.created` is bound only with key `order.created`. The publisher sends key `order.cancelled`, matching no bindings:

```java
rabbitTemplate.convertAndSend(
        "orders.events",
        "order.cancelled",
        "ORD-1002");
```

With `mandatory=true` and returns active, the broker sends `basic.return` back to the publisher with details like:

```text
replyCode = 312
replyText = NO_ROUTE
exchange = orders.events
routingKey = order.cancelled
```

The channel can remain completely healthy. When using publisher confirms, the broker can still send a **confirm ACK** for the publish processed by the exchange, even though the message was **returned** for having no route.

### 3.2. Exchange Does Not Exist

If you change the exchange to `orders.events.missing`, RabbitMQ has **no entry point to perform routing**. Therefore:

- It does not execute the `basic.return` `NO_ROUTE` flow as with an existing exchange.
- It returns `NOT_FOUND` and closes the publish channel.
- Asynchronous behavior may leave the caller with an **uncertain** outcome until confirm/shutdown tracking resolves.

### 3.3. Table Distinguishing Four Signals

| Signal | Who emits it? | Proper interpretation |
| --- | --- | --- |
| **`basic.return`** | Broker → publisher | For `mandatory` messages, the exchange exists yet has no route to a queue (under applicable rules) |
| **Publisher confirm ACK** | Broker → publisher, when confirms enabled | Broker confirmed processing the publish per queue/broker semantics; **does not mean consumer finished** |
| **Publisher confirm NACK** | Broker → publisher | Broker could not accept/process a publish under confirm semantics; not synonymous with `404 NOT_FOUND` |
| **`channel.close(404)`** | Broker → client | Operation targeted an exchange that does not exist in the vhost; **channel is closed** |
| **Consumer ACK/NACK** | Consumer → broker | Acknowledges/rejects a delivery on a queue; not direct feedback to the publisher |

When an exchange is missing, publisher confirms may not arrive normally because **the channel was closed**; Spring Rabbit may fail pending confirms or propagate errors to callbacks/futures depending on version and timing. **Do not assume you will always get a confirm NACK or always get `basic.return`**. Handle shutdowns/exceptions as well as confirm timeouts.

## 4. Configuring Spring Boot to Observe Confirms and Returns

For Spring Rabbit / AMQP 0-9-1, an illustrative configuration:

```yaml
# application.yml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/orders}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Meaning:

1. `publisher-confirm-type: correlated` lets Spring track publisher confirms via `CorrelationData`.
2. `publisher-returns: true` enables receiving unroutable returned messages.
3. `template.mandatory: true` requests returning messages when an exchange exists but cannot route to any queue.
4. Vhost `/orders` must exist; exchanges/bindings are created inside **this vhost**.

**Enabling properties is preparation, not complete error handling.** Verify callbacks, futures, logs, and how the application reacts when publish outcomes fail or remain unknown.

Starter or property names may change across Spring Boot generations; before copying into production config, confirm you are using **Spring Rabbit for AMQP 0-9-1** with your actual Boot version.

### 4.1. Tracking Returned Messages

If the application needs to record unroutable messages, register `ReturnsCallback` on `RabbitTemplate`:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PublisherReturnLogging {

    @Bean
    public ApplicationRunner observeReturns(RabbitTemplate rabbitTemplate) {
        return args -> rabbitTemplate.setReturnsCallback(returned -> {
            System.err.printf(
                    "RETURN code=%s text=%s exchange=%s key=%s%n",
                    returned.getReplyCode(),
                    returned.getReplyText(),
                    returned.getExchange(),
                    returned.getRoutingKey());
        });
    }
}
```

The snippet above **only illustrates the return callback**. In real systems, use structured logging, correlation IDs, metrics, and retry/quarantine decisions per business requirements. Never log full bodies if they contain personal or sensitive data.

A `RabbitTemplate` normally holds only **one return callback**; if the framework or app already registered one, do not blindly overwrite it—integrate into a shared dispatcher.

**Note:** This callback is **not the sole place to catch missing-exchange errors**, because the broker closes the channel instead of returning messages via `basic.return` in that case.

## 5. Publisher Example Tracking Outcomes with `CorrelationData`

`CorrelationData` links a publish to confirmation details received by Spring Rabbit. With correlated confirms, outcomes can be tracked explicitly via a future. This example is **synchronous with a timeout** for ease of observation; for high-volume sending, asynchronous callbacks/futures are usually better.

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ConfirmedOrderPublisher {

    private final RabbitTemplate rabbitTemplate;

    public ConfirmedOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String eventId, String exchangeName, String orderId) {
        CorrelationData correlation = new CorrelationData(eventId);

        // May throw AmqpException immediately if channel/connection fails synchronously.
        rabbitTemplate.convertAndSend(
                exchangeName,
                "order.created",
                orderId,
                correlation);

        try {
            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(5, TimeUnit.SECONDS);

            if (!confirm.isAck()) {
                throw new IllegalStateException(
                        "Broker did not confirm event " + eventId
                                + ": " + confirm.getReason());
            }

            // With correlated confirms, returned message may be
            // attached to CorrelationData when a mandatory return occurs.
            if (correlation.getReturned() != null) {
                throw new IllegalStateException(
                        "Unroutable event " + eventId
                                + ": "
                                + correlation.getReturned().getReplyText());
            }

            // Only now is there basis to record publish/routing met
            // these criteria; consumer processing is still not guaranteed.
            System.out.println("Confirmed " + eventId);

        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                    "Interrupted while awaiting confirm for " + eventId, ex);

        } catch (ExecutionException | TimeoutException ex) {
            throw new IllegalStateException(
                    "Publish result unknown for " + eventId, ex);
        }
    }
}
```

How to read this example:

- `convertAndSend(...)` may throw synchronously. When an exception occurs, it signals failure or a condition needing investigation, and **does not automatically prove the broker received zero bytes**.
- `confirm.isAck()==false`: broker/client reported the publish was not confirmed under confirm semantics; handle as failure.
- `correlation.getReturned()!=null`: a **returned message** is linked to this publish. A confirm ACK can accompany a returned message when unroutable.
- `TimeoutException`: outcome unknown within the wait window; **does not prove the message definitely failed**. The app must persist state, trace, and decide on deduplicated retries.
- `get(...)` **blocks the calling thread**. Never drop this blindly into a loop sending thousands of messages without considering timeouts and throughput.

When publishing to a non-existent exchange, the interaction between channel shutdown and the confirm future varies by version and timing. Thus, the code above is **one confirm-tracking layer**, not a substitute for monitoring `channel.close(404)` from the Java client/Spring and broker logs.

### 5.1. Why Not Immediately Retry Every Exception?

Suppose the application sends a message, the broker accepts it, and the connection drops before the confirm reaches the client. The publisher may consider the outcome **unknown** and resend. If the consumer is not idempotent, the message can apply business effects twice.

For `404 NOT_FOUND` specifically, retrying **against the same misnamed exchange** will not fix the root cause either. Fix the topology first, then decide how to replay unconfirmed events.

Use a **stable event ID** across attempts, a **transactional outbox** when coupling DB state with publishing, and **consumer idempotency** to control impact across resends or redeliveries.

## 6. Declaring the Right Topology Before Publishing

One way to reduce missing-exchange errors is to **explicitly manage exchanges, queues, and bindings**, rather than assuming "the other side probably created it".

Spring AMQP configuration example:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.ExchangeBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderTopology {

    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.created";
    public static final String ROUTING_KEY = "order.created";

    @Bean
    public TopicExchange ordersExchange() {
        return ExchangeBuilder.topicExchange(EXCHANGE)
                .durable(true)
                .build();
    }

    @Bean
    public Queue ordersCreatedQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    public Binding ordersCreatedBinding(
            Queue ordersCreatedQueue,
            TopicExchange ordersExchange) {
        return BindingBuilder.bind(ordersCreatedQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }
}
```

`ExchangeBuilder`, `QueueBuilder`, and `BindingBuilder` create **Java objects describing topology**. For them to actually exist in RabbitMQ, a component like `RabbitAdmin` must send declarations to the **right virtual host**, or infrastructure provisioning must pre-create them.

`RabbitTemplate.convertAndSend(...)` **never creates missing exchanges by default**. Never design a "solution" assuming that sending a message will make RabbitMQ auto-create the exchange.

### 6.1. Reasons Topology Can Still Be Missing

Even when source code defines a `TopicExchange` bean, the exchange may still be absent on the broker because:

- Spring `RabbitAdmin` has not run, wasn't enabled for declarations, or points to the wrong connection factory.
- The app connects to vhost `/orders`, whereas the exchange was created in `/`.
- The publisher starts and sends before provisioning finishes.
- A non-durable exchange vanished after a restart, or an `auto-delete` exchange was deleted per binding lifecycle.
- The exchange was created in another environment, not yet deployed in the current one.
- The RabbitMQ user lacks `configure` permission to declare, or `write` permission to publish.
- The exchange name in code has a typo, case mismatch, wrong environment prefix, or misconfigured variable.

**Manage topology as a deployment contract**: use properly configured Spring `RabbitAdmin` or pre-provision with IaC/automation, plus appropriate readiness/health checks. Health checks must not rely on "sending a test message to an unknown exchange" in production because doing so closes the channel if the exchange is missing.

### 6.2. The Default Exchange Is Not an Application-Declared Exchange

RabbitMQ has the **default exchange** with empty name `""`. Queues are automatically bound to the default exchange by queue name. Thus:

```java
// Using the default exchange: routingKey is the queue name
rabbitTemplate.convertAndSend("", "orders.created", "ORD-1001");
```

This is a **different** publish path from `orders.events` with binding `order.created`. Do not redirect all publishes to the default exchange just to dodge `404` errors; doing so breaks event routing contracts and bypasses other subscribers.

## 7. Reproducing and Distinguishing Errors in a Test Environment

Run experiments in an **isolated vhost**; never intentionally publish to wrong exchanges in production. We test two cases:

- **Case A:** exchange exists, but routing key matches no binding.
- **Case B:** exchange does not exist; broker closes the publish channel.

### 7.1. Preparation

1. Create a test vhost, e.g., `/orders`, and a user with appropriate permissions.
2. Declare topic exchange `orders.events`, queue `orders.created`, and binding key `order.created` as in section 6.
3. Enable `publisher-confirm-type: correlated`, `publisher-returns: true`, and `template.mandatory: true`.
4. Attach a return callback or inspect `CorrelationData`, and enable reasonable channel-shutdown logging/metrics.
5. Verify actual exchanges and bindings before running.

With RabbitMQ CLI on an admin-authorized host:

```bash
rabbitmqctl list_exchanges -p /orders name type durable
rabbitmqctl list_queues -p /orders name messages_ready messages_unacknowledged consumers
rabbitmqctl list_bindings -p /orders source_name destination_name routing_key
```

When running `list_exchanges`, `orders.events` must appear inside **`/orders`**; an exchange with the same name in a different vhost does not count.

### 7.2. Case A: Exchange Exists, Message Is Unroutable

```java
confirmedOrderPublisher.publish(
        "evt-unroutable-1",
        "orders.events",   // exists
        "ORD-1002");
```

Note that `publish` in section 5 hardcodes key `order.created`, which **has a binding** in this topology, so to simulate `NO_ROUTE` temporarily switch the publish key in the test to `order.unknown` or remove the binding in the test vhost.

When the exchange exists, no binding matches, and `mandatory=true`:

- Spring may receive a `ReturnedMessage` with `312 NO_ROUTE`.
- Publisher confirm can still ACK because the broker processed the publish.
- The channel **is not closed merely because a message is unroutable**.
- The application must record a routing error separately and never treat confirm ACK as proof the message is in a queue.

### 7.3. Case B: Publishing to a Non-Existent Exchange

Use a deliberately undeclared exchange name:

```java
confirmedOrderPublisher.publish(
        "evt-missing-exchange-1",
        "orders.events.missing",
        "ORD-1003");
```

Expected observations:

- Broker sends `channel.close` with `404 NOT_FOUND`.
- Java client/Spring records channel shutdown/exception.
- No `NO_ROUTE` `basic.return` occurs just because the exchange is missing.
- The confirm future may fail, complete with an error state, or receive no outcome within the timeout depending on version and timing.
- The connection may stay alive; later requests can borrow a fresh channel. While the exchange remains missing, retries will keep failing.

**Do not write unit/integration tests asserting one exact Java exception subtype** for this asynchronous failure. Assert **the broker `404` event, that the publish fails acceptance checks, and that the system records and handles it appropriately**.

### 7.4. Comparison Table of Expectations

| Condition | Case A: unroutable | Case B: missing exchange |
| --- | --- | --- |
| Exchange actually exists | Yes | No |
| Matching binding exists | No | Not applicable |
| `mandatory=true` | Useful to receive return | Does not fix missing exchange |
| `basic.return` / `NO_ROUTE` | May be received | **Not the feedback mechanism** |
| `channel.close(404)` | Not caused solely by routing miss | **Yes** |
| Publisher confirm ACK | Can occur even if returned | Must not assume success |
| Root fix | Add/fix binding or key | Create the exchange / fix exchange name or vhost |

## 8. Error Handling in a Reliable Send Pipeline

Production apps must classify errors before retrying. Not every failure calls for "retry as fast as possible".

```mermaid
flowchart TD
    P["Publisher emits event with eventId"] --> W["RabbitTemplate publish + CorrelationData"]
    W --> R{"Observed outcome"}
    R -->|"Confirm ACK, no return"| OK["Record broker accepted/routed per criteria"]
    R -->|"basic.return / NO_ROUTE"| ROUTE["Routing error: check binding/routing key"]
    R -->|"channel.close 404"| MISSING["Topology error: exchange/vhost missing"]
    R -->|"NACK / timeout / connection loss"| UNKNOWN["Error or uncertain state"]
    ROUTE --> FIX["Fix config, verify topology"]
    MISSING --> FIX
    UNKNOWN --> REC["Persist event, inspect, and retry safely"]
    FIX --> REC
    REC --> IDEM["Keep eventId stable<br/>idempotent consumer"]
```

### 8.1. Error Classification and Actions

| Category | Example | Recommended action |
| --- | --- | --- |
| **Topology/configuration** | `404 NOT_FOUND` when publishing to missing exchange | Alert, verify vhost/exchange, halt tight retries; replay only after fixing |
| **No route** | `basic.return` with `312 NO_ROUTE` | Inspect bindings, routing key, and expected subscribers; fix topology then replay as appropriate |
| **Permissions** | `403 ACCESS_REFUSED` on publish/declare | Adjust permissions properly; do not retry infinitely |
| **Transient/infrastructure** | Network drop, broker unavailable, resource alarm | Retry with backoff, max attempts, and operational alerts |
| **Uncertain publish outcome** | Connection lost awaiting confirm | Track event ID/outbox; tolerate duplicate deliveries on resend |
| **Consumer error** | Listener received message but failed processing | Handle ACK/NACK, queue retry/DLX; do not confuse with publisher confirms |

### 8.2. Transactional Outbox Closes the DB → RabbitMQ Gap

Suppose an order service creates an order:

1. DB transaction persists the order successfully.
2. Service attempts to publish `order.created`, but the exchange is missing.
3. Publish fails with `404`; without a persisted event record to replay, the user has an order while Notification never receives the event.

A **transactional outbox** stores the event record in the same DB transaction. An outbox worker:

- sends the message with a **stable event ID**;
- monitors confirms and returns;
- on `404`, marks a configuration failure and waits for remediation—**never deletes the outbox record**;
- marks publish complete only when defined acceptance criteria pass;
- can replay once exchanges/bindings are fixed, while consumers enforce **idempotency** to tolerate duplicate sends.

An outbox does not turn RabbitMQ and the database into a distributed transaction. It provides durable state to recover publishes alongside confirmations and deduplication.

### 8.3. One Exception Is Not Enough to Conclude the Broker Never Saw the Message

When encountering channel errors or timeouts, consider where in the pipeline they occurred:

- **Specific `404` for a missing exchange:** that publish could not be routed through a non-existent exchange.
- **Confirm timeout or connection drop:** it may not have been sent, the broker may have accepted it, or the confirm was lost. Never assume definite failure.
- **Confirm ACK with returned message:** broker processed the publish, yet the app had no route to a queue.
- **Consumer processed successfully but ACK was lost:** broker may redeliver; consumer idempotency is required.

Choose handling based on **error type**, not merely whether `convertAndSend(...)` threw an exception.

## 9. Observability and Investigation in RabbitMQ / Spring

To diagnose `NOT_FOUND` incidents, capture concise, meaningful fields:

| Field | Why needed |
| --- | --- |
| Exchange, routing key, vhost | Separate wrong target address from unmatched binding |
| Event ID / `CorrelationData` ID | Correlate publish, confirm, return, retries, and outbox |
| Protocol error code (`404`, `403`, `406`, ...) | Classify topology, permission, and declaration conflicts |
| Channel ID, connection ID | Scope shutdown impact; avoid assuming the whole broker died |
| Confirm ACK/NACK/timeout | Track broker publish acceptance |
| Return reply code/text | Know whether a mandatory message routed |
| Publisher retry count, queue depth, DLQ count | Detect error loops and downstream impact |

Useful tools:

- **Spring application logs:** exceptions, confirms, returns, correlation IDs, and exchange/vhost names.
- **RabbitMQ Management UI:** exchanges/bindings/queues in the right vhost, connections/channels, user permissions, publish/return rates.
- **RabbitMQ CLI:** `list_exchanges`, `list_bindings`, `list_permissions`, and `list_connections` in authorized environments.
- **Metrics/alerts:** `NOT_FOUND` error counts, confirm NACK rate, returned messages, pending outbox count, backlog, and publish latency.

Do not turn on debug logging of full payloads in production just to investigate `404` errors; that risks exposing sensitive data and overloading the system.

### 9.1. Common Issues

| Symptom | Likely cause | How to check |
| --- | --- | --- |
| `NOT_FOUND - no exchange` | Wrong exchange name or undeclared in vhost | Run `rabbitmqctl list_exchanges -p ...` and inspect config |
| Exchange visible in UI yet publisher gets `404` | UI is viewing another vhost or app uses another connection | Compare publisher vhost with UI vhost |
| Works after restart, failed with `404` initially | Race between topology declaration and publisher startup | Enforce startup/readiness ordering; don't publish pre-provisioning |
| Intermittent `404` | Temporary/`auto-delete` exchange or topology changes during deploy | Check durability/`auto-delete` flags and change history |
| `ReturnsCallback` never fires | Failure is missing exchange, or mandatory/returns disabled | Separate `404` from `NO_ROUTE`; check publisher config |
| Confirm ACKed yet consumer gets nothing | Publish was returned, or consumer/queue backlog issue | Check returns, bindings, queue metrics, consumer ACK |
| Channel closed while connection stays open | Broker closed channel on protocol error | Check shutdown reason; don't label this a connection loss |
| Code retries and repeatedly closes channels | Exchange still missing; publisher doesn't handle config error | Stop tight retries, fix topology, replay from outbox |
| `PRECONDITION_FAILED` creating exchange | Redeclaring same name with different type/durability | Plan migration; don't blindly delete queues/exchanges holding data |
| `ACCESS_REFUSED` | User lacks configure/write/read permissions | Verify permissions by resource name and vhost; avoid over-granting |

## 10. Pre-Deployment Checklist

- [ ] Verify every exchange used by publishers **exists in the right vhost** with exact name and type.
- [ ] Verify queues/bindings/routing keys for all critical event flows.
- [ ] Clarify topology ownership: Spring `RabbitAdmin` or infrastructure automation.
- [ ] Prevent startup races: publishers only accept traffic once exchanges/bindings are ready.
- [ ] Enable and **handle** correlated publisher confirms, publisher returns, and `mandatory` when business rules require.
- [ ] Distinguish `basic.return` (unroutable) from `channel.close(404)` (missing exchange).
- [ ] Never assume `convertAndSend` returning normally means broker receipt or consumer completion.
- [ ] Monitor channel shutdowns, reply codes/text, event IDs, and pending confirm state.
- [ ] On `404`, prioritize **fixing topology** rather than infinite retries against a missing exchange.
- [ ] On timeout/disconnect, mark outcome **uncertain** and retry with backoff and idempotency.
- [ ] If events must follow DB transactions, evaluate a transactional outbox.
- [ ] Verify publisher confirm/return separately from consumer ACK, retries, and DLX.
- [ ] Rehearse Case A (unroutable) and Case B (missing exchange) in a test vhost before release.

**Key Takeaway:** When a publisher sends to a **non-existent** exchange, RabbitMQ returns **`404 NOT_FOUND` and closes the channel**, rather than treating it like an unmatched routing key. `mandatory` and publisher returns surface **unroutable messages on a valid exchange**; publisher confirms report broker-level publish handling, not consumer completion. Build reliable Spring AMQP flows by **declaring topology properly, watching channel shutdowns, handling confirms and returns, keeping event IDs stable, and pairing appropriate retry/outbox/idempotency strategies**.

### References

- [RabbitMQ — Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels)
- [RabbitMQ — Unroutable Message Handling](https://www.rabbitmq.com/docs/publishers)
- [Spring AMQP — Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html#publisher-confirms-returns)
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — RabbitAdmin and Broker Configuration](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
