# Wildcards `*` and `#` in Topic Bindings

## 1. Lesson Objectives

In RabbitMQ, a publisher sends a message to an **exchange** along with a **routing key**; the exchange routes the message to queues connected by **bindings**. With a **topic** exchange, a binding key can contain two wildcards: `*` and `#`. Even a small difference between these two characters can cause a queue to receive too many messages or miss messages it needs to process.

This lesson belongs to the **Exchange** chapter in the module on building asynchronous messaging systems with RabbitMQ using Java or Spring AMQP. Wildcard rules also affect how publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limiting, and broker operations are designed.

After studying, you will be able to:

1. Distinguish the **routing key** sent by a publisher from the **binding pattern** on a queue.
2. Accurately explain that `*` matches one segment and `#` matches zero or more segments.
3. Predict which queues receive each message using a matching table.
4. Write and test topic bindings with RabbitMQ Java Client or Spring AMQP.
5. Identify cases of no matching binding, overly broad bindings, and overlapping bindings.
6. Connect topic routing with publisher returns, acknowledgements, retries, and load observability.

## 2. Message Flow Through a Topic Exchange

Suppose Order Service emits an event with routing key `order.payment.changed`:

~~~mermaid
flowchart LR
    P["Order Service<br/>routing key: order.payment.changed"] --> X["Topic exchange<br/>domain.events"]
    X -->|"order.#: matches"| QA["Queue audit.orders"]
    X -->|"order.*.changed: matches"| QB["Queue status.orders"]
    X -.->|"#.failed: no match"| QC["Queue monitor.failures"]
~~~

Both the audit queue and the status queue receive the message; the failures queue does not. This is determined by each queue's **binding key**.

| Component | Example | Role |
| --- | --- | --- |
| **Exchange** | `domain.events`, type=`topic` | Applies pattern-matching rules |
| **Routing key** | `order.payment.changed` | Concrete value accompanying each publish |
| **Binding pattern** | `order.*.changed` | Pattern deciding which queues receive the message |
| **Queue** | `status.orders` | Holds messages for consumers to read |
| **Consumer** | Spring `@RabbitListener` | Processes messages delivered from the queue |

The publisher does not send directly to consumers. It also does not need to know the names of all subscriber queues. Queues can be attached or detached via bindings as consumption needs change.

**Note:** Wildcards are used in **topic exchange bindings**. Setting a publisher's routing key to `order.*` is not a request for RabbitMQ to broadcast all events starting with `order`. Publishers should send a **concrete** routing key per the contract.

## 3. Routing Keys Are Split into Segments by Dots

Topic exchanges treat a routing key as **segments (words)** separated by `.`:

~~~text
order.payment.changed
  │      │      │
  │      │      └── Segment 3: changed
  │      └───────── Segment 2: payment
  └──────────────── Segment 1: order
~~~

A segment can be `a` or `very-long-name`; character length of a segment does not change the `*` rule. Dots are the separator.

Examples of routing keys with different segment counts:

| Routing Key | Segment Count |
| --- | ---: |
| `order` | 1 |
| `order.created` | 2 |
| `order.payment.changed` | 3 |
| `order.shipping.address.changed` | 4 |

For maintainability, a system might standardize on:

~~~text
<domain>.<subdomain>.<action>

order.payment.completed
order.payment.failed
order.shipping.created
inventory.stock.changed
~~~

Not every event is forced to have three segments, but **publishers and subscribers must agree on** the structure. Avoid routing keys containing empty segments like `order..created`, and validate naming conventions on the application side. RabbitMQ does not automatically convert `/` or `_` into dots.

According to AMQP 0-9-1 and RabbitMQ documentation, a routing key has a **255-byte** limit; it is routing metadata, not a place to store JSON, complex IDs, or payloads.

## 4. The `*` Rule: Matches Exactly One Segment

**`*` substitutes for exactly one segment**, regardless of whether that segment is short or long. It does not match 0 segments and does not match 2 or more segments.

Binding:

~~~text
order.*
~~~

| Routing Key | Matches? | Explanation |
| --- | :---: | --- |
| `order.created` | ✅ | `*` = `created` |
| `order.cancelled` | ✅ | `*` = `cancelled` |
| `order` | ❌ | Missing second segment |
| `order.payment.failed` | ❌ | One extra segment |
| `payment.created` | ❌ | First segment differs from `order` |

Three-segment binding:

~~~text
order.*.changed
~~~

| Routing Key | Matches? | Explanation |
| --- | :---: | --- |
| `order.payment.changed` | ✅ | `*` = `payment` |
| `order.shipping.changed` | ✅ | `*` = `shipping` |
| `order.changed` | ❌ | Missing middle segment |
| `order.shipping.address.changed` | ❌ | Two segments between `order` and `changed` |
| `inventory.payment.changed` | ❌ | First segment differs from `order` |

**Do not confuse with globs or regex:** `*.java` is a file glob example, whereas RabbitMQ topic bindings do not use `*` to represent characters within a segment. Pattern `order.creat*` is not syntax for "all events starting with creat." `*` acts as a wildcard only when it forms **an entire segment**.

A binding `*.*` matches routing keys with **exactly two segments**: `order.created` or `payment.failed`, but not `order` or `order.payment.failed`.

## 5. The `#` Rule: Matches 0, 1, or Many Segments

**`#` substitutes for zero, one, or multiple segments**, including when multiple dots lie within the matched portion.

Binding:

~~~text
order.#
~~~

| Routing Key | Matches? | Explanation |
| --- | :---: | --- |
| `order` | ✅ | `#` matches **0 segments** |
| `order.created` | ✅ | `#` matches 1 segment |
| `order.payment.failed` | ✅ | `#` matches 2 segments |
| `order.shipping.address.changed` | ✅ | `#` matches 3 segments |
| `orders.created` | ❌ | `orders` differs from `order` |
| `payment.order.created` | ❌ | Does not start with `order` |

Most commonly missed detail: **`order.#` matches `order` itself**, because `#` does not require any segment. If you require **at least one segment after `order`**, you can use:

~~~text
order.*.#
~~~

This binding forces `*` to match the next segment, and then `#` can match 0 or more additional segments.

### 5.1. Using `#` at the Start or Middle of a Pattern

Binding:

~~~text
#.failed
~~~

| Routing Key | Matches? | Reason |
| --- | :---: | --- |
| `failed` | ✅ | `#` = 0 segments |
| `payment.failed` | ✅ | `#` = 1 segment |
| `order.payment.failed` | ✅ | `#` = 2 segments |
| `order.gateway.retry.failed` | ✅ | `#` = 3 segments |
| `payment.failure` | ❌ | Does not end with segment `failed` |

Binding:

~~~text
order.#.failed
~~~

Matches `order.failed`, `order.payment.failed`, and `order.gateway.retry.failed`; does **not** match `order.payment.completed`.

If at least one segment is required between `order` and `failed`, you can use `order.*.#.failed`. Then `order.failed` does not match, while `order.payment.failed` does.

### 5.2. A Binding Consisting Solely of `#`

A `#` binding on a **topic exchange** matches every routing key. A queue bound with `#` can receive all messages published to that exchange, similar to a full subscriber on a fanout exchange.

Be cautious: `#` receives future new events too, easily creating backlogs, increasing bandwidth, and forcing consumers to handle unknown schemas. It does not grant security permissions by itself; publish/consume access is controlled by RabbitMQ permissions and application logic.

## 6. Comparing `*` and `#` in a Summary Table

| Feature | `*` | `#` |
| --- | --- | --- |
| Number of segments matched | Exactly **1** | **0 or more** |
| Can match 0 segments? | No | Yes |
| Typical binding | `order.*` | `order.#` |
| Matches `order` with above pattern? | No | Yes |
| Matches `order.created`? | Yes | Yes |
| Matches `order.payment.failed`? | No | Yes |
| Use case | Strict filtering by fixed depth | Prefix/suffix filtering with variable depth |

Pattern check table:

| Binding Pattern | `order` | `order.created` | `order.payment.changed` | `payment.failed` |
| --- | :---: | :---: | :---: | :---: |
| `order.*` | ❌ | ✅ | ❌ | ❌ |
| `order.#` | ✅ | ✅ | ✅ | ❌ |
| `order.*.changed` | ❌ | ❌ | ✅ | ❌ |
| `order.#.changed` | ❌ | ❌ | ✅ | ❌ |
| `#.failed` | ❌ | ❌ | ❌ | ✅ |
| `*.*` | ❌ | ✅ | ❌ | ✅ |
| `#` | ✅ | ✅ | ✅ | ✅ |

To check manually, split the routing key and pattern at dots. Each `*` consumes **one segment**; each `#` can consume **zero or more segments**. Fixed segments must match identically.

## 7. Designing Routing for Three Services in One System

Suppose Order Service and Payment Service emit events to topic exchange `domain.events`. Three subscribers have requirements:

- **Audit Service** wants all routing keys under the `order` domain: binding `order.#`.
- **Order Status Service** only wants three-segment events of form `order.<domain-name>.changed`: binding `order.*.changed`.
- **Failure Monitor** wants all events ending with segment `failed`: binding `#.failed`.

~~~mermaid
flowchart LR
    P["Order & Payment Services"] --> X["Topic exchange<br/>domain.events"]
    X -->|"order.#"| Q1["audit.orders"]
    X -->|"order.*.changed"| Q2["status.orders"]
    X -->|"#.failed"| Q3["monitor.failures"]
    Q1 --> C1["Audit Consumer"]
    Q2 --> C2["Status Consumer"]
    Q3 --> C3["Failure Monitor"]
~~~

For each publish below, the receiving queues are predicted as:

| Routing Key | `audit.orders` | `status.orders` | `monitor.failures` |
| --- | :---: | :---: | :---: |
| `order` | ✅ | ❌ | ❌ |
| `order.created` | ✅ | ❌ | ❌ |
| `order.payment.changed` | ✅ | ✅ | ❌ |
| `order.shipping.address.changed` | ✅ | ❌ | ❌ |
| `order.payment.failed` | ✅ | ❌ | ✅ |
| `payment.failed` | ❌ | ❌ | ✅ |
| `inventory.updated` | ❌ | ❌ | ❌ |

Assuming empty queues, no consumers, no TTL/limits, and no extra bindings, after seven publishes (one message per routing key):

- `audit.orders` has **5 messages**.
- `status.orders` has **1 message**.
- `monitor.failures` has **2 messages**.
- `inventory.updated` is not routed to any queue.

**Actual queue counts may differ from predictions if** queues already held old messages, consumers acked messages, queue TTL/overflow applied, or a message wasn't received by the broker. This is a **routing logic** table and should be distinguished from runtime metrics.

## 8. What If Two Bindings Both Match the Same Queue?

Suppose queue `audit.orders` has both:

~~~text
order.#
order.*.changed
~~~

Message `order.payment.changed` matches **both bindings**, yet RabbitMQ routes **one logical copy** to **that same queue** for a single publish. Do not confuse multiple bindings with multiple deliveries.

Conversely, if two separate queues both match, **each queue receives a delivery**, such as both Audit and Status Services receiving the event. If two consumers read **one queue**, the consumers normally **share** message deliveries (competing consumers); each consumer does not independently receive a copy of every event.

### 8.1. Topic Does Not Pick the "Most Specific Binding"

A message can match a broad binding `#`, a medium binding `order.#`, and a specific binding `order.payment.changed` simultaneously. A topic exchange routes to **every queue with a matching binding**; a more specific binding does not override a broader binding.

### 8.2. Topic Without Wildcards Acts Like Exact Match

Binding `order.created` on a topic exchange matches only routing key `order.created`. When **there is no `*` or `#`**, topic routing behaves like a direct exchange in terms of exact matching. This allows the same exchange to hold both fixed bindings and wildcard bindings when architecturally justified.

## 9. Conventions for Designing Maintainable Bindings

A good binding should express **the exact business scope the consumer is responsible for**.

| Requirement | Suggested Binding | Caveat |
| --- | --- | --- |
| Receive order creation only | `order.created` | Exactly one event type |
| Any `order` key with exactly two segments | `order.*` | Excludes three-segment events |
| Any key starting with `order` | `order.#` | Also includes the bare key `order` |
| `changed` events with exactly three segments in `order` | `order.*.changed` | Excludes `order.shipping.address.changed` |
| Any event ending with `failed` | `#.failed` | Can span many domains |
| Failure events under `order` at any depth | `order.#.failed` | Includes `order.failed` |
| Receive everything on the exchange | `#` | Needs load/security review |
| Any key with exactly two segments | `*.*` | Does not filter by domain |

Other rules:

1. **Casing:** use lowercase consistently; `order.created` and `Order.Created` are different keys.
2. **Delimiter:** `order/payment/failed` is not three topic segments; you must use `order.payment.failed`.
3. **Wildcards:** `*` and `#` are used as **whole segments**; pattern `order.creat*` is not syntax for "match all names starting with creat."
4. **Metadata:** topic exchanges route by routing key, **not** by JSON body or custom `headers`. To match headers, use another exchange type or handle it in the consumer.
5. **Contract evolution:** adding a segment to a routing key can break old `*` bindings. Use versioning and compatibility testing when renaming keys.
6. **Avoid as authorization keys:** a tenant identifier in a routing key does not replace user/vhost permissions and identity checks.

## 10. Java Client: Declaring Topic Exchange and Testing Routing

The example uses RabbitMQ Java Client (Maven dependency `com.rabbitmq:amqp-client`). Lab broker runs on `localhost:5672`. Set appropriate `RABBITMQ_USER` and `RABBITMQ_PASSWORD` environment variables; the program requires Java 11+.

### 10.1. One-Shot Java Test Code

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public class TopicWildcardLab {
    private static final String EX = "lab.topic.events";
    private static final String AUDIT = "lab.topic.audit.orders";
    private static final String STATUS = "lab.topic.status.orders";
    private static final String FAILURES = "lab.topic.monitor.failures";

    private static final String[] KEYS = {
        "order",
        "order.created",
        "order.payment.changed",
        "order.shipping.address.changed",
        "order.payment.failed",
        "payment.failed",
        "inventory.updated"
    };

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException(
                "Must set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(password);

        try (Connection connection = factory.newConnection("topic-lab");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(EX, BuiltinExchangeType.TOPIC, true);
            channel.queueDeclare(AUDIT, true, false, false, null);
            channel.queueDeclare(STATUS, true, false, false, null);
            channel.queueDeclare(FAILURES, true, false, false, null);

            channel.queueBind(AUDIT, EX, "order.#");
            channel.queueBind(STATUS, EX, "order.*.changed");
            channel.queueBind(FAILURES, EX, "#.failed");

            channel.confirmSelect();
            for (String key : KEYS) {
                byte[] body = ("routingKey=" + key)
                    .getBytes(StandardCharsets.UTF_8);
                channel.basicPublish(
                    EX, key,
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    body
                );
            }
            channel.waitForConfirmsOrDie(5_000);

            printAndDrain(channel, AUDIT);
            printAndDrain(channel, STATUS);
            printAndDrain(channel, FAILURES);
        }
    }

    static void printAndDrain(Channel channel, String queue)
            throws Exception {
        int count = 0;
        GetResponse response;
        while ((response = channel.basicGet(queue, true)) != null) {
            count++;
            System.out.println(queue + " <- " +
                new String(response.getBody(), StandardCharsets.UTF_8));
        }
        System.out.println(queue + " count=" + count);
    }
}
~~~

With initially empty queues and no other consumers, after publishing and draining:

~~~text
lab.topic.audit.orders count=5
lab.topic.status.orders count=1
lab.topic.monitor.failures count=2
~~~

**Note:** `basicGet(queue, true)` uses auto-ack to keep the illustration simple; messages are removed from the queue. In production applications, consume continuously and acknowledge after business processing succeeds. `waitForConfirmsOrDie` is a broker-side **publisher confirm**, not a consumer acknowledgement.

The example declares durable queues and a durable exchange, which requires proper permissions and consistent topology. Redeclaring an exchange with the same name and different type, or a queue with the same name and different parameters, can cause `PRECONDITION_FAILED`, closing the channel.

### 10.2. Role of Each Call

| Java Client | Meaning |
| --- | --- |
| `exchangeDeclare(EX, TOPIC, true)` | Creates a durable topic exchange |
| `queueDeclare(...)` | Creates queues for consumers to read |
| `queueBind(queue, EX, pattern)` | Registers a wildcard pattern for the queue |
| `basicPublish(EX, key, properties, body)` | Publishes with a **concrete** routing key |
| `confirmSelect()` | Enables publisher confirms on the channel |
| `basicGet(queue, true)` | Reads and auto-acks for a quick smoke test |

To verify successful processing after routing, you must have consumer handlers and appropriate ack/nack, retry, and DLQ policies; the publish calls above only serve as a routing smoke test.

## 11. Spring AMQP: Declaring Bindings and Publishing

In Spring Boot with the `spring-boot-starter-amqp` dependency, topology can be declared centrally using `Declarables`.

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class TopicTopology {
    @Bean
    Declarables topicDeclarables() {
        TopicExchange ex =
            new TopicExchange("lab.topic.events", true, false);
        Queue audit = new Queue("lab.topic.audit.orders", true);
        Queue status = new Queue("lab.topic.status.orders", true);
        Queue failures = new Queue("lab.topic.monitor.failures", true);

        return new Declarables(
            ex, audit, status, failures,
            BindingBuilder.bind(audit).to(ex).with("order.#"),
            BindingBuilder.bind(status).to(ex)
                .with("order.*.changed"),
            BindingBuilder.bind(failures).to(ex).with("#.failed")
        );
    }
}
~~~

Spring AMQP can declare topology on the broker via `RabbitAdmin` when the application is appropriately configured (Spring Boot starters typically provide default configuration). If queues/bindings do not appear in RabbitMQ, check the vhost, `configure` permissions, auto-declaration enablement, and application logs.

Publisher:

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class TopicPublisher {
    private final RabbitTemplate rabbit;

    TopicPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    void publish(String routingKey, String payload) {
        rabbit.convertAndSend("lab.topic.events", routingKey, payload);
    }
}
~~~

Consumer:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class TopicListeners {
    @RabbitListener(queues = "lab.topic.audit.orders")
    void audit(String body) {
        System.out.println("AUDIT: " + body);
    }

    @RabbitListener(queues = "lab.topic.status.orders")
    void status(String body) {
        System.out.println("STATUS: " + body);
    }

    @RabbitListener(queues = "lab.topic.monitor.failures")
    void failures(String body) {
        System.out.println("FAILURES: " + body);
    }
}
~~~

If these listeners are running, they may consume messages before the Java Client smoke test calls `basicGet`. When comparing ready message counts, stop competing consumers or use an isolated lab vhost/queue.

Spring listener containers with `acknowledge-mode=AUTO` usually ack after the listener finishes successfully; this differs from AMQP protocol `autoAck=true`. Topic matching **does not determine** when a consumer acks.

## 12. Inspecting with RabbitMQ Management UI and CLI

### 12.1. Management UI

If the broker has the Management Plugin at `http://localhost:15672`:

1. Go to **Exchanges** and create a durable **topic** exchange `lab.topic.events`.
2. Create three queues `lab.topic.audit.orders`, `lab.topic.status.orders`, `lab.topic.monitor.failures`.
3. Create the corresponding bindings: `order.#`, `order.*.changed`, and `#.failed`.
4. Open the exchange and publish the routing keys from the table in Section 7.
5. Open **Queues and Streams**, observe **Ready** message counts, and try **Get messages** to inspect bodies.

The UI layout may vary across versions, but the exchange–binding–queue principles remain the same.

### 12.2. Inspecting Configuration from CLI

If the broker runs in a Compose service named `rabbitmq`:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_bindings source_name destination_name routing_key
docker compose exec rabbitmq rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
~~~

Check the right **virtual host**, and remember that queues with active consumers may have zero Ready messages immediately after publishing.

### 12.3. Testing Boundary Cases

Try these three pairs:

- `order.#` with routing key `order`: **matches**.
- `order.*.changed` with `order.shipping.address.changed`: **does not match**.
- `#.failed` with `failed`: **matches**.

The **0-segment** and **extra-segment** cases usually uncover bugs faster than only testing the happy path `order.payment.changed`.

## 13. If No Queue Matches, Where Does the Message Go?

Suppose exchange `lab.topic.events` has the three bindings from Section 7, and the publisher sends routing key `inventory.updated`. No queue matches.

In a standard setup **without an alternate exchange** and without requesting unroutable returns, the broker may drop the message from the routing path. However, the publisher may still receive a **publisher confirm ACK** because the broker processed the publish. Confirms **do not prove** any queue received the message, let alone that a consumer processed it successfully.

### 13.1. Detecting Unroutable Messages with `mandatory`

RabbitMQ allows publishers to publish with `mandatory=true` and register a **publisher return callback** to receive messages that cannot be routed to a queue per the exchange's configured behavior.

Java Client overload example:

~~~java
channel.basicPublish(
    "lab.topic.events", "inventory.updated", true,
    MessageProperties.PERSISTENT_TEXT_PLAIN,
    "must-route".getBytes(StandardCharsets.UTF_8)
);
~~~

The snippet above **only** shows how to enable mandatory on the publish call. To actually handle returns, you must register a callback and observe `basic.return` events. Never treat `basicPublish` returning or a publisher confirm ACK as proof that a business consumer processed the message.

An **alternate exchange** can be configured to route messages matching no binding into a monitoring queue when needed. However, an event having no subscribers is sometimes intentional by design; choosing to return or alert must come from the business contract.

### 13.2. Entered the Queue, Yet Consumer Isn't Processing?

That is a **post-routing** issue. Check consumer count, `messages_ready`, `messages_unacknowledged`, listener exceptions, queue read permissions, ack/nack, and dead-lettering. Wildcards only decide the **destination queue**; they do not make the handler run successfully.

## 14. Relation to Retries, Dead-Lettering, and Durability

### 14.1. Dead-Lettering Also Follows Routing

When a message is rejected/nacked with requeue=false, expires via TTL, or is dead-lettered by another rule, RabbitMQ can publish that message to a **dead-letter exchange** (DLX) if the queue is configured for it.

A DLX can be a topic exchange. For example:

~~~text
Work queue: orders.work
DLX: orders.dlx (type=topic)
Dead-letter routing key: order.payment.failed

Error queue: orders.errors
Binding to orders.dlx: order.#.failed
~~~

In this example, `order.#.failed` receives `order.payment.failed`. If no new routing key is set for dead-lettering, RabbitMQ normally reuses the original routing key per the corresponding mechanism; if `x-dead-letter-routing-key` is specified, verify it against patterns on the DLX.

Do not use a single `#` binding for an entire DLQ if different failure domains need separate retention, permissions, and handling workflows.

### 14.2. Quorum Queues Do Not Change Wildcard Rules

Topic exchanges route the same way whether destination queues are **classic queues** or **quorum queues**. Quorum queues add replication/durability mechanisms and corresponding resource costs. Overly broad bindings can pull many unnecessary messages into quorum queues, increasing storage/network usage and latency.

Publisher confirms, consumer acknowledgements, idempotency, and bounded retries remain separate responsibilities. An accurate binding does not guarantee exactly-once business processing.

### 14.3. Load Limiting and Security

Overly broad bindings like `#` or `order.#` can make queues accumulate quickly. You should:

- Use narrow patterns matching business needs.
- Keep each subscriber independent on its own queue when broadcasting events to multiple services.
- Monitor ready/unacked counts, publish rate, ack rate, backlog bytes, and DLQ depth.
- Tune prefetch and consumer concurrency to protect databases/downstreams.
- Separate user/vhost/exchange/queue permissions and protect transport with TLS where needed.
- Do not rely on a routing key containing a tenant ID to authorize data access.

## 15. Common Pitfalls

| Misconception | Reality |
| --- | --- |
| `*` matches any number of segments | `*` matches **exactly one** segment |
| `#` must match at least one segment | `#` can match **0 segments** |
| `order.#` does not match `order` | It **does match** |
| `order.*` matches `order.payment.failed` | No, this key has three segments |
| `*.failed` receives all keys ending in failed | Only matches **two-segment** keys |
| Topic only sends to the most specific binding | Sends to **every queue** with a matching binding |
| Two matching bindings put two copies in one queue | One publish creates **one logical copy on the same queue** |
| Putting wildcards in a routing key requests broadcast | Wildcards only evaluate in **binding patterns** |
| Header `eventType` replaces topic routing key | Topic routes using the **routing key** |
| Publisher confirm ACK = business success | Confirm only acknowledges publish at the **broker** |
| Topic bindings can replace tenant access control | **Authn/authz** must be enforced independently |

## 16. Exercises and Self-Check Checklist

### 16.1. Predict Before Practicing

Given four bindings on the same topic exchange:

~~~text
Q_A <- order.*
Q_B <- order.#.failed
Q_C <- *.created
Q_D <- #
~~~

Fill in the "matches" cells, then open RabbitMQ Management UI to verify:

| Routing Key | Q_A | Q_B | Q_C | Q_D |
| --- | :---: | :---: | :---: | :---: |
| `order.created` | ? | ? | ? | ? |
| `order.failed` | ? | ? | ? | ? |
| `order.payment.failed` | ? | ? | ? | ? |
| `inventory.created` | ? | ? | ? | ? |
| `order.payment.created` | ? | ? | ? | ? |

**Answers:**

| Routing Key | Q_A | Q_B | Q_C | Q_D |
| --- | :---: | :---: | :---: | :---: |
| `order.created` | ✅ | ❌ | ✅ | ✅ |
| `order.failed` | ✅ | ✅ | ❌ | ✅ |
| `order.payment.failed` | ❌ | ✅ | ❌ | ✅ |
| `inventory.created` | ❌ | ❌ | ✅ | ✅ |
| `order.payment.created` | ❌ | ❌ | ❌ | ✅ |

### 16.2. Review Questions

1. How do `*` and `#` differ in the number of segments they match?
2. Why does `order.#` receive `order` while `order.*` does not?
3. Does `order.*.changed` receive `order.shipping.address.changed`?
4. A queue has both `order.#` and `order.payment.changed` bindings. How many copies does it receive from one publish of `order.payment.changed`?
5. Why do two services need two separate queues if both must see every event?
6. When publisher confirm ACKs but the queue has no messages, what should you check?
7. How does changing a routing key from `order.payment.changed` to `order.payment.status.changed` affect old bindings?
8. When should you use `order.#.failed` instead of `#.failed`?
9. What happens to observability and resources if every subscriber binds `#`?
10. Is a routing key a data authorization mechanism?

### 16.3. Topology Design Checklist

- [ ] Routing key contract clearly defines names, segment counts, dots, and letter casing.
- [ ] Tested both `#` matching 0 segments and `*` not matching missing/extra segments.
- [ ] Each binding has a table of expected **matching / non-matching** keys.
- [ ] Each independent subscriber has its own queue if it needs to see every event.
- [ ] Unroutable handling is implemented if required by business logic, distinguishing confirms from returns.
- [ ] Evaluated the impact of `#` on throughput, backlog, and quorum queues.
- [ ] Appropriate consumer acknowledgements, retries, DLQ, and idempotency are in place.
- [ ] Proper permissions are configured; routing keys are not used for security.

## 17. Summary

In RabbitMQ **topic bindings**, segments are separated by dots:

- `*` matches **exactly one segment**.
- `#` matches **0, 1, or more segments**.
- The exchange routes each publish to **all queues with a matching binding**.
- Publishers supply concrete routing keys; bindings contain patterns.
- Topic routing decides where messages go, while publisher confirms, consumer acknowledgements, retries, dead-lettering, and queue durability solve **other** problems.

By defining clear keys and testing boundary cases, Java or Spring AMQP applications can easily scale subscribers while maintaining control over schema changes, broker load, and message path accuracy.

### References

- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Tutorial 5: Topics (Java)](https://www.rabbitmq.com/tutorials/tutorial-five-java)
- [RabbitMQ — Tutorial 5: Topics (Spring AMQP)](https://www.rabbitmq.com/tutorials/tutorial-five-spring-amqp)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)