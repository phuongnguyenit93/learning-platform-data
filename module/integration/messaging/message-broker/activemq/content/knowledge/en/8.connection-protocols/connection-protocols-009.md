# Comparing Data Types, Headers, and Acknowledgments Across Protocols

> **Chapter:** Connection Protocols  
> **Technology:** Apache ActiveMQ Artemis; comparing Core/JMS, AMQP 1.0, STOMP, and MQTT across the ActiveMQ Classic/Artemis ecosystem.  
> **Focus:** A message arriving at the right place **does not mean** its payload, headers, and acknowledgment mechanism preserve their original semantics.

## 1. Objective and Real-World Problem

A Java service uses the **Artemis JMS client** to publish `OrderCreated`. Consumers may be a Java app using **AMQP 1.0**, a worker using **STOMP 1.2**, or a device using **MQTT**. They can all connect to the same Artemis broker, yet they do not necessarily share body encoding conventions, header names, or message acknowledgment mechanics.

After this lesson, you can:

1. Distinguish **JMS/Jakarta Messaging as an API** from **Core, AMQP, OpenWire, STOMP, and MQTT as wire connection protocols**.
2. Identify which data exchanges reliably across clients and which requires a dedicated **payload/header contract**.
3. Compare acknowledgment/settlement across JMS, AMQP, STOMP, and MQTT without confusing transport confirmation with business completion.
4. Configure Artemis acceptors and an **explicit anycast queue** to inspect the exact same message across clients speaking different protocols.
5. Execute **Java Core/JMS producer → AMQP/JMS consumer** and **Java Core/JMS producer → STOMP manual-ACK consumer** scenarios, verifying data types, identifiers, and redelivery.

Suppose order `ORD-1042` must be processed exactly once in business terms. The producer constructs a JSON payload and metadata for observation:

~~~json
{
  "schemaVersion": 1,
  "eventId": "evt-1042",
  "eventType": "OrderCreated",
  "orderId": "ORD-1042",
  "amount": 1500,
  "currency": "VND"
}
~~~

A consumer must read `eventId`, interpret `amount` accurately, acknowledge only after work finishes, and handle redelivery from the broker. If one client sees `amount` as an integer while another sees only the string `"1500"`, selectors or numeric comparisons can produce different results.

## 2. Four Layers to Reconcile Before Connecting Two Systems

A message traversing Artemis can be understood across four layers:

~~~mermaid
flowchart LR
    A[Application A] -->|JMS API| C[Artemis Core client]
    C -->|CORE protocol| B[(Artemis broker)]
    B -->|AMQP 1.0| D[AMQP provider]
    D -->|JMS API| E[Application B]
    B -->|STOMP 1.2| F[STOMP worker]
    B -->|MQTT| G[MQTT client]
~~~

- **Application API:** `jakarta.jms.Message`, `TextMessage`, `BytesMessage`, `JMSContext.commit()`… are the contract Java code invokes.
- **Wire protocol:** Core, AMQP 1.0, OpenWire, STOMP, or MQTT is what clients actually transmit over TCP/TLS/WebSocket as supported.
- **Broker representation and routing:** Artemis receives, stores, converts if needed, and routes to addresses/queues. Using identical destination names does not guarantee every client picks the same routing type.
- **Business logic:** the application decodes the payload, validates the schema, processes idempotently, and confirms via the client's mechanism.

**Never equate "uses JMS" with "uses the same protocol."** The Artemis JMS client connects via Core; the Apache Qpid JMS client can expose the **exact same Jakarta JMS interface** while actually speaking **AMQP 1.0**. Both sides calling `JMSContext.createConsumer()` does not mean protocol frames, header mappings, or transaction handling behave identically below the API layer.

### Orientation Matrix

| Connected Peer | Application Call Style | Typical Wire Payload | Protocol/Client-Level Confirmation |
|---|---|---|---|
| **Artemis Core client** | Artemis Core API or Artemis JMS/Jakarta client | Artemis Core message | JMS ACK/commit or Core consumer ACK |
| **OpenWire client** | ActiveMQ Classic JMS client | OpenWire commands/messages | JMS ACK/transactions encoded by client via OpenWire |
| **AMQP 1.0 client** | Native AMQP or Qpid JMS | AMQP message with `header/properties/application-properties/body` | Delivery state/disposition and settlement; Qpid JMS maps to ACK/commit |
| **STOMP client** | `SEND/SUBSCRIBE/MESSAGE/ACK/NACK` frames | Text headers and byte body | `ack:auto`, `client`, or `client-individual`; `ACK/NACK` when manual |
| **MQTT client** | MQTT publish/subscribe API | Topic + byte payload + protocol metadata | QoS 0/1/2, `PUBACK/PUBREC/PUBREL/PUBCOMP` packets per QoS level |

Artemis can support multiple protocols, yet **enabled acceptor protocols, broker version, client libraries, and destination mode** decide which scenarios work. Never assume every header or ACK behavior passes unchanged across all rows of this table.

## 3. Payloads: The Easiest Thing to Read, and the Easiest to Misinterpret

### 3.1. Text, Bytes, Map, and Object Are Not Equivalent

| Type on a JMS Producer | Purpose | When Read by a Different-Protocol Client |
|---|---|---|
| `TextMessage` | Character string, often JSON/XML/text | May appear as an AMQP value or typed representation; STOMP/MQTT see raw body bytes and must know the encoding. **Java message class is not guaranteed to survive.** |
| `BytesMessage` | Binary data | Suitable for byte payloads, though receivers must know encoding, schema, and length. STOMP needs `content-length` if bodies contain NUL bytes. |
| `MapMessage` | Key/value pairs with JMS-supported types | AMQP has its own map/value types, though conversion and numeric types can be provider-dependent. STOMP/MQTT have no protocol-level `MapMessage` equivalent. |
| `ObjectMessage` | Serialized Java object | **Unsuitable for cross-protocol contracts**: coupled to classes, serializers, compatibility, and deserialization security risks. |
| `StreamMessage` | Sequential typed value stream | No natural cross-protocol representation; convert to an explicit payload schema instead. |

A `TextMessage` transferred over AMQP does not guarantee a pure AMQP client always sees the exact same `amqp-value<string>` representation. Exact mapping is decided by provider and version. With Qpid JMS, the provider maps data back into JMS objects; a native AMQP client inspects the underlying AMQP structure directly. For portability, **inspect actual bytes and decoded content** rather than guessing from the producer's Java class name.

### 3.2. Recommended Contract for Cross-Protocol Data

For business events, prefer a **schema-defined UTF-8 JSON payload** with only a small set of stable metadata:

~~~json
{
  "schemaVersion": 1,
  "eventId": "evt-1042",
  "eventType": "OrderCreated",
  "orderId": "ORD-1042",
  "amount": 1500,
  "currency": "VND",
  "occurredAt": "2026-11-17T07:00:00Z"
}
~~~

Conditions for truly portable payloads:

- Producer and consumer agree on **UTF-8**, schema, and units (e.g., `amount` in whole currency units, not confusing minor units with decimals).
- `schemaVersion` lets consumers reject or adapt cleanly when schemas evolve; do not rely on JMS client versions.
- `eventId` lives **inside the payload** as the universal idempotency key across protocols; if also duplicated into a message property, both must match.
- Never put Java-serialized objects, class names, or credentials in the body.
- `content-type: application/json` is helpful **when client and broker preserve it**; receivers should still validate UTF-8 JSON directly.
- For large payloads, test frame/message size limits and each protocol's large-message/paging strategy. One wire format may drop typed metadata preserved by another.

### 3.3. "The Number 1500" Is a Classic Mapping Trap

In Java JMS:

~~~java
message.setIntProperty("amount", 1500);        // Integer
message.setStringProperty("currency", "VND"); // String
~~~

In STOMP, **headers have string values**. A STOMP sender might emit:

~~~text
amount:1500
currency:VND
~~~

When the broker converts those into message properties, do **not assume** `amount` becomes a JMS `int`. A JMS selector:

~~~sql
amount >= 1000
~~~

requires operands of matching types; if `amount` is actually the string `"1500"`, numeric comparison **does not automatically retain the same semantics**. Avoid relying on broker-specific auto-conversion for long-term compatibility.

**Rule:** Any field used for filtering/routing needs an explicit **property type**, cross-protocol serialization rule, and cross-protocol selector tests. If some clients cannot control header types, rely on **payload schema and consumer validation**, or use fixed-meaning string properties such as `eventType = 'OrderCreated'`.

## 4. Headers and Identifiers: Things That Look Alike Yet Have Different Scopes

Message metadata falls into two groups:

- **Application metadata:** `eventId`, `traceId`, `eventType`, `schemaVersion` defined by the application. Keep primary keys stable inside the payload, adding properties only where selectors need them.
- **Provider/protocol metadata:** broker-generated IDs, priority, destination, TTL/expiration, delivery count, ACK tokens, packet identifiers… which can change format when crossing protocols.

### 4.1. Header Comparison Matrix

| Meaning | JMS/Artemis Core (via JMS API) | AMQP 1.0 | STOMP | MQTT |
|---|---|---|---|---|
| Business identifier | `eventId` as a JMS property | `application-properties["eventId"]` if mapped | String custom header `eventId` | In payload; MQTT 5 adds User Properties, not guaranteed 1:1 with JMS properties |
| Provider-generated message ID | `JMSMessageID` | `properties.message-id`, may take several AMQP types | `message-id` of `MESSAGE` frame | Packet Identifier (for QoS flows), scoped to MQTT exchange—**not `eventId`** |
| Correlation | `JMSCorrelationID` | `properties.correlation-id`, not necessarily a string | Custom header, mapping depends on provider | MQTT 5 has byte `Correlation Data`; MQTT 3.1.1 has no equivalent |
| Reply address | `JMSReplyTo` as a `Destination` | `properties.reply-to`, AMQP address format | Usually requires app header or convention | MQTT 5 `Response Topic`, does not automatically equal `JMSReplyTo` |
| Priority | `JMSPriority` (0–9) | `header.priority` | Custom/provider-specific header if supported | No standard priority header equivalent |
| Expiration | `JMSExpiration` / TTL | `ttl` or `absolute-expiry-time` | Broker-dependent header; not universally normalized to JMS TTL | MQTT 5 Message Expiry Interval; none in MQTT 3.1.1 |
| Content type | JMS class + optional app property | `content-type`, `body section` | `content-type` and `content-length` | Byte payload; MQTT 5 adds Content Type and Payload Format Indicator |
| Redelivery | `JMSRedelivered`, `JMSXDeliveryCount` if supported | Delivery state/count per AMQP mapping and broker | Optional broker redelivery metadata; not portable across brokers | `DUP` signals protocol retransmission; **not business attempt count** |

Columns are **not 1:1 conversion rules**. For example, AMQP `message-id` may be a UUID or unsigned long, while `JMSMessageID` is typically formatted as a provider-specific string. Across clients/protocols, comparing those two IDs directly can fail even for the exact same logical message.

### 4.2. Never Use Provider Message IDs as Deduplication Keys

Suppose a message carries:

~~~text
JMSMessageID = ID:brokerA-...   (set by provider)
eventId      = evt-1042         (set by application)
traceId      = trace-801        (set by application)
~~~

After bridging, replay, or protocol translation, provider IDs can change or format differently. Idempotency keys must rely on a **stable domain-issued `eventId`**, never `message-id`, `JMSMessageID`, or MQTT Packet Identifier.

Likewise, **`traceId` for tracing** and **`correlationId` for request/reply** can serve different purposes. To trace across Core/AMQP/STOMP/MQTT, put `traceId` in the payload or an agreed application metadata field rather than expecting every protocol to reconstruct `JMSCorrelationID` identically.

### 4.3. Check STOMP and MQTT Headers by Version

- STOMP frames use text headers followed by a blank line, body, and NUL terminator; when `content-length` is present, parsers must read exact byte length so embedded NUL bytes do not prematurely end the frame.
- STOMP 1.2 uses the **`ack` header from the `MESSAGE` frame** as the `id` token in `ACK`/`NACK` frames. Do not substitute `message-id` out of habit from older versions.
- MQTT 3.1.1 lacks User Properties; MQTT 5 adds User Properties, Content Type, Correlation Data, and Message Expiry, though actual support must be checked per **broker/client/version**. Do not assume Artemis maps every MQTT 5 user property into an identically named JMS property automatically.
- When using OpenWire from an ActiveMQ Classic client to Artemis, test Classic-specific constructs like `ObjectMessage` and Classic properties individually; reading a JMS property over OpenWire does not mean every Classic extension exists in AMQP, STOMP, or MQTT.

## 5. ACK/Settlement: Different Mechanics, Same Business Question

**Transport acknowledgment confirms message transfer according to provider rules. It does not mean an order shipped, an email went out, or a DB transaction committed.**

### 5.1. Protocol-by-Protocol Comparison

| Mechanism | When Can the Message Be Confirmed? | How It Is Expressed | Caution |
|---|---|---|---|
| JMS `AUTO_ACKNOWLEDGE` | Provider confirms per synchronous receive or listener callback return | JMS provider emits ACK over Core/OpenWire/AMQP | If code receives first and runs side effects asynchronously, message may already be ACKed prematurely |
| JMS `CLIENT_ACKNOWLEDGE` | Application calls `message.acknowledge()` | JMS provider ACK | Per JMS spec, one `acknowledge()` can confirm **all messages received on that session**, not just one |
| JMS transacted session | Application calls `session.commit()` or `context.commit()` | Commit JMS transaction | `rollback()` triggers redelivery; **not atomic with external DB/HTTP** without coordination |
| AMQP 1.0 | Receiver supplies delivery outcome and settlement | `accepted`, `released`, `rejected`, `modified`… | `accepted` applies at delivery level; mapping and settlement mode decide when broker records it |
| STOMP `ack:auto` | Server/client uses subscription auto-ack | No separate `ACK` frame needed | Unsuitable when business logic must commit before confirming |
| STOMP `ack:client` | Client `ACK` can confirm **cumulatively** up to that message on the subscription | `ACK` frame | Do not mistake for per-message acknowledgment |
| STOMP `ack:client-individual` | Client `ACK` confirms a specific delivery token | `ACK` frame; STOMP 1.2 uses `id=<ack token>` | Fits manual-ACK patterns; must handle NACK, disconnects, redelivery |
| MQTT QoS 0 | No MQTT-layer delivery confirmation handshake | QoS 0 `PUBLISH` | Can be lost in transit; no `PUBACK` |
| MQTT QoS 1 | Sender/receiver finish QoS 1 MQTT handshake | `PUBLISH`/`PUBACK` | Retransmissions/duplicates possible; `PUBACK` **does not mean another consumer updated DB** |
| MQTT QoS 2 | Handshake guarantees protocol-level exactly-once delivery within MQTT exchange | `PUBLISH`/`PUBREC`/`PUBREL`/`PUBCOMP` | Does not extend to **end-to-end exactly-once across JMS/DB** |

AMQP 1.0 also separates **delivery outcome** from **settlement**. A receiver can keep deliveries unsettled while processing before finalizing settlement. With **Qpid JMS**, code calls `JMSContext.commit()` while the library manages AMQP operations underneath; with native AMQP, code manages disposition/settlement directly. Never apply JMS ACK assumptions blindly to a native AMQP client.

### 5.2. Three Boundaries Where Duplicates Arise

~~~mermaid
sequenceDiagram
    participant P as JMS Producer (Core)
    participant B as Artemis queue
    participant C as STOMP/AMQP Consumer
    participant D as Business DB
    P->>B: Send eventId=evt-1042
    B-->>P: Send/commit succeeded
    B->>C: Deliver message
    C->>D: Write business state with eventId
    D-->>C: DB commit succeeded
    Note over C: Process dies before ACK/disposition
    B->>C: Redeliver to eligible consumer
    C->>D: Check eventId already processed
    D-->>C: Skip repeating side effect
    C->>B: ACK/accepted/commit
~~~

Three failure points:

1. Producer sends and loses connection right during confirmation: unsure whether the broker received it, the app may **resend with the same `eventId`**.
2. Broker delivered the message, yet consumer disconnects before ACKing: broker may **redeliver** after timeout/rollback.
3. DB or HTTP side effect succeeded, yet consumer died before ACKing: without idempotency, redelivery **repeats** the side effect.

The standard safety pattern is **at-least-once delivery + idempotent handler**:

~~~sql
BEGIN;

-- Requires a unique constraint on (consumer_name, event_id).
INSERT INTO processed_messages (consumer_name, event_id)
VALUES ('fulfillment', 'evt-1042');

-- Update business state inside the same DB transaction.
UPDATE orders SET state = 'READY_FOR_SHIPPING'
WHERE order_id = 'ORD-1042' AND state = 'PAID';

COMMIT;
~~~

In real code, treat unique-constraint violations as "already processed" and skip repeating side effects. Once the DB transaction commits, the consumer ACKs. For external emails/APIs, pair downstream idempotency keys with an outbox for external dispatch; the SQL pattern above **does not pull HTTP calls into the DB transaction**.

## 6. Configuring the Artemis Broker for Cross-Protocol Testing

To verify cleanly, use **one explicitly declared anycast queue** `interop.orders`. Both the JMS Core producer and AMQP/STOMP consumers then address the same queue by name. Avoid mixing queues/topics, auto-created subscriptions, and multicast routing in your first experiment.

**Prerequisites:** an initialized Artemis broker instance, compatible JDK, and user/password with send and receive rights on `interop.orders`. The XML snippets below are **fragments placed inside existing sections of `ARTEMIS_INSTANCE/etc/broker.xml`**; do not replace the whole file or duplicate sections. Stop and restart the broker after editing in the lab.

### 6.1. Per-Protocol Acceptors

Inside existing `<acceptors>`, configure or adjust the acceptors:

~~~xml
<acceptor name="lab-core">
    tcp://127.0.0.1:61616?protocols=CORE
</acceptor>
<acceptor name="lab-amqp">
    tcp://127.0.0.1:5672?protocols=AMQP
</acceptor>
<acceptor name="lab-stomp">
    tcp://127.0.0.1:61613?protocols=STOMP
</acceptor>
<acceptor name="lab-mqtt">
    tcp://127.0.0.1:1883?protocols=MQTT
</acceptor>
~~~

- `61616`: Artemis Core/JMS client in the lab.
- `5672`: AMQP 1.0 client (e.g., Qpid JMS).
- `61613`: STOMP client.
- `1883`: MQTT client if running the optional MQTT exercise.

These are **four separate ports** to keep protocols unambiguous. Some Artemis setups use a multi-protocol acceptor; four ports are only needed for clarity in the lab. If your instance already binds one of these ports for another protocol, adjust accordingly to avoid `Address already in use`. Binding localhost is for local testing only; real environments require TLS, authorization, and firewalls. Never send plaintext STOMP `login/passcode` over untrusted networks.

### 6.2. Shared Address/Queue

Inside existing `<addresses>`:

~~~xml
<address name="interop.orders">
    <anycast>
        <queue name="interop.orders">
            <durable>true</durable>
        </queue>
    </anycast>
</address>
~~~

This queue holds **one shared backlog**. Once a consumer receives and ACKs a message, it is gone for other consumers. To deliver **a copy to every service type**, use multicast with separate queues/subscriptions; this lesson uses anycast solely to inspect data type, header, and ACK differences on the exact same message.

Because the queue matches the address name and is explicitly anycast, both Java and STOMP examples below use destination `interop.orders`. However, **STOMP or AMQP prefixes/mappings may be configured differently in other broker environments**; verify in the console that both point to the **same physical queue**. Never assume so purely from matching destination strings.

### 6.3. Permissions and Retries

Configure users/roles per your instance's security setup. For illustration, inside `<security-settings>` you can grant the lab role:

~~~xml
<security-setting match="interop.orders">
    <permission type="send" roles="interop-lab"/>
    <permission type="consume" roles="interop-lab"/>
</security-setting>
~~~

Role `interop-lab` must exist and be assigned to your user. Because the queue is explicitly declared and clients do not create queues, you normally omit queue create/delete permissions in the lab. When testing redelivery, set reasonable retry policies under `<address-settings>` to avoid hot retry loops.

Do not configure broker selectors or message-type hints expecting the broker to "parse" JSON schemas; the broker **has no knowledge of application schemas**. The experiments below inspect actual representations on each client.

## 7. Lab A: Java Core/JMS Producer Sending Typed Payload and Metadata

### 7.1. Dependencies

Java 17 example using Jakarta Messaging (`jakarta.jms.*`) with a broker-compatible Artemis Jakarta client. In an isolated lab project `pom.xml`:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <!-- Define the Artemis client version verified in your project. -->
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

This version is an **example dependency coordinate**; align it with your broker/JDK. Projects using `javax.jms.*` must select matching `javax` client artifacts without mixing namespaces.

### 7.2. Source Code

Class `CoreJmsPublisher` creates a message with a **JSON body**, an `int` property, and string properties. It also sets `JMSCorrelationID` to observe what other clients receive.

~~~java
import jakarta.jms.DeliveryMode;
import jakarta.jms.JMSContext;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;

import java.util.UUID;

public final class CoreJmsPublisher {
    public static void main(String[] args) throws Exception {
        String user = requiredEnv("ARTEMIS_USER");
        String password = requiredEnv("ARTEMIS_PASSWORD");
        String eventId = "evt-" + UUID.randomUUID();
        String traceId = "trace-" + UUID.randomUUID();

        String json = """
            {"schemaVersion":1,
             "eventId":"%s",
             "eventType":"OrderCreated",
             "orderId":"ORD-1042",
             "amount":1500,
             "currency":"VND"}
            """.formatted(eventId);

        ActiveMQConnectionFactory factory =
            new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");

        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {
            Queue queue = context.createQueue("interop.orders");

            TextMessage message = context.createTextMessage(json);
            message.setStringProperty("eventId", eventId);
            message.setStringProperty("eventType", "OrderCreated");
            message.setStringProperty("traceId", traceId);
            message.setStringProperty("payloadFormat", "application/json");
            message.setIntProperty("amount", 1500); // Integer, not String.
            message.setJMSCorrelationID(traceId);

            try {
                context.createProducer()
                    .setDeliveryMode(DeliveryMode.PERSISTENT)
                    .send(queue, message);
                context.commit();

                System.out.println("eventId=" + eventId);
                System.out.println(
                    "JMSMessageID=" + message.getJMSMessageID());
                System.out.println("traceId=" + traceId);
            } catch (Exception error) {
                context.rollback();
                throw error;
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

**What to record:** `eventId` and `traceId` from producer logs; queue count increases by 1 with no consumers running. Because the producer uses `SESSION_TRANSACTED`, sending is only finalized once `context.commit()` succeeds. If the network drops right at commit, the outcome can be uncertain; on retry, **reuse the exact same `eventId` for the same event** instead of generating a new one.

Before each run, either start from an empty queue or note the specific `eventId` to tell new messages from old ones. **Never run multiple consumers concurrently** while comparing one message: since this is an anycast queue, whichever consumer ACKs first removes it for the others.

## 8. Lab B: Receiving the Same Message Over AMQP 1.0 via Qpid JMS

This is a revealing test: **the Java API stays Jakarta JMS**, while the wire protocol switches from **Artemis Core** to **AMQP 1.0**.

### 8.1. Dependency and URL

Use a **Jakarta-compatible** Qpid JMS provider (verify your chosen version). Declare it in the receiver project:

~~~xml
<dependency>
    <groupId>org.apache.qpid</groupId>
    <artifactId>qpid-jms-client</artifactId>
    <version>${qpid.jms.version}</version>
</dependency>
~~~

Set `qpid.jms.version` to a **Qpid JMS version confirmed to implement `jakarta.jms.*`**; older versions use `javax.jms.*`. The AMQP URL targets port `5672`, not the Core port `61616` used in the lab.

### 8.2. AMQP/JMS Receiver Code

~~~java
import jakarta.jms.BytesMessage;
import jakarta.jms.JMSContext;
import jakarta.jms.Message;
import jakarta.jms.Queue;
import jakarta.jms.TextMessage;
import org.apache.qpid.jms.JmsConnectionFactory;

import java.nio.charset.StandardCharsets;

public final class AmqpJmsReceiver {
    public static void main(String[] args) throws Exception {
        String user = requiredEnv("ARTEMIS_USER");
        String password = requiredEnv("ARTEMIS_PASSWORD");

        JmsConnectionFactory factory =
            new JmsConnectionFactory("amqp://127.0.0.1:5672");

        try (JMSContext context = factory.createContext(
                user, password, JMSContext.SESSION_TRANSACTED)) {

            Queue queue = context.createQueue("interop.orders");
            Message message = context.createConsumer(queue).receive(8000);
            if (message == null) {
                System.out.println("No message within 8 seconds.");
                return;
            }

            try {
                System.out.println(
                    "Class=" + message.getClass().getName());
                System.out.println(
                    "JMSMessageID=" + message.getJMSMessageID());
                System.out.println(
                    "JMSCorrelationID=" + message.getJMSCorrelationID());
                System.out.println(
                    "eventId=" + message.getStringProperty("eventId"));
                System.out.println(
                    "traceId=" + message.getStringProperty("traceId"));

                if (message.propertyExists("amount")) {
                    System.out.println(
                        "amount=" + message.getObjectProperty("amount")
                        + ", property object class="
                        + message.getObjectProperty("amount")
                                 .getClass().getName());
                }

                if (message instanceof TextMessage text) {
                    System.out.println("Text body=" + text.getText());
                } else if (message instanceof BytesMessage bytes) {
                    byte[] buffer = new byte[(int) bytes.getBodyLength()];
                    bytes.readBytes(buffer);
                    System.out.println(
                        "Byte body=" +
                        new String(buffer, StandardCharsets.UTF_8));
                } else {
                    System.out.println(
                        "Other JMS message type; check provider mapping.");
                }

                // Real apps: validate schema, process idempotently.
                context.commit();
                System.out.println("AMQP/JMS transaction committed.");
            } catch (Exception error) {
                context.rollback();
                throw error;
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

**Key observations:** `eventId` in the JSON body and the application property must match. Inspect `amount`'s runtime type via `getObjectProperty()` instead of just printing it. Record `JMSMessageID` and `JMSCorrelationID` on the receiver to compare, **without assuming identical string formatting to the producer**: providers can map AMQP fields differently from JMS Core.

The code handles both `TextMessage` and `BytesMessage` because the received JMS class depends on broker/provider mapping. Never blindly cast every AMQP-received message to `TextMessage`; production apps need an explicit content-type/body contract and controlled mismatch handling.

**About transactions:** `context.commit()` in Qpid JMS goes through the AMQP provider. A native AMQP client lacking a JMS transaction API must manage delivery outcomes, settlement, or AMQP transactions directly if supported. Two applications do not "share one transaction" merely because they access the same queue.

## 9. Lab C: STOMP 1.2 Manual ACK on the Same Queue

This section opens a raw TCP socket with the Java standard library to inspect exact STOMP frames. It is a **minimal client for UTF-8 payloads without NUL bytes**, not a full STOMP parser. In production, use a compliant STOMP library handling escaping, `content-length`, heartbeats, and reconnects.

### 9.1. Wire Frame Exchange

Client sends:

~~~text
CONNECT
accept-version:1.2
host:localhost
login:<user>
passcode:<password>

\0
~~~

After receiving `CONNECTED`, client subscribes to the queue:

~~~text
SUBSCRIBE
id:orders-sub
destination:interop.orders
ack:client-individual

\0
~~~

Broker delivers a frame like:

~~~text
MESSAGE
subscription:orders-sub
message-id:<broker-message-id>
ack:<opaque-ack-token>
destination:interop.orders
eventId:evt-1042

{"eventId":"evt-1042", "...":"..."}\0
~~~

**Note the two IDs:** `message-id` is the server's message identifier in the `MESSAGE` frame; in **STOMP 1.2**, the client must pass the **`ack:...`** header value from `MESSAGE` into `ACK id:...`:

~~~text
ACK
id:<opaque-ack-token>
receipt:ack-1

\0
~~~

The broker can return a `RECEIPT` for `ack-1`; a receipt confirms the server processed the frame at the STOMP layer. It **does not** prove external business effects outside the broker have committed.

`\0` in these examples denotes an **actual NUL byte (`0x00`)**, not the two characters backslash and zero. Clients must write that byte at the end of each frame.

### 9.2. Minimal Java STOMP Client

Run after publishing a new message while no other consumer is active on the queue:

~~~java
import java.io.ByteArrayOutputStream;
import java.io.EOFException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class StompManualAckReceiver {
    public static void main(String[] args) throws Exception {
        String user = requiredEnv("ARTEMIS_USER");
        String password = requiredEnv("ARTEMIS_PASSWORD");
        boolean ack = args.length == 0 || !"no-ack".equals(args[0]);

        try (Socket socket = new Socket("127.0.0.1", 61613)) {
            socket.setSoTimeout(15000);
            InputStream input = socket.getInputStream();
            OutputStream output = socket.getOutputStream();

            // Demo only: assumes simple credentials with no CR/LF.
            send(output,
                "CONNECT\naccept-version:1.2\nhost:localhost"
                + "\nlogin:" + user
                + "\npasscode:" + password + "\n\n\0");

            String connected = readTextFrame(input);
            if (!connected.startsWith("CONNECTED\n")) {
                throw new IllegalStateException(
                    "STOMP CONNECT failed: " + connected);
            }

            send(output,
                "SUBSCRIBE\nid:orders-sub"
                + "\ndestination:interop.orders"
                + "\nack:client-individual\n\n\0");

            String frame = readTextFrame(input);
            if (!frame.startsWith("MESSAGE\n")) {
                throw new IllegalStateException(
                    "Expected MESSAGE: " + frame);
            }

            String ackToken = header(frame, "ack");
            String eventId = header(frame, "eventId");
            int divider = frame.indexOf("\n\n");
            String body = divider < 0 ? "" : frame.substring(divider + 2);

            System.out.println("eventId header=" + eventId);
            System.out.println("JSON body=" + body);

            // Production: parse JSON, validate schema, and ensure
            // idempotency before sending ACK.
            if (ack) {
                if (ackToken == null) {
                    throw new IllegalStateException(
                        "STOMP 1.2 MESSAGE missing ack token.");
                }
                send(output,
                    "ACK\nid:" + ackToken +
                    "\nreceipt:ack-1\n\n\0");

                String receipt = readTextFrame(input);
                if (!receipt.startsWith("RECEIPT\n")
                        || !receipt.contains("receipt-id:ack-1")) {
                    throw new IllegalStateException(
                        "Missing ACK receipt: " + receipt);
                }
                System.out.println("ACK receipt confirmed.");
            } else {
                System.out.println(
                    "Closing connection before ACK to test redelivery.");
            }
        }
    }

    private static void send(OutputStream out, String frame)
            throws Exception {
        out.write(frame.getBytes(StandardCharsets.UTF_8));
        out.flush();
    }

    private static String header(String frame, String key) {
        int divider = frame.indexOf("\n\n");
        String lines = divider >= 0
            ? frame.substring(0, divider) : frame;

        for (String line : lines.split("\n")) {
            int colon = line.indexOf(':');
            if (colon > 0 && line.substring(0, colon).equals(key)) {
                return line.substring(colon + 1);
            }
        }
        return null;
    }

    private static String readTextFrame(InputStream input)
            throws Exception {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        int value;

        while ((value = input.read()) != -1) {
            if (value == 0) {
                return out.toString(StandardCharsets.UTF_8)
                    .replace("\r\n", "\n");
            }
            // Skip leading LF/CR heartbeats before a frame.
            if (out.size() == 0 && (value == '\n' || value == '\r')) {
                continue;
            }
            out.write(value);
        }
        throw new EOFException("Connection closed mid-frame.");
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

**Intentional code limits:** `readTextFrame()` reads until NUL, so it is **safe only for text demos containing no NUL bytes**. Standard STOMP allows binary bodies and supports `content-length`; real clients must read exact byte counts and handle STOMP 1.2 header escaping, `ERROR`/`RECEIPT`, heartbeats, and reconnects. This code also omits full handling of varied `CONNECTED`/`ERROR` line endings and leaves credentials unencrypted; use only on a localhost lab.

### 9.3. Verifying Redelivery with STOMP

1. Clear the lab queue and run `CoreJmsPublisher` once.
2. Run `StompManualAckReceiver no-ack`. It receives `MESSAGE` and closes TCP **before ACKing**.
3. Inspect queue count/delivering count and redelivery config; the broker can redeliver the message to a new consumer once it detects the disconnect.
4. Run `StompManualAckReceiver` (with no arguments); compare the **same `eventId`** as before. This time it sends `ACK` and awaits `RECEIPT`, and the queue depth decreases after successful handling.
5. If the message does not redeliver immediately, check timeouts, redelivery delay, max attempts, DLQ, and other consumers; do not expect an exact "1-second" redelivery unless configured.

STOMP `NACK` can indicate delivery rejection; Artemis applies its redelivery/poison-message mechanisms per broker/client config. Do not assume `NACK` always moves messages straight to DLQ or behaves identically to JMS `session.rollback()`.

## 10. MQTT: Why `PUBACK` Cannot Become a JMS `ACK`

MQTT uses a **topic-based publish/subscribe** model with byte payloads and per-hop client–broker QoS. It lacks JMS's queue transaction/acknowledgment API model. Therefore, before wiring MQTT to an Artemis queue or JMS consumer, separate two questions:

1. **Routing/interoperability:** how will MQTT topic names map to Artemis addresses and subscriptions/queues under your Artemis version and config? Often MQTT uses multicast/pub-sub semantics rather than a JMS anycast queue.
2. **Reliability:** the QoS chosen by a publisher and the QoS of a subscriber **are two separate hops**. QoS 2 on the MQTT hop does not guarantee a downstream JMS consumer never processes a side effect twice.

### 10.1. Three QoS Levels via a Sensor Example

| QoS | What Does the Sender Know at the MQTT Layer? | What Remains Unguaranteed |
|---|---|---|
| **0** | Sent `PUBLISH`; no ACK handshake confirming receipt | Whether the broker received it; message loss can occur |
| **1** | Received `PUBACK` completing the QoS 1 exchange | Whether downstream subscribers/workers wrote DB, or application duplicates |
| **2** | Completed QoS 2 handshake for that exchange | End-to-end exactly-once **across MQTT → Artemis → JMS → DB** |

Example device publish:

~~~text
MQTT PUBLISH
topic: sensors/temp
payload bytes: {"deviceId":"s-7","celsius":28.4}
qos: 1
~~~

The broker can return `PUBACK` before a Java consumer on a queue finishes processing. If the Java consumer dies after committing to the DB but before its own ACK, the broker can still redeliver on that hop. That is why you need **`eventId`/`readingId` inside the payload and idempotency at the DB writer**.

### 10.2. Commonly Confused Metadata

- **MQTT Packet Identifier** serves only specific QoS exchanges, is reused over time, and is not a domain identifier.
- **MQTT `DUP`** is only a protocol retransmission flag, not a reliable signal of whether the app already wrote to the DB.
- **MQTT retained message** stores the latest snapshot for a topic per MQTT rules; it is **not** a durable JMS topic subscription or a complete historical event log.
- **MQTT session persistence** and Artemis durable queues interact via config and require testing, but should not be treated as the same object.
- **MQTT 5 User Properties** are string pairs that can carry metadata, yet MQTT 3.1.1 clients lack them; keep core fields inside the body for broad compatibility.

To practice MQTT over `1883`, use any MQTT client supported by your broker and auth setup to publish/subscribe to a **dedicated** topic such as `sensors/temp` and observe QoS 0/1/2. Do not extrapolate from that MQTT test that `interop.orders` anycast maps identically to JMS; doing so requires explicitly defining and testing routing.

## 11. Repeatable Verification Procedure

Each scenario below should begin with an empty `interop.orders` queue, no competing consumers, and the broker running the four acceptors from Section 6.

| Case | Producer → Consumer | Steps | Results to Record |
|---|---|---|---|
| **A** | Core/JMS → AMQP/Qpid JMS | Run publisher, then `AmqpJmsReceiver` | Valid JSON body; stable `eventId`; record `amount` property type, AMQP IDs/headers, and queue depth returning to 0 after commit |
| **B** | Core/JMS → STOMP 1.2 | Run publisher, then default STOMP receiver | `MESSAGE` contains JSON body; ACK uses token from `ack` header; `RECEIPT` received; queue shrinks |
| **C** | Core/JMS → STOMP 1.2 (dropped ACK) | Run publisher, `no-ack`, then default receiver | Same `eventId` redelivered per policy; queue shrinks after valid ACK |
| **D** | STOMP publisher → JMS/Core consumer | Send JSON payload and `amount:1500` header from a STOMP client, then JMS receive | Check actual Java property type; do not assume numeric selectors handle strings |
| **E** | MQTT → MQTT, if supported client available | Compare QoS 0 and 1/2 on a separate test topic | Observe handshake and duplicates on reconnect; do not infer JMS transactions |
| **F** | AMQP/JMS producer → Core/JMS consumer | Reverse Case A while keeping the same payload schema | Compare body, headers, TTL/delivery mode if set; note mapped differences |

### 11.1. Case D: STOMP `SEND` Frame to Compare Data Types

STOMP client sends a frame such as:

~~~text
SEND
destination:interop.orders
content-type:application/json
eventId:evt-stomp-1
eventType:OrderCreated
amount:1500

{"schemaVersion":1,"eventId":"evt-stomp-1","amount":1500}\0
~~~

Have a Java consumer receive from JMS queue `interop.orders`. Observe:

~~~java
Message message = context.createConsumer(queue).receive(5000);
if (message != null) {
    Object amount = message.getObjectProperty("amount");
    System.out.println("amount=" + amount);
    System.out.println(
        "Java type=" + (amount == null ? "null" : amount.getClass()));
}
~~~

Header values on the STOMP wire are **text strings**. If the broker/provider keeps them as `String`, a selector `amount >= 1000` must not be expected to behave identically to `setIntProperty("amount", 1500)`. If your environment uses a type-conversion extension, document exact version/config and test separately. For reliable filtering, standardize metadata types upfront.

### 11.2. Logging Enough Detail to Compare

On both producer and consumer, log:

~~~text
eventId / traceId / schemaVersion
protocol + client library + version
destination address + queue name + routing type
payload byte length + charset + SHA-256 (if verifying integrity)
application properties: name, value, runtime type
provider message ID / correlation ID (diagnostics only)
delivery/ack timestamp, redelivery count if present
business result + idempotency outcome
~~~

Never log passwords, tokens, or full payloads holding sensitive data. **Comparing payload hashes and `eventId`** is far more reliable than comparing `JMSMessageID` against STOMP `message-id` or MQTT Packet Identifier.

### 11.3. Failure Tests Teach More Than One Happy Path

- **Wrong charset:** STOMP/MQTT payload contains invalid UTF-8 bytes → consumer must reject/quarantine per contract rather than parsing blindly.
- **Wrong metadata type:** STOMP producer sends `amount:1500` as string → numeric JMS selectors must be tested with an explicit fallback.
- **Disconnect before ACK:** consumer logs/commits DB yet disconnects before ACK → same `eventId` reappears; duplicate detection must trigger.
- **Disconnect after sending ACK, before receipt:** client cannot know for sure whether the broker processed the ACK → do not infer status from timeout.
- **TTL/expiration:** publisher sets short TTL, consumer stays offline long → message expires; do not mistake expiration for the broker "dropping messages across protocols."
- **Unmatched routing:** AMQP/STOMP uses the same destination name yet the queue stays empty → check addresses, routing types, prefixes, auto-create, and permissions.
- **Multiple consumers on one queue:** message ACKed by one consumer disappears for the second → that is normal anycast behavior, not data loss.

## 12. Layered Troubleshooting

| Symptom | Layer to Check | Specific Questions |
|---|---|---|
| Core/JMS connects, AMQP does not | **Acceptor/transport** | Is port `5672` listening? `protocols=AMQP`? Do TLS/credentials match? |
| STOMP `CONNECTED` succeeds, no `MESSAGE` arrives | **Destination/routing** | Which queue does `destination:interop.orders` map to? Does queue have backlog? Does role have `consume`? |
| Same JSON, yet JMS selector does not match | **Metadata type** | Is `amount` `Integer` or `String`? Is it a property or only inside the body? |
| AMQP receives body, yet JMS class differs | **Provider mapping** | Did provider produce `TextMessage` or `BytesMessage`? What were wire content-type and body section? |
| Provider message IDs differ | **Header mapping** | Are you comparing provider IDs or `eventId`? Does AMQP `message-id` share the same type? |
| STOMP `ACK` does not remove message | **STOMP 1.2 ACK** | Did `ACK id` use the `MESSAGE` `ack` token? Did you get `RECEIPT`/`ERROR`? |
| STOMP consumer receives duplicates | **Redelivery / business idempotency** | Did `ACK` succeed? Did worker die before `ACK`? What are DLQ/retry settings? |
| MQTT `PUBACK` received, DB still unupdated | **ACK scope** | Which hop did `PUBACK` confirm? Did the JMS/DB consumer finish and ACK? |
| Messages vanish after broker restart | **Durability/expiry** | Did producer mark persistent? Broker persistence on? TTL? Durable queue/subscription? |
| Same queue name yields different results | **Routing** | Do anycast/multicast, FQQN, auto-create/prefixes differ across clients? |

## 13. Design Rules to Prevent Cross-Protocol Failures

1. **Define the contract at the application layer:** pick JSON/Avro/Protobuf with explicit schema, encoding, version, and `eventId`; document data types, units, and timezones.
2. **Minimize reliance on provider headers:** keep `eventId` and `traceId` in payloads or verified application metadata; never use protocol IDs/packet identifiers as business keys.
3. **Test which headers actually arrive:** especially correlation IDs, content-type, TTL, priority, delivery counts, and property types used in selectors.
4. **Align ACK mode with business completion:** use transactions/manual ACKs in JMS; manual ACKs in STOMP when needed; explicit disposition/settlement in native AMQP. MQTT QoS never substitutes for another JMS consumer's ACK.
5. **Idempotency is mandatory whenever redelivery exists:** record `(consumer, eventId)` with a unique constraint and execute safe side effects before acknowledging.
6. **Configure the broker per protocol:** verify acceptors, TLS, authentication, destination mapping, and routing. Using different protocols does not automatically create independent fan-out.
7. **Observe using comparable data:** payload hashes, `eventId`, queue names, header types, ack/settlement timestamps, retry counts, and DLQ—never rely on dequeue counters alone.
8. **Document exact version support:** Artemis and ActiveMQ Classic support protocols and extensions to varying degrees; for MQTT 5, native AMQP transactions, STOMP ACKs, or OpenWire extensions, consult docs and integration tests for your **exact broker/client/version**.

### Self-Check Questions

1. Why can Qpid JMS and Artemis JMS both import `jakarta.jms.*` yet still speak two different wire protocols?
2. When a JMS producer sends a `TextMessage` containing JSON, can a STOMP receiver assume `content-type:application/json` and the Java `TextMessage` class are preserved intact?
3. Why might `amount >= 1000` work with a Core/JMS producer yet fail with a STOMP sender emitting header `amount:1500`?
4. In STOMP 1.2, should `ACK` reference the `ack` token or the `message-id` of the `MESSAGE` frame?
5. When an MQTT publisher receives a QoS 1 `PUBACK`, what **has been confirmed** and what **remains unconfirmed** on a downstream Java/DB consumer?
6. If a STOMP consumer updated the DB and crashed before ACKing, explain how idempotency handles the redelivery.
7. A JMS queue `interop.orders` has one Core receiver and one AMQP receiver running concurrently. Do both automatically receive **every** message? What structure enables fan-out?
8. Which metadata would you place inside the payload/schema instead of relying solely on a specific protocol's headers?

### Guidance for Checking Official Documentation

To verify support in your running version and configuration, consult Apache ActiveMQ Artemis [Artemis documentation](https://artemis.apache.org/components/artemis/documentation/latest/) on *Protocols Interoperability*, *AMQP*, *STOMP*, *MQTT*, *Address Model*, *Message Redelivery*, and *JMS/Core Mapping*. For Qpid JMS clients, see [Apache Qpid JMS](https://qpid.apache.org/components/jms/). For STOMP frames/ACKs, see [STOMP Protocol Specification 1.2](https://stomp.github.io/stomp-specification-1.2.html); for MQTT QoS/metadata, check the exact MQTT 3.1.1 or MQTT 5 specification for your client and broker.

**Conclusion:** When messages traverse multiple protocols, verify **three independent layers**: *does the payload decode with the same meaning*, *do headers keep their expected names and types*, and *does acknowledgment happen only after business work completes*. Artemis can route messages across Core, AMQP, STOMP, and MQTT, yet it does not turn all APIs, message types, and ACKs into one uniform contract. Use a stable schema + `eventId`, explicit routing, provider mapping tests, and idempotent consumers to keep asynchronous systems reliable.
