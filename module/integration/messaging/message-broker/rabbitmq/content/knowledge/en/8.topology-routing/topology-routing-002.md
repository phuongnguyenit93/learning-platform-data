# How Does a Publish Routing Key Differ from a Binding Key?

## 1. Goal and Opening Scenario

In RabbitMQ, a publisher can send a message carrying the routing key `order.payment.failed`. An audit service receives all order events; a monitoring service receives all events ending with `failed`. Both services receive **a single publish**, even though the publisher never names any queue.

This works because **routing key** and **binding key** perform two different jobs:

- **Routing key**: a string passed by the publisher **in each publish call** to indicate the message route/category.
- **Binding key**: a string supplied by the party managing the **topology** when **linking a queue to an exchange**. For direct/topic exchanges, it defines which routing keys are accepted by that binding.

This lesson belongs to the **Topology and Routing** chapter of the RabbitMQ module. A clear grasp of both concepts is foundational for designing **exchanges, queues, bindings, and routing**, programming in Java/Spring AMQP, and avoiding confusion across publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load management, and access control.

After this lesson, you will be able to:

1. Identify who creates and when to use a routing key versus a binding key.
2. Predict destination queues for direct, topic, fanout, headers, and default exchanges.
3. Read a topology diagram and distinguish **one publish**, **multiple receiving queues**, and **multiple competing consumers**.
4. Declare exchanges/bindings and publish using RabbitMQ Java Client or Spring AMQP.
5. Distinguish publisher confirms, mandatory returns, and consumer acknowledgements.
6. Detect unrouted messages caused by the wrong exchange, routing key, binding, or vhost.
7. Design routing key naming conventions that are scalable, observable, and secure.

## 2. Big Picture: Publisher Supplies the Key, Topology Decides the Destination

~~~mermaid
flowchart LR
    P["Publisher Order Service"] -->|"basic.publish<br/>exchange=commerce.events<br/>routingKey=order.payment.failed"| X["Topic exchange<br/>commerce.events"]
    X -->|"bindingKey=order.#"| A["Queue audit.orders"]
    X -->|"bindingKey=order.payment.*"| F["Queue finance.payments"]
    X -->|"bindingKey=#.failed"| M["Queue monitor.failures"]
    A --> CA["Audit consumer"]
    F --> CF["Finance consumer"]
    M --> CM["Monitoring consumer"]
~~~

In the diagram:

1. The publisher emits **one message** with `exchange=commerce.events` and `routingKey=order.payment.failed`.
2. The exchange has **three bindings** leading to three different queues.
3. All three bindings match the routing key, so **three queues receive independent deliveries**.
4. The publisher does not need to know the names `audit.orders`, `finance.payments`, or `monitor.failures`.

Another message with the key `order.created` enters only the audit queue, because the other two bindings do not match.

### 2.1. Four Core Components

| Component | Who provides/manages it? | Example | Role |
| --- | --- | --- | --- |
| **Exchange name** | Specified by publisher when publishing; topology must have the matching exchange | `commerce.events` | Identifies the exchange handling routing |
| **Routing key** | Publisher, **per message** | `order.payment.failed` | Value matched against relevant bindings |
| **Binding key** | Application declaring topology or broker admin | `order.payment.*` | Condition linking exchange to queue, depending on **exchange type** |
| **Queue name** | Application/broker when creating the queue | `finance.payments` | Resource storing messages for consumers to read |

**Key point:** Both routing key and binding key are strings, but they belong to **two different APIs**: one sits in the `basic.publish` operation, and the other sits in `queue.bind` (or exchange-to-exchange binding).

## 3. Differences in Timing, Ownership, and Semantics

### 3.1. Routing Key Is Passed at Publish Time

In RabbitMQ Java Client:

~~~java
channel.basicPublish(
    "commerce.events",          // Exchange name
    "order.payment.failed",      // Routing key for this publish
    properties,
    body
);
~~~

The next call can use the **same exchange with a different routing key**:

~~~java
channel.basicPublish(
    "commerce.events",
    "order.shipping.created",
    properties,
    anotherBody
);
~~~

The publisher does not have to re-declare exchanges/bindings when switching the routing key to another value supported by the current topology. The publisher's job is to **follow the naming/routing contract**, while the broker uses the topology to decide destinations.

### 3.2. Binding Key Is Passed When Linking a Queue to an Exchange

~~~java
channel.queueBind(
    "finance.payments",        // Destination queue
    "commerce.events",        // Source exchange
    "order.payment.*"         // Binding key/pattern
);
~~~

A binding consists of a **source exchange, destination queue, binding key, and optional arguments**. For a topic exchange, the binding key can be a pattern. A queue can have **multiple bindings**, and an exchange can have bindings to **multiple queues**.

Bindings are usually set up at application startup or during provisioning, though **they do not have to be created once forever**: an authorized application can also add/remove bindings at runtime. Therefore, topology changes must be managed in a controlled way.

### 3.3. Direct Comparison

| Question | Routing key | Binding key |
| --- | --- | --- |
| Where is it passed? | `basic.publish` / `RabbitTemplate.convertAndSend` | `queue.bind` / `BindingBuilder` |
| Who decides it? | Publisher per event/command contract | Topology owner or subscriber/admin |
| When does it exist? | Attached to **each publish** | Attached to a **binding** existing on the broker |
| Can it vary continuously? | Yes, every message can differ | Topology can be updated, though not needed per publish |
| Relation to consumer? | Consumer receives original key info in delivery envelope | Consumer does not need to know which pattern routed the message |
| In direct exchange | Exact match value | Exact key |
| In topic exchange | Concrete dot-separated value | Pattern using `*` and `#` |
| In fanout exchange | Ignored during routing | Not used to decide the path |
| In headers exchange | Ignored during routing | Headers/binding arguments decide; binding key is not the primary filter |

**A rule of thumb:** The publisher "labels the route", while the topology "registers receiving rules". Do not treat a binding key as a field the publisher must explicitly send to RabbitMQ in every message.

## 4. Direct Exchange: Binding Key Matches Routing Key Exactly

With a **direct exchange**, a binding matches when the **binding key equals the routing key**. There is no topic-style wildcard matching.

Example:

~~~text
Exchange: payments.direct (type=direct)

payments.direct --[payment.created]--> billing.created
payments.direct --[payment.failed ]--> billing.failed
payments.direct --[payment.failed ]--> audit.failed
~~~

| Publisher routing key | Receiving queue | Why |
| --- | --- | --- |
| `payment.created` | `billing.created` | Binding key equals the exact key |
| `payment.failed` | `billing.failed`, `audit.failed` | Two queues bind that exact key |
| `payment.completed` | No queue in this topology | No matching binding |
| `Payment.failed` | No queue in this topology | Case mismatch |

**Do not confuse:** A binding key `payment.*` on a **direct exchange** does not mean "all payment types". It only matches the routing key **equal to the literal string `payment.*`**. When you want `*` to represent a segment, the exchange must have type **topic**.

### 4.1. One Routing Key Can Reach Multiple Queues

For `payment.failed`, a single `basicPublish` can route to both `billing.failed` and `audit.failed`. Having two queues receive it does **not** require the publisher to send twice. This is very useful when an event is processed independently by multiple bounded contexts/subscribers.

### 4.2. Multiple Keys Can Point to One Queue

~~~text
payments.direct --[payment.created]--> billing.all
payments.direct --[payment.failed ]--> billing.all
~~~

A single queue can receive from multiple exact-match bindings. However, it does not become two queues; a single publish creates only **one logical delivery into that queue**, even if multiple bindings in a topology match.

## 5. Topic Exchange: Concrete Routing Key, Pattern Binding Key

A **topic exchange** matches segments separated by dots `.`. Wildcards belong to the **binding key**:

- `*` substitutes for **exactly one segment**.
- `#` substitutes for **zero or more segments**.

Example:

~~~text
Publisher routingKey = order.payment.failed

Binding A = order.#
Binding B = order.payment.*
Binding C = #.failed
Binding D = order.*.changed
~~~

Result: **A, B, and C match**; D does not match.

### 5.1. Detailed Matching Table

| Binding key/pattern | `order` | `order.created` | `order.payment.failed` | `order.shipping.address.changed` |
| --- | :---: | :---: | :---: | :---: |
| `order.*` | ❌ | ✅ | ❌ | ❌ |
| `order.#` | ✅ | ✅ | ✅ | ✅ |
| `order.payment.*` | ❌ | ❌ | ✅ | ❌ |
| `order.*.failed` | ❌ | ❌ | ✅ | ❌ |
| `order.#.failed` | ❌ | ❌ | ✅ | ❌ |
| `#.changed` | ❌ | ❌ | ❌ | ✅ |
| `#` | ✅ | ✅ | ✅ | ✅ |

Note: `order.#` **also matches `order`**, because `#` can accept **0 segments**. Meanwhile, `order.*` does not match `order`. This is a very common source of bugs when designing event keys with unstable depth.

### 5.2. Wildcards in a Routing Key Do Not Broadcast

Publishers should send concrete keys:

~~~text
order.payment.failed
~~~

Do not publish the key `order.*` expecting RabbitMQ to select all subscribers in the order group. That is **not** a wildcard routing request. The `*`/`#` symbols on the **binding pattern** are the special operators of topic matching.

### 5.3. Bindings Without Wildcards Act Like Exact Match

A topic binding `order.created` matches routing key `order.created`, similar to a direct exchange. Thus a topic exchange can hold both exact bindings and wildcard bindings simultaneously.

The naming contract must be managed: when a publisher changes `order.payment.failed` to `order.payment.gateway.failed`, the binding `order.payment.*` **no longer matches** because the new routing key has an extra segment.

## 6. Fanout, Headers, and Default Exchange: Does the Binding Key Still Matter?

You cannot answer "binding key vs. routing key" without **considering the exchange type**, because each type has its own routing algorithm.

| Exchange type | Publisher routing key | Binding key/arguments | Destination rule |
| --- | --- | --- | --- |
| **Direct** | Meaningful | Exact binding key | **Equality** match |
| **Topic** | Meaningful | Binding pattern | Segment match with `*`/`#` |
| **Fanout** | Can be passed, but ignored during routing | Binding key is ignored | Sends to every bound queue |
| **Headers** | Ignored during routing | Binding **arguments** contain header conditions | Matches headers according to `x-match` |
| **Default exchange** | **Destination queue name** | Automatic default binding by queue name | Special direct exchange with name `""` |

### 6.1. Fanout Exchange

~~~text
Exchange: system.broadcast (type=fanout)

Q_A <- binding
Q_B <- binding
Q_C <- binding

Publish routingKey="anything"
=> Q_A, Q_B, Q_C
~~~

With fanout, the routing key does not decide which queues receive the message. A binding simply connects a queue to the exchange. Do not try to use a binding key `order.created` on a fanout exchange to filter events; it does not provide exact-match semantics.

### 6.2. Headers Exchange

With a headers exchange, a binding can contain arguments:

~~~text
Exchange: documents.headers (type=headers)

Binding to queue billing.pdf:
  x-match      = all
  documentType = invoice
  format       = pdf

Message headers:
  documentType = invoice
  format       = pdf
~~~

When headers match, the message is routed; the publisher can pass any routing key without changing the header evaluation. `x-match=all` generally requires all condition pairs to match; `x-match=any` requires at least one condition to match.

**Note:** For a headers exchange, calling the binding key string the "primary filter" is wrong. Conditions reside in **binding arguments**, not the routing key itself.

### 6.3. Default Exchange Is a Special Case

RabbitMQ always has a **default exchange** with empty name `""` of type direct. Every queue automatically has a binding to this exchange with **the queue's own name**.

~~~java
channel.queueDeclare("orders.commands", true, false, false, null);

channel.basicPublish(
    "",                 // Default exchange
    "orders.commands",  // Routing key = queue name
    null,
    body
);
~~~

The publisher sends a message to the queue without declaring a separate exchange/binding. However:

- This does **not** mean the routing key and queue name must always be the same.
- It is a rule **specific to the default exchange**, not a rule of arbitrary direct/topic exchanges.
- Adding/removing the default binding is not managed the same way as application-created bindings.

## 7. Complete Routing Example: One Publish Can Reach Multiple Queues

Suppose services exchange events through topic exchange `commerce.events` with four queues:

~~~text
Queue audit.orders        binding key = order.#
Queue finance.payments    binding key = order.payment.*
Queue monitor.failures    binding key = #.failed
Queue shipping.events     binding key = order.shipping.*
~~~

~~~mermaid
flowchart LR
    PUB["Order / Payment publishers"] --> EX["Topic exchange<br/>commerce.events"]
    EX -->|"order.#"| Q1["audit.orders"]
    EX -->|"order.payment.*"| Q2["finance.payments"]
    EX -->|"#.failed"| Q3["monitor.failures"]
    EX -->|"order.shipping.*"| Q4["shipping.events"]
~~~

### 7.1. Per-Message Prediction Table

| Routing key | `audit.orders` | `finance.payments` | `monitor.failures` | `shipping.events` |
| --- | :---: | :---: | :---: | :---: |
| `order.created` | ✅ | ❌ | ❌ | ❌ |
| `order.payment.authorized` | ✅ | ✅ | ❌ | ❌ |
| `order.payment.failed` | ✅ | ✅ | ✅ | ❌ |
| `order.shipping.created` | ✅ | ❌ | ❌ | ✅ |
| `order.shipping.address.updated` | ✅ | ❌ | ❌ | ❌ |
| `payment.failed` | ❌ | ❌ | ✅ | ❌ |
| `inventory.stock.changed` | ❌ | ❌ | ❌ | ❌ |

If you publish **one message per row** and the queues are initially empty with no consumers or TTL/limit effects:

| Queue | Messages received |
| --- | ---: |
| `audit.orders` | **5** |
| `finance.payments` | **2** |
| `monitor.failures` | **2** |
| `shipping.events` | **1** |

These counts are **routing predictions for the given topology**. In an actual run, `Ready` counts can differ if consumers already picked them up, queues held older messages, publishing failed, policies limit the queues, or other bindings exist.

### 7.2. Does a Message Entering Multiple Queues Have to Be Published Multiple Times?

No. The publisher sends **one publish command**. The exchange determines the **set of destination queues** and the broker creates appropriate logical deliveries. Each queue has its own consumers, backlog, ACK, retry, and dead-letter handling.

When payloads are large or many queues match, logical fanout increases transmission/write/storage costs. If queues are quorum queues, replication increases the cost further. Do not bind overly broadly if a subscriber does not need those events.

### 7.3. Do Two Matching Bindings on One Queue Create Duplicate Messages?

Not from the same publish. For instance, `audit.orders` binds both `order.#` and `order.payment.*`. When publishing `order.payment.failed`, that same queue receives only **one logical copy** from that publish.

This is completely different from **redelivery due to missing ACK** or **publisher retry** on lost confirms: those situations can cause an application to see duplicate messages at different times. Therefore, idempotency is still required.

## 8. Relationship Between Queues and Consumers: Competing or Separate Copies?

A common mental error is equating "multiple consumers" with "multiple queues".

~~~mermaid
flowchart TB
    E["Exchange"] -->|"One binding"| Q["Queue orders.work"]
    Q --> C1["Worker instance A"]
    Q --> C2["Worker instance B"]
    Q --> C3["Worker instance C"]
~~~

With **one queue** and multiple consumers, RabbitMQ usually distributes each delivery to one consumer in a work-sharing model. These are **competing consumers**; not every instance receives a copy of every event.

Conversely:

~~~text
commerce.events
  ├── queue billing.events   → Billing Service
  ├── queue audit.events     → Audit Service
  └── queue shipping.events  → Shipping Service
~~~

Each service has its **own queue** and matching binding, so it can receive an independent delivery. How routing keys/binding keys are defined determines the **destination queues**, not the internal processing logic inside consumers.

## 9. Java Client: Build the Topology, Then Send Routing Keys

This example runs with RabbitMQ Java Client (`com.rabbitmq:amqp-client`), a lab broker at `localhost:5672`, and environment variables `RABBITMQ_USER`, `RABBITMQ_PASSWORD`. The code demonstrates **a single test run**, not an open/close-connection-per-message architecture for production.

### 9.1. Complete Program

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public class RoutingKeyVsBindingKeyLab {
    private static final String EX = "lab.routing.events";

    private static final String AUDIT = "lab.routing.audit.orders";
    private static final String FINANCE = "lab.routing.finance.payments";
    private static final String FAILURES = "lab.routing.monitor.failures";
    private static final String SHIPPING = "lab.routing.shipping.events";

    private static final String[] ROUTING_KEYS = {
        "order.created",
        "order.payment.authorized",
        "order.payment.failed",
        "order.shipping.created",
        "order.shipping.address.updated",
        "payment.failed",
        "inventory.stock.changed"
    };

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException(
                "Cau hinh RABBITMQ_USER va RABBITMQ_PASSWORD truoc");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(password);

        try (Connection connection = factory.newConnection("routing-lab");
             Channel channel = connection.createChannel()) {

            // 1. Declare topology: exchange, queues, bindings.
            channel.exchangeDeclare(EX, BuiltinExchangeType.TOPIC, true);

            channel.queueDeclare(AUDIT, true, false, false, null);
            channel.queueDeclare(FINANCE, true, false, false, null);
            channel.queueDeclare(FAILURES, true, false, false, null);
            channel.queueDeclare(SHIPPING, true, false, false, null);

            channel.queueBind(AUDIT, EX, "order.#");
            channel.queueBind(FINANCE, EX, "order.payment.*");
            channel.queueBind(FAILURES, EX, "#.failed");
            channel.queueBind(SHIPPING, EX, "order.shipping.*");

            // 2. Register listener for unroutable messages.
            channel.addReturnListener(returned -> {
                System.out.println(
                    "UNROUTABLE key=" + returned.getRoutingKey() +
                    ", reason=" + returned.getReplyText());
            });

            // 3. Publish concrete routing keys.
            channel.confirmSelect();
            for (String routingKey : ROUTING_KEYS) {
                byte[] body = ("event:" + routingKey)
                    .getBytes(StandardCharsets.UTF_8);

                channel.basicPublish(
                    EX,
                    routingKey,                         // Publish routing key
                    true,                               // mandatory
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    body
                );
            }

            channel.waitForConfirmsOrDie(5_000);

            // 4. Read queues to verify (lab only, auto-ack).
            printAndDrain(channel, AUDIT);
            printAndDrain(channel, FINANCE);
            printAndDrain(channel, FAILURES);
            printAndDrain(channel, SHIPPING);
        }
    }

    private static void printAndDrain(Channel channel, String queue)
            throws Exception {
        int count = 0;
        GetResponse response;

        while ((response = channel.basicGet(queue, true)) != null) {
            count++;
            System.out.println(queue + " <- " +
                response.getEnvelope().getRoutingKey());
        }
        System.out.println(queue + " count=" + count);
    }
}
~~~

**Expected output with initially empty queues and no other consumers:**

~~~text
UNROUTABLE key=inventory.stock.changed, reason=NO_ROUTE

lab.routing.audit.orders count=5
lab.routing.finance.payments count=2
lab.routing.monitor.failures count=2
lab.routing.shipping.events count=1
~~~

Actual output may include lines listing each message before the count, and callback print timing depends on execution scheduling. What matters is the **counts matching the topology** and the callback for the unrouted key.

### 9.2. Takeaways from the Java API

| Call | Key parameter | Responsibility |
| --- | --- | --- |
| `exchangeDeclare(EX, TOPIC, true)` | No routing key | Creates exchange |
| `queueDeclare(name, ...)` | Queue name | Creates queue |
| `queueBind(queue, EX, "order.#")` | **Binding key** | Creates routing rule |
| `basicPublish(EX, "order.created", ...)` | **Routing key** | Publishes a message |
| `basicGet(queue, true)` | Does not use binding key to receive | Reads from selected queue |
| `getEnvelope().getRoutingKey()` | Delivery's routing key | Inspects original key delivered by broker |

A message entering a queue does not mean the consumer knows **which** binding key led the message there when multiple bindings match; the delivery envelope carries fields like exchange and routing key, rather than a standard "matched binding key" field.

### 9.3. Smoke Test Limitations

- `basicGet(..., true)` uses **AMQP auto-ack**: the broker considers the message received without waiting for the consumer to send an ACK after processing. Use only for lab observation; unsuitable for reliable processing.
- `waitForConfirmsOrDie` waits for **publisher confirms**: the broker confirms the publish; it does not prove the consumer has processed it.
- `mandatory=true` and a return callback detect messages not routed to any matching queue, except under alternative routing configurations like alternate exchanges. Both **return and confirm** must be considered when designing a system.
- The demo uses the same channel sequentially; do not share a single Java Client `Channel` across multiple threads publishing concurrently.
- Do not test on queues in live use; the example **drains** queues and ACKs immediately.

## 10. Spring AMQP: Bindings Declared in One Place, Routing Keys Passed on Send

With Spring Boot and the `spring-boot-starter-amqp` dependency, topology can be described with a `Declarables` bean.

### 10.1. Declaring Exchange, Queues, and Bindings

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RoutingTopologyConfiguration {
    @Bean
    Declarables routingTopology() {
        TopicExchange exchange =
            new TopicExchange("lab.routing.events", true, false);

        Queue audit = new Queue("lab.routing.audit.orders", true);
        Queue finance = new Queue("lab.routing.finance.payments", true);
        Queue failures = new Queue("lab.routing.monitor.failures", true);
        Queue shipping = new Queue("lab.routing.shipping.events", true);

        return new Declarables(
            exchange, audit, finance, failures, shipping,
            BindingBuilder.bind(audit).to(exchange).with("order.#"),
            BindingBuilder.bind(finance).to(exchange)
                .with("order.payment.*"),
            BindingBuilder.bind(failures).to(exchange).with("#.failed"),
            BindingBuilder.bind(shipping).to(exchange)
                .with("order.shipping.*")
        );
    }
}
~~~

The `BindingBuilder.bind(...).to(exchange).with(...)` calls define **binding keys**. This is topology configuration; they are not called again every time an event is sent.

### 10.2. Publisher Passes the Routing Key When Emitting Messages

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class CommerceEventPublisher {
    private final RabbitTemplate rabbit;

    CommerceEventPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public void orderPaymentFailed(String json) {
        rabbit.convertAndSend(
            "lab.routing.events",      // Exchange name
            "order.payment.failed",    // Routing key OF THIS PUBLISH
            json
        );
    }
}
~~~

`RabbitTemplate.convertAndSend(exchange, routingKey, object)` specifies the **exchange and routing key**. It does not know how many queues subscribers have created or which bindings will match.

If exchanges/queues/bindings are auto-declared by Spring `RabbitAdmin`, the connecting user must have sufficient configure/write/read permissions. With multi-instance apps, topology declarations must be **consistent**; an existing queue/exchange with the same name but different attributes can cause `PRECONDITION_FAILED`.

### 10.3. Consumer Reads by Queue Name, Not by Binding Key

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class CommerceEventListeners {
    @RabbitListener(queues = "lab.routing.audit.orders")
    public void onAudit(String payload) {
        System.out.println("AUDIT: " + payload);
    }

    @RabbitListener(queues = "lab.routing.finance.payments")
    public void onFinance(String payload) {
        System.out.println("FINANCE: " + payload);
    }
}
~~~

Listeners consume by **queue name**. They do not pass `order.#` or `order.payment.*` into `@RabbitListener(queues=...)`. Binding keys are declared separately in the topology.

With a Spring listener container at `acknowledge-mode=AUTO`, the framework normally ACKs when processing completes successfully per configuration; this is **not equivalent** to AMQP's `autoAck=true`, and ACK does not retroactively affect topic matching rules.

### 10.4. Detecting Unroutable Messages in Spring

Reference configuration:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: labpass-change-me
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

This is a **lab environment**; do not commit real passwords. For the application to **observe and handle** publisher returns, you must install a `RabbitTemplate.ReturnsCallback`, along with a `ConfirmCallback` or correlation-data future per your Spring AMQP version's API. Enabling the properties above **does not automatically create a failure-handling policy**.

Example callback setup on an existing `RabbitTemplate`:

~~~java
rabbitTemplate.setReturnsCallback(returned -> {
    System.err.println("Unroutable exchange=" +
        returned.getExchange() +
        ", routingKey=" + returned.getRoutingKey() +
        ", replyText=" + returned.getReplyText());
});

rabbitTemplate.setConfirmCallback((correlation, ack, cause) -> {
    if (!ack) {
        System.err.println("Broker NACK: " + cause);
    }
});
~~~

Callbacks belong to bean initialization; **do not re-register them on every request**. Maintain mapping via `CorrelationData` when multiple publishes are awaiting results, and handle asynchronously with retries/idempotency per business rules.

## 11. Message Not Routed: Where Is the Fault?

A publish can be valid even though **no queue matches**. When the routing key is `inventory.stock.changed` while all bindings filter for `order` or `failed`, the exchange has no path to a queue.

~~~mermaid
flowchart TD
    P["basic.publish"] --> X["Exchange"]
    X --> A{"Any queue matches binding?"}
    A -->|"Yes"| Q["Route message to matching queues"]
    A -->|"No"| ALT{"Alternate exchange configured?"}
    ALT -->|"Yes"| AE["Try routing via alternate exchange"]
    ALT -->|"No"| MAN{"mandatory=true?"}
    MAN -->|"Yes"| RET["Return basic.return: unroutable"]
    MAN -->|"No"| DROP["Message is not placed into any queue"]
~~~

The diagram illustrates the typical logic flow; an alternate exchange may route onward or still fail to reach a queue. Return details also depend on the alternate exchange and whether the message was routed to any queue.

### 11.1. Publisher Confirm Does Not Guarantee Routing to a Queue

A publisher confirm ACK indicates the broker confirmed the publish operation at the corresponding level. **It does not mean a consumer has ACKed**, nor does it always mean a queue received it. An unroutable message can still receive a broker confirm ACK.

When you need to detect **unroutable** messages, use `mandatory=true` with publisher return handling, or an alternate exchange/monitoring queue as required. Neither approach **replaces consumer business acknowledgements**.

### 11.2. States to Distinguish

| Symptom | Possible meaning | What to check |
| --- | --- | --- |
| `basicPublish` call succeeds | Client sent the request; no proof consumer processed it | Confirm/return |
| Publisher receives confirm ACK | Broker confirmed publish | Destination queues, mandatory return, consumer |
| Publisher receives `basic.return` | Message was not routed under mandatory mechanism | Exchange, routing key, binding, AE |
| Queue `Ready > 0` | Messages still waiting for consumers | Consumer count, processing |
| Queue `Unacked > 0` | Delivered but not yet ACKed by consumer | Prefetch, handler, errors |
| Consumer sends ACK | Delivery confirmed on consumer channel | Business idempotency/transaction if needed |
| Consumer NACK/reject | Message may be requeued or sent to DLX/dropped per flags and policy | Retry/DLQ |

## 12. Why Didn't the Message Reach the Expected Queue?

### 12.1. Wrong Exchange

The publisher sends to `commerce.events`, but the binding was created on `commerce.commands`. Even if the routing key matches, the message will not route via bindings on a different exchange.

If the exchange **does not exist**, the broker can close the channel with `404 NOT_FOUND` instead of silently dropping the message. Distinguish an existing wrong exchange from a completely missing exchange.

### 12.2. Wrong Routing Key or Segment Count

The topic binding is `order.payment.*`. The publisher sends `order.payment.gateway.failed`: **no match**, because after `order.payment` there are **two segments** rather than one.

A binding `order.#` would match `order.payment.gateway.failed`, but that might be overly broad for the business logic. Decisions must be based on the contract rather than changing every pattern to `#` just to "fix the bug".

### 12.3. Confusing Direct with Topic

A binding `order.*` on a **direct exchange** is just an exact-match string and does not match `order.created`. Check the exchange type in the Management UI before changing the pattern.

### 12.4. Wrong Virtual Host or Permissions

An exchange/binding/queue in vhost `/team-a` does not automatically exist in vhost `/team-b`. A publisher logging into the right broker using the wrong vhost sees a different topology and fails to route as expected.

Additionally, a user may lack publish, bind, or consume permissions. Distinguish `ACCESS_REFUSED` permission errors from valid scenarios with no matching bindings.

### 12.5. Queue Is Being Drained Immediately by Consumers

The target queue may have received the message, yet `Ready` returns to 0 very quickly because a consumer processed and ACKed it. Check consumer count, deliveries/acks rates, `Unacked`, and application logs. Do not conclude "routing key didn't match" simply because no messages are waiting.

### 12.6. TTL, Max-Length, Dead-Letter, or Queue No Longer Exists

A message can reach the queue and then expire via TTL, be drop-head/rejected under a queue length policy, or be NACKed and dead-lettered. Exclusive/auto-delete queues can also disappear based on consumer/connection lifecycle. When verifying routing, confirm the **existence of the queue, bindings, policies, and consumers** at publish time.

## 13. Bindings Are Topology: Changes Must Be Managed Explicitly

The routing key is part of the contract between producer and subscriber. Changing a key can cause a group of subscribers to stop receiving events.

### 13.1. Designing a Routing Key Convention

Example:

~~~text
<domain>.<component>.<event>

order.payment.authorized
order.payment.failed
order.shipping.created
inventory.stock.changed
~~~

Benefits:

- Each segment has a stable meaning.
- Topic bindings are readable and predictable.
- Adding new events can stay compatible with consumers interested by domain.
- Monitoring by message type and chosen queues is convenient.

Standardize on lowercase, dots, and depth, and avoid embedding PII/secrets in routing keys. AMQP 0-9-1 limits routing keys to **255 bytes**. Changing `order.payment.failed` to `order.payment.gateway.failed` is not a harmless edit if a consumer uses the binding `order.payment.*`.

### 13.2. Who Is Allowed to Modify Bindings?

In large systems, subscribers often own their **queues and bindings**, while a platform team controls exchange/vhost rules. Ownership splits vary by organization. What must be preserved is:

- Formal contract documentation.
- Topology managed through consistent config apps or IaC.
- Restricting ad-hoc binding creation/removal in production.
- Impact checks when changing patterns or renaming routing keys.
- Least-privilege permissions for configure/write/read operations.

A new `#` binding can pull all exchange traffic into a queue, causing backlog and exposing unintended data to a subscriber. **Bindings are not an authentication or per-tenant data authorization mechanism.**

### 13.3. Exchange-to-Exchange Bindings

RabbitMQ also supports **exchange-to-exchange bindings**. Routing can then traverse multiple exchanges before reaching a queue. Even with a more complex topology, the basic rule holds: the publisher supplies the routing key **at publish time**, and the bindings in the graph define the possible receiving paths.

Do not assume there is only a single direct link from exchange to queue when analyzing production systems; inspect the full topology graph.

## 14. Dead-Letter Routing Keys and Retries Can Trigger New Routes

When a consumer NACKs/rejects a message with `requeue=false`, the message can be dead-lettered to a **dead-letter exchange (DLX)** if configured on the queue. The DLX performs routing **like any exchange**, using the routing key designated for dead-lettering.

Example:

~~~text
Publisher:
  exchange = orders.commands
  routingKey = order.reserve

Work queue:
  orders.reserve.work
  DLX = orders.dead-letter
  dead-letter routing key = order.reserve.failed

Dead-letter exchange (topic):
  orders.dead-letter --[order.#.failed]--> orders.errors
~~~

Initially the publisher sends key `order.reserve`. Upon dead-lettering, a corresponding `x-dead-letter-routing-key`/policy configuration can **set a different routing key** for the internal republish to the DLX. Without an override, the broker normally keeps the original routing key per dead-letter rules.

**Do not confuse the two stages:** The routing key of the **initial publish** and the routing key used **when dead-lettering** can differ. Binding a DLQ must match the key that actually enters the DLX, not an assumption that every failed message has a `failed` suffix.

### 14.1. Retry Queues and TTL

One retry pattern uses a delay queue with TTL and a DLX to route messages back to the work exchange. At each hop, the binding key must match the routing key used on that hop. Moving to a new exchange while keeping the wrong routing key can prevent messages from returning to the work queue.

You must have retry limits, backoff, and DLQ handling to avoid infinite loops. Publisher confirms and consumer ACKs remain separate reliability mechanisms; that is not the binding key's job.

### 14.2. Quorum Queues and Load Limits

Topic/direct exchanges determine **destination queues**, regardless of whether a queue is classic or quorum. Quorum queues have their own replication mechanism, read/write overhead, and limits. An overly broad binding pulling unnecessary messages into a quorum queue can increase replication traffic, disk I/O, and confirm latency.

If one message is routed to three queues, the broker must maintain logical deliveries for three queues. Do not take "one publish" as proof that the overall system incurs the cost of only one copy of the data.

## 15. Observing Topology and Verifying with Management UI/CLI

### 15.1. Management UI

If the RabbitMQ Management Plugin is running at `http://localhost:15672`:

1. Go to **Exchanges** and check the name and **type** of the exchange you plan to publish to.
2. Open the exchange details and view bindings to queues or other exchanges.
3. Go to **Queues and Streams** and verify the destination queues actually exist.
4. Publish a test message with a specific routing key on the exchange.
5. Observe `Ready`, `Unacked`, consumer count on the queues, and/or use **Get messages**.
6. Also check queues that should **not** receive the message — an important step for spotting overly broad bindings.

For business-critical messages, do not casually use **Get messages with auto-ack** in production; doing so removes messages from the queue without going through the real consumer.

### 15.2. RabbitMQ CLI

If the broker runs via Docker Compose with service `rabbitmq`:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_exchanges name type durable
docker compose exec rabbitmq rabbitmqctl list_bindings source_name destination_name routing_key
docker compose exec rabbitmq rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
~~~

Results depend on the selected vhost; specify the right vhost if the app does not use `/`. Some field/command names may vary by version; consult `rabbitmqctl` help when needed.

### 15.3. Structured Logging at Publisher and Consumer

Publishers should log **essential metadata**, not the entire payload:

~~~text
eventId=evt-382
exchange=commerce.events
routingKey=order.payment.failed
messageId=msg-129
correlationId=req-12
publisher=order-service
~~~

Consumers can log:

~~~text
queue=finance.payments
receivedExchange=commerce.events
receivedRoutingKey=order.payment.failed
deliveryTag=51
redelivered=false
consumer=finance-worker-2
~~~

**There is no default "matched binding" field in the delivery envelope.** To understand "why this message reached this queue", inspect the binding graph at the time of delivery or deduce it from the corresponding topology/version. Keys and correlation IDs aid tracing, but do not replace authentication/authorization.

## 16. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Publishers send binding keys." | Publishers send **routing keys**; binding keys are declared on the topology |
| "The routing key must equal the queue name." | Only with the **default exchange** is this the way to route directly to a queue |
| "One routing key goes to only one queue." | One routing key can match **multiple bindings** and enter multiple queues |
| "One queue with two matching bindings gets two copies." | One publish creates only **one logical copy** in the same queue |
| "Direct exchanges interpret `order.*` as a wildcard." | Direct performs **exact** matching; wildcards belong to topic |
| "Fanout filters by binding key." | Fanout ignores routing/binding keys when deciding destinations |
| "Topic routes based on the JSON body." | Topic uses the **routing key** and binding patterns |
| "Headers exchanges use the routing key." | Headers exchanges rely on **headers and binding arguments** |
| "A publisher confirm ACK proves a consumer ACKed." | These are **two different kinds of acknowledgements** |
| "Seeing no Ready messages means the binding is wrong." | Consumers may have consumed them, or TTL/DLX/overflow took effect |
| "Setting key `*.failed` on the publisher sends all failures." | Wildcards are **binding pattern** syntax, not a publisher broadcast request |
| "Renaming a routing key is just cosmetic." | It can break compatibility with bindings and subscribers |
| "Changing bindings has no performance impact." | Broader bindings can increase fanout, backlog, disk/network, and replication |

## 17. Hands-On Exercise: Predict First, Run After

### 17.1. Scenario

You have topic exchange `lab.routing.events` with four bindings:

~~~text
Q_A <- order.*
Q_B <- order.#.failed
Q_C <- *.created
Q_D <- #
~~~

Predict which queues receive each routing key below:

| Routing key | Q_A | Q_B | Q_C | Q_D |
| --- | :---: | :---: | :---: | :---: |
| `order.created` | ? | ? | ? | ? |
| `order.failed` | ? | ? | ? | ? |
| `order.payment.failed` | ? | ? | ? | ? |
| `inventory.created` | ? | ? | ? | ? |
| `order.payment.created` | ? | ? | ? | ? |

**Answer:**

| Routing key | Q_A | Q_B | Q_C | Q_D |
| --- | :---: | :---: | :---: | :---: |
| `order.created` | ✅ | ❌ | ✅ | ✅ |
| `order.failed` | ✅ | ✅ | ❌ | ✅ |
| `order.payment.failed` | ❌ | ✅ | ❌ | ✅ |
| `inventory.created` | ❌ | ❌ | ✅ | ✅ |
| `order.payment.created` | ❌ | ❌ | ❌ | ✅ |

Explanation: `order.*` has exactly two segments; `order.#.failed` also matches `order.failed` because `#` can match 0 segments; `*.created` matches exactly two segments; `#` matches every routing key.

### 17.2. Lab Procedure

1. Start a lab RabbitMQ instance via Docker/Compose without touching production brokers.
2. Create topic exchange `lab.routing.events`.
3. Create four separate queues (e.g., `lab.route.A` through `lab.route.D`) and bind them per the table.
4. Publish one message per key with a body containing the routing key itself.
5. Observe the **Ready** count on each queue with no consumers running.
6. Try adding another matching binding to **Q_A** and re-publish; verify Q_A does not get an extra duplicate copy just because two bindings matched.
7. Try publishing `unknown.event` with `mandatory=true` in a topology **without the `#` binding** to observe the return (keeping `#` will route every key).
8. Try switching to a direct exchange in **another lab exchange**; verify whether `order.*` still matches `order.created`.
9. Record results; explain discrepancies against predictions if consumers, TTL, queue overflow, or DLX are active.

### 17.3. Results Report

| Publish exchange | Routing key | Binding key | Predicted queue | Actual queue |
| --- | --- | --- | --- | --- |
| `lab.routing.events` | `order.created` | `order.*` | Q_A | … |
| `lab.routing.events` | `order.payment.failed` | `order.#.failed` | Q_B | … |
| `lab.routing.events` | `inventory.created` | `*.created` | Q_C | … |
| `lab.routing.events` | `order.payment.created` | `#` | Q_D | … |

Do not enter real data, account numbers, or secrets into payloads when testing via the Management UI.

## 18. Self-Check Questions and Checklist

### 18.1. Questions

1. In which AMQP operation is a routing key passed, and in which operation is a binding key passed?
2. If two different queues bind the same `payment.failed` on a direct exchange, how many logical deliveries does one publish create?
3. Why can `order.*` match on a topic exchange, yet not match `order.created` on a direct exchange?
4. With `order.#`, does a routing key containing only `order` match?
5. Does adding another matching binding to the **same queue** create duplicate messages?
6. Why does the consumer only need `queues="finance.payments"` rather than passing `order.payment.*`?
7. When does a routing key equal to the queue name deliver a message to the queue without declaring an explicit binding?
8. Can you conclude from a publisher confirm ACK that the message was routed and processed by a consumer?
9. When dead-lettering, under which configuration can the routing key change?
10. What security and performance risks arise when binding a queue with `#` on a shared exchange?
11. When no Ready messages appear, in what order would you check vhost, exchange type, bindings, consumers, and TTL/DLX?
12. Why must changing a publisher's naming convention be coordinated with subscribers?

### 18.2. Pre-Production Checklist

- [ ] Defined naming contract for **exchange names** and **routing keys**.
- [ ] Identified **owners** for each queue/binding; topology declarations are controlled.
- [ ] Tested both **matching** and **non-matching** binding cases.
- [ ] Verified direct/topic/fanout/headers uses the intended algorithm.
- [ ] Evaluated the impact when one publish routes to multiple queues, especially quorum queues.
- [ ] Defined policy for handling **unroutable** messages when required by business logic.
- [ ] Implemented publisher confirms, consumer ACK/NACK, bounded retries, and DLQ.
- [ ] Implemented idempotency in consumers or the business layer for retries/redeliveries.
- [ ] Monitored queue ready/unacked counts, backlog bytes, publish/ack rates, and channel errors.
- [ ] Not using routing keys/binding keys as an authentication or data-hiding mechanism.
- [ ] Tested compatibility and rollout procedures when changing routing keys/bindings.

## 19. Summary

**A routing key** is the value chosen by the publisher **on each publish**. **A binding key** is the condition declared in the **topology** to connect an exchange to a queue or another exchange. Exchanges use them according to the **exchange type's** algorithm:

- **Direct:** binding key must equal routing key.
- **Topic:** concrete routing key is matched against binding patterns with `*`, `#`.
- **Fanout:** ignores routing key to send to all bound queues.
- **Headers:** matches headers per binding arguments.
- **Default exchange:** a special direct exchange using the **queue name** as the default binding key.

One publish can reach **multiple queues**; consumers read messages **from queues**, not from bindings. If no queue matches, publishers must handle unroutable cases when business requirements demand it. Publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum replication, and security are separate layers of responsibility that cannot be replaced by simply choosing the "right" routing key.

### References

- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — AMQP 0-9-1 Concepts](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Tutorial 4: Routing (Java)](https://www.rabbitmq.com/tutorials/tutorial-four-java)
- [RabbitMQ — Tutorial 5: Topics (Java)](https://www.rabbitmq.com/tutorials/tutorial-five-java)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [Spring AMQP — Broker Configuration](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — Reference Documentation](https://docs.spring.io/spring-amqp/reference/)
