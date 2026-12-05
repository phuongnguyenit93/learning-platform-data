# Reducing Message Size with External Data References

A Spring AMQP application may need to transmit multi-MiB JSON reports, PDF documents, images, AI processing outputs, or large record sets through RabbitMQ. The simplest approach is stuffing the entire payload into `RabbitTemplate.convertAndSend(...)` and reading it back in `@RabbitListener`. Yet as message rates, queue replicas, `prefetch`, and consumer counts grow, large payloads can put heavy pressure on broker storage, network bandwidth, memory, and latency.

The **Claim Check pattern** (sending a **reference instead of the full content**) solves this by storing large payloads in an **external data store** and sending only a **small message carrying a reference key** over RabbitMQ. The consumer reads the small message, fetches the payload from the external store, verifies its integrity, and executes business logic. This is a **trade-off**: it relieves the broker while adding a network hop, storage costs, lifecycle management, and broken-reference risks.

This lesson belongs to the **Performance** chapter of the **SPRING_AMQP** module. We apply `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, ACK/NACK, retries, dead-lettering, transactions, and observability to build a Claim Check pipeline that is both fast **and reliable**, rather than merely shrinking the AMQP body.

> **Key message:** Only ACK after the referenced payload has been fetched and required work completes. **A RabbitMQ publisher confirm does not prove the object still exists**, and **a successful object upload does not prove the reference message reached the broker**. The two systems do not share a transaction; you must design recovery for every failure window.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain Claim Check and the distinctions among **payload**, **envelope/reference**, **object key**, **event ID**, **checksum**, and **business state**.
2. Analyze when large payloads impact broker memory/disk, replication, network, prefetch, and consumer concurrency.
3. Design a compact, versioned JSON envelope with immutable keys, size, and SHA-256.
4. Write a Spring AMQP producer that stores payloads in object storage first, publishes references via `RabbitTemplate`, and checks publisher confirms/returns.
5. Write a `@RabbitListener` consumer that parses references, downloads objects, checks size/checksum, processes idempotently, and ACKs post-transaction.
6. Handle cases where the object exists without a published reference, the reference was published but the object fails to download, or an ACK is lost.
7. Design **outbox + cleanup/reconciliation**, TTL/retention, and DLQ policies to avoid orphan objects or dangling references.
8. Guard against unauthorized access, leaked presigned URLs, and tampered content.
9. Benchmark **end-to-end system performance**, not merely RabbitMQ message size.

## 2. How Does Claim Check Work?

Instead of sending a 5 MiB JSON body through RabbitMQ, the producer does two things:

1. Stores the full 5 MiB payload in object storage—for instance, an S3 bucket at key `claims/v1/9f0.../payload.json`.
2. Publishes a small envelope of a few hundred bytes saying **which payload**, **where it lives**, and **how to verify it**.

The consumer receives the small envelope, reads the object using its service permissions, verifies the hash, and then runs business logic.

```mermaid
sequenceDiagram
    participant API as Producer / API
    participant OBJ as Object Storage
    participant MQ as RabbitMQ
    participant C as @RabbitListener
    participant DB as Business DB

    API->>OBJ: PUT large immutable payload
    OBJ-->>API: PUT succeeds
    API->>MQ: Publish small Claim Check envelope
    MQ-->>API: Publisher confirm
    MQ->>C: Deliver envelope
    C->>OBJ: GET object by key
    OBJ-->>C: Payload bytes
    Note over C: Verify size + SHA-256 + schema
    C->>DB: Idempotent transaction
    DB-->>C: COMMIT
    C->>MQ: AUTO ACK after listener success
```

This is **Claim Check**, not merely a message containing a path. The reference key must be stable and the object durable enough to survive backlogs, retries, dead-lettering, and legitimate replays.

### 2.1 Recommended Envelope

```json
{
  "schemaVersion": 1,
  "eventId": "9f036bfe-fb51-4efa-9125-72b06696a8f7",
  "blobKey": "claims/v1/9f036bfe-fb51-4efa-9125-72b06696a8f7/payload.json",
  "contentType": "application/json",
  "sizeBytes": 5242880,
  "sha256": "e25b7b...64-hex-characters"
}
```

The `sha256` field above is abbreviated for readability; **in real messages it must be the full 64 hexadecimal characters**. Never use a truncated value for integrity verification.

| Field | Purpose | Rule |
| --- | --- | --- |
| `schemaVersion` | Envelope version, not business payload version. | Required; consumers must reject/quarantine unsupported versions. |
| `eventId` | Logical event identifier for deduplication across retries/republishes. | Stable; producer retries never rotate the ID. |
| `blobKey` | Locates the object within a **fixed bucket/container**. | Immutable; never let clients supply arbitrary URLs/buckets. |
| `contentType` | Interprets the body, e.g., `application/json`. | Accept only from an allowlist; do not blindly trust external metadata. |
| `sizeBytes` | Controls resources and validates fetched length. | Enforce upper bound before allocating memory. |
| `sha256` | Hash of **stored bytes**, detecting wrong/altered objects. | Computed on upload; verified by consumer after GET. |

Depending on domain needs, you may add `tenantId`, `contentEncoding`, `objectVersionId`, `createdAt`, `traceparent`, or a payload schema version. However, the more mutable per-event data an envelope carries, the easier it is to hit compatibility errors. Add fields only under a clear contract.

**Never put raw presigned URLs, access keys, tokens, or passwords into the envelope**. Signed URLs can expire while queues carry backlogs and can leak via logs or DLQs. Prefer logical keys plus controlled service-to-service permissions.

### 2.2 Do Not Confuse Claim Check with Other Patterns

- **Claim Check:** actual payload is persisted in durable storage; the message carries a key to fetch that exact payload.
- **Thin event / event notification:** message only signals an entity ID, and the consumer calls an API for **current state**, which may differ from state at event time. Does not preserve original snapshots.
- **Event sourcing:** all business changes form an event log. Claim Check does not require an event-sourcing architecture.
- **Compression:** shrinks bytes while still sending the payload through RabbitMQ; can be combined with Claim Check.
- **Chunking:** splits large payloads across multiple messages; adds reassembly, ordering, and deduplication complexity. Not automatically better than one object + one pointer.

If consumers must process **the exact snapshot at publish time**, Claim Check should point to an **immutable/versioned object**, never a URL pointing to a document being overwritten in place.

## 3. When Is It Worth Using, and When Is It Not?

RabbitMQ 4.2 configures `max_message_size` with a **default of 16 MiB (16,777,216 bytes)**; larger messages are rejected. This figure depends on broker version/configuration and is a **hard ceiling**, not an "optimal message size". Even 1–5 MiB messages can cause pressure at high rates or across many queue replicas.

| Situation | Is Claim Check Suitable? | Reason |
| --- | --- | --- |
| 1–8 KiB JSON events, moderate throughput | **Usually unnecessary** | An extra object GET can cost more than saving a few KiB. |
| Multi-MiB JSON reports, images/PDFs/documents | **Suitable** | Broker handles tiny messages; object storage excels at large blobs. |
| Multiple distinct consumers read the same payload | **Potentially suitable** | Shared object, though each consumer pays GET/egress. |
| Millisecond-level low latency, small payloads | **Use caution** | Adds GET latency and storage network/availability dependency. |
| Objects must be purged very quickly for privacy | **Requires careful design** | Queue delays, retries, DLQs, and audit retention may require longer retention. |
| System cannot depend on external storage | **No** without fallback design | RabbitMQ delivers the pointer, yet consumers cannot read data. |
| Large data already lives in a versioned store | **Very sensible** | Avoids re-uploading; just send a reference to the immutable snapshot. |
| Payload mutates frequently under the same key | **Not recommended** | Consumers read post-publish state, breaking checksums and consistency. |

**There is no universal fixed cutoff like "always Claim Check above 1 MiB".** Measure payload size distribution, message rate, queue backlog, p95 latency, object GET cost, broker capacity, and replay needs.

## 4. Understanding Performance Gains with a Quantitative Model

Suppose an application receives **1,000 messages/minute**, each payload **2 MiB**. Keeping full payloads in RabbitMQ sends roughly this much **body traffic** into the broker:

```text
1,000 messages/minute × 2 MiB = 2,000 MiB/minute ≈ 1.95 GiB/minute
```

If an envelope averages **500 bytes**:

```text
1,000 messages/minute × 500 bytes
  = 500,000 bytes/minute ≈ 0.48 MiB/minute
```

That is a massive reduction on **RabbitMQ ingress**. However, the system still has to **PUT 2 MiB into storage**, **GET 2 MiB to the consumer**, pay for storage/requests/egress, and process bytes in memory or streaming. Total bytes moved across **all** components do not vanish in the same proportion.

### 4.1 Prefetch and Memory Pressure

With `prefetchCount=50` on a consumer:

- At 2 MiB per message, a window of **50 unacked deliveries** holds roughly **100 MiB** of body data before accounting for object overhead, Spring conversion, replication, or buffers.
- With 500-byte envelopes, the same window holds only about **25 KiB**.
- Still, if the consumer concurrently GETs 50 objects of 2 MiB, **consumer memory can still spike sharply** if code buffers full `byte[]` arrays simultaneously.

Hence Claim Check relieves **broker and RabbitMQ transport pressure**, while consumers still need bounded concurrency and download buffers. Above a few MiB, **streaming reads** and chunked processing are worth considering.

### 4.2 Latency May Increase

Approximate end-to-end duration:

```text
Direct payload transfer:
  t_publish_large + t_queue + t_consume_large + t_business

Claim Check:
  t_object_PUT + t_publish_pointer + t_queue
  + t_object_GET + t_verify + t_business
```

The PUT step may sit on the request path before publishing or in a background uploader; PUT latency remains a system cost and must not be excluded from benchmarks just because it sits outside the listener. When GET is slow, queue unacked counts can climb even with lightweight RabbitMQ traffic.

**Do not treat RabbitMQ messages/second as the sole metric.** The key SLIs are **business events completed successfully/second**, p95 end-to-end latency, backlog, retry errors, and total cost.

## 5. Reference Architecture with Spring Boot, RabbitMQ, and S3-Compatible Storage

End-to-end example:

- Producer receives JSON report content with a stable UUID `eventId`.
- Storage adapter writes data into a server-configured bucket.
- Producer publishes a JSON envelope to direct exchange `claims.events.x` with routing key `claims.ready`.
- Work queue `claims.process.q` routes rejected messages via a DLX to `claims.failed.q`.
- Consumer reads the envelope, fetches the object, checks size + SHA-256, and updates a summary record in PostgreSQL inside an idempotent transaction.
- Only when the listener returns cleanly does `AcknowledgeMode.AUTO` ACK the delivery.

```mermaid
flowchart TB
    U["API / report generator"] --> STAGE["Stage immutable object"]
    STAGE --> OBJ[("Object storage<br/>private bucket")]
    STAGE --> OUTBOX[("Outbox + envelope metadata")]
    OUTBOX --> PUB["RabbitTemplate + confirms/returns"]
    PUB --> EX["Direct exchange<br/>claims.events.x"]
    EX --> Q["Durable work queue<br/>claims.process.q"]
    Q --> CONS["@RabbitListener"]
    CONS --> OBJ
    CONS --> V["Validate size, hash, schema"]
    V --> TX["Idempotent DB transaction"]
    TX --> ACK["Listener success → ACK"]
    Q -->|reject / dead-letter| DLQ["claims.failed.q"]
```

**Practical note:** the producer code below separates `stage(...)` and `publishReference(...)` to make the exact ordering clear. In production, **persist the envelope + outbox state** before the dispatcher publishes; that is essential to survive crashes between object PUT and broker confirm, as analyzed in section 10.

### 5.1 Dependencies

Example targeting Java 17+, Spring Boot 3.5.x / Spring AMQP 3.2.x, AWS SDK for Java **v2**, Spring JDBC, and PostgreSQL:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("software.amazon.awssdk:s3")
    implementation("com.fasterxml.jackson.core:jackson-databind")
    runtimeOnly("org.postgresql:postgresql")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

Your project must manage a compatible AWS SDK v2 version (via the AWS BOM or dependency management); do not assume Spring Boot's BOM pins every AWS module. You can swap S3 for MinIO, Azure Blob Storage, GCS, or a database BLOB provided the implementation preserves **immutable objects**, durable reads, and explicit access control.

### 5.2 application.yml

```yaml
app:
  claim-check:
    bucket: app-claims-dev

spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        concurrency: 3
        prefetch: 4
        default-requeue-rejected: false
        retry:
          enabled: true
          max-attempts: 4
          initial-interval: 500ms
          multiplier: 2
          max-interval: 4s
```

Notes:

- `publisher-confirm-type: correlated` with `publisher-returns` and `mandatory: true` verifies the broker **accepted publish responsibility** and whether the message was **routable**.
- `retry.enabled` / `max-attempts` bounds **consumer-side** retries. Once attempts are exhausted and rejected without requeue, the broker's DLX routes the message to the DLQ if the topology is wired.
- `prefetch=4` is a conservative starting point when each consumer must also fetch objects. No single value fits every workload.
- Storage parameters (bucket/endpoint/TLS/IAM) should come from profiles/environment or a secrets manager; never hard-code access keys/secrets in config files.

## 6. Declaring RabbitMQ Exchange, Queue, Binding, and DLQ

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ClaimTopology {
    public static final String EXCHANGE = "claims.events.x";
    public static final String ROUTING_KEY = "claims.ready";
    public static final String QUEUE = "claims.process.q";
    public static final String DLX = "claims.dlx";
    public static final String DLQ = "claims.failed.q";
    public static final String DLQ_KEY = "claims.failed";

    @Bean
    DirectExchange claimExchange() {
        return new DirectExchange(EXCHANGE);
    }

    @Bean
    DirectExchange claimDeadLetterExchange() {
        return new DirectExchange(DLX);
    }

    @Bean
    Queue claimQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DLQ_KEY)
                .build();
    }

    @Bean
    Queue claimDeadQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding claimBinding(
            @Qualifier("claimQueue") Queue queue,
            @Qualifier("claimExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with(ROUTING_KEY);
    }

    @Bean
    Binding claimDeadBinding(
            @Qualifier("claimDeadQueue") Queue queue,
            @Qualifier("claimDeadLetterExchange")
            DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with(DLQ_KEY);
    }
}
```

A durable queue + persistent delivery preserves **reference messages** across broker restarts per RabbitMQ guarantees; pair with publisher confirms to verify safe broker receipt. **Object storage durability must be ensured independently**—the broker no longer holds payload contents.

In practice you can manage DLX via broker policies instead of hard-coding queue arguments if policies need to change flexibly. Never change immutable queue arguments on an existing production queue expecting `RabbitAdmin` to migrate it automatically.

## 7. Java Contracts for Envelope and Blob Storage

### 7.1 Envelope as a Compact Value Type

```java
public record ClaimPointer(
        int schemaVersion,
        String eventId,
        String blobKey,
        String contentType,
        long sizeBytes,
        String sha256) {
}
```

The record holds no actual payload. Original data exists only in the object store; the envelope can be sent as JSON text to avoid coupling both publisher and listener to `Jackson2JsonMessageConverter` settings.

### 7.2 Interface Decoupling Storage from RabbitMQ

```java
public interface ClaimBlobStore {

    // Create new objects only; never silently overwrite existing keys.
    void putImmutable(String key, byte[] content, String contentType);

    // Reject oversized objects before loading fully into heap.
    byte[] getBounded(String key, long maxBytes);
}
```

With this interface, tests can use an in-memory stub or S3-compatible storage via Testcontainers/LocalStack. Business code stays unaware of endpoints, buckets, credentials, or HTTP retries.

**Protecting immutability:** a key once placed in an envelope must always resolve to **the same content**. Ideally derive the key from the stable event ID and perform a conditional create, disallowing in-place updates. To modify contents, create a **new event/key** or attach an explicit object version ID.

### 7.3 Minimal S3 Adapter with AWS SDK v2

This example handles objects up to 8 MiB as `byte[]` to keep focus on the Claim Check flow. For larger payloads, use streaming GETs and multipart uploads with backpressure rather than raising byte-array caps indefinitely.

```java
import java.util.Objects;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.GetObjectRequest;
import software.amazon.awssdk.services.s3.model.HeadObjectRequest;
import software.amazon.awssdk.services.s3.model.PutObjectRequest;

@Component
public class S3ClaimBlobStore implements ClaimBlobStore {
    private final S3Client s3;
    private final String bucket;

    public S3ClaimBlobStore(
            S3Client s3,
            @Value("${app.claim-check.bucket}") String bucket) {
        this.s3 = s3;
        this.bucket = Objects.requireNonNull(bucket);
    }

    @Override
    public void putImmutable(
            String key, byte[] content, String contentType) {

        validateKey(key);
        s3.putObject(
            PutObjectRequest.builder()
                .bucket(bucket)
                .key(key)
                .contentType(contentType)
                // Conditional create: do not overwrite an existing object.
                .ifNoneMatch("*")
                .build(),
            RequestBody.fromBytes(content)
        );
    }

    @Override
    public byte[] getBounded(String key, long maxBytes) {
        validateKey(key);

        var head = s3.headObject(
            HeadObjectRequest.builder()
                .bucket(bucket).key(key).build()
        );
        if (head.contentLength() < 0
                || head.contentLength() > maxBytes) {
            throw new IllegalArgumentException("Oversized object");
        }

        byte[] bytes = s3.getObjectAsBytes(
            GetObjectRequest.builder()
                .bucket(bucket).key(key).build()
        ).asByteArray();

        // Re-check after GET; objects must be guaranteed immutable.
        if (bytes.length > maxBytes) {
            throw new IllegalArgumentException("Oversized download");
        }
        return bytes;
    }

    private static void validateKey(String key) {
        // Example uses canonical UUID and a fixed key schema.
        if (key == null || !key.matches(
                "claims/v1/[a-f0-9-]{36}/payload[.]json")) {
            throw new IllegalArgumentException("Invalid blob key");
        }
    }
}
```

Default `S3Client` bean using AWS SDK credentials/region chains:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import software.amazon.awssdk.services.s3.S3Client;

@Configuration
class S3ClientConfiguration {
    @Bean
    S3Client s3Client() {
        // AWS SDK resolves region/credentials from default provider chains.
        // Never hard-code access keys in Java.
        return S3Client.create();
    }
}
```

Implementation notes:

- `ifNoneMatch("*")` is Amazon S3's **conditional PutObject**: existing objects normally return **412 Precondition Failed**; concurrent conditional writes can return 409. On retry, verify the existing object **matches the checksum** and reuse it rather than overwriting. Some S3-compatible stores vary in support, so verify.
- `HEAD` before `GET` is only an initial resource guard; if objects could mutate between calls, a race still exists. Use **immutable keys / object versioning** and checksum verification to ensure exact bytes.
- Detailed policies for HTTP 429/503 retries, SSE-KMS, timeouts, multipart uploads, and circuit breakers are omitted here. Production code must add them per SLA, IAM controls, sizing, and resource limits.
- `RequestBody.fromBytes` and `getObjectAsBytes` load the entire body into heap. For objects of hundreds of MiB, **streaming** is essential to save RAM.
- SDK classes vary across AWS SDK versions; this example targets SDK v2 with `PutObjectRequest.ifNoneMatch`.
- To avoid letting RabbitMQ specify arbitrary buckets, `bucket` comes from backend config and **never** appears in the envelope. Consumers only accept keys within the configured namespace.

## 8. Producer: Upload First, Publish Reference Second

### 8.1 Checksum Helper

```java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class PayloadDigest {
    private PayloadDigest() {}

    public static String sha256(byte[] bytes) {
        try {
            return HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(bytes));
        }
        catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }
}
```

SHA-256 here **detects corrupted data** on read. It does not replace origin authentication or access control; if an attacker controls both bytes and hash, a plain checksum does not prove a trusted producer sent the message.

### 8.2 Separating Stage and Publish for Controlled Retries

```java
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ClaimCheckPublisher {
    private static final int MAX_BYTES = 8 * 1024 * 1024;

    private final ClaimBlobStore blobs;
    private final RabbitTemplate rabbit;
    private final ObjectMapper mapper;

    public ClaimCheckPublisher(
            ClaimBlobStore blobs,
            RabbitTemplate rabbit,
            ObjectMapper mapper) {
        this.blobs = blobs;
        this.rabbit = rabbit;
        this.mapper = mapper;
    }

    // Call only when creating a new event; eventId is already stably assigned.
    public ClaimPointer stage(UUID eventId, byte[] payload) {
        if (payload == null || payload.length == 0
                || payload.length > MAX_BYTES) {
            throw new IllegalArgumentException("Invalid payload size");
        }

        String key = "claims/v1/" + eventId + "/payload.json";
        blobs.putImmutable(key, payload, "application/json");

        return new ClaimPointer(
            1,
            eventId.toString(),
            key,
            "application/json",
            payload.length,
            PayloadDigest.sha256(payload)
        );
    }

    // Safe to call again with the same pointer if confirm is uncertain.
    public void publishReference(ClaimPointer pointer) throws Exception {
        String json = mapper.writeValueAsString(pointer);
        CorrelationData correlation =
            new CorrelationData(UUID.randomUUID().toString());

        rabbit.convertAndSend(
            ClaimTopology.EXCHANGE,
            ClaimTopology.ROUTING_KEY,
            json,
            message -> {
                // Envelope is sent as a String with SimpleMessageConverter;
                // keep text/plain so String listeners convert it cleanly.
                message.getMessageProperties()
                    .setContentType("text/plain");
                message.getMessageProperties()
                    .setMessageId(pointer.eventId());
                message.getMessageProperties()
                    .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                return message;
            },
            correlation
        );

        var confirm = correlation.getFuture()
                .get(10, TimeUnit.SECONDS);
        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Broker NACK: " + confirm.getReason());
        }
        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                "Reference message unroutable");
        }
    }
}
```

This is an **easy-to-follow synchronous example**, not a peak-throughput dispatcher: `get(10, TimeUnit.SECONDS)` awaits each confirm sequentially, limiting throughput. Production publishers usually send batches of envelopes using `CorrelationData.getFuture().whenComplete(...)`, bounding in-flight publishes and updating outbox states from confirms/returns. Because this code sends **JSON as a `String`** via the default `SimpleMessageConverter` and the listener accepts `String`, the AMQP content type stays `text/plain`—describing the **envelope** encoding, distinct from `contentType=application/json` describing the **blob**. If you want `application/json` on the AMQP envelope, configure a matching JSON converter on both sides or read `byte[]` explicitly in the listener.

**Critically important:** never re-run `stage(...)` to recover from an uncertain confirm if the object was already created for the same logical event. Persist **the entire `ClaimPointer` in an outbox** and retry `publishReference(pointer)` with **the same `eventId`, `blobKey`, and checksum**, even though each publish attempt gets a fresh correlation ID.

**Two confirmations to distinguish:**

1. `CorrelationData.getFuture()` with `confirm.isAck()`: the broker accepted publish responsibility per queue semantics. It does not mean the message **routed to a queue** if the exchange lacks a binding.
2. `CorrelationData.getReturned()` with `mandatory/returns` enabled: detects **unroutable** messages. Always check **both confirm and return**.

RabbitMQ can confirm an **unroutable** publish after determining no queue matched; checking only confirm ACK misses binding/routing-key errors.

## 9. Consumer: Read Pointer, GET Object, Verify, Then Process

Safety principles:

1. Parse and validate the envelope **before using the key**.
2. Restrict version, content type, and size, and ensure the key stays inside the permitted namespace.
3. GET the object using bounded reads rather than trusting the envelope's declared size unconditionally.
4. Compare actual downloaded bytes against `sizeBytes` and SHA-256.
5. Parse business content and run transaction/idempotency logic.
6. Return cleanly only after the transaction commits. `@RabbitListener` with `AcknowledgeMode.AUTO` ACKs after the listener completes.

### 9.1 @RabbitListener Fetching Data from External Storage

```java
import java.util.UUID;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ClaimCheckListener {
    private static final long MAX_BYTES = 8L * 1024 * 1024;

    private final ObjectMapper mapper;
    private final ClaimBlobStore blobs;
    private final ReportProcessingService reports;

    public ClaimCheckListener(
            ObjectMapper mapper,
            ClaimBlobStore blobs,
            ReportProcessingService reports) {
        this.mapper = mapper;
        this.blobs = blobs;
        this.reports = reports;
    }

    @RabbitListener(queues = ClaimTopology.QUEUE)
    public void consume(String envelopeJson) throws Exception {
        ClaimPointer pointer = mapper.readValue(
            envelopeJson, ClaimPointer.class);

        validatePointer(pointer);

        byte[] payload = blobs.getBounded(
            pointer.blobKey(), MAX_BYTES);

        if (payload.length != pointer.sizeBytes()
                || !PayloadDigest.sha256(payload)
                      .equalsIgnoreCase(pointer.sha256())) {
            // Data does not match envelope: do not retry infinitely.
            throw new AmqpRejectAndDontRequeueException(
                "Claim Check integrity failure");
        }

        JsonNode document = mapper.readTree(payload);
        String reportType = document.path("reportType").asText("");
        if (reportType.isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                "Missing reportType");
        }

        // Separate @Transactional bean: returns after COMMIT.
        reports.recordOnce(pointer, reportType);

        // AUTO ACK once the listener finishes normally.
    }

    private void validatePointer(ClaimPointer p) {
        if (p == null
                || p.schemaVersion() != 1
                || p.eventId() == null
                || p.blobKey() == null
                || p.sha256() == null
                || !"application/json".equals(p.contentType())
                || p.sizeBytes() <= 0
                || p.sizeBytes() > MAX_BYTES
                || !p.sha256().matches("[a-fA-F0-9]{64}")) {
            throw new AmqpRejectAndDontRequeueException(
                "Invalid Claim Check envelope");
        }

        UUID eventId;
        try {
            eventId = UUID.fromString(p.eventId());
        }
        catch (IllegalArgumentException ex) {
            throw new AmqpRejectAndDontRequeueException(
                "Invalid event ID", ex);
        }

        String expectedKey =
            "claims/v1/" + eventId + "/payload.json";
        if (!expectedKey.equals(p.blobKey())) {
            throw new AmqpRejectAndDontRequeueException(
                "Unexpected object key");
        }
    }
}
```

In this error-handling flow:

- Malformed envelope/schema, size/hash mismatch, invalid payload JSON: **data errors**. Reject without requeue and route to DLQ/quarantine after preserving evidence.
- Transient storage 503/throttling, DNS timeouts: **transient infrastructure errors**. Retry with bounded backoff. If still failing after retries, route to DLQ or delayed retry queue—never tight requeue loops.
- Object **404 Not Found**: could be incomplete upload/replication/key-permission mismatch or premature GC. Use a short retry policy plus alerting, then quarantine instead of assuming 404 is always transient.
- 403/permission: security configuration error requiring operational alerting; cannot be fixed by scaling consumer concurrency.
- DB transaction failure: do not ACK; retry per exception class. ACK once commit succeeds.

Note: `mapper.readTree(payload)` above is not yet wrapped in `AmqpRejectAndDontRequeueException`; with section 5's retry config, malformed JSON would retry up to 4 times before rejecting to DLQ. Production code should separate permanent vs. transient errors explicitly to avoid wasted GETs on permanently broken payloads.

### 9.2 Transactions and Idempotency Markers in PostgreSQL

Database tables:

```sql
CREATE TABLE processed_claims (
    consumer_name TEXT NOT NULL,
    event_id      UUID NOT NULL,
    blob_key      TEXT NOT NULL,
    sha256        CHAR(64) NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE report_projection (
    event_id     UUID PRIMARY KEY,
    report_type  TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Service:

```java
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ReportProcessingService {
    private static final String CONSUMER = "report-projector";
    private final JdbcTemplate jdbc;

    public ReportProcessingService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void recordOnce(ClaimPointer pointer, String reportType) {
        UUID eventId = UUID.fromString(pointer.eventId());

        int inserted = jdbc.update(
            """
            INSERT INTO processed_claims(
                consumer_name, event_id, blob_key, sha256)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """,
            CONSUMER, eventId, pointer.blobKey(), pointer.sha256()
        );

        if (inserted == 0) {
            // If you need to ensure the same eventId never points to another payload:
            var original = jdbc.queryForMap(
                """
                SELECT blob_key, sha256 FROM processed_claims
                WHERE consumer_name = ? AND event_id = ?
                """,
                CONSUMER, eventId
            );
            if (!pointer.blobKey().equals(original.get("blob_key"))
                    || !pointer.sha256().equalsIgnoreCase(
                             original.get("sha256").toString().trim())) {
                throw new IllegalStateException(
                    "Event ID reused for another payload");
            }
            return;
        }

        jdbc.update(
            """
            INSERT INTO report_projection(event_id, report_type)
            VALUES (?, ?)
            """,
            eventId, reportType
        );
        // Marker and report_projection COMMIT in the same transaction.
    }
}
```

If the connection drops **after database COMMIT but before RabbitMQ ACK**, the broker can redeliver the reference message. The unique constraint guarantees no second business effect is inserted, and the listener completes cleanly to re-ACK the delivery.

**Example scope note:** the service only persists the report type without storing the full JSON in the DB. If business rules require keeping the full payload, store it in the DB or retain the external reference long-term—weighing cost and data policies. If you must also call a payment API or publish downstream events, a PostgreSQL transaction **does not protect** external side effects: use target idempotency keys, a transactional outbox, or orchestration.

**Conditional optimization:** the consumer can query the marker table **before GETting the object** to skip known duplicates and save egress. However, verify the duplicate `eventId` matches the **same `blobKey`/hash**, and keep the unique constraint **inside the final transaction** to guard against races when two consumers receive duplicates simultaneously.

## 10. Four Critical Failure Windows Between Storage and Broker

The two systems (**object storage** and **RabbitMQ**) do not share an ACID transaction. "Upload then publish" cannot be assumed atomic.

| Failure Point | Possible State | Risk | Recovery |
| --- | --- | --- | --- |
| **Before PUT succeeds** | No object, no reference. | Event not sent. | Retry upload with same event ID; never publish pointer first. |
| **PUT succeeds, before outbox/publish** | Object exists, RabbitMQ has no pointer. | Unused **orphan object**. | Outbox + staging manifest; clean up after grace period. |
| **Outbox saved, publish fails** | Object and outbox exist; broker may lack message. | Event stalls without retry. | Dispatcher retries from outbox, keeping exact pointer. |
| **Publish reached broker, confirm lost** | Broker may have pointer while producer thinks it failed. | Duplicate publish of same event. | Re-publish **same `eventId`/`blobKey`**; idempotent consumer. |
| **Pointer in queue, object deleted early** | Consumer gets pointer, GET returns 404. | **Dangling reference**, unprocessable. | Retain objects long enough; quarantine/restore if possible. |
| **Consumer reads object, DB fails to commit** | Message unacked, business effect uncommitted. | Redelivery and retry. | Transaction rolls back; bounded retry. |
| **DB COMMIT succeeds, ACK lost** | Business effect persisted, broker redelivers pointer. | Duplicate effect without idempotency. | Unique constraint/inbox, re-ACK after no-op. |
| **GC deletes object while DLQ holds pointer** | Reference sits in DLQ, object is gone. | Cannot replay failed message. | DLQ retention + holds/legal holds + lifecycle-aware GC. |

### 10.1 Why a Transactional Outbox Helps

Production designs should persist a table tracking **envelopes awaiting publication**. For example:

```sql
CREATE TABLE claim_outbox (
    event_id       UUID PRIMARY KEY,
    blob_key       TEXT NOT NULL,
    sha256         CHAR(64) NOT NULL,
    size_bytes     BIGINT NOT NULL,
    payload_type   TEXT NOT NULL,
    envelope_json  JSONB NOT NULL,
    status         TEXT NOT NULL
                   CHECK (status IN ('READY', 'DISPATCHING', 'SENT', 'FAILED')),
    attempts       INT NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at        TIMESTAMPTZ
);
```

Viable workflow:

1. Producer assigns a **stable `eventId`**, prepares bytes, and computes checksum.
2. `PUT` immutable object and verify success.
3. Insert **`READY` outbox row** containing the full pointer in the appropriate business DB transaction.
4. Dispatcher polls `READY`/retryable rows and publishes via `RabbitTemplate`.
5. Mark `SENT` only after a **positive publisher confirm with no return**.
6. If the dispatcher dies after broker receipt but before updating `SENT`, the row retries. Consumers deduplicate by `eventId`.
7. A periodic job scans staged objects lacking an outbox row and deletes them **after a grace period** and origin checks.

**Because object upload sits outside the DB transaction**, an orphan window still exists between steps 2 and 3. An outbox does not make the whole pipeline atomic; it provides **durable publish intent** after the outbox commits. Eliminating orphans requires dedicated lifecycle/reconciliation cleanup.

An alternative variant writes **business record + outbox job** in the DB transaction first, then a worker uploads the object and transitions the row to `READY`. That requires a `WAITING_UPLOAD` state and upload retry flow. Whichever order you choose, document its failure recovery explicitly rather than hand-waving "save both at once".

### 10.2 Object State Machine and Retention

Sample lifecycle:

```mermaid
stateDiagram-v2
    [*] --> STAGED: PUT immutable blob
    STAGED --> REFERENCED: Outbox READY
    REFERENCED --> SENT: Broker confirmed
    SENT --> PROCESSED: Consumers complete
    SENT --> QUARANTINED: Retry exhausted / DLQ
    QUARANTINED --> PROCESSED: Replay / manual resolve
    STAGED --> GC_ELIGIBLE: Orphan timeout + verification
    PROCESSED --> GC_ELIGIBLE: All consumers finished + retention
    GC_ELIGIBLE --> DELETED: GC deletes object
    DELETED --> [*]
```

This diagram is **a business workflow you build**, not a built-in Spring AMQP/RabbitMQ state machine. Decide **who** confirms `PROCESSED`, especially when multiple queues/consumer groups read the same object. An ACK on queue A does **not** mean queue B or a DLQ no longer needs the object.

### 10.3 Never Set Object TTL Equal to Message TTL

Messages can sit in queues for hours, retry with exponential backoff, sit in a DLQ under investigation for days, or be replayed from backups. Therefore:

```text
Minimum object retention must cover:
  possible queue waiting time
+ total retry/backoff window
+ DLQ/quarantine holding period
+ committed replay/incident-recovery window
+ replication/cleanup lag and safety margin
```

You do not necessarily sum these mechanically if windows overlap; they are **time constraints that must be covered**, depending on lifecycle. If you do not know how long a pointer might still be referenced, never configure automatic deletion after just a few hours.

**One object may serve multiple consumers**: retain data until **all mandatory subscribers** finish or contractual retention expires. Respect legal holds and audit rules in GC. Log audit trails on deletion so dangling references can be investigated.

## 11. Proper Error Classification, Retry, and DLQ

Claim Check introduces a **new failure point** in the listener: fetching the blob. Retries must distinguish error origins.

| Error | Suggested Class | Policy |
| --- | --- | --- |
| S3 503/429, network timeouts | Transient infrastructure | Bounded retry/backoff + jitter; circuit breaker under overload. |
| Object 404 right after reference arrives | Possibly transient or publish-order bug | Short retry, verify upload contract, then quarantine if still 404. |
| 403 or unauthorized bucket | Configuration/security | Alert and fix IAM; never spin in tight retries. |
| Invalid envelope schema / out-of-namespace key | Permanent | Reject/quarantine; never GET arbitrary URLs/keys. |
| SHA-256 mismatch / size mismatch | Integrity/permanent | Quarantine and alert; never process mismatched payloads. |
| JSON fails payload schema parse | Permanent | Reject/quarantine; capture diagnostic metadata. |
| DB deadlock or transient pool failure | Possibly transient | Bounded retry, idempotency, and backoff. |
| Same event ID with different checksum | Serious collision | Alert; never "ignore as a normal duplicate". |
| Producer publish confirm timeout | Uncertain broker state | Retry publishing **same envelope**, never mint new `eventId`. |

Separate three retry layers:

1. **Storage SDK retries** for HTTP/throttling within a single GET/PUT, bounded to avoid multiplying latency.
2. **Spring listener retries** around event handling, with backoff. After exhaustion, reject/republish to an error queue per policy.
3. **Broker retries/DLQ** via routing/TTL and dedicated replay procedures, with bounded attempts and matching object retention.

Avoid letting SDK, listener, and broker retries multiply unchecked. For instance, 3 SDK attempts × 4 listener attempts × 5 broker cycles = **up to 60 GET calls** for one event in a cycle, before manual replays. Track `attempts` and total duration at every layer.

### DLQ Holds Only the Pointer, Not the Bytes

When RabbitMQ dead-letters an envelope into the DLQ, the DLQ message still contains only `blobKey` and hash. If storage GC deletes the blob, the DLQ lacks the data needed to recover. Options:

- Retain objects until the DLQ case is resolved or retention expires.
- When quarantining, **copy the snapshot** to a restricted diagnostic store if needed.
- For highly sensitive payloads, prefer encryption/role separation over ad-hoc copying.
- Replay only after verifying the blob still exists, matches version/hash, schema, and access permissions.

**ACK can occur after DB commit yet before a GC job records completion**. Never delete objects automatically based solely on RabbitMQ ACK signals without a durable consumer-completion marker.

## 12. Security and Integrity When Moving Payloads to Storage

### 12.1 Never Turn Consumers into Arbitrary URL Fetchers

An envelope delivered by the broker is still **untrusted input**, not an unconditionally trusted command. If a consumer accepts any URL and runs HTTP GET, an attacker can attempt **SSRF** against metadata services, internal systems, or unauthorized endpoints.

**Prefer**: send only an **object key** like `claims/v1/<UUID>/payload.json`; bucket and endpoint are application-configured; the consumer's role/service account only has read permissions on the designated prefix.

If URLs are unavoidable:

- Allow only **https** and an explicit allowlist of hosts/ports.
- Block redirects to disallowed hosts, private networks, and metadata IPs.
- Reject unexpected schemes, embedded URL credentials, and overly long URLs.
- Cap download bytes and timeouts.
- Never log query parameters carrying tokens.

### 12.2 Permissions and Encryption

- Keep buckets/containers **private by default**; producer IAM roles allow only `PutObject` on the allowed prefix, consumers only `GetObject`, and cleanup jobs separately hold `DeleteObject`.
- Use TLS in transit and encryption at rest (SSE-S3/SSE-KMS or equivalent) per organizational policy.
- In multi-tenant setups, bind keys and IAM policies to tenants; never let callers forge `tenantId` to read another tenant's objects.
- Restrict access to DLQs and observability, since pointers + metadata can still expose sensitive details even without the body.
- Enforce data retention, legal compliance, and deletion rights; never turn orphan cleanup into a data leak vector.
- Use object version IDs and object lock/WORM when immutability or long-term auditability is required.

### 12.3 SHA-256, ETag, and Object Version Are Not Equivalent

| Value | What It Proves | Caveat |
| --- | --- | --- |
| Producer-computed `SHA-256` | Downloaded bytes match what the publisher recorded in the envelope. | Requires trusting publisher/envelope; does not authenticate sender identity alone. |
| S3 ETag | Storage-assigned object metadata. | **Never** assume it equals full-object MD5, especially with multipart uploads or encryption. |
| Object version ID | Points to a specific version if bucket versioning is enabled. | To pin a version on GET, the consumer must pass the version ID in its request. |
| Event ID | Logical event identity for idempotency. | Not a content hash and not a delivery tag. |

To prevent fetching a mutated object under the same key, combine conditional immutable writes with immutable versions. A hash catches corruption before DB side effects, though it cannot restore deleted or overwritten objects.

### 12.4 Expired Presigned URLs Are a Failure Mode

A presigned URL with a 15-minute TTL inside a queue experiencing a 2-hour backlog becomes a dead pointer. To preserve access control without embedding tokens:

- Store stable object keys/versions in the envelope.
- Let consumers read using workload identity / IAM roles.
- If third-party access is needed, have the backend **mint a fresh presigned URL at processing time** after authorization.
- Never equate presigned URL lifetime with object retention lifetime; they are independent constraints.

## 13. Optimizing Performance Across Producer, Consumer, and Storage

### 13.1 Do Not Offload Every Message

You can adopt a **hybrid envelope** strategy based on a benchmarked threshold:

```json
{
  "schemaVersion": 2,
  "eventId": "some-stable-id",
  "payloadMode": "INLINE",
  "payload": {"type":"SMALL_EVENT","value":1}
}
```

Or for large payloads:

```json
{
  "schemaVersion": 2,
  "eventId": "some-stable-id",
  "payloadMode": "REFERENCE",
  "blobKey": "claims/v2/.../payload.json",
  "sizeBytes": 5000000,
  "sha256": "full-64-character-hex-sha256"
}
```

**However**, hybrid mode forces consumers to handle two payload modes, schema migration/versioning, and extra test branches. Use it only when clearly beneficial—for instance, 95% of events under 16 KiB and 5% multi-MiB.

### 13.2 Compression

- Compressing JSON/text **before PUT** saves storage and egress; record `contentEncoding=gzip` and compute checksums on **stored bytes** (or define plaintext checksums explicitly).
- Already compressed files (JPEG/PDF/ZIP) rarely gain meaningful savings.
- Enforce **decompressed size limits** to prevent zip bombs, not just compressed blob size limits.
- Standardize schema versions and content type/encoding; test multilingual payloads.

### 13.3 Streaming Downloads and Backpressure

`getObjectAsBytes` in section 7 is suitable for learning up to 8 MiB. For 100 MiB payloads:

- Use streaming GET / HTTP response streams with incremental parsing or quota-bounded temp files.
- Cap concurrent downloads to match HTTP connection pools and storage rate limits.
- Compute checksums via streaming digests instead of copying `byte[]` across layers.
- ACK only after all work commits and checksums verify.
- In async pipelines, tie ACK to completion rather than ACKing when queuing a task onto an executor.
- Enforce timeouts, cancellation, and cleanup of streams/file handles on failure.

### 13.4 Prefetch, Concurrency, and Downstream Systems

Raising concurrency from 4 to 32 increases parallel GETs from 4 to 32, shifting the bottleneck from RabbitMQ to object storage or the database. Monitor:

- Object-store GET p50/p95, throughput bytes/sec, 429/503/throttling.
- HTTP connection pools and timeouts.
- Active consumers, prefetch, and unacked deliveries.
- CPU spent on JSON parsing, hashing, and decompression.
- DB pools, lock contention, and p95 transaction duration.
- Total storage request/egress costs and network saturation.

**A thin queue does not guarantee a fast system**: if RabbitMQ `ready` sits near 0 while GET p95 is 5 seconds, user-facing latency can actually worsen.

### 13.5 Caching and Multiple Consumer Groups

When multiple consumers read the same object:

- Consumer-side caching cuts GETs, provided cache keys include **version/hash** and TTL caches never leak across tenants.
- Content-addressed storage by SHA-256 enables deduplication, but requires handling ownership, reference counting, GC, and access controls.
- Never use unbounded caches, since small pointer messages can still reference huge objects.
- If one consumer group needs only metadata, let it **skip the blob GET**—one of the biggest wins when subscribers don't need full payloads.

## 14. Benchmarking: Measure the Whole System Before and After

A fair comparison keeps **identical workloads**, producer/consumer counts, queue types, RabbitMQ replication, object-store region, TLS, retries, and durability levels.

| Dimension to Measure | Direct Payload | Claim Check |
| --- | --- | --- |
| RabbitMQ ingress/egress bytes/s | High, proportional to body size. | Low, proportional to envelope size. |
| Broker memory/disk & replication I/O | Carries large-body load. | Mostly pointers and metadata. |
| Publisher end-to-end latency | Publish large body and confirm. | **PUT + publish pointer + confirm**. |
| Consumer processing latency | Direct decode/parse. | **GET + verify + decode/parse**. |
| Queue backlog size in bytes | Huge when bodies are large and queued. | Smaller, though message count backlog may be unchanged. |
| Consumer heap / GC | Large AMQP bodies, possible conversion copies. | Light pointer, **yet GET can still allocate large bodies**. |
| Additional failure point | Broker and DB. | Broker, DB, **and object storage**. |
| Cost | Broker disk/replication/network. | Smaller broker, plus PUT/GET/storage/egress. |
| Replayability | Follows queue/retry model. | Depends on object still existing and reference preserved. |

### Suggested Benchmark Procedure

1. Create a realistic size mix: e.g., 50% under 64 KiB, 40% 256 KiB–2 MiB, 10% 4–8 MiB (adjust to your own data).
2. Run a direct-payload baseline with matching durability and publisher confirms.
3. Run Claim Check on the same dataset, storing objects in the matching region/network; include PUT/GET costs.
4. Ramp rate in steps, recording end-to-end p50/p95/p99 latency and successful events/second.
5. Inject storage 503s or network timeouts; measure retry amplification and DLQ growth.
6. Inject broker/confirm timeouts; check for orphan objects and duplicate publishes.
7. Compare storage cost/GB, egress, API operations, broker memory, queue ready/unacked, and CPU.
8. Pick thresholds using **SLO + cost + failure budgets**, not just RabbitMQ byte savings percentage.

### Recommended Metrics and Traces

| Metric or Span | Explanation |
| --- | --- |
| `claim_blob_upload_seconds` | PUT duration, split by success/failure. |
| `claim_blob_download_seconds` | GET duration, grouped by storage class/logical bucket (never tag keys). |
| `claim_blob_bytes` | Actual object size distribution. |
| `claim_pointer_bytes` | Serialized envelope size. |
| `claim_checksum_mismatch_total` | Integrity alert; should remain near 0. |
| `claim_reference_missing_total` | GET 404 after retries; catches dangling references. |
| `claim_orphan_objects_pending` | Staged objects unlinked from outbox past grace period. |
| `claim_outbox_pending` / `claim_outbox_oldest_age_seconds` | Detects stalled dispatchers. |
| `claim_dlq_depth` / `claim_dlq_oldest_age_seconds` | How long DLQ pointers still need objects retained. |
| `claim_duplicate_skipped_total` | Consumer idempotency active on redeliveries. |
| `claim_business_latency_seconds` | End-to-end from event creation to transaction completion. |

These are **custom business metrics you instrument**, not built-in Spring AMQP Micrometer names. Use `ObservationRegistry`/Micrometer Timers for PUT, GET, checksum, and processing, and propagate tracing context across messages to link producer, queue, and consumer. **Never put event IDs or blob keys as Prometheus labels**—cardinality will explode. Detailed IDs belong in controlled structured logs/span attributes.

## 15. Integration Testing and Failure Injection

With Spring Boot Test + `RabbitMQContainer` and a test object store (LocalStack/MinIO/test environment), cover at least:

| Test Case | Action | Expected Result |
| --- | --- | --- |
| Happy path | PUT blob → publish pointer → consume. | Blob read, checksum verified, DB effect applied once, ACKed. |
| Small pointer | Compare serialized envelope size vs. original body. | AMQP body stays below allowed threshold. |
| Wrong SHA-256 | Publish pointer with bad hash. | No DB write; rejected/quarantined, alert raised. |
| Size mismatch | Pointer declares wrong size. | No business work, never ACKed as success. |
| Missing object | Publish pointer to nonexistent key. | Bounded retries then DLQ; no infinite retry. |
| Storage unavailable | Make GET return 503/timeout. | Backoff and error metrics; never ACK before business success. |
| Object upload failure | PUT fails before outbox/publish. | No new dangling pointer on broker. |
| Orphan after upload | Simulate crash before saving outbox. | Reconciler/GC cleans up after grace without deleting live objects. |
| Confirm timeout | Broker accepts, confirm lost. | Dispatcher retries **same pointer**; DB unique marker guards business state. |
| Unroutable routing key | Exchange lacks binding, mandatory returns. | Never mark outbox `SENT` solely from confirm ACK. |
| DB COMMIT then lost ACK | Close connection before ACK in dedicated test. | Redelivery causes zero duplicate business effects. |
| DLQ retention | Hold failed pointer across simulated days with shortened TTL. | Object remains readable until DLQ resolves or contract expires. |
| Tampered key/tenant | Forged key or cross-tenant request. | Blocked from reading objects outside namespace/tenant. |
| Oversized payload / zip bomb | Body exceeds quota or extreme compression ratio. | Rejected safely without OOM. |

### Example: Verifying Envelopes Stay Small

```java
import static org.assertj.core.api.Assertions.assertThat;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

@Test
void referenceIsMuchSmallerThanPayload() throws Exception {
    byte[] reportJson = generateTestJson(2 * 1024 * 1024);
    ClaimPointer pointer = new ClaimPointer(
        1,
        "9f036bfe-fb51-4efa-9125-72b06696a8f7",
        "claims/v1/9f036bfe-fb51-4efa-9125-72b06696a8f7/payload.json",
        "application/json",
        reportJson.length,
        PayloadDigest.sha256(reportJson)
    );

    byte[] serialized = new ObjectMapper()
            .writeValueAsBytes(pointer);

    assertThat(serialized.length).isLessThan(1024);
    assertThat(serialized.length).isLessThan(reportJson.length);
}
```

`generateTestJson(int targetSize)` is a **test helper you implement** to generate valid JSON near the target size. This check proves **the envelope is small**, though it does not measure RabbitMQ network/storage performance. Accurate benchmarks require testing against a real broker and object store.

### Step-by-Step Practice

1. Start RabbitMQ and a test object store; create the work queue + DLQ.
2. Send a 4 MiB JSON report directly via `RabbitTemplate`; record byte volume, publisher confirm latency, and consumer latency.
3. Send the same report via Claim Check; record PUT, publish pointer, GET, verification, and commit.
4. Send 1,000 messages with an identical size distribution; compare broker memory, ready/unacked, and end-to-end p95.
5. Shut down the object store for 30 seconds; measure bounded retries/queue depth and DLQ counts.
6. Trigger publisher confirm timeouts; retry the exact pointer and verify the DB deduplication marker.
7. Intentionally delete the object for a pointer sitting in the DLQ; observe 404, then restore it in the test to see why retention matters.
8. Raise consumer concurrency/prefetch and pinpoint when storage GETs or the DB become the bottleneck.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Publish pointer before PUT completes | Consumer gets 404; event can fail. | Immutable PUT first, outbox/state and publish after. |
| Upload succeeds, publish fails with no retry | Orphan object and lost event. | Durable outbox, retry dispatcher, orphan cleaner. |
| Calling `stage(...)` again on confirm timeout | Can create a different object/pointer or hit 412. | Persist and retry **the same envelope**. |
| Checking only publisher confirm ACK | Message may be unroutable. | Enable mandatory/returns; check both confirm and returned. |
| Putting a 15-minute presigned URL in a queue with hours of backlog | Token expires, consumers fail. | Stable key + service identity / mint URL at processing time. |
| Using mutable key `reports/latest.json` | Consumer reads newer version instead of event snapshot. | Unique immutable key or pinned version ID. |
| Skipping size/hash verification | Corrupted/wrong object causes bad side effects. | Bounded GET + SHA-256/size check before DB effects. |
| Raising prefetch blindly because envelopes are tiny | Consumers concurrently GET huge blobs, causing OOM/storage throttling. | Cap concurrency and object downloads; use streaming. |
| Minting a new event ID on each publish retry | Duplicate business effects. | Stable event ID and consumer idempotency. |
| Deleting object as soon as one consumer ACKs | Other consumers or DLQs still need the data. | Track all subscribers' completion + retention policy. |
| Setting object TTL shorter than retry/DLQ | Dangling refs during replay. | Lifecycle- and replay-SLA-driven GC. |
| Putting blob keys/event IDs in Prometheus labels | Massive cardinality explosion. | Low-cardinality tags; controlled trace/log IDs. |
| Letting consumers GET arbitrary URLs from messages | SSRF, unauthorized data fetches. | Fixed bucket/prefix, IAM, and validation. |
| Treating SHA-256 as origin authentication | Attacker modifying both bytes and hash still matches. | Proper authN/authZ and message integrity. |
| Measuring only "RabbitMQ bytes saved" | Ignores GET cost, egress, latency, and storage failures. | End-to-end benchmarks and total cost analysis. |
| Assuming S3 ETag is always SHA-256/MD5 | Multipart/encryption breaks that assumption. | Hash bytes per contract with explicit version metadata. |

## 17. Self-Check Questions

1. Why does Claim Check **shrink message size inside the broker** without guaranteeing fewer total bytes across every network link?
2. What happens if PUT succeeds but the publisher crashes before writing the outbox? What cleanup mechanism is needed?
3. Why isn't a publisher confirm ACK enough to prove a message routed into a queue?
4. Why should publish retries reuse a stable `eventId` and immutable `blobKey`?
5. What properties must the consumer verify before writing to the business DB?
6. If one consumer ACKs while another consumer group or DLQ still holds the pointer, can the object be deleted yet?
7. When should you use streaming GET instead of `getObjectAsBytes()`?
8. When processing an immutable snapshot, why is `reports/latest.json` a bad key?
9. Which errors should retry with backoff, and which should quarantine immediately?
10. Why can `prefetch=50` with tiny envelopes still cause consumer OOM?
11. How do `objectVersionId`, SHA-256, S3 ETag, and event ID differ?
12. To compare two solutions fairly, which metrics must include **both PUT and GET durations** instead of timing `RabbitTemplate` alone?

## 18. Core Takeaways

- **Claim Check = store large payloads externally + send small references through RabbitMQ.** It cuts broker payload/network/disk pressure while adding GETs, latency, and storage lifecycle management.
- **PUT before publishing the pointer** and pair **outbox + publisher confirms/returns** to handle the non-atomic failure window between storage and broker.
- Envelopes need **stable event IDs, immutable keys, versioning, size, and checksums**. Never place secrets or short-lived presigned URLs into long-lived queues.
- Consumers must **validate → fetch object → verify → COMMIT business state → ACK**, remaining idempotent if ACKs are lost and messages redeliver.
- **Retention/GC is part of correctness**, not merely disk savings. While DLQs, retries, or other subscribers hold references, objects cannot be deleted arbitrarily.
- **Optimize end-to-end**: a slimmer RabbitMQ path is not enough if object GETs, databases, decompression, or concurrency become the bottleneck.
- No universal offload threshold fits every system; decide through **measurements, SLOs, and failure testing**.

## References

- [Enterprise Integration Patterns — Claim Check](https://www.enterpriseintegrationpatterns.com/patterns/messaging/StoreInLibrary.html): origin and intent of storing data externally and passing a claim token.
- [RabbitMQ 4.2 — Configurable Limits](https://www.rabbitmq.com/docs/4.2/limits): default `max_message_size` and configurable bounds; check your deployed broker version.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): publish confirms, mandatory returns, ACK/redelivery, and prefetch.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): unacknowledged delivery windows and consumer overload risks.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLQ routing on reject/TTL and dead-letter constraints.
- [Spring AMQP — Sending Messages / RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): `convertAndSend`, `CorrelationData`, and publishing.
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated confirms, futures, and `getReturned()`.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): ACK modes, retries, concurrency/prefetch, and failure policies.
- [AWS S3 — Conditional Writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html): `If-None-Match: *` to prevent object overwrites.
- [AWS SDK for Java v2 — PutObjectRequest](https://docs.aws.amazon.com/java/api/latest/software/amazon/awssdk/services/s3/model/PutObjectRequest.html): `ifNoneMatch` API and PutObject attributes.
