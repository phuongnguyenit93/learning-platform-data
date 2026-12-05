# Confirm ACK Received Yet No Consumer Receives the Message

## 1. Symptom: Producer Reports Success, Business State Stays Frozen

A Spring Boot producer sends an event via `RabbitTemplate`:

```java
rabbitTemplate.convertAndSend(
        "orders.events",
        "order.created",
        orderCreatedEvent);
```

The sender's log records:

```text
publisher confirm: ack=true
eventId=evt-1024
exchange=orders.events
routingKey=order.created
```

Yet in the order-processing service there are no `@RabbitListener` logs, and the database has no new row. Someone concludes: **"RabbitMQ ACKed and lost the message."** That conclusion is premature because it confuses **publisher confirm ACK** with **consumer ACK** and with **business completion**.

In RabbitMQ AMQP 0-9-1, at least four independent questions must be answered:

1. **Did the broker accept responsibility for the publish call?** — Check *publisher confirms*.
2. **Did the publish route to at least one target queue?** — Check exchange, bindings, routing key, *mandatory returns*, and alternate exchange.
3. **Did the broker deliver the message to a consumer, or was it queued, expired, dropped, or taken by another consumer?** — Check queue `ready`, `unacked`, consumers, TTL, DLX, and topology.
4. **Did the consumer complete business processing and ACK successfully?** — Check listener lifecycle, conversion, exceptions, transactions, retries, idempotency, and consumer acknowledgement.

**A publisher confirm ACK proves neither that a consumer received the message nor that a message is sitting in a queue.** An unroutable publish can still receive a broker confirm ACK; if `mandatory=false` and there is no matching alternate exchange, the message may be dropped without any return signal to the application.

This lesson belongs to the **Troubleshooting** chapter of the **SPRING_AMQP** module, connecting `RabbitTemplate`, `@RabbitListener`, exchanges/queues/bindings with delivery confirmations, retries, dead-lettering, transactions, and observability to resolve asynchronous processing incidents with evidence.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish **publish call**, **publisher confirm ACK/NACK**, **publisher return**, **queue delivery**, **consumer ACK**, and **DB commit**.
- Use a **diagnostic decision tree** instead of guessing from `ack=true`.
- Inspect exchange type, routing key, bindings, default exchange, vhost, alternate exchange, and queue names.
- Interpret `messages_ready`, `messages_unacknowledged`, `consumers`, delivery/ACK/reject rates, and explain each state.
- Configure Spring AMQP **correlated confirms + publisher returns + mandatory** to separate "broker accepted publish" from "unroutable."
- Diagnose unstarted `@RabbitListener`, wrong broker connection, listener conversion errors before callback, ACK/requeue, competing consumers, and DLQs.
- Design end-to-end tracking with event IDs, idempotency, and unknown publish outcomes.
- Write runbooks and integration tests reproducing confirm-ACK-without-business-completion cases.

## 2. Six Milestones That Must Never Be Equated

```mermaid
sequenceDiagram
    autonumber
    participant P as Spring Publisher
    participant X as RabbitMQ Exchange
    participant Q as Queue orders.created
    participant C as @RabbitListener
    participant DB as Business DB
    P->>X: basic.publish(exchange, routingKey)
    X->>Q: Route via binding (if matched)
    X-->>P: Publisher confirm ACK
    Q->>C: basic.deliver(message)
    C->>DB: Apply transaction
    DB-->>C: Commit OK
    C-->>Q: Consumer basic.ack
    Note over P,Q: Confirm ACK does not replace consumer ACK
```

The diagram shows the **ideal path when routing succeeds**. When no binding matches, the exchange -> queue step and the entire consumer portion **do not happen**, yet publisher confirm can still ACK.

| Signal | Where does it originate? | What does it assert? | What does it **NOT** assert? |
|---|---|---|---|
| `convertAndSend(...)` returns normally | Java client/application | Send call completed per synchronous contract | That broker confirmed, routed, or processed business logic |
| Publisher confirm **ACK** | Broker -> publisher channel | Broker handled the publish under active confirm semantics | Target queue exists, consumer exists, or DB committed |
| Publisher confirm **NACK** | Broker -> publisher channel | Broker did not confirm successful publish handling | Consumer failed; this is a publish-side signal |
| **`basic.return` / publisher return** | Broker -> producer when unroutable and mandatory applies | Broker could not route publish to a queue on the evaluated route | Whether consumers are running or a copy exists elsewhere |
| `basic.deliver` | Queue -> consumer channel | Broker handed a delivery to a consumer | Listener method finished or DB committed |
| Consumer `basic.ack` | Consumer -> broker | Consumer accepted the delivery per ACK contract | That a business event ran once if the app is non-idempotent |
| Business DB commit | Database | Business transaction committed | Consumer ACK reached broker or message will not be redelivered |

**Difference between confirms and consumer ACK:** the two signals may travel over **two different channels**, originate from two different services, and belong to completely different phases of the message lifecycle.

### 2.1. Two Scenarios That Both Yield `confirm.isAck() == true`

**Scenario A — Routed successfully, but no consumer:**

```text
Producer -> orders.events -> orders.created (ready=1)
                                        consumer count=0
Publisher confirm ACK=true
```

The message may be waiting. The message is not lost; the issue is that no consumer is connected or subscribed.

**Scenario B — No matching binding:**

```text
Producer -> orders.events
             routingKey=order.cretaed  [typo]
Exchange finds no matching queue
Publisher confirm ACK=true
No target queue, no consumer delivery
```

With `mandatory=false` and no effective alternate exchange, the broker may drop the message. **Looking only at confirm ACK cannot distinguish A from B**.

### 2.2. What "Broker Took Responsibility" Means Also Depends on Durability

For successfully routed queues, publisher confirm guarantees depend on queue type and RabbitMQ persistence/replication. For instance, persistent messages in durable queues have different confirmation semantics than transient messages or non-durable setups. Still, **no publisher confirm guarantee translates into a guarantee that a consumer committed**.

Additionally, if a producer sends a message right before a network drop and never receives a confirm, the publish outcome may be **unknown**: the broker may have received it while the ACK never reached the client. Never naively treat a timeout as "not sent" and retry with a different business ID.

## 3. Investigation Map Across Each Boundary

```mermaid
flowchart TD
    A["Producer confirm ACK=true<br/>Consumer sees no business result"]
    B{"Was a publisher return<br/>recorded?"}
    C["Unroutable: check<br/>exchange, binding, key, vhost"]
    D{"Does queue in right vhost<br/>have ready > 0?"}
    E{"Is there a consumer<br/>on the right queue?"}
    F["Consumer not subscribed:<br/>startup, auth, queue name, factory"]
    G["Consumer exists but stuck:<br/>prefetch, threads, DB, flow"]
    H{"Unacked > 0?"}
    I["Delivery handed out:<br/>slow handler, ACK/requeue, other consumer"]
    J["Ready=0 & unacked=0:<br/>other queue, TTL/DLX, auto-ack,<br/>other consumers, retention/purge"]
    A --> B
    B -- "Yes" --> C
    B -- "No / unknown" --> D
    D -- "Yes" --> E
    E -- "No" --> F
    E -- "Yes" --> G
    D -- "No" --> H
    H -- "Yes" --> I
    H -- "No" --> J
```

This tree is a **fast investigation guide**, not absolute proof. For example, `ready=0` at one instant does not mean the message was never in the queue; it may have been consumed elsewhere, expired by TTL, or dead-lettered. Always start from a **specific event ID**, exact exchange/queue/vhost, matching time window, and preserve audit trails.

### 3.1. Priority Investigation Rules

1. **Identify one exact publish attempt**: `eventId`, correlation ID, exchange, routing key, vhost, timestamp, payload schema.
2. **Identify which ACK type** appears in logs: publisher confirm, consumer ACK, or just the producer's HTTP response?
3. **Check publisher returns** if mandatory was enabled; if not enabled, you cannot infer routing from the "absence of a return."
4. **Verify the real target queue** via bindings and vhost, not by guessing from the routing key.
5. **Capture a snapshot of queue state and consumer count**, then watch rates over a short window.
6. **Check Spring listener/container logs and DLQ** before changing configuration.
7. **Only attempt resend/requeue** after assessing duplicates and idempotency; never bulk-republish as a first diagnostic step.

## 4. Collecting Evidence on the Publisher Side

A useful publisher log entry includes:

```text
time=2026-11-26T09:00:00Z
eventId=evt-1024
publishAttemptId=evt-1024:attempt-1
exchange=orders.events
routingKey=order.created
vhost=/orders
bodyBytes=248
publisherConfirm=ACK
returned=false
confirmLatencyMs=12
```

Values are **illustrative only**. Never log credentials, raw payment payloads, or PII; use validated/bounded IDs and log correlation as needed.

### 4.1. Why Track `eventId` and `publishAttemptId` Separately?

`eventId` is the **business event** identity, kept unchanged across retries. `publishAttemptId` distinguishes each send attempt, which can receive a different confirm.

```text
eventId=evt-1024
    publishAttemptId=evt-1024:1
    publishAttemptId=evt-1024:2
```

If attempt 1 times out and is retried, both attempts may reach the broker. Consumers need idempotency by **eventId**, whereas producers need correlation by **attempt ID** to match confirms.

### 4.2. Log States That Must Be Kept Distinct

| Log/state | Accurate interpretation |
|---|---|
| `send_called=true` | Java producer initiated template send |
| `send_returned=true` | Synchronous call returned without throwing |
| `confirm=ACK` | Broker confirmed the publish |
| `confirm=NACK` | Broker declined to confirm the publish |
| `return=true` | Message returned as unroutable under mandatory/routing configuration |
| `confirm=TIMEOUT` | Outcome unknown; broker may have received it |
| `consumer_delivery_seen=true` | Delivery observed at consumer, commit not yet proven |
| `business_committed=true` | Side effect committed per contract |
| `consumer_ack_observed=true` | Consumer ACK observed at the appropriate boundary |

Never log `sentSuccessfully=true` merely because `RabbitTemplate.convertAndSend` returned.

## 5. Configuring Publisher Confirms and Returns in Spring Boot

Example for **Spring Boot 3.x / Spring AMQP 3.x** using AMQP 0-9-1 `RabbitTemplate` and `SimpleRabbitListenerContainerFactory`. APIs may remain similar across versions, but verify BOM and compatibility at deployment time.

```yaml
spring:
  rabbitmq:
    addresses: rabbitmq.internal:5672
    virtual-host: /orders
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        auto-startup: true
        prefetch: 10
```

Key flags:

- `publisher-confirm-type: correlated`: enables correlated publisher confirms to track individual publish outcomes via `CorrelationData`.
- `publisher-returns: true`: enables publisher returns so the client receives returned messages.
- `template.mandatory: true`: instructs the broker to **return unroutable messages** instead of silently dropping them where applicable, unless routed by an alternate exchange.
- `virtual-host: /orders`: ensures the producer publishes into the right vhost. Exchanges/queues/bindings are **per-vhost resources**.
- `acknowledge-mode: auto`: applies to the **consumer listener**, not publisher confirms. In Spring AUTO mode, the container ACKs after the listener returns normally; this is not RabbitMQ auto-ack.

Do not confuse `spring.rabbitmq.publisher-returns=true` with `mandatory=true`. **Enabling returns without sending mandatory messages is usually insufficient to detect unroutable publishes.** And `mandatory=true` without a callback/future to observe returns still leaves you blind during investigation.

### 5.1. Publishing with `CorrelationData` and Reading Both ACK and Returned

The example below intentionally sends a **raw Spring Message** to control payload bytes and metadata. `PublishObservation` is simply a classification record for this tutorial; production code should map these states to an outbox and alerting.

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.core.ReturnedMessage;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

record PublishObservation(
        String status, String reason, String attemptId) {}

@Service
public class TracedOrderPublisher {
    private final RabbitTemplate template;

    public TracedOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public PublishObservation send(
            String eventId, String json) throws InterruptedException {

        String attemptId = eventId + ":" + UUID.randomUUID();

        MessageProperties properties = new MessageProperties();
        properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        properties.setContentEncoding(StandardCharsets.UTF_8.name());
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        properties.setMessageId(eventId);
        properties.setHeader("x-event-id", eventId);

        Message message = new Message(
                json.getBytes(StandardCharsets.UTF_8), properties);
        CorrelationData correlation = new CorrelationData(attemptId);

        try {
            // Overload accepting CorrelationData, not plain convertAndSend.
            template.send("orders.events", "order.created",
                    message, correlation);

            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(5, TimeUnit.SECONDS);

            if (!confirm.isAck()) {
                return new PublishObservation(
                        "BROKER_NACK", confirm.getReason(), attemptId);
            }

            ReturnedMessage returned = correlation.getReturned();
            if (returned != null) {
                return new PublishObservation(
                        "UNROUTABLE_RETURNED",
                        returned.getReplyCode() + " "
                                + returned.getReplyText(),
                        attemptId);
            }

            return new PublishObservation(
                    "CONFIRMED_NOT_RETURNED",
                    "Broker confirmed; consumer status unknown",
                    attemptId);
        }
        catch (TimeoutException ex) {
            return new PublishObservation(
                    "UNKNOWN_TIMEOUT",
                    "No confirm within the observation window",
                    attemptId);
        }
        catch (ExecutionException | AmqpException ex) {
            return new PublishObservation(
                    "PUBLISH_ERROR_OR_UNKNOWN",
                    ex.getClass().getSimpleName(),
                    attemptId);
        }
    }
}
```

**Important boundaries of this example:**

- `CONFIRMED_NOT_RETURNED` **must never be named DELIVERED**. It only means confirm ACK arrived and no matching return was observed.
- With Spring AMQP correlated confirms + returns configured properly, returned message details attach to `CorrelationData`; in this mechanism the return is populated before the confirm future completes per the framework contract. Verify ordering if using other versions or custom callbacks.
- No return **does not mean it entered the expected queue**: an alternate exchange may have taken it, a binding may route to a different queue, another consumer may have consumed it, TTL may have expired, etc.
- `BROKER_NACK` and exceptions indicate the producer has no confirmed successful publish; next steps depend on your outbox/retry policy.
- Timeout is **UNKNOWN**, not a guarantee of "message lost"; retrying can create duplicates.
- The code above waits on the future on the caller thread for clarity. For high-throughput production, avoid blocking thousands of request threads; manage pending futures, timeouts/circuit breakers, and publish via an outbox relay.

### 5.2. Counterintuitive Case: `ACK=true` and `RETURNED`

When publishing to an existing exchange with no matching binding, the broker can send `basic.return` (because `mandatory=true`) followed by a publisher confirm ACK. Then:

```text
confirm.isAck() = true
correlation.getReturned() != null
returned.replyCode = 312 (NO_ROUTE in the typical case)
```

**These two signals do not contradict each other.** The broker confirms it handled the publish command while notifying you that no target queue could be routed to. Consumers receive nothing because no delivery ever entered the intended queue.

### 5.3. Do Not Use a Shared `ConfirmCallback` as Per-Message State

`RabbitTemplate` can hold template-level `ConfirmCallback` and `ReturnsCallback`, yet concurrent publishes all pass through those same callbacks. If using callbacks:

- Correlate properly via `CorrelationData`/attempt ID; never store "last ACK" in a global variable.
- Do not set callbacks per request (that can overwrite shared callbacks or collide across components).
- When sharing a template, design a single bean managing callbacks and pending state.
- Prefer per-message future/returned correlation where the API fits.
- If multiple `RabbitTemplate`/`ConnectionFactory` beans exist, verify callbacks are registered on the exact template the service uses.

## 6. Inspecting Actual Exchanges, Queues, and Bindings

Suppose the application expects:

```text
exchange: orders.events (type=direct)
routing key: order.created
queue: orders.created
vhost: /orders
```

Matching topology in Spring AMQP:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderTopology {

    @Bean
    DirectExchange orderEventsExchange() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    Queue orderCreatedQueue() {
        return QueueBuilder.durable("orders.created").build();
    }

    @Bean
    Binding orderCreatedBinding(
            DirectExchange orderEventsExchange,
            Queue orderCreatedQueue) {
        return BindingBuilder.bind(orderCreatedQueue)
                .to(orderEventsExchange)
                .with("order.created");
    }
}
```

Spring Boot can configure `RabbitAdmin` to declare `Declarable` beans when the AMQP connection opens. Still, **never assume** that "having `Queue`/`Binding` beans in code" guarantees the broker actually declared them cleanly:

- `RabbitAdmin` may be disabled or not attached to the connection actually used.
- The app may connect to a different vhost than the one you are viewing in the Management UI.
- Declaration may fail due to permissions or **precondition mismatch** (an existing queue of the same name with different durable/arguments), closing the channel.
- An exchange/queue may have been deleted after startup, or a topology race occurred across deployments.
- When multiple `ConnectionFactory` beans exist, admin and publisher may connect to two different brokers/vhosts.

### 6.1. Reading Exchange Types

| Exchange type | What does routing use? | Common mistake |
|---|---|---|
| **direct** | Routing key must equal binding key | Typo `order.cretaed` instead of `order.created` |
| **topic** | Binding pattern with `*` for one token, `#` for zero or more dot-separated tokens | Assuming `order.*` matches `order.vn.created` |
| **fanout** | Ignores routing key, sends to all bound queues | No queue bound, assuming a right routing key is enough |
| **headers** | Header matching per binding arguments | Confusing body vs headers, wrong data type, missing `x-match` |
| **default exchange** | Empty-named exchange `""` routes by **queue name** | Sending `order.created` when the queue is named `orders.created` |

Topic example:

```text
Exchange: orders.topic
Published key: order.vn.created

Binding "order.*"          -> NO MATCH (only two words)
Binding "order.*.created"  -> MATCH
Binding "order.#"          -> MATCH
Binding "order.vn.*"       -> MATCH
```

**Do not diagnose by looking at the routing key alone.** Inspect the exchange **type** and exact bindings **in the right vhost**.

### 6.2. Default Exchange Is a Special Case

RabbitMQ has a **default exchange** (empty name `""`), to which every queue is automatically bound by **its queue name**. For example:

```java
rabbitTemplate.convertAndSend(
        "", "orders.created", jsonPayload);
```

If queue `orders.created` exists in the right vhost, the message routes directly. However:

```java
rabbitTemplate.convertAndSend(
        "", "order.created", jsonPayload);
```

will not route to `orders.created` just because the two names look similar. With `mandatory=false`, you may still see a publisher confirm ACK.

### 6.3. Nonexistent Exchange Differs from Unmatched Binding

- **Exchange exists, no route:** the broker can process the publish, send a return if mandatory, and confirm the publish.
- **Exchange does not exist:** in AMQP 0-9-1, publishing to a nonexistent exchange is a protocol error that closes the channel. This is **not** ordinary unroutable behavior; exceptions, channel shutdown, and unclear publish outcomes may occur depending on timing/handlers.

Therefore, do not look only for `return`; check channel exceptions such as `NOT_FOUND - no exchange '...'` and producer connections.

### 6.4. Alternate Exchanges Make "No Return" Ambiguous

RabbitMQ supports **alternate exchanges**: when the primary exchange finds no route, the broker can forward the message to a fallback exchange.

```mermaid
flowchart LR
    P["Publisher order.created"]
    E["orders.events"]
    Q1["orders.created"]
    AE["orders.unrouted (alternate exchange)"]
    Q2["orders.unrouted.queue"]
    P --> E
    E -- "Matching binding" --> Q1
    E -- "No primary route match" --> AE --> Q2
```

If the alternate exchange handles the message, `mandatory=true` may **produce no return** because the message found a queue along the alternate path. The producer sees confirm ACK and no return, yet the expected consumer on `orders.created` receives nothing.

**Inspect exchange arguments and alternate exchange bindings**, not just the primary exchange's bindings.

## 7. Right Vhost, Right Broker, Right `ConnectionFactory`

### 7.1. Each Vhost Is a Separate Topology Domain

RabbitMQ can host:

```text
vhost=/
    exchange=orders.events
    queue=orders.created

vhost=/orders
    exchange=orders.events
    queue=orders.created
```

Two exchanges with the same name are **not the same resource**. If the producer uses `/orders` while the consumer uses `/`:

- Publisher may confirm ACK when publishing to the queue in `/orders`.
- Consumer watches the identically named queue in `/` and never receives the event.
- The Management UI easily misleads you if filtered to the wrong vhost.

In Spring Boot:

```yaml
spring:
  rabbitmq:
    addresses: rabbitmq.internal:5672
    virtual-host: /orders
```

When deploying multiple profiles, verify **effective runtime configuration**, not just YAML files in the repository. Environment variables, Secrets, profiles, and Config Server can override settings.

### 7.2. Multiple Independent Brokers/Clusters

If producer and consumer hit different RabbitMQ endpoints:

```text
Publisher -> broker-A.internal:5672 /orders
Consumer  -> broker-B.internal:5672 /orders
```

A publisher confirm ACK on broker A **does not deliver messages to a consumer connected to broker B**. This differs from a RabbitMQ **cluster** where multiple nodes share logical topology. If federation/shovel/bridge connects independent brokers, that is an additional link to monitor separately, not an automatic guarantee of publisher confirms.

Verify:

- Host/port, address lists, and TLS SNI if applicable.
- Virtual host.
- Connection name/client properties in RabbitMQ Management.
- Which Spring `ConnectionFactory` is injected into `RabbitTemplate` vs the listener factory.
- Cluster/environment labels (dev/staging/prod) in logs/metrics.

### 7.3. When Using Multiple `RabbitTemplate` and Listener Factory Beans

`@Qualifier` shows Spring wiring intent, yet you still must verify runtime connections. If an application defines both "orders" and "audit" `RabbitTemplate` beans, it is easy to publish with a template pointing to cluster A while consumers use a factory pointing to cluster B.

Write integration tests for bean wiring, and emit broker/vhost labels (without passwords) in startup logs. Never print full AMQP URIs if they contain credentials.

## 8. Inspecting Queue State on the Broker

### 8.1. RabbitMQ Management UI

In an authorized environment, open RabbitMQ Management UI and:

1. Select the **right vhost**.
2. Go to **Exchanges**, inspect `orders.events`, type, alternate exchange, and bindings to queues.
3. Go to **Queues and Streams**, open `orders.created`.
4. Note `Ready`, `Unacked`, `Total`, consumer count, and publish/deliver/ACK/redeliver rates.
5. Check **Consumers**, bindings, DLX, TTL, and queue arguments/policies.
6. Correlate publish attempt timestamps with rates on the right queue.

Do not click **Get messages** on a production queue just to "take a peek"; getting messages can consume or alter state depending on ACK/requeue options. Use read-only metrics and observations first.

### 8.2. `rabbitmqctl` in Privileged Admin Environments

On a RabbitMQ node or environment with RabbitMQ CLI and appropriate rights:

```bash
# Right vhost. Avoid confusing "/" and "/orders".
rabbitmqctl list_exchanges -p /orders
rabbitmqctl list_bindings -p /orders

# Distinguish ready, unacked, and consumer count.
rabbitmqctl list_queues -p /orders \
  name messages_ready messages_unacknowledged consumers

# View registered consumers in the vhost.
rabbitmqctl list_consumers -p /orders
```

These commands are **read-only diagnostics**, though on large systems listing many objects can be resource-intensive. Prefer filtered Management UI/API views, dashboards, or deployed observability tools; CLI access may be restricted. Never run `purge_queue`, `delete_queue`, or `get messages` while investigating an uncertain publish outcome.

### 8.3. Quick Interpretation Table

| Ready | Unacked | Consumers | Primary hypothesis |
|---:|---:|---:|---|
| `>0` | 0 | 0 | Listener not registered, wrong queue/vhost/connection, or stopped |
| `>0` | 0 | `>0` | Consumers not receiving fast enough; check flow, activity, prefetch, subscription/priority, rates |
| 0 | `>0` | `>0` | Deliveries sent; slow handler, prefetch, stuck ACK, or another consumer holding them |
| 0 | 0 | `>0` | Consumer exists, but message never arrived, already processed, expired, went elsewhere, or dropped |
| 0 | 0 | 0 | May be unrouted, already processed earlier, or listener gone; inspect history and returns |
| `>0` | `>0` | `>0` | Consumers are processing but slower than ingress rate; backlog may be growing |

This is a **snapshot**, not history. Seeing 0 messages in the queue when queried does not reveal where `evt-1024` went. Use rates, consumer logs, DLQ, and event IDs.

### 8.4. Do Not Infer "Queue Received Messages" from Exchange Publish Rate

An exchange can route to **multiple queues**, zero queues, or an alternate exchange. Exchange `publish rate` does not always equal messages entering `orders.created`. When diagnosing, trace:

```text
published on exchange
  -> routed into orders.created
  -> delivered to particular consumer
  -> acknowledged/rejected
  -> committed in business DB
```

With multiple queue subscriptions, one published event can become multiple copies; do not sum queue counts and treat them as unique business events.

## 9. Queue Has Ready Messages Yet No Consumer Subscribes

When `messages_ready > 0` and `consumers=0`, producer routing may **already be working**. First check whether the listener is actually running.

### 9.1. Was `@RabbitListener` Registered by Spring?

```java
import java.nio.charset.StandardCharsets;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {
    private final OrderService service;

    public OrderCreatedListener(OrderService service) {
        this.service = service;
    }

    @RabbitListener(
            id = "ordersCreatedListener",
            queues = "orders.created")
    public void onOrderCreated(Message message) {
        String eventId = message.getMessageProperties().getMessageId();

        String body = new String(
                message.getBody(), StandardCharsets.UTF_8);

        service.applyOnceAndCommit(eventId, body);
    }
}
```

`OrderService` is the application's domain service. For real JSON events, parse via an appropriate converter/mapper, validate schemas, and maintain idempotency. This example takes raw `Message` so diagnostics are not obscured by DTO conversion errors occurring before the method is invoked.

Reasons `@RabbitListener` fails to register:

- Class lies outside **component scan**.
- Missing listener annotation activation (`@EnableRabbit` or matching Spring Boot auto-configuration).
- Bean skipped due to profile/conditional configuration.
- `id`/`queues`/`containerFactory` misconfigured or conflicting.
- Listener factory configured with `autoStartup=false`.
- Application context failed startup, container not running, or intentionally stopped.
- Listener registered against a different vhost/broker.

### 9.2. Inspecting the Container via `RabbitListenerEndpointRegistry`

```java
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Component;

@Component
public class ListenerDiagnostics {
    private final RabbitListenerEndpointRegistry registry;

    public ListenerDiagnostics(RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public String status() {
        MessageListenerContainer container =
                registry.getListenerContainer("ordersCreatedListener");

        if (container == null) {
            return "NOT_REGISTERED";
        }
        return container.isRunning()
                ? "RUNNING_IN_APP"
                : "REGISTERED_BUT_STOPPED";
    }
}
```

If `container == null`: verify annotations, component scan, and context. If `isRunning()==false`: verify lifecycle, `autoStartup`, and exceptions/recovery.

**Even `isRunning()==true` does not prove the broker has an active consumer on the queue**, or that the business handler is progressing; cross-check RabbitMQ Management for channel/consumer tag and exact queue. Network issues or recovery loops can leave a container "running" without receiving deliveries.

In some projects, consumers are defined directly as `SimpleMessageListenerContainer` or `DirectMessageListenerContainer` Spring beans without an `@RabbitListener` endpoint ID. In that case **the registry will not necessarily list every container**, so do not conclude "no listeners exist" from the registry alone.

### 9.3. Checking Queue Name and Container Factory

```java
@RabbitListener(
        id = "ordersCreatedListener",
        queues = "orders.created",
        containerFactory = "ordersListenerFactory")
public void consume(Message message) {
    // business handler
}
```

When multiple factories exist, `ordersListenerFactory` must point to the right `ConnectionFactory` and consumer settings. If `containerFactory` is omitted, Spring normally uses the default `rabbitListenerContainerFactory`, which might point to a different cluster.

Common mistakes: typo `orders.create` vs `orders.created`, hardcoded queue name on producer vs different env var on consumer, vhost mismatch, missing read permission on queue, or app started only with a publisher profile.

### 9.4. Authentication/Authorization Errors Preventing Listener Subscription

Consumers need permission to connect to the vhost and **read** the right queue. A producer's `RabbitTemplate` may have publish rights (write exchange), while the consumer's credentials lack permission to read the queue.

Indicators:

```text
ACCESS_REFUSED ... operation queue.declare/consume ...
NOT_FOUND - no queue 'orders.created' in vhost '/orders'
PRECONDITION_FAILED ... inequivalent arg ...
Connection refused / TLS handshake / authentication failed
```

Do not fix this by granting `.*` permissions to every app. Verify the right vhost, resource patterns, and least-privilege permissions.

## 10. Consumers Exist, Yet Listener Logs Show Nothing

When queue consumer count is `>0`, verify **which exact consumer** is registered. RabbitMQ may be delivering messages to another consumer whose logs you are not watching.

### 10.1. Competing Consumers on One Queue

```text
queue orders.created
  ├── Consumer A: service orders-projection-v1
  ├── Consumer B: service orders-projection-v2
  └── Consumer C: an old debug/cron instance
```

RabbitMQ dispatches **each queued delivery** to a single consumer. It **does not broadcast every message to all competing consumers** on the same queue. If you only watch A's logs, messages may be picked up by B or C.

To give each service its own copy, create a **dedicated queue** per subscriber with matching bindings to the exchange—never share one queue expecting broadcast behavior.

**Checks to run:**

- Inspect consumer tags, channels, connection names, and client properties.
- Check for leftover old pods/replicas; do not overlook debug consumers or scheduled jobs.
- Search `eventId` across **every instance** permitted to subscribe to the queue.
- Check auto-ack/consumer lifecycle in case another app "swallows" messages without processing them.
- Never randomly kill consumers or cancel production subscriptions without an idempotency/recovery plan.

### 10.2. Single Active Consumer

A queue configured with `x-single-active-consumer=true` has only **one active consumer** at a time under that feature. Additional consumers can register but sit in standby.

If you are reading logs of a standby consumer, you will see no deliveries even though Management UI shows total consumers `>1`. Inspect the active consumer, queue arguments, and the active consumer's readiness/capacity.

**Adding more pods will not increase throughput** for a queue constrained by single active consumer; address the bottleneck or use an appropriate sharded architecture.

### 10.3. Consumer Priority and Uneven Distribution

RabbitMQ supports **consumer priority**; higher-priority consumers receive most deliveries whenever ready. If another consumer has higher priority, the instance you watch may receive nothing while everything works strictly per policy.

Inspect deliveries by consumer tag, priority arguments, and readiness rather than concluding "no logs = RabbitMQ didn't send."

## 11. High Unacked: Deliveries Happened Without Business Completion

Scenario:

```text
orders.created:
  ready=0
  unacked=400
  consumers=4
  prefetch=100 per consumer
  business commit rate near 0
```

The broker may have pushed many deliveries onto consumer channels, while listeners are blocked on DB/API calls, starved of executor threads, or failing in business logic. With `prefetch=100`, each consumer holds many unacknowledged messages; adding pods **will not reclaim messages already delivered** to existing pods.

### 11.1. What to Check First?

1. Thread dumps/stack traces: where are handlers blocked?
2. DB pool waits/transaction locks, API latency/timeouts.
3. `prefetch` and actual consumer concurrency.
4. Message size and converter/parsing cost.
5. Counts of callbacks entered, succeeded, failed, retried, and ACKed.
6. Is the consumer channel repeatedly cancelled/`basic.cancel`?
7. With manual ACK, does any branch **forget to call `basicAck`/`basicNack`**?

### 11.2. AUTO Is Not RabbitMQ Auto-Ack

In Spring AMQP:

- **`AcknowledgeMode.AUTO`:** The Spring container sends consumer ACK when the listener completes normally; on error, retry/requeue/recoverer rules apply.
- **`AcknowledgeMode.MANUAL`:** The application manages ACK/NACK itself using the channel and delivery tag.
- **`AcknowledgeMode.NONE`:** RabbitMQ auto-ack; the broker considers the delivery settled immediately under auto-ack semantics, risking data loss if the consumer crashes before committing.

A `void` listener that hands work off to another thread and returns immediately under `AUTO` causes the container to ACK **before the background task completes**, leaving ready=0/unacked=0 while the DB remains un-updated.

**Never boost throughput by enabling NONE when business workflows require reliable processing.**

### 11.3. Forgotten Manual ACK

Counterexample:

```java
@RabbitListener(
        queues = "orders.created",
        ackMode = "MANUAL")
public void unsafe(
        Message message,
        com.rabbitmq.client.Channel channel) throws Exception {

    if (isAlreadyProcessed(message)) {
        return; // BUG: forgot to ACK on the duplicate branch.
    }
    handle(message);
    channel.basicAck(
            message.getMessageProperties().getDeliveryTag(),
            false);
}
```

If the duplicate branch returns without ACKing, `unacked` grows and prefetch capacity gets pinned. Ensure every completion path settles properly—including duplicates and invalid payloads—while never ACKing before DB commit.

Safer duplicate branch example:

```java
if (isAlreadyProcessed(message)) {
    channel.basicAck(
            message.getMessageProperties().getDeliveryTag(),
            false);
    return;
}
```

Still, `isAlreadyProcessed` must rely on durable business data and idempotency; never rely on unsynchronized in-memory state to decide an event was already processed.

## 12. Listener Method Never Runs Because Errors Occur Before Callback

A consumer can receive a delivery yet never enter the `@RabbitListener` method because Spring infrastructure fails **before binding method arguments**.

### 12.1. `MessageConverter` and Payload Contract

Example DTO listener:

```java
@RabbitListener(queues = "orders.created")
public void handle(OrderCreatedEvent event) {
    // Code may never reach here if the converter fails.
}
```

Errors that can happen before the method runs:

- `contentType` unsupported by the active converter.
- Malformed JSON, invalid UTF-8, or incompatible DTO schema.
- Type headers like `__TypeId__` pointing to a missing class or blocked by trusted-type settings.
- Method requires a mandatory header that the message lacks.
- Argument resolver, Bean Validation, or adapter invocation throws an exception.
- Exception is caught by an error handler/retry advice and routed to requeue/DLQ.

Inspect stack traces for `MessageConversionException`, `ListenerExecutionFailedException`, `MethodArgumentNotValidException`, or Jackson exceptions. Exact class names depend on your Spring AMQP / Spring Messaging version.

### 12.2. Testing with Raw `Message` to Isolate

In a test environment, you can temporarily listen with `org.springframework.amqp.core.Message` and log **only safe metadata**:

```java
@RabbitListener(
        id = "diagnosticOrdersListener",
        queues = "orders.created")
public void inspect(Message message) {
    var props = message.getMessageProperties();

    log.info("delivery eventId={} size={}B redelivered={} contentType={}",
            props.getMessageId(),
            message.getBody().length,
            props.isRedelivered(),
            props.getContentType());
}
```

This is an **illustrative snippet**; `log` is an SLF4J logger that must be declared in the class. Never attach a competing diagnostic consumer to a **production queue** just to inspect messages: it may consume/ACK real messages and break business tracking. Swap the listener in a test deployment or run against an isolated queue/broker.

Measuring body/header size **does not prevent DoS on its own**: the client has already buffered bytes before entering the method; if malicious input is suspected, apply broker message size limits, converter restrictions, and quarantine pipelines.

### 12.3. Exceptions and Default Requeue Behavior

In many Spring listener setups, an exception from the callback triggers reject/requeue and redelivery per container/error policy. If the message fails deterministically, continuous requeueing causes an infinite loop with high rates and zero business commits.

Using `AmqpRejectAndDontRequeueException`, the container can reject without requeueing, letting the broker dead-letter the message if a DLX is configured. `defaultRequeueRejected=false` or retry interceptors alter this flow; inspect the **actually running factory**, not just sample configs.

**A permanent JSON failure must never be retried infinitely.** Use bounded retries, a DLQ/error store, and error-coded logging; treat messages in a DLQ as untrusted input.

## 13. Ready=0, Unacked=0, No Return: Where Messages Can Disappear From a Queue

This is the most deceptive state because an currently empty queue has multiple explanations.

### 13.1. Consumed and ACKed by Another Consumer

Another consumer may have processed it successfully, or **ACKed early before committing**. Inspect consumer tags/connections, application logs, and event IDs in the DB. There is no way to determine this from a current queue snapshot alone.

### 13.2. TTL Expired Before Any Consumer Received It

RabbitMQ supports queue-level TTL (`x-message-ttl`/policy) and per-message TTL (`expiration`). Upon expiration, messages can be dropped or forwarded to a DLX if configured.

```text
Publish -> routed to orders.created -> confirm ACK
TTL=1s; consumer is offline
After 2s: message expired -> dead-lettered or dropped
Consumer starts: sees no message
```

A publisher confirm ACK at publish time **does not guarantee the message stays in the queue forever**. Check queue arguments, policies, and per-message expiration, especially when producers set short TTLs while listeners start slowly.

### 13.3. Queue `max-length` / Overflow Policy

Queues with `max-length` or `max-length-bytes` cap backlog size. Depending on queue type and overflow behavior:

- The broker may drop **older messages** from the head of the queue to make room for new ones.
- Or reject publishes when full (on supported queue types).
- Dropped messages can move to a DLX if the queue configures dead-lettering.

Hence a publisher confirm ACK **does not prove** the message still exists after the queue hits overflow. Check queue policies, overflow settings, and dead-letter metrics; avoid assuming confirm ACK eliminates retention/overflow drop risks.

### 13.4. Retry Queue, Delay Queue, or DLQ

A message can leave `orders.created` because a consumer rejected/nacked it, a retry interceptor moved it to a retry queue, TTL in the retry queue routed it back, or it was dead-lettered to `orders.dlq`.

```mermaid
flowchart LR
    E["orders.events"]
    Q["orders.created"]
    C["Order consumer"]
    R["orders.retry"]
    D["orders.dlq"]
    E --> Q --> C
    C -- "temporary failure" --> R
    R -- "TTL / delayed retry" --> Q
    C -- "permanent failure" --> D
```

The diagram shows a **custom application/broker retry architecture**; RabbitMQ does not automatically create retry queues or backoff loops unless explicitly designed.

Check:

- `x-dead-letter-exchange`, `x-dead-letter-routing-key`, and queue policies.
- Broker `x-death`/dead-letter metadata.
- Retry queue and DLQ depths.
- `AmqpRejectAndDontRequeueException`, `RepublishMessageRecoverer`, retry interceptors, and consumer recoverers.
- Metrics for **every queue in the chain**, not only the source queue.

### 13.5. Purge/Delete/Auto-Delete/Exclusive

A queue may have been **purged** by an operational job, deleted, or configured with `auto-delete` / `exclusive` causing an unexpected lifecycle. Recreating the queue with the same name does not restore old messages.

Never run destructive operations to diagnose. Check RabbitMQ audit/management change logs and deployment/configuration history.

### 13.6. Delayed Delivery or Priority

A delayed-message exchange/plugin or scheduled retry workflow can hold a message **before routing it into the target queue** until its scheduled time. Queues with priority messages can starve lower-priority messages while higher-priority ones keep arriving.

Publisher confirm ACK still does not assert immediate delivery to listeners. Inspect delayed/retry topology and active plugins/policies.

## 14. Matrix Comparing Publisher + Broker Outcomes

| Confirm | Returned | Queue ready/unacked | Consumer | Cautious conclusion |
|---|---|---|---|---|
| ACK | Yes | Message need not remain | Any | Publish **unroutable** on the evaluated return path; inspect exchange/key/bindings |
| ACK | No | Ready > 0 | 0 | Backlog waiting; consumer not subscribed or looking in the wrong place |
| ACK | No | Ready > 0 | >0 | Slow consumer, flow control, dispatch, or subscription issue |
| ACK | No | Unacked > 0 | >0 | Delivery handed out; check handler, ACK, and other consumers |
| ACK | No | Ready=0, Unacked=0 | >0 | Possibly processed, moved, expired by TTL, DLQ, or routed elsewhere; must trace |
| ACK | No | Expected queue missing | Any | Check vhost, alternate exchange, route to another queue, queue lifecycle |
| NACK | Yes/No | Any | Any | Publish not confirmed successful by broker; do not infer consumer outcome |
| Timeout | Unknown | Any | Any | Publish outcome **unknown**; must reconcile before retrying |
| ACK | Unknown because mandatory/returns off | Any | Any | **Cannot conclude routed** merely from lack of return |

**Read this table across time:** a queue snapshot taken 10 minutes after publish cannot determine whether a message ever passed through the queue. Record timestamps/metric windows for each source.

## 15. Reproducible Lab Suite in a Test Environment

Experiments use `direct` exchange `orders.events`, queue `orders.created`, and binding `order.created`. Never run against production queues.

### 15.1. Declaring the Lab Topology

```java
@Configuration
class DiagnosticTopology {

    @Bean
    DirectExchange diagnosticExchange() {
        return new DirectExchange(
                "diag.orders.events", true, false);
    }

    @Bean
    Queue diagnosticQueue() {
        return QueueBuilder.durable(
                "diag.orders.created").build();
    }

    @Bean
    Binding diagnosticBinding(
            DirectExchange diagnosticExchange,
            Queue diagnosticQueue) {
        return BindingBuilder.bind(diagnosticQueue)
                .to(diagnosticExchange)
                .with("order.created");
    }
}
```

This snippet is an **example fragment**: import `org.springframework.amqp.core.*` and `org.springframework.context.annotation.*`, and configure Spring AMQP/`RabbitAdmin` for your test environment. The `diag.` prefix isolates test topology.

### 15.2. Test 1 — Valid Binding and No Consumer

1. Stop the diagnostic listener.
2. Send message `eventId=diag-1` to exchange `diag.orders.events` with key `order.created`.
3. Verify publisher confirm ACK and `returned=null`.
4. Verify queue `diag.orders.created` ready count increases.
5. Start the listener; observe delivery, commit, ACK, and ready count dropping.

**Expected:** confirm ACK arrives **before** any consumer exists; it does not require a running listener.

### 15.3. Test 2 — Wrong Routing Key

1. Keep the same exchange/queue/binding as Test 1.
2. Send `order.cretaed` (intentional typo) with `mandatory=true`.
3. Observe publisher confirm ACK **and** returned message with a reason like `NO_ROUTE`.
4. Verify `diag.orders.created` did not receive the message.

**Expected:** distinguishes unroutable from missing consumer. Turning off `mandatory` in the lab shows ACK without a return.

### 15.4. Test 3 — Consumer Receives but Callback Fails

1. Use a DTO listener with a fixed converter/contract.
2. Send malformed JSON payload to the right queue.
3. Observe pre-method exceptions and retry/requeue/DLQ per config.
4. Switch to raw `Message` on a **test queue** to verify the broker actually delivered it.

**Expected:** "no log at the start of the method" does not necessarily mean RabbitMQ failed to deliver.

### 15.5. Test 4 — Two Consumers Competing on One Queue

1. Start two diagnostic listener instances on the same queue.
2. Send 20 messages with distinct event IDs.
3. Inspect logs from both instances.
4. Compare total deliveries against total messages sent.

**Expected:** each delivery goes to one competing consumer, not broadcast to both.

### 15.6. Test 5 — TTL Expires Before Listener Starts

1. Use a **dedicated test queue** with a very short TTL and DLX if you want to observe expired messages.
2. Stop the listener and publish.
3. Wait past the TTL in a controlled way; observe source queue and DLQ.
4. Start the consumer.

**Expected:** publisher ACK does not keep messages indefinitely; expired messages do not reach the source listener.

## 16. Testing Real Publisher Routing Instead of Mocking `RabbitTemplate`

A Mockito unit test:

```java
verify(rabbitTemplate).convertAndSend(
        eq("orders.events"),
        eq("order.created"),
        any(OrderCreatedEvent.class));
```

only proves **code called that overload with the expected arguments**. It knows nothing about which exchanges, bindings, or queues exist on the broker.

To test "confirm ACK yet not received" failures, you need **integration tests against a real RabbitMQ broker**:

- Provision exchange/queue/binding on the test broker.
- Use a **real `RabbitTemplate`** with correlated confirms, returns, and `mandatory` enabled.
- Send a message with an event ID.
- Assert confirm ACK, `returned=null`, and that the message lands in the **expected queue** with no consumer running.
- Send a wrong key; assert confirm ACK can accompany a returned message.
- Start the listener; assert business completion via DB/projection, not just callback logs.
- Test TTL/DLX and converter errors if those are key failure modes.
- Use bounded timeouts / Awaitility instead of fixed `Thread.sleep` to avoid flaky tests.

### 16.1. Understand the Limits of `TestRabbitTemplate`

`TestRabbitTemplate` in `spring-rabbit-test` invokes listeners directly by **queue name** inside the Spring context. It **does not fully simulate real RabbitMQ exchanges/bindings**, nor does it generate broker-accurate publisher confirms/returns.

Thus `TestRabbitTemplate` is useful for testing listener logic **without a broker**, yet **does not** prove a routing mismatch root cause has been fixed.

### 16.2. A Contract Test Should Measure All Three Stages

```text
A. Producer:
  confirmed?  returned?
B. RabbitMQ:
  right queue? ready/unacked? delivery occurred?
C. Business consumer:
  event ID committed? ACK/DLQ? duplicates?
```

Having only A without B and C provides no end-to-end guarantee.

## 17. Observability in Spring Boot and RabbitMQ

### 17.1. Metrics Worth Collecting

| Layer | Metrics |
|---|---|
| Publisher | attempts, synchronous errors, confirm ACK/NACK, returned, timeout, confirm latency |
| Routing | Unroutable/return rate per exchange, alternate-exchange usage where instrumented |
| Queue | ready, unacked, total, publish rate, deliver/get, ACK, reject, redelivery |
| Consumer | Registered/active count, listener starts/stops, handler invocations, errors, processing time |
| Business | Unique event commits, duplicates skipped, DB latency, failed transactions |
| Error path | Retry queue size, delayed messages, DLQ size, oldest poison message age |
| Infrastructure | Connection/channel closes, auth errors, broker memory/disk alarms, quorum availability |

**Never place `eventId` or `orderId` into Micrometer/Prometheus labels**: cardinality will explode. Keep event IDs in structured logs/traces, and restrict metric labels to bounded dimensions like queue, outcome, service, and bounded error class.

### 17.2. Spring AMQP Observation

In Spring AMQP / Spring Boot versions supporting Micrometer Observation, you can enable observation on producer templates and listener containers and connect steps via trace IDs.

Common Spring Boot configuration example:

```yaml
spring:
  rabbitmq:
    template:
      observation-enabled: true
    listener:
      simple:
        observation-enabled: true
```

Exporting metrics requires an appropriate Actuator/Micrometer registry; trace propagation also requires context propagation instrumentation. Do not flip every flag and assume traces automatically cover every hop: publisher confirms, broker routing, and DB transactions are distinct boundaries to instrument and correlate.

### 17.3. End-to-End Log Pattern

```text
producer  eventId=evt-1024 attemptId=... action=PUBLISH_ATTEMPT
producer  eventId=evt-1024 attemptId=... action=CONFIRM_ACK
producer  eventId=evt-1024 attemptId=... action=NO_RETURN_OBSERVED
consumer  eventId=evt-1024 action=DELIVERED queue=orders.created
consumer  eventId=evt-1024 action=BUSINESS_COMMITTED
consumer  eventId=evt-1024 action=LISTENER_RETURNED
```

**Note:** `LISTENER_RETURNED` does not guarantee the broker already recorded the ACK under container AUTO mode; if you must prove ACK, collect broker-side ACK metrics/traces or test at the protocol level as required.

### 17.4. What NOT to Do During an Active Incident

- Do not republish the entire backlog before knowing whether earlier attempts succeeded.
- Do not purge queues to "clear errors."
- Do not enable auto-ack just to drive `unacked` down to 0.
- Do not disable DLQs or set infinite retries so messages "get another chance."
- Do not edit production bindings/routing without recording changes and checking impact on other subscribers.
- Do not enable logging of entire sensitive payloads just because event IDs were missing.
- Do not scale consumers endlessly when the bottleneck is the DB, Single Active Consumer, or poison messages.

## 18. First-15-Minute Incident Runbook

The **15-minute** timeframe here is an initial triage goal, not a guarantee that every incident will be resolved within that exact duration.

### Step 1 — Pin Down the Specific Symptom

Record:

```text
Incident ID:
Event ID:
Publish attempt ID:
Exchange:
Routing key:
Expected queue:
Expected consumer service:
RabbitMQ host/cluster:
Virtual host:
Publish timestamp:
Expected business effect:
```

If an event ID is missing, issue a fresh test event ID in an appropriate test environment. Never inject live production financial events arbitrarily to test.

### Step 2 — Verify Confirm and Return

- `Confirm ACK?` If not, investigate publish connection/queue/publisher outcomes.
- `Return?` If yes, start with exchange/binding/routing.
- `Returns enabled + mandatory true?` If not, missing returns are **not proof** of routing.
- `Confirm timeout?` Mark as UNKNOWN; inspect outbox before resending.

### Step 3 — Reconcile Topology

- Are producer and consumer using the **same vhost/cluster**?
- Does the exchange exist, what type is it, and does it have an alternate exchange?
- Does the binding to the target queue match key/pattern/headers?
- Does the queue exist with matching durability/arguments?
- Did `RabbitAdmin`/declarations hit `PRECONDITION_FAILED` or `NOT_FOUND`?

### Step 4 — Snapshot Queue/Consumer State

```text
ready:
unacked:
consumers:
publish rate:
deliver/get rate:
ack/reject rate:
redelivery rate:
DLQ/retry depths:
```

### Step 5 — Isolate the Consumer Path

- If `consumers=0`: check Spring bean scan, `@EnableRabbit`/Boot config, factories, auth, listener startup.
- If `ready>0` and consumers exist: check dispatch/prefetch/threads/DB bottlenecks.
- If `unacked>0`: inspect active handlers, missing ACKs, stuck transactions, or other consumers holding deliveries.
- If queue is empty: investigate other consumers, TTL/DLX/alternate exchange/purge/overflow.

### Step 6 — Protect Data Integrity During Recovery

- Before retrying, verify whether the event ID was already processed by the DB.
- Preserve publisher/consumer outcome records and queue metrics prior to changes.
- Enforce idempotency by `eventId` and transaction boundaries.
- For DLQ messages, diagnose the root failure and replay in a controlled manner.
- Verify impact on other subscribers before modifying exchanges/bindings.

### Step 7 — Confirm with an End-to-End Test

After fixing, send a **new event ID** through the right queue and consumer to produce a business commit; observers must see consistent confirm/return, queue/consumer metrics, and DB outcomes. Only then drain backlogs and declare the incident resolved.

## 19. Real-World Scenarios and Takeaways

### Case 1 — Typo in Routing Key

**Observed:** `confirm=ACK`, `return=NO_ROUTE`, source queue `ready=0`.

**Cause:** Producer sent `order.cretaed` instead of `order.created` on a direct exchange.

**Fix:** Correct the routing key, add routing contract tests, enable mandatory/returns on the producer, and replay valid events via the outbox.

### Case 2 — Wrong Vhost

**Observed:** Producer ACKs and Management UI shows messages in vhost `/orders`; consumer logs in vhost `/` show no deliveries.

**Cause:** `spring.rabbitmq.virtual-host` overridden differently between the two services.

**Fix:** Align vhost/credentials per environment, add safe startup diagnostics, and run multi-profile integration tests.

### Case 3 — Two Services Competing on One Queue

**Observed:** Queue `ready=0`, `unacked=0`; service A logs nothing; service B logs the events.

**Cause:** Both A and B declare `@RabbitListener(queues="orders.created")`. Each message on a queue is dispatched to **one** consumer.

**Fix:** If every service needs its own copy, create **separate queues** and bindings per subscriber. Do not merely raise log levels on A.

### Case 4 — Consumer DTO Never Invoked Due to Conversion Failure

**Observed:** Queue `redeliver` rises; logs show `MessageConversionException` before `handle(OrderCreatedEvent)` executes.

**Cause:** Publisher sent a content type/payload/schema incompatible with the converter.

**Fix:** Standardize event schema, content type, trusted-type mapping, and converter tests; route poison messages to DLQ after bounded retries instead of looping forever.

### Case 5 — Message Expires via TTL

**Observed:** Confirm ACK before consumer started; queue initially had ready messages, then went empty; DLQ has events or messages dropped per config.

**Cause:** `x-message-ttl` or per-message expiration was shorter than backlog wait time.

**Fix:** Align TTL with SLAs, increase consumer capacity, and monitor oldest pending age; never treat confirms as an eternal storage promise.

### Case 6 — Unacked Rises Without Commits

**Observed:** `ready=0`, `unacked=500`, `consumers=5`; high DB pool waits.

**Cause:** High prefetch with listeners blocked on an overloaded DB; messages were delivered yet unfinished.

**Fix:** Lower prefetch/consumer concurrency to match DB capacity, fix queries/connection pools, enforce bounded timeouts; never scale indefinitely to mask DB contention.

### Case 7 — Alternate Exchange Captures the Message

**Observed:** Confirm ACK, no return; `orders.created` stays empty while `orders.unrouted.queue` grows.

**Cause:** Primary exchange had no matching binding, so the alternate exchange routed messages to the fallback queue.

**Fix:** Fix bindings/routing, add dashboards and alerts for the alternate queue, and replay idempotently.

### Case 8 — Early ACK Before DB Commit

**Observed:** Consumer logs "received", queue is empty, producer has confirm ACK, yet the DB transaction failed after the listener returned.

**Cause:** A `void` listener spawned a background task and returned under container AUTO ACK, or RabbitMQ auto-ack was active.

**Fix:** Switch to transaction-synchronous callbacks, async listener APIs with explicit ACK completion contracts, or safe manual acknowledgement; test crash and idempotency behavior.

## 20. Hands-On Practice Exercises

### Exercise 1 — Separate Publisher Confirm from Consumer ACK

Set up a direct exchange, durable queue, and binding; stop all consumers and send one persistent message with publisher confirms enabled. Verify confirm ACK, `ready=1`, and `consumers=0`.

**Takeaway to explain:** the broker can confirm before any consumer exists.

### Exercise 2 — Enable Mandatory Returns and Intentionally Break a Binding

Publish with an unmatched routing key and inspect `CorrelationData.getFuture()` and `getReturned()`. Toggle `mandatory` on and off in the lab.

**Takeaway:** `ACK=true` can coexist with `returned=NO_ROUTE`; with `mandatory` off, missing returns do not prove routing succeeded.

### Exercise 3 — Default Exchange and Queue Name

Use exchange `""`, sending keys `orders.created` and `order.created` sequentially when only queue `orders.created` exists. Record queue states and returns.

**Takeaway:** the default exchange routes by exact queue name, not a "semantic" routing key.

### Exercise 4 — Topic Patterns

Create a topic exchange, publish key `order.vn.created`, and test bindings `order.*`, `order.*.created`, and `order.#`.

**Takeaway:** explain `*` vs `#`, and confirm ACK without a matching route.

### Exercise 5 — Vhost Mismatch

Provision two vhosts with identically named queues. Point producer to `/orders` and consumer to `/`. Compare Management UI views and fix the configuration.

**Takeaway:** identical resource names across different vhosts are not the same queue.

### Exercise 6 — Competing Consumers

Run two listener instances subscribing to the same queue and send 50 event IDs. Collect logs from **both instances**.

**Takeaway:** a single queue dispatches each delivery to one consumer rather than broadcasting to every instance.

### Exercise 7 — Trigger a Converter Error

Send an intentionally invalid raw JSON payload while the listener expects a DTO. Observe pre-method errors and retry/DLQ policy. Switch to raw `Message` on a **test queue** to inspect the envelope.

**Takeaway:** "no method log" may mean a conversion failure rather than failed broker delivery.

### Exercise 8 — Manual ACK Missing Duplicate Branch

Build a manual listener whose duplicate branch returns before ACKing. Send the same event ID twice and watch `unacked` and prefetch saturation. Fix the branch to ACK safely.

**Takeaway:** distinguish a received delivery from a settled delivery.

### Exercise 9 — TTL and Dead-Lettering

Use a test queue with a short TTL and DLX. Stop the consumer, publish, and monitor the queue and DLQ when TTL expires.

**Takeaway:** confirm ACK does not guarantee the message remains in the queue when a consumer starts later.

### Exercise 10 — Alternate Exchange

Configure an alternate exchange + fallback queue on a direct exchange. Publish a routing key that matches no primary binding.

**Takeaway:** no return occurs, yet the message enters the alternate queue rather than the expected queue.

### Exercise 11 — Track Listener Container State

Using `RabbitListenerEndpointRegistry.getListenerContainer(id)`, toggle `autoStartup`, start/stop the container, and compare broker consumer count with `isRunning()`.

**Takeaway:** a "running" container must still be cross-checked against actual registered consumers.

### Exercise 12 — Publish Timeout Incident

Simulate network delay or broker fault in the lab so the confirm future times out. Before retrying, check the event ID state; retry using the **same business ID** with an idempotent consumer.

**Takeaway:** timeouts must be recorded as **UNKNOWN**, never assumed not to have reached the broker.

### Exercise 13 — Consumer DB Timeout

Simulate a slow downstream DB with high prefetch. Observe `ready`, `unacked`, consumer count, business processing rate, and thread stacks.

**Takeaway:** adding consumers does not necessarily help when the DB is the bottleneck.

### Exercise 14 — Write a Complete Incident Runbook

Pick any scenario above and fill in:

```text
Evidence:
  publish attempt ID
  confirm / return
  exchange, type, key, vhost
  target queue and bindings
  ready / unacked / consumers
  listener status and logs
  error queues / DLQ
  business DB outcome

Root cause:
Fix:
Verification:
Data reconciliation:
Prevention:
```

**Takeaway:** never conclude from `confirm=ACK` alone, and plan post-fix verification via integration tests.

## 21. Self-Check Questions

1. Why does a publisher confirm ACK fail to prove a consumer received the message?
2. How does a publisher return differ from a publisher confirm NACK?
3. Do `confirm ACK=true` and `returned=NO_ROUTE` on the same publish contradict each other?
4. When `mandatory=false`, what can happen to an unroutable message?
5. When can `mandatory=true` still produce no return even though the expected queue received nothing?
6. How do binding matching rules differ between direct exchanges and topic exchanges?
7. With topic binding `order.*`, does routing key `order.vn.created` match?
8. How does the empty-named default exchange interpret the routing key?
9. Why do two vhosts with identically named exchanges/queues not share messages?
10. What root cause does `ready=100`, `unacked=0`, `consumers=0` suggest?
11. Is `ready=0`, `unacked=100`, `consumers=2` enough to conclude messages have been processed?
12. When two services consume from the same queue, do both receive every event?
13. Why might a listener log nothing at the start of its method even though the broker delivered the message?
14. How does Spring's `AcknowledgeMode.AUTO` differ from `AcknowledgeMode.NONE`?
15. If a manual listener returns on a duplicate branch without ACKing, what consequences can follow?
16. How do TTL, max-length, DLX, and alternate exchanges complicate investigating an empty queue?
17. Should a producer confirm timeout be treated as "definitely failed publish" or "unknown outcome"?
18. Is `RabbitListenerEndpointRegistry.getListenerContainer(id).isRunning()` sufficient proof that the broker is delivering?
19. If a mocked `RabbitTemplate` test passes, can you conclude exchanges and bindings are properly declared?
20. Why must listeners be idempotent when producers retry and consumers can redeliver?
21. When a queue uses Single Active Consumer, why does only one instance receive messages?
22. What evidence is required to confirm an incident has been resolved end-to-end?

## Key Takeaways

- **Publisher confirm ACK confirms a publish boundary—not successful routing to the target queue, not consumer ACK, and certainly not business DB commit.**
- To catch unroutable publishes, enable **correlated confirms + returns + mandatory**; handle **ACK + returned** as a valid outcome requiring separate classification.
- **Inspect real broker topology:** exchange type, routing key/pattern, bindings, alternate exchange, queue name, vhost, connection factory, and active broker/cluster.
- **Read queue states accurately:** `ready` holds waiting messages, `unacked` holds delivered-but-unsettled messages, `consumers` tracks subscriptions; a single snapshot never tells an event's full history.
- **Absence of listener logs does not prove absence of delivery:** the message may have gone to another consumer, failed conversion before the method, moved to retry/DLQ, expired via TTL, or been ACKed prematurely.
- **Publisher timeout is an unknown outcome**; retries require stable event IDs, outbox/reconciliation, and idempotent consumers to prevent duplicate side effects.
- Investigate using **event ID + attempt ID + confirm/return + broker state + consumer logs + DB outcome**; verify fixes with an integration test against real RabbitMQ.

## References

- [RabbitMQ — Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — AMQP 0-9-1 Concepts](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Time-to-Live](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Queue Length Limits](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [Spring AMQP — RabbitTemplate and Publisher Confirms/Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Consumer Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Exception Handling and Retry](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Spring AMQP — Testing Support](https://docs.spring.io/spring-amqp/reference/testing.html)
