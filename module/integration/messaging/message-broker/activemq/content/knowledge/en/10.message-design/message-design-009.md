# Size Limits, Sensitive Data, and Java Serialization Risks

> **Chapter:** Message Design  
> **Scope:** Payload design and message protection policies when exchanging messages over **Apache ActiveMQ Classic** or **ActiveMQ Artemis**. Focuses on size limits, minimizing sensitive data exposure, and avoiding code-execution risks from **Java native serialization / JMS `ObjectMessage`**. JMS examples use **ActiveMQ Classic 5.x with `javax.jms`**; Artemis-specific resource controls are called out separately.

## 1. Learning outcomes and problem scenario

A document-generation service emits a `DocumentReady` event to the broker. If the producer embeds the entire 12 MiB PDF, tenant details, street address, and download token inside one message, the system hits three problems at once:

1. **Size:** slow consumers or broker hiccups can cause thousands of 12 MiB files to pile up in store, memory, network buffers, and backlogs.
2. **Sensitive data:** copies of the message in queues/topics, DLQs, backups, logs, and subscriber hosts can persist far longer than intended.
3. **Unsafe decoding:** if using `ObjectMessage` to transfer Java objects, payloads from producers or integration hops can trigger **Java deserialization** when the consumer calls `getObject()`.

The typical solution is emitting a **small, well-schematized message** carrying only identifiers and a safe reference to an access-controlled object store. Alongside this, applications enforce size limits before sending and before parsing, brokers cap resources, consumers validate data, and retention/DLQ policies are defined.

Recommended envelope example:

```json
{
  "eventId": "evt-20261117-001",
  "eventType": "DocumentReady",
  "schemaVersion": 1,
  "documentId": "doc-1842",
  "objectKey": "exports/doc-1842.pdf",
  "objectSizeBytes": 12582912,
  "sha256": "b4f3e8b6c1f69ce3c2c6bdcc1f78aee7ce7385303b3c3183d59c998597863114"
}
```

`objectKey` is an **application-defined internal key**, never an arbitrary URL provided by the sender for the consumer to fetch over the Internet. The SHA-256 value in the example only illustrates format; real applications must compute the checksum from the **actual file contents**. Do not assume including a checksum in a message guarantees authenticity by itself: the checksum source and payload must also be trusted, authenticated, and authorized.

## 2. Setting size limits at the right layer

There is no single "maximum ActiveMQ message size" across all versions, protocols, and configurations. Designers must distinguish:

| Limit layer | Unit and scope | What typically happens when exceeded? |
|---|---|---|
| **Application schema/payload** | UTF-8 bytes or binary bytes of **one business message**, defined by the engineering team | Producer rejects sending; consumer rejects processing or routes to controlled error handling |
| **Protocol/transport** | Frame/packet size, decoder limits, buffers, and sometimes timeouts | Connection rejected, closed, frame error, or send failure |
| **Destination/address memory** | Total memory or message volume tracked by the broker for a destination group | Flow control, paging, blocking, failing, or other broker-configured policy |
| **Disk/store and backlog** | Total unconsumed data, journal, paging, durable subscriptions, DLQs, and overhead | Producers throttled/blocked, broker runs out of disk, or operational outages |
| **Consumer** | Heap/memory, object sizes, parse/decompression limits, and processing time | `OutOfMemoryError`, timeouts, CPU spikes, or process instability |
| **External services** | HTTP body limits, object store, database column limits, API gateways, or downstream quotas | Work fails even though the broker accepted the message |

**Key point:** broker settings like `memoryLimit` or `max-size-bytes` **are not equivalent** to a per-payload size cap. They represent resource budgets across a destination/address where many messages share total usage. Conversely, a protocol frame limit rejects one oversized frame, yet does nothing against a backlog of millions of small messages.

### 2.1 Setting budgets by data type and SLO

An illustrative policy for a document-processing platform:

| Message type | Illustrative application budget | Handling approach |
|---|---:|---|
| Event carrying only IDs and status | Target ≤ 16 KiB; hard cap 64 KiB | Use schema-backed JSON and validate |
| Command carrying a few metadata fields | Hard cap 256 KiB | Check byte length before SEND and before parse |
| PDFs, images, videos, data exports | Never embed directly in events | Store in object storage; send object key + size + checksum |
| Compressed files or large decompressed content | Compressed byte cap **and** decompressed cap | Block zip/decompression bombs; validate format |

These figures are **illustrative conventions**, not ActiveMQ Classic/Artemis defaults or universal recommendations for every workload. Choose budgets based on peak throughput, subscriber count, processing SLAs, retention, storage, client library limits, and outage tolerance.

**Measure bytes, not characters:** the string `"đơn hàng"` has more UTF-8 bytes than visible characters. In Java, `String.length()` counts UTF-16 code units, **not** bytes on the wire. If your payload standard is UTF-8 JSON:

```java
byte[] utf8 = json.getBytes(java.nio.charset.StandardCharsets.UTF_8);
if (utf8.length > 256 * 1024) {
    throw new IllegalArgumentException("Message payload exceeds 256 KiB");
}
```

This checks only the application **body**; wire size still includes headers, framing, protocol encoding, and overhead. For `BytesMessage`, check raw byte count per contract rather than assuming every payload is UTF-8.

### 2.2 Why large messages pose risks even when the broker has disk

Suppose 100 messages/second, each **256 KiB**, and consumers pause for **120 seconds**:

```text
100 messages/s × 256 KiB = 25 MiB/s
25 MiB/s × 120 s = 3,000 MiB ≈ 2.93 GiB backlogged payload
```

That figure **excludes** metadata, journals/indexes, copies, replication, persistent store overhead, DLQ retention, or topic subscribers. If the same payload fans out to 20 separate durable subscriptions, total stored/delivered bytes can multiply dramatically compared to a single work queue. Cost scales with **delivery fan-out, physical copies, and backlog duration**, not just the size of one message.

With arrival rate `λ` and processing rate `μ` (messages/second), backlog grows roughly at:

```text
backlog_growth_messages_per_second = max(0, λ - μ)
backlog_growth_bytes_per_second ≈ backlog_growth_messages_per_second
                                  × average_payload_bytes
```

For safe capacity planning, add headroom for peak spikes, failure recovery, payload size variance, and JVM memory. Never provision disk solely from averages.

## 3. What does the broker actually do when resources fill up?

### 3.1 ActiveMQ Classic: flow control and system usage

ActiveMQ Classic implements **producer flow control** and resource budgets for **memory**, **store**, and **temporary store**. An illustrative queue policy:

```xml
<!-- Snippet placed inside existing policyEntries in Classic activemq.xml -->
<policyEntry queue="app.safe.>" producerFlowControl="true"
             memoryLimit="64 mb"/>
```

`memoryLimit="64 mb"` is a **destination memory budget per policy**, not an assertion that "no single message exceeds 64 MiB." `producerFlowControl="true"` lets the broker slow down or block producers when resource usage crosses policy thresholds. It does not replace application-level message budgets.

Broker-level budget example, **for structural reference only**:

```xml
<!-- Placed inside Classic broker, merged with existing systemUsage -->
<systemUsage>
    <systemUsage>
        <memoryUsage>
            <memoryUsage limit="512 mb"/>
        </memoryUsage>
        <storeUsage>
            <storeUsage limit="10 gb"/>
        </storeUsage>
        <tempUsage>
            <tempUsage limit="2 gb"/>
        </tempUsage>
    </systemUsage>
</systemUsage>
```

Note that a real `systemUsage` section may already exist alongside persistence adapters, temp stores, and other attributes. **Never add a duplicate section or overwrite the entire existing block blindly**; merge values appropriately for your Classic version and host capacity. Verify on a lab broker before deploying.

Additionally, an OpenWire connector can restrict **frame size**:

```xml
<transportConnector name="openwire-lab"
    uri="tcp://127.0.0.1:61616?wireFormat.maxFrameSize=1048576"/>
```

`wireFormat.maxFrameSize` is interpreted within the **OpenWire encoder/transport**, so verify against your client/Classic versions and framing details. Never rely on one transport cap alone to claim your system enforces a "1 MiB logical message max" across STOMP, MQTT, JMS, and HTTP bridges—other connectors have their own size settings.

### 3.2 Artemis: address paging and full-address policies

Artemis manages resources via **address settings**. Example:

```xml
<!-- Snippet inside <address-settings> of Artemis broker.xml -->
<address-setting match="app.safe.#">
    <max-size-bytes>67108864</max-size-bytes>
    <address-full-policy>BLOCK</address-full-policy>
</address-setting>
```

`max-size-bytes=67,108,864` corresponds to **64 MiB** at the **address** level, not a max single-body size. With `BLOCK`, producers can block once the address hits the limit per broker/protocol mechanics. Besides `BLOCK`, Artemis supports policies such as **PAGE**, **FAIL**, or **DROP** depending on version/configuration. `DROP` is unsuitable for mandatory tasks since it can discard messages; `PAGE` shifts pressure onto disk, requiring disk capacity monitoring.

Artemis **large-message support** helps handle oversized payloads via segmented storage/streaming in certain scenarios. Client-side options like `minLargeMessageSize` and large-message storage policies must be verified against your version and protocol. This feature **does not eliminate** network, disk, backlog, authorization, or processing risks for huge files, nor does it apply uniformly to every STOMP/MQTT client.

### 3.3 Choosing the right response when a message is too large

| Situation | Desired action |
|---|---|
| Producer builds payload exceeding business budget | **Reject at the producer**, return a clear error code, or store the file outside the broker |
| Consumer receives oversized message from another source or older version | **Do not deep-parse or deserialize**; emit metrics, classify error, and route to quarantine/DLQ per policy |
| Broker exhausts memory or disk | Enable appropriate flow control/paging/fail policies, monitor, drain backlog, and rate-limit producers |
| Payload references a large downloadable file | Pass a **controlled reference**, verify checksum, cap downloaded bytes, enforce quotas and object TTL |
| Producer blocks on flow control | Enforce timeouts and backoff retries; never spin-retry infinitely or build unbounded in-memory queues |

**Failure paths are part of the design:** if the broker rejects SEND, the application must know whether the event was recorded. When state is uncertain, retries can create duplicates. Use a stable `eventId`, an outbox when events originate in a database, and idempotent consumers to stay safe.

## 4. When to send a reference instead of embedding content?

For PDFs, images, or PII-heavy documents, use the **claim check** pattern:

```mermaid
sequenceDiagram
    participant P as Producer
    participant O as Object store
    participant B as ActiveMQ
    participant C as Consumer
    P->>O: Upload document (least-privilege write)
    O-->>P: objectKey + checksum + byteSize
    P->>B: Small event: objectKey, size, checksum
    B-->>C: Deliver event
    C->>O: Download file using authorized identity
    O-->>C: Stream bytes
    C->>C: Check size, hash, file type, and process
    C->>B: ACK/commit after safe business state
```

**Benefits:** backlogs hold tiny metadata, consumers fetch content only when needed, and object stores enforce independent access/retention policies. **Costs:** managing file lifecycles, coordinating upload vs. publish, handling files deleted before consumer retries, and verifying integrity.

A safe implementation requires:

- Accepting `objectKey` only under an **allowed namespace/prefix**, using the object-store SDK with a fixed configured endpoint. **Never take an arbitrary URL from a message and HTTP GET it**; if URLs are used, guard against SSRF, redirects, internal network access, and DNS rebinding.
- Validating the declared `objectSizeBytes` and capping **actual streamed bytes downloaded**; verifying SHA-256 after reading rather than trusting `Content-Length` headers.
- Enforcing tenant/context-scoped read permissions and short expirations rather than placing **long-lived pre-signed URLs** or access tokens inside queues.
- Cleaning up orphaned objects ("uploaded successfully, publish failed") and retaining objects long enough for retries/DLQs without keeping them forever.
- Defining ACK timing: if file processing fails, apply bounded retries or DLQ; if business changes commit before JMS ACK fails, deduplicate.

**Multi-message chunking** should only be used when streaming through a broker is explicitly designed. Splitting a file into N messages requires managing `chunkId`, sequence order, overall checksum, missing chunks, timeouts, cleanup, and assembly state. For large files and multiple consumers, object storage + reference events is usually far simpler.

## 5. Where does sensitive data live after a message is sent?

A message does not vanish just because a consumer logs "Processed." Depending on configuration, copies of the same payload can reside in many places:

```mermaid
flowchart LR
    P["Producer"] --> B[("Broker store / journal")]
    B --> Q["Queue / durable subscription"]
    Q --> C["Consumer memory / logs"]
    Q --> R["Redelivery / retry"]
    R --> D[("DLQ")]
    B --> K[("Snapshot / backup")]
    B --> M["Monitoring / trace"]
```

| Location | Primary risk | Appropriate control |
|---|---|---|
| Producer/app logs | Logging full payloads, tokens, or PII on error debugging | Log only ID, type, byte count, and status; configure redaction |
| Broker journal/page/store | Disk files, temp files, and backups retain readable data | Encrypt disks/volumes, ACLs, backup encryption, retention |
| Multi-subscriber topics | One message reaches groups that should not see the data | Scope publish/consume permissions per destination; minimize payloads |
| Retry/redelivery | Payload traverses multiple processes, extending exposure lifetime | Retry caps, backoff, idempotency, minimal error logging |
| Dead-letter queue | "Poison" data sits around indefinitely because no worker processes it | Dedicated DLQ permissions, TTL/retention, audited replay/redact/delete |
| Metrics/APM/tracing | Tags/spans capture customer names, emails, or sensitive keys | Use pseudonymous IDs only; avoid high-cardinality PII labels |
| Consumer heap/dumps | Heap dumps can hold plaintext messages and tokens | Restrict debug/dump access, treat artifacts as sensitive, cap retention |

### 5.1 Classifying data fields before creating a schema

| Data category | Examples | Recommendation in messages |
|---|---|---|
| **Technical identifiers** | `eventId`, `documentId`, `schemaVersion` | Usually required; still evaluate whether they reverse-map to PII |
| **Non-sensitive business attributes** | `eventType`, UTC timestamp, processing status | Fine to include if consumers genuinely need them |
| **PII** | Full name, email, phone, address, government ID | Minimize; prefer IDs/references with authorized lookup at source |
| **Financial/medical/high-sensitivity data** | Account numbers, personal case details | Strictly minimize; use dedicated services and explicit access controls |
| **Access secrets** | Passwords, refresh tokens, API keys, private keys | **Never send in payloads, headers, or properties.** Use secret management and service identities |
| **File contents** | Scans, invoices, contracts | Use ACL-protected, encrypted storage and put only references in messages |

**JMS headers and properties are data too**—they can be logged, shown in broker consoles, or exported to monitoring tools. Never put emails or tokens into `JMSCorrelationID`, `JMSReplyTo`, selector properties, or destination names. Even `JMSXGroupID` carrying business keys must be reviewed for information leakage.

### 5.2 TTL and expiration are not a complete data-deletion policy

Example JMS producer setting TTL:

```java
producer.setTimeToLive(30 * 60 * 1000L); // 30 minutes
producer.send(message);
```

TTL causes a message to **expire from delivery eligibility** under provider semantics, yet it does not prove every byte copy was wiped from journals, backups, DLQs, logs, heap dumps, or downstream systems. Artemis expiry addresses/queues, Classic DLQs, backup rotation, and data-deletion policies must be managed **separately**. An infinitely retained DLQ can violate data retention rules even when the main queue expires messages after hours.

**Access control** is an essential defense layer: producers only SEND where required, consumers only READ their designated destinations, and admin consoles/DLQs have separate permissions. Selectors only filter deliveries and **do not isolate tenants securely**. In multi-tenant designs, isolate namespaces/destinations and ACLs properly rather than relying solely on a `tenantId` inside the payload.

### 5.3 Encryption and incident handling

- **Encryption in transit (TLS):** use TLS-enabled connectors/acceptors and validate server certificates; apply mTLS where required.
- **Encryption at rest:** protect broker storage, paging, backups, and object stores with independently managed, rotated, access-controlled keys.
- **End-to-end payload encryption:** useful if brokers/operators must not read contents. Note that it impacts selectors, indexing, and ops tooling; design key management, rotation, and authorized DLQ decryption workflows.
- **Safe observability:** log `eventId`, `type`, `payloadBytes`, `consumerName`, `deliveryCount`, and coded validation errors; avoid logging raw bodies or exceptions dumping whole payloads.

Encryption does not replace data minimization: storing the same sensitive payload across 12 systems still widens your exposure surface.

## 6. Java serialization: why is JMS ObjectMessage dangerous?

**Java native serialization** (typically via `java.io.Serializable`) encodes an **object graph** into bytes. JMS `ObjectMessage` lets a message carry a serialized Java object that gets deserialized on the consumer.

A pattern **to avoid** at untrusted or cross-service boundaries:

```java
// RISKY PATTERN: never use for messages from untrusted sources.
ObjectMessage incoming = (ObjectMessage) consumer.receive();
Object value = incoming.getObject(); // Can trigger deserialization.
OrderCommand command = (OrderCommand) value;
```

The danger is not the cast to `OrderCommand`, but **`getObject()`** (or any point where libraries perform deserialization). Java's deserialization machinery can invoke class callbacks inside the graph—such as `readObject`, `readResolve`, and gadget chains from classpath dependencies. With crafted input and available gadgets, consequences include arbitrary code execution, data exfiltration, or denial-of-service—**without the consumer author explicitly calling any dangerous method**.

Even without exploit gadgets, `ObjectMessage` still causes:

1. **Fragile compatibility:** class names, `serialVersionUID`, class hierarchies, and dependencies must stay synchronized; version skew breaks consumers.
2. **Resource exhaustion risks:** deeply nested graphs, huge collections, and allocations during parsing can trigger OOM or CPU spikes.
3. **Language lock-in:** Python, Go, and Node.js cannot cleanly consume Java-serialized objects, blocking polyglot integration.
4. **Poor auditability:** schemas are hard to govern, and payloads are opaque to contract tests and observability tools.
5. **Bridge risks:** connectors/protocol converters may forward raw bytes without preserving meaningful semantics for receivers on the other side.

### 6.1 Trust boundary: an internal producer can still be a malicious source

Never justify unrestricted deserialization with "the broker is only on the internal network." A compromised producer credential, breached service, replayed DLQ message, or bridged input can deliver malicious payloads to a consumer. **Signing/TLS/authentication** verify transport or identity as configured, yet do not automatically make an arbitrary Java object graph safe to deserialize.

```mermaid
flowchart LR
    U["Producer / bridge / data source"] --> B[("ActiveMQ")]
    B --> C["Consumer receives ObjectMessage"]
    C --> D{"Deserialize object graph"}
    D --> E["Class callbacks / gadgets<br/>on classpath"]
    D --> F["OOM / DoS / version mismatch"]
```

**Preferred approach:** reject `ObjectMessage` across trust boundaries, transmit plain data with explicit schemas (JSON, Protobuf, Avro, etc. as required), validate before use, and never enable unrestricted polymorphic deserialization driven by sender-supplied class names.

### 6.2 ActiveMQ Classic: trusted-package lists are a mitigation layer

ActiveMQ Classic offers a **trusted packages** mechanism for Java `ObjectMessage` in supported versions. Example allowlist in the Classic JMS client:

```java
import java.util.Collections;
import org.apache.activemq.ActiveMQConnectionFactory;

ActiveMQConnectionFactory factory =
        new ActiveMQConnectionFactory("tcp://127.0.0.1:61616");
factory.setTrustedPackages(
        Collections.singletonList("com.example.messaging.dto"));
```

Allowlist only **audited** DTO packages. Nested fields may require adding their classes/packages as well; test the exact payload structure and dependencies. Classic also supports the `org.apache.activemq.SERIALIZABLE_PACKAGES` environment/system property in supported versions; its scope can differ from per-factory/client configuration.

**Never set `trustAllPackages=true` or wildcard all packages just to "fix" deserialization errors.** An allowlist only narrows which classes can be instantiated—it **does not prove allowed classes are harmless** and does not bound graph depth, object count, or payload size. If legacy systems still require `ObjectMessage`, combine source restrictions, JVM deserialization filters where applicable, resource limits, dependency patching, and a migration plan to plain data schemas.

**Artemis has its own JMS client, deserialization protections, and version-specific configuration.** Never copy Classic property or method names directly to Artemis. On an Artemis deployment, verify your client/broker versions, deserialization allow/deny lists, and JVM class policies before accepting `ObjectMessage`. If safety boundaries cannot be proven, **switching payload formats** is the more durable engineering choice.

### 6.3 What format checks alone cannot solve

Even JSON can fail if you:

- Parse deeply nested objects/arrays or massive field counts.
- Trust a `className` field to load classes dynamically or enable unrestricted polymorphic typing.
- Decompress strings/blobs without bounding expanded output size.
- Allow URL references in JSON to hit internal networks or sensitive endpoints.
- Skip version/schema validation before writing mistyped values to a database.

Safe formats therefore require **size limits, depth limits, schema validation, enum allowlists, authorization, and timeouts**. The goal is verifying a **data contract**, never reconstructing an arbitrary behavior-bearing object graph.

## 7. Java JMS lab: TextMessage with byte limits and schema checks

The following lab implements `send` and `receive` modes on **ActiveMQ Classic 5.x** using `javax.jms.TextMessage` and JSON with a Java 17 `record` DTO. The payload **contains no personal data** and carries only an illustrative object key. The program checks byte size **before send and before parse**, validates the schema/fields, and commits the JMS transaction only after validation succeeds.

**Assumptions:** Classic TCP broker at `tcp://127.0.0.1:61616`, queue `lab.safe.envelopes` exists or broker allows auto-creation; optional credentials via `BROKER_USER` and `BROKER_PASSWORD`. No PDF is actually downloaded in this demo; the object key purely exercises the contract.

### 7.1 Gradle configuration

`settings.gradle`:

```groovy
rootProject.name = 'safe-message-lab'
```

`build.gradle`:

```groovy
plugins {
    id 'java'
    id 'application'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'org.apache.activemq:activemq-client:5.18.3'
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
}

application {
    mainClass = 'lab.SafeMessageLab'
}
```

Library versions are pinned to illustrate the API; before production use, align with organization-approved versions and security patches. `javax.jms` matches the Classic 5.x client branch above; do not switch imports to `jakarta.jms` while keeping that dependency.

### 7.2 Complete source code

Create `src/main/java/lab/SafeMessageLab.java`:

```java
package lab;

import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class SafeMessageLab {
    private static final int MAX_BODY_BYTES = 256 * 1024;
    private static final long MAX_REFERENCED_FILE_BYTES = 20L * 1024 * 1024;
    private static final String QUEUE = "lab.safe.envelopes";
    private static final ObjectMapper JSON = new ObjectMapper()
            .enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES)
            .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

    public record DocumentReady(
            String eventId,
            int schemaVersion,
            String objectKey,
            long objectSizeBytes) {
    }

    private SafeMessageLab() { }

    public static void main(String[] args) throws Exception {
        if (args.length != 1 ||
                (!"send".equals(args[0]) && !"receive".equals(args[0]))) {
            System.err.println("Usage: send | receive");
            return;
        }

        String url = env("BROKER_URL", "tcp://127.0.0.1:61616");
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        Connection connection = user == null || user.isBlank()
                ? factory.createConnection()
                : factory.createConnection(user, password);
        Session session = null;
        try {
            session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            Queue queue = session.createQueue(QUEUE);
            if ("send".equals(args[0])) {
                send(session, queue);
            } else {
                connection.start();
                receive(session, queue);
            }
        } catch (Exception failure) {
            if (session != null) {
                try {
                    session.rollback();
                } catch (JMSException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
            }
            throw failure;
        } finally {
            try {
                if (session != null) {
                    session.close();
                }
            } finally {
                connection.close();
            }
        }
    }

    private static void send(Session session, Queue queue)
            throws Exception {
        DocumentReady data = new DocumentReady(
                UUID.randomUUID().toString(),
                1,
                "exports/doc-1842.pdf",
                12L * 1024 * 1024);
        validate(data);

        String payload = JSON.writeValueAsString(data);
        int bytes = utf8Bytes(payload);
        if (bytes > MAX_BODY_BYTES) {
            throw new IllegalArgumentException("Payload too large: " + bytes);
        }

        MessageProducer producer = session.createProducer(queue);
        try {
            producer.setDeliveryMode(DeliveryMode.PERSISTENT);
            producer.setTimeToLive(3_600_000L); // TTL: 1 hour.
            TextMessage msg = session.createTextMessage(payload);
            msg.setStringProperty("eventType", "DocumentReady");
            msg.setStringProperty("eventId", data.eventId());
            producer.send(msg);
            session.commit();
            System.out.println("SENT eventId=" + data.eventId()
                    + " payloadBytes=" + bytes);
        } finally {
            producer.close();
        }
    }

    private static void receive(Session session, Queue queue)
            throws Exception {
        MessageConsumer consumer = session.createConsumer(queue);
        try {
            Message message = consumer.receive(10_000);
            if (message == null) {
                System.out.println("No message in 10 seconds");
                return;
            }
            if (!(message instanceof TextMessage)) {
                throw new IllegalArgumentException(
                        "Unsupported JMS message type");
            }
            String payload = ((TextMessage) message).getText();
            if (payload == null || utf8Bytes(payload) > MAX_BODY_BYTES) {
                throw new IllegalArgumentException("Missing/oversized body");
            }

            DocumentReady data = JSON.readValue(payload, DocumentReady.class);
            validate(data);
            if (!data.eventId().equals(
                    message.getStringProperty("eventId"))) {
                throw new IllegalArgumentException("Event ID mismatch");
            }

            // Production implementation: verify objectKey permissions, download
            // with quota, verify hash, write idempotently to DB BEFORE JMS commit.
            System.out.println("ACCEPTED eventId=" + data.eventId()
                    + " objectSizeBytes=" + data.objectSizeBytes());
            session.commit();
        } finally {
            consumer.close();
        }
    }

    private static void validate(DocumentReady data) {
        if (data.schemaVersion() != 1
                || data.eventId() == null
                || !data.eventId().matches("[a-f0-9-]{36}")
                || data.objectKey() == null
                || !data.objectKey().matches(
                        "exports/[A-Za-z0-9_-]{1,64}\\.pdf")
                || data.objectSizeBytes() <= 0
                || data.objectSizeBytes() > MAX_REFERENCED_FILE_BYTES) {
            throw new IllegalArgumentException("Invalid envelope");
        }
    }

    private static int utf8Bytes(String text) {
        return text.getBytes(StandardCharsets.UTF_8).length;
    }

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }
}
```

**Run** once the broker and Gradle are ready:

```bash
gradle run --args="send"
gradle run --args="receive"
```

If using the Gradle Wrapper, replace `gradle` with `./gradlew` on Linux/macOS or `.\gradlew.bat` on Windows. Expected output is a line `SENT eventId=... payloadBytes=...` followed by `ACCEPTED eventId=... objectSizeBytes=12582912`. The producer transmitted a **tiny JSON message** referencing a 12 MiB file without pushing 12 MiB through the broker.

**Intentional limitations of this lab:**

- `receive` only validates the envelope and prints a safe log line; it **does not download the file, verify the checksum, check tenant authorization, or write to a database**. Production code must do all of those before `session.commit()`.
- The regex enforces only **basic key format**. File authorization must be checked by the object store/application using **identity and tenant**, never inferred from the `exports/` prefix alone.
- Checking the body with `String.getBytes(UTF_8)` does not completely bound wire/frame size. Enforce limits at gateways, connectors, and brokers as needed.
- If a schema-invalid message rolls back repeatedly, it becomes a **poison message**. Configure redelivery limits, DLQ routing, alerts, and safe inspection procedures rather than infinite retries.
- A JMS transaction covers only send/receive on the JMS session; it does not create a distributed transaction with object storage or a database.

### 7.3 Verifying oversized-message handling

Modify the lab producer to emit a string larger than `MAX_BODY_BYTES` and verify the program **rejects it before SEND**. Then use a non-compliant test producer to send an oversized message to a **test queue**: the consumer must raise a validation failure **without parsing JSON or reading `ObjectMessage`**, and redeliveries/DLQ routing must match configured policy.

For compressed payloads, enforce limits on **downloaded size**, **decompressed size**, and **CPU/time budgets**. A 100 KiB compressed file can expand into hundreds of MiB; capping only compressed bytes is insufficient.

## 8. Safely testing ObjectMessage and deserialization risks

You do not need to build exploit gadgets to evaluate your design. Test in a clean lab environment:

1. Send a valid JSON `TextMessage`; verify the consumer processes it without native Java deserialization.
2. Send an `ObjectMessage` or unexpected message type to a **test queue** using a QA-controlled producer; verify the JSON-contract consumer **rejects by message type** without ever calling `getObject()`.
3. For a **mandatory legacy `ObjectMessage`** flow, test with a simple DTO in an allowlisted package and confirm unapproved classes are blocked at the appropriate client/boundary.
4. Test deeply nested JSON, oversized JSON, missing fields, wrong `schemaVersion`, duplicate `eventId`, and malformed `objectKey`; verify the consumer classifies errors, performs no writes, and never logs full payloads.
5. Measure heap/CPU while sending near-max messages across multiple consumers; test broker behavior when memory/disk fills.

Never run untrusted payloads or gadget-deserialization tests on production brokers. The QA goal is **proving the boundary rejects invalid inputs** and confirming the contract does not depend on binary class graphs.

## 9. Failure modes to design for before release

| Failure mode | Impact of weak design | Mitigation |
|---|---|---|
| Producer puts 100 MiB files onto a queue with thousands of jobs | Backlog/disk/memory explode; consumers OOM | Payload budget, object-store references, producer flow control, quotas |
| Producer sends tiny compressed JSON that expands hugely | Consumer CPU/heap DoS | Max compressed bytes + max expanded bytes + timeouts/depth limits |
| Topic broadcasts PII payloads to multiple subscribers | Sensitive data leaks beyond need-to-know scope | Separate destinations and ACLs; minimal payloads; authorized PII fetch |
| DLQ retains raw national IDs and contracts for months | Sensitive data over-retained | Dedicated DLQ ACLs, retention, redaction, and audited delete/replay |
| Consumer deserializes `ObjectMessage` from a compromised account | Gadget execution/DoS or data exposure | Avoid `ObjectMessage`; strict allowlist/filter for legacy, lock down producer accounts |
| Java class versions diverge between producer and consumer | `ClassNotFoundException` or `InvalidClassException` | Versioned plain data schemas and contract tests |
| Broker blocks producer due to flow control | Hanging requests, retry storms, unclear errors | Timeouts, backoff, circuit breakers, outbox, and telemetry |
| Producer uploads file then crashes before publish | Orphaned objects remain forever | Reconciliation/cleanup for unreferenced objects |
| Consumer ACKs before downloading file, download fails | Message lost from queue while work never finished | ACK/commit after safe state, retries, and idempotency |
| Message carries user-supplied URL and consumer fetches it | SSRF and internal network probing | Restricted-namespace `objectKey`, fixed SDK endpoint |

## 10. Message design and security review checklist

Before promoting an ActiveMQ Classic/Artemis messaging flow to production, confirm:

- [ ] Defined **per-event/command byte caps** checked at both producer and consumer, distinct from broker `memoryLimit`/`max-size-bytes`.
- [ ] Large files live outside the broker; messages hold only validated object key/size/hash, with file access controls and lifecycles.
- [ ] Broker configures memory/store/address limits, flow-control/paging/fail policies, and alerts on backlog, disk, and heap.
- [ ] Consumers enforce size limits before parsing, depth limits, and decompression limits, rejecting non-schema-compliant input.
- [ ] Arbitrary Java objects are not sent via `ObjectMessage`; any mandatory legacy use has version-specific allowlists/filters and a migration plan.
- [ ] No unnecessary secrets/PII appear in bodies, headers, destinations, correlation IDs, logs, or traces.
- [ ] TLS, broker ACLs, DLQ/management permissions, disk/backup encryption, and object-store permissions are verified.
- [ ] TTL, redelivery, DLQs, backup retention, and downstream data stores are governed consistently.
- [ ] Stable `eventId` across retries, idempotent consumers, minimal logging, and poison-message alerting are in place.
- [ ] Tested oversized messages, malicious inputs, crash/restart, full storage, invalid schemas, untrusted classes, and DLQ replays.

### Self-check questions

1. Why are Classic's `memoryLimit="64 mb"` and Artemis's `max-size-bytes` insufficient to guarantee every single message is at most 64 MiB?
2. A queue receives 100 messages/s × 256 KiB while consumers stop for two minutes. Excluding overhead, roughly how much backlog storage is needed?
3. Why can checking `json.length()` fail when payloads include Vietnamese text or emoji?
4. A message's TTL expires, yet copies remain in the DLQ, backups, or logs. How does that impact data-deletion policies?
5. Why does casting `(OrderCommand)` after `ObjectMessage.getObject()` not prevent gadget deserialization?
6. If trusted packages are enabled for a legacy consumer, what risks still remain?
7. For file-bearing events, what controls prevent `objectKey` from becoming an arbitrary file-read path or SSRF vector?
8. If the database commits and the JVM crashes before JMS ACK, how do you avoid re-executing business logic upon redelivery?

**Conclusion:** Safe message design begins with **small payloads, explicit byte limits, and strict schemas**, continues with **sensitive-data governance across the full lifecycle** from producer through DLQ/backups, and ends with **consumers processing data only after validation**. ActiveMQ Classic and Artemis provide flow control, storage/paging, routing, and durability, yet those features never replace application-level payload bounds. Above all, **JMS `ObjectMessage` and Java native deserialization must not cross trust boundaries**: plain schema-governed data, type/size checks, access controls, and deduplication are far more reliable, maintainable, and secure.
