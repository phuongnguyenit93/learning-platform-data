# Publishing to the Default Exchange vs. Publishing to a Declared Exchange

## Learning Objectives

After this lesson, you will be able to:

- Describe the path of a **publish** in RabbitMQ: publisher → exchange → binding → queue → consumer.
- Explain what the **default exchange** is, why its AMQP 0-9-1 name is the empty string `""`, and why the routing key must equal the target **queue name**.
- Create a **named exchange** (declared exchange), bind queues to the exchange, and publish using business routing keys.
- Compare when to publish via the default exchange versus when to use a named **direct/topic/fanout exchange**.
- Practice with the **RabbitMQ Java Client** and **Spring AMQP**; understand `basicPublish`, `RabbitTemplate.send`, message body/properties, `mandatory`, publisher confirms, and returned messages.
- Diagnose errors such as non-existent queues, non-existent exchanges, wrong bindings, missing permissions on `amq.default`, and confusing publisher confirms with consumer acknowledgements.

## 1. When publishing, where does the message actually go?

Suppose an Order Service has created an order and wants to send a message to the Billing Service. On the Java side, it might build JSON like this:

```json
{
  "eventId": "evt-101",
  "orderId": "ord-9001",
  "schemaVersion": 1,
  "totalVnd": 125000
}
```

RabbitMQ receives a **byte body** (e.g., UTF-8 encoded JSON), **message properties**, and the publish command parameters: **exchange name** and **routing key**.

```mermaid
flowchart LR
    P["Order Service<br/>Publisher"] -->|"basic.publish<br/>exchange + routing key + body"| E{"Exchange"}
    E -->|"match binding"| Q[("Queue")]
    Q --> C["Billing Service<br/>Consumer"]
```

**The exchange performs routing**, not where consumers directly pull messages. Consumers receive deliveries from a **queue**. Even though APIs can make it feel like "sending straight to a queue," the AMQP 0-9-1 mechanism still routes through an exchange on the broker side.

Concepts to distinguish:

| Component | Example | Role |
|---|---|---|
| Exchange name | `""` or `lab.publish.events` | Selects the routing rule table |
| Routing key | `lab.publish.billing` or `commerce.order.created.v1` | Label used by the publisher when publishing |
| Binding | Queue `lab.publish.billing` attached to exchange by key/pattern | Rule for the exchange to select queues |
| Message body | UTF-8 JSON as `byte[]` | Business data being transferred |
| Message properties | `contentType`, `messageId`, `deliveryMode` | Metadata describing the message |
| Queue | `lab.publish.billing` | Stores and delivers messages to consumers |

**The routing key is not automatically inside the JSON body**, and the broker does not inspect `orderId` in JSON to pick a queue. The exchange is chosen by the **publish call** and existing bindings.

## 2. Publishing via the default exchange: using the queue name as the routing key

RabbitMQ provides a special **default exchange** in every virtual host. It is a **direct exchange with no public name** in AMQP 0-9-1, **pre-declared** by the broker.

Key characteristics:

1. Its name when publishing over AMQP 0-9-1 is the **empty string `""`**; not Java `null`, not the string `"default"`, and not the queue name.
2. When a queue is created, RabbitMQ **automatically binds** that queue to the default exchange using a **routing key equal to the queue name**.
3. Publishers can send messages to an existing queue simply by publishing with `exchange=""` and `routingKey=queueName`.
4. The default exchange **cannot be used for arbitrary custom declarations/bindings**; if custom bindings are needed, create a named exchange.

```mermaid
flowchart LR
    P["Producer"] -->|"exchange = \"\"<br/>routing key = lab.publish.billing"| D{"Default exchange<br/>direct, empty name"}
    D -->|"automatic binding<br/>key = lab.publish.billing"| Q[("lab.publish.billing")]
    Q --> C["Billing consumer"]
```

### 2.1. A short Java Client example

```java
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;

// Assumes channel is open and has create/publish permissions.
String queueName = "lab.publish.billing";

channel.queueDeclare(queueName, true, false, false, null);

byte[] body = "invoice job #101"
        .getBytes(StandardCharsets.UTF_8);

// Empty string is the DEFAULT EXCHANGE.
// The routing key must match the target queue name.
channel.basicPublish("", queueName, null, body);
```

In the example, `queueDeclare` creates the queue if it does not exist (or verifies an equivalent declaration if it already exists). RabbitMQ automatically creates the default binding for that queue. **No `queueBind` is needed**.

This is a publish through the default exchange, **not writing data directly into a consumer's socket**.

### 2.2. What happens when the routing key is not a queue name?

Suppose the broker only has queue `lab.publish.billing`, but the publisher sends:

```java
channel.basicPublish(
        "", "lab.publish.unknown", null,
        "test".getBytes(StandardCharsets.UTF_8));
```

The default exchange finds no queue named `lab.publish.unknown`, so the message is **unrouted**. It **does not auto-create a new queue** just because the publisher used a new name as the routing key.

- If published with `mandatory=false` and no suitable alternate path exists, the broker may drop the message without the publisher receiving a returned message.
- If `mandatory=true` is used and the `basic.return` callback is handled, the publisher can detect that no queue received it under the applicable routing mechanism.
- **Publisher confirms**, if enabled, do not by themselves prove the message reached the intended business queue; a returned message can still have its publish confirmed by the broker.

To target the right queue, check that the **queue exists in the right virtual host** and the routing key **matches exactly**; RabbitMQ does not auto-correct names or ignore case differences.

### 2.3. When is the default exchange appropriate?

The default exchange is convenient when:

- A producer needs to send **a job to a single known queue**.
- A small app or lab wants minimal send/receive setup without needing custom routing topology.
- The producer and queue belong to the same responsibility boundary where knowing the exact queue name is acceptable.
- A job needs to be processed by **one of the queue's workers**; workers can compete to read from the same queue.

Important limitation: the producer **depends directly on the queue name**. If Notification and Analytics later need to receive order events independently as well, continuing to send to the Billing queue name via the default exchange will **not automatically create copies for them**.

Adding more consumers to the same queue does not solve pub/sub: they become **competing consumers** and split deliveries among themselves. For groups to receive independent copies, you need **separate queues with bindings** to an appropriate exchange.

## 3. A special security point: default exchange and `amq.default`

This is an easy pitfall in labs if you created a `lab_student` account whose regex permissions only cover resources named `lab.*`.

When RabbitMQ **checks permissions** for the default exchange, the empty name `""` is mapped to the logical name **`amq.default`**. Therefore:

- The publisher still calls `basicPublish("", queueName, ...)`.
- However, the account's **write** permission must allow access to the `amq.default` resource.
- The regex `^lab[.].*` **does not** match `amq.default`; a publisher may get `ACCESS_REFUSED` when publishing to the default exchange even though it has configure/read permissions on queue `lab.publish.billing`.
- Expand permissions **only to the necessary scope**, rather than granting `.*` to all resources.

Administration example **only for the lab vhost `rabbitmq_lab`**:

```powershell
# Run when administering a lab RabbitMQ container named rabbitmq-lab.
# Scope: configure lab.*, write lab.* OR amq.default, read lab.*.
docker exec rabbitmq-lab rabbitmqctl set_permissions -p rabbitmq_lab lab_student "^lab[.].*" "^(lab[.].*|amq[.]default)$" "^lab[.].*"

# Verify the three configure / write / read regexes after changing.
docker exec rabbitmq-lab rabbitmqctl list_user_permissions lab_student
```

**Do not run this admin command on a production broker or shared vhost** just for the lesson. `set_permissions` resets all three regexes for the user on the vhost, so administrators must compare the current configuration and ensure no existing application loses required permissions. If you lack admin rights, ask the lab administrator to grant permissions or practice the named exchange section within the `lab.*` scope first.

RabbitMQ's access-control documentation explains this mapping and how resource regexes are evaluated. Updating user permissions may require **reconnecting** before the client picks up the changes completely, as RabbitMQ can cache permission check results.

## 4. Named exchange: decoupling the publisher from queue names

A **named exchange** is an exchange declared by the application or infrastructure with an explicit name, for example:

```text
lab.publish.events
```

The publisher sends events to this exchange with a **business-meaningful routing key**, such as `commerce.order.created.v1`. The broker uses bindings to decide which queues receive the message.

```mermaid
flowchart LR
    P["Order Service"] -->|"exchange=lab.publish.events<br/>key=commerce.order.created.v1"| E{"Topic exchange<br/>lab.publish.events"}
    E -->|"commerce.order.created.v1"| B[("lab.publish.billing")]
    E -->|"commerce.order.*.v1"| N[("lab.publish.notification")]
    E -->|"commerce.#"| A[("lab.publish.analytics")]
    B --> BC["Billing"]
    N --> NC["Notification"]
    A --> AC["Analytics"]
```

This is a **single publish**, yet **three queues can receive logical copies** because all three bindings match the routing key. Each queue has its own consumers, acknowledgements, and backlog.

### 4.1. Proper sequence for declaring a custom exchange

1. **Declare the exchange** with a specific name and type, e.g., `topic`, `direct`, or `fanout`.
2. **Declare queues** for each receiving group (or confirm infrastructure already created them).
3. **Bind queues to the exchange** with suitable routing keys/patterns.
4. Publisher calls publish with **that exchange name**, an appropriate routing key, and body/properties.
5. Consumers read from their **group's queue**, not directly from the exchange.

Short example:

```java
import com.rabbitmq.client.BuiltinExchangeType;

channel.exchangeDeclare(
        "lab.publish.events", BuiltinExchangeType.TOPIC, true);
channel.queueDeclare(
        "lab.publish.billing", true, false, false, null);
channel.queueBind(
        "lab.publish.billing",
        "lab.publish.events",
        "commerce.order.created.v1");

channel.basicPublish(
        "lab.publish.events",          // Declared named exchange
        "commerce.order.created.v1",   // Event-based routing key
        null,
        "event payload".getBytes(StandardCharsets.UTF_8));
```

**Key takeaway:** the queue name `lab.publish.billing` **does not appear in the publish call to the named exchange**. The publisher only needs to know the exchange/routing key contract; the topology owner can change destination queues/bindings without forcing the publisher to change queue names.

### 4.2. Choosing the exchange type for a specific requirement

| Type | Matching rule | When suitable | Example |
|---|---|---|---|
| **Direct** | Routing key **equals** binding key | Sending jobs/commands by exact label | `invoice.issue` |
| **Topic** | Word patterns, `*` matches one word and `#` zero or more | Groups subscribing to different event families | `commerce.order.*.v1` |
| **Fanout** | Ignores routing key, sends to every bound queue | Every subscribed group needs the same broadcast | Maintenance notification |
| **Headers** | Matches AMQP headers per binding arguments | Multiple independent metadata conditions | `format=json` and `priority=high` |

RabbitMQ also offers extended exchange types via plugins/versions. For multi-service event models with structured routing keys, a **topic exchange** is easy to illustrate and manage.

**Note:** `*` and `#` are wildcards in **topic exchange bindings**, not wildcards in direct exchanges. Fanout does not read the routing key to choose receiving queues; headers exchanges match **AMQP headers**, not by parsing the JSON body.

### 4.3. Difference when changing topology

With the default exchange:

```text
Publisher → exchange "" + routing key "lab.publish.billing"
          → queue lab.publish.billing
```

With a declared topic exchange:

```text
Publisher → exchange "lab.publish.events"
          + routing key "commerce.order.created.v1"
          → binding(s) → one or more queues
```

Renaming the Billing queue in a named-exchange topology may only require updating the binding and consumer, provided the routing contract remains stable; whereas with the default exchange, **the publisher must change its routing key** if the queue name changes.

### 4.4. A declared exchange does not guarantee a receiving queue

`exchangeDeclare` only creates the exchange. If no queue bindings exist yet, a publish can still go **unrouted**. Therefore, check **all three**: the exchange exists, the queue exists, and the binding matches the routing key.

Do not confuse a **durable exchange** with a **durable/persistent message**. Exchange durability is a property of the exchange itself; data durability also depends on queue durability, message persistence, confirms, and storage mechanisms.

## 5. Quick comparison: default exchange vs. named exchange

| Criterion | Default exchange | Declared (named) exchange |
|---|---|---|
| Value of `exchange` when publishing | `""` | E.g., `"lab.publish.events"` |
| Does the app need to declare the exchange? | **No**, broker pre-creates it | **Yes**, or infrastructure pre-creates it |
| Typical routing key | **Exact queue name** | Depends on exchange type and business contract |
| Are queues bound automatically? | **Yes**, by queue name on creation | **No**, requires explicit bindings |
| Can arbitrary bindings be added? | **No**, not used like a normal exchange | **Yes**, per exchange type capabilities |
| Can one publish reach multiple queues? | Targeted by queue name in vhost | **Yes**, when multiple bindings/queues match |
| Publisher coupling | Coupled to **queue name** | Coupled to **exchange + routing key** |
| When queue is missing or unmatched | Unroutable | Unroutable if no matching route exists |
| When exchange does not exist | Does not happen for built-in default exchange | Broker may close channel with `404 NOT_FOUND` |
| Exchange permissions | Checks `amq.default` | Checks actual exchange name, e.g., `lab.publish.events` |

**There is no "best" option for every application.** If a producer handles a single task tied to one specific queue, the default exchange is simple and sufficient. If multiple services need independent event sets, a named exchange reduces coupling to queue names and enables controlled topology expansion.

## 6. Java Client lab: one application publishing both ways

This lab uses Java 17+ and the **RabbitMQ Java Client** dependency (`com.rabbitmq:amqp-client`), assuming:

- The broker has an AMQP 0-9-1 listener at `localhost:5672`.
- Virtual host `rabbitmq_lab` exists.
- User `lab_student` has `configure/read/write` permissions on resources starting with `lab.`.
- **Specifically for the default exchange**, write permission must also allow `amq.default` as shown in Section 3. If lacking permissions, do not run that publish call; ask the lab administrator to grant the proper permissions.
- Environment variable `RABBITMQ_PASSWORD` has a valid value.

To avoid overwriting topology from earlier lessons, the example uses the named exchange `lab.publish.events` and dedicated queues. **Do not run against production queues holding important data.**

### 6.1. Illustrative Java program

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public class PublishToTwoExchangesLab {
    private static final String EXCHANGE = "lab.publish.events";
    private static final String BILLING = "lab.publish.billing";
    private static final String NOTIFICATION = "lab.publish.notification";
    private static final String ANALYTICS = "lab.publish.analytics";
    private static final String EVENT_KEY = "commerce.order.created.v1";

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);
        factory.setRequestedHeartbeat(20);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // A. Queue for default exchange.
            channel.queueDeclare(BILLING, true, false, false, null);
            // RabbitMQ automatically binds BILLING to the default exchange by queue name.

            // B. Named topic exchange and bindings.
            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(
                    NOTIFICATION, true, false, false, null);
            channel.queueDeclare(
                    ANALYTICS, true, false, false, null);

            channel.queueBind(BILLING, EXCHANGE, EVENT_KEY);
            channel.queueBind(
                    NOTIFICATION, EXCHANGE, "commerce.order.*.v1");
            channel.queueBind(
                    ANALYTICS, EXCHANGE, "commerce.#");

            // Handle mandatory publishes with no route.
            channel.addReturnListener(
                    (replyCode, replyText, exchange, routingKey,
                     properties, body) ->
                            System.err.printf(
                                    "RETURN code=%d exchange='%s'"
                                    + " key='%s' reason=%s%n",
                                    replyCode, exchange, routingKey,
                                    replyText));

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .deliveryMode(2)
                            .messageId("evt-101")
                            .type("commerce.order.created.v1")
                            .build();

            byte[] payload = """
                    {"eventId":"evt-101",
                     "orderId":"ord-9001",
                     "schemaVersion":1,
                     "totalVnd":125000}
                    """.getBytes(StandardCharsets.UTF_8);

            channel.confirmSelect();

            // C. Default exchange: queue name IS the routing key.
            channel.basicPublish(
                    "", BILLING, true, props, payload);

            // D. Named topic exchange: event-based routing key.
            channel.basicPublish(
                    EXCHANGE, EVENT_KEY, true, props, payload);

            // E. Test wrong route on existing exchange.
            channel.basicPublish(
                    EXCHANGE, "warehouse.stock.low.v1",
                    true, props, payload);

            // F. Test publishing via default exchange to non-existent queue.
            channel.basicPublish(
                    "", "lab.publish.queue-not-found",
                    true, props, payload);

            // Publisher confirms DIFFER from basic.return.
            channel.waitForConfirmsOrDie(10_000);
            System.out.println("Publish batch da duoc broker confirm");
        }
    }
}
```

**Why are these two different ways of publishing?**

| Call | `exchange` | `routingKey` | Queue selection mechanism |
|---|---|---|---|
| C | `""` | `lab.publish.billing` | Default binding by **queue name** |
| D | `lab.publish.events` | `commerce.order.created.v1` | Bindings of the **topic exchange** |
| E | `lab.publish.events` | `warehouse.stock.low.v1` | Matches no sample binding; expected returned |
| F | `""` | `lab.publish.queue-not-found` | No queue with that name; expected returned |

In a clean lab with no old messages and no running consumers:

- The Billing queue receives **two messages** from C and D. These are **two separate publishes**, even though the body/`messageId` in the example are identical. RabbitMQ **does not automatically deduplicate by `messageId`**.
- The Notification queue receives **one message** from D.
- The Analytics queue receives **one message** from D.
- Calls E and F have no destination, so the return callback can record two unroutable messages, assuming no other bindings/alternate exchange exist in the topology.

Actual results may differ if queues already contain messages, other bindings exist, or consumers are processing. Do not use total queue message count as the sole verification in a dirty environment.

### 6.2. Understanding each step in the code

**`exchangeDeclare`** is only needed for named exchanges. Do not write `exchangeDeclare("", ...)` to "create" the default exchange: it is pre-declared by RabbitMQ and has special properties.

**`queueDeclare`** is called before publishing to ensure destination queues exist. With the default exchange, the publisher **does not need to call `queueBind`**; with a named exchange, a binding with the right key/pattern must exist.

**`basicPublish(exchange, routingKey, mandatory, properties, body)`** shares the same API for both paths. There is no separate mandatory API for "sending directly to a queue"; the difference lies in **the values of `exchange` and `routingKey`**.

**`mandatory=true`** requests a returned message when the exchange cannot route to any queue under the applicable mechanism. The callback receives details such as exchange, routing key, reply code, and reason; real applications must **persist/record or retry in a controlled way**, not just print logs.

**`confirmSelect` + `waitForConfirmsOrDie`** lets the publisher wait for the broker to confirm the publish. Confirmation can occur even when the message was returned as unroutable. Do not interpret "broker confirm" as proof that Billing finished processing the message.

**Note on duplicate data:** the lab intentionally sends the same payload twice to illustrate the result. If a business application resends an event when no confirm was received, it must use a stable `eventId` and idempotent handling on the consumer; do not assume the broker drops the second message due to a duplicate `messageId`.

### 6.3. Inspecting with the RabbitMQ CLI

If the lab RabbitMQ container is named `rabbitmq-lab` and you have permission to use `rabbitmqctl`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type durable
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name destination_kind routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name messages_ready messages_unacknowledged consumers
docker exec rabbitmq-lab rabbitmqctl list_user_permissions lab_student
```

In the output, look for:

- **Default exchange:** empty name and type direct in the vhost.
- **Named exchange:** `lab.publish.events` with type topic.
- **Default binding:** a binding from the default exchange to `lab.publish.billing` with routing key equal to the queue name.
- **Custom bindings:** three bindings from `lab.publish.events` to Billing, Notification, and Analytics.
- **`write` permission:** does it allow `amq.default` when practicing the default exchange?
- **Queue depth:** after publishing, `messages_ready` totals matching the predicted table if no consumers exist and there was no old data.

The RabbitMQ Management UI also lets you view topology if the management plugin is enabled. Avoid carelessly using "Get messages" with ack/requeue modes on queues serving live apps; reading messages can alter delivery state or affect real data.

### 6.4. Sending to a broker-named queue

A special case: the application asks RabbitMQ to generate a queue name. You then **cannot guess the name to publish via the default exchange**; you must capture the name returned from `queueDeclare`:

```java
// Standalone example; requires permissions for server-named queues and the default exchange.
String generatedQueue = channel.queueDeclare(
        "", false, true, true, null).getQueue();

channel.basicPublish(
        "", generatedQueue, null,
        "hello".getBytes(StandardCharsets.UTF_8));
```

This is a temporary queue (`exclusive=true` and `autoDelete=true`), designed for a specific connection/consumer lifecycle rather than a durable work queue. Using server-generated queues also requires appropriate permissions for names like `amq.gen-...` and `amq.default`; a regex allowing only `lab.*` may not suffice.

## 7. Configuring Spring AMQP by the same principles

Spring Boot with the `spring-boot-starter-amqp` dependency provides `RabbitTemplate` for publishing. Although the API hides direct `Channel` work, the rules are the same:

- Default exchange: send with `exchange=""`, routing key as the **queue name**.
- Named exchange: send with the **declared exchange name** and business routing key; the broker uses **bindings** to choose queues.

### 7.1. Declaring topology in Spring

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class PublishLabTopology {
    @Bean
    Declarables eventTopology() {
        TopicExchange events =
                new TopicExchange("lab.publish.events", true, false);

        Queue billing =
                QueueBuilder.durable("lab.publish.billing").build();
        Queue notification =
                QueueBuilder.durable("lab.publish.notification").build();
        Queue analytics =
                QueueBuilder.durable("lab.publish.analytics").build();

        return new Declarables(
                events, billing, notification, analytics,
                BindingBuilder.bind(billing)
                        .to(events).with("commerce.order.created.v1"),
                BindingBuilder.bind(notification)
                        .to(events).with("commerce.order.*.v1"),
                BindingBuilder.bind(analytics)
                        .to(events).with("commerce.#")
        );
    }
}
```

RabbitMQ automatically creates the **default binding** for each queue when declared. The `BindingBuilder` calls in the example above are **additional bindings to the named exchange**, not default exchange bindings.

If Spring AMQP auto-declares topology via `RabbitAdmin`, all apps declaring the same resource name must agree on its attributes. If `lab.publish.events` already exists as a **direct exchange** while code asks for **topic**, RabbitMQ may return `PRECONDITION_FAILED` and close the channel. Do not change the type of an active exchange by redeclaring the same name; perform a migration with a new exchange.

### 7.2. Publisher using `RabbitTemplate.send`

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
class PublishLabService {
    private final RabbitTemplate template;

    PublishLabService(RabbitTemplate template) {
        this.template = template;
    }

    void sendToDefaultExchange(String eventId, String json) {
        Message message = toJsonMessage(eventId, json);
        template.send("", "lab.publish.billing", message);
    }

    void sendToNamedExchange(String eventId, String json) {
        Message message = toJsonMessage(eventId, json);
        template.send(
                "lab.publish.events",
                "commerce.order.created.v1",
                message);
    }

    private Message toJsonMessage(String eventId, String json) {
        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        props.setContentEncoding("utf-8");
        props.setMessageId(eventId);
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        return new Message(
                json.getBytes(StandardCharsets.UTF_8), props);
    }
}
```

The two calls differ in **exchange and routing key**; the byte body/properties can stay identical. The example accepts a JSON string input to illustrate sending: in real applications, **serialize DTOs with a JSON library** like Jackson, validate the schema, and never assemble JSON manually from unescaped/uncontrolled input.

Besides `send`, `RabbitTemplate.convertAndSend` can use a **MessageConverter** to build the body. However, the converter only handles encoding/objects and **does not replace** choosing the exchange, routing key, and bindings. If sending DTOs as JSON, configure an appropriate JSON converter rather than assuming every object is automatically serialized to JSON.

### 7.3. Configuring connection and publish confirmations

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

These properties express the intent to **enable publisher confirms**, **allow returned messages**, and publish in `mandatory` mode via `RabbitTemplate`. To actually act on these signals, the application must register and handle **confirm/returns callbacks** or use the framework's equivalent mechanism:

- `RabbitTemplate.setConfirmCallback(...)` to receive publisher confirm status per configuration.
- `RabbitTemplate.setReturnsCallback(...)` to receive returned messages when no route exists under `mandatory`.
- In high-concurrency environments, use **CorrelationData** or a suitable correlation mechanism to track the outcome of **each individual publish**, not just a generic log line.

When configuring callbacks in a Spring Boot app, do so **once at the component managing `RabbitTemplate`** so different beans do not overwrite each other's callbacks. If sharing one template across workflows, check callback/correlation policy for your Spring AMQP version.

**Same warning as with the Java Client:** an unroutable message can still have its publish confirmed by the broker; the application must handle **both returns and confirms**, and never treat either signal as a consumer acknowledgement.

### 7.4. Consumers still read from queues, not exchanges

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class BillingEventConsumer {
    @RabbitListener(queues = "lab.publish.billing")
    public void handle(Message message) {
        String text = new String(
                message.getBody(), StandardCharsets.UTF_8);
        // Demo: production needs JSON parsing, validation, and idempotent handling.
        System.out.println("Billing received: " + text);
    }
}
```

The Billing consumer reads from the same queue regardless of whether messages arrived via the **default exchange** or a **named exchange**. To tell sources apart precisely, an application can inspect delivery envelope/headers/tracing per contract; however, **never rely on how a message was routed** to skip schema validation or idempotency.

In Spring listener container's `AUTO` acknowledgement mode, the container typically ACKs when the listener completes normally per configuration. That is **not equivalent** to AMQP `autoAck=true` immediate acking. When a consumer fails, configure retries/DLQ and distinguish transient errors from permanently invalid payloads.

## 8. Common errors when publishing messages

### 8.1. Publishing to the default exchange when the queue does not exist

**Symptom:** the producer sees no obvious exception, yet the consumer receives no messages. If `mandatory` is enabled, a return with no-route reason may appear.

**Cause:** the default exchange **does not auto-create queues from the routing key**. Without queue `lab.publish.billing`, the command:

```java
channel.basicPublish("", "lab.publish.billing", true, props, body);
```

cannot turn into a queue creation command. Verify the queue name, virtual host, and declaration timing. If the queue has a TTL or auto-delete enabled, it may have been removed before publishing.

### 8.2. Publishing to an undeclared named exchange

**Symptom:** the channel may close with error `404 NOT_FOUND` when publishing to a non-existent exchange name.

For example, the publisher sends:

```java
channel.basicPublish(
        "lab.publish.missing-exchange",
        "commerce.order.created.v1",
        true,
        props,
        body);
```

This differs from "the exchange exists, but no binding matches." When **there is no exchange**, the broker has no valid publish target and may close the **channel**. When **the exchange exists but routing fails**, returned-message handling is the primary signal.

To prevent startup errors, declare exchanges beforehand or let **infrastructure provision the topology** before publishers begin operating.

### 8.3. Exchange and queue exist, but no binding exists

**Symptom:** the named exchange is created and the queue also exists; the publisher may receive confirms, yet messages never enter the intended queue.

**Cause:** missing binding, wrong binding routing key, or a different exchange type than assumed. For example, with a topic exchange:

```text
Publisher routing key : commerce.order.created.v2
Billing binding key   : commerce.order.created.v1
Result                : No match
```

Fix by checking **exchange, queue, binding key, routing key, and contract version**. Do not arbitrarily change the binding to `#` if the consumer does not yet support every message type a broad binding might receive.

### 8.4. `mandatory` does not prove every group received the message

Suppose a named exchange has three queues: Billing, Notification, and Analytics. An incident drops only the Billing binding, while the other two queues still have matching bindings.

The message is routed to **at least one queue**, so `mandatory=true` **does not return the message just because Billing is missing**. Publisher confirms also do not verify the list of consumer groups expected by the application.

To ensure topology matches the contract, put **binding tests, queue/consumer monitoring, topology management processes, and alerts for missing subscriptions** in place. You cannot deduce "every party received the event" solely from a confirm and the absence of `basic.return`.

### 8.5. Wrong exchange/routing key names

Common mistakes:

- Typing `"default"` instead of `""`: RabbitMQ looks for a **named exchange** called `default`, not the default exchange.
- Passing `null` as the exchange name: the API does not treat that as designating the default exchange; use the **empty string** per the protocol.
- Sending routing key `"commerce.order.created.v1"` to the **default exchange** when the queue is named `lab.publish.billing`: fails to route to the Billing queue.
- Sending routing key `lab.publish.billing` to a **topic exchange** that only has binding `commerce.order.created.v1`: no queue matches.
- Publisher and consumer connected to **two different virtual hosts**: queues and exchanges with identical names in two vhosts are separate resources.
- Declaring an exchange as `direct` in one service and `topic` in another with the **same name**: can trigger `PRECONDITION_FAILED`.

### 8.6. `ACCESS_REFUSED` on the default exchange

**Symptom:** queue `lab.publish.billing` exists, the user has `write` on `lab.*`, yet publishing via `""` is rejected.

**How to check:** RabbitMQ uses the name `amq.default` in permission checks for the default exchange. The user needs write permission covering `amq.default`; this is separate from write permission on the named exchange `lab.publish.events`. Permissions should be granted by an administrator in the right virtual host with least-privilege scope.

### 8.7. Publisher confirm reports success, yet business data is not processed

A publisher confirm indicates broker-side confirmation of the publish operation under RabbitMQ's mechanism. It **does not mean**:

- A consumer has been delivered the message.
- A consumer has parsed the JSON/schema properly.
- A consumer has committed its database transaction.
- Every interested service has processed it.

To verify business processing, observe **consumer acks, business outcomes, retries/DLQ, and idempotency**. A consumer may ACK too early or finish processing but lose connection before ACKing, resulting in incomplete data or redelivery.

## 9. Reliability across both publishing approaches

Choosing the default or a named exchange only alters the **routing path**; it does not by itself solve durability or deduplication.

| Mechanism | Purpose | Depends on exchange type? |
|---|---|---|
| **Durable exchange** | Declared exchange survives restarts as appropriate | Default exchange already exists; named exchanges require configuration |
| **Durable queue** | Queue resource has durability attributes | Not determined by exchange name |
| **Persistent message** | Requests persistent message storage per AMQP mode | Set via properties in both publishing methods |
| **Publisher confirms** | Broker confirms publish per confirm mechanism | Applies to both default and named exchanges |
| **`mandatory` / basic.return** | Detects publishes with no destination queue under applicable conditions | Applies to both paths |
| **Consumer acknowledgement** | Consumer confirms delivery per policy | Happens at the queue, independent of exchange used |
| **Retry/dead-letter** | Handles transient errors or failures requiring investigation | Designed at queue/consumer and DLX topology |
| **Idempotency** | Prevents duplicate side effects on resends/redeliveries | Application responsibility, not performed automatically by exchanges |

### 9.1. Why can resending create duplicate messages?

A classic scenario:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    participant C as Consumer
    P->>R: basic.publish (eventId=evt-101)
    Note over R: Broker receives and may route to queue
    R--xP: Confirm does not arrive due to connection loss
    Note over P: Publisher does not know if publish succeeded
    P->>R: Retry same eventId=evt-101
    R->>C: First delivery
    R->>C: Second delivery
    Note over C: Deduplicate before causing side effects
```

Publishers must have an appropriate retry policy, load limits, and track uncertain outcomes. Consumers need to use **`eventId`** or a reliable business key for idempotent handling. Do not generate a brand-new event ID on every retry for the same event if deduplication relies on that ID.

### 9.2. Queue types and durability

Classic queues, quorum queues, and streams have different storage/consumption properties. If node-fault tolerance is required for critical workloads, consider **quorum queues** on a cluster with sufficient replicas; if offset-based retention/replay is needed, consider **streams**. **You cannot infer "the default exchange is less durable than a topic exchange"**: the guarantee level depends on queue configuration, publisher, consumer, and broker/cluster setup.

### 9.3. Backpressure and load limits

A named topic exchange routing to multiple queues can multiply total enqueues and backlog volume compared to a single default-exchange publish to one queue. Each slow queue can retain its own messages; however, all queues still share CPU, RAM, disk, and resource limits on the same broker.

To operate reliably:

1. Measure publish rate, confirm latency, `basic.return` rate, and publish errors.
2. Monitor `messages_ready`, `messages_unacknowledged`, consumer ack rate, and redelivery counts per queue.
3. Use prefetch, appropriate consumer counts, queue limits, backpressure, and DLX as needed.
4. Never use TTL/max-length as a "drop excess to lighten load" measure if the business cannot tolerate message loss.
5. When the broker signals flow control or memory/disk alarms, publishers must respect the limits and manage send state safely.

## 10. Migrating safely from default exchange to named exchange

Initially, Order Service sends directly to the Billing queue:

```java
channel.basicPublish(
        "", "lab.publish.billing", props, payload);
```

When Notification and Analytics also need events, rather than having three services compete on the Billing queue, migrate gradually to a named topic exchange.

### Recommended steps

1. **Define the event contract**: e.g., `commerce.order.created.v1`, UTF-8 JSON, and a stable `eventId`.
2. **Create the new exchange** `lab.publish.events` of type topic with appropriate attributes.
3. **Declare separate queues** for Billing, Notification, and Analytics; bind each queue to the named exchange using the patterns each group supports.
4. **Test the new path** with a dedicated lab event; observe messages in each queue as well as returns/confirms.
5. **Switch the publisher** from `exchange=""` and queue-name key to `exchange="lab.publish.events"` with the business routing key.
6. **Monitor the transition**: backlog, consumer health, duplicates, and DLQ messages; identify any producers still publishing on the old path.
7. **Decommission the old path in a planned way**, after confirming no producers/consumers depend on it and any remaining backlog has been drained.

```mermaid
flowchart TD
    A["Initial: default exchange → Billing queue"] --> B["Create topic exchange and queues/bindings"]
    B --> C["Test routing, contract, and permissions"]
    C --> D["Switch publisher to named exchange"]
    D --> E["Monitor confirms, returns, queue depth, DLQ"]
    E --> F["Remove old path dependency when safe"]
```

**Dual-publish warning:** if during transition a publisher sends the same event to **both the default and named exchanges**, the Billing queue may receive **two messages with the same eventId** (one from each publish). New groups' queues may receive one copy. Idempotency and transition rules must be in place before dual-publishing.

**History warning:** creating the Notification queue today **does not automatically replay** events Billing received/acked last week. If the business requires historical data, backfill from a replayable source (event store, outbox, or appropriate stream retention).

### Option when producers cannot be changed yet

If a legacy producer cannot be modified right away, do not assume RabbitMQ will forward messages from the default exchange to a fanout/topic exchange on its own. Build a state- and ack-managed **bridge** (a consumer reading the old queue and publishing to the new exchange), or plan an architectural change; the bridge also requires confirms, idempotency, and avoiding duplicate processing with consumers still reading the old queue.

This migration pattern carries higher risk than switching the publisher directly, especially if active business workers are on the old queue. Define clearly who is authorized to consume from the old queue and how to prevent competing deliveries from going astray.

## 11. Test matrix for the two publishing approaches

| Case | Condition | Expected outcome |
|---|---|---|
| Default, queue exists | `exchange=""`, key matches queue name | Corresponding queue receives the message |
| Default, queue missing | `exchange=""`, wrong key, `mandatory=true` | Unroutable message; `basic.return` occurs under applicable conditions |
| Named topic, exact binding | Exchange and queue exist, key matches | Bound queue receives the message |
| Named topic, three matching bindings | One key matches three queues | Three queues receive logical copies of the publish |
| Named topic, no matching binding | Exchange exists, `mandatory=true` | Message is returned if no other route exists |
| Named exchange missing | Publisher publishes wrong name | May receive `404 NOT_FOUND` and channel closes |
| Two bindings matching **one queue** | One publish | Does not create two copies just because two bindings match |
| Default missing `amq.default` permission | User only has write on `lab.*` | May get `ACCESS_REFUSED`; grant proper least-privilege permission |
| Publisher confirms enabled | Broker acks publish | Do not infer consumer has processed it |
| Dual-publish same event | Both default and named route to Billing | May produce two messages; deduplication required |
| Named topic schema change V1 → V2 | Queue only binds V1 | Will not receive V2 without adding a matching binding |
| Wrong virtual host | Queue only exists in another vhost | Not routed to queues in the other vhost |

During testing, record **`eventId`, exchange, routing key, expected queues, returns, confirms, and business outcomes**. Avoid relying only on queue depth when consumers are running, as messages may already have been consumed/acked.

## 12. Self-check questions

**Question 1.** Is the default exchange one that an application must create by calling `exchangeDeclare("default", ...)`?

**Answer:** No. RabbitMQ pre-declares the default exchange, which uses the empty name `""` when publishing over AMQP 0-9-1.

**Question 2.** To send to queue `lab.publish.billing` via the default exchange, what must the routing key be?

**Answer:** `lab.publish.billing`, matching the **exact queue name**.

**Question 3.** When sending via the default exchange, is `queueBind` needed?

**Answer:** No. Queues are automatically bound to the default exchange by queue name upon creation.

**Question 4.** Can a producer deliver an event to Billing, Notification, and Analytics with a single publish to a named topic exchange?

**Answer:** Yes, if the three queues are bound with keys/patterns that all match that publish's routing key.

**Question 5.** Why does using `mandatory=true` not prove Billing received everything if Notification still receives it?

**Answer:** Mandatory return only triggers when there is no destination queue under the applicable mechanism; if another queue still receives the message, a missing Billing binding will not necessarily produce a return.

**Question 6.** Does a publisher confirm tell you whether the consumer has finished its database transaction?

**Answer:** No. Confirms and consumer acknowledgements/business outcomes operate at different layers.

**Question 7.** Is an account with write permission matching only `^lab[.].*` guaranteed to be able to publish to the default exchange?

**Answer:** No. During permission checks, RabbitMQ uses the name `amq.default` for the default exchange; that regex does not cover this name.

**Question 8.** Will a message with a duplicate `messageId` definitely be dropped by the broker on a second publish?

**Answer:** No. RabbitMQ does not automatically deduplicate all messages by `messageId`; deduplication must be handled at the application layer or via specialized design.

**Question 9.** Why can you not simply create the Notification queue and have it read all past events?

**Answer:** Standard queues receive messages routed **after the queue/binding exists**; historical data requires an appropriate replay/backfill source.

## 13. Hands-on exercises

### Exercise 1 — Publishing via the default exchange

Create queue `lab.publish.work`. Send a `job-001` message using the Java Client with:

```text
exchange    = ""
routingKey  = "lab.publish.work"
body        = "job-001" (UTF-8 bytes)
```

Inspect the queue using Management UI or CLI. Change the routing key to `lab.publish.missing`, enable `mandatory`, and register a return callback. **Expected result:** the first enters the queue; the second has no destination queue and may be returned.

### Exercise 2 — Event-based routing

Create topic exchange `lab.publish.events` and three queues as in Section 6. Publish:

```text
commerce.order.created.v1
commerce.order.cancelled.v1
commerce.payment.failed.v1
```

**Prediction:** `created.v1` goes to Billing, Notification, Analytics; `cancelled.v1` goes to Notification and Analytics; `payment.failed.v1` goes only to Analytics.

### Exercise 3 — Testing default exchange permissions

In an isolated lab vhost, compare a user restricted to `^lab[.].*` with one also granted write access to `amq.default`. Try publishing via `""` and the named exchange `lab.publish.events`. Record the difference; **do not modify permissions on a production broker**.

**Hint:** different names are checked for permissions: `amq.default` for the default exchange and the actual exchange name for a named exchange.

### Exercise 4 — Migrating without double-billing

Design a migration plan from `basicPublish("", "lab.publish.billing", ...)` to `basicPublish("lab.publish.events", "commerce.order.created.v1", ...)`. Specify when to create queues/bindings, when to switch the publisher, whether to dual-publish, and how the consumer deduplicates by `eventId`.

**Hint:** if the same event enters Billing via both paths, Billing must not generate two invoices; stable deduplication and processing confirmation tracking are needed.

### Exercise 5 — Distinguishing return, confirm, and ack

Try in the lab:

1. Publish to an exchange with a matching binding.
2. Publish to an existing exchange with no matching binding, with `mandatory=true`.
3. Publish to a misspelled named exchange.
4. Have a consumer read without acking and lose connection.

**Expected result:** (1) broker can confirm and the queue receives it; (2) return callback reports unroutable as applicable, confirm alone is insufficient; (3) channel may close with `404 NOT_FOUND`; (4) delivery may be redelivered when consumer/connection changes.

## 14. References

To cross-check syntax and behavior for your specific RabbitMQ/Spring AMQP version:

- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): default exchange, named exchanges, and bindings.
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts): exchanges, queues, routing keys, and auto-binding.
- [RabbitMQ — Authentication and Authorisation](https://www.rabbitmq.com/docs/access-control): resource permissions and the `amq.default` name.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publisher confirms, unroutable messages, and publish handling.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicPublish`, channels, and handling publisher confirms/returns.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, queues/exchanges/bindings, and publisher confirms/returns.

## 15. Summary

For the **default exchange**, the publisher passes `exchange=""` and **routing key equal to the queue name**. RabbitMQ pre-declares the exchange and automatically binds queues by name; this is a simple way to send jobs to a specific queue, though the publisher becomes coupled to the queue name. When running labs with a restricted-permission user, remember **write permission for `amq.default`** even though the API uses an empty exchange name.

For a **declared exchange**, the application/infrastructure creates the **named exchange**, queues, and **bindings**. The publisher sends using the **exchange name and a business-contract routing key**; a single publish can reach multiple queues depending on bindings, fitting integration systems with independent services. Both approaches require handling publisher confirms and unroutable returns where appropriate, combined with consumer acknowledgements, retry/dead-letter, idempotency, queue types, load limits, authorization, and monitoring to build reliable asynchronous messaging flows.
