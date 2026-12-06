# Default Exchange and Queue-Name Routing Mechanism in RabbitMQ

## 1. Lesson Objectives

In RabbitMQ, **publishers send messages to an exchange**, and the exchange decides which queue a message goes to. However, many Java or Spring AMQP examples simply call `basicPublish("", queueName, ...)` or `convertAndSend(queueName, message)` and still manage to send messages. The mechanism behind this is the **default exchange**.

This lesson belongs to the **Exchange** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. After this lesson, you will be able to:

- Explain why a publisher can "send directly to a queue" even though AMQP 0-9-1 still uses an exchange.
- Identify the **exchange name**, **routing key**, and **binding key** when using the default exchange.
- Predict which queue a message will go to, and what happens if the queue does not exist.
- Write send/receive examples with the RabbitMQ Java client and Spring AMQP.
- Distinguish the default exchange from a **custom-declared direct exchange**, and know when to switch to an explicit exchange and binding model.
- Relate routing to publisher confirms, consumer acknowledgements, retries, dead-lettering, load limiting, and security when running applications in production.

Running example: **Order Service** creates an `order.created` message and wants to hand off processing to **Billing Service** via a queue named `billing.orders.q`. The simplest approach is to use the default exchange with a routing key **identical to** `billing.orders.q`.

> This lesson uses the **AMQP 0-9-1** protocol. The `basicPublish`, `queueDeclare`, and `RabbitTemplate` APIs belong to the RabbitMQ Java client/Spring AMQP. Protocols such as AMQP 1.0, MQTT, STOMP, and RabbitMQ Streams have their own API models.

## 2. What Is the Default Exchange?

The **default exchange** is a **special direct exchange** pre-created by RabbitMQ in every virtual host (vhost). According to AMQP 0-9-1, it has three important characteristics:

1. **Always available**: applications do not need to call `exchangeDeclare` to create it.
2. **Its exchange name is the empty string** `""` in publish calls. This is the actual API name, not the word `default`, `amq.direct`, or the queue name.
3. **Every newly declared queue automatically gets a binding to the default exchange**, with a **binding key equal to the queue name**.

For example, after creating the queue `billing.orders.q`, RabbitMQ provides an equivalent routing path:

```text
Exchange:     ""                (default exchange, type direct)
Binding key:  "billing.orders.q"
Destination:  queue "billing.orders.q"
```

When a publisher sends to exchange `""` with routing key `"billing.orders.q"`, the message is routed to queue `billing.orders.q`. The exchange still exists and performs routing inside the broker; the publisher **does not connect directly to the queue**.

```mermaid
flowchart LR
    P["Order Service<br/>publisher"] -->|"basicPublish(exchange = \"\",<br/>routingKey = \"billing.orders.q\")"| E["Default exchange<br/>name = \"\"<br/>type = direct"]
    E -->|"implicit binding key<br/>billing.orders.q"| Q["billing.orders.q<br/>queue"]
    Q -->|"deliver"| C["Billing Service<br/>consumer"]
```

This is the full technical phrasing of "sending directly to a queue": **publishing through the default exchange, using the queue name as the routing key**.

### Distinguishing Four Common Names

| Name/Value | Which Component Does It Belong To? | Example | Effect |
| --- | --- | --- | --- |
| `exchange` | AMQP publish target | `""` | Selects the default exchange |
| `routingKey` | Parameter of `basic.publish` | `billing.orders.q` | Compared against the binding key |
| `bindingKey` | Exchange → queue link key | `billing.orders.q` (automatic) | **Exact** matching rule of a direct exchange |
| `queueName` | Queue name on the broker | `billing.orders.q` | Destination that stores/distributes the message |

For the default exchange, the **routing key matches the queue name** because RabbitMQ creates the binding key that way. With other exchanges, the routing key and queue name **do not necessarily have to match**.

## 3. Routing Rule: Exact Queue Name Matching

Suppose three queues exist in the same vhost:

```text
billing.orders.q
shipping.orders.q
audit.events.q
```

Each queue has an automatic link to the default exchange:

```mermaid
flowchart LR
    X["Default exchange<br/>name = \"\""]
    X -->|"billing.orders.q"| B["billing.orders.q"]
    X -->|"shipping.orders.q"| S["shipping.orders.q"]
    X -->|"audit.events.q"| A["audit.events.q"]
```

The routing results will be as follows:

| Routing Key When Publishing to `""` | Receiving Destination | Why? |
| --- | --- | --- |
| `billing.orders.q` | Queue `billing.orders.q` | Name matches the automatic binding key |
| `shipping.orders.q` | Queue `shipping.orders.q` | Name matches the automatic binding key |
| `audit.events.q` | Queue `audit.events.q` | Name matches the automatic binding key |
| `billing.orders` | **No queue**, if no queue has this exact name | Does not match `billing.orders.q` |
| `orders.*` | **No queue**, unless a queue is actually named `orders.*` | The default exchange is **direct**, not topic |
| `order.created` | Queue `order.created`, **if** that queue exists | Does not route by event semantics |

There are no `*` or `#` wildcards with topic semantics when sending through the default exchange. The routing key is treated as **a string requiring an exact match** with the queue name. It also does not inspect `BasicProperties.type`, `messageId`, or JSON content to decide the destination.

### Creating the Queue Is When the Binding Appears Automatically

In the Java client:

```java
channel.queueDeclare("billing.orders.q", true, false, false, null);
```

After successful declaration, this queue has a routing path through the default exchange **without needing to add** `queueBind(...)`.

This holds true for queues with application-chosen names as well as server-named queues generated by RabbitMQ. With a server-named queue:

```java
String generatedName = channel.queueDeclare(
        "", false, true, true, null).getQueue();

channel.basicPublish("", generatedName, null, "hello".getBytes());
```

RabbitMQ returns the actual queue name; the publisher uses **that exact returned value** as the routing key. The exclusive/auto-delete queue in the example above has a temporary lifecycle and is not suitable for durable data storage after the connection closes.

### Each Vhost Has Its Own Default Exchange

Vhost `/` and vhost `/orders` are two independent topology namespaces. If `billing.orders.q` is only declared in `/orders`, a publisher connected to vhost `/` **cannot send to that queue** via `/`’s default exchange.

```text
Vhost "/"                       Vhost "/orders"
  exchange ""                      exchange ""
  queue "audit.events.q"           queue "billing.orders.q"
```

There is no automatic cross-vhost path. Broker network address, access permissions, virtual host, and queue name must all be correct when configuring publishers/consumers.

## 4. Is the Default Exchange a Regular Direct Exchange?

In terms of **routing key matching rules**, the default exchange is a direct exchange. However, how bindings are managed differs from a direct exchange created by an application:

| Characteristic | Default Exchange `""` | Named Direct Exchange, e.g. `orders.direct` |
| --- | --- | --- |
| Pre-created | **Yes** in every vhost | Must be declared or provisioned via admin tools |
| Name | Empty string `""` | Application-chosen name |
| Type | `direct` | `direct` |
| Binding to queues | **Automatic** by queue name | **Explicitly declared** with a binding key |
| Can add/remove bindings via API | Do not manually bind/unbind the default exchange; RabbitMQ rejects this operation | Can call `queueBind`/`queueUnbind` subject to permissions |
| Routing key must equal queue name | **Yes** to follow the automatic binding | **No**: can use `orders.created` to reach `billing.orders.q` |
| Used for multiple independent subscribers | Each subscriber needs to know the specific destination queue or publisher sends multiple times | A single publish can reach multiple queues bound with the same key |
| Coupling between publisher and topology | Publisher needs to know queue names | Publisher can know only the logical exchange/routing key |

**Note:** Do not call `channel.exchangeDeclare("", "direct", ...)`, `channel.queueBind(queue, "", key)`, or `queueUnbind(..., "", ...)` to manage the default exchange. The broker already manages this exchange and its bindings automatically. RabbitMQ does not allow manual bind/unbind operations on the default exchange.

If you need to control bindings in code, configure policies, or support multi-destination models, use a named exchange.

### The Default Exchange Is Not the Same as `amq.direct`

RabbitMQ also pre-creates several system exchanges such as `amq.direct`, `amq.fanout`, and `amq.topic`. They are **different** from the default exchange `""`. Do not replace `""` with `"amq.direct"` unless you have explicitly configured appropriate bindings for your intended destination.

## 5. When the Queue Name Is Wrong or the Queue Does Not Exist Yet

This is the most important point when using the default exchange: **being able to publish to exchange `""` does not mean the message entered a queue**.

Suppose the existing queue is `billing.orders.q`, but the publisher sends:

```java
channel.basicPublish(
        "", "billing.order.q", null, payload); // Wrong: missing 's'
```

No automatic binding matches the routing key `billing.order.q`. The message becomes **unroutable**.

### 5.1. Default: `mandatory=false`

With a normal AMQP 0-9-1 publish, `mandatory` defaults to `false`. If there is no matching queue, the broker **drops the message** according to default semantics, unless the exchange has an applicable alternate routing path.

This means:

- The `basicPublish` call in Java may return successfully on the client side.
- The publisher may receive a **publisher confirm ACK** from the broker, even when the message did not reach any queue.
- The consumer will have no message to process.

Therefore, **a publisher confirm does not by itself prove that the message was routed to a queue**.

### 5.2. Requesting Returns with `mandatory=true`

When publishing with `mandatory=true`, RabbitMQ sends **`basic.return`** if no queue receives the message; the client must register a listener/callback to receive this notification.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ default exchange
    participant Q as billing.orders.q
    P->>B: basic.publish(exchange="",<br/>routingKey="billing.order.q", mandatory=true)
    B--xQ: No binding matches queue name
    B-->>P: basic.return (NO_ROUTE, payload)
    B-->>P: publisher confirm basic.ack
    Note over P: ACK confirms broker processed publish<br/>does not mean message reached queue
```

With publisher confirms enabled, if a `mandatory=true` publish is unroutable, the broker sends `basic.return` **before** the corresponding publisher confirm. Clients should coordinate both the returns callback and confirm tracking to handle routing failures.

**Do not retry the same wrong routing key indefinitely**: if the queue does not exist, repeated retries will keep failing. Usually you need to fix the topology/queue name, alert operations, or write to an appropriate error-storage flow.

### 5.3. Publishing to a Non-Existent Exchange Is a Different Error

- **Exchange `""` is always provided by RabbitMQ** in a vhost, so you won't hit an "exchange does not exist" error when specifying the empty string properly.
- **A named exchange that hasn't been declared** is a different case: publishing to it typically causes a **channel error** and closes the channel.
- **An existing exchange whose routing key matches no binding** is a routing failure; the channel may remain open, while the message is returned/dropped depending on `mandatory`.

Distinguishing these three cases helps diagnose issues accurately instead of just saying "RabbitMQ didn't receive the message."

## 6. Java Client Example: Publishing via the Default Exchange

The example uses `com.rabbitmq:amqp-client`, Java 17+, and RabbitMQ running at `localhost:5672`. You can add the following dependency to Maven (the version is illustrative; use a version compatible with your project):

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.25.0</version>
</dependency>
```

Create the `DefaultExchangeDemo` class with the following code:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class DefaultExchangeDemo {
    private static final String QUEUE = "demo.default.orders.q";
    private static final String MISSING_QUEUE = "demo.default.missing.q";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        // If your lab has a specific user/vhost, add setUsername,
        // setPassword, and setVirtualHost accordingly.

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // 1. Create a durable queue. RabbitMQ automatically creates binding
            //    default exchange "" -> queue name as binding key.
            channel.queueDeclare(QUEUE, true, false, false, null);

            // 2. Enable publisher confirms and track returns.
            channel.confirmSelect();
            CountDownLatch returned = new CountDownLatch(1);
            channel.addReturnListener(
                    (replyCode, replyText, exchange, routingKey,
                     properties, body) -> {
                        System.out.println(
                                "RETURN code=" + replyCode
                                + ", reason=" + replyText
                                + ", exchange='" + exchange + "'"
                                + ", routingKey=" + routingKey);
                        returned.countDown();
                    }
            );

            // 3. Send via default exchange; routing key = queue name.
            String payload = "order-created:ORD-1042";
            channel.basicPublish(
                    "", QUEUE, true,
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    payload.getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Publish confirmed to routingKey=" + QUEUE);

            // 4. Fetch the message from the queue to demonstrate the target.
            //    In real services, consumers should register basicConsume.
            GetResponse delivery = channel.basicGet(QUEUE, false);
            if (delivery == null) {
                throw new IllegalStateException(
                        "Expected message in " + QUEUE);
            }

            String received = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);
            System.out.println("Received body=" + received);
            System.out.println("Delivery exchange='"
                    + delivery.getEnvelope().getExchange() + "'");
            System.out.println("Delivery routingKey="
                    + delivery.getEnvelope().getRoutingKey());

            // Manual acknowledgement after successful processing.
            channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);

            // 5. Try publishing to a non-existent queue name.
            //    DO NOT declare MISSING_QUEUE in this experiment.
            channel.basicPublish(
                    "", MISSING_QUEUE, true,
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    "unroutable".getBytes(StandardCharsets.UTF_8));

            // The broker can ACK the publish even though it just sent basic.return.
            channel.waitForConfirmsOrDie(5_000);

            if (!returned.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Expected basic.return: verify that "
                        + MISSING_QUEUE + " does not exist");
            }
        }
    }
}
```

### Step-by-Step Explanation

1. **`queueDeclare(QUEUE, true, false, false, null)`** creates a durable, non-exclusive, non-auto-delete queue. The automatic binding to the default exchange appears along with the queue.
2. **`channel.basicPublish("", QUEUE, true, ...)`** selects the default exchange (empty string), uses the queue name as the routing key, and sets `mandatory=true`.
3. **`MessageProperties.PERSISTENT_TEXT_PLAIN`** sets persistent mode on the message; combine with durable queues and publisher confirms to support durability. This **does not confirm that a consumer has processed it**.
4. **`basicGet(..., false)`** retrieves a message without auto-ack; `basicAck` lets the broker remove the message after processing.
5. **`delivery.getEnvelope().getExchange()`** lets you observe the actual exchange in the delivery; when routed via the default exchange, its value is `""`.
6. **`MISSING_QUEUE`** intentionally differs from any existing queue. The broker sends `basic.return`; the subsequent wait for confirm can still succeed because the publish was handled by the broker.

**Expected output** (abbreviated):

```text
Publish confirmed to routingKey=demo.default.orders.q
Received body=order-created:ORD-1042
Delivery exchange=''
Delivery routingKey=demo.default.orders.q
RETURN code=312, reason=NO_ROUTE, exchange='', routingKey=demo.default.missing.q
```

Code `312` corresponds to `NO_ROUTE` in AMQP 0-9-1. The log print order of callbacks should not be relied upon as a business confirmation protocol.

**Condition for clean re-runs:** Run with an empty demo queue without old messages and ensure `demo.default.missing.q` **has not been created**. If you run it multiple times, the durable queue `demo.default.orders.q` might retain unconsumed messages from previous runs; `basicGet` will retrieve the first available message. Use a dedicated queue, check `messageId`, or clean up test data in a controlled manner for deterministic results.

## 7. Standalone Java Consumer: Receiving from a Queue, Not from an Exchange

In real applications, the publisher and consumer are usually two separate processes. The consumer only needs to know the **queue** it is responsible for and register `basicConsume`; it does not subscribe directly to the default exchange.

Example:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public class BillingConsumer {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        Connection connection = factory.newConnection();
        Channel channel = connection.createChannel();

        channel.queueDeclare(
                "billing.orders.q", true, false, false, null);
        channel.basicQos(10); // Prefetch: at most 10 unacked deliveries.

        channel.basicConsume(
                "billing.orders.q",
                false, // Manual ack.
                (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope().getDeliveryTag();
                    try {
                        String text = new String(
                                delivery.getBody(), StandardCharsets.UTF_8);

                        // In practice: validate, idempotency, write to database.
                        System.out.println("Process " + text);
                        channel.basicAck(tag, false);
                    } catch (Exception ex) {
                        // Do not requeue infinitely in real systems.
                        // With a configured DLX, false can dead-letter.
                        channel.basicNack(tag, false, false);
                    }
                },
                consumerTag -> {
                    System.out.println("Consumer cancelled: " + consumerTag);
                }
        );

        System.out.println("Waiting for messages on billing.orders.q");
        // The application stays alive until stopped by the operator.
        // On shutdown, close the channel and then the connection cleanly.
    }
}
```

This is a listener illustration; the connection/channel lifecycle should be managed by a long-lived component in a production service. When the application exits or the connection fails, the consumer subscription disappears. The queue remains if declared durable and not deleted by policy.

The `basicQos(10)` line throttles the number of **unacked** deliveries; it does not alter the mapping from routing key to queue. Quorum queues, retries, and dead-lettering also change storage/failure-handling policies on the queue side, without changing the initial routing rule of the default exchange.

## 8. Spring AMQP: `RabbitTemplate` Sending by Queue Name

Spring AMQP has a concise API because `RabbitTemplate` uses the default exchange when no other exchange is configured. To avoid confusion if the template has already been configured with its own default exchange, you can **explicitly pass `""`**.

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;

@Configuration
class RabbitQueues {
    @Bean
    Queue billingOrdersQueue() {
        return new Queue("billing.orders.q", true);
    }
}

@Service
class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    void send(String orderId) {
        // Exchange = ""; routing key = queue name.
        rabbitTemplate.convertAndSend(
                "", "billing.orders.q", "order.created:" + orderId);
    }
}

@Component
class BillingListener {
    @RabbitListener(queues = "billing.orders.q")
    public void onOrderCreated(String payload) {
        // Validate data and process business logic.
        System.out.println("Billing received " + payload);
    }
}
```

When Spring Boot uses `spring-boot-starter-amqp`, a `Queue` bean is typically declared with the broker via Spring's automatic `RabbitAdmin` mechanism, if enabled and the connection has configure permissions. When the queue is created, RabbitMQ automatically adds the binding to the default exchange. No `DirectExchange` bean or `Binding` bean is needed in this case.

Distinguish between these two calls:

```java
// Relies on the default exchange configured on RabbitTemplate.
rabbitTemplate.convertAndSend("billing.orders.q", message);

// Always explicitly specifies the empty-named AMQP default exchange.
rabbitTemplate.convertAndSend("", "billing.orders.q", message);
```

If `RabbitTemplate` has been configured with `exchange = "orders.events"`, the overload passing only the routing key can use **`orders.events`** instead of the default exchange. Therefore, in code susceptible to configuration changes, the **three-parameter** form is clearer when intentionally using the default exchange.

### Catching Unroutable Errors with Spring

In Spring Boot, you can enable publisher returns and mandatory:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Then configure `RabbitTemplate.ReturnsCallback` to record publishes with no matching queue, combined with `ConfirmCallback` or `CorrelationData` if the business also needs to track confirms. The [Spring AMQP: Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template-confirms.html) documentation explains the callback lifecycle in detail.

**`mandatory` and publisher returns do not auto-create queues**. If the routing key is a non-existent queue name, the application must handle the returned result, fix the queue name, or add an appropriate data-preservation mechanism.

## 9. When to Use the Default Exchange vs. a Custom Named Exchange?

The default exchange is very useful when the publisher **knows the exact destination queue**, only needs to hand off to that queue, and the topology is simple.

| Need | Default Exchange `""` | Custom Named Exchange |
| --- | --- | --- |
| Send directly to a queue with a known name | Very convenient | Possible, but requires a binding |
| "Hello World" demos and point-to-point communication with fixed target | Simple, minimal configuration | Can be over-configured |
| Multiple services need the same event | Publisher must know each queue / send multiple messages | One publish can fan out to multiple queues |
| Rename a queue without modifying the publisher | Inconvenient | Can change the binding while keeping the logical routing key |
| Pattern routing like `orders.*`, `orders.#` | Not supported with wildcard semantics | Use a **topic exchange** |
| Broadcast routing to all subscribers | No equivalent fanout mechanism | Use a **fanout exchange** |
| Routing by header metadata | Does not inspect headers | Use a **headers exchange** if appropriate |
| Maintain/deploy bindings with IaC | Automatic binding by queue name | Bindings are explicitly managed |
| Event-driven architecture with independent consumers | Couples publisher to specific queue | Publisher couples to event type/routing key, less dependent on queue names |

### Example of Switching to a Named Direct Exchange

Instead of letting the publisher know `billing.orders.q`, you can create an exchange named `orders.events` and a binding:

```java
channel.exchangeDeclare("orders.events", "direct", true);
channel.queueDeclare("billing.orders.q", true, false, false, null);
channel.queueBind(
        "billing.orders.q", "orders.events", "orders.created");

channel.basicPublish(
        "orders.events", "orders.created", null, payload);
```

Here the routing key is **`orders.created`**, not the queue name. If you add `audit.orders.q` with the same binding key, each queue can receive a copy of the same publish. This is the key difference when a system grows to multiple subscribers.

### Trade-Offs to Consider

**Coupling:** With the default exchange, renaming a queue usually requires modifying the publisher or adding a transition phase. If multiple applications need to consume the same event, the publisher should not have to know the names of all consumer queues.

**Access permissions:** RabbitMQ checks operation permissions on exchanges/queues per vhost and user configuration. Do not assume "just knowing the queue name" grants permission to send. The broker still enforces authentication/authorization; applications must protect connection credentials with TLS and proper secrets management.

**Durability:** Choosing an exchange does not determine whether messages are stored durably. Check durable/quorum queues, message persistence, publisher confirms, consumer acknowledgements, idempotency, and network error handling.

## 10. Monitoring and Inspecting on the Broker

You can use the RabbitMQ Management UI or the following administrative commands (assuming commands run on a machine/container with RabbitMQ tools and appropriate permissions):

```bash
# List exchanges in the default vhost, including the empty-named exchange.
rabbitmqctl list_exchanges -p / name type durable

# Check queues and waiting message counts.
rabbitmqctl list_queues -p / name durable messages_ready messages_unacknowledged

# View bindings; routing paths of the default exchange are broker-managed.
rabbitmqctl list_bindings -p / source_name destination_name destination_kind routing_key
```

In the Management UI, some screens label the empty-named exchange **"(AMQP default)"** or an equivalent display text. When programming, you must still use `""`, not that display label string.

To verify the path, follow this sequence:

1. Declare the `billing.orders.q` queue and verify it appears in the correct **vhost**.
2. Publish via `""` with routing key `billing.orders.q`.
3. Observe `messages_ready` increase if there is no consumer, or verify the consumer received/acked it if running.
4. Verify `delivery.getEnvelope().getExchange()` returns the empty string and the routing key keeps the queue name value.
5. Publish to a non-existent queue name with `mandatory=true`, confirm `basic.return` arrives, and distinguish it from the publisher confirm.
6. Try a **custom named exchange** if you want to compare when the binding key differs from the queue name.

### Common Pitfalls

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `basicPublish("", "billing.orders.q", ...)` shows no message | Queue not created, wrong name/vhost, or consumer already fetched and acked | Check queue/vhost, ready/unacked counts, returns, and logs |
| Publisher receives confirm ACK but consumer receives nothing | Message may be **unroutable**; confirm does not prove a destination exists | Enable `mandatory`/returns and check routing key |
| `queueBind(queue, "", key)` throws an error | Default exchange does not allow manual bind/unbind | Remove the bind; use the queue name directly or a custom exchange |
| Using `"amq.direct"` without bindings | `amq.direct` differs from the empty-named exchange | Choose `""` or configure bindings on the named exchange |
| `convertAndSend(queueName, message)` sends to wrong target | Template has another exchange configured | Use `convertAndSend("", queueName, message)` when intending the default exchange |
| Routing key `"orders.*"` does not match `orders.created` | Default exchange performs **exact** matching | Use the exact queue name or use a topic exchange |
| After renaming a queue, old publisher cannot send | Publisher depends on queue name | Synchronize config; consider named exchange/logical routing key |
| Queue exists but messages are not durable across restart | Queue/message lacks durability settings or confirms | Use durable/quorum queue and persistent messages per policy; check confirms |
| Consumer receives message again after crash | Ack was not sent or recorded by broker | Implement idempotent processing; classify retries, DLQ, and redelivery |

## 11. Knowledge Check Exercises

**Scenario A — One-character typo in queue name.** The broker has queue `payment.requests.q`. The publisher calls `basicPublish("", "payment.request.q", null, body)` with `mandatory=false`. What happens?

**Answer:** No automatic binding matches the name `payment.request.q`, so the message is not routed to `payment.requests.q`. By default behavior, the broker drops the message; the publisher may still see the API call succeed.

**Scenario B — One event for two services.** The publisher wants both `Billing Service` and `Audit Service` to independently receive the `order.created` event from **one** publish. Will the default exchange automatically distribute to both `billing.orders.q` and `audit.orders.q` just because both queues exist?

**Answer:** **No.** Each routing key on the default exchange matches the corresponding queue name. Use a named exchange with two appropriate bindings, such as a direct or fanout exchange, so one publish reaches both queues.

**Scenario C — No manual binding needed.** After `queueDeclare("email.jobs.q", true, false, false, null)`, a developer calls `queueBind("email.jobs.q", "", "email.jobs.q")`. Is that necessary?

**Answer:** No. RabbitMQ already binds the queue to the default exchange by name automatically. Manually binding to the default exchange is rejected by RabbitMQ; remove that call.

**Scenario D — Publisher confirm and mandatory.** Publishing to a non-existent queue with `mandatory=true` receives `basic.return` and then receives a publisher confirm ACK. Is this a contradiction?

**Answer:** No. `basic.return` reports that the message was unroutable; confirm ACK reports that the broker processed the publish according to confirm semantics. The two signals reflect two different aspects.

**Scenario E — Different vhosts.** A consumer in vhost `/orders` creates queue `orders.payments.q`, while the publisher logs into vhost `/` and sends with routing key `orders.payments.q`. Will the queue in `/orders` receive it?

**Answer:** No. Exchanges and queues belong to independent vhosts; the publisher must connect to the right vhost, have the required permissions, and use the right routing key.

**Scenario F — Spring AMQP and template default.** `RabbitTemplate` is configured with exchange `notifications.events`. Does `convertAndSend("emails.q", message)` definitely go through the AMQP default exchange?

**Answer:** No. That overload uses the exchange configured on the template. If you intentionally want the AMQP default exchange, pass `convertAndSend("", "emails.q", message)`.

## 12. Takeaways and References

- The default exchange **always exists in every vhost** and has the AMQP 0-9-1 name **`""`**.
- It is a **direct exchange** with an **automatic** binding from each queue using the **queue name itself**; you do not need and must not manage default bindings with `queueBind/queueUnbind`.
- To send to queue `billing.orders.q`, a publisher uses **exchange `""` + routing key `"billing.orders.q"`**.
- If no queue matches, the message is **unroutable**. Monitor `mandatory`/returns to detect this rather than relying solely on publisher confirms.
- Use the default exchange for simple flows with a single known destination queue. When you need multiple subscribers, business routing keys, wildcards, or independent binding management, use a **named exchange** of the appropriate type.
- Routing is only the first step of an asynchronous messaging system: you still need publisher confirms, consumer acknowledgements, retries/dead-lettering, durable or quorum queues, load limiting, security, and cluster monitoring.

### References

- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Java Tutorial 1: Hello World](https://www.rabbitmq.com/tutorials/tutorial-one-java)
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template-confirms.html)
- [Spring AMQP — Tutorial 3: Publish/Subscribe](https://www.rabbitmq.com/tutorials/tutorial-three-spring-amqp)