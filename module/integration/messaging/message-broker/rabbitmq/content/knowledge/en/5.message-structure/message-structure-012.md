# Protecting Sensitive Data in Body, Headers, and Logs

In an asynchronous messaging system using RabbitMQ, a message can travel from a Java/Spring AMQP application through an **exchange**, **bindings**, and **queues** to a consumer; on processing failures, it may be retried, dead-lettered, or saved for inspection. While those paths improve reliability, they also expand where data lives. A payload containing a phone number, token, or payment detail does not stay solely in publisher memory: it can sit on broker disks, inside dead-letter queues, in backups, in management tools, or in application logs.

This lesson belongs to the **Message Structure** chapter and focuses on safeguarding sensitive information across **bodies, headers/properties, and logs**. The goal is designing a message contract with enough metadata for routing, publisher confirms, consumer acknowledgements, retries, and cluster operations, while curbing unintended exposure of confidential data.

After this lesson, you will be able to:

- Identify data-exposure surfaces along a RabbitMQ message's path.
- Design bodies, AMQP properties, and application headers following **data minimization**.
- Distinguish TLS, broker authorization, application-level payload encryption, and storage controls.
- Write Spring AMQP publishers and consumers that avoid accidentally logging payloads or sensitive data.
- Handle data safely across retries, dead-letter queues, tracing, backups, and incidents.

## 1. Where Sensitive Data Can Surface

An AMQP 0-9-1 message is more than its body. When a publisher invokes `basic.publish`, the application sends **exchange**, **routing key**, **properties/headers**, and the **body** byte array. RabbitMQ uses exchanges and bindings to route messages into queues; consumers receive the body alongside properties. Normally, the broker does not need to parse JSON or decrypt business data inside the body to route.

```mermaid
flowchart LR
    PUB["Publisher / Java - Spring AMQP"] -->|"Body + properties + headers"| EX["RabbitMQ exchange"]
    EX -->|"Routing key + binding"| Q["Queue"]
    Q --> C["Consumer"]
    Q -->|"Reject / TTL / delivery-limit per config"| DLX["Dead-letter exchange"]
    DLX --> DLQ["Dead-letter queue"]
    PUB -.-> LP["Publisher logs and traces"]
    C -.-> LC["Consumer logs and traces"]
    Q -.-> BK["Stored data / replicas / backups"]
    Q -.-> MGMT["Management and observability tools"]
```

The diagram highlights surfaces that may store or expose data. **Not every default RabbitMQ log or metric records full payloads**; exposure depends on configuration, plugins, user permissions, and application logging. However, once an application prints the body or an operator inspects messages via tooling, data leaves the core processing path.

| Surface | Sensitive Data Example | Risk |
| --- | --- | --- |
| **Message body** | Full name, email, phone, address, account number, token | Queue readers or data copies can access contents |
| **Application headers** | `Authorization`, `customerEmail`, `sessionId`, `accessToken` | Headers easily leak into traces, debug dumps, DLQs, or admin UIs |
| **AMQP basic properties** | `messageId`, `correlationId`, `replyTo`, `userId`, `appId`, `type` | Identifiers may accidentally embed PII or leak internal structure |
| **Exchange, routing key, queue/vhost name** | `orders.customer-email@example.com` | Routing metadata gets recorded in logs, bindings, or management views |
| **Publisher/consumer logs** | `logger.info("message={}", message)` | Log aggregators replicate and retain data longer than queues |
| **Tracing/APM** | Span attributes, baggage, error details containing payloads | Data shipped to external observability backends outside processing boundaries |
| **Retry/DLQ/quarantine** | Original body and many properties | Data persists longer than expected; operators have read access |
| **Disk, replicas, snapshots, backups** | Persisted messages, replicated copies | Increases copy count and retention, even after ACK |

## 2. Defining "Sensitive" by Data Class and Purpose

Before encrypting or configuring TLS, determine what data a message **actually needs to carry**. Categorize data to establish rules:

| Data Class | Examples | Recommended Rule |
| --- | --- | --- |
| Access secrets | Passwords, API keys, refresh tokens, private keys, session cookies | **Keep out of messages** whenever avoidable; use dedicated short-lived authorization |
| Personal data | Email, address, phone number, user identifiers | Send only strictly required attributes; consider reference IDs or app-level encryption |
| Financial/health data | Card details, transactions, regulated records | Restrict access, storage, and retention per applicable compliance/system rules |
| Technical identifiers | `eventId`, `orderId`, `correlationId` | Use opaque IDs; avoid embedding names/emails/phones inside IDs |
| Operational info | `schemaVersion`, event type, outcome, timestamps | Loggable via allowlist, while still watching for re-identification risk |

Sensitivity depends on context: an `orderId` looks harmless, yet if it lets someone look up a customer's order, it still requires control. **Hashing an email** or swapping a name for an ID does not automatically anonymize data; values can still be guessed, correlated, or joined against other datasets.

### Choosing Data for an Event

Suppose Order Service needs to notify Billing Service that an order was created. Two designs:

**Bloated payload (avoid when Billing does not need it):**

```json
{
  "eventId": "evt-1001",
  "orderId": "O-1001",
  "customerEmail": "customer@example.invalid",
  "customerPhone": "+00-000-000-000",
  "shippingAddress": "Example Address",
  "paymentAccessToken": "DO-NOT-SEND-TOKENS"
}
```

**Minimal, contract-driven payload:**

```json
{
  "eventId": "7d59d511-8b76-4ac6-b2da-050c70252e40",
  "eventType": "orders.created",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T03:00:00Z",
  "data": {
    "orderId": "O-1001"
  }
}
```

The second example uses an **ID instead of personal details**. When Billing genuinely needs more details, it can query the owning service using its own identity and authorization, or receive a tightly scoped, protected payload per contract. Passing reference IDs introduces an availability dependency on the source service; plan timeouts, bounded retries, and read permissions accordingly. Do not rely on reference lookup if business rules demand an immutable point-in-time snapshot without a versioning mechanism.

## 3. Body: Protecting Content Before, During, and After Delivery

### 3.1. Minimize and Standardize the Contract

For every event, the contract should document **who emits, who consumes, purpose, permitted fields, retention, schema version, retry behavior, and viewing permissions**. JSON, Avro, and Protobuf can all leak secrets if schemas allow too much. `contentType=application/json` and `contentEncoding=UTF-8` only describe how bytes decode; they **do not protect confidentiality**.

Never serialize full domain objects or raw HTTP requests automatically without auditing fields. A new field added to a DTO or ORM entity can accidentally leak into events and logs. Use **dedicated event DTOs**, explicitly declare emitted fields, and test serializers to ensure no unexpected sensitive fields slip in.

### 3.2. TLS Protects Transport; It Does Not Hide Bodies from the Broker

With **AMQPS/TLS**, traffic between publisher and RabbitMQ—and between RabbitMQ and consumer—is encrypted across those connections. Clients must validate the server's **certificate chain and hostname**; TLS without proper verification can still connect to the wrong endpoint. If a load balancer terminates TLS or inter-node traffic crosses networks, verify how every remaining hop is secured.

TLS **does not provide end-to-end application encryption of the body**. The broker processes messages at network termination; messages may be written to queues, DLQs, disks, or replicas. Users authorized to read messages via UI/API see whatever plaintext the application sent. Host or storage disk encryption mitigates physical theft of disks or backups, yet does not stop authorized broker users or processes from reading queued messages.

| Mechanism | Primary Protection | Does Not Automatically Protect |
| --- | --- | --- |
| TLS with certificate verification | Bytes in transit are encrypted | Content after endpoint decryption, client logs, queued storage |
| RabbitMQ vhost/permissions/identity | Who can configure/access resources per grants | Secrets in logs, compromised clients, principals with message-read permissions |
| Volume/disk and backup encryption | Data at rest if physical media or backup files are stolen | Principals with logical access and active keys |
| Application-level payload encryption | Keeps body unreadable to intermediaries lacking decryption keys | Unencrypted metadata/routing keys/headers, decrypted endpoints, plaintext logs |
| Data minimization | Shrinks data exposed across every stage | Remaining data if permissions or defenses are misconfigured |

### 3.3. When Is Application-Level Payload Encryption Needed?

When data must stay confidential **even from intermediaries storing or routing messages**, publishers can encrypt the body before publishing so only authorized consumers decrypt it. Known as *application-level payload encryption*, this differs from TLS because the broker never needs plaintext decryption keys.

Illustrative envelope encryption flow:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant K as Key Management Service
    participant R as RabbitMQ
    participant C as Consumer
    P->>K: Request key / encryption material per permissions
    K-->>P: Material needed to encrypt
    P->>P: Serialize and encrypt body with AEAD
    P->>R: Publish ciphertext + non-secret metadata
    R-->>C: Deliver ciphertext
    C->>K: Request decryption per permissions
    K-->>C: Authorized decryption material
    C->>C: Verify tag, decrypt, validate schema
    C-->>R: ACK after successful processing
```

An encryption contract must specify:

1. **Vetted algorithms:** e.g., AES-GCM via trusted cryptographic libraries; use a unique nonce per encryption under the same key—typically a random 96-bit nonce per standard guidance. Never reuse a nonce with the same key.
2. **Key management:** use a KMS/HSM or dedicated key management service; grant decryption access only to authorized consumer identities. Never put secret keys, access tokens, or private keys in headers, bodies, or logs.
3. **Key identifier and version:** carry `keyId`, `algorithm`, and `envelopeVersion` as **non-secret metadata** so consumers select the right key and decryption logic.
4. **Integrity authentication:** use AEAD (such as AES-GCM) to detect ciphertext/tag tampering; if routing, `eventType`, or schema version must bind to the payload, include **additional authenticated data (AAD)** verified identically by both sides.
5. **Error policy:** if a wrong key or tag failure occurs, do not hot-retry endlessly; distinguish transient KMS outages from corrupted ciphertext or unauthorized decryption.
6. **Key rotation and backlogs:** messages in queues or DLQs may still reference older keys after rotation. Plan decryption of older backlog messages, key revocation, replays, and data deletion carefully.

Illustrative encrypted message contract (structure only):

```text
exchange             = orders.events
routingKey           = orders.created
contentType          = application/octet-stream
header x-envelope-v  = 1
header x-algorithm   = AES-GCM
header x-key-id      = opaque-key-reference
body                 = nonce || ciphertext || authentication-tag
```

The layout `nonce || ciphertext || tag` is simply **an application-defined convention**; libraries may emit ciphertext and tag in other arrangements. Specify exact byte layout and component sizes in the contract. Do not label the body `contentType=application/json` when it holds raw ciphertext unless the contract defines a **JSON envelope** wrapping properly encoded ciphertext. If compressing before encrypting, cap decompressed size and consider size-leakage risks; never roll your own crypto or use unauthenticated encryption.

**Trade-off:** encrypting payloads limits debugging and message inspection at the broker; content-dependent plugins or routing may stop working as expected. Keep **minimal, non-sensitive routing metadata** outside the encrypted body and tightly restrict who can view that metadata.

## 4. Headers and Basic Properties: Not a Secret Store

AMQP 0-9-1 provides standard **basic properties** (`contentType`, `contentEncoding`, `deliveryMode`, `priority`, `correlationId`, `replyTo`, `expiration`, `messageId`, `timestamp`, `type`, `userId`, `appId`) plus an **application headers** table attached by publishers. They are valuable for deserialization, tracing, routing, and request/reply correlation.

However, headers and properties are part of the message visible to clients, broker plugins, and management tools depending on permissions. They **are not secret storage**.

| Field | Good Examples | Avoid |
| --- | --- | --- |
| `messageId` | Random event ID, stable across retries | Phone number, email, token, concatenated customer name |
| `correlationId` | Random trace/flow ID revealing no business details | JWT, session cookie, HTTP `Authorization` header |
| `type` or `eventType` | `orders.created`, generic event name | Customer details or granular transaction contents |
| `contentType`, `contentEncoding` | `application/json`, `UTF-8`, or binary contract | Claiming uncompressed when body is compressed/encrypted |
| `schema-version` | Contract version number, e.g., `1` | Full schemas embedding customer data |
| `replyTo` | Reply queue within an allowed namespace | Email addresses or URLs containing credentials |
| `x-key-id` (app-defined) | Non-secret key reference in encryption contracts | Actual encryption keys or KMS credentials |

**Never copy HTTP headers wholesale into AMQP headers.** An HTTP request may carry `Authorization`, cookies, forwarded headers, or user traces. Forwarding all of them into messages weakens security, extends credential lifetimes, and exposes them to multiple downstream consumers. If authenticated user context must flow downstream, define minimal business claims and re-verify authorization at the consumer instead of trusting a raw `role=admin` string inside a message.

### Routing Keys, Queue Names, and Metadata Must Also Be Designed Carefully

Avoid routing keys like `orders.customer@example.invalid.created` or queue names containing customer names. Routing keys appear in logs, traces, binding tables, `basic.return` callbacks, and dead-letter metadata. Use generic values like `orders.created` to route by event type, and keep actual payload details inside the body under appropriate protection.

For *tenant isolation*, never assume a `tenantId` header alone guarantees isolation: consumers and brokers must enforce vhost/queue permissions or proper authorization layers. Shared clusters may still require separate vhosts, dedicated credentials, separate encryption keys, or infrastructure partitioning depending on required isolation.

## 5. Spring AMQP Example: Publisher Sending Only Permitted Data

Suppose Order Service needs to emit `orders.created` to Billing Service. The publisher builds a **minimal event DTO**, omitting payment tokens or login details. It uses `RabbitTemplate.send(...)` for exact control over body and properties matching a UTF-8 JSON contract.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.util.Map;

@Service
public class SafeOrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final ObjectMapper mapper;

    public SafeOrderEventPublisher(RabbitTemplate rabbitTemplate,
                                   ObjectMapper mapper) {
        this.rabbitTemplate = rabbitTemplate;
        this.mapper = mapper;
    }

    public void publishOrderCreated(String eventId, String orderId)
            throws JsonProcessingException {
        // Serialize only fields allowed by the event contract.
        Map<String, Object> data = Map.of(
                "eventId", eventId,
                "eventType", "orders.created",
                "schemaVersion", 1,
                "data", Map.of("orderId", orderId));

        byte[] body = mapper.writeValueAsBytes(data);
        Message message = MessageBuilder.withBody(body)
                .setContentType("application/json")
                .setContentEncoding("UTF-8")
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .setMessageId(eventId)
                .setHeader("schema-version", 1)
                .build();

        rabbitTemplate.send("orders.events", "orders.created", message);
    }
}
```

In production, `eventId` should be a non-PII identifier kept **constant across retries/outbox**. Calling the JSON mapper converts data into bytes; RabbitMQ does not strip secret fields once serialized. Depending on your contract, `orderId` itself may need protection; using a reference code here illustrates minimization rather than proving every order ID is non-sensitive.

`MessageDeliveryMode.PERSISTENT` and durable queues support persistence per queue semantics, which also increases storage-protection responsibilities. `send()` completing does not mean a consumer processed the event. For reliability, configure **publisher confirms**, handle **unroutable returns**, bound retries, and monitor event state.

### Illustrative Spring Boot TLS Configuration

```yaml
# Certificates, secrets, and hostnames must come from secure environment configuration.
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5671
    ssl:
      enabled: true
    publisher-confirm-type: correlated
    publisher-returns: true
```

This is an **illustrative configuration skeleton** only. Verify truststores/CAs, certificate hostname verification, TLS policies, credentials, vhosts, Spring Boot version options, and network settings. Never store plaintext passwords or private keys in repositories or logs. With `publisher-returns`, also configure `mandatory` and appropriate return handlers/callbacks to catch unroutable messages.

## 6. Consumer Example: Validating Payloads and Controlled Logging

At the consumer, security does not end when a message is read. Payloads are **untrusted input**: they may violate schemas, exceed size bounds, contain unexpected data, or fail decoding. Bound sizes, verify format, and log only allowlisted fields.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SafeOrderEventConsumer {
    private static final Logger log =
            LoggerFactory.getLogger(SafeOrderEventConsumer.class);
    private static final int MAX_BODY_BYTES = 64 * 1024;
    private final ObjectMapper mapper;

    public SafeOrderEventConsumer(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @RabbitListener(queues = "billing.orders")
    public void handle(Message message) {
        String messageId = message.getMessageProperties().getMessageId();
        // messageId must be a non-sensitive ID per system contract.
        if (message.getBody().length > MAX_BODY_BYTES) {
            log.warn("Reject order event: reason=body_too_large size={}",
                    message.getBody().length);
            throw new AmqpRejectAndDontRequeueException("Payload exceeds limit");
        }
        if (!"application/json".equalsIgnoreCase(
                message.getMessageProperties().getContentType())) {
            log.warn("Reject order event: reason=unsupported_content_type");
            throw new AmqpRejectAndDontRequeueException("Unsupported format");
        }

        JsonNode event;
        try {
            event = mapper.readTree(message.getBody());
        } catch (JsonProcessingException ex) {
            // Do not log body, parser source snippets, or detailed exception text.
            log.warn("Reject order event: reason=invalid_json");
            throw new AmqpRejectAndDontRequeueException("Invalid JSON");
        }
        if (event == null || !event.hasNonNull("eventId")
                || !event.hasNonNull("data")) {
            log.warn("Reject order event: reason=invalid_schema");
            throw new AmqpRejectAndDontRequeueException("Invalid schema");
        }

        // Production: validate version, field lengths/types, idempotency,
        // then execute business logic and commit before ACK.
        log.info("Order event accepted: messageId={}", messageId);
    }
}
```

This example uses Spring AMQP listener container's common default **`AcknowledgeMode.AUTO`**: the container ACKs upon normal method completion; on exception, reject/requeue behavior follows container and error-handler configuration. `AmqpRejectAndDontRequeueException` marks errors that should not requeue when handled appropriately; messages are dead-lettered only if the queue/DLX is configured properly. With **manual ACK**, call `basicAck`/`basicNack` on the right channel and ACK only after committing required work.

This is illustrative code, not yet production-complete: validate the full schema, limit field counts, JSON nesting depth, and decompressed sizes, verify producer roles, protect downstream data, and avoid logging unvetted identifiers. If a producer violates the contract and puts an email or access token in `messageId`, the final log line could still leak it; **validate/generate identifiers safely** before logging, or log a fresh application trace ID instead.

## 7. Logging and Tracing: Observable Without Copying Payloads

### 7.1. Common Leakage Paths

Code like the following is **unsuitable** when messages carry sensitive data:

```java
log.info("Received message: {}", message);
log.debug("Raw body: {}", new String(message.getBody()));
log.error("Failed to handle event, headers={}",
        message.getMessageProperties().getHeaders());
```

`Message.toString()`, header dumps, converter exceptions, HTTP client errors, stack traces, or debug logs can inadvertently print raw payloads, auth headers, or tokens; **exact behavior varies by library and version**. Moving from `INFO` to `DEBUG` does not remove the risk if debug logging gets enabled during a production incident and shipped to log collectors.

A log event should capture **processing state**, not message content:

```json
{
  "service": "billing-service",
  "event": "amqp_consume_failed",
  "queue": "billing.orders",
  "reasonCode": "INVALID_SCHEMA",
  "schemaVersion": 1,
  "payloadSizeBytes": 732,
  "retryCount": 2,
  "traceId": "opaque-random-trace-id"
}
```

Which fields are safe to log depends on system sensitivity. `queue`, `traceId`, `schemaVersion`, and payload size can still reveal operational behavior or enable user correlation, so logs still need access control, retention limits, and sampling.

### 7.2. Observability Allowlists

Define an explicit **allowlist of loggable fields** per event type: generic event name, stable error code, processing duration, retry count, payload length, and vetted non-secret trace IDs. Exclude `body`, full `headers`, `Authorization`, cookies, secrets, addresses, emails, and payment details.

**Redaction/masking is defense-in-depth**, not a substitute for allowlists. Regexes miss novel token formats, nested JSON, or encoded strings; hashed values can still be brute-forced or linked. Audit **exception logging, MDC/log contexts, APM span attributes, OpenTelemetry baggage, HTTP instrumentation, and trace sampling** because sensitive data can enter those channels without business code explicitly calling a logger.

### 7.3. Correlation IDs and Traces Are Not Public Data

`correlationId` and `traceId` link an event's journey. Use random identifiers without embedding emails or phone numbers, and control who can search logs by ID. Never use request tokens, JWTs, or session cookies as correlation IDs. When propagating trace context via AMQP headers, **forward only permitted tracing fields** in library-supported formats; never dump all baggage or HTTP request headers onto AMQP.

## 8. Dead-Letter, Retry, and Replay Create New Data Surfaces

On consumer failures, applications may call `basic.nack`/`basic.reject`, use retry queues, or route to a dead-letter exchange (DLX). Dead-lettered messages typically retain the original body and many properties while the broker appends/updates dead-letter metadata (such as history represented in `x-death` on AMQP 0-9-1 flows). Therefore, **routing a message to a DLQ does not scrub or hide sensitive data**.

| Stage | Risk | Appropriate Control |
| --- | --- | --- |
| Main queue | Payloads linger in backlogs, potentially persisted | Minimize data, enforce permissions, secure hosts/storage, set appropriate TTL/quotas |
| Retry queue | Retains full data during backoff delays; can accumulate | Purposeful TTLs, bounded retry counts, restricted read access |
| DLQ/quarantine | On-call staff inspect messages and may copy payloads into logs/tickets | Restrict UI/CLI permissions, redact procedures, enforce retention and replay rules |
| Replay | Old messages may match deprecated schemas or rotated encryption keys | Validate before replay, check codec/key versions, enforce idempotency |
| Backups/replicas | Copies persist outside active queues | Restrict backup access, encrypt at rest, enforce retention and deletion |

**TTL or ACKing a message does not guarantee immediate deletion of every physical copy.** Queues may hold paged files, disks reallocate blocks lazily, and replicas/backups have independent lifecycles. Compliance with deletion requirements must consider the entire system including replicas, backup schedules, and logs/traces—deleting from the active queue alone is insufficient.

For **quorum queues**, replicas improve node-fault tolerance while replicating data across multiple cluster members per configuration. Consensus and publisher confirms serve reliability—not payload anonymity or encryption. For classic queues, access control and storage protection still apply even when a single node holds queue data.

### Permanent Errors and Transient Errors Need Different Handling

Schema-invalid JSON, tampered ciphertext, or prohibited security fields are usually **unfixable via hot requeue**. Reject per policy, log safe error codes, and route to a controlled DLQ/quarantine or drop per policy. Temporary database or KMS outages merit **bounded retries with backoff**. For KMS, distinguish transient reachability issues from revoked keys or unauthorized decryption.

Never paste suspicious messages into tickets or chat via "copy payload to debug"; use trace IDs, risk-assessed verification hashes, filtered metadata, and access-controlled test environments instead.

## 9. Broker Permissions, Cluster Security, and Management Tools

RabbitMQ supports **authentication**, **vhost/resource-level authorization**, and TLS connections. Standard AMQP permissions split into **configure, write, and read** matched against resource name patterns. Provision publisher accounts with only publish permissions, consumer accounts with only consume permissions, and separate admin/monitoring accounts. Never share one admin credential across all services.

A vhost provides a logical namespace and permission boundary, yet **does not replace OS, network, or data encryption isolation**. When multiple teams/tenants share a cluster, review Management UI/API permissions, operator access, enabled plugins, and backup access. Whenever publishers or consumers connect from outside internal networks, enforce verified TLS, restrict ports via network policies/firewalls, and use proper secret management.

### Safe CLI Checks

The commands below inspect topology, consumers, and node health **without printing message bodies**:

```bash
# Message counts and consumers for queues in the default vhost.
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers

# Active connections and broker health.
rabbitmqctl list_connections name state channels
rabbitmq-diagnostics status

# Cluster status when queues/consumers become unavailable.
rabbitmqctl cluster_status
```

Running these commands requires appropriate system permissions; column names and CLI flags may vary by version. RabbitMQ Management UI and HTTP API, if enabled, can allow authorized users to read messages. Avoid calling *get messages* directly on production queues unless you fully understand ACK/requeue options, as fetching alters delivery state. When inspecting messages is necessary, use controlled procedures or isolated environments to protect business flows and content.

**Monitoring note:** ready/unacknowledged counts, throughput, connection states, and resource alarms provide essential operational visibility without logging payloads. If a plugin or tracing tool can export message contents, disable that feature by default and govern its scope/permissions separately.

## 10. Organizing Data Protection from Producer to Consumer

| Control Point | Publisher | RabbitMQ / Operations | Consumer |
| --- | --- | --- | --- |
| Body | Serialize only needed fields; encrypt if contracted | Authorization, storage and backup security | Validate schema, cap sizes, decrypt only when authorized |
| Headers/properties | Metadata allowlist; no tokens/PII | Restrict viewing and admin rights | Do not trust unverified headers; never log in full |
| Connections | Verified TLS, dedicated identity | TLS listener, ACLs, isolated vhosts/permissions | TLS + least-privilege identity |
| Logs/tracing | Log state and vetted IDs only | Compliant retention/ACL/logging policies | Safe error codes; never dump bodies or sensitive exception text |
| Retries/DLQ | Keep IDs stable on retry; avoid inflating data | Cap backlogs, restrict DLQ access, govern replay | Classify errors, idempotency, ACK at right boundary |
| Data lifecycle | Publish retention and access expectations | TTLs, backup retention, deletion and copy inventory | Do not store unneeded payload copies |

### Pre-Launch Checklist for New Event Types

1. **Contract:** every body field and header has a documented owner, purpose, and sensitivity classification.
2. **Minimization:** zero passwords, API keys, JWTs, or unnecessary personal data; routing keys and queue names contain no identifying info.
3. **Encryption:** TLS verified per hop; if payload encryption is needed, key management, versioning, and decryption errors are designed.
4. **Authorization:** publisher/consumer accounts and vhosts hold least privilege; Management/monitoring access is separated.
5. **Serialization:** `contentType`, `contentEncoding`, schema version, byte size, and decompressed limits are checked.
6. **Observability:** logs, traces, MDC, error handlers, and retry logs never print sensitive bodies/headers.
7. **DLQ/replay:** clear decisions on what gets dead-lettered, who can inspect it, when it expires, and how safe replay works.
8. **Failure drills:** test malformed publisher payloads, consumer exceptions, disconnect before ACK, publisher retry without confirm, transient KMS errors, node failover, and backlog spikes.
9. **Retained data:** define retention across queues, DLQs, logs, traces, snapshots, and backups, plus deletion workflows.

## 11. Practice Scenarios

**Scenario A — Token inside a header:** A publisher grabs the HTTP `Authorization` header and copies it straight onto the AMQP message for Billing Service to reuse. When the message hits the DLQ, the token appears in a debug UI. The fix is removing tokens from messages, defining Billing Service's own authorization, using service identities or proper delegation, and forwarding only minimal business claims when strictly necessary.

**Scenario B — Minimal body, excessive logging:** An event contains only an order ID and a shipping address. The consumer processes cleanly and calls `log.info("{}", message)`, sending the full body to a log aggregator with one-year retention. RabbitMQ TLS does not protect copies written to logs. Fix the logger with an allowlist, audit log access permissions, retention, and already-written copies.

**Scenario C — Overly broad DLQ access:** A queue carrying sensitive payloads fails format validation and routes to a DLQ for debugging. Data stays there longer than in the main queue while many operator accounts can read the DLQ. Restrict DLQ access and investigation workflows, build synthetic sample payloads for bug reports, and enforce retention and deletion/replay rules.

**Scenario D — Relying on TLS alone:** A team enables TLS between Java clients and the broker and concludes nobody outside the consumer can read payloads. That assumption fails if other personnel or services have permission to read queues, backups, or the Management API. Address logical authorization, storage/backup security, and application-level payload encryption if intermediaries must not read plaintext.

**Scenario E — Key rotation while backlogs exist:** A batch of messages was encrypted under an older key version, which was deleted immediately when producers switched to the new key. Consumers fail to decrypt queued messages, and DLQ replays fail as well. Key lifecycles must account for message retention and controlled key retirement/rotation; compromised keys need a separate incident-response playbook rather than retaining keys forever by default.

**Scenario F — Consumer commits then loses ACK:** The broker redelivers the message. The consumer must use a stable `eventId` to prevent duplicate business effects; store only minimal deduplication records and govern that table's retention. Never log full bodies on every redelivery just to investigate duplicates.

## 12. Self-Check Questions

1. How do body, application headers, AMQP basic properties, and routing keys differ? Which can accidentally carry sensitive info?
2. Why does enabling TLS not guarantee bodies stay secret from users authorized on RabbitMQ or backup systems?
3. If downstream only needs notification of `orders.created`, which fields would you include instead of sending full customer records?
4. Why keep JWTs or HTTP `Authorization` headers out of AMQP messages, even on durable queues inside a private network?
5. When encrypting payloads with AES-GCM at the application layer, which metadata must consumers receive to decrypt, and what must never be included?
6. Are failed messages sitting in a DLQ automatically safe regarding sensitive data? Which permissions, logs, and retention settings need checking?
7. Can you log `correlationId`? Under what conditions does even that ID require protection?
8. Why do publisher confirms, consumer acknowledgements, quorum queues, and idempotency serve reliability without solving content confidentiality?
9. When a consumer reads schema-invalid JSON, why does infinite requeue both spike load and prolong the exposure window of sensitive data?

## 13. Key Takeaways

**Protecting messages starts with choosing not to send unnecessary data.** Bodies need minimal schemas, strict input validation, and application-level encryption when required; headers/properties and routing keys carry only agreed, non-secret metadata; logs and traces stick to processing state and vetted error codes. TLS, vhost/queue authorization, key management, retries, dead-lettering, publisher confirms, consumer ACKs, backup security, and cluster operations each serve distinct goals. Only by examining the full message lifecycle—from publish through processing, redelivery, and copy deletion—can a RabbitMQ system remain both reliable and protected against sensitive data leakage.
