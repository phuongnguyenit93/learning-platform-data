# Queue filters and consumer-side selectors

> **Chapter:** Artemis Routing  
> **Scope:** Apache ActiveMQ Artemis, `broker.xml` configuration, Core broker filter expressions, and JMS/Jakarta Messaging selectors. Examples use Java 17 with the Artemis JMS client.  
> **Goal:** Understand that *whether a message enters a queue* and *which consumer receives a message already in the queue* are two distinct decisions.

## 1. Problem: one event, two filtering layers

An e-commerce application publishes `OrderCreated` events to address `lab.orders.events`. Vietnam operations only wants to store orders with `country = 'VN'`; within that department, a high-value email worker only wants to process orders with `channel = 'EMAIL'` and `amount >= 1000`. In parallel, an audit department wants to store all events regardless of country.

There are two independent questions:

1. **When the message arrives at the broker:** should this message be written into queue `lab.orders.vn`? That is the job of a **queue filter**.
2. **After the message is inside the queue:** which email worker gets to receive it? That is the job of a **consumer selector**.

In Artemis, queue filters execute at **routing into the queue**; consumer selectors are applied **after the message has already been routed into the queue**. Consequently, a message rejected by a queue filter **was never inside that queue**, whereas a message failing a selector **can remain in the queue** for another consumer or later processing. This difference directly affects recoverability and backlog consumption.

~~~mermaid
flowchart TD
    P[Java producer: OrderCreated] --> A[Artemis address: lab.orders.events]
    A -->|multicast: all events| Q2[(Queue: lab.orders.audit)]
    A --> F{Queue filter: country = VN?}
    F -->|Match| Q1[(Queue: lab.orders.vn)]
    F -->|No match| X[Not added to VN queue]
    Q1 --> S{Consumer selector: EMAIL and amount >= 1000?}
    S -->|Match| C[VIP Email consumer]
    S -->|No match| W[Remains waiting in VN queue]
    Q2 --> D[Audit consumer]
~~~

We use a **multicast address with two physical queues** to illustrate fan-out to two business groups. Queues can carry independent filters; a consumer's selector does not change the rules for placing messages into another group's queue.

## 2. Queue filter vs. consumer selector: comparison matrix

| Criterion | Queue filter | Consumer selector |
|---|---|---|
| Where declared? | Inside `<queue>` in `ARTEMIS_INSTANCE/etc/broker.xml`, or via queue-creation/management APIs supporting filters | When the application creates a consumer, e.g. `JMSContext.createConsumer(queue, selector)` |
| When evaluated? | **Before** the message is routed into the corresponding queue | **After** the message has been routed into the queue, during selection for consumer delivery |
| Scope of impact | **One queue** and all consumers using that queue | **One specific consumer** and its receiving criteria |
| Non-matching message | **Not placed into that queue** | **Not delivered to that consumer**; can remain in the queue |
| Can it be changed retroactively? | Changing the filter **does not retroactively pull** previously excluded messages | Creating a consumer with another selector can receive eligible messages still sitting in the queue |
| Best used when | Fixed storage partitioning by tenant/country/event type | Individual workers pick matching subsets from a shared queue |
| Operational cost | Avoids storing/evaluating irrelevant messages in a queue | Flexible per consumer, though it may scan past non-matching backlog |
| Portability | Artemis Core filter expression, with Artemis-specific identifiers | Standard JMS/Jakarta Messaging selector, plus provider extensions if used |

**Easy rule to remember:** A queue filter decides **which queue a message belongs to**; a consumer selector decides **which messages a consumer may pull from a chosen queue**. Both are *data-filtering* tools and do not replace broker authorization.

### Combining both filters

Let:

- `Q(m)` be the queue filter expression on message `m`;
- `S(m)` be a consumer's selector expression;
- `R(m)` be the condition that the message is routed to the right address and routing type.

A consumer can receive `m` only if `R(m) AND Q(m) AND S(m)` all evaluate true, and the message remains eligible for delivery (unACKed, unexpired, authorized, not locked/in-flight on another consumer, etc.).

This **does not mean** the broker maintains a physical sub-queue per selector. Multiple consumers with different selectors can read from the same queue, each selecting its matching slice of the existing backlog.

## 3. Configuring queue filters properly in broker.xml

In an Artemis instance created via `artemis create`, open:

~~~text
<ARTEMIS_INSTANCE>/etc/broker.xml
~~~

Locate the existing `<addresses>` section **inside `<core>`**. If address `lab.orders.events` does not exist yet, add **one** `<address>` element inside that section:

~~~xml
<address name="lab.orders.events">
    <multicast>
        <queue name="lab.orders.vn">
            <filter string="country = 'VN'"/>
            <durable>true</durable>
        </queue>
        <queue name="lab.orders.audit">
            <durable>true</durable>
        </queue>
    </multicast>
</address>
~~~

**Meaning of each part:**

- `<address name="lab.orders.events">`: address to which the producer sends messages.
- `<multicast>`: each eligible message can be placed into **every** queue under the address, unlike competition across multiple anycast queues.
- `lab.orders.vn`: queue accepting only messages whose **`country` property** is the string `VN`.
- `lab.orders.audit`: unfiltered queue receiving all messages routed to the address with multicast.
- `<durable>true</durable>`: queue configured as durable; persistent messages must also be sent with `DeliveryMode.PERSISTENT` and the broker must enable appropriate persistence to survive restarts/crashes.

**Do not replace the entire `broker.xml` with this snippet.** This is a configuration fragment inside `<addresses>`; keep the root XML, namespaces, acceptors, security-settings, and other instance-generated sections intact. Do not create two addresses or two queues with duplicate names (Artemis requires broker-wide unique queue names).

In some setups, Artemis auto-creates addresses/queues when clients connect. In this lab we declare them **explicitly** to ensure `lab.orders.vn` genuinely has the filter and `lab.orders.audit` has none. Before testing, verify in the console/management that the broker is using the right queue definitions.

### Why use multicast instead of two anycast queues?

The goal is for **audit to receive everything**, while the VN branch receives a subset. Multicast delivers each message to all matching queues; queue filters then govern each copy. With anycast, the broker picks only one queue among eligible anycast queues, so it should not be used to simulate independent fan-out to two groups.

### XML escaping for filter expressions

Filters live inside an **XML attribute value**, so special characters must be escaped. For example, to match VN orders with amount at least 1,000:

~~~xml
<queue name="lab.orders.vn.high-value">
    <filter string="country = 'VN' AND amount &gt;= 1000"/>
</queue>
~~~

Here `&gt;` is decoded by the XML parser as `>`. Likewise, `<` must be written `&lt;`, and `&` as `&amp;`. Use filter expression `AND`; do not put the literal Java operator `&&` into an XML attribute.

**Important:** The snippet above illustrates a *different* queue with a combined filter. The main lab continues using `lab.orders.vn` filtering only `country = 'VN'` so we can observe the consumer-side selector's effect separately.

### Updating an existing queue's filter

On modern Artemis releases, queue filters in `broker.xml` can be updated via configuration reload. However, never assume saving the file updates every broker instantly, as reload intervals, schema changes, and operational policies vary. In the lab, stop the broker, edit the file, and restart to verify config cleanly.

**Changing a queue filter is not a historical data operation:** previously rejected messages are not automatically re-sent; messages already enqueued earlier are not automatically re-evaluated under the new rule either. When changing filter criteria, plan for existing backlog and backfill from the event source if business requires.

## 4. Sample data for exact verification

The producer sends six events, each with an `eventId`, arbitrary body, and **three message properties**: `country` (String), `channel` (String), `amount` (int).

| Event | `country` | `channel` | `amount` | Enters `lab.orders.vn`? | Matches selector EMAIL and amount ≥ 1000? |
|---|---|---|---:|---|---|
| E1 | VN | EMAIL | 1500 | Yes | Yes |
| E2 | VN | SMS | 1500 | Yes | No |
| E3 | US | EMAIL | 2000 | No | Yes, **yet never enters VN queue** |
| E4 | VN | EMAIL | 700 | Yes | No |
| E5 | VN | EMAIL | 1800 | Yes | Yes |
| E6 | TH | EMAIL | 2100 | No | Yes, **yet never enters VN queue** |

Before any consumer runs (assuming empty queues initially):

- `lab.orders.vn` holds exactly **E1, E2, E4, E5**: 4 messages.
- `lab.orders.audit` holds **E1, E2, E3, E4, E5, E6**: 6 messages.
- A consumer on the VN queue with selector `channel = 'EMAIL' AND amount >= 1000` can only receive **E1 and E5**.
- After E1/E5 are ACKed/committed, the VN queue still holds **E2 and E4**. Neither vanishes due to failing the selector.
- The audit queue still holds 6 messages until the audit consumer receives and ACKs them.

This is the key verification result: **E3 and E6 satisfy the consumer selector's values yet cannot "pass through" the queue filter to appear in the VN queue**.

## 5. Expression language: SQL-92 subset, JMS selector, and Core filter

Artemis uses a filter language based on a **subset of SQL-92**. Syntax for both expressions is similar, yet **system identifiers differ**: JMS selectors evaluate a JMS message; Artemis queue filters evaluate a Core message.

### Common examples

| Expression | Meaning |
|---|---|
| `country = 'VN'` | Property `country` equals string `VN` |
| `channel IN ('EMAIL', 'SMS')` | Accept only EMAIL or SMS channels |
| `amount >= 1000 AND country = 'VN'` | Combine numeric and string conditions |
| `amount BETWEEN 1000 AND 5000` | Inclusive numeric range per selector semantics |
| `eventType LIKE 'Order%'` | Event name starting with `Order` |
| `region IS NULL` | Property absent/null per selector semantics |
| `active = TRUE` | Boolean property is true |
| `NOT (country = 'VN')` | Exclude messages where `country = 'VN'`; watch null behavior |

**String literals** use single quotes, e.g., `'EMAIL'`. Property names are not quoted. Expressions target **message properties/headers**, not arbitrary fields nested inside a JSON body.

### Missing properties and three-valued logic

If a producer sends an event without property `amount`, the expression `amount >= 1000` does not become `TRUE` or default to 0; it evaluates to **UNKNOWN**. Only `TRUE` matches a selector/filter. Likewise, `country <> 'VN'` does not automatically match a message missing `country`.

To catch messages missing metadata, define an explicit policy: validate/reject at the producer, or filter with `IS NULL` when appropriate. Never use `NOT (country = 'VN')` assuming it catches every message lacking `country`.

### Wrong data type is a common pitfall

These two calls behave differently:

~~~java
message.setIntProperty("amount", 1500);        // Numeric type
message.setStringProperty("amount", "1500");  // String type
~~~

With standard selector `amount >= 1000`, the numeric property satisfies the condition; **the string "1500" is not automatically converted to a number**. Artemis offers a filter extension `convert_string_expressions:` for cases where protocols send properties as strings, yet that is a **non-portable extension** and should not be used as a standard JMS integration contract when the producer can be fixed.

Artemis-specific extension example (not used in lab code):

~~~text
convert_string_expressions:amount >= 1000
~~~

The sustainable approach is standardizing property types at the producer and adding schema tests. Never infer types from JSON formatting or log output.

### JMS headers and Artemis Core identifiers are not interchangeable

When writing a **JMS selector**, JMS API header names like `JMSPriority`, `JMSCorrelationID`, and `JMSType` follow the JMS standard. When writing an **Artemis Core filter**, broker attributes have specific names, such as:

| Core filter identifier | Meaning |
|---|---|
| `AMQPriority` | Message priority, integer 0 to 9 |
| `AMQDurable` | `'DURABLE'` or `'NON_DURABLE'` |
| `AMQAddress` | Address to which the message was sent |
| `AMQTimestamp` | Message timestamp |
| `AMQSize` | Message size in bytes |
| `AMQUserID` | Message ID set at the Core layer |

Example queue filter using Core priority:

~~~xml
<queue name="lab.priority">
    <filter string="AMQPriority &gt;= 7"/>
</queue>
~~~

Whereas a JMS priority selector looks like:

~~~java
JMSConsumer priorityConsumer =
    context.createConsumer(queue, "JMSPriority >= 7");
~~~

Even when both aim to filter high-priority messages, header mapping depends on API/protocol. In the main lab, prefer **application-defined properties** such as `country` and `amount` to avoid tight coupling to Core vs. JMS header representations.

### Can you filter on a JSON body?

Standard JMS selectors **do not query JSON body contents**. If the body is:

~~~json
{"orderId":"E1","country":"VN","amount":1500}
~~~

yet the producer did not call `setStringProperty("country", "VN")` and `setIntProperty("amount", 1500)`, selector `country = 'VN' AND amount >= 1000` will **not match**. Artemis provides XPath extensions for **XML bodies** in some protocols, yet this should not be used as a general mechanism for JSON and carries parsing overhead under high throughput. When routing is needed, promote key metadata to message properties at the source.

## 6. Java/JMS hands-on on Artemis

### 6.1. Prerequisites and dependencies

The lab assumes:

- An Artemis broker instance running at `tcp://127.0.0.1:61616` with an acceptor supporting **CORE**.
- `broker.xml` declares the multicast address and **two queues** per Section 3.
- User has permission to send to the address and consume from both queues; no hardcoded passwords.
- Java 17 or later; uses **Jakarta Messaging** namespace `jakarta.jms.*` and `artemis-jakarta-client` compatible with the broker.

Example in `pom.xml` for a standalone lab project (choose the version matching your running broker):

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <artemis.version>2.57.0</artemis.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.activemq</groupId>
        <artifactId>artemis-jakarta-client</artifactId>
        <version>${artemis.version}</version>
    </dependency>
</dependencies>
~~~

`2.57.0` is an illustrative version from referenced Artemis documentation, not an instruction to upgrade production brokers to that version. If using `javax.jms.*`, select the compatible client branch; never mix `javax.jms` and `jakarta.jms` in the same code. Supply `ARTEMIS_USER` and `ARTEMIS_PASSWORD` from your local run configuration.

### 6.2. Source code: one producer, three consumer modes

The class below has four independent run modes:

- `publish`: sends six messages to JMS topic `lab.orders.events`.
- `vip`: receives from the **VN queue** with a **consumer-side selector**.
- `vn-all`: receives remaining messages from the **VN queue** without a selector.
- `audit`: receives all messages from the **audit queue** without a selector.

Each mode creates its own `JMSContext`. It uses `SESSION_TRANSACTED` so ACKs happen only after receive logic succeeds. Running tests on queues with leftover data changes counts; verify clean initial state before comparing against the expected table.

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import jakarta.jms.Topic;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class FilterSelectorLab {
    private static final String URL = "tcp://127.0.0.1:61616";
    private static final String ADDRESS = "lab.orders.events";
    private static final String VN_QUEUE = "lab.orders.vn";
    private static final String AUDIT_QUEUE = "lab.orders.audit";
    private static final String VIP_SELECTOR =
        "channel = 'EMAIL' AND amount >= 1000";

    private record Event(
        String eventId, String country, String channel, int amount) {}

    private static final Event[] DATA = {
        new Event("E1", "VN", "EMAIL", 1500),
        new Event("E2", "VN", "SMS",   1500),
        new Event("E3", "US", "EMAIL", 2000),
        new Event("E4", "VN", "EMAIL",  700),
        new Event("E5", "VN", "EMAIL", 1800),
        new Event("E6", "TH", "EMAIL", 2100)
    };

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.out.println(
                "Usage: FilterSelectorLab publish|vip|vn-all|audit");
            return;
        }

        String user = requiredEnv("ARTEMIS_USER");
        String password = requiredEnv("ARTEMIS_PASSWORD");
        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory(URL);

        switch (args[0]) {
            case "publish" -> publish(factory, user, password);
            case "vip" -> consume(
                factory, user, password, VN_QUEUE, VIP_SELECTOR);
            case "vn-all" -> consume(
                factory, user, password, VN_QUEUE, null);
            case "audit" -> consume(
                factory, user, password, AUDIT_QUEUE, null);
            default -> throw new IllegalArgumentException(
                "Invalid mode: " + args[0]);
        }
    }

    private static void publish(
        ActiveMQConnectionFactory factory,
        String user, String password) {

        try (JMSContext context = factory.createContext(
            user, password, JMSContext.SESSION_TRANSACTED)) {

            Topic topic = context.createTopic(ADDRESS);

            try {
                for (Event event : DATA) {
                    TextMessage message = context.createTextMessage(
                        "{\"eventId\":\"" + event.eventId() + "\"}");

                    // Metadata evaluated by queue filter and selector:
                    message.setStringProperty(
                        "eventId", event.eventId());
                    message.setStringProperty(
                        "country", event.country());
                    message.setStringProperty(
                        "channel", event.channel());
                    message.setIntProperty(
                        "amount", event.amount());

                    context.createProducer()
                        .setDeliveryMode(DeliveryMode.PERSISTENT)
                        .send(topic, message);
                }

                context.commit();
                System.out.println("Published all 6 messages.");
            } catch (Exception ex) {
                context.rollback();
                throw new IllegalStateException("Send failed", ex);
            }
        }
    }

    private static void consume(
        ActiveMQConnectionFactory factory,
        String user,
        String password,
        String queueName,
        String selector) throws Exception {

        try (JMSContext context = factory.createContext(
            user, password, JMSContext.SESSION_TRANSACTED)) {

            // FQQN: points directly to a physical queue under the multicast address.
            Queue queue = context.createQueue(
                ADDRESS + "::" + queueName);

            JMSConsumer consumer = selector == null
                ? context.createConsumer(queue)
                : context.createConsumer(queue, selector);

            int count = 0;
            try {
                // Timeout only ends polling; does not prove the queue is empty.
                while (true) {
                    Message message = consumer.receive(1200);
                    if (message == null) {
                        break;
                    }

                    try {
                        if (!(message instanceof TextMessage text)) {
                            throw new IllegalArgumentException(
                                "Only TextMessage is supported in this lab");
                        }

                        System.out.printf(
                            "queue=%s event=%s country=%s channel=%s "
                            + "amount=%d body=%s%n",
                            queueName,
                            text.getStringProperty("eventId"),
                            text.getStringProperty("country"),
                            text.getStringProperty("channel"),
                            text.getIntProperty("amount"),
                            text.getText()
                        );

                        // In real systems: persist business effects
                        // idempotently by eventId before ACK.
                        context.commit();
                        count++;
                    } catch (Exception ex) {
                        context.rollback();
                        throw ex; // Avoid tight retry loop in lab.
                    }
                }
                System.out.println("Processed " + count + " messages.");
            } finally {
                consumer.close();
            }
        }
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing env var " + name);
        }
        return value;
    }
}
~~~

**Why use FQQN?** Queues `lab.orders.vn` and `lab.orders.audit` are two physical queues under the same multicast address. Artemis allows JMS consumers to access a queue directly via `address::queue`, e.g., `lab.orders.events::lab.orders.vn`. When publishing, we still send to **JMS Topic** `lab.orders.events` to use **multicast** routing. Sending with the wrong destination/routing type can break the entire result table even when selectors are right.

**Why not use `createDurableConsumer(topic, ...)` in this example?** That API creates/registers a JMS topic subscription, typically resulting in a separate provider-managed subscription queue. This lesson intentionally observes **the two queues declared in `broker.xml`**, so reading directly via FQQN is clearest. Do not create a separate subscription queue and mistake it for `lab.orders.vn`.

### 6.3. Run sequence to reproduce results

Use your IDE or Java run configuration to execute `FilterSelectorLab` with each argument. Do not run the three consumer modes concurrently on your first observation.

1. Start the Artemis instance after adding the address/queues. Confirm in the console that `lab.orders.vn` has filter `country = 'VN'` and `lab.orders.audit` has no filter; both start with **0 messages**.
2. Run `publish` **once**. Expect the two queues to show **4** and **6** messages respectively before any consumer connects.
3. Run `vip`. Expect **E1, E5** printed, **2 messages** total. Afterward the VN queue still holds **E2, E4**.
4. Run `audit`. Expect **E1 through E6**, **6 messages** total; the audit queue drops to 0 after committing all.
5. Run `vn-all`. Expect **E2, E4**, **2 messages** total; the VN queue drops to 0 after committing all.

| Moment | VN queue count | Audit queue count | Explanation |
|---|---:|---:|---|
| Before publish | 0 | 0 | Both queues empty |
| After `publish` | 4 | 6 | Queue filter excluded E3, E6 from VN branch |
| After `vip` | 2 | 6 | Selector only let consumer receive E1, E5 |
| After `audit` | 2 | 0 | Audit ACKed all six |
| After `vn-all` | 0 | 0 | Unfiltered consumer drained remaining E2, E4 |

These counts assume no stale messages, no other consumers, no TTL/expiry, no send errors or rollbacks, and all `commit()` calls completing. The console may display *delivering* counts separately from *ready* while a consumer is active; check counts after the process exits to minimize noise.

### 6.4. Control experiment: removing the queue filter

Once queues are empty, edit `lab.orders.vn` in `broker.xml` to **remove the `<filter>` tag**, then ensure the broker applies the config (in a simple lab, restart). Publish a fresh batch of E1–E6.

- The VN queue now receives all **6 messages**.
- Consumer `vip` with its selector now receives **E1, E3, E5, E6** since all have `channel='EMAIL' AND amount>=1000`.
- After the VIP consumer ACKs those 4 messages, the VN queue still holds **E2 and E4**.

This control proves that a consumer selector **does not replace** a queue filter: it can pick E3/E6 once they sit in the queue, yet cannot pull E3/E6 from a queue that rejected them at routing time.

### 6.5. Inverse experiment: queue filter stricter than selector

Use a separate queue (or reset the lab queue cleanly once empty) and set:

~~~xml
<filter string="country = 'VN' AND amount &gt;= 1000"/>
~~~

After publishing, the queue holds only **E1, E2, E5**. The VIP consumer receives E1 and E5; E2 stays waiting because `channel='SMS'`. A consumer selecting `amount < 1000` will never receive E4 from this queue, even though E4 existed in the published events: the queue filter dropped it earlier.

Never modify rules on a broker serving live apps just to practice, and never treat changing a filter as retroactively filtering historical backlog.

## 7. Consumer selectors when multiple workers share a queue

Suppose two workers pull from `lab.orders.vn`:

~~~java
JMSConsumer email = context.createConsumer(
    queue, "channel = 'EMAIL'");

JMSConsumer sms = context.createConsumer(
    queue, "channel = 'SMS'");
~~~

Both consumers attach to **one queue**, yet each message in the queue is only eligible for a consumer whose selector matches. If only the EMAIL consumer runs, SMS messages **remain unACKed**, rather than disappearing due to lacking a consumer.

### Two subtle consequences

1. **Selectors can cause orphaned backlogs.** If a producer begins sending `channel='PUSH'` without a PUSH consumer (and without a catch-all consumer), those messages accumulate in the queue. Adding more EMAIL consumers will not drain them.
2. **Overly selective selectors can hurt paging.** Artemis documentation warns about millions of non-matching messages sitting ahead of matching messages in a paging queue: a consumer with a very narrow selector may stall until earlier backlog drains. Monitor paging behavior and consider **splitting queues with routing-time queue filters** when workloads are heavy and subsets are fairly independent.

**Do not confuse selectors with partitions or global ordering guarantees.** With competing consumers, prefetch/consumer window, transactions, retries, and varying processing times can cause completion order to differ from publish order. If business logic requires strict ordering by `orderId`, design an explicit ordering mechanism.

### Shared subscriptions and subscription selectors

With JMS Topics, selectors can also be attached when creating subscriptions (including shared/durable if supported by the provider). Yet each topic subscription typically corresponds to **a separate queue** in Artemis; a selector at subscription creation and a filter on a preconfigured queue can produce similar results in some scenarios while **differing in admin lifecycle, subscription identity, and backlog management**. In this lesson, to avoid mixing mechanisms, we compare only **static queue filters** and **selectors on JMS Queue consumers via FQQN**.

## 8. Edge cases and real-world errors

| Symptom | Possible cause | How to check/fix |
|---|---|---|
| After publish, VN queue has 0 messages | Producer didn't send to `lab.orders.events`, wrong routing type, `country` property mismatch, or queue not loaded | Check address/routing, active filter, producer message properties |
| E3 enters the VN queue | Filter not loaded, wrong queue name, or reading wrong subscription queue | Inspect physical queue's filter attribute in console/management |
| VIP consumer does not receive E1 | `amount` is String, missing `channel`, wrong selector name/case, or missing consume permission | Log property types; test an unfiltered consumer on the lab queue |
| VN queue has messages yet `receive(1200)` returns null | Remaining messages fail selector or are held by another consumer | Compare selector with metadata; check ready/delivering counts |
| Newly added consumer sees old messages | Messages entered queue earlier yet didn't match old selector | Expected behavior; selectors do not delete non-matching messages |
| Changed queue filter yet old messages stay missing | Old messages were never routed into the queue, so no copy exists there | Need replay/republish from another stored source for backfill |
| Unclaimed messages grow endlessly in queue | Active selectors do not cover all producer data | Start matching consumer, fix metadata contract, or split queues |
| Selector runs slowly under large backlog | Many non-matching messages, paging, and backlog scanning | Reduce excessive selectivity, split queues at routing, monitor paging |
| Java reports missing JMS classes | Mixed `javax.jms.*` and `jakarta.jms.*`, wrong client version | Check actual dependencies, namespaces, and broker/client compatibility |
| Authorization error | Role lacks send/consume permission, broker blocks queue creation | Check address `security-settings` and roles; filters do not grant rights |
| Same `eventId` processed twice | Consumer crashed before ACK, rollback/redelivery, duplicate publish | Business idempotency key; proper DB transaction and ACK ordering |

### ACKs, transactions, and redelivery

Queue filters run only when routing a message into a queue; when a consumer rolls back, the broker redelivers the message **already inside the queue**, rather than "re-sending to the address and re-applying the queue filter from scratch" like a new producer. Consumer selectors continue restricting which consumers qualify for redelivery.

If a worker updates a DB and dies before `JMSContext.commit()`, the DB side effect may persist while the message gets redelivered. The standard solution is checking `eventId` inside the DB transaction with a unique constraint, applying side effects once, and then committing JMS. Never rely on queue filters or selectors to guarantee exactly-once processing.

### Filters and selectors do not replace security

Data-routing filters do not stop another consumer from creating a broader selector or accessing another queue if authorized. Use **authentication, authorization**, and Artemis `security-settings` to restrict send/consume/create-queue by role; keep sensitive data out of message properties, because property names and values can appear in management tools.

## 9. Choosing queue filter vs. consumer selector in real designs

**Use a queue filter when** business boundaries are relatively stable, a team wants a queue storing only its own message slice, the discarded volume is high, and replay from that queue is not needed. Examples: a queue dedicated to VN events, a queue dedicated to `OrderCancelled`, or per-department slices on a multicast address.

**Use a consumer selector when** one queue must retain the complete backlog while individual workers pick subsets by capability, selectors change across workers/deployments, and unmatched messages should remain available for other workers later. Examples: SMS and EMAIL workers sharing one queue with separate drain rates, provided someone owns any messages matching no selector.

**Combine both layers when** queue filters establish coarse storage/routing boundaries and consumer selectors refine work selection within a group. Ensure selectors on the same queue **cover** all expected incoming messages or handle remainders; otherwise the queue builds stale backlog.

### Self-assessment questions

1. Why does E3 satisfy `channel='EMAIL' AND amount>=1000` yet the VN queue's VIP consumer never receives it?
2. If E1's `amount` were sent with `setStringProperty("amount", "1500")`, would selector behavior still match the expected table? Why?
3. The VN queue received E1/E2/E4/E5. After the VIP consumer finishes and stops, which messages remain in the queue, and how do you consume them?
4. Does a message missing property `country` match `country <> 'VN'`? When you need to receive messages lacking metadata, what should you do?
5. When a message fails a queue filter, can you change the consumer selector to reread it from that queue? If not, what data source is required?
6. Would you choose a queue filter or consumer selector for 10 million messages/day where 99% are irrelevant to one worker and the broker frequently enters paging?
7. What is wrong with XML `<filter string="amount < 1000"/>`? Rewrite it with valid XML attribute syntax.
8. If the audit queue still holds E1 after the VN queue ACKed E1, is that a duplicate-processing bug?

**Suggested answers:** (1) E3 was excluded when routing into the VN queue; (2) no under standard selectors because Strings are not coerced to numbers; (3) E2/E4 remain, consume with no selector or a matching selector; (4) normally evaluates to UNKNOWN, validate metadata or use `IS NULL`; (5) no, replay/republish from a source holding a copy; (6) consider routing into a dedicated queue with a queue filter; (7) escape `<` as `&lt;`; (8) no, those are two independent logical copies on two multicast queues.

## 10. Reference documentation

- [Apache ActiveMQ Artemis — Address Model, Queue Filter and Consumer Filters](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): confirms filter application order and official XML/JMS examples.
- [Apache ActiveMQ Artemis — Filter Expressions](https://artemis.apache.org/components/artemis/documentation/latest/filter-expressions.html): SQL-92 subset syntax, predefined `AMQ*` identifiers, type conversion, and XPath extensions.
- [Apache ActiveMQ Artemis — Paging](https://artemis.apache.org/components/artemis/documentation/latest/paging.html): specific limitations when consumers use highly selective selectors over paged backlogs.
- [Apache ActiveMQ Artemis — Configuration Reload](https://artemis.apache.org/components/artemis/documentation/latest/config-reload.html): mechanics for updating queue filter config in `broker.xml`.

**Bottom line:** In ActiveMQ Artemis, **queue filters filter before storing into a queue**, whereas **consumer selectors filter after routing into a queue**. Both are useful yet differ in **point of evaluation, impact on remaining data, and backfill ability**. To understand any filtering outcome accurately, trace a single `eventId` through three steps: *producer sets properly typed properties → broker routes to queues per filter → consumer receives per selector and ACKs*.
