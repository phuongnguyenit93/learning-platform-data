# Properties for Selectors, Routing, and Execution Tracing

> **Chapter:** Message Design  
> **Context:** Apache ActiveMQ Classic, Apache ActiveMQ Artemis, and Java applications using JMS/Jakarta Messaging.  
> **Goal:** Design cleanly typed properties to filter the right messages, configure routing to queues/subscriptions, correlate logs across producer–broker–consumer, and diagnose redeliveries without depending on the body.

## 1. End-to-end scenario: the `OrderPlaced` event

An order service publishes an `OrderPlaced` event to the `orders.events` topic. Billing wants only events with `schemaVersion >= 2` in region `VN` or `SG`; Analytics wants all events; workers need to trace events through retries or DLQs.

The message should divide data into two layers:

```text
JMS destination: Topic orders.events
  |
  +-- JMS headers:
  |     JMSMessageID, JMSTimestamp, JMSCorrelationID,
  |     JMSDestination, JMSDeliveryMode, JMSRedelivered, ...
  |
  +-- JMS properties:
  |     eventType      = "OrderPlaced"   (String)
  |     schemaVersion  = 2               (int)
  |     region         = "VN"            (String)
  |     tenantId       = "tenant-17"     (String)
  |     amountCents    = 159900L         (long)
  |     eventId        = "evt-0042"      (String)
  |     traceparent    = "00-...-...-01" (String)
  |
  +-- Body: JSON/Avro/Protobuf per business contract,
        containing orderId, items, currency, totals, ...
```

Specifically:

- **Destination** tells the producer which queue/topic to send to. Simply adding `region="VN"` **does not automatically route the message** to a VN-specific queue.
- **Properties** are typed metadata; brokers/JMS providers can evaluate selectors or queue filters before delivering messages.
- **JMS headers** carry standard protocol fields. Some headers are set by the client, while others are generated or updated by the provider/broker.
- **Body** holds the business content. **JMS selectors do not read JSON bodies**; filterable fields must be placed in appropriate properties.

Duplicating a few fields like `eventType` or `orderId` between body and properties is acceptable when justified by routing or observability, provided you define the **source of truth** and ensure the producer never writes conflicting values.

## 2. JMS header, custom property, or body content?

| Field | Where to put it? | Who creates/manages it? | What is it used for? |
|---|---|---|---|
| `JMSMessageID` | JMS header | Provider after send | Provider-assigned message ID for diagnostics |
| `JMSTimestamp` | JMS header | Provider per timestamp policy | JMS send time; not business occurrence time |
| `JMSCorrelationID` | JMS header | Settable by application | Linking request/reply or messages in a workflow |
| `JMSReplyTo` | JMS header | Set by application when needed | Destination for request/reply responses |
| `JMSPriority`, `JMSDeliveryMode` | JMS header | Producer/provider | Delivery policies; never replaces business contracts |
| `JMSRedelivered` | JMS header | Provider | Hint that the message may be redelivered |
| `JMSXDeliveryCount` | JMSX property | Set by provider on receive, per capability/version | Delivery attempt count for logging and retry diagnostics |
| `JMSXGroupID` | JMSX property | Producer | Groups messages for broker message-grouping mechanisms |
| `eventType`, `schemaVersion` | Custom JMS properties | Producer per message contract | Selectors, compatibility, routers/filters |
| `region`, `tenantId` | Custom JMS properties | Producer per contract | Segment filtering; **never replaces authorization** |
| `eventId` | Custom property, optionally mirrored in body | Event-emitting system | Idempotency, auditing, reconciliation across redrives |
| `traceparent`, `tracestate` | Custom properties | Tracing instrumentation/producer | Propagating distributed tracing across async boundaries |
| `orderId`, `items`, `customer` | Body | Business domain | Processing data; copy to property only if truly needed for selector/grouping |

**Two easily confused IDs:**

- `JMSMessageID` diagnoses a **JMS send**. When a message is bridged, republished, or redriven, the new message can get a different `JMSMessageID`.
- `eventId` is a **business ID stable across retries and republishes**, assigned by the application when first creating the event; suited as a deduplication key.

`JMSCorrelationID` links request flows or workflows. It is **not automatically an idempotency key**, nor is it automatically an OpenTelemetry trace ID.

### 2.1. Who may set which field?

Some JMS headers expose setters on `Message`, yet the provider overwrites them at send time. Never set `JMSMessageID` manually as an event ID; use `setStringProperty("eventId", ...)`. Application-set headers with standard roles are `JMSCorrelationID`, `JMSReplyTo`, and `JMSType` (if used by the contract). `JMSRedelivered` and `JMSXDeliveryCount` are observed on the consumer side, not faked by producers to drive retries.

In JMS 1.1, `JMSX` is a special property group, not a free-form application namespace. Only use JMS/provider-defined properties (such as `JMSXGroupID`) strictly according to their semantics.

## 3. Property naming and data-type rules

### 3.1. Supported value types in JMS

Custom JMS properties support Java primitive equivalents and strings:

| Java setter | JMS property type | Design example |
|---|---|---|
| `setStringProperty` | `String` | `eventType="OrderPlaced"`, `region="VN"` |
| `setIntProperty` | `int` | `schemaVersion=2` |
| `setLongProperty` | `long` | `amountCents=159900L`, `occurredAtEpochMs` |
| `setBooleanProperty` | `boolean` | `requiresReview=true` |
| `setByteProperty`, `setShortProperty` | `byte`, `short` | Small flags/values if contract calls for them |
| `setFloatProperty`, `setDoubleProperty` | `float`, `double` | Measurements; avoid floating-point for money |

JMS properties are not for arbitrary objects, JSON arrays, or `Map`s. For money, use **integer minor units** (e.g., cents), or represent exact currency in the body via an appropriate schema. Avoid `double` for monetary comparisons whenever possible.

### 3.2. Property names must be valid in selectors

Property names follow JMS identifier rules, typically Java identifier syntax. Use names like `eventType`, `schemaVersion`, `tenantId`, `traceparent`, or `trace_id`.

Avoid names like `x-trace-id` or `order.id` if selector compatibility is needed: `-` and `.` have syntactic meaning or are not standard identifiers. Avoid **selector keywords** (`AND`, `OR`, `NULL`, `TRUE`, `FALSE`, `LIKE`, `IN`, `BETWEEN`, etc.) and standard/reserved namespaces such as `JMS...` for custom keys.

Names are **case-sensitive**: `eventType` and `EventType` differ. Define shared constants/schemas instead of letting each service invent names ad hoc.

### 3.3. Property type is part of the contract

```java
message.setIntProperty("schemaVersion", 2);
message.setLongProperty("amountCents", 159_900L);
message.setStringProperty("region", "VN");
```

Selector:

```sql
schemaVersion >= 2 AND amountCents >= 100000 AND region = 'VN'
```

Never send `schemaVersion="2"` as a string if consumers/routers expect a number. Changing from numeric to string can make selectors stop matching, even though logs print the same characters `2`. For enum fields like `eventType`, publish valid values, casing rules, and unknown-value handling policy.

**Recommended event conventions:**

| Key | Type | Required? | Constraints |
|---|---|---|---|
| `eventType` | String | Yes | Value from allowlist: `OrderPlaced`, `OrderCancelled`... |
| `schemaVersion` | int | Yes | Positive integer; body schema version |
| `eventId` | String | Yes | Unique within event domain; preserved across retry/replay |
| `region` | String | If regional routing is used | Stable enum: `VN`, `SG`... |
| `tenantId` | String | If multi-tenant | Canonical ID; avoid personal data |
| `amountCents` | long | If rules filter by amount | Cents unit, with currency in body/contract |
| `traceparent` | String | When tracing enabled | Valid W3C Trace Context; never fabricate trace IDs |
| `occurredAtEpochMs` | long | If event time needed | UTC milliseconds when business event occurred |

Do not stuff excessive properties onto every message: each property adds wire/storage overhead and selector evaluation cost. Add a property only when a **specific consumer, broker filter, metric, or audit need** requires it.

## 4. JMS selectors: filtering on metadata, never reading the body

A JMS selector is a boolean expression using a subset of SQL-92 syntax, evaluated against selector-accessible headers and properties.

Example:

```sql
eventType = 'OrderPlaced'
  AND schemaVersion >= 2
  AND region IN ('VN', 'SG')
```

**Meaning:** a consumer/subscription receives only messages for which the selector evaluates to `TRUE`. It does not move messages to another destination and does not modify the body.

### 4.1. Common selector operators and expressions

| Selector pattern | Function |
|---|---|
| `eventType = 'OrderPlaced'` | Case-sensitive string comparison |
| `schemaVersion >= 2` | Numeric comparison |
| `amountCents BETWEEN 100000 AND 500000` | Inclusive numeric range |
| `region IN ('VN', 'SG')` | Set membership |
| `eventType LIKE 'Order%'` | `LIKE` pattern; `%` matches any sequence |
| `requiresReview = TRUE` | Boolean comparison |
| `region IS NULL` | Property absent or NULL per semantics |
| `NOT (region = 'VN')` | Logical negation, still subject to `UNKNOWN` rules |
| `JMSType = 'OrderPlaced'` | Can inspect standard JMS header if set by contract |
| `JMSPriority >= 5` | Example header filter; never use as business priority in place of `eventType` |

Selectors use single quotes for strings: `region = 'VN'`. Double quotes generally do not substitute for SQL string literals. Watch escaping when embedding selectors in Java strings or XML.

**JMS selectors do not inspect `orderId` inside a JSON body**:

```json
{
  "orderId": "ORD-42",
  "region": "VN"
}
```

If the producer puts `"region":"VN"` only inside JSON without calling `setStringProperty("region","VN")`, the selector `region = 'VN'` will not open the JSON to read it.

### 4.2. Three-valued logic: TRUE, FALSE, UNKNOWN

Selectors follow three-valued logic with **UNKNOWN** when a property is absent or an expression cannot be determined. Only `TRUE` matches.

Suppose the selector is:

```sql
eventType = 'OrderPlaced' AND region = 'VN'
```

| eventType | region | Result |
|---|---|---|
| `OrderPlaced` | `VN` | TRUE → delivered |
| `OrderCancelled` | `VN` | FALSE → not delivered |
| `OrderPlaced` | `SG` | FALSE → not delivered |
| `OrderPlaced` | **property missing** | UNKNOWN → not delivered |
| **property missing** | `VN` | UNKNOWN → not delivered |

Combining `UNKNOWN` with `FALSE`/`TRUE` follows three-valued truth tables; never assume `NOT (region = 'VN')` matches a message missing `region`. To match missing `region` too, write explicitly:

```sql
region IS NULL OR region <> 'VN'
```

Even better, define **required** properties on producers and validate schemas before publishing, avoiding reliance on missing properties for business routing.

### 4.3. Data types are not coerced to match app intent

Given:

```java
message.setStringProperty("amountCents", "150000");
```

The numeric selector:

```sql
amountCents >= 100000
```

cannot be relied on to match: the property is `String`, whereas the literal is numeric. **Do not treat client-side `getStringProperty()` conversions as a guarantee that the broker will coerce types inside selectors.** Use matching typed setters and write tests against your target provider/version.

### 4.4. Selectors are immutable for a live consumer/subscription

A selector is passed when creating the consumer/subscription:

```java
MessageConsumer consumer = session.createConsumer(
        queue,
        "eventType = 'OrderPlaced' AND region = 'VN'"
);
```

To change a selector, you generally must close and recreate the consumer or manage durable subscription lifecycle per provider rules. On durable topic subscriptions, changing selectors can affect identity or retained backlogs. Never update a rule in app config assuming existing broker queues automatically switch filters.

### 4.5. Selectors are not a security boundary

`tenantId = 'tenant-17'` is purely a **message filter**, not proof a user is authorized for that tenant. Any client with broad consume permissions can pass a different selector or omit one altogether. To isolate tenant data, enforce **authentication, authorization, and destination partitioning** at the broker and/or application layer rather than trusting client-supplied selectors.

## 5. Routing in Classic vs. Artemis: where do properties take effect?

Distinguishing **choosing a destination** from **filtering within a destination** is essential.

```mermaid
flowchart LR
  P["Producer sends to orders.events<br/>properties: region, eventType"] --> A["Target Topic/Address"]
  A --> B["Billing Subscription<br/>eventType and region selector"]
  A --> C["Analytics Subscription<br/>no selector"]
  B --> D["Billing receives matching messages"]
  C --> E["Analytics receives all matching events"]
  B -.-> F["Non-matching messages excluded from<br/>Billing subscription stream"]
```

### 5.1. ActiveMQ Classic: destination first, selector second

In Classic:

- Producers pick a `Queue` or `Topic` (or preconfigured routing/virtual destinations).
- Consumers attach selectors to receive a subset of messages on that queue/topic.
- On a **queue**, multiple consumers with different selectors share the **same queue backlog**. Messages skipped by consumer A may match consumer B; if nobody matches, messages stay queued.
- On a **topic**, each subscription has its own stream; selectors choose which events enter that subscription. Durable subscriptions must be registered before going offline so the broker retains their backlog.

**Do not confuse:** two consumers on one queue using selectors by `region` does not cause Classic to automatically create `queue.VN` and `queue.SG`. If you need separate queues with independent backlogs, design explicit destinations, virtual destinations, or a message router.

Features such as **Virtual Topics**, broker plugins, or Camel can use properties in complex routing rules; document those configurations explicitly rather than inferring them from standard JMS APIs.

### 5.2. Artemis: address routing then queue filters / consumer selectors

Artemis distinguishes:

- **Address** and routing type `ANYCAST` or `MULTICAST`.
- **Queues bound to an address**, which may carry a broker-configured **filter**.
- **JMS consumer selectors**, applied per consumer/subscription per the JMS contract.

For instance, publishing `OrderPlaced` to **JMS Topic `orders.events`** on Artemis: address `orders.events` uses `MULTICAST`, Billing's queue has filter `region = 'VN'`, and Analytics's queue has no filter. Billing only enqueues matching messages; Analytics receives a copy of every event sent to the address.

**Never equate an Artemis queue filter with a consumer selector:**

| Characteristic | Artemis queue filter | JMS consumer selector |
|---|---|---|
| Where declared | Queue/broker configuration or management | When creating JMS consumer/subscription |
| When evaluated | Typically during routing/enqueue into the queue | When selecting messages for the consumer/subscription |
| Non-matching messages | Not added to that filtered queue | On a shared queue, remain in the queue for other consumers |
| Changing condition | Requires managing queue config/lifecycle | Recreating consumer; durable subscriptions have identity constraints |
| Scope | Affects every consumer reading that queue | Scoped to specific consumer/subscription |

Never configure both a **JMS-managed durable subscription** and a **broker-managed multicast queue** for the same purpose without inspecting actual queues. Both mechanisms can produce **two independent copies**, increasing storage and causing duplicate processing.

## 6. Artemis `broker.xml` example: property-based fan-out

Requirements:

- Billing queue receives only `OrderPlaced` schema v2+ in region `VN` or `SG`.
- Analytics queue receives all events published to the topic.
- Multiple Billing instances read from **one queue** to share load.

Define two queues under a multicast address:

```xml
<!-- Snippet inside <addresses> of Artemis broker.xml -->
<addresses>
  <address name="orders.events">
    <multicast>
      <queue name="billing.orders.v2" durable="true">
        <filter string="eventType = 'OrderPlaced' AND
                        schemaVersion &gt;= 2 AND
                        region IN ('VN', 'SG')"/>
      </queue>

      <queue name="analytics.orders.all" durable="true"/>
    </multicast>
  </address>
</addresses>
```

**Implementation notes:**

1. These are **broker-managed multicast queues**, not queues auto-created by `Session.createDurableSubscriber`. A JMS client reading this exact queue can use Artemis's **FQQN**.
2. `filter` inspects the corresponding **message properties**: `eventType` (String), `schemaVersion` (int), and `region` (String).
3. Messages failing the filter **never enter the Billing queue**, though they still enter Analytics.
4. `&gt;=` escapes `>` inside an XML attribute; the broker parses the expression as `>=`.
5. A durable queue (`durable="true"`) does not force messages to be persistent. Producers must still set delivery modes, transactions, and persistence per contract.
6. `orders.events` must actually be published as a **JMS Topic**/MULTICAST. If a producer creates a JMS Queue with the same name or uses another protocol, verify routing types.

An Artemis JMS consumer opens the pre-configured queue using its **Fully Qualified Queue Name**:

```java
Queue billingQueue =
    session.createQueue("orders.events::billing.orders.v2");
MessageConsumer billingConsumer =
    session.createConsumer(billingQueue);
```

Two Billing instances using the same FQQN with separate Sessions/consumers compete for messages on that **single** Billing queue. Analytics uses `orders.events::analytics.orders.all`.

**No automatic property-based routing exists without a configured queue filter.** Sending `region="VN"` does not create `billing.orders.v2` or rewrite destination names on its own.

### 6.1. Testing property mapping

| Message | `eventType` | `schemaVersion` | `region` | Billing Queue | Analytics Queue |
|---|---|---:|---|---|---|
| M1 | OrderPlaced | 2 | VN | Yes | Yes |
| M2 | OrderPlaced | 3 | SG | Yes | Yes |
| M3 | OrderPlaced | 1 | VN | No | Yes |
| M4 | OrderCancelled | 2 | VN | No | Yes |
| M5 | OrderPlaced | 2 | US | No | Yes |
| M6 | OrderPlaced | 2 | *missing property* | No (UNKNOWN) | Yes |

With no consumers running, expected pending counts are **Billing: 2** and **Analytics: 6** after publishing all six messages into a clean environment with no TTL or errors. Once consumers start, pending counts drop; cross-check enqueue/ack counters rather than relying solely on pending depth.

### 6.2. When JMS durable subscriptions auto-create queues

If using **JMS-managed durable subscriptions** instead of manually declared queues:

```java
connection.setClientID("billing-service");
Topic orders = session.createTopic("orders.events");

MessageConsumer subscription = session.createDurableSubscriber(
    orders,
    "billing-orders-v2",
    "eventType = 'OrderPlaced' AND schemaVersion >= 2 " +
    "AND region IN ('VN', 'SG')",
    false // noLocal
);
```

Here the JMS provider creates and manages the subscription queue by identity and selector. **Do not simultaneously configure a `billing.orders.v2` queue for the same goal unless you intentionally want two separate queues.** The provider-generated durable queue name can differ from the XML example; inspect broker management to confirm.

## 7. Java JMS: producer setting typed properties and trace identifiers

Examples use **JMS 1.1-style `javax.jms`** applicable to ActiveMQ Classic or corresponding Artemis clients. `ConnectionFactory` is supplied/injected by the application; dependencies and endpoints depend on your provider. For Jakarta Messaging 3.x, switch imports and client artifacts to `jakarta.jms`.

### 7.1. Producer publishing a persistent event

```java
import javax.jms.Connection;
import javax.jms.ConnectionFactory;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.MessageProducer;
import javax.jms.Session;
import javax.jms.TextMessage;
import javax.jms.Topic;

public final class OrderEventPublisher {
    public static void publish(
            ConnectionFactory factory,
            String eventId,          // preserved across retry/outbox relay
            String workflowId,       // workflow correlation ID
            String tenantId,
            String region,
            long amountCents,
            String traceparent,
            String jsonBody) throws JMSException {

        Connection connection = factory.createConnection();
        try {
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Topic topic = session.createTopic("orders.events");
                MessageProducer producer = session.createProducer(topic);
                try {
                    producer.setDeliveryMode(DeliveryMode.PERSISTENT);

                    TextMessage m = session.createTextMessage(jsonBody);
                    m.setStringProperty("eventType", "OrderPlaced");
                    m.setIntProperty("schemaVersion", 2);
                    m.setStringProperty("eventId", eventId);
                    m.setStringProperty("tenantId", tenantId);
                    m.setStringProperty("region", region);
                    m.setLongProperty("amountCents", amountCents);
                    m.setLongProperty(
                            "occurredAtEpochMs", System.currentTimeMillis());

                    if (traceparent != null && !traceparent.isEmpty()) {
                        // In real apps: validate per W3C Trace Context.
                        m.setStringProperty("traceparent", traceparent);
                    }
                    if (workflowId != null && !workflowId.isEmpty()) {
                        m.setJMSCorrelationID(workflowId);
                    }

                    try {
                        producer.send(m);    // destination is a JMS Topic
                        session.commit();   // commit JMS transaction
                        System.out.println("sent JMSMessageID="
                                + m.getJMSMessageID()
                                + ", eventId=" + eventId);
                    } catch (JMSException | RuntimeException e) {
                        try {
                            session.rollback();
                        } catch (JMSException rollbackError) {
                            e.addSuppressed(rollbackError);
                        }
                        throw e;
                    }
                } finally {
                    producer.close();
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }
}
```

In production code:

- `eventId` is generated **once when creating the event/outbox record**, then preserved by the relay across retries. Never generate a fresh UUID before each republish of the same event.
- `occurredAtEpochMs` should reflect **business event occurrence time** (publish time is shown here for illustration); if an outbox relay publishes later, use the timestamp persisted in the outbox.
- `traceparent` must be **injected by the tracing library** for the publish operation; never fabricate strings or copy span IDs casually.
- `tenantId`, `region`, and `eventType` are validated against allowlists/contracts before send.
- `JMSCorrelationID` may carry a workflow ID; if request/reply uses another convention, document it in the contract.
- `session.commit()` commits the JMS transaction per provider/config; it does not prove consumers have processed the event.

### 7.2. Printing metadata on the consumer and checking properties

```java
import javax.jms.JMSException;
import javax.jms.Message;

public final class MessageAudit {
    public static void logReceived(Message m) throws JMSException {
        String eventId = m.getStringProperty("eventId");
        String eventType = m.getStringProperty("eventType");
        int schemaVersion = m.getIntProperty("schemaVersion");
        String region = m.getStringProperty("region");

        int deliveryCount = m.propertyExists("JMSXDeliveryCount")
                ? m.getIntProperty("JMSXDeliveryCount") : -1;

        String traceparent = m.propertyExists("traceparent")
                ? m.getStringProperty("traceparent") : null;

        System.out.printf(
                "eventId=%s type=%s version=%d region=%s "
                        + "jmsMessageId=%s correlationId=%s "
                        + "redelivered=%s deliveryCount=%d traceparent=%s%n",
                eventId,
                eventType,
                schemaVersion,
                region,
                m.getJMSMessageID(),
                m.getJMSCorrelationID(),
                m.getJMSRedelivered(),
                deliveryCount,
                traceparent);
    }
}
```

This snippet illustrates reading metadata; in production, log only **permitted fields**, apply length caps/sampling, and never leak trace baggage, PII, or secrets. Better yet, push extracted `eventId`, `workflowId`, and `traceId` into structured logging context rather than free-form `printf` lines.

**Never rely solely on `JMSXDeliveryCount` to track business execution count.** Its value reflects provider/redelivery/bridge behavior, not actual business side effects. Use DB idempotency/audit tables to determine which events actually executed.

## 8. Consumer selectors: queue and durable topic examples

### 8.1. Queue consumer with selector

```java
Session session = connection.createSession(
        true, Session.SESSION_TRANSACTED);

Queue queue = session.createQueue("orders.process");

MessageConsumer vnConsumer = session.createConsumer(
        queue,
        "eventType = 'ProcessOrder' AND region = 'VN'"
);
```

If the queue holds messages for regions VN and SG, `vnConsumer` is only eligible to receive VN messages. **SG messages are not deleted for failing to match** and remain queued for another consumer. If no consumer matches, the queue accumulates unmatched messages, causing backlog/flow-control pressure. For large tenant/region counts, prefer separate destinations over one queue full of unmatched messages.

### 8.2. Durable topic subscriber with selector

```java
Connection connection = factory.createConnection();
try {
    connection.setClientID("billing-service");

    Session session = connection.createSession(
            true, Session.SESSION_TRANSACTED);
    try {
        Topic topic = session.createTopic("orders.events");
        MessageConsumer consumer = session.createDurableSubscriber(
                topic,
                "billing-orders-v2",
                "eventType = 'OrderPlaced' AND schemaVersion >= 2 " +
                "AND region IN ('VN','SG')",
                false
        );
        try {
            connection.start();

            Message m = consumer.receive(5_000L);
            if (m != null) {
                try {
                    MessageAudit.logReceived(m);
                    // Production: write idempotent DB record by eventId
                    // BEFORE committing JMS.
                    session.commit();
                } catch (JMSException | RuntimeException e) {
                    session.rollback();
                    throw e;
                }
            }
        } finally {
            consumer.close();
        }
    } finally {
        session.close();
    }
} finally {
    connection.close();
}
```

Create the durable subscription **before** the publisher emits messages Billing must receive while offline. A topic without an active or durable subscription does not retain history for subscribers created later. Changing `clientID`, subscription name, or selector requires planning for subscription lifecycle and backlogs; a new name can create a fresh queue instead of draining the old backlog.

When using JMS 2.0/Jakarta shared subscriptions to scale across instances, **each instance has its own Session/consumer** sharing one subscription identity; never share a single `MessageConsumer` object across multiple threads.

## 9. Tracing and correlation across producer → broker → consumer

Distinguish at least **four identifier levels**:

| Identifier | Scope | Recommended field | Preserve across retry/redrive? |
|---|---|---|---|
| Business entity ID | One order or invoice | `orderId` in body (property only if grouping/filtering) | Yes, per business domain |
| Business event ID | One logical state change/event | `eventId` in property/body | **Yes**, used for deduplication |
| Workflow/correlation ID | A sequence of operations or request/reply | `JMSCorrelationID` or contracted property | Usually yes, per workflow |
| Distributed trace context | A causal chain of spans | `traceparent`/`tracestate` | Extract and start child/link spans per tracing rules; **never rigidly reuse one span ID** |
| Broker message ID | One message sent by JMS provider | `JMSMessageID` | Do not assume; republishing can assign a new ID |

### 9.1. Lifecycle example for DLQ investigation

```mermaid
sequenceDiagram
    participant O as Order Service
    participant B as Artemis/Classic broker
    participant C as Billing Consumer
    participant D as Billing DB
    O->>B: send(eventId=evt-42, correlationId=wf-19, traceparent=...)
    B->>C: deliver JMSMessageID=ID:abc, deliveryCount=1
    C->>D: processOnce(evt-42)
    D-->>C: timeout / unknown outcome
    C->>B: rollback
    B->>C: redeliver eventId=evt-42, deliveryCount increases
    C->>D: processOnce(evt-42) idempotently
    D-->>C: already applied / commit
    C->>B: JMS commit/ack
```

**Log query keys:**

```text
eventId:       evt-42
correlationId: wf-19
traceId:       extracted from W3C traceparent
jmsMessageId:  ID:abc
destination:   orders.events -> Billing queue
consumer:      billing-instance-3
deliveryCount: 2
outcome:       DB_ALREADY_APPLIED / JMS_COMMITTED
```

When a message enters a DLQ or is redriven by a new producer, `JMSMessageID` can change while `eventId` should stay the same. Record the original source (`originalDestination` or broker-supplied metadata) and link it to the redrive attempt; **broker-origin property names differ between Classic and Artemis**, so never assume both brokers emit identical DLQ properties.

### 9.2. W3C Trace Context propagation

A valid `traceparent` string looks like:

```text
00-0123456789abcdef0123456789abcdef-0123456789abcdef-01
^^  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^ ^^^^^^^^^^^^^^^^ ^^
ver trace-id                         parent-id        flags
```

In an OpenTelemetry-instrumented system:

1. Producer holds an active span; instrumentation **injects** trace context into JMS properties on send.
2. Consumer **extracts** context from the message before processing.
3. Consumer creates its own span matching messaging semantics: parent-child or span link per tracing conventions and processing pattern.
4. Consumer logs attach `traceId`/`spanId` from the current span alongside `eventId` and `JMSMessageID`.
5. On retry, the message carries the same extracted context while each processing attempt gets a **new span**, keeping individual attempts visible rather than overwriting trace history.

`traceparent` serves **tracing**, not message deduplication or security tokens. `tracestate` can carry vendor tracing data; constrain untrusted input and never embed credentials in metadata.

### 9.3. When to use `JMSCorrelationID` in request/reply

In JMS request/reply, the producer can set an application correlation ID; the responder echoes it back so the requester matches replies to requests. Some integrations use the request's `JMSMessageID` as the correlation ID; **these are two different conventions**, and both ends must agree.

```java
request.setJMSCorrelationID("wf-19");
request.setJMSReplyTo(replyQueue);

// Responder:
String correlationId = received.getJMSCorrelationID();
TextMessage reply = session.createTextMessage("OK");
reply.setJMSCorrelationID(correlationId);
producer.send(received.getJMSReplyTo(), reply);
```

If replies correlate via the request's `JMSMessageID`, read that header **after the message is actually sent** rather than fabricating an ID before send. On shared reply queues, requesters can use `JMSCorrelationID = 'wf-19'`, while guarding against building selectors from untrusted input.

## 10. How properties interact with retries, DLQs, and transactions

Good property design aids failure diagnosis, but does not replace delivery guarantees.

### 10.1. Redelivery and business execution attempts

- `JMSRedelivered` indicates the message may have been delivered previously.
- `JMSXDeliveryCount` reports JMS/provider delivery attempts.
- `eventId` lets the consumer check in the database whether the event already ran.
- `JMSCorrelationID`/`traceparent` group logs and traces across the workflow.

With `SESSION_TRANSACTED`, rolling back lets the broker redeliver per policy and eventually route to a DLQ. If the consumer commits to the DB and crashes before JMS commit, the event can be redelivered. **Record processed event IDs inside the same DB transaction as business side effects**, never merely in an in-memory JVM `Set<String>`.

### 10.2. Properties are filter metadata, not secret storage

Properties travel through the broker and appear in consoles, JMX, logs, DLQs, trace exporters, and support tools. Avoid putting:

- `accessToken`, passwords, full payment card numbers, or sensitive personal content.
- Raw SQL/selector fragments supplied by end users.
- Personally identifiable data in properties unless strictly required.
- Oversized trace baggage or unbounded numbers of custom properties.

Use TLS/ACLs between clients and brokers, destination/tenant-scoped consume permissions, and log-masking policies. **A selector on `tenantId` provides zero security isolation.**

### 10.3. Redriving from a DLQ: keep business IDs, manage transport IDs

When redriving:

1. Inspect the original DLQ message; extract `eventId`, `eventType`, `schemaVersion`, and origin metadata.
2. Verify the root cause of the poison message has been fixed (schema, business rule, dependency, or permissions).
3. Republish to the approved target with the **same `eventId`**, optionally adding redrive audit metadata.
4. Do not expect `JMSMessageID`, `JMSTimestamp`, or provider-generated headers to stay unchanged.
5. Track processing results by `eventId` and record the attempt/original-message mapping for auditability.
6. Handle `JMSCorrelationID` and trace context carefully; start a fresh span for the redrive operation rather than corrupting causal links.

Without `eventId` in properties/body, consumers cannot tell a redriven old event from a new one, risking duplicate side effects.

## 11. Performance and property schema governance

### 11.1. Filter at the broker only when it yields real value

Benefits of selectors: consumers avoid deserializing/processing irrelevant messages, and with multicast queue filters, unmatched messages are not stored in that queue at all.

Costs: the broker parses/evaluates metadata per message and maintains selector/subscription state, which can degrade under complex rules or excessive subscriptions/queues. With hundreds of tenants and rapidly changing rules, a single topic with dozens of selectors is rarely the most efficient choice.

**Evaluating options:**

| Requirement | Commonly appropriate approach |
|---|---|
| 2–5 subscriber groups with stable filters | Topic + durable subscriptions with selectors, or multicast queue filters |
| One worker pool performing a single task type | Queue + competing consumers, minimal selectors |
| Strong multi-tenant security isolation | Separate destinations/namespaces/ACLs by architecture, not selectors |
| Rules depending on deep JSON fields | Dedicated router app, or promote required fields to properties |
| Frequently changing filters needing historical replay | Event store/commit log or supplementary storage; JMS topics do not replay history by default |
| Per-`orderId` ordering within groups | Verified message grouping/partitioning, not selectors alone |

### 11.2. Versioning properties and selectors

Suppose v1 has `eventType="OrderPlaced"` with no `schemaVersion`. A new consumer uses:

```sql
eventType = 'OrderPlaced' AND schemaVersion >= 2
```

v1 messages fail to match because missing `schemaVersion` evaluates to `UNKNOWN`. This may be **intentional** to process only v2; if the consumer must also read v1 for migration, write a compatible rule:

```sql
eventType = 'OrderPlaced' AND
(schemaVersion IS NULL OR schemaVersion >= 2)
```

Not every rule should accept v1: if body schemas are incompatible, consuming and misprocessing old messages is worse than skipping them. Document clearly:

- Which properties are **required** starting from which version?
- Are legacy defaults valid?
- Will a new selector orphan an older durable backlog?
- What happens if producers upgrade before consumers or vice versa?
- Should a parallel v2 subscription be created while draining v1?

Changing property names or types in multi-consumer environments is an **application protocol change**, requiring contract tests and a rollout plan.

### 11.3. Over-filtering on a queue can leave an orphaned backlog

If a queue receives VN, SG, and US messages while every consumer uses `region='VN'`, SG and US messages remain stuck in the queue, consuming storage/memory. On a point-to-point queue, a selector does not route unmatched messages to another queue.

Configure dashboards alerting on rising queue pending depth, consumer count, and message age, and monitor for regions with no matching consumers. For multicast fan-out, explicit queue filters are usually cleaner when each group needs an isolated backlog and defined message subset.

## 12. Concrete verification scenarios

### Lab A — Data types and three-valued logic

Prepare a clean test queue and create a consumer with:

```sql
eventType = 'OrderPlaced' AND
schemaVersion >= 2 AND
region IN ('VN', 'SG')
```

Send the 6 messages from Section 6.1: including missing `region`, a different `eventType`, and an older version. Then send an extra message with `schemaVersion` set as String `"2"`.

**Check:** only truly matching messages are delivered to the selector consumer. String `"2"` does not match numeric `2`. Attach a selector-free consumer afterward to prove non-matching messages still sit in the queue.

### Lab B — Artemis multicast queue filters

Configure `orders.events` with the two multicast queues from Section 6 while consumers are stopped. Send M1–M6 per the table.

**Acceptance criteria:** Billing queue enqueues 2 messages, Analytics queue enqueues 6 messages. Inspect per-queue counts and `MULTICAST` routing type rather than checking only the address-level aggregate count.

### Lab C — Comparing queue filter vs. consumer selector

1. On the broker-filtered Billing queue, send M5 `region='US'`. Confirm M5 **is not enqueued** into Billing.
2. On a shared work queue containing M5, attach a consumer with `region='VN'`. Confirm that consumer skips M5 while the message stays pending.
3. Attach another consumer without a selector to consume M5.

**Acceptance criteria:** able to explain where each filter runs and how backlog behavior differs.

### Lab D — Trace ID, event ID, and JMSMessageID across retries

1. Publish an event with `eventId='evt-42'`, `JMSCorrelationID='wf-19'`, and a valid `traceparent`.
2. Consumer logs upon receipt: `eventId`, `JMSMessageID`, `JMSRedelivered`, `JMSXDeliveryCount` (if supported), correlation ID, and trace.
3. Intentionally roll back once, then commit on the next delivery.
4. Correlate the same `eventId` across attempts; check redelivery flag/counter and verify only one processed DB row exists.
5. In a dedicated test, redrive the message via a new producer and observe `JMSMessageID` can change.

**Acceptance criteria:** business side effects are not duplicated; logs link all attempts by `eventId`/correlation even when transport message IDs change.

### Lab E — Selectors are not authorization

On a test broker, give an authenticated consumer broad queue permission; run it with `tenantId='tenant-17'` and then `tenantId='tenant-18'`.

**Acceptance criteria:** observe that selectors are client-supplied parameters; if broker consume permissions do not isolate tenants, selectors provide zero security. Design proper ACLs/destinations before multi-tenant rollout.

### Lab F — Property changes during schema upgrades

Have a v1 producer omitting `schemaVersion` and a v2 producer setting `schemaVersion=2` both send to a test topic.

- Durable subscription S1: `eventType='OrderPlaced'`.
- Durable subscription S2: `eventType='OrderPlaced' AND schemaVersion >= 2`.
- Durable subscription S3: `eventType='OrderPlaced' AND (schemaVersion IS NULL OR schemaVersion >= 2)`.

**Acceptance criteria:** verify S1 and S3 receive both v1/v2 under matching conditions while S2 receives only v2, and consumers actually handle the respective body versions. Create subscriptions **before** publishing to test offline retention.

### Experiment result template

| Test case | Destination / Routing | Selector or filter | Actual property | Enqueued/received count | Notes |
|---|---|---|---|---|---|
| A: numeric property | Queue, consumer selector | `schemaVersion >= 2` | `int=2` | | |
| A: wrong type | Queue, consumer selector | `schemaVersion >= 2` | `String="2"` | | |
| B: queue filter | Topic/MULTICAST | Billing: `region IN (...)` | `region='US'` | | |
| C: consumer selector | Queue/ANYCAST | `region='VN'` | `region='US'` | | |
| D: redelivery | Queue/topic subscription | None | `eventId='evt-42'` | | |
| F: legacy schema | Topic/MULTICAST | `schemaVersion IS NULL OR ...` | Missing property | | |

## 13. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Putting `region` in JSON body without setting a JMS property | Selector evaluates to `UNKNOWN`/never matches | Copy to typed property at producer per contract |
| Sending `schemaVersion` sometimes as int, sometimes as String | Inconsistent routing/selectors | Enforce schema validation; standardize on `setIntProperty` |
| Using `JMSMessageID` as an idempotency key across republishes | Logical event runs twice after redrive | Use a stable `eventId` |
| Relying solely on `JMSXDeliveryCount` to count business executions | Confuses delivery attempts with DB commits | Track audit/idempotency in the DB |
| Using a `tenantId` selector as access control | Any client can alter its selector | Enforce destination/role authorization and business checks |
| Changing a durable subscription's selector without backlog planning | Drops backlog, creates new queue, or orphans subscriptions | Plan rollouts, inventory queues, drain/reconcile |
| Placing mismatched consumer selectors on one shared queue | Unmatched messages pile up | Design explicit queue filtering/routing and monitor backlog |
| Putting secrets into `traceparent`/custom properties | Leaks via DLQ, console, and logs | Stick to W3C format + data minimization |
| Setting `JMSMessageID` or `JMSXDeliveryCount` manually | Breaks transport semantics | Let the provider manage them; use app properties |
| Using `traceId` as `eventId` | One trace can span multiple events; hard to deduplicate retries | Separate trace context from business event identity |
| Building dynamic selectors from unescaped user input | Syntax errors or unintended data access | Use static/allowlisted selectors, validation, and ACLs |
| Adding unnecessary per-message properties | Increases wire/store size and filter cost | Keep a minimal, purposeful metadata set |

## 14. Message contract sign-off checklist

- [ ] Every property has a clear **name, type, meaning, required/optional status, and enum/range**.
- [ ] Selectors operate solely on **headers/properties**, never fields existing only in the body.
- [ ] Tested `TRUE`, `FALSE`, `UNKNOWN`, missing properties, and type mismatches.
- [ ] Broker destinations/routing types are explicitly configured; properties **do not auto-create routes**.
- [ ] On Artemis, distinguished **queue filters** from **JMS consumer selectors**.
- [ ] On Classic, understood that selectors on a shared queue do not create isolated copies.
- [ ] Durable subscriptions are created before offline publishing, with a plan for changing selectors/identities.
- [ ] Stable `eventId` preserved across retries/redrives with consumer idempotency.
- [ ] Distinguished `JMSMessageID`, `JMSCorrelationID`, and W3C `traceparent`.
- [ ] Metadata logging suffices for DLQ diagnostics without exposing sensitive data.
- [ ] Multi-tenancy uses broker ACLs/isolation; selectors are never treated as security boundaries.
- [ ] Contract tests run against the **actual client, broker, protocol, and versions** used in production.
- [ ] Properties verified across schema upgrades and mixed producer/consumer versions.

## 15. References

1. [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/): contracts for JMS/Jakarta headers, properties, message selectors, and delivery.
2. [ActiveMQ Classic — Selectors](https://activemq.apache.org/components/classic/documentation/selectors): selector expressions and filtering semantics.
3. [Apache ActiveMQ Artemis — Filter Expressions](https://artemis.apache.org/components/artemis/documentation/latest/filter-expressions.html): queue filters and expression syntax.
4. [Apache ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): addresses, anycast/multicast queues, and routing.
5. [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent`, `tracestate`, and trace context propagation.

> **Takeaway:** **Destinations determine where messages are sent; properties and selectors determine which messages match along designed routes; `eventId`, correlation IDs, and trace context prove what happened afterward.** Getting both property names *and* types right, understanding three-valued selector logic, and keeping business IDs stable across retries form the basis of a trustworthy message contract.
