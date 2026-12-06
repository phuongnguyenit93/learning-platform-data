# Designing Routing Keys by Business Domain and Event Type

> **Chapter:** Topology and Routing  
> **Lesson:** Designing Routing Keys by Business Domain and Event Type  
> **Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — designing asynchronous messaging systems with RabbitMQ, exchanging events via exchange–queue–binding, sending/receiving with Java or Spring AMQP, handling publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

## 1. Objectives and Expected Outcomes

After this lesson, you will be able to:

1. Distinguish a **publish routing key**, a **queue binding key/pattern**, an **exchange name**, and an **event type in JSON**.
2. Propose a consistent routing key convention based on **business domain – business entity – event**, rather than Java class names, queue names, or technical operation names.
3. Explain and accurately predict how a `topic exchange` matches `*` and `#`; know when to use `direct`, `fanout`, or topic.
4. Organize topology so each service receives **only the event types it needs to process**, rather than filtering everything in Java code after receipt.
5. Design versioning and migration workflows when renaming domains, event types, or binding patterns without silently dropping messages.
6. Practice with Java Client/Spring AMQP, verify Routing → Queue via Management UI and CLI, and identify **unroutable messages**, publisher returns, and confirms.
7. Avoid anti-patterns such as routing keys containing order IDs, sensitive data, Java class version numbers, or environment info outside the business contract.

**Acceptance outcome:** build a topic exchange with four queues and distinct bindings; send six sample events, accurately predict which queues receive each event, measure actual message counts, and explain why unmatched keys are not retained without a destination/alternate exchange.

## 2. Where Does the Routing Key Live in AMQP?

A publisher sends a message to an **exchange** using `basic.publish`, with two critical values:

- **Exchange name:** identifies which exchange is responsible for routing.
- **Routing key:** a string set by the publisher for the exchange to evaluate according to its routing mechanism.

The broker matches the routing key against **bindings** between exchanges and queues. **Consumers do not have to pull all messages from an exchange and decide what they need**: routing is performed by RabbitMQ **before messages enter any queue**.

```mermaid
flowchart LR
    P["Order / Payment / Logistics\nPublisher"] -->|"routingKey = commerce.payment.completed"| E{"lab.business.events\nTopic exchange"}
    E -->|"Binding: commerce.payment.*"| Q1[("lab.routing.billing.q")]
    E -->|"Binding: commerce.#"| Q2[("lab.routing.audit.q")]
    E -.->|"Does not match commerce.order.created"| Q3[("lab.routing.fulfillment.q")]
    Q1 --> C1["Billing consumer"]
    Q2 --> C2["Audit consumer"]
```

From a single publish, **each queue with a matching binding receives one copy**. ACKing a message in the Billing queue does not ACK for Audit. If Billing has multiple workers subscribing to **one queue**, they share deliveries; not every worker gets a copy.

### 2.1 Four Commonly Confused Concepts

| Component | Example | Responsibility |
|---|---|---|
| Exchange | `lab.business.events` | Defines the "publishing endpoint" and routing strategy, such as `topic`. |
| **Routing key** on message | `commerce.payment.completed` | Expresses the **intended routing classification** in business language, passed to `basic.publish`. |
| **Binding key/pattern** | `commerce.payment.*` | Subscription rule connecting a queue to an exchange. |
| Payload `eventType` | `"commerce.payment.completed"` | Data contract so consumers understand the **meaning** of the event. |

A routing key **is not a queue name**. Queues can be named after their consumption purpose (`billing.events.q`, `audit.events.q`); producers should know **the events they emit**, not the list of downstream service queues.

A routing key is also **not a Java class name**. A producer `com.example.payment.PaymentCompletedEvent` can change packages or move to Kotlin or Go, while the contract `commerce.payment.completed` stays intact.

### 2.2 Exchange Type Determines What the Routing Key Means

| Exchange type | How routing key is used | When appropriate |
|---|---|---|
| `direct` | **Exact** match against binding key. | Small set of fixed keys; exact routing needed. |
| **`topic`** | Dot-separated word matching with `*`/`#` wildcards in **bindings**. | Subscriptions by domain/aggregate/event with flexible event groupings. |
| `fanout` | **Ignores routing key**, delivers to all bound queues. | All subscribers need every message. |
| `headers` | Relies on message headers/arguments instead of routing key. | Routing on special multi-field metadata combinations. |
| Default exchange `""` | A `direct exchange` with automatic bindings by queue name. | Direct send by queue name in labs/simple flows. |

**This lesson prioritizes `topic exchange`** because the routing key structure can carry business domain semantics, letting consumers subscribe to arbitrary subsets of events as needed.

## 3. Designing Routing Keys from Business Language

### 3.1 Recommended Convention: `domain.aggregate.event`

Example:

```text
<domain>.<aggregate-or-entity>.<event>
```

- **`domain`:** stable bounded context/business domain, e.g., `commerce`, `logistics`, `identity`.
- **`aggregate-or-entity`:** business object or concept emitting the event, e.g., `order`, `payment`, `shipment`.
- **`event`:** action/state that occurred, usually expressed in **past tense** for event notifications, e.g., `created`, `completed`, `cancelled`, `dispatched`.

Examples:

| Routing key | Domain | Entity | Event |
|---|---|---|---|
| `commerce.order.created` | Commerce | Order | Order created |
| `commerce.order.cancelled` | Commerce | Order | Order cancelled |
| `commerce.payment.completed` | Commerce | Payment | Payment completed |
| `commerce.payment.failed` | Commerce | Payment | Payment failed |
| `logistics.shipment.dispatched` | Logistics | Shipment | Package left warehouse |
| `identity.user.registered` | Identity | User | User registered |

The three-segment convention is an **architectural choice for maintainability**, not a format enforced by RabbitMQ. Topic exchanges allow varying segment counts, though a consistent structure helps teams write accurate bindings and reduce errors.

### 3.2 Naming Constraints Should Be Formalized as a Contract

A pragmatic internal policy:

- Use **lowercase ASCII**, e.g., `commerce.payment.completed`. Topic matching is case-sensitive; `Commerce.Payment.Completed` **differs** from `commerce.payment.completed`.
- Use dots `.` solely to **separate semantic levels**, never mixed with arbitrary free-form data.
- Avoid spaces, consecutive dots, leading/trailing dots, or empty segments.
- Choose **singular nouns** for aggregates and past-tense terms for events; use identical terminology across code, schemas, and docs.
- Put `*`/`#` in **binding patterns**, rather than treating them as symbols for producers to "broadcast everything".
- Keep segment counts reasonable. AMQP 0-9-1 routing keys are limited to **255 bytes**, not 255 arbitrary Unicode characters. Concise, stable conventions are easier to operate than overly long keys.
- **Never embed secrets or PII** such as emails, card numbers, access tokens, or usernames in routing keys. Routing metadata can leak through logs, monitoring, and system observability views.

If an organization uses another convention, such as `sales.order.v1.created`, that works too. What matters is **clear standards, clear ownership, and compatibility tests**, not forcing every system into exactly three segments.

### 3.3 Distinguish Events and Commands

An **event** states something that already happened:

```text
commerce.order.created
commerce.payment.completed
logistics.shipment.dispatched
```

A **command** asks another component to perform work:

```text
commerce.payment.capture.requested
logistics.shipment.create.requested
```

Commands may need a single designated processor and dedicated retry/idempotency rules; events may interest many services. Avoid mixing events and commands in the same key set without documenting semantics clearly. For `commerce.payment.completed`, the producer does not need to know whether Billing, Notifications, or Analytics consumes it.

### 3.4 Domain Name or Microservice Name?

The business domain should reflect **semantics** rather than deployment names. For example:

| Recommended | Avoid | Why |
|---|---|---|
| `commerce.order.created` | `order-service-v2.created` | Services can be renamed, split/merged, or deployed under different versions. |
| `commerce.payment.failed` | `paymentController.exception` | Internal exceptions are not always business events. |
| `logistics.shipment.dispatched` | `rabbitmq.delivery.queue1` | Do not tie contracts to infrastructure or downstream queue names. |
| `identity.user.registered` | `UserRegisteredEvent.class` | Java class names are not cross-language protocols. |

When bounded-context boundaries truly change, that is a **routing contract change** requiring migration, rather than silently editing strings in code.

## 4. Topic Exchange Rules: `*` and `#`

With a **topic exchange**, routing keys consist of **words** separated by `.`. Binding keys can use two wildcards:

- `*`: matches **exactly one word**.
- `#`: matches **zero or more words**.

Examples:

| Binding key | Receives `commerce.order.created`? | Receives `commerce.payment.completed`? | Receives `logistics.shipment.dispatched`? |
|---|---|---|---|
| `commerce.order.created` | Yes | No | No |
| `commerce.order.*` | Yes | No | No |
| `commerce.*.completed` | No | Yes | No |
| `commerce.#` | Yes | Yes | No |
| `*.shipment.*` | No | No | Yes |
| `#` | Yes | Yes | Yes |
| `commerce.payment.*` | No | Yes | No |

### 4.1 Wildcards Do Not Match Arbitrary Depth

Example:

```text
Binding: commerce.payment.*

Matches:
  commerce.payment.completed
  commerce.payment.failed

Does NOT match:
  commerce.payment
  commerce.payment.completed.card
```

Conversely:

```text
Binding: commerce.payment.#

Matches:
  commerce.payment
  commerce.payment.completed
  commerce.payment.completed.card
```

`*` and `#` carry **meaning in topic exchange bindings**. Do not apply these wildcard rules to `direct` or `fanout` exchanges; they use different routing algorithms.

### 4.2 What If One Queue Has Multiple Bindings?

One queue can register multiple patterns:

```text
billing.q
  ├── commerce.payment.*
  └── commerce.order.created
```

If a routing key matches multiple bindings on **the same queue**, RabbitMQ does not place two independent copies of the same publish into that queue. To have two functional groups receive every event, create **two separate queues**. If multiple workers share one queue, they **compete** for deliveries.

### 4.3 What Happens When You Bind Too Broadly?

An audit queue bound with `commerce.#` receives **every event in the Commerce domain**, including event types that did not exist when you wrote the code. That helps auditing when truly required, but also brings consequences:

- Backlog grows whenever a new event is added to the domain.
- Older consumers may not support new schemas.
- Sensitive or irrelevant data can reach an overly broad subscriber.
- Handlers failing on unexpected event types can loop in reject/requeue cycles.

Therefore, for business consumers, prefer the **narrowest pattern meeting actual requirements**. `#` is not a default setting for every queue.

## 5. Designing Topology by Subscriber Needs

Consider a system with four processing groups:

- **Fulfillment:** only needs to know about newly created orders to start preparing shipments.
- **Billing:** handles payment status changes.
- **Audit:** records all events in the Commerce domain.
- **Shipment Tracking:** tracks shipment events in the Logistics domain.

We use **one topic exchange** named `lab.business.events` and **four independent queues**.

```mermaid
flowchart TB
    P["Producers:\nCommerce + Logistics"] --> E{"Topic exchange\nlab.business.events"}
    E -->|"commerce.order.created"| F[("lab.routing.fulfillment.q")]
    E -->|"commerce.payment.*"| B[("lab.routing.billing.q")]
    E -->|"commerce.#"| A[("lab.routing.audit.q")]
    E -->|"logistics.shipment.*"| T[("lab.routing.tracking.q")]
    F --> FC["Fulfillment worker"]
    B --> BC["Billing worker"]
    A --> AC["Audit worker"]
    T --> TC["Tracking worker"]
```

### 5.1 Binding Table

| Destination queue | Binding pattern | Subscription intent |
|---|---|---|
| `lab.routing.fulfillment.q` | `commerce.order.created` | Only newly created orders. |
| `lab.routing.billing.q` | `commerce.payment.*` | Payment events with one trailing word after `payment`. |
| `lab.routing.audit.q` | `commerce.#` | All routing keys in the Commerce domain, including new events. |
| `lab.routing.tracking.q` | `logistics.shipment.*` | Shipment updates following the three-segment structure. |

Publishers **do not need** to know the names of the four queues. Publishers only choose the exchange and routing key per contract. Subscribers own bindings according to agreed needs and permissions.

### 5.2 Predicted Outcome Matrix

| Published routing key | Fulfillment | Billing | Audit | Tracking | Total queues |
|---|:---:|:---:|:---:|:---:|---:|
| `commerce.order.created` | ✓ | – | ✓ | – | 2 |
| `commerce.order.cancelled` | – | – | ✓ | – | 1 |
| `commerce.payment.completed` | – | ✓ | ✓ | – | 2 |
| `commerce.payment.failed` | – | ✓ | ✓ | – | 2 |
| `logistics.shipment.dispatched` | – | – | – | ✓ | 1 |
| `support.ticket.opened` | – | – | – | – | 0 |

When sending **each key exactly once**, with all queues initially empty and **no consumers running**, predicted final totals are:

| Queue | Ready | Unacked | Total |
|---|---:|---:|---:|
| Fulfillment | 1 | 0 | 1 |
| Billing | 2 | 0 | 2 |
| Audit | 4 | 0 | 4 |
| Tracking | 1 | 0 | 1 |

That yields **8 queue-level copies** from **5 routed publishes**. The sixth event `support.ticket.opened` matches no binding; without an alternate exchange, the broker does not hold it waiting for future subscriptions.

**Note:** these are hypothetical backlogs assuming no consumers, TTL/length limits, or other publishers. Once consumers ACK, Ready/Total drop per queue. `Total` is not the historical count of all published messages.

### 5.3 Split Queues by Purpose, Not by Instance

If Billing needs three workers to increase throughput, all three can subscribe to **`lab.routing.billing.q`**; messages in the queue are delivered to one worker at a time, with potential redelivery on failure before ACK. Do not create a new queue per Billing instance unless **every instance** genuinely needs its own copy.

If both **Billing** and **Fraud Detection** need `commerce.payment.completed`, each group should have its **own queue** and matching binding. That is the difference between pub/sub and competing consumers.

## 6. Routing Key and JSON Message Contract

The routing key selects the **routing destination**; the payload describes the **event data**. The two should stay consistent without being identical in purpose:

```json
{
  "eventId": "f1d57cf6-e766-4cb6-bf25-acd23bbad291",
  "eventType": "commerce.payment.completed",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T04:00:00Z",
  "paymentId": "pay-0204",
  "orderId": "ord-1001",
  "amountMinor": 4990,
  "currency": "USD"
}
```

When publishing the example above:

```java
channel.basicPublish(
        "lab.business.events",
        "commerce.payment.completed",
        properties,
        jsonBytes
);
```

The broker uses `"commerce.payment.completed"` from the publish call to route. RabbitMQ does not parse JSON or check whether `eventType` matches the routing key. **Producers must maintain consistency**, and consumers should validate `eventType` and `schemaVersion` before processing.

### 6.1 Where Should Each Piece of Metadata Live?

| Information | Recommended location | Reason |
|---|---|---|
| Domain/event type for routing | **Routing key** | Allows topic exchange to decide destination queues. |
| Business event type | JSON `eventType` and optionally AMQP `type` | Consumption contract, readable even if moved to another transport. |
| Schema version | JSON `schemaVersion` and/or agreed header | Consumer selects matching parser/validation. |
| Unique event ID | JSON `eventId` and optionally `messageId` | Correlation and deduplication. |
| Occurrence timestamp | JSON `occurredAt` in ISO 8601 UTC | Business logic and replay; do not use broker clock as event source. |
| Order/payment IDs | JSON body | Business payload; avoid placing in routing key. |
| Media type | AMQP `contentType=application/json` | Declares body format, though does not mean broker validated it. |
| Persistence hint | AMQP `deliveryMode=2` | Relates to message durability per queue type. |
| Trace context | Headers per distributed tracing standard | Should follow security and correlation rules. |

**Do not put Java FQCNs in the routing key**, such as `com.company.OrderCreatedEvent`. If using Spring AMQP converters that add type headers like `__TypeId__`, avoid coupling services to internal package/class names; use JSON bytes, local DTOs, or stable contract aliases.

### 6.2 Do Not Put Arbitrary Business Parameters in Routing Keys

Poor examples:

```text
commerce.order.ord-1001.created
commerce.payment.pay-0204.completed
commerce.customer.email.name@example.com.updated
```

Harmful effects:

1. Distinct key count explodes per order/payment/customer; keys are no longer stable event types.
2. Binding `commerce.order.*` breaks because word count changed.
3. Subscribing per order would require dynamic bindings or complex filtering.
4. IDs/PII can leak through logs/metrics or authorization policies.
5. Changing ID formats directly breaks topology.

Keep `orderId`, `paymentId`, and `customerId` in the **body**; routing keys should contain only **low-cardinality, stable classification attributes**. If per-tenant or per-region routing is a genuine requirement, evaluate separate vhosts/exchanges, permissions, segment counts, and binding costs as an explicit architectural decision.

## 7. Building a Naming Convention and Contract Registry

An organization with multiple teams should manage routing keys much like a public API.

### 7.1 Sample Event Registry Table

| Event type/routing key | Producer owner | Meaning | Schema | Interested groups |
|---|---|---|---|---|
| `commerce.order.created` | Order domain | Valid order created | `order-created.v1` | Fulfillment, Audit |
| `commerce.order.cancelled` | Order domain | Order cancelled | `order-cancelled.v1` | Audit, Notifications |
| `commerce.payment.completed` | Payment domain | Payment completed | `payment-completed.v1` | Billing, Audit, Fraud |
| `commerce.payment.failed` | Payment domain | Payment failed | `payment-failed.v1` | Billing, Audit |
| `logistics.shipment.dispatched` | Logistics domain | Shipment handed off for delivery | `shipment-dispatched.v1` | Tracking, Notifications |

Contract documentation should also specify:

- Exact definition of **when the event is emitted** (after DB commit? after external API success?).
- Exchange name and vhost per environment (deployment config), schema location, and payload examples.
- Message durability, expectations for publisher confirms, consumer ACK, retry, and DLQ.
- Event owner, change review process, and deprecation policy.
- Sensitive data allowed/forbidden in body/headers.

### 7.2 Validating Names Before Publishing

A Java helper can catch common typos:

```java
import java.util.Set;

public final class BusinessRoutingKeys {
    public static final String ORDER_CREATED =
            "commerce.order.created";
    public static final String ORDER_CANCELLED =
            "commerce.order.cancelled";
    public static final String PAYMENT_COMPLETED =
            "commerce.payment.completed";
    public static final String PAYMENT_FAILED =
            "commerce.payment.failed";
    public static final String SHIPMENT_DISPATCHED =
            "logistics.shipment.dispatched";

    private static final Set<String> ALLOWED = Set.of(
            ORDER_CREATED,
            ORDER_CANCELLED,
            PAYMENT_COMPLETED,
            PAYMENT_FAILED,
            SHIPMENT_DISPATCHED
    );

    public static void requireKnown(String key) {
        if (!ALLOWED.contains(key)) {
            throw new IllegalArgumentException(
                    "Unknown business routing key: " + key);
        }
    }
}
```

**The lab below** intentionally allows one unbound key to observe unroutable messages; do not interpret that as recommending arbitrary keys in production publishers.

In polyglot environments, do not treat a single Java constants class as the sole "source of truth". Keep the registry/schema/contract tests in a shared location and generate per-language code if appropriate.

## 8. Lab A — Creating a Topic Exchange and Bindings in the Management UI

**Preparation:** RabbitMQ running, Management Plugin available (e.g., `http://127.0.0.1:15672`), and an account authorized to create exchanges, queues, and bindings in the lab vhost. Use **resource names starting with `lab.`**, never sharing names with production.

### 8.1 Create the Exchange

1. Open **Exchanges** → **Add a new exchange**.
2. Select vhost `/` or your lab vhost.
3. Name it `lab.business.events`.
4. Choose **Type: topic**, **Durable: true**, **Auto delete: false**.
5. Create and verify the exchange type is **topic**.

If an exchange with the same name already exists as `direct`/`fanout`, you cannot turn it into topic by re-declaring with a different type; plan a migration or use a new lab name. Attribute mismatches can cause `PRECONDITION_FAILED` and close the channel.

### 8.2 Create Four Queues

In **Queues and Streams**, create in order:

```text
lab.routing.fulfillment.q
lab.routing.billing.q
lab.routing.audit.q
lab.routing.tracking.q
```

Select queue type **classic** for a simple lab, `durable=true`, `autoDelete=false`, non-exclusive. If a queue already holds messages, **do not auto-purge**; use a new name or proceed only after confirming data can be discarded.

### 8.3 Add Bindings

On exchange `lab.business.events`, under **Bindings**, add four queue bindings:

```text
To queue: lab.routing.fulfillment.q
Binding key: commerce.order.created

To queue: lab.routing.billing.q
Binding key: commerce.payment.*

To queue: lab.routing.audit.q
Binding key: commerce.#

To queue: lab.routing.tracking.q
Binding key: logistics.shipment.*
```

Check that you did not accidentally type `commerce.payment.#` instead of `commerce.payment.*` if you only want events with **exactly three segments**.

### 8.4 Publish and Compare Against the Routing Table

Go to **Exchanges** → `lab.business.events` → **Publish message**. For each key:

1. Select exchange `lab.business.events`.
2. Enter the routing key.
3. Enter a JSON payload with `eventType` matching the key and distinct `eventId`s.
4. Choose `contentType=application/json` and persistent delivery if the UI supports it.
5. Publish **once**.

Repeat in sequence:

```text
commerce.order.created
commerce.order.cancelled
commerce.payment.completed
commerce.payment.failed
logistics.shipment.dispatched
support.ticket.opened
```

During the test, **run no consumers**, and enable no TTL/length policies on test queues. Inspect the four queues and compare Ready counts with the matrix in section 5.2.

**Key outcome:** `support.ticket.opened` reaches no queue in this topology. The Management UI may report the publish operation succeeded, yet the broker does not keep the message on the exchange waiting for a future binding.

## 9. Lab B — Practicing Routing with the Java RabbitMQ Client

The Java exercise uses one topic exchange with matching bindings; `setup`, `publish`, `inspect`, and `drain` modes let you observe each step without four separate consumer apps.

**Prerequisites:** Java 17+, Maven 3.9+, RabbitMQ AMQP listener on `127.0.0.1:5672` (or your configured host), and an account with configure/write/read permissions in the lab vhost.

### 9.1 Project Structure

```text
rabbitmq-business-routing/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── TopicRoutingLab.java
```

Contents of `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>rabbitmq-business-routing</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

This is an illustrative RabbitMQ Java Client 5.x dependency. Real projects should use controlled versions updated per security policy and verified for broker compatibility.

### 9.2 `TopicRoutingLab.java` Source

```java
package demo;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public class TopicRoutingLab {
    private static final String EXCHANGE = "lab.business.events";

    private static final String FULFILLMENT =
            "lab.routing.fulfillment.q";
    private static final String BILLING =
            "lab.routing.billing.q";
    private static final String AUDIT =
            "lab.routing.audit.q";
    private static final String TRACKING =
            "lab.routing.tracking.q";

    private static final Set<String> QUEUES = Set.of(
            FULFILLMENT, BILLING, AUDIT, TRACKING
    );

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            usage();
            return;
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        factory.setPort(
                Integer.parseInt(env("RABBITMQ_PORT", "5672")));
        factory.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        factory.setUsername(env("RABBITMQ_USER", "guest"));
        factory.setPassword(env("RABBITMQ_PASS", "guest"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            switch (args[0]) {
                case "setup" -> {
                    if (args.length != 1) {
                        usage();
                        return;
                    }
                    setup(channel);
                }

                case "publish" -> {
                    if (args.length != 2) {
                        usage();
                        return;
                    }
                    publish(channel, args[1]);
                }

                case "inspect" -> {
                    if (args.length != 1) {
                        usage();
                        return;
                    }
                    inspect(channel);
                }

                case "drain" -> {
                    if (args.length != 2
                            || !QUEUES.contains(args[1])) {
                        usage();
                        return;
                    }
                    drain(channel, args[1]);
                }

                default -> usage();
            }
        }
    }

    private static void usage() {
        System.out.println("Usage:");
        System.out.println("  TopicRoutingLab setup");
        System.out.println("  TopicRoutingLab publish <routing-key>");
        System.out.println("  TopicRoutingLab inspect");
        System.out.println("  TopicRoutingLab drain <lab-queue-name>");
    }

    private static void setup(Channel channel) throws Exception {
        channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.TOPIC, true);

        for (String name : QUEUES) {
            channel.queueDeclare(name, true, false, false, null);
        }

        channel.queueBind(
                FULFILLMENT, EXCHANGE, "commerce.order.created");
        channel.queueBind(
                BILLING, EXCHANGE, "commerce.payment.*");
        channel.queueBind(
                AUDIT, EXCHANGE, "commerce.#");
        channel.queueBind(
                TRACKING, EXCHANGE, "logistics.shipment.*");

        System.out.println("Topic topology created: " + EXCHANGE);
        System.out.println("Bindings: fulfillment, billing, audit, tracking");
    }

    private static void publish(Channel channel, String routingKey)
            throws Exception {

        // Limit lab to 3-segment lowercase structure.
        // Invalid event names in production should be rejected by a contract validator
        // before publishing.
        if (!routingKey.matches(
                "[a-z0-9]+(\\.[a-z0-9]+){2}")) {
            throw new IllegalArgumentException(
                    "Expected domain.aggregate.event: " + routingKey);
        }

        String eventId = UUID.randomUUID().toString();
        String json = """
                {
                  "eventId": "%s",
                  "eventType": "%s",
                  "schemaVersion": 1,
                  "occurredAt": "%s",
                  "aggregateId": "demo-1001"
                }
                """.formatted(eventId, routingKey, Instant.now());

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2)
                        .messageId(eventId)
                        .type(routingKey)
                        .build();

        // One publish per run to easily observe return + confirm.
        AtomicBoolean returned = new AtomicBoolean(false);
        channel.addReturnListener(message -> {
            returned.set(true);
            System.out.println("BASIC.RETURN: "
                    + message.getReplyText()
                    + ", routingKey=" + message.getRoutingKey());
        });

        channel.confirmSelect();
        channel.basicPublish(
                EXCHANGE,
                routingKey,
                true, // mandatory: return if no route exists.
                properties,
                json.getBytes(StandardCharsets.UTF_8));

        channel.waitForConfirmsOrDie(5000);

        if (returned.get()) {
            System.out.println(
                    "Publish processed, but event was UNROUTABLE");
        } else {
            System.out.println(
                    "Publish confirmed, route expected for "
                            + routingKey);
        }
        System.out.println("eventId=" + eventId);
    }

    private static void inspect(Channel channel) throws Exception {
        for (String queue : new String[] {
                FULFILLMENT, BILLING, AUDIT, TRACKING
        }) {
            // Passive declare returns message count (Ready) and consumer count.
            // It does not provide Unacked count; check UI/CLI/API.
            AMQP.Queue.DeclareOk info =
                    channel.queueDeclarePassive(queue);

            System.out.printf(
                    "%s: Ready=%d, Consumers=%d%n",
                    queue,
                    info.getMessageCount(),
                    info.getConsumerCount());
        }
    }

    private static void drain(Channel channel, String queue)
            throws Exception {
        int acked = 0;

        // For LAB queues only and at most 100 messages/run.
        // Production should use basicConsume + callback and validation.
        for (int i = 0; i < 100; i++) {
            GetResponse response = channel.basicGet(queue, false);
            if (response == null) {
                break;
            }

            long tag = response.getEnvelope().getDeliveryTag();
            String body = new String(
                    response.getBody(), StandardCharsets.UTF_8);

            System.out.println("Queue: " + queue);
            System.out.println(
                    "Routing key: " +
                    response.getEnvelope().getRoutingKey());
            System.out.println("Payload: " + body);

            // Lab treats printing the message as complete;
            // real apps must validate, commit, and handle idempotency.
            channel.basicAck(tag, false);
            acked++;
        }
        System.out.println("ACKed " + acked + " lab messages.");
    }
}
```

### 9.3 Why Does This Code Reflect the Business Contract?

- `setup` declares the topic exchange and bindings, **not** embedding routing keys in class names or producer queue names.
- `publish` sends an event with the specified routing key, while the body holds the matching `eventType`.
- `mandatory=true` enables receiving `basic.return` when no routing destination exists (no alternate exchange is configured in the lab).
- `confirmSelect` and `waitForConfirmsOrDie` observe **publisher confirms**. Confirms are broker-side acknowledgements, **not** consumer acknowledgements.
- `inspect` uses passive queue declare to check **Ready**, which should not be interpreted as total historical processed messages.
- `drain` reads and sends manual ACKs; run it only after observing counts because it reduces Ready/Total.

**Demo limitations:** the code uses one publish per connection/channel and a single `returned` flag. High-throughput asynchronous publishers must track **publish sequence numbers, confirms/returns, and per-message correlation**, rather than sharing one boolean across concurrent publishes. If the broker fails to confirm within the timeout, publish status can remain unknown; retries require consumer idempotency.

### 9.4 Environment Setup

With a default loopback broker, e.g., using `guest/guest`. If your broker uses a `lab-admin` account:

**Bash:**

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

**PowerShell:**

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ password"
```

The `guest` account is normally restricted by RabbitMQ to loopback connections. In production, issue dedicated accounts, manage secrets, and use TLS for remote connections; never hardcode passwords in source code.

### 9.5 Running the Lab and Verifying Counts

Run sequentially on fresh empty queues, **with no other consumers running**:

**Step 1 – create topology:**

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.TopicRoutingLab -Dexec.args=setup
```

**Step 2 – publish five routed events:**

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.TopicRoutingLab -Dexec.args="publish commerce.order.created"
mvn -q compile exec:java -Dexec.mainClass=demo.TopicRoutingLab -Dexec.args="publish commerce.order.cancelled"
mvn -q compile exec:java -Dexec.mainClass=demo.TopicRoutingLab -Dexec.args="publish commerce.payment.completed"
mvn -q compile exec:java -Dexec.mainClass=demo.TopicRoutingLab -Dexec.args="publish commerce.payment.failed"
mvn -q compile exec:java -Dexec.mainClass=demo.TopicRoutingLab -Dexec.args="publish logistics.shipment.dispatched"
```

**Step 3 – test an unbound event:**

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.TopicRoutingLab -Dexec.args="publish support.ticket.opened"
```

Expect console output showing `BASIC.RETURN`/`UNROUTABLE` for `support.ticket.opened`, and not for the five valid keys. Having no matching queue does not prevent the broker from issuing a publisher confirm ACK.

**Step 4 – inspect queues:**

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.TopicRoutingLab -Dexec.args=inspect
```

Illustrative output:

```text
lab.routing.fulfillment.q: Ready=1, Consumers=0
lab.routing.billing.q: Ready=2, Consumers=0
lab.routing.audit.q: Ready=4, Consumers=0
lab.routing.tracking.q: Ready=1, Consumers=0
```

**Step 5 – read and ACK from a specific queue:**

```bash
mvn -q compile exec:java -Dexec.mainClass=demo.TopicRoutingLab -Dexec.args="drain lab.routing.billing.q"
```

After this command, the Billing queue drops to Ready 0; Fulfillment, Audit, and Tracking **do not lose messages** just because Billing ACKed.

In PowerShell, wrap both Maven properties in double quotes:

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.TopicRoutingLab" "-Dexec.args=setup"
mvn -q compile exec:java "-Dexec.mainClass=demo.TopicRoutingLab" "-Dexec.args=publish commerce.order.created"
mvn -q compile exec:java "-Dexec.mainClass=demo.TopicRoutingLab" "-Dexec.args=inspect"
```

If you published multiple times, **Ready counts accumulate** and will no longer match the single-run matrix. Do not delete data outside the lab scope just to "make predictions match".

## 10. Observing via CLI and Management HTTP API

### 10.1 RabbitMQ CLI on the Node

```bash
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

If RabbitMQ runs in container `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged messages consumers
```

With no consumers, `messages_ready` and `messages` for each queue match section 5.2's table. With manual-ACK consumers, delivered messages transition Ready → Unacked; on ACK, Total decreases. These metrics reflect **destination queues**, not "messages stored inside the exchange".

### 10.2 HTTP API to Read Queues

Vhost `/` must be URL-encoded as `%2F`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.routing.billing.q"
```

Fields to inspect: `messages_ready`, `messages_unacknowledged`, `messages`, `consumers`. To check bindings, visit **Exchanges → lab.business.events → Bindings** or the bindings/source endpoint of the Management HTTP API per your version's docs.

**Do not treat the UI as an instantaneous real-time clock:** statistics have refresh intervals. During fast publish/consume bursts, check CLI/API and publisher/consumer logs before concluding routing failed.

### 10.3 When Messages Are Missing, What Order Should You Check?

1. **Right vhost?** Same exchange name in another vhost is a different resource.
2. **Right exchange type?** Topic, not direct/fanout.
3. **Did the queue exist and bind before publish?**
4. **Exact key and lowercase?** `commerce.payment.completed` differs from `Commerce.Payment.Completed`.
5. **Right pattern depth?** `commerce.payment.*` does not match `commerce.payment.completed.card`.
6. **Does publisher have `mandatory`/return listener and confirms?** Without a destination queue, publish results can mislead.
7. **Is a consumer picking up and ACKing rapidly?** Ready 0 does not necessarily mean routing failed.
8. **Did TTL, queue length limit, DLX, or another policy remove the message?** Check arguments/policies.
9. **Permissions?** Publishers need permission to publish to the exchange; topology and consumers need appropriate permissions on related resources.

## 11. Spring AMQP Example: Routing by Event Type

Spring AMQP provides `TopicExchange`, `BindingBuilder`, `RabbitTemplate`, and `@RabbitListener`. These APIs reduce boilerplate but **do not design your routing contract for you**.

### 11.1 Declaring Topic Exchange and Queue Bindings

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BusinessRoutingTopology {

    @Bean
    public TopicExchange businessEventsExchange() {
        return new TopicExchange("lab.business.events", true, false);
    }

    @Bean("fulfillmentQueue")
    public Queue fulfillmentQueue() {
        return QueueBuilder.durable("lab.routing.fulfillment.q").build();
    }

    @Bean("billingQueue")
    public Queue billingQueue() {
        return QueueBuilder.durable("lab.routing.billing.q").build();
    }

    @Bean("auditQueue")
    public Queue auditQueue() {
        return QueueBuilder.durable("lab.routing.audit.q").build();
    }

    @Bean("trackingQueue")
    public Queue trackingQueue() {
        return QueueBuilder.durable("lab.routing.tracking.q").build();
    }

    @Bean
    public Binding fulfillmentBinding(
            @Qualifier("fulfillmentQueue") Queue queue,
            TopicExchange businessEventsExchange) {
        return BindingBuilder.bind(queue)
                .to(businessEventsExchange)
                .with("commerce.order.created");
    }

    @Bean
    public Binding billingBinding(
            @Qualifier("billingQueue") Queue queue,
            TopicExchange businessEventsExchange) {
        return BindingBuilder.bind(queue)
                .to(businessEventsExchange)
                .with("commerce.payment.*");
    }

    @Bean
    public Binding auditBinding(
            @Qualifier("auditQueue") Queue queue,
            TopicExchange businessEventsExchange) {
        return BindingBuilder.bind(queue)
                .to(businessEventsExchange)
                .with("commerce.#");
    }

    @Bean
    public Binding trackingBinding(
            @Qualifier("trackingQueue") Queue queue,
            TopicExchange businessEventsExchange) {
        return BindingBuilder.bind(queue)
                .to(businessEventsExchange)
                .with("logistics.shipment.*");
    }
}
```

When `RabbitAdmin` is configured, Spring can declare these topology beans on the broker. In multi-team microservices, determine **who owns exchanges, queues, and bindings**: the application, infrastructure-as-code, or a separate bootstrap service. Avoid multiple services declaring the same resource with inconsistent attributes.

### 11.2 Sending JSON with a Contracted Routing Key

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

// Snippet inside a Spring service with rabbitTemplate injected.
String eventType = "commerce.payment.completed";
String json = """
        {
          "eventId": "evt-20261128-001",
          "eventType": "commerce.payment.completed",
          "schemaVersion": 1,
          "paymentId": "pay-0204"
        }
        """;

MessageProperties props = new MessageProperties();
props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
props.setContentEncoding("UTF-8");
props.setMessageId("evt-20261128-001");

rabbitTemplate.send(
        "lab.business.events",
        eventType,
        new Message(json.getBytes(StandardCharsets.UTF_8), props)
);
```

In production code, build payloads from contract DTOs, validate schemas, use stable event IDs, and configure publisher confirms/returns. **Never** infer from `RabbitTemplate.send` returning that Billing or Audit processed the event successfully.

### 11.3 Consumer Reads Only the Queue It Owns

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Service;

@Service
public class PaymentSubscribers {

    @RabbitListener(queues = "lab.routing.billing.q")
    public void onBillingEvent(Message message) {
        String routingKey =
                message.getMessageProperties().getReceivedRoutingKey();
        String body = new String(
                message.getBody(), StandardCharsets.UTF_8);

        System.out.println("Billing event " + routingKey);
        System.out.println(body);

        // Production: validate eventType/schema, dispatch payment type,
        // process idempotently, commit business state before listener returns.
    }
}
```

`@RabbitListener` reads **a queue** and does not subscribe directly to a routing key; event-type subscriptions are established via bindings between queues and exchanges. The listener container ACKs/NACKs according to `acknowledge-mode`, retry/error handler, and callback outcomes.

**Important:** with Spring AMQP or Java clients, do not determine event type solely from payload Java class names or Java type headers. Use business contracts `eventType`/`schemaVersion` and the routing key to route data into the right processing branch.

## 12. When a Routing Key Matches No Queue

In AMQP 0-9-1, the broker can successfully process a publish **without** putting the message into any queue if no binding matches and no appropriate alternate exchange exists.

### 12.1 Mandatory Return Differs from Publisher Confirm

| Signal | Meaning | Does not guarantee |
|---|---|---|
| `basic.return` (when `mandatory=true`) | Broker could not route the publish to a queue under applicable rules. | Does not mean consumer failed; message never reached a consumer. |
| Publisher confirm ACK | Broker processed/accepted responsibility for the publish per queue/condition semantics. | Does not prove a queue received it if unroutable, nor that a consumer ACKed. |
| Publisher confirm NACK | Broker could not process the publish under applicable conditions. | Cannot automatically deduce exact business state; needs retry strategy. |
| Consumer `basic.ack` | Consumer reports delivery finished processing on that queue. | Does not confirm other subscriber queues. |

Normally with `mandatory=true`, the broker sends `basic.return` for an unroutable message and may still follow with a publisher confirm ACK. Therefore **confirm ACK does not mean the message was processed by all consumers**.

### 12.2 Alternate Exchange

An **Alternate Exchange (AE)** lets a primary exchange forward messages with no matching binding to another exchange for further routing, such as to an unroutable monitoring queue.

```mermaid
flowchart LR
    P["Publisher"] --> E{"Main topic exchange"}
    E -->|"Matching binding"| Q[("Business queue")]
    E -->|"No match"| AE{"Alternate exchange"}
    AE -->|"Valid binding"| U[("Unroutable review queue")]
```

An AE must be **configured** with an appropriate destination binding/queue; never assume every RabbitMQ broker already has an AE. With `mandatory`, return behavior also depends on whether the message ultimately routes via the AE. Adding an AE helps during migrations and audits, though the unroutable queue also needs retention, monitoring, and handling workflows.

### 12.3 Topology Must Exist Before Publishing

Messages emitted before a queue is bound **are not automatically replayed** when you add the binding later. For critical events, structure deployments as:

1. Create exchanges and required queues/bindings.
2. Verify vhost permissions, queue availability, and consumer health as needed.
3. Only then turn on publishers or roll out new events.
4. Monitor returns/confirms and queue metrics during transition.

Do not assume creating a queue in production after messages went unroutable recovers lost messages; use an outbox/replay or another business data source when zero event loss is required.

## 13. Versioning and Changing Routing Keys Without Breaking Consumers

A routing key is a **routing contract**. Changing it can immediately cut off multiple queues from receiving events, even if the JSON payload remains compatible.

### 13.1 Changing Payload Schema vs. Changing Routing Key

**Case A – adding an optional field to JSON:**

```json
{
  "eventType": "commerce.payment.completed",
  "schemaVersion": 1,
  "paymentId": "pay-0204",
  "paymentMethod": "card"
}
```

If older consumers tolerate the new optional field, the routing key **can stay** `commerce.payment.completed`. There is no need to append `v2` to the routing key merely for a Java library upgrade or backwards-compatible field addition.

**Case B – fundamentally changing event semantics:** shifting from "payment completed" to "payment settled" (reconciliation complete) may require a **new event**:

```text
commerce.payment.completed
commerce.payment.settled
```

Billing and Audit consumers can update their bindings/handlers separately for the new semantics. Renaming directly without a rollout causes queues bound to the old exact key to miss new events.

### 13.2 Should `v1`/`v2` Be Added to the Routing Key?

Both strategies can be valid:

| Strategy | Example | Benefit | Must manage |
|---|---|---|---|
| **Keep business key stable**, version in JSON/header | `commerce.payment.completed` + `schemaVersion=2` | Subscriber bindings rarely change for compatible payload evolution | Consumers must parse version and preserve backwards compatibility. |
| **Version in routing key** for major contract breaks | `commerce.payment.completed.v2` or new exchange | Enables subscribing to versions separately | Lengthens key structure; must deliberately update patterns and declare/migrate bindings. |

If you standardized on three segments, appending `.v2` makes the key four segments; **binding `commerce.payment.*` will stop matching**. That is a breaking change even if the consumer can read V2 JSON. If your organization intentionally versions via keys, update conventions and topic-matching test matrices per version.

### 13.3 Recommended Migration Plan

Suppose you need to rename `commerce.order.created` to `sales.order.created`:

1. Publish old and new contract/routing maps and the list of affected subscribers.
2. Provision new queues/bindings **before** publishers switch keys; test with non-production canary events if appropriate.
3. Upgrade consumers to handle both old and new payloads, or provide a controlled forwarding adapter.
4. Execute publisher cutover under a maintenance/deployment plan; monitor publisher returns, confirms, queue depth, and consumer errors.
5. If **dual-publish** is needed during the transition window, keep the **same `eventId`** for one business event and ensure idempotent consumers: one queue may receive **both variants** and deduplicate.
6. Remove old bindings only after confirming no old producers remain and no backlog/DLQ requires replay with the old key; keep a rollback plan.

**Never silently change a routing key via a Java constant refactor.** That can break production even while the producer's internal unit tests pass green.

## 14. Routing Design, Access Control, and Load Limits

### 14.1 Routing Keys Are Not a Security Wall

Anyone with publish permission on an exchange can send a routing key differing from business intent unless the application validates it. RabbitMQ provides permissions per vhost/resource; for **topic exchanges**, **topic permissions** can additionally restrict allowed routing keys depending on backend and setup.

Principles:

- Use separate accounts for producers/consumers; grant least privilege.
- Isolate sensitive data using vhosts/exchanges/queues and read/write permissions; never rely solely on key naming conventions.
- Do not let every consumer bind `#` if they are not authorized to receive an entire domain.
- Use topic authorization when needed; resource permissions and topic permissions are **two layers that can work together**.
- Use TLS for remote traffic and secure the Management UI/API.
- Do not put PII/secrets in routing keys, headers, or bodies unnecessarily.

### 14.2 Cardinality and Traffic Amplification

If an event routes to $N$ queues, the broker must distribute and maintain corresponding copies. Overly broad keys or too many bindings can cause **traffic amplification**:

- An audit queue with `#` pulls every event even when data is unneeded.
- A new subscriber binding `commerce.#` pulls all Commerce traffic.
- One slow consumer grows backlog and disk/memory, potentially triggering resource alarms and blocking publishers.
- Quorum queues incur additional replication overhead per configuration.

Contain impact through purposeful bindings, monitoring publish rates, ready/unacked messages, DLQs, consumer lag, and disk usage; tune prefetch/concurrency and queue policies appropriately.

**Per-order routing keys** do not automatically create new queues right away, yet make bindings unmanageable and force huge pattern counts. Avoid designing keys to create "one subscription per order" when you only need to classify by event type.

### 14.3 Routing Does Not Guarantee End-to-End Processing Order

- A message routed to two different queues can be processed at **two different speeds**.
- Multiple consumers on one queue, prefetch, redeliveries, and retries can alter completion order.
- Publisher confirms and consumer ACKs are acknowledgements at **different layers**.
- To track ordering per aggregate, add design mechanisms such as sequence numbers, single-active consumer, or suitable partitioning depending on queue type/workload; putting `aggregateId` in a routing key does not create an ordering guarantee.

### 14.4 Retry and Dead-Letter Routing Keys

When a consumer rejects a message with `requeue=false` and the queue has a DLX, the broker can republish the message to the dead-letter exchange. Depending on configuration, the DLX can use the **original routing key** or a specified `x-dead-letter-routing-key`.

Design DLQ/Retry bindings independently, avoiding broad patterns that route failed messages back into the source queue continuously. A permanently invalid payload must not be infinitely requeued just because its routing key is valid.

## 15. Common Pitfalls and How to Investigate

| Symptom | Possible cause | How to check |
|---|---|---|
| `commerce.payment.completed` does not reach Billing | Exchange is not topic, binding missing, wrong vhost, or typo. | Inspect exchange type, `commerce.payment.*` binding, vhost, and publish logs. |
| `commerce.payment.completed.card` does not reach Billing | `*` matches **one word**. | If all depths are needed, consider `commerce.payment.#` and review data scope. |
| `Commerce.Payment.Completed` does not reach queue | Topic matching is case-sensitive. | Enforce lowercase in producers and contract tests. |
| Audit queue receives too many message types | `commerce.#` pattern is broad. | Review Audit needs, sensitive data, backlog, and consumer parsers. |
| One queue has two bindings yet sees only one message | One publish routes once per queue, not multiplied by matching bindings. | If two groups need copies, split queues per group. |
| Publisher gets confirm ACK yet queue receives nothing | Publish may be unroutable or consumer ACKed very fast. | Enable `mandatory`/return, inspect bindings, Ready/Unacked, consumer metrics. |
| Adding binding after publish still misses old messages | Exchanges do not retain backlog for replay. | Check outbox/replay; provision topology before enabling producers. |
| Changing `.v1` to `.v2` drops subscriber messages | Exact or `*` binding no longer matches segment count. | Build versioned bindings matrix and ordered rollout. |
| Subscriber receives message then reports unknown schema | Key is valid, but payload `eventType`/version mismatches contract. | Validate schema, quarantine, and check producer mapping. |
| Message processed twice | Publisher retried after confirm timeout, or consumer redelivered before ACK. | Stable event ID, idempotency, inspect confirms/ACKs and DLQs. |
| Multiple queues grow backlog simultaneously | Overly broad bindings, traffic spike, or slow consumers. | Monitor publish/deliver/ack rates, Ready, Unacked, prefetch, node alarms. |
| Cannot bind queue to topic exchange | Missing resource permission or topic permission per backend. | Check vhost, queue/exchange permissions, and topic authorization policies. |
| `PRECONDITION_FAILED` when declaring exchange | Exchange with same name exists with different type/attributes. | Stop using closed channel; fix topology or migrate to a new exchange. |

## 16. Routing Test and Acceptance Checklist

Before deploying a new set of routing keys, run a **contract test** or at least an executable key → queue mapping table in integration tests. Do not rely solely on unit tests that build key strings and assume the broker interprets them properly.

| Check | Passing criterion |
|---|---|
| Key structure | Follows `domain.aggregate.event`, lowercase, no empty segments. |
| Business semantics | Event name reflects business action, independent of Java classes/service instances. |
| Exchange | Right vhost, type `topic`, durable as needed, clear owner. |
| Bindings | Each queue has required patterns; `*` and `#` understood accurately. |
| Route matrix | Valid keys reach intended queues; invalid/unroutable keys are detected. |
| Data contract | JSON `eventType` consistent with routing key; `schemaVersion` supported. |
| Publisher reliability | Tracks confirms/returns, retries with stable eventId on uncertain state. |
| Consumer reliability | ACKs after processing, idempotency, per-queue retry/DLX and error classification. |
| Migration | Creates bindings before switching publishers; zero dropped events and rollback plan exists. |
| Permissions/security | No PII in keys; least-privilege vhost/exchange/topic permissions. |
| Capacity | Measured queue copy counts, backlog, throughput, consumer scaling, and alarms. |
| Observability | Correlation/event IDs, bounded routing key logging, topology change auditing. |

### Sample Lab Report

```text
Date:
RabbitMQ node / vhost:
Exchange: lab.business.events (type=topic)
Publisher:
Fulfillment queue:
  Binding: commerce.order.created
  Ready / Unacked / Total after publish: ...
Billing queue:
  Binding: commerce.payment.*
  Ready / Unacked / Total after publish: ...
Audit queue:
  Binding: commerce.#
  Ready / Unacked / Total after publish: ...
Tracking queue:
  Binding: logistics.shipment.*
  Ready / Unacked / Total after publish: ...
Unroutable key:
Return callback received:
Publisher confirm received:
Payload eventType matches routingKey?: Yes / No
Evidence: Management UI / CLI / HTTP API
Result: PASS / FAIL
```

**Completion criteria:** predict and prove the matrix in section 5.2; accurately explain `commerce.payment.*` vs. `commerce.payment.#`; distinguish payload `eventType` and routing key; explain why unbound messages can go unroutable; describe how to bump versions/migrate keys without losing events.

## 17. Self-Check Questions

1. Where in `basic.publish` does the routing key appear? Is it a queue name?
2. When do you use a topic exchange instead of direct or fanout?
3. Why is `commerce.payment.completed` better than `PaymentCompletedEvent.class`?
4. Does binding `commerce.payment.*` match `commerce.payment.completed.card`? Why or why not?
5. Does binding `commerce.#` match `commerce.order.created` and `logistics.shipment.dispatched`?
6. Why does one publish routed to both Billing and Audit not lose Audit's message when only Billing ACKs?
7. Given the six sample routing keys and four declared bindings, how many total copies do the queues store if initially empty with no consumers?
8. Why can publishing `support.ticket.opened` receive a confirm ACK even though no queue receives it?
9. What mechanism must be used to detect an unroutable publish when no AE routes it instead?
10. Why should `orderId` or customer email not be placed in the routing key?
11. Does adding an optional JSON field necessarily require changing the routing key?
12. Changing routing key `commerce.order.created` to `sales.order.created` can stop which queues from receiving?
13. When dual-publishing old and new keys for the same event, what risk arises?
14. Does `@RabbitListener` subscribe directly to a topic pattern, or read from a queue?
15. If Billing scales to three workers on the same queue, does the number of copies of each payment event triple?
16. Why do topic exchange permissions and routing key validation not replace authorization/data protection mechanisms?
17. If a consumer crashes before ACK, what information must redelivery handling rely on to avoid duplicate side effects?

**Suggested answers:** (1) The routing key parameter of publish, not a queue name. (2) When grouping subscriptions across multiple semantic levels. (3) Stable and Java-independent. (4) No, `*` matches exactly one word. (5) Yes for Commerce, no for Logistics. (6) Two independent queues. (7) Eight copies across four queues from five routed events. (8) Confirms belong to broker publish handling, not route/consume confirmation. (9) `mandatory=true` with `basic.return`, or appropriate AE/monitoring. (10) Cardinality, coupling, and data leakage. (11) No, if the contract remains compatible. (12) Fulfillment's exact binding and Audit's `commerce.#` will both miss the new key; bindings must be updated. (13) Consumers receive duplicates, requiring `eventId`/idempotency. (14) Reads from a queue; bindings resolve patterns. (15) No, workers compete for deliveries. (16) Conventions are not access policies. (17) Persistent `eventId` and transactions/idempotency.

## 18. References

- [RabbitMQ — Topic Exchange Tutorial (Java)](https://www.rabbitmq.com/tutorials/tutorial-five-java) — routing key structure, `*`, `#`, and pattern subscription examples.
- [RabbitMQ — AMQP 0-9-1 Concepts](https://www.rabbitmq.com/tutorials/amqp-concepts) — exchanges, queues, bindings, and routing semantics.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges) — exchange types, bindings, and alternate exchanges.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — Java publish/consume, channels, `basic.return`, and confirms.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — publisher confirms, consumer ACKs, and redelivery.
- [RabbitMQ — Authentication, Authorisation and Access Control](https://www.rabbitmq.com/docs/access-control) — resource permissions, topic authorization, and vhosts.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — dead-letter routing, source queues, and DLXs.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring) — queue depth, rates, node alarms, operational observability.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — `TopicExchange`, `BindingBuilder`, `RabbitTemplate`, and `@RabbitListener`.
- [RabbitMQ — Topic Exchange Tutorial (Spring AMQP)](https://www.rabbitmq.com/tutorials/tutorial-five-spring-amqp) — topic routing with Spring.

> **Key Takeaway:** a routing key is **part of the business and topology contract**, not merely a technical string in a publish call. Designing keys around `domain.aggregate.event`, intentional binding patterns, and clear contracts/schemas allows Java, Spring AMQP, or polyglot services to subscribe to the right events, evolve independently, process reliably, and observe operational risks.
