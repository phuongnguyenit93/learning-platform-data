# Choosing an Exchange Type Based on Business Requirements

## Learning Objectives

After this lesson, you will be able to:

- Distinguish the responsibilities of **exchange**, **queue**, **binding**, **routing key**, and **message body** in RabbitMQ.
- Choose accurately between **direct**, **topic**, **fanout**, and **headers exchanges** based on how consumer groups need to receive messages.
- Explain the **default exchange** and why it is convenient for simple queues yet less suited to complex integration topologies.
- Design scenarios where one job is processed by one worker, multiple systems receive the same event, hierarchical routing is used, and metadata-based routing is needed.
- Declare and test topologies with RabbitMQ Java Client or Spring AMQP; detect **unroutable** cases and avoid common design mistakes.

## 1. Start from Business Questions, Not from Exchange Names

Suppose an e-commerce platform has Order Service, Billing Service, Notification Service, and Analytics Service. Creating an order can trigger several tasks:

- Billing Service needs to know about new orders to issue invoices.
- Notification Service wants to receive all order status changes.
- Analytics Service needs to collect multiple types of business events.
- A worker group simply needs to share processing of report-generation requests.

These groups have **different distribution rules**. If you pick an exchange out of habit, it is easy to build a topology where consumers miss events, receive too many events, or duplicate business processing.

RabbitMQ solves **message routing** using exchanges. Starting from "who needs to receive which messages?", determine the rules first, and only then choose the exchange type.

**Foundational principle:** publishers send messages to an **exchange** along with a **routing key** and **properties/headers**; the broker uses the exchange and **bindings** to forward messages into **queues**; consumers pull messages from queues.

```mermaid
flowchart LR
    P["Publisher<br/>Order Service"] -->|"publish + routing key + headers"| E{"Exchange"}
    E -->|"binding A"| Q1[("Queue Billing")]
    E -->|"binding B"| Q2[("Queue Notification")]
    E -->|"binding C"| Q3[("Queue Analytics")]
    Q1 --> C1["Billing consumer"]
    Q2 --> C2["Notification consumer"]
    Q3 --> C3["Analytics consumer"]
```

An exchange does not execute business logic directly, does not parse JSON bodies to read `orderId`, and does not hold jobs waiting for consumers the way a queue does. **The exchange type determines how queues are selected; the queue type and other policies determine how messages are stored/delivered within a queue.**

### 1.1. Frequently Confused Parts

| Concept | Question It Answers | Example |
|---|---|---|
| **Exchange** | Which rule is used to find receiving queues? | `direct`, `topic`, `fanout`, `headers` |
| **Routing key** | What routing label did the publisher attach? | `invoice.issue`, `commerce.order.created.v1` |
| **Binding key/arguments** | Which message types did the queue register for? | `invoice.issue`, `commerce.order.*.v1`, `x-match=all` |
| **Queue** | Where does the message sit to be processed? | `lab.choose.invoice-jobs` |
| **Message body** | What business data is carried? | UTF-8 JSON containing `eventId` and `orderId` |
| **Consumer** | Who performs business logic after receiving? | Billing worker, Notification worker |

**One exchange can connect to multiple queues.** A queue can also have multiple bindings to the same or different exchanges. When multiple bindings both match into the **same queue**, RabbitMQ does not automatically put multiple copies of **a single publish** into that queue just because multiple bindings matched; however, messages can still be resent or redelivered by other mechanisms.

**One queue with multiple consumers** is typically the *competing consumers* pattern: instances share incoming messages. If two different business groups both need to receive an event, create **separate queues per group** rather than letting two groups compete on the same queue.

## 2. Four Exchange Types You Need to Know

| Type | What It Routes On | When to Choose | Points to Watch |
|---|---|---|---|
| **Direct** | Routing key **exactly** matches binding key | Dispatching commands, picking queues by specific job name | Multiple queues with the same binding key can all receive |
| **Topic** | Routing key split into words; bindings support `*` and `#` | Events by domain/entity/action/version | Overly broad patterns can deliver new schemas to old consumers |
| **Fanout** | Delivers to every bound queue, **ignoring routing key** | Broadcasting general notifications to all registered groups | One copy per queue; consumes more resources as group count grows |
| **Headers** | Matches **AMQP message headers** against binding arguments | Decisions based on multiple metadata attributes | Harder to observe than routing keys; must align header names and types |

Beyond these four common types, RabbitMQ has the empty-named **default exchange** (`""`), a special direct mechanism for sending by queue name. Additional exchanges provided by plugins may exist, though they should not be assumed as built-in defaults.

## 3. Direct Exchange: Routing by Exact Label

Suppose a command `invoice.issue` must go to the invoice-processing queue, while `report.generate` goes to the report-processing queue.

```mermaid
flowchart LR
    P["Publisher"] -->|"invoice.issue"| D{"Direct exchange"}
    D -->|"binding: invoice.issue"| I[("invoice-jobs")]
    D -->|"binding: report.generate"| R[("report-jobs")]
    I --> W1["Invoice workers"]
    R --> W2["Report workers"]
```

**Rule:** when the publisher's routing key equals the binding key, the binding matches. Dots in `invoice.issue` are just ordinary characters to a direct exchange; `*` and `#` **have no wildcard meaning** here.

### Example

| Publisher Sends Routing Key | Queue Bound to `invoice.issue` | Queue Bound to `report.generate` |
|---|:---:|:---:|
| `invoice.issue` | Yes | No |
| `report.generate` | No | Yes |
| `invoice.cancel` | No | No |
| `invoice.*` | No | No |

**Direct does not mean "each message can only enter one queue."** If two queues both bind `invoice.issue`, both can receive messages with that key. If each job must be processed by only one worker, use **one queue with multiple competing workers**; that is a queue/consumer design decision, not a direct exchange guarantee.

**Choose direct when:**

- The list of commands/distribution targets has explicit names with few variants.
- Different task types must be separated, such as `invoice.issue` and `report.generate`.
- Selecting a whole multi-level event family is not needed.

Do not pick direct expecting a `commerce.order.*` binding to match all order events: direct compares **exact strings** only.

## 4. Topic Exchange: Selecting an Event Group by Key Structure

When an application has dozens of events like `commerce.order.created.v1`, `commerce.order.paid.v1`, `commerce.payment.failed.v1`, a separate direct binding for every event can be hard to maintain.

A **topic exchange** splits the routing key into words separated by `.` and matches them against bindings:

- `*`: matches **exactly one** word.
- `#`: matches **zero or more** words.

Convention example:

```text
<domain>.<entity>.<event>.<schemaVersion>
commerce.order.created.v1
commerce.order.paid.v1
commerce.payment.failed.v1
```

A four-segment convention is an **agreement across teams**. RabbitMQ does not enforce names in this format; the benefit is readable, predictable bindings.

| Binding Pattern | `commerce.order.created.v1` | `commerce.order.paid.v1` | `commerce.payment.failed.v1` | `commerce.order.created.v2` |
|---|:---:|:---:|:---:|:---:|
| `commerce.order.created.v1` | ✓ | – | – | – |
| `commerce.order.*.v1` | ✓ | ✓ | – | – |
| `commerce.*.failed.v1` | – | – | ✓ | – |
| `commerce.#` | ✓ | ✓ | ✓ | ✓ |
| `commerce.order.#` | ✓ | ✓ | – | ✓ |

### Common Wildcard Pitfalls

Binding `commerce.order.*.v1` **does not match** `commerce.order.fulfillment.shipped.v1` because the latter routing key has **five** segments. Binding `commerce.order.#` matches even `commerce.order` because `#` can match **0 segments**.

```text
Binding                   Routing key                          Matches?
commerce.order.*.v1       commerce.order.created.v1            Yes
commerce.order.*.v1       commerce.order.created.fast.v1       No
commerce.order.#          commerce.order                       Yes
commerce.order.#          commerce.order.created.fast.v1       Yes
```

### When to Choose Topic?

- A system has many event types organized by domain, entity, action, or contract version.
- Consumers want to subscribe to **a group** instead of registering every event individually.
- New events need to be added without editing every binding of consumers capable of handling that group.

### Topic Trade-Offs

Overly broad bindings like `commerce.#` or `#` can deliver events with **different schemas** to unsupported consumers, causing queue backlogs or infinite error retries. Specifically, `commerce.order.created.*` receives both `v1` and `v2`, even if an old consumer only understands V1.

**Scope bindings to actual processing capability.** When breaking schema changes arise, upgrade consumers first or separate routing/queues by version; never widen wildcards just to "get messages."

## 5. Fanout Exchange: One Event Sent to Every Registered Group

Suppose during system maintenance, a `maintenance.started` notice must be broadcast to logging, monitoring, and notification teams. These groups all need the same notice without filtering by routing key.

```mermaid
flowchart LR
    P["Publisher"] --> F{"Fanout exchange"}
    F --> LOG[("Queue logging")]
    F --> MON[("Queue monitoring")]
    F --> NOTI[("Queue notification")]
    LOG --> L["Logging service"]
    MON --> M["Monitoring service"]
    NOTI --> N["Notification service"]
```

**Fanout ignores routing keys** and routes to every queue bound to the exchange. Many call this "broadcast," yet understand accurately: RabbitMQ **broadcasts to queues**, not directly to every consumer instance on the same queue.

### Example of Two Very Different Setups

| Design | Outcome |
|---|---|
| One fanout exchange bound to **three separate queues**, one per group | Three groups independently receive the same publish |
| One fanout exchange bound to **one queue** with three consumer instances | Each message is normally delivered to one of the competing instances |

**Choose fanout when:**

- Every registered group needs a copy, with no routing-key filtering needed.
- You want to add consumer groups merely by adding a new queue and binding.
- An event must go to multiple independent functions of the same nature/purpose.

**Do not choose fanout if only a few groups should receive each event type.** Every queue would receive everything and have to filter at the consumer, increasing traffic, queue size, and risk of misprocessing.

## 6. Headers Exchange: Routing by Metadata Attributes

Some routing decisions depend on **multiple properties** of a message rather than a single hierarchical path.

For example, an ingestion system needs to send a message to a queue when:

- `format=json`, and
- `priority=high`.

With a **headers exchange**, bindings carry header key/value pairs and the `x-match` property:

| Binding Argument | Value | Meaning |
|---|---|---|
| `x-match` | `all` | All header conditions must match |
| `format` | `json` | Message header must have `format=json` |
| `priority` | `high` | Message header must have `priority=high` |

```mermaid
flowchart LR
    P["Publisher<br/>headers: format=json, priority=high"] --> H{"Headers exchange"}
    H -->|"x-match=all<br/>format=json<br/>priority=high"| Q[("Queue priority-json")]
    Q --> C["Priority consumer"]
```

With `x-match=all`, a message with `format=json` and `priority=low` will not match. With `x-match=any` and the same two conditions, a message matching **at least one** condition will be routed. `x-match` is a **binding** parameter, not a field publishers need to send in every message.

### When Is Headers Suitable?

- Routing criteria consist of **multiple independent attributes**, hard to express cleanly as a single routing key structure.
- Teams have agreed on header names, types, and value sets.
- Metadata-based routing is needed without packing too many volatile fields into the routing key.

### Considerations Before Choosing

- Headers exchanges make topology harder to read than topic in many cases; operators must inspect binding arguments rather than reading a single pattern.
- Header values must **match exact data types**, e.g., string `"1"` differs from integer `1` under exact comparison.
- For some metadata, putting it in a routing key following `domain.entity.event.version` remains simpler and easier to test.
- The `priority=high` header in the example is **application-set** metadata, and does not automatically enable RabbitMQ's priority queue feature; those are two separate mechanisms.
- Never put tokens, passwords, or sensitive personal data in headers just because they aren't in the body.

If requirements can be expressed with a stable routing key and a few wildcards, **topic is usually easier to track**; use headers when criteria are genuinely multi-attribute.

## 7. Default Exchange: Shortcut for One Known Queue

AMQP 0-9-1 has a **default exchange**, named with the empty string `""`. This is a special direct exchange; whenever a queue is declared, RabbitMQ automatically binds it to the default exchange with a routing key equal to the **queue name itself**.

Example:

```java
channel.queueDeclare("lab.choose.jobs", true, false, false, null);
channel.basicPublish(
        "",                                // Default exchange
        "lab.choose.jobs",                 // Routing key = queue name
        null,
        "job-123".getBytes(java.nio.charset.StandardCharsets.UTF_8));
```

Use this when the producer knows the exact queue to send to and a small app/lab doesn't yet need an independent routing topology. However, the producer is then **coupled to the queue name**, so renaming queues or adding independent consumer groups increases coupling.

In multi-service integration systems, a **named** exchange is usually better: publishers emit events under a **business contract**, while consumers and operators decide queues and bindings.

**Note:** the default exchange is a special mechanism; do not treat it like a custom direct exchange where you can add arbitrary bindings. If multiple routing keys/queues are needed, declare a dedicated exchange.

## 8. Choosing an Exchange by Requirements: Decision Table

| Business Question | Starting Choice | Explanation |
|---|---|---|
| Each command goes to **a specific queue type** by exact label? | **Direct** | Clear mapping routing key → queue |
| Multiple workers share jobs from **one queue**? | **Direct or default exchange** | Load sharing is handled by queues/consumers, not exchange type |
| Event has a hierarchical name and each consumer needs **a subset**? | **Topic** | Wildcard bindings select groups by key structure |
| Every registered group needs a **copy** of every event reaching the exchange? | **Fanout** | Sends to all bound queues |
| Routing decision depends on **multiple independent headers**? | **Headers** | Uses `x-match=all/any` and key/value pairs |
| Producer only knows **one queue name** in a simple lab? | **Default exchange** | Publishes with queue name as routing key |
| Need to replay event history after several days? | **Cannot be decided by exchange alone** | Look into RabbitMQ Streams/retention and consumer offset models |
| Need node fault tolerance and durable message protection? | **Cannot be decided by exchange alone** | Look into queue types, durability, quorum queues, publisher confirms |

### Selection Flowchart

```mermaid
flowchart TD
    A["Start from distribution requirement"] --> B{"Every subscribed queue receives?"}
    B -->|Yes| F["Fanout"]
    B -->|No| C{"Need to match multiple headers?"}
    C -->|Yes| H["Headers"]
    C -->|No| D{"Hierarchical event groups / wildcards?"}
    D -->|Yes| T["Topic"]
    D -->|No| E{"Send to one known queue?"}
    E -->|Yes, simple lab| X["Default exchange"]
    E -->|No / multiple exact labels| R["Direct"]
```

**This is a design starting point**, not a rigid law. For example, a topic exchange with exact bindings behaves like direct for those labels; fanout can be mimicked with direct/topic when every queue binds the same key. When choosing, also weigh **observability**, contract extensibility, permissions, and operational cost.

## 9. Four Business Scenarios and Recommended Designs

### 9.1. Generating Invoices: Each Job Needs One Worker

**Requirement:** Order Service emits command `invoice.issue`; the system has three Billing Worker instances processing in parallel. Each command only needs **one worker at a time**.

**Design:**

```text
Publisher
  └── Direct exchange: lab.choose.commands
        └── routing key: invoice.issue
              └── Queue: lab.choose.invoice-jobs
                    ├── Billing Worker 1
                    ├── Billing Worker 2
                    └── Billing Worker 3
```

A **single queue** lets workers compete for jobs; the direct exchange picks the right queue via key `invoice.issue`. After successful processing, acknowledge per policy. If connection drops before ack, the message may be redelivered, so the system **must prevent duplicate invoicing** using a command ID or business key.

**Do not use three separate queues** just because there are three workers if the goal is load sharing. Three queues receiving the same key would execute every job three times across three groups.

### 9.2. Tracking Orders: Each Group Receives a Subset of Events

**Requirement:** Billing reads only `order.created.v1`, Notification reads all V1 Order events, Analytics reads all Commerce-domain events.

**Topic design:**

| Queue | Binding |
|---|---|
| `lab.choose.billing` | `commerce.order.created.v1` |
| `lab.choose.notify` | `commerce.order.*.v1` |
| `lab.choose.analytics` | `commerce.#` |

Order Service publishes `commerce.order.created.v1` to **topic exchange** `lab.choose.events`. All three queues receive this publish. With `commerce.payment.failed.v1`, only Analytics receives it; with `commerce.order.cancelled.v1`, Notification and Analytics receive it.

**Trade-off:** when Order Service emits V2, Analytics will also receive V2 events via `commerce.#`. Analytics must support V2 or discard them under control. Broad bindings do not create schema compatibility by themselves.

### 9.3. Maintenance Notices: Every Department Must Know

**Requirement:** a general announcement about maintenance windows must reach audit logging, monitoring, and notification without splitting by routing key.

**Design:** fanout exchange `lab.choose.broadcast`, with an independent queue per group. When a new group is added, adding a queue/binding suffices; the publisher doesn't need to know the group list.

**Trade-off:** if later the publisher starts emitting millions of unrelated messages daily, every queue still receives all of them, creating waste. When events diversify and consumers only need subsets, consider topic instead of fanout.

### 9.4. Processing Documents by Attributes: Multiple Simultaneous Conditions

**Requirement:** route only documents with metadata `format=json` **and** `priority=high` to the priority processing queue.

**Design:** headers exchange `lab.choose.headers`; bind queue `lab.choose.priority-json` with `x-match=all`, `format=json`, and `priority=high`.

If the publisher sends `format=json, priority=low`, the message does not match the priority queue. If the business only has two or three fixed document types, a direct key like `document.json.high` can be **simpler**. Headers only pay off when combining multiple independent, frequently changing conditions.

## 10. Java Client Hands-On: Comparing All Four Exchange Types

The example below uses **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`), Java 17+, a RabbitMQ node on `localhost:5672`, and vhost `rabbitmq_lab`. User `lab_student` needs declare/publish permissions on exchanges and queues prefixed with `lab.` as set up in the account lab.

Put the password in environment variable `RABBITMQ_PASSWORD`. All exchange/queue names in the example are **distinct names** to avoid colliding with `lab.events` if already created as topic in other lessons.

### 10.1. Declaring Topology and Test Publishing

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.Map;

public class ExchangeChoiceLab {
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

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // 1. Direct: one command type goes into one work queue.
            channel.exchangeDeclare(
                    "lab.choose.commands", BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                    "lab.choose.invoice-jobs", true, false, false, null);
            channel.queueBind(
                    "lab.choose.invoice-jobs",
                    "lab.choose.commands", "invoice.issue");

            // 2. Topic: consumer groups receive distinct event subsets.
            channel.exchangeDeclare(
                    "lab.choose.events", BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(
                    "lab.choose.billing", true, false, false, null);
            channel.queueDeclare(
                    "lab.choose.notify", true, false, false, null);
            channel.queueBind(
                    "lab.choose.billing",
                    "lab.choose.events", "commerce.order.created.v1");
            channel.queueBind(
                    "lab.choose.notify",
                    "lab.choose.events", "commerce.order.*.v1");

            // 3. Fanout: each bound group receives a copy.
            channel.exchangeDeclare(
                    "lab.choose.broadcast", BuiltinExchangeType.FANOUT, true);
            channel.queueDeclare(
                    "lab.choose.audit", true, false, false, null);
            channel.queueDeclare(
                    "lab.choose.monitor", true, false, false, null);
            channel.queueBind(
                    "lab.choose.audit", "lab.choose.broadcast", "");
            channel.queueBind(
                    "lab.choose.monitor", "lab.choose.broadcast", "");

            // 4. Headers: match two metadata fields simultaneously.
            channel.exchangeDeclare(
                    "lab.choose.headers", BuiltinExchangeType.HEADERS, true);
            channel.queueDeclare(
                    "lab.choose.priority-json", true, false, false, null);
            channel.queueBind(
                    "lab.choose.priority-json", "lab.choose.headers", "",
                    Map.of(
                            "x-match", "all",
                            "format", "json",
                            "priority", "high"));

            // Catch unroutable messages when mandatory=true.
            channel.addReturnListener(
                    (code, text, exchange, key, props, body) ->
                            System.err.println(
                                    "Unroutable: " + exchange
                                    + " key=" + key + " reason=" + text));

            channel.confirmSelect();

            publish(channel, "lab.choose.commands", "invoice.issue",
                    "{\"eventId\":\"cmd-1\",\"invoiceId\":\"inv-1\"}",
                    "cmd-1", null);
            publish(channel, "lab.choose.events",
                    "commerce.order.created.v1",
                    "{\"eventId\":\"evt-1\",\"orderId\":\"ord-1\"}",
                    "evt-1", null);
            publish(channel, "lab.choose.broadcast", "",
                    "{\"eventId\":\"evt-2\",\"kind\":\"maintenance\"}",
                    "evt-2", null);
            publish(channel, "lab.choose.headers", "",
                    "{\"eventId\":\"evt-3\",\"documentId\":\"doc-1\"}",
                    "evt-3", Map.of(
                            "format", "json", "priority", "high"));

            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Broker has confirmed the publishes");
        }
    }

    private static void publish(
            Channel channel, String exchange, String routingKey,
            String json, String messageId, Map<String, Object> headers)
            throws Exception {

        AMQP.BasicProperties.Builder builder =
                new AMQP.BasicProperties.Builder()
                        .contentType("application/json")
                        .contentEncoding("utf-8")
                        .messageId(messageId)
                        .deliveryMode(2);

        if (headers != null) {
            builder.headers(headers);
        }

        channel.basicPublish(
                exchange, routingKey, true, builder.build(),
                json.getBytes(StandardCharsets.UTF_8));
    }
}
```

### 10.2. Predicting Outcomes

With queues **initially empty** before running and no active consumers:

| Exchange Published To | Receiving Queue(s) | New Message Count |
|---|---|---:|
| `lab.choose.commands` (direct) | `lab.choose.invoice-jobs` | 1 |
| `lab.choose.events` (topic) | `lab.choose.billing`, `lab.choose.notify` | 1 in each queue |
| `lab.choose.broadcast` (fanout) | `lab.choose.audit`, `lab.choose.monitor` | 1 in each queue |
| `lab.choose.headers` (headers) | `lab.choose.priority-json` | 1 |

If the program runs multiple times, old messages remain in queues so totals increase; if another consumer already received/acked, `ready` counts may drop. **Publisher confirms** only reflect broker confirmation at publish scope; they do not mean consumers processed successfully.

The example sets `mandatory=true` to receive returned messages if no path to a queue is found. To test, publish an extra routing key `invoice.cancel` to `lab.choose.commands` when only binding `invoice.issue` exists. The `addReturnListener` callback will report it unroutable. If the exchange has an alternate exchange routing it to another queue, the return outcome depends on the actual topology.

**Distinguish three situations:**

1. **Publish confirmed successfully:** broker confirmed the publish operation under confirm semantics.
2. **Path to desired queue exists:** requires valid exchange/binding/routing key or handling returned messages.
3. **Business logic processed:** still depends on consumers, acknowledgements, and databases; cannot be inferred from the two items above.

### 10.3. Inspecting via RabbitMQ CLI

If the lab broker runs in a container named `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type durable
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name destination_kind routing_key arguments
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name messages_ready messages_unacknowledged consumers
```

Observe `name` and `type` of the four exchanges, binding keys/arguments, and message counts in each queue. With a **headers exchange**, binding arguments hold `x-match=all` and metadata pairs; the routing key can be left empty.

You can also use the RabbitMQ Management UI when the `rabbitmq_management` plugin is enabled; the UI displays exchanges, queues, bindings, and message metadata fields within account permissions.

### 10.4. Demo Limitations

The code above demonstrates **routing**, without implementing consumers, retry/dead-lettering, complex message serialization, or connection recovery. A real system needs idempotency, ack/confirm handling, invalid-schema controls, load limits, and security. Durable queues and persistent messages are storage-related configurations, not sufficient on their own to assert the entire pipeline "never loses messages."

If an exchange with the same name already exists with a different **type** or incompatible attributes, `exchangeDeclare` can fail with `PRECONDITION_FAILED` and close the channel. **You cannot change an existing exchange's type simply by redeclaring with a new type.** Design a newly named exchange, update bindings/publishers under control, and retire the old exchange per plan.

## 11. Equivalent Configuration with Spring AMQP

In Spring Boot with the `spring-boot-starter-amqp` dependency, `Exchange`, `Queue`, and `Binding` beans express the same topology. The example below declares direct, topic, and fanout; headers can be declared similarly using `HeadersExchange` with binding arguments when actually needed.

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ExchangeChoiceConfig {
    @Bean
    Declarables exchangeChoiceTopology() {
        DirectExchange commands =
                new DirectExchange("lab.choose.commands", true, false);
        TopicExchange events =
                new TopicExchange("lab.choose.events", true, false);
        FanoutExchange broadcast =
                new FanoutExchange("lab.choose.broadcast", true, false);

        Queue invoice =
                QueueBuilder.durable("lab.choose.invoice-jobs").build();
        Queue billing =
                QueueBuilder.durable("lab.choose.billing").build();
        Queue notify =
                QueueBuilder.durable("lab.choose.notify").build();
        Queue audit =
                QueueBuilder.durable("lab.choose.audit").build();
        Queue monitor =
                QueueBuilder.durable("lab.choose.monitor").build();

        return new Declarables(
                commands, events, broadcast,
                invoice, billing, notify, audit, monitor,
                BindingBuilder.bind(invoice)
                        .to(commands).with("invoice.issue"),
                BindingBuilder.bind(billing)
                        .to(events).with("commerce.order.created.v1"),
                BindingBuilder.bind(notify)
                        .to(events).with("commerce.order.*.v1"),
                BindingBuilder.bind(audit).to(broadcast),
                BindingBuilder.bind(monitor).to(broadcast)
        );
    }
}
```

Spring AMQP can use `RabbitAdmin` to declare `Declarables` on connection per framework configuration. If a system assigns topology declaration to infrastructure, publisher/consumer applications may only need the right exchange/queue names and corresponding permissions.

An illustrative publisher using `RabbitTemplate` and consumer:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
class OrderEventProducer {
    private final RabbitTemplate rabbitTemplate;

    OrderEventProducer(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    void publishOrderCreated() {
        String json =
                "{\"eventId\":\"evt-1001\","
                + "\"orderId\":\"ord-9001\",\"schemaVersion\":1}";

        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        props.setContentEncoding("utf-8");
        props.setMessageId("evt-1001");

        rabbitTemplate.send(
                "lab.choose.events", "commerce.order.created.v1",
                new Message(json.getBytes(StandardCharsets.UTF_8), props));
    }
}

@Component
class BillingEventConsumer {
    @RabbitListener(queues = "lab.choose.billing")
    public void handle(Message message) {
        // Demo: in production parse/validate JSON and enforce idempotency.
        System.out.println(
                new String(
                        message.getBody(), StandardCharsets.UTF_8));
    }
}
```

The Spring snippet illustrates **topology and data path**. If using `convertAndSend` with DTOs, configure an appropriate `MessageConverter`/JSON schema; RabbitMQ still transports the body as bytes.

### Connection Configuration for the Lab

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
```

In container environments, `localhost` refers to the container running the app; replace with a RabbitMQ hostname reachable over the network if the broker runs in another container. Never use the `guest` account remotely and never store real passwords in config committed to Git.

When running multiple application instances, distinguish **each instance declaring the same topology** (usually fine if properties match consistently) from **each instance receiving every message**: instances reading the **same queue** still compete, whereas only groups with independent queues get separate message streams.

## 12. Operational Factors That Should Not Be Misjudged via Exchanges

### 12.1. Unroutable Messages: How to Handle Them?

A message published to an exchange may **match no bindings**. For example, `lab.choose.commands` only binds `invoice.issue`, yet the publisher sends `invoice.cancel`.

Ways to handle:

1. In AMQP 0-9-1, publishers use `mandatory=true` and handle **`basic.return`** to detect messages that cannot reach any queue under applicable routing paths.
2. Configure an **alternate exchange** when you want unrouted messages sent to another exchange, e.g., to collect messages for investigation. This is an exchange attribute/fallback path, not a fifth fundamental exchange type.
3. Enable and handle **publisher confirms** to know the broker confirmed the publish at its boundary, while distinguishing confirms from `basic.return`.
4. Monitor returned/unroutable messages, binding errors, and broker observability metrics.

**Publisher confirms do not automatically prove a business queue received the message.** Even if a message is returned for having no route, the broker can still confirm the publish per confirm semantics. If an alternate exchange routes the message, `mandatory`/return handling depends on the fallback topology.

### 12.2. Exchanges and Data Durability Are Separate Layers

| Question | Relevant Configuration/Design |
|---|---|
| Does the exchange survive broker restart? | Exchange **`durable`** attribute |
| Does the queue survive and retain messages across restart/failure? | Queue type, durability, message persistence, replication, and broker mechanisms |
| Does the publisher know broker confirmed the publish? | **Publisher confirms** |
| Does the consumer finish work before completing delivery? | **Consumer acknowledgement** |
| Where do messages go when consumers fail repeatedly? | Bounded retries, **dead-letter exchange/queue** |
| Are business actions duplicated on redelivery? | **Idempotency** at consumer |
| How does the broker tolerate node failures? | Quorum queues/stream replication, cluster topology, ops policies |

For instance, a durable topic exchange can route into a **non-durable queue**; the exchange's durability does not make every message/queue recoverable in all scenarios. Conversely, a quorum queue improves certain queue fault-tolerance traits without fixing wrong routing keys or consumer schema mismatches.

### 12.3. Load and Resources

When one message matches **10 different queues**, the broker must distribute the message to 10 queues. If one consumer group processes slowly, that group's queue can build up a backlog even while other queues operate normally.

With broad topic bindings, fanouts with many groups, and high-volume headers bindings, monitor:

- Publish rate, deliver rate, consumer acknowledgement rate.
- `ready` and `unacked` message counts and processing latency.
- Disk/RAM usage and broker resource alarms.
- Retry, redelivery, and dead-letter rates.
- Connection/channel counts, heartbeat timings, and cluster health.

When backlogs grow, tune consumer count, prefetch, concurrency, queue limits, backpressure, and broker capacity according to workload traits. **Switching fanout to topic only helps if distribution rules actually allow filtering out queues**, rather than being a universal performance fix.

### 12.4. Permissions and Security

RabbitMQ supports users, vhosts, and resource permissions (`configure`/`write`/`read`). For topic exchanges, **topic permissions** can be configured to further restrict publishing/consuming by routing key when granular control is needed.

Notes:

- A user that only publishes generally does not need full permissions to declare/delete queues.
- Name exchanges/queues clearly so regex-based permissions stay manageable.
- Never put sensitive info into routing keys or headers because they can appear in logs and admin tools.
- Use TLS over untrusted networks; manage distinct passwords/secrets per service.
- **Accuracy of routing keys and bodies is the publisher's responsibility.** The broker does not cross-check `commerce.order.created.v1` against `schemaVersion=1` inside JSON.

## 13. Common Design Mistakes

| Symptom or False Assumption | Cause | Fix |
|---|---|---|
| "Choosing direct means a message can only reach one queue" | Multiple queues can bind the same key | Use one queue with competing consumers if only one worker should handle it |
| "Fanout sends each message to all instances" | Fanout sends to **queues**, not every instance on one queue | Give each group needing independent receipt its own queue |
| "Topic `*` matches across multiple dots" | `*` matches only one segment | Use `#` when the contract allows multiple segments |
| "`commerce.order.#` does not match `commerce.order`" | `#` can match 0 segments | Test short key forms as well |
| "Headers exchange reads JSON body" | It matches AMQP headers | Pass metadata properly in properties/headers |
| "Header `priority=high` automatically prioritizes queue processing" | Just a custom application header | If queue priority is needed, study RabbitMQ priority queues and their trade-offs |
| "Using publisher confirm guarantees Billing received the message" | Confirms and routing answer different questions | Handle mandatory/returns and verify bindings |
| "Declaring a durable exchange keeps messages from being lost" | Exchange durability does not replace queue durability/confirms | Design queue type, persistence, confirms, and recovery |
| "Switching direct to topic by redeclaring" | Exchange type attribute is incompatible | Create a new exchange and run a controlled migration |
| "New consumer doesn't support V2 yet, but `#` binding is fine" | Consumer receives unknown schemas and may retry infinitely | Scope bindings by version; upgrade consumers first |
| "Renaming a queue won't affect publishers using default exchange" | Publishers depend on the queue name as routing key | Use a named exchange to reduce coupling as you scale |

### 13.1. A Topology Change Needs a Migration, Not Just a Code Edit

Suppose a system starts with a direct exchange `orders.events`, and later wants to group `commerce.order.*.v1` with topic. Because direct exchange `orders.events` already exists, you cannot redeclare the same name as type topic.

Safe migration approach:

1. Create a new exchange, e.g., `orders.events.topic`, of type topic.
2. Create necessary bindings and queues; decide if messages must flow in parallel during cutover.
3. Upgrade consumers to understand new routing/schemas and test each group independently.
4. Migrate publishers per plan; use confirms and handle unroutable cases.
5. Monitor backlogs, dead-letter queues, and any producers/consumers still using the old exchange.
6. Retire the old exchange only after confirming zero active traffic and dependencies remain.

If dual-publishing the same event to both exchanges during migration, consumers receiving both paths may see duplicates; require **stable `eventId`s** and idempotency, or group-level flow isolation.

## 14. Hands-On Exercises

### Exercise 1 — Choose an Exchange for Each Requirement

Match each requirement with the appropriate exchange type:

1. Audit, monitoring, and notification services all receive a copy of **one general announcement**.
2. Workers share jobs carrying exact key `report.generate`.
3. Consumers receive all `commerce.order.*.v1` events, but not payments.
4. Consumers only receive messages with `format=pdf` and `region=apac`, both placed in headers.
5. A small script sends to queue `lab.choose.jobs` by exact queue name.

**Suggested answers:** (1) fanout; (2) direct and one queue with competing consumers; (3) topic; (4) headers with `x-match=all`; (5) default exchange.

### Exercise 2 — Predict Receiving Queues

On topic exchange `lab.choose.events`:

| Queue | Binding |
|---|---|
| Q1 | `commerce.order.created.v1` |
| Q2 | `commerce.order.*.v1` |
| Q3 | `commerce.#` |

Predict which queues receive keys `commerce.order.created.v1`, `commerce.order.paid.v2`, and `commerce.payment.failed.v1`.

**Answer:**

- `commerce.order.created.v1` → Q1, Q2, Q3.
- `commerce.order.paid.v2` → Q3 only.
- `commerce.payment.failed.v1` → Q3 only.

If you add binding `commerce.order.#` to Q2, Q2 starts receiving V2 as well. Before doing so, verify Q2's consumer understands V2.

### Exercise 3 — Verify Fanout and Competing Consumers

Create a fanout exchange with two queues A and B, each with two consumer instances. Publish 10 messages.

**Prediction:** each queue receives 10 routed messages; the two consumer instances on the **same queue** share deliveries depending on load, prefetch, and ack mechanics. You cannot assume each instance processes exactly 5 messages on every run.

### Exercise 4 — Test Headers Conditions

Create binding `x-match=all, format=json, priority=high`. Publish sequentially:

- Headers `format=json, priority=high`.
- Headers `format=json, priority=low`.
- Headers `format=xml, priority=high`.
- Headers `format=json`, no priority.

**Answer:** only the first message matches the sample binding. Changing `x-match=any` lets messages matching **at least one** condition enter the queue; compare before and after results.

### Exercise 5 — Detect Unroutable Messages

In the lab, a direct exchange binds only `invoice.issue`. Publish `invoice.cancel` with `mandatory=true` and register a return callback. Observe the returned message and publisher confirm, then add an `invoice.cancel` binding to a test queue to compare.

**Expected outcome:** before a route exists, the message is returned via `basic.return`; after a valid binding exists, the exchange routes it into the queue. Confirms must be understood separately from "which queue did the message enter?"

## 15. Review Questions

**Question 1.** Do multiple queues binding the same `invoice.issue` key on a direct exchange all receive the same publish?

**Answer:** Yes, every matching queue receives the message. Direct does not restrict routing to a single queue.

**Question 2.** Does topic binding `commerce.order.*.v1` receive `commerce.order.fulfillment.shipped.v1`?

**Answer:** No, because `*` matches only one word, whereas the sample key has the extra `fulfillment` segment.

**Question 3.** Does fanout need publishers to set a meaningful routing key?

**Answer:** Not for routing decisions: fanout ignores the routing key.

**Question 4.** Does a headers exchange automatically read and match a `currency` field inside a JSON body?

**Answer:** No. It only evaluates configured AMQP headers/binding arguments and does not parse the body.

**Question 5.** Does setting `schemaVersion=2` in the body cause RabbitMQ to send automatically to an `order.created.v2` binding?

**Answer:** No. Publishers must emit the right routing key; the broker does not infer it from the JSON body.

**Question 6.** If a consumer group runs four instances, must it create four queues to share load?

**Answer:** Normally no. Four instances can consume from a single queue to share the work.

**Question 7.** If direct exchange `orders.events` already exists, can you redeclare the same name as topic to switch strategies?

**Answer:** No. Redeclaring with a different type triggers `PRECONDITION_FAILED`; a planned topology migration is required.

## 16. Pre-Deployment Selection Checklist

Before finalizing an exchange type, answer:

1. **Which queues should each publish enter?** One work queue, several grouped queues, or every subscribed queue?
2. **Should routing use exact values, hierarchical structure, or multiple headers?**
3. **Does each business group have its own queue?** Competing consumers, or does each group need a copy?
4. **Do routing keys follow a stable, tested convention?** What happens when adding V2 events/schemas?
5. **Is unroutable handling needed?** Mandatory returns or alternate exchange?
6. **Do messages have serialization/schema contracts and deduplication IDs?**
7. **Are queue types, publisher confirms, consumer acks, retries/DLQ, and load limits designed?**
8. **Are vhost/exchange permissions, topic permissions, and TLS configured properly?**
9. **Is there observability for exchanges, bindings, queue depth, and why messages fail to arrive?**

## 17. Summary

**Direct** suits exact routing labels; **topic** suits event groups with hierarchical routing keys; **fanout** delivers to all bound queues; **headers** routes by multiple metadata attributes. The **default exchange** is convenient when only sending to a single queue by known name.

Good choices start from **business distribution rules**, number of consumer groups, schema evolution needs, and observability. In asynchronous integration systems using RabbitMQ with Java or Spring AMQP, exchanges must be designed alongside **queues, bindings, publisher confirms, consumer acknowledgements, retries/dead-lettering, quorum queues, load limits, security, and cluster operations** so data arrives where it belongs and is processed reliably.