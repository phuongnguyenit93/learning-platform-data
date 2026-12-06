# Direct Exchange and Exact Routing Key Matching in RabbitMQ

## 1. Why Do We Need a Direct Exchange?

Suppose an ordering system emits `OrderCreated`, `OrderCancelled`, and `OrderPaid`. The email service only needs to know when an order is created, the audit service needs to track both order creation and cancellation, and the payment reporting service only cares about `OrderPaid`. RabbitMQ can receive messages from publishers, route them through an **exchange**, and deliver them into the appropriate **queues** for consumers to process asynchronously.

When an application wants to specify a **specific routing key** for each event type and queues must receive the exact key they registered for, the right choice is a **direct exchange**. Its routing rule is very easy to verify, though there are a few common pitfalls: keys are case-sensitive, multiple queues can receive the same key, and a publisher confirm does not guarantee a message routed to the desired queue.

After this lesson, you will be able to:

1. Accurately describe how a direct exchange matches a routing key against a binding key.
2. Predict which queue a message goes to when there are one, multiple, or no matching bindings.
3. Distinguish direct from topic, fanout, and default exchanges.
4. Configure exchanges/queues/bindings using RabbitMQ Java Client, Spring AMQP, or the Management UI.
5. Detect unroutable messages, diagnose incorrect routing keys, and connect routing with publisher confirms, consumer acknowledgements, retries, dead-lettering, and cluster operations.

## 2. Exact Matching Rule

### 2.1. Routing Key and Binding Key

**A direct exchange routes a message to all queues that have at least one binding with a key equal to the message's exact routing key.** The condition can be pictured as:

```text
message.routingKey == binding.bindingKey
```

This is a string equality check, not a prefix check or regular expression search. The two kinds of keys differ in lifecycle:

| Property | Routing Key | Binding Key |
|---|---|---|
| When is it provided? | In each `basic.publish` / `RabbitTemplate.convertAndSend` call. | When declaring a binding via `queue.bind` or `Binding`. |
| Scope | A single message publish. | Topology configuration stored in the broker. |
| Can it vary per event? | Yes. | Does not automatically change when the publisher emits a new event. |
| Example | `orders.created` | `orders.created` |

Suppose a publisher sends:

```text
Exchange:     lab.orders.direct
Routing key:  orders.created
Body:         {"eventId":"evt-101","type":"OrderCreated"}
```

And the broker has:

```text
lab.orders.direct --[orders.created]--> lab.orders.email.q
lab.orders.direct --[orders.created]--> lab.orders.audit.q
lab.orders.direct --[orders.cancelled]--> lab.orders.audit.q
```

Then both the **email queue and the audit queue** receive the `orders.created` message; an `orders.cancelled` message goes only to the audit queue.

```mermaid
flowchart LR
    P["Publisher<br/>Order Service"] -->|"basic.publish<br/>orders.created"| X{"Direct exchange<br/>lab.orders.direct"}
    X -->|"binding key:<br/>orders.created"| E[("lab.orders.email.q")]
    X -->|"binding key:<br/>orders.created"| A[("lab.orders.audit.q")]
    E --> CE["Email Worker"]
    A --> CA["Audit Worker"]
```

The broker does not look inside the JSON body for a routing key to decide the destination; the routing key is a parameter of the **publish call**, outside the payload. A message also does not auto-create a new exchange or binding.

### 2.2. What Counts as an Exact Match?

| Message Routing Key | Binding Key | Does Direct Exchange Match? | Reason |
|---|---|---|---|
| `orders.created` | `orders.created` | Yes | Identical strings. |
| `orders.created` | `Orders.created` | No | Case-sensitive. |
| `orders.created` | `orders.created.v2` | No | Different content despite shared prefix. |
| `orders.created` | `orders.*` | No | `*` is not a wildcard in direct exchanges. |
| `orders.created` | `orders.#` | No | `#` is not a wildcard in direct exchanges. |
| `orders.created ` | `orders.created` | No | Trailing space present. |
| `orders.created` | `orders.created` | Yes | The dot `.` is an ordinary character, not a level-based matcher. |

With direct, `orders.*` can become a **literal** binding key; only a message with the exact routing key string `orders.*` will match. The `*` and `#` syntax only have special meaning for **topic exchanges**.

An empty routing key is also a valid value that can be sent; it only matches a binding with an empty key if the topology permits and is configured accordingly. Avoid using spaces or hard-to-spot characters in routing keys unless there is a clear requirement.

## 3. One Exchange, Multiple Queues Scenario

Suppose `lab.orders.direct` has these bindings:

| Queue | Binding Key |
|---|---|
| `lab.orders.email.q` | `orders.created` |
| `lab.orders.audit.q` | `orders.created` |
| `lab.orders.audit.q` | `orders.cancelled` |
| `lab.orders.payment.q` | `orders.paid` |

When the publisher sends each message, expected results:

| Routing Key | Email Queue | Audit Queue | Payment Queue |
|---|:---:|:---:|:---:|
| `orders.created` | Yes | Yes | No |
| `orders.cancelled` | No | Yes | No |
| `orders.paid` | No | No | Yes |
| `orders.shipped` | No | No | No |
| `orders.*` | No | No | No |
| `Orders.created` | No | No | No |

**One routing key can reach multiple queues.** Each queue receives a logical copy of the message for independent processing and can have its own consumers, `ready`/`unacked` counts, and acknowledgements. If the email worker finishes before the audit worker, the audit queue not having acked yet does not automatically cause email to reprocess.

**Two consumers on the same queue do not mean both receive a copy.** They compete for deliveries from the shared queue; the broker distributes messages based on available consumers, prefetch, and acknowledgements. Redelivery can occur if a consumer loses its connection before acking. When two services both need to receive an event, use **two queues with corresponding bindings**, rather than just creating two consumers on one queue.

**Multiple bindings to the same queue** do not mean the same message is placed multiple times into that queue just because multiple binding paths matched. What matters is the set of **distinct destination queues**. A queue can also receive messages from multiple different exchanges, though each specific routing path must be checked.

## 4. Comparison with Other Exchange Types

| Exchange Type | Routing Rule | Suitable For |
|---|---|---|
| **Direct** | Routing key equals exact binding key. | Events/commands with explicit names: `orders.created`. |
| **Topic** | Binding key is a pattern; `*` matches one word and `#` matches zero or more words, dot-separated. | Subscribing to event groups: `orders.*`, `orders.#`. |
| **Fanout** | Sends message to every bound queue, ignoring routing key. | Notifications that must broadcast to multiple services. |
| **Headers** | Matches message headers against binding conditions. | Routing based on attributes such as `region`. |

When event names can be clearly enumerated and consumers need to select specific types, direct is easy to inspect and prevents overly broad subscriptions. Topic makes more sense when grouping many event variations; fanout is used when key-based filtering isn't needed. Do not assume direct is always faster than topic for every workload: throughput also depends on queue count, persistence, publisher confirms, consumers, and broker I/O.

**An exchange's type is part of the topology configuration.** Redeclaring an existing exchange with a non-equivalent type (e.g., changing `direct` to `topic`) typically causes the broker to close the channel with `PRECONDITION_FAILED`; a planned topology migration is needed when changing the routing mechanism.

## 5. Creating Exchanges, Queues, and Bindings

The following lab topology is used consistently from here on:

```text
Exchange: lab.orders.direct     (direct, durable)
Queue 1:  lab.orders.email.q    (durable)
Queue 2:  lab.orders.audit.q    (durable)
Bindings:
  orders.created   -> email queue
  orders.created   -> audit queue
  orders.cancelled -> audit queue
```

These resources must belong to the **same vhost**. Vhost `/` differs from vhost `orders`, and the same queue name in two vhosts represents two independent resources. Publishers need appropriate `write` permission; the program declaring topology needs `configure` permission; consumers need `read` permission, according to RabbitMQ's authorization model.

| Property | Configuration Level | Meaning |
|---|---|---|
| Exchange `type=direct` | Exchange declaration | Selects the exact-match routing algorithm. |
| Exchange `durable=true` | Exchange declaration | Preserves the exchange definition across broker restarts. |
| Queue `durable=true` | Queue declaration | Preserves the queue definition across restarts. |
| Binding `orders.created` | Binding declaration | Connects the direct exchange to the queue by key. |
| Routing key `orders.created` | Per published message | Selects the binding(s) the message will match. |
| `deliveryMode=2` | Per message | Requests persistent mode for the message. |

`durable=true` does not automatically make every message persistent. With durable classic queues, persistent messages combined with publisher confirms help improve recovery across restarts; with quorum queues, durability and replication mechanisms are determined by the queue type. **Direct exchange rules do not change based on queue type.**

## 6. RabbitMQ Java Client: Runnable Example

The example uses `com.rabbitmq:amqp-client` (RabbitMQ Java Client 5.x) and Java 17+, with the `RABBITMQ_URI` environment variable pointing to an existing broker/vhost. The user needs permissions to create exchanges/queues/bindings and publish. No consumers should be running during observation so you can see the remaining message counts in the queues.

### 6.1. Declaring Topology and Sending Four Messages

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;

public class DirectRoutingDemo {
    private static final String X = "lab.orders.direct";
    private static final String EMAIL = "lab.orders.email.q";
    private static final String AUDIT = "lab.orders.audit.q";

    static void send(Channel channel, String key, String id) throws Exception {
        String json = "{\"eventId\":\"" + id + "\"}";
        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
            .messageId(id)
            .contentType("application/json")
            .deliveryMode(2)
            .build();
        channel.basicPublish(
            X, key, true, props, json.getBytes(StandardCharsets.UTF_8)
        );
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_URI");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        try (Connection connection = factory.newConnection();
             Channel ch = connection.createChannel()) {
            ch.exchangeDeclare(X, BuiltinExchangeType.DIRECT, true);
            ch.queueDeclare(EMAIL, true, false, false, null);
            ch.queueDeclare(AUDIT, true, false, false, null);
            ch.queueBind(EMAIL, X, "orders.created");
            ch.queueBind(AUDIT, X, "orders.created");
            ch.queueBind(AUDIT, X, "orders.cancelled");

            ch.confirmSelect();
            AtomicInteger returns = new AtomicInteger();
            ch.addReturnListener(msg -> {
                returns.incrementAndGet();
                System.out.println("Unroutable key: " + msg.getRoutingKey());
            });

            send(ch, "orders.created", "evt-101");
            send(ch, "orders.cancelled", "evt-102");
            send(ch, "orders.unknown", "evt-103");
            send(ch, "Orders.created", "evt-104");

            ch.waitForConfirmsOrDie(5_000);
            System.out.println("Number of returns: " + returns.get());
        }
    }
}
```

If both queues are initially empty, with no consumers and no TTL/message limits, expected results:

| Event | Routing Key | Email Queue | Audit Queue |
|---|---|---|---|
| `evt-101` | `orders.created` | +1 | +1 |
| `evt-102` | `orders.cancelled` | +0 | +1 |
| `evt-103` | `orders.unknown` | +0 | +0 |
| `evt-104` | `Orders.created` | +0 | +0 |

Because `mandatory=true` is enabled, the two unroutable messages are sent back by the broker via `basic.return`, and the listener prints their routing keys. `waitForConfirmsOrDie` is a broker confirmation for the publisher and **does not confirm that any queue received them**. With this sequential single-channel snippet, return counts are easy to observe; applications publishing many messages asynchronously need to correlate confirm sequence numbers, returned messages, and correlation IDs rigorously rather than relying on a single total counter.

If the exchange or queue already exists with non-equivalent attributes, the declare operation may fail with `PRECONDITION_FAILED`. If the target exchange does not exist during publish, the broker may close the channel with `NOT_FOUND`; that is a different situation from an existing exchange having no matching bindings.

### 6.2. Consumer and Acknowledgement

A consumer can register to receive from the email queue on an open channel:

```java
channel.basicQos(10);
channel.basicConsume(
    "lab.orders.email.q",
    false, // manual acknowledgement
    (tag, delivery) -> {
        long deliveryTag = delivery.getEnvelope().getDeliveryTag();
        try {
            String json = new String(
                delivery.getBody(), StandardCharsets.UTF_8
            );
            // DEMO: replace with validate + commit + idempotent processing.
            System.out.println(json);
            channel.basicAck(deliveryTag, false);
        } catch (Exception error) {
            channel.basicNack(deliveryTag, false, false);
        }
    },
    tag -> { }
);
```

This is only the callback handler; the connection/channel must stay alive while the consumer is active. `basicAck` reports that a delivery is complete, which is **different from a publisher confirm**. Nacking without requeue is only appropriate when an error-handling strategy exists; if the queue has no DLX, rejected messages may be discarded. RabbitMQ does not automatically enforce idempotency on the `eventId` field: if the consumer commits but loses connection before acking, the message may be redelivered.

## 7. Spring AMQP: `DirectExchange`, `Binding`, and `RabbitTemplate`

Spring AMQP provides `DirectExchange`, `Queue`, and `Binding` to describe topology, and `RabbitTemplate` to publish. The following example assumes Spring Boot is connected to the appropriate broker/vhost and `RabbitAdmin` is configured to declare topology beans.

### 7.1. Defining a Direct Exchange and Bindings

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderMessagingTopology {
    @Bean
    public Declarables orders() {
        DirectExchange exchange =
            new DirectExchange("lab.orders.direct", true, false);
        Queue email = QueueBuilder.durable("lab.orders.email.q").build();
        Queue audit = QueueBuilder.durable("lab.orders.audit.q").build();
        Binding emailCreated = BindingBuilder
            .bind(email).to(exchange).with("orders.created");
        Binding auditCreated = BindingBuilder
            .bind(audit).to(exchange).with("orders.created");
        Binding auditCancelled = BindingBuilder
            .bind(audit).to(exchange).with("orders.cancelled");
        return new Declarables(
            exchange, email, audit,
            emailCreated, auditCreated, auditCancelled
        );
    }
}
```

This declaration creates the exact topology from Section 5. If resources already exist with different definitions, the application may encounter `PRECONDITION_FAILED`; never automatically delete production queues to fix the error. Infrastructure teams can manage topology centrally and disable auto-declaration when appropriate.

### 7.2. Publishing by Routing Key

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String json, String eventId) {
        rabbitTemplate.convertAndSend(
            "lab.orders.direct", "orders.created", json,
            message -> {
                var p = message.getMessageProperties();
                p.setContentType("application/json");
                p.setMessageId(eventId);
                p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                return message;
            }
        );
    }
}
```

`"lab.orders.direct"` is the **exchange name**; `"orders.created"` is the **routing key of the publish**. `messageId`, `contentType`, and `deliveryMode` are message properties and do not alter bindings. When sending Java objects instead of a pre-serialized JSON string, a JSON converter is required; setting the content type does not automatically convert an arbitrary object to JSON.

To know whether the broker confirmed a publish and to detect unroutable messages, a Spring Boot application can use:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
```

You must configure `mandatory` for publishes requiring a return when unroutable, and then **actually handle** the confirm/returns callbacks or `CorrelationData`. Setting flags while ignoring results is insufficient for designing retries or error reporting. `convertAndSend` returning does not guarantee the consumer has completed business processing.

### 7.3. Consumer Receiving from a Queue

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class EmailOrderListener {
    @RabbitListener(queues = "lab.orders.email.q")
    public void handle(String json) {
        // Replace with validation, idempotency, and business commit.
        System.out.println("Email worker received: " + json);
    }
}
```

The listener reads messages from the queue routed by the direct exchange. With Spring AMQP's `AcknowledgeMode.AUTO`, the container typically acks after the handler method succeeds; it is not equivalent to AMQP protocol `autoAck=true`. If manual ack/nack is needed, configure `AcknowledgeMode.MANUAL` and use the delivery tag from the receiving channel.

## 8. RabbitMQ Management UI Lab: Observing Exact-Match Firsthand

### 8.1. Preparation

Use a RabbitMQ lab with the management plugin and an account having `configure`, `write`, and `read` permissions on the same vhost. The UI URL is typically `http://localhost:15672` when running locally; AMQP applications typically use port `5672`, not the UI port.

1. In **Exchanges**, create an exchange named `lab.orders.direct`, **Type = direct**, **Durable = true**, **Auto delete = false**.
2. In **Queues and Streams/Queues**, create two queues `lab.orders.email.q` and `lab.orders.audit.q`, durable, non-auto-delete. Choose classic if the lab environment supports it; if using quorum, note the queue type to evaluate persistence accurately.
3. Open the exchange details, find the **Bindings** section, and add three bindings:

```text
To queue: lab.orders.email.q   Key: orders.created
To queue: lab.orders.audit.q   Key: orders.created
To queue: lab.orders.audit.q   Key: orders.cancelled
```

4. On the exchange page, find **Publish message**, set routing key `orders.created`, and enter:

```json
{
  "eventId": "evt-lab-201",
  "eventType": "OrderCreated",
  "orderId": "ORD-LAB-201"
}
```

5. With no consumers running, both the email queue and audit queue should increment `messages_ready` by one. Publish a new message with key `orders.cancelled`; only the audit queue increments. Try key `Orders.created` or `orders.*`: no lab queue receives it because there is no exact match.
6. Add a binding `orders.shipped` from the exchange to the audit queue and publish a new message with this key: audit receives it. Remove the experimental binding if you want to keep the original topology.

| Test Case | Expected Result Without Consumers, TTL, or Queue Limits |
|---|---|
| `orders.created` | Email +1, audit +1. |
| `orders.cancelled` | Audit +1 only. |
| `Orders.created` | No queue receives it. |
| `orders.*` | No queue receives it. |
| `orders.shipped` before adding binding | No queue receives it. |
| `orders.shipped` after binding to audit | Audit +1 only. |

When using **Get messages** to read payloads, pay attention to the Ack/Requeue mode: acking consumes the message; requeuing puts the message back into the queue and can affect order/redelivery flags. If a Java/Spring consumer is running, the queue may return to `Ready=0` immediately after publish even though routing succeeded.

## 9. Unroutable Messages, `mandatory`, Returns, and Confirms

When a publisher sends to **an existing exchange** with no matching queues:

- `mandatory=false`: if there is no applicable alternate routing path, the broker may drop the message.
- `mandatory=true`: the broker sends `basic.return` back to the publisher if the message ultimately routes to no queue.
- If an **alternate exchange** is configured, the broker can try routing unmatched messages through it. Whether the message is returned depends on the final routing outcome.
- The broker can still send a **publisher confirm `ack`** for an unroutable publish. Confirm only states that the broker processed the publish according to confirm semantics; it does not prove a business queue received it.

```mermaid
flowchart TD
    P["Publish to direct exchange"] --> M{"Matching binding?"}
    M -->|Yes| Q[("One or more queues")]
    M -->|No| A{"Alternate exchange<br/>has path to a queue?"}
    A -->|Yes| Q
    A -->|No, mandatory=true| R["basic.return"]
    A -->|No, mandatory=false| D["No queue receives it"]
```

This diagram simplifies routing cases; in practice there can be exchange-to-exchange bindings or multi-level alternate exchanges. Do not confuse an **unroutable** message with a **non-existent** exchange: the latter can cause the broker to close the channel due to `NOT_FOUND`.

| Symptom | Cause to Check | Remediation |
|---|---|---|
| Publish throws no exception but queue is empty | Routing key or binding mismatch, consumer already acked, TTL, or queue limits. | Check return callback, exchange/bindings, consumers, and metrics. |
| Publisher confirm `ack` received but message missing | Confirm does not verify routing; or message was already consumed. | Combine confirms/returns and inspect queues. |
| `basic.return` | No valid destination route when mandatory is enabled. | Check exact key, type, and alternate exchange path. |
| Channel closes with `NOT_FOUND` | Exchange does not exist or another resource was referenced incorrectly. | Check topology and vhost. |
| `PRECONDITION_FAILED` on declare | Exchange/queue already exists with different attributes. | Adjust rollout/migration with a proper plan. |

## 10. The Default Exchange Is a Special Direct Exchange

RabbitMQ has a **default exchange** named with the empty string `""`, which is a pre-provided direct exchange. Each queue has an **implicit binding equal to the queue name** on this exchange. For example, if `lab.orders.email.q` already exists in the same vhost:

```java
channel.basicPublish(
    "", "lab.orders.email.q", true, properties, body
);
```

The message is routed by **queue name**, not by the business key `orders.created`.

| Exchange | Routing Key | Path |
|---|---|---|
| `lab.orders.direct` | `orders.created` | Via business binding declared by the application. |
| `""` (default exchange) | `lab.orders.email.q` | Via implicit binding whose key is the queue name. |

You do not need to declare the default exchange or manually create implicit bindings. A named direct exchange is usually better when the publisher should not know consumer queue names, or when a single message needs to reach multiple queues.

## 11. Using a Direct Exchange for Dead-Lettering and Retries

A dead-letter exchange (DLX) can also be **direct**:

```text
Main queue:    orders.created.q
DLX:           orders.dlx       (direct)
DLQ:           orders.failed.q
DLX binding:   orders.dlx --[orders.failed]--> orders.failed.q
```

If the main queue is configured with dead-letter exchange `orders.dlx` and dead-letter routing key `orders.failed`, messages rejected/nacked with `requeue=false` can be routed to `orders.failed.q`. If the `orders.failed` binding is missing, the DLQ will not receive messages as expected.

Dead-letter routing differs from a publisher actively sending messages to a business exchange. A DLX does not automatically provide retry delays, attempt limits, or a replay workflow. When retries are needed, design appropriate delay and limit mechanisms, monitor failure counts, DLQs, and consumer idempotency.

## 12. Reliability, Security, and Observability

A direct exchange only routes; it does **not** determine whether messages are stored durably or processed successfully by business logic. A complete design requires:

1. **Publisher:** correct routing keys, `mandatory`/returns when unroutable detection is needed, publisher confirms, and handling for timeouts/uncertain states. Retries can create duplicates, so stable `eventId` values are needed.
2. **Queue:** choose durable classic queues with persistent messages, or quorum queues with appropriate replication; consider TTL, queue limits, backpressure, and resource alarms.
3. **Consumer:** acknowledgement after commit, idempotency, bounded retries, and a dead-letter queue for unprocessable errors.
4. **Operations:** monitor returned/unroutable rates, confirm latency, `messages_ready`, `messages_unacknowledged`, `redeliver`, DLQ depth, and node/quorum health.
5. **Security:** separate `configure`, `write`, and `read` permissions per vhost, use TLS, and never put tokens or personal data in routing keys or logs.

Do not treat switching from classic to quorum queues or adding RabbitMQ nodes as a fix for wrong routing keys: direct matching remains exact-match. When versioning from `orders.created` to `orders.created.v2`, this is a **new key**; add appropriate bindings or a migration path before updating the publisher.

## 13. Check Questions

Given a **direct** exchange `shipping.events`:

```text
shipping.events --[shipping.created]--> shipping.label.q
shipping.events --[shipping.created]--> shipping.audit.q
shipping.events --[shipping.cancelled]--> shipping.audit.q
shipping.events --[shipping.delivered]--> shipping.metrics.q
```

1. Which queue(s) does publishing `shipping.created` reach?
2. Does publishing `shipping.cancelled` reach `shipping.label.q`?
3. Does publishing `shipping.*` reach all queues?
4. To make the metrics queue receive `shipping.created` without modifying the publisher, what must be done?
5. If the publisher receives a confirm `ack`, is it guaranteed that a queue received the message?
6. If two consumers read `shipping.audit.q`, do both receive every message?

**Answers:** (1) label and audit; (2) no; (3) no, `*` is a literal character in direct; (4) add a `shipping.created` binding to metrics; (5) no, returns and routing must be checked; (6) no, consumers share deliveries from one queue and redelivery can occur when unacked.

**Takeaway:** A direct exchange uses **exact matching** between the routing key on a publish and the binding key in the topology. One message can enter multiple queues if multiple queues have matching bindings; when no destination queue matches, `mandatory`, returns, and alternate exchanges must be considered. Understanding this rule properly is the foundation for building RabbitMQ systems with accurate, verifiable routing and safe recovery.