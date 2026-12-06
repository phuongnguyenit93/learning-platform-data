# Cross-Protocol Forwarding and Message Integrity Verification

> **Chapter:** Integration Patterns  
> **Context:** Apache ActiveMQ Artemis/Classic connecting Java, JavaScript, and Python producers and consumers over JMS, Artemis Core, AMQP 1.0, OpenWire, STOMP, and MQTT.  
> **Goal:** Design a **cross-protocol message-forwarding** pipeline that preserves control over payload, metadata, routing, acknowledgments, persistence, and **data integrity**. Focuses on what changes across protocol boundaries; does not repeat full JMS producer/consumer fundamentals.

## 1. "The broker received the message" does not prove the message stayed intact

Suppose a Java producer sends `OrderPlaced` using **Artemis Core**. Another service consumes via **AMQP 1.0**, and a relay forwards the event to another broker or system. Messages still arrive, yet several discrepancies can occur:

- Unicode payloads encoded as UTF-8 by the sender get decoded wrongly by the receiver.
- `BytesMessage` gets converted into `TextMessage`, AMQP `data`, or `amqp-value`; consumers read the wrong body type.
- JSON is parsed and re-serialized, altering bytes, decimal formatting, field order, or Unicode escaping.
- JMS headers such as `JMSMessageID`, `JMSExpiration`, and `JMSCorrelationID` are mistakenly assumed to transfer verbatim.
- The relay ACKs the source message before the destination broker confirms the target message, causing **message loss** on target failure.
- The relay commits the target message and crashes before ACKing the source, creating **duplicate messages** after redelivery.
- A checksum in metadata was computed on one body while the consumer compares it against a transformed body.

**Successful protocol bridging** requires at least three independent criteria:

1. **Readability and routing:** clients on the target protocol receive the body and messages route to the right queue/topic.
2. **Content integrity:** bytes or business fields meant to be preserved are not altered unintentionally.
3. **Delivery/reliability:** ACK, retry, and transaction handling do not lose data; duplicates are detected and handled.

You cannot infer (2) and (3) solely from (1) passing.

```mermaid
flowchart LR
    A["Java Producer\nJMS API"] --> C["Artemis Core\nwire protocol"]
    C --> B["Artemis broker\nprotocol adapters / routing"]
    B --> Q["AMQP 1.0\nwire protocol"]
    Q --> D["Polyglot Consumer\nAMQP library"]
    A -. "eventId, SHA-256, schema" .-> D
```

## 2. Distinguish **single-broker interoperability** from **two-broker relays**

Two architectures can look similar while carrying very different responsibilities.

### 2.1. Same Artemis broker, multiple protocol acceptors

```text
Java JMS client (Artemis Core, port 61616)
                  |
                  v
     Artemis broker + address/queue
                  |
                  v
Qpid JMS client (AMQP 1.0, port 5672)
```

One client sends and one client receives on **the same queue** within a single Artemis broker. The broker handles **protocol adaptation/routing**. There is no need to write a custom application that "reads Core and sends AMQP" just so two clients can share that queue.

Advantage: avoids adding a relay with two ACK/transaction sessions, reducing hops and operational overhead. Still, body and metadata conversion between protocol adapters must be **contract-tested** against your actual broker/client versions (see *Protocols and Interoperability* in References).

### 2.2. Two brokers or two systems: an active relay

```text
Broker A / queue lab.bridge.in
        |
        | Artemis Core
        v
Java Relay: receive -> validate -> map -> publish
        |
        | AMQP 1.0
        v
Broker B / queue lab.bridge.out
        |
        v
Target consumer
```

A relay is a **source consumer + target producer**. It is responsible for:

- Preserving or transforming the body per contract.
- Copying an **allowlist** of metadata rather than copying every JMS header blindly.
- Choosing source/target commit order and handling **uncertain commit outcomes**.
- Bounding retries, quarantining invalid messages, and preventing forwarding loops.
- Observing latency, forwarded counts, duplicates, backlog, and mapping errors.

When brokers or target destinations differ, **two local JMS transactions do not become one atomic transaction** simply because Java code passes `Session.SESSION_TRANSACTED` on both sides.

### 2.3. When is an application relay needed?

| Need | Preferred option |
|---|---|
| Core producer and AMQP consumer reading **the same queue** in Artemis | Use a **multi-protocol broker** and test compatibility |
| Routing/copying to another address inside the same Artemis | Evaluate **diverts** or appropriate broker routing/bridges |
| Linking **two independent brokers**, filtering/transforming schemas, shifting ownership | Controlled relay/bridge, or broker bridge suited to topology |
| Converting MQTT events into workflows needing business validation | Gateway with schema validation and clear QoS/ACK mapping |
| Only switching TCP endpoints without changing content | Do not build an unnecessary relay if the broker supports the protocol |
| Needing atomic source ACK and target publish across systems | Evaluate XA/2PC if truly supported; usually prefer at-least-once + idempotency |

**The label "bridge" does not define reliability by itself.** Broker-native bridges, Classic networks of brokers, AMQP federation, and application relays have different ACK, store-and-forward, and filtering mechanics; specify the exact product and version.

## 3. Translation path must separate API, wire protocol, and destination

```text
Java application                     Broker                 Other application
   JMS API                           Artemis                     JMS API
     |                                  |                           |
Artemis JMS client -- CORE --------> protocol adapter -- AMQP 1.0 --> Qpid JMS client
     |                                  |                           |
BytesMessage                      address/queue                 BytesMessage?
properties                        routing/cache                app properties?
```

- **JMS/Jakarta Messaging** is an application API; it does not define a single wire protocol.
- **Artemis JMS client** typically speaks the **Core wire protocol**.
- **Qpid JMS 2.x** implements Jakarta Messaging over **AMQP 1.0**; do not confuse AMQP 1.0 with RabbitMQ AMQP 0-9-1.
- **ActiveMQ Classic JMS client** typically speaks **OpenWire**; Artemis has an OpenWire acceptor, yet that does not turn Classic clients into Artemis Core clients.
- STOMP and MQTT have their own ACK models, headers, and message types; never treat `JMSXDeliveryCount` or `JMSMessageID` as universal cross-protocol contracts.

### 3.1. Translation matrix to verify

| Protocol pair | Common body | Must verify |
|---|---|---|
| Artemis Core JMS → AMQP JMS | `TextMessage`/`BytesMessage` ↔ AMQP body mapping | `data` vs. `amqp-value`, type markers, JMS properties |
| AMQP 1.0 → Core JMS | AMQP `data`, `amqp-value`, `amqp-sequence` | Does the receiver actually get the expected JMS type? |
| OpenWire Classic JMS → Artemis AMQP | JMS message types/headers across two adapters | Body type, selectors, priority, TTL, broker destination |
| STOMP → JMS | Text or bytes, STOMP headers | UTF-8, `content-length` in **bytes**, header escaping, ACK mode |
| MQTT → JMS/AMQP | Byte array payload, topic QoS/retain | Topic/queue mapping, retain, sessions, and QoS not equal to JMS transactions |
| Core → Core across **two brokers** | Can preserve `BytesMessage` | Relay commit, duplicates, hop/loop detection |

Artemis notes that AMQP-to-AMQP does not undergo cross-protocol conversion the way mixed protocols do; for an AMQP JMS client to interpret a body, messages must follow **JMS mapping conventions**. An unrecognized AMQP body may be converted to a binary message. Thus, never assume every payload arrives as a `TextMessage` (see *AMQP* in References).

## 4. Design a content-preserving contract **before** routing

A minimal event:

```json
{
  "schemaVersion": 1,
  "eventType": "OrderPlaced",
  "eventId": "run-a:7",
  "orderId": "9007199254740993",
  "totalAmount": "129.90",
  "occurredAt": "2026-11-17T07:30:00Z",
  "note": "Giao tới quán Cà phê ☕"
}
```

Contract decisions:

| Component | Convention | Rationale |
|---|---|---|
| `eventId` | Stable string from **business source** | Dedup across retries/relays; do not rely on a new `JMSMessageID` |
| `schemaVersion` | Integer in supported version set | Picks the right validator/decoder |
| `orderId` | String even if digits only | Avoids large-integer precision loss in JavaScript `Number` |
| `totalAmount` | Decimal string | Avoids binary floating point for money |
| `occurredAt` | RFC 3339 timestamp with offset/UTC | Avoids losing timezone |
| `note` | Unicode, UTF-8 encoded payload | Preserves Vietnamese diacritics and emoji |
| `payloadSha256` | Lowercase hex SHA-256 digest of **raw payload bytes** | Detects byte modification |
| `payloadContentType` | `application/json` | Identifies parser/contract |
| `payloadCharset` | `UTF-8` | Fixes byte decoding |
| `bridgeVersion` | Optional application value | Shows which gateway transformation ran |

JMS application properties are **application conventions**, not automatically standard AMQP or STOMP `content-type` fields. If non-JMS consumers require AMQP `properties.content-type`, configure the AMQP adapter or send per standard mappings supported by the target client.

### 4.1. Pick one of two integrity modes

**A. Preserve raw bytes** — recommended when the relay only bridges transports:

```text
JSON object --serialize once--> UTF-8 bytes X
      |
      +--> SHA256(X), eventId, schemaVersion
      |
   Core BytesMessage [X] --> relay keeps X untouched --> AMQP BytesMessage [X]
                                                           |
                                                 SHA256(received X) == digest?
```

The relay **does not parse and re-serialize** when forwarding. It may parse to validate, yet forwards **the exact byte array received**.

**B. Intentional schema transformation** — when data must change:

```text
Payload v1 bytes X -> validate -> transform -> Payload v2 bytes Y
                         |                       |
                    SHA256(X)                  SHA256(Y)
                         \-- trace provenance --/
```

`SHA256(X) != SHA256(Y)` is **expected** if transformation alters the JSON representation. Record:

- `sourceDigest`: hash of original v1 data.
- `targetDigest`: hash of transformed v2 data.
- `sourceSchemaVersion`/`targetSchemaVersion`, transformer version, and `eventId`.
- **Semantic** contract checks (monetary values, IDs, timestamps, arrays, nulls) in addition to hashes.

**Common mistake:** hashing a re-serialized JSON string on the consumer and comparing it to the producer's hash. Field ordering, whitespace, Unicode escaping, and `129.90` vs. `129.9` can differ for nearly equivalent objects. If **semantic JSON hashing** is needed, both ends must apply a standardized canonicalization rule (e.g., JSON Canonicalization Scheme, RFC 8785) along with numeric/timestamp constraints.

## 5. Preserving metadata: copy **selectively**, do not clone the whole JMS Message

### 5.1. Header handling table across a relay

| Field | Appropriate action | Why |
|---|---|---|
| `eventId` application property | Preserve unchanged | Business identity, idempotency |
| `schemaVersion` | Preserve or update intentionally | Selects right decoder |
| `payloadSha256` | Preserve if bytes unchanged; **recompute** if bytes change | Hash binds to raw content |
| `JMSMessageID` | **Do not force-preserve**; target broker/provider assigns new ID | Transport identifier for a single send |
| `JMSDestination` | Use actual target destination | Two brokers have distinct namespaces |
| `JMSCorrelationID` | Can copy if contract uses it | Correlation differs from business event ID |
| `JMSReplyTo` | Do not copy blindly | Source broker destinations/temp queues may be meaningless at target |
| `JMSExpiration`/TTL | Compute **remaining TTL** or discard per policy | Never turn an expiring message into never-expiring |
| `JMSPriority` | Preserve only if target supports and contract asks | Priority does not guarantee global processing order |
| `JMSRedelivered`, `JMSXDeliveryCount` | **Do not copy as delivery state** | Target has its own redelivery cycle |
| Non-allowlisted application properties | Do not auto-copy | Prevents PII/secret leaks and type-mapping errors |

### 5.2. TTL is a classic forwarding bug

Suppose the source sends a message with 60s TTL and the relay stalls for 55s:

```text
Source: JMSExpiration ≈ sendAt + 60s
Relay: receives after 55s
Target: only ~5s of useful life left
```

If the relay sends the target message with `timeToLive=0` (**never expires**), it **broke the contract**. Relative calculation:

```java
long expiry = incoming.getJMSExpiration();
if (expiry != 0L) {
    long remainingMillis = expiry - System.currentTimeMillis();
    if (remainingMillis <= 0) {
        // Do not forward as a non-expiring message.
        // Apply explicit expired/quarantine/metrics policy.
    } else {
        // producer.send(target, outgoing, mode, priority, remainingMillis)
    }
}
```

TTL preservation is also affected by clock skew between brokers/relays, queueing time, and provider mapping. **The lab below intentionally uses TTL=0** to isolate byte-integrity testing from expiry handling. In production, implement an explicit TTL policy before operating a relay.

### 5.3. Never use JMS selectors to inspect fields that exist only in the JSON body

```java
out.setStringProperty("eventType", "OrderPlaced");
out.setIntProperty("schemaVersion", 1);
```

Selector `eventType = 'OrderPlaced'` inspects **JMS properties/headers**, not the JSON body. Across STOMP/MQTT, property names or types may not survive intact. If the target destination needs filtering, test property mapping over the actual wire path.

## 6. Verifying integrity: SHA-256, HMAC, schemas, and broker receipts

### 6.1. SHA-256 verifies **byte equality**

```java
import java.security.MessageDigest;
import java.util.HexFormat;

static String sha256(byte[] body) throws Exception {
    return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(body));
}
```

At the producer:

```java
byte[] raw = json.getBytes(java.nio.charset.StandardCharsets.UTF_8);
String digest = sha256(raw);
message.writeBytes(raw);
message.setStringProperty("payloadSha256", digest);
```

At the relay and consumer, read all bytes and recompute:

```java
String expected = incoming.getStringProperty("payloadSha256");
String actual = sha256(raw);
if (!actual.equals(expected)) {
    throw new IllegalArgumentException("PAYLOAD_DIGEST_MISMATCH");
}
```

**SHA-256 in a message property is not sender authentication.** Anyone authorized to alter the message can change both body and checksum. A hash detects byte corruption, serialization bugs, or adapter mangling. Use **TLS + ACLs** to protect the channel and access, and add **HMAC or digital signatures** if sender authenticity/tamper-resistance across hops is needed.

### 6.2. When authenticity is required, use HMAC with securely managed keys

Java algorithm example:

```java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.security.MessageDigest;

static byte[] sign(byte[] data, byte[] secret) throws Exception {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(new SecretKeySpec(secret, "HmacSHA256"));
    return mac.doFinal(data);
}

static boolean verify(byte[] data, byte[] secret, byte[] supplied)
        throws Exception {
    return MessageDigest.isEqual(sign(data, secret), supplied);
}
```

**Do not sign only the body if fields like `eventId`, `schemaVersion`, or `tenant` also govern processing permissions.** Sign a **consistently encoded, length-prefixed or canonicalized envelope** covering critical metadata and payload, along with `keyId`/signature algorithm. Fetch keys from a secret manager—never hardcode in YAML, source, logs, or payloads. `MessageDigest.isEqual` avoids timing leaks from naive byte-by-byte comparisons; complete protection also needs rate limiting and key rotation.

HMAC does not solve duplicate messages; `eventId` + inbox/idempotency remain necessary.

### 6.3. Schema validation differs from checksums

A message can have a perfectly matching SHA-256 yet still be invalid business data:

```json
{"schemaVersion":1,"eventId":"e1","totalAmount":"NaN"}
```

Separate verification layers:

1. **Transport:** TLS, broker connection, receipt/settlement.
2. **Bytes:** length limits, strict UTF-8, SHA-256/HMAC.
3. **Syntax:** JSON parser, rejecting malformed JSON/duplicate keys per policy.
4. **Schema:** required fields, types, enums, nulls, date-time, numeric ranges.
5. **Business:** tenant, authorization, order state, idempotency.
6. **Processing:** DB/JMS commit and redelivery monitoring.

**Do not ACK a message simply because its checksum matches** if business processing fails. Conversely, when a checksum permanently mismatches, do not roll back endlessly: route to quarantine/DLQ with reason `PAYLOAD_DIGEST_MISMATCH`.

## 7. Artemis configuration for the Core → AMQP 1.0 lab

The experiment uses **two separate Artemis brokers** to create a real transaction boundary. You can start with **one broker** to verify protocol interoperability, then split into two instances to test relay commits and failure windows.

### 7.1. Source broker: Core on port 61616

In the **source broker**'s `broker.xml`, fragment under `<acceptors>`:

```xml
<acceptor name="source-core">
    tcp://127.0.0.1:61616?protocols=CORE
</acceptor>
```

Queue under `<addresses>`:

```xml
<address name="lab.bridge.in">
    <anycast>
        <queue name="lab.bridge.in" durable="true"/>
    </anycast>
</address>
```

### 7.2. Destination broker: AMQP 1.0 on port 5672

In the **destination broker**'s `broker.xml`:

```xml
<acceptor name="sink-amqp">
    tcp://127.0.0.1:5672?protocols=AMQP
</acceptor>
```

Target queue:

```xml
<address name="lab.bridge.out">
    <anycast>
        <queue name="lab.bridge.out" durable="true"/>
    </anycast>
</address>
```

Notes:

- `127.0.0.1` fits only when both brokers and clients run locally on the same lab host. Across containers/VMs, bind listeners and DNS per test topology; enable TLS and permissions as needed.
- `protocols=CORE`/`protocols=AMQP` are **broker acceptor** settings; client URLs `tcp://...` or `amqp://...` are how **clients** connect.
- Ports `61616` and `5672` are lab examples; ensure they do not clash with other brokers.
- Both brokers must have **separate data directories**. Never let two instances write to the same journal/paging directory.
- Pre-provision queues before running the lab; avoid auto-create causing wrong routing types.
- You can run both acceptors on **the same broker** to verify protocol adapters, though that does not test disconnects **between two brokers**.
- Artemis also supports OpenWire/STOMP/MQTT, yet two brokers do **not** automatically forward between each other merely because each exposes an acceptor.

### 7.3. Minimal security

In production:

- Use separate roles for **source consume** and **destination send**; bridges do not need broker admin privileges.
- Enable TLS over untrusted networks, verifying certificates and hostnames.
- Store credentials in a secret manager/environment; never hardcode.
- Cap message sizes and forwarding rates; enforce system-wide quotas so backlogs do not exhaust paging/disk.
- If a relay has cross-tenant access, verify tenant from **authenticated identity + schema**, not solely by trusting a producer-supplied `tenant` application property.

## 8. Maven: one Java/Jakarta JMS application using two providers

To avoid mixing `javax.jms` and `jakarta.jms`, the lab uses **Jakarta Messaging** consistently for both clients:

- Artemis **`artemis-jakarta-client`** 2.50.0: connects via Core.
- Apache Qpid **`qpid-jms-client`** 2.11.0: connects via AMQP 1.0, Jakarta Messaging 3.1.
- Jackson for JSON validation.

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.artemis</groupId>
        <artifactId>artemis-jakarta-client</artifactId>
        <version>2.50.0</version>
    </dependency>

    <dependency>
        <groupId>org.apache.qpid</groupId>
        <artifactId>qpid-jms-client</artifactId>
        <version>2.11.0</version>
    </dependency>

    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>2.17.2</version>
    </dependency>
</dependencies>
```

Starting in Artemis 2.50.0, the Maven groupId moved from `org.apache.activemq` to `org.apache.artemis`. Qpid JMS **2.x** uses `jakarta.jms`, while Qpid JMS **1.x** targets `javax.jms`. If your project uses different versions, inspect the dependency tree and API compatibility before running (see official Artemis and Qpid Maven docs in References).

**What the lab verifies:** the same JMS API while the source client speaks **Core** and the destination client speaks **AMQP 1.0**. The goal is not to benchmark these dependency versions or replace connection-pooling frameworks.

## 9. Complete Java lab: `seed → forward → verify`

The program has three modes:

- `seed`: sends 12 persistent `BytesMessage` payloads containing UTF-8 JSON to the **Core source broker**, each with `eventId` and SHA-256.
- `forward`: receives each message from source, **verifies checksum/schema**, sends **the exact same raw bytes** to target via **Qpid JMS/AMQP 1.0**; commits **target first, source second**.
- `verify`: receives from the AMQP target, validates body, hash, schema, metadata, and the set of event IDs; commits ACK after validation.

Separating the three modes allows injecting faults **between** steps without altering business logic. The lab assumes **empty input/output queues** before `seed` and no competing consumers.

### 9.1. Code `ProtocolBridgeProbe.java`

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

import jakarta.jms.BytesMessage;
import jakarta.jms.Connection;
import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import jakarta.jms.Message;
import jakarta.jms.MessageConsumer;
import jakarta.jms.MessageProducer;
import jakarta.jms.Queue;
import jakarta.jms.Session;

import org.apache.activemq.artemis.jms.client.ActiveMQConnectionFactory;
import org.apache.qpid.jms.JmsConnectionFactory;

import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.Set;

public final class ProtocolBridgeProbe {
    private static final String INPUT = "lab.bridge.in";
    private static final String OUTPUT = "lab.bridge.out";
    private static final int COUNT = 12;
    private static final int MAX_BODY_BYTES = 1024 * 1024;

    private static final ObjectMapper JSON = new ObjectMapper(
            JsonFactory.builder()
                    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
                    .build());

    private static void require(boolean ok, String why) {
        if (!ok) throw new IllegalStateException(why);
    }

    private static String digest(byte[] raw) throws Exception {
        return HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(raw));
    }

    private static byte[] readBytes(BytesMessage message)
            throws Exception {
        long size = message.getBodyLength();
        require(size > 0 && size <= MAX_BODY_BYTES,
                "Invalid body size: " + size);

        byte[] data = new byte[(int) size];
        int position = 0;
        while (position < data.length) {
            byte[] chunk = new byte[
                    Math.min(4096, data.length - position)];
            int n = message.readBytes(chunk);
            require(n > 0, "Truncated BytesMessage");
            System.arraycopy(chunk, 0, data, position, n);
            position += n;
        }
        return data;
    }

    private static JsonNode validate(Message message, byte[] raw,
                                     String runId) throws Exception {
        require("application/json".equals(
                message.getStringProperty("payloadContentType")),
                "Unexpected content type");
        require("UTF-8".equals(
                message.getStringProperty("payloadCharset")),
                "Unexpected charset");

        String expected = message.getStringProperty("payloadSha256");
        require(expected != null && expected.equals(digest(raw)),
                "PAYLOAD_DIGEST_MISMATCH");

        String text = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(raw)).toString();

        JsonNode root = JSON.readTree(text);
        require(root != null && root.isObject(),
                "JSON root must be object");

        JsonNode version = root.path("schemaVersion");
        require(version.isInt() && version.intValue() == 1,
                "Unsupported schema version");
        require(message.getIntProperty("schemaVersion") == 1,
                "Invalid header schema version");

        require("OrderPlaced".equals(root.path("eventType").asText()),
                "Invalid event type");
        require(runId.equals(message.getStringProperty("runId")),
                "Wrong message runId");

        String eventId = root.path("eventId").asText(null);
        require(eventId != null && eventId.equals(
                message.getStringProperty("eventId")),
                "Body/property eventId mismatch");
        return root;
    }

    private static Connection open(ConnectionFactory factory,
                                   String prefix) throws Exception {
        String user = System.getenv(prefix + "_USER");
        String pass = System.getenv(prefix + "_PASSWORD");
        if (user == null) return factory.createConnection();
        require(pass != null, "Missing " + prefix + "_PASSWORD");
        return factory.createConnection(user, pass);
    }

    private static ConnectionFactory sourceFactory() {
        String url = System.getenv().getOrDefault(
                "SOURCE_CORE_URL", "tcp://localhost:61616");
        return new ActiveMQConnectionFactory(url);
    }

    private static ConnectionFactory targetFactory() {
        String url = System.getenv().getOrDefault(
                "TARGET_AMQP_URL", "amqp://localhost:5672");
        return new JmsConnectionFactory(url);
    }

    private static void seed(String runId) throws Exception {
        try (Connection cn = open(sourceFactory(), "SOURCE")) {
            Session tx = cn.createSession(
                    true, Session.SESSION_TRANSACTED);
            Queue input = tx.createQueue(INPUT);
            MessageProducer producer = tx.createProducer(input);
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);

            for (int i = 0; i < COUNT; i++) {
                String eventId = runId + ":" + i;

                ObjectNode event = JSON.createObjectNode();
                event.put("schemaVersion", 1);
                event.put("eventType", "OrderPlaced");
                event.put("eventId", eventId);
                event.put("orderId", "9007199254740993");
                event.put("totalAmount", "129.90");
                event.put("occurredAt", "2026-11-17T07:30:00Z");
                event.put("note", "Cà phê ☕");

                byte[] raw = JSON.writeValueAsBytes(event);
                BytesMessage out = tx.createBytesMessage();
                out.writeBytes(raw);
                out.setStringProperty("eventId", eventId);
                out.setStringProperty("runId", runId);
                out.setStringProperty(
                        "payloadContentType", "application/json");
                out.setStringProperty("payloadCharset", "UTF-8");
                out.setStringProperty("payloadSha256", digest(raw));
                out.setIntProperty("schemaVersion", 1);
                out.setIntProperty("sequence", i);
                out.setJMSCorrelationID(eventId);

                producer.send(out);
            }

            tx.commit();
            System.out.println("SEED PASS: " + COUNT);
        }
    }

    private static void forward(String runId) throws Exception {
        try (Connection source = open(sourceFactory(), "SOURCE");
             Connection target = open(targetFactory(), "TARGET")) {

            Session sourceTx = source.createSession(
                    true, Session.SESSION_TRANSACTED);
            Session targetTx = target.createSession(
                    true, Session.SESSION_TRANSACTED);

            Queue input = sourceTx.createQueue(INPUT);
            Queue output = targetTx.createQueue(OUTPUT);

            // runId is character-restricted in main; cannot inject quotes
            // or JMS selector clauses into this value.
            MessageConsumer sourceConsumer = sourceTx.createConsumer(
                    input, "runId = '" + runId + "'");
            MessageProducer targetProducer =
                    targetTx.createProducer(output);

            source.start();
            for (int i = 0; i < COUNT; i++) {
                Message incoming = sourceConsumer.receive(10_000);
                require(incoming instanceof BytesMessage,
                        "Expected BytesMessage from source");

                boolean targetCommitted = false;
                try {
                    // Lab only forwards messages without TTL. Production
                    // must handle remaining TTL and scheduled delivery separately.
                    require(incoming.getJMSExpiration() == 0L,
                            "TTL mapping not implemented in lab");

                    byte[] raw = readBytes((BytesMessage) incoming);
                    JsonNode parsed = validate(incoming, raw, runId);
                    String eventId = parsed.get("eventId").asText();

                    // Preserve exact bytes; DO NOT re-serialize JSON.
                    BytesMessage out = targetTx.createBytesMessage();
                    out.writeBytes(raw);
                    out.setStringProperty("eventId", eventId);
                    out.setStringProperty("runId", runId);
                    out.setStringProperty(
                            "payloadContentType", "application/json");
                    out.setStringProperty("payloadCharset", "UTF-8");
                    out.setStringProperty(
                            "payloadSha256", digest(raw));
                    out.setIntProperty("schemaVersion", 1);
                    out.setIntProperty(
                            "sequence",
                            incoming.getIntProperty("sequence"));
                    out.setStringProperty(
                            "sourceMessageId",
                            incoming.getJMSMessageID());

                    String correlation = incoming.getJMSCorrelationID();
                    if (correlation != null) {
                        out.setJMSCorrelationID(correlation);
                    }

                    // Send persistent with received priority, TTL=0.
                    targetProducer.send(
                            out, DeliveryMode.PERSISTENT,
                            incoming.getJMSPriority(), 0L);

                    // Crucial: commit TARGET before ACKing SOURCE.
                    targetTx.commit();
                    targetCommitted = true;
                    sourceTx.commit();
                    System.out.println("FORWARDED " + eventId);

                } catch (Exception failure) {
                    // If target commit threw, it may still have committed
                    // while the response was lost; duplicates remain possible.
                    if (!targetCommitted) {
                        try { targetTx.rollback(); }
                        catch (Exception rollbackError) {
                            failure.addSuppressed(rollbackError);
                        }
                    }
                    try { sourceTx.rollback(); }
                    catch (Exception rollbackError) {
                        failure.addSuppressed(rollbackError);
                    }
                    throw failure;
                }
            }
            System.out.println("FORWARD PASS: " + COUNT);
        }
    }

    private static void verify(String runId) throws Exception {
        try (Connection cn = open(targetFactory(), "TARGET")) {
            Session tx = cn.createSession(
                    true, Session.SESSION_TRANSACTED);
            Queue queue = tx.createQueue(OUTPUT);
            MessageConsumer consumer = tx.createConsumer(
                    queue, "runId = '" + runId + "'");
            cn.start();

            Set<String> eventIds = new HashSet<>();
            try {
                for (int i = 0; i < COUNT; i++) {
                    Message incoming = consumer.receive(10_000);
                    require(incoming instanceof BytesMessage,
                            "Missing or wrong message type");

                    byte[] raw = readBytes((BytesMessage) incoming);
                    JsonNode root = validate(incoming, raw, runId);
                    String id = root.get("eventId").asText();

                    require(eventIds.add(id),
                            "Duplicate destination eventId: " + id);
                    require("129.90".equals(
                            root.get("totalAmount").asText()),
                            "Decimal representation changed");
                    require("9007199254740993".equals(
                            root.get("orderId").asText()),
                            "Large identifier changed");

                    tx.commit(); // ACK after validation succeeds.
                    System.out.println("VERIFIED " + id);
                }

                require(consumer.receive(1_000) == null,
                        "Unexpected extra destination messages");
                System.out.println("VERIFY PASS: " + eventIds.size());
            } catch (Exception failure) {
                tx.rollback();
                throw failure;
            }
        }
    }

    public static void main(String[] args) throws Exception {
        require(args.length == 2,
                "Usage: <seed|forward|verify> <runId>");
        String mode = args[0];
        String runId = args[1];

        require(runId.matches("[A-Za-z0-9_-]{1,32}"),
                "Invalid runId");

        switch (mode) {
            case "seed" -> seed(runId);
            case "forward" -> forward(runId);
            case "verify" -> verify(runId);
            default -> throw new IllegalArgumentException(
                    "Unknown mode: " + mode);
        }
    }
}
```

### 9.2. Why does this code test two different boundaries?

**Protocol boundary:**

- Source client is the Artemis Jakarta JMS client on `tcp://localhost:61616` (Core).
- Target client is Qpid JMS on `amqp://localhost:5672` (AMQP 1.0).
- `BytesMessage` is recreated at the target from the **same raw byte array**, without depending on Java serialized objects.
- `verify` receives via Qpid JMS, requires `BytesMessage`, compares SHA-256, and validates JSON. If AMQP/JMS type mapping is incompatible, the test **fails clearly**.

**Reliability boundary:**

- `seed` reports PASS only when `sourceTx.commit()` returns successfully.
- `forward` ACKs source via `sourceTx.commit()` **only after** `targetTx.commit()` succeeds.
- `verify` ACKs target only after body/schema validation succeeds.
- Each hop gets its own message ID; the business `eventId` stays unchanged.

This is an **at-least-once relay pattern under persistent source messages, reliable broker configuration, and consumer redeliveries**; it is not yet exactly-once. If target commit succeeded and source commit failed, a subsequent run can forward **the same `eventId` again**.

### 9.3. What the lab code **intentionally omits**

- Messages with non-zero TTL/expiry.
- Scheduled delivery, delayed retries, and complex priority policies.
- Non-`BytesMessage` payloads or payloads exceeding 1 MiB.
- Permanent checksum mismatches: the code throws and rolls back; production needs bounded **quarantine + DLQ**, not infinite rollback loops.
- Individual broker HA failover or TLS/mTLS security.
- Production consumer deduplication: `verify` detects duplicates and fails the test, **not replacing an inbox table**.
- HMAC/signatures and key management; the sample uses only SHA-256.
- Atomicity with downstream DBs/HTTP. Local JMS transactions do not span those systems.

**Never run this probe directly as a production daemon**: it forwards a fixed batch of `COUNT=12` and exits on error; a real relay needs lifecycle management, poll timeouts, retry policies, metrics, concurrency, and runbooks.

## 10. Controlled lab execution procedure

Use fresh/empty queues across **two lab broker instances**, with a fixed `runId` distinct from previous runs, e.g., `demo20261117a`.

| Step | Action | Result |
| --- | --- | --- |
| 1 | Start source Artemis Core 61616 and target Artemis AMQP 5672; provision queues per section 7 | Both brokers serving expected protocols |
| 2 | Run Java main: `seed demo20261117a` | `SEED PASS: 12`; source queue holds 12 persistent messages |
| 3 | Inspect source broker: message count, persistence/queue | No other real consumers attached |
| 4 | Run `forward demo20261117a` | `FORWARDED ...` 12 times, `FORWARD PASS: 12` |
| 5 | Inspect source queue and target queue | Source ACKed 12; target holds 12 messages |
| 6 | Run `verify demo20261117a` | `VERIFIED ...` 12 times, `VERIFY PASS: 12` |
| 7 | Reconcile `eventId`, hashes, body fields, queue metrics | Zero missing/altered data in normal run |

If brokers enable authentication, set `SOURCE_USER`/`SOURCE_PASSWORD` and `TARGET_USER`/`TARGET_PASSWORD`; the two accounts can differ. Set `SOURCE_CORE_URL`/`TARGET_AMQP_URL` per topology, avoiding localhost across separate containers.

**Caution:** `verify` ACKs target messages; to inspect bodies before consumption, use a broker browser or inspection API without modifying messages. Integration tests should use isolated queue namespaces, never business queues with live consumers.

### 10.1. Test first on **a single Artemis broker**

To isolate protocol translation from relay reliability:

```text
Artemis broker:
  CORE acceptor: 61616
  AMQP acceptor: 5672
  address: lab.interop.orders
  anycast queue: lab.interop.orders

Artemis JMS/Core producer -> lab.interop.orders
Qpid JMS/AMQP consumer   -> lab.interop.orders
```

No relay: the producer writes `BytesMessage`/checksum and the AMQP consumer reads **the same queue**. Verify the contract using `validate/readBytes` from section 9. On the same broker, JMS message bodies can be mapped by adapters differently than in the relay path ("creating a new BytesMessage"); thus, the two tests **complement** rather than replace each other.

### 10.2. Intentional fault injection

Across two lab brokers:

1. **Stop target before forwarding:** source remains unACKed; messages stay queued or redeliver after reconnect.
2. **Target commits, crash relay before source ACK:** destination has a copy; source redelivers, producing a **duplicate `eventId`**.
3. **Corrupt one payload byte while keeping `payloadSha256`:** validator reports mismatch; production routes to quarantine instead of hot retrying.
4. **Change amount field from string to number and recompute hash:** checksum may PASS yet **schema contract** must FAIL.
5. **Use another AMQP client or STOMP/MQTT gateway:** test body types, properties, TTL, and settlement separately — never extrapolate from Qpid JMS.

Run fault injection only in isolated environments with reproducible data. Stability must be judged from the **set of business event IDs**, not a point-in-time message count.

## 11. Cross-broker local transactions: three failure windows you cannot ignore

A relay holds two independent transactions:

```text
sourceTx (Broker A): receive M, ACKed on commit
targetTx (Broker B): send M', persisted on commit
```

The "target first, source second" path:

```mermaid
sequenceDiagram
    participant S as Source Broker
    participant R as Relay
    participant D as Target Broker
    R->>S: receive M in sourceTx
    S-->>R: M
    R->>R: Validate hash/schema
    R->>D: send M' in targetTx
    R->>D: targetTx.commit()
    D-->>R: commit succeeds
    R->>S: sourceTx.commit() ACK M
    S-->>R: commit succeeds
```

| Failure point | Possible state | Action |
| --- | --- | --- |
| Before target commit | Source unACKed; target uncertain | Roll back/retry source; verify target if connection failed |
| **Target commit succeeds, before source commit** | **Both source and target hold the event** | Source redelivery may resend duplicate; target consumer deduplicates |
| Target commit timeout / connection reset | Unknown whether target broker committed | Treat as **unknown outcome**, roll back source; accept duplicates and reconcile by `eventId` |
| Source commit timeout after target commit | Target has event; source ACK uncertain | Retry may duplicate; monitor pending source |
| Source commit succeeds | Source ACKed, target already committed | Normal happy path; still guard against upstream duplicates |

**Strictly avoid:** committing/ACKing **source first**, then sending/committing target. If target fails between the two steps, the source event is gone while target never got a copy — **message loss**.

**Also never claim "target commit first = exactly once".** That ordering trades **loss risk for duplicate risk**, which is usually acceptable when consumers are idempotent.

### 11.1. When is XA/2PC needed?

XA distributed transactions coordinate XA-capable resources via two-phase commit, yet require:

- **XA-capable connection factories** genuinely supported by the providers.
- A transaction manager with a durable recovery log.
- Procedures for in-doubt/heuristic transactions.
- Compatibility across both brokers/providers/protocols; not all AMQP 1.0 JMS mappings support XA identically.

Due to cost and complexity, many integrations prefer **at-least-once + idempotent sink + inbox/outbox**, reserving XA for cases where the payoff justifies it and recovery is thoroughly tested.

### 11.2. Deduplicating at the destination

An **inbox** table with a unique key:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(128) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
```

Process business events inside a **DB transaction**:

```text
BEGIN DB TX
  INSERT eventId into inbox (unique)
  If event already exists: verify state and skip side effects
  If new: apply business mutations
COMMIT DB TX
Then ACK/commit JMS
```

If DB commit succeeds yet JMS ACK fails, the message can redeliver; the inbox blocks duplicate side effects. Never rely on `JMSMessageID` for deduplication because relays create new messages and producer retries can assign new IDs to **the same `eventId`**.

## 12. Risks when bridging to STOMP or MQTT

### 12.1. STOMP: text framing where the body may be bytes

STOMP has frames, headers, and bodies; some clients use `content-length`. When carrying binary UTF-8 JSON:

- `content-length` counts **bytes**, not Java `String.length()`.
- If the body contains NULL bytes, the STOMP frame needs an accurate `content-length` and a protocol-compliant parser.
- STOMP headers lack JMS's rich typed application properties; `schemaVersion=1` can arrive as string `"1"` rather than an integer.
- STOMP `ack=auto/client/client-individual` modes do not map 1-to-1 to all JMS ACK modes or broker transactions.
- Set `content-type: application/json` for STOMP clients per contract and verify Artemis mapping.

**Do not** copy `JMSXDeliveryCount` into STOMP and treat it as an official client counter unless the adapter explicitly contracts for it.

### 12.2. MQTT: QoS and retained messages differ from JMS durability

MQTT typically carries **payload bytes** with topic, QoS, and session properties. When bridging JMS/AMQP to MQTT:

- **QoS 0:** no delivery guarantee over the MQTT leg.
- **QoS 1:** can deliver duplicates.
- **QoS 2:** protocol handshake reduces duplicates on the MQTT wire, **does not guarantee exactly-once DB updates at the consumer**.
- An MQTT retained message is a "last retained value" per topic, not equivalent 1-to-1 to a durable JMS subscription backlog.
- MQTT topic names have their own wildcards/routing; define explicit mapping to Artemis addresses/queues.

To prove integrity, MQTT consumers must know where the checksum lives: MQTT 3.1.1 lacks JMS-style typed application properties, so metadata can sit in a **payload envelope**. MQTT 5 adds user properties, yet they remain strings and must be tested end-to-end.

### 12.3. Do not force everything into "JMS TextMessage"

An AMQP `data` section, STOMP binary body, and MQTT payload bytes can all carry **UTF-8 JSON**. Which JMS type an adapter creates depends on **specific mapping rules**; `TextMessage` is not guaranteed. Design contracts around **payload bytes, encoding, content-type, and `eventId`**, then build adapters for each side's API.

## 13. Observability: diagnosing byte, schema, or delivery discrepancies

A relay may report "forwarded 1,000 messages" while the target only processed 990 events. Split metrics by layer:

| Layer | Metrics to collect | Explanation |
|---|---|---|
| Source queue | Pending, delivering, consumer count, redeliveries | Is the message still at source or in-flight? |
| Relay receive | Received, validated, rejected, oversized, schema errors | Did the payload fail before forwarding? |
| Integrity | SHA mismatches, HMAC failures, UTF-8 parse failures | Byte corruption, failed auth, or mapping mismatch? |
| Target publish | Target commit success/failure/unknown outcome | Was it persisted at the destination? |
| Source ACK | Source commit success/failure | Is there risk of redelivery creating duplicates? |
| Destination consume | Unique event IDs, duplicate IDs, processing success, DLQ | Are business side effects protected? |
| Network | TCP reconnects, TLS failures, protocol negotiation | Transport error or schema error? |
| Storage | Journal/paging/queue depth, free disk, send latency | Is backlog building because target is slow? |

Structured log example:

```json
{
  "eventId": "run-a:7",
  "bridgeId": "core-amqp-v1",
  "sourceProtocol": "CORE",
  "targetProtocol": "AMQP-1.0",
  "sourceDestination": "lab.bridge.in",
  "targetDestination": "lab.bridge.out",
  "payloadSha256": "ab...redacted-for-example",
  "targetCommit": "SUCCESS",
  "sourceCommit": "SUCCESS",
  "elapsedMillis": 48
}
```

This is an **illustrative log schema**; `ab...` is not a valid SHA digest or test vector. Avoid logging raw bodies, tokens, or secrets. You may store full hashes for reconciliation, applying appropriate retention/ACLs when payloads are sensitive.

### 13.1. When checksums mismatch, investigate in order

1. Are you comparing the same **`eventId`/`runId`** and body?
2. Which **bytes** did the producer hash: before or after compression/serialization?
3. Did the client receive a `BytesMessage`, `TextMessage`, or another AMQP body type?
4. Did UTF-8 encoding, Unicode normalization, or JSON formatting change?
5. Did a gateway decompress, redact, add fields, or change the schema?
6. Was the hash metadata overwritten/recomputed wrongly, or copied from another message?
7. Was an older version replayed/duplicated, causing comparison against the wrong event copy?

Do not conclude "the broker modified the payload" without comparing raw bytes at each boundary. Build **fixed test fixtures** containing Vietnamese JSON, large integers, decimals, timestamps, nulls, and binary bytes to verify type mapping.

## 14. Acceptance test matrix

| ID | Test | Expected |
|---|---|---|
| I1 | Core JMS producer → AMQP JMS consumer on **the same Artemis queue** | Right body type and SHA-256, no app relay needed |
| I2 | Core source → relay → Qpid AMQP target | Preserves raw bytes, `eventId`, and digest |
| I3 | JSON containing `"Cà phê ☕"` | Strict UTF-8 decodes Unicode accurately |
| I4 | `orderId="9007199254740993"` and `totalAmount="129.90"` | No rounding or casting to Number/float |
| I5 | Modify one byte while keeping old checksum | Checksum FAILS; quarantined with reason |
| I6 | Change schema type and **recompute checksum** | Hash PASSES yet schema FAILS |
| I7 | Shut down target broker before commit | Source unACKed, eligible for retry |
| I8 | Target commit succeeds, relay crashes before source commit | Duplicate `eventId` possible at target; inbox blocks repeated side effects |
| I9 | Target commit times out with unknown outcome | Never claim loss/success; reconcile and retry safely |
| I10 | Non-zero TTL | Relay handles remaining TTL or quarantines per contract; never turns into infinite TTL |
| I11 | Copy JMS headers across brokers | New `JMSMessageID`; `sourceMessageId` kept only for trace |
| I12 | AMQP message not following JMS mapping | Consumer detects unsupported body type rather than silently misparsing |
| I13 | STOMP body with Unicode/NULL byte | `content-length` accurate in bytes and parser succeeds |
| I14 | MQTT QoS 1 retry | Sink deduplicates by event ID; never equates QoS with business exactly-once |
| I15 | Upgrade protocol/client version | Re-run interoperability matrix, schema/digest, and fault tests |
| I16 | Large queue + slow target | Backpressure and backlog/paging/disk alerts without unbounded loops |

### 14.1. Evidence required to declare PASS

- **Actual** broker/client versions and protocol acceptors used.
- Lists of `eventId` values sent, forwarded, received at target, and processed by business logic.
- SHA-256 of raw payloads across **producer → relay → consumer**, not hashes of re-serialized objects.
- Session commit/ACK logs at each hop.
- Pending/acknowledged counts on source/target queues and DLQ/quarantine.
- Fault-injection results for "after target commit, before source commit".
- Evidence that duplicates created zero duplicate side effects (inbox DB).

**Never use the number of `send()` calls as proof of durable commit.** In transacted sessions, `commit()` must succeed and broker persistence must match policy; lost responses still require reconciliation.

## 15. Production deployment checklist

- [ ] Distinguished single-broker multiprotocol from two-broker relay.
- [ ] Documented the **wire protocol** at every hop without confusing JMS API with protocol.
- [ ] Single-broker Core ↔ AMQP body/metadata mapping tested on **the same queue**, avoiding unnecessary relays.
- [ ] If using a relay, enforced **one-way routing and hop limits/loop detection** to prevent infinite back-forwarding.
- [ ] Payload contract specifies body type, UTF-8, `schemaVersion`, `eventId`, and property mapping.
- [ ] Hashes computed over **exact raw bytes**; when transforming, record both source and target hashes.
- [ ] Strict UTF-8, JSON/schema validation, size/depth limits, and duplicate-key rejection where needed.
- [ ] Do not blindly copy `JMSMessageID`, `JMSReplyTo`, TTL, delivery counts, or arbitrary properties.
- [ ] Where sender authenticity is required, use TLS/ACLs plus HMAC/signatures over a canonical envelope with key rotation.
- [ ] Target commits/persists before source ACK; duplicate windows and unknown-commit outcomes understood.
- [ ] Sink enforces idempotency/inbox by business event ID, not `JMSMessageID`.
- [ ] Permanently invalid payloads go to quarantine/DLQ without infinite rollbacks.
- [ ] Redelivery/backoff/circuit-breaker strategy ready for widespread target broker outages.
- [ ] Metrics and alerts cover source, relay, target, paging/disk, and DLQ.
- [ ] Cross-protocol/fault tests executed against **specific client/broker versions**, not generic feature names.
- [ ] Verified TLS, send/consume permissions, retention, PII handling, and audited redrive procedures.

## 16. Self-check questions

1. Why can a single Artemis broker serve a Core producer and an AMQP consumer without a Java relay?
2. Does the JMS API define Core/OpenWire/AMQP wire protocols?
3. Why might a Qpid JMS consumer receive a `BytesMessage` instead of a `TextMessage` even when the content is JSON?
4. Why should you hash **raw UTF-8 bytes** instead of a re-serialized JSON object?
5. Does a matching SHA-256 hash prove the message came from a trusted producer?
6. Why should you not copy `JMSMessageID` as the new target message's ID?
7. Why must a two-broker relay commit target before source?
8. If target commit succeeds yet source ACK fails, what safeguard does the destination consumer need?
9. Source TTL has 5 seconds remaining; forwarding to target with TTL=0 causes what semantic bug?
10. What should happen when a payload's SHA mismatches across all retries?
11. Does MQTT QoS 2 guarantee a business event updates the consumer's DB only once?
12. What evidence proves integrity, schema, and delivery all succeeded?

**Guidance:** (1) the broker runs multiple protocol adapters over one routing store; (2) no; (3) AMQP JMS mapping depends on body type; (4) serialization can alter bytes; (5) no, HMAC/signatures + ACL/TLS are needed; (6) the provider assigns a new message ID; (7) prevents ACKing source while target is not durable; (8) idempotency by `eventId`; (9) disables expiry; (10) quarantine/investigate, do not hot-retry; (11) no; (12) raw hashes with `eventId` + schema validation + commit/ACK/inbox evidence.

## 17. Reference documents

- [Apache ActiveMQ Artemis — Protocols and Interoperability](https://artemis.apache.org/components/artemis/documentation/latest/protocols-interoperability.html): Core, OpenWire, AMQP, MQTT, STOMP, acceptors, and protocol adapters.
- [Apache ActiveMQ Artemis — AMQP](https://artemis.apache.org/components/artemis/documentation/latest/amqp.html): AMQP 1.0, JMS mapping conventions, and body conversion.
- [Apache ActiveMQ Artemis — Address Model](https://artemis.apache.org/components/artemis/documentation/latest/address-model.html): addresses, ANYCAST/MULTICAST, and queues.
- [Apache ActiveMQ Artemis — The Client Classpath](https://artemis.apache.org/components/artemis/documentation/latest/client-classpath.html): `artemis-jms-client` and `artemis-jakarta-client`.
- [Apache Artemis — Maven groupId migration](https://artemis.apache.org/artemis-tlp-groupid-migration): `org.apache.artemis` groupId starting in 2.50.0.
- [Apache Qpid — Qpid JMS](https://qpid.apache.org/components/jms/index.html): AMQP 1.0 client, Jakarta Messaging, and configuration.
- [Apache Qpid — Maven dependencies](https://qpid.apache.org/maven.html): Qpid JMS 2.x `jakarta.jms`, Qpid JMS 1.x `javax.jms`.
- [RFC 8259 — JSON](https://www.rfc-editor.org/rfc/rfc8259): JSON, UTF-8 encoding, and numbers.
- [RFC 8785 — JSON Canonicalization Scheme](https://www.rfc-editor.org/rfc/rfc8785): consistent JSON representation if canonical hashing/signing is required.
- [Jakarta Messaging Specification](https://jakarta.ee/specifications/messaging/): JMS message body/headers, acknowledgments, transactions, selectors.

> **Takeaway:** **Changing protocols does not mean preserving all metadata**, and **receiving a message does not mean data stayed unaltered or was processed once**. Within a single Artemis broker, prefer built-in protocol adapters/routing; when relaying between two brokers, preserve raw payload bytes, validate schema + SHA-256/HMAC, **commit target before ACKing source**, and rely on **`eventId`/idempotency** to handle duplicates.
