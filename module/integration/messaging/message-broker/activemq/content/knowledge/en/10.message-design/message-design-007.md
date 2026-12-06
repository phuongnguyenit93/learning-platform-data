# Schema Design, Versioning, and Compatible Contract Changes

> **Chapter:** Message Design  
> **Scope:** Message contracts exchanged over Apache ActiveMQ Classic or ActiveMQ Artemis, focusing on JSON/JMS and schema evolution strategies when producers and consumers deploy independently.  
> **Goal:** Design structured events, assign meaningful versions, distinguish backward vs. forward compatibility, evolve schemas safely while older messages remain in queues, automate contract verification, and test multi-version publish/consume on Artemis.

## 1. Scenario: new code meets old messages and vice versa

`Order Service` publishes `order.created` to the broker. Initially, the Billing consumer only knows the fields `orderId`, `totalMinor`, and `currency`. Over time, the producer adds `salesChannel` to analyze order sources.

Two situations happen simultaneously:

- **New producer → old consumer:** an un-upgraded Billing instance can still receive a new event containing `salesChannel`.
- **Old producer / queued backlog → new consumer:** an upgraded Billing instance can receive a message published hours earlier or replayed from a DLQ that **lacks** `salesChannel`.

If the old deserializer rejects unknown fields, the first case fails. If the new consumer requires `salesChannel`, the second case fails. Both are **data contract failures**; the broker itself can still connect, route, and store messages completely normally.

```mermaid
sequenceDiagram
    participant P0 as Producer v1
    participant P1 as Producer v1.1
    participant B as ActiveMQ broker / queue
    participant C0 as Consumer v1
    participant C1 as Consumer v1.1
    P0->>B: event schema 1.0.0
    P1->>B: event schema 1.1.0 (+ salesChannel)
    B-->>C1: old message 1.0.0 still in queue
    Note over C1: Must tolerate missing salesChannel
    B-->>C0: new message 1.1.0
    Note over C0: Must tolerate new field
```

**Design conclusion:** An event schema is a **contract across software versions**, independent of Java version, broker version, or deployment cadence. Testing only two instances running the exact same version is insufficient.

## 2. Essential parts of a message contract

Never just serialize a Java object and hope consumers share the same class. An event can consist of a stable **envelope** and a business **payload**:

```json
{
  "eventId": "evt-1001",
  "eventType": "order.created",
  "schemaVersion": "1.0.0",
  "occurredAt": "2026-11-17T07:00:00Z",
  "data": {
    "orderId": "ORD-1001",
    "totalMinor": 12999,
    "currency": "USD"
  }
}
```

| Field | Contract requirement | Rationale |
| --- | --- | --- |
| `eventId` | Stable ID, unchanged across retries of the same business event | Deduplication, tracing, and reconciliation |
| `eventType` | Immutable meaningful event name, e.g., `order.created` | Selecting the right handler/contract |
| `schemaVersion` | Version of the **payload/envelope contract**, not broker version | Allows readers to determine decoding capability |
| `occurredAt` | Event occurrence timestamp, UTC per RFC 3339 | Replay, lag analysis; distinct from `JMSTimestamp` |
| `data` | Business fields with explicit names, types, semantics, and units | Prevents silent changes from breaking consumers |

**Conventions that must live in the contract**, not just in code:

1. **Units:** `totalMinor=12999` with `currency=USD` means 129.99 USD, never 12,999 USD. Avoid `double`/`float` for monetary amounts; use integer minor units or an explicitly specified decimal convention.
2. **Absent values:** an omitted (`absent`) field and JSON `null` are not automatically equivalent. If `salesChannel` is optional, state explicitly how absent vs. null should be handled.
3. **Identity:** event `eventId` differs from entity `orderId` and provider-assigned `JMSMessageID`. When retrying the same event, keep `eventId`; when a new business event happens, mint a new `eventId`.
4. **Immutability:** an event is named for something that occurred. Never repurpose `order.created` to mean "order paid"; that is a separate event.
5. **Ordering:** having `occurredAt` in the payload does not guarantee the broker delivers or consumers process in chronological order; if per-`orderId` ordering is needed, design explicit ordering/partitioning and duplicate handling.

**Broker boundary:** ActiveMQ Classic and Artemis transport messages, persist queues/topics, and handle ACKs and transactions per configuration; **they do not automatically validate JSON bodies against your business JSON Schema**. Enforcing/validating schemas belongs to producer libraries, consumers, gateways, or a schema registry service if deployed.

## 3. Defining a verifiable JSON Schema v1.0.0

We choose **JSON Schema Draft 2020-12** for `order.created`. The following serves as the payload contract artifact; no broker changes are required when updating schemas.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.org/order-created/1.0.0.schema.json",
  "title": "OrderCreated v1",
  "type": "object",
  "required": [
    "eventId",
    "eventType",
    "schemaVersion",
    "occurredAt",
    "data"
  ],
  "properties": {
    "eventId": { "type": "string", "minLength": 1 },
    "eventType": { "const": "order.created" },
    "schemaVersion": {
      "type": "string",
      "pattern": "^1\\.[0-9]+\\.[0-9]+$"
    },
    "occurredAt": {
      "type": "string",
      "format": "date-time"
    },
    "data": {
      "type": "object",
      "required": ["orderId", "totalMinor", "currency"],
      "properties": {
        "orderId": { "type": "string", "minLength": 1 },
        "totalMinor": { "type": "integer", "minimum": 0 },
        "currency": {
          "type": "string",
          "pattern": "^[A-Z]{3}$"
        }
      },
      "additionalProperties": true
    }
  },
  "additionalProperties": true
}
```

Intentional design choices:

- `required` lists **truly mandatory fields**. `additionalProperties: true` on both envelope and `data` lets older readers accept new properties when they appear, provided application code also ignores unknown fields.
- `eventType` uses `const` because this event carries a single meaning. Changing `eventType` requires a distinct handler/contract.
- `schemaVersion` matches **major = 1** while permitting different minor/patch numbers. Fixing `const: "1.0.0"` would make the v1.0 validator **reject v1.1** purely over the version string, even when the payload evolved additively.
- `format: "date-time"` informs validators about timestamp syntax; depending on JSON Schema implementation and settings, `format` may act as an annotation or an assertion. If business rules require valid timestamps, enable format assertion or parse explicitly per RFC 3339.
- Schema cannot express every domain constraint: for example, `totalMinor` is non-negative, yet code must still verify the currency is supported and `orderId` is valid in the domain.

`additionalProperties: true` is an **extensibility policy** enabling older readers to accept new fields, with a trade-off: validators will not catch a typo like `curreny` if `currency` is still present and valid. Pair it with testing producers against the **exact schema version they emit**, unexpected-field checks, and observability on live data rather than simply turning on "ignore all errors" in consumers.

### 3.1. Schema and body must share the same identifier

`$id` above is a URI representing **an immutable schema snapshot**. It is an example, not a live public service. Once `1.0.0` is published, **never mutate the schema contents at the same `$id`**; if contract semantics change, publish a new version with a new identifier.

`schemaVersion` in the body declares which data version the producer emitted. In registry-backed systems, you can also attach a **schema ID/fingerprint** so the consumer retrieves the exact writer schema; schema IDs must likewise remain immutable and retrievable when replaying historical messages.

## 4. Compatible change: from v1.0.0 to v1.1.0

New requirement: record the source channel where the order was created.

**Message v1.1.0:**

```json
{
  "eventId": "evt-1002",
  "eventType": "order.created",
  "schemaVersion": "1.1.0",
  "occurredAt": "2026-11-17T08:00:00Z",
  "data": {
    "orderId": "ORD-1002",
    "totalMinor": 12999,
    "currency": "USD",
    "salesChannel": "WEB"
  }
}
```

**Change in JSON Schema v1.1.0** (showing the `properties` section of `data`, keeping everything else compatible with `v1.0`):

```json
{
  "salesChannel": {
    "type": "string",
    "enum": ["WEB", "MOBILE", "PARTNER"],
    "description": "Order creation channel; absent in v1.0 messages"
  }
}
```

Create a **new** schema `1.1.0.schema.json` containing the full v1.0 schema plus this field; do not add `salesChannel` to `required`. On the consumer v1.1 side:

```java
JsonNode data = event.path("data");
String channel = data.hasNonNull("salesChannel")
        ? data.get("salesChannel").asText()
        : "UNKNOWN"; // fallback rule defined by the application
```

The new consumer reads old v1.0 messages using an **application-defined** default. Old consumers still read v1.1 messages if they ignore unknown fields and require only major schema version 1.

**Do not confuse JSON Schema `default` with data transformation:** `"default": "UNKNOWN"` is purely an annotation; JSON Schema validation **does not automatically inject** `salesChannel` into JSON missing it. If a fallback rule is needed, the consumer or mapping layer must apply it explicitly.

### 4.1. When does an additive change still break compatibility?

Adding an apparently harmless field can still break consumers if:

- A consumer deserializes into a Java DTO with `FAIL_ON_UNKNOWN_PROPERTIES` enabled.
- A consumer asserts **exact equality** `schemaVersion = "1.0.0"` or enforces `additionalProperties: false` from the old schema.
- A consumer relies on JSON field order, body size, property count, or hashing the entire raw body.
- The new field reuses an old property name with altered meaning/type, or inflates payload size past message/quota limits.
- The producer treats a previously required old field as "optional" in new business flows and stops sending it.

Therefore, "schema compatibility" is only one part of **application-level compatibility**; run consumer contract tests with realistic payloads.

## 5. Distinguishing backward, forward, and full compatibility

Notation:

- `W_old`: event written by old producer/schema.
- `W_new`: event written by new producer/schema.
- `R_old`: consumer using old reader/schema.
- `R_new`: consumer using new reader/schema.

| Compatibility type | Test question | Must pass |
| --- | --- | --- |
| **Backward** | Can new consumers read data from old producers? | `R_new(W_old)` |
| **Forward** | Can old consumers read data from new producers? | `R_old(W_new)` |
| **Full** (two-way) | Can both consumer versions handle both message versions? | Both `R_new(W_old)` and `R_old(W_new)` |

Example `v1.0 → v1.1`:

| Payload sent | Consumer v1.0 | Consumer v1.1 | Expectation |
| --- | --- | --- | --- |
| v1.0 (no `salesChannel`) | Readable | Readable, fallback `UNKNOWN` | Requires backward |
| v1.1 (with `salesChannel`) | Readable if ignoring unknown fields | Readable | Requires forward |
| v2.0 (restructured amount, `totalMinor` removed) | **Unreadable** by v1 | **Unreadable** by v1 | Breaking change; requires upgrade flow |

**Never infer compatibility from version numbers alone.** The rule "minor changes are always safe" is a **policy enforced via schema diffs and contract tests**; the version string itself is only a label. For binary formats like Avro/Protobuf, verify wire-compatibility rules specific to that format.

### 5.1. Common contract changes and compatibility impact

| Contract change | Primary risk | Guidance |
| --- | --- | --- |
| Add an **optional** field; old readers ignore unknown fields | Usually two-way compatible | Define explicit fallback |
| Add a **required** field missing from old messages | Breaks backward compatibility | Add as optional first, backfill or apply reader default |
| Remove an old required field | Old readers fail on new messages | Mark deprecated; keep during transition window |
| Change `totalMinor` from integer to string `"12999"` | Old readers/validators hit type error or math bugs | Introduce new field and migrate |
| Rename `totalMinor` to `amountMinor` | Old readers cannot find the field | Emit both fields during transition or bump major version |
| Change field meaning while keeping the same name | Dangerous because deserialization succeeds while business logic breaks | **Breaking semantic change**; create new contract/event type |
| Add a new value to an existing enum | Old consumers may fail in exhaustive switches | Design for `UNKNOWN` upfront or audit all readers |
| Switch `null` to absent or vice versa | Validators/mappers may treat them differently | Document nullability contract and test both |
| Change currency unit or timezone without renaming | Breaks semantic compatibility silently | New field with explicit unit + major version bump |
| Shorten retention/TTL | Slow consumers or replays lose historical data | Operational agreement, not just JSON Schema edit |

### 5.2. A breaking v2.0 example

Suppose money is redesigned from two flat fields into an object:

```json
{
  "eventId": "evt-2001",
  "eventType": "order.created",
  "schemaVersion": "2.0.0",
  "occurredAt": "2026-11-17T09:00:00Z",
  "data": {
    "orderId": "ORD-2001",
    "amount": {
      "minorUnits": 12999,
      "currency": "USD"
    }
  }
}
```

Consumer v1 requires `data.totalMinor` and `data.currency`, so it cannot process this payload. Changing the string from `1.1.0` to `2.0.0` **does not automatically translate** v2 data into v1. You need one of the strategies in the next section.

## 6. Versioning policy and zero-downtime rollout plan

A pragmatic convention for events:

- **MAJOR:** Structural or semantic change that at least one currently supported consumer cannot process.
- **MINOR:** Compatible field or capability addition confirmed by the test suite.
- **PATCH:** Documentation, example, metadata, or non-breaking constraint fixes that do not alter behavior for supported consumers. Never use patch to sneak in field semantic changes.

This is a **team convention**, not a rule enforced by the JMS broker. Contracts should be managed as standalone artifacts in a schema repository/registry with reviews, changelogs, and a list of dependent consumers.

### 6.1. Rolling out v1.1 in expand → migrate → contract order

```mermaid
flowchart LR
    A["1. Contract tests v1 ↔ v1.1"] --> B["2. Upgrade consumers to v1.1"]
    B --> C["3. Producer emits v1.1"]
    C --> D["4. Monitor backlog, DLQ, and schema errors"]
    D --> E["5. Deprecate old field only after verifying all readers"]
```

Process:

1. **Expand reader:** New consumers understand both v1 and v1.1 messages; deploy consumers first.
2. **Keep old consumers safe:** During rolling deployments, remaining v1 instances must still read v1.1. Verify unknown-field settings and major-version checks.
3. **Enable producer:** Producer emits v1.1 with the new optional field. Keep `eventType`, units, and existing field semantics unchanged.
4. **Observe in production:** Watch deserialization errors, quarantined message counts, age of remaining old messages, redelivery rates, and lag per consumer group.
5. **Contract:** Remove old fields only after all live consumers **and retained/replayable data** have drained or have an adapter.

In long-lived systems, **new consumers must still understand older messages sitting in queues even if old producers were retired long ago**. That is why backward compatibility tests need real stored fixtures, not only payloads produced by current code.

### 6.2. Three options for a breaking v2 change

| Strategy | Approach | Trade-offs |
| --- | --- | --- |
| **New event type or destination** | E.g., `order.created.v2` or `orders.created.v2`, keeping v1 running for older readers | Clean contract separation; operational cost of running two streams during migration |
| **Controlled dual publish** | Producer emits v1 and v2 simultaneously to **separate** contracts/destinations during migration | Higher traffic; must prevent consumers from double-processing both as two separate business events |
| **Adapter/upcaster** | At the consumer boundary, read v1 and transform to internal v2 model; or translate v2 back to v1 if lossless | Less producer churn; must verify semantic equivalence and rollback safety |

**Avoid** publishing breaking v2 messages onto the exact queue every v1 consumer reads while hoping old consumers "just skip them." An unparseable poison message can spin through redelivery into a DLQ and inflate backlogs.

When dual publishing, both messages must share **the same business event origin** (`eventId`/`correlationId` per contract) so downstream systems never bill or email twice. Message IDs may be kept distinct per contract as long as the link to the original event is preserved; what matters is that consumers deduplicate at the business level.

## 7. JMS/ActiveMQ: carrying versions in body and message properties

A JMS `TextMessage` can carry the JSON envelope. Selected metadata should be mirrored in **JMS properties** so brokers and consumer selectors can route without parsing the body:

| Data | In JSON body | In JMS properties | Purpose |
| --- | --- | --- | --- |
| `eventType` | Yes | `eventType` | Consumer selector `eventType = 'order.created'` |
| `schemaVersion` | Yes | `schemaVersion` | Selecting decoder / observing version ratios |
| `eventId` | Yes | `eventId` | Trace lookup; business-level deduplication |
| `occurredAt` | Yes | Optional | Business event time; never substitute `JMSTimestamp` |
| `data` | Yes | **Do not** flatten the entire payload into properties | Avoids header bloat; selectors do not need payload fields |

JMS selector example:

```java
MessageConsumer consumer = session.createConsumer(
        session.createQueue("orders.created"),
        "eventType = 'order.created'");
```

**Selectors inspect JMS properties/headers, never the JSON body.** If `eventType` lives only inside JSON, the selector above will not match. Duplicating metadata risks divergence between the two sources; generate both JSON and JMS properties from **the same contract object**, and have consumers verify consistency before processing. Never let a producer write `schemaVersion=1.0.0` in a header with a v2 body.

**Do not conflate schema versions with JMS provider versions:** ActiveMQ Classic/Artemis, JMS clients, applications, and payloads each have separate lifecycles. Upgrading a broker does not automatically upgrade the `schemaVersion` of queued messages.

### 7.1. Why avoid `ObjectMessage` for cross-service contracts?

`ObjectMessage` serializes a Java object using Java serialization. Consumers become coupled to Java class names, package names, `serialVersionUID`, and deserialization allowlists; older persisted data can become unreadable when classes change, and deserializing objects from untrusted sources carries security risks.

For cross-service messaging and long-term replay, prefer open schema formats such as JSON, Avro, or Protobuf. For JSON, `TextMessage` is easy to inspect; for Avro/Protobuf, `BytesMessage` paired with a schema ID/content type is typical. **The broker does not automatically parse or validate schemas simply because a message is a `BytesMessage`.**

## 8. Java 17 lab with Artemis: publishing v1/v1.1/v2 and validating versions on receipt

This example uses the **Artemis Jakarta Messaging client** and Jackson for JSON. It focuses on the contract: one consumer handles both v1.0 and v1.1, while breaking v2 messages are routed to a quarantine queue within **the same JMS transaction** to avoid infinite retry loops on permanent schema errors.

### 8.1. Artemis broker: two separate queues

In your Artemis instance's `broker.xml`, add two addresses/queues inside the **existing** `<addresses>` block:

```xml
<addresses>
    <address name="orders.created">
        <anycast>
            <queue name="orders.created"/>
        </anycast>
    </address>
    <address name="orders.schema-quarantine">
        <anycast>
            <queue name="orders.schema-quarantine"/>
        </anycast>
    </address>
</addresses>
```

This is a **configuration snippet**—do not insert a duplicate `<addresses>` block if one already exists. The demo account needs SEND/CONSUME permissions on the primary queue and SEND on the quarantine queue; enable broker persistence if testing survival across restarts. Classic can run equivalent queues, provided dependencies and client namespaces match that branch.

### 8.2. Maven dependencies

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>example.messaging</groupId>
    <artifactId>schema-contract-demo</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.activemq</groupId>
            <artifactId>artemis-jakarta-client</artifactId>
            <version>2.38.0</version>
        </dependency>
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.17.2</version>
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
                <version>3.5.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Version numbers here provide a **reproducible example**, without claiming to be the latest or production-approved releases. Never mix `jakarta.jms` with `javax.jms`; Classic 5.x typically uses `javax.jms`, whereas the Artemis Jakarta client here uses `jakarta.jms`. The sample code demonstrates minimal manual checks; real systems should attach a full JSON Schema validator backed by published schema versions/registries.

### 8.3. Java code emitting versions and handling unsupported schemas

Create `src/main/java/example/messaging/ContractDemo.java`:

```java
package example.messaging;

import java.time.Instant;
import java.util.UUID;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.JMSException;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

public final class ContractDemo {
    private static final ObjectMapper JSON = new ObjectMapper();
    private static final String INPUT = "orders.created";
    private static final String QUARANTINE = "orders.schema-quarantine";

    private ContractDemo() {}

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Usage: ContractDemo send-v1|send-v11|send-v2|receive");
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = requiredEnv("BROKER_USER");
        String password = requiredEnv("BROKER_PASSWORD");
        ConnectionFactory factory = new ActiveMQConnectionFactory(url);

        switch (args[0]) {
            case "send-v1"  -> send(factory, user, password, "1.0.0");
            case "send-v11" -> send(factory, user, password, "1.1.0");
            case "send-v2"  -> send(factory, user, password, "2.0.0");
            case "receive"  -> receive(factory, user, password);
            default -> throw new IllegalArgumentException(
                    "Unknown mode: " + args[0]);
        }
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing env: " + name);
        }
        return value;
    }

    private static void send(ConnectionFactory factory, String user,
                             String password, String version)
            throws JMSException, JsonProcessingException {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            ObjectNode event = JSON.createObjectNode();
            String eventId = UUID.randomUUID().toString();
            event.put("eventId", eventId);
            event.put("eventType", "order.created");
            event.put("schemaVersion", version);
            event.put("occurredAt", Instant.now().toString());

            ObjectNode data = event.putObject("data");
            data.put("orderId", "ORD-1001");

            if ("2.0.0".equals(version)) {
                // Breaking change: drop two v1 fields, replace with object.
                ObjectNode amount = data.putObject("amount");
                amount.put("minorUnits", 12999);
                amount.put("currency", "USD");
            } else {
                data.put("totalMinor", 12999);
                data.put("currency", "USD");
                if ("1.1.0".equals(version)) {
                    data.put("salesChannel", "WEB"); // new optional field
                }
            }

            TextMessage message = context.createTextMessage(
                    JSON.writeValueAsString(event));

            // Mirrored metadata from the same object, usable by JMS selectors.
            message.setStringProperty("eventId", eventId);
            message.setStringProperty("eventType", "order.created");
            message.setStringProperty("schemaVersion", version);

            context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .send(context.createQueue(INPUT), message);
            context.commit();
            System.out.printf("Sent eventId=%s schemaVersion=%s%n",
                    eventId, version);
        }
    }

    private static void receive(ConnectionFactory factory, String user,
                                String password) throws JMSException {
        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            Queue queue = context.createQueue(INPUT);
            Message incoming = context.createConsumer(queue).receive(5000);
            if (incoming == null) {
                System.out.println("No message");
                return;
            }

            if (!(incoming instanceof TextMessage text)) {
                context.rollback();
                throw new IllegalArgumentException("Expected TextMessage");
            }

            try {
                String violation = null;
                JsonNode event = null;

                try {
                    event = JSON.readTree(text.getText());
                    checkV1Contract(event, text);
                } catch (JsonProcessingException | IllegalArgumentException bad) {
                    violation = bad.getMessage();
                }

                if (violation != null) {
                    TextMessage rejected = context.createTextMessage(
                            text.getText());
                    String eventId = text.getStringProperty("eventId");
                    if (eventId != null) {
                        rejected.setStringProperty("eventId", eventId);
                    }
                    rejected.setStringProperty("rejectReason",
                            violation.length() > 200
                                    ? violation.substring(0, 200)
                                    : violation);

                    context.createProducer()
                            .setDeliveryMode(DeliveryMode.PERSISTENT)
                            .send(context.createQueue(QUARANTINE), rejected);

                    // ACK input and publish quarantine in one JMS transaction.
                    context.commit();
                    System.out.println("Quarantined: " + violation);
                    return;
                }

                JsonNode data = event.path("data");
                String channel = data.hasNonNull("salesChannel")
                        ? data.get("salesChannel").asText()
                        : "UNKNOWN";

                // Business processing point: demo simply logs.
                System.out.printf("Processed %s: orderId=%s, "
                                + "totalMinor=%d, channel=%s%n",
                        event.path("eventId").asText(),
                        data.path("orderId").asText(),
                        data.path("totalMinor").asLong(), channel);

                context.commit(); // ACK after demo processing succeeds
            } catch (JMSException | RuntimeException failure) {
                context.rollback(); // avoid losing input if quarantine send fails
                throw failure;
            }
        }
    }

    private static void checkV1Contract(JsonNode event, Message message)
            throws JMSException {
        if (event == null || !event.isObject()) {
            throw new IllegalArgumentException("Envelope must be an object");
        }

        String eventId = requiredText(event, "eventId");
        String eventType = requiredText(event, "eventType");
        String version = requiredText(event, "schemaVersion");
        requiredText(event, "occurredAt");

        if (!"order.created".equals(eventType)) {
            throw new IllegalArgumentException("Unsupported eventType");
        }
        if (!version.matches("[0-9]+\\.[0-9]+\\.[0-9]+")) {
            throw new IllegalArgumentException("Malformed schemaVersion");
        }
        if (!version.startsWith("1.")) {
            throw new IllegalArgumentException(
                    "Unsupported schema major: " + version);
        }

        if (!eventId.equals(message.getStringProperty("eventId"))
                || !eventType.equals(message.getStringProperty("eventType"))
                || !version.equals(message.getStringProperty("schemaVersion"))) {
            throw new IllegalArgumentException(
                    "JMS properties and JSON envelope disagree");
        }

        JsonNode data = event.path("data");
        if (!data.isObject()) {
            throw new IllegalArgumentException("Missing data object");
        }
        requiredText(data, "orderId");
        String currency = requiredText(data, "currency");
        if (!currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency");
        }

        JsonNode amount = data.path("totalMinor");
        if (!amount.isIntegralNumber()
                || !amount.canConvertToLong()
                || amount.longValue() < 0) {
            throw new IllegalArgumentException("Invalid totalMinor");
        }
    }

    private static String requiredText(JsonNode object, String name) {
        JsonNode value = object.get(name);
        if (value == null || !value.isTextual() || value.asText().isBlank()) {
            throw new IllegalArgumentException(
                    "Missing or invalid field: " + name);
        }
        return value.asText();
    }
}
```

**Two intentional simplifications:** (1) `checkV1Contract` demonstrates checking version, core fields, monetary type, and header/body alignment; **it does not replace a full JSON Schema validator** and does not yet validate RFC 3339 or the `salesChannel` enum. (2) The code accepts any `1.x.y` under a policy of "all v1 minors are compatible"; in production, **test/bind a schema registry and constrain supported versions** if future minor compatibility is not strictly guaranteed.

**Why does quarantine use a transaction?** On contract violations, a consumer should not roll back the same message forever and clog the queue. The code writes a copy to the quarantine queue and calls `commit()` to **ACK the input and publish the failed record in one JMS local transaction**. If sending to quarantine fails, `rollback()` preserves the original message for redelivery. This policy applies to errors **that cannot self-heal on retry**. For transient faults (DB/network), roll back and use redelivery policies/DLQs instead of misclassifying them as invalid schemas.

### 8.4. Run steps and expected results

Set `BROKER_USER` and `BROKER_PASSWORD` for your broker account; the demo uses the default broker URL. Run from the Maven project:

```bash
# 1. Send v1.0 message (without salesChannel)
mvn -q compile exec:java -Dexec.mainClass=example.messaging.ContractDemo -Dexec.args=send-v1

# 2. Send v1.1 message (adds salesChannel=WEB)
mvn -q compile exec:java -Dexec.mainClass=example.messaging.ContractDemo -Dexec.args=send-v11

# 3. Consumer v1.x processes one message per run
mvn -q compile exec:java -Dexec.mainClass=example.messaging.ContractDemo -Dexec.args=receive
mvn -q compile exec:java -Dexec.mainClass=example.messaging.ContractDemo -Dexec.args=receive

# 4. Intentionally send breaking v2 to v1 queue to test quarantine
mvn -q compile exec:java -Dexec.mainClass=example.messaging.ContractDemo -Dexec.args=send-v2
mvn -q compile exec:java -Dexec.mainClass=example.messaging.ContractDemo -Dexec.args=receive
```

**Expectations:**

- v1.0 is processed with `channel=UNKNOWN`.
- v1.1 is processed with `channel=WEB`.
- v2.0 lacks `totalMinor`/`currency` and uses major 2; the consumer sends it to `orders.schema-quarantine` with reason `Unsupported schema major: 2.0.0` and performs no business side effect.
- The quarantine queue retains the raw message for controlled investigation/replay (with appropriate access controls). Any v1 messages remain in the input queue until consumed; avoid reusing queues with stale backlogs when comparing outputs.

Running `send-v2` here is solely to **test breaking-change handling**, not a pattern for rolling out v2 onto a production queue read by v1 consumers. In real deployments, use a separate v2 destination/event type or upgrade consumer adapters beforehand.

## 9. Contract tests: verifying multiple versions before deployment

**Testing a new schema only with the new producer is insufficient.** Every schema change needs a writer/reader matrix covering fixed payload fixtures and missing/unexpected-field cases.

### 9.1. Minimum fixture suite to version alongside the contract

| Test case | Sample fixture | Reader v1 | Reader v1.1 | Purpose |
| --- | --- | --- | --- | --- |
| `v1_basic.json` | v1.0 with core fields | PASS | PASS | Backward |
| `v11_added_channel.json` | v1.1 with `salesChannel` | PASS* | PASS | Forward |
| `v11_no_channel.json` | v1.1 missing optional field | PASS | PASS with fallback | Truly optional |
| `v1_null_channel.json` | v1.0 with `salesChannel: null` | Policy-dependent | Fallback or explicit reject | Absent vs. null |
| `invalid_amount.json` | `totalMinor: "12999"` | FAIL | FAIL | Prevent silent type changes |
| `invalid_currency.json` | `currency: 840` | FAIL | FAIL | Type/constraint check |
| `v2_breaking.json` | Missing `totalMinor` | FAIL/quarantine | FAIL/quarantine | Detect major break |
| `unknown_enum.json` | New unsupported enum value | Reader-dependent | Policy-dependent | Enum evolution risk |

`PASS*` holds only if reader v1 **ignores unknown properties** and does not pin version strictly to `1.0.0`. Document those requirements in the consumer contract.

### 9.2. Release-gating criteria

A practical review/CI pipeline should:

1. Validate every sample payload against its corresponding **writer schema**.
2. Diff schema changes: required fields, types, nullability, enums, formats, semantics, and units.
3. Run **old consumers** against new payloads to verify forward compatibility if rolling upgrades require it.
4. Run **new consumers** against old payloads and anonymized production captures to verify backward compatibility.
5. Verify JMS metadata agrees with the JSON body; test routing if selectors inspect `eventType`/`schemaVersion`.
6. Test redelivery/replay from DLQ/retained queues to confirm older records remain readable post-deployment.
7. Block release if a breaking change reuses the same contract/destination without a migration plan.

If using a schema registry, `BACKWARD`/`FORWARD`/`FULL` policies often have **transitive** variants (checked against all prior versions, not only the immediately preceding one), depending on the registry. With long-lived queues and slow-upgrading consumers, testing against **all versions still eligible to be read** usually matters more than checking only the previous release.

## 10. Choosing JSON, Avro, or Protobuf and their differing evolution rules

| Format | Strengths | Evolution caveats |
| --- | --- | --- |
| JSON + JSON Schema | Human-readable, easy to log, simple for Java and polyglot stacks | Producers/consumers must enforce validation themselves; `default` is annotation-only; old readers must allow new fields |
| Apache Avro | Compact binary, explicit reader/writer schema resolution | Must identify writer schema; adding fields to new readers typically needs a valid `default` when older writers omit them |
| Protocol Buffers | Compact, polyglot codegen, field numbers aid wire compatibility | **Never reuse field numbers**; reserve deleted fields; watch enum, presence, `oneof`, and wire-type compatibility |

Format choice is part of the contract; you cannot simply switch `TextMessage` to `BytesMessage` and expect existing consumers to read it. Migrating JSON to Avro/Protobuf typically requires **content type/schema ID** metadata and a parallel-run or adapter strategy.

**Distinguishing `default` in Avro vs. JSON Schema:** Avro performs **schema resolution** using the *reader schema*'s default when an older writer lacks a field; JSON Schema `default` does **not** populate missing values during validation. Never mechanically apply one format's evolution rules to another.

Another option is adopting **CloudEvents** as a standardized envelope with `id`, `type`, `source`, `time`, and `dataschema`. In that case, `specversion` denotes the **CloudEvents spec version**, **not** the business version of `order.created`; `dataschema` should point to the payload schema. The custom envelope in this lesson is an illustrative model and must not be advertised as CloudEvents-compliant if mandatory CloudEvents fields are absent.

## 11. Pitfalls to avoid when operating multi-version contracts

| Pitfall | What can happen | Mitigation |
| --- | --- | --- |
| Modifying `1.0.0.schema.json` at the same published URI | Historical replays are irreproducible; two different schemas share one version | Keep schema artifacts immutable; publish new `1.1.0`/`2.0.0` |
| Treating broker/client version as event version | Consumers cannot tell which data contract a payload uses | Include dedicated `schemaVersion`/schema ID |
| Marking every new field `required` | New consumers fail on older messages | Add as optional + fallback; migrate in stages |
| Enabling strict unknown-field failure on v1 consumers when producer emits v1.1 | New producer breaks existing consumers | Test forward compatibility and configure permissive readers where allowed |
| Changing units or field semantics while keeping the old name | Numbers are wrong even though parsing succeeds | New major contract/event type; explicit data conversion |
| Filtering by JSON body fields in a JMS selector | Selector fails to match; backlog stalls | Mirror stable JMS properties and enforce consistency |
| Changing event type/schema without updating ACLs/quotas/quarantine policies | Invalid events flood queues or expose payloads improperly | Scope permissions, monitor quarantine, protect data |
| Unconditionally retrying when consumer rejects major version | Permanent schema errors loop endlessly | Use transacted quarantine/adapters and replay workflows |
| Testing only new consumer with new producer | Misses rolling-upgrade and replay bugs | Run `R_old/W_new` and `R_new/W_old` matrix |
| Relying on schema validation instead of business validation | Well-typed payloads violate domain rules | Layer checks: format → schema → business invariants |

**Sensitive data:** Include only fields the consumer is authorized and genuinely needs to see. A new schema exposing additional PII is both a contract change **and** an access-control change. Quarantine queues holding rejected bodies can also contain sensitive data; enforce dedicated ACLs, retention, and log redaction.

## 12. Scenario exercises and completion criteria

### Exercise A — Designing two-way compatible v1.1

Contract v1.0 requires `orderId`, `totalMinor`, and `currency`. The producer needs to add `salesChannel` while three older consumers have not upgraded yet.

**Task:** Update the schema and consumer code so that (1) v1.1 adds `salesChannel` as optional, (2) new consumers read v1.0, (3) old consumers read v1.1, and (4) the JSON Schema validator is not locked to `const schemaVersion=1.0.0`.

**Reference solution:** Keep `salesChannel` out of `required`; have new consumers fall back to `UNKNOWN` when absent; ensure old consumers ignore unknown properties and accept major version 1; test both `R_new(W_old)` and `R_old(W_new)`.

### Exercise B — Handling a breaking change

The team wants to replace `totalMinor: 12999, currency: "USD"` with `amount: { minorUnits: 12999, currency: "USD" }`.

**Task:** Identify which compatibility directions break and write an upgrade plan so v1 consumers never fail on v2 messages.

**Reference solution:** Reader v1 can no longer find its required fields, making this a breaking change; bump to major v2, use an adapter or dual publish to a separate destination/event type, monitor backlogs/replays, and retire v1 only after all v1 readers have upgraded.

### Exercise C — JSON Schema default

A new consumer relies on JSON Schema:

```json
{
  "properties": {
    "salesChannel": { "type": "string", "default": "UNKNOWN" }
  }
}
```

An old message omits `salesChannel`. **Question:** After validation, does the parser automatically insert `salesChannel`?

**Reference solution:** No under standard JSON Schema validation. `default` is an annotation; apply fallbacks explicitly in mapping/consumer code or use an explicit transformation tool.

### Exercise D — Rollout matrix

A system has producer v1, producer v1.1, and both corresponding consumers. Queues retain messages up to 7 days, and a consumer can be down for 2 days.

**Task:** Build the four-pair writer/reader matrix, identify CI fixtures, and list criteria to check before retiring consumer v1.

**Reference solution:** Pairs `R1(W1)`, `R1(W1.1)`, `R1.1(W1)`, and `R1.1(W1.1)` must PASS per policy, along with queued backlog and replay tests. Retire consumer v1 only once all dependent teams have migrated and no system needs v1 support anymore.

### Exercise E — Running Artemis and inspecting quarantine

Run `send-v1`, `send-v11`, `receive` twice, then `send-v2` and `receive`. Record `eventId`, `schemaVersion`, processing results, and message count in `orders.schema-quarantine`.

**Task:** Explain why v1 fell back, v1.1 succeeded, and v2 was quarantined. If sending to quarantine fails, what state must the inbound message remain in?

**Reference solution:** v1 and v1.1 satisfy major contract 1 and its required fields; v2 breaks both structure and major version. If the quarantine-publish transaction fails and rolls back, the inbound message is not ACKed/committed and remains eligible for redelivery per broker policy.

## 13. References

1. JSON Schema — [Understanding JSON Schema: Annotations](https://json-schema.org/understanding-json-schema/reference/annotations): `default` is an annotation and does not insert missing fields during validation.
2. JSON Schema — [JSON Schema Validation Draft 2020-12](https://json-schema.org/draft/2020-12/json-schema-validation): `required`, `additionalProperties`, `type`, `format`, and validation rules.
3. Apache Avro — [Specification, Schema Resolution](https://avro.apache.org/docs/1.11.1/specification/): reader/writer schema rules and defaults when adding fields.
4. Protocol Buffers — [Updating a Message Type](https://protobuf.dev/programming-guides/proto3/#updating): field numbers, wire compatibility, and reserved fields.
5. Jakarta Messaging — [Jakarta Messaging 3.1 Specification](https://jakarta.ee/specifications/messaging/3.1/): `TextMessage`, message headers/properties, selectors, and Session transactions.
6. Apache ActiveMQ Artemis — [Using JMS or Jakarta Messaging](https://artemis.apache.org/components/artemis/documentation/latest/using-jms): client, `ConnectionFactory`, and sending/receiving JMS messages.
7. CloudEvents — [CloudEvents Specification 1.0](https://github.com/cloudevents/spec/blob/main/cloudevents/spec.md): envelope standard and `dataschema`, `specversion` attributes.

> **Takeaway:** A compatible message contract must pass **new-reader-on-old-messages** and **old-reader-on-new-messages** tests while two versions coexist. Keep schema/version artifacts immutable, never silently mutate field types or semantics, implement explicit fallbacks for optional fields, and provide a dedicated migration path for breaking changes. ActiveMQ transports messages reliably as configured; **safe schema evolution is the responsibility of your applications and contract governance**.
