# Message Selectors, Filters, and Attribute-Based Routing

> **Chapter:** Integration Patterns  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — Apache ActiveMQ Classic/Artemis, queues/topics, routing, and Java/JMS.  
> **Focus:** Implementing *Content-Based Router*, *Recipient List*, and *Selective Consumer* using **JMS message properties**, **Artemis queue filters**, **consumer selectors**, and **filtered diverts**. Primary examples use Artemis 2.x, Java 17, and Jakarta Messaging.

## 1. The problem: one event, multiple conditional recipients

The payment service publishes a `PaymentCaptured` event. Three processing groups have different contracts:

- **Billing Vietnam**: stores only successful payments when `countryCode = 'VN'`.
- **Risk**: stores only successful payments with `amountMinor >= 10000000`, regardless of country.
- **Audit**: stores all events, including `OrderCancelled`.
- Within billing, the **CARD worker** only handles payments with `channel = 'CARD'`; TRANSFER/WALLET messages must still wait for other workers.

A single message may require **two or three business copies** in independent queues, whereas inside one queue only one worker may ACK a given message. We must separate **routing into a queue** from **selecting a message for a consumer**.

~~~mermaid
flowchart LR
    P["Java publisher"] --> A["Artemis multicast: lab.route.events"]
    A -->|PaymentCaptured AND VN| B[("lab.route.billing.vn")]
    A -->|PaymentCaptured AND amount >= 10M| R[("lab.route.risk.high")]
    A -->|no filter| U[("lab.route.audit")]
    B -->|selector: channel = CARD| C["Billing CARD consumer"]
    B -->|other / no selector| W["Billing other consumer"]
    R --> X["Risk consumer"]
    U --> Y["Audit consumer"]
~~~

Four distinct decisions:

1. **Multicast routing type**: a message can be evaluated for **each queue** on the address.
2. **Queue filter**: before a message is placed into a queue, the broker checks the message's properties.
3. **Consumer selector**: after a message is already in the queue, only consumers with a matching selector receive it.
4. **Acknowledgment/commit**: the consumer receives, processes, and ACKs; ACKing in one queue does not remove copies in other groups' queues.

E1 appearing in billing/risk/audit is **intentional duplication**, not a duplicate-send bug. However, if billing processes E1 twice due to rollback/retry, that is a duplicate **within the same consumer group**, requiring idempotency.

## 2. Choosing where to place the filter based on architecture requirements

| Mechanism | Configured where? | When it takes effect | What if it does not match? | Pattern |
|---|---|---|---|---|
| **Queue filter** | `<queue><filter string="..."/></queue>` in `broker.xml` | **Before** the message enters that queue | Not added to that queue; may still enter other queues | Content-Based Router / Recipient List |
| **Consumer selector** | `JMSContext.createConsumer(queue, selector)`, `Session.createConsumer` | **After** the message has been routed to the queue | Message stays in the queue unless another consumer receives/ACKs it | Selective Consumer |
| **Filtered divert** | `<divert>` as a direct child of Artemis `<core>` | When the message reaches the source address | Not diverted; continues original routing per rules | Forward/copy messages to **another address** |
| **Application router** | Java/Spring service | When the service parses/validates, looks up data, and decides | Per code: reject, quarantine, fallback, or send to a target | Content-Based Router with complex logic |

**Do not use two consumer selectors on the same queue to fan out to two groups.** Within a single queue, consumers compete; a message matching both billing and risk selectors will be ACKed by only one consumer. If both groups must process it, there must be **two queues** or a router sending two copies.

Conversely, **do not create separate queues for each CARD/WALLET worker** if billing wants to manage a shared backlog and has workers handling the remainder. Consumer selectors allow flexible assignment inside that queue, provided consumers cover all messages that can arrive.

## 3. Fixed event set and truth table

We publish five messages:

| Event ID | `eventType` | `countryCode` | `channel` | `amountMinor` | Billing VN | Risk ≥ 10M | Audit |
|---|---|---|---|---:|---|---|---|
| **E1** | PaymentCaptured | VN | CARD | 12,000,000 | Yes | Yes | Yes |
| **E2** | PaymentCaptured | VN | TRANSFER | 500,000 | Yes | No | Yes |
| **E3** | PaymentCaptured | US | CARD | 25,000,000 | No | Yes | Yes |
| **E4** | OrderCancelled | VN | CARD | 20,000,000 | No | No | Yes |
| **E5** | PaymentCaptured | VN | WALLET | 15,000,000 | Yes | Yes | Yes |

After publishing on a clean broker:

- Queue `lab.route.billing.vn` holds **E1, E2, E5** → 3 messages.
- Queue `lab.route.risk.high` holds **E1, E3, E5** → 3 messages.
- Queue `lab.route.audit` holds **E1, E2, E3, E4, E5** → 5 messages.

If you run a billing consumer with selector `channel = 'CARD'`, it receives **E1**, while **E2 and E5 remain waiting in the billing queue**.

**Two crucial verification rows:** E3 has `channel='CARD'` and a large amount, yet **does not enter the billing queue** because its country is US. E4 has a large amount, yet **does not enter the risk queue** because it is not `PaymentCaptured`. Filtering only on amount while forgetting `eventType` leads to incorrect business decisions.

## 4. Broker-side Content-Based Routing with filtered multicast queues

In `ARTEMIS_INSTANCE/etc/broker.xml`, locate the **existing `<addresses>` section inside `<core>`**. If the address does not yet exist, add this single element:

~~~xml
<address name="lab.route.events">
    <multicast>
        <queue name="lab.route.billing.vn">
            <filter string="eventType = 'PaymentCaptured' AND countryCode = 'VN'"/>
            <durable>true</durable>
        </queue>

        <queue name="lab.route.risk.high">
            <filter string="eventType = 'PaymentCaptured' AND amountMinor &gt;= 10000000"/>
            <durable>true</durable>
        </queue>

        <queue name="lab.route.audit">
            <durable>true</durable>
        </queue>
    </multicast>
</address>
~~~

**Explanation:**

- The producer sends to **JMS Topic** `lab.route.events`, which Artemis maps to the multicast address of the same name.
- Each queue's filter evaluates **JMS/Core message properties** when routing into the queue. A message can match both billing and risk, so both queues receive a copy.
- The audit queue has no filter. It retains every event routed to the multicast address, including events rejected by other queues.
- `<durable>true</durable>` makes the queues durable; for messages to survive a broker restart, you also need `DeliveryMode.PERSISTENT` and appropriate broker persistence.
- Inside XML attributes, `<` must be escaped as `&lt;` and `&` as `&amp;`. You can write `&gt;=` for `>=` for consistency.
- Do not create a second `<addresses>` block or duplicate queue names; Artemis requires queue names to be unique across the broker.

**Do not replace the entire `broker.xml` with the snippet above.** Keep the root, acceptors, security, and other policies; in the lab, restart the broker after editing and verify the queues/filters in the console. Calling `createTopic(...)` from Java does not automatically create three custom filtered queues: they are pre-provisioned on the broker before publishing.

### Why multicast instead of anycast?

Anycast chooses **one queue** from eligible anycast queues according to broker rules. It does not automatically fan out the same message to three independent groups. Multicast routes a message to **every matching multicast queue** and applies each queue's filter independently, matching the recipient list pattern.

### When is a queue filter not the right choice?

If routing depends on an external API, customer state in a DB, or transforming payloads per group, a simple SQL queue filter is insufficient; see the application router in section 10. If you need to forward messages to **another address** without modifying the producer, see filtered diverts in section 9.

## 5. JMS selector / Artemis filter expressions: syntax and data types

Artemis supports filter expressions based on a subset of **SQL-92**. The language resembles JMS selectors, but Core filter expressions and JMS selectors **do not always use the same identifiers for provider headers**.

| Expression | Meaning |
|---|---|
| `eventType = 'PaymentCaptured'` | Matches exact event type |
| `countryCode IN ('VN', 'TH')` | Matches either country |
| `amountMinor >= 10000000` | Amount threshold with a numeric property |
| `channel = 'CARD' AND countryCode = 'VN'` | Both conditions simultaneously |
| `eventType LIKE 'Payment%'` | Event type starting with `Payment` |
| `riskFlag = TRUE` | Boolean property true |
| `region IS NULL` | Missing/unset property per selector |
| `NOT (channel = 'WALLET')` | Negation, noting three-valued logic |

### 5.1. Properties must be attached to the JMS message, not just inside the JSON body

Example body:

~~~json
{"eventId":"E1","eventType":"PaymentCaptured",
 "countryCode":"VN","channel":"CARD","amountMinor":12000000}
~~~

If the producer sends only the JSON body, the filter `countryCode='VN'` will not automatically parse JSON. Separate message properties must be set:

~~~java
TextMessage message = context.createTextMessage(json);
message.setStringProperty("eventId", "E1");
message.setStringProperty("eventType", "PaymentCaptured");
message.setStringProperty("countryCode", "VN");
message.setStringProperty("channel", "CARD");
message.setLongProperty("amountMinor", 12000000L);
~~~

The broker uses properties for filtering; consumers use JSON/schema for business processing. If duplicating fields in both the body and properties, you must **verify they stay consistent**. Do not turn properties into an uncontrolled second copy of business data.

### 5.2. Do not implicitly convert Strings to numbers

These two properties are different:

~~~java
message.setLongProperty("amountMinor", 12000000L);     // Numeric
message.setStringProperty("amountMinor", "12000000"); // String
~~~

The standard selector `amountMinor >= 10000000` requires properly typed numeric comparison. If amount is a String, do not expect numeric comparisons to coerce it automatically. Artemis has a `convert_string_expressions:` extension for some protocols that only carry string properties; that is a **broker-specific extension** and should not be relied upon as a portable JMS contract.

**Null/UNKNOWN:** If `countryCode` is missing, `countryCode = 'VN'` is not TRUE. `countryCode <> 'VN'` is also not automatically TRUE: SQL selectors use three-valued logic, so messages missing the property generally match neither. To handle missing values, use `IS NULL` or reject/quarantine at the producer.

### 5.3. JMS headers and Core identifiers are not necessarily identical

| Meaning | JMS selector | Artemis Core queue filter |
|---|---|---|
| Application property | `eventType = 'PaymentCaptured'` | Same expression if property is propagated properly |
| Priority header | `JMSPriority >= 7` | `AMQPriority >= 7` |
| Message address | Not a standard application JMS property | `AMQAddress` is a Core identifier |
| Durable header | Per JMS delivery mode / provider semantics | `AMQDurable` = `'DURABLE'` or `'NON_DURABLE'` |

In the lab, we use only **application properties** to avoid depending on how Core/JMS/AMQP/STOMP map headers. With different providers or clients using other protocols, measure actual property types on the receiving side.

### 5.4. Property names and filter content

Use names like `countryCode`, `amountMinor`, `eventType`. Names like `country-code` or `payment.amount` contain characters outside standard JMS selector identifiers; Artemis supports some quoted identifier syntax, but that reduces portability. String literals use single quotes, such as `'CARD'`, never `"CARD"` like Java string literals inside the selector itself.

**Never** concatenate arbitrary HTTP input into a selector string. If filtering by user-chosen tenant, validate/allowlist values, escape literals per contract, and restrict queue read permissions. A selector is a filtering mechanism, **not authorization**.

## 6. Java/JMS in practice: one publish, three independent receiving queues

### 6.1. Dependencies and prerequisites

The lab uses Java 17, Jakarta Messaging `jakarta.jms.*`, and the Artemis Jakarta client with a broker Core acceptor at `tcp://127.0.0.1:61616`. In a separate Maven project:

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

The illustrative version should be checked against your broker/JDK. Provide `ARTEMIS_USER` and `ARTEMIS_PASSWORD` via environment variables; do not hardcode secrets. Ensure the address and all three queues exist **before publishing**, with no other consumers running during measurement.

### 6.2. Complete Java 17 source code

`AttributeRoutingLab` supports five modes:

- `publish`: sends E1–E5 to JMS Topic `lab.route.events`.
- `billing-card`: reads the billing queue with selector `channel = 'CARD'`.
- `billing-rest`: reads remaining messages in the billing queue with no selector.
- `risk` and `audit`: read their respective queues with no selector.

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSConsumer;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import jakarta.jms.Topic;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class AttributeRoutingLab {
    private static final String URL = "tcp://127.0.0.1:61616";
    private static final String ADDRESS = "lab.route.events";
    private static final String BILLING = "lab.route.billing.vn";
    private static final String RISK = "lab.route.risk.high";
    private static final String AUDIT = "lab.route.audit";

    private record Event(
        String eventId, String eventType, String countryCode,
        String channel, long amountMinor) {}

    private static final Event[] EVENTS = {
        new Event("E1", "PaymentCaptured", "VN", "CARD",     12000000L),
        new Event("E2", "PaymentCaptured", "VN", "TRANSFER",   500000L),
        new Event("E3", "PaymentCaptured", "US", "CARD",     25000000L),
        new Event("E4", "OrderCancelled",  "VN", "CARD",     20000000L),
        new Event("E5", "PaymentCaptured", "VN", "WALLET",   15000000L)
    };

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            usage();
            return;
        }

        String user = requiredEnv("ARTEMIS_USER");
        String password = requiredEnv("ARTEMIS_PASSWORD");
        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory(URL);

        try (JMSContext ctx = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            switch (args[0]) {
                case "publish" -> publish(ctx);
                case "billing-card" -> consume(
                    ctx, BILLING, "channel = 'CARD'");
                case "billing-rest" -> consume(ctx, BILLING, null);
                case "risk" -> consume(ctx, RISK, null);
                case "audit" -> consume(ctx, AUDIT, null);
                default -> usage();
            }
        }
    }

    private static void publish(JMSContext ctx) throws Exception {
        Topic topic = ctx.createTopic(ADDRESS);
        var producer = ctx.createProducer()
            .setDeliveryMode(DeliveryMode.PERSISTENT);

        try {
            for (Event event : EVENTS) {
                String json = """
                    {"eventId":"%s","eventType":"%s",
                     "countryCode":"%s","channel":"%s",
                     "amountMinor":%d}
                    """.formatted(
                        event.eventId(), event.eventType(),
                        event.countryCode(), event.channel(),
                        event.amountMinor());

                TextMessage message = ctx.createTextMessage(json);

                // Broker filters do NOT query the JSON body directly.
                message.setStringProperty(
                    "eventId", event.eventId());
                message.setStringProperty(
                    "eventType", event.eventType());
                message.setStringProperty(
                    "countryCode", event.countryCode());
                message.setStringProperty(
                    "channel", event.channel());
                message.setLongProperty(
                    "amountMinor", event.amountMinor());

                producer.send(topic, message);
                System.out.println("SENT " + event.eventId());
            }

            ctx.commit();
            System.out.println("PUBLISH_COMMITTED 5 events.");
        } catch (Exception failure) {
            ctx.rollback();
            throw failure;
        }
    }

    private static void consume(
            JMSContext ctx, String queueName, String selector)
            throws Exception {

        // Artemis FQQN: access physical queue within a multicast address.
        Queue queue = ctx.createQueue(ADDRESS + "::" + queueName);
        JMSConsumer consumer = selector == null
            ? ctx.createConsumer(queue)
            : ctx.createConsumer(queue, selector);

        int committed = 0;
        try {
            while (true) {
                Message message = consumer.receive(1200);
                if (message == null) {
                    break; // Timeout does not prove the queue is empty.
                }

                try {
                    if (!(message instanceof TextMessage text)) {
                        throw new IllegalArgumentException(
                            "Expected TextMessage JSON");
                    }

                    String id = text.getStringProperty("eventId");
                    long amount =
                        text.getLongProperty("amountMinor");

                    // Production: validate JSON/properties, process
                    // idempotently before committing JMS.
                    System.out.printf(
                        "queue=%s event=%s country=%s "
                        + "channel=%s amount=%d body=%s%n",
                        queueName, id,
                        text.getStringProperty("countryCode"),
                        text.getStringProperty("channel"),
                        amount, text.getText());

                    ctx.commit();
                    committed++;
                } catch (Exception failure) {
                    ctx.rollback();
                    throw failure;
                }
            }
        } finally {
            consumer.close();
        }
        System.out.println("COMMITTED=" + committed);
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Missing environment variable " + key);
        }
        return value;
    }

    private static void usage() {
        System.out.println(
            "AttributeRoutingLab publish|billing-card|"
            + "billing-rest|risk|audit");
    }
}
~~~

### 6.3. Why publish to a Topic but consume from a Queue?

A JMS Topic is mapped by Artemis to a **multicast address**. Topic subscriptions are normally backed by queues, and here we pre-provisioned three queues with filters. To read the **exact physical queue**, we use Artemis's **Fully Qualified Queue Name (FQQN)**:

~~~java
Queue billing = ctx.createQueue(
    "lab.route.events::lab.route.billing.vn");
~~~

The `address::queue` syntax is an Artemis feature and is **not portable** across all JMS providers. If you switch to `ctx.createConsumer(ctx.createTopic(ADDRESS))`, a new subscription may be created, changing the queue count and results from the lab.

### 6.4. Transactions and safety boundaries

- The producer sends five messages in **one JMS transaction** and then calls `commit()`. Before commit, the `SENT` log only indicates the send calls ran, **not** that the broker committed the batch.
- The consumer calls `commit()` per message after processing. On error before commit, rollback makes the message eligible for redelivery per policy.
- Another consumer on the same queue can receive messages if eligible; do not run multiple consumers when observing the expected table.
- `eventId` values E1–E5 are fixed lab data. Re-publishing creates new copies with the same event IDs; reset queues or use a separate runId to avoid confusion. Production keeps `eventId` stable across retries and applies idempotency.

## 7. Execution sequence and verification table

**Preconditions:** all three queues are empty, broker has loaded the XML, no other consumers are active, and no TTL/expiry drops messages.

1. Run `AttributeRoutingLab publish` **once**; wait for `PUBLISH_COMMITTED 5 events.`
2. Inspect in the Artemis Console:
   - Billing queue: **3** messages (E1, E2, E5).
   - Risk queue: **3** messages (E1, E3, E5).
   - Audit queue: **5** messages (E1, E2, E3, E4, E5).
3. Run `AttributeRoutingLab billing-card`. Only E1 is received: `COMMITTED=1`.
4. Check that billing still holds E2/E5 (**2 messages**), not deleted just because they did not match the CARD selector.
5. Run `billing-rest`: receives E2/E5, `COMMITTED=2`.
6. Run `risk`: E1/E3/E5, `COMMITTED=3`.
7. Run `audit`: E1–E5, `COMMITTED=5`.

| Point in time | Billing VN | Risk | Audit |
|---|---:|---:|---:|
| Before publish | 0 | 0 | 0 |
| After publish | 3 | 3 | 5 |
| After `billing-card` | 2 | 3 | 5 |
| After `billing-rest` | 0 | 3 | 5 |
| After `risk` | 0 | 0 | 5 |
| After `audit` | 0 | 0 | 0 |

Numbers assume clean queues, successful send/commit, and no other consumers. The console may separate `ready` and `delivering/in-flight`; measure after the process exits to avoid misreading. `receive(1200)==null` only means **no matching message was ready within the wait window**, not that the queue is strictly empty.

### Counter-tests: changing where filtering happens

- If you run `billing-rest` immediately after publish without running `billing-card`, it receives **E1/E2/E5**. This proves the billing queue held all three and the selector only governed consumer selection.
- If you remove the billing filter on **a newly reset lab queue**, billing can contain E3/E4 as well; the CARD selector could then receive E1/E3/E4. Do not assume editing a filter retroactively adds older messages previously excluded.
- If you change `amountMinor` to a String property while keeping the numeric risk filter, results will no longer match the baseline table. Measure the actual representation and fix the producer.

## 8. Content-Based Router and Recipient List: choosing the right semantics

**Content-Based Router** chooses a destination based on content/metadata, e.g., `PaymentCaptured AND countryCode=VN` going to the billing branch.

**Recipient List** decides that one message has **multiple recipients**. Under multicast, E1 enters billing/risk/audit because all three independent queues match.

### When exactly one of two branches must be chosen

If a workflow wants:

~~~text
PaymentCaptured amount >= 10M → high-value
PaymentCaptured amount <  10M → standard
~~~

then you need **two mutually exclusive conditions**, not merely two competing workers:

~~~xml
<queue name="lab.route.high">
    <filter string="eventType = 'PaymentCaptured' AND amountMinor &gt;= 10000000"/>
</queue>
<queue name="lab.route.standard">
    <filter string="eventType = 'PaymentCaptured' AND amountMinor &lt; 10000000"/>
</queue>
~~~

This is a configuration fragment for **a different multicast address**; do not add these two queues to the main lab unless needed. Messages missing `amountMinor` or with an `eventType` other than `PaymentCaptured` will match neither; provide fallback/quarantine or producer validation.

**Do not treat anycast + filter as a strict if/else router** when you need guarantees on which branch receives a message: anycast has its own broker queue-selection rules. Multicast with mutually exclusive filters, or an application router, is usually easier to reason about.

### When one message must be processed by two services

In the table, E1 needs both billing and risk to do work, so **two queues** are intentional. Do not turn them into two selector consumers on a single queue, because that gives competing-consumer semantics rather than independent publish-subscribe.

## 9. Filtered divert: forwarding to another address without changing the producer

Artemis has a **divert** mechanism to route messages from one address to another based on a filter. This is a broker-side solution distinct from queue filters and is useful when a legacy producer's destination is fixed.

### 9.1. Non-exclusive divert example, independent of the main lab

Suppose a legacy producer sends to JMS Queue `lab.route.commands`. You want to copy only `PaymentCaptured` messages to another audit address **without** losing messages in the original queue.

Inside existing `<addresses>`, create two anycast addresses:

~~~xml
<address name="lab.route.commands">
    <anycast>
        <queue name="lab.route.commands">
            <durable>true</durable>
        </queue>
    </anycast>
</address>
<address name="lab.route.command.audit">
    <anycast>
        <queue name="lab.route.command.audit">
            <durable>true</durable>
        </queue>
    </anycast>
</address>
~~~

At the **`<core>` level** (not inside `<addresses>`), configure:

~~~xml
<divert name="audit-payment-command">
    <routing-name>audit-payment-command</routing-name>
    <address>lab.route.commands</address>
    <forwarding-address>lab.route.command.audit</forwarding-address>
    <filter string="eventType = 'PaymentCaptured'"/>
    <exclusive>false</exclusive>
    <routing-type>ANYCAST</routing-type>
</divert>
~~~

**Analysis:**

- `address` is the source; `forwarding-address` is another target on the **same broker**.
- `filter` selects only messages with `eventType` PaymentCaptured.
- `exclusive=false` keeps the original path and adds a copy to audit.
- `exclusive=true` routes matching messages **only to the target address**, not into the source address. This is not the same as an `exclusive queue` for sequential consumers.
- `routing-type=ANYCAST` ensures the target routing matches the declared anycast queue rather than relying on a default forwarding routing type.

**Do not automatically combine this divert with the three filtered queues of the main lab**: if a group already receives a copy via multicast, a divert could unintentionally create a second copy. With multiple exclusive/non-exclusive diverts, application order also affects the path; test overlapping rules carefully.

Diverts work **only within the same server**. If the target belongs to another broker, you need a bridge/federation or an appropriate forwarding component. Per Artemis docs, modifying a running divert does not necessarily take effect via hot reload; in the lab, restart and verify in management.

## 10. When routing belongs in the application

Queue filters and JMS selectors work well with stably typed metadata, simple conditions, and infrequent changes. An **application router** service makes more sense when you need to:

- Call an API to look up allowed recipients by tenant or account.
- Parse complex JSON bodies, validate digital signatures/schemas, and then route.
- Transform data before sending—for example, stripping PII from the audit copy while giving fraud a different field set.
- Correlate multiple events or query DB state over time.
- Apply quotas, preferences, or dynamically changing recipient lists.

Java example selecting a queue from a domain event **before publishing**:

~~~java
// Code snippet in a service that already has context, event, objectMapper.
Destination target = event.amountMinor() >= 10000000L
    ? context.createQueue("orders.manual-review")
    : context.createQueue("orders.standard");

TextMessage message = context.createTextMessage(
    objectMapper.writeValueAsString(event));
message.setStringProperty("eventId", event.eventId());
message.setLongProperty("amountMinor", event.amountMinor());

context.createProducer()
    .setDeliveryMode(DeliveryMode.PERSISTENT)
    .send(target, message);
context.commit();
~~~

In this example, both destinations must be provisioned and authorized; the code above is part of a method with a transacted context and must handle rollback on send errors. **Never take an arbitrary broker destination name from an HTTP request and dynamically create queues** without an allowlist and quota.

If a router **consumes from an input queue and sends to an output queue**, avoid "ACK input first → send output later", because a crash between the two steps loses work. When both input and output share the same broker and session, use a JMS transaction for receive/send/commit; when a DB or another broker is involved, consider outbox, retries, and idempotency.

## 11. When filters and selectors create backlogs or dropped paths

### 11.1. Selector-unmatched messages stay in the queue

Suppose all billing workers use only the selector `channel='CARD'`. TRANSFER/WALLET messages accumulate **indefinitely** if no matching consumer exists and no TTL/DLQ handles them. Nobody automatically "forwards them to audit" on billing's behalf. Measure **ready count and oldest message age** on the billing queue to spot leftovers.

### 11.2. A wrong queue filter drops a group's copy

If the risk filter has the wrong type for `amountMinor` or omits a new event type, rejected messages **are not routed to the risk queue**. Fixing the filter **is not retroactive** for earlier messages; backfilling requires replaying from an original event source such as audit/outbox/event log, with duplicate controls.

### 11.3. Selectors and paging

When a queue holds millions of messages and a selector matches only 1%, the broker/client may have to scan large non-matching backlogs and hit paging limits. Consumers with very narrow selectors may read slowly or fail to make expected progress if matching messages sit deep in the backlog. For stable groups under heavy load, **filtering before queueing** saves I/O and reduces backlog compared to storing everything and filtering at the consumer.

### 11.4. No ordering guarantees across queues

Multicast keeps queues independent; billing ACKing E1 does not mean risk has ACKed E1. One consumer may outpace another group; retries/redeliveries and DLQs also differ. If business logic requires ordering per `orderId`, use sequence/version checks or message grouping on the relevant queue rather than relying on system-wide fan-out order.

## 12. Security and observability

**Queue filters are not access control.** A client authorized to consume from the audit queue can see events not intended for billing/risk. Enforce Artemis permissions by address/queue FQQN where needed:

~~~xml
<!-- Configuration fragment of <security-settings>; roles must exist first. -->
<security-setting match="lab.route.events">
    <permission type="send" roles="event-publisher"/>
</security-setting>
<security-setting match="lab.route.events::lab.route.billing.vn">
    <permission type="consume" roles="billing-reader"/>
</security-setting>
<security-setting match="lab.route.events::lab.route.risk.high">
    <permission type="consume" roles="risk-reader"/>
</security-setting>
<security-setting match="lab.route.events::lab.route.audit">
    <permission type="consume" roles="audit-reader"/>
</security-setting>
~~~

This is an illustrative configuration, not a complete production permission set: you still need wildcard rules, queue-creation/browse permissions, authentication, and management permissions. Do not confuse `send` permission on an address with `consume` permission on a specific queue via FQQN.

**Recommended metrics:**

- Publish count by `eventType` and address.
- Enqueue/dequeue, ready/delivering count, and oldest message age per queue.
- Count of messages rejected by schema/metadata validation.
- Selector coverage: message count per channel and backlog of unmatched groups.
- Redelivery/DLQ by consumer group, idempotency duplicate count by `(group,eventId)`.
- Paging/flow-control and producer commit latency.

Do not log sensitive payloads or passwords just for debugging. Maintain structured logs with `eventId`, `countryCode`, `eventType`, and `consumerGroup` where permitted, while avoiding high-cardinality labels in metrics.

## 13. Common issues

| Symptom | Cause | Remediation |
|---|---|---|
| E1 does not enter billing/risk | Forgot to set JMS properties; wrong routing type | Check property types; send to JMS Topic on multicast address |
| E3 enters billing | Queue filter not loaded, wrong FQQN, or reading wrong queue | Inspect actual filter in Artemis Console |
| E4 enters risk | Filter checked only amount, omitted `eventType` | Re-verify against truth table |
| CARD consumer sees only E1, E2/E5 remain in queue | Non-matching messages stay in queue | Run TRANSFER/WALLET workers or an unfiltered consumer |
| Billing and risk share one queue and do not both get E1 | Competing consumers, not fan-out | Use separate queues via multicast |
| Numeric selector fails to match | `amountMinor` is a String or missing | Use `setLongProperty` and verify runtime property type |
| Audit sees two E1s with different JMSMessageIDs | Extra divert or duplicate publish | Check routing paths and `eventId`; avoid unintended duplication |
| Updating queue filter yields no historical messages | Filter prevented messages from entering queue originally | Backfill from another source with idempotency |
| Queue grows despite zero consumer errors | Selector does not cover new message types | Monitor message age and define a fallback |
| Send succeeds but consumer receives nothing | No matching queue, missing permissions, overly narrow selector, expired message | Check routing, security, ready/delivering counts, and expiry |
| One group processes E1 twice | Redelivery after DB commit but before JMS ACK | Unique constraint / idempotency on `(group,eventId)` |
| Out-of-scope tenant data exposed via audit queue | Treated filter as security | Authorization per FQQN, payload transformation/redaction |

## 14. Self-assessment exercises

1. E6 has `PaymentCaptured, VN, CARD, amountMinor=9999999`. Which queues will E6 enter? **Billing and audit**, not risk.
2. E7 has a large amount in the JSON body but no `amountMinor` JMS property. Will the risk filter parse the JSON automatically? **No**.
3. Billing and risk use two selectors on the same queue. Is it guaranteed both will process E1? **No**, they are competing consumers.
4. After `billing-card` ACKs E1, the billing queue still holds E2/E5. Were the messages lost? **No**, they need an eligible consumer.
5. If both the original queue and a new audit address must receive `PaymentCaptured` via a divert, should `exclusive` be `true` or `false`? **False**.
6. If a message must go to **exactly one** of two branches (high/standard), what should you do? Use two **mutually exclusive** filters and handle missing properties or use an application router.
7. Why is `amountMinor >= 10000000` not portable if a STOMP sender only provides string headers? Because numeric properties may be converted to Strings.
8. When do you need a Java router instead of a queue filter? When routing depends on complex schemas, DB/API lookups, or payload transformations.
9. Why should the idempotency key be `(consumerGroup, eventId)`? Because E1 must be processed independently by billing and risk, while each group must avoid duplicate side effects on redelivery.
10. Does changing the billing filter to allow TH automatically bring back earlier excluded TH events? **No**, replay from the original store is required.

## 15. References and conclusion

- [Apache ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): multicast/anycast, FQQN, and timing of queue filters vs. consumer selectors.
- [Apache ActiveMQ Artemis — Filter Expressions](https://artemis.apache.org/components/artemis/documentation/latest/filter-expressions.html): SQL-92 subset, Core identifiers, property types, and extensions.
- [Apache ActiveMQ Artemis — Diverts](https://artemis.apache.org/components/artemis/documentation/latest/diverts.html): filtered diverts, exclusive/non-exclusive, forwarding addresses.
- [Apache ActiveMQ Artemis — Security](https://artemis.apache.org/components/artemis/documentation/latest/security.html): consume permissions per FQQN.
- [Apache ActiveMQ Artemis — Configuration Reload](https://artemis.apache.org/components/artemis/documentation/latest/config-reload.html): changes to deployed diverts are not necessarily hot-reloaded automatically.
- [Jakarta Messaging — Message Selectors](https://jakarta.ee/specifications/messaging/): selector expressions and JMS message properties.

**Conclusion:** Queue filters determine **which copies are stored in a queue**, consumer selectors decide **which consumer receives from an existing queue**, and filtered diverts move/copy messages **between addresses** conditionally; application routers fit logic beyond static filters. When multiple recipients are needed, separate queues properly, keep properties complete and accurately typed, verify `eventId → queue → consumer`, and protect the system with authorization, redelivery, and idempotency.
