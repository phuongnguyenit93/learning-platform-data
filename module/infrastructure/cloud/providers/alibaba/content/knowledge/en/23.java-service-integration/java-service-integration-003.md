# Uploading Large Files to OSS with Streaming and Multipart

## 1. Context: a Java service receiving and storing large files

An online training and e-commerce system needs to accept **lecture videos, data backups, high-resolution images, ZIP/CSV files, and reports** that can reach several gigabytes. The Java service runs on **ECS** or **ACK**, needs to write data to **Alibaba Cloud Object Storage Service (OSS)**, and must remain stable when many users upload over unreliable networks.

Example failure scenario:

```text
Client -> HTTPS -> Spring Boot endpoint
                   -> file.getBytes()
                   -> 2 GiB byte[] on JVM
                   -> OSS PutObject
                   -> OutOfMemoryError / 5 GB limit / proxy timeout
```

This path both risks **loading the entire file onto the heap** and relies on **a single long-lived HTTP request**, with no per-part checkpoints, and completely violates the `PutObject` limit if the file exceeds 5 GB.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build applications on Alibaba Cloud from RAM/VPC/ECS/OSS/RDS to ACK, serverless, and event integration, emphasizing security, scalability, monitoring, and cost control. This lesson belongs to the **Service Integration in Java** chapter, focusing directly on **Uploading large files to OSS with streaming and multipart**.

### After this lesson, learners can

1. Distinguish **streamed simple upload**, **multipart protocol**, **checkpointed resumable upload**, and **direct-to-OSS upload**.
2. Recall OSS limits: **5 GB** for simple upload, **48.8 TB** for multipart, **100 KB–5 GB** per part, up to **10,000 parts**; the last part may be under 100 KB.
3. Design the **InitiateMultipartUpload → UploadPart → CompleteMultipartUpload** flow and **Abort/ListParts** for recovery.
4. Write a Java uploader reading an **`InputStream` in chunks** without allocating a `byte[]` for the whole file; recognize the risks of non-rewindable streams.
5. Use the correct APIs of **OSS Java SDK V1** and **OSS Java SDK V2**, without confusing them with Alibaba Cloud OpenAPI generated clients.
6. Use **RAM role/STS dynamic credential providers**, VPC internal endpoints/TLS, and narrow bucket policies/ACLs.
7. Design Spring Boot ingress streaming, backpressure, bounded memory, cancellation, and direct uploads using STS/presigned part URLs.
8. Calculate **part size/concurrency/heap/network/OSS requests** and handle retries/idempotency/unknown Complete outcomes.
9. Verify integrity using **Content-MD5 or CRC64**, understanding why the final multipart ETag is **not the whole-file MD5**.
10. Operate **checkpoints, incomplete multipart lifecycle cleanup, CloudMonitor/SLS, cost/quotas**, and run fault-testing labs.

> **Technical scope:** Content follows Alibaba Cloud OSS documentation updated through **November 2026**, prioritizing `oss:PutObject`, multipart operations, Java SDK V1/V2, and OSS storage/lifecycle. All buckets/keys/regions in code are examples; lab commands are strictly for **authorized sandbox accounts**. Academic QA review (STEP 6) has not yet been performed.

## 2. "Streaming" and "multipart" are not synonymous

| Concept | Definition | When to use | Limits/warnings |
|---|---|---|---|
| **Java InputStream streaming** | Reads sequentially via a buffer instead of the whole file | Data from HTTP, files, pipes, network | One-way stream; retries may require a replayable source |
| **Simple upload/PutObject** | Sends the entire object in one request | Small/medium files, stable network | OSS maximum **5 GB** per object |
| **Multipart upload** | Splits data into multiple `UploadPart` calls with `UploadId` and `Complete` | Large files, parallel uploads, per-part retries | Max **10,000 parts**, **48.8 TB** object |
| **Resumable upload** | Persists checkpoints to resume missing parts after failure | Seekable local files, unstable network | Requires checkpoints and unchanged input source |
| **Append upload** | Appends to an appendable object | Continuous logs/streams with append strategy | Does not replace multipart for normal large files |
| **Direct browser-to-OSS** | Client sends bytes directly to OSS | Large browser/mobile files, avoids Java proxy | STS/presigned auth and CORS; every part must be authorized |

**Note:** Streaming saves heap memory **without automatically enabling resume**. Multipart allows per-part retries and assembly **without automatically creating durable checkpoints**. Resumable upload is the practice of managing **upload ID + part state + a re-readable source** to continue after a process or network crash.

### 2.1. Data path when Java is only the control backend

```mermaid
flowchart LR
    B["Browser/mobile"]
    JAVA["Spring Boot control API<br/>auth / initiate / commit"]
    STS["RAM/STS short-lived scope"]
    OSS["OSS Bucket multipart"]
    DB["RDS upload session metadata"]
    B -->|"initiate, get scoped auth"| JAVA
    JAVA --> STS
    JAVA --> DB
    B -->|"UploadPart over HTTPS directly"| OSS
    B -->|"complete with part ETags"| JAVA
    JAVA -->|"Verify ownership + Complete"| OSS
    JAVA --> DB
```

When files originate from browsers/mobile apps, this is usually the most efficient model: **the file never passes through Java's heap or HTTP proxy**. The backend verifies identity and issues scoped credentials/URLs, while OSS receives bytes directly.

### 2.2. When Java actually needs to receive the stream

```mermaid
flowchart LR
    EXT["Authorized external system"]
    HTTP["Java HTTP InputStream"]
    BUF["Bounded part buffer<br/>8 MiB example"]
    OSS["OSS MultipartUpload"]
    EXT -->|"HTTPS POST streaming"| HTTP
    HTTP -->|"read up to part size"| BUF
    BUF -->|"UploadPart, reuse buffer"| OSS
```

This model fits webhook payloads, server-side decryption/transformation streams, or senders that cannot upload directly to OSS. However, it adds a hop, extra connections, timeout/bandwidth constraints, and proxy buffering risks; concurrent uploads must be capped.

## 3. OSS multipart limits and rules (2026 docs)

| Parameter | Value/constraint | Design consequence |
|---|---|---|
| Simple `PutObject` | Max **5 GB** | Larger files must use multipart/resumable |
| Multipart max object | Around **48.8 TB** | Validate size before accepting |
| `PartNumber` | **1–10,000** | Cannot upload unlimited parts |
| Part size | **100 KB–5 GB**, last part may be smaller | Avoid overly small buffers on long streams |
| Upload order | Not required to be sequential | Parallel parts can finish out of order |
| Order at Complete | **Ascending `PartNumber`** | Sort ETags before calling Complete |
| Gaps in `PartNumber` | Allowed if listed parts are strictly ascending | Contiguous numbers aren't strictly forced, though labs use 1..N |
| Duplicate `PartNumber` in same `UploadId` | **Overwrites** previous part | Retrying a `partNumber` must send the **exact same bytes** |
| `UploadId` | Unique task identifier | Store alongside bucket/key/owner/expected size |
| Per-`UploadPart` ETag | Returned by OSS in response | Store by `partNumber` for Complete |
| Complete | Finalizes object after verifying parts | Never publish file before Complete succeeds |
| Abort | Cancels task and removes parts | Needed for cleanup on upload cancellation |
| Incomplete parts | Occupy storage and can incur charges | Lifecycle abort incomplete multipart |

OSS docs: [Limits](https://www.alibabacloud.com/help/en/oss/user-guide/limits), [Multipart upload](https://www.alibabacloud.com/help/en/oss/user-guide/multipart-upload), [CompleteMultipartUpload](https://www.alibabacloud.com/help/en/oss/developer-reference/completemultipartupload).

### 3.1. A 6 GB object and a 60 GB object need different strategies

```text
Example 1: file 6 GiB
  part size = 16 MiB
  number of parts = 6 GiB / 16 MiB = 384

Example 2: file 60 GiB
  part size = 64 MiB
  number of parts = 60 GiB / 64 MiB = 960

Example 3: file 1 TiB
  part size = 128 MiB
  number of parts = 8,192
```

These calculations use **GiB/MiB/TiB in powers of 1024**; do not confuse GB with GiB. For example, 1 TiB at 8 MiB per part produces **131,072 parts**, exceeding the 10,000 limit, so part size must be increased.

### 3.2. Formula for choosing part size when file length is known

\[
\text{partCount} = \left\lceil \frac{\text{fileBytes}}{\text{partBytes}} \right\rceil
\]

Rules:

1. `partBytes` must be at least 100 KB (except the last part) and at most 5 GB.
2. `partCount` must not exceed 10,000.
3. Choose a part size large enough to reduce requests, yet not so large that retrying a part wastes excessive time.
4. Account for memory/concurrency: `bufferPerWorker × activeWorkers`.
5. Lock `partSize` to the upload session; changing part boundaries across a resume causes the same `PartNumber` to carry different byte ranges.

For example, choosing **16–64 MiB** for multi-GiB files and benchmarking throughput in a sandbox is an **operational starting point**, not a mandatory OSS Java SDK default.

### 3.3. When the input stream size is unknown beforehand

`partCount` cannot be estimated accurately at the start of the request. Two strategies:

- Require producers to supply a **trusted maximum size/`Content-Length`** and verify it while reading.
- Cap total bytes read by the server, picking a part size large enough that the maximum policy-allowed file stays within **10,000 parts**, and fail if the cap is reached.

Never allow an unbounded `Transfer-Encoding: chunked` HTTP body into the uploader. Client-sent `Content-Length` headers can be missing or untrusted; always measure **actual bytes read**.

## 4. Multipart is a stateful protocol

```mermaid
stateDiagram-v2
    [*] --> INIT
    INIT --> UPLOADING: Initiate -> UploadId
    UPLOADING --> UPLOADING: UploadPart/ retry part
    UPLOADING --> VERIFY: all ETags captured
    VERIFY --> COMPLETING: CompleteMultipartUpload
    COMPLETING --> COMPLETED: confirmed object
    UPLOADING --> ABORTED: explicit cancel/TTL
    VERIFY --> ABORTED: explicit cancel/TTL
    COMPLETING --> UNKNOWN: network timeout during Complete
    UNKNOWN --> COMPLETED: HeadObject confirms expected object
    UNKNOWN --> UPLOADING: ListParts confirms still open
    COMPLETED --> [*]
    ABORTED --> [*]
```

### 4.1. Initiate does not create a complete object

`InitiateMultipartUpload` returns an `UploadId`; any existing object at the same key is **not affected immediately at Initiate**. While parts are being uploaded before Complete, clients **cannot download a complete object** at that key. Incomplete parts require cleanup if abandoned.

### 4.2. Every `UploadPart` has a `PartNumber` and `ETag`

`UploadPart` takes `bucket + key + uploadId + partNumber + body`. The response includes the part ETag/CRC and request ID. OSS can receive parts out of order; at `Complete`, the client passes the **list of parts with exact ETags in ascending `partNumber` order**. **Store the server-returned ETag; never fabricate or reuse an ETag from another upload.**

### 4.3. Complete may keep processing even if the client disconnects

The `CompleteMultipartUpload` docs note that OSS can continue processing after the client disconnects. If a timeout occurs during Complete, do not assume failure and **Abort immediately**; the object may already be finalized. Run a **reconciliation step with `HeadObject`/size/checksum/version ID and `ListParts`** against the session. Retry Complete only based on verification results, SDK semantics, and quotas.

### 4.4. Abort is a resource-release operation

`AbortMultipartUpload` targets a specific `UploadId`; once aborted, no further parts can be uploaded for that task. Abort can fail transiently or race with an already-completed task, so cleanup workers must handle outcomes idempotently without accidentally deleting a finalized object.

### 4.5. One key can have multiple active UploadIds

Two clients can initiate two multipart uploads for the same key; whichever finishes later can replace the current object per overwrite/versioning semantics. Safe designs use **backend-generated object keys**, avoid arbitrary user-supplied keys, track **owner + uploadId**, and enforce overwrite/versioning policies.

## 5. Choosing the right transfer architecture

| File source | Preferred approach | Why |
|---|---|---|
| File on ECS/ACK local disk | OSS Java **resumable upload** with checkpoint | File is seekable and can resume after crashes |
| Java receives raw `InputStream` from upstream | Bounded-buffer multipart stream | Avoids holding the whole file on heap |
| Browser/mobile uploading multiple GiB | Direct-to-OSS multipart via scoped STS | Avoids turning Java into a proxy bottleneck |
| Browser uploading small file | `PutObject`/form/presigned URL | Fewer round-trips than multipart |
| Huge ETL stream with unknown size | Part buffer + upload state/quota, or controlled spooling | Prevents heap OOM; consider resume needs |
| Object data generated inside Java | `InputStream`/Publisher pipeline → multipart | Avoids materializing the entire object |
| File > 5 GB on flaky network | Multipart/resumable | Avoids retrying the whole file |
| AV scan required before publish | Upload to private/quarantine, then scan/commit | Avoids exposing unverified objects |

**Rule of thumb:** if a file originates in a browser/mobile app and the JVM does not need to inspect raw bytes, let **Java manage only identity/upload sessions** rather than relaying gigabytes through API Gateway or Function Compute. If proxying is unavoidable, evaluate timeouts, buffering, connection limits, and costs at every hop.

### 5.1. Separating control plane and data plane

```mermaid
flowchart TB
    WEB["Web client"]
    API["Java UploadSession API"]
    DB["RDS session records"]
    IAM["RAM role / STS"]
    OSS["OSS Object Storage"]
    JOB["Async validation/scanning worker"]
    WEB -->|"1 initiate"| API
    API --> DB
    API --> IAM
    API -->|"2 authorize upload parts"| WEB
    WEB -->|"3 upload bytes directly"| OSS
    WEB -->|"4 finalize request"| API
    API -->|"5 Complete/verify"| OSS
    API --> DB
    OSS -. "ObjectCreated event / job" .-> JOB
```

Java manages `owner, bucket, key, uploadId, expectedSize, checksum, status`. OSS manages actual part data. Post-processing workers can run **virus scanning/transcoding/metadata extraction** before publishing the object; handle duplicate events and ensure workers are idempotent.

## 6. Lifecycle APIs: Initiate, UploadPart, ListParts, Complete, Abort

### 6.1. Core API set

| Operation | Key inputs | Outputs | When used |
|---|---|---|---|
| `InitiateMultipartUpload` | Bucket, Key, metadata, encryption/storage class | `UploadId` | Starting a session |
| `UploadPart` | Bucket, Key, UploadId, PartNumber, bytes | `ETag`, request ID, CRC if available | Sending or retrying a part |
| `ListParts` | Bucket, Key, UploadId, pagination | List of part numbers, ETags, sizes | Recovery/reconciliation |
| `CompleteMultipartUpload` | Bucket, Key, UploadId, sorted PartNumber/ETag list | Object metadata/ETag/version | Publishing object |
| `AbortMultipartUpload` | Bucket, Key, UploadId | Cancellation ack | User cancel or TTL cleanup |
| `ListMultipartUploads` | Bucket, prefix, markers | List of incomplete sessions | Inventory/lifecycle audit |
| `HeadObject` | Bucket, Key | Size, metadata, CRC/version | Verifying result after Complete |

**Permission note:** Initiate/UploadPart/Complete generally require **`oss:PutObject`**. `ListParts`, `ListMultipartUploads`, and `AbortMultipartUpload` may require additional multipart/list/abort permissions per the RAM action mapping; check the **exact action–API table** for your OSS/role version rather than granting `oss:*`. Adding tags, KMS, or ACLs requires their corresponding permissions.

### 6.2. Multipart request idempotency is not whole-job idempotency

Resending the **exact same `PartNumber` with the exact same bytes** overwrites the old part under that `UploadId`; thus retrying a part **can be safe** if the bytes are identical. However, if the `InputStream` has already moved forward, a retry might send **different bytes**, corrupting the final object. Keep the data replayable/seekable or cache the active part in memory until it succeeds.

### 6.3. Never treat `uploadId` as an access-control credential

`UploadId` is a task ID, **not** proof of caller authorization. The backend must verify `authenticated user → upload session owner → permitted bucket/key/uploadId` on every list/complete/abort request. Never let clients pass arbitrary `bucket`/`key` to internal APIs, as they could abort or complete someone else's upload.

### 6.4. Complete list must match the server

Example:

```json
{
  "uploadId": "synthetic-upload-987",
  "bucket": "commerce-lab",
  "key": "private/users/42/video.bin",
  "parts": [
    {"partNumber": 1, "etag": "\"server-etag-1\""},
    {"partNumber": 2, "etag": "\"server-etag-2\""},
    {"partNumber": 3, "etag": "\"server-etag-3\""}
  ]
}
```

This is **illustrative service JSON**, not a complete OpenAPI request body. Do not strip ETag quotes when the SDK/API expects them verbatim, and never compute an ETag from local MD5 to substitute for the server response.

## 7. Distinguishing OSS Java SDK V1, V2, and OpenAPI-generated Java clients

| Library option | Maven/artifact | API style | Notes |
|---|---|---|---|
| **OSS Java SDK V1** | `com.aliyun.oss:aliyun-sdk-oss` | `OSSClientBuilder`, `OSS.uploadPart(UploadPartRequest)` | Widely used; stream pattern uses `InputStream + setPartSize` |
| **OSS Java SDK V2** | `com.aliyun:alibabacloud-oss-v2` | `OSSClient.newBuilder()`, immutable request builders | `BinaryData.fromStream`, `BoundedInputStream`, `Part` |
| **Alibaba Cloud OpenAPI Java V2** | `com.aliyun:<service-date>` + `tea-openapi` | `com.aliyun.<service-date>.Client` | Other product OpenAPI SDKs, **not synonymous** with OSS SDK V2 |
| **ossutil 2.0** | CLI | `ossutil cp`, `ossutil api ...` | Verification/operations, not a Java library |

**Do not copy V1 `com.aliyun.oss.model.UploadPartRequest` into V2 `com.aliyun.sdk.service.oss2.OSSClient`.** The two generations differ in package names, credential providers, signing options, and return types.

### 7.1. Maven dependency for V2

```xml
<dependency>
    <groupId>com.aliyun</groupId>
    <artifactId>alibabacloud-oss-v2</artifactId>
    <version>0.5.1</version>
</dependency>
```

The 2026 OSS SDK quick start docs use **0.5.1 as an example**, which does not mean it is the latest security patch. In real products, pick a **verified release**, review changelogs/compatibility, and pin the version in dependency management. For V1, the artifact is `com.aliyun.oss:aliyun-sdk-oss` per V1 setup docs; do not mix up the `groupId`.

### 7.2. Java runtime, heap, and SDK client lifecycle

- Use Java 17/21 as required by your Spring Boot stack, matching the ECS/ACK OS/architecture.
- V2 `OSSClient` implements `AutoCloseable`, allowing `try-with-resources` in CLIs; in Spring Boot, keep a **singleton client** and close it on shutdown.
- Tune **connect timeout, read/write timeout, retry policy, HTTP pools, and TLS** as needed.
- Verify the endpoint matches the region, bucket, signature v4/host/CNAME, and internal endpoint rules; never construct hosts arbitrarily.
- Never allocate a new client per `UploadPart` or per controller request.

## 8. RAM roles and STS: credentials outliving a single upload

### 8.1. Never use root AccessKeys for Java upload services

On ECS, attach an **instance RAM role** retrieving STS via **IMDSv2**; on ACK, use an **RRSA/OIDC ServiceAccount role**. OSS SDK Java V2 provides a **`CredentialsProviderSupplier`** adapter to `credentials-java`, querying the current STS credentials whenever the SDK signs a request.

### 8.2. Dynamic credentials adapter for OSS SDK V2

```java
import com.aliyun.credentials.Client;
import com.aliyun.sdk.service.oss2.credentials.Credentials;
import com.aliyun.sdk.service.oss2.credentials.CredentialsProvider;
import com.aliyun.sdk.service.oss2.credentials.CredentialsProviderSupplier;

// credentialsClient must use a verified ECS role/RRSA/OIDC/default chain.
// Never use a root AccessKey source.
Client credentialsClient = new Client();

CredentialsProvider provider = new CredentialsProviderSupplier(() -> {
    try {
        var current = credentialsClient.getCredential();
        return new Credentials(
                current.getAccessKeyId(),
                current.getAccessKeySecret(),
                current.getSecurityToken());
    } catch (Exception e) {
        throw new IllegalStateException("Cannot resolve OSS credentials", e);
    }
});
```

This is a **Java fragment**; place it in a factory/`@Configuration` and verify actual `credentials-java` and OSS SDK V2 versions. In production, prefer an **explicit ECS/RRSA provider** so the default chain does not pick up stray static AKs from env vars. **Never** log `current`, `AccessKeySecret`, or `SecurityToken`.

### 8.3. Differences when using temporary credentials in the browser

The Java backend can issue **STS credentials with a role/policy restricted to the upload prefix** or sign **per-part presigned URLs**. Browsers must never receive a RAM user AK or an ECS role with bucket-wide permissions. When browser STS expires, the browser must request a renewal from the authenticated backend; it must never be allowed to assume arbitrary role ARNs on its own.

### 8.4. RAM permissions for multipart and KMS

Minimal example allowing a role to **write** within a prefix:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:PutObject"],
      "Resource": [
        "acs:oss:*:*:commerce-lab/private/uploads/*"
      ]
    }
  ]
}
```

Operational roles needing `ListParts`/`AbortMultipartUpload`/`ListMultipartUploads` must **add the exact actions** from the OSS RAM policy reference rather than relying solely on the `PutObject` example. When using **SSE-KMS**, also check **KMS key usage** permissions and matching CMK region/policy.

## 9. Choosing the right OSS endpoint, region, and domain

### 9.1. Same-region services should consider VPC/internal endpoints

If the Java service on ECS/ACK is in the same region as the OSS bucket, use the **internal** endpoint when supported to avoid unnecessary Internet egress. Still verify **network/VPC reachability**, internal policies, DNS, SDK region, and bucket endpoint. Having "internal" in the hostname does not magically route traffic across another VPC.

```text
Region example: cn-hangzhou
Bucket: commerce-lab
Java service: ECS/ACK in same region
Endpoint for SDK: documented region-specific OSS internal hostname
TLS: enabled; certificate hostname must match
Object key: private/uploads/<server-generated-UUID>/video.mp4
```

Never drop down to plaintext HTTP for sensitive files just because traffic stays inside a VPC. Verify both **OSS bucket encryption** and **in-transit TLS**.

### 9.2. Custom domain rule for OSS buckets in Chinese mainland

OSS documentation dated **2026-10-12** notes a policy effective **2025-03-20**: **new OSS users** accessing data APIs for buckets in **Chinese mainland regions** must use a **custom domain (CNAME)** for affected operations; default public endpoints may be restricted. This **does not apply mechanically to every region/bucket/internal endpoint**. Check official announcements for your account type, region, API, TLS certificate binding, and OSS domain before using `cn-hangzhou` sample configs.

### 9.3. Checking browser CORS and DNS

Direct browser uploads require an **OSS CORS rule** for allowed origins, HTTP methods `PUT/POST` per your flow, and exposed response headers such as `ETag`. CORS does not replace STS authorization; non-browser clients can still send HTTP requests if policies are too broad. With presigned URLs, the signed Host/headers/query must match the actual request; proxy rewrites can break signatures.

## 10. OSS Java SDK V2: multipart pattern for **files of known size**

### 10.1. Reading a file without loading it all into heap

The SDK V2 pattern from OSS docs uses:

- `OSSClient.newBuilder()` with a dynamic credentials provider.
- `InitiateMultipartUploadRequest.newBuilder()` to obtain an `UploadId`.
- For each part, open a `FileInputStream`, seek to the offset, and wrap in `BoundedInputStream` capped at the part length.
- `UploadPartRequest.newBuilder().body(BinaryData.fromStream(...))`, saving each server ETag into a `Part`.
- Sort by ascending `PartNumber` and call `CompleteMultipartUploadRequest`.

With Java 17, use `skipNBytes(offset)` to avoid partial skips from `InputStream.skip(offset)`. Because opening a new file descriptor per part is clear and functional yet **not optimal for I/O**, use seekable channels/`UploadManager` and benchmark if high throughput is needed.

### 10.2. Java V2 sample (seekable file source)

```java
import com.aliyun.sdk.service.oss2.OSSClient;
import com.aliyun.sdk.service.oss2.io.BoundedInputStream;
import com.aliyun.sdk.service.oss2.models.*;
import com.aliyun.sdk.service.oss2.transport.BinaryData;
import java.io.FileInputStream;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public final class FileMultipartUploaderV2 {
    private static final long PART_SIZE = 16L * 1024 * 1024;
    private static final int MAX_PARTS = 10_000;

    // client is injected and configured with a dynamic CredentialsProvider.
    public static String upload(OSSClient client, String bucket, String key,
                                Path file) throws Exception {
        long fileSize = Files.size(file);
        if (fileSize <= 0) {
            throw new IllegalArgumentException("Use PutObject for empty file");
        }
        long partCount = (fileSize + PART_SIZE - 1) / PART_SIZE;
        if (partCount > MAX_PARTS) {
            throw new IllegalArgumentException("Increase part size for this file");
        }

        var started = client.initiateMultipartUpload(
            InitiateMultipartUploadRequest.newBuilder()
                .bucket(bucket).key(key).build());
        String uploadId = started.initiateMultipartUpload().uploadId();
        List<Part> parts = new ArrayList<>();

        // Do not auto-abort if Complete times out: state must be reconciled.
        for (int n = 1; n <= partCount; n++) {
            long offset = (n - 1L) * PART_SIZE;
            long length = Math.min(PART_SIZE, fileSize - offset);
            try (InputStream stream = new FileInputStream(file.toFile())) {
                stream.skipNBytes(offset);
                BoundedInputStream partStream = new BoundedInputStream(
                    stream, length);

                var uploaded = client.uploadPart(
                    UploadPartRequest.newBuilder()
                        .bucket(bucket)
                        .key(key)
                        .uploadId(uploadId)
                        .partNumber((long) n)
                        .body(BinaryData.fromStream(partStream))
                        .build());

                parts.add(Part.newBuilder()
                    .partNumber((long) n)
                    .eTag(uploaded.eTag())
                    .build());
            }
        }

        parts.sort(Comparator.comparing(Part::partNumber));
        var request = CompleteMultipartUploadRequest.newBuilder()
            .bucket(bucket).key(key).uploadId(uploadId)
            .completeMultipartUpload(
                CompleteMultipartUpload.newBuilder()
                    .parts(parts).build())
            .build();
        var completed = client.completeMultipartUpload(request);
        return completed.completeMultipartUpload().eTag();
    }
}
```

**Sample limitations:** this code demonstrates documented V2 APIs; it **lacks** durable checkpoints, retry/backoff, timeouts, checksum/object verification, concurrency, structured logs, metadata, max object size validation, and abort cleanup. `PART_SIZE=16 MiB` is a lab choice capping files at `16 MiB × 10,000 ≈ 156.25 GiB`; larger files require larger parts. For real production multipart uploads, use a high-level uploader or a complete state machine.

### 10.3. Instantiate the client once with a verified provider

```java
import com.aliyun.sdk.service.oss2.OSSClient;

// provider is built from Credentials Java ECS role / RRSA (section 8).
try (OSSClient oss = OSSClient.newBuilder()
        .credentialsProvider(provider)
        .region("cn-hangzhou")
        .endpoint("<APPROVED_OSS_ENDPOINT>")
        .build()) {
    String etag = FileMultipartUploaderV2.upload(
        oss, "commerce-lab", "private/uploads/demo.bin",
        java.nio.file.Path.of("/data/lab/demo.bin"));
}
```

In Spring Boot, replace per-request `try-with-resources` with a **singleton bean and shutdown lifecycle**. Only use endpoints permitted by operations/region; `<APPROVED_OSS_ENDPOINT>` must be replaced with a real host from OSS docs.

### 10.4. Why not reuse Java V1 code for SDK V2?

OSS Java SDK V1 `UploadPartRequest` uses `setPartSize` and `setInputStream`; V2 uses `BinaryData.fromStream`/`BoundedInputStream`. Code structured around **`InputStream` semantics** can adapt to both, but constructors, methods, and builders are **not interchangeable**. Verify the 2026 artifact version before copying snippets.

## 11. Uploading an `InputStream` of unknown length

### 11.1. The network stream problem

Spring Boot receives chunked HTTP `application/octet-stream` without a `Content-Length`. For files over 5 GB, a single `PutObject` cannot be used. Safe approach:

1. Read **one full part** (e.g., 8 MiB) into a bounded buffer.
2. Call `UploadPart` with `partSize=actualBytesRead`.
3. Reuse the buffer for the next part only after the current part succeeds.
4. Save the ETag and part number while enforcing a **total byte limit**.
5. At EOF, call `Complete`; if the stream is empty, handle separately with `PutObject` or reject as invalid input.

**Key insight:** For non-seekable streams, if uploading the read chunk fails, you must **retain that exact chunk's bytes to retry**. Once the buffer is overwritten or discarded, those bytes cannot be re-read from the network.

### 11.2. Bounding memory by part size

Assume part buffer = 8 MiB and 40 concurrent upload requests:

```text
Application part buffers:
  8 MiB × 40 = 320 MiB

Additional memory:
  HTTP server buffers,
  SDK transport buffers,
  TLS/native/direct buffers,
  thread stacks and application heap,
  DB/queue caches.
```

Never set Kubernetes memory limits to exactly 320 MiB; measure **heap + RSS + direct memory**. With 100 concurrent streams at 64 MiB part buffers, byte arrays alone require ~6.25 GiB, risking OOM. Always use a **semaphore/queue** to cap active proxy uploads.

### 11.3. `InputStream.read` does not guarantee filling the buffer

A single `InputStream.read(buffer)` call can return fewer bytes than requested even before EOF. In Java 17, `input.readNBytes(buffer, 0, buffer.length)` reads until the requested count or EOF, making it suitable for filling full parts (except the final one). **Never** use `available()` as file size or EOF prediction; it only estimates bytes readable without blocking per the implementation.

### 11.4. Chunked transfer encoding vs part boundaries

HTTP chunk sizes do **not** need to match OSS part sizes. The Java reader aggregates data into 8 MiB parts while TCP/HTTP carries much smaller packets/chunks. Never use the byte count of a single TCP read as `UploadPartRequest.partSize`.

## 12. OSS Java SDK V1: multipart upload from an `InputStream`

This illustrates **sequential streaming** with Java SDK V1, specifically `OSS.uploadPart`, `UploadPartRequest.setPartSize`, and `ByteArrayInputStream`. With a one-way source, this example does **not** survive process restarts; resuming after a crash requires a durable source or direct part-by-part upload from the client.

### 12.1. Complete uploader class

```java
package example.commerce.oss;

import com.aliyun.oss.OSS;
import com.aliyun.oss.model.AbortMultipartUploadRequest;
import com.aliyun.oss.model.CompleteMultipartUploadRequest;
import com.aliyun.oss.model.InitiateMultipartUploadRequest;
import com.aliyun.oss.model.PartETag;
import com.aliyun.oss.model.UploadPartRequest;
import com.aliyun.oss.model.UploadPartResult;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public final class StreamMultipartUploaderV1 {
    private static final int PART_SIZE = 8 * 1024 * 1024;
    private static final int MAX_PARTS = 10_000;
    private final OSS oss;  // Singleton OSS SDK V1 client

    public StreamMultipartUploaderV1(OSS oss) {
        this.oss = oss;
    }

    // maxBytes is determined by backend based on user/file-type quota.
    public void upload(InputStream source, String bucket, String key,
                       long maxBytes) throws Exception {
        if (maxBytes <= 0) throw new IllegalArgumentException("maxBytes");

        var init = oss.initiateMultipartUpload(
                new InitiateMultipartUploadRequest(bucket, key));
        String uploadId = init.getUploadId();
        List<PartETag> tags = new ArrayList<>();
        byte[] buffer = new byte[PART_SIZE];
        long total = 0;
        boolean completionStarted = false;

        try {
            int len;
            int partNumber = 1;
            while ((len = source.readNBytes(
                    buffer, 0, buffer.length)) > 0) {
                if (partNumber > MAX_PARTS ||
                    total > maxBytes - len) {
                    throw new IOException("Upload exceeds permitted size");
                }

                UploadPartRequest part = new UploadPartRequest();
                part.setBucketName(bucket);
                part.setKey(key);
                part.setUploadId(uploadId);
                part.setPartNumber(partNumber);
                part.setPartSize(len);
                part.setInputStream(
                    new ByteArrayInputStream(buffer, 0, len));

                // Synchronous call; buffer is not reused yet.
                UploadPartResult result = oss.uploadPart(part);
                tags.add(result.getPartETag());
                total += len;
                partNumber++;
            }

            if (tags.isEmpty()) {
                throw new IOException(
                    "Empty input: choose PutObject for zero-length object");
            }

            tags.sort(Comparator.comparingInt(PartETag::getPartNumber));
            completionStarted = true;
            oss.completeMultipartUpload(
                new CompleteMultipartUploadRequest(
                    bucket, key, uploadId, tags));

        } catch (Exception cause) {
            if (!completionStarted) {
                // Only auto-abort before entering Complete state.
                // Systems with resumable checkpoints must use another policy.
                try {
                    oss.abortMultipartUpload(
                        new AbortMultipartUploadRequest(
                            bucket, key, uploadId));
                } catch (Exception abortFailure) {
                    cause.addSuppressed(abortFailure);
                }
            }
            // Once completionStarted, state may be UNKNOWN;
            // production must reconcile via HeadObject/ListParts.
            throw cause;
        }
    }
}
```

### 12.2. Key details in this example

- **`byte[8 MiB]`** is fixed memory per **single upload**, independent of total file size.
- `readNBytes` requires Java 11+; the example targets Java 17/Spring Boot 3.
- `ByteArrayInputStream` wraps exactly `len` bytes; the last part may be under 100 KB, while earlier parts are typically a full 8 MiB.
- `setPartSize(len)` uses **actual bytes read**, not always 8 MiB.
- `UploadPart` runs synchronously before reading the next chunk, so the buffer is never overwritten while the SDK uploads.
- **No built-in reliable part retry**: if `UploadPart` fails mid-stream, the code aborts; to retry, keep the buffer and re-send the same `PartNumber`/bytes with bounded attempts.
- Because `Complete` may still be processed after a connection drop, the example **does not abort** in the unknown branch. A complete system must persist `uploadId+tags` and run a reconciliation worker.
- Production Java services still need **cancel/timeout handling, socket/read deadlines, monitoring, and concurrency limits**; this class alone does not satisfy production SLAs.
- To support **empty objects**, detect empty input upfront and use `PutObject` rather than initiating a 0-part multipart task.

### 12.3. Retrying a part must recreate the `InputStream` from the same bytes

Conceptually correct approach:

```java
// Pseudocode: retry up to 3 times with backoff + jitter, never while(true).
for (int attempt = 1; attempt <= 3; attempt++) {
    try {
        // Create a NEW stream from the original buffer on every attempt.
        part.setInputStream(new ByteArrayInputStream(buffer, 0, len));
        UploadPartResult r = oss.uploadPart(part);
        return r.getPartETag();
    } catch (TransientNetworkException e) {
        if (attempt == 3) throw e;
        sleepWithExponentialBackoffAndJitter(attempt);
    }
}
```

This is **pseudocode only** (`TransientNetworkException` and `sleepWithExponentialBackoffAndJitter` are not OSS SDK APIs). Classify real errors: **network timeouts/throttling** may be retried, whereas **`AccessDenied`, `InvalidArgument`, entity too large, or invalid signature** must fix the root cause instead of repeating.

## 13. Spring Boot: receiving a raw request body and forwarding to OSS

### 13.1. Controller with `HttpServletRequest.getInputStream()`

```java
package example.commerce.oss;

import jakarta.servlet.http.HttpServletRequest;
import java.io.InputStream;
import java.security.Principal;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class UploadStreamController {
    private final StreamMultipartUploaderV1 uploader;
    private final UploadSessionService sessions; // Implement in application

    public UploadStreamController(
            StreamMultipartUploaderV1 uploader,
            UploadSessionService sessions) {
        this.uploader = uploader;
        this.sessions = sessions;
    }

    @PostMapping(value = "/api/uploads/proxy",
                 consumes = MediaType.APPLICATION_OCTET_STREAM_VALUE)
    public ResponseEntity<String> upload(
            HttpServletRequest request,
            Principal principal) throws Exception {

        // Authenticate + authorize user first; server chooses bucket/key.
        var s = sessions.createAuthorizedSession(
                principal, request.getContentLengthLong());
        try (InputStream in = request.getInputStream()) {
            uploader.upload(in, s.bucket(), s.key(), s.maxBytes());
        }
        sessions.markCompletedAfterObjectVerification(s.id());
        return ResponseEntity.ok(s.id());
    }
}
```

`UploadSessionService` and the session record are **application placeholders**, not Spring Boot/OSS SDK classes. In a real application, implement **authorization, anti-duplicate sessions, quota checks, `HeadObject` validation, async errors, and database transaction/state updates**. Never allow clients to supply `bucket`/`key` directly without ownership verification.

### 13.2. Why not use `MultipartFile.getBytes()`?

`MultipartFile.getBytes()` allocates a byte array for the **entire file**, ballooning heap usage with file size. The Spring Servlet multipart resolver may **spool to disk**, so not every `MultipartFile` sits in RAM by default; however, calling `getBytes()` in code still allocates a massive array.

If using `MultipartFile.getInputStream()`, remember that **the multipart parser may already have read/spooled the request before the controller executes**. When raw streaming and zero staging are required, `HttpServletRequest.getInputStream()` + `application/octet-stream` is cleaner, though still subject to ingress proxy/framework buffering.

### 13.3. Upload limits must be enforced at multiple layers

| Layer | Constraint |
|---|---|
| Edge/API Gateway/WAF | Max request body/timeouts; may be unsuitable for multi-GiB files |
| Nginx/Ingress/ALB | `client_max_body_size`, request buffering, idle timeouts |
| Spring Servlet | Thread concurrency, `max-request-size` for multipart forms |
| Java application | **Max actual bytes**, type/signature validation, quota/account |
| OSS SDK | Part size, 10k parts, retries/timeouts |
| OSS bucket | Max object size, policy, encryption, lifecycle |

`spring.servlet.multipart.max-file-size` and `max-request-size` apply mainly to **`multipart/form-data`** and **do not limit raw `application/octet-stream`**. For raw request streams, enforce max bytes inside the uploader and inspect gateway limits.

### 13.4. Do not block request threads indefinitely

A 20-minute request pins a Servlet thread, socket, and ingress connection. With 200 concurrent uploads, the backend quickly exhausts request threads/connection pools. Use **semaphores, bounded queues, per-user quotas, cancellation**, or better yet, **direct browser-to-OSS** via an upload session API.

### 13.5. Handling client disconnects

If the client closes the connection mid-stream, `readNBytes` can throw `IOException`; the uploader should abort if not yet Complete, or keep state as **RETRYABLE** when a durable checkpoint exists. Never conclude "upload finished" just because OSS received 90% of the parts.

## 14. Direct browser/mobile multipart with a Java control API

### 14.1. Standard workflow

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant A as Spring Boot Auth API
    participant R as RDS UploadSession
    participant O as OSS
    B->>A: POST /uploads/initiate (name, size, type)
    A->>A: Authenticate, quota/extension, choose key
    A->>O: InitiateMultipartUpload
    O-->>A: UploadId
    A->>R: Save owner, key, UploadId, expectedSize
    A-->>B: Upload session + scoped STS/part URLs
    loop each part
      B->>O: UploadPart over HTTPS
      O-->>B: ETag + request ID
    end
    B->>A: POST /uploads/complete (part receipts)
    A->>A: Verify owner, size/part count, session state
    A->>O: CompleteMultipartUpload
    O-->>A: Complete result
    A->>O: HeadObject and metadata verification
    A->>R: Mark uploaded, transition to scan
    A-->>B: Accepted/Processing or Completed
```

**Never blindly trust the client-reported part list.** The backend should verify ownership/`uploadId`, session state, part count/ETags (possibly via `ListParts`), expected size, checksum, and business policy before calling Complete. If CORS fails to expose `ETag`, the browser cannot read ETags to send back.

### 14.2. Short-lived STS vs presigned part URLs

| Criterion | Scoped STS | Presigned UploadPart URL |
|---|---|---|
| Client integration | Uses Browser.js OSS SDK/multipart | Orchestrates signed `UploadPart` URLs directly |
| Permission | RAM role/prefix + session policy | Only the specific signed request/part |
| Credential on client | Temporary AK ID/secret/token | Signed URL, also a bearer capability |
| Expiry | STS role session expiry | Signature TTL |
| Resume after expiry | Request fresh STS | Request fresh signed URLs for missing parts |
| Leak scope | Scoped to role/session | Scoped to signed method/key/uploadId/partNumber/headers |
| Complexity | CORS, SDK config, auth | Sign every part, request matching, server-side Complete |

**Do not issue a single presigned `PutObject` URL for a file over 5 GB** expecting OSS to split parts automatically. When using presigned URLs for large files, sign **individual `UploadPart` operations** bound to the exact `uploadId` and `partNumber`; the Java backend still handles finalize/abort.

### 14.3. CORS is not authorization

CORS controls which browsers can read responses. OSS permissions are enforced by **STS session policies, bucket policies, signed URLs**, and RAM. Never set `Allow-Origin: *` with credentials without a security justification; whitelist origins, methods, headers, and **`ExposeHeaders: ETag, x-oss-request-id`** as needed.

### 14.4. Session state in RDS

```sql
-- PSEUDOSCHEMA; adjust data types/indexes for RDS MySQL.
CREATE TABLE upload_session (
  id VARCHAR(64) PRIMARY KEY,
  user_id VARCHAR(64) NOT NULL,
  bucket VARCHAR(255) NOT NULL,
  object_key VARCHAR(1024) NOT NULL,
  upload_id VARCHAR(255) NOT NULL,
  expected_size BIGINT NOT NULL,
  part_size BIGINT NOT NULL,
  status VARCHAR(24) NOT NULL,
  created_at TIMESTAMP NOT NULL,
  expires_at TIMESTAMP NOT NULL,
  UNIQUE KEY uq_bucket_key_upload_id (bucket, object_key, upload_id)
);
```

Never store **STS secrets/tokens** in the upload session table. Add indexes on status/expiry/owner and version/optimistic locking to prevent races between `complete` and `abort`. Multipart sessions can end up in **COMPLETING/UNKNOWN**, requiring a backend reconciliation worker and idempotent state transitions.

### 14.5. Client progress ≠ server completion

100% bytes sent only means the client transmitted all parts. It does not prove `Complete` succeeded, the object was scanned, DB metadata was saved, or the object is published. The UI should distinguish:

```text
PREPARING -> UPLOADING -> VERIFYING -> PROCESSING -> READY
                                \-> FAILED / CANCELED
```

Users should only see files in download lists once they reach `READY` if business rules require scanning/classification.

## 15. Resumable upload: when the file is already on disk

### 15.1. Why local files resume more easily than network streams

A file on disk has **size, offsets, and modification time**, and can be reopened via `FileInputStream`/`FileChannel`. When a part fails, the SDK simply re-reads that byte range. An HTTP `InputStream` cannot rewind after a reconnect unless the client supports range/session protocols, so a process crash can lose the whole stream.

Resumable upload must maintain at least:

```text
bucket + key + uploadId
source file identity (path/size/mtime/checksum)
partSize + completed PartNumber/ETag list
checkpoint version/integrity + owner
credential source (not embedded token)
upload status and cleanup TTL
```

Checkpoints can reside in a **local file** (SDK-supported) or **RDS upload session** (multi-node designs), with restricted read/write permissions and consistency checks.

### 15.2. OSS Java SDK V1 `UploadFileRequest` with checkpointing

```java
import com.aliyun.oss.OSS;
import com.aliyun.oss.model.UploadFileRequest;

public final class ResumableFileUploadV1 {
    public static void upload(OSS oss, String bucket, String key,
                              String localPath, String checkpointPath)
                              throws Exception {
        UploadFileRequest r = new UploadFileRequest(bucket, key);
        r.setUploadFile(localPath);
        r.setPartSize(16 * 1024 * 1024L); // 16 MiB
        r.setTaskNum(4);                  // 4 concurrent part workers
        r.setEnableCheckpoint(true);
        r.setCheckpointFile(checkpointPath);
        oss.uploadFile(r);
    }
}
```

**This is the exact API for Java SDK V1**, per [Resumable upload Java V1](https://www.alibabacloud.com/help/en/oss/developer-reference/resumable-upload-10). The `OSS` client must use a RAM role/STS credential provider, region, and Signature V4. `checkpointPath` must live in a writable persistent directory; if a container is replaced while the checkpoint sits on an ephemeral layer, resume across Pod restarts will fail.

### 15.3. Checkpoints are not an absolute source of truth

OSS docs note that the checkpoint file stores a checksum of checkpoint data and must not be hand-edited; if the checkpoint corrupts or the local file changes, re-upload may be required. In multi-node setups, reconcile against OSS `ListParts`; never treat a single Pod's checkpoint file as the entire server history.

### 15.4. Choosing checkpoint storage

| Architecture | Where to store checkpoints | Warning |
|---|---|---|
| Batch app on ECS | Local persistent disk/data volume | Disk could be replaced/unmounted |
| ACK StatefulSet/job on PV | Provisioned PersistentVolume | PV scheduling/availability |
| ACK stateless Deployments | RDS metadata + OSS `ListParts` | Requires application-level resume logic |
| Browser direct multipart | Browser IndexedDB/local state + RDS upload session | Browser storage can be cleared; server needs ownership |
| Upstream stream | Offset/range-capable upstream **or** durable staging | Cannot resume if input bytes cannot be replayed |

### 15.5. Multipart upload and "resume" have different commitments

An interrupted multipart upload leaves an `UploadId` in OSS, yet the Java process may have lost the source data or recorded ETags. To recover:

1. Look up the session by owner and `UploadId`.
2. Fetch existing parts/ETags via `ListParts`.
3. Verify the source file matches the old **size/checksum/mtime**.
4. Upload missing/failed parts using the **exact bytes for each `partNumber`**.
5. Sort ETags, `Complete`, and verify the object.

If the source changed, **Abort the old task + Initiate a new task** rather than stitching bytes from two file versions.

## 16. Designing checkpoints and resume in RDS

### 16.1. Minimal data for resuming

```sql
-- PSEUDOSCHEMA for a Java UploadSession Coordinator.
CREATE TABLE upload_part_receipt (
  session_id VARCHAR(64) NOT NULL,
  part_number INT NOT NULL,
  etag VARCHAR(255) NOT NULL,
  bytes BIGINT NOT NULL,
  verified_at TIMESTAMP NOT NULL,
  PRIMARY KEY (session_id, part_number)
);
```

Never store **file bytes** in this table; part bytes reside in OSS. When retrying a part number, upsert the receipt **only after the server returns success** or after `ListParts` verification. A primary/unique key on `(session_id, part_number)` stops two workers from recording conflicting ETags.

### 16.2. State machine to prevent concurrent Complete calls

```text
INITIATED
   -> UPLOADING
   -> READY_TO_COMPLETE
   -> COMPLETING
   -> COMPLETED
   -> SCANNING
   -> READY

Error states:
   INITIATED/UPLOADING -> CANCELED / EXPIRED
   COMPLETING -> UNKNOWN -> COMPLETED or RETRYABLE
```

Enforce **optimistic concurrency/row version** or CAS transactions:

```sql
-- Example ensuring only the winning worker transitions to COMPLETING.
UPDATE upload_session
SET status = 'COMPLETING'
WHERE id = :id
  AND user_id = :owner
  AND status = 'READY_TO_COMPLETE';
-- Proceed to Complete ONLY if affected_rows = 1.
```

Never let user A finalize user B's upload session; never treat a guessable session ID as authorization.

### 16.3. Reconciling after a crash/Complete timeout

The reconciliation worker:

1. Queries `COMPLETING/UNKNOWN` sessions past normal processing duration.
2. Calls `HeadObject` for **bucket/key**; verifies size, checksum/metadata/version ID if present.
3. If the object matches the session → marks `COMPLETED` and emits the event once at the app layer via outbox/idempotency.
4. If the object is absent, calls `ListParts` for `UploadId` to check if the task is still open and avoid blind re-completion.
5. If aborted/expired (`NoSuchUpload`) → marks `FAILED` and prompts retry/new session.
6. If still ambiguous → keeps `UNKNOWN` with bounded retries/alerts, **never deleting another object at that key**.

Do not rely on non-unique object keys alone; with versioning enabled, inspect **version ID**, upload metadata, and session identity.

## 17. Parallel upload: boosting throughput without losing balance

### 17.1. Parallelism only fits sources whose parts can be read independently

```mermaid
flowchart LR
    FILE["Seekable file/RandomAccessFile"]
    P1["Part 1"]
    P2["Part 2"]
    P3["Part 3"]
    P4["Part 4"]
    OSS["OSS UploadId"]
    FILE --> P1 --> OSS
    FILE --> P2 --> OSS
    FILE --> P3 --> OSS
    FILE --> P4 --> OSS
```

Seekable files let each worker independently read a byte range. For a one-way network `InputStream`, sending in parallel requires **prefetching multiple parts** into worker buffers, increasing memory footprint. If CPU/RAM is tight, **sequential streaming** or direct client-to-OSS is more stable.

### 17.2. Memory scales with concurrency

```text
Workers per upload:        4
Part buffer size:          32 MiB
Concurrent uploads:        12

Worst-case buffered parts:
  4 × 32 MiB × 12 = 1,536 MiB = 1.5 GiB

Plus JVM heap/HTTP/TLS/native/other workload.
```

That figure is a **simple upper bound** for buffers, excluding SDK/HTTP stack allocations. Memory spikes happen if the scheduler admits unbounded uploads; production requires semaphores, bounded executors, and queue/part budgets.

### 17.3. Choosing part size and `taskNum`

| Workload | Experimental part size | Experimental workers | Notes |
|---|---:|---:|---|
| 100 MiB – 1 GiB | 8–16 MiB | 1–4 | Multipart overhead can matter near the lower bound |
| 1–50 GiB | 16–64 MiB | 4–8 | Measure bandwidth and OSS 5xx/throttling |
| 50 GiB – 1 TiB | 64–256 MiB | 4–16 | Ensure part count ≤10k |
| Unknown-size `InputStream` | 8–32 MiB | 1 if un-staged | Predictable memory, non-seekable |

These are **benchmark starting points**, not official limits or defaults. Do not set `taskNum=100` just for speed: it can exhaust ephemeral ports, HTTP connections, bandwidth, OSS request quotas, and the upstream source.

### 17.4. Throughput and backpressure

```text
Upload throughput ≈ min(
  source read bandwidth,
  network uplink bandwidth,
  OSS ingress throughput,
  CPU/TLS throughput,
  client connection concurrency capacity
)
```

If an upstream client sends faster than OSS accepts, you must **wait/buffer within bounds** instead of letting an unbounded queue hold the whole upload in heap. Reactive pipelines like WebFlux help with backpressure, provided `DataBuffer`s are assembled into **bounded replayable chunks** and released properly; do not assume WebFlux makes blocking OSS SDK calls non-blocking.

### 17.5. Java `ExecutorService` is not the whole solution

When parallelizing manually:

- Use a **bounded** pool, never an unbounded `newCachedThreadPool`.
- Give each worker its own independent stream/file offset; never share one `FileInputStream` with racing `skip` calls.
- Record `partNumber + server ETag` on success, then sort at Complete.
- When one part fails, cancel/await tasks before Abort; never Complete with missing parts.
- Propagate cancellations, deadlines, and retry budgets.

**For local files, prefer the SDK's resumable `UploadFileRequest`** unless custom per-part orchestration is required; the SDK handles checkpoints and parallelism with fewer custom-code bugs.

## 18. Integrity verification: ETag, Content-MD5, and CRC64

### 18.1. Never use the final multipart ETag as whole-file SHA/MD5

OSS Data Verification docs state:

| Value | Meaning | Use as whole-file digest? |
|---|---|---|
| `UploadPart` response ETag | ETag of a single part received by OSS | Used to Complete that part |
| `CompleteMultipartUpload` final ETag | Multipart-algorithm object identifier | **Never treat as whole-object MD5** |
| `Content-MD5` on `UploadPart` | Client-sent Base64 MD5 verified by OSS per part | Verifies bytes of each part |
| `x-oss-hash-crc64ecma` | OSS CRC64-ECMA of object/part | Can compare against local CRC64 using the exact algorithm |
| Application SHA-256 | Content hash computed by the app | Good for integrity/business verification when stored/compared |

Even if an ETag looks like a 32-character hex string, **do not assume** it is the whole-file MD5 of a multipart upload. In `CompleteMultipartUpload`, `Content-MD5` (if sent) checks the parts-list request body, **not** the assembled file hash.

### 18.2. Per-part MD5

In Java SDK V1, [MD5 verification Java multipart](https://www.alibabacloud.com/help/en/oss/how-to-implement-md5-verification-during-multipart-upload-in-oss) uses `UploadPartRequest.setMd5Digest(...)`. Steps:

1. Hold the exact bytes of the part.
2. Compute MD5 and Base64-encode per API spec.
3. Set `setMd5Digest` on the request (or the `Content-MD5` header).
4. OSS verifies the hash and returns `InvalidDigest` on mismatch.
5. Never log plaintext or binary chunk contents on checksum failure.

MD5 here serves as an **integrity checksum**, not modern cryptographic defense against adversarial collisions. To protect against intentional tampering, use **SHA-256/signed manifests** or an appropriate signature mechanism.

### 18.3. CRC64 on multipart uploads

OSS uses **CRC-64 ECMA-182** and can return `x-oss-hash-crc64ecma`. If every part carries CRC64, Complete can return the whole-object CRC64. With the SDK, verify CRC64 options and error handling, and match against local CRC64 using the exact same algorithm. Never combine part CRCs with naive addition or XOR.

### 18.4. Verifying size and hash after Complete

```text
Expected:
  sourceBytes = 6,442,450,944
  application SHA-256 = <verified-lab-digest>

After Complete:
  HeadObject Content-Length = sourceBytes
  OSS CRC64 = matched if available
  Recorded SHA-256 = matched by application-controlled check
```

For streams of unknown size, compute SHA-256 **incrementally** on the first read. However, to verify **server-side object bytes** against SHA-256, check OSS object metadata/app checksum contracts or read back from OSS; **storing only a local SHA-256** does not prove the remote object matches without server integrity verification or readback.

### 18.5. Incremental SHA-256 example (Java)

```java
import java.security.MessageDigest;

MessageDigest sha256 = MessageDigest.getInstance("SHA-256");

// Inside the read loop per part, right after reading len bytes:
sha256.update(buffer, 0, len);

// After upload/verification completes (never print sensitive data):
byte[] digest = sha256.digest();
String digestHex = java.util.HexFormat.of().formatHex(digest);
```

This is a **fragment** to integrate into an uploader, not a standalone project. Ensure each source chunk updates the digest **exactly once** (not on part retries), and never publish the digest until Complete is confirmed.

## 19. Metadata, `Content-Type`, SSE-KMS, and data classification

### 19.1. Metadata should be declared at Initiate

Java V1 example:

```java
import com.aliyun.oss.model.*;

ObjectMetadata metadata = new ObjectMetadata();
metadata.setContentType("video/mp4");
metadata.setCacheControl("private, no-store");
metadata.setContentDisposition("attachment");

InitiateMultipartUploadRequest request =
    new InitiateMultipartUploadRequest(bucket, key);
request.setObjectMetadata(metadata);
var start = oss.initiateMultipartUpload(request);
```

**Never trust client-supplied `Content-Type` blindly**; verify magic bytes/file type, extension allowlists, and intended use. Set object metadata to match how clients should download/display it; for untrusted HTML/scripts, set `Content-Disposition: attachment` and serve from an isolated download domain to mitigate XSS.

### 19.2. Server-side encryption

| Method | Meaning | What to verify |
|---|---|---|
| SSE-OSS / SSE-AES256 | OSS encrypts server-side | Bucket policy/encryption defaults, headers |
| SSE-KMS | Uses a KMS-managed key | RAM KMS permissions, key availability, charges |
| Client-side encryption | Java encrypts before sending | Key custody, chunking, upload/download format |
| TLS | In-transit encryption client ↔ OSS | Cert verification, host/SNI |

Declaring encryption headers at `InitiateMultipartUpload` applies that configuration across uploaded parts and the assembled object. Do not pass a KMS key on one random `UploadPart` expecting the whole object to be encrypted properly. Check documentation/region/edition and KMS pricing per version.

### 19.3. ACLs and bucket policies

Prefer **Private** OSS buckets/objects and narrow RAM roles. For user-uploaded content, upload into a **private/quarantine prefix** first, then grant access after scanning via policy/app-level authorization. Never enable `public-read` on an entire bucket just to preview video in a browser. Explicit bucket-level `Deny` policies override identity `Allow` rules.

### 19.4. User-defined metadata is not a database schema

OSS metadata has key/size limits and is returned on HEAD/GET. Never put PII, signed tokens, antivirus scan secrets, or full business records in `x-oss-meta-*`. Keep ownership/quotas/status in RDS, storing only the metadata needed to verify content/version.

## 20. Overwrites, versioning, and key design

### 20.1. Default same-key uploads overwrite

OSS docs note that creating an object with an existing key can **overwrite** the object unless versioning or guardrails are enabled. With multipart, two concurrent sessions on the same key can finish in arbitrary order.

### 20.2. Avoid user-supplied keys directly

Never write:

```text
bucket = form.bucket
key = "../../other-user/private/data.zip"
```

OSS object keys are not Java filesystem paths, yet letting users pick keys freely can **overwrite another tenant's object** or bypass policies. Generate keys server-side:

```text
private/uploads/{tenant-id}/{server-generated-uuid}/{safe-filename}
```

Keep the owner/key mapping in RDS; never rely solely on sanitizing `../` and trusting the rest of the path.

### 20.3. `x-oss-forbid-overwrite` and versioning

- On buckets **without versioning**, `x-oss-forbid-overwrite: true` can reject overwrites per API support; include the header on `Initiate` and especially `CompleteMultipartUpload`.
- On buckets with **versioning enabled/suspended**, `CompleteMultipartUpload` docs note that forbid-overwrite **does not take effect** there; a new version may be created instead.
- Across concurrent writers/tenants, **unique server-generated keys** and application checks remain the primary collision defense.
- Safety headers can reduce QPS, especially above 1,000 QPS; consult OSS docs and load-test.

### 20.4. Atomic visibility

During multipart upload, the object is not exposed as a **complete object** until Complete. However, **atomic visibility in OSS does not equal an atomic database transaction** with RDS status/events. Maintain outbox/consistency state and emit "file ready" only after verification/scanning succeeds.

## 21. Spring Boot ↔ OSS connectivity: network and timeout budgets

### 21.1. Two timeout configurations

```text
Mode A: Java proxy
Browser -> API Gateway/Ingress -> Spring Boot -> OSS
  Four independently configured timeouts.

Mode B: Direct OSS
Browser -> OSS (parts)
Browser -> Spring Boot (short control calls)
  API endpoints do not hold multi-hour file connections.
```

If the Java proxy has a 60-second timeout while a 128 MiB `UploadPart` takes 90 seconds on a slow link, the upstream request dies mid-part. Match **part size to deadlines**, HTTP read/write timeouts, client retries, and overall upload lifetime policies.

### 21.2. Timeouts in SDK V2

OSS Java SDK V2 supports builder settings like `connectTimeout(Duration)` and `readWriteTimeout(Duration)` per the Java SDK V2 docs. Do not copy generic 5s/20s defaults blindly across SDKs/versions. Each part upload has its own per-request timeout; the whole upload can run much longer, so the **overall deadline** must be enforced by the upload session/application policy.

### 21.3. SDK HTTP retries and non-replayable `InputStream`

Do not assume the SDK can automatically retry an `UploadPart` body once an `InputStream` has been consumed. For file paths/seekable sources, the SDK can reopen streams; for raw network streams, retain the part buffer and construct a fresh `ByteArrayInputStream` per retry. Check SDK release behavior and retry only safe errors.

### 21.4. Client disconnects and cancellation

If a client cancels at 70%:

- The proxy path must stop uploading further parts.
- Cancel and close the request `InputStream`.
- If resume is unnecessary, call `AbortMultipartUpload` to reclaim storage.
- If keeping the session for resume, persist state/quota/TTL and run a cleanup worker.
- Never transition the user session to `READY` when ETags are missing or Complete never finished.

### 21.5. Proxies/Function Compute are not ideal for huge files

API Gateway, Function Compute, and Ingress impose specific **body size, execution timeout, and connection lifetime** limits depending on product/edition. Large files must be **split into parts** or uploaded directly to OSS. Never treat infinite timeouts and unbounded heap as a production solution.

## 22. Retries, idempotency, and post-timeout outcome verification

### 22.1. Classify errors before retrying

| Error | Safe to retry part? | Right action |
|---|---|---|
| Transient `ConnectTimeout`/`ReadTimeout` | **Yes** | Recreate exact byte range, bounded retry |
| Transient OSS `5xx` | **Yes** | Exponential backoff + jitter, max attempts |
| `SlowDown`/throttling | **Yes** | Reduce concurrency, rate-limit, backoff |
| `InvalidDigest` | **No blind retry** | Check bytes/MD5; fix stream/corruption |
| `InvalidPart`/`InvalidPartOrder` on Complete | **No blind retry** | `ListParts`, sort, check ETags/`PartNumber` |
| `NoSuchUpload` | **No** on old `UploadId` | Reconcile Completed/Aborted/Expired, then start fresh |
| `AccessDenied`/`SignatureDoesNotMatch` | **No** until fixed | Fix credentials, role, bucket, endpoint, V4 |
| `EntityTooLarge`/`InvalidArgument` | **No** until fixed | Adjust part size/count/file size |
| `FileAlreadyExists` | **No** overwrite | Check key/versioning/business conflict |
| Client disconnect | Flow-dependent | Abort or retain resumable checkpoint |
| Timeout on `Complete` | **Do not Abort rashly** | `HeadObject`/`ListParts`/metadata/version reconciliation |

### 22.2. Retry budget

Example policy:

```text
Per-part tries: <= 3
Connect timeout: bounded to network baseline
Read/write timeout: calibrated to part size and uplink
Backoff: exponential + jitter, capped
Overall upload session TTL: 24 hours (business policy example)
Max active uploads per user: 2 (business policy example)
```

These are **illustrative policies**, not OSS defaults. What matters is having **bounds** and giving users clear feedback instead of infinite Java controller retries. Under overload, **reduce concurrent parts** rather than just extending timeouts.

### 22.3. Complete timeout is an UNKNOWN state

```mermaid
flowchart TD
    C["CompleteMultipartUpload sent"]
    R{"Response received?"}
    OK["200 + object confirmed"]
    U["Network error / timeout"]
    HEAD{"HeadObject expected size/metadata?"}
    LP{"UploadId still has parts?"}
    D["Mark COMPLETED"]
    RETRY["Reconcile and retry Complete if safe"]
    ALERT["Keep UNKNOWN, alert and investigate"]
    C --> R
    R -- "Yes" --> OK --> D
    R -- "No" --> U --> HEAD
    HEAD -- "Match" --> D
    HEAD -- "No / inconclusive" --> LP
    LP -- "Yes" --> RETRY
    LP -- "No / ambiguous" --> ALERT
```

When **keys are reused**, matching `HeadObject` size alone is insufficient if file A and file B happen to be the same byte length. Store **session markers/custom metadata, version IDs, and checksums** to identify the exact session.

### 22.4. Re-uploading a `PartNumber` with different bytes is dangerous

If an uploader reads chunk 1, moves on to chunk 2, hits a network timeout on part 1, and retries `partNumber=1` using the buffer now holding chunk 2, OSS **overwrites part 1 with chunk 2**. Complete can technically succeed while producing a corrupted file. Keep **immutable part data** during retries; SDKs do this automatically for seekable files, while raw `InputStream` uploaders must guard against it explicitly.

## 23. Incomplete multipart uploads: cleanup and storage costs

### 23.1. Why incomplete uploads are dangerous

OSS retains uploaded parts for tasks that are neither `Complete` nor `Abort`; those parts **consume storage and can incur charges**. Users abandoning uploads at 80% or crashing apps without cleanup can accumulate massive orphaned part storage.

### 23.2. Three governance mechanisms

1. **Abort immediately** when the user cancels and the session does not need resume.
2. **Cleanup worker** scans expired RDS sessions, locks ownership/cancellation, and calls `Abort` for the `UploadId`.
3. **OSS Lifecycle rule** with **`AbortIncompleteMultipartUpload`** after N days as a safety net for tasks orphaned from the DB/worker.

Set the lifecycle period **no shorter than** the resume window promised to users. For example, if resume is allowed for 48 hours, configure lifecycle abort after **3–7 days** depending on operations; this is a recommendation, not an OSS default.

### 23.3. Lifecycle rule for incomplete uploads (configuration description)

```yaml
# Desired-state PSEUDO-YAML, not a directly importable API JSON.
bucket: commerce-lab
lifecycle:
  ruleId: cleanup-abandoned-parts
  filter:
    prefix: private/uploads/
  abortIncompleteMultipartUpload:
    daysAfterInitiation: 7
  enabled: true
```

In the OSS Console or SDK, select the **`AbortIncompleteMultipartUpload`** action using official syntax, verify the prefix/retention, and test with a sandbox upload session. Never configure a **`DeleteObject`** expiration rule expecting it to purge incomplete parts; they are separate actions.

### 23.4. Managing `uploadId`s of unknown owners

`ListMultipartUploads` can return many items paginated by `keyMarker`/`uploadIdMarker`. Cleanup must **filter by prefix and verify task age and owner** before calling Abort. Never blindly scan and abort every `UploadId` in a production bucket, as active legitimate uploads may be running.

### 23.5. When lifecycle aborts while a client is still uploading

A client holding an `UploadId` past the lifecycle window will receive `NoSuchUpload`. The app must recognize **session expired** and prompt for a new upload rather than returning generic 500s or retrying forever. Keep user-facing maximum resume windows consistent with lifecycle rules.

## 24. Observability: measuring client, Java, and OSS

### 24.1. Key signals

| Metric/SLI | Layer | Why |
|---|---|---|
| `upload_sessions_started_total` | Java/RDS | Upload request volume |
| `upload_sessions_completed_total` | Java/OSS | Completion rate |
| `upload_sessions_failed_total` | Java | Breakdown by error code |
| `upload_active_count` | Java/OSS | Load/quotas |
| `upload_bytes_received_total` | Java proxy | Ingress bandwidth |
| `upload_bytes_sent_to_oss_total` | SDK | Egress bandwidth |
| `upload_part_latency_ms` p50/p95/p99 | OSS SDK | Network/OSS performance |
| `upload_part_retry_total` | SDK/app | Unstable network/rate-limiting |
| `upload_complete_latency_ms` | OSS | Complete latency/unknown results |
| `upload_aborted_total` | OSS/worker | Abandoned tasks |
| `upload_incomplete_bytes` | OSS inventory | Storage waste |
| `upload_memory_rss_bytes` | ECS/ACK | OOM risk from buffers |
| `upload_active_stream_count` | Spring app | Saturation |
| `upload_checksum_mismatch_total` | App | Data integrity |
| `oss_request_403_5xx_count` | SDK | Permission vs transient failures |
| `credential_refresh_failure_total` | RAM/STS | Role/STS source issues |

These metric names are **custom designs**, not all built-in OSS/CloudMonitor metrics. Combine CloudMonitor/SLS/ARMS with application instrumentation using **low-cardinality labels**; never put `uploadId` or object keys into unbounded metric labels.

### 24.2. Correlation via request ID and upload session ID

```json
{
  "event": "oss.multipart.part_uploaded",
  "timestamp": "2026-11-29T09:00:00Z",
  "service": "java-upload-api",
  "session_id": "synthetic-session-123",
  "upload_id_hash": "masked-hash",
  "part_number": 7,
  "part_bytes": 16777216,
  "oss_request_id": "synthetic-request-id",
  "elapsed_ms": 945,
  "attempt": 1
}
```

Illustrative log; **never log raw HTTP `Authorization` headers, STS secrets, presigned URL query strings, raw bytes of private files, or PII**. Object keys can reveal usernames/tenant info, so mask/hash them in general logs.

### 24.3. Suggested alerts

| Alert | Example condition | Action |
|---|---|---|
| Complete failure spike | > 2% over 15 minutes | Check ETags, network, key conflicts |
| Incomplete storage surge | Sharp 1-day jump | Check cleanup/lifecycle inventory |
| Part retries rising | > 10% of parts retrying | Check bandwidth/timeouts/OSS throttling |
| OSS `403` spike | Right after RAM/bucket policy change | Check credentials/role/region |
| Repeated OOMKill on ACK | Active upload memory exceeds limit | Reduce concurrency/part size |
| High user cancel rate | User-facing bottleneck | Consider direct OSS/UX resume |
| Direct upload 5xx | Network/STS/CORS/TLS | Inspect browser logs + OSS RequestIds |

Thresholds are **suggested examples** to calibrate against real SLOs/traffic. Logging only client-side % progress misses stalled part uploads and stuck Complete calls.

## 25. Multipart costs and the impact of proxying through Java

### 25.1. Cost components to budget

| Item | Impact |
|---|---|
| OSS storage | Complete objects + uncleaned incomplete parts |
| OSS API requests | `Initiate`, `UploadPart`, `Complete`, `ListParts`, `Abort` per pricing model |
| Internet egress | Especially downloads/cross-region/public endpoints |
| Cross-region transfer | When client/Java/bucket span different regions |
| ECS/ACK compute | Threads, memory buffers, CPU/TLS when proxying |
| Gateway/ALB/NAT/CDT | Potential charges when relaying via public/managed components |
| KMS | Encryption/key operations when using SSE-KMS |
| SLS/ARMS | Access logs, tracing, retention/indexing |
| Lifecycle/versioning | Existing object versions and retention |

### 25.2. Sample OSS part request calculation

Assume **400 files/day**, averaging **4 GiB/file**, with **16 MiB** part size:

```text
Parts per file = 4 GiB / 16 MiB = 256
UploadPart per day = 400 × 256 = 102,400
Initiate per day = 400
Complete per day = 400

At least 103,200 relevant operations/day
before retries, ListParts, HeadObject, Abort.
```

**Do not compute exact prices** from request counts alone; billing also depends on storage class, region, API operation categories, discounts, and current pricing. Still, overly small parts multiply request counts, while overly large parts make retries expensive in time and bandwidth.

### 25.3. Proxy traffic doubles through Java

```text
Browser -> Java   4 GiB ingress
Java -> OSS       4 GiB egress from Java network

Java must handle two long-lived network directions.
Direct browser -> OSS removes Java data-plane hop.
```

"Doubling traffic through Java" refers to **bytes traversing Java's network stack**, not necessarily double Internet egress billing; Alibaba Cloud billing depends on topology/region/bandwidth/CDT and direction. Inspect actual **VPC internal endpoints**, CDN/Internet paths, NAT, load balancers, request processing, and logs.

### 25.4. Retry costs

If 10% of 100,000 daily `UploadPart` requests retry once, part requests increase by ~10,000. Beyond API request fees, this consumes CPU, connections, bandwidth, and extends session lifetimes. Diagnose error causes instead of simply raising `maxRetries` to 20.

### 25.5. Incomplete parts can cause surprise bills

For example, **1,000 abandoned uploads × 3 GiB received** equals roughly **3 TiB of incomplete parts** occupying billable storage until Abort or lifecycle expiration. Set alerts on incomplete multipart storage and enforce cleanup ownership.

## 26. Upload security across client, Java, and OSS

### 26.1. At least four trust boundaries in an upload flow

| Boundary | Risk | Defense |
|---|---|---|
| Client → `UploadSession` API | Spoofed identity, quota bypass | AuthN/AuthZ, per-user quotas, idempotency |
| Client → OSS direct parts | Credential leak, cross-tenant key | Scoped STS/presigned part URL, TTL, CORS |
| Java → OSS | Long-lived AK, SSRF endpoint override | RAM role/STS dynamic provider, fixed endpoint, TLS |
| OSS → Business readiness | Malware, invalid type, inconsistent metadata | Private quarantine, scan/verify before `READY` |

### 26.2. Never let clients dictate bucket, key, or sensitive metadata

Clients send only **filename, size, and MIME hint**; the backend decides **bucket/key/prefix, max size, encryption, tags, ACL, and retention** per tenant permissions. Validate JSON schemas, MIME sniffing/magic bytes, and extension allowlists; prevent paths like `../../tenant-b/file.zip` from touching other resources.

### 26.3. Presigned URLs are bearer capabilities

Anyone holding a signed URL can use it within its TTL for the signed method/headers/part number; never log it or leak it to third parties. Signature V4 binds method, path, query, and headers, so it breaks if the frontend alters `Content-Type` or a proxy rewrites the hostname. Never alter or append parameters to a signed URL in JavaScript after OSS signing.

### 26.4. Multipart + malware scanning

After finalizing the object:

1. Object sits under a private/quarantine key.
2. A worker is notified via OSS EventBridge/MNS or a queue/event pipeline (per integration) to scan/validate.
3. Run antivirus/media analysis/type/size/hash checks.
4. If clean → mark `READY`; if failed → quarantine/restrict/delete per policy.
5. Idempotent workers prevent duplicate scans/commits from corrupting RDS state.

Never grant `public-read` **before scanning** untrusted files. Issue signed download URLs only after authorizing the owner.

### 26.5. Never expose OSS diagnostic APIs to arbitrary users

Endpoints for `listParts`, `abort`, and `complete` must enforce upload session ownership and state checks. Allowing users to submit someone else's upload ID lets them disrupt in-progress uploads, finalize unverified objects prematurely, or manipulate another tenant's keys.

## 27. Deploying on ECS, ACK, and serverless environments

### 27.1. ECS services

Spring Boot uploaders should use an **ECS instance RAM role**, same-region OSS internal endpoint, JVM memory monitoring, and sufficient disk if using local resumable checkpoints. When an ECS host runs multiple workloads, avoid sharing overly broad roles.

### 27.2. ACK Deployments

- **RRSA ServiceAccount** scoped to OSS prefix/actions.
- `requests/limits` sized for `partSize × concurrency` plus transport overhead.
- Bounded executor/semaphore; monitor `OOMKilled` and GC pauses.
- Graceful termination: mark readiness false before draining in-flight uploads.
- If checkpoints must survive Pod rescheduling, store them in a PV or RDS rather than an ephemeral container layer.
- Never expose Pod debug endpoints carrying upload IDs/tokens publicly.

### 27.3. Function Compute or API Gateway

Managed gateways and serverless functions impose **maximum request body, execution timeout**, and concurrency limits depending on product/edition; use them to **issue STS/signed URLs and handle events**, not to relay tens of GiB in a single invocation. If a backend must stream, split into small parts or offload jobs to ECS/ACK with clear lifecycles.

### 27.4. Resource contention under concurrent uploads

For instance, an ACK Pod with 2 GiB heap must not accept 100 concurrent proxy uploads with 32 MiB buffers each. Design a budget:

```text
maxConcurrentProxyUploadsPerPod = 8
partBuffer = 16 MiB
bufferBudget ≈ 8 × 16 MiB = 128 MiB
remaining memory for JVM/HTTP/SDK/other work
```

This is an **experimental budget**; measure peak RSS/GC/direct memory and ingress timeouts. Under overload, return **429/503 with an appropriate `Retry-After` policy** instead of accepting everything and OOMKilling.

## 28. Lab A – Java streaming from Spring Boot to OSS via multipart

### 28.1. Goals

In a **sandbox environment**:

- A Java service receives a binary stream and uploads using **OSS Java SDK V1**.
- Never call `MultipartFile.getBytes()` or allocate a byte array sized to the whole file.
- Enforce total input byte limits per quota.
- Observe evidence of `UploadPart` and `CompleteMultipartUpload`.
- Verify completed uploads with `HeadObject` size and checksums.
- Ensure cancelled uploads do not leave sessions abandoned indefinitely.

### 28.2. Resource preparation

| Resource | Condition | Guardrail |
|---|---|---|
| Alibaba Cloud sandbox account | OSS and RAM enabled | Never use root AK |
| OSS bucket `commerce-lab` | Private, Standard storage class, supported region | Never set `public-read` |
| Test ECS/ACK or laptop | Java 17+, compatible Maven/Gradle | No production credentials |
| RAM role | `oss:PutObject` scoped to `private/uploads/*` | List/abort actions only for required ops |
| Java uploader | SDK V1 + dynamic provider, `partSize=8 MiB` | Never hardcode AccessKeys |
| RDS session metadata (optional) | User/UploadId/ETags/state | Never store secrets |
| Observability | Request IDs, part sizes/latencies, JVM RSS | Never log raw files/tokens |
| Cleanup | Abort + lifecycle | Never delete shared buckets |

### 28.3. Step 1 – Prepare bucket and role

1. Create a **Private** OSS bucket in a test region.
2. Create a RAM role with policy for `private/uploads/*` and attach to ECS or ACK RRSA ServiceAccount.
3. Enable TLS and configure the endpoint matching account/region/internal network.
4. Configure an **`AbortIncompleteMultipartUpload`** lifecycle rule matching the lab's allowed recovery retention.
5. Verify no static `OSS_ACCESS_KEY_SECRET` remains in Java source or images.

### 28.4. Step 2 – Test a file larger than the buffer

Generate a **synthetic file** in the lab, e.g. **70 MiB** of random bytes containing no PII. The goal is exceeding 8 MiB to produce 9 parts:

```text
File size = 70 MiB
partSize = 8 MiB
partCount = ceil(70 / 8) = 9
parts 1..8 = 8 MiB each
part 9 = 6 MiB
```

Verify:

- Each part has a unique part number 1–9.
- Server ETags are captured accurately.
- The last part is 6 MiB, not padded to 8 MiB with garbage bytes.
- `Complete` is invoked with 9 sorted ETags.
- `HeadObject` reports exact size ~70 MiB (73,400,320 bytes).

### 28.5. Step 3 – Test an interrupted stream

In the lab, simulate an `InputStream` that yields **3 MiB and throws `IOException`**. Check the uploader:

1. Was an `UploadId` initiated?
2. Did it send an early small part or did `readNBytes` wait for 8 MiB/EOF?
3. On `IOException`, was the task Aborted before Complete?
4. If Abort failed, did lifecycle cleanup/alerts cover it?
5. Did the app return a clear error and **avoid marking `READY`**?

Because the source failed mid-stream, **never stitch the initial part with a subsequent request's data** without proving the source is identical.

### 28.6. Step 4 – Test exceeding the size quota

Suppose business rules allow at most **64 MiB**. Upload a 70 MiB file:

```text
Expected:
  Request rejected by backend with size/quota error
  No object marked READY
  Multipart UploadId aborted or expires under cleanup policy
  No raw request body logged
```

Never trust `Content-Length=64 MiB` alone when a client actually sends 70 MiB; enforce **actual bytes read** in the uploader.

## 29. Lab B – Resumable file and direct multipart

### 29.1. Track B1: file already on disk

1. Pick a synthetic 256 MiB file and compute its SHA-256 before upload.
2. Use SDK V1 `UploadFileRequest` with 16 MiB part size, `taskNum=4`, and a checkpoint file on a persistent path.
3. Briefly drop the connection **in the lab environment** after a few parts (never disrupt production networks).
4. Restart the job with the **same file and checkpoint**.
5. Measure re-transmitted bytes: only missing parts, not the entire file when the checkpoint is valid.
6. Verify the final object's size/CRC or SHA-256 via download verification.
7. Confirm the checkpoint is cleaned up on success and lifecycle does not abort an active resumable session prematurely.

### 29.2. Track B2: Browser → OSS direct

1. Spring Boot exposes authenticated `POST /uploads/initiate` and creates an `UploadId`.
2. Backend issues **scoped STS** or short-lived presigned `UploadPart` URLs.
3. Browser slices the test file into 16 MiB parts and uploads 3–4 parts concurrently.
4. Browser saves `partNumber + ETag`; on page reload, it calls `GET /uploads/{id}/status` and the server reconciles via `ListParts`.
5. Browser calls `POST /uploads/{id}/complete`; backend verifies owner/policy/size and invokes Complete.
6. Verify the object, then transition to `READY`.
7. Confirm the client never receives a root AccessKey and the backend never holds the full file.

### 29.3. When STS expires mid-upload

If a browser gets 1-hour STS credentials for a 3-hour upload:

- Already-uploaded parts remain under the `UploadId` and do not vanish when STS expires.
- The client must **renew STS from the backend** or request fresh signed URLs for missing parts.
- Do not call `InitiateMultipartUpload` again if the existing task is still valid and the auth/session permits continuing.
- The backend must re-verify owner/session and log an audit event without reusing expired STS tokens.

### 29.4. Negative test matrix

| ID | Scenario | Expectation |
|---|---|---|
| N01 | 0-byte file through multipart stream | Handled separately via `PutObject`/validation; never Complete an empty list |
| N02 | 70 MiB file with 8 MiB buffer | 9 parts, last part 6 MiB |
| N03 | File > 5 GB via `PutObject` | Properly rejected, routed to multipart |
| N04 | `PartNumber` 0 or 10,001 | Rejected |
| N05 | Same `PartNumber` with different bytes | Mismatch/checksum detected, no corrupted Complete |
| N06 | Non-final part <100 KB | Complete fails per OSS rules |
| N07 | Mixing ETag from another `UploadId` | `InvalidPart` |
| N08 | Unsorted part list | `InvalidPartOrder` or equivalent error |
| N09 | STS expires mid-upload | Re-issue auth, keep existing `UploadId` |
| N10 | Role missing `PutObject` | `AccessDenied`, no infinite retry |
| N11 | Browser wrong CORS origin | Browser blocked, policy remains tight |
| N12 | Source file modified before resume | Checkpoint invalidated, never mixes two versions |
| N13 | Abort before Complete | Multipart task stops accepting parts |
| N14 | Complete response lost but object exists | Reconcile; do not abort/delete finalized object |
| N15 | User A submits User B's session ID | API denies, no leak/upload/delete |
| N16 | Client drops HTTP stream mid-way | Java closes resources/aborts or keeps valid resumable state |
| N17 | 100 concurrent uploads vs quota 8/pod | Backpressure/429 or bounded queue; no OOM |
| N18 | Server-side SSE-KMS missing KMS permission | Classified error, never strips encryption |
| N19 | Duplicate key with forbid-overwrite | Rejected or handled by versioning per policy |
| N20 | Many stale incomplete tasks | Lifecycle/cleanup worker reclaims storage |
| N21 | HTTP timeout at API Gateway | Do not assume OSS upload/Complete failed |
| N22 | Malware scan flags file | Never transitions to `READY`/public |
| N23 | OSS 403 from wrong endpoint/role | Logs `RequestId`, fixes network/IAM properly |
| N24 | Multipart final ETag differs from whole-file MD5 | Use CRC64/SHA-256 instead of treating as corruption |

### 29.5. Lab report template

```text
LAB: OSS Java Large File Upload
Date / Owner:
Region / Bucket / StorageClass:
Java runtime:
OSS Java SDK generation (V1 or V2) and pinned artifact:
RAM role / STS provider type (no secrets):
Source (file/inputstream/browser direct):
Expected byte size:
Part size / Expected part count / Actual part count:
Concurrent workers / Peak RSS:
Endpoint type (public/private/CNAME) and TLS:
Initiate RequestId / UploadId masked:
ETags captured and sorted:
UploadPart retries and p95/p99:
Complete result / HeadObject size:
CRC64/SHA-256 verification:
Unknown complete outcome handling:
Abort/resume test:
Lifecycle cleanup configuration:
Security/CORS/object ACL:
Billing/requests estimate:
Cleanup confirmation:
GO / NO-GO:
```

### 29.6. Evaluation criteria

The lab passes when the learner demonstrates **no whole-file heap loading**, proper multipart limits, no mixing of SDK V1/V2, accurate **`PartNumber + ETag + Complete/HeadObject`**, narrow STS/role policies, **resume or cleanup** after failures, and no unverified files exposed publicly. Showing 100% browser upload progress without Complete and verification is **insufficient**.

## 30. Troubleshooting runbook for OSS multipart in Java

### 30.1. Error → suspected layer table

| Symptom | Suspected source | How to check |
|---|---|---|
| `OutOfMemoryError` | `MultipartFile.getBytes()` or `part × concurrency` | Controlled heap dump, RSS, allocations |
| `EntityTooLarge` | `PutObject` > 5 GB, part too big | File size/API type, part config |
| `InvalidArgument` | `PartNumber`, `partSize`, signature headers | Request validation |
| `InvalidPart` | ETag mismatch/missing part | `ListParts`, `uploadId`, exact ETags |
| `InvalidPartOrder` | Complete list not ascending | Sort ascending |
| `NoSuchUpload` | `UploadId` aborted/completed/lifecycle cleaned | `HeadObject` + `ListParts` reconciliation |
| `InvalidDigest` | `Content-MD5` differs from actual bytes | Compute hash on exact bytes, replay part |
| `AccessDenied` | Role/bucket policy/session/KMS | Effective permissions, request ID |
| `SignatureDoesNotMatch` | Region/V4/Host/CNAME/headers/clock | Region, time sync, SDK signing |
| `ConnectionTimeout` | OSS network/private endpoint/DNS | VPC routes/SG/TLS |
| `ReadTimeout` | Network congestion/oversized part/slow upstream | `partSize`, p99, timeouts |
| `SlowDown`/429 | QPS/rate/parallelism overload | Reduce concurrency/backoff |
| 403 browser-only | CORS or STS/presigned expiry | Browser devtools + OSS error |
| Complete timeout | OSS may continue processing | `HeadObject`, `ListParts`, session state |
| Corrupted order after Complete | Reused mutable buffer/wrong `partNumber` | Check per-part offsets/checksums |
| Final ETag differs from local MD5 | **Normal for multipart** | Use CRC64/SHA-256 instead |
| File complete but missing in UI | RDS state/scan event failed | Reconcile outbox/worker |
| Unusual storage cost spike | Uncleaned incomplete parts | OSS inventory, lifecycle rules |
| Pod OOMKilled during burst | Proxy upload memory multiplication | Part buffer × concurrent count |
| Only files >5 GB fail | Simple upload is being used | Switch to multipart |
| 403 after enabling KMS | Incorrect KMS key/policy | SSE-KMS configuration |
| Proxy times out while OSS has object | Gateway deadline/Complete unknown | Reconcile, do not blindly re-upload |

### 30.2. Quick investigation decision tree

```mermaid
flowchart TD
    START["Upload failed"]
    AUTH{"Credential/authorization OK?"}
    NET{"Network, endpoint, TLS OK?"}
    LIMIT{"Size, part count, part bytes valid?"}
    PART{"PartNumber/ETags match ListParts?"}
    COMPLETE{"Complete confirmed?"}
    HEAD{"HeadObject expected object?"}
    DONE["Mark verified/ready after scan"]
    START --> AUTH
    AUTH -- "No" --> A["RAM/STS/bucket/KMS/region"]
    AUTH -- "Yes" --> NET
    NET -- "No" --> B["VPC/DNS/TLS/presigned signature"]
    NET -- "Yes" --> LIMIT
    LIMIT -- "No" --> C["Fix part sizing and quota"]
    LIMIT -- "Yes" --> PART
    PART -- "No" --> D["Retry missing parts from immutable bytes"]
    PART -- "Yes" --> COMPLETE
    COMPLETE -- "No/Unknown" --> HEAD
    COMPLETE -- "Yes" --> DONE
    HEAD -- "Match" --> DONE
    HEAD -- "No/Unknown" --> E["ListParts/reconcile; bounded retry"]
```

### 30.3. When a 50 GiB file fails at part 10,001

Cause: `partSize` is too small. `ceil(50 GiB / 10,000)` ≈ **5.12 MiB**, so choose a larger part size (e.g., 16 MiB) for safety. Once initiated and parts uploaded with old boundaries, never change part size mid-resume; start a new session or use a migration plan.

### 30.4. When `UploadPart` returns 200 yet Complete reports `InvalidPart`

1. Verify bucket, key, and `uploadId` belong to the same task.
2. Call `ListParts` and compare server `ETag`/`PartNumber` values.
3. Verify the JSON/XML/SDK builder keeps ETags verbatim without stripping quotes incorrectly.
4. Sort by ascending `PartNumber`, not by `Future` completion order.
5. Check whether a retried `partNumber` accidentally sent different bytes.
6. Avoid integer overflow/truncation when calculating offsets for large files.

### 30.5. When a Java app on ACK fails against the OSS internal endpoint

Verify bucket region, Pod/ECS VPC routes, DNS, network policies, NAT/OSS endpoint support, TLS CNAME/Signature V4, and OSS RAM/STS. A Pod failing internal DNS resolution is not a 403 permission error; never add `oss:*` to cure network timeouts.

### 30.6. When an HTTP upload disconnects at 70%

Identify the **source type**:

- Browser direct: query session status, `ListParts`, re-authorize missing parts.
- Local resumable file: use checkpoint + matching file identity.
- One-shot raw proxy stream: cannot resume mid-stream unless the client supports an offset protocol; Abort the old task if not retained.
- Complete already in flight: reconcile before re-uploading.

### 30.7. When multiple users upload images/videos with the same filename

Never share an `UploadId` across two users. The backend assigns a unique UUID/key per upload, checking principal and quota. If the UI needs to show "the same filename", store display names in RDS rather than using them as globally unique OSS keys.

## 31. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "Streaming means the file is automatically split into parts." | Streaming is how bytes are read; multipart is a separate protocol. |
| "Multipart automatically resumes even if Java discards `UploadId`." | You must persist task state, chunk source, and ETags. |
| "Resumable just means calling `UploadPart` multiple times." | Requires durable checkpoints and source identity verification. |
| "`PutObject` via `InputStream` can upload a 50 GB file." | Simple upload is capped at 5 GB. |
| "Multipart max size is 5 GB because each part is ≤5 GB." | Each part is ≤5 GB, total object up to ~48.8 TB. |
| "`PartNumber` can grow indefinitely for huge files." | Limited to 1–10,000. |
| "Every part can be 1 KB if you use more parts." | Non-final parts must be at least 100 KB. |
| "Parts must be uploaded in order." | Can be parallel/out of order; Complete list must be sorted. |
| "Part numbers must always be contiguous." | Complete allows valid gaps; lab code uses 1..N. |
| "Re-uploading the same `PartNumber` creates a duplicate." | It overwrites the previous part within that `UploadId`. |
| "If an ETag is lost, compute it from the filename." | Must come from server response/`ListParts`; never fabricate. |
| "The final multipart ETag is the whole-file MD5." | False. |
| "`Content-MD5` on Complete verifies the whole object." | It checks the Complete request body, not the assembled object. |
| "CRC64 of parts can be added together." | Requires the proper combine algorithm/SDK handling. |
| "Java `InputStream.available()` gives file length." | Unreliable as a file length indicator. |
| "`InputStream.read(buffer)` always fills the buffer." | Can return fewer bytes even before EOF. |
| "With an 8 MiB buffer, always set `partSize` to 8 MiB on the last part." | Must call `setPartSize(actualBytesRead)`. |
| "Re-reading a failed network stream is as easy as `FileInputStream`." | Network streams cannot seek; buffer the part or use a resume protocol. |
| "Allocating `byte[]` sized to `Content-Length` is memory-efficient." | Risks OOM on large or concurrent files. |
| "`MultipartFile` always lives solely in RAM." | The resolver can spool to disk; `getBytes()` is still dangerous. |
| "Setting `spring.servlet.multipart.max-file-size` caps raw octet-streams." | Applies to `multipart/form-data` only; raw streams need separate quotas. |
| "WebFlux automatically makes blocking OSS SDK calls non-blocking." | Must manage blocking work, buffers, and backpressure explicitly. |
| "Generated OpenAPI Java SDK is equivalent to OSS Java SDK V2." | Different artifacts and interfaces. |
| "OSS Java V1 `UploadPartRequest` works with V2 builders." | Not interchangeable. |
| "A static STS token auto-refreshes because OSS SDK supports providers." | Requires a real dynamic provider/role source. |
| "A presigned `PutObject` URL handles >5 GB multipart automatically." | Requires separate presigned `UploadPart` operations. |
| "CORS alone secures direct OSS uploads." | Requires IAM/presigned authorization. |
| "API Gateway proxy is always cheaper and more stable than direct upload." | Adds hops, body/timeout limits, memory, and cost. |
| "100% bytes uploaded means the object is ready." | Still requires Complete, verification, scanning, and DB state. |
| "Completing one `UploadId` cancels other `UploadId`s on the same key." | Sessions are independent; overwrite/versioning rules apply. |
| "Complete timeout means OSS didn't create the object." | OSS may continue processing. |
| "On Complete timeout, Abort immediately to clean up." | Dangerous if the object finalized; reconcile first. |
| "Deleting the RDS upload session deletes uploaded OSS parts." | Requires OSS Abort/lifecycle cleanup. |
| "Lifecycle `DeleteObject` cleans up incomplete parts." | Requires the `AbortIncompleteMultipartUpload` action. |
| "Storage is only billed after Complete." | Incomplete parts consume storage and can incur fees. |
| "Letting browsers choose keys prevents collisions." | Risks overwrites and cross-tenant exposure; backend assigns keys. |
| "Enabling versioning keeps forbid-overwrite blocking everything." | Forbid-overwrite does not apply in certain versioning states. |
| "Private OSS endpoints never need TLS." | Network isolation does not replace transport encryption. |
| "SSE-KMS is just an optional `UploadPart` header." | Configure encryption at Initiate/metadata per contract. |
| "Adding workers always increases throughput." | Can saturate bandwidth, QPS, and memory. |
| "An 8 MiB buffer for 1,000 uploads uses 8 MiB heap." | ~8 GiB in buffers alone if concurrent. |
| "Having a local SHA-256 proves the server object matches." | Must verify remote CRC/content/readback. |
| "Unscanned uploaded objects can be public immediately because OSS is safe." | OSS stores raw bytes; it does not sanitize malicious content. |
| "Retrying 403s forever eventually succeeds." | IAM/signature errors require fixing config/policies. |
| "Possessing an `UploadId` proves user authorization." | Backend must still check owner and session state. |
| "Skipping checkpoints only loses resume, with no cost impact." | Leaves abandoned parts and forces re-uploading whole files. |

## 32. Review questions

1. Why is `MultipartFile.getBytes()` dangerous for large files?
2. Distinguish `InputStream` streaming, simple upload, and multipart upload.
3. How does multipart upload differ from resumable upload?
4. When should direct browser-to-OSS upload be preferred?
5. What is the maximum GB size for `PutObject`/simple upload per 2026 OSS docs?
6. Roughly how many TB is the maximum multipart object?
7. What is the maximum number of part numbers in one multipart upload?
8. What is the minimum KB size per part, and what exception applies to the final part?
9. Why can parts be uploaded out of order and still assemble correctly at Complete?
10. Why must the Complete list be sorted by ascending `PartNumber`?
11. What happens when re-uploading the same `PartNumber` within an `UploadId`?
12. What is an `UploadId`, who issues it, and when does it become invalid?
13. What role does `UploadPart`'s ETag play in Complete?
14. Can the final multipart ETag be used as the whole-file MD5? Why or why not?
15. How does `Content-MD5` on `UploadPart` differ from `Content-MD5` on Complete?
16. What does CRC64-ECMA verify, and when does the server return the whole-object checksum?
17. Why should `InputStream.available()` never be used as `Content-Length`?
18. How does `readNBytes` differ from `read` when filling complete parts?
19. Why must `actualBytesRead` be used for the last part?
20. With an 8 MiB buffer and a 70 MiB file, how many parts are uploaded and how large is the last part?
21. For a 1 TiB file, does an 8 MiB part size fit within the 10,000-part limit?
22. Give the formula for part count from file bytes and part bytes.
23. Why do overly small part sizes inflate request counts and costs?
24. Why do overly large part sizes make retries expensive?
25. Explain the relationship `concurrent uploads × workers × part buffers` for memory.
26. In Java V1, which methods Initiate, UploadPart, and Complete?
27. What do `BinaryData.fromStream` and `BoundedInputStream` do in Java V2?
28. Why can't V1 `UploadPartRequest` be copied into V2 `OSSClient`?
29. How should `OSSClient`'s lifecycle be managed in Spring Boot?
30. Why is OpenAPI Java SDK V2 not the same as OSS Java SDK V2?
31. How does a dynamic credential provider from ECS/RRSA differ from a fixed STS token?
32. What should a RAM policy for `PutObject` within a prefix restrict?
33. Why grant RAM roles to ECS/ACK instead of root AccessKeys?
34. What parameters and expiry must be guarded when browsers receive presigned URLs?
35. Why doesn't a single presigned `PutObject` URL solve >5 GB multipart uploads?
36. Why can't CORS replace bucket policies or STS?
37. Which fields should an RDS upload session store, and which secrets must it exclude?
38. Why is a client upload-complete callback insufficient to mark `READY`?
39. When must AV scanning/quarantine precede user downloads?
40. When a client disconnects mid-stream, when should you Abort vs keep the checkpoint?
41. When `CompleteMultipartUpload` times out, why should you not Abort immediately?
42. Which `HeadObject` attributes verify the target object?
43. If object keys are reused, why is checking `Content-Length` alone risky?
44. If `ListParts` ETags differ from the app database, how should you handle it?
45. If the source file changed after checkpoint creation, should you resume?
46. In SDK V1, which `UploadFileRequest` setters configure checkpointing?
47. Why is Pod ephemeral storage unsuitable for checkpoints across rescheduling?
48. How do you prevent two workers from calling Complete concurrently on one `UploadId`?
49. What causes `InvalidPart`/`InvalidPartOrder`?
50. When OSS returns `NoSuchUpload`, what states must be distinguished?
51. If a part times out on a one-way `InputStream`, how do you retry with the exact same bytes?
52. Name three cases safe to retry and three cases requiring a fix before retrying.
53. Why must `AbortIncompleteMultipartUpload` lifecycle retention align with resume SLAs?
54. How do incomplete parts affect storage billing?
55. Why does using an internal OSS endpoint not eliminate the need for HTTPS?
56. Which endpoints are affected by the OSS custom domain policy for new users in Chinese mainland?
57. Which metrics detect OSS throttling, Java OOM, and abandoned uploads?
58. Why can Java proxying consume more resources than direct-to-OSS?
59. Design negative tests for ownership, STS expiry, CORS, checksums, and Complete timeouts.
60. Write a Go/No-Go checklist for a 20 GiB video upload system covering architecture, part size, auth, encryption, checksums, resume, cleanup, quotas, observability, and rollback.

## 33. Official documentation references

Primary sources are from the **Alibaba Cloud OSS Documentation Center**, cross-referenced **2026-11-29**. Java V1 and V2 pages use different class names; when upgrading, inspect the exact artifact release and API docs for your branch.

### OSS multipart/upload limits and REST API

- [Object Storage Service — Multipart upload (2026-10-12)](https://www.alibabacloud.com/help/en/oss/user-guide/multipart-upload)
- [Object Storage Service — Methods for uploading objects (2026-10-10)](https://www.alibabacloud.com/help/en/oss/user-guide/upload-objects-to-oss/)
- [Object Storage Service — Limits and performance metrics (2026)](https://www.alibabacloud.com/help/en/oss/user-guide/limits)
- [OSS REST API — InitiateMultipartUpload](https://www.alibabacloud.com/help/en/oss/developer-reference/initiatemultipartupload)
- [OSS REST API — UploadPart](https://www.alibabacloud.com/help/en/oss/developer-reference/uploadpart)
- [OSS REST API — CompleteMultipartUpload (2026-10-10)](https://www.alibabacloud.com/help/en/oss/developer-reference/completemultipartupload)
- [OSS REST API — AbortMultipartUpload](https://www.alibabacloud.com/help/en/oss/developer-reference/abortmultipartupload)
- [OSS REST API — ListParts](https://www.alibabacloud.com/help/en/oss/developer-reference/listparts)
- [OSS — Troubleshoot InvalidPart](https://www.alibabacloud.com/help/en/oss/oss-reports-an-invalidpart-error-when-using-the-multipart-upload-method-to-upload-files)

### OSS Java SDK V1/V2 and streaming

- [OSS Java SDK V1 — Multipart upload (2026-09-21)](https://www.alibabacloud.com/help/en/oss/developer-reference/java-multipart-upload)
- [OSS Java SDK V1 — Stream multipart sample (2026-10-09)](https://www.alibabacloud.com/help/en/oss/sample-code-for-implementing-multipart-upload-for-dataflow-sdk)
- [OSS Java SDK V1 — Resumable upload/checkpoint (2026-09-21)](https://www.alibabacloud.com/help/en/oss/developer-reference/resumable-upload-10)
- [OSS — Resumable upload overview (2026-09-24)](https://www.alibabacloud.com/help/en/oss/user-guide/resumable-upload)
- [OSS Java SDK V1 — Upload method overview](https://www.alibabacloud.com/help/en/oss/developer-reference/overview-13/)
- [OSS Java SDK V1 — Installation and client setup](https://www.alibabacloud.com/help/en/oss/developer-reference/oss-java-sdk/)
- [OSS Java SDK V2 — Installation, authentication, client configuration](https://www.alibabacloud.com/help/en/oss/developer-reference/oss-sdk-for-java-2-0/)
- [OSS SDK Quick Start — Java V2 examples](https://www.alibabacloud.com/help/en/oss/user-guide/oss-sdk-quick-start)
- [OSS Java SDK V1 — MD5 verification for multipart parts](https://www.alibabacloud.com/help/en/oss/how-to-implement-md5-verification-during-multipart-upload-in-oss)
- [OSS Java SDK V1 — Preventing same-key overwrite](https://www.alibabacloud.com/help/en/oss/developer-reference/prevent-objects-from-being-overwritten-by-objects-that-have-the-same-names-3)

### Security, integrity, and operations

- [OSS — Data consistency verification: ETag, MD5, CRC64 (2026-06-02)](https://www.alibabacloud.com/help/en/oss/user-guide/data-verification/)
- [OSS — Verify transmission by CRC-64 (2026-06-08)](https://www.alibabacloud.com/help/en/oss/user-guide/check-data-transmission-integrity-by-using-crc-64)
- [OSS — Storage fees and incomplete multipart parts](https://www.alibabacloud.com/help/en/oss/storage-fees)
- [OSS — Lifecycle rules](https://www.alibabacloud.com/help/en/oss/user-guide/lifecycle)
- [OSS — Access OSS by using endpoints and bucket domains](https://www.alibabacloud.com/help/en/oss/user-guide/access-oss-via-bucket-domain-name)
- [OSS — Access with STS temporary credentials](https://www.alibabacloud.com/help/en/oss/developer-reference/use-temporary-access-credentials-provided-by-sts-to-access-oss)
- [Alibaba Cloud SDK — Manage credentials for Java](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials)
- [Alibaba Cloud — RAM Policy and least privilege for OSS](https://www.alibabacloud.com/help/en/oss/user-guide/ram-policy/)
- [Alibaba Cloud — OSS ossutil CLI](https://www.alibabacloud.com/help/en/oss/developer-reference/ossutil-overview)

### Spring Boot, Java streams, and application security

- [Spring Boot — Servlet multipart file upload](https://docs.spring.io/spring-boot/reference/web/servlet.html)
- [Spring Framework — Multipart requests](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/multipart-forms.html)
- [Java SE 17 — InputStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/InputStream.html)
- [Java SE 17 — MessageDigest](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html)
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)
- [OWASP — Unrestricted File Upload](https://owasp.org/www-community/vulnerabilities/Unrestricted_File_Upload)

### Notes when reading official samples

1. Several OSS Java V1/V2 samples use **AccessKeys from environment variables** or **`StaticCredentialsProvider`** to simplify snippets. Production ECS/ACK should use **workload RAM roles + STS dynamic providers**, never copying permanent AKs.
2. SDK V2 docs show a **100 KB** part size to demonstrate the minimum limit; for multi-GiB files, choose part sizes that respect the 10k-part cap and benchmark properly.
3. Some samples open a `FileInputStream` per part and call `skip(offset)` once; Java `skip` may skip fewer bytes than requested. With Java 17, `skipNBytes(offset)` or `FileChannel` seeks are safer.
4. OSS Java SDK V1 `UploadFileRequest.setEnableCheckpoint(true)` is designed for **local files**; it does not magically turn a raw network `InputStream` into a resumable upload.
5. Presigned `PutObject` and form uploads have separate limits; **never** issue one `PutObject` URL for a 20 GiB object expecting the SDK to multipart it automatically.
6. OSS documentation describes custom CNAME requirements for **new users in Chinese mainland** effective 2025-03-20; evaluate impact per region/account/data API rather than applying it blindly to international endpoints.

**Conclusion:** Uploading large files to Alibaba Cloud OSS in Java is an engineering problem of **data streams, stateful protocols, memory bounds, access control, and failure recovery**, not a single SDK call. **Streaming** bounds JVM memory; **multipart** splits files into retryable parts; **resumable upload** requires checkpoints and a replayable source. For Spring Boot apps on ECS/ACK, prioritize **RAM roles/STS**, TLS, Private buckets, accurate `PartNumber/ETag` handling, CRC64/SHA-256 checksums, `Complete` reconciliation, and Abort/lifecycle cleanup for incomplete parts. For browser/mobile sources, usually let **clients upload directly to OSS** with scoped STS or presigned part URLs while Java manages sessions, authorization, and finalization. A file is only truly complete when **OSS holds the exact bytes, business metadata is consistent, access controls are enforced, and every failure path has a runbook**.
