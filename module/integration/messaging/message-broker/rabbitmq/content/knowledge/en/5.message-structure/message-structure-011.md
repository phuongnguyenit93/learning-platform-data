# Using References to Large Files Instead of Embedding Full Content

In asynchronous messaging systems using RabbitMQ, a message typically represents a **processing request** or a **business event**: an order created, an image needing thumbnailing, a report ready, or a document awaiting virus scanning. When work involves PDFs, images, videos, or large datasets, the intuitive approach is putting the entire file's bytes into the message body. However, doing so can sharply increase RAM usage, disk usage, network traffic, confirm latency, and broker recovery time.

A generally better design is **storing the file in dedicated large-object storage**, then publishing a **small message containing a reference and metadata** so consumers fetch the content when needed. This is commonly known as the *claim-check pattern*: one party checks large data into storage and hands the receiver a "claim ticket" to retrieve it.

This lesson belongs to the **Message Structure** chapter of the RabbitMQ module: beyond body and headers, learners must distinguish the roles of exchanges, queues, bindings, routing, publisher confirms, consumer acknowledgements, retries/dead-lettering, quorum queues, and load limits when handling files.

## 1. Why Should Large Files Not Be Embedded in RabbitMQ Messages?

Suppose a user uploads a **20 MiB** PDF for processing. If the publisher embeds the full file in each message and dispatches 1,000 jobs, raw payloads alone amount to roughly **20,000 MiB**, before accounting for metadata, disk storage, queue replicas, or redeliveries.

By contrast, if the message holds only `objectKey`, `sizeBytes`, `sha256`, `eventId`, and business metadata, its size is merely a few hundred bytes to a few KiB. The 20 MiB content stays in file/object storage and streams to the consumer only when processing runs.

| Criterion | Embedding File Bytes in Message | Sending a Reference to the File |
| --- | --- | --- |
| RabbitMQ message size | Scales with full file size | Mostly metadata, typically small |
| Broker network and disk load | Can be heavy, especially across multi-queue routing/replication | Keeps large data off the broker |
| Publisher/consumer resources | Prone to large buffers, byte copies, and heap pressure | Supports streaming uploads/downloads |
| Fanout routing | Each target queue may receive the full payload | Each queue receives a compact reference |
| Retries | May have to redeliver the entire payload via broker | Retries pass the reference; consumer re-fetches if needed |
| Data lifecycle | Ties data lifetime to message storage mechanics | Independent retention, versioning, and access-control policies |
| Complexity | No separate file store, though broker bears heavy load | Must manage two systems, permissions, cleanup, and consistency |

RabbitMQ enforces a message size limit whose value and configuration depend on broker version. **Do not design by bumping the maximum message limit** to carry arbitrary files. Even if a single message fits under the cap, thousands of concurrent large messages still strain RAM, disk, and network and degrade latency for unrelated queues.

### Watch Out for Base64 in JSON

If you encode binary files as Base64 inside JSON:

```json
{
  "eventType": "document.uploaded",
  "fileName": "report.pdf",
  "fileContentBase64": "JVBERi0xLjcKJc..."
}
```

Base64 normally expands binary payloads by roughly **one-third**, excluding field names and JSON syntax. That works for small APIs, yet rarely makes sense for large files or high-throughput message brokers.

> **Principle:** RabbitMQ excels at carrying **what needs to be done** and **references to data**; object storage or managed file repositories excel at holding **large content**.

## 2. Architecture Pattern: Object Storage + RabbitMQ

A common setup uses S3-compatible storage, Amazon S3, Azure Blob Storage, Google Cloud Storage, or an enterprise document store. RabbitMQ still handles event delivery and work distribution.

```mermaid
flowchart LR
    U[User / source system] --> API[Upload API]
    API -->|Upload, complete, and verify| OS[(Object Storage)]
    API -->|Publish metadata| EX[Exchange: artifacts.events]
    EX -->|Binding: artifact.ready| Q[Queue: artifacts.process]
    Q -->|Deliver message| W[Consumer / worker]
    W -->|GET by objectKey| OS
    W -->|Write processing result| DB[(Database / results)]
    W -->|ACK after processing| Q
```

Typical lifecycle:

1. Publisher receives or generates the file, validates input, and **completes** uploading to storage.
2. Storage returns object details; the system records a **stable object identifier**, byte length, checksum, and version if enabled.
3. Publisher emits a small message to a RabbitMQ exchange. The exchange selects queues via bindings/routing keys.
4. Consumer receives the message, validates schema and access permissions, and fetches the file from storage over a separate connection.
5. Consumer verifies the file, runs business logic, and persists status/idempotency.
6. Consumer **acks** the delivery per policy after processing succeeds. The file remains stored or is deleted later per **retention policy**, independent of queue ack alone.

Here, large bytes travel **through storage**, while RabbitMQ transports **work requests**. If an event fans out to three services, each service maintains its own queue and reads the shared reference under its own permissions.

### What Does a Small Reference Message Look Like?

```json
{
  "eventId": "evt-4512",
  "eventType": "artifact.ready",
  "schemaVersion": 1,
  "jobId": "job-0287",
  "storageArea": "reports",
  "objectKey": "exports/job-0287/report.pdf",
  "objectVersionId": "opaque-version-id",
  "contentType": "application/pdf",
  "sizeBytes": 20971520,
  "sha256": "0f2cb08b9cb11a9bf9b4bb141d59ebc0391f733992c9f201642903a522196c42",
  "createdAt": "2026-11-28T03:00:00Z"
}
```

The payload above is **illustrative only**; checksums must be computed from actual file bytes, and `objectVersionId` applies only when storage enables versioning and returns a version ID. `storageArea` is a logical area code the consumer is authorized for, not necessarily a physical bucket name. Never include long-lived access keys, passwords, or secrets in messages.

## 3. Designing Safe and Informative File References

A good reference tells the consumer **which file**, **which version**, **how to read it within its permissions**, **expected size/content type**, and **which event ID prevents duplicate work**.

| Field | Purpose | Notes |
| --- | --- | --- |
| `eventId` / `messageId` | Identifies event emission; supports idempotency and tracing | Keep constant across retries of the same event |
| `jobId` / `aggregateId` | Identifies the job or business entity | Do not substitute for `eventId` if one job emits multiple events |
| `schemaVersion` | Helps consumers handle compatible schema changes | Maintain a schema evolution policy |
| `storageArea` | Designates the permitted logical storage area | Map to actual bucket/container via trusted config |
| `objectKey` | Object identifier in storage | Make unpredictable if needed; validate prefix/permissions, avoid arbitrary paths |
| `objectVersionId` | Pins exact object version | Useful when storage supports versioning |
| `sizeBytes` | Verifies size and bounds unexpected payloads | Never trust publisher-declared sizes blindly |
| `sha256` | Verifies content integrity | Computed over raw bytes, not Base64 or URL strings |
| `contentType` | Hints how to handle/file type | Metadata only; verify file signatures when critical |
| `createdAt` / `retentionUntil` | Tracks file age and retention window | Align retention with retry/DLQ lifetimes |
| `traceId` / `correlationId` | Traces work across services | Not proof that processing completed |

### Immutable References Beat Overwritable References

Suppose a message points to `uploads/latest.csv`. If the publisher overwrites that file before the consumer downloads it, the consumer may process **a newer version different from the event emitted**. In asynchronous systems, publish and consume may be separated by minutes or days.

Pick one of these strategies:

1. **Immutable object keys** keyed by `jobId`/UUID/content hash; never overwrite published objects.
2. **Object versioning** storing `versionId` in the message to fetch the exact version.
3. **Content-addressed storage** where appropriate: keying objects by content checksum, accounting for permissions and retention needs.

User-supplied filenames like `report.pdf` should be treated as **display metadata**, not necessarily the object key. Generating safe object keys prevents name collisions, invalid characters, and path traversal issues.

### A Reference Is Not a Public URL

`objectKey` is an identifier; consumers use **authenticated SDKs or APIs** to fetch it. Signed URLs (*presigned URLs*) can grant bounded access, yet a signed URL is a **bearer capability**: anyone holding the URL before expiry gets the signed access.

Avoid embedding short-lived signed URLs into messages that might sit in queues or DLQs for a long time: by the time a consumer retries, the URL may have expired. It is more reliable to publish a **stable reference** and let consumers obtain short-lived credentials **when downloading**.

## 4. Data Path and Reliability: Two Separate Systems

Storing a file and publishing to RabbitMQ are **two operations on two separate systems**. A successful upload confirmation does not mean the event reached a queue; conversely, a RabbitMQ publisher confirm does not prove the consumer downloaded the file.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Object Storage
    participant R as RabbitMQ
    participant C as Consumer
    P->>S: Upload object (complete)
    S-->>P: Upload succeeded + objectKey/version
    P->>R: Publish metadata(eventId, objectKey)
    R-->>P: Publisher confirm
    R->>C: Deliver metadata
    C->>S: Download exact object/version
    S-->>C: File bytes
    C->>C: Verify size/hash, process idempotently
    C-->>R: Consumer acknowledgement
```

**Publisher confirm** answers how far the broker accepted the publish per queue guarantees; **consumer acknowledgement** confirms delivery processing. Neither creates an atomic transaction spanning object storage, RabbitMQ, and a business database.

### Failure Windows to Anticipate

| Failure Point | Possible Consequence | Mitigation |
| --- | --- | --- |
| Upload fails partway | Incomplete or missing file | Do not emit success event; retry upload safely, clean up aborted multipart uploads |
| Upload finishes but publish never happens | **Orphaned** object with no event to process it | Record publish intent durably; run reconciliation/cleanup jobs |
| RabbitMQ accepts message but confirm is lost | Publisher does not know whether publish succeeded | Retry with idempotency; never equate timeout with unrecorded |
| Message consumed before file becomes readable | Consumer sees "not found"/transient unavailability | Publish only after upload completes; bounded retry if transient |
| Consumer downloads file yet crashes before ack | May download and process again | Use `eventId` and transactions/idempotency for business effects |
| Object deleted before retry or DLQ replay | Message remains while content is gone | Retention must cover full processing and replay windows |
| Same `objectKey` overwritten | Consumer reads wrong data | Use immutable keys or `versionId` + checksum |
| Prolonged storage outage | Queue backlogs and retries climb | Backoff, circuit breakers/rate limiting, DLQ, and alerting |

### Correct Ordering and Limits of the Transactional Outbox

At minimum, **upload must finish before emitting `artifact.ready`**. Even then, a gap remains where "upload succeeded, then process crashed before publishing." For critical workloads, combine a job/status table or **transactional outbox**:

1. Complete the file upload and obtain `objectKey`, checksum, and version.
2. Within **one application database transaction**, record job status alongside an outbox row describing `artifact.ready`.
3. An outbox relay publishes the message to RabbitMQ, awaits confirm, and marks the outbox row sent; duplicates may occur under indeterminate outcomes.
4. Consumer processes idempotently. A reconciliation job detects jobs/objects lacking completion state and cleans up orphans.

An outbox binds **database state** and **publish intent**, yet **does not automatically fold object storage uploads into the DB transaction**. Design orphan cleanup if the DB transaction fails post-upload and compensation if the job is cancelled.

## 5. Java/Spring AMQP Publisher Example: Upload First, Publish Reference After

Suppose a reporting service generates a PDF and hands content inspection off to a consumer. Object storage uses an Amazon S3-compatible API; Spring AMQP uses `RabbitTemplate` to publish metadata.

### 5.1. Declaring the Message Schema

```java
import java.io.Serializable;

public record ArtifactReady(
        String eventId,
        String jobId,
        String objectKey,
        String objectVersionId,
        String contentType,
        long sizeBytes,
        String sha256) implements Serializable {
}
```

This body **contains no PDF bytes**. `objectKey` points to the file inside a storage area the service is authorized to read. In systems with multiple file categories, `schemaVersion` and logical `storageArea` should also appear in the JSON contract; the Java snippet omits them to focus on upload/publish.

### 5.2. Upload File Then Send Message

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.PutObjectRequest;

@Service
public class ArtifactPublicationService {
    private final S3Client storage;
    private final RabbitTemplate rabbitTemplate;
    private final String artifactBucket;
    private final FileHashService fileHashService;

    public ArtifactPublicationService(
            S3Client storage,
            RabbitTemplate rabbitTemplate,
            FileHashService fileHashService,
            @Value("${app.artifacts.bucket}") String artifactBucket) {
        this.storage = storage;
        this.rabbitTemplate = rabbitTemplate;
        this.fileHashService = fileHashService;
        this.artifactBucket = artifactBucket;
    }

    public String publishReport(Path source, String jobId) throws IOException {
        long size = Files.size(source);
        String sha256 = fileHashService.sha256(source);
        String key = "reports/" + UUID.randomUUID() + "/report.pdf";
        String eventId = UUID.randomUUID().toString();

        // Complete upload before publishing the artifact.ready event.
        var uploaded = storage.putObject(
                PutObjectRequest.builder()
                        .bucket(artifactBucket)
                        .key(key)
                        .contentType("application/pdf")
                        .build(),
                RequestBody.fromFile(source));

        var event = new ArtifactReady(
                eventId, jobId, key, uploaded.versionId(),
                "application/pdf", size, sha256);

        // Put only reference and metadata onto RabbitMQ.
        rabbitTemplate.convertAndSend(
                "artifacts.events",
                "artifact.ready",
                event,
                new CorrelationData(eventId));
        return eventId;
    }
}
```

Assume `S3Client`, `RabbitTemplate`, and `FileHashService` beans are configured; `FileHashService.sha256(path)` must compute **streaming SHA-256 over file bytes**. `RabbitTemplate` and `@RabbitListener` require a **JSON message converter** aligned with the schema rather than assuming Java records always serialize to JSON automatically across every version/configuration.

**Key limitations of this snippet:**

- Synchronous `storage.putObject` illustrates medium-sized files within provider single-PUT limits. For very large files, use a **multipart upload/transfer manager** and publish only once upload completion finishes. Clean up aborted multipart uploads.
- Calling `convertAndSend` **does not mean a publisher confirm arrived**. Production code must enable publisher confirms, track confirmation results and returned-message callbacks when using `mandatory`, and use outbox/reconciliation for unconfirmed messages.
- `uploaded.versionId()` may be `null` if bucket versioning is off; in that case, object keys must be treated as **immutable**.
- If upload succeeds yet publish fails, this simplified code can leave an orphaned object; critical systems need durable workflows and controlled cleanup.
- Never use client-supplied object keys or file paths directly without validating permissions, format, and size bounds.

### 5.3. Matching RabbitMQ Topology

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ArtifactMessagingTopology {
    @Bean
    DirectExchange artifactsExchange() {
        return new DirectExchange("artifacts.events", true, false);
    }

    @Bean
    Queue artifactProcessingQueue() {
        return QueueBuilder.durable("artifacts.process").quorum().build();
    }

    @Bean
    Binding artifactReadyBinding(
            Queue artifactProcessingQueue, DirectExchange artifactsExchange) {
        return BindingBuilder.bind(artifactProcessingQueue)
                .to(artifactsExchange)
                .with("artifact.ready");
    }
}
```

This illustrates a **quorum queue** topology for durable workloads; queue type and replica count must match cluster capacity. A `direct exchange` with routing key `artifact.ready` suffices here; file references do not alter routing mechanics. When notifying multiple services, declare separate queues per consumer group.

## 6. Java/Spring AMQP Consumer Example: Stream and Verify

The consumer receives the small message, verifies the reference falls within permitted scope, downloads the file using an authenticated SDK, verifies size/checksum, and then runs business processing.

```java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.GetObjectRequest;

@Component
public class ArtifactConsumer {
    private static final long MAX_BYTES = 100L * 1024 * 1024;
    private final S3Client storage;
    private final ArtifactProcessor processor;
    private final String artifactBucket;

    public ArtifactConsumer(
            S3Client storage,
            ArtifactProcessor processor,
            @Value("${app.artifacts.bucket}") String artifactBucket) {
        this.storage = storage;
        this.processor = processor;
        this.artifactBucket = artifactBucket;
    }

    @RabbitListener(queues = "artifacts.process")
    public void onArtifactReady(ArtifactReady event)
            throws IOException, NoSuchAlgorithmException {

        if (event.objectKey() == null
                || !event.objectKey().startsWith("reports/")
                || event.sizeBytes() < 0
                || event.sizeBytes() > MAX_BYTES) {
            throw new IllegalArgumentException("Invalid artifact reference");
        }

        var request = GetObjectRequest.builder()
                .bucket(artifactBucket)
                .key(event.objectKey());
        if (event.objectVersionId() != null
                && !event.objectVersionId().isBlank()) {
            request.versionId(event.objectVersionId());
        }

        // Application-generated temp filename, never taken directly from objectKey.
        Path temp = Files.createTempFile("rabbit-artifact-", ".bin");
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            long downloaded = 0;
            try (var input = storage.getObject(request.build());
                 OutputStream output = Files.newOutputStream(temp)) {
                byte[] buf = new byte[64 * 1024];
                int n;
                while ((n = input.read(buf)) != -1) {
                    downloaded += n;
                    if (downloaded > MAX_BYTES) {
                        throw new IOException("Artifact exceeds size limit");
                    }
                    digest.update(buf, 0, n);
                    output.write(buf, 0, n);
                }
            }

            String actualHash = HexFormat.of().formatHex(digest.digest());
            if (downloaded != event.sizeBytes()
                    || !actualHash.equalsIgnoreCase(event.sha256())) {
                throw new IllegalArgumentException("Artifact integrity mismatch");
            }

            // Must implement idempotency / business transaction here.
            processor.processOnce(event.eventId(), event.jobId(), temp);
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}
```

This snippet relies on an application-implemented `ArtifactProcessor`. Real implementations must also validate schema, resource/tenant ownership, actual content type, file format, and malware scanning according to risk profile. Checking a string prefix is only a minimal example—**insufficient for multi-tenant authorization**. Map permissions via trusted configuration and identity, such as per-consumer namespaces/buckets and DB `jobId` ownership checks.

In the method above, data **streams from storage to a temporary file** rather than loading entirely into heap. `MAX_BYTES` prevents unexpectedly huge writes; 100 MiB is illustrative and must match real load and disk limits. If no temp file is needed, consumers can stream directly through processing APIs while still enforcing byte limits, checksums, and cleanup on failure.

When `@RabbitListener` uses Spring AMQP's automatic acknowledgement mode (`AcknowledgeMode.AUTO`), the container normally acks on clean return; on exception, reject/requeue/retry behavior depends on listener and error handler config. **Never immediately requeue every error forever**: transient storage errors differ from schema violations, checksum mismatches, or permanently deleted objects.

### Classifying File Download Errors

| Error | Example | Suggested Response |
| --- | --- | --- |
| Transient network/storage error | Timeout, `503`, throttling | Retry with backoff, jitter, bounded attempts, and capped concurrency |
| File not yet ready | Upload incomplete or storage metadata propagation delay | Verify upload-before-publish ordering; short bounded retry if transient |
| Permanently missing | Bad key, deleted file, purged version | Quarantine/DLQ and alert; reconcile with file owner |
| Access denied | `403`, bad credentials, missing IAM policy | Fix config/permissions; do not infinitely retry with broken credentials |
| Size/hash mismatch | Corrupted data or overwritten object | Halt processing; investigate/quarantine and trigger data-integrity alert |
| Oversized or invalid format | Exceeds cap, invalid file signature | Reject per business policy, DLQ, or emit helpful failure outcome |
| Consumer crashes post-processing | DB updated before RabbitMQ ack | Redelivered message skips duplicate side effects via idempotency |

Never delete the object immediately upon a single consumer ack. When an exchange routes to multiple queues, consumer groups progress independently; one group might retry hours after another finished.

## 7. File Lifecycle: Retention, Cleanup, Retries, and Dead-Lettering

The hard part of claim-check is not the syntax of `objectKey`, but asking: **how long must the file stay alive?** RabbitMQ can hold queued messages, redeliver after errors, route to retry queues, or keep messages in dead-letter queues (DLQs), while object storage enforces its own lifecycle policies and access expirations.

Suppose normal processing takes minutes, yet operators replay DLQ messages **three days** later. If object storage auto-deletes files after **24 hours**, a message sitting intact in the DLQ becomes useless because its referenced content vanished.

### Designing Reference State

Lifecycles can be managed via job state in a database:

```text
CREATED
   |
   v
UPLOADING ---> FAILED_UPLOAD
   |
   v
UPLOADED ---> EVENT_PENDING ---> PUBLISHED
                                  |
                                  v
                              PROCESSING
                              /        \
                             v          v
                         COMPLETED    RETRYABLE_ERROR
                             |          |
                             |          +--> DLQ / MANUAL_REVIEW
                             v
                    RETENTION_WINDOW
                             |
                             v
                    DELETE_ELIGIBLE
```

This is an **illustrative workflow**, not a state machine built into RabbitMQ. `PUBLISHED` likewise does not mean the task finished; consumers need independent completion tracking.

### Retention Rules

1. **Determine the longest window a message may be reprocessed:** queue backlogs, retry backoffs, DLQs, manual re-drives, storage outages, and audit requirements.
2. **Set object retention longer than the retrieval window**, adding safety margin plus legal/business policies.
3. **Never tie object deletion to a single consumer's ack** when multiple queues/groups subscribe. Track completion across all required consumers or retain by time window.
4. **Clean up orphaned objects** when uploads succeed without creating a job/outbox/event, using durable state plus a grace period rather than guessing from short file age alone.
5. **Clean up aborted multipart uploads** and consumer temp files to avoid storage leaks.
6. With object versioning, remember deleting a logical key can create a delete marker while **older versions still consume space**; configure non-current version expiration separately.

RabbitMQ message TTL and object storage lifecycles are **two independent timers**. Message expiry/dead-lettering does not delete storage objects, and object lifecycle deletion does not automatically purge RabbitMQ messages.

### When Multiple Consumers Share One File

Suppose `artifact.ready` routes to virus-scanning, thumbnail-generation, and archival queues. All three share one object key, yet **each consumer has independent acknowledgements, retries, and progress**. Never follow "first consumer acks → delete file." Retain objects on a fixed retention window, or track required consumer-group completions in a database/workflow with recovery for failed groups.

## 8. Security When Messages Contain File References

Small messages **are not automatically secure**. References can expose internal structure or grant access to sensitive files if treated like public URLs.

| Risk | Preventive Design |
| --- | --- |
| Consumer reads out-of-scope objects | Dedicated per-service accounts/IAM, bucket/prefix restrictions, DB checks for job/tenant ownership |
| Message with presigned URL leaks in logs/DLQ | Prefer object keys; mint short-lived signed URLs at fetch time, avoid logging URLs/tokens |
| Tampered `objectKey` to read another user's file | Never trust payload; map logical storage area, validate prefix, authorize from trusted records |
| Tampered metadata or overwritten file | SHA-256, size, immutable keys/version IDs, format checks; authenticate message sources as needed |
| Eavesdropping in transit | TLS to both RabbitMQ and storage; encrypt at rest per policy |
| Sensitive content inside files | Access control, encryption at rest/KMS, compliant retention and auditing |
| Zip bombs or malicious files | Bound downloaded/decompressed bytes, CPU/time caps, sandboxing/scanning per domain |
| Files kept longer than permitted | Lifecycle policies, tracking unreferenced objects, compliant deletion workflows |

**A file identifier is not an access grant.** Consumers must authenticate with their own credentials under least privilege. A syntactically valid `objectKey` never proves the caller is authorized to read that object.

### Why Avoid Long-Lived Presigned URLs in Messages?

A presigned URL grants GET permission to anyone holding it while valid. Because RabbitMQ can retain and route messages across retries/DLQs, URLs can leak in logs or expire before a consumer processes them.

If an architecture must use presigned URLs, have an authenticated service **issue short-lived URLs at consumption time**, never log full URLs, and always verify caller identity. For backend consumers with IAM/credentials, reading directly via SDK makes access control and lifecycles much cleaner to govern.

## 9. Performance, Load Limits, and Trade-Offs

Claim-check shifts bulk traffic from RabbitMQ onto storage. Therefore, evaluate **both systems** rather than assuming smaller queue messages always mean faster end-to-end execution.

### Traffic Estimation

Suppose a **15 MiB** file across 1,000 events of that size, excluding retries or fanout copies:

- **Embedded binary:** roughly **15,000 MiB** of payload passing through the broker.
- **Embedded Base64:** roughly **20,000 MiB** for the Base64-encoded payload alone.
- **1 KiB reference message:** roughly **1,000 KiB**, or nearly **1 MiB** of reference payloads passing through the broker; large bytes stay in storage.

These numbers are **order-of-magnitude estimates**. Actual RabbitMQ byte footprint also depends on headers, persistence, replication, queue storage mechanics, redeliveries, and protocol overhead. For quorum queues, replication adds network/disk overhead per its own protocol; never multiply a single raw figure linearly and mistake it for benchmark measurements.

### New Bottlenecks to Watch

- **Storage request rates and bandwidth:** many concurrent consumer GETs can hit throttling or egress costs; bound concurrency and colocate infrastructure where feasible.
- **Two-hop latency:** consumers read a RabbitMQ message **and** fetch the file. For tiny files, the extra GET can add needless latency.
- **Temporary disk space:** downloading 20 concurrent 1 GiB files consumes substantial local disk; set quotas, prefer streaming, or cap worker concurrency.
- **Download retries:** repeated GETs raise traffic costs; backoff, valid caching, and idempotency cut redundant fetches.
- **Storage outages:** RabbitMQ may remain up while jobs stall unable to fetch files; monitor both storage and end-to-end task latency.

**Not every byte belongs in object storage.** A few-hundred-byte event or small bounded JSON document needed immediately fits cleanly inside the message itself. Base the boundary on actual sizes, throughput, fanout, retention, cost, and operational complexity.

## 10. End-to-End Monitoring and Operations

| Location | Useful Metrics / Checks | Questions to Answer |
| --- | --- | --- |
| Publisher | Upload success/failure, upload latency, unpublished objects, outbox lag | Are uploaded files missing emitted events? |
| RabbitMQ | Publish/confirm latency, nacks/returns, `ready`, `unacked`, consumer throughput | Did metadata reach queues and get consumed? |
| Object storage | GET latency, `404`/`403`/`5xx`, downloaded bytes, throttling, capacity | Can consumers read the exact expected version? |
| Consumer | Processing duration, retry counts, checksum mismatches, idempotency hits | Was the file valid, and did processing finish rather than merely download? |
| DLQ | Message count and age, failure reasons | Do referenced files still exist when re-driving? |
| Lifecycle | Orphaned object count, aborted multipart uploads, objects past retention | Is large data lingering too long or expiring too soon? |
| Security | Storage access denied, out-of-prefix attempts, key/tenant audit trails | Are access boundaries being violated? |

Emit consistent `eventId`, `jobId`, and `traceId` across publisher, broker, consumer, and storage logs. **Never log entire file contents**, secrets, or signed URLs. In multi-tenant setups, avoid high-cardinality sensitive fields in metric names/labels.

### Evaluating Load Limits

Set limits according to **consumer and storage capacity**, not solely RabbitMQ message counts:

1. Cap consumer unacked messages using appropriate `prefetch` and concurrency.
2. Cap concurrent GETs and total in-flight download bytes; use per-service or per-storage-client semaphores if needed.
3. When storage slows down, avoid immediate retries that worsen congestion; use backoff with jitter and total retry bounds.
4. Bound object sizes, temporary disk space, connection timeouts, and processing timeouts.
5. Use retries/DLQs for metadata errors; never republish file bytes into queues as a "quick fix."
6. Watch memory/disk alarms, queue length/byte caps, and quorum health when the RabbitMQ cluster is under heavy load.

## 11. Common Mistakes

**1. Publishing before multipart upload finishes.** Consumers receive the event before the object exists or becomes readable. Publish **after** upload completion succeeds and is verified per storage semantics.

**2. Putting a 10-minute signed URL into a message that may retry days later.** The URL expires and consumers fail to download. Use stable object keys/versions and mint short-lived credentials at fetch time.

**3. Overwriting a mutable key like `latest.zip`.** Consumers may read the wrong version. Use immutable keys or version IDs plus checksums.

**4. Deleting objects as soon as RabbitMQ acks.** One consumer ack represents a single delivery; other queues, retries/DLQs, or audits may still need the file. Rely on retention windows and overall completion tracking.

**5. Trusting `contentType` and `sizeBytes` in the message without checking.** Metadata can be wrong or tampered with; verify actual downloaded bytes, size caps, and file signatures per domain rules.

**6. Downloading entire files into `byte[]`.** Across concurrent workers, heap spikes and OOMs follow. Stream to disk with quotas or stream directly, and cap concurrency.

**7. Treating publisher confirm as a transaction across storage and RabbitMQ.** Confirms cover broker publish only; use outbox, reconciliation, and cleanup for high reliability.

**8. Reprocessing without idempotency.** Acks can be lost after business completion; events can redeliver. Use stable IDs and deduplication at side-effect boundaries.

**9. Granting consumers read access to the entire bucket.** A guessed or tampered object key could leak data. Enforce least privilege, tenant isolation, and consumer-side validation.

**10. Using RabbitMQ as long-term file storage.** Traditional queues are built to route work and buffer messages, not serve as primary repositories for large objects, versions, and repeated downloads.

## 12. Practice Exercises

### Exercise 1: Convert a Base64-Embedded Message to a Reference

A service emits:

```json
{
  "eventType": "invoice.generated",
  "invoiceId": "inv-500",
  "fileContentBase64": "... tens of MB ..."
}
```

Design the new payload with `eventId`, `invoiceId`, `storageArea`, `objectKey`, `objectVersionId`, `sizeBytes`, `sha256`, and `contentType`. Define upload/publish order, exchange/queue setup, and consumer storage permission requirements.

### Exercise 2: "Object Not Found" Errors

A consumer receives a message and storage returns `404`. List at least four possibilities: published too early, wrong key, deleted version, expired retention. Propose how to distinguish transient errors from permanent errors and when to route to the DLQ.

### Exercise 3: Two Independent Consumers

One event feeds two queues: `virus.scan` and `thumbnail.generate`. The virus-scan consumer has acked, while the thumbnail consumer is retrying after 12 hours. If the publisher deletes the file on the first ack, what happens? Design retention or completion tracking covering both groups.

### Exercise 4: Capacity Math

At 2,000 documents/day averaging 12 MiB each, estimate raw payload volume if embedded in RabbitMQ versus 1 KiB reference messages. Then identify the new storage cost drivers: capacity, GET/PUT requests, data transfer, versioning, and cleanup lifecycles.

### Exercise 5: Failure Between Upload and Publish

The publisher finishes uploading a file and crashes right before emitting the event. How will you use job state, an outbox, and reconciliation to avoid losing events? If the DB outbox insert fails, by what criteria will orphaned objects be detected and cleaned up?

### Exercise 6: Verifying Idempotency

A consumer writes a generated thumbnail to DB and object storage, then loses connection before acking. When RabbitMQ redelivers the event, how do you prevent generating a second thumbnail or deducting quota twice? Explain the role of `eventId`, unique constraints, transactions, and deterministic output object keys.

## 13. Pre-Production Checklist

| Question | Expected Answer |
| --- | --- |
| Do RabbitMQ payloads hold only references and necessary metadata? | Yes; never embed large files or Base64 |
| Does upload complete before publishing the event? | Yes; verify storage outcome and version |
| Is the object reference immutable or pinned to an exact version? | Yes; checksum and size are verified |
| Does the publisher close the upload–publish failure gap? | Uses outbox/workflow/reconciliation matched to criticality |
| Do consumers stream downloads with size caps and timeouts? | Yes; avoid loading full files into RAM |
| Do consumers enforce access control and deduplication? | Yes; IAM/tenant isolation and idempotency |
| Do retries separate transient from permanent errors? | Yes; backoff, limits, and DLQ/alerts |
| Is retention long enough for backlogs/retries/DLQs/re-drives? | Yes; cleanup never prematurely deletes active objects |
| Are RabbitMQ, storage, and business progress monitored together? | Yes; correlated via `eventId`/`jobId` |
| Have upload failures, publish failures, consumer crashes, and premature deletes been tested? | Yes, in test environments |

## 14. Summary

When workloads process **large files**, consider **object storage + reference messages**: publishers finish uploading, RabbitMQ routes compact metadata across exchanges/bindings/queues, and consumers fetch the exact object/version for processing. This keeps large data off the broker while enabling streaming, clean retries, and multi-service sharing.

In exchange, the system must manage **consistency between storage and RabbitMQ, access control, checksums, versioning, retention, idempotency, and cleanup**. Publisher confirms do not guarantee files are readable, and consumer acks are not delete commands. Reliable references must point to **immutable objects** retained long enough and verifiable independently.

### Further Reading

- [RabbitMQ – Publishers](https://www.rabbitmq.com/docs/publishers): publishing principles, publisher confirms, and routing.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): guarantees at publish and consume boundaries.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): queue durability and replication.
- [RabbitMQ – Queues](https://www.rabbitmq.com/docs/queues): queue structure, limits, and lifecycle.
- [AWS S3 – Object Versioning](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html): managing multiple object versions.
