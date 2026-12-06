# Transforming Messages Between Contracts and Schema Versions

> **Chapter:** Integration Patterns  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_ACTIVEMQ` — learn Apache ActiveMQ Classic and Artemis for asynchronous communication using queues, topics, routing, and JMS; practice Java producers/consumers, acknowledgments, transactions, redelivery, DLQ, security, and reliable broker operations.  
> **Lesson focus:** Designing a **message translator/upcaster** to ingest multiple contract versions, validate payloads, map to the target schema, and forward safely through ActiveMQ. The lesson uses `OrderPaid` V1 → V2 as an example, **a single transacted JMS Session** for `receive → convert → send → commit`, a quarantine path for invalid inputs, and an upgrade plan that avoids losing or duplicating business operations.

## 1. Real-world problem: producers and consumers do not upgrade simultaneously

A payment system has been emitting `OrderPaid` events with the V1 structure:

```json
{
  "order_id": "O-101",
  "amount_minor": 2599,
  "currency_code": "USD",
  "paid_at": "2026-11-17T08:30:00Z"
}
```

The delivery service's V2 consumer expects:

```json
{
  "orderId": "O-101",
  "payment": {
    "minorUnits": 2599,
    "currency": "USD"
  },
  "occurredAt": "2026-11-17T08:30:00Z"
}
```

This is a **data structure** and field-name change, not just adding an optional field. During a gradual rollout:

- Old producers still send V1.
- New producers can send V2.
- New consumers only want to process V2.
- The broker must keep delivering messages while both versions coexist.
- Messages in the backlog/DLQ may have been created **before the upgrade even began**.

If a V2 consumer reads V1 directly, several failures can occur: `orderId` is missing, monetary amounts are misinterpreted, events are dropped, repeated rollbacks occur, or V1 messages land in the DLQ. Merely renaming a queue/topic **does not fix the schema**.

**Goal:** build a transformation gateway at the message boundary:

```mermaid
flowchart LR
    A["Producer V1<br/>OrderPaid/v1"] --> RAW["Raw queue<br/>lab.contract.raw"]
    B["Producer V2<br/>OrderPaid/v2"] --> RAW
    RAW --> T["Translator/Upcaster<br/>parse → validate → map"]
    T -->|"V1 → V2 / V2 validate"| CANON["Canonical queue<br/>lab.contract.v2"]
    T -->|"Invalid contract"| Q["Quarantine queue<br/>lab.contract.quarantine"]
    CANON --> C["Consumer V2<br/>knows only canonical contract"]
```

**A transformer is not an automatic JMS feature.** JMS/ActiveMQ transfers `Message` objects and stores/routes by destination; **the rules converting `order_id` to `orderId` or `amount_minor` to `payment.minorUnits` are defined by your application (or a plugin you deploy)**.

### 1.1. Expected outcomes after this lesson

You will be able to:

1. Define versioned contracts and **semantic** invariants, not just compare JSON fields.
2. Choose where to place the translator: producer, consumer adapter, dedicated service, or broker extension — along with the trade-offs.
3. Distinguish **upcasting** V1 → V2, **downcasting** V2 → V1, canonicalization, and message enrichment.
4. Handle **unknown versions**, mistyped fields, lossy changes, and payloads missing information.
5. Write a Java translator that reads a `TextMessage`, preserves `eventId`, gets a new `JMSMessageID`, and sends to the right output destination.
6. Use the **same transacted JMS Session** to acknowledge input and publish output atomically **within one transaction domain**.
7. Route **contract-error** messages to quarantine without creating a poison loop; roll back broker/transport errors for retry.
8. Test compatibility with golden fixtures, asynchronous upgrades, and detect schema drift via metrics.

## 2. A contract is schema plus semantics

### 2.1. Envelope and payload must separate responsibilities

A message has two layers:

```text
JMS message
├── Provider headers: JMSMessageID, JMSTimestamp,
│                    JMSCorrelationID, JMSExpiration, JMSRedelivered...
├── Application properties (envelope metadata):
│     eventType       = "OrderPaid"
│     schemaVersion   = 1 or 2 (Integer)
│     eventId         = "evt-O-101" (stable per logical event)
│     contentType     = "application/json"
│     traceId         = "trace-..." (if present)
└── TextMessage body:
      JSON payload per the corresponding schema
```

In this lesson, version is placed in the **application property** `schemaVersion` and the event type in `eventType`. This is an **application contract convention**, not a built-in JMS header set automatically by the provider.

| Component | Owner | Changes on republish? | Used for what? |
|---|---|---|---|
| `eventType` | Application | Kept the same if still the same semantic event | Dispatch to the right converter |
| `schemaVersion` | Application | **Changes 1 → 2** after conversion | Select parser/validator |
| `eventId` | Application | **Preserved** during translation of the same logical event | End-to-end idempotency/correlation |
| `contentType` | Application | Kept `application/json` if format unchanged | Select decoder |
| `JMSCorrelationID` | Application/flow | Can be copied if the correlation contract requires | Request/reply or flow tracking |
| `JMSMessageID` | JMS provider | **New message gets a new ID** when re-sent | Trace transport instance |
| `JMSRedelivered`, `JMSXDeliveryCount` | JMS provider | **Do not copy** | Delivery state of the current message |
| `JMSExpiration` / `JMSPriority` | JMS provider per send options | Must **apply time/priority policy**, not copy blindly | TTL and dispatch priority |

A Java JMS example (Classic 5.x/`javax.jms`):

```java
TextMessage message = session.createTextMessage(jsonPayload);
message.setStringProperty("eventType", "OrderPaid");
message.setIntProperty("schemaVersion", 1);
message.setStringProperty("eventId", "evt-O-101");
message.setStringProperty("contentType", "application/json");
producer.send(message);
```

**Do not use `JMSMessageID` as the business idempotency key.** The translator creates a new JMS message to send to the V2 destination; the producer can also retry by creating a new message for the same logical event. Both cases yield different JMS IDs while `eventId` must still represent the same event.

### 2.2. The V1 → V2 contract has concrete rules

| V1 | V2 | Conversion rule | Risk of arbitrary mapping |
|---|---|---|---|
| `order_id`: string | `orderId`: string | Keep identifier unchanged; do not trim or change case arbitrarily | Produces a different order ID |
| `amount_minor`: integer | `payment.minorUnits`: integer | **Preserve minor units**, do not convert to `double` | Precision loss or wrong monetary amount |
| `currency_code`: string | `payment.currency`: string | Preserve currency code, validate 3 uppercase letters | Wrong currency |
| `paid_at`: timestamp with offset | `occurredAt`: UTC instant | Parse with timezone/offset, normalize to ISO-8601 UTC | Timezone skew or date shift |
| `eventId` property | `eventId` property | **Preserve logical key** | Causes duplicate side effects |
| `schemaVersion=1` | `schemaVersion=2` | Increment only after payload passes validation | Consumer parses wrong format |

For example, amount `2599` is **minor units in that currency**; **do not assume "25.99" for every currency** (some currencies have zero or three minor digits). Do not compute `amount / 100.0` in the translator to produce a floating-point number, and do not drop the currency unit if consumers still need it.

For example, input timestamp `"2026-11-17T15:30:00+07:00"` and UTC output `"2026-11-17T08:30:00Z"` describe **the exact same instant**, not a changed business timestamp.

### 2.3. Mandatory rule: never fabricate missing data

If V2 adds a **required** `paymentMethodId` that V1 never stored at all, the translator **cannot** manufacture a valid ID by picking `"UNKNOWN"` and pretending it is real data.

The options must be decided in the contract:

- Make the V2 field **optional/nullable**, with explicit consumer handling;
- Query an authoritative source via **enrichment** (with timeouts/caching/concurrency limits, distinct from pure structural translation);
- Route incomplete inputs to **quarantine** for handling;
- Keep the V1 consumer until upstream systems can supply the data for migration;
- Define a V2 contract that explicitly represents `unknownReason` if the business allows it.

**Adding a fabricated default field can produce "valid" JSON while creating a false message.** That is often more dangerous than a parse error caught early.

## 3. Schema evolution: compatibility must be evaluated in both directions

### 3.1. Change compatibility matrix

| Contract change | Old consumer reads new message? | New consumer reads old message? | Notes |
|---|---|---|---|
| Add optional field, old consumer ignores unknown fields | Usually **yes** | Usually **yes** if default exists for new field | Safe only when parser settings and semantics allow |
| Add **required** field | Depends on old consumer | **No**, if old payload lacks the field | Needs versioning/adapter/justified default |
| Rename `order_id` → `orderId` | Usually **no** | Usually **no** | Breaking change |
| Change `amount_minor` → major-unit decimal | May parse but **wrong meaning** | May parse but **wrong meaning** | Semantic break; not only schema shape |
| Remove field still used by consumer | **No** | Depends | Breaking contract |
| Add enum value | Old parser may reject | New parser usually reads old | "Adding an enum value" is not always backward compatible |
| Switch timezone-naive to UTC | May parse with wrong time | Needs migration rules | Historical data without offsets may not recover accurately |
| Switch `TextMessage` JSON to `BytesMessage` Avro | No | No | Changes both **wire representation** and schema |

Here:

- **Backward compatibility:** new consumers can read messages produced by old producers.
- **Forward compatibility:** old consumers can read messages produced by new producers.
- **Full compatibility:** both directions across the defined message set and semantics.

A parser "not throwing an exception" is **not enough** to claim compatibility. If an old consumer silently ignores a new meaningful field and writes wrong state, it is syntactically compatible but **business-incompatible**.

### 3.2. Where should `schemaVersion` live?

Three common strategies:

1. **JMS property `schemaVersion`**: good for routing/selectors without parsing the body to learn the version.
2. **JSON envelope in the body**: portable across HTTP/storage, e.g., `{"type":"OrderPaid","schemaVersion":2,"data":{...}}`.
3. **Schema ID/subject in a registry**: fits systems with many schemas and serializers (Avro/Protobuf/JSON Schema); consumers look up schema ID and validate.

This lesson uses (1). If applications also store payloads in S3/REST without JMS properties, **persist the envelope alongside the body** so version information is not lost across transport changes.

**Do not carry two conflicting versions.** If you have both property `schemaVersion=2` and `"schemaVersion":1` inside the JSON body, enforce a rule to reject/log mismatches. In our example, the body holds only business data and the version lives in the envelope property.

### 3.3. Prefer a single canonical target schema

During upgrades, conversion matrices can quickly explode:

```text
V1 → V2
V1 → V3
V2 → V1
V2 → V3
V3 → V1
V3 → V2
```

With `N` versions and direct pairwise converters, mapper count approaches `N×(N−1)`. Usually more stable:

```text
  V1 ─┐
      ├──► Canonical V3 ──► Consumer V3
  V2 ─┤
      │
  V3 ─┘
```

Each input version has an upcast path to canonical (or a chain V1→V2→V3 of small, pure, testable functions). **Do not assume downcasting is always possible**: converting backward V3→V1 can lose fields, precision, or semantics.

Canonical should **not** become a "mega-schema" containing unbounded fields from every service. It is a contract with an owner, lifecycle, schema tests, and published compatibility rules.

## 4. Where should the Message Translator live?

| Location | Flow | When suitable | Risks / notes |
|---|---|---|---|
| **Producer adapter** | Producer domain → V2 before publish | All producers upgrade together or share a unified SDK | Legacy producers still exist; V1 backlog does not disappear automatically |
| **Consumer adapter** | Each consumer reads V1/V2 and upcasts in-process | Few consumers, local logic, no extra queue desired | Consumers may drift in implementing rules |
| **Dedicated translator service** | Raw queue → translator → V2 queue | Many producers/consumers, centralized version management | Adds a hop, queue, SLA, monitoring, and permissions |
| **Broker plugin/transformer** | Broker receives/routes and invokes extension | Very stable task wanted close to broker | Broker upgrades/deploys depend on custom code; plugin bugs can affect the broker |
| **Gateway/connector** | Bridges two protocols/brokers with schema mapping | Migrating Classic↔Artemis, or integrating external systems | Transaction scope/ACK/retry across two **separate** brokers need dedicated design |

This lesson chooses a **dedicated translator on the same broker** so the `raw→v2` path is clearly observable and easy to test via CLI. Production applications are not forced to add a separate service if logic is minimal and consumers can upcast safely themselves.

### 4.1. Classic and Artemis do not understand business JSON schemas automatically

ActiveMQ Classic and Artemis provide JMS destinations, selectors, transactions, routing, persistence, security, bridges, address rules, etc., but **do not natively know** that:

- `"amount_minor"` must become `"payment.minorUnits"`;
- currency must preserve minor-unit semantics;
- `"paid_at"` must be normalized as a timestamp;
- `"schemaVersion":99` must be quarantined.

Artemis has a `Transformer` running inside the broker (e.g., on **diverts/core bridges**). Classic also has `org.apache.activemq.MessageTransformer` as a **client-side extension** attached to `ActiveMQConnectionFactory`/connection/session/producer/consumer, alongside broker plugins. Do not equate these two APIs with a universal standard JMS broker transform mechanism. If you use extensions, **your team still implements, versions, deploys, tests, and monitors the schema logic**; custom code bugs at the broker/client layer can have broad blast radius. In many cases, **keeping business schema logic outside the broker** makes rollbacks and testing safer.

### 4.2. Queue, Topic, and Virtual Topic differ in where translation happens

- **Raw queue → translator → canonical queue:** each input message goes to one translator consumer; canonical output serves competing consumers.
- **Raw topic → multiple subscribers:** if the translator is a non-durable subscriber and offline, events published meanwhile can be lost. Use a durable subscription or an intermediate durable queue if backlog retention is needed.
- **ActiveMQ Classic Virtual Topic:** producer sends to Topic `VirtualTopic.Orders`, and the translator can read from **a dedicated group queue** like `Consumer.SchemaTranslator.VirtualTopic.Orders`. Other consumer groups remain independent; translating for one group **does not alter payloads on the other groups**.
- **Artemis:** multicast addresses and queue/subscription bindings differ from Classic Virtual Topics. Do not copy a Virtual Topic group name verbatim and assume the broker routes identically without configuring compatibility/migration.

**Do not confuse message conversion with routing fan-out.** Converters change contracts; topics/queues determine which consumers receive copies.

## 5. Atomic exchange: receive + convert + send on the same JMS Session

With input on `lab.contract.raw` and output on `lab.contract.v2`, within **one broker JMS transaction domain**, we want:

```mermaid
sequenceDiagram
    participant R as Raw Queue
    participant T as Translator (JMS Session)
    participant O as Canonical V2 Queue
    participant Q as Quarantine Queue
    R->>T: receive() raw message
    T->>T: read envelope → validate → normalize V2
    alt Valid contract
        T-->>O: producer.send(V2) in transaction
        T->>R: Session.commit() same transaction
        Note over R,O: input ack and output send commit together
    else Permanent contract error
        T-->>Q: send(original + reason) in transaction
        T->>R: Session.commit() same transaction
        Note over R,Q: input ack and quarantine send commit together
    else Broker/network/storage error
        T->>R: Session.rollback() / unknown commit outcome
        Note over R,T: broker redelivery per policy; idempotency required
    end
```

### 5.1. Four outcomes that must be distinguished

| Situation | Action | Raw input | Output |
|---|---|---|---|
| Valid V1/V2 | `send(V2)` + `commit()` | Acknowledged | Has V2 after commit |
| Unknown version/malformed payload **confirmed as contract error** | `send(quarantine)` + `commit()` | Acknowledged | Has quarantined copy, **no** V2 |
| Broker/connection/storage error **before commit** | `rollback()` or let session close | Unacknowledged, eligible for redelivery | Uncommitted send is canceled |
| Connection fails **during commit** | Outcome may be unknown on client side | Cannot guess from exception alone | Must check state and retry idempotently |

**Never catch every `Exception` and "send to DLQ":** JMS authorization/transport failures are infrastructure errors, not malformed payloads. If you send a valid message to quarantine and commit the input during a transient broker error, you **turn a temporary failure into lost processing**.

### 5.2. Why use one Session for both consumer and producer?

Correct:

```java
Session session =
    connection.createSession(true, Session.SESSION_TRANSACTED);

MessageConsumer source = session.createConsumer(rawQueue);
MessageProducer target = session.createProducer(canonicalQueue);

Message message = source.receive(5000);
if (message != null) {
    target.send(normalizedMessage);
    session.commit(); // receive+send in the same local transaction
}
```

Wrong if atomicity is required:

```java
Session inputSession = connection.createSession(
        true, Session.SESSION_TRANSACTED);
Session outputSession = connection.createSession(
        true, Session.SESSION_TRANSACTED);

// outputSession.commit() may succeed...
// process crashes...
// inputSession.commit() never ran → raw redelivers.
// Two local transactions are NOT automatically atomic just because they share a Connection.
```

If source and destination reside on **two different brokers**, a standard local JMS Session **cannot span both brokers**. You need outbox/inbox, a bridge with explicit delivery guarantees, or XA/JTA if your topology genuinely supports and manages it; do not extrapolate from this lesson's single-broker pattern.

### 5.3. What a local JMS transaction does not solve

- Does not guarantee V2 messages **are processed by business logic only once**: downstream can redeliver.
- Does not commit a SQL database or an external system's HTTP response.
- Does not turn an event missing data into a semantically valid event.
- Does not stop producers from republishing the same logical event with a new `JMSMessageID`.
- Does not strip sensitive data from payloads already sent to a DLQ/log.
- Does not include another broker in the transaction.

Therefore, `eventId`, idempotency, schema validation, version rollout, and quarantine auditing remain mandatory parts of the integration pattern.

## 6. Defining a testable V2 schema

Below is **JSON Schema Draft 2020-12** describing the target contract. This is a *reference schema document* for a registry/tests, **not a file to create in the current repository**.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.invalid/events/OrderPaid/v2",
  "title": "OrderPaid V2 payload",
  "type": "object",
  "required": ["orderId", "payment", "occurredAt"],
  "additionalProperties": false,
  "properties": {
    "orderId": {
      "type": "string",
      "minLength": 1,
      "maxLength": 128
    },
    "payment": {
      "type": "object",
      "required": ["minorUnits", "currency"],
      "additionalProperties": false,
      "properties": {
        "minorUnits": {
          "type": "integer",
          "minimum": 1
        },
        "currency": {
          "type": "string",
          "pattern": "^[A-Z]{3}$"
        }
      }
    },
    "occurredAt": {
      "type": "string",
      "format": "date-time"
    }
  }
}
```

**Important JSON Schema details:**

- `additionalProperties:false` on root and nested payment causes undefined fields **to be rejected**. This helps the lab catch schema drift, though systems needing backward-compatible additive fields may choose a different rule.
- `type:integer` prevents floating-point JSON numbers from slipping into monetary fields through a sloppy mapper.
- JSON Schema's `format:date-time` **may be annotation-only**, depending on the validator and format-assertion settings. Thus, the lab code below explicitly parses `Instant` to validate timestamps.
- The `"$id"` above is an **illustrative URI**, not a real registry. If using a registry, set schema ID/subject/version per deployment policy.
- Passing schema validation does not verify that the currency code is a real ISO 4217 code or that the business amount is allowed; that belongs to **semantic validation**.

## 7. Java/JMS lab: translating OrderPaid V1/V2, quarantining invalid messages

### 7.1. Environment and scope

The lab uses:

- **JDK 17**, **Maven 3.9+**.
- **Apache ActiveMQ Classic 5.19.12 client** (`javax.jms`, OpenWire). Can connect to an **ActiveMQ Classic broker** or **Artemis with OpenWire enabled**; other brokers/clients need testing for routing/quarantine policies.
- Jackson `jackson-databind 2.19.2` to parse/build JSON with explicit integer/string types, avoiding arbitrary string concatenation.
- Three **physical queues** on one broker: `lab.contract.raw`, `lab.contract.v2`, `lab.contract.quarantine`.
- An account with send/consume/browse permissions on just those three queues; queues pre-created or auto-created per broker policy.

**Do not use Java serialization `ObjectMessage`** across multiple schema/service versions: Java classpath coupling is too tight, polyglot integration is hard, and deserialization carries security risks. The lab uses JSON `TextMessage` with explicit types; sensitive production data needs independent encryption/redaction policies.

### 7.2. Maven `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>demo.activemq</groupId>
  <artifactId>orderpaid-contract-translator</artifactId>
  <version>1.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.apache.activemq</groupId>
      <artifactId>activemq-client</artifactId>
      <version>5.19.12</version>
    </dependency>
    <dependency>
      <groupId>com.fasterxml.jackson.core</groupId>
      <artifactId>jackson-databind</artifactId>
      <version>2.19.2</version>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.14.1</version>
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

`jackson-databind` pulls in `jackson-core`/`jackson-annotations` from the same version line. In production, manage versions via BOM/dependency management and track security advisories; version pins in the lab are for reproducibility only, not a claim of optimal security at all times.

### 7.3. Code `OrderPaidTranslatorLab.java`

Create `src/main/java/demo/OrderPaidTranslatorLab.java` in a **standalone lab project**. The program supports these commands:

```text
seed-v1 <id>             — send valid V1 payload to raw
seed-v2 <id>             — send valid V2 payload to raw
seed-bad <id>            — send V1 with mistyped amount_minor
translate-one            — receive one message, convert → V2 or quarantine
consume-v2               — verify one message on the canonical queue
consume-quarantine       — verify one quarantined message
```

**Complete Java source** (comments highlight transaction and contract boundaries):

```java
package demo;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.apache.activemq.ActiveMQConnectionFactory;

import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;

import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Iterator;
import java.util.Set;

public final class OrderPaidTranslatorLab {
    private static final ObjectMapper JSON = new ObjectMapper();

    private static final String RAW = "lab.contract.raw";
    private static final String V2 = "lab.contract.v2";
    private static final String QUARANTINE = "lab.contract.quarantine";

    private static final String EVENT_TYPE = "OrderPaid";
    private static final String CONTENT_TYPE = "application/json";

    private record Envelope(int version, String eventId, String body) {}

    private static final class ContractViolation extends Exception {
        final String code;

        ContractViolation(String code) {
            super(code);
            this.code = code;
        }

        ContractViolation(String code, Throwable cause) {
            super(code, cause);
            this.code = code;
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 0) {
            usage();
            return;
        }

        String command = args[0];
        boolean needsId = command.equals("seed-v1")
                || command.equals("seed-v2")
                || command.equals("seed-bad");

        if ((needsId && args.length != 2)
                || (!needsId && args.length != 1)) {
            usage();
            return;
        }

        String url = System.getenv().getOrDefault(
                "BROKER_URL", "tcp://127.0.0.1:61616");
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");
        if (user != null && !user.isBlank() && password == null) {
            throw new IllegalArgumentException(
                    "BROKER_PASSWORD required when BROKER_USER is set");
        }

        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        Connection connection =
                user == null || user.isBlank()
                        ? factory.createConnection()
                        : factory.createConnection(user, password);
        try {
            connection.start();
            switch (command) {
                case "seed-v1" ->
                        seed(connection, validateId(args[1]), "v1");
                case "seed-v2" ->
                        seed(connection, validateId(args[1]), "v2");
                case "seed-bad" ->
                        seed(connection, validateId(args[1]), "bad");
                case "translate-one" -> translateOne(connection);
                case "consume-v2" -> consumeOne(connection, V2);
                case "consume-quarantine" ->
                        consumeOne(connection, QUARANTINE);
                default -> usage();
            }
        } finally {
            connection.close();
        }
    }

    private static String validateId(String id) {
        if (!id.matches("[A-Za-z0-9_-]{1,40}")) {
            throw new IllegalArgumentException(
                    "id must be 1..40 letters/digits/_/-");
        }
        return id;
    }

    // Producer simulates both versions and a malformed message.
    private static void seed(Connection connection, String id,
                             String kind) throws Exception {
        int version = kind.equals("v2") ? 2 : 1;
        ObjectNode root = JSON.createObjectNode();

        if (version == 1) {
            root.put("order_id", "O-" + id);
            if (kind.equals("bad")) {
                root.put("amount_minor", "wrong-type");
            } else {
                root.put("amount_minor", 2599L);
            }
            root.put("currency_code", "USD");
            root.put("paid_at", "2026-11-17T08:30:00Z");
        } else {
            root.put("orderId", "O-" + id);
            ObjectNode payment = root.putObject("payment");
            payment.put("minorUnits", 2599L);
            payment.put("currency", "USD");
            root.put("occurredAt", "2026-11-17T08:30:00Z");
        }

        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        try {
            Queue raw = session.createQueue(RAW);
            MessageProducer producer = session.createProducer(raw);
            try {
                producer.setDeliveryMode(DeliveryMode.PERSISTENT);
                TextMessage message = session.createTextMessage(
                        JSON.writeValueAsString(root));

                message.setStringProperty("eventType", EVENT_TYPE);
                message.setIntProperty("schemaVersion", version);
                message.setStringProperty("eventId", "evt-" + id);
                message.setStringProperty("contentType", CONTENT_TYPE);
                message.setStringProperty("traceId", "trace-" + id);
                message.setJMSCorrelationID("order-" + id);

                producer.send(message);
                session.commit();

                System.out.println("SEEDED kind=" + kind
                        + " eventId=evt-" + id
                        + " JMSMessageID=" + message.getJMSMessageID());
            } finally {
                producer.close();
            }
        } catch (Exception error) {
            rollbackQuietly(session, error);
            throw error;
        } finally {
            session.close();
        }
    }

    // One source message -> one V2 OR quarantine message.
    // All receive/send operations use the SAME transacted Session.
    private static void translateOne(Connection connection)
            throws Exception {
        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);

        try {
            MessageConsumer consumer =
                    session.createConsumer(session.createQueue(RAW));
            MessageProducer output =
                    session.createProducer(session.createQueue(V2));
            MessageProducer quarantine =
                    session.createProducer(
                            session.createQueue(QUARANTINE));

            try {
                Message source = consumer.receive(5000L);
                if (source == null) {
                    session.rollback();
                    System.out.println("NO_RAW_MESSAGE");
                    return;
                }

                try {
                    Envelope envelope = readEnvelope(source);
                    String canonical = toCanonicalV2(
                            envelope.version(), envelope.body());

                    TextMessage mapped =
                            session.createTextMessage(canonical);
                    mapped.setStringProperty("eventType", EVENT_TYPE);
                    mapped.setStringProperty("contentType", CONTENT_TYPE);
                    mapped.setStringProperty(
                            "eventId", envelope.eventId());
                    mapped.setIntProperty("schemaVersion", 2);
                    mapped.setIntProperty(
                            "sourceSchemaVersion", envelope.version());
                    String originalMessageId = source.getJMSMessageID();
                    if (originalMessageId != null) {
                        mapped.setStringProperty(
                                "originalJmsMessageId",
                                originalMessageId);
                    }

                    if (source.propertyExists("traceId")) {
                        Object trace = source.getObjectProperty("traceId");
                        if (trace instanceof String value) {
                            mapped.setStringProperty("traceId", value);
                        }
                    }
                    String correlationId =
                            source.getJMSCorrelationID();
                    if (correlationId != null) {
                        mapped.setJMSCorrelationID(correlationId);
                    }

                    // Preserve priority and remaining expiration.
                    // Do NOT reset TTL to a full new value.
                    sendPreservingDeadline(source, output, mapped);

                    session.commit();
                    System.out.println("TRANSLATED eventId="
                            + envelope.eventId()
                            + " v" + envelope.version() + " -> v2"
                            + " inputMessageId="
                            + source.getJMSMessageID());
                } catch (ContractViolation invalid) {
                    // Only determinable CONTRACT violations go to
                    // quarantine. JMS/network errors roll back.
                    String rawBody = source instanceof TextMessage text
                            ? text.getText()
                            : "<NON_TEXT_MESSAGE>";

                    // Lab keeps raw body for inspection. Production
                    // must apply redaction/encryption and retention.
                    TextMessage rejected =
                            session.createTextMessage(rawBody);
                    rejected.setStringProperty(
                            "errorCode", invalid.code);

                    String originalId = source.getJMSMessageID();
                    if (originalId != null) {
                        rejected.setStringProperty(
                                "originalJmsMessageId", originalId);
                    }
                    if (source.propertyExists("eventId")) {
                        Object originalEventId =
                                source.getObjectProperty("eventId");
                        if (originalEventId instanceof String value) {
                            rejected.setStringProperty("eventId", value);
                        }
                    }

                    quarantine.send(rejected,
                            DeliveryMode.PERSISTENT, 4, 0L);
                    session.commit(); // raw ack + quarantine send
                    System.out.println("QUARANTINED code="
                            + invalid.code);
                }
            } finally {
                quarantine.close();
                output.close();
                consumer.close();
            }
        } catch (Exception error) {
            rollbackQuietly(session, error);
            throw error;
        } finally {
            session.close();
        }
    }

    private static Envelope readEnvelope(Message source)
            throws JMSException, ContractViolation {
        if (!(source instanceof TextMessage textMessage)) {
            throw new ContractViolation("UNSUPPORTED_JMS_BODY");
        }

        Object version = source.getObjectProperty("schemaVersion");
        if (!(version instanceof Integer v)) {
            throw new ContractViolation("INVALID_VERSION_PROPERTY");
        }
        if (v != 1 && v != 2) {
            throw new ContractViolation("UNSUPPORTED_SCHEMA_VERSION");
        }
        Object eventType = source.getObjectProperty("eventType");
        if (!(eventType instanceof String eventTypeName)
                || !EVENT_TYPE.equals(eventTypeName)) {
            throw new ContractViolation("INVALID_EVENT_TYPE");
        }
        Object contentType = source.getObjectProperty("contentType");
        if (!(contentType instanceof String contentTypeName)
                || !CONTENT_TYPE.equals(contentTypeName)) {
            throw new ContractViolation("INVALID_CONTENT_TYPE");
        }
        Object eventIdProperty = source.getObjectProperty("eventId");
        if (!(eventIdProperty instanceof String eventId)
                || eventId.isBlank() || eventId.length() > 128) {
            throw new ContractViolation("INVALID_EVENT_ID");
        }

        String body = textMessage.getText();
        if (body == null || body.isBlank() || body.length() > 65536) {
            throw new ContractViolation("INVALID_BODY_SIZE");
        }
        return new Envelope(v, eventId, body);
    }

    private static String toCanonicalV2(int version, String body)
            throws ContractViolation {
        try {
            JsonNode parsed = JSON.readTree(body);
            ObjectNode target;

            if (version == 1) {
                requireExactKeys(parsed,
                        "order_id", "amount_minor",
                        "currency_code", "paid_at");

                String orderId = requiredString(parsed, "order_id");
                long minor = positiveLong(parsed, "amount_minor");
                String currency = currencyCode(
                        requiredString(parsed, "currency_code"));
                String paidAt = utcInstant(
                        requiredString(parsed, "paid_at"));

                target = JSON.createObjectNode();
                target.put("orderId", orderId);
                ObjectNode payment = target.putObject("payment");
                payment.put("minorUnits", minor);
                payment.put("currency", currency);
                target.put("occurredAt", paidAt);
            } else if (version == 2) {
                requireExactKeys(parsed,
                        "orderId", "payment", "occurredAt");
                requiredString(parsed, "orderId");

                JsonNode payment = parsed.get("payment");
                requireExactKeys(payment, "minorUnits", "currency");
                positiveLong(payment, "minorUnits");
                currencyCode(requiredString(payment, "currency"));
                utcInstant(requiredString(parsed, "occurredAt"));

                // V2 -> V2: validate, preserve semantic content;
                // reserialization may change whitespace.
                target = (ObjectNode) parsed.deepCopy();
            } else {
                throw new ContractViolation(
                        "UNSUPPORTED_SCHEMA_VERSION");
            }

            return JSON.writeValueAsString(target);
        } catch (JsonProcessingException error) {
            throw new ContractViolation("INVALID_JSON", error);
        }
    }

    private static void requireExactKeys(
            JsonNode node, String... expectedFields)
            throws ContractViolation {
        if (node == null || !node.isObject()) {
            throw new ContractViolation("NOT_AN_OBJECT");
        }

        Set<String> missing = new HashSet<>(
                Arrays.asList(expectedFields));
        Iterator<String> fields = node.fieldNames();
        while (fields.hasNext()) {
            String name = fields.next();
            if (!missing.remove(name)) {
                throw new ContractViolation("UNKNOWN_FIELD_" + name);
            }
        }
        if (!missing.isEmpty()) {
            throw new ContractViolation("MISSING_REQUIRED_FIELDS");
        }
    }

    private static String requiredString(JsonNode node, String field)
            throws ContractViolation {
        JsonNode value = node.get(field);
        if (value == null || !value.isTextual()) {
            throw new ContractViolation("INVALID_STRING_" + field);
        }
        String text = value.textValue();
        if (text.isBlank() || text.length() > 128) {
            throw new ContractViolation("INVALID_LENGTH_" + field);
        }
        return text;
    }

    private static long positiveLong(JsonNode node, String field)
            throws ContractViolation {
        JsonNode value = node.get(field);
        if (value == null || !value.isIntegralNumber()
                || !value.canConvertToLong()
                || value.longValue() <= 0L) {
            throw new ContractViolation("INVALID_INTEGER_" + field);
        }
        return value.longValue();
    }

    private static String currencyCode(String currency)
            throws ContractViolation {
        if (!currency.matches("[A-Z]{3}")) {
            throw new ContractViolation("INVALID_CURRENCY_CODE");
        }
        // Production: must also verify ISO 4217 / business allowlist.
        return currency;
    }

    private static String utcInstant(String text)
            throws ContractViolation {
        try {
            return Instant.parse(text).toString();
        } catch (DateTimeParseException error) {
            throw new ContractViolation("INVALID_TIMESTAMP", error);
        }
    }

    private static void sendPreservingDeadline(
            Message source, MessageProducer output, Message mapped)
            throws JMSException, ContractViolation {
        long expiry = source.getJMSExpiration();
        long ttl = 0L;

        if (expiry > 0L) {
            ttl = expiry - System.currentTimeMillis();
            if (ttl <= 0L) {
                throw new ContractViolation("EXPIRED_BEFORE_TRANSLATION");
            }
        }
        // Source priority is still provided by broker/provider;
        // do not copy source JMS headers directly.
        output.send(mapped, DeliveryMode.PERSISTENT,
                source.getJMSPriority(), ttl);
    }

    private static void consumeOne(Connection connection,
                                   String queueName) throws Exception {
        Session session = connection.createSession(
                true, Session.SESSION_TRANSACTED);
        try {
            MessageConsumer consumer = session.createConsumer(
                    session.createQueue(queueName));
            try {
                Message received = consumer.receive(5000L);
                if (received == null) {
                    session.rollback();
                    System.out.println("EMPTY " + queueName);
                    return;
                }

                if (!(received instanceof TextMessage text)) {
                    throw new IllegalStateException(
                            "Expected TextMessage in " + queueName);
                }
                System.out.println("DEST=" + queueName);
                System.out.println("JMSMessageID="
                        + received.getJMSMessageID());
                System.out.println("eventId="
                        + received.getStringProperty("eventId"));
                System.out.println("body=" + text.getText());

                if (V2.equals(queueName)) {
                    // V2 consumer genuinely validates the contract,
                    // never ACKs an empty/malformed payload.
                    Envelope e = readEnvelope(received);
                    if (e.version() != 2) {
                        throw new IllegalStateException(
                                "Canonical queue must contain v2");
                    }
                    toCanonicalV2(2, e.body());
                } else {
                    System.out.println("errorCode="
                            + received.getStringProperty("errorCode"));
                }

                session.commit();
                System.out.println("CONSUMED_COMMITTED");
            } finally {
                consumer.close();
            }
        } catch (Exception error) {
            rollbackQuietly(session, error);
            throw error;
        } finally {
            session.close();
        }
    }

    private static void rollbackQuietly(
            Session session, Exception primary) {
        try {
            session.rollback();
        } catch (JMSException rollbackError) {
            primary.addSuppressed(rollbackError);
        }
    }

    private static void usage() {
        System.out.println("seed-v1 <id>");
        System.out.println("seed-v2 <id>");
        System.out.println("seed-bad <id>");
        System.out.println("translate-one");
        System.out.println("consume-v2");
        System.out.println("consume-quarantine");
    }
}
```

### 7.4. Key decisions in the code

**Only contract violations go to quarantine.** `ContractViolation` is thrown for unknown versions, non-JSON/non-text bodies, mistyped monetary fields, missing/extra fields under the strict rule set, and unparseable timestamps. JMS send failures, `JMSException`, disconnects, permission errors, or unexpected errors are **not** caught as contract violations: the outer path rolls back so the broker handles redelivery.

**Both branches share the same Session.** For valid messages, `commit()` commits input ACK + V2 send. For contract errors, `commit()` commits input ACK + quarantine send. Routing invalid payloads to quarantine is an **intentional outcome**, rather than letting the broker trigger poison-message DLQ automatically.

**One original message, one logical event.** `eventId` is copied to V2; `originalJmsMessageId` is stored for tracing. Do not manually set `JMSMessageID`, `JMSRedelivered`, `JMSXDeliveryCount`, or `JMSTimestamp` on the output message.

**Do not extend TTL by default.** If the source message has a positive `JMSExpiration`, the code computes `ttl=JMSExpiration - now` when sending the output. That **approximately preserves** the validity window instead of granting an extra 60 seconds to an almost-expired message. Even so, send/commit timing and clock skew can cause output to expire earlier; high-SLA systems need an **independent business `deadlineAt`** checked by the consumer. If source `TTL=0`, the example sends output with TTL 0 per the illustrative contract.

**Do not blindly preserve `JMSReplyTo`, vendor-specific scheduling, or selector metadata.** Those fields may point to another destination/request or belong to the old transport message. Copy only fields permitted by the new contract. If request/reply is needed, define explicit `JMSCorrelationID`/`JMSReplyTo` mapping and verify broker ACLs.

**Strict validation is a lab design choice.** `requireExactKeys` intentionally rejects unknown fields to prevent silently dropping data during rename/nesting. For contracts allowing **optional additive fields**, adjust the validator per schema policy, while deciding whether to **keep, drop, or transform** fields and backing that with golden tests.

**Never send both V2 and quarantine for one input.** Exactly one branch is committed. If adding an audit/outbox branch, design separate semantics and retention.

### 7.5. Broker configuration

**ActiveMQ Classic:** in a lab with queue auto-creation enabled, the queue names in the source can be used directly. In production, broker authentication/authorization must grant the translator:

- consume `lab.contract.raw`;
- send `lab.contract.v2`;
- send `lab.contract.quarantine`;
- without needing admin permissions across all destinations.

**Artemis over OpenWire:** the acceptor must allow `OPENWIRE` (if not already enabled), e.g., a line inside existing `<acceptors>`:

```xml
<acceptor name="openwire">tcp://0.0.0.0:61616?protocols=OPENWIRE</acceptor>
```

Do not declare **two acceptors on the same port 61616**; update the existing acceptor or pick another port. Inside `<addresses>` of `etc/broker.xml`, if auto-create is disabled, declare three anycast addresses/queues:

```xml
<address name="lab.contract.raw">
  <anycast>
    <queue name="lab.contract.raw"/>
  </anycast>
</address>

<address name="lab.contract.v2">
  <anycast>
    <queue name="lab.contract.v2"/>
  </anycast>
</address>

<address name="lab.contract.quarantine">
  <anycast>
    <queue name="lab.contract.quarantine"/>
  </anycast>
</address>
```

These are only **fragments inside the corresponding elements**, not a complete broker config file. If the broker already declares those queues/addresses, use the existing declarations without duplicating them. In Artemis using the **native Jakarta client**, update the Maven dependency/source imports and `ConnectionFactory`; the section below clarifies how.

### 7.6. Running the experiment

Bash:

```bash
export BROKER_URL='tcp://127.0.0.1:61616'
export BROKER_USER='labuser'
export BROKER_PASSWORD='lab-only-password'

mvn -q compile exec:java '-Dexec.mainClass=demo.OrderPaidTranslatorLab' '-Dexec.args=seed-v1 caseA'
mvn -q compile exec:java '-Dexec.mainClass=demo.OrderPaidTranslatorLab' '-Dexec.args=seed-v2 caseB'
mvn -q compile exec:java '-Dexec.mainClass=demo.OrderPaidTranslatorLab' '-Dexec.args=seed-bad caseC'
```

PowerShell:

```powershell
$env:BROKER_URL = 'tcp://127.0.0.1:61616'
$env:BROKER_USER = 'labuser'
$env:BROKER_PASSWORD = 'lab-only-password'

mvn -q compile exec:java '-Dexec.mainClass=demo.OrderPaidTranslatorLab' '-Dexec.args=seed-v1 caseA'
mvn -q compile exec:java '-Dexec.mainClass=demo.OrderPaidTranslatorLab' '-Dexec.args=seed-v2 caseB'
mvn -q compile exec:java '-Dexec.mainClass=demo.OrderPaidTranslatorLab' '-Dexec.args=seed-bad caseC'
```

Use **one broker, three empty lab queues, and no other consumers**. After seeding three messages:

```bash
mvn -q compile exec:java '-Dexec.mainClass=demo.OrderPaidTranslatorLab' '-Dexec.args=translate-one'
mvn -q compile exec:java '-Dexec.mainClass=demo.OrderPaidTranslatorLab' '-Dexec.args=translate-one'
mvn -q compile exec:java '-Dexec.mainClass=demo.OrderPaidTranslatorLab' '-Dexec.args=translate-one'

mvn -q compile exec:java '-Dexec.mainClass=demo.OrderPaidTranslatorLab' '-Dexec.args=consume-v2'
mvn -q compile exec:java '-Dexec.mainClass=demo.OrderPaidTranslatorLab' '-Dexec.args=consume-v2'
mvn -q compile exec:java '-Dexec.mainClass=demo.OrderPaidTranslatorLab' '-Dexec.args=consume-quarantine'
```

**Logical** expectations if queues start empty and dispatch order matches seed order:

| Source event | Translator result | Canonical queue | Quarantine queue |
|---|---|---|---|
| `evt-caseA`, valid V1 | `TRANSLATED ... v1 -> v2` | Has V2 with `orderId=O-caseA` | No |
| `evt-caseB`, valid V2 | `TRANSLATED ... v2 -> v2` | Has V2 preserving semantic payload | No |
| `evt-caseC`, V1 with `amount_minor="wrong-type"` | `QUARANTINED code=INVALID_INTEGER_amount_minor` | No | Has source JSON + error metadata |

**Strict receive ordering is not guaranteed** if priority, transactions, other consumers, or custom broker settings exist. What matters is proving the **mapping and overall state**, not a specific log sequence number.

The `consume-v2` output for `evt-caseA` has a body like:

```json
{
  "orderId": "O-caseA",
  "payment": {
    "minorUnits": 2599,
    "currency": "USD"
  },
  "occurredAt": "2026-11-17T08:30:00Z"
}
```

If `consume-quarantine` shows `INVALID_INTEGER_amount_minor`, that is the intended test result. If the raw queue still has messages, check whether the translator returned `NO_RAW_MESSAGE` due to timeout, another worker on the broker, or redelivery delay; do not blame the payload before inspecting logs.

**Quarantine note:** the lab intentionally preserves the **raw message body** for learning visibility. Production must protect personal/financial data with redaction/encryption, restricted read permissions, TTL/retention/size quotas, reprocessing audits, and deletion procedures; never log raw bodies unconditionally.

### 7.7. Separating contract errors from downstream processing errors

If an input parses/validates into a valid V2 message but the canonical consumer hits a database timeout, **do not move that message to schema quarantine**. That is a handler/infra error:

```text
raw → translator → canonical V2 (already valid contract)
                                |
                                v
                       consumer V2 / DB timeout
                                |
                        rollback/retry → DLQ
```

Quarantine at the translator is for **schema/contract defects**; downstream DLQ is for **delivery/processing defects**. The two queues may need different runbooks and owners. Do not merge "schema mismatch" metrics with "DB down".

## 8. Swapping clients between Classic and Artemis without changing schema rules

The lab code uses:

```java
org.apache.activemq.ActiveMQConnectionFactory
javax.jms.*
```

With **Artemis native Jakarta JMS** (JMS 3.x), coordinates and namespaces differ:

```xml
<dependency>
  <groupId>org.apache.artemis</groupId>
  <artifactId>artemis-jakarta-client</artifactId>
  <version>2.57.0</version>
</dependency>
```

```java
import jakarta.jms.Connection;
import jakarta.jms.Session;
import jakarta.jms.Message;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
    new ActiveMQConnectionFactory(
            "tcp://127.0.0.1:61616", "labuser", "password-from-secret");

// Connection/Session/Queue/MessageProducer semantics are analogous,
// but imports and ConnectionFactory differ from Classic javax.jms.
```

**You cannot** keep Java `javax.jms` imports and merely swap the dependency to `artemis-jakarta-client`. If you want to stay on `javax.jms` with Artemis, use `artemis-jms-client` of the same version instead of the Jakarta artifact. When migrating brokers, run real contract tests because provider-specific headers, expiry, selectors, DLQs, and destination auto-create behave differently.

**The business translator should depend on schemas, not deeply on the provider.** `toCanonicalV2` can be extracted into a library/domain module taking only JSON and version; the JMS adapter layer handles receive/send, transactions, retries, authentication, and metrics. This lets you unit-test pure mapping without a broker.

## 9. Testing transformations: golden fixtures and property tests

### 9.1. A golden fixture must include both input and expected output

```json
{
  "inputVersion": 1,
  "input": {
    "order_id": "O-101",
    "amount_minor": 2599,
    "currency_code": "USD",
    "paid_at": "2026-11-17T15:30:00+07:00"
  },
  "expectedVersion": 2,
  "expected": {
    "orderId": "O-101",
    "payment": {
      "minorUnits": 2599,
      "currency": "USD"
    },
    "occurredAt": "2026-11-17T08:30:00Z"
  }
}
```

When writing Jackson tests, compare **JSON trees/semantic values**, not byte-by-byte, because whitespace or property ordering can vary. If producer/consumer digitally sign payloads at the byte level, design dedicated canonical serialization/signing instead of calling `ObjectMapper` and expecting identical bytes.

### 9.2. Required test cases

| Test group | Input | Expected result |
|---|---|---|
| Happy path V1 | All of `order_id, amount_minor, currency_code, paid_at` | V2 with exact amount/instant |
| V2 pass-through | Valid V2 payload | Still valid V2, no ambiguous defaults added |
| Missing field | V1 missing `amount_minor` | Quarantine `MISSING_REQUIRED_FIELDS` |
| Wrong type | `amount_minor="2599"` as String instead of integer | Quarantine, no silent coercion |
| Numeric overflow | `amount_minor` larger than Java long | Quarantine, no wraparound |
| Negative/zero amount | `amount_minor<=0` | Quarantine per lab OrderPaid contract |
| Time without timezone | `paid_at="2026-11-17 15:30:00"` | Reject due to missing explicit offset |
| Timezone normalization | `+07:00` to UTC | Preserves exact instant |
| Unknown version | `schemaVersion=99` | Quarantine/unknown-version policy |
| Unknown field | `surpriseField` outside schema | Reject per strict lab policy |
| Unknown event type | `eventType="OrderCancelled"` | Reject; do not map as OrderPaid |
| Duplicate event | Two JMS messages with same `eventId` | Consumer/inbox does not run side effects twice |
| JMS send fault | Broker rejects output destination | **Rollback**, input redelivered; not quarantined |
| Crash before commit | Receive+send without commit | No committed output; input eligible for redelivery |
| Crash during commit | Response lost | Outcome may be unknown; verify broker state/idempotency |
| TTL near expiry | Message has very little TTL left | Do not auto-renew; observe expiry path |
| Cross-broker migration | Raw broker A → canonical broker B | **Do not** assume a single local JMS transaction |

### 9.3. Separating pure mapping from JMS integration tests

A helper can be tested without a broker:

```java
// JUnit pseudocode in the same package/test module:
String out = OrderPaidTransformer.toCanonicalV2(1, rawV1);
JsonNode actual = new ObjectMapper().readTree(out);

assertEquals("O-101", actual.get("orderId").asText());
assertEquals(2599L,
    actual.path("payment").path("minorUnits").longValue());
assertEquals("2026-11-17T08:30:00Z",
    actual.get("occurredAt").asText());
```

The snippet above is **pseudocode** referencing an `OrderPaidTransformer` extracted from the lab's `toCanonicalV2`, not an existing public method in the Java file above. To run real tests, extract the converter into a package-visible/public class or place tests in the same top-level package, add JUnit 5 and assertion dependencies. Do not claim tests have run based solely on a snippet.

Integration tests against a dedicated broker must also prove **raw is ACKed and canonical is sent in the same transaction**, as well as **quarantine is committed atomically with input ACK**. Mapping unit tests cannot verify JMS transactions.

## 10. Zero-downtime rollout roadmap for new versions

### 10.1. Four recommended phases

**Phase 1 — Inventory & contract freeze**

- List all existing **producer versions** and **consumer versions**.
- Document schema ID/version, owner, semantics, and change history; store redacted golden samples.
- Inspect queue backlogs, TTLs, DLQs, and **existing V1 messages**.
- Define invariants: stable `eventId`, minor currency units, currency code, offset-aware timestamps, idempotency.

**Phase 2 — Deploy new consumers first, keeping compatibility**

- V2 consumers read from the canonical queue or include an internal V1+V2 upcaster.
- Ensure the translator accepts V1/V2, outputs V2, and quarantines unknown versions.
- Add metrics by source version; test against a real broker and verify rollback.
- Prepare a rollback plan: keep old consumers long enough, avoiding dual consumption with duplicate business side effects unless deduplication is in place.

**Phase 3 — Gradually migrate producers to V2**

- Legacy V1 producers continue flowing through the translator.
- New producers send V2. Both preserve `eventId` and the business contract.
- Monitor `sourceSchemaVersion` distribution daily.
- If a producer unexpectedly starts emitting V3, the translator **must not guess it as V2**; quarantine it and alert the owner.

**Phase 4 — Drain V1 and retire the adapter safely**

- Remove the V1 converter only when **zero** V1 producers, V1 backlogs, V1 DLQs needing replay, scheduled V1 messages, or disaster recovery snapshots with V1 messages remain.
- Publish a sunset schedule and test V1 replay before deleting code.
- Keep backward-compatibility artifacts/rollback paths if environments retain long-lived snapshots.
- Do not delete old raw queues or switch aliases before draining/reconciling messages.

### 10.2. Dual-write/dual-consume is not safe by default

A rushed migration plan:

```text
Producer sends the same logical event to old queue and new queue.
Old consumer runs.
New consumer runs.
→ The same orderId may be billed/shipped twice.
```

If forced to dual-publish, define one of these strategies:

- Only one consumer path is allowed to create side effects; the other runs **shadow validation**.
- Both have inbox/unique constraints keyed by **the same business key/occurrence**, not JMS ID.
- A transactional outbox ensures eventual publishing with idempotent retries.
- Use a cutover flag/generation and measure mismatches before enabling the new path.

**Message versioning does not require dual-publishing.** One canonical queue behind a translator is usually easier to control during an upgrade with heterogeneous producers.

## 11. Quarantine, DLQ, and errors that must be classified separately

| Error type | Example | Appropriate handling | Why |
|---|---|---|---|
| **Malformed JSON** | `"{bad"` | Quarantine; ACK source only after invalid record is safely stored | Retrying forever will not fix broken JSON |
| **Unsupported schema version** | V99 when translator only knows V1/V2 | Quarantine + alert producer team | Do not guess compatibility |
| **Semantic violation** | Negative amount, timezone-less timestamp | Quarantine or investigate upstream | Message parses syntactically but violates contract |
| **Transient broker/storage failure** | Output queue temporarily unavailable, broker restart | **Rollback/retry**, do not contract-quarantine | The payload itself may be completely valid |
| **Destination authorization failure** | Translator lacks send permission on canonical | Fail/rollback + page ops | Moving all messages to quarantine hides an ACL outage |
| **Translator programming bug** | `NullPointerException` in mapper | Rollback, monitor retry/DLQ, and fix code | Do not mislabel bugs as data errors |
| **Downstream DB timeout** | V2 consumer hits SQL timeout | Consumer rollback, redelivery per policy | Unrelated to schema translation |
| **Late/expired message** | TTL nearly exhausted in raw queue | Apply deadline/expiry policy and reconcile | Do not extend expired obligations by resetting TTL |
| **Repeated business event** | Same `eventId` published twice by producer | Consumer/inbox dedup | Schema is valid, though delivery may be duplicated |

**Quarantine** is a business destination for **classifiable contract violations**. **DLQ** is where the broker can move messages after repeated delivery failures, per redelivery/dead-letter policy. Even though both require triage, **do not mix their semantics**.

### 11.1. What should be stored in quarantine?

At minimum:

```text
errorCode
eventId (if readable)
originalJmsMessageId
sourceDestination
schemaVersion (if readable)
eventType (if readable)
observedAt
translatorVersion
payload checksum
payload reference or raw payload per privacy/retention policy
```

Do not freely log raw payment/customer payloads: quarantine specifically holds malformed/unpredictable messages that may contain PII outside standard fields. Cap message size, access permissions, and retention; establish an operator-approved replay workflow.

### 11.2. Replaying after fixing the converter

A sound procedure:

1. Identify the root cause and upgrade the converter with a golden test.
2. Fetch the original payload (or safe reference) from quarantine.
3. Replay into the **raw queue** with the **old `eventId`** and proper schema metadata—never change the business ID.
4. Record `replayBatchId`/operator/reason in audit storage (and properties when appropriate).
5. Verify **downstream idempotency** before allowing side effects.
6. Acknowledge/delete the quarantine record per runbook only after the replay is durably persisted.

**A dangerous mistake:** if an admin app reads quarantine, sends raw back to another input broker, and ACKs quarantine in two separate local transactions, a crash in between can lose or duplicate the replay. Use a single broker/session transaction where possible, or outbox/idempotency for cross-broker replay.

## 12. Monitoring and ownership for message translation

| Metric | Meaning | Recommended threshold / alert |
|---|---|---|
| `translator_input_total{version}` | Count of V1/V2 messages received | Detect legacy producers still active |
| `translator_success_total{sourceVersion}` | Successful translations | Success rate drop after deploy |
| `translator_quarantine_total{errorCode}` | Contract violations | Alert immediately when unknown-version spikes |
| `translator_retry_total{reason}` | Broker/runtime errors causing rollback | Separate infra from data issues |
| `translator_latency_ms` | Parse+map+send+commit | p95/p99 and SLO |
| `raw_queue_oldest_age` | Pre-translation backlog | Delays can cause TTL expiry |
| `v2_queue_oldest_age` | Downstream backlog | Are V2 consumers keeping up? |
| `quarantine_queue_depth` | Untriaged invalid records | Retention, ownership, DLQ growth |
| `translation_duplicate_detected` | Duplicate `eventId` after input/replay | Producer retries or outbox duplicates |
| `schema_version_unknown_total` | Producer emitted unsupported version | Enforce version rollout policy |

Do not put `eventId` or `orderId` into **metric labels** due to unbounded cardinality; put them in structured logs/traces with redaction and retention, while metrics use bounded labels like `eventType`, `schemaVersion`, and `errorCode`.

### 12.1. Least-privilege permissions

- Raw producer: `send` raw only, no `consume` on quarantine.
- Translator: `consume` raw, `send` canonical/quarantine, plus read access needed for schema metadata.
- V2 consumer: `consume` canonical; **never** read quarantine containing raw payloads.
- Quarantine ops: dedicated group, restricted permissions, audited replay operations.
- Do not grant broker admin to all apps; use TLS, secret management, and network policies for connectors.

Classic and Artemis declare roles/ACLs differently; include permission requirements in architecture diagrams before deployment rather than treating a `DestinationResolver` or Java API snippet as security.

## 13. Subtle schema conversion pitfalls

### 13.1. Do not rely on `getBody()` / casting the wrong JMS message type

A `TextMessage` holding a JSON string differs from a `BytesMessage` holding JSON bytes. If consumer code casts every `Message` to `TextMessage`, it can throw `ClassCastException` or lose data. The lab checks `instanceof TextMessage` and quarantines other types.

If supporting Avro/Protobuf, build a **decoder selected by `contentType`/schema ID**; never silently decode bytes to String using the platform default charset. JSON text sent via `TextMessage` does not require guessing byte encoding in the application.

### 13.2. Mapping money through `double`

**Wrong:**

```java
double amount = json.get("amount_minor").asDouble() / 100.0;
```

Bug: `double` cannot represent many decimal fractions accurately, and 100 is not the minor-unit divisor for every currency. **Right for this lesson's contract:** preserve `long minorUnits`, validate range, currency code, and business rules.

### 13.3. Believing a lenient parser means compatible

A consumer can ignore a new field and parse successfully, yet if that field is `refundStatus="REVERSED"`, an old consumer might go ahead and fulfill a canceled order. Compatibility checks must cover **semantic invariants**, not just "JSON deserialized successfully".

### 13.4. Keeping the old message's `JMSMessageID` or delivery count

After publishing V2, the new message must carry a provider-assigned `JMSMessageID`. The new message's `JMSRedelivered` is normally `false` because it is a new delivery, even if the raw input was redelivered 5 times. For forensics, attach `originalJmsMessageId` **as an application property**; do not spoof provider headers.

### 13.5. Not seeing new fields on a topic is not necessarily a converter bug

With a Topic, a subscription might be non-durable and offline when the event was published; or the publisher might send to a Topic while the consumer listens on a Queue with the same name. Diagnostics must distinguish **schema conversion errors** from **destination/routing/subscription errors**.

### 13.6. Using a converter to rename a broker destination and forgetting the old backlog

A logical alias from `raw.v1` to `raw.v2` does not automatically move 10,000 messages sitting in the old queue. Manage drain/bridge/cutover and idempotency explicitly. Renaming a queue/topic does not rewrite stored messages.

### 13.7. Message expires during translation

If the source has a short TTL and the translator backlog is slow, remaining time may be near zero. Copying the producer's original TTL onto V2 **unintentionally extends the business window**, when the original message was about to expire. Use `JMSExpiration` or an explicit `deadlineAt` to decide; if data is already overdue, route to an expired/reconciliation path per business contract rather than re-emitting as a fresh event.

### 13.8. Mappers with non-idempotent side effects

If a converter must call an external service to enrich data, crashing after enrichment but before JMS commit can invoke that external API **a second time**. "Same JMS transaction" does not cover external HTTP/SQL calls. Use caching/idempotent enrichment, an outbox, or **separate deterministic pure mapping from enrichment**.

## 14. Practice exercises with answers

### Exercise 1 — Adding a required field

V3 adds a required `paymentProviderTransactionId`, which V1 payloads lack. Should the translator set `"unknown"` automatically and publish V3 as valid?

**Answer:** No, unless the contract formally defines `unknown` as a valid value with explicit semantics. Options include making the field optional, enriching from an authoritative source, quarantining, or keeping the older version.

### Exercise 2 — Currency conversion

V1 has `amount_minor=1250` and `currency_code="JPY"`; code computes `amount_minor/100` and outputs V2 `majorUnits=12.5`. What is wrong?

**Answer:** `amount_minor` is in the currency's smallest unit; JPY normally has no minor decimals, so dividing by 100 is **semantically wrong**. The lesson uses `payment.minorUnits=1250`, preserving the integer and currency without converting to float.

### Exercise 3 — Old and new producers sending interleaved

The raw queue contains V1/V2; the canonical consumer understands only V2. Should the canonical consumer check V1 itself, or put a translator in front?

**Answer:** Both can be valid; with multiple consumers and a desire for centralized version management, placing a translator/upcaster before the canonical queue is usually easier to test and roll out. Ensure `schemaVersion`, idempotency, and error paths.

### Exercise 4 — Schema-invalid input caught and rolled back

V1 sends `amount_minor="abc"`. The handler rolls back infinitely and eventually sends it to the broker DLQ. What is a better option?

**Answer:** Classify permanent contract violations clearly and **quarantine the raw payload + `errorCode`** in the same local JMS transaction as the input ACK; do not retry unfixable errors. Broker/network failures still roll back.

### Exercise 5 — Two Sessions, two commits

The translator receives raw on `Session A` and sends V2 on `Session B`, committing B first and then crashing before committing A. What happens?

**Answer:** V2 has been sent while raw is unacknowledged, so redelivery can emit V2 a second time. Use **the same Session** for both receive/send within one broker transaction domain; still enforce downstream idempotency.

### Exercise 6 — Spoofed schema header

A producer sends V1 JSON with `schemaVersion=2`. The upcaster validates V2 and finds missing fields. Should it "guess" V1 based on `order_id`?

**Answer:** Do not guess versions in a system with explicit contracts, as that causes ambiguous mapping and hides producer bugs. Quarantine as `INVALID_CONTRACT` or apply a formal rule only if part of an explicit migration plan.

### Exercise 7 — Translating across two brokers

Raw is on ActiveMQ Classic and canonical is on Artemis. Can a single JMS Session on Classic commit the receive and the Artemis send atomically?

**Answer:** No. The two brokers have separate transaction managers. You need a bridge/outbox/inbox with idempotency or proper XA/JTA; design and test failure windows explicitly.

### Exercise 8 — Preserving TTL

Raw has `JMSExpiration` with only 1 second remaining, and mapping takes 0.8 seconds. What goes wrong if output is sent with TTL=60 seconds?

**Answer:** You extended the message's lifetime by nearly 60 seconds without business contract approval. Use remaining TTL or `deadlineAt`; handle overdue messages explicitly and reconcile.

### Exercise 9 — JSON Schema passes but business rules fail

A V2 payload has `currency="XXX"` and `minorUnits=500`; the schema only checks a 3-uppercase-letter regex. Is it guaranteed valid for the payment contract?

**Answer:** No. A regex checks **shape**, not whether the currency is valid/permitted. You need an ISO 4217/business allowlist along with other invariants.

### Exercise 10 — Reprocessing from quarantine

After fixing the converter, an operator republishes the failed message to raw. Should a new `eventId` be generated to "avoid duplicates"?

**Answer:** No: it is still the **same logical event**, so preserve the old `eventId` for downstream deduplication. Use a separate `replayBatchId` to audit the replay run.

## 15. Acceptance checklist

- [ ] I have V1/V2 documentation describing **field-by-field mapping and semantics**.
- [ ] I keep amounts in minor units as integer/long, without arbitrary `double` conversion.
- [ ] I validate timestamps have timezones and normalize to the exact UTC instant.
- [ ] I distinguish `eventId` (logical event) from `JMSMessageID` (transport instance).
- [ ] I do not copy `JMSRedelivered`, `JMSXDeliveryCount`, or vendor-specific scheduling properties to output.
- [ ] I chose a translation location with a clear owner and rollout/rollback capability.
- [ ] I separate permanent contract errors from infrastructure errors to decide between quarantine and rollback.
- [ ] I use the same transacted Session for receive+publish when source and target share one broker.
- [ ] I understand local transaction limits when databases and multiple brokers participate.
- [ ] I do not silently reset TTL/deadlines when republishing messages.
- [ ] I have golden fixtures for V1→V2 plus tests for unknown versions, invalid numbers/timestamps, and extra fields.
- [ ] I test input ACK + output/quarantine send with broker integration tests.
- [ ] I measure source version ratios, quarantine counts, backlog age, and mapping errors.
- [ ] I have schema governance, a V1 sunset schedule, and a plan for V1 backlogs/DLQs.
- [ ] I have downstream business idempotency/inbox and an audited replay procedure.
- [ ] I do not expose sensitive quarantine payloads in logs, dashboards, or shared accounts.

## 16. Summary of engineering decisions

**Message transformation is a stateful delivery contract boundary**, not just a JSON field-renaming function:

1. **Identify version and event type** from agreed envelope metadata; do not guess from queue names.
2. **Validate before mapping**; preserve monetary units, timestamp semantics, and logical `eventId`.
3. **Canonicalize** supported versions to V2 so downstream services do not carry V1 compatibility code indefinitely.
4. **Same Session, same broker** for `receive → send → commit`, including routing contract errors to quarantine; avoid two non-atomic local commits.
5. **Never turn infrastructure errors into data errors.** Broker/connection failures require rollback and retry; schema violations require monitored quarantine.
6. **Business recovery relies on `eventId`/idempotency**; JMS message ID, redelivery count, and TTL must be handled properly during forwarding.
7. **Roll out by version and contract**, not simply renaming queues or setting parsers to lenient.

## 17. References

- [Jakarta Messaging 3.1 — Message API](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/message) — JMS headers/properties, message body, expiration, correlation, and provider-owned fields.
- [Jakarta Messaging 3.1 — Session API](https://jakarta.ee/specifications/messaging/3.1/apidocs/jakarta.messaging/jakarta/jms/session) — local transactions, `commit`, `rollback`, send/receive scope.
- [Jakarta Messaging Specification 3.1](https://jakarta.ee/specifications/messaging/3.1/jakarta-messaging-spec-3.1.html) — JMS message, transaction, and delivery semantics.
- [Apache ActiveMQ Classic 5.19.12 Release](https://activemq.apache.org/components/classic/download/classic-05-19-12) — Classic client version used in the lab.
- [Apache ActiveMQ Classic — Message Redelivery and DLQ Handling](https://activemq.apache.org/components/classic/documentation/message-redelivery-and-dlq-handling) — retry/DLQ vs. contract quarantine.
- [Apache ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html) — anycast/multicast, physical queue topology.
- [Apache ActiveMQ Artemis — Transformers](https://artemis.apache.org/components/artemis/documentation/latest/transformers) — broker-side transformers for diverts/bridges.
- [Apache ActiveMQ Classic — Message Transformation](https://activemq.apache.org/components/classic/documentation/message-transformation) — client `MessageTransformer` and extension points.
- [Apache ActiveMQ Artemis — Core Client](https://artemis.apache.org/components/artemis/documentation/latest/core.html) — Session local transactions and XA at the Artemis Core layer.
- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12) — schema/validation description and vocabularies.
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259) — JSON syntax, numbers, and strings.
- [Maven Central — jackson-databind 2.19.2](https://central.sonatype.com/artifact/com.fasterxml.jackson.core/jackson-databind/2.19.2) — Jackson dependency used in the lab.
